"""Credential selection uses only local CLI status and credential source names."""

import json
import os
import subprocess
import sys
from dataclasses import asdict
from unittest.mock import patch

import pytest

# Import the agent module before any test patches ``sys.platform``.
# Under that patch the first import that consults ``sysconfig`` fails on
# Linux with ModuleNotFoundError: _sysconfigdata__darwin_x86_64-linux-gnu,
# which looks like a regression in the branch under test. ``cli/auth.py``
# imports ``agenticcre.agent`` lazily, so the patch can cover it.
import agenticcre.agent  # noqa: F401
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
        [_BINARY, "--setting-sources", "", "auth", "status", "--json"], env={}, timeout=4, capture_output=True, text=True, check=False,
    )
    assert asdict(status) == {"logged_in": True, "auth_method": "claude.ai", "api_key_source": None}


def test_probe_argument_list_is_a_literal():
    """The option goes before `auth`; the `status` subcommand rejects it (issue #738)."""
    assert auth.RUN_SETTING_SOURCES == ()
    assert auth.cli_setting_sources_args() == ["--setting-sources", ""]


def test_probe_and_run_load_the_same_settings_sources():
    """Both sides must name no source. The run's value comes from the real options builder."""
    from claude_agent_sdk._internal.transport.subprocess_cli import SubprocessCLITransport

    from agenticcre.agent import AgenticCREAgent

    options = AgenticCREAgent(verbose=False)._build_options("design")
    options.cli_path = _BINARY
    command = SubprocessCLITransport(prompt="design", options=options)._build_command()
    # SDK 0.1.x writes "--setting-sources" then "" and SDK 0.2.x writes "--setting-sources=".
    if "--setting-sources" in command:
        run_value = command[command.index("--setting-sources") + 1]
    else:
        run_value = next(a for a in command if a.startswith("--setting-sources="))[len("--setting-sources="):]
    assert run_value == ""

    completed = subprocess.CompletedProcess([], 0, json.dumps({"loggedIn": False, "authMethod": "none"}))
    with patch("subprocess.run", return_value=completed) as run:
        auth.probe_cli_auth(_BINARY)
    probe_command = run.call_args.args[0]
    assert probe_command[probe_command.index("--setting-sources") + 1] == run_value
    assert probe_command.index("--setting-sources") < probe_command.index("auth")


# Measured on CLI 2.1.352: the binary writes this on stderr and nothing on stdout.
UNKNOWN_OPTION_STDERR = "error: unknown option '--setting-sources'\n"


def test_probe_asks_again_when_the_binary_rejects_the_option():
    """An older binary than the pin must not be reported as having no credential."""
    refused = subprocess.CompletedProcess([], 1, "", UNKNOWN_OPTION_STDERR)
    accepted = subprocess.CompletedProcess(
        [], 0, json.dumps({"loggedIn": True, "authMethod": "claude.ai login"}), "")
    with patch("subprocess.run", side_effect=[refused, accepted]) as run:
        status = auth.probe_cli_auth(_BINARY)
    assert status == auth.CliAuthStatus(True, "claude.ai login", None)
    assert run.call_count == 2
    first, second = run.call_args_list[0].args[0], run.call_args_list[1].args[0]
    assert "--setting-sources" in first
    assert "--setting-sources" not in second
    assert second == [_BINARY, "auth", "status", "--json"]


def test_probe_does_not_ask_again_when_the_binary_accepts_the_option():
    """One call is enough when the option works, so no run pays for two."""
    accepted = subprocess.CompletedProcess(
        [], 0, json.dumps({"loggedIn": True, "authMethod": "claude.ai login"}), "")
    with patch("subprocess.run", return_value=accepted) as run:
        auth.probe_cli_auth(_BINARY)
    assert run.call_count == 1


