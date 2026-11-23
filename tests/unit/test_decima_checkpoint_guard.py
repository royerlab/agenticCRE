"""A checkpoint directory holding only ``last.ckpt`` must be refused (issue #347).

There are two zebrafish Decima checkpoints and they are not interchangeable.
``epoch=5-step=5514.ckpt`` is the best-validation checkpoint this project loads.
``last.ckpt`` is where training stopped. The two files are the same size, and on
the same rep0 ``last.ckpt`` predicts about 22% lower notochord activity
(``docs/reference/daniodecima-zenodo-checkpoint-mismatch.md``). The externally
published copy shipped ``last.ckpt`` under a filename carrying no "epoch", so an
operator can easily end up with a directory that holds only the wrong file.

A fallback would load it and return a plausible number that matches no published
figure. Both guards therefore refuse.

Two guards are covered here, because a run reaches the checkpoint by two routes:

* ``ZebrafishDecimaTools._find_checkpoint_file()`` — every execution mode.
* the ``decima_*`` block in ``scripts/slurm/slurm_tool_runner.sh`` — the SLURM
  child job, which refuses before it spends a GPU allocation.

The shell tests execute the guard text extracted from the real script, so they
cannot drift from it. A copy of the block here would keep passing after someone
edited the original.
"""
import os
import re
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
RUNNER = REPO_ROOT / "scripts" / "slurm" / "slurm_tool_runner.sh"

BEGIN = "# --- BEGIN decima checkpoint guard ---"
END = "# --- END decima checkpoint guard ---"

EX_CONFIG = 78


# --------------------------------------------------------------------------- #
# Fixtures: the two directory shapes that must be told apart
# --------------------------------------------------------------------------- #
@pytest.fixture
def last_ckpt_only(tmp_path):
    """The defect shape: the published wrong file and nothing else."""
    d = tmp_path / "version_0" / "checkpoints"
    d.mkdir(parents=True)
    (d / "last.ckpt").write_bytes(b"\0")
    return tmp_path / "version_0"


@pytest.fixture
def epoch_ckpt(tmp_path):
    """The correct shape: the best-validation checkpoint is present."""
    d = tmp_path / "version_0" / "checkpoints"
    d.mkdir(parents=True)
    (d / "epoch=5-step=5514.ckpt").write_bytes(b"\0")
    return tmp_path / "version_0"


def _tools(checkpoint_dir):
    from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

    # Construction is lazy — no torch.load, no GPU, until _load_model() runs.
    return ZebrafishDecimaTools(checkpoint_dir=str(checkpoint_dir))


# --------------------------------------------------------------------------- #
# Guard 1: the Python loader, on every execution path
# --------------------------------------------------------------------------- #
def test_python_guard_fires_on_a_last_ckpt_only_directory(last_ckpt_only):
    """It refuses, and it names the wrong checkpoint rather than "not found"."""
    with pytest.raises(FileNotFoundError) as excinfo:
        _tools(last_ckpt_only)._find_checkpoint_file()

    message = str(excinfo.value)
    assert "last.ckpt" in message, "the operator must be told which file is present"
    assert "best-validation" in message
    assert "no published figure" in message


def test_python_guard_does_not_fire_on_an_epoch_directory(epoch_ckpt):
    """The correct directory loads, and returns the epoch checkpoint."""
    found = _tools(epoch_ckpt)._find_checkpoint_file()
    assert os.path.basename(found) == "epoch=5-step=5514.ckpt"


def test_python_guard_keeps_the_plain_message_for_an_empty_directory(tmp_path):
    """An empty directory is a different fault and must not claim last.ckpt.

    Without this, a hint appended unconditionally would look like it fires
    everywhere, which is the same as not firing at all.
    """
    empty = tmp_path / "version_0"
    empty.mkdir()
    with pytest.raises(FileNotFoundError) as excinfo:
        _tools(empty)._find_checkpoint_file()

    message = str(excinfo.value)
    assert "No epoch checkpoint files found" in message
    assert "last.ckpt" not in message


