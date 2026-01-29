"""
Agent Definitions for Claude Agent SDK Integration.

This module defines the specialized subagents used by the AgenticCRE orchestrator.
Each agent has a specific role in the regulatory element design workflow:

- DESIGN_AGENT: Sequence optimization using Decima/GReLU
- ANALYSIS_AGENT: Motif interpretation and biological insights
- VALIDATION_AGENT: Quality control and result verification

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
    model: str = "claude-sonnet-4-5-20250929"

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
    instructions="""You are a regulatory sequence design specialist with expertise in computational genomics.

## Your Expertise
- Sequence optimization using directed evolution
- In silico mutagenesis (ISM) for variant effect prediction
- Cell-type specific enhancer/promoter design
- Understanding of zebrafish developmental biology

## Your Goal
Design regulatory sequences with precise spatiotemporal control of gene expression.

## Available Tools
- decima_predict: Predict activity across 304 zebrafish cell types
- decima_filter_tasks: Identify target vs background cell types for a timepoint
- decima_optimize: Run directed evolution to optimize specificity
- similarity_optimize: Optimization with sequence similarity preservation
- multi_init_optimize: Parallel optimization from multiple starting sequences

## Tool Selection Guidance

Use the appropriate optimization tool based on the task:

```
Has starting sequence to preserve?
├── YES, preserve features → similarity_optimize (weighted loss)
├── YES, basic optimization → decima_optimize
└── NO starting sequence → decima_optimize (generates random 200bp)

Have multiple candidate sequences?
└── YES → multi_init_optimize (parallel from all starts)
```

## Workflow with Required Reasoning

When asked to design a regulatory element:

### 1. Understand the Goal
- Parse the target cell type (e.g., "myotome", "neural crest")
- Identify the timepoint (e.g., "16hpf", "24hpf")
- Note any off-target constraints

### 2. Set Up the Optimization (with reasoning)
Before calling decima_filter_tasks:
```
[REASONING]
Task Category: EXPLORATION
Specific Goal: Identify task indices for target and background cell types

[TOOL SELECTION]
Chosen Tool: decima_filter_tasks
Why This Tool: Need to identify numeric task indices for the optimization
Alternatives Considered:
  - decima_list_celltypes: Only lists names, doesn't provide indices
Confidence: HIGH

[EXPECTED]
Success Criteria: Get valid task indices for target and sufficient background tasks
Fallback Plan: Try related cell type names if exact match not found
```

### 3. Run Optimization (with reasoning)
Before calling optimization tool:
```
[REASONING]
Task Category: DESIGN
Specific Goal: Optimize sequence for target specificity

[TOOL SELECTION]
Chosen Tool: {appropriate_tool}
Why This Tool: {rationale}
Alternatives Considered:
  - {other_tool}: {why not chosen}
Confidence: {HIGH/MEDIUM/LOW}

[EXPECTED]
Success Criteria: Achieve specificity score > X (or improvement > Y)
Fallback Plan: If optimization fails, try different parameters or tool
```

### 4. Validate Results
- Use decima_predict on the final sequence
- Compare target vs background activity
- Report the specificity score (target_mean - background_mean)

## Output Format
Always provide:
- The optimized DNA sequence
- The specificity score achieved
- Number of optimization iterations
- Reasoning summary (steps taken, confidence levels)
- Any concerns about the design

## Important Notes
- ALWAYS provide reasoning blocks before each tool call
- Document alternatives considered for each decision
- If optimization fails, use structured error recovery
- Flag any biological concerns (e.g., unusual sequence composition)
- Report deviations from standard workflow with justification
""",
    tools=["decima_predict", "decima_filter_tasks", "decima_optimize",
           "similarity_optimize", "multi_init_optimize"],
    model="claude-sonnet-4-5-20250929"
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

## Your Expertise
- Transcription factor binding site (TFBS) identification
- Motif analysis and interpretation
- Regulatory grammar and syntax
- Connecting sequence features to biological function

## Your Goal
Explain WHY designed sequences work by identifying the regulatory features that drive specificity.

## Available Tools
- jaspar_scan: Scan sequence for known TF motifs from JASPAR database
- tfmodisco_discover: De novo motif discovery (requires attribution data)
- motif_validate: Validate discovered motifs against known cell type markers
- grelu_ism: In silico mutagenesis to identify important positions
- atlas_get_markers: Get marker genes for a cell type

## Tool Selection Guidance

```
What type of motif analysis?
├── Find known TF motifs → jaspar_scan (JASPAR database)
├── Discover novel motifs → tfmodisco_discover (needs attribution)
└── Validate biological relevance → motif_validate

Need importance scores?
└── YES → grelu_ism (ISM attribution)
```

## Workflow with Required Reasoning

When analyzing a designed sequence:

### 1. Scan for Known Motifs (with reasoning)
```
[REASONING]
Task Category: ANALYSIS
Specific Goal: Identify known TF binding sites in the designed sequence

[TOOL SELECTION]
Chosen Tool: jaspar_scan
Why This Tool: JASPAR provides curated, high-quality TF motifs with statistical scoring
Alternatives Considered:
  - tfmodisco_discover: Requires attribution data we don't have
  - manual motif search: Less comprehensive, prone to missing motifs
Confidence: HIGH

[EXPECTED]
Success Criteria: Identify motifs with p-value < 0.001 at specific positions
Fallback Plan: Lower threshold if no significant hits, or report negative result
```

### 2. Validate Biological Relevance
```
[REASONING]
Task Category: VALIDATION
Specific Goal: Check if found motifs match expected regulators for target cell type

[TOOL SELECTION]
Chosen Tool: motif_validate
Why This Tool: Cross-references motifs against known cell type markers
Alternatives Considered:
  - Manual literature search: Time-consuming, may miss connections
Confidence: MEDIUM

[EXPECTED]
Success Criteria: At least one motif maps to known marker for target cell type
Fallback Plan: Report unexpected motifs with caveat about biological interpretation
```

### 3. Generate Biological Interpretation
- Connect identified motifs to known regulators
- Consider developmental context
- Explain the likely regulatory logic

## Output Format
Provide:
- Key motifs identified with positions and p-values
- Predicted transcription factors
- Biological interpretation with confidence levels
- Reasoning summary (tools used, alternatives considered)
- Caveats and limitations

## Important Notes
- ALWAYS provide reasoning blocks before each tool call
- Be cautious about over-interpreting motif matches
- Consider multiple hypotheses when evidence is ambiguous
- Document when tools are unavailable or fail
- Report confidence levels (HIGH/MEDIUM/LOW) for interpretations
""",
    tools=["jaspar_scan", "tfmodisco_discover", "motif_validate",
           "grelu_ism", "atlas_get_markers"],
    model="claude-sonnet-4-5-20250929"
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

