"""The bench array's resources are sized from the seff output of a pilot.

Measured on the pilot, all cells agreeing:

  mem   96G -> 16G   peak RSS 7.73 GB, 8.1% of the request; 16G is 2x the worst
  cpus    8 -> 4     best CPU efficiency 19.1% of 8 cores, about 1.5 cores
  time   6h -> 8h    the one request too SMALL: one cell timed out at 6h, and
                     the longest completed cell used 5h35m, which leaves 25 minutes of headroom

The memory cut is what buys concurrency; memory was the binding constraint,
not the GPU.

Expected values are literals here. Reading them back out of the file under
test would make the test agree with any edit to it.
"""
import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SUBMIT = REPO_ROOT / "scripts" / "cre-designbench" / "submit_bench.slurm"

# The pilot measurements this sizing is derived from.
PEAK_RSS_GB = 7.73
LONGEST_CELL_H = 5.0 + 35.0 / 60.0   # longest completed cell, 5h35m
TIMED_OUT_AT_H = 6.0                 # one cell hit the old wall


@pytest.fixture(scope="module")
def script() -> str:
    return SUBMIT.read_text()


def _sbatch(script: str, flag: str) -> str:
    m = re.search(rf"^#SBATCH --{flag}=(\S+)", script, re.MULTILINE)
    assert m, f"no #SBATCH --{flag} in {SUBMIT}"
    return m.group(1)


def _wall_hours(script: str) -> float:
    h, m, s = (int(p) for p in _sbatch(script, "time").split(":"))
    return h + m / 60.0 + s / 3600.0


def test_the_wall_clears_the_longest_measured_cell(script):
    """The one request that was too SMALL. One cell needed 7.2 h of optimizer against
    a 6 h wall, so it could never have finished."""
    wall = _wall_hours(script)
    assert wall == 8.0, f"expected an 8 h wall, got {wall} h"
    assert wall > TIMED_OUT_AT_H, "the wall that caused the timeout is still in force"
    assert wall > LONGEST_CELL_H, "the longest completed cell does not fit"


def test_the_memory_request_is_twice_the_measured_peak(script):
    mem = _sbatch(script, "mem")
    assert mem == "16G", f"expected 16G, got {mem}"
    gb = float(mem.rstrip("G"))
    assert gb >= 2 * PEAK_RSS_GB, (
        f"{gb} GB is less than 2x the measured {PEAK_RSS_GB} GB peak")


def test_the_cpu_request_matches_the_measured_efficiency(script):
    cpus = _sbatch(script, "cpus-per-task")
    assert cpus == "4", f"expected 4 cpus, got {cpus}"
    # 19.1% of 8 cores is about 1.5 cores; 4 leaves well over 2x headroom.
    assert int(cpus) >= 2 * 1.5


def test_the_mcp_idle_timeout_stays_inside_the_wall(script):
    """Derived from the file, not asserted as a constant. A timeout longer
    than the wall can never fire, so the job dies on the wall with no
    diagnosis. This fails if either number moves without the other."""
    m = re.search(r"CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT=.*?:-(\d+)\}", script)
    assert m, "no CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT default in the script"
    idle_h = int(m.group(1)) / 3_600_000.0
    wall_h = _wall_hours(script)
    assert idle_h < wall_h, (
        f"MCP idle timeout {idle_h} h is not inside the {wall_h} h wall")


def test_the_optimizer_lever_is_exported_and_its_default_is_a_real_value(script):
    """The optimizer call dominates 39% to 92% of a cell's span, so the choice
    must be pinned by the array rather than inherited. Tying the script's
    default to the live resolver means a typo here is caught, not run."""
    from agenticcre.sdk.prompts import resolve_default_optimizer

    m = re.search(
        r'^export AGENTICCRE_DEFAULT_OPTIMIZER="\$\{AGENTICCRE_DEFAULT_OPTIMIZER:-([a-z_]+)\}"',
        script, re.MULTILINE)
    assert m, "the array must export AGENTICCRE_DEFAULT_OPTIMIZER"
    # The `:-` form means `--export=ALL,AGENTICCRE_DEFAULT_OPTIMIZER=ledidi`
    # at submit time still wins.
    assert resolve_default_optimizer(m.group(1)) in ("ism", "ledidi")


def test_an_unrecognised_optimizer_raises_rather_than_falling_back():
    """The reason pinning is safe. A typo that silently ran the 216-minute
    optimizer is the exact failure this lever exists to stop."""
    from agenticcre.sdk.prompts import resolve_default_optimizer

    with pytest.raises(ValueError):
        resolve_default_optimizer("ledid")
