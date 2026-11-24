"""
Unit tests for SDK-native agent definitions.

Tests that:
1. AgentDefinition objects have correct structure
2. Tool lists reference valid MCP tools
3. Prompts contain required content
4. Organism context is injected correctly
"""

import pytest

from agenticcre.sdk_agents import (
    get_design_specialist,
    get_analysis_specialist,
    get_validation_specialist,
    get_orchestrator_prompt_for_sdk,
    get_baseline_prompt_for_sdk,
    get_all_specialists,
    get_all_agents,
    DESIGN_SPECIALIST_TOOLS,
    ANALYSIS_SPECIALIST_TOOLS,
    VALIDATION_SPECIALIST_TOOLS,
)


class TestDesignSpecialist:
    """Tests for the design specialist agent."""

    def test_has_required_fields(self):
        agent = get_design_specialist("zebrafish")
        assert agent.description
        assert agent.prompt
        assert agent.tools
        assert agent.model == "sonnet"

    def test_tool_list_has_mcp_prefix(self):
        agent = get_design_specialist("zebrafish")
        for tool_name in agent.tools:
            assert tool_name.startswith("mcp__"), f"Tool {tool_name} missing mcp__ prefix"

    def test_has_optimization_tools(self):
        agent = get_design_specialist("zebrafish")
        opt_tools = [t for t in agent.tools if "optimization" in t]
        assert len(opt_tools) >= 7, "Should have at least 7 optimization tools"

    def test_has_prediction_tools(self):
        agent = get_design_specialist("zebrafish")
        pred_tools = [t for t in agent.tools if "prediction" in t]
        assert len(pred_tools) >= 3, "Should have prediction tools for validation"

    def test_includes_decima_optimize(self):
        agent = get_design_specialist("zebrafish")
        assert "mcp__optimization__decima_optimize" in agent.tools

    def test_includes_organism_context(self):
        agent = get_design_specialist("zebrafish")
        assert "zebrafish" in agent.prompt.lower() or "GRCz11" in agent.prompt

    def test_human_organism_context(self):
        agent = get_design_specialist("human")
        assert "human" in agent.prompt.lower() or "hg38" in agent.prompt


class TestAnalysisSpecialist:
    """Tests for the analysis specialist agent."""

    def test_has_required_fields(self):
        agent = get_analysis_specialist("zebrafish")
        assert agent.description
        assert agent.prompt
        assert agent.tools
        assert agent.model == "sonnet"

    def test_has_analysis_tools(self):
        agent = get_analysis_specialist("zebrafish")
        analysis_tools = [t for t in agent.tools if "analysis" in t]
        assert len(analysis_tools) >= 10, "Should have analysis tools"

    def test_has_jaspar_scan(self):
        agent = get_analysis_specialist("zebrafish")
        assert "mcp__analysis__jaspar_scan" in agent.tools

    def test_has_prediction_for_context(self):
        agent = get_analysis_specialist("zebrafish")
        assert "mcp__prediction__decima_predict" in agent.tools

    def test_no_optimization_tools(self):
        """Analysis specialist should not have optimization tools."""
        agent = get_analysis_specialist("zebrafish")
        opt_tools = [t for t in agent.tools if "optimization" in t]
        assert len(opt_tools) == 0, "Analysis specialist should not have optimization tools"


