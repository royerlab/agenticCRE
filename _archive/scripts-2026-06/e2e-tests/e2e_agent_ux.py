#!/usr/bin/env python
"""
E2E test: AgenticCREAgent with design plan confirmation + full logging.

Tests the PR #44 agent-ux flow end-to-end:
1. Agent receives a deliberately vague goal ("Design a MHB-specific enhancer at 16hpf")
2. Agent should present a Design Plan via AskUserQuestion before optimizing
3. FileLoggingHooks captures full reasoning trace, tool calls, transcript
4. Post-hoc ISM replay renders the optimization trajectory

Outputs:
  - SLURM log (stdout): real-time agent message stream
  - results/e2e_agent_ux/session_*/: FileLoggingHooks session files
  - results/e2e_agent_ux/agent_output.txt: raw agent text output
  - results/e2e_agent_ux/ism_replay.txt: ISM viewer replay

Usage:
    sbatch scripts/e2e-tests/run_agent_ux_e2e.sh
"""

import asyncio
import glob
import os
import sys
import time

os.environ.pop("CLAUDECODE", None)

# Ensure GPU tools run in-process (not as inner SLURM jobs).
# Set here so MCP server subprocesses also see it.
os.environ.setdefault("AGENTICCRE_EXECUTION_MODE", "direct")

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO_ROOT, "src"))

RESULTS_DIR = os.path.join(REPO_ROOT, "results", "e2e_agent_ux")


