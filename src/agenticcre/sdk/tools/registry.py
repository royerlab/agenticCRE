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

    def register_de_tools(self):
        """Register differential expression analysis tools."""
        if "de" in self._initialized_modules:
            return

        from agenticcre.sdk.tools.de_tools import (
            DE_TOOL_FUNCTIONS,
            DE_TOOL_SCHEMAS
        )

        schema_by_name = {s["name"]: s for s in DE_TOOL_SCHEMAS}
        for name, func in DE_TOOL_FUNCTIONS.items():
            schema = schema_by_name.get(name, {"name": name, "description": ""})
            self.register_tool(name=name, function=func, schema=schema, module="de")

        self._initialized_modules.add("de")

    def register_promoter_tools(self):
        """Register promoter extraction tools."""
        if "promoter" in self._initialized_modules:
            return

        from agenticcre.sdk.tools.promoter_tools import (
            PROMOTER_TOOL_FUNCTIONS,
            PROMOTER_TOOL_SCHEMAS
        )

        schema_by_name = {s["name"]: s for s in PROMOTER_TOOL_SCHEMAS}
        for name, func in PROMOTER_TOOL_FUNCTIONS.items():
            schema = schema_by_name.get(name, {"name": name, "description": ""})
            self.register_tool(name=name, function=func, schema=schema, module="promoter")

        self._initialized_modules.add("promoter")

    def register_similarity_optimize_tools(self):
        """Register similarity-weighted optimization tools."""
        if "similarity_optimize" in self._initialized_modules:
            return

        from agenticcre.sdk.tools.similarity_optimize_tools import (
            SIMILARITY_OPTIMIZE_TOOL_FUNCTIONS,
            SIMILARITY_OPTIMIZE_TOOL_SCHEMAS
        )

        schema_by_name = {s["name"]: s for s in SIMILARITY_OPTIMIZE_TOOL_SCHEMAS}
        for name, func in SIMILARITY_OPTIMIZE_TOOL_FUNCTIONS.items():
            schema = schema_by_name.get(name, {"name": name, "description": ""})
            self.register_tool(name=name, function=func, schema=schema, module="similarity_optimize")

        self._initialized_modules.add("similarity_optimize")

    def register_multi_init_tools(self):
        """Register multi-initialization optimization tools."""
        if "multi_init" in self._initialized_modules:
            return

        from agenticcre.sdk.tools.multi_init_tools import (
            MULTI_INIT_TOOL_FUNCTIONS,
            MULTI_INIT_TOOL_SCHEMAS
        )

        schema_by_name = {s["name"]: s for s in MULTI_INIT_TOOL_SCHEMAS}
        for name, func in MULTI_INIT_TOOL_FUNCTIONS.items():
            schema = schema_by_name.get(name, {"name": name, "description": ""})
            self.register_tool(name=name, function=func, schema=schema, module="multi_init")

        self._initialized_modules.add("multi_init")

    def register_jaspar_tools(self):
        """Register JASPAR motif scanning tools."""
        if "jaspar" in self._initialized_modules:
            return

        from agenticcre.sdk.tools.jaspar_tools import (
            JASPAR_TOOL_FUNCTIONS,
            JASPAR_TOOL_SCHEMAS
        )

        schema_by_name = {s["name"]: s for s in JASPAR_TOOL_SCHEMAS}
        for name, func in JASPAR_TOOL_FUNCTIONS.items():
            schema = schema_by_name.get(name, {"name": name, "description": ""})
            self.register_tool(name=name, function=func, schema=schema, module="jaspar")

        self._initialized_modules.add("jaspar")

    def register_tfmodisco_tools(self):
        """Register TFmodisco motif discovery tools."""
        if "tfmodisco" in self._initialized_modules:
            return

        from agenticcre.sdk.tools.tfmodisco_tools import (
            TFMODISCO_TOOL_FUNCTIONS,
            TFMODISCO_TOOL_SCHEMAS
        )

        schema_by_name = {s["name"]: s for s in TFMODISCO_TOOL_SCHEMAS}
        for name, func in TFMODISCO_TOOL_FUNCTIONS.items():
            schema = schema_by_name.get(name, {"name": name, "description": ""})
            self.register_tool(name=name, function=func, schema=schema, module="tfmodisco")

        self._initialized_modules.add("tfmodisco")

    def register_motif_validate_tools(self):
        """Register motif validation tools (ZFIN cross-reference)."""
        if "motif_validate" in self._initialized_modules:
            return

        from agenticcre.sdk.tools.motif_validate_tools import (
            MOTIF_VALIDATE_TOOL_FUNCTIONS,
            MOTIF_VALIDATE_TOOL_SCHEMAS
        )

        schema_by_name = {s["name"]: s for s in MOTIF_VALIDATE_TOOL_SCHEMAS}
        for name, func in MOTIF_VALIDATE_TOOL_FUNCTIONS.items():
            schema = schema_by_name.get(name, {"name": name, "description": ""})
            self.register_tool(name=name, function=func, schema=schema, module="motif_validate")

        self._initialized_modules.add("motif_validate")

    def register_polygraph_tools(self):
        """Register Polygraph naturalness scoring tools."""
        if "polygraph" in self._initialized_modules:
            return

        from agenticcre.sdk.tools.polygraph_tools import (
            POLYGRAPH_TOOL_FUNCTIONS,
            POLYGRAPH_TOOL_SCHEMAS
        )

        schema_by_name = {s["name"]: s for s in POLYGRAPH_TOOL_SCHEMAS}
        for name, func in POLYGRAPH_TOOL_FUNCTIONS.items():
            schema = schema_by_name.get(name, {"name": name, "description": ""})
            self.register_tool(name=name, function=func, schema=schema, module="polygraph")

        self._initialized_modules.add("polygraph")

    def register_polygraph_ood_tools(self):
        """Register Polygraph OOD analysis tools (Genentech polygraph package)."""
        if "polygraph_ood" in self._initialized_modules:
            return

        from agenticcre.polygraph.scoring import quick_ood_score
        from agenticcre.polygraph.analysis import batch_ood_analysis

        ood_schemas = [
            {
                "name": "quick_ood_score",
                "description": (
                    "Fast per-sequence OOD scoring using k-mer embeddings. "
                    "Returns k-mer KNN distance, nearest ref distance, GC, "
                    "edit distance, and OOD percentile."
                ),
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "sequences": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "List of designed DNA sequences",
                        },
                        "reference_set": {
                            "type": "string",
                            "default": "decima_fullwindow",
                        },
                    },
                    "required": ["sequences"],
                },
            },
            {
                "name": "batch_ood_analysis",
                "description": (
                    "Comprehensive batch OOD analysis via Polygraph. Runs PCA, "
                    "UMAP, 1-NN, SVM, Hotelling T2, distance metrics."
                ),
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "designed_sequences": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "List of designed DNA sequences",
                        },
                        "output_dir": {"type": "string"},
                    },
                    "required": ["designed_sequences"],
                },
            },
        ]
        ood_functions = {
            "quick_ood_score": quick_ood_score,
            "batch_ood_analysis": batch_ood_analysis,
        }
        schema_by_name = {s["name"]: s for s in ood_schemas}
        for name, func in ood_functions.items():
            schema = schema_by_name.get(name, {"name": name, "description": ""})
            self.register_tool(name=name, function=func, schema=schema, module="polygraph_ood")
        self._initialized_modules.add("polygraph_ood")

    def register_atlas_tools(self):
        """Register atlas discovery and management tools."""
        if "atlas" in self._initialized_modules:
            return

        from agenticcre.sdk.tools.atlas_tools import (
            ATLAS_TOOL_FUNCTIONS,
            ATLAS_TOOL_SCHEMAS
        )

        schema_by_name = {s["name"]: s for s in ATLAS_TOOL_SCHEMAS}
        for name, func in ATLAS_TOOL_FUNCTIONS.items():
            schema = schema_by_name.get(name, {"name": name, "description": ""})
            self.register_tool(name=name, function=func, schema=schema, module="atlas")

        self._initialized_modules.add("atlas")

    def register_atac_tools(self):
        """Register ATAC-seq chromatin accessibility tools."""
        if "atac" in self._initialized_modules:
            return

        from agenticcre.sdk.tools.atac_tools import (
            ATAC_TOOL_FUNCTIONS,
            ATAC_TOOL_SCHEMAS
        )

        schema_by_name = {s["name"]: s for s in ATAC_TOOL_SCHEMAS}
        for name, func in ATAC_TOOL_FUNCTIONS.items():
            schema = schema_by_name.get(name, {"name": name, "description": ""})
            self.register_tool(name=name, function=func, schema=schema, module="atac")

        self._initialized_modules.add("atac")

    def register_ledidi_tools(self):
        """Register Ledidi gradient-based sequence editing tools."""
        if "ledidi" in self._initialized_modules:
            return

        from agenticcre.sdk.tools.ledidi_tools import (
            LEDIDI_TOOL_FUNCTIONS,
            LEDIDI_TOOL_SCHEMAS
        )

        schema_by_name = {s["name"]: s for s in LEDIDI_TOOL_SCHEMAS}
        for name, func in LEDIDI_TOOL_FUNCTIONS.items():
            schema = schema_by_name.get(name, {"name": name, "description": ""})
            self.register_tool(name=name, function=func, schema=schema, module="ledidi")

        self._initialized_modules.add("ledidi")

    def register_coda_tools(self):
        """Register CODA/Malinois human MPRA prediction tools.

        DEPRECATED 2026-04-23: superseded by gReLU MPRA-Gosai
        (grelu_optimize with model='mpra-gosai'). Kept for benchmark
        reproducibility; not auto-registered in register_all_tools().
        """
        if "coda" in self._initialized_modules:
            return

        from agenticcre.sdk.tools.coda_tools import (
            TOOL_FUNCTIONS,
            CODA_TOOL_SCHEMAS
        )

        schema_by_name = {s["name"]: s for s in CODA_TOOL_SCHEMAS}
        for name, func in TOOL_FUNCTIONS.items():
            schema = schema_by_name.get(name, {"name": name, "description": ""})
            self.register_tool(name=name, function=func, schema=schema, module="coda")

        self._initialized_modules.add("coda")

    def register_grelu_tools(self):
        """Register gReLU tools (human + mouse via Borzoi / ATAC-CATlas / MPRA-Gosai)."""
        if "grelu" in self._initialized_modules:
            return

        from agenticcre.sdk.tools.grelu_tools import (
            TOOL_FUNCTIONS,
            GRELU_TOOL_SCHEMAS,
        )

        schema_by_name = {s["name"]: s for s in GRELU_TOOL_SCHEMAS}
        for name, func in TOOL_FUNCTIONS.items():
            schema = schema_by_name.get(name, {"name": name, "description": ""})
            self.register_tool(name=name, function=func, schema=schema, module="grelu")

        self._initialized_modules.add("grelu")

    def register_census_tools(self):
        """Register CZ CELLxGENE Census tools (human + mouse atlas)."""
        if "census" in self._initialized_modules:
            return

        from agenticcre.sdk.tools.census_tools import (
            TOOL_FUNCTIONS,
            CENSUS_TOOL_SCHEMAS,
        )

        schema_by_name = {s["name"]: s for s in CENSUS_TOOL_SCHEMAS}
        for name, func in TOOL_FUNCTIONS.items():
            schema = schema_by_name.get(name, {"name": name, "description": ""})
            self.register_tool(name=name, function=func, schema=schema, module="census")

        self._initialized_modules.add("census")

    def register_all_tools(self):
        """Register all available tools from all modules."""
        # Core tools
        self.register_decima_tools()
        self.register_motif_tools()

        # Phase 2 tools - Gene analysis
        self.register_de_tools()
        self.register_promoter_tools()
        self.register_census_tools()  # CZ CELLxGENE Census atlas (human + mouse)

        # Phase 2 tools - Optimization
        self.register_similarity_optimize_tools()
        self.register_multi_init_tools()
        self.register_ledidi_tools()  # Gradient-based optimization

        # Phase 2 tools - Validation
        self.register_jaspar_tools()
        self.register_tfmodisco_tools()
        self.register_motif_validate_tools()
        self.register_polygraph_tools()
        self.register_polygraph_ood_tools()

        # Phase 2 tools - Data discovery
        self.register_atlas_tools()
        self.register_atac_tools()

        # Human + mouse via gReLU (Borzoi, ATAC-CATlas, MPRA-Gosai)
        # MPRA-Gosai supersedes CODA/Malinois as the 200bp human MPRA tool.
        self.register_grelu_tools()

        # CODA/Malinois is deprecated (2026-04-23) — use grelu_optimize(model="mpra-gosai").
        # Intentionally not registered here. Call register_coda_tools() explicitly
        # if needed for benchmark reproducibility.
        # self.register_coda_tools()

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
        """Get schemas for all available tools.

        Note: Filters out tools with incomplete schemas (missing input_schema)
        to avoid API errors.
        """
        schemas = []
        for tool in self._tools.values():
            if not tool.available:
                continue
            # Only include tools with valid input_schema
            if 'input_schema' not in tool.schema:
                continue
            schemas.append(tool.schema)
        return schemas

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
        ...     model="claude-opus-4-6",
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
