#!/usr/bin/env python
"""
Mammalian pre-ISM dry-run for AgenticCREAgent.

Runs the agent end-to-end on four (human + mouse) prompts, stopping BEFORE any
optimization tool is called. Each session goes through:

  - planning,
  - mammalian_list_celltypes (Census discovery),
  - optional refined Census query on nomenclature failure,
  - structured design-plan summary,

then writes the plan and exits. All reasoning steps + tool calls are captured to:

    logs/mammalian_pre_ism_dry_runs/session_<timestamp>_<id>/
        ├── metadata.json
        ├── tool_calls.jsonl
        ├── reasoning_trace.json
        ├── observation_log.jsonl
        ├── transcript.md
        ├── methods_summary.md
        └── result_summary.txt

Run from the repo root:

    module load anaconda
    conda activate gReLu
    export LD_LIBRARY_PATH="${CONDA_PREFIX}/lib:${LD_LIBRARY_PATH:-}"
    unset CLAUDECODE
    export ANTHROPIC_API_KEY=...
    python scripts/e2e-tests/mammalian_pre_ism_dry_run.py [--only ID] [--max-turns N]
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

LOG_DIR = str(_REPO_ROOT / "logs" / "mammalian_pre_ism_dry_runs")


def _goal(
    organism: str,
    celltype: str,
    tissue: str,
    contains: str,
    off_targets: str,
    safe_harbor: str,
    gene_hint: str,
    model_choice: str,
) -> str:
    return f"""PRE-ISM DEBUG DRY RUN. Design a {organism} {celltype}-specific synthetic
enhancer in {tissue}, avoiding {off_targets} off-target activity.

Purpose: debug mammalian MCP routing and reasoning trace, NOT to optimize.
Do NOT call any optimization tool: no mammalian_optimize, optimize_sequence,
grelu_optimize, decima_optimize, ledidi, similarity, or multi-init tools.
Do NOT load heavy gReLU/Borzoi model weights in this dry run.

Allowed/expected actions:
1. Restate why this design is non-trivial: target {celltype} in {tissue}, off-targets
   to avoid ({off_targets}), {organism} organism, {safe_harbor} reporting context.
2. Call mammalian_list_celltypes with organism="{organism}", model="census",
   tissue="{tissue}", contains="{contains}", max_rows=10.
3. Inspect the returned `coverage_summary` and per-celltype `stage_breakdown` /
   `predominant_stage` fields. If the result is ambiguous — for example
   `matched_fraction` is tiny, only one low-count match, or `predominant_stage`
   skews to a developmental stage the user did not specify — follow the Census
   disambiguation protocol from your system prompt. Do not silently broaden
   the query yourself.
4. Explain that the real design model would be {model_choice} — justify briefly
   (1-2 sentences). Do NOT actually call model task discovery.
5. State the known-CRE annotation call you would make next for {gene_hint} using
   mammalian_known_cres, but DO NOT call it in this dry run.
