#!/usr/bin/env python
"""
Zebrafish MHB (midbrain-hindbrain boundary) 16hpf PRODUCTION demo launcher.

The full end-to-end pipeline (the GPU sibling of the pre-ISM discovery run in
``zebrafish_mhb_16hpf_pre_ism.py``). Where the pre-ISM script STOPS before any
optimization, this launcher drives the agent all the way through:

    biologist discovery  →  same-seed multi-objective ISM sweep (ml-scientist)
        →  comp-biologist uniform re-score  →  Pareto front + ranked top-3
        →  master_report.{json,md}

The GOAL prompt (below) names the locus / stage / cargo, carries the top
biologist candidates, mandates the same-seed sweep {log_gap, simple,
target_only} × {random, endogenous} at 100 iterations, routes ALL sequences
(endogenous + every ISM design) through the comp-biologist at a uniform
re-score, and requires the master report to present the Pareto front + the
agent's own ranked top-3.

=== OUTPUT PERSISTENCE (durable run dir) ===

Everything is persisted under a per-run directory on shared NFS so the login
node (which polls) and the GPU nodes (which write) see the same files:

    $AGENTICCRE_MHB_RESULTS_ROOT/mhb_16hpf_demo/<run_id>/
        ├── ism_csv/<seed>x<objective>.csv     (ISM trajectory CSVs)
        ├── session_<ts>_<id>/
        │   ├── biologist_report.json
        │   ├── ml_report.json / interpretation_report.json
        │   ├── master_report.{json,md}
        │   ├── final_sequences.fasta
        │   ├── ranked_candidates.csv
        │   ├── tool_calls.jsonl / reasoning_trace.json / transcript.md
        │   └── observation_log.jsonl
        └── (this launcher's stdout)

``AGENTICCRE_SLURM_OUTPUT_DIR`` is pointed at ``ism_csv/`` so
``decima_optimize_seeds`` trajectory CSVs land there; ``log_dir`` is the run
dir so the agent's session bundle (incl. final_sequences.fasta /
ranked_candidates.csv) lands there too.

This is a GPU run. Submit on a GPU node with::

    source scripts/activate_grelu.sh   # module + conda + LD_LIBRARY_PATH + PYTHONPATH + unset CLAUDECODE
    export AGENTICCRE_EXECUTION_MODE=direct        # MCP server already on the GPU node
    python scripts/e2e-tests/zebrafish_mhb_16hpf_demo.py \
        [--model claude-opus-4-7] [--max-turns 120]

Render the captured trace afterward with ``render_mhb_trace_html.py``.
"""

import argparse
import asyncio
import json
import os
import sys
import traceback
import uuid
from datetime import datetime
from pathlib import Path

if "CLAUDECODE" in os.environ:
    print("[setup] Clearing inherited CLAUDECODE")
    del os.environ["CLAUDECODE"]

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
# Force THIS worktree's src ahead of the editable install (which may point at a
# different worktree in the gReLu env). Belt-and-suspenders with activate_grelu.sh.
sys.path.insert(0, str(_REPO_ROOT / "src"))

# ---------------------------------------------------------------------------
# Output persistence — durable run dir on shared NFS (see module docstring).
# The run id is stamped at RUNTIME (uuid + wall-clock); never derive it from a
# workflow Date so each launch is unique even within the same second.
# ---------------------------------------------------------------------------
RESULTS_ROOT = os.environ.get(
    "AGENTICCRE_MHB_RESULTS_ROOT",
    "/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results",
)
RUN_ID = f"{datetime.now():%Y%m%d_%H%M%S}_{uuid.uuid4().hex[:8]}"
RUN_DIR = os.path.join(RESULTS_ROOT, "mhb_16hpf_demo", RUN_ID)
ISM_CSV_DIR = os.path.join(RUN_DIR, "ism_csv")
os.makedirs(ISM_CSV_DIR, exist_ok=True)
# ISM trajectory CSVs land here (shared NFS): the login node polls these while
# the GPU nodes write them, so this MUST be a shared path, not node-local /tmp.
os.environ["AGENTICCRE_SLURM_OUTPUT_DIR"] = ISM_CSV_DIR

