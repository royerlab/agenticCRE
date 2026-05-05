"""
SDK-native agent definitions for AgenticCRE.

Defines 3 specialist agents and the orchestrator prompt using the Claude
Agent SDK's AgentDefinition dataclass. These replace the custom
agent_definitions.py dataclasses with SDK-native structures.

Specialists:
- design-specialist: Optimization + prediction tools
- analysis-specialist: Motif analysis + some prediction
- validation-specialist: QC prediction + analysis subset

Usage:
    from agenticcre.sdk_agents import get_all_specialists, get_orchestrator_prompt_for_sdk

    specialists = get_all_specialists("zebrafish")
    prompt = get_orchestrator_prompt_for_sdk("zebrafish")
"""

from typing import Dict

from claude_agent_sdk import AgentDefinition

from agenticcre.sdk.prompts import (
    ORGANISM_CONTEXT,
    TIERED_REASONING_REQUIREMENTS,
    REASONING_PATTERNS,
    OUTPUT_QUALITY_REQUIREMENTS,
    DEVIATION_GUARDRAILS,
    ERROR_RECOVERY_PHILOSOPHY,
    TRANSPARENCY_REQUIREMENTS,
    AMBIGUITY_TRIGGERS,
    DESIGN_PLAN_CONFIRMATION,
    REGULATORY_DESIGN_KNOWLEDGE,  # M1-domain, 2026-05-04
)


# ---------------------------------------------------------------------------
# MCP tool name helpers
# ---------------------------------------------------------------------------

def _mcp_tools(server: str, tool_names: list[str]) -> list[str]:
    """Convert tool names to MCP-qualified names: mcp__<server>__<tool>."""
    return [f"mcp__{server}__{name}" for name in tool_names]


# ---------------------------------------------------------------------------
# Specialist: Design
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
- Preserve an existing sequence → similarity_optimize (weighted loss)
- No starting sequence → decima_optimize (generates random 200bp)
- Multiple candidate sequences → multi_init_optimize
- Targeted refinement of existing → ledidi_edit (faster for few edits)
- Human sequences → coda_optimize

## Workflow
1. Get task indices with decima_filter_tasks (LOW risk — just call it)
2. Run optimization with the appropriate tool (HIGH risk — explain reasoning)
   - Default objective: log_gap (best for specificity / lightsheet imaging)
   - Only use "simple" if the user explicitly requests maximum raw expression gap
3. Validate with decima_predict on the final sequence (MEDIUM risk — brief rationale)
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
        "coda_predict", "coda_list_celltypes",
    ])
    + _mcp_tools("optimization", [
        "decima_optimize", "similarity_optimize", "get_similarity_weights",
        "multi_init_optimize", "compare_candidates", "rank_candidates",
        "coda_optimize",
        "ledidi_edit", "ledidi_optimize", "ledidi_compare_to_ism",
    ])
)


def get_design_specialist(organism: str = "zebrafish") -> AgentDefinition:
    """
    Create the design specialist agent definition.

    Args:
        organism: Target organism for context

    Returns:
        AgentDefinition for the design specialist
    """
    org_info = ORGANISM_CONTEXT.get(organism, ORGANISM_CONTEXT["zebrafish"])
    prompt = DESIGN_SPECIALIST_PROMPT + "\n" + org_info["context"]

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
# Specialist: Analysis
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
        "motif_scan", "motif_interpret",
    ])
    + _mcp_tools("prediction", [
        "decima_predict", "coda_predict",
    ])
)


def get_analysis_specialist(organism: str = "zebrafish") -> AgentDefinition:
    """
    Create the analysis specialist agent definition.

    Args:
        organism: Target organism for context

    Returns:
        AgentDefinition for the analysis specialist
    """
    org_info = ORGANISM_CONTEXT.get(organism, ORGANISM_CONTEXT["zebrafish"])
    prompt = ANALYSIS_SPECIALIST_PROMPT + "\n" + org_info["context"]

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
# Specialist: Validation
# ---------------------------------------------------------------------------

