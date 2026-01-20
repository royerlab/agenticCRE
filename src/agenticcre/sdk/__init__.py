"""
AgenticCRE SDK - Claude Agent SDK Integration

This package provides integration with the Claude API for orchestrating
regulatory element design workflows using tool calling.

Architecture:
- agent_definitions.py: Subagent definitions (design, analysis, validation)
- prompts.py: System prompts for orchestrator and subagents
- client.py: Main AgenticCREClient entry point
- compat.py: Backward compatibility with MetaAgent
- result.py: Result types (DesignResult, etc.)
- tools/: Simple Python tool wrappers for Decima, GReLU, Atlas

Usage:
    from agenticcre.sdk import AgenticCREClient

    client = AgenticCREClient(organism="zebrafish")
    result = client.design("Design muscle enhancer at 16hpf")
    print(result.designed_sequence)
    print(result.specificity_score)

For backward compatibility:
    from agenticcre.sdk import MetaAgentCompat

    meta = MetaAgentCompat(organism="zebrafish", use_sdk=True)
    result = meta.design("Design muscle enhancer at 16hpf")

Note on Hooks:
    Hooks (validation, logging, error recovery) are planned but not yet
    implemented. They can be added later for production deployments.
    See docs/CLAUDE_AGENT_SDK_MIGRATION_PLAN.md Step 4.
"""

# Main client
from agenticcre.sdk.client import AgenticCREClient

# Backward compatibility
from agenticcre.sdk.compat import MetaAgentCompat

# Result types
from agenticcre.sdk.result import (
    DesignResult,
    ToolCallRecord,
    AgentSession,
)

# Agent definitions
from agenticcre.sdk.agent_definitions import (
    AgentDefinition,
    DESIGN_AGENT,
    ANALYSIS_AGENT,
    VALIDATION_AGENT,
    get_all_agents,
    get_agent_by_name,
    get_available_tools,
)

# Prompts
from agenticcre.sdk.prompts import (
    ORCHESTRATOR_SYSTEM_PROMPT,
    get_orchestrator_prompt,
)

# Tools (convenience re-exports)
from agenticcre.sdk.tools import (
    get_all_tool_schemas,
    handle_tool_call,
    get_available_tools as get_available_tool_names,
)

__all__ = [
    # Main client
    "AgenticCREClient",
    # Backward compatibility
    "MetaAgentCompat",
    # Result types
    "DesignResult",
    "ToolCallRecord",
    "AgentSession",
    # Agent definitions
    "AgentDefinition",
    "DESIGN_AGENT",
    "ANALYSIS_AGENT",
    "VALIDATION_AGENT",
    "get_all_agents",
    "get_agent_by_name",
    "get_available_tools",
    # Prompts
    "ORCHESTRATOR_SYSTEM_PROMPT",
    "get_orchestrator_prompt",
    # Tools
    "get_all_tool_schemas",
    "handle_tool_call",
    "get_available_tool_names",
]

# Version
__version__ = "0.1.0"
