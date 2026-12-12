"""Unit tests for the no-harness baseline toggle + provider routing (spec)."""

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
    def test_no_routing_by_default(self):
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
