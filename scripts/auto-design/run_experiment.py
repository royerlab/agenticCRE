#!/usr/bin/env python3
"""
run_experiment.py — AutoDesign V4: single-experiment orchestrator.

Usage:
    python run_experiment.py --strategy auto_design/strategy.json [--run-id exp_001] [--dry-run]

Handles three start_type values:
  random     — generate random 200bp from integer seed
  endogenous — extract 200bp around TSS of a marker gene (uses samtools + GRCz11 GTF)
  warm       — continue from auto_design/best_sequence.fasta (prior best)

After ISM:
  - Scores trajectory (log_gap, T, B)
  - Appends row to auto_design/results.tsv
  - Updates auto_design/best_sequence.fasta if log_gap improved
"""

import argparse
import csv
import gzip
import json
import math
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

# ── Paths ────────────────────────────────────────────────────────────────────
SCRIPT_DIR = Path(__file__).parent
REPO_ROOT   = SCRIPT_DIR.parent.parent
AUTO_DESIGN_DIR = REPO_ROOT / "auto_design"
RESULTS_TSV     = AUTO_DESIGN_DIR / "results.tsv"
BEST_FASTA      = AUTO_DESIGN_DIR / "best_sequence.fasta"

GENOME_FASTA = Path(
    "/hpc/reference/sequencing_alignment/alignment_references"
    "/zebrafish_genome_GRCz11/fasta/genome.fa"
)
GTF_GZ = Path(
    "/hpc/reference/sequencing_alignment/alignment_references"
    "/zebrafish_genome_GRCz11/genes/genes.gtf.gz"
)
SAMTOOLS = "samtools"  # loaded via 'module load samtools' in submit_experiment.sh

TSV_COLUMNS = [
    "run_id", "timestamp", "start_type", "start_ref",
    "objective", "epsilon", "n_steps",
    "log_specificity", "T_B_ratio", "log_gap", "T", "B", "n_bright", "max_OT",
    "status", "hypothesis",
]


# ── Argument parsing ──────────────────────────────────────────────────────────
def parse_args():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--strategy", required=True, help="Path to V4 strategy JSON")
    p.add_argument("--run-id",   default=None,
                   help="Experiment ID (default: auto-generated from timestamp)")
    p.add_argument("--celltype",  default="midbrain hindbrain boundary")
    p.add_argument("--timepoint", default="16hpf")
    p.add_argument("--seq-len",   type=int, default=200)
    p.add_argument("--dry-run",   action="store_true",
                   help="Skip GPU ISM, write mock trajectory for pipeline testing")
    p.add_argument("--work-dir",  type=Path, default=None,
                   help="Working directory for results.tsv and best_sequence.fasta "
                        "(default: auto_design/)")
    return p.parse_args()


# ── Strategy loading ──────────────────────────────────────────────────────────
def load_strategy(path: str) -> dict:
    with open(path) as f:
        s = json.load(f)
    required = ["hypothesis", "start_type", "objective_mode", "epsilon", "n_steps"]
    for k in required:
        if k not in s:
            raise ValueError(f"Missing required field in strategy.json: {k!r}")
    if s["hypothesis"].startswith("<REQUIRED"):
        raise ValueError("hypothesis field must be filled in (not the template placeholder)")
    valid_starts = ("random", "endogenous", "warm")
    if s["start_type"] not in valid_starts:
        raise ValueError(f"start_type must be one of {valid_starts}, got {s['start_type']!r}")
    return s


# ── Start sequence resolution ─────────────────────────────────────────────────
def _make_random_seq(seed: int, seq_len: int) -> str:
    """Generate a random sequence matching grelu's implementation.

    Uses grelu.sequence.utils.generate_random_sequences() when available,
    falling back to the equivalent numpy implementation. This matches the
    seed-exploration baseline (seed=42 → log_gap=1.324, T=1.682).

    NOTE: Python's random.Random(seed) produces completely different sequences
    and should NOT be used — those sequences have 10× lower starting T.
    """
    try:
        from grelu.sequence.utils import generate_random_sequences
        return generate_random_sequences(seq_len, seed=seed, output_format='strings')[0]
    except ImportError:
        import numpy as np
        rng = np.random.RandomState(seed)
        indices = rng.randint(0, 4, seq_len)
        return "".join("ACGT"[i] for i in indices)


