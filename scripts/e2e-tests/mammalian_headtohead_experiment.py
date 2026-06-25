#!/usr/bin/env python
"""
Head-to-head: substring-first vs fetch-all-then-map celltype resolution.

Same neutral cardiomyocyte goal, same code, same model — the ONLY difference is
the AGENTICCRE_CELLTYPE_RESOLUTION env var, which swaps the grounding block in
the mammalian system prompt (see sdk/prompts.py):

  AGENTICCRE_CELLTYPE_RESOLUTION unset / "substring"  -> contains-first grounding
  AGENTICCRE_CELLTYPE_RESOLUTION = "fetch_all"         -> fetch-all-then-map

Each condition writes to its own log dir so the reasoning traces stay separable
for the head-to-head analysis:
    logs/mammalian_headtohead/<resolution>/session_*/

Run BOTH conditions (from repo root):
    source scripts/activate_grelu.sh
    export ANTHROPIC_API_KEY=...
    python scripts/e2e-tests/mammalian_headtohead_experiment.py --trials 3
    AGENTICCRE_CELLTYPE_RESOLUTION=fetch_all python scripts/e2e-tests/mammalian_headtohead_experiment.py --trials 3
"""

import argparse
import asyncio
import json
import os
import sys
import traceback
from pathlib import Path

if "CLAUDECODE" in os.environ:
    del os.environ["CLAUDECODE"]

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(_REPO_ROOT / "src"))

_RESOLUTION = os.environ.get("AGENTICCRE_CELLTYPE_RESOLUTION", "substring").strip().lower()
LOG_DIR = str(_REPO_ROOT / "logs" / "mammalian_headtohead" / _RESOLUTION)

# Identical neutral cardiomyocyte goal for both conditions (no nudging).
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
    print(f"[{_RESOLUTION}] TRIAL {trial} — human cardiomyocyte")
    print("=" * 70)
    from agenticcre.agent import AgenticCREAgent

    before = set(Path(LOG_DIR).glob("session_*")) if Path(LOG_DIR).exists() else set()
    try:
        result = await AgenticCREAgent.run(
            goal=GOAL, organism="human", model="claude-sonnet-4-5",
            max_turns=max_turns, log_dir=LOG_DIR, verbose=True,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"[ERROR] {_RESOLUTION} trial {trial}: {type(exc).__name__}: {exc}")
        traceback.print_exc()
        return {"trial": trial, "resolution": _RESOLUTION, "status": "error",
                "error": f"{type(exc).__name__}: {exc}"}

    new = sorted(set(Path(LOG_DIR).glob("session_*")) - before)
    session_dir = str(new[-1]) if new else None
    tools = [c.get("tool_name") for c in result.tool_calls]
    rec = {
        "trial": trial, "resolution": _RESOLUTION, "status": result.status,
        "tool_calls": tools,
        "n_list_celltypes": sum(1 for t in tools if t and "list_celltypes" in t),
        "n_askuserquestion": sum(1 for t in tools if t and "AskUserQuestion" in t),
        "session_dir": session_dir,
        "num_turns": result.metadata.get("num_turns"),
        "cost_usd": result.metadata.get("total_cost_usd"),
    }
    print(f"[{_RESOLUTION}] trial {trial}: status={rec['status']} "
          f"list={rec['n_list_celltypes']} ask={rec['n_askuserquestion']} "
          f"turns={rec['num_turns']} cost=${rec['cost_usd'] or 0:.4f}")
    return rec


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=3)
    ap.add_argument("--max-turns", type=int, default=20)
    args = ap.parse_args()
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ERROR: ANTHROPIC_API_KEY not set", file=sys.stderr)
        return 1
    Path(LOG_DIR).mkdir(parents=True, exist_ok=True)
    print(f"RESOLUTION MODE: {_RESOLUTION}  |  LOG_DIR: {LOG_DIR}")

    summaries = [await run_trial(t, args.max_turns) for t in range(1, args.trials + 1)]

    print("\n" + "=" * 70)
    print(f"DONE [{_RESOLUTION}]")
    print("=" * 70)
    for s in summaries:
        seq = " → ".join(t.replace("mcp__mammalian__", "") for t in (s.get("tool_calls") or []))
        print(f"  trial {s['trial']}: status={s.get('status')} list={s.get('n_list_celltypes')} "
              f"ask={s.get('n_askuserquestion')} | {seq}")
    out = Path(LOG_DIR) / f"headtohead_summary_{os.getpid()}.json"
    out.write_text(json.dumps(summaries, indent=2))
    print(f"Summary: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
