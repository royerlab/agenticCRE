#!/usr/bin/env python
"""Bisect which ClaudeAgentOptions setting crashes the SDK."""

import asyncio
import os
import sys

os.environ.pop("CLAUDECODE", None)
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from claude_agent_sdk import ClaudeAgentOptions, query, AgentDefinition


PROMPT = "Say 'hello' and nothing else."
BASE_OPTS = dict(
    system_prompt="You are a test assistant.",
    max_turns=1,
    permission_mode="bypassPermissions",
    env={"CLAUDECODE": ""},
)


async def try_query(label, **extra_opts):
    print(f"  {label}...", end=" ", flush=True)
    stderr_lines = []
    merged = {**BASE_OPTS, **extra_opts, "stderr": lambda l: stderr_lines.append(l)}
    opts = ClaudeAgentOptions(**merged)
    try:
        async for msg in query(prompt=PROMPT, options=opts):
            pass
        print("OK")
        return True
    except Exception as e:
        err = str(e)[:120]
        print(f"FAILED: {err}")
        if stderr_lines:
            for line in stderr_lines[:5]:
                print(f"    stderr: {line.rstrip()}")
        return False


async def main():
    print("\nOptions Bisection Test")
    print("=" * 60)

    # 1. Baseline (already known to work)
    await try_query("baseline (no extras)")

    # 2. Add system prompt (long)
    from agenticcre.sdk_agents import get_orchestrator_prompt_for_sdk
    long_prompt = get_orchestrator_prompt_for_sdk("zebrafish")
    await try_query("long system prompt", system_prompt=long_prompt)

    # 3. Add allowed_tools
    await try_query("allowed_tools", allowed_tools=[
        "Task", "AskUserQuestion", "Read",
        "mcp__prediction__*", "mcp__optimization__*",
        "mcp__analysis__*", "mcp__discovery__*",
    ])

    # 4. Add agents only
    agents = {
        "test-agent": AgentDefinition(
            description="A test agent",
            prompt="You are a test agent.",
            model="sonnet",
        ),
    }
    await try_query("agents only", agents=agents)

    # 5. Add MCP servers only
    from agenticcre.mcp import create_all_servers
    servers = create_all_servers()
    await try_query("MCP servers only", mcp_servers=servers)

    # 6. Add MCP servers one at a time
    from agenticcre.mcp import (
        create_prediction_server,
        create_optimization_server,
        create_analysis_server,
        create_discovery_server,
    )
    await try_query("prediction server only",
                    mcp_servers={"prediction": create_prediction_server()})
    await try_query("optimization server only",
                    mcp_servers={"optimization": create_optimization_server()})
    await try_query("analysis server only",
                    mcp_servers={"analysis": create_analysis_server()})
    await try_query("discovery server only",
                    mcp_servers={"discovery": create_discovery_server()})

    # 7. Add hooks only
    from agenticcre.hooks import ReasoningCaptureHooks
    hooks = ReasoningCaptureHooks(session_id="test", goal="test")
    await try_query("hooks only", hooks=hooks.as_sdk_hooks())

    # 8. Full combination
    from agenticcre.sdk_agents import get_all_specialists
    await try_query("FULL (all options)",
                    system_prompt=long_prompt,
                    mcp_servers=servers,
                    agents=get_all_specialists("zebrafish"),
                    hooks=hooks.as_sdk_hooks(),
                    allowed_tools=[
                        "Task", "AskUserQuestion", "Read",
                        "mcp__prediction__*", "mcp__optimization__*",
                        "mcp__analysis__*", "mcp__discovery__*",
                    ])

    print("\nDone.")


if __name__ == "__main__":
    asyncio.run(main())