def _reverse_complement(seq: str) -> str:
    comp = str.maketrans("ACGTacgt", "TGCAtgca")
    return seq.translate(comp)[::-1]


def _lookup_gene_tss(gene_name: str, seq_len: int) -> str:
    """Return a seq_len-bp sequence centred on the TSS of gene_name (GRCz11).

    Raises ValueError if gene is not found in the GTF or samtools call fails.
    """
    chrom = strand = None
    tss_pos = None

    print(f"[run_experiment] Looking up TSS for {gene_name!r} in GTF ...", file=sys.stderr)
    opener = gzip.open if str(GTF_GZ).endswith(".gz") else open
    with opener(GTF_GZ, "rt") as fh:
        for line in fh:
            if line.startswith("#"):
                continue
            fields = line.rstrip("\n").split("\t")
            if len(fields) < 9 or fields[2] != "gene":
                continue
            attrs = fields[8]
            if (f'gene_name "{gene_name}"' in attrs
                    or f'gene_id "{gene_name}"' in attrs):
                chrom  = fields[0]
                start  = int(fields[3])   # 1-based inclusive
                end    = int(fields[4])
                strand = fields[6]
                tss_pos = start if strand == "+" else end
                break

    if chrom is None:
        raise ValueError(f"Gene {gene_name!r} not found in {GTF_GZ}")

    print(f"[run_experiment] Found {gene_name}: {chrom}:{tss_pos} strand={strand}", file=sys.stderr)

    # Build a seq_len-bp window centred on the TSS
    half        = seq_len // 2
    reg_start   = max(1, tss_pos - half)
    reg_end     = reg_start + seq_len - 1
    region      = f"{chrom}:{reg_start}-{reg_end}"

    result = subprocess.run(
        [SAMTOOLS, "faidx", str(GENOME_FASTA), region],
        capture_output=True, text=True, check=True,
    )
    lines = result.stdout.strip().split("\n")
    seq   = "".join(lines[1:]).upper().replace("N", "A")  # N→A as safe fallback

    if strand == "-":
        seq = _reverse_complement(seq)

    if len(seq) != seq_len:
        raise ValueError(
            f"Expected {seq_len}bp but got {len(seq)}bp for region {region}"
        )
    return seq


def resolve_start_sequence(strategy: dict, seq_len: int) -> tuple:
    """Return (start_ref, start_sequence)."""
    start_type = strategy["start_type"]

    if start_type == "random":
        seed = int(strategy.get("start_seed", 42))
        seq  = _make_random_seq(seed, seq_len)
        return str(seed), seq

    if start_type == "endogenous":
        gene = strategy.get("start_gene")
        if not gene:
            raise ValueError("start_gene is required when start_type='endogenous'")
        seq = _lookup_gene_tss(gene, seq_len)
        return gene, seq

    if start_type == "warm":
        # If warm_start_id is specified, load best sequence from that experiment's trajectory.
        warm_start_id = strategy.get("warm_start_id") or strategy.get("start_gene")
        if warm_start_id and warm_start_id.startswith("exp_"):
            # Strip round suffix (e.g. "exp_20260324_142255_r59" → "exp_20260324_142255"), capture round
            import re as _re
            _m = _re.search(r"_r(\d+)$", warm_start_id)
            target_round = int(_m.group(1)) if _m else None
            base_id = _re.sub(r"_r\d+$", "", warm_start_id)
            traj_csv = REPO_ROOT / "results" / "auto-design" / "experiments" / base_id / "trajectory.csv"
            if traj_csv.exists():
                best_seq, best_spec = None, -1e9
                with open(traj_csv, newline="") as fh:
                    reader = csv.DictReader(fh)
                    for row in reader:
                        # If a specific round was requested, use that row
                        if target_round is not None:
                            if str(row.get("round", "")).strip() == str(target_round):
                                best_seq = row.get("sequence", row.get("Current_Element", ""))
                                best_spec = float(row.get("specificity", row.get("log_specificity", -1e9)))
                            continue
                        try:
                            spec = float(row.get("specificity", row.get("log_specificity", -1e9)))
                        except (TypeError, ValueError):
                            continue
                        if spec > best_spec:
                            best_spec = spec
                            best_seq = row.get("sequence", row.get("Current_Element", ""))
                if best_seq:
                    print(
                        f"[run_experiment] warm_start_id={warm_start_id} → "
                        f"loaded best seq (spec={best_spec:.4f}) from trajectory",
                        file=sys.stderr,
                    )
                    return warm_start_id, best_seq.upper()
                print(
                    f"[run_experiment] WARNING: no valid sequence in {traj_csv} — "
                    "falling back to best_sequence.fasta",
                    file=sys.stderr,
                )
            else:
                print(
                    f"[run_experiment] WARNING: trajectory not found for warm_start_id={warm_start_id} "
                    f"({traj_csv}) — falling back to best_sequence.fasta",
                    file=sys.stderr,
                )
        if not BEST_FASTA.exists():
            print(
                f"[run_experiment] WARNING: {BEST_FASTA} not found — "
                "falling back to random seed=42",
                file=sys.stderr,
            )
            seq = _make_random_seq(42, seq_len)
            return "warm_fallback_seed42", seq
        with open(BEST_FASTA) as fh:
            lines = fh.read().strip().split("\n")
        seq     = "".join(lines[1:]).upper()
        run_ref = lines[0].lstrip(">").split()[0] if lines else "unknown"
        return run_ref, seq

    raise ValueError(f"Unknown start_type: {start_type!r}")


