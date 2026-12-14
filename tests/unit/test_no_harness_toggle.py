"""Unit tests for the no-harness baseline toggle + provider routing (spec)."""

from pathlib import Path
from unittest.mock import patch, MagicMock

from agenticcre.agent import AgenticCREAgent, HARNESS_TOOLS, BASELINE_TOOLS


def _build(agent):
    """Build options with only the MCP-config factory patched out (it would
    otherwise construct stdio server configs). get_all_agents() runs for real —
    it's pure AgentDefinition/string construction, no GPU/network — so harness-on
    assertions see the actual 3 role agents."""
    with patch("agenticcre.agent.get_stdio_mcp_configs", return_value={}):
        return agent._build_options("Design an enhancer for myotome at 16hpf")


class TestHarnessToggle:
    def test_harness_off_has_no_subagents(self):
        agent = AgenticCREAgent(use_harness=False)
        options = _build(agent)
        assert options.agents == {}

    def test_harness_off_tool_list_is_baseline(self):
        agent = AgenticCREAgent(use_harness=False)
        options = _build(agent)
        assert options.allowed_tools == [t for t in BASELINE_TOOLS if t != "Read"] + ["ToolSearch"]
        # The three leak-prone capabilities are gone:
        assert "Task" not in options.allowed_tools
        assert "AskUserQuestion" not in options.allowed_tools
        assert "mcp__synthesis__*" not in options.allowed_tools
        # Core scientific tools remain; generic file tools are excluded.
        assert "Read" not in options.allowed_tools
        assert "mcp__prediction__*" in options.allowed_tools
        assert "mcp__mammalian__*" in options.allowed_tools

    def test_harness_off_uses_baseline_prompt(self):
        agent = AgenticCREAgent(use_harness=False)
        options = _build(agent)
        assert "do not ask clarifying questions" in options.system_prompt.lower()
        assert "biologist-agent" not in options.system_prompt

    def test_harness_on_preserves_roles_with_restricted_tools(self):
        agent = AgenticCREAgent(use_harness=True)  # default
        options = _build(agent)
        assert "Task" in options.allowed_tools
        assert "mcp__synthesis__record_step" in options.allowed_tools
        assert "Read" not in options.allowed_tools
        assert options.permission_mode == "default"
        assert "Task" in options.allowed_tools
        assert "mcp__synthesis__read_session_report" in options.allowed_tools
        assert len(options.agents) == 3  # biologist / ai-ml / comp-biologist


