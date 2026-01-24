"""
Tool Registry for Claude Agent SDK Integration.

This module provides a central registry for all available tools, combining
tools from different modules (Decima, GReLU, Atlas) into a unified interface.

Key functions:
- get_all_tool_schemas(): Get combined schemas for Anthropic API
- handle_tool_call(): Central dispatcher for any tool
- get_available_tools(): List all registered tools

Usage:
    from agenticcre.sdk.tools.registry import (
        get_all_tool_schemas,
        handle_tool_call,
        get_available_tools
    )

    # Get all schemas for API
    schemas = get_all_tool_schemas()

    # Handle any tool call
    result = handle_tool_call("decima_predict", {"sequence": "ATCG..."})

    # List available tools
    tools = get_available_tools()
"""

from typing import Any, Dict, List, Optional, Callable
from dataclasses import dataclass, field


@dataclass
class ToolRegistration:
    """Registration info for a tool."""
    name: str
    description: str
    function: Callable
    schema: Dict[str, Any]
    module: str  # Which module this tool belongs to (decima, grelu, atlas)
    available: bool = True  # Whether the tool is currently available


class ToolRegistry:
    """
    Central registry for all AgenticCRE tools.

    This class manages tool registration, schema generation, and dispatching.
    Tools are registered from different modules and can be queried by name,
    module, or capability.
    """

    def __init__(self):
        self._tools: Dict[str, ToolRegistration] = {}
        self._initialized_modules: set = set()

    def register_tool(
        self,
        name: str,
        function: Callable,
        schema: Dict[str, Any],
        module: str,
        description: Optional[str] = None
    ):
        """
        Register a tool with the registry.

        Args:
            name: Unique tool name
            function: The callable tool function
            schema: Anthropic API tool schema
            module: Module name (decima, grelu, atlas)
            description: Optional description (extracted from schema if not provided)
        """
        if description is None:
            description = schema.get("description", "")

        self._tools[name] = ToolRegistration(
            name=name,
            description=description,
            function=function,
            schema=schema,
            module=module,
            available=True
        )

    def register_decima_tools(self):
        """Register all Decima tools."""
        if "decima" in self._initialized_modules:
            return

        from agenticcre.sdk.tools.decima_tools import (
            TOOL_FUNCTIONS,
            DECIMA_TOOL_SCHEMAS
        )

        # Create name -> schema mapping
        schema_by_name = {s["name"]: s for s in DECIMA_TOOL_SCHEMAS}

        for name, func in TOOL_FUNCTIONS.items():
            schema = schema_by_name.get(name, {"name": name, "description": ""})
            self.register_tool(
                name=name,
                function=func,
                schema=schema,
                module="decima"
            )

        self._initialized_modules.add("decima")

    def register_motif_tools(self):
        """Register all motif analysis tools."""
        if "motif" in self._initialized_modules:
            return

        from agenticcre.sdk.tools.motif_tools import (
            MOTIF_TOOL_FUNCTIONS,
            MOTIF_TOOL_SCHEMAS
        )

        # Create name -> schema mapping
        schema_by_name = {s["name"]: s for s in MOTIF_TOOL_SCHEMAS}

        for name, func in MOTIF_TOOL_FUNCTIONS.items():
            schema = schema_by_name.get(name, {"name": name, "description": ""})
            self.register_tool(
                name=name,
                function=func,
                schema=schema,
                module="motif"
            )

        self._initialized_modules.add("motif")

    def register_grelu_tools(self):
        """Register all GReLU tools (placeholder for Phase 1b)."""
        if "grelu" in self._initialized_modules:
            return

        # TODO: Implement in Phase 1b
        # from agenticcre.sdk.tools.grelu_tools import TOOL_FUNCTIONS, GRELU_TOOL_SCHEMAS
        # ...

        self._initialized_modules.add("grelu")

    def register_atlas_tools(self):
        """Register all Atlas tools (placeholder for Phase 1b)."""
        if "atlas" in self._initialized_modules:
            return

        # TODO: Implement in Phase 1b
        # from agenticcre.sdk.tools.atlas_tools import TOOL_FUNCTIONS, ATLAS_TOOL_SCHEMAS
        # ...

        self._initialized_modules.add("atlas")

    def register_all_tools(self):
        """Register all available tools from all modules."""
        self.register_decima_tools()
        self.register_motif_tools()
        self.register_grelu_tools()
        self.register_atlas_tools()

    def get_tool(self, name: str) -> Optional[ToolRegistration]:
        """Get a tool by name."""
        return self._tools.get(name)

    def get_tools_by_module(self, module: str) -> List[ToolRegistration]:
        """Get all tools from a specific module."""
        return [t for t in self._tools.values() if t.module == module]

    def get_available_tools(self) -> List[str]:
        """Get names of all available tools."""
        return [name for name, tool in self._tools.items() if tool.available]

    def get_all_schemas(self) -> List[Dict[str, Any]]:
        """Get schemas for all available tools."""
        return [
            tool.schema for tool in self._tools.values()
            if tool.available
        ]

    def handle_tool_call(self, tool_name: str, tool_input: Dict[str, Any]) -> Dict[str, Any]:
        """
        Dispatch a tool call to the appropriate function.

        Args:
            tool_name: Name of the tool
            tool_input: Tool input parameters

        Returns:
            Tool result dictionary
        """
        tool = self._tools.get(tool_name)

        if tool is None:
            return {
                "error": f"Unknown tool: {tool_name}",
                "available_tools": self.get_available_tools()
            }

        if not tool.available:
            return {
                "error": f"Tool '{tool_name}' is not currently available",
                "module": tool.module
            }

        try:
            return tool.function(**tool_input)
        except Exception as e:
            return {
                "error": str(e),
                "tool_name": tool_name,
                "tool_input": tool_input
            }

    def set_tool_availability(self, tool_name: str, available: bool):
        """Enable or disable a specific tool."""
        if tool_name in self._tools:
            self._tools[tool_name].available = available

    def __len__(self):
        return len(self._tools)

    def __contains__(self, tool_name: str):
        return tool_name in self._tools