class TestValidationSpecialist:
    """Tests for the validation specialist agent."""

    def test_has_required_fields(self):
        agent = get_validation_specialist("zebrafish")
        assert agent.description
        assert agent.prompt
        assert agent.tools
        assert agent.model == "sonnet"

    def test_has_prediction_tools(self):
        agent = get_validation_specialist("zebrafish")
        pred_tools = [t for t in agent.tools if "prediction" in t]
        assert len(pred_tools) >= 2, "Should have prediction tools for verification"

    def test_has_polygraph_score(self):
        agent = get_validation_specialist("zebrafish")
        assert "mcp__analysis__polygraph_score" in agent.tools

    def test_has_validate_motifs(self):
        agent = get_validation_specialist("zebrafish")
        assert "mcp__analysis__validate_motifs" in agent.tools

    def test_no_optimization_tools(self):
        """Validation specialist should not have optimization tools."""
        agent = get_validation_specialist("zebrafish")
        opt_tools = [t for t in agent.tools if "optimization" in t]
        assert len(opt_tools) == 0, "Validation specialist should not have optimization tools"

    def test_scoped_analysis_tools(self):
        """Validation should have fewer analysis tools than the analysis specialist."""
        val_agent = get_validation_specialist("zebrafish")
        ana_agent = get_analysis_specialist("zebrafish")
        val_analysis = [t for t in val_agent.tools if "analysis" in t]
        ana_analysis = [t for t in ana_agent.tools if "analysis" in t]
        assert len(val_analysis) < len(ana_analysis)


class TestOrchestratorPrompt:
    """Tests for the orchestrator system prompt."""

    def test_contains_role_based_agent_descriptions(self):
        """Per D-3, orchestrator describes the role-based agents."""
        prompt = get_orchestrator_prompt_for_sdk("zebrafish")
        assert "biologist-agent" in prompt
        assert "ai-ml-scientist-agent" in prompt
        assert "comp-biologist-agent" in prompt

    def test_contains_ask_user_instruction(self):
        prompt = get_orchestrator_prompt_for_sdk("zebrafish")
        assert "AskUserQuestion" in prompt

    def test_contains_tiered_reasoning(self):
        prompt = get_orchestrator_prompt_for_sdk("zebrafish")
        assert "HIGH-risk" in prompt
        assert "MEDIUM-risk" in prompt
        assert "LOW-risk" in prompt

    def test_contains_output_format(self):
        prompt = get_orchestrator_prompt_for_sdk("zebrafish")
        assert "DESIGNED SEQUENCE" in prompt
        assert "Specificity score" in prompt

    def test_contains_organism_context(self):
        prompt = get_orchestrator_prompt_for_sdk("zebrafish")
        assert "zebrafish" in prompt.lower() or "GRCz11" in prompt

    def test_human_context(self):
        prompt = get_orchestrator_prompt_for_sdk("human")
        assert "human" in prompt.lower() or "hg38" in prompt
        assert "mammalian" in prompt.lower()
        assert "mammalian_list_celltypes" in prompt

    def test_contains_deviation_guardrails(self):
        prompt = get_orchestrator_prompt_for_sdk("zebrafish")
        assert "Deviation" in prompt

    def test_contains_error_recovery(self):
        prompt = get_orchestrator_prompt_for_sdk("zebrafish")
        assert "Error Recovery" in prompt or "error" in prompt.lower()

    def test_default_includes_design_plan_confirmation(self):
        prompt = get_orchestrator_prompt_for_sdk("zebrafish")
        assert "Design Plan Confirmation" in prompt
        # The default block instructs the agent to use AskUserQuestion
        # before launching optimization.
        assert "AskUserQuestion" in prompt
        assert "Proceed" in prompt and "Modify" in prompt

    def test_no_confirm_omits_design_plan_gate(self):
        prompt = get_orchestrator_prompt_for_sdk(
            "zebrafish", confirm_design_plan=False
        )
        # The Proceed/Modify two-option flow is the recipe-y bit that
        # blocks query()-mode runs; it must be absent when the gate is
        # disabled.
        assert "Proceed" not in prompt or "Modify" not in prompt
        # Disabled marker is present so the agent knows to skip the gate.
        assert "disabled" in prompt.lower()
        # AMBIGUITY_TRIGGERS stays — agent can still clarify when needed.
        assert "When to Ask for Clarification" in prompt
        assert "AskUserQuestion" in prompt  # still mentioned for clarification

    def test_default_includes_clarification_gate(self):
        """D-6: 4-question gate at session start, default on."""
        prompt = get_orchestrator_prompt_for_sdk("zebrafish")
        assert "Clarification gate" in prompt or "four questions" in prompt.lower()
        # Four-question content present
        assert "Organism" in prompt
        assert "Specificity tolerance" in prompt or "tolerance" in prompt.lower()

    def test_no_clarify_omits_clarification_gate(self):
        """D-6: clarify_at_start=False suppresses the AskUserQuestion call."""
        prompt = get_orchestrator_prompt_for_sdk(
            "zebrafish", clarify_at_start=False
        )
        # The gate is marked DISABLED so the agent doesn't call AskUserQuestion.
        assert "DISABLED" in prompt or "disabled" in prompt.lower()
        # Documented defaults are announced.
        assert "log_gap" in prompt
        assert "balanced" in prompt or "transgenic" in prompt


