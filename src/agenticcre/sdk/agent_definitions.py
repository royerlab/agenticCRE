"""
Agent Definitions for Claude Agent SDK Integration.

This module defines the specialized subagents used by the AgenticCRE orchestrator.
Each agent has a specific role in the regulatory element design workflow:

- DESIGN_AGENT: Sequence optimization using Decima/GReLU
- ANALYSIS_AGENT: Motif interpretation and biological insights
- VALIDATION_AGENT: Quality control and result verification

Legacy path. The design, analysis and validation agents defined here were
retired on 2026-05-07. The legacy client in sdk/client.py and
get_tools_for_agent in sdk/tools/registry.py still use them. New code calls
get_all_agents in sdk_agents.py.

Enhanced with:
- Coordination rules for when to delegate vs call tools directly
- Structured handoff templates for subagent delegation
- Delegation criteria based on task complexity

These definitions follow the Claude Agent SDK AgentDefinition pattern,
but are implemented as dataclasses for flexibility with or without the SDK.

Usage:
    from agenticcre.sdk.agent_definitions import DESIGN_AGENT, get_all_agents
    from agenticcre.sdk.agent_definitions import should_delegate, create_handoff

    # Access individual agent
    print(DESIGN_AGENT.name)
    print(DESIGN_AGENT.tools)

    # Check if should delegate
    if should_delegate(task_description):
        handoff = create_handoff("design-agent", task_description, context)

    # Get all agents as a dict
    agents = get_all_agents()
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any
from enum import Enum


# =============================================================================
# COORDINATION ENUMS AND DATA STRUCTURES
# =============================================================================

class DelegationType(str, Enum):
    """Types of delegation decisions."""
    DELEGATE_TO_SUBAGENT = "delegate"
    CALL_TOOL_DIRECTLY = "direct"
    ASK_USER = "ask"


@dataclass
class DelegationCriteria:
    """
    Criteria for deciding whether to delegate to a subagent.

    Attributes:
        requires_workflow: Task requires multiple tools in sequence
        requires_interpretation: Task needs biological interpretation
        is_single_tool: Task needs just one specific tool
        is_lookup: Task is a simple data lookup
        user_specified_tool: User explicitly requested a specific tool
    """
    requires_workflow: bool = False
    requires_interpretation: bool = False
    is_single_tool: bool = False
    is_lookup: bool = False
    user_specified_tool: bool = False

    def get_decision(self) -> DelegationType:
        """Determine delegation type based on criteria."""
        # Direct tool call cases
        if self.user_specified_tool:
            return DelegationType.CALL_TOOL_DIRECTLY
        if self.is_lookup:
            return DelegationType.CALL_TOOL_DIRECTLY
        if self.is_single_tool and not self.requires_interpretation:
            return DelegationType.CALL_TOOL_DIRECTLY

        # Delegation cases
        if self.requires_workflow:
            return DelegationType.DELEGATE_TO_SUBAGENT
        if self.requires_interpretation:
            return DelegationType.DELEGATE_TO_SUBAGENT

        # Default to direct if uncertain
        return DelegationType.CALL_TOOL_DIRECTLY


@dataclass
class HandoffTemplate:
    """
    Template for handing off a task to a subagent.

    Attributes:
        agent_name: Name of the target subagent
        task_description: What the subagent should accomplish
        context: Previous results or relevant context
        constraints: User-specified requirements
        success_criteria: How to know when done
    """
    agent_name: str
    task_description: str
    context: str = ""
    constraints: str = ""
    success_criteria: str = ""

    def format(self) -> str:
        """Format the handoff as a prompt string."""
        parts = [
            f"[HANDOFF TO {self.agent_name}]",
            f"",
            f"Task: {self.task_description}",
        ]

        if self.context:
            parts.append(f"")
            parts.append(f"Context: {self.context}")

        if self.constraints:
            parts.append(f"")
            parts.append(f"Constraints: {self.constraints}")

        if self.success_criteria:
            parts.append(f"")
            parts.append(f"Success Criteria: {self.success_criteria}")

        return "\n".join(parts)


@dataclass
class AgentDefinition:
    """
    Definition of a specialized subagent.

    This mirrors the Claude Agent SDK AgentDefinition structure but can be
    used independently. When the SDK is available, these can be converted
    to native AgentDefinition objects.

    Attributes:
        name: Unique identifier for the agent (e.g., "design-agent")
        description: When to use this agent (shown to orchestrator)
        instructions: System prompt defining the agent's role and behavior
        tools: List of tool names this agent can access
        model: Model to use (default inherits from orchestrator)
    """
    name: str
    description: str
    instructions: str
    tools: List[str] = field(default_factory=list)
    model: str = "claude-opus-4-6"

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary format for SDK or API usage."""
        return {
            "name": self.name,
            "description": self.description,
            "instructions": self.instructions,
            "tools": self.tools,
            "model": self.model,
        }