# =============================================================================
# GLOBAL REGISTRY INSTANCE
# =============================================================================

_global_registry: Optional[ToolRegistry] = None


def get_registry() -> ToolRegistry:
    """Get the global tool registry instance."""
    global _global_registry
    if _global_registry is None:
        _global_registry = ToolRegistry()
        _global_registry.register_all_tools()
    return _global_registry


def reset_registry():
    """Reset the global registry (useful for testing)."""
    global _global_registry
    _global_registry = None


# =============================================================================
# CONVENIENCE FUNCTIONS
# =============================================================================

def get_all_tool_schemas() -> List[Dict[str, Any]]:
    """
    Get all tool schemas for Anthropic API.

    This is the main function to get schemas for API calls.

    Returns:
        List of tool schema dictionaries

    Example:
        >>> schemas = get_all_tool_schemas()
        >>> response = client.messages.create(
        ...     model="claude-sonnet-4-5-20250929",
        ...     tools=schemas,
        ...     messages=[...]
        ... )
    """
    return get_registry().get_all_schemas()


def handle_tool_call(tool_name: str, tool_input: Dict[str, Any]) -> Dict[str, Any]:
    """
    Handle a tool call from the Anthropic API.

    This is the main entry point for processing tool calls.

    Args:
        tool_name: Name of the tool to call
        tool_input: Dictionary of tool parameters

    Returns:
        Tool result as dictionary

    Example:
        >>> # In your API response handler:
        >>> for content in response.content:
        ...     if content.type == "tool_use":
        ...         result = handle_tool_call(content.name, content.input)
        ...         # Send result back to API...
    """
    return get_registry().handle_tool_call(tool_name, tool_input)


def get_available_tools() -> List[str]:
    """
    Get list of all available tool names.

    Returns:
        List of tool names
    """
    return get_registry().get_available_tools()


def get_tools_for_agent(agent_name: str) -> List[Dict[str, Any]]:
    """
    Get tool schemas for a specific agent.

    Args:
        agent_name: Name of the agent (e.g., "design-agent")

    Returns:
        List of tool schemas the agent can use
    """
    from agenticcre.sdk.agent_definitions import get_agent_by_name

    agent = get_agent_by_name(agent_name)
    if agent is None:
        return []

    registry = get_registry()
    return [
        tool.schema for tool in registry._tools.values()
        if tool.name in agent.tools and tool.available
    ]