@pytest.mark.parametrize(("organism", "tool"), [
    ("zebrafish", "zebrahub_de_genes"),
    ("human", "census_de_genes"),
    ("mouse", "census_de_genes"),
])
def test_orchestrator_expression_only_instructions(organism, tool):
    prompt = get_orchestrator_prompt_for_sdk(organism)
    expression = prompt.split("### Expression-only questions", 1)[1].split("###", 1)[0]
    assert tool in expression
    assert "directly" in expression
    assert "reference labels" in expression


@pytest.mark.parametrize(("organism", "de_tool"), [
    ("zebrafish", "de_analysis"),
    ("human", "census_de_genes"),
    ("mouse", "census_de_genes"),
])
def test_biologist_receives_atlas_de_tool_in_default_profile(organism, de_tool, tmp_path, monkeypatch):
    from agenticcre.agent import AgenticCREAgent

    monkeypatch.setattr("agenticcre.agent.tempfile.tempdir", str(tmp_path))
    options = AgenticCREAgent(organism=organism, verbose=False)._build_options("design")
    biologist = options.agents["biologist-agent"]
    assert f"mcp__discovery__{de_tool}" in biologist.tools
    assert "mcp__discovery__*" in options.allowed_tools
    instructions = biologist.prompt.split("### Q2 — Anchor genes", 1)[1].split("### Q3", 1)[0]
    species_clause = "zebrafish" if organism == "zebrafish" else "human and mouse"
    assert any(species_clause in line.lower() and f"{de_tool}(" in line
               for line in instructions.splitlines())
    if organism == "zebrafish":
        atlas_instructions = biologist.prompt.split("### Q1", 1)[1].split("### Q2", 1)[0]
        assert "CELLxGENE Discover" in atlas_instructions
        for tool in ("zebrahub_list_datasets", "zebrahub_list_celltypes", "zebrahub_de_genes"):
            assert tool in atlas_instructions
            assert f"mcp__discovery__{tool}" in biologist.tools


