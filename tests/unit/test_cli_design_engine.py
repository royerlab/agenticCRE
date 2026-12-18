"""Unit tests for the `agenticcre design --engine sdk|legacy` routing.

These assert which orchestration engine each branch of the `design` command
uses, without running a real agent (everything is mocked):

  - engine="sdk" (default) -> SDK-native AgenticCREAgent (role agents + MCP
    servers + eval-gradable session logs). UI branch via StreamingUI; --no-ui
    branch via AgenticCREAgent.run(...).
  - engine="legacy" -> custom-loop AgenticCREClient (UI via CLIOrchestrator).
  - --dry-run and --demo ignore --engine.

Background: prior to this, `agenticcre design` ran the legacy AgenticCREClient
in every mode and produced ZERO eval-gradable artifacts.
"""

import re
from unittest.mock import patch, AsyncMock, MagicMock

import pytest
from typer.testing import CliRunner

from agenticcre.cli import main as cli_main

pytestmark = pytest.mark.unit

runner = CliRunner()


@pytest.fixture(autouse=True)
def _ready_for_mocked_engine(monkeypatch):
    """Engine dispatch tests run independently of the local optional packages."""
    monkeypatch.setattr(cli_main, "_optimizer_summary", lambda *args: ("Mock runtime", None, None))

_ANSI = re.compile(r"\x1b\[[0-9;]*m")


def _plain(output: str) -> str:
    """CliRunner output with ANSI styling and rich's line wrapping removed.

    Typer forces a colour terminal when GITHUB_ACTIONS is set, and rich's option
    highlighter splits "--base-url" into separately-styled fragments, so a literal
    substring search finds nothing in CI while passing locally. Rich also wraps the
    error panel at 80 columns, which can split a phrase across lines.
    """
    return " ".join(_ANSI.sub("", output).replace("│", " ").split())


class _StubResult:
    """Minimal DesignResult stand-in for _save_results + .summary()."""

    designed_sequence = "ATCG"
    sequence_provenance = "tool"
    target_celltype = "muscle"
    timepoint = "16hpf"
    scores = {"specificity": 0.7}
    status = "completed"
    success = True
    metadata = {}

    def summary(self):
        return "stub summary"

    def to_fasta(self):
        return f">{self.target_celltype}_{self.timepoint}_designed_provenance-tool\n{self.designed_sequence}"


# --------------------------------------------------------------------------
# _run_plain  (the --no-ui branch)
# --------------------------------------------------------------------------
def test_run_plain_sdk_engine_runs_agent_not_client(tmp_path):
    with patch("agenticcre.agent.AgenticCREAgent.run", new_callable=AsyncMock) as mock_run, \
         patch("agenticcre.sdk.client.AgenticCREClient") as mock_client:
        mock_run.return_value = _StubResult()

        cli_main._run_plain(
            "goal", "zebrafish", "claude-opus-4-7", 5, tmp_path, False,
            "auto", 30.0, "sdk",
        )

        mock_run.assert_awaited_once()
        kwargs = mock_run.await_args.kwargs
        assert kwargs["goal"] == "goal"
        assert kwargs["model"] == "claude-opus-4-7"
        assert kwargs["log_dir"] == str(tmp_path)
        # batch mode has no human -> interactive gates must be off
        assert kwargs["confirm_design_plan"] is False
        assert kwargs["clarify_at_start"] is False
        assert "effort" not in kwargs
        assert "thinking" not in kwargs
        # legacy engine must NOT be constructed
        mock_client.assert_not_called()
        # flat artifacts persisted for the design contract
        assert (tmp_path / "design_result.json").exists()


def test_run_plain_legacy_engine_runs_client_not_agent(tmp_path):
    with patch("agenticcre.sdk.client.AgenticCREClient") as mock_client, \
         patch("agenticcre.agent.AgenticCREAgent.run", new_callable=AsyncMock) as mock_run:
        mock_client.return_value.design.return_value = _StubResult()

        cli_main._run_plain(
            "goal", "zebrafish", "claude-opus-4-7", 5, tmp_path, False,
            "auto", 30.0, "legacy",
        )

        mock_client.assert_called_once()
        mock_client.return_value.design.assert_called_once()
        mock_run.assert_not_awaited()


