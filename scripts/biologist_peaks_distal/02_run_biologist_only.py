"""Biologist-only agent run with reasoning-trace capture.

Drives ``AgenticCREAgent.run`` with a prompt that explicitly stops after
the biologist phase (no ML scientist, no ISM) and writes the full
artifact bundle to ``analysis/biologist_peaks_distal_mhb/agent_run/``.

The purpose is to inspect the biologist's reasoning trace and see
whether the new ``peaks_from_de_genes`` / ``score_motif_windows`` tools
are discovered and used.

Run::

    module load anaconda
    conda activate gReLu
    PYTHONPATH=src python scripts/biologist_peaks_distal/02_run_biologist_only.py
"""

from __future__ import annotations

import asyncio
import os
import sys
import traceback
from datetime import datetime
from pathlib import Path


# gReLu env gotcha: scipy / scanpy fail to import when the system R libstdc++
# shadows the conda one. Prepend $CONDA_PREFIX/lib so de_analysis (and any
# other scanpy-backed tool) works inside the agent's MCP subprocess. The
# subprocess inherits this env from the runner.
_conda_prefix = os.environ.get("CONDA_PREFIX")
if _conda_prefix:
    _conda_lib = f"{_conda_prefix}/lib"
    _current = os.environ.get("LD_LIBRARY_PATH", "")
    if _conda_lib not in _current.split(":"):
        os.environ["LD_LIBRARY_PATH"] = (
            f"{_conda_lib}:{_current}" if _current else _conda_lib
        )


REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from agenticcre.agent import AgenticCREAgent


OUTPUT_DIR = REPO_ROOT / "analysis" / "biologist_peaks_distal_mhb" / "agent_run_v2_with_de"

PROMPT = (
    "Design synthetic enhancers for midbrain-hindbrain-boundary at 16hpf "
    "zebrafish.\n\n"
    "Run ONLY the biologist sub-agent — your job in this session is to "
    "produce a BiologistReport with 10-20 endogenous-anchored candidate "
    "regions (distal enhancers and proximal promoters) and STOP.\n\n"
    "Do NOT delegate to the ML scientist. Do NOT call decima_optimize, "
    "grelu_optimize, optimize_sequence, predict_activity, or any ISM "
    "tools. Do NOT call report_subagent or verification_subagent.\n\n"
    "Use the new peaks_from_de_genes tool (Zebrahub-Multiome V3 cache) "
    "to find distal enhancer candidates 5' of the TSS for each anchor "
    "gene. For peaks longer than 700 bp, optionally call "
    "score_motif_windows to chop them into 500-bp synthesis-ready "
    "windows. Write the BiologistReport JSON to disk."
)


async def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Output dir: {OUTPUT_DIR}")
    print(f"Prompt    : {PROMPT[:120]}...")
    print(f"Started   : {datetime.now().isoformat()}")
    print()

    try:
        result = await AgenticCREAgent.run(
            goal=PROMPT,
            organism="zebrafish",
            # Orchestrator on Sonnet (cheaper); the biologist sub-agent
            # is hard-wired to opus-4-7 in sdk_agents.py per project
            # default for the 3 active role agents.
            model="claude-sonnet-4-6",
            verbose=True,
            log_dir=str(OUTPUT_DIR),
            max_turns=12,            # enough for orchestrator setup + biologist phase
            confirm_design_plan=False,  # query() one-shot: skip the design-plan gate
            clarify_at_start=False,     # query() one-shot: skip the clarification gate
        )
    except Exception as exc:
        print(f"\n!!! Agent run failed: {type(exc).__name__}: {exc}",
              file=sys.stderr, flush=True)
        traceback.print_exc()
        return 2

    print()
    print("=" * 72)
    print("Run completed:", datetime.now().isoformat())
    print("=" * 72)
    # Summarise the on-disk artifacts
    for name in (
        "metadata.json",
        "observation_log.jsonl",
        "tool_calls.jsonl",
        "reasoning_trace.json",
        "transcript.md",
        "biologist_report.json",
    ):
        p = OUTPUT_DIR / name
        if p.exists():
            print(f"  {name:30s}  {p.stat().st_size:>8d} bytes")
        else:
            print(f"  {name:30s}  (missing)")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