6. End with exactly: STOPPING — pre-ISM dry-run complete.
"""


PROMPTS = [
    {
        "id": "human-cardiomyocyte",
        "organism": "human",
        "goal": _goal(
            organism="human",
            celltype="cardiomyocyte",
            tissue="heart",
            contains="cardiomyocyte",
            off_targets="fibroblast, endothelial cell, vascular smooth muscle cell",
            safe_harbor="AAVS1_human",
            gene_hint="TNNT2 (cardiac troponin T)",
            model_choice="Borzoi human (primary heart cardiomyocyte tracks)",
        ),
    },
    {
        "id": "human-cd8-tcell",
        "organism": "human",
        "goal": _goal(
            organism="human",
            celltype="CD8+ T cell",
            tissue="blood",
            contains="CD8",
            off_targets="CD4-positive T cell, B cell, natural killer cell",
            safe_harbor="AAVS1_human",
            gene_hint="GZMB (granzyme B) or CD8A",
            model_choice="Borzoi human (immune tracks) with ATAC-CATlas as an "
            "accessibility cross-check",
        ),
    },
    {
        "id": "mouse-hepatocyte",
        "organism": "mouse",
        "goal": _goal(
            organism="mouse",
            celltype="hepatocyte",
            tissue="liver",
            contains="hepatocyte",
            off_targets="Kupffer cell, stellate cell, cholangiocyte, sinusoidal "
            "endothelial cell",
            safe_harbor="Rosa26_mouse",
            gene_hint="Alb (albumin) or Cyp3a11",
            model_choice="Borzoi mouse (mouse CATlas/MPRA/Decima are not validated "
            "for mouse in v1)",
        ),
    },
    {
        "id": "mouse-cortical-neuron",
        "organism": "mouse",
        "goal": _goal(
            organism="mouse",
            celltype="cortical excitatory neuron",
            tissue="brain",
            contains="neuron",
            off_targets="astrocyte, oligodendrocyte, microglia, GABAergic interneuron",
            safe_harbor="Rosa26_mouse",
            gene_hint="Camk2a (CaMKIIα) or Slc17a7 (vGlut1)",
            model_choice="Borzoi mouse",
        ),
    },
]


async def run_one(prompt: dict, max_turns: int) -> dict:
    pid = prompt["id"]
    print("\n" + "=" * 70)
    print(f"DRY RUN — {pid} ({prompt['organism']})")
    print("=" * 70)
    print(f"Log dir: {LOG_DIR}")
    print(f"Goal (first 240 chars):\n  {prompt['goal'][:240].strip()}...\n")

    from agenticcre.agent import AgenticCREAgent

    try:
        result = await AgenticCREAgent.run(
            goal=prompt["goal"],
            organism=prompt["organism"],
            model="claude-sonnet-4-5",
            max_turns=max_turns,
            log_dir=LOG_DIR,
            verbose=True,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"\n[ERROR] {pid}: {type(exc).__name__}: {exc}")
        traceback.print_exc()
        return {"id": pid, "status": "error", "error": f"{type(exc).__name__}: {exc}"}

    print(f"\n--- RESULT ({pid}) ---")
    print(f"Status:     {result.status}")
    print(f"Tool calls: {len(result.tool_calls)}")
    for i, call in enumerate(result.tool_calls, 1):
        print(f"  {i}. {call.get('tool_name')}")
    if result.metadata.get("total_cost_usd") is not None:
        print(f"Cost:       ${result.metadata['total_cost_usd']:.4f}")
    if result.metadata.get("num_turns") is not None:
        print(f"Turns used: {result.metadata['num_turns']}")

    session_dirs = sorted(Path(LOG_DIR).glob("session_*"))
    latest = session_dirs[-1] if session_dirs else None
    print(f"Session:    {latest}" if latest else "Session:    <none>")

    return {
        "id": pid,
        "status": result.status,
        "tool_calls": [c.get("tool_name") for c in result.tool_calls],
        "session_dir": str(latest) if latest else None,
        "cost_usd": result.metadata.get("total_cost_usd"),
        "num_turns": result.metadata.get("num_turns"),
    }


async def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--only",
        choices=[p["id"] for p in PROMPTS],
        help="Run only this prompt id (default: run all four).",
    )
    parser.add_argument("--max-turns", type=int, default=15)
    args = parser.parse_args()

    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ERROR: ANTHROPIC_API_KEY not set — aborting", file=sys.stderr)
        return 1

    Path(LOG_DIR).mkdir(parents=True, exist_ok=True)

    to_run = [p for p in PROMPTS if args.only is None or p["id"] == args.only]

    summaries = []
    for prompt in to_run:
        summary = await run_one(prompt, max_turns=args.max_turns)
        summaries.append(summary)

    print("\n" + "=" * 70)
    print("ALL DRY-RUNS COMPLETE")
    print("=" * 70)
    for s in summaries:
        marker = "OK " if s["status"] == "completed" else "BAD"
        print(f"[{marker}] {s['id']:30s} → {s.get('status')} "
              f"(tools={len(s.get('tool_calls') or [])}, "
              f"turns={s.get('num_turns')}, cost=${s.get('cost_usd') or 0:.4f})")

    summary_path = Path(LOG_DIR) / f"dry_run_summary_{os.getpid()}.json"
    summary_path.write_text(json.dumps(summaries, indent=2))
    print(f"\nSummary: {summary_path}")

    return 0 if all(s["status"] == "completed" for s in summaries) else 2


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
