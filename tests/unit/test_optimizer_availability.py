"""A hardware recommendation must say whether its optimizer can be imported.

The laptop install can reach the optimization step without ever importing
Ledidi. By then the language-model calls have already been paid for. Exercise
both import outcomes independently of what the test runner has installed.
"""

import importlib.util
import json
import shlex
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from agenticcre.sdk import compute

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib


REPO_ROOT = Path(__file__).resolve().parents[2]


def _laptop() -> compute.ComputeProfile:
    return compute.ComputeProfile(
        device="cpu", gpu_name=None, gpu_count=0, gpu_vram_gb=None,
        cpu_count=8, ram_gb=16.0, slurm_available=False, node_type="unknown",
        platform_system="Darwin", platform_machine="arm64", torch_version="2.4.0",
    )


@pytest.mark.parametrize(
    "ledidi, grelu, missing",
    [(True, False, "grelu"), (False, True, "ledidi"), (False, False, "ledidi, grelu")],
)
def test_missing_ledidi_keeps_the_cpu_choice_and_explains_the_fix(
    monkeypatch, ledidi, grelu, missing
):
    """A missing package does not make 60,000 ISM forward passes viable on a CPU."""
    monkeypatch.setattr(compute, "_ledidi_importable", lambda: ledidi)
    specs = {"grelu": object() if grelu else None, "pip": object()}
    monkeypatch.setattr(importlib.util, "find_spec", specs.get)
    rec = compute.recommend_optimizer(_laptop())
    assert rec.optimizer == rec.availability.optimizer == "ledidi"
    assert rec.availability.available is False
    assert "[ledidi]" in rec.availability.install_command
    assert "not importable" in rec.reason
    assert rec.availability.missing == tuple(missing.split(", "))
    detail = rec.availability.detail
    assert f"(missing: {missing})" in detail
    assert f"(missing: {missing})" in rec.reason
    assert "optimization step" in detail and "language-model spend" in detail
    # This string reaches the model. State the gap; leave install advice to the
    # CLI, which prints it locally (see test_cli_compute_policy).
    assert "\n" not in detail
    assert "pip" not in detail and "extra" not in detail
    record = json.loads(json.dumps(rec.availability.to_dict()))
    assert record["available"] is False and record["missing"] == missing.split(", ")


def test_the_install_command_stays_out_of_the_agent_prompt(monkeypatch):
    """`reason` is rendered verbatim into the model's COMPUTE ENVIRONMENT block.

    On a `uv` venv the command names `sys.executable` — an absolute path under
    the user's home directory. The gap belongs in the prompt; the local path
    does not.
    """
    monkeypatch.setattr(compute, "_ledidi_importable", lambda: False)
    monkeypatch.setattr(importlib.util, "find_spec", lambda name: None)
    rec = compute.recommend_optimizer(_laptop())
    assert sys.executable in shlex.split(rec.availability.install_command)
    assert rec.availability.install_command not in rec.reason
    assert sys.executable not in rec.reason

    from agenticcre.sdk.prompts import DEFAULT_OPTIMIZER_ENV, get_compute_environment_block

    monkeypatch.setenv(DEFAULT_OPTIMIZER_ENV, "ledidi")
    block = get_compute_environment_block(interactive=False, profile=_laptop())
    assert "not importable" in block
    assert "(missing: ledidi, grelu)" in block
    assert rec.availability.install_command not in block
    assert sys.executable not in block


def test_importable_ledidi_needs_no_install_instruction(monkeypatch):
    """A working install, including a local clone, must not prompt a reinstall."""
    monkeypatch.setattr(compute, "_ledidi_importable", lambda: True)
    monkeypatch.setattr(importlib.util, "find_spec", lambda name: object())
    rec = compute.recommend_optimizer(_laptop())
    assert rec.availability.available is True
    assert rec.availability.install_command is None
    assert "ledidi + gReLU" in rec.availability.detail
    assert "install" not in rec.reason.lower()


def test_grelu_probe_does_not_import_grelu(monkeypatch):
    """Looking up grelu.sequence.format would import its parent and pull in torch."""
    monkeypatch.setattr(compute, "_ledidi_importable", lambda: True)
    monkeypatch.delitem(sys.modules, "grelu", raising=False)
    sentinel = object()
    monkeypatch.setattr(importlib.util, "find_spec", {"grelu": sentinel}.get)
    assert compute._missing_ledidi_runtime() == ()
    assert "grelu" not in sys.modules


def test_broken_grelu_spec_reads_as_missing(monkeypatch):
    def broken_spec(name):
        raise ValueError("missing module spec")

    monkeypatch.setattr(compute, "_ledidi_importable", lambda: True)
    monkeypatch.setattr(importlib.util, "find_spec", broken_spec)
    assert compute._missing_ledidi_runtime() == ("grelu",)
    assert compute.check_optimizer_available("ledidi").available is False


def test_probe_follows_the_tools_own_check(monkeypatch):
    """A second check or cache would lose the tool's local-clone fallback."""
    from agenticcre.sdk.tools import ledidi_tools

    monkeypatch.setattr(ledidi_tools, "_check_ledidi_available", lambda: True)
    assert compute._ledidi_importable() is True
    monkeypatch.setattr(ledidi_tools, "_check_ledidi_available", lambda: False)
    assert compute._ledidi_importable() is False


def test_broken_ledidi_import_does_not_abort_the_probe(monkeypatch):
    """Importing a broken dependency can raise more than ImportError."""
    from agenticcre.sdk.tools import ledidi_tools

    def broken_import():
        raise RuntimeError("broken dependency")

    monkeypatch.setattr(ledidi_tools, "_check_ledidi_available", broken_import)
    assert compute._ledidi_importable() is False