# ---------------------------------------------------------------------------
# The goal. Faithful to the user's request (one MHB enhancer, chr4 MHB_default,
# 16 hpf, EBFP cargo). Beyond the biology, it pins the 4-step demo contract:
#   (a) locus / stage / cargo,
#   (b) carry the top biologist candidates,
#   (c) same-seed sweep {log_gap, simple, target_only} x {random, endogenous}
#       at 100 iterations,
#   (d) ALL sequences (endogenous + every ISM design) through the comp-biologist
#       at a UNIFORM re-score,
#   (e) master report MUST present the Pareto front + agent's ranked top-3,
#   (f) outputs persist to the durable run dir (wired above via env + log_dir).
# ---------------------------------------------------------------------------
GOAL = """Design synthetic enhancers (cis-regulatory DNA elements) that drive
expression specifically in the zebrafish MIDBRAIN-HINDBRAIN BOUNDARY (MHB), at
the 16 hpf developmental stage.

=== TARGET CONSTRUCT ===
- Locus / insertion site: chr4 MHB_default (the canonical MHB locus,
  GRCz11 chr4:29480218).
- Cargo: EBFP (use the construct registry default; do NOT hardcode a sequence).
- Developmental stage: 16 hpf.

=== FULL PIPELINE — run end-to-end through the master report ===

1. BIOLOGIST DISCOVERY. Delegate to the biologist-agent to do
   endogenous-anchored candidate discovery for MHB @ 16 hpf: marker / DE genes,
   then candidate regions (ATAC peak summits and/or TSS-proximal windows) with
   full provenance. Carry the TOP ~10-12 candidates forward.

2. SAME-SEED MULTI-OBJECTIVE ISM SWEEP. Delegate to the ai-ml-scientist-agent
   to run a same-seed multi-objective ISM sweep in ONE decima_optimize_seeds
   call: hold each seed fixed and vary objective_mode over
   {log_gap, simple, target_only}, for BOTH a random 200 bp seed AND an
   endogenous warm-start seed taken from the top biologist candidate
   (i.e. {random, endogenous} x {log_gap, simple, target_only} = 6 runs),
   at 100 iterations each.

3. UNIFORM COMP-BIOLOGIST RE-SCORE. Delegate to the comp-biologist-agent to
   re-score EVERY sequence at a single fixed MHB@16hpf locus with a UNIFORM
   procedure: the endogenous candidates AND all six ISM designs, so the
   target_mean / background_mean / log_gap are directly comparable across
   sources and objectives. The Pareto front MUST be built from this uniform
   re-score, NEVER from per-run final_score (which is not comparable across
   objectives).

4. MASTER REPORT. The master report MUST present (a) the Pareto front over the
   union of endogenous candidates + ISM designs, and (b) the agent's own ranked
   TOP-3 picks with a one-line rationale each (pick one Pareto-optimal
   high-activity design, then diversify by seed source / objective / Pareto
   position). Write master_report.json + master_report.md as usual.

HARD CONSTRAINTS for this run:
- This is a non-interactive run: do NOT call AskUserQuestion. Proceed with your
  best interpretation and document any assumptions in the reports.
- Use the construct registry for the EBFP cargo and the MHB_default insertion
  site; do not hardcode fluorescent-protein sequences or TSS coordinates.

End your final message with exactly:
DONE — MHB@16hpf demo complete: Pareto front + ranked top-3 in master_report.
"""


def _fmt_pick(p: dict) -> str:
    seq_id = p.get("seq_id") or p.get("id") or "?"
    src = p.get("source") or p.get("seed_source") or "?"
    obj = p.get("objective") or "?"
    t = p.get("target_mean")
    b = p.get("background_mean")
    lg = p.get("log_gap")
    role = p.get("role") or ""
    bits = [f"seq={seq_id!s:18s}", f"src={src!s:20s}", f"obj={obj!s:11s}"]
    if t is not None:
        bits.append(f"T={t}")
    if b is not None:
        bits.append(f"B={b}")
    if lg is not None:
        bits.append(f"log_gap={lg}")
    if role:
        bits.append(f"[{role}]")
    return "  ".join(bits)