# --------------------------------------------------------------------------- #
# Guard 2: the SLURM child job, before it spends a GPU allocation
# --------------------------------------------------------------------------- #
def _guard_source() -> str:
    """Read the guard block out of the real runner script."""
    text = RUNNER.read_text()
    assert BEGIN in text and END in text, (
        f"{RUNNER} lost its guard markers. The guard is executed from this file; "
        "restore the markers or this test silently stops covering anything."
    )
    return text.split(BEGIN, 1)[1].split(END, 1)[0]


def _run_guard(tool_name, checkpoint_dir):
    """Execute the extracted guard with the two variables it reads."""
    env = dict(os.environ)
    env["TOOL_NAME"] = tool_name
    env["DECIMA_CHECKPOINT_DIR"] = str(checkpoint_dir)
    return subprocess.run(
        ["bash", "-c", _guard_source()],
        env=env,
        capture_output=True,
        text=True,
    )


def test_the_extracted_block_is_the_real_guard():
    """Prove the extraction found code, not an empty span."""
    source = _guard_source()
    assert "decima_*" in source
    assert "*epoch*.ckpt" in source
    assert f"exit {EX_CONFIG}" in source


def test_shell_guard_fires_on_a_last_ckpt_only_directory(last_ckpt_only):
    result = _run_guard("decima_predict", last_ckpt_only)
    assert result.returncode == EX_CONFIG, result.stderr
    assert "no *epoch*.ckpt" in result.stderr
    assert "last.ckpt" in result.stderr


def test_shell_guard_does_not_fire_on_an_epoch_directory(epoch_ckpt):
    result = _run_guard("decima_predict", epoch_ckpt)
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""


def test_shell_guard_accepts_the_inner_checkpoints_directory(epoch_ckpt):
    """The loader globs recursively, so pointing at checkpoints/ also works.

    A non-recursive check would refuse a directory ``_find_checkpoint_file()``
    accepts, which turns a working configuration into exit 78.
    """
    result = _run_guard("decima_predict", epoch_ckpt / "checkpoints")
    assert result.returncode == 0, result.stderr


def test_shell_guard_refuses_an_unset_checkpoint(tmp_path):
    result = _run_guard("decima_predict", "")
    assert result.returncode == EX_CONFIG
    assert "none is configured" in result.stderr


def test_shell_guard_refuses_a_path_that_does_not_exist(tmp_path):
    result = _run_guard("decima_predict", tmp_path / "absent")
    assert result.returncode == EX_CONFIG
    assert "does not exist" in result.stderr


def test_shell_guard_ignores_tools_that_do_not_use_the_checkpoint(last_ckpt_only):
    """Only decima_* tools load the checkpoint; the rest must not be blocked."""
    result = _run_guard("grelu_predict", last_ckpt_only)
    assert result.returncode == 0, result.stderr


# --------------------------------------------------------------------------- #
# The runner must not carry a default path again
# --------------------------------------------------------------------------- #
def test_runner_has_no_builtin_checkpoint_path():
    """A default that cannot resolve turns "unconfigured" into "configured wrong".

    The old default held the literal placeholder REDACTED-USER, which exists on
    no machine. It made the unset branch unreachable and reported the fault in
    the wrong vocabulary.
    """
    text = RUNNER.read_text()
    assert re.search(
        r'^DEFAULT_CHECKPOINT_DIR="\$\{AGENTICCRE_DECIMA_CHECKPOINT:-\}"$',
        text,
        re.MULTILINE,
    ), "DEFAULT_CHECKPOINT_DIR must stay empty when nothing is configured"

    # The placeholder is named in the comment that explains why it was removed.
    # It must not come back as a value, so check the code lines only.
    code = [ln for ln in text.splitlines() if not ln.lstrip().startswith("#")]
    assert not [ln for ln in code if "REDACTED-USER" in ln], (
        "REDACTED-USER is a placeholder, not a path. It must not appear in code."
    )