class TestBiologistToolBoundaryD11:
    """D-11 / D-13: activity prediction is the ML scientist's domain.

    ``BIOLOGIST_AGENT_TOOLS`` granted ``predict_activity``,
    ``filter_celltypes`` and ``mammalian_predict`` under a comment reading
    "read-only prediction for pre-screening candidates before handoff",
    which is the act D-11 removed. Live runs used the grant: the biologist
    made 17 ``predict_activity`` calls in the
    ``examples/mhb_16hpf_demo_run`` session and wrote seven
    ``decima_prescreen_*`` keys into its report provenance. See issue #252.

    Lookup tools stay. Confirming that a label exists in the oracle
    vocabulary is the biologist's need; resolving which of the 304 task
    heads are target versus background is the ML scientist's.

    **What these tests establish, and what they do not.** They assert the
    composition of the tool list the SDK hands to the CLI. They do NOT
    prove the biologist cannot call ``predict_activity`` — that depends on
    whether the CLI enforces ``AgentDefinition.tools``, which this repo
    cannot test without a live session. Evidence in the PR body: across
    7997 recorded sub-agent calls no role ever landed an out-of-grant MCP
    call, but the built-in ``Edit`` leaked three times, so built-in grants
    are advisory and the MCP case is unproven rather than confirmed. The
    biologist also keeps ``Bash``, which no tool grant can fence.
    """

    # Removed from the biologist grant to close D-11.
    FORBIDDEN = {"predict_activity", "mammalian_predict", "filter_celltypes"}

    # Kept: label grounding + reference-annotation lookup, no model scores.
    GROUNDING = {
        "list_celltypes",
        "mammalian_list_celltypes",
        "mammalian_known_cres",
    }

    @staticmethod
    def _bare(tools) -> set:
        from agenticcre.hooks import _strip_mcp_prefix
        return {_strip_mcp_prefix(t) for t in tools}

    @pytest.mark.parametrize("organism", ["zebrafish", "human", "mouse"])
    def test_biologist_has_no_prediction_tool(self, organism):
        """The three tools D-11 assigns away from the biologist are absent."""
        tools = self._bare(get_all_agents(organism)["biologist-agent"].tools)
        assert not (tools & self.FORBIDDEN), (
            f"D-11 violated for organism={organism!r}: biologist still holds "
            f"{sorted(tools & self.FORBIDDEN)}"
        )

    @pytest.mark.parametrize("organism", ["zebrafish", "human", "mouse"])
    def test_biologist_holds_no_forward_pass_predictor(self, organism):
        """Property guard, so a future ``decima_predict`` / ``grelu_predict``
        addition to the biologist grant fails here rather than shipping."""
        tools = self._bare(get_all_agents(organism)["biologist-agent"].tools)
        predictors = {
            t for t in tools
            if t == "predict_activity" or t.endswith("_predict")
        }
        assert not predictors, (
            f"organism={organism!r}: biologist holds forward-pass "
            f"predictor(s) {sorted(predictors)}"
        )

    @pytest.mark.parametrize("organism", ["zebrafish", "human", "mouse"])
    def test_biologist_keeps_grounding_tools(self, organism):
        """Guard against over-removal. ``mammalian_list_celltypes`` backs the
        grounding mandate in ``sdk/prompts.py``; ``mammalian_known_cres``
        backs biologist Q3; ``list_celltypes`` is oracle-label grounding."""
        tools = self._bare(get_all_agents(organism)["biologist-agent"].tools)
        assert self.GROUNDING <= tools, (
            f"organism={organism!r}: grounding tools missing "
            f"{sorted(self.GROUNDING - tools)}"
        )

    def test_ml_scientist_still_owns_prediction(self):
        """D-13 assigns the forward pass to the ML scientist."""
        tools = self._bare(get_all_agents("human")["ai-ml-scientist-agent"].tools)
        assert {"predict_activity", "mammalian_predict"} <= tools

    def test_comp_biologist_keeps_offtarget_reprediction(self):
        """D-4: the comp-biologist re-predicts for the off-target audit. This
        change must not touch that grant."""
        tools = self._bare(get_all_agents("human")["comp-biologist-agent"].tools)
        assert {"predict_activity", "mammalian_predict"} <= tools

    def test_orchestrator_roster_does_not_advertise_prediction_to_biologist(self):
        """The roster entry and the code grant drifted apart, which is how the
        contradiction survived. Pin the biologist bullet to the real grant."""
        prompt = get_orchestrator_prompt_for_sdk("zebrafish")
        start = prompt.index("1. **biologist-agent**")
        end = prompt.index("2. **ai-ml-scientist-agent**")
        section = prompt[start:end]
        for name in ("predict_activity", "mammalian_predict"):
            assert name not in section, (
                f"orchestrator roster still offers {name} to the biologist"
            )

    @pytest.mark.parametrize("organism", ["zebrafish", "human", "mouse"])
    def test_serialized_agents_payload_carries_no_predictor(self, organism):
        """Pin the last boundary this repo controls.

        ``claude_agent_sdk/_internal/client.py:96`` serializes each
        ``AgentDefinition`` as
        ``{k: v for k, v in asdict(agent_def).items() if v is not None}``
        and sends it in the ``initialize`` control request, so the list
        asserted here is the exact ``tools`` list the CLI receives. The
        Python SDK does no filtering of its own.

        What happens after that is the Node CLI's business and is NOT
        verified by this test. See the PR body for the evidence on whether
        MCP grants are enforced: 7997 recorded sub-agent calls show no
        out-of-grant MCP call, while the built-in ``Edit`` leaked three
        times, so built-in grants are demonstrably advisory.
        """
        from dataclasses import asdict
        agent_def = get_all_agents(organism)["biologist-agent"]
        payload = {k: v for k, v in asdict(agent_def).items() if v is not None}
        assert "tools" in payload, "tools dropped from the initialize payload"
        bare = self._bare(payload["tools"])
        assert not (bare & self.FORBIDDEN), (
            f"organism={organism!r}: the initialize payload still offers "
            f"{sorted(bare & self.FORBIDDEN)} to the biologist"
        )

    @pytest.mark.parametrize("organism", ["zebrafish", "human", "mouse"])
    def test_biologist_prompt_states_the_boundary(self, organism):
        """Wording regression guard. The shared ``ORGANISM_CONTEXT`` blocks
        still name ``mammalian_predict`` (they are role-shared, and already
        name ``mammalian_optimize`` which the biologist has never held), so
        the biologist prompt must say who owns prediction."""
        prompt = get_all_agents(organism)["biologist-agent"].prompt
        assert "do not run activity prediction" in prompt.lower()