# ── ISM helpers ───────────────────────────────────────────────────────────────
def _csv_get(row: dict, *keys) -> float:
    """Return the first non-empty float value from a CSV row for the given key names."""
    for k in keys:
        if k in row and row[k] not in ("", None):
            try:
                return float(row[k])
            except ValueError:
                pass
    return 0.0


def _read_trajectory_tail(csv_path: Path) -> dict | None:
    """Read the last row of a trajectory CSV. Returns None if file is missing/empty."""
    try:
        rows = []
        with open(csv_path, newline="") as fh:
            rows = list(csv.DictReader(fh))
        if not rows:
            return None
        last = rows[-1]
        T = _csv_get(last, "target_mean", "Target_Mean")
        B = _csv_get(last, "background_mean", "Background_Mean")
        log_gap = math.log(T + 0.01) - math.log(B + 0.01)
        return {
            "round":            int(_csv_get(last, "round", "Round") or 0),
            "T":                T,
            "B":                B,
            "log_specificity":  T - B,
            "log_gap":          log_gap,
        }
    except Exception:
        return None


def _read_trajectory_first(trajectory_csv: Path) -> dict | None:
    """Read the very first data row — used to establish the initial log_specificity baseline."""
    try:
        with open(trajectory_csv, newline="") as fh:
            reader = csv.DictReader(fh)
            for row in reader:
                T = _csv_get(row, "target_mean", "Target_Mean")
                B = _csv_get(row, "background_mean", "Background_Mean")
                return {"T": T, "B": B, "log_specificity": T - B}
    except Exception:
        return None


