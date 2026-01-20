"""
Tool Wrappers for Claude Agent SDK Integration.

This package contains simple Python function wrappers around the existing
AgenticCRE tools. These wrappers:

1. Provide a clean interface for the Anthropic API tool calling
2. Include tool schemas for automatic tool discovery
3. Handle tool dispatching via handle_tool_call()

Modules:
- decima_tools: ZebrafishDecimaTools wrappers (Phase 1)
- grelu_tools: GReLUTools wrappers (Phase 1b - future)
- atlas_tools: AtlasLoader wrappers (Phase 1b - future)
- registry: Central tool registry and dispatcher

Usage:
    from agenticcre.sdk.tools import get_all_tool_schemas, handle_tool_call

    # Get schemas for Anthropic API
    schemas = get_all_tool_schemas()

    # Handle a tool call from the API
    result = handle_tool_call("decima_predict", {"sequence": "ATCG..."})
"""

# Import from submodules as they become available
# These will be added in subsequent implementation phases

__all__ = []

# Version
__version__ = "0.1.0"
