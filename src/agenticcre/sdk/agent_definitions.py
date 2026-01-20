"""
Agent Definitions for Claude Agent SDK Integration.

This module defines the specialized subagents used by the AgenticCRE orchestrator.
Each agent has a specific role in the regulatory element design workflow:

- DESIGN_AGENT: Sequence optimization using Decima/GReLU
- ANALYSIS_AGENT: Motif interpretation and biological insights
- VALIDATION_AGENT: Quality control and result verification

These definitions follow the Claude Agent SDK AgentDefinition pattern,
but are implemented as dataclasses for flexibility with or without the SDK.

Usage:
    from agenticcre.sdk.agent_definitions import DESIGN_AGENT, get_all_agents

    # Access individual agent
    print(DESIGN_AGENT.name)
    print(DESIGN_AGENT.tools)

    # Get all agents as a dict
    agents = get_all_agents()
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any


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

## Workflow
When asked to design a regulatory element:

1. **Understand the Goal**
   - Parse the target cell type (e.g., "myotome", "neural crest")
   - Identify the timepoint (e.g., "16hpf", "24hpf")
   - Note any off-target constraints

2. **Set Up the Optimization**
   - Use decima_filter_tasks to get target and background task indices
   - Verify there are tasks matching the target cell type

3. **Run Optimization**
   - Use decima_optimize with appropriate parameters
   - Start with a reasonable starting sequence (random or from a known element)
   - Monitor convergence in the results

4. **Validate Results**
   - Use decima_predict on the final sequence
   - Compare target vs background activity
   - Report the specificity score (target_mean - background_mean)

## Output Format
Always provide:
- The optimized DNA sequence
- The specificity score achieved
- Number of optimization iterations
- Any concerns about the design

## Important Notes
- Explain your reasoning before each tool call
- If optimization fails, suggest alternative approaches
- Flag any biological concerns (e.g., unusual sequence composition)
""",
    tools=["decima_predict", "decima_filter_tasks", "decima_optimize"],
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
- grelu_ism: In silico mutagenesis to identify important positions
- atlas_get_markers: Get marker genes for a cell type

## Workflow
When analyzing a designed sequence:

1. **Identify Important Positions**
   - Use grelu_ism to find positions where mutations have large effects
   - Focus on positions that affect target cell type activity

2. **Search for Known Motifs**
   - Look for known TFBS motifs at important positions
   - Consider the developmental context (zebrafish, specific timepoint)

3. **Biological Interpretation**
   - Use atlas_get_markers to understand the target cell type
   - Connect identified motifs to known regulators of that cell type

4. **Generate Report**
   - List top motifs found and their positions
   - Explain the likely regulatory logic
   - Suggest validation experiments

## Output Format
Provide:
- Key motifs identified with positions
- Predicted transcription factors
- Biological interpretation
- Confidence level in the analysis

## Important Notes
- Be cautious about over-interpreting motif matches
- Consider multiple hypotheses when evidence is ambiguous
- Flag when analysis tools are not yet available
""",
    tools=["grelu_ism", "atlas_get_markers"],  # Added in Phase 1b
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
- atlas_compute_profiles: Compare to natural cell-type profiles

## Validation Checklist

1. **Verify Predictions**
   - Re-run decima_predict on the designed sequence
   - Confirm the reported specificity score
   - Check for any prediction anomalies

2. **Off-Target Analysis**
   - Examine activity in non-target cell types
   - Flag any unexpected high activity
   - Consider related cell types that might be affected

3. **Sequence Quality**
   - Check GC content (should be 40-60% typically)
   - Look for homopolymer runs (>6 same base)
   - Verify no restriction sites if relevant
   - Check for repetitive sequences

4. **Biological Plausibility**
   - Compare expression pattern to known enhancers
   - Flag if activity pattern is unusual for the target
   - Consider developmental timing

## Output Format
Provide a validation report with:
- PASS/WARN/FAIL status for each check
- Specific concerns identified
- Recommendations for improvement
- Overall readiness for experimental testing

## Important Notes
- Be conservative - flag potential issues
- Better to over-warn than miss problems
- Suggest specific fixes when possible
""",
    tools=["decima_predict", "atlas_compute_profiles"],  # atlas added in Phase 1b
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
