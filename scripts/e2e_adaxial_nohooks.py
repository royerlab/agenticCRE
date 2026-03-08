#!/usr/bin/env python
"""
E2E test: adaxial cell enhancer — no hooks, minimal SDK options.

Bypasses the hook stream-closed issue by using raw SDK query()
with only stdio MCP servers, no hooks.
"""

import asyncio
import os
import sys
import time

os.environ.pop("CLAUDECODE", None)
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

RESULTS_DIR = "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-sdk-migrate/results/e2e_sdk_test"


async def main():
    print("=" * 60)
    print("E2E Test: Adaxial Cell (no hooks, minimal options)")
    print("=" * 60)

    import torch
    if not torch.cuda.is_available():
        print("ERROR: No GPU. Run on GPU node.")
        sys.exit(1)
    print(f"GPU: {torch.cuda.get_device_name(0)}")

    os.makedirs(RESULTS_DIR, exist_ok=True)
    csv_path = os.path.join(RESULTS_DIR, "e2e_adaxial_seed42_100iter.csv")

    from claude_agent_sdk import ClaudeAgentOptions, query, AssistantMessage, ResultMessage, SystemMessage
    from agenticcre.mcp.server_runner import get_stdio_mcp_configs

    goal = (
        f"Design an adaxial cell-specific enhancer at 16hpf using decima_optimize. "
        f"Use these exact parameters:\n"
        f"- target_celltype: 'adaxial_cell'\n"
        f"- timepoint: '16hpf'\n"
        f"- max_iterations: 100\n"
        f"- element_length: 200\n"
        f"- output_csv: '{csv_path}'\n"
        f"\n"
        f"Do NOT provide a start_sequence (let it generate a random 200bp sequence). "
        f"Do NOT provide a cargo_seq (the EBFP default matches the training constructs). "
        f"After optimization completes, report the final specificity score, "
        f"target_mean, background_mean, and the full designed sequence."
    )

    # Minimal options: no hooks, no agents, just MCP servers
    opts = ClaudeAgentOptions(
        system_prompt=(
            "You are a CRE design assistant. You have access to MCP tools for "
            "sequence optimization. Call the requested tool with the exact parameters given. "
            "Report results clearly."
        ),
        model="claude-sonnet-4-5",
        max_turns=10,
        permission_mode="bypassPermissions",
        env={"CLAUDECODE": ""},
        mcp_servers=get_stdio_mcp_configs(),
        allowed_tools=[
            "mcp__prediction__*",
            "mcp__optimization__*",
        ],
    )

    print(f"Output CSV: {csv_path}")
    print(f"Sending goal to agent...")
    print()
    start_time = time.time()

    tool_calls = []
    final_text = ""

    try:
        async for msg in query(prompt=goal, options=opts):
            if isinstance(msg, SystemMessage):
                if msg.subtype == "init" and msg.data:
                    mcp_status = msg.data.get("mcp_servers", [])
                    for s in mcp_status:
                        name = s.get("name", "?")
                        status = s.get("status", "?")
                        print(f"  MCP '{name}': {status}")

            elif isinstance(msg, AssistantMessage):
                for block in msg.content:
                    btype = getattr(block, "type", "?")
                    if btype == "text":
                        final_text = block.text
                        # Print abbreviated
                        lines = block.text.strip().split("\n")
                        for line in lines[:5]:
                            print(f"  {line[:120]}")
                        if len(lines) > 5:
                            print(f"  ... ({len(lines)} total lines)")
                    elif btype == "tool_use":
                        name = getattr(block, "name", "?")
                        inp = getattr(block, "input", {})
                        tool_calls.append({"name": name, "input": inp})
                        print(f"  [TOOL] {name}")
                        # Show key params
                        for k in ["target_celltype", "max_iterations", "output_csv"]:
                            if k in inp:
                                val = str(inp[k])[:80]
                                print(f"    {k}: {val}")
                    elif btype == "tool_result":
                        content = getattr(block, "content", "")
                        if isinstance(content, str) and len(content) > 200:
                            print(f"  [RESULT] {content[:200]}...")
                        elif isinstance(content, str):
                            print(f"  [RESULT] {content}")

            elif isinstance(msg, ResultMessage):
                elapsed = time.time() - start_time
                cost = getattr(msg, "total_cost_usd", None)
                turns = getattr(msg, "num_turns", None)
                print(f"\n  ResultMessage: {msg.subtype}")
                print(f"  Turns: {turns}, Cost: ${cost:.4f}" if cost else f"  Turns: {turns}")
                print(f"  Elapsed: {elapsed:.0f}s ({elapsed/60:.1f} min)")

        elapsed = time.time() - start_time
        print()
        print("=" * 60)
        print("SUMMARY")
        print("=" * 60)
        print(f"Tool calls: {len(tool_calls)}")
        for tc in tool_calls:
            print(f"  - {tc['name']}")
        print(f"Elapsed: {elapsed:.0f}s ({elapsed/60:.1f} min)")

        # Check CSV
        if os.path.exists(csv_path):
            with open(csv_path) as f:
                lines = f.readlines()
            print(f"\nCSV: {csv_path} ({len(lines)} lines)")
            if len(lines) > 1:
                # Parse last line
                last = lines[-1].strip().split(",")
                header = lines[0].strip().split(",")
                print(f"  Header: {header}")
                print(f"  Last row: {last}")
                # Find specificity column
                if "Specificity" in header:
                    idx = header.index("Specificity")
                    print(f"\n  Final specificity: {last[idx]}")
                    print(f"  Baseline specificity: 9.698")
        else:
            print(f"\nCSV NOT found at {csv_path}")

        # Print final agent text (may contain results)
        if final_text and "specificity" in final_text.lower():
            print(f"\nAgent final report (last 500 chars):")
            print(final_text[-500:])

    except Exception as e:
        elapsed = time.time() - start_time
        print(f"\nFAILED after {elapsed:.0f}s: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())
