"""
AgenticCRE SDK - Claude Agent SDK Integration

This package provides integration with the Claude Agent SDK for orchestrating
regulatory element design workflows.

Architecture:
- agent_definitions.py: Subagent definitions (design, analysis, validation)
- prompts.py: System prompts for orchestrator and subagents
- hooks.py: Pre/post tool execution hooks
- client.py: Main AgenticCREClient entry point
- compat.py: Backward compatibility with MetaAgent
- tools/: Simple Python tool wrappers for Decima, GReLU, Atlas

Usage:
    from agenticcre.sdk import AgenticCREClient

    client = AgenticCREClient(organism="zebrafish")
    result = client.design("Design muscle enhancer at 16hpf")
    print(result.designed_sequence)

For backward compatibility:
    from agenticcre.sdk.compat import MetaAgentCompat

    meta = MetaAgentCompat(organism="zebrafish", use_sdk=True)
    result = meta.design("Design muscle enhancer at 16hpf")
"""

from agenticcre.sdk.agent_definitions import (
    DESIGN_AGENT,
    ANALYSIS_AGENT,
    VALIDATION_AGENT,
    get_all_agents,
)

from agenticcre.sdk.prompts import (
    ORCHESTRATOR_SYSTEM_PROMPT,
    get_orchestrator_prompt,
)

__all__ = [
    # Agent definitions
    "DESIGN_AGENT",
    "ANALYSIS_AGENT",
    "VALIDATION_AGENT",
    "get_all_agents",
    # Prompts
    "ORCHESTRATOR_SYSTEM_PROMPT",
    "get_orchestrator_prompt",
]

# Version
__version__ = "0.1.0"