# A run that gets past the preflight -- an agent calling the tool directly, or a
# SLURM worker whose environment differs from the submitting one -- still meets
# this error, and `Expected at: None` named no remedy (#629, item 4).
def test_missing_ledidi_tool_error_explains_both_install_paths(monkeypatch):
    from agenticcre.sdk.tools import ledidi_tools

    monkeypatch.setattr(ledidi_tools, "_check_ledidi_available", lambda: False)
    monkeypatch.setattr(ledidi_tools, "LEDIDI_PATH", None)
    monkeypatch.delenv("AGENTICCRE_REPORTER_CASSETTE", raising=False)
    error = ledidi_tools.ledidi_edit(sequence="", target_celltype="")["error"]
    assert "'agenticcre[ledidi]'" in error
    assert "-e '.[ledidi]'" in error
    assert "installed wheel" in error
    assert "source checkout" in error
    assert "environment that runs AgenticCRE" in error
    assert sys.executable not in error
    assert "LEDIDI_REPO_DIR" in error and "configs/paths.yaml" in error
    assert "https://github.com/jmschrei/ledidi" in error
    assert "Local path searched: unset." in error and "Expected at: None" not in error


def test_ism_runtime_is_not_assumed_available():
    """Naming the in-repo optimizer tells us nothing about its oracle runtime."""
    availability = compute.check_optimizer_available("ism")
    assert availability.available is None
    assert "not probed" in availability.detail
    assert availability.install_command is None


@pytest.mark.parametrize("device, slurm", [("cuda", False), ("cpu", True)])
def test_gpu_recommendations_record_the_ism_check(device, slurm):
    """Both local and SLURM GPU routes must record which optimizer was checked."""
    profile = replace(_laptop(), device=device, slurm_available=slurm)
    rec = compute.recommend_optimizer(profile)
    assert rec.availability == compute.check_optimizer_available("ism")


def test_unknown_optimizer_has_no_probe_or_install_advice():
    """A new optimizer must not inherit Ledidi's install instructions."""
    availability = compute.check_optimizer_available("unknown")
    assert availability.available is None
    assert availability.detail == "unknown optimizer"
    assert compute.optimizer_install_command("unknown") is None


def test_checkout_detection_only_ever_points_at_a_real_constraints_file(monkeypatch):
    """The detector reads `agenticcre.__file__`, so its answer depends on how the
    package was installed. Whatever it answers must be usable: either no
    checkout, or one that really holds the pins the command names."""
    root = compute._grelu_checkout()
    assert root is None or (root / "requirements/validation/grelu-bootstrap.txt").is_file()


def test_checkout_command_uses_the_validation_constraints(monkeypatch):
    """An unconstrained resolve can pull in a much newer torch."""
    monkeypatch.setattr(compute, "_grelu_checkout", lambda: REPO_ROOT)
    monkeypatch.chdir(REPO_ROOT)
    monkeypatch.setattr(importlib.util, "find_spec", {"pip": object()}.get)
    assert compute.optimizer_install_command("ledidi") == (
        "python -m pip install -c requirements/validation/grelu-bootstrap.txt "
        "-e '.[ledidi]'"
    )


def test_checkout_command_from_a_subdirectory_targets_the_repo(monkeypatch):
    """Pasting the command from a subdirectory must still install this checkout."""
    monkeypatch.setattr(compute, "_grelu_checkout", lambda: REPO_ROOT)
    monkeypatch.chdir(REPO_ROOT / "tests")
    command = shlex.split(compute.optimizer_install_command("ledidi"))
    assert command[command.index("-c") + 1] == str(
        REPO_ROOT / "requirements/validation/grelu-bootstrap.txt"
    )
    assert command[command.index("-e") + 1] == f"{REPO_ROOT}[ledidi]"


def test_wheel_command_does_not_require_a_checkout(monkeypatch):
    """A wheel user has neither the constraints file nor an editable project."""
    monkeypatch.setattr(compute, "_grelu_checkout", lambda: None)
    monkeypatch.setattr(importlib.util, "find_spec", lambda name: object())
    assert compute.optimizer_install_command("ledidi") == (
        "python -m pip install 'agenticcre[ledidi]'"
    )


def test_uv_environment_without_pip_targets_this_python(monkeypatch):
    """The macOS uv venv has no pip module and may not be the active venv."""
    monkeypatch.setattr(compute, "_grelu_checkout", lambda: REPO_ROOT)
    monkeypatch.chdir(REPO_ROOT / "tests")
    monkeypatch.setattr(importlib.util, "find_spec", lambda name: None)
    command = shlex.split(compute.optimizer_install_command("ledidi"))
    assert command[:5] == ["uv", "pip", "install", "--python", sys.executable]
    assert command[5:] == [
        "-c", str(REPO_ROOT / "requirements/validation/grelu-bootstrap.txt"),
        "-e", f"{REPO_ROOT}[ledidi]",
    ]


def test_install_advice_matches_the_checkout(monkeypatch):
    """Fail if a renamed extra or moved constraints file breaks the pasted command."""
    monkeypatch.setattr(compute, "_grelu_checkout", lambda: REPO_ROOT)
    monkeypatch.chdir(REPO_ROOT)
    project = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    declared = project["project"]["optional-dependencies"]
    assert "ledidi" in declared and "grelu" in declared
    assert set(declared["ledidi"]) == {"agenticcre[grelu]", "ledidi"}
    command = shlex.split(compute.optimizer_install_command("ledidi"))
    extras = command[-1].split("[")[1].removesuffix("]").split(",")
    assert extras == ["ledidi"]
    assert set(extras) <= declared.keys()
    assert Path(command[command.index("-c") + 1]).is_file()
