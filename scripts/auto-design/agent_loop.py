#!/usr/bin/env python3
"""
agent_loop.py — AutoDesign V4: autonomous research loop.

Implements the autoresearch pattern:
  1. Read program_mhb.md + results.tsv  (research context)
  2. Call Claude API  →  proposes next strategy.json
  3. Submit experiment to SLURM  →  wait for completion
  4. Update progress plot
  5. Check stopping criteria  →  loop

Analogous to karpathy/autoresearch:
  program_mhb.md  ≈  program.md   (human edits this to steer the agent)
  strategy.json   ≈  train.py     (agent proposes/edits this each iteration)
  results.tsv     ≈  shared ledger (all experiments, append-only)

Usage:
    python agent_loop.py [--max-experiments 20] [--target-score 0.76]

Stop gracefully at any time:
    touch auto_design/.stop       # loop exits after current experiment finishes

Loop state is saved to auto_design/loop_state.json after every iteration.
"""

import argparse
import csv
import json
import math
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

# ── Paths ─────────────────────────────────────────────────────────────────────
SCRIPT_DIR      = Path(__file__).parent
REPO_ROOT       = SCRIPT_DIR.parent.parent
AUTO_DESIGN_DIR = REPO_ROOT / "auto_design"

PROGRAM_MD     = AUTO_DESIGN_DIR / "program_mhb.md"
RESULTS_TSV    = AUTO_DESIGN_DIR / "results.tsv"
LOOP_STATE     = AUTO_DESIGN_DIR / "loop_state.json"
STOP_FILE      = AUTO_DESIGN_DIR / ".stop"
PROGRESS_PNG   = AUTO_DESIGN_DIR / "progress.png"
SUBMIT_SCRIPT  = SCRIPT_DIR / "submit_experiment.sh"  # overrideable via --submit-script

# ── Score helpers ─────────────────────────────────────────────────────────────
def sigmoid(x: float) -> float:
    x = max(-20.0, min(20.0, x))
    return 1.0 / (1.0 + math.exp(-x))


def load_weights() -> tuple[float, float]:
    weights_path = AUTO_DESIGN_DIR / "score_weights.json"
    if weights_path.exists():
        with open(weights_path) as fh:
            w = json.load(fh)
        return float(w["alpha"]), float(w["beta"])
    return 0.55, 0.45   # calibrated defaults


def composite_score(log_specificity: float, T: float) -> float:
    """Composite score using ε-free log_specificity = log(T/B) as primary metric."""
    α, β = load_weights()
    return α * sigmoid(log_specificity) + β * sigmoid(T - 1.0)


# ── Results loading ───────────────────────────────────────────────────────────
def load_results() -> list[dict]:
    """Load all rows from results.tsv. Returns [] if file is empty/missing."""
    if not RESULTS_TSV.exists():
        return []
    rows = []
    with open(RESULTS_TSV, newline="") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            if row.get("status") == "ok" or row.get("status") == "stopped_early":
                try:
                    row["_score"] = composite_score(float(row.get("log_specificity") or row["log_gap"]), float(row["T"]))
                except (ValueError, KeyError):
                    row["_score"] = 0.0
            rows.append(row)
    return rows


def best_result(rows: list[dict]) -> dict | None:
    scored = [r for r in rows if "_score" in r]
    return max(scored, key=lambda r: r["_score"]) if scored else None


def already_tried(rows: list[dict], strategy: dict) -> bool:
    """True if (start_type, start_ref, objective_mode, epsilon) was already run.

    Runs with status 'stopped_early' or 'failed' are NOT counted as tried —
    they may be worth retrying after bug fixes or config changes.
    Only 'ok' runs are considered as blocking duplicates.

    For warm starts the strategy has no seed/gene, so we normalise to "warm".
    The TSV stores the actual run ID, so we normalise that too.
    """
    start_type = strategy.get("start_type")
    if start_type == "warm":
        candidate_ref = "warm"
    else:
        candidate_ref = str(strategy.get("start_seed") or strategy.get("start_gene") or "")

    key = (start_type, candidate_ref, strategy.get("objective_mode"), str(strategy.get("epsilon")))

    for r in rows:
        if r.get("status") in ("stopped_early", "failed"):
            continue  # allow retrying these
        # Normalise warm start refs in TSV too (they record the fasta run_id, not "warm")
        tsv_ref = "warm" if r.get("start_type") == "warm" else r.get("start_ref")
        existing = (r.get("start_type"), tsv_ref, r.get("objective"), str(r.get("epsilon")))
        if key == existing:
            return True
    return False


