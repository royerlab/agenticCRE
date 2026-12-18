"""Keep the welcome screen honest about the local CLI installation."""

import os
from pathlib import Path
import sys

import click
import pytest
from typer.testing import CliRunner

from agenticcre import __version__
from agenticcre.cli.main import app


def _invoke(*args):
    result = CliRunner().invoke(app, list(args), env={"NO_COLOR": "1", "COLUMNS": "200"})
    assert result.exit_code == 0, result.output
    return click.unstyle(result.output)


@pytest.fixture(autouse=True)
def clean_shell(monkeypatch):
    for var in ("AGENTICCRE_REPO_ROOT", "VIRTUAL_ENV", "FORCE_COLOR"):
        monkeypatch.delenv(var, raising=False)


def test_version_flag_stays_one_line_even_with_bad_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("VIRTUAL_ENV", str(tmp_path))
    monkeypatch.setenv("AGENTICCRE_REPO_ROOT", str(tmp_path))
    assert _invoke("--version").strip() == f"AgenticCRE v{__version__}"


def test_default_welcome_reports_scope_without_private_paths():
    welcome = _invoke()
    assert "base install" in welcome and "Local design" in welcome
    assert sys.executable not in welcome
    assert "missing" not in welcome.lower()


def test_version_identifies_interpreter_and_recordings():
    text = _invoke("version")
    assert sys.executable in text
    assert "2 of 2 recording files found" in text
    assert "VIRTUAL_ENV" not in text


def test_wrong_virtual_environment_reports_real_interpreter(tmp_path, monkeypatch):
    other = tmp_path / "Other [red] install"
    other.mkdir()
    monkeypatch.setenv("VIRTUAL_ENV", str(other))
    welcome = _invoke()
    assert "VIRTUAL_ENV" in welcome and "agenticcre version" in welcome
    assert str(other) not in welcome
    details = _invoke("version")
    assert str(other) in details and sys.executable in details


def test_symlink_to_current_environment_is_not_a_mismatch(tmp_path, monkeypatch):
    alias = tmp_path / "alias"
    alias.symlink_to(Path(sys.prefix), target_is_directory=True)
    monkeypatch.setenv("VIRTUAL_ENV", os.fspath(alias))
    assert "VIRTUAL_ENV" not in _invoke()


def test_missing_recording_reports_the_override_and_file(tmp_path, monkeypatch):
    root = tmp_path / "Test [folder]"
    recording = root / "data" / "demo" / "mhb" / "trajectory.csv"
    recording.parent.mkdir(parents=True)
    recording.write_text("fixture")
    monkeypatch.setenv("AGENTICCRE_REPO_ROOT", str(root))
    text = _invoke("version")
    assert "1 of 2 recording files found" in text
    assert "AGENTICCRE_REPO_ROOT" in text and str(root) in text
    assert "adaxial/trajectory.csv" in text
    welcome = _invoke()
    assert "missing" in welcome.lower() and "agenticcre version" in welcome
    assert str(root) not in welcome