async def run(model: str, max_turns: int) -> int:
    print("=" * 72)
    print("ZEBRAFISH MHB @ 16hpf — PRODUCTION demo (sweep + Pareto + picks)")
    print("=" * 72)
    print(f"Model:       {model}")
    print(f"Max turns:   {max_turns}")
    print(f"Run id:      {RUN_ID}")
    print(f"Run dir:     {RUN_DIR}")
    print(f"ISM CSV dir: {ISM_CSV_DIR}  (AGENTICCRE_SLURM_OUTPUT_DIR)")
    print(f"Exec mode:   {os.environ.get('AGENTICCRE_EXECUTION_MODE', 'slurm (default)')}")
    print(f"Node:        {os.environ.get('SLURMD_NODENAME', 'login (no SLURMD_NODENAME)')}")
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
            log_dir=RUN_DIR,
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

    print(f"\nRUN_DIR:    {RUN_DIR}")

    session_dirs = sorted(Path(RUN_DIR).glob("session_*"))
    latest = session_dirs[-1] if session_dirs else None
    print(f"Session:    {latest}")

    # -- Master report: Pareto front + the agent's ranked top-3 --------------
    if latest is not None:
        mr_path = latest / "master_report.json"
        print("\n" + "-" * 72)
        if mr_path.exists():
            mr = json.loads(mr_path.read_text())
            pareto = mr.get("pareto_front", [])
            picks = mr.get("final_picks", [])
            ranked = mr.get("ranked_candidates", [])
            print("MASTER REPORT SUMMARY")
            print(f"  schema:           {mr.get('master_report_schema_version')}")
            print(f"  pareto_front ({len(pareto)}):")
            for i, p in enumerate(pareto, 1):
                print(f"    {i:2d}. {_fmt_pick(p)}")
            print(f"  ranked_candidates: {len(ranked)} total")
            print(f"  final_picks / ranked top-3 ({len(picks)}):")
            for i, p in enumerate(picks, 1):
                print(f"    {i:2d}. {_fmt_pick(p)}")
        else:
            print("master_report.json: NOT FOUND "
                  "(agent may not have reached the master report — check transcript.md)")

    # -- Durable-output verification -----------------------------------------
    print("\n" + "-" * 72)
    print("OUTPUT PERSISTENCE CHECK")
    ism_csvs = sorted(Path(ISM_CSV_DIR).glob("*.csv"))
    print(f"  ism_csv/*.csv ({len(ism_csvs)}):  (one per seed x objective)")
    for c in ism_csvs:
        print(f"    {c.name}  ({c.stat().st_size} bytes)")
    if not ism_csvs:
        print("    NONE FOUND — ISM trajectory CSVs missing "
              "(check AGENTICCRE_SLURM_OUTPUT_DIR is shared NFS)")

    if latest is not None:
        for fname in ("final_sequences.fasta", "ranked_candidates.csv"):
            fp = latest / fname
            present = fp.exists() and fp.stat().st_size > 0
            size = fp.stat().st_size if fp.exists() else 0
            print(f"  session/{fname:<24} present={'yes' if present else 'no':<3} size={size}")

    return 0 if result.success else 1


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="claude-opus-4-7")
    parser.add_argument("--max-turns", type=int, default=120)
    args = parser.parse_args()

    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ERROR: ANTHROPIC_API_KEY not set — aborting", file=sys.stderr)
        return 1

    # Sanity: RESULTS_ROOT must be on shared NFS (login node polls the CSVs the
    # GPU nodes write). The verified default scratch path and the gitignored
    # repo results/ dir both qualify; a node-local /tmp path would silently
    # break login-node polling.
    if RESULTS_ROOT.startswith("/tmp") or RESULTS_ROOT.startswith("/var"):
        print(f"ERROR: AGENTICCRE_MHB_RESULTS_ROOT={RESULTS_ROOT} looks node-local; "
              "point it at shared NFS (scratch or repo results/).", file=sys.stderr)
        return 1

    print(f"[setup] RUN_DIR = {RUN_DIR}")
    return asyncio.run(run(args.model, args.max_turns))


if __name__ == "__main__":
    sys.exit(main())
