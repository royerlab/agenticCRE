"""Cheap checks for isolation boundaries of the opt-in full wheel smoke."""

from pathlib import Path
import json
import runpy
import shutil
import subprocess
import sys
from types import SimpleNamespace

import pytest


HARNESS = runpy.run_path(str(Path(__file__).resolve().parents[2] /
                             "scripts" / "check_clean_install.py"))


def test_install_environment_strips_developer_and_site_overrides(monkeypatch, tmp_path):
    for key in ("PYTHONPATH", "PYTHONHOME", "LD_LIBRARY_PATH", "CONDA_PREFIX",
                "VIRTUAL_ENV", "PIP_INDEX_URL", "AGENTICCRE_DATA_DIR",
                "DECIMA_SRC_DIR", "HF_HOME"):
        monkeypatch.setenv(key, "/private/site/resource")
    env = HARNESS["isolated_environment"](tmp_path)
    assert not any(key in env for key in (
        "PYTHONPATH", "PYTHONHOME", "LD_LIBRARY_PATH", "CONDA_PREFIX",
        "VIRTUAL_ENV", "PIP_INDEX_URL", "AGENTICCRE_DATA_DIR",
        "DECIMA_SRC_DIR", "HF_HOME",
    ))
    assert env["HOME"] == str(tmp_path / "home")
    assert env["PIP_CONFIG_FILE"] == "/dev/null"
    assert env["PATH"].split(":")[0] == str(tmp_path / "venv" / "bin")


def test_install_smoke_cwd_is_empty_and_outside_checkout():
    outside = HARNESS["make_outside_cwd"]()
    try:
        checkout = Path(__file__).resolve().parents[2]
        # Compare resolved to resolved: on macOS /tmp is a symlink to /private/tmp.
        assert outside.resolve().parent == Path("/tmp").resolve()
        assert not outside.resolve().is_relative_to(checkout)
        assert not list(outside.iterdir())
    finally:
        shutil.rmtree(outside)


def test_relative_work_dir_is_resolved_before_child_cwd_changes(tmp_path, monkeypatch):
    nested = tmp_path / "scratch"
    nested.mkdir()
    monkeypatch.chdir(tmp_path)
    resolved = HARNESS["absolute_directory"](Path("scratch"))
    assert resolved == nested.resolve()
    assert resolved.is_absolute()


def test_torch_source_commands_are_platform_selectable():
    python = "/scratch/venv/bin/python"
    cpu = HARNESS["torch_install_command"](python, "pytorch-cpu")
    pypi = HARNESS["torch_install_command"](python, "pypi")
    assert cpu == [python, "-m", "pip", "install", "--index-url",
                   "https://download.pytorch.org/whl/cpu", "--extra-index-url",
                   "https://pypi.org/simple", "torch==2.6.0+cpu"]
    assert pypi == [python, "-m", "pip", "install", "torch==2.6.0"]


@pytest.mark.parametrize("overrides,error", [
    ({"which": "/other/agenticcre"}, "PATH"),
    ({"which": None}, "PATH"),
    ({"cli-version": "AgenticCRE v2.10"}, "version"),
    ({"cli-help": ""}, "usage"),
    ({"cli-help": "ready"}, "usage"),
    ({"cli-welcome": "", "module-welcome": ""}, "welcome"),
    ({"module-welcome": "different"}, "welcome"),
])
def test_broken_startup_fails_even_when_commands_exit_zero(monkeypatch, overrides, error):
    responses = {
        "which": "/bin/agenticcre",
        "cli-version": "AgenticCRE v2.1",
        "cli-help": "Usage: agenticcre [OPTIONS] COMMAND [ARGS]...",
        "cli-welcome": "agenticcre --help",
        "module-welcome": "agenticcre --help",
        **overrides,
    }
    monkeypatch.setattr(shutil, "which", lambda command, path: responses["which"])

    def fake_run(label, command, **kwargs):
        return responses[label]

    with pytest.raises(RuntimeError, match=error):
        HARNESS["check_cli_startup"](fake_run, Path("/bin"), "/bin", "2.1")


