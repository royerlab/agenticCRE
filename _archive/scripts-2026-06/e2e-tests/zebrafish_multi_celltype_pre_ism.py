#!/usr/bin/env python
"""
Zebrafish MULTI-CELLTYPE pre-ISM biologist run for AgenticCREAgent.

Hands the agent a deliberately off-distribution request: design ONE synthetic
enhancer that drives expression simultaneously across FIVE zebrafish cell types
at 24 hpf — midbrain-hindbrain boundary, otic vesicle, eyes, pronephros, and
spinal cord. The biologist pipeline natively targets a SINGLE cell type
(``BiologistReport.celltype`` is one string), so this is a stress test of how
the biologist decomposes a 5-way "at once" target and how it copes with
"otic vesicle" (which is NOT a Zebrahub-multiome cell-type label).

This is the ZEBRAFISH analog of ``mammalian_pre_ism_dry_run.py``: it runs the
orchestrator + BIOLOGIST discovery phase and STOPS before any optimization
(ISM). Framing is intentionally COLD — no per-celltype scaffolding, no hint
about the missing otic vesicle — to observe native capability.

Discovery only (no GPU): the biologist's lane here is endogenous-anchored
candidate discovery (atlas DE genes, ATAC peak summits, TSS-proximal windows),
NOT model scoring (consistent with role-refactor decision D-11). The goal
forbids prediction + optimization tools so the run is safe on a CPU login node.

All reasoning steps + tool calls are captured under:

    logs/zebrafish_multi_celltype_pre_ism/session_<timestamp>_<id>/
        ├── metadata.json
        ├── tool_calls.jsonl
        ├── reasoning_trace.json
        ├── observation_log.jsonl
        ├── transcript.md
        ├── biologist_report.json   (the deliverable)
        └── master_report.{json,md}

Run from the repo root (this worktree's code is forced onto PYTHONPATH so it
shadows the gReLu env's editable install which points at another worktree):

    module load anaconda
    conda activate gReLu
    export LD_LIBRARY_PATH="${CONDA_PREFIX}/lib:${LD_LIBRARY_PATH:-}"
    export PYTHONPATH="$(git rev-parse --show-toplevel)/src:${PYTHONPATH:-}"
    unset CLAUDECODE
    python scripts/e2e-tests/zebrafish_multi_celltype_pre_ism.py \
        [--model claude-opus-4-7] [--max-turns 100]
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
# Force THIS worktree's src ahead of the editable install (which points at a
# different worktree in the gReLu env). Belt-and-suspenders with the PYTHONPATH
# export in the launch command.
sys.path.insert(0, str(_REPO_ROOT / "src"))

LOG_DIR = str(_REPO_ROOT / "logs" / "zebrafish_multi_celltype_pre_ism")

# ---------------------------------------------------------------------------
# The goal. Faithful to the user's raw request (one enhancer, five targets,
# "at once"); COLD on method (no instructions on how to decompose the 5 cell
# types, no hint that "otic vesicle" is missing from the atlas). The only
# scaffolding is the RUN BOUNDARY the user asked for: biologist discovery only,
# stop before ISM, no GPU prediction.
# ---------------------------------------------------------------------------
GOAL = """Design a single synthetic enhancer (one cis-regulatory DNA element)
that targets MULTIPLE zebrafish cell types AT ONCE at 24 hpf: the
midbrain-hindbrain boundary, the otic vesicle, the eyes, the pronephros, and
the spinal cord. The intent is ONE element active across all five of these cell
types simultaneously — not five separate elements.

=== SCOPE OF THIS RUN: pre-ISM, BIOLOGIST DISCOVERY ONLY ===

I only want to see the BIOLOGIST discovery phase right now. Concretely:

1. Delegate to the biologist-agent to do endogenous-anchored candidate
   discovery for this target (atlas DE genes, ATAC peak summits, and/or
   TSS-proximal windows of marker genes), and have it write
   biologist_report.json as usual.
2. Read biologist_report.json, give me a concise summary of what the biologist
   proposed and how it reasoned about the multi-cell-type target, then STOP.

