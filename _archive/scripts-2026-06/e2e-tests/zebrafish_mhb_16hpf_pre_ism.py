#!/usr/bin/env python
"""
Zebrafish MHB (midbrain-hindbrain boundary) 16hpf pre-ISM biologist run.

Hands the AgenticCREAgent the canonical single-cell-type prompt:

    "Design a synthetic enhancer for the zebrafish midbrain-hindbrain
     boundary (MHB) at 16 hpf."

and STOPS before any optimization (ISM). It exercises ONLY the orchestrator
+ BIOLOGIST discovery phase and returns the two things we care about:

    - the list of DE / marker genes the biologist anchored on, and
    - the candidate regions (ATAC peak summits / TSS-proximal windows) it
      chose, i.e. "which peaks it picks".

This is the SINGLE-CELLTYPE sibling of ``zebrafish_multi_celltype_pre_ism.py``
(5 cell types @ 24hpf) and the biologist-discovery analog of the older
``zebrafish_16hpf_pre_ism.py`` (which used the Decima *prediction* path and
let the agent pick the cell type).

Discovery only (NO GPU): the biologist's lane here is endogenous-anchored
candidate discovery (atlas DE genes, ATAC peak summits, TSS-proximal windows),
NOT model scoring (role-refactor decision D-11). The goal forbids prediction +
optimization tools so the run is safe on a CPU login node.

All reasoning steps + tool calls are captured under:

    logs/zebrafish_mhb_16hpf_pre_ism/session_<timestamp>_<id>/
        ├── metadata.json
        ├── tool_calls.jsonl
        ├── reasoning_trace.json
        ├── observation_log.jsonl
        ├── transcript.md
        ├── biologist_report.json   (the deliverable: de_genes + candidates)
        └── master_report.{json,md}

Run from the repo root:

    source scripts/activate_grelu.sh          # module + conda + LD_LIBRARY_PATH + PYTHONPATH + unset CLAUDECODE
    python scripts/e2e-tests/zebrafish_mhb_16hpf_pre_ism.py \
        [--model claude-opus-4-7] [--max-turns 60]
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
# Force THIS worktree's src ahead of the editable install (which may point at a
# different worktree in the gReLu env). Belt-and-suspenders with activate_grelu.sh.
sys.path.insert(0, str(_REPO_ROOT / "src"))

LOG_DIR = str(_REPO_ROOT / "logs" / "zebrafish_mhb_16hpf_pre_ism")

# ---------------------------------------------------------------------------
# The goal. Faithful to the user's request (one enhancer, MHB, 16 hpf). The
# only scaffolding is the RUN BOUNDARY the user asked for: biologist discovery
# only, stop before ISM, no GPU prediction. The biology (which markers, which
# peaks) is left COLD so we observe the agent's native reasoning.
# ---------------------------------------------------------------------------
GOAL = """Design a synthetic enhancer (one cis-regulatory DNA element) that
drives expression specifically in the zebrafish MIDBRAIN-HINDBRAIN BOUNDARY
(MHB), at the 16 hpf developmental stage.

=== SCOPE OF THIS RUN: pre-ISM, BIOLOGIST DISCOVERY ONLY ===

I only want to see the BIOLOGIST discovery phase right now. Concretely:

1. Delegate to the biologist-agent to do endogenous-anchored candidate
   discovery for this target (MHB @ 16 hpf): identify the marker / DE genes
   for the cell type, then draw 10-20 candidate regions from ATAC peak summits
   and/or TSS-proximal windows of those marker genes, with full provenance.
   Have it write biologist_report.json as usual.
2. Read biologist_report.json and give me a concise summary of (a) the DE /
   marker genes it anchored on and (b) the candidate regions / peaks it chose
   and why, then STOP.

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


def _candidate_row(c: dict) -> str:
    """Render one candidate, tolerant of BOTH the canonical CandidateSequence
    schema (gene / coords / source / provenance) and the v2 live-agent schema
    (anchor_gene / chrom+start+end / candidate_type / atac_peak_score)."""
    gene = c.get("gene") or c.get("anchor_gene") or "?"
    source = c.get("source") or c.get("candidate_type") or "?"

    coords = c.get("coords")
    if not coords:
        chrom = c.get("chrom")
        start = c.get("start")
        end = c.get("end")
        if chrom is not None and start is not None:
            coords = f"{chrom}:{start}-{end}" if end is not None else f"{chrom}:{start}"
    coords = coords or "?"

    prov = c.get("provenance") or {}
    rank = prov.get("rank_score", c.get("rank_score"))
    atac = (
        prov.get("atac_fold_enrichment")
        or prov.get("atac_strength_norm")
        or c.get("atac_peak_score")
    )
    dtss = c.get("distance_to_tss", prov.get("distance_to_tss"))

    bits = [f"gene={gene!s:14s}", f"src={source!s:13s}", f"coords={coords!s:24s}"]
    if rank is not None:
        bits.append(f"rank={rank}")
    if atac is not None:
        bits.append(f"atac={atac}")
    if dtss is not None:
        bits.append(f"dTSS={dtss}")
    return "  ".join(bits)


async def run(model: str, max_turns: int) -> int:
    print("=" * 72)
    print("ZEBRAFISH MHB @ 16hpf — pre-ISM BIOLOGIST discovery run")
    print("=" * 72)
    print(f"Model:    {model}")
    print(f"Max turns:{max_turns}")
    print(f"Log dir:  {LOG_DIR}")
    print(f"Node:     {os.environ.get('SLURMD_NODENAME', 'login (no SLURMD_NODENAME)')}")
    print("agenticcre from: ", end="")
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
            print(f"  motif_db_used:   {data.get('motif_db_used')}")
            de = data.get("de_genes", [])
            print(f"  de_genes ({len(de)}): {', '.join(de[:40])}")
            cands = data.get("candidates", [])
            print(f"  candidates / chosen peaks ({len(cands)}):")
            for i, c in enumerate(cands, 1):
                print(f"    {i:2d}. {_candidate_row(c)}")
            print(f"  notes: {data.get('notes', '')[:2000]}")
        else:
            print("biologist_report.json: NOT FOUND "
                  "(biologist may not have completed — check transcript.md)")

    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="claude-opus-4-7")
    parser.add_argument("--max-turns", type=int, default=60)
    args = parser.parse_args()

    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ERROR: ANTHROPIC_API_KEY not set — aborting", file=sys.stderr)
        return 1

    Path(LOG_DIR).mkdir(parents=True, exist_ok=True)
    return asyncio.run(run(args.model, args.max_turns))


if __name__ == "__main__":
    sys.exit(main())