def test_probe_does_not_ask_again_for_an_unrelated_empty_answer():
    """An empty answer with no rejection message stays an empty answer."""
    empty = subprocess.CompletedProcess([], 1, "", "could not read the credential store\n")
    with patch("subprocess.run", return_value=empty) as run:
        assert auth.probe_cli_auth(_BINARY) is None
    assert run.call_count == 1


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
        assert auth.stored_login(_BINARY) == auth.CLAUDE_AI_LOGIN
        assert auth.stored_login(_BINARY) == auth.CLAUDE_AI_LOGIN
        assert run.call_count == 1
        env = run.call_args.kwargs["env"]
        assert all(name not in env for name in names)
        assert all(name in os.environ for name in names)
        assert env["CLAUDE_CONFIG_DIR"] == "first"
        monkeypatch.setenv("CLAUDE_CONFIG_DIR", "second")
        assert auth.stored_login(_BINARY) == auth.CLAUDE_AI_LOGIN
        assert auth.stored_login("/other/claude") == auth.CLAUDE_AI_LOGIN
        assert run.call_count == 3


@pytest.mark.parametrize("source", ["/login managed key", "/login MANAGED KEY"])
def test_console_managed_key_is_a_stored_login(source):
    with patch("agenticcre.auth.probe_cli_auth", return_value=auth.CliAuthStatus(True, "api_key", source)):
        assert auth.stored_login(_BINARY) == auth.CONSOLE_LOGIN


@pytest.mark.parametrize("method, source", [
    ("api_key", "ANTHROPIC_API_KEY"), ("api_key", None), ("oauth_token", "/login managed key"),
])
def test_key_source_alone_does_not_establish_a_login(method, source):
    with patch("agenticcre.auth.probe_cli_auth", return_value=auth.CliAuthStatus(True, method, source)):
        assert auth.stored_login(_BINARY) is None


def test_negative_probe_is_cached_too():
    with patch("agenticcre.auth.probe_cli_auth", return_value=None) as probe:
        assert auth.stored_login(_BINARY) is None
        assert auth.stored_login(_BINARY) is None
        probe.assert_called_once()


@pytest.mark.parametrize("mode, gateway, login, key, credential, source, withdraw", [
    ("auto", False, "claude.ai login", True, "login", "claude.ai login", True),
    ("auto", False, "claude.ai login", False, "login", "claude.ai login", False),
    ("auto", False, "Claude Console login", True, "login", "Claude Console login", True),
    ("auto", False, None, True, "api-key", "ANTHROPIC_API_KEY", False),
    ("auto", False, None, False, "none", None, False),
    ("login", False, "claude.ai login", True, "login", "claude.ai login", True),
    ("login", False, "claude.ai login", False, "login", "claude.ai login", False),
    ("login", False, "Claude Console login", False, "login", "Claude Console login", False),
    ("api-key", False, "claude.ai login", True, "api-key", "ANTHROPIC_API_KEY", False),
    ("auto", True, "claude.ai login", True, "gateway", "gateway", False),
    ("login", True, None, False, "gateway", "gateway", False),
])
def test_resolution_and_message(mode, gateway, login, key, credential, source, withdraw):
    # USER keeps the no-credential case on the ordinary message on every platform.
    env = {
        "ANTHROPIC_API_KEY": _SENTINEL if key else "  ",
        "ANTHROPIC_AUTH_TOKEN": _SENTINEL if gateway else " ",
        "USER": "someone",
    }
    with patch("agenticcre.auth.stored_login", return_value=login) as probe:
        result = auth.resolve_auth(mode, gateway_configured=gateway, env=env, binary=_BINARY)
    if gateway or mode == "api-key":
        probe.assert_not_called()
    else:
        probe.assert_called_once_with(_BINARY)
    assert result.source == source
    assert result.withdraw_api_key is withdraw
    assert auth.auth_metadata(result) == {"requested": mode, "credential": credential, "source": source or ""}
    assert result.message.splitlines() == [result.message]
    assert _SENTINEL not in result.message
    assert "masked" not in result.message.lower()
    expected = {
        "login": [f"This run bills your {login}", "--auth api-key"],
        "api-key": ["ANTHROPIC_API_KEY", "agenticcre auth login", "subscription"],
        "gateway": ["configured gateway", "Anthropic credentials are withdrawn from the Claude CLI process for this run."],
        "none": ["No credential", "agenticcre auth login", "ANTHROPIC_API_KEY"],
    }
    assert all(fragment in result.message for fragment in expected[credential])
    if withdraw:
        assert "ANTHROPIC_API_KEY is set; this run withdraws it from the Claude CLI process." in result.message
        assert result.message.endswith("Use --auth api-key to bill it instead.")
    elif credential == "login":
        assert result.message.endswith("For metered billing, set ANTHROPIC_API_KEY and pass --auth api-key.")
    if source == "Claude Console login":
        assert "the managed key stored by agenticcre auth login --console" in result.message