def test_sdk_engine_bridges_execution_mode_to_env(tmp_path, monkeypatch):
    monkeypatch.delenv("AGENTICCRE_EXECUTION_MODE", raising=False)
    captured = {}

    async def fake_run(**kwargs):
        import os
        captured["env"] = os.environ.get("AGENTICCRE_EXECUTION_MODE")
        return _StubResult()

    with patch("agenticcre.agent.AgenticCREAgent.run", side_effect=fake_run):
        cli_main._run_plain(
            "goal", "zebrafish", "claude-opus-4-7", 5, tmp_path, False,
            "slurm", 30.0, "sdk",
        )

    assert captured["env"] == "slurm"


# --------------------------------------------------------------------------
# _run_with_ui  (the default UI branch)
# --------------------------------------------------------------------------
def test_run_with_ui_sdk_uses_streaming_ui(tmp_path):
    with patch("agenticcre.cli.stream.StreamingUI") as mock_ui_cls, \
         patch("agenticcre.cli.main.CLIOrchestrator") as mock_orch:
        ui = mock_ui_cls.return_value
        ui.run_agent = AsyncMock(return_value=_StubResult())

        cli_main._run_with_ui(
            "goal", "zebrafish", "claude-opus-4-7", 5, tmp_path, False,
            "auto", 30.0, "sdk",
        )

        ui.run_agent.assert_awaited_once()
        kwargs = ui.run_agent.await_args.kwargs
        assert kwargs["prompt"] == "goal"
        assert kwargs["model"] == "claude-opus-4-7"
        assert kwargs["log_dir"] == str(tmp_path)
        assert kwargs["repl"] is False  # one-shot, not REPL
        assert "effort" not in kwargs
        assert "thinking" not in kwargs
        mock_orch.assert_not_called()
        assert (tmp_path / "design_result.json").exists()


def test_run_with_ui_legacy_uses_orchestrator(tmp_path):
    with patch("agenticcre.cli.main.CLIOrchestrator") as mock_orch, \
         patch("agenticcre.cli.main.AgenticCREDisplay"), \
         patch("agenticcre.cli.stream.StreamingUI") as mock_ui_cls:
        mock_orch.return_value.run.return_value = _StubResult()

        cli_main._run_with_ui(
            "goal", "zebrafish", "claude-opus-4-7", 5, tmp_path, False,
            "auto", 30.0, "legacy",
        )

        mock_orch.assert_called_once()
        mock_orch.return_value.run.assert_called_once()
        mock_ui_cls.assert_not_called()


# --------------------------------------------------------------------------
# dispatch:  default engine + --dry-run / --demo ignore --engine
# --------------------------------------------------------------------------
_SDK_ENTRYPOINTS = [
    (["design", "goal", "--no-ui"], "agenticcre.agent.AgenticCREAgent.run", "disabled"),
    (["design", "goal"], "agenticcre.cli.stream.StreamingUI.run_agent", "adaptive"),
    (["stream", "goal", "--once"], "agenticcre.cli.stream.StreamingUI.run_agent", "disabled"),
]


def _invoke_sdk_provider(args, target, thinking, *extra):
    with patch(target, new_callable=AsyncMock, return_value=_StubResult()) as run:
        result = runner.invoke(cli_main.app, [
            *args, "--base-url", "http://llm-proxy.example:8000", "--auth-token", "test-token",
            "--small-fast-model", "openai/gpt-4o-mini", "--role-agent-model", "openai/gpt-5",
            "--effort", "low", "--thinking", thinking, *extra,
        ])
    assert result.exit_code == 0, result.output
    run.assert_awaited_once()
    return run.await_args.kwargs


@pytest.mark.parametrize("args, target, thinking", _SDK_ENTRYPOINTS)
def test_sdk_provider_options_reach_entrypoints(args, target, thinking):
    kwargs = _invoke_sdk_provider(args, target, thinking, "--no-prompt-cache")
    assert kwargs["base_url"] == "http://llm-proxy.example:8000"
    assert kwargs["auth_token"] == "test-token"
    assert kwargs["small_fast_model"] == "openai/gpt-4o-mini"
    assert kwargs["role_agent_model"] == "openai/gpt-5"
    assert kwargs["effort"] == "low"
    assert kwargs["thinking"] == {"type": thinking}
    assert kwargs["disable_prompt_caching"] is True