# ── ISM execution ─────────────────────────────────────────────────────────────
def run_ism(run_id: str, strategy: dict, start_seq: str, run_dir: Path,
            celltype: str, timepoint: str, seq_len: int, dry_run: bool) -> tuple:
    """Write V3-compatible config and invoke run_strategy.py as subprocess.

    Returns (trajectory_csv_path, status) where status is one of:
        "ok"            — completed normally
        "stopped_early" — terminated because log_gap was below threshold at checkpoint
    """
    run_dir.mkdir(parents=True, exist_ok=True)

    # Translate V4 strategy → run_strategy.py-compatible config
    v3_config = {
        "objective":  strategy["objective_mode"],
        "seed_type":  "random",       # ignored — start_sequence takes precedence
        "seed_value": 0,
        "n_steps":    strategy["n_steps"],
        "start_sequence": start_seq,  # new field (handled by run_strategy.py)
    }
    if strategy.get("epsilon") is not None:
        v3_config["ratio_epsilon"] = float(strategy["epsilon"])
    if strategy.get("min_gap_top_k") is not None:
        v3_config["min_gap_top_k"] = strategy["min_gap_top_k"]

    config_path = run_dir / "config.json"
    with open(config_path, "w") as fh:
        json.dump(v3_config, fh, indent=2)

    # Also save original V4 strategy for audit
    with open(run_dir / "strategy_v4.json", "w") as fh:
        json.dump(strategy, fh, indent=2)

    cmd = [
        sys.executable,
        str(SCRIPT_DIR / "run_strategy.py"),
        "--config",    str(config_path),
        "--output",    str(run_dir),
        "--celltype",  celltype,
        "--timepoint", timepoint,
        "--seq-len",   str(seq_len),
    ]
    if dry_run:
        cmd.append("--dry-run")

    # ── Early-stopping parameters ──────────────────────────────────────────────
    # Each checkpoint is (round_threshold, min_improvement).
    # At round >= N, if (log_specificity_now - log_specificity_initial) < min_improvement → stop.
    # This is improvement-based (relative to start), so it works for both cold and warm starts
    # without needing ε-dependent absolute thresholds.
    # Defaults: need ≥0.05 improvement by r20, ≥0.15 by r40.
    default_checkpoints = [(20, 0.05), (40, 0.15)]
    checkpoints = sorted(strategy.get("early_stop_checkpoints", default_checkpoints))
    poll_interval = 20   # seconds between trajectory checks
    trajectory_csv = run_dir / "trajectory.csv"

    print(f"[run_experiment] Running ISM: {' '.join(cmd)}", file=sys.stderr)
    print(
        f"[run_experiment] Early-stop checkpoints: "
        + ", ".join(f"round {r} → improvement ≥ {t}" for r, t in checkpoints),
        file=sys.stderr,
    )

    proc = subprocess.Popen(cmd)
    next_checkpoint_idx = 0
    initial_log_spec = None   # set from first trajectory row

    try:
        while proc.poll() is None:
            time.sleep(poll_interval)

            if next_checkpoint_idx >= len(checkpoints):
                continue   # all checkpoints passed, just wait for completion

            state = _read_trajectory_tail(trajectory_csv)
            if state is None:
                continue

            # Establish baseline from first row (once)
            if initial_log_spec is None:
                first = _read_trajectory_first(trajectory_csv)
                if first is not None:
                    initial_log_spec = first["log_specificity"]
                    print(
                        f"[run_experiment] Baseline log_specificity={initial_log_spec:.4f}  "
                        f"T={first['T']:.4f}  B={first['B']:.4f}",
                        file=sys.stderr,
                    )

            current_round    = state["round"]
            current_log_spec = state["log_specificity"]
            improvement      = current_log_spec - (initial_log_spec or 0.0)

            print(
                f"[run_experiment] round={current_round}  "
                f"log_specificity={current_log_spec:.4f}  "
                f"improvement={improvement:+.4f}  T={state['T']:.4f}",
                file=sys.stderr,
            )

            # Advance past checkpoints that have already been cleared
            while (next_checkpoint_idx < len(checkpoints)
                   and current_round >= checkpoints[next_checkpoint_idx][0]):
                chk_round, min_imp = checkpoints[next_checkpoint_idx]
                if improvement < min_imp:
                    print(
                        f"[run_experiment] EARLY STOP: improvement={improvement:+.4f} < {min_imp} "
                        f"at round {current_round} (checkpoint: round {chk_round})",
                        file=sys.stderr,
                    )
                    proc.terminate()
                    try:
                        proc.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                    return trajectory_csv, "stopped_early"
                next_checkpoint_idx += 1

    except KeyboardInterrupt:
        proc.terminate()
        raise

    proc.wait()
    if proc.returncode != 0:
        raise subprocess.CalledProcessError(proc.returncode, cmd)

    return trajectory_csv, "ok"