@pytest.mark.parametrize("var", ["ANTHROPIC_AUTH_TOKEN", "CLAUDE_CODE_OAUTH_TOKEN"])
def test_token_outranks_login_and_key_without_probing(var):
    env = {"ANTHROPIC_API_KEY": _SENTINEL, "ANTHROPIC_AUTH_TOKEN": " ", "CLAUDE_CODE_OAUTH_TOKEN": _SENTINEL}
    env[var] = _SENTINEL
    with patch("agenticcre.auth.stored_login") as probe:
        result = auth.resolve_auth("auto", gateway_configured=False, env=env, binary=_BINARY)
    probe.assert_not_called()
    assert result.credential == "auth-token"
    assert result.source == var
    assert not result.withdraw_api_key
    assert result.message == (
        f"This run bills the bearer token in {var}, not a stored login and not ANTHROPIC_API_KEY. "
        f"Unset {var} to run on a stored login."
    )
    assert "claude.ai" not in result.message
    assert "masked" not in result.message.lower()
    assert _SENTINEL not in result.message
    assert result.message.splitlines() == [result.message]


@pytest.mark.parametrize("var", ["ANTHROPIC_AUTH_TOKEN", "CLAUDE_CODE_OAUTH_TOKEN"])
@pytest.mark.parametrize("mode, target", [("login", "a stored login"), ("api-key", "ANTHROPIC_API_KEY")])
def test_token_blocks_explicit_credentials_before_probe(var, mode, target):
    with patch("agenticcre.auth.stored_login") as probe, pytest.raises(auth.AuthResolutionError) as exc:
        auth.resolve_auth(mode, gateway_configured=False, env={var: _SENTINEL, "ANTHROPIC_API_KEY": _SENTINEL},
                          binary=_BINARY)
    probe.assert_not_called()
    assert f"{var} outranks {target}" in str(exc.value)
    assert f"authMethod=oauth_token. Unset {var}" in str(exc.value)
    if mode == "login":
        assert str(exc.value).endswith("(or drop --auth-token) to run on the login.")
    else:
        assert str(exc.value).endswith("to bill the key.")
    assert _SENTINEL not in str(exc.value)


@pytest.mark.parametrize("mode, gateway, key, expected", [
    ("api-key", False, "  ", "export ANTHROPIC_API_KEY"),
    ("login", False, _SENTINEL, "agenticcre auth login"),
    ("api-key", True, _SENTINEL, "gateway run cannot bill ANTHROPIC_API_KEY"),
])
def test_unavailable_explicit_credential_raises(mode, gateway, key, expected):
    with patch("agenticcre.auth.stored_login", return_value=None) as probe:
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


def _no_credential_env(user):
    """Build an environment that resolves to no credential."""
    env = {"ANTHROPIC_API_KEY": " ", "ANTHROPIC_AUTH_TOKEN": " ", "CLAUDE_CODE_OAUTH_TOKEN": " "}
    if user is not None:
        env["USER"] = user
    return env


def _resolve_without_credentials(monkeypatch, platform, user):
    monkeypatch.setattr(sys, "platform", platform)
    with patch("agenticcre.auth.stored_login", return_value=None):
        return auth.resolve_auth(
            "auto", gateway_configured=False, env=_no_credential_env(user), binary=_BINARY,
        )


@pytest.mark.parametrize("user", [None, "  "])
def test_macos_without_user_names_the_variable(monkeypatch, user):
    """On macOS the bundled CLI reads the login by USER, so a login cannot help (issue #752)."""
    result = _resolve_without_credentials(monkeypatch, "darwin", user)
    assert result.message == (
        "No credential was found, and USER is unset. "
        "On macOS the bundled Claude CLI reads the stored login by USER. "
        "Set USER to your account name. "
        "Then run the command again."
    )
    assert "agenticcre auth login" not in result.message
    assert result.credential == "none"
    assert result.source is None
    assert result.message.splitlines() == [result.message]