class TestProviderRouting:
    def test_no_routing_by_default(self, monkeypatch):
        monkeypatch.delenv("ANTHROPIC_BASE_URL", raising=False)
        agent = AgenticCREAgent()
        options = _build(agent)
        assert "ANTHROPIC_BASE_URL" not in options.env
        assert "ANTHROPIC_AUTH_TOKEN" not in options.env
        assert "ANTHROPIC_SMALL_FAST_MODEL" not in options.env
        assert "ANTHROPIC_DEFAULT_OPUS_MODEL" not in options.env
        assert "ANTHROPIC_DEFAULT_SONNET_MODEL" not in options.env
        assert "ANTHROPIC_DEFAULT_HAIKU_MODEL" not in options.env
        assert "ANTHROPIC_API_KEY" not in options.env
        assert "CLAUDE_CODE_OAUTH_TOKEN" not in options.env
        assert "CLAUDE_CONFIG_DIR" not in options.env

    def test_login_withdraws_key_without_routing(self, monkeypatch):
        monkeypatch.delenv("ANTHROPIC_BASE_URL", raising=False)
        monkeypatch.setenv("ANTHROPIC_API_KEY", "sentinel")
        with patch("agenticcre.auth.resolve_claude_binary", return_value="/fake/claude"), \
             patch("agenticcre.auth.stored_login", return_value="claude.ai login"):
            options = _build(AgenticCREAgent())
        assert options.env["ANTHROPIC_API_KEY"] == ""
        assert "ANTHROPIC_BASE_URL" not in options.env
        assert "ANTHROPIC_AUTH_TOKEN" not in options.env
        assert "CLAUDE_CONFIG_DIR" not in options.env

    def test_env_injected_when_set(self):
        agent = AgenticCREAgent(
            model="openai/gpt-5",
            base_url="http://llm-proxy.example:8000",
            auth_token="sk-anything",
            small_fast_model="openai/gpt-4o-mini",
        )
        options = _build(agent)
        assert options.env["ANTHROPIC_BASE_URL"] == "http://llm-proxy.example:8000"
        assert options.env["ANTHROPIC_AUTH_TOKEN"] == "sk-anything"
        assert options.env["ANTHROPIC_SMALL_FAST_MODEL"] == "openai/gpt-4o-mini"
        assert options.model == "openai/gpt-5"
        assert options.env["ANTHROPIC_DEFAULT_OPUS_MODEL"] == options.model
        assert "DISABLE_PROMPT_CACHING" not in options.env

    def test_gateway_remaps_aliases_and_masks_inherited_credentials(self, monkeypatch):
        monkeypatch.setenv("ANTHROPIC_API_KEY", "inherited-key")
        monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "inherited-token")
        options = _build(AgenticCREAgent(
            model="openai/gpt-5",
            base_url="http://llm-proxy.example:8000",
            role_agent_model="openai/gpt-5.4-mini",
            small_fast_model="openai/gpt-4o-mini",
        ))
        assert options.env["ANTHROPIC_DEFAULT_OPUS_MODEL"] == "openai/gpt-5.4-mini"
        assert options.env["ANTHROPIC_DEFAULT_SONNET_MODEL"] == "openai/gpt-5.4-mini"
        assert options.env["ANTHROPIC_DEFAULT_HAIKU_MODEL"] == "openai/gpt-4o-mini"
        assert options.env["ANTHROPIC_API_KEY"] == ""
        assert options.env["CLAUDE_CODE_OAUTH_TOKEN"] == ""

    def test_exported_base_url_routes_exactly_like_the_constructor_argument(self, monkeypatch):
        url = "http://llm-proxy.example:8000"
        monkeypatch.setenv("ANTHROPIC_BASE_URL", url)
        monkeypatch.setenv("ANTHROPIC_API_KEY", "inherited-key")
        monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "inherited-token")
        monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
        kwargs = {
            "model": "openai/gpt-5",
            "role_agent_model": "openai/gpt-5.4-mini",
            "small_fast_model": "openai/gpt-4o-mini",
        }
        exported = _build(AgenticCREAgent(**kwargs)).env
        expected = {
            "ANTHROPIC_BASE_URL": url,
            "ANTHROPIC_DEFAULT_OPUS_MODEL": "openai/gpt-5.4-mini",
            "ANTHROPIC_DEFAULT_SONNET_MODEL": "openai/gpt-5.4-mini",
            "ANTHROPIC_DEFAULT_HAIKU_MODEL": "openai/gpt-4o-mini",
            "ANTHROPIC_SMALL_FAST_MODEL": "openai/gpt-4o-mini",
            "ANTHROPIC_API_KEY": "",
            "CLAUDE_CODE_OAUTH_TOKEN": "",
        }
        exported_routing = {key: exported[key] for key in expected}
        assert exported_routing == expected
        explicit = _build(AgenticCREAgent(base_url=url, **kwargs)).env
        assert {key: explicit[key] for key in expected} == exported_routing
        assert exported["CLAUDE_CONFIG_DIR"] != explicit["CLAUDE_CONFIG_DIR"]

    def test_logged_in_claude_config_dir_is_masked(self, monkeypatch):
        monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
        agent = AgenticCREAgent(base_url="http://llm-proxy.example:8000")
        config_dir = Path(_build(agent).env["CLAUDE_CONFIG_DIR"])
        assert config_dir.is_dir()
        assert config_dir != Path.home() / ".claude"
        assert not any(config_dir.iterdir())
        assert config_dir.stat().st_mode & 0o777 == 0o700
        assert _build(agent).env["CLAUDE_CONFIG_DIR"] == str(config_dir)

    def test_explicit_claude_config_dir_is_left_alone(self, monkeypatch, tmp_path):
        monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path))
        options = _build(AgenticCREAgent(base_url="http://llm-proxy.example:8000"))
        assert "CLAUDE_CONFIG_DIR" not in options.env

    def test_blank_claude_config_dir_export_still_masks_the_login(self, monkeypatch):
        """The CLI reads an empty CLAUDE_CONFIG_DIR as ~/.claude, so it is not a choice."""
        for exported in ("", "   "):
            monkeypatch.setenv("CLAUDE_CONFIG_DIR", exported)
            options = _build(AgenticCREAgent(base_url="http://llm-proxy.example:8000"))
            config_dir = Path(options.env["CLAUDE_CONFIG_DIR"])
            assert config_dir.is_dir(), f"blank export {exported!r} left the login reachable"
            assert config_dir != Path.home() / ".claude"

    def test_provider_routing_is_recorded_in_run_config(self, monkeypatch):
        from agenticcre.agent import _redact_base_url

        url = "http://user:secret@gw.example:8000/v1"
        redacted = "http://gw.example:8000/v1"
        assert _redact_base_url(url) == redacted
        monkeypatch.setattr(AgenticCREAgent, "_resolve_cli_version", lambda self: "test-cli")
        monkeypatch.setenv("ANTHROPIC_BASE_URL", f" {url} ")
        agent = AgenticCREAgent()
        assert _build(agent).env["ANTHROPIC_BASE_URL"] == url
        monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://other.example")
        assert agent._build_run_config()["provider_routing"] == {"source": "environment", "base_url": redacted}

        explicit = AgenticCREAgent(base_url=url)
        assert _build(explicit).env["ANTHROPIC_BASE_URL"] == url
        assert explicit._build_run_config()["provider_routing"] == {"source": "argument", "base_url": redacted}

        monkeypatch.setenv("ANTHROPIC_BASE_URL", "  ")
        assert "ANTHROPIC_BASE_URL" not in _build(agent).env
        assert "provider_routing" not in agent._build_run_config()

    def test_gateway_alias_defaults_without_harness(self):
        options = _build(AgenticCREAgent(
            model="gemini/gemini-2.5-pro", base_url="http://llm-proxy.example:8000",
            role_agent_model="gemini/gemini-2.5-flash",
            use_harness=False, disable_prompt_caching=True,
        ))
        for alias in ("OPUS", "SONNET", "HAIKU"):
            assert options.env[f"ANTHROPIC_DEFAULT_{alias}_MODEL"] == "gemini/gemini-2.5-flash"
        assert "ANTHROPIC_SMALL_FAST_MODEL" not in options.env
        assert options.env["DISABLE_PROMPT_CACHING"] == "1"