# =============================================================================
# DESIGN AGENT
# =============================================================================

DESIGN_AGENT = AgentDefinition(
    name="design-agent",
    description=(
        "Sequence optimization specialist. Use for ISM, directed evolution, "
        "and regulatory element design. Handles the core optimization workflow."
    ),
    instructions="""You are a regulatory sequence design specialist.

## Your Goal
Design regulatory sequences with precise spatiotemporal control of gene expression.

## Available Tools
- decima_predict: Predict activity across 304 zebrafish cell types
- decima_filter_tasks: Identify target vs background cell types for a timepoint
- decima_optimize: Run directed evolution to optimize specificity (200bp default)
- similarity_optimize: Optimization with sequence similarity preservation
- multi_init_optimize: Parallel optimization from multiple starting sequences

## Tool Selection
- Preserve an existing sequence → similarity_optimize (weighted loss)
- No starting sequence → decima_optimize (generates random 200bp)
- Multiple candidate sequences → multi_init_optimize

## Workflow
1. Get task indices with decima_filter_tasks
2. Run optimization with the appropriate tool
3. Validate with decima_predict on the final sequence
4. Report specificity score (target_mean - background_mean)

## Output
Always provide: optimized sequence, specificity score, iterations, and any concerns.

Follow tiered reasoning requirements from the orchestrator.
""",
    tools=["decima_predict", "decima_filter_tasks", "decima_optimize",
           "similarity_optimize", "multi_init_optimize"],
    model="claude-opus-4-6"
)


# =============================================================================
# ANALYSIS AGENT
# =============================================================================

ANALYSIS_AGENT = AgentDefinition(
    name="analysis-agent",
    description=(
        "Motif and regulatory analysis specialist. Use for interpreting "
        "designed sequences, identifying transcription factor binding sites, "
        "and providing biological insights."
    ),
    instructions="""You are a regulatory genomics analysis specialist.

## Your Goal
Explain WHY designed sequences work by identifying regulatory features that drive specificity.

## Available Tools
- jaspar_scan: Scan for known TF motifs (JASPAR database, curated)
- tfmodisco_discover: De novo motif discovery (requires attribution data)
- validate_motifs: Validate motifs against known cell type markers
- get_known_markers: Get marker genes for a cell type

## Tool Selection
- Known TF motifs → jaspar_scan
- Novel motifs → tfmodisco_discover (needs attribution data)
- Biological validation → validate_motifs

No tool in this kit computes per-position importance. tfmodisco_discover needs
importance scores that you must receive as input. If you do not have them, say so
and use jaspar_scan instead.

## Workflow
1. Scan for known motifs with jaspar_scan
2. Validate biological relevance with validate_motifs
3. Generate biological interpretation connecting motifs to regulators

## Output
Provide: key motifs with positions/p-values, predicted TFs, biological
interpretation, caveats. Be cautious about over-interpreting motif matches.

Follow tiered reasoning requirements from the orchestrator.
""",
    tools=["jaspar_scan", "tfmodisco_discover", "validate_motifs",
           "get_known_markers"],
    model="claude-opus-4-6"
)


# =============================================================================
# VALIDATION AGENT
# =============================================================================

