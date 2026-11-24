"""The SLURM cell log must advance while the cell is still running.

run_bench_task.py printed its "[run] <task>" line without ``flush=True``.
Python block-buffers stdout when it is a file, and a SLURM log is a file, so
the line sat in an 8 KiB buffer until the process exited. Mid-run a working
cell showed the bash banner and then nothing, and that signature was read as
"every running cell is stuck before [run]" when the cells were healthy.

This test runs the real script as a subprocess with stdout redirected to a
file, reads that file WHILE the subprocess is still inside the cell, and
requires the line to be there. It deliberately clears PYTHONUNBUFFERED from
the child's environment, so it measures ``flush=True`` on its own rather than
the submit script's belt-and-braces export.
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
RUNNER = REPO_ROOT / "scripts" / "cre-designbench" / "run_bench_task.py"

# The child sleeps inside the agent call for this long; the parent reads the
# log part-way through. Both margins are wide enough to survive a loaded node.
CELL_SLEEP_S = 6.0
READ_AFTER_S = 2.5


def _stub_agent_dir(root: Path) -> Path:
    """A sitecustomize that replaces ONLY ``agenticcre.agent`` with a stub.

    Shadowing the whole package would break ``bench_schema``, which imports
    other real submodules. This swaps the one module ``run_cell`` constructs
    the agent from, so the test needs no GPU, no network and no SDK, and the
    stub blocks for CELL_SLEEP_S inside the cell.
    """
    root.mkdir(parents=True)
    (root / "sitecustomize.py").write_text(
        "import sys, types, time\n"
        "\n"
        "_pkg = __import__('agenticcre')\n"
        "_stub = types.ModuleType('agenticcre.agent')\n"
        "\n"
        "\n"
        "class _Result:\n"
        "    tool_calls = []\n"
        "    reasoning_trace = []\n"
        "    metadata = {'num_turns': 1}\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'tool_calls': [], 'metadata': self.metadata}\n"
        "\n"
        "\n"
        "class AgenticCREAgent:\n"
        "    def __init__(self, **kw):\n"
        "        self.final_text = ''\n"
        "        self._stderr_lines = []\n"
        "\n"
        "    async def run_once(self, prompt):\n"
        f"        time.sleep({CELL_SLEEP_S})\n"
        "        self.final_text = 'stub reply'\n"
        "        return _Result()\n"
        "\n"
        "\n"
        "_stub.AgenticCREAgent = AgenticCREAgent\n"
        "sys.modules['agenticcre.agent'] = _stub\n"
        "_pkg.agent = _stub\n"
    )
    return root


def test_the_run_line_reaches_the_log_before_the_cell_finishes(tmp_path):
    tasks = tmp_path / "tasks.jsonl"
    tasks.write_text(json.dumps(
        {"id": "F1", "prompt": "design something", "tier": "Z-prior"}) + "\n")
    stub_root = _stub_agent_dir(tmp_path / "stub")
    log = tmp_path / "cell.log"

    env = dict(os.environ)
    # Measure flush=True alone, not the submit script's PYTHONUNBUFFERED.
    env.pop("PYTHONUNBUFFERED", None)
    env["PYTHONPATH"] = os.pathsep.join(
        [str(stub_root)] + [p for p in
                            env.get("PYTHONPATH", "").split(os.pathsep) if p])

    with log.open("w") as fh:
        proc = subprocess.Popen(
            [sys.executable, str(RUNNER),
             "--tasks", str(tasks), "--out", str(tmp_path / "out"),
             "--reps", "1", "--task-id", "F1", "--rep", "0"],
            stdout=fh, stderr=subprocess.STDOUT, env=env, cwd=str(tmp_path))
        try:
            time.sleep(READ_AFTER_S)
            mid_run = log.read_text()
            assert proc.poll() is None, (
                "the child exited early, so this measured nothing:\n" + mid_run)
            assert "[run] F1 rep0" in mid_run, (
                "the progress line was still in Python's stdout buffer while "
                "the cell ran, so the SLURM log does not report progress. "
                f"log so far: {mid_run!r}")
        finally:
            proc.wait(timeout=60)


def test_the_submit_script_also_unbuffers_the_remaining_prints():
    """flush=True covers one print. The other prints in the cell's process
    tree are covered by PYTHONUNBUFFERED in the submit script, and nothing
    else sets it for a bench cell."""
    slurm = (REPO_ROOT / "scripts" / "cre-designbench"
             / "submit_bench.slurm").read_text()
    assert "export PYTHONUNBUFFERED=1" in slurm
