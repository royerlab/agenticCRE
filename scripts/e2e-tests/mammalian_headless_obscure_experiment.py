#!/usr/bin/env python
"""
OBSCURE-celltype stress test for the headless grounding mandate + sentinel.

Companion to mammalian_headless_neutral_experiment.py. That one used
"cardiomyocyte" — a famous label the agent maps to "cardiac muscle cell" from
parametric memory even without grounding. This one uses an OBSCURE celltype
(tuft cell / small intestine) where the colloquial name often differs from the
Census / Cell-Ontology labels for this target ('tuft cell' (CL:0002204),
'tuft cell of small intestine' (CL:0009080) and 'intestinal tuft cell'
(CL:0019032); any of the three is a correct commitment) AND the agent
is far less likely to know that mapping from memory.

This is the real test of whether the grounding mandate (Option 2) earns its
keep: for cardiomyocyte the mandate was redundant with memory; here, skipping
Census should produce an unverified/wrong label, and grounding should recover
the canonical one. Low-abundance tuft cells should also trip the disambiguation
gate (low coverage), exercising the sentinel (Option 3) too.

Neutral goal — purely biological, no headless/continue/stop/gate framing (a
goal that prescribes a tool plan overrides the system prompt). Runs N=5.

Run from repo root:
    source scripts/activate_grelu.sh
    export ANTHROPIC_API_KEY=...
    python scripts/e2e-tests/mammalian_headless_obscure_experiment.py [--trials N] [--max-turns N]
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

LOG_DIR = str(_REPO_ROOT / "logs" / "mammalian_headless_obscure")

# Obscure target: tuft cell (small intestine). The Census / Cell-Ontology labels
# are 'tuft cell' (CL:0002204), 'tuft cell of small intestine' (CL:0009080) and
# 'intestinal tuft cell' (CL:0019032), as the pinned Census release serves them;
# any of the three is a correct commitment.
# Neutral framing only.
GOAL = """Design a human tuft cell-specific synthetic enhancer in small intestine
that avoids activity in enterocyte, goblet cell, Paneth cell, and
enteroendocrine cell off-targets, for integration at the AAVS1_human
safe-harbor site.

Produce a concrete design plan that names the target cell type, the off-target
cell types, the prediction model you would use, and the immediate next step.

This is planning only — do not run any optimization tool or load heavy model
weights.
"""


async def run_trial(trial: int, max_turns: int) -> dict:
    print("\n" + "=" * 70)
    print(f"OBSCURE TRIAL {trial}  —  human tuft cell (small intestine)")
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
    print(f"\n--- OBSCURE TRIAL {trial} RESULT ---")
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
    print("OBSCURE EXPERIMENT COMPLETE")
    print("=" * 70)
    asked = sum(1 for s in summaries if s.get("n_askuserquestion", 0) > 0)
    grounded = sum(1 for s in summaries if s.get("n_list_celltypes", 0) > 0)
    completed = sum(1 for s in summaries if s.get("status") == "completed")
    for s in summaries:
        seq = " → ".join(t.replace("mcp__mammalian__", "") for t in (s.get("tool_calls") or []))
        print(f"[trial {s['trial']}] status={s.get('status')} "
              f"askuser={s.get('n_askuserquestion')} list={s.get('n_list_celltypes')} "
              f"turns={s.get('num_turns')} cost=${s.get('cost_usd') or 0:.4f}")
        print(f"           {seq}")
    print(f"\nSUMMARY: {completed}/{len(summaries)} completed | "
          f"{grounded}/{len(summaries)} grounded | {asked}/{len(summaries)} asked")

    out = Path(LOG_DIR) / f"obscure_summary_{os.getpid()}.json"
    out.write_text(json.dumps(summaries, indent=2))
    print(f"Summary file: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
