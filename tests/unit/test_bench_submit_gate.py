"""The bench array must refuse to run against the wrong tree.

activate_grelu.sh shadows PYTHONPATH with the worktree the array passes it. A
job that still resolves ``agenticcre`` to a DIFFERENT tree produces results
that look entirely normal and describe code nobody asked about. On 2026-08-31
that mistake generated about 450 phantom test failures across six branches,
twice each with identical counts. An array is the worst place for it: every
cell fails the same way and the cells agree with each other.

These tests drive the REAL submit_bench.slurm with SLURM_SUBMIT_DIR pointed at
a scratch worktree whose activate_grelu.sh is a stub. No SLURM, no conda, no
GPU and no job is submitted. The stub decides where ``agenticcre`` resolves, so
the gate is measured by its effect rather than by reading the script.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SUBMIT = REPO_ROOT / "scripts" / "cre-designbench" / "submit_bench.slurm"
ASSERT_SCRIPT = REPO_ROOT / "scripts" / "assert_agenticcre_tree.sh"

# A marker printed AFTER the gate. Reaching it proves the gate let the job
# through; never reaching it proves the gate stopped the job.
PAST_THE_GATE = "XDG_CACHE_HOME="


def _fake_worktree(root: Path, shadow_src: Path, *, with_assert: bool = True) -> Path:
    """A scratch tree that submit_bench.slurm will accept as its REPO_ROOT."""
    (root / "scripts" / "cre-designbench").mkdir(parents=True)
    (root / "scripts" / "cre-designbench" / "run_bench_task.py").write_text("")
    (root / "scripts" / "activate_grelu.sh").write_text(
        "#!/usr/bin/env bash\n"
        f'export PYTHONPATH="{shadow_src}"\n'
        'claude() { echo "stub CLI"; }\n'
        'echo "stub activate: PYTHONPATH=$PYTHONPATH"\n'
    )
    if with_assert:
        shutil.copy(ASSERT_SCRIPT, root / "scripts" / "assert_agenticcre_tree.sh")
    return root


def _package(root: Path, *, stub_auth: bool = False) -> Path:
    """An importable ``agenticcre`` under ``root/src``."""
    pkg = root / "src" / "agenticcre"
    pkg.mkdir(parents=True)
    (pkg / "__init__.py").write_text("# scratch agenticcre\n")
    if stub_auth:
        cli = pkg / "cli"
        cli.mkdir()
        (cli / "__init__.py").touch()
        (cli / "__main__.py").write_text(
            "import os, sys\n"
            "assert sys.argv[1:] == ['auth', 'status']\n"
            "code = int(os.environ.get('STUB_AUTH_EXIT', '0'))\n"
            "print('No credential was found.' if code else 'This run bills your claude.ai login.')\n"
            "sys.exit(code)\n"
        )
        # Skip the GPU probe after the gate. The task runner is already empty.
        (root / "src" / "torch.py").write_text("raise SystemExit(0)\n")
    return root / "src"


def _run_submit(worktree: Path, *, extra_env=None, unset=()) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env.update({
        "SLURM_SUBMIT_DIR": str(worktree),
        # submit_bench.slurm runs under `set -u`, so these must exist.
        "SLURM_JOB_ID": "1", "SLURM_ARRAY_TASK_ID": "0",
        "SLURMD_NODENAME": "testnode", "SLURM_ARRAY_JOB_ID": "1",
        # Keep the real python off the child's import path: the stub decides.
        "PATH": os.pathsep.join([str(Path(sys.executable).parent),
                                 env.get("PATH", "")]),
    })
    env.pop("PYTHONPATH", None)
    env.update(extra_env or {})
    for name in unset:
        env.pop(name, None)
    return subprocess.run(["bash", str(SUBMIT)], cwd=str(worktree), env=env,
                          capture_output=True, text=True, timeout=600)


@pytest.mark.skipif(shutil.which("python") is None, reason="needs an activated env")
def test_the_array_dies_when_agenticcre_resolves_to_another_tree(tmp_path):
    """The gate's whole purpose. Without it the cell runs and its results
    describe a tree nobody asked about."""
    decoy = _package(tmp_path / "decoy")
    wt = _fake_worktree(tmp_path / "wt", decoy)

    r = _run_submit(wt)
    combined = r.stdout + r.stderr

    assert r.returncode != 0, "the array ran against the wrong tree\n" + combined
    assert "refusing to run" in combined, combined
    assert PAST_THE_GATE not in combined, (
        "the job continued past the gate\n" + combined)


@pytest.mark.skipif(shutil.which("python") is None, reason="needs an activated env")
def test_the_array_proceeds_when_the_tree_resolves_correctly(tmp_path):
    """The negative control. A gate that refuses everything is not a gate --
    it would make the array unrunnable and look exactly like a working gate
    in the test above."""
    wt = tmp_path / "wt"
    _fake_worktree(wt, wt / "src")
    _package(wt)

    r = _run_submit(wt)
    combined = r.stdout + r.stderr

    assert "refusing to run" not in combined, (
        "the gate refused a correctly resolving tree\n" + combined)
    assert PAST_THE_GATE in combined, (
        "the job never got past the gate on a correct tree\n" + combined)


@pytest.mark.skipif(shutil.which("python") is None, reason="needs an activated env")
def test_a_missing_assertion_script_is_fatal_not_a_warning(tmp_path):
    """An unverified tree is the condition the gate exists to refuse, so a
    missing check must stop the job rather than print a warning and continue.
    The upstream version warned and ran on."""
    wt = tmp_path / "wt"
    _fake_worktree(wt, wt / "src", with_assert=False)
    _package(wt)

    r = _run_submit(wt)
    combined = r.stdout + r.stderr

    assert r.returncode != 0, combined
    assert "UNVERIFIED" in combined, combined
    assert PAST_THE_GATE not in combined, combined


def test_stored_login_without_key_passes_credential_gate(tmp_path):
    wt = tmp_path / "wt"
    _fake_worktree(wt, _package(wt, stub_auth=True))
    result = _run_submit(wt, extra_env={"STUB_AUTH_EXIT": "0"}, unset=("ANTHROPIC_API_KEY",))
    assert "This run bills your claude.ai login." in result.stdout
    assert "caps:" in result.stdout


def test_no_credential_stops_before_caps(tmp_path):
    wt = tmp_path / "wt"
    _fake_worktree(wt, _package(wt, stub_auth=True))
    result = _run_submit(wt, extra_env={"STUB_AUTH_EXIT": "1"}, unset=("ANTHROPIC_API_KEY",))
    assert result.returncode == 78
    assert "No credential was found." in result.stdout
    assert "caps:" not in result.stdout