@pytest.mark.parametrize("args, target, thinking", _SDK_ENTRYPOINTS)
def test_no_prompt_cache_defaults_off(args, target, thinking):
    kwargs = _invoke_sdk_provider(args, target, thinking)
    assert kwargs["disable_prompt_caching"] is False


@pytest.mark.parametrize("command", ["design", "stream"])
def test_invalid_thinking_rejected_before_running(command):
    with patch("agenticcre.cli.stream.StreamingUI.run_agent") as run:
        result = runner.invoke(cli_main.app, [command, "goal", "--thinking", "enabled"])
    assert result.exit_code == 2
    output = _plain(result.output)
    assert "adaptive" in output and "disabled" in output
    run.assert_not_awaited()


@pytest.mark.parametrize("extra", [["--engine", "legacy"], ["--dry-run"], ["--demo"]])
@pytest.mark.parametrize("routing", [["--base-url", "http://llm-proxy.example:8000"], ["--no-prompt-cache"]])
def test_routing_flags_rejected_on_paths_that_would_drop_them(extra, routing):
    """--base-url on a non-SDK path would run against the ambient credentials.

    The legacy client, --dry-run and --demo never read the routing or reasoning
    flags, so accepting them would silently produce a Claude run labelled as a
    gateway run -- the exact mislabelling issue #680 is about.
    """
    with patch("agenticcre.sdk.client.AgenticCREClient") as client, \
         patch("agenticcre.cli.main._run_dry_run") as dry, \
         patch("agenticcre.cli.main._run_demo_mode") as demo:
        result = runner.invoke(cli_main.app, [
            "design", "goal", "--no-ui", *extra, *routing,
        ])
    assert result.exit_code == 2
    # Not just "no such option" -- the flag exists and is refused on purpose.
    output = _plain(result.output)
    assert routing[0] in output and "Only --engine sdk" in output
    client.assert_not_called()
    dry.assert_not_called()
    demo.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize("overrides", [{}, {"effort": "low", "thinking": {"type": "disabled"}}])
async def test_streaming_ui_forwards_provider_options_and_preserves_defaults(overrides):
    from agenticcre.cli.stream import StreamingUI

    ui = StreamingUI(interactive=False)
    with patch("agenticcre.agent.AgenticCREAgent._build_options", side_effect=RuntimeError("stop before SDK")):
        with pytest.raises(RuntimeError, match="stop before SDK"):
            await ui.run_agent(
                prompt="goal", base_url="http://llm-proxy.example:8000", auth_token="test-token",
                small_fast_model="openai/gpt-4o-mini", role_agent_model="openai/gpt-5",
                disable_prompt_caching=True, **overrides,
            )
    assert ui._agent.base_url == "http://llm-proxy.example:8000"
    assert ui._agent.auth_token == "test-token"
    assert ui._agent.small_fast_model == "openai/gpt-4o-mini"
    assert ui._agent.role_agent_model == "openai/gpt-5"
    assert ui._agent.disable_prompt_caching is True
    assert ui._agent.effort == overrides.get("effort", "xhigh")
    assert ui._agent.thinking == overrides.get("thinking", {"type": "adaptive"})


def test_default_engine_is_sdk():
    """`design <goal> --no-ui` with no --engine routes to the SDK agent."""
    with patch("agenticcre.agent.AgenticCREAgent.run", new_callable=AsyncMock) as mock_run, \
         patch("agenticcre.sdk.client.AgenticCREClient") as mock_client:
        mock_run.return_value = _StubResult()

        result = runner.invoke(cli_main.app, ["design", "goal", "--no-ui"])

        assert result.exit_code == 0, result.output
        mock_run.assert_awaited_once()
        # sdk default model is opus-4-7 (no raw temperature sent)
        assert mock_run.await_args.kwargs["model"] == "claude-opus-4-7"
        mock_client.assert_not_called()


