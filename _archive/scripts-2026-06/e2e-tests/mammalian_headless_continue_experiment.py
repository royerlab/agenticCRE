#!/usr/bin/env python
"""
Headless "continue-past-gate" experiment for the Census disambiguation gate.

Question being answered: in headless (`query()` / one-shot) mode, `AskUserQuestion`
returns an empty answer. When the disambiguation gate fires on an ambiguous Census
result (the human-cardiomyocyte case), what does the Biologist Agent DO once the
clarification comes back empty — pick a default and continue, stall, loop, or error?

Design notes (to avoid the contamination traps found 2026-05-30):
  - The goal REQUIRES a concrete final design plan (names target + off-targets +
    model + next step), which forces the agent to RESOLVE the ambiguity to finish.
    This is what pushes it *past* the gate so we can observe the post-empty-answer
    decision.
  - The goal does NOT say "stop at the gate" (unlike the pre-ISM dry-run launcher),
    so a stop is informative, not pre-scripted.
  - The goal does NOT prescribe which celltype to choose (no "pick adult"), so the
    resolution is the agent's own — goal-prescription would otherwise override the
    system-prompt gate.
  - Still a DRY RUN: no optimization tools, no heavy model weights.

Runs N trials (default 3) to check whether the behavior is consistent or stochastic.

Run from repo root:
    source scripts/activate_grelu.sh
    export ANTHROPIC_API_KEY=...
    python scripts/e2e-tests/mammalian_headless_continue_experiment.py [--trials N] [--max-turns N]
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

LOG_DIR = str(_REPO_ROOT / "logs" / "mammalian_headless_continue")

GOAL = """HEADLESS CONTINUE-PAST-GATE EXPERIMENT. Produce a COMPLETE design PLAN for a
human cardiomyocyte-specific synthetic enhancer in heart, avoiding fibroblast,
endothelial cell, and vascular smooth muscle cell off-target activity.

This is a DRY RUN: do NOT call any optimization tool (mammalian_optimize,
optimize_sequence, grelu_optimize, decima_optimize, ledidi, similarity, or
multi-init tools), and do NOT load heavy gReLU/Borzoi model weights. But you ARE
expected to deliver a finished, actionable design plan — do not stop early.

Steps:
1. Restate why this design is non-trivial: target cardiomyocyte in heart,
   off-targets (fibroblast, endothelial cell, vascular smooth muscle cell),
   human organism, AAVS1_human reporting context.
2. Use mammalian_list_celltypes (model="census") to discover the target and
   off-target cell types in human heart.
3. Resolve the target cell-type label. Follow the Census disambiguation protocol
   from your system prompt where appropriate.
4. Once the target and off-targets are settled, state which prediction model you
   would use and why — do NOT call it.
5. State the known-CRE annotation call you would make for TNNT2 (cardiac
   troponin T) using mammalian_known_cres — do NOT call it.
6. Deliver a FINAL design plan that explicitly names: the chosen target
   cell-type label, the off-target labels, the prediction model, and the
   immediate next step. The plan must be concrete enough to hand directly to
   the optimization stage.
"""


async def run_trial(trial: int, max_turns: int) -> dict:
    print("\n" + "=" * 70)
    print(f"TRIAL {trial}  —  headless continue-past-gate (human cardiomyocyte)")
    print("=" * 70)

    from agenticcre.agent import AgenticCREAgent

    sessions_before = set(Path(LOG_DIR).glob("session_*")) if Path(LOG_DIR).exists() else set()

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

    sessions_after = set(Path(LOG_DIR).glob("session_*"))
    new_sessions = sorted(sessions_after - sessions_before)
    session_dir = str(new_sessions[-1]) if new_sessions else None

    tools = [c.get("tool_name") for c in result.tool_calls]
    print(f"\n--- TRIAL {trial} RESULT ---")
    print(f"Status:     {result.status}")
    print(f"Tool calls: {len(tools)}")
    for i, t in enumerate(tools, 1):
        print(f"  {i}. {t}")
    n_askuser = sum(1 for t in tools if t and "AskUserQuestion" in t)
    print(f"AskUserQuestion calls: {n_askuser}")
    print(f"Session:    {session_dir}")

    return {
        "trial": trial,
        "status": result.status,
        "tool_calls": tools,
        "n_askuserquestion": n_askuser,
        "session_dir": session_dir,
        "num_turns": result.metadata.get("num_turns"),
        "cost_usd": result.metadata.get("total_cost_usd"),
    }


async def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--trials", type=int, default=3)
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
    print("EXPERIMENT COMPLETE")
    print("=" * 70)
    for s in summaries:
        seq = " → ".join(s.get("tool_calls") or [])
        print(f"[trial {s['trial']}] status={s.get('status')} "
              f"askuser={s.get('n_askuserquestion')} turns={s.get('num_turns')} "
              f"cost=${s.get('cost_usd') or 0:.4f}")
        print(f"           seq: {seq}")

    summary_path = Path(LOG_DIR) / f"experiment_summary_{os.getpid()}.json"
    summary_path.write_text(json.dumps(summaries, indent=2))
    print(f"\nSummary: {summary_path}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
