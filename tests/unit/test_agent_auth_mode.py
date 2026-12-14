"""The SDK overlay and run metadata agree on the selected credential."""

from pathlib import Path
from unittest.mock import patch

import pytest

from agenticcre.agent import AgenticCREAgent

pytestmark = pytest.mark.unit


@pytest.fixture(autouse=True)
def native_run(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_BASE_URL", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with patch("agenticcre.agent.get_stdio_mcp_configs", return_value={}), \
         patch("agenticcre.auth.resolve_claude_binary", return_value="/fake/claude"), \
         patch("agenticcre.auth.stored_login", return_value="claude.ai login") as probe:
        yield probe


def test_auto_withdraws_key_and_records_login(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sentinel")
    agent = AgenticCREAgent()
    with patch.object(agent, "_resolve_cli_version", return_value="test-cli"):
        assert "auth" not in agent._build_run_config()
        assert agent._build_options("goal").env["ANTHROPIC_API_KEY"] == ""
        assert agent._build_run_config()["auth"] == {
            "requested": "auto", "credential": "login", "source": "claude.ai login",
        }


def test_api_key_mode_leaves_key_inherited(monkeypatch, native_run):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sentinel")
    agent = AgenticCREAgent(auth_mode="api-key")
    assert "ANTHROPIC_API_KEY" not in agent._build_options("goal").env
    native_run.assert_not_called()


def test_no_key_needs_no_withdrawal(native_run):
    agent = AgenticCREAgent()
    assert "ANTHROPIC_API_KEY" not in agent._build_options("goal").env
    native_run.assert_called_once()


def test_bearer_overlay_outranks_stored_login_and_key(monkeypatch, native_run, capsys):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sentinel")
    agent = AgenticCREAgent(auth_token="fake-bearer")
    options = agent._build_options("goal")
    assert agent._auth_resolution.credential == "auth-token"
    assert agent._auth_resolution.source == "ANTHROPIC_AUTH_TOKEN"
    assert "claude.ai login" not in agent._auth_resolution.message
    assert "ANTHROPIC_API_KEY" not in options.env
    assert "fake-bearer" not in capsys.readouterr().err
    native_run.assert_not_called()


def test_quiet_agent_announces_once_per_instance_on_stderr(capsys):
    for _ in range(2):
        agent = AgenticCREAgent(verbose=False)
        agent._build_options("goal")
        agent._build_options("goal")
        captured = capsys.readouterr()
        assert captured.err == agent._auth_resolution.message + "\n"
        assert agent._auth_resolution.message not in captured.out


def test_probe_follows_the_pinned_cli_path(monkeypatch, native_run):
    """The harness pins a CLI with --cli-path; probe that one, not the bundle."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sentinel")
    agent = AgenticCREAgent(cli_path="/pinned/claude")
    with patch("agenticcre.auth.resolve_claude_binary", side_effect=lambda path=None: path or "/bundled/claude"):
        assert agent._build_options("goal").env["ANTHROPIC_API_KEY"] == ""
    native_run.assert_called_once_with("/pinned/claude")


def test_gateway_uses_existing_isolation_without_a_login_probe(monkeypatch, native_run):
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://gw.example")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sentinel")
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "sentinel")
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    agent = AgenticCREAgent(auth_mode="login")
    env = agent._build_options("goal").env
    assert env["ANTHROPIC_API_KEY"] == env["CLAUDE_CODE_OAUTH_TOKEN"] == ""
    config = Path(env["CLAUDE_CONFIG_DIR"])
    assert config.is_dir() and not any(config.iterdir())
    assert config != Path.home() / ".claude"
    assert agent._auth_resolution.credential == "gateway"
    assert not agent._auth_resolution.withdraw_api_key
    native_run.assert_not_called()


def test_agent_resolves_mode_at_construction(monkeypatch):
    monkeypatch.setenv("AGENTICCRE_AUTH", "api-key")
    assert AgenticCREAgent().auth_mode == "api-key"
    assert AgenticCREAgent(auth_mode="auto").auth_mode == "auto"
    with pytest.raises(ValueError, match="auto.*login.*api-key"):
        AgenticCREAgent(auth_mode="bogus")


@pytest.mark.asyncio
async def test_static_run_forwards_mode():
    with patch("agenticcre.agent.AgenticCREAgent.run_once", autospec=True) as run:
        await AgenticCREAgent.run("goal", auth_mode="login")
    assert run.await_args.args[0].auth_mode == "login"