@pytest.mark.parametrize("args, target, thinking", _SDK_ENTRYPOINTS)
def test_sdk_forwards_api_key_billing(args, target, thinking, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_BASE_URL", raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sentinel-must-not-appear")
    with patch(target, new_callable=AsyncMock, return_value=_StubResult()) as run, \
         patch("agenticcre.auth.stored_login") as probe:
        result = runner.invoke(cli_main.app, [*args, "--auth", "api-key"])
    assert result.exit_code == 0
    assert run.await_args.kwargs["auth_mode"] == "api-key"
    assert "bills ANTHROPIC_API_KEY" not in result.output
    assert "sentinel-must-not-appear" not in result.output
    probe.assert_not_called()


@pytest.mark.parametrize("command", ["design", "stream"])
def test_unknown_auth_mode_is_rejected(command):
    with patch("agenticcre.cli.stream.StreamingUI.run_agent") as run:
        result = runner.invoke(cli_main.app, [command, "--auth", "bogus", "goal"])
    assert result.exit_code == 2
    output = _plain(result.output)
    assert all(word in output for word in ("--auth", "auto", "login", "api-key"))
    run.assert_not_awaited()


@pytest.mark.parametrize("mode", ["api-key", "auto"])
@pytest.mark.parametrize("extra", [["--dry-run"], ["--engine", "legacy"]])
def test_legacy_paths_accept_key_or_auto(mode, extra):
    with patch("agenticcre.sdk.client.AgenticCREClient") as client, \
         patch("agenticcre.cli.main._run_dry_run") as dry:
        client.return_value.design.return_value = _StubResult()
        result = runner.invoke(cli_main.app, ["design", "goal", "--no-ui", "--auth", mode, *extra])
    assert result.exit_code == 0, result.output
    if "--dry-run" in extra:
        dry.assert_called_once()
        client.assert_not_called()
    else:
        client.return_value.design.assert_called_once()
        dry.assert_not_called()


@pytest.mark.parametrize("extra", [["--dry-run"], ["--engine", "legacy"]])
def test_env_default_login_does_not_block_legacy_paths(extra, monkeypatch):
    """AGENTICCRE_AUTH=login is a standing default, not a per-command request.

    Refusing every --dry-run and --engine legacy once it is exported would blame
    --auth for a flag the caller never typed, and would make the documented way
    to prefer the login unusable for the paths that cannot serve one.
    """
    monkeypatch.setenv("AGENTICCRE_AUTH", "login")
    with patch("agenticcre.sdk.client.AgenticCREClient") as client, \
         patch("agenticcre.cli.main._run_dry_run") as dry:
        client.return_value.design.return_value = _StubResult()
        result = runner.invoke(cli_main.app, ["design", "goal", "--no-ui", *extra])
    assert result.exit_code == 0, result.output
    assert "--auth" not in _plain(result.output)
    if "--dry-run" in extra:
        dry.assert_called_once()
    else:
        client.return_value.design.assert_called_once()


@pytest.mark.parametrize("mode, extra", [
    ("login", ["--dry-run"]), ("login", ["--engine", "legacy"]),
    ("login", ["--demo"]), ("auto", ["--demo"]), ("api-key", ["--demo"]),
])
def test_auth_rejected_on_paths_that_ignore_it(mode, extra):
    with patch("agenticcre.cli.main._run_dry_run") as dry, \
         patch("agenticcre.cli.main._run_demo_mode") as demo, \
         patch("agenticcre.cli.main._run_with_ui") as ui:
        result = runner.invoke(cli_main.app, ["design", "--auth", mode, *extra, "goal"])
    assert result.exit_code == 2
    output = _plain(result.output)
    assert "--auth" in output
    if "--demo" in extra:
        assert "--demo replays recorded results and makes no model call" in output
    else:
        assert "bill ANTHROPIC_API_KEY through the legacy client" in output
        assert "--auth api-key" in output
    dry.assert_not_called()
    demo.assert_not_called()
    ui.assert_not_called()


