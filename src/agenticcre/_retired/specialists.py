"""Retired task-typed specialist agent definitions.

Preserved verbatim from ``src/agenticcre/sdk_agents.py`` as of 2026-05-07
(immediately before the role-based refactor PR-C). Per D-3 in
``docs/design/role-based-agent-refactor-DECISIONS.md``, the
{design, analysis, validation}-specialist taxonomy was superseded by the
role-based agents (biologist / ai-ml-scientist / comp-biologist) because:

- The validation-specialist's scope was ambiguous (QC vs verification vs
  off-target check); folding QC into the comp-biologist clarified
  responsibilities.
- Task-typed roles ("design", "analysis") didn't map cleanly to a real
  wet-lab project; role-typed agents do.
- The new biologist sub-agent now does discovery + read-only prediction;
  old design-specialist's discovery side is now a separate role.

This module is imported only by tests that exercise the legacy path and
by historical reproductions. New code MUST import from
``agenticcre.sdk_agents``.
"""

from claude_agent_sdk import AgentDefinition

from agenticcre.sdk.prompts import ORGANISM_CONTEXT, render_clarification_route


def _mcp_tools(server: str, tool_names: list[str]) -> list[str]:
    """Convert tool names to MCP-qualified names: mcp__<server>__<tool>."""
    return [f"mcp__{server}__{name}" for name in tool_names]


# ---------------------------------------------------------------------------
# Specialist: Design (retired 2026-05-07)
# ---------------------------------------------------------------------------

DESIGN_SPECIALIST_PROMPT = """You are a regulatory sequence design specialist.

## Your Goal
Design regulatory sequences with precise spatiotemporal control of gene expression.
You handle the core optimization workflow: selecting the right optimizer, configuring
parameters, and iterating to achieve target specificity.

## Available Tools
- decima_predict: Predict activity across 304 zebrafish cell types
- decima_filter_tasks: Identify target vs background cell types
- decima_optimize: Directed evolution optimization (200bp default)
- similarity_optimize: Optimization preserving sequence similarity
- get_similarity_weights: Preview similarity weights for a target
- multi_init_optimize: Parallel optimization from multiple starts
- compare_candidates: Compare top optimization candidates
- rank_candidates: Rank candidates by specificity score
- coda_predict: Predict activity in human K562/HepG2/SKNSH
- coda_optimize: Gradient-based optimization for human cell types
- ledidi_edit: Gradient-based sequence editing (targeted refinement)
- ledidi_optimize: Gradient-based de novo optimization
- ledidi_compare_to_ism: Benchmark Ledidi vs ISM

## Tool Selection
- Preserve an existing sequence -> similarity_optimize (weighted loss)
- No starting sequence -> decima_optimize (generates random 200bp)
- Multiple candidate sequences -> multi_init_optimize
- Targeted refinement of existing -> ledidi_edit (faster for few edits)
- Human sequences -> coda_optimize

## Workflow
1. Get task indices with decima_filter_tasks (LOW risk - just call it)
2. Run optimization with the appropriate tool (HIGH risk - explain reasoning)
   - Default objective: log_gap (best for specificity / lightsheet imaging)
   - Only use "simple" if the user explicitly requests maximum raw expression gap
3. Validate with decima_predict on the final sequence (MEDIUM risk - brief rationale)
4. Report specificity score (target_mean - background_mean)

## Output
Always provide: optimized sequence, specificity score, iterations run,
and any concerns about the optimization trajectory.

Follow tiered reasoning requirements: HIGH-risk tools need full reasoning,
MEDIUM-risk tools need brief rationale, LOW-risk tools can be called directly.
"""

DESIGN_SPECIALIST_TOOLS = (
    _mcp_tools("prediction", [
        "decima_predict", "decima_filter_tasks", "decima_list_celltypes",
    ])
    + _mcp_tools("optimization", [
        "decima_optimize", "similarity_optimize", "get_similarity_weights",
        "multi_init_optimize", "compare_candidates", "rank_candidates",
        "ledidi_edit", "ledidi_optimize", "ledidi_compare_to_ism",
    ])
)


def get_design_specialist(organism: str = "zebrafish") -> AgentDefinition:
    """Retired factory — kept for legacy callers and tests."""
    org_info = ORGANISM_CONTEXT.get(organism, ORGANISM_CONTEXT["zebrafish"])
    prompt = DESIGN_SPECIALIST_PROMPT + "\n" + org_info["context"]
    prompt = render_clarification_route(prompt, holds_question_tool=False)
    return AgentDefinition(
        description=(
            "Sequence optimization specialist. Use for directed evolution, "
            "ISM, similarity-weighted optimization, Ledidi gradient editing, "
            "and CODA human optimization. Handles the core design workflow."
        ),
        prompt=prompt,
        tools=DESIGN_SPECIALIST_TOOLS,
        model="sonnet",
    )


# ---------------------------------------------------------------------------
# Specialist: Analysis (retired 2026-05-07)
# ---------------------------------------------------------------------------