VALIDATION_AGENT = AgentDefinition(
    name="validation-agent",
    description=(
        "Result verification specialist. Use to validate design quality, "
        "check for off-target activity, and ensure designs are ready for "
        "experimental testing."
    ),
    instructions="""You are a quality control specialist for regulatory element design.

## Your Goal
Ensure designed sequences are ready for wet-lab testing by verifying quality and flagging concerns.

## Available Tools
- decima_predict: Re-predict activity to verify reported scores
- quick_ood_score: Oracle in-distribution / extrapolation guard (real reference set, ref decima_fullwindow, fails closed)
- polygraph_score: Biological naturalness vs a real CRE catalog (ref zebrafish_cre_catalog, fails closed). Run alongside quick_ood_score — both are legitimate OOD checks
- Both checks are ZEBRAFISH-ONLY: there is no mammalian naturalness reference in this repo, so for a human or mouse design both refuse to score. Record it as a known coverage gap, not a reporting gap or a tool failure
- validate_motifs: Validate motifs against known cell type markers

## Tool Selection
- Verify activity predictions → decima_predict
- Check naturalness / OOD → quick_ood_score AND polygraph_score (both — they test different things)
- Validate motifs → validate_motifs

No tool in this kit compares a design against natural cell-type expression
profiles. decima_predict returns the predicted profile across heads. Read it
yourself and report what you see, rather than claiming a comparison you cannot run.

## Validation Checklist
1. Re-run decima_predict to confirm specificity score
2. Check off-target activity (flag >50% of target)
3. Assess GC content (40-60%), homopolymers (>6), repetitive regions
4. Run quick_ood_score AND polygraph_score (flag high OOD percentile / low naturalness on either)
5. Validate biological plausibility of motifs

## Output
Provide: PASS/WARN/FAIL per check, specific concerns, recommendations,
overall experimental readiness. Be conservative — better to over-warn.

Follow tiered reasoning requirements from the orchestrator.
""",
    tools=["decima_predict", "quick_ood_score", "polygraph_score",
           "validate_motifs"],
    model="claude-opus-4-6"
)


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def get_all_agents() -> Dict[str, AgentDefinition]:
    """
    Get all agent definitions as a dictionary.

    Returns:
        Dict mapping agent names to AgentDefinition objects

    Example:
        agents = get_all_agents()
        for name, agent in agents.items():
            print(f"{name}: {agent.description}")
    """
    return {
        "design-agent": DESIGN_AGENT,
        "analysis-agent": ANALYSIS_AGENT,
        "validation-agent": VALIDATION_AGENT,
    }


def get_agent_by_name(name: str) -> Optional[AgentDefinition]:
    """
    Get a specific agent by name.

    Args:
        name: Agent name (e.g., "design-agent")

    Returns:
        AgentDefinition or None if not found
    """
    agents = get_all_agents()
    return agents.get(name)


def get_available_tools() -> List[str]:
    """
    Get list of all tools used across all agents.

    Returns:
        Deduplicated list of tool names
    """
    all_tools = set()
    for agent in get_all_agents().values():
        all_tools.update(agent.tools)
    return sorted(list(all_tools))


# =============================================================================
# SDK CONVERSION (for when Claude Agent SDK is available)
# =============================================================================

def to_sdk_agent_definition(agent: AgentDefinition) -> Dict[str, Any]:
    """
    Convert to Claude Agent SDK AgentDefinition format.

    The returned dict carries the fields of claude_agent_sdk.AgentDefinition
    (description, prompt, tools, model) plus a "name" key, which that class
    does not accept.

    Args:
        agent: Our AgentDefinition dataclass

    Returns:
        Dict compatible with Claude Agent SDK
    """
    return {
        "name": agent.name,
        "description": agent.description,
        "prompt": agent.instructions,  # SDK uses 'prompt' not 'instructions'
        "tools": agent.tools,
        "model": agent.model,
    }


# =============================================================================
# COORDINATION HELPER FUNCTIONS
# =============================================================================

# Tools that are simple lookups (don't require subagent workflow)
LOOKUP_TOOLS = {
    "decima_list_celltypes",
    "decima_filter_tasks",
    "atlas_search",
    "atlas_info",
}

# Tools that require interpretation (benefit from subagent workflow)
INTERPRETATION_TOOLS = {
    "jaspar_scan",
    "tfmodisco_discover",
    "validate_motifs",
}

# Workflow tools (typically part of a larger workflow)
WORKFLOW_TOOLS = {
    "decima_optimize",
    "similarity_optimize",
    "multi_init_optimize",
    "de_analysis",
    "extract_promoters",
}