def _resolve_login_mode(monkeypatch, platform, user):
    """Resolve with --auth login, which raises when no login is stored."""
    monkeypatch.setattr(sys, "platform", platform)
    with patch("agenticcre.auth.stored_login", return_value=None):
        return auth.resolve_auth(
            "login", gateway_configured=False, env=_no_credential_env(user), binary=_BINARY,
        )


@pytest.mark.parametrize("user", [None, "  "])
def test_login_mode_on_macos_without_user_names_the_variable(monkeypatch, user):
    """`--auth login` is the batch route of the README, so it needs the same message."""
    with pytest.raises(auth.AuthResolutionError) as caught:
        _resolve_login_mode(monkeypatch, "darwin", user)
    assert str(caught.value) == (
        "No stored login was found, and USER is unset. "
        "On macOS the bundled Claude CLI reads the stored login by USER. "
        "Set USER to your account name. "
        "Then run the command again."
    )
    assert "agenticcre auth login" not in str(caught.value)


@pytest.mark.parametrize("platform, user", [("darwin", "someone"), ("linux", None), ("linux", "someone")])
def test_login_mode_elsewhere_keeps_the_sign_in_advice(monkeypatch, platform, user):
    with pytest.raises(auth.AuthResolutionError) as caught:
        _resolve_login_mode(monkeypatch, platform, user)
    assert str(caught.value) == (
        "No claude.ai or Claude Console login found. Run agenticcre auth login to sign in."
    )


@pytest.mark.parametrize("platform, user", [("darwin", "someone"), ("linux", None), ("linux", "someone")])
def test_other_platforms_keep_the_login_advice(monkeypatch, platform, user):
    result = _resolve_without_credentials(monkeypatch, platform, user)
    assert result.message == "No credential was found. Run agenticcre auth login or set ANTHROPIC_API_KEY."
    assert result.credential == "none"


def test_login_mode_with_a_key_set_does_not_claim_no_credential(monkeypatch):
    """``--auth login`` is reached with ``ANTHROPIC_API_KEY`` exported.

    ``if mode == "login"`` runs before the ``key_set`` return, so an exported
    key does not stop it. The README recommends ``--auth login`` for batch
    work and this repository's SLURM scripts export the key, so the two meet.
    A key is a credential; saying none was found states something false about
    the caller's environment.
    """
    monkeypatch.setattr(sys, "platform", "darwin")
    env = {"ANTHROPIC_API_KEY": "sk-ant-exported-by-a-slurm-script"}

    with patch("agenticcre.auth.stored_login", return_value=None):
        with pytest.raises(auth.AuthResolutionError) as caught:
            auth.resolve_auth(
                "login", gateway_configured=False, env=env, binary=_BINARY,
            )

    message = str(caught.value)
    assert message.startswith("No stored login was found, and USER is unset.")
    assert "No credential was found" not in message
    # The rest of the advice is the same as the no-credential route's.
    assert "On macOS the bundled Claude CLI reads the stored login by USER." in message
    assert "Set USER to your account name." in message
    assert "Then run the command again." in message


def test_the_same_environment_one_flag_apart_does_not_contradict_itself(monkeypatch):
    """``--auth auto`` with that key reports billing. ``--auth login`` must agree."""
    monkeypatch.setattr(sys, "platform", "darwin")
    env = {"ANTHROPIC_API_KEY": "sk-ant-exported-by-a-slurm-script"}

    with patch("agenticcre.auth.stored_login", return_value=None):
        auto = auth.resolve_auth(
            "auto", gateway_configured=False, env=env, binary=_BINARY,
        )
        with pytest.raises(auth.AuthResolutionError) as caught:
            auth.resolve_auth(
                "login", gateway_configured=False, env=env, binary=_BINARY,
            )

    assert auto.credential == "api-key"
    assert "This run bills ANTHROPIC_API_KEY" in auto.message
    assert "No credential was found" not in str(caught.value)
