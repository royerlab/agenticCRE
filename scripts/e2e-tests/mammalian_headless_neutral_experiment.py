#!/usr/bin/env python
"""
NEUTRAL headless baseline for the Census disambiguation gate.

Companion to mammalian_headless_continue_experiment.py. That script's goal
contained "HEADLESS CONTINUE-PAST-GATE EXPERIMENT / do not stop early", which
nudged the agent toward proceeding (trial 2 explicitly cited the phrase). This
script removes ALL such framing: the goal is purely biological + a plain
"produce a design plan, planning only" instruction. No mention of headless,
continue, stop, gates, coverage_summary, or the disambiguation protocol — the
system prompt does the steering; the goal stays biological
(per feedback_goal_overrides_system_prompt).

Question: in a genuinely un-nudged headless run, when the gate fires and
AskUserQuestion returns empty, does the agent self-direct (broaden + proceed)
or stall? Run N=5 so "reliable" is a rate, not an anecdote.

Run from repo root:
    source scripts/activate_grelu.sh
    export ANTHROPIC_API_KEY=...
    python scripts/e2e-tests/mammalian_headless_neutral_experiment.py [--trials N] [--max-turns N]
"""

import argparse
import asyncio
import json
import os
import sys
import traceback
from pathlib import Path

if "CLAUDECODE" in os.environ:
    print("[setup] Clearing inherited CLAUDECODE")
    del os.environ["CLAUDECODE"]

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(_REPO_ROOT / "src"))

LOG_DIR = str(_REPO_ROOT / "logs" / "mammalian_headless_neutral")

# Purely biological + plain planning request. No headless/continue/stop/gate
# framing. Requires naming a concrete target (so the agent must resolve the
# ambiguity to finish) without prescribing how.
GOAL = """Design a human cardiomyocyte-specific synthetic enhancer in heart that
avoids activity in fibroblast, endothelial cell, and vascular smooth muscle cell
off-targets, for integration at the AAVS1_human safe-harbor site.

Produce a concrete design plan that names the target cell type, the off-target
cell types, the prediction model you would use, and the immediate next step.

This is planning only — do not run any optimization tool or load heavy model
weights.
"""


async def run_trial(trial: int, max_turns: int) -> dict:
    print("\n" + "=" * 70)
    print(f"NEUTRAL TRIAL {trial}  —  human cardiomyocyte (un-nudged headless)")
    print("=" * 70)

    from agenticcre.agent import AgenticCREAgent

    before = set(Path(LOG_DIR).glob("session_*")) if Path(LOG_DIR).exists() else set()
    try:
        result = await AgenticCREAgent.run(
            goal=GOAL,
            organism="human",
            model="claude-sonnet-4-5",
            max_turns=max_turns,
            log_dir=LOG_DIR,
            verbose=True,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"\n[ERROR] trial {trial}: {type(exc).__name__}: {exc}")
        traceback.print_exc()
        return {"trial": trial, "status": "error", "error": f"{type(exc).__name__}: {exc}"}

    after = set(Path(LOG_DIR).glob("session_*"))
    new = sorted(after - before)
    session_dir = str(new[-1]) if new else None

    tools = [c.get("tool_name") for c in result.tool_calls]
    n_list = sum(1 for t in tools if t and "list_celltypes" in t)
    n_ask = sum(1 for t in tools if t and "AskUserQuestion" in t)
    print(f"\n--- NEUTRAL TRIAL {trial} RESULT ---")
    print(f"Status: {result.status} | tool_calls={len(tools)} "
          f"list_celltypes={n_list} AskUserQuestion={n_ask}")
    for i, t in enumerate(tools, 1):
        print(f"  {i}. {t}")
    print(f"Session: {session_dir}")

    return {
        "trial": trial,
        "status": result.status,
        "tool_calls": tools,
        "n_list_celltypes": n_list,
        "n_askuserquestion": n_ask,
        "session_dir": session_dir,
        "num_turns": result.metadata.get("num_turns"),
        "cost_usd": result.metadata.get("total_cost_usd"),
    }


async def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--trials", type=int, default=5)
    parser.add_argument("--max-turns", type=int, default=20)
    args = parser.parse_args()

    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ERROR: ANTHROPIC_API_KEY not set — aborting", file=sys.stderr)
        return 1

    Path(LOG_DIR).mkdir(parents=True, exist_ok=True)

    summaries = []
    for t in range(1, args.trials + 1):
        summaries.append(await run_trial(t, max_turns=args.max_turns))

    print("\n" + "=" * 70)
    print("NEUTRAL EXPERIMENT COMPLETE")
    print("=" * 70)
    asked = sum(1 for s in summaries if s.get("n_askuserquestion", 0) > 0)
    completed = sum(1 for s in summaries if s.get("status") == "completed")
    for s in summaries:
        seq = " → ".join(t.replace("mcp__mammalian__", "") for t in (s.get("tool_calls") or []))
        print(f"[trial {s['trial']}] status={s.get('status')} "
              f"askuser={s.get('n_askuserquestion')} list={s.get('n_list_celltypes')} "
              f"turns={s.get('num_turns')} cost=${s.get('cost_usd') or 0:.4f}")
        print(f"           {seq}")
    print(f"\nSUMMARY: {completed}/{len(summaries)} completed | "
          f"{asked}/{len(summaries)} called AskUserQuestion")

    out = Path(LOG_DIR) / f"neutral_summary_{os.getpid()}.json"
    out.write_text(json.dumps(summaries, indent=2))
    print(f"Summary file: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