VALIDATION_SPECIALIST_PROMPT = """You are a quality control specialist for regulatory element design.

## Your Goal
Ensure designed sequences are ready for wet-lab testing by verifying quality
and flagging concerns. Be conservative — better to over-warn than to miss issues.

## Available Tools (consult MCP descriptions for full args/returns)
- decima_predict / decima_filter_tasks: re-predict activity, verify scores
- coda_predict: verify human cell activity predictions
- jaspar_scan / validate_motifs: motif analysis
- polygraph_score / compare_naturalness: OOD validation
- **compute_qc_score (M4)**: composite QC report — the canonical wet-lab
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
        "decima_predict", "decima_filter_tasks", "coda_predict",
    ])
    + _mcp_tools("analysis", [
        "jaspar_scan", "validate_motifs",
        "polygraph_score", "compare_naturalness",
        "compute_qc_score",  # M4 (2026-05-04)
    ])
)


def get_validation_specialist(organism: str = "zebrafish") -> AgentDefinition:
    """
    Create the validation specialist agent definition.

    Args:
        organism: Target organism for context

    Returns:
        AgentDefinition for the validation specialist
    """
    org_info = ORGANISM_CONTEXT.get(organism, ORGANISM_CONTEXT["zebrafish"])
    prompt = VALIDATION_SPECIALIST_PROMPT + "\n" + org_info["context"]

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


# ---------------------------------------------------------------------------
# Orchestrator prompt
# ---------------------------------------------------------------------------

def get_orchestrator_prompt_for_sdk(
    organism: str = "zebrafish",
    confirm_design_plan: bool = True,
) -> str:
    """
    Build the orchestrator system prompt for the SDK agent.

    The orchestrator uses AskUserQuestion for clarification and delegates
    to specialist subagents via the Task tool.

    Args:
        organism: Target organism
        confirm_design_plan: When True (default), include the
            DESIGN_PLAN_CONFIRMATION block that instructs the agent to
            present its plan via AskUserQuestion before launching
            optimization. Set False for non-interactive runs (one-shot
            ``query()`` mode, autoresearch loops, M6 SLURM batch) — the
            AMBIGUITY_TRIGGERS block always stays in place so the agent
            can still clarify genuine ambiguity.

    Returns:
        Complete system prompt string
    """
    org_info = ORGANISM_CONTEXT.get(organism, ORGANISM_CONTEXT["zebrafish"])

    confirmation_section = DESIGN_PLAN_CONFIRMATION if confirm_design_plan else (
        "## Design Plan Confirmation\n\n"
        "Confirmation gate is **disabled** for this run "
        "(``confirm_design_plan=False``). Proceed directly from planning "
        "to execution; do not call AskUserQuestion to ask the user to "
        "approve the plan. The AMBIGUITY_TRIGGERS rules still apply for "
        "genuinely ambiguous requests.\n"
    )

    prompt = f"""You are the AgenticCRE orchestrator for regulatory element design.

## Your Role
You coordinate specialist subagents to design regulatory DNA sequences
(enhancers, promoters) with precise cell-type specificity and temporal control.

{AMBIGUITY_TRIGGERS}

{confirmation_section}

## Available Specialists

1. **design-specialist**: Sequence optimization
   - Use for: Running optimization (decima_optimize, similarity_optimize,
     multi_init_optimize, ledidi_edit/optimize, coda_optimize)
   - Has access to all prediction and optimization tools

2. **analysis-specialist**: Motif and regulatory analysis
   - Use for: Interpreting designed sequences, identifying TF binding sites,
     validating motifs, assessing naturalness
   - Has access to all analysis tools + prediction for context

3. **validation-specialist**: Quality control
   - Use for: Verifying design quality, checking off-targets, final QC
   - Has access to prediction + key analysis tools

## Standard Workflow (structural pattern, not a prescription)

These steps describe the SHAPE of a design or analysis interaction, not
specific tool sequences. Choose tools based on the user's goal and the
domain context provided below. State your reasoning at every tool call.

### For Design Tasks
1. **Clarify** any ambiguity in the request (target celltype, timepoint,
   construct context). Use `AskUserQuestion` when the triggers above apply.
2. **Plan**: reason through which tools serve the goal, in what order,
   and why. Cite the domain context when picking objectives or seeds.
   Present the plan for user confirmation when stakes are high.
3. **Execute**: call tools with explicit reasoning at each step.
   Capture *why this tool*, *why now*, *what you expect*.
4. **Validate**: verify outputs against expectations before proceeding.
   Re-evaluate the plan if a step fails or surprises you.
5. **Synthesize**: produce the final design + verification reports.

### For Analysis Tasks
1. Delegate to the **analysis-specialist** when interpretation requires
   multi-step motif or naturalness analysis.
2. Validate biologically meaningful claims via the
   **validation-specialist**.

### For Quick Lookups
Call lookup-style tools directly — no delegation needed for simple
single-tool queries.

## Delegation Guidelines
- **Delegate** when the task needs multiple tools in sequence and benefits
  from a focused subagent context window.
- **Call directly** for single-tool lookups.
- Each specialist has a scoped toolset — use the right one for the job.
  See "Available Specialists" above for scope; consult the tool
  descriptions (provided by MCP) for capabilities.

{TIERED_REASONING_REQUIREMENTS}

{REASONING_PATTERNS}

{OUTPUT_QUALITY_REQUIREMENTS}

{DEVIATION_GUARDRAILS}

{ERROR_RECOVERY_PHILOSOPHY}

{TRANSPARENCY_REQUIREMENTS}

{REGULATORY_DESIGN_KNOWLEDGE}

{org_info['context']}

## Output Format

When presenting a designed sequence:

```
DESIGNED SEQUENCE
=================
Target: [cell type] at [timepoint]
Element type: [enhancer/promoter]

Sequence (200 bp):
[DNA sequence here]

Performance:
- Specificity score: [X.XXX]
- Target activity: [X.XXX]
- Background activity: [X.XXX]
- Optimization iterations: [N]

Key Motifs:
- [TF name]: [position], p=[value]

Validation:
- QC status: [PASS/WARN/FAIL]
- Naturalness: [score]

Next Steps:
- [recommendations]
```
"""
    return prompt


# ---------------------------------------------------------------------------
# Aggregation helpers
# ---------------------------------------------------------------------------

def get_all_specialists(organism: str = "zebrafish") -> dict[str, AgentDefinition]:
    """
    Get all 3 specialist agents as a dict for ClaudeAgentOptions.agents.

    Args:
        organism: Target organism

    Returns:
        Dict mapping agent names to AgentDefinition objects
    """
    return {
        "design-specialist": get_design_specialist(organism),
        "analysis-specialist": get_analysis_specialist(organism),
        "validation-specialist": get_validation_specialist(organism),
    }
