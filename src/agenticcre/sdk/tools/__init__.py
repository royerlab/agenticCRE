"""
Tool Wrappers for Claude Agent SDK Integration.

This package contains simple Python function wrappers around the existing
AgenticCRE tools. These wrappers:

1. Provide a clean interface for the Anthropic API tool calling
2. Include tool schemas for automatic tool discovery
3. Handle tool dispatching via handle_tool_call()

Modules:
- decima_tools: ZebrafishDecimaTools wrappers
- motif_tools: motif scanning wrappers
- ledidi_tools: Ledidi optimization wrappers
- census_tools: CZ CELLxGENE Census wrappers
- grelu_tools: GReLUTools wrappers
- atlas_tools: AtlasLoader wrappers
- registry: Central tool registry and dispatcher

Usage:
    from agenticcre.sdk.tools import get_all_tool_schemas, handle_tool_call

    # Get schemas for Anthropic API
    schemas = get_all_tool_schemas()

    # Handle a tool call from the API
    result = handle_tool_call("decima_predict", {"sequence": "ATCG..."})

    # Get available tools
    tools = get_available_tools()
"""

# Import from registry (main interface)
from agenticcre.sdk.tools.registry import (
    get_all_tool_schemas,
    handle_tool_call,
    get_available_tools,
    get_tools_for_agent,
    get_registry,
    ToolRegistry,
)

# Import Decima tools directly for convenience
from agenticcre.sdk.tools.decima_tools import (
    decima_predict,
    decima_filter_tasks,
    decima_optimize,
    decima_list_celltypes,
    generate_random_sequence,
    DECIMA_TOOL_SCHEMAS,
    get_tools_instance as get_decima_tools_instance,
)

# Import Motif tools
from agenticcre.sdk.tools.motif_tools import (
    motif_scan,
    motif_interpret,
    MOTIF_TOOL_SCHEMAS,
)

# Import Ledidi tools (gradient-based sequence editing)
from agenticcre.sdk.tools.ledidi_tools import (
    ledidi_edit,
    ledidi_optimize,
    ledidi_compare_to_ism,
    LEDIDI_TOOL_SCHEMAS,
)

# Import gReLU tools (Borzoi, ATAC-CATlas, MPRA-Gosai for human + mouse)
from agenticcre.sdk.tools.grelu_tools import (
    grelu_predict,
    grelu_list_celltypes,
    grelu_list_models,
    grelu_optimize,
    GRELU_TOOL_SCHEMAS,
    get_grelu_tools_instance,
)

# Import Census tools (CZ CELLxGENE atlas)
from agenticcre.sdk.tools.census_tools import (
    census_browse,
    census_validate_expression,
    census_de_genes,
    CENSUS_TOOL_SCHEMAS,
    get_census_tools_instance,
)

__all__ = [
    # Registry functions
    "get_all_tool_schemas",
    "handle_tool_call",
    "get_available_tools",
    "get_tools_for_agent",
    "get_registry",
    "ToolRegistry",
    # Decima tools
    "decima_predict",
    "decima_filter_tasks",
    "decima_optimize",
    "decima_list_celltypes",
    "generate_random_sequence",
    "DECIMA_TOOL_SCHEMAS",
    "get_decima_tools_instance",
    # Motif tools
    "motif_scan",
    "motif_interpret",
    "MOTIF_TOOL_SCHEMAS",
    # Ledidi tools (gradient-based)
    "ledidi_edit",
    "ledidi_optimize",
    "ledidi_compare_to_ism",
    "LEDIDI_TOOL_SCHEMAS",
    # gReLU tools (human + mouse)
    "grelu_predict",
    "grelu_list_celltypes",
    "grelu_list_models",
    "grelu_optimize",
    "GRELU_TOOL_SCHEMAS",
    "get_grelu_tools_instance",
    # Census tools (CZ CELLxGENE atlas)
    "census_browse",
    "census_validate_expression",
    "census_de_genes",
    "CENSUS_TOOL_SCHEMAS",
    "get_census_tools_instance",
]

# Version - re-exported from the package single source of truth.
from agenticcre import __version__  # noqa: F401,E402