# ── Claude proposal ───────────────────────────────────────────────────────────
def _build_user_message(results_rows: list[dict], best: dict | None,
                        attempt: int, duplicate_hint: str = "") -> str:
    """Build the user message injected alongside program_mhb.md."""

    # Format results.tsv as readable markdown table
    if results_rows:
        ok_rows = [r for r in results_rows if r.get("status") in ("ok", "stopped_early")]
        if ok_rows:
            cols = ["run_id", "start_type", "start_ref", "objective", "epsilon",
                    "n_steps", "log_specificity", "T_B_ratio", "T", "status"]
            header = " | ".join(cols)
            sep    = " | ".join(["---"] * len(cols))
            lines  = [f"| {header} |", f"| {sep} |"]
            for r in ok_rows:
                vals = " | ".join(str(r.get(c, "")) for c in cols)
                lines.append(f"| {vals} |")
            table = "\n".join(lines)
        else:
            table = "_No completed experiments yet._"
    else:
        table = "_No experiments yet. This is experiment #1._"

    best_block = ""
    if best:
        s = best.get("_score", 0)
        best_block = (
            f"\n## Current best\n\n"
            f"run_id: `{best['run_id']}`  \n"
            f"composite score: **{s:.4f}**  \n"
            f"log_specificity: {best.get('log_specificity', best.get('log_gap', ''))}  T/B: {best.get('T_B_ratio', '')}×  T: {best['T']}  \n"
            f"start: {best['start_type']} / {best['start_ref']}  \n"
            f"objective: {best['objective']} ε={best['epsilon']}\n"
        )

    retry_block = ""
    if attempt > 1:
        retry_block = (
            f"\n> ⚠️ **Attempt {attempt}** — your previous proposal was rejected "
            f"({duplicate_hint}). Please propose something different.\n"
        )

    return f"""## Completed experiments

{table}
{best_block}{retry_block}
## Your task

Read the results above. Identify the most valuable gap — a (start_type, start_ref, \
objective, epsilon) combination not yet tried that has a strong scientific rationale.

Output **only** a valid JSON code block. No explanation outside the block.

```json
{{
  "hypothesis": "...",
  "start_type": "random",
  "start_seed": 42,
  "start_gene": null,
  "objective_mode": "log_gap",
  "epsilon": 0.01,
  "n_steps": 100,
  "early_stop_checkpoints": [[20, 0.1], [40, 0.3]]
}}
```
"""


def propose_strategy(results_rows: list[dict], attempt: int = 1,
                     duplicate_hint: str = "") -> dict:
    """Call Claude API with program_mhb.md + results.tsv → returns strategy dict."""
    import anthropic

    program_text = PROGRAM_MD.read_text()
    user_msg     = _build_user_message(results_rows, best_result(results_rows),
                                       attempt, duplicate_hint)

    client   = anthropic.Anthropic()
    response = client.messages.create(
        model="claude-opus-4-6",
        max_tokens=1024,
        system=program_text,
        messages=[{"role": "user", "content": user_msg}],
    )

    text = response.content[0].text
    print(f"[loop] Claude response:\n{text}\n", file=sys.stderr)

    # Extract JSON block (```json...``` or bare {...})
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if not match:
        match = re.search(r"\{[^{}]*\}", text, re.DOTALL)
    if not match:
        raise ValueError(f"No JSON found in Claude response: {text[:300]}")

    raw = match.group(1) if match.lastindex else match.group(0)
    # Strip _comment keys (template artefacts)
    strategy = {k: v for k, v in json.loads(raw).items() if not k.startswith("_")}
    return strategy


def validate_strategy(strategy: dict) -> str | None:
    """Return error message if invalid, else None."""
    required = ["hypothesis", "start_type", "objective_mode", "epsilon", "n_steps"]
    for k in required:
        if k not in strategy:
            return f"missing field: {k!r}"
    if strategy["hypothesis"].startswith("<"):
        return "hypothesis is the template placeholder — must be filled"
    if strategy["start_type"] not in ("random", "endogenous", "warm"):
        return f"invalid start_type: {strategy['start_type']!r}"
    valid_objs = ("log_gap", "simple", "hybrid_ratio", "min_gap", "two_phase",
                  "bent_min_gap", "bent_mean_gap", "bent_offtarget_gap")
    if strategy["objective_mode"] not in valid_objs:
        return f"invalid objective_mode: {strategy['objective_mode']!r}"
    return None