class TestGetAllAgentsMammalianTools:
    """Active role agents can access mammalian MCP tools for human/mouse runs."""

    def test_biologist_has_mammalian_discovery_tools(self):
        agents = get_all_agents("human")
        tools = set(agents["biologist-agent"].tools)
        assert "mcp__mammalian__mammalian_list_celltypes" in tools
        assert "mcp__mammalian__mammalian_known_cres" in tools

    def test_ai_ml_scientist_has_mammalian_design_tools(self):
        agents = get_all_agents("human")
        tools = set(agents["ai-ml-scientist-agent"].tools)
        assert "mcp__mammalian__mammalian_predict" in tools
        assert "mcp__mammalian__mammalian_optimize" in tools
        assert "mammalian_optimize" in agents["ai-ml-scientist-agent"].prompt

    def test_comp_biologist_has_mammalian_readonly_tools(self):
        agents = get_all_agents("human")
        tools = set(agents["comp-biologist-agent"].tools)
        assert "mcp__mammalian__mammalian_predict" in tools
        assert "mcp__mammalian__mammalian_list_celltypes" in tools
        assert "mcp__mammalian__mammalian_optimize" not in tools

    def test_comp_biologist_excludes_removed_motif_placeholders(self):
        tools = set(get_all_agents("zebrafish")["comp-biologist-agent"].tools)

        assert "mcp__analysis__motif_scan" not in tools
        assert "mcp__analysis__motif_interpret" not in tools
        assert "mcp__analysis__fimo_scan" in tools
        assert "mcp__analysis__jaspar_scan" in tools


class TestGetAllSpecialists:
    """Tests for get_all_specialists()."""

    def test_returns_three_specialists(self):
        specs = get_all_specialists("zebrafish")
        assert len(specs) == 3

    def test_specialist_names(self):
        specs = get_all_specialists("zebrafish")
        assert "design-specialist" in specs
        assert "analysis-specialist" in specs
        assert "validation-specialist" in specs

    def test_no_tool_overlap_between_opt_and_analysis(self):
        """Optimization tools should only be on design specialist."""
        specs = get_all_specialists("zebrafish")
        design_tools = set(specs["design-specialist"].tools)
        analysis_tools = set(specs["analysis-specialist"].tools)
        validation_tools = set(specs["validation-specialist"].tools)

        # Only design should have optimization tools
        opt_in_analysis = [t for t in analysis_tools if "optimization" in t]
        opt_in_validation = [t for t in validation_tools if "optimization" in t]
        assert len(opt_in_analysis) == 0
        assert len(opt_in_validation) == 0