async def main():
    print("=" * 70)
    print("E2E Test: AgenticCREAgent — Design Plan Confirmation + Logging")
    print("=" * 70)
    print()

    # --- Prerequisites ---
    import torch
    if not torch.cuda.is_available():
        print("ERROR: No GPU available. Run on a GPU node via SLURM.")
        sys.exit(1)
    print(f"GPU: {torch.cuda.get_device_name(0)}")

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("ERROR: ANTHROPIC_API_KEY not set.")
        sys.exit(1)
    print(f"API key: ...{api_key[-4:]}")
    print()

    # --- Setup ---
    os.makedirs(RESULTS_DIR, exist_ok=True)

    from claude_agent_sdk import AssistantMessage, ResultMessage, SystemMessage, TextBlock, ToolUseBlock
    from agenticcre.agent import AgenticCREAgent

    # Deliberately vague goal — should trigger design plan confirmation flow.
    # "MHB" is a short name (not "midbrain-hindbrain boundary"), and we omit
    # objective_mode, optimizer, fp_name, insertion_site to force the agent
    # to fill in defaults and present a plan.
    goal = (
        "Design a MHB-specific enhancer at 16hpf. "
        "Use 10 ISM iterations for speed (this is a test run). "
        "Report the final specificity score, target/background means, "
        "and the designed sequence."
    )

    print(f"Goal: {goal}")
    print(f"Results dir: {RESULTS_DIR}")
    print()

    # --- Run agent ---
    agent = AgenticCREAgent(
        organism="zebrafish",
        model="claude-sonnet-4-5",
        verbose=True,
        log_dir=RESULTS_DIR,
        max_turns=25,
    )

    options = agent._build_options(goal)
    start_time = time.time()
    all_text = []
    tool_calls = []

    print("--- Agent stream begins ---")
    print()

    try:
        from claude_agent_sdk import query

        async for msg in query(prompt=goal, options=options):
            agent._messages.append(msg)
            agent._process_message(msg)

            if isinstance(msg, SystemMessage):
                subtype = getattr(msg, "subtype", "")
                if subtype == "init" and getattr(msg, "data", None):
                    mcp_status = msg.data.get("mcp_servers", [])
                    for s in mcp_status:
                        print(f"  MCP '{s.get('name', '?')}': {s.get('status', '?')}")

            elif isinstance(msg, AssistantMessage):
                for block in msg.content:
                    if isinstance(block, TextBlock):
                        all_text.append(block.text)
                        # Print abbreviated (first 5 lines, 120 chars each)
                        lines = block.text.strip().split("\n")
                        for line in lines[:8]:
                            print(f"  {line[:150]}")
                        if len(lines) > 8:
                            print(f"  ... ({len(lines)} total lines)")
                        print()
                    elif isinstance(block, ToolUseBlock):
                        name = getattr(block, "name", "?")
                        inp = getattr(block, "input", {})
                        tool_calls.append({"name": name, "input": inp})
                        print(f"  [TOOL] {name}")
                        for k in ["target_celltype", "timepoint", "max_iterations",
                                   "objective_mode", "output_csv", "question"]:
                            if k in inp:
                                print(f"    {k}: {str(inp[k])[:100]}")
                        print()

            elif isinstance(msg, ResultMessage):
                elapsed = time.time() - start_time
                cost = getattr(msg, "total_cost_usd", None)
                turns = getattr(msg, "num_turns", None)
                print()
                print(f"  ResultMessage: {msg.subtype}")
                print(f"  Turns: {turns}, Cost: ${cost:.4f}" if cost else f"  Turns: {turns}")
                print(f"  Elapsed: {elapsed:.0f}s ({elapsed/60:.1f} min)")

    except Exception as e:
        elapsed = time.time() - start_time
        print(f"\nFAILED after {elapsed:.0f}s: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()

    elapsed = time.time() - start_time

    # --- Finalize results ---
    result = agent.get_design_result()
    if hasattr(agent, "_hooks") and hasattr(agent._hooks, "end_session"):
        agent._hooks.end_session(result)

    # Save raw text output
    output_path = os.path.join(RESULTS_DIR, "agent_output.txt")
    with open(output_path, "w") as f:
        f.write("\n\n---\n\n".join(all_text))

    # --- Summary ---
    print()
    print("=" * 70)
    print("SUMMARY")
    print("=" * 70)
    print(f"Status: {result.status}")
    print(f"Elapsed: {elapsed:.0f}s ({elapsed/60:.1f} min)")
    print(f"Tool calls: {len(tool_calls)}")
    for tc in tool_calls:
        print(f"  - {tc['name']}")

    if result.designed_sequence:
        print(f"\nDesigned sequence ({len(result.designed_sequence)} bp):")
        print(f"  {result.designed_sequence[:80]}...")

    if result.scores:
        print(f"\nScores:")
        for k, v in result.scores.items():
            print(f"  {k}: {v}")

    if result.reasoning and result.reasoning.steps:
        print(f"\nReasoning trace: {len(result.reasoning.steps)} steps")
        for step in result.reasoning.steps:
            print(f"  {step.summary_line()}")

    cost = result.metadata.get("total_cost_usd")
    if cost:
        print(f"\nCost: ${cost:.4f}")

    # --- Session log listing ---
    print()
    print("Session files:")
    session_dirs = sorted(glob.glob(os.path.join(RESULTS_DIR, "session_*")))
    if session_dirs:
        latest_session = session_dirs[-1]
        for f in sorted(os.listdir(latest_session)):
            fpath = os.path.join(latest_session, f)
            size = os.path.getsize(fpath)
            print(f"  {f} ({size} bytes)")
    else:
        print("  (no session directory found)")

    # --- Post-hoc ISM replay ---
    print()
    print("=" * 70)
    print("ISM REPLAY")
    print("=" * 70)

    # Find optimization CSV (tool may have written one)
    csv_candidates = (
        glob.glob(os.path.join(RESULTS_DIR, "*.csv"))
        + glob.glob(os.path.join(RESULTS_DIR, "session_*", "*.csv"))
        + glob.glob(os.path.join(REPO_ROOT, "results", "optimization_history_*.csv"))
    )
    # Also check tool_calls for an output_csv parameter
    for tc in tool_calls:
        csv_param = tc["input"].get("output_csv", "")
        if csv_param and os.path.exists(csv_param):
            csv_candidates.append(csv_param)

    csv_candidates = [c for c in csv_candidates if os.path.exists(c) and os.path.getsize(c) > 0]

    if csv_candidates:
        csv_path = csv_candidates[0]
        print(f"Found CSV: {csv_path}")
        try:
            from rich.console import Console
            from agenticcre.cli.ism_viewer import ISMViewer

            replay_path = os.path.join(RESULTS_DIR, "ism_replay.txt")
            with open(replay_path, "w") as replay_file:
                console = Console(file=replay_file, width=120, force_terminal=True)
                viewer = ISMViewer(csv_path, console=console, metric="log_gap")
                viewer.poll_once()
                if viewer.state.rounds:
                    console.print(viewer.render())
                    viewer._print_summary()
                    print(f"ISM replay saved to: {replay_path}")
                    print(f"  Rounds: {len(viewer.state.rounds)}")
                    last = viewer.state.rounds[-1]
                    print(f"  Final specificity: {last.specificity:.4f}")
                    print(f"  Final target_mean: {last.target_mean:.4f}")
                    print(f"  Final background_mean: {last.background_mean:.4f}")
                else:
                    print("  (CSV exists but no rounds parsed)")
        except Exception as e:
            print(f"  ISM replay failed: {e}")
    else:
        print("  No optimization CSV found — ISM replay skipped.")

    print()
    print("E2E test complete.")


if __name__ == "__main__":
    asyncio.run(main())
