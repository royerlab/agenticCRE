"""Cheap checks for isolation boundaries of the opt-in full wheel smoke."""

from pathlib import Path
import runpy
import shutil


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
        assert outside.resolve().parent == Path("/tmp")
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
