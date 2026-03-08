#!/usr/bin/env python
"""Test MCP with timeout and debug logging."""

import asyncio
import os
import sys
import signal

os.environ.pop("CLAUDECODE", None)
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

# Enable SDK debug logging (only for claude_agent_sdk)
import logging
logging.basicConfig(level=logging.WARNING)
logging.getLogger("claude_agent_sdk").setLevel(logging.DEBUG)


async def main():
    from claude_agent_sdk import ClaudeAgentOptions, query, tool, create_sdk_mcp_server

    @tool("say_hi", "Says hello", {"name": str})
    async def say_hi(args):
        print(f"  [TOOL CALLED] say_hi with args={args}", flush=True)
        return {"content": [{"type": "text", "text": "Hello " + args.get("name", "world")}]}

    server = create_sdk_mcp_server("test", tools=[say_hi])

    opts = ClaudeAgentOptions(
        system_prompt="You are a test. Use the say_hi tool.",
        max_turns=2,
        permission_mode="bypassPermissions",
        env={"CLAUDECODE": ""},
        mcp_servers={"test": server},
    )

    print("Starting query with 45s timeout...", flush=True)
    try:
        result = await asyncio.wait_for(_run_query(opts), timeout=45)
        if result:
            print("PASSED")
    except asyncio.TimeoutError:
        print("TIMED OUT after 45s - MCP initialization probably hangs")
    except Exception as e:
        print(f"FAILED: {type(e).__name__}: {e}")
        if hasattr(e, "exceptions"):
            for i, sub in enumerate(e.exceptions):
                print(f"  sub[{i}]: {type(sub).__name__}: {sub}")


async def _run_query(opts):
    from claude_agent_sdk import query
    async for msg in query(prompt="Call say_hi with name='world'", options=opts):
        print(f"  msg: {type(msg).__name__}: {str(msg)[:150]}", flush=True)
    return True


if __name__ == "__main__":
    asyncio.run(main())
