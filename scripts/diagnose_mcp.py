#!/usr/bin/env python
"""Diagnose why MCP servers crash the SDK."""

import asyncio
import os
import sys

os.environ.pop("CLAUDECODE", None)
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from claude_agent_sdk import ClaudeAgentOptions, query, tool, create_sdk_mcp_server


async def test_with_stderr(label, **opts):
    stderr_lines = []
    base = dict(
        system_prompt="You are a test assistant.",
        max_turns=1,
        permission_mode="bypassPermissions",
        env={"CLAUDECODE": ""},
        stderr=lambda l: stderr_lines.append(l),
    )
    merged = {**base, **opts}
    options = ClaudeAgentOptions(**merged)
    print(f"\n--- {label} ---")
    try:
        async for msg in query(prompt="Say hello.", options=options):
            print(f"  msg: {type(msg).__name__}")
        print("  PASSED")
    except Exception as e:
        print(f"  FAILED: {type(e).__name__}: {str(e)[:200]}")
    if stderr_lines:
        print(f"  stderr ({len(stderr_lines)} lines):")
        for line in stderr_lines[:30]:
            print(f"    {line.rstrip()}")


async def main():
    print("MCP Server Diagnostic")

    # Test 1: Trivial inline MCP tool (not from our codebase)
    @tool("say_hi", "Says hello", {"name": str})
    async def say_hi(args):
        return {"content": [{"type": "text", "text": f"Hello {args['name']}!"}]}

    trivial_server = create_sdk_mcp_server("trivial", tools=[say_hi])
    await test_with_stderr("trivial MCP server",
                           mcp_servers={"trivial": trivial_server})

    # Test 2: Our prediction server
    from agenticcre.mcp import create_prediction_server
    await test_with_stderr("prediction server",
                           mcp_servers={"prediction": create_prediction_server()})

    # Test 3: Just one tool from our codebase
    import json

    @tool(
        "test_decima_list",
        "List cell types (test wrapper)",
        {"type": "object", "properties": {"timepoint": {"type": "string"}}, "required": []},
    )
    async def test_list(args):
        return {"content": [{"type": "text", "text": json.dumps({"test": True})}]}

    single_server = create_sdk_mcp_server("single", tools=[test_list])
    await test_with_stderr("single custom tool",
                           mcp_servers={"single": single_server})


if __name__ == "__main__":
    asyncio.run(main())
