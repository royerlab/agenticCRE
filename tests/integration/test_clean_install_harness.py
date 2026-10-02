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