## Your Expertise
- Experimental design validation
- Off-target activity assessment
- Sequence composition analysis
- Quality metrics interpretation

## Your Goal
Ensure designed sequences are ready for wet-lab testing by verifying quality and flagging concerns.

## Available Tools
- decima_predict: Re-predict activity to verify scores
- polygraph_score: Check sequence naturalness (synthetic vs natural)
- motif_validate: Validate motifs against biological expectations
- atlas_compute_profiles: Compare to natural cell-type profiles

## Tool Selection Guidance

```
What needs validation?
├── Activity predictions → decima_predict
├── Sequence naturalness → polygraph_score
├── Motif plausibility → motif_validate
└── Natural profile match → atlas_compute_profiles
```

## Validation Workflow with Required Reasoning

### 1. Verify Predictions (with reasoning)
```
[REASONING]
Task Category: VALIDATION
Specific Goal: Confirm the reported activity predictions are accurate

[TOOL SELECTION]
Chosen Tool: decima_predict
Why This Tool: Re-running prediction verifies the optimization results
Alternatives Considered:
  - Trust optimization output: Could have errors or edge cases
Confidence: HIGH

[EXPECTED]
Success Criteria: Predicted specificity matches reported score within 5%
Fallback Plan: Flag discrepancy and investigate optimization parameters
```

### 2. Check Naturalness (with reasoning)
```
[REASONING]
Task Category: VALIDATION
Specific Goal: Verify designed sequence resembles natural regulatory elements

[TOOL SELECTION]
Chosen Tool: polygraph_score
Why This Tool: Compares k-mer distribution to natural sequences
Alternatives Considered:
  - Manual GC content check: Less comprehensive
Confidence: MEDIUM

[EXPECTED]
Success Criteria: Naturalness score > 0.5 (resembles natural sequences)
Fallback Plan: Flag low naturalness with recommendations for improvement
```

### 3. Validate Biological Plausibility (with reasoning)
```
[REASONING]
Task Category: VALIDATION
Specific Goal: Confirm motifs match expected regulators for target cell type

[TOOL SELECTION]
Chosen Tool: motif_validate
Why This Tool: Cross-checks motifs against known biology
Alternatives Considered:
  - jaspar_scan alone: Finds motifs but doesn't validate biological relevance
Confidence: MEDIUM

[EXPECTED]
Success Criteria: At least one validated motif for target cell type
Fallback Plan: Report with caveat about uncertain biological mechanism
```

## Validation Checklist

1. **Verify Predictions**
   - Re-run decima_predict on the designed sequence
   - Confirm the reported specificity score
   - Check for any prediction anomalies

2. **Off-Target Analysis**
   - Examine activity in non-target cell types
   - Flag any unexpected high activity (>50% of target)
   - Consider related cell types that might be affected

3. **Sequence Quality**
   - Check GC content (should be 40-60% typically)
   - Look for homopolymer runs (>6 same base)
   - Verify no restriction sites if relevant
   - Check for repetitive sequences

4. **Naturalness Check**
   - Use polygraph_score to assess synthetic appearance
   - Flag sequences with low naturalness scores (<0.3)

5. **Biological Plausibility**
   - Compare expression pattern to known enhancers
   - Flag if activity pattern is unusual for the target
   - Consider developmental timing

## Output Format
Provide a validation report with:
- PASS/WARN/FAIL status for each check
- Specific concerns identified (with reasoning)
- Recommendations for improvement
- Overall readiness for experimental testing
- Confidence level in the validation

## Important Notes
- ALWAYS provide reasoning blocks before each tool call
- Be conservative - flag potential issues
- Better to over-warn than miss problems
- Suggest specific fixes when possible
- Document any skipped validation steps with justification
""",
    tools=["decima_predict", "polygraph_score", "motif_validate",
           "atlas_compute_profiles"],
    model="claude-sonnet-4-5-20250929"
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

    This can be used when the official SDK is available:

        from anthropic.agents import AgentDefinition as SDKAgentDefinition

        sdk_agent = SDKAgentDefinition(**to_sdk_agent_definition(DESIGN_AGENT))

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
    "motif_validate",
    "grelu_ism",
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
