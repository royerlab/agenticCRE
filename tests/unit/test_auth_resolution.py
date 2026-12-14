"""Credential selection uses only local CLI status and credential source names."""

import json
import os
import subprocess
from dataclasses import asdict
from unittest.mock import patch

import pytest

from agenticcre import auth

pytestmark = pytest.mark.unit

_BINARY = "/fake/claude"
_SENTINEL = "sentinel-must-stay-out-of-messages"


def test_binary_selection_prefers_explicit_then_override_then_bundle(tmp_path, monkeypatch):
    import claude_agent_sdk

    monkeypatch.setattr(claude_agent_sdk, "__file__", str(tmp_path / "__init__.py"))
    assert auth.resolve_claude_binary() is None
    bundle = tmp_path / "_bundled" / ("claude.exe" if os.name == "nt" else "claude")
    bundle.parent.mkdir()
    bundle.touch()
    assert auth.resolve_claude_binary() == str(bundle)
    override = tmp_path / "override"
    override.touch(mode=0o700)
    monkeypatch.setenv("AGENTICCRE_CLAUDE_BIN", str(override))
    assert auth.resolve_claude_binary() == str(override)
    assert auth.resolve_claude_binary(_BINARY) == _BINARY


def test_probe_keeps_only_auth_fields():
    payload = {
        "loggedIn": True, "authMethod": "claude.ai", "apiProvider": "firstParty",
        "email": "private@example.invalid", "orgName": "private-org",
        "orgId": "private-id", "subscriptionType": "enterprise",
    }
    with patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0, json.dumps(payload))) as run:
        status = auth.probe_cli_auth(_BINARY, env={}, timeout=4)

    run.assert_called_once_with(
        [_BINARY, "auth", "status", "--json"], env={}, timeout=4, capture_output=True, text=True, check=False,
    )
    assert asdict(status) == {"logged_in": True, "auth_method": "claude.ai", "api_key_source": None}


def test_probe_parses_exit_one():
    completed = subprocess.CompletedProcess([], 1, '{"loggedIn":false,"authMethod":"none","apiProvider":"firstParty"}')
    with patch("subprocess.run", return_value=completed):
        assert auth.probe_cli_auth(_BINARY) == auth.CliAuthStatus(False, "none", None)


@pytest.mark.parametrize("failure", [subprocess.TimeoutExpired("claude", 15), OSError()])
def test_probe_returns_none_on_subprocess_error(failure):
    with patch("subprocess.run", side_effect=failure):
        assert auth.probe_cli_auth(_BINARY) is None


@pytest.mark.parametrize("output", ["not json", "null", "[]"])
def test_probe_returns_none_on_invalid_output(output):
    with patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0, output)):
        assert auth.probe_cli_auth(_BINARY) is None


def test_login_probe_strips_overrides_and_caches_per_binary_and_config(monkeypatch):
    names = ("ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL")
    for name in names:
        monkeypatch.setenv(name, _SENTINEL)
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", "first")
    completed = subprocess.CompletedProcess([], 0, '{"loggedIn":true,"authMethod":"claude.ai"}')
    with patch("subprocess.run", return_value=completed) as run:
        assert auth.login_available(_BINARY)
        assert auth.login_available(_BINARY)
        assert run.call_count == 1
        env = run.call_args.kwargs["env"]
        assert all(name not in env for name in names)
        assert all(name in os.environ for name in names)
        assert env["CLAUDE_CONFIG_DIR"] == "first"
        monkeypatch.setenv("CLAUDE_CONFIG_DIR", "second")
        assert auth.login_available(_BINARY)
        assert auth.login_available("/other/claude")
        assert run.call_count == 3


def test_negative_probe_is_cached_too():
    with patch("agenticcre.auth.probe_cli_auth", return_value=None) as probe:
        assert not auth.login_available(_BINARY)
        assert not auth.login_available(_BINARY)
        probe.assert_called_once()


@pytest.mark.parametrize("mode, gateway, login, key, credential, source, masked", [
    ("auto", False, True, True, "login", "claude.ai login", True),
    ("auto", False, True, False, "login", "claude.ai login", False),
    ("auto", False, False, True, "api-key", "ANTHROPIC_API_KEY", False),
    ("auto", False, False, False, "none", None, False),
    ("login", False, True, True, "login", "claude.ai login", True),
    ("login", False, True, False, "login", "claude.ai login", False),
    ("api-key", False, True, True, "api-key", "ANTHROPIC_API_KEY", False),
    ("auto", True, True, True, "gateway", "gateway", False),
    ("login", True, False, False, "gateway", "gateway", False),
])
def test_resolution_and_message(mode, gateway, login, key, credential, source, masked):
    env = {"ANTHROPIC_API_KEY": _SENTINEL if key else "  ", "ANTHROPIC_AUTH_TOKEN": _SENTINEL}
    with patch("agenticcre.auth.login_available", return_value=login) as probe:
        result = auth.resolve_auth(mode, gateway_configured=gateway, env=env, binary=_BINARY)
    if gateway or mode == "api-key":
        probe.assert_not_called()
    else:
        probe.assert_called_once_with(_BINARY)
    assert result.source == source
    assert result.mask_api_key is masked
    assert auth.auth_metadata(result) == {"requested": mode, "credential": credential, "source": source or ""}
    assert result.message.splitlines() == [result.message]
    assert _SENTINEL not in result.message
    expected = {
        "login": ["claude.ai login", "--auth api-key"],
        "api-key": ["ANTHROPIC_API_KEY", "agenticcre auth login", "subscription"],
        "gateway": ["configured gateway", "masked"],
        "none": ["No credential", "agenticcre auth login", "ANTHROPIC_API_KEY"],
    }
    assert all(fragment in result.message for fragment in expected[credential])
    if masked:
        assert "ANTHROPIC_API_KEY" in result.message and "masked" in result.message


@pytest.mark.parametrize("mode, gateway, key, expected", [
    ("api-key", False, "  ", "export ANTHROPIC_API_KEY"),
    ("login", False, _SENTINEL, "agenticcre auth login"),
    ("api-key", True, _SENTINEL, "gateway run cannot bill ANTHROPIC_API_KEY"),
])
def test_unavailable_explicit_credential_raises(mode, gateway, key, expected):
    with patch("agenticcre.auth.login_available", return_value=False) as probe:
        with pytest.raises(auth.AuthResolutionError, match=expected) as exc:
            auth.resolve_auth(mode, gateway_configured=gateway, env={"ANTHROPIC_API_KEY": key}, binary=_BINARY)
    assert _SENTINEL not in str(exc.value)
    if mode == "api-key":
        probe.assert_not_called()


def test_resolve_mode_precedence_and_validation():
    env = {"AGENTICCRE_AUTH": "api-key"}
    assert auth.resolve_mode("login", env) == "login"
    assert auth.resolve_mode(None, env) == "api-key"
    assert auth.resolve_mode(None, {}) == "auto"
    with pytest.raises(ValueError, match="auto.*login.*api-key"):
        auth.resolve_mode("bogus", env)
