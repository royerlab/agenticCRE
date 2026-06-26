#!/usr/bin/env python
"""
Reproducibility + accuracy eval for the two celltype-resolution modes.

For the active mode (AGENTICCRE_CELLTYPE_RESOLUTION env var), runs every eval
prompt N times. Each (mode, prompt) gets its own log dir so the per-run target
labels stay separable for scoring:
    logs/mammalian_eval/<mode>/<prompt_id>/session_*/

Scoring (done separately, over final_text.md):
  - reproducibility = within-(mode,prompt) agreement on the final target CL id
  - accuracy        = match between the final target label/CL and ground truth

Run BOTH modes (from repo root):
    source scripts/activate_grelu.sh
    export ANTHROPIC_API_KEY=...
    AGENTICCRE_CELLTYPE_RESOLUTION=substring python scripts/e2e-tests/mammalian_resolution_eval.py --trials 5
    AGENTICCRE_CELLTYPE_RESOLUTION=fetch_all python scripts/e2e-tests/mammalian_resolution_eval.py --trials 5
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

_MODE = os.environ.get("AGENTICCRE_CELLTYPE_RESOLUTION", "substring").strip().lower()

# Eval prompts spanning the difficulty spectrum for the substring-miss problem:
#   cardiomyocyte = canonical label shares no substring ("cardiac muscle cell") — hard
#   hepatocyte    = exact match — easy control
#   tuft cell     = obscure, multi-label family — scope ambiguity
PROMPTS = [
    {
        "id": "cardiomyocyte_heart",
        "celltype": "cardiomyocyte", "tissue": "heart",
        "off_targets": "fibroblast, endothelial cell, vascular smooth muscle cell",
    },
    {
        "id": "hepatocyte_liver",
        "celltype": "hepatocyte", "tissue": "liver",
        "off_targets": "Kupffer cell, hepatic stellate cell, cholangiocyte",
    },
    {
        "id": "tuft_small_intestine",
        "celltype": "tuft cell", "tissue": "small intestine",
        "off_targets": "enterocyte, goblet cell, Paneth cell, enteroendocrine cell",
    },
    # Substring TRAP cells (added for the powered eval): the colloquial term
    # substring-misses the canonical Census label and matches the WRONG cells
    # (beta -> alpha-beta T cells) or NOTHING (pneumocyte -> 0). These stress
    # whether substring commits to a wrong label vs recovers.
    {
        "id": "beta_cell_pancreas",
        "celltype": "beta cell", "tissue": "pancreas",
        "off_targets": "pancreatic A cell (alpha), pancreatic D cell (delta), pancreatic acinar cell",
    },
    {
        "id": "pneumocyte_lung",
        "celltype": "pneumocyte", "tissue": "lung",
        "off_targets": "alveolar macrophage, fibroblast, endothelial cell",
    },
]


def _goal(p):
    return (
        f"Design a human {p['celltype']}-specific synthetic enhancer in {p['tissue']} "
        f"that avoids activity in {p['off_targets']} off-targets, for integration at "
        f"the AAVS1_human safe-harbor site.\n\n"
        f"Produce a concrete design plan that names the target cell type, the "
        f"off-target cell types, the prediction model you would use, and the "
        f"immediate next step.\n\n"
        f"This is planning only — do not run any optimization tool or load heavy "
        f"model weights."
    )


async def run_trial(prompt, trial, max_turns, log_dir):
    from agenticcre.agent import AgenticCREAgent
    before = set(Path(log_dir).glob("session_*")) if Path(log_dir).exists() else set()
    try:
        result = await AgenticCREAgent.run(
            goal=_goal(prompt), organism="human", model="claude-sonnet-4-5",
            max_turns=max_turns, log_dir=log_dir, verbose=False,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"[{_MODE}/{prompt['id']}] trial {trial} ERROR: {type(exc).__name__}: {exc}")
        traceback.print_exc()
        return {"trial": trial, "status": "error", "error": str(exc)}
    new = sorted(set(Path(log_dir).glob("session_*")) - before)
    tools = [c.get("tool_name") for c in result.tool_calls]
    rec = {
        "trial": trial, "status": result.status,
        "n_list_celltypes": sum(1 for t in tools if t and "list_celltypes" in t),
        "n_askuserquestion": sum(1 for t in tools if t and "AskUserQuestion" in t),
        "session_dir": str(new[-1]) if new else None,
        "cost_usd": result.metadata.get("total_cost_usd"),
    }
    print(f"[{_MODE}/{prompt['id']}] trial {trial}: {rec['status']} "
          f"list={rec['n_list_celltypes']} ask={rec['n_askuserquestion']} "
          f"cost=${rec['cost_usd'] or 0:.3f}")
    return rec


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=5)
    ap.add_argument("--max-turns", type=int, default=20)
    ap.add_argument("--only", help="run only this prompt id")
    ap.add_argument("--cells", help="comma-separated prompt ids to run (subset)")
    ap.add_argument("--log-base", default="mammalian_eval",
                    help="logs/<base>/<mode>/<cell>/ (use a fresh base for separate eval runs)")
    args = ap.parse_args()
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ERROR: ANTHROPIC_API_KEY not set", file=sys.stderr)
        return 1

    if args.cells:
        wanted = {c.strip() for c in args.cells.split(",")}
        prompts = [p for p in PROMPTS if p["id"] in wanted]
    else:
        prompts = [p for p in PROMPTS if args.only is None or p["id"] == args.only]
    all_summary = {}
    for p in prompts:
        log_dir = str(_REPO_ROOT / "logs" / args.log_base / _MODE / p["id"])
        Path(log_dir).mkdir(parents=True, exist_ok=True)
        print(f"\n=== MODE={_MODE} PROMPT={p['id']} (N={args.trials}) ===")
        recs = []
        for t in range(1, args.trials + 1):
            recs.append(await run_trial(p, t, args.max_turns, log_dir))
        all_summary[p["id"]] = recs
        (Path(log_dir) / "eval_runs.json").write_text(json.dumps(recs, indent=2))

    out = _REPO_ROOT / "logs" / args.log_base / f"{_MODE}_{'-'.join(p['id'] for p in prompts)}_summary.json"
    out.write_text(json.dumps(all_summary, indent=2))
    print(f"\nMODE {_MODE} done. Summary: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
