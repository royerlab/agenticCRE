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

# NOT safe to import eagerly: agenticcre.sdk.tools pulls in decima_tools,
# which imports numpy at module scope. An interpreter that has agenticcre on
# its path but not numpy reached this line and failed the whole import,
# including the stdlib-only symbols above. Exposed lazily via __getattr__ so
# `from agenticcre.sdk.result import ...` works without numpy installed.
# numpy is a declared hard dependency, so needing it is not itself a defect;
# the eager import was the amplifier that turned a partially-usable
# interpreter into a total failure.


def __getattr__(name):
    """Lazy imports to avoid heavy dependency chains (LLM backends, etc.)."""
    if name in ("ORCHESTRATOR_SYSTEM_PROMPT", "get_orchestrator_prompt"):
        # Prompts load the tool registry. CLI argument parsing only needs
        # sdk.execution_profile and should not have to import PyTorch.
        import agenticcre.sdk.prompts as prompts
        return getattr(prompts, name)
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
    elif name in ("get_all_tool_schemas", "handle_tool_call"):
        import agenticcre.sdk.tools as t
        return getattr(t, name)
    elif name == "get_available_tool_names":
        from agenticcre.sdk.tools import get_available_tools
        return get_available_tools
    elif name == "tools":
        # The removed eager import used to set this attribute as a side
        # effect; restore plain `agenticcre.sdk.tools` attribute access.
        import agenticcre.sdk.tools as t
        return t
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