class TestToolNameFormat:
    """Tests that MCP tool names follow the correct format."""

    def test_design_tools_format(self):
        for tool_name in DESIGN_SPECIALIST_TOOLS:
            parts = tool_name.split("__")
            assert len(parts) == 3, f"Tool {tool_name} should have format mcp__server__name"
            assert parts[0] == "mcp"
            assert parts[1] in ("prediction", "optimization", "analysis", "discovery", "mammalian")

    def test_analysis_tools_format(self):
        for tool_name in ANALYSIS_SPECIALIST_TOOLS:
            parts = tool_name.split("__")
            assert len(parts) == 3
            assert parts[0] == "mcp"

    def test_validation_tools_format(self):
        for tool_name in VALIDATION_SPECIALIST_TOOLS:
            parts = tool_name.split("__")
            assert len(parts) == 3
            assert parts[0] == "mcp"


class TestStepLogProtocol:
    """The record_step protocol prompt block injected into each role.

    PR #137 follow-up: tightened the tight-loop exemption boundary
    after the Opus 4.7 no-ISM dry-run (job 32797549) showed the
    comp-biologist treating per-candidate motif scans as a tight loop
    and dropping coverage to 53%.
    """

    def test_clarified_exemption_text_present_for_all_roles(self):
        from agenticcre.sdk_agents import _step_log_protocol
        for role in ("biologist", "ai-ml-scientist", "comp-biologist"):
            text = _step_log_protocol(role)
            # Old wording removed
            assert "Trivial lookup calls inside a tight loop" not in text, (
                f"role={role!r}: stale tight-loop wording still present"
            )
            # New "IDENTICAL-args" wording present
            assert "IDENTICAL-args" in text
            # Explicit "different args" rule present (collapse whitespace
            # for the line-wrapped phrase)
            collapsed = " ".join(text.split())
            assert "different gene, different motif DB" in collapsed
            assert "Same tool name, different args" in collapsed

    def test_comp_biologist_gets_addendum(self):
        from agenticcre.sdk_agents import _step_log_protocol
        cb = _step_log_protocol("comp-biologist")
        assert "Comp-biologist note" in cb
        assert "per-candidate" in cb.lower()
        assert "NOT a tight loop" in cb

    def test_other_roles_do_not_get_comp_biologist_addendum(self):
        from agenticcre.sdk_agents import _step_log_protocol
        for role in ("biologist", "ai-ml-scientist"):
            text = _step_log_protocol(role)
            assert "Comp-biologist note" not in text, (
                f"role={role!r} should not see the comp-biologist addendum"
            )