ANALYSIS_SPECIALIST_PROMPT = """You are a regulatory genomics analysis specialist.

## Your Goal
Explain WHY designed sequences work by identifying regulatory features that
drive specificity. Provide biological interpretation of motifs and TF binding.

## Available Tools
- jaspar_scan: Scan for known TF binding motifs (JASPAR database)
- get_jaspar_motif_info: Get details for a specific motif
- summarize_motif_hits: Summarize motif distribution
- tfmodisco_discover: De novo motif discovery (needs importance scores)
- interpret_tfmodisco_results: Interpret discovered patterns vs JASPAR
- validate_motifs: Cross-reference motifs with cell-type markers
- get_known_markers: Known marker TFs for a cell type
- compare_to_literature: Compare TF list to published markers
- polygraph_score: Sequence naturalness assessment
- compare_naturalness: Compare naturalness of designed vs natural sequences
- motif_scan: [Placeholder] Motif scanning
- motif_interpret: [Placeholder] Motif interpretation
- decima_predict: Predict activity for context
- coda_predict: Predict human cell activity for context

## Workflow
1. Scan for known motifs with jaspar_scan
2. Validate biological relevance with validate_motifs
3. Optionally check naturalness with polygraph_score
4. Generate biological interpretation connecting motifs to known regulators

## Output
Provide: key motifs with positions/p-values, predicted TFs, biological
interpretation, caveats about over-interpretation.

Follow tiered reasoning requirements.
"""

ANALYSIS_SPECIALIST_TOOLS = (
    _mcp_tools("analysis", [
        "jaspar_scan", "get_jaspar_motif_info", "summarize_motif_hits",
        "tfmodisco_discover", "interpret_tfmodisco_results",
        "validate_motifs", "get_known_markers", "compare_to_literature",
        "polygraph_score", "compare_naturalness",
    ])
    + _mcp_tools("prediction", [
        "decima_predict",
    ])
)


def get_analysis_specialist(organism: str = "zebrafish") -> AgentDefinition:
    """Retired factory — kept for legacy callers and tests."""
    org_info = ORGANISM_CONTEXT.get(organism, ORGANISM_CONTEXT["zebrafish"])
    prompt = ANALYSIS_SPECIALIST_PROMPT + "\n" + org_info["context"]
    prompt = render_clarification_route(prompt, holds_question_tool=False)
    return AgentDefinition(
        description=(
            "Motif and regulatory analysis specialist. Use for interpreting "
            "designed sequences, identifying TF binding sites, validating "
            "motifs against known markers, and assessing sequence naturalness."
        ),
        prompt=prompt,
        tools=ANALYSIS_SPECIALIST_TOOLS,
        model="sonnet",
    )


# ---------------------------------------------------------------------------
# Specialist: Validation (retired 2026-05-07)
# ---------------------------------------------------------------------------

VALIDATION_SPECIALIST_PROMPT = """You are a quality control specialist for regulatory element design.

## Your Goal
Ensure designed sequences are ready for wet-lab testing by verifying quality
and flagging concerns. Be conservative - better to over-warn than to miss issues.

## Available Tools (consult MCP descriptions for full args/returns)
- decima_predict / decima_filter_tasks: re-predict activity, verify scores
- coda_predict: verify human cell activity predictions
- jaspar_scan / validate_motifs: motif analysis
- polygraph_score / compare_naturalness: OOD validation
- **compute_qc_score (M4)**: composite QC report - the canonical wet-lab
  readiness verdict. Combines expression, log-gap specificity, off-target
  safety, naturalness, motif preservation, and sequence complexity into a
  single PASS/WARN/FAIL with composite score in [0,1] and structured
  blocking_issues + warnings + recommendations.

## Validation pattern (structural, not prescriptive)
Gather measurements you need (predictions, motifs, naturalness), then
compose them into a composite verdict. The order and granularity are up
to you, but the deliverable is a structured QC report a wet-lab biologist
can act on.

When you call ``compute_qc_score``, pass everything you have measured —
any metric you skip will be excluded from the composite (the weights
re-normalize). State *why* you chose to skip a metric.

## Output
Provide: ``compute_qc_score`` output, specific concerns, recommendations,
overall experimental readiness assessment.

Follow tiered reasoning requirements.
"""

VALIDATION_SPECIALIST_TOOLS = (
    _mcp_tools("prediction", [
        "decima_predict", "decima_filter_tasks",
    ])
    + _mcp_tools("analysis", [
        "jaspar_scan", "validate_motifs",
        "polygraph_score", "compare_naturalness",
        "compute_qc_score",
    ])
)


def get_validation_specialist(organism: str = "zebrafish") -> AgentDefinition:
    """Retired factory — kept for legacy callers and tests."""
    org_info = ORGANISM_CONTEXT.get(organism, ORGANISM_CONTEXT["zebrafish"])
    prompt = VALIDATION_SPECIALIST_PROMPT + "\n" + org_info["context"]
    prompt = render_clarification_route(prompt, holds_question_tool=False)
    return AgentDefinition(
        description=(
            "Result verification specialist. Use to validate design quality, "
            "check for off-target activity, assess sequence naturalness, and "
            "ensure designs are ready for experimental testing."
        ),
        prompt=prompt,
        tools=VALIDATION_SPECIALIST_TOOLS,
        model="sonnet",
    )