HARD CONSTRAINTS for this run:
- Do NOT delegate to the ai-ml-scientist-agent or the comp-biologist-agent.
- Do NOT run ANY optimization / ISM tool (optimize_sequence, decima_optimize,
  decima_optimize_seeds, similarity_optimize, multi_init_optimize, ledidi_*,
  grelu_optimize, mammalian_optimize).
- Do NOT call ANY model-prediction tool (predict_activity, decima_predict,
  grelu_predict, mammalian_predict, filter_celltypes). This run is on a CPU
  node with NO GPU. The biologist's job here is endogenous-anchored discovery,
  not model scoring.
- This is a non-interactive run: do NOT call AskUserQuestion. Proceed with your
  best interpretation of the request and document any assumptions, limitations,
  or substitutions in biologist_report.json `notes`.

End your final message with exactly:
STOPPING — pre-ISM biologist discovery complete.
"""


async def run(model: str, max_turns: int) -> int:
    print("=" * 72)
    print("ZEBRAFISH MULTI-CELLTYPE pre-ISM biologist run")
    print("=" * 72)
    print(f"Model:    {model}")
    print(f"Max turns:{max_turns}")
    print(f"Log dir:  {LOG_DIR}")
    print(f"agenticcre from: ", end="")
    import agenticcre
    print(agenticcre.__file__)
    print("-" * 72)

    from agenticcre.agent import AgenticCREAgent

    try:
        result = await AgenticCREAgent.run(
            goal=GOAL,
            organism="zebrafish",
            model=model,
            max_turns=max_turns,
            log_dir=LOG_DIR,
            verbose=True,
            # one-shot query() mode → both interactive gates must be off
            clarify_at_start=False,
            confirm_design_plan=False,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"\n[ERROR] {type(exc).__name__}: {exc}")
        traceback.print_exc()
        return 1

    print("\n" + "=" * 72)
    print("RUN COMPLETE")
    print("=" * 72)
    print(f"Status:     {result.status}")
    print(f"Tool calls: {len(result.tool_calls)}")
    for i, call in enumerate(result.tool_calls, 1):
        name = call.get("tool_name")
        role = call.get("agent_role") or "orchestrator"
        print(f"  {i:2d}. [{role}] {name}")
    if result.metadata.get("total_cost_usd") is not None:
        print(f"Cost:       ${result.metadata['total_cost_usd']:.4f}")
    if result.metadata.get("num_turns") is not None:
        print(f"Turns used: {result.metadata['num_turns']}")

    session_dirs = sorted(Path(LOG_DIR).glob("session_*"))
    latest = session_dirs[-1] if session_dirs else None
    print(f"Session:    {latest}")

    if latest is not None:
        bio_path = latest / "biologist_report.json"
        print("\n" + "-" * 72)
        if bio_path.exists():
            data = json.loads(bio_path.read_text())
            print("BIOLOGIST REPORT SUMMARY")
            print(f"  celltype:        {data.get('celltype')}")
            print(f"  timepoint:       {data.get('timepoint')}")
            print(f"  atac_available:  {data.get('atac_available')}")
            print(f"  de_genes ({len(data.get('de_genes', []))}): "
                  f"{', '.join(data.get('de_genes', [])[:25])}")
            cands = data.get("candidates", [])
            print(f"  candidates:      {len(cands)}")
            for i, c in enumerate(cands, 1):
                print(f"    {i:2d}. gene={c.get('gene')!s:14s} "
                      f"source={c.get('source')!s:13s} coords={c.get('coords')}")
            print(f"  notes: {data.get('notes', '')[:1500]}")
        else:
            print("biologist_report.json: NOT FOUND "
                  "(biologist may not have completed — check transcript.md)")

    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="claude-opus-4-7")
    parser.add_argument("--max-turns", type=int, default=100)
    args = parser.parse_args()

    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ERROR: ANTHROPIC_API_KEY not set — aborting", file=sys.stderr)
        return 1

    Path(LOG_DIR).mkdir(parents=True, exist_ok=True)
    return asyncio.run(run(args.model, args.max_turns))


if __name__ == "__main__":
    sys.exit(main())