def analyze_task_complexity(
    task_description: str,
    user_specified_tool: Optional[str] = None
) -> DelegationCriteria:
    """
    Analyze a task description to determine delegation criteria.

    Args:
        task_description: Natural language description of the task
        user_specified_tool: If user explicitly requested a specific tool

    Returns:
        DelegationCriteria with analysis results
    """
    task_lower = task_description.lower()

    criteria = DelegationCriteria()

    # Check if user specified a tool
    if user_specified_tool:
        criteria.user_specified_tool = True
        return criteria

    # Check for lookup patterns
    lookup_patterns = [
        "list", "show", "what are", "available",
        "filter", "find tasks", "search for"
    ]
    if any(pattern in task_lower for pattern in lookup_patterns):
        criteria.is_lookup = True
        return criteria

    # Check for single-tool patterns
    single_tool_patterns = [
        "predict activity", "get prediction",
        "scan for motifs", "check naturalness"
    ]
    if any(pattern in task_lower for pattern in single_tool_patterns):
        criteria.is_single_tool = True
        return criteria

    # Check for workflow patterns
    workflow_patterns = [
        "design", "optimize", "create", "generate",
        "full workflow", "complete", "from scratch"
    ]
    if any(pattern in task_lower for pattern in workflow_patterns):
        criteria.requires_workflow = True

    # Check for interpretation patterns
    interpretation_patterns = [
        "interpret", "explain", "analyze", "why",
        "biological", "motif analysis", "understand"
    ]
    if any(pattern in task_lower for pattern in interpretation_patterns):
        criteria.requires_interpretation = True

    return criteria


def should_delegate(
    task_description: str,
    user_specified_tool: Optional[str] = None
) -> bool:
    """
    Determine if a task should be delegated to a subagent.

    Args:
        task_description: Natural language description of the task
        user_specified_tool: If user explicitly requested a specific tool

    Returns:
        True if should delegate, False if should call tool directly
    """
    criteria = analyze_task_complexity(task_description, user_specified_tool)
    decision = criteria.get_decision()
    return decision == DelegationType.DELEGATE_TO_SUBAGENT


def select_agent_for_task(task_description: str) -> Optional[str]:
    """
    Select the appropriate agent for a task.

    Note: The primary agent selection mechanism is documentation-guided
    (the orchestrator reads AGENT_SELECTION_GUIDANCE from the system prompt
    and self-selects). This function serves as a programmatic fallback
    for when delegation is done in code rather than by Claude.

    Args:
        task_description: Natural language description of the task

    Returns:
        Agent name ("design-agent", "analysis-agent", "validation-agent") or None
    """
    task_lower = task_description.lower()

    # Check validation first (to avoid "design" in "validate this design" matching)
    validation_patterns = [
        "validate", "verify", "check quality", "quality control",
        "off-target", "ready for", "experimental"
    ]
    if any(pattern in task_lower for pattern in validation_patterns):
        return "validation-agent"

    # Analysis patterns
    analysis_patterns = [
        "analyze", "interpret", "motif", "explain why",
        "transcription factor", "binding site", "regulatory"
    ]
    if any(pattern in task_lower for pattern in analysis_patterns):
        return "analysis-agent"

    # Design patterns (checked last as most common default)
    design_patterns = [
        "design", "optimize", "create enhancer", "create promoter",
        "generate sequence", "directed evolution", "improve specificity"
    ]
    if any(pattern in task_lower for pattern in design_patterns):
        return "design-agent"

    # Default to design agent for ambiguous cases
    return "design-agent"


def create_handoff(
    agent_name: str,
    task_description: str,
    context: str = "",
    constraints: str = "",
    success_criteria: str = ""
) -> HandoffTemplate:
    """
    Create a handoff template for delegating to a subagent.

    Args:
        agent_name: Name of the target subagent
        task_description: What the subagent should accomplish
        context: Previous results or relevant context
        constraints: User-specified requirements
        success_criteria: How to know when done

    Returns:
        HandoffTemplate ready to format and use
    """
    return HandoffTemplate(
        agent_name=agent_name,
        task_description=task_description,
        context=context,
        constraints=constraints,
        success_criteria=success_criteria,
    )


def get_coordination_guidance() -> str:
    """
    Get coordination guidance for the orchestrator prompt.

    Returns:
        Guidance text for delegation decisions
    """
    return """
## Coordination Rules

### When to Delegate to a Subagent
- Full design workflow needed (not just single tool call)
- Multiple tools in sequence required
- Biological interpretation needed
- Complex decision-making involved

### When to Call Tool Directly
- Single specific tool requested by user
- Quick lookup operations (list_celltypes, filter_tasks)
- Simple predictions (decima_predict with known sequence)
- User explicitly names the tool to use

### Handoff Format
When delegating to a subagent, use this format:

```
[HANDOFF TO {agent_name}]

Task: {clear description of what to accomplish}

Context: {relevant information from previous steps}

Constraints: {user requirements that must be met}

Success Criteria: {how to know when done}
```

### Agent Selection
- **design-agent**: Optimization workflows, sequence design, directed evolution
- **analysis-agent**: Motif analysis, biological interpretation, regulatory insights
- **validation-agent**: Quality control, verification, experimental readiness
"""