@pytest.mark.parametrize("args", [args for args, _, _ in _SDK_ENTRYPOINTS])
def test_missing_key_aborts_before_sdk_connection(args, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_BASE_URL", raising=False)
    with patch("agenticcre.agent.AgenticCREAgent._run_once_bidirectional") as run, \
         patch("claude_agent_sdk.ClaudeSDKClient") as client:
        result = runner.invoke(cli_main.app, [*args, "--auth", "api-key"])
    assert result.exit_code == 2
    assert "ANTHROPIC_API_KEY" in _plain(result.output)
    run.assert_not_awaited()
    client.assert_not_called()


@pytest.mark.parametrize("args, mode", [
    (["design", "goal"], "login"), (["stream", "goal", "--once"], "login"),
    (["design", "goal", "--no-ui"], "api-key"),
])
def test_sdk_paths_announce_credential_once(args, mode, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_BASE_URL", raising=False)
    monkeypatch.setenv("AGENTICCRE_AUTH", "api-key" if mode == "login" else "login")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sentinel-must-not-appear")
    client_target = "agenticcre.agent.ClaudeSDKClient" if "--no-ui" in args else "claude_agent_sdk.ClaudeSDKClient"
    with patch("agenticcre.auth.resolve_claude_binary", return_value="/fake/claude"), \
         patch("agenticcre.auth.stored_login", return_value="claude.ai login"), \
         patch("agenticcre.agent.get_stdio_mcp_configs", return_value={}), \
         patch("agenticcre.agent.AgenticCREAgent.get_design_result", return_value=_StubResult()), \
         patch("agenticcre.cli.stream.StreamingUI._print_final_result"), \
         patch(client_target) as client:
        client.return_value.__aenter__.return_value = MagicMock(query=AsyncMock())
        result = runner.invoke(cli_main.app, [*args, "--auth", mode])
    assert result.exit_code == 0
    env = client.call_args.kwargs["options"].env
    if mode == "login":
        assert env["ANTHROPIC_API_KEY"] == ""
        assert _plain(result.output).count("bills your claude.ai login") == 1
    else:
        assert "ANTHROPIC_API_KEY" not in env
        assert _plain(result.output).count("bills ANTHROPIC_API_KEY") == 1
    assert result.stderr.count("This run bills") == 1
    assert "sentinel-must-not-appear" not in result.output


def test_legacy_engine_default_model_is_temperature_safe():
    """--engine legacy defaults to claude-opus-4-6 (the legacy client sends a
    temperature that opus-4-7 rejects)."""
    with patch("agenticcre.sdk.client.AgenticCREClient") as mock_client, \
         patch("agenticcre.agent.AgenticCREAgent.run", new_callable=AsyncMock) as mock_run:
        mock_client.return_value.design.return_value = _StubResult()

        result = runner.invoke(
            cli_main.app, ["design", "goal", "--no-ui", "--engine", "legacy"]
        )

        assert result.exit_code == 0, result.output
        assert mock_client.call_args.kwargs["model"] == "claude-opus-4-6"
        mock_run.assert_not_awaited()


def test_dry_run_ignores_engine_and_uses_dry_run_path():
    """--dry-run must stay on its mock-tool path regardless of --engine sdk."""
    with patch("agenticcre.cli.main._run_dry_run") as mock_dry, \
         patch("agenticcre.cli.main._run_plain") as mock_plain, \
         patch("agenticcre.cli.main._run_with_ui") as mock_ui:
        result = runner.invoke(
            cli_main.app, ["design", "goal", "--dry-run", "--engine", "sdk"]
        )

        assert result.exit_code == 0, result.output
        assert "billable" in _plain(result.output)
        assert "--demo" in _plain(result.output)
        mock_dry.assert_called_once()
        mock_plain.assert_not_called()
        mock_ui.assert_not_called()


def test_demo_mode_unaffected_by_engine():
    """--demo is engine-independent replay; no engine should be constructed."""
    with patch("agenticcre.cli.main._run_demo_mode") as mock_demo, \
         patch("agenticcre.cli.main._run_plain") as mock_plain, \
         patch("agenticcre.cli.main._run_with_ui") as mock_ui:
        result = runner.invoke(
            cli_main.app, ["design", "goal", "--demo", "--engine", "sdk"]
        )

        assert result.exit_code == 0, result.output
        mock_demo.assert_called_once()
        mock_plain.assert_not_called()
        mock_ui.assert_not_called()
