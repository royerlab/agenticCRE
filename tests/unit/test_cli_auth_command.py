"""The auth commands inspect the local CLI or hand it the interactive terminal."""

import json
import re
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest
from typer.testing import CliRunner

# Import the agent module before any test patches ``sys.platform``.
# Under that patch the first import that consults ``sysconfig`` fails on
# Linux with ModuleNotFoundError: _sysconfigdata__darwin_x86_64-linux-gnu,
# which looks like a regression in the branch under test. ``cli/auth.py``
# imports ``agenticcre.agent`` lazily, so the patch can cover it.
import agenticcre.agent  # noqa: F401
from agenticcre.auth import CliAuthStatus
from agenticcre.cli.main import app

pytestmark = pytest.mark.unit

runner = CliRunner()
_BINARY = "/fake/claude"
_SENTINEL = "sentinel-must-not-appear"


@pytest.fixture(autouse=True)
def binary(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_BASE_URL", raising=False)
    with patch("agenticcre.cli.auth.resolve_claude_binary", return_value=_BINARY) as resolve:
        yield resolve


def test_status_reports_key_by_name(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", _SENTINEL)
    with patch("agenticcre.auth.probe_cli_auth", return_value=CliAuthStatus(False, "none", None)) as probe:
        result = runner.invoke(app, ["auth", "status"])
    assert result.exit_code == 0
    assert _BINARY in result.output
    assert "bills ANTHROPIC_API_KEY" in result.output
    assert _SENTINEL not in result.output
    probe.assert_called_once()


def test_status_distinguishes_bare_cli_and_hides_personal_data(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", _SENTINEL)
    login = {
        "loggedIn": True, "authMethod": "claude.ai", "email": "private@example.invalid",
        "orgName": "private-org", "orgId": "private-id", "subscriptionType": "enterprise",
    }
    bare = {"loggedIn": True, "authMethod": "api_key", "apiKeySource": "ANTHROPIC_API_KEY"}
    with patch("subprocess.run", side_effect=[
        subprocess.CompletedProcess([], 0, json.dumps(payload)) for payload in (login, bare)
    ]) as run:
        result = runner.invoke(app, ["auth", "status"])
    assert result.exit_code == 0
    assert "claude.ai login" in result.output
    assert "ANTHROPIC_API_KEY is set; this run withdraws it from the Claude CLI process." in result.output
    assert "this run withdraws that variable from its process." in result.output
    assert "authMethod=api_key from ANTHROPIC_API_KEY" in result.output
    assert run.call_count == 2
    # The first call reports what the run sees. The second reports the bare CLI.
    assert [call.args[0] for call in run.call_args_list] == [
        [_BINARY, "--setting-sources", "", "auth", "status", "--json"],
        [_BINARY, "auth", "status", "--json"],
    ]
    assert "ANTHROPIC_API_KEY" not in run.call_args_list[0].kwargs["env"]
    assert run.call_args_list[1].kwargs["env"] is None
    for private in (_SENTINEL, "private@example.invalid", "private-org", "private-id", "enterprise"):
        assert private not in result.output


def test_status_accepts_console_login_without_exported_key():
    payload = {"loggedIn": True, "authMethod": "api_key", "apiKeySource": "/login managed key"}
    with patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0, json.dumps(payload))) as run:
        result = runner.invoke(app, ["auth", "status"])
    assert result.exit_code == 0
    assert "This run bills your Claude Console login" in result.output
    assert "agenticcre auth login --console" in result.output
    run.assert_called_once()


def test_status_without_credentials():
    with patch("agenticcre.auth.probe_cli_auth", return_value=CliAuthStatus(False, "none", None)):
        result = runner.invoke(app, ["auth", "status"])
    assert result.exit_code == 1
    assert "No credential" in result.output and "agenticcre auth login" in result.output


@pytest.mark.parametrize("script, binary, failure", [
    ("cre-designbench/submit_bench.slurm", "", 78),
    ("harness-comparison/submit_task.slurm", _BINARY, 78),
    ("m6_canonical/submit_m6.sh", "", 2),
])
def test_batch_credential_check_uses_status(script, binary, failure):
    # Run just the check with a stubbed status command, never the workload.
    text = (Path(__file__).resolve().parents[2] / "scripts" / script).read_text()
    gate = re.search(r"^if ! .*python -m agenticcre\.cli auth status; then\n(?: .*\n)+fi$", text, re.M)
    assert gate
    stub = 'python() { echo "$* ${AGENTICCRE_CLAUDE_BIN:-}"; return "$STATUS"; }\n'
    for status in (0, 1):
        result = subprocess.run(
            ["bash", "-eu", "-c", stub + gate.group()], env={"CLI_PATH": _BINARY, "STATUS": str(status)},
            capture_output=True, text=True,
        )
        assert result.stdout == f"-m agenticcre.cli auth status {binary}\n"
        assert result.returncode == (failure if status else 0)
        if status:
            assert "agenticcre auth login" in result.stderr and "ANTHROPIC_API_KEY" in result.stderr


def test_status_uses_actual_bare_cli_method(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", _SENTINEL)
    with patch("agenticcre.auth.stored_login", return_value="claude.ai login"), \
         patch("agenticcre.cli.auth.probe_cli_auth", return_value=CliAuthStatus(True, "oauth_token", None)):
        result = runner.invoke(app, ["auth", "status"])
    assert result.exit_code == 0
    assert "authMethod=oauth_token" in result.output
    assert "authMethod=api_key" not in result.output
    assert _SENTINEL not in result.output


def test_status_fails_for_missing_explicit_credential(monkeypatch):
    monkeypatch.setenv("AGENTICCRE_AUTH", "api-key")
    with patch("subprocess.run") as run:
        result = runner.invoke(app, ["auth", "status"])
    assert result.exit_code == 1
    assert "ANTHROPIC_API_KEY" in result.output
    run.assert_not_called()


def test_status_redacts_gateway_and_skips_probes(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_BASE_URL", f"https://user:{_SENTINEL}@gw.example/v1?token={_SENTINEL}")
    with patch("subprocess.run") as run:
        result = runner.invoke(app, ["auth", "status"])
    assert result.exit_code == 0
    assert "https://gw.example/v1" in result.output
    assert _SENTINEL not in result.output and "user:" not in result.output
    assert "configured gateway" in result.output
    run.assert_not_called()


@pytest.mark.parametrize("flags", [[], ["--console"], ["--claudeai", "--sso", "--email", "test@example.invalid"]])
def test_login_inherits_terminal_and_propagates_exit_code(flags):
    with patch("subprocess.run", return_value=subprocess.CompletedProcess([], 7)) as run:
        result = runner.invoke(app, ["auth", "login", *flags])
    assert result.exit_code == 7
    run.assert_called_once_with([_BINARY, "auth", "login", *flags], check=False)


def test_login_rejects_conflicting_flags():
    with patch("subprocess.run") as run:
        result = runner.invoke(app, ["auth", "login", "--console", "--claudeai"])
    assert result.exit_code == 2
    run.assert_not_called()


@pytest.mark.parametrize("command", ["status", "login"])
def test_missing_binary(binary, command):
    binary.return_value = None
    with patch("subprocess.run") as run:
        result = runner.invoke(app, ["auth", command])
    assert result.exit_code == 1
    assert "AGENTICCRE_CLAUDE_BIN" in result.output
    run.assert_not_called()


@pytest.mark.parametrize("command", ["status", "login"])
def test_unusable_binary_override_names_the_cause(binary, command):
    binary.side_effect = FileNotFoundError("AGENTICCRE_CLAUDE_BIN must name an executable file")
    with patch("subprocess.run") as run:
        result = runner.invoke(app, ["auth", command])
    assert result.exit_code == 1
    assert "must name an executable file" in result.output
    run.assert_not_called()


def test_status_on_macos_without_user_keeps_exit_1(monkeypatch):
    """The advice changes; the exit code does not (issue #752)."""
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.delenv("USER", raising=False)
    with patch("agenticcre.auth.probe_cli_auth", return_value=CliAuthStatus(False, "none", None)):
        result = runner.invoke(app, ["auth", "status"])
    assert result.exit_code == 1
    assert "No credential was found, and USER is unset." in result.output
    assert "On macOS the bundled Claude CLI reads the stored login by USER." in result.output
    assert "Set USER to your account name." in result.output
    assert "Then run the command again." in result.output
    assert "agenticcre auth login" not in result.output
