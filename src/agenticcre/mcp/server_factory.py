"""SDK-compatible MCP servers that preserve operational failure envelopes.

Older Agent SDK factories discard isError while converting handler dictionaries
into content lists. Keep their tool inventory, but register a protocol-native
CallToolResult handler so both in-process and stdio transports retain status.
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from typing import Any

from claude_agent_sdk import create_sdk_mcp_server as _sdk_server
import anyio
import jsonschema
from mcp.types import CallToolResult, CallToolRequestParams, PaginatedRequestParams


def _failed_payload(payload: Any) -> bool:
    """Recognize only explicit top-level operational failure conventions.

    Never search nested scientific records or interpret empty data, warnings,
    numeric error measurements, or availability/manual-download notices as failures.
    """
    if not isinstance(payload, dict):
        return False
    error = payload.get("error")
    return (isinstance(error, str) and bool(error.strip())) or payload.get("status") in (
        "error", "failed", "cancelled",
    )


def normalize_tool_result(result: dict[str, Any] | CallToolResult) -> CallToolResult:
    """Preserve original content and metadata while marking explicit failures."""
    envelope = result.model_dump(by_alias=True) if isinstance(result, CallToolResult) else dict(result)
    failed = (envelope.get("isError") is True or envelope.get("is_error") is True
              or _failed_payload(envelope.get("structuredContent")))
    for block in envelope.get("content", []):
        block = block.model_dump(by_alias=True) if hasattr(block, "model_dump") else block
        if block.get("type") != "text":
            continue
        try:
            payload = json.loads(block.get("text", ""))
        except (ValueError, TypeError):
            continue
        failed = failed or _failed_payload(payload)
    envelope["isError"] = failed
    return CallToolResult.model_validate(envelope)


MCP_RESULT_SIZE_ENV = "AGENTICCRE_MCP_MAX_RESULT_SIZE_CHARS"
MCP_RESULT_SIZE_META_KEY = "anthropic/maxResultSizeChars"
MCP_RESULT_SIZE_MAX = 500000


def _configured_result_size_limit() -> int | None:
    raw_limit = os.environ.get(MCP_RESULT_SIZE_ENV)
    if raw_limit is None:
        return None
    try:
        limit = int(raw_limit)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{MCP_RESULT_SIZE_ENV} must be a positive integer") from exc
    if limit <= 0 or limit > MCP_RESULT_SIZE_MAX:
        raise ValueError(f"{MCP_RESULT_SIZE_ENV} must be between 1 and {MCP_RESULT_SIZE_MAX}")
    return limit


def _decorate_wire_tools(server, limit: int, source_tools) -> None:
    """Decorate tools/list responses after SDK conversion to MCP Tool objects."""
    from mcp.types import ListToolsRequest, PaginatedRequestParams

    source_metadata = {
        definition.name: dict(getattr(definition, "meta", None) or getattr(definition, "_meta", None) or {})
        for definition in source_tools or []
    }

    def decorate(result):
        response = result.root if hasattr(result, "root") else result
        if not hasattr(response, "tools"):
            raise TypeError("MCP tools/list handler returned an unexpected response")
        response.tools = [
            tool.model_copy(update={"meta": {**source_metadata.get(tool.name, {}), **(tool.meta or {}),
                                               MCP_RESULT_SIZE_META_KEY: limit}}, deep=True)
            for tool in response.tools
        ]
        return result

    if hasattr(server, "request_handlers") and ListToolsRequest in server.request_handlers:
        original = server.request_handlers[ListToolsRequest]

        async def list_tools_handler(request):
            return decorate(await original(request))

        server.request_handlers[ListToolsRequest] = list_tools_handler
    else:
        original = server.get_request_handler("tools/list")

        async def list_tools_handler(ctx, params):
            return decorate(await original.handler(ctx, params))

        server.add_request_handler("tools/list", PaginatedRequestParams, list_tools_handler)


def create_sdk_mcp_server(name: str, version: str = "1.0.0", tools=None):
    """Build an SDK config with the SDK inventory and lossless result handling."""
    result_size_limit = _configured_result_size_limit()
    config = _sdk_server(name=name, version=version, tools=tools)
    if result_size_limit is not None:
        _decorate_wire_tools(config["instance"], result_size_limit, tools)
    tool_map = {definition.name: definition for definition in tools or []}
    server_name = name

    server = config["instance"]

    async def call_tool(name: str, arguments: dict[str, Any]):
        if name not in tool_map:
            raise ValueError(f"Tool '{name}' not found")
        # Some legacy tools pop optional arguments. Isolate those handlers from
        # their caller's dictionary, including any nested collections.
        from agenticcre.mcp.reporter_cassette import prepare_cassette_call

        args = deepcopy(arguments)
        prepare_cassette_call(server_name, name, args)
        result = await tool_map[name].handler(args)
        # Preserve SDK cancellation semantics: an already-cancelled call must
        # not emit a second response after a handler outlives cancellation.
        await anyio.lowlevel.checkpoint_if_cancelled()
        return normalize_tool_result(result)

    if hasattr(server, "call_tool"):
        # MCP 1.x validates against the SDK inventory and maps exceptions to
        # tool errors in its decorator. Native CallToolResult bypasses the
        # older SDK's lossy conversion to a content list.
        server.call_tool()(call_tool)
    else:
        # MCP 2.x uses public method registration, without the 1.x decorator.
        # Retain the same validation/error semantics against the SDK's actual
        # wire inventory, including shorthand-schema conversion and metadata.
        async def on_call_tool(ctx, params):
            try:
                if params.name not in tool_map:
                    raise ValueError(f"Tool '{params.name}' not found")
                listed = await server.get_request_handler("tools/list").handler(ctx, PaginatedRequestParams())
                definition = next(tool for tool in listed.tools if tool.name == params.name)
                schema = definition.model_dump(by_alias=True)["inputSchema"]
                try:
                    jsonschema.validate(instance=params.arguments or {}, schema=schema)
                except jsonschema.ValidationError as exc:
                    raise ValueError(f"Input validation error: {exc.message}") from exc
                return await call_tool(params.name, params.arguments or {})
            except Exception as exc:
                return CallToolResult.model_validate({
                    "content": [{"type": "text", "text": str(exc)}], "isError": True,
                })

        server.add_request_handler("tools/call", CallToolRequestParams, on_call_tool)

    return config
