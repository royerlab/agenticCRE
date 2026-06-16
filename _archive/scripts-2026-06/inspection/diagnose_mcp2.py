#!/usr/bin/env python
"""Test MCP with bundled CLI vs user CLI."""

import asyncio
import os
import sys

os.environ.pop("CLAUDECODE", None)
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from claude_agent_sdk import ClaudeAgentOptions, query, tool, create_sdk_mcp_server

@tool("say_hi", "Says hello to someone", {"name": str})
async def say_hi(args):
    return {"content": [{"type": "text", "text": "Hello " + args.get("name", "world") + "!"}]}

server = create_sdk_mcp_server("test", tools=[say_hi])


async def test(label, cli_path=None):
    stderr_lines = []
    opts = dict(
        system_prompt="You are a test assistant. Use the say_hi tool.",
        max_turns=2,
        permission_mode="bypassPermissions",
        env={"CLAUDECODE": ""},
        stderr=lambda l: stderr_lines.append(l),
        mcp_servers={"test": server},
    )
    if cli_path:
        opts["cli_path"] = cli_path

    options = ClaudeAgentOptions(**opts)
    print(f"\n--- {label} ---")
    if cli_path:
        print(f"  cli_path: {cli_path}")
    else:
        print(f"  cli_path: (SDK default/bundled)")

    try:
        msgs = []
        async for msg in query(prompt="Use the say_hi tool with name='test'", options=options):
            msgs.append(msg)
            print(f"  msg: {type(msg).__name__}")
        print(f"  PASSED ({len(msgs)} messages)")
    except Exception as e:
        print(f"  FAILED: {type(e).__name__}: {str(e)[:300]}")

    if stderr_lines:
        print(f"  stderr ({len(stderr_lines)} lines):")
        for line in stderr_lines[:30]:
            print(f"    {line.rstrip()}")


async def main():
    print("MCP Server + CLI Version Test")

    # Test 1: SDK default (bundled CLI v2.1.63)
    await test("bundled CLI (no cli_path)")

    # Test 2: User CLI v2.1.52
    user_cli = "/hpc/mydata/yang-joon.kim/claude-code/bin/claude"
    if os.path.isfile(user_cli):
        await test("user CLI v2.1.52", cli_path=user_cli)

    # Test 3: Bundled CLI explicit path
    bundled = "/home/yang-joon.kim/.conda/envs/gReLu/lib/python3.10/site-packages/claude_agent_sdk/_bundled/claude"
    if os.path.isfile(bundled):
        await test("bundled CLI explicit", cli_path=bundled)


if __name__ == "__main__":
    asyncio.run(main())
