"""Check the install route reported by the real Makefile (issue #690).

On a working uv install, doctor reported missing conda, a missing conda
environment and a failed import because it hard-coded conda for the import.
These isolated checkouts exercise both Python probes, conda precedence and
the non-fatal setup advice when neither route exists.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(shutil.which("make") is None, reason="make is required")
ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def doctor_env(tmp_path):
    shutil.copyfile(ROOT / "Makefile", tmp_path / "Makefile")
    (tmp_path / "bin").mkdir()
    return {
        "PATH": f"{tmp_path}/bin:/usr/bin:/bin:/usr/sbin:/sbin",
        "PYTHONPATH": os.environ.get("PYTHONPATH", str(ROOT / "src")),
        "ANTHROPIC_API_KEY": "placeholder",
    }


def run_doctor(checkout, env, *args):
    result = subprocess.run(
        ["make", "doctor", *args],
        cwd=checkout,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout


def write_script(path, body):
    path.write_text("#!/bin/sh\n" + body)
    path.chmod(0o755)


def make_venv(venv):
    (venv / "bin").mkdir(parents=True)
    (venv / "bin" / "python").symlink_to(sys.executable)
    # A lone interpreter symlink loses the parent venv's installed SDK.
    prefix = Path(sys.prefix)
    if (prefix / "pyvenv.cfg").is_file():
        (venv / "pyvenv.cfg").symlink_to(prefix / "pyvenv.cfg")
        (venv / "lib").symlink_to(prefix / "lib", target_is_directory=True)


def test_venv_route_passes(tmp_path, doctor_env):
    venv = tmp_path / ".venv"
    make_venv(venv)
    doctor_env["VIRTUAL_ENV"] = str(venv)

    output = run_doctor(tmp_path, doctor_env)
    assert f"install route : venv/uv ({venv})" in output, output
    assert "FAIL" not in output
    assert "MISSING" not in output
    assert "agenticcre    : PASS" in output
    assert "SDK CLI       : PASS" in output
    assert "conda         :" not in output
    assert "env '" not in output


def test_local_venv_without_activation(tmp_path, doctor_env):
    venv = tmp_path / ".venv"
    make_venv(venv)
    doctor_env.pop("ANTHROPIC_API_KEY")
    output = run_doctor(tmp_path, doctor_env)
    assert f"install route : venv/uv ({venv})" in output, output
    assert "agenticcre    : PASS" in output
    assert "FAIL" not in output
    assert "agenticcre auth status" in output


def test_venv_route_names_the_install_command_when_the_import_fails(tmp_path, doctor_env):
    venv = tmp_path / ".venv"
    (venv / "bin").mkdir(parents=True)
    write_script(venv / "bin" / "python", "exit 1\n")
    output = run_doctor(tmp_path, doctor_env)
    expected = "agenticcre    : FAIL  → activate the venv and run uv pip install -e '.[dev,ledidi]'"
    assert expected in output, output


def test_active_venv_overrides_local_directory(tmp_path, doctor_env):
    (tmp_path / ".venv").mkdir()
    venv = tmp_path / "active venv"
    make_venv(venv)
    doctor_env["VIRTUAL_ENV"] = str(venv)
    output = run_doctor(tmp_path, doctor_env)
    assert f"install route : venv/uv ({venv})" in output, output
    assert "agenticcre    : PASS" in output


def test_conda_route_takes_precedence(tmp_path, doctor_env):
    bin_dir = tmp_path / "bin"
    write_script(
        bin_dir / "conda",
        """case "$1" in
    --version) echo "conda 25.1" ;;
    env) [ "$2" = list ] && echo "test-env  /fake/test-env" ;;
    run)
        [ "$2 $3 $4" = "--no-capture-output -n test-env" ] || exit 1
        shift 4
        export IN_TEST_ENV=1
        exec "$@" ;;
    *) exit 1 ;;
esac
""",
    )
    doctor_env["TEST_PYTHON"] = sys.executable
    write_script(bin_dir / "python", '[ "$IN_TEST_ENV" = 1 ] && exec "$TEST_PYTHON" "$@"\n')
    doctor_env["VIRTUAL_ENV"] = str(tmp_path / "other-venv")

    output = run_doctor(tmp_path, doctor_env, "ENV=test-env")
    assert "install route : conda (env 'test-env')" in output, output
    assert "conda         : PASS" in output
    assert "env 'test-env'   : PASS" in output
    assert "agenticcre    : PASS" in output
    assert "SDK CLI       : PASS" in output


@pytest.fixture
def bare_env(tmp_path, doctor_env):
    # System Python would make a missing interpreter impossible to test on some hosts.
    bin_dir = tmp_path / "bin"
    (bin_dir / "make").symlink_to(shutil.which("make"))
    doctor_env["PATH"] = str(bin_dir)
    return doctor_env


def test_no_route_never_aborts(tmp_path, bare_env):
    output = run_doctor(tmp_path, bare_env)
    assert "install route : none detected" in output, output
    assert "module load anaconda && make env-hpc" in output
    assert "uv venv" in output
    assert "uv pip install -e '.[dev,ledidi]'" in output
    assert "conda         :" not in output
    assert "env 'agenticcre-local'   :" not in output


def test_no_route_falls_back_to_python3(tmp_path, bare_env):
    bare_env["TEST_PYTHON"] = sys.executable
    write_script(tmp_path / "bin" / "python3", 'exec "$TEST_PYTHON" "$@"\n')
    output = run_doctor(tmp_path, bare_env)
    assert "install route : none detected" in output, output
    assert "agenticcre    : PASS" in output
    assert "SDK CLI       : PASS" in output
