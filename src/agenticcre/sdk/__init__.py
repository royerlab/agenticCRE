"""
AgenticCRE SDK - Claude Agent SDK Integration

Primary entry point (new):
    from agenticcre.agent import AgenticCREAgent

Legacy entry point (still works):
    from agenticcre.sdk.client import AgenticCREClient
"""

# These are safe to import eagerly (no heavy deps)
from agenticcre.sdk.result import (
    DesignResult,
    ToolCallRecord,
    AgentSession,
    ReasoningStep,
    ReasoningTrace,
)

from agenticcre.sdk.prompts import (
    ORCHESTRATOR_SYSTEM_PROMPT,
    get_orchestrator_prompt,
)

from agenticcre.sdk.tools import (
    get_all_tool_schemas,
    handle_tool_call,
    get_available_tools as get_available_tool_names,
)


def __getattr__(name):
    """Lazy imports to avoid heavy dependency chains (LLM backends, etc.)."""
    if name == "AgenticCREAgent":
        from agenticcre.agent import AgenticCREAgent
        return AgenticCREAgent
    elif name == "AgenticCREClient":
        from agenticcre.sdk.client import AgenticCREClient
        return AgenticCREClient
    elif name == "MetaAgentCompat":
        from agenticcre.sdk.compat import MetaAgentCompat
        return MetaAgentCompat
    elif name == "AgentDefinition":
        from agenticcre.sdk.agent_definitions import AgentDefinition
        return AgentDefinition
    elif name in ("DESIGN_AGENT", "ANALYSIS_AGENT", "VALIDATION_AGENT"):
        import agenticcre.sdk.agent_definitions as ad
        return getattr(ad, name)
    elif name == "get_all_agents":
        from agenticcre.sdk.agent_definitions import get_all_agents
        return get_all_agents
    elif name == "get_agent_by_name":
        from agenticcre.sdk.agent_definitions import get_agent_by_name
        return get_agent_by_name
    elif name == "get_available_tools":
        from agenticcre.sdk.agent_definitions import get_available_tools
        return get_available_tools
    raise AttributeError(f"module 'agenticcre.sdk' has no attribute {name!r}")


__all__ = [
    "AgenticCREAgent",
    "AgenticCREClient",
    "MetaAgentCompat",
    "DesignResult",
    "ToolCallRecord",
    "AgentSession",
    "ReasoningStep",
    "ReasoningTrace",
    "AgentDefinition",
    "DESIGN_AGENT",
    "ANALYSIS_AGENT",
    "VALIDATION_AGENT",
    "get_all_agents",
    "get_agent_by_name",
    "get_available_tools",
    "ORCHESTRATOR_SYSTEM_PROMPT",
    "get_orchestrator_prompt",
    "get_all_tool_schemas",
    "handle_tool_call",
    "get_available_tool_names",
]

# Version - re-exported from the package single source of truth.
from agenticcre import __version__  # noqa: F401,E402
