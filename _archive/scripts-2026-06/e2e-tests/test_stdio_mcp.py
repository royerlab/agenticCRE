#!/usr/bin/env python
"""Test MCP servers via stdio transport (workaround for in-process bug)."""

import asyncio
import os
import sys

os.environ.pop("CLAUDECODE", None)
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from claude_agent_sdk import ClaudeAgentOptions, query, SystemMessage, AssistantMessage, ResultMessage
from agenticcre.mcp.server_runner import get_stdio_mcp_configs


async def main():
    configs = get_stdio_mcp_configs()
    print("MCP stdio configs:")
    for name, cfg in configs.items():
        cmd = cfg["command"]
        args = " ".join(cfg["args"])
        print(f"  {name}: {cmd} {args}")
    print()

    opts = ClaudeAgentOptions(
        system_prompt="You are a test assistant. Use the available MCP tools when asked.",
        max_turns=3,
        permission_mode="bypassPermissions",
        env={"CLAUDECODE": ""},
        mcp_servers=configs,
        allowed_tools=[
            "mcp__prediction__*",
            "mcp__optimization__*",
            "mcp__analysis__*",
            "mcp__discovery__*",
        ],
    )

    print("Sending query...")
    try:
        async for msg in query(
            prompt="Call decima_list_celltypes to list available cell types at 16hpf. Report the count.",
            options=opts,
        ):
            if isinstance(msg, SystemMessage):
                mcp_status = msg.data.get("mcp_servers", []) if msg.data else []
                print(f"  SystemMessage: {msg.subtype}")
                for s in mcp_status:
                    sname = s.get("name", "?")
                    status = s.get("status", "?")
                    print(f"    MCP '{sname}': {status}")
            elif isinstance(msg, AssistantMessage):
                for block in msg.content:
                    btype = getattr(block, "type", "?")
                    if btype == "text":
                        print(f"  AssistantMessage (text): {block.text[:200]}")
                    elif btype == "tool_use":
                        print(f"  AssistantMessage (tool_use): {block.name}")
                    else:
                        print(f"  AssistantMessage ({btype})")
            elif isinstance(msg, ResultMessage):
                print(f"  ResultMessage: {msg.subtype}")
                cost = getattr(msg, "total_cost_usd", None)
                if cost:
                    print(f"    Cost: ${cost:.4f}")
            else:
                print(f"  {type(msg).__name__}")

        print("\nPASSED!")
    except Exception as e:
        print(f"\nFAILED: {type(e).__name__}: {e}")
        if hasattr(e, "exceptions"):
            for i, sub in enumerate(e.exceptions):
                print(f"  sub[{i}]: {sub}")


if __name__ == "__main__":
    asyncio.run(main())