class TestCompBiologistVerdictLogic:
    """Verdict-divergence fix: two prompt clauses added to the
    comp-biologist after the two no-ISM dry-runs (jobs 32797549 and
    32956440) produced opposite has_blocking_issues verdicts on the
    same task. Tests document the deterministic-gate intent."""

    def _prompt(self):
        from agenticcre.sdk_agents import get_comp_biologist_agent
        return get_comp_biologist_agent("zebrafish").prompt

    def test_motif_scan_runs_regardless_of_expression(self):
        """Step 1 must mandate motif scanning even when expression is
        uniformly low — the motif profile carries signal independent
        of the predictor's resolution."""
        p = self._prompt()
        collapsed = " ".join(p.split())
        # Header tag in Step 1
        assert "Step 1 — Motif scan (ALWAYS" in p
        # Explicit "every sequence regardless of expression" instruction
        assert "Run this step on EVERY sequence, regardless of its expression" in collapsed
        # "Do not skip motif scanning for low-scoring candidates"
        assert "Do not skip motif scanning for low-scoring candidates" in collapsed

    def test_uniform_endogenous_weakness_does_not_fire_blocking(self):
        """The pattern 'all candidates uniformly low' must record as
        MEDIUM model_resolution_uniform — not fire the revise gate."""
        p = self._prompt()
        collapsed = " ".join(p.split())
        assert "Uniform-endogenous-weakness pattern (do NOT fire blocking)" in p
        # The new issue type name is documented
        assert "model_resolution_uniform" in p
        assert "MEDIUM" in collapsed
        # Explicit "redelegation cannot help" justification
        assert "Redelegation cannot help" in collapsed
        # And explicit list of issues that DO still fire
        assert "issues that DO still fire blocking even when expression is uniformly weak" in collapsed

    def test_has_blocking_issues_gate_is_deterministic(self):
        """The verdict gate must be defined as a rule, not a judgement —
        directly addresses the run-to-run divergence."""
        p = self._prompt()
        collapsed = " ".join(p.split())
        assert "deterministic gate" in collapsed.lower()
        # Both halves of the gate condition spelled out
        assert "severity == \"HIGH\"" in collapsed
        assert "a redesign could plausibly fix it" in collapsed
        # Explicit anti-override clause
        assert "do NOT override the rule above" in collapsed

    def test_blocking_issue_types_enumerated_in_schema_section(self):
        """Required-fields section lists the new model_resolution_uniform
        type so the agent knows it's a valid issue type."""
        p = self._prompt()
        # Schema docstring lists the five known types
        for t in ("expression_too_weak", "off_target_dominant",
                  "ood_outlier", "missing_driver_motifs",
                  "model_resolution_uniform"):
            assert t in p, f"issue type {t!r} missing from schema docstring"

    def test_other_roles_unaffected(self):
        """The verdict-logic edits are comp-biologist-only — other role
        prompts should not contain the new clauses."""
        from agenticcre.sdk_agents import (
            get_biologist_agent, get_ai_ml_scientist_agent,
        )
        for fn in (get_biologist_agent, get_ai_ml_scientist_agent):
            p = fn("zebrafish").prompt
            assert "Uniform-endogenous-weakness pattern" not in p
            assert "model_resolution_uniform" not in p


class TestBaselinePrompt:
    """Fair-minimal no-harness baseline prompt (spec §5.2)."""

    @pytest.mark.parametrize("organism,fact", [
        ("zebrafish", "GRCz11"), ("human", "hg38"), ("mouse", "mm10"),
    ])
    def test_includes_organism_facts(self, organism, fact):
        # Matched organism facts present for every organism.
        assert fact in get_baseline_prompt_for_sdk(organism)

    @pytest.mark.parametrize("organism", ["zebrafish", "human", "mouse"])
    def test_includes_non_interactive_sentence(self, organism):
        prompt = get_baseline_prompt_for_sdk(organism)
        assert "do not ask clarifying questions" in prompt.lower()

    @pytest.mark.parametrize("organism", ["zebrafish", "human", "mouse"])
    def test_mentions_tools_and_output(self, organism):
        prompt = get_baseline_prompt_for_sdk(organism)
        assert "tool" in prompt.lower()
        assert "sequence" in prompt.lower()

    @pytest.mark.parametrize("organism", ["zebrafish", "human", "mouse"])
    def test_excludes_orchestration_blocks(self, organism):
        # Must hold for EVERY organism. The human/mouse ORGANISM_CONTEXT
        # ["context"] prose embeds the Census clarification gate, so these
        # load-bearing sentinels (AskUserQuestion / ToolSearch / "Apply this
        # gate" / "disambiguation") pin that the baseline uses facts-only and
        # never leaks orchestration. They FAIL if the gate prose is reintroduced.
        prompt = get_baseline_prompt_for_sdk(organism)
        for sentinel in (
            "biologist-agent", "Design Plan Confirmation", "Clarification gate",
            "AskUserQuestion", "ToolSearch", "Apply this gate",
            "log_gap",  # REGULATORY_DESIGN_KNOWLEDGE sentinel
        ):
            assert sentinel not in prompt, (
                f"{sentinel!r} leaked into the {organism} baseline prompt"
            )
        assert "MASTER" not in prompt.upper()
        assert "disambiguation" not in prompt.lower()