# ── SLURM submission ──────────────────────────────────────────────────────────
def submit_and_wait(strategy_path: Path, run_id: str, work_dir: Path | None = None) -> bool:
    """Submit experiment to SLURM and block until completion. Returns True on success."""
    cmd = [str(SUBMIT_SCRIPT), "--strategy", str(strategy_path), "--run-id", run_id]
    if work_dir is not None:
        cmd += ["--work-dir", str(work_dir)]

    result = subprocess.run(
        cmd,
        capture_output=True, text=True,
    )
    print(result.stdout, file=sys.stderr)
    if result.returncode != 0:
        print(f"[loop] submit_experiment.sh failed:\n{result.stderr}", file=sys.stderr)
        return False

    # Parse SLURM job ID from: "[submit] Submitted SLURM job 12345678"
    job_id = None
    for line in result.stdout.splitlines():
        if "Submitted SLURM job" in line:
            job_id = line.split()[-1]
            break
    if not job_id:
        print("[loop] ERROR: could not parse SLURM job ID", file=sys.stderr)
        return False

    print(f"[loop] Waiting for SLURM job {job_id} ...", file=sys.stderr)

    # Poll until job leaves the queue
    while True:
        time.sleep(60)
        q = subprocess.run(
            ["squeue", "-j", job_id, "-h", "-o", "%T"],
            capture_output=True, text=True,
        )
        status = q.stdout.strip()
        if not status:      # job finished (no longer in queue)
            break
        print(f"[loop]   {job_id} → {status}", file=sys.stderr)

    print(f"[loop] Job {job_id} finished.", file=sys.stderr)
    return True


# ── Loop state ────────────────────────────────────────────────────────────────
def load_loop_state() -> dict:
    if LOOP_STATE.exists():
        with open(LOOP_STATE) as fh:
            return json.load(fh)
    return {"iteration": 0, "started_at": datetime.now().isoformat(timespec="seconds")}


def save_loop_state(state: dict) -> None:
    AUTO_DESIGN_DIR.mkdir(parents=True, exist_ok=True)
    with open(LOOP_STATE, "w") as fh:
        json.dump(state, fh, indent=2)


# ── Progress plot ─────────────────────────────────────────────────────────────
def update_plot() -> None:
    try:
        subprocess.run(
            [sys.executable, str(SCRIPT_DIR / "plot_progress.py"),
             "--output", str(PROGRESS_PNG)],
            check=True, capture_output=True,
        )
        print(f"[loop] Plot updated → {PROGRESS_PNG}", file=sys.stderr)
    except Exception as e:
        print(f"[loop] WARNING: plot update failed: {e}", file=sys.stderr)