# ── Scoring ───────────────────────────────────────────────────────────────────
def score_result(trajectory_csv: Path) -> dict:
    """Read log_gap, T, B, final_sequence from last row of trajectory CSV."""
    rows = []
    with open(trajectory_csv, newline="") as fh:
        rows = list(csv.DictReader(fh))

    if not rows:
        return {"log_gap": 0.0, "T": 0.0, "B": 0.0, "T_B_ratio": 1.0,
                "final_sequence": ""}

    def get_col(row, *candidates):
        for c in candidates:
            if c in row and row[c] not in ("", None):
                try:
                    return float(row[c])
                except ValueError:
                    pass
        return 0.0

    last = rows[-1]
    T    = get_col(last, "target_mean", "Target_Mean", "target", "Target")
    B    = get_col(last, "background_mean", "Background_Mean", "background", "Background")

    # Primary metric: epsilon-free log fold-change = T - B.
    # DanioDecima outputs are in log-normalized space (log(1+count)), so T and B
    # are already log-scale values. The true specificity is the difference T - B,
    # which equals log(count_T / count_B) — purely epsilon-free.
    #
    # log_gap = log(T+ε) - log(B+ε) was WRONG here because it takes log of
    # log-scale values (double-log). Kept for backward compatibility only.
    log_specificity = T - B                                        # PRIMARY (ε-free)
    t_b_ratio       = math.exp(log_specificity)                    # count fold-change
    log_gap         = math.log(T + 0.01) - math.log(B + 0.01)     # legacy (double-log, biased)

    seq = last.get("sequence") or last.get("Current_Element") or ""

    return {
        "log_specificity": round(log_specificity, 4),   # PRIMARY: ε-free log(T/B)
        "T_B_ratio":       round(t_b_ratio, 3),          # linear T/B (same info)
        "log_gap":         round(log_gap, 4),             # legacy (ε=0.01 baked in)
        "T":               round(T, 4),
        "B":               round(B, 4),
        "final_sequence":  seq,
    }


def compute_n_bright(final_seq: str, celltype: str, timepoint: str,
                     t_threshold: float = 1.0) -> dict:
    """
    Optional: call decima_predict on final sequence to count bright off-targets.
    Returns {"n_bright": int, "max_OT": float} or {"n_bright": None, "max_OT": None}.
    """
    try:
        from agenticcre.sdk.tools.decima_tools import get_tools_instance
        tools = get_tools_instance()
        result = tools.predict_sequence(sequence=final_seq, timepoint=timepoint)
        all_preds = result.get("predictions", {})
        other_vals = [v for k, v in all_preds.items() if k != celltype]
        n_bright = sum(1 for v in other_vals if v > t_threshold)
        max_ot   = max(other_vals) if other_vals else 0.0
        return {"n_bright": n_bright, "max_OT": round(max_ot, 4)}
    except Exception as e:
        print(f"[run_experiment] WARNING: n_bright computation skipped: {e}", file=sys.stderr)
        return {"n_bright": None, "max_OT": None}


# ── Results logging ───────────────────────────────────────────────────────────
def log_result(run_id: str, strategy: dict, start_ref: str,
               metrics: dict, status: str) -> None:
    """Append one row to auto_design/results.tsv."""
    AUTO_DESIGN_DIR.mkdir(parents=True, exist_ok=True)
    write_header = not RESULTS_TSV.exists() or RESULTS_TSV.stat().st_size == 0

    row = {
        "run_id":          run_id,
        "timestamp":       datetime.now().isoformat(timespec="seconds"),
        "start_type":      strategy["start_type"],
        "start_ref":       start_ref,
        "objective":       strategy["objective_mode"],
        "epsilon":         strategy.get("epsilon", ""),
        "n_steps":         strategy["n_steps"],
        "log_specificity": metrics.get("log_specificity", ""),
        "T_B_ratio":       metrics.get("T_B_ratio", ""),
        "log_gap":         metrics.get("log_gap", ""),
        "T":               metrics.get("T", ""),
        "B":               metrics.get("B", ""),
        "n_bright":        metrics.get("n_bright", ""),
        "max_OT":          metrics.get("max_OT", ""),
        "status":          status,
        "hypothesis":      strategy.get("hypothesis", ""),
    }

    with open(RESULTS_TSV, "a", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=TSV_COLUMNS, delimiter="\t")
        if write_header:
            writer.writeheader()
        writer.writerow(row)

    print(f"[run_experiment] Logged to {RESULTS_TSV}", file=sys.stderr)