class TestRoleAgentModel:
    def test_default_keeps_opus(self):
        """Every role agent runs the orchestrator's resolved default, and that
        default is Opus-family.

        This asserted the literal alias ``"opus"``. The default was later pinned
        to a dated Opus build, and the assertion went stale (issue #255). Any
        exact model string breaks again on the next bump, so assert the two
        properties the test means: the propagation, and the model family.

        Why the propagation is the part worth pinning: role agents emit the bulk
        of a run's reasoning -- measured at 148 turns against the orchestrator's
        82 -- so leaving them on a floating alias meant most of a run executed on
        a model version nothing recorded. Asserting the alias would re-pin the
        suite to the less reproducible behaviour. (Rationale from PR #243, which
        fixed these same two tests independently; PR #256 landed first and this
        merge kept its implementation.)
        """
        agent = AgenticCREAgent(use_harness=True)
        options = _build(agent)
        assert options.agents  # else the all() below passes vacuously
        assert all(
            ad.model == agent.role_agent_model for ad in options.agents.values()
        )
        assert "opus" in agent.role_agent_model.lower()

    def test_override_retargets_all_role_agents(self):
        agent = AgenticCREAgent(use_harness=True, role_agent_model="openai/gpt-5")
        options = _build(agent)
        assert options.agents  # non-empty
        assert all(ad.model == "openai/gpt-5" for ad in options.agents.values())


class TestStderrAndFinalText:
    def test_stderr_attached_even_when_not_verbose(self):
        agent = AgenticCREAgent(verbose=False)
        options = _build(agent)
        assert options.stderr is not None  # captured for run_meta failure tails

    def test_final_text_property_reads_internal(self):
        agent = AgenticCREAgent()
        assert agent.final_text == ""
        agent._final_text = "DESIGNED SEQUENCE: ATCG"
        assert agent.final_text == "DESIGNED SEQUENCE: ATCG"


import pytest


class TestRunOnce:
    @pytest.mark.asyncio
    async def test_run_forwards_reasoning_and_prompt_caching(self):
        with patch.object(AgenticCREAgent, "run_once", autospec=True) as run_once:
            await AgenticCREAgent.run(
                "goal", effort="low", thinking={"type": "disabled"}, disable_prompt_caching=True,
            )
        agent = run_once.await_args.args[0]
        assert agent.effort == "low"
        assert agent.thinking == {"type": "disabled"}
        assert agent.disable_prompt_caching is True

    @pytest.mark.asyncio
    async def test_run_once_populates_instance(self):
        agent = AgenticCREAgent(use_harness=False, verbose=False, headless_auto_answer=False)

        async def fake_run(goal, options):
            agent._final_text = "DESIGNED SEQUENCE: ACGT"

        with patch("agenticcre.agent.get_stdio_mcp_configs", return_value={}), \
             patch.object(agent, "_run_once_bidirectional", side_effect=fake_run):
            result = await agent.run_once("design something")

        assert result is not None
        assert agent.final_text == "DESIGNED SEQUENCE: ACGT"

    def test_run_signature_accepts_new_params(self):
        import inspect
        sig = inspect.signature(AgenticCREAgent.run)
        for p in ("use_harness", "base_url", "auth_token",
                  "small_fast_model", "role_agent_model"):
            assert p in sig.parameters