# ── Main loop ─────────────────────────────────────────────────────────────────
def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--max-experiments", type=int, default=20,
                   help="Maximum number of new experiments to run (default: 20)")
    p.add_argument("--target-score",    type=float, default=0.76,
                   help="Stop when composite score exceeds this (default: 0.76)")
    p.add_argument("--program",         type=Path, default=PROGRAM_MD,
                   help="Path to program markdown file (default: program_mhb.md)")
    p.add_argument("--work-dir",        type=Path, default=None,
                   help="Working directory for results.tsv, best_sequence.fasta, strategy files "
                        "(default: auto_design/)")
    p.add_argument("--submit-script",   type=Path, default=None,
                   help="SLURM submission script to use (default: submit_experiment.sh). "
                        "Use submit_experiment_v6.sh for V6 motif-injection runs.")
    args = p.parse_args()

    # Override work-dir globals before any path-dependent functions are called
    # IMPORTANT: must use globals() — 'import agent_loop as _self' creates a second
    # module instance and does NOT modify the running __main__ module's namespace.
    if args.submit_script is not None:
        globals()["SUBMIT_SCRIPT"] = args.submit_script.resolve()

    if args.work_dir is not None:
        work_dir = args.work_dir.resolve()
        work_dir.mkdir(parents=True, exist_ok=True)
        globals()["AUTO_DESIGN_DIR"] = work_dir
        globals()["RESULTS_TSV"]     = work_dir / "results.tsv"
        globals()["LOOP_STATE"]      = work_dir / "loop_state.json"
        globals()["STOP_FILE"]       = work_dir / ".stop"
        globals()["PROGRESS_PNG"]    = work_dir / "progress.png"

    # Override program path if provided
    program_path = args.program
    if not program_path.exists():
        print(f"[loop] ERROR: program file not found: {program_path}", file=sys.stderr)
        sys.exit(1)
    globals()["PROGRAM_MD"] = program_path

    state = load_loop_state()
    print(f"\n[loop] ===== AutoDesign agent loop starting =====")
    print(f"[loop] Program:         {PROGRAM_MD}")
    print(f"[loop] Max experiments: {args.max_experiments}")
    print(f"[loop] Target score:    {args.target_score}")
    print(f"[loop] Stop file:       {STOP_FILE}  (touch to stop gracefully)")
    print(f"[loop] Starting from iteration {state['iteration']}\n")

    for loop_i in range(args.max_experiments):
        iteration = state["iteration"] + 1
        print(f"\n{'='*60}")
        print(f"[loop] ITERATION {iteration}")
        print(f"{'='*60}")

        # ── Check stop file ───────────────────────────────────────────────────
        if STOP_FILE.exists():
            print(f"[loop] Stop file detected ({STOP_FILE}). Exiting gracefully.")
            STOP_FILE.unlink()
            break

        # ── Check target score ────────────────────────────────────────────────
        rows   = load_results()
        best   = best_result(rows)
        if best and best.get("_score", 0) >= args.target_score:
            print(
                f"[loop] Target score reached: {best['_score']:.4f} >= {args.target_score}. Done!",
                file=sys.stderr,
            )
            break

        # ── Claude proposes strategy ──────────────────────────────────────────
        strategy = None
        for attempt in range(1, 5):   # up to 4 tries
            try:
                candidate = propose_strategy(rows, attempt=attempt,
                                             duplicate_hint="" if attempt == 1 else last_hint)
            except Exception as e:
                print(f"[loop] Claude API error (attempt {attempt}): {e}", file=sys.stderr)
                time.sleep(5)
                last_hint = str(e)
                continue

            # Validate
            error = validate_strategy(candidate)
            if error:
                last_hint = f"invalid strategy: {error}"
                print(f"[loop] Invalid strategy (attempt {attempt}): {error}", file=sys.stderr)
                continue

            # Duplicate check
            if already_tried(rows, candidate):
                ref = candidate.get("start_seed") or candidate.get("start_gene") or "warm"
                last_hint = (
                    f"already tried: {candidate['start_type']}/{ref} "
                    f"{candidate['objective_mode']} ε={candidate['epsilon']}"
                )
                print(f"[loop] Duplicate (attempt {attempt}): {last_hint}", file=sys.stderr)
                continue

            strategy = candidate
            break

        if strategy is None:
            print("[loop] ERROR: could not get a valid, non-duplicate strategy after 4 attempts. "
                  "Skipping iteration.", file=sys.stderr)
            state["iteration"] = iteration
            save_loop_state(state)
            continue

        # ── Save strategy for this iteration ──────────────────────────────────
        run_id       = f"exp_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        strategy_path = AUTO_DESIGN_DIR / f"strategy_iter_{iteration:03d}.json"
        with open(strategy_path, "w") as fh:
            json.dump(strategy, fh, indent=2)

        print(f"\n[loop] Proposed strategy (iter {iteration}):")
        print(json.dumps(strategy, indent=2))
        print(f"[loop] Run ID: {run_id}")
        print(f"[loop] Strategy saved → {strategy_path}")

        # ── Submit and wait ───────────────────────────────────────────────────
        success = submit_and_wait(strategy_path, run_id,
                                  work_dir=args.work_dir)
        if not success:
            print(f"[loop] Experiment submission failed. Continuing loop.", file=sys.stderr)
            state["iteration"] = iteration
            save_loop_state(state)
            continue

        # ── Read result and update state ──────────────────────────────────────
        rows  = load_results()   # reload — new row should be appended by now
        best  = best_result(rows)
        score   = best["_score"] if best else 0.0
        ls      = float(best.get("log_specificity") or best.get("log_gap", 0)) if best else 0.0
        T       = float(best["T"]) if best else 0.0

        state["iteration"]          = iteration
        state["best_run_id"]        = best["run_id"] if best else ""
        state["best_score"]         = round(score, 4)
        state["best_log_specificity"] = round(ls, 4)
        state["best_T"]             = round(T, 4)
        save_loop_state(state)

        # ── Update plot ───────────────────────────────────────────────────────
        update_plot()

        print(f"\n[loop] Iteration {iteration} complete.")
        print(f"[loop] Best so far: score={score:.4f}  log_specificity={ls:.4f}  T={T:.4f}")

    print(f"\n[loop] ===== Loop finished after {state['iteration']} iterations =====")
    print(f"[loop] Final best: {json.dumps({k: state.get(k) for k in ['best_run_id','best_score','best_log_specificity','best_T']}, indent=2)}")
    print(f"[loop] Progress plot: {PROGRESS_PNG}")
    update_plot()


if __name__ == "__main__":
    main()