def update_best(sequence: str, run_id: str, log_specificity: float) -> None:
    """Write best_sequence.fasta if log_specificity (ε-free) beats the current best."""
    current_best = -999.0
    if BEST_FASTA.exists():
        with open(BEST_FASTA) as fh:
            header = fh.readline().strip()
        for part in header.split():
            if part.startswith("log_specificity="):
                try:
                    current_best = float(part.split("=")[1])
                except ValueError:
                    pass
                break

    if log_specificity > current_best:
        with open(BEST_FASTA, "w") as fh:
            fh.write(f">{run_id} log_specificity={log_specificity:.4f}\n")
            for i in range(0, len(sequence), 60):
                fh.write(sequence[i : i + 60] + "\n")
        print(
            f"[run_experiment] NEW BEST: log_specificity={log_specificity:.4f} "
            f"(was {current_best:.4f}) — saved to {BEST_FASTA}",
            file=sys.stderr,
        )
    else:
        print(
            f"[run_experiment] Not improved (current best={current_best:.4f},"
            f" this run={log_specificity:.4f})",
            file=sys.stderr,
        )


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    args     = parse_args()

    # Override work-dir globals before any path-dependent functions are called
    if args.work_dir is not None:
        global AUTO_DESIGN_DIR, RESULTS_TSV, BEST_FASTA
        AUTO_DESIGN_DIR = args.work_dir.resolve()
        RESULTS_TSV     = AUTO_DESIGN_DIR / "results.tsv"
        BEST_FASTA      = AUTO_DESIGN_DIR / "best_sequence.fasta"
        AUTO_DESIGN_DIR.mkdir(parents=True, exist_ok=True)

    strategy = load_strategy(args.strategy)

    run_id  = args.run_id or f"exp_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    run_dir = REPO_ROOT / "results" / "auto-design" / "experiments" / run_id

    print(f"\n[run_experiment] ===== Run {run_id} =====", file=sys.stderr)
    print(f"[run_experiment] Strategy: {json.dumps(strategy, indent=2)}", file=sys.stderr)

    # 1. Resolve start sequence
    try:
        start_ref, start_seq = resolve_start_sequence(strategy, args.seq_len)
    except Exception as e:
        print(f"[run_experiment] FAILED to resolve start sequence: {e}", file=sys.stderr)
        start_ref = str(
            strategy.get("start_gene") or strategy.get("start_seed") or "warm"
        )
        log_result(run_id, strategy, start_ref, {}, "failed")
        sys.exit(1)

    print(
        f"[run_experiment] Start: {strategy['start_type']} / ref={start_ref!r}",
        file=sys.stderr,
    )
    print(
        f"[run_experiment] Sequence: {start_seq[:25]}...{start_seq[-25:]}",
        file=sys.stderr,
    )

    # 2. Run ISM (with early stopping)
    try:
        trajectory_csv, status = run_ism(
            run_id, strategy, start_seq, run_dir,
            args.celltype, args.timepoint, args.seq_len, args.dry_run,
        )
        if status == "stopped_early":
            print("[run_experiment] Run stopped early — insufficient log_specificity improvement.", file=sys.stderr)
    except subprocess.CalledProcessError as e:
        print(f"[run_experiment] ISM FAILED: {e}", file=sys.stderr)
        log_result(run_id, strategy, start_ref, {}, "failed")
        sys.exit(1)

    # 3. Score
    metrics = score_result(trajectory_csv)
    print(
        f"[run_experiment] log_specificity={metrics['log_specificity']:.4f}  "
        f"T/B={metrics['T_B_ratio']:.3f}x  "
        f"T={metrics['T']:.4f}  B={metrics['B']:.4f}  "
        f"(log_gap_ε0.01={metrics['log_gap']:.4f})",
        file=sys.stderr,
    )

    # 4. n_bright (optional; skip in dry-run to avoid loading GPU models)
    if not args.dry_run and metrics.get("final_sequence"):
        bright = compute_n_bright(metrics["final_sequence"], args.celltype, args.timepoint)
        metrics.update(bright)

    # 5. Log
    log_result(run_id, strategy, start_ref, metrics, status)

    # 6. Update best (use log_specificity as primary)
    if metrics.get("final_sequence") and metrics.get("log_specificity") is not None:
        update_best(metrics["final_sequence"], run_id, metrics["log_specificity"])

    # 7. Print summary
    print(f"\n=== {run_id} complete ===")
    print(f"  hypothesis:       {strategy.get('hypothesis', '')}")
    print(f"  start:            {strategy['start_type']} / {start_ref}")
    print(f"  log_specificity:  {metrics.get('log_specificity', 'n/a')}  (ε-free)")
    print(f"  T/B ratio:        {metrics.get('T_B_ratio', 'n/a')}x")
    print(f"  T:                {metrics.get('T', 'n/a')}")
    print(f"  n_bright:   {metrics.get('n_bright', 'n/a')}")
    if metrics.get("final_sequence"):
        seq = metrics["final_sequence"]
        print(f"  sequence:   {seq[:40]}...{seq[-10:]}")


if __name__ == "__main__":
    main()