@pytest.mark.parametrize("separate_artifact_dir", [False, True])
@pytest.mark.parametrize("keep", [False, True])
def test_main_records_summary_with_relative_work_dir(
        tmp_path, monkeypatch, capsys, separate_artifact_dir, keep):
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    wheel = tmp_path / "agenticcre.whl"
    wheel.write_bytes(b"test wheel bytes")
    monkeypatch.chdir(tmp_path)

    class FakeEnvBuilder:
        def __init__(self, **kwargs):
            assert kwargs == {"with_pip": True, "system_site_packages": False}

        def create(self, path):
            (path / "bin").mkdir(parents=True)
            (path / "bin" / "python").touch()
            (path / "bin" / "agenticcre").touch(mode=0o755)

    def fake_run(command, **kwargs):
        if command[0] == "file":
            return SimpleNamespace(returncode=0, stdout=b"ELF 64-bit")
        output = kwargs["stdout"]
        if output == subprocess.PIPE:
            assert kwargs["cwd"].resolve().parent == Path("/tmp").resolve()
            assert kwargs["stdin"] == subprocess.DEVNULL
            bin_dir = Path(kwargs["env"]["PATH"].split(":")[0])
            cli = str(bin_dir / "agenticcre")
            responses = {
                (cli, "--version"): "AgenticCRE v2.1\n",
                (cli, "--help"): "Usage: agenticcre [OPTIONS] COMMAND [ARGS]...\n",
                (cli,): "Welcome! Try agenticcre --help\n",
                (str(bin_dir / "python"), "-m", "agenticcre"): "Welcome! Try agenticcre --help\n",
            }
            return SimpleNamespace(returncode=0, stdout=responses[tuple(command)])
        if "list" in command:
            output.write('[{"name": "AgenticCRE", "version": "2.1"}]\n')
        elif "-c" in command:
            output.write('{"smoke": "passed"}\n')
        return SimpleNamespace(returncode=0, stdout=None)

    monkeypatch.setattr(HARNESS["venv"], "EnvBuilder", FakeEnvBuilder)
    monkeypatch.setattr(HARNESS["subprocess"], "run", fake_run)
    argv = [str(wheel), "--work-dir", "scratch"]
    if keep:
        argv.append("--keep")
    if separate_artifact_dir:
        argv.extend(["--artifact-dir", "artifacts"])
    monkeypatch.setattr("sys.argv", ["check_clean_install.py", *argv])

    HARNESS["main"]()

    output = capsys.readouterr().out
    summary_line = next(line for line in output.splitlines()
                        if line.startswith("Acceptance summary: "))
    artifact_root = Path(summary_line.removeprefix("Acceptance summary: ")).parent
    if separate_artifact_dir:
        assert artifact_root.parent == artifacts
        root = scratch / artifact_root.name
    else:
        assert artifact_root.parent == scratch
        assert artifact_root.name.endswith("-artifacts")
        root = scratch / artifact_root.name.removesuffix("-artifacts")
    assert root.exists() is keep
    assert (root / "venv").exists() is keep
    assert artifact_root.exists()
    assert not artifact_root.is_relative_to(root)
    summary = json.loads((artifact_root / "summary.json").read_text())
    assert summary["wheel"] == "agenticcre.whl"
    assert summary["driver_python"] == sys.version.split()[0]
    assert summary["driver_base_prefix"] == sys.base_prefix
    assert summary["installed_packages"] == [{"name": "AgenticCRE", "version": "2.1"}]
    assert summary["smoke"] == {"smoke": "passed"}
    for stage in ("upgrade-pip", "torch", "install-wheel", "pip-check",
                  "pip-list", "cli-help", "cli-version", "cli-welcome", "module-welcome",
                  "cli-fetch-list", "installed-smoke"):
        log = (artifact_root / f"{stage}.log").read_text()
        assert "COMMAND: " in log and "CWD: " in log
    for stage in ("cli-welcome", "module-welcome"):
        assert "Welcome!" in (artifact_root / f"{stage}.log").read_text()
    if keep:
        assert "Scratch:" in output
    else:
        assert "Scratch:" not in output
