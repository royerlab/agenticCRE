#!/usr/bin/env python3
"""
run_experiment_v6.py — AutoDesign V6 experiment runner.

V6 extends V5 with two-phase ISM + motif injection to escape local optima:

  Phase 1: ISM for phase1_steps rounds (default 50)
           → monitors for plateau (no improvement for plateau_window rounds)
           → stops early if plateau detected before phase1_steps

  Inject:  Score motif-injection candidates from MHB donor genes
           → replace 12bp windows at "frozen" positions (ISM never edited)
           → pick the best candidate that improves log_specificity

  Phase 2: ISM for phase2_steps rounds (default 50) from injected sequence
           → same early-stop checkpoints as Phase 1

  Final:   Best sequence across Phase 1 + Phase 2 is saved to best_sequence.fasta.

Strategy JSON fields (V6 additions, all optional with defaults):
  phase1_steps         int   50        Phase 1 ISM rounds
  plateau_window       int   15        Rounds to check for plateau
  plateau_threshold    float 0.02      Min improvement to NOT be plateau
  inject_genes         list  ["pax2a","fgf8a","gbx2"]  Donor genes for motif windows
  inject_n_windows     int   5         Windows per donor gene
  inject_n_candidates  int   80        Max candidates to score with DanioDecima
  phase2_steps         int   50        Phase 2 ISM rounds
  early_stop_checkpoints    same as V5 (improvement-based)
"""

import argparse
import csv
import gzip
import json
import math
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT       = Path(__file__).resolve().parents[2]
AUTO_DESIGN_DIR = REPO_ROOT / "auto_design"
RESULTS_TSV     = AUTO_DESIGN_DIR / "results.tsv"
BEST_FASTA      = AUTO_DESIGN_DIR / "best_sequence.fasta"

GENOME_FASTA    = Path("/hpc/reference/sequencing_alignment/alignment_references/"
                       "zebrafish_genome_GRCz11/fasta/genome.fa")
GTF_GZ          = Path("/hpc/reference/sequencing_alignment/alignment_references/"
                       "zebrafish_genome_GRCz11/genes/genes.gtf.gz")
SAMTOOLS        = "samtools"

RUN_STRATEGY    = REPO_ROOT / "scripts/auto-design/run_strategy.py"
MOTIF_INJECT    = REPO_ROOT / "scripts/auto-design/motif_inject.py"

CELLTYPE   = "midbrain hindbrain boundary"
TIMEPOINT  = "16hpf"
SEQ_LEN    = 200


# ── Column helpers (shared with run_experiment.py) ────────────────────────────

def _csv_get(row: dict, *keys) -> float:
    for k in keys:
        if k in row and row[k] not in ("", None):
            try:
                return float(row[k])
            except ValueError:
                pass
    return 0.0


def _read_trajectory_last(csv_path: Path) -> dict | None:
    try:
        rows = list(csv.DictReader(open(csv_path, newline="")))
        if not rows:
            return None
        last = rows[-1]
        T = _csv_get(last, "target_mean", "Target_Mean")
        B = _csv_get(last, "background_mean", "Background_Mean")
        return {
            "round":           int(_csv_get(last, "round", "Round") or 0),
            "T": T, "B": B,
            "log_specificity": T - B,
            "sequence":        last.get("sequence", last.get("Current_Element", "")),
        }
    except Exception:
        return None


def _read_trajectory_first(csv_path: Path) -> dict | None:
    try:
        rows = list(csv.DictReader(open(csv_path, newline="")))
        if not rows:
            return None
        first = rows[0]
        T = _csv_get(first, "target_mean", "Target_Mean")
        B = _csv_get(first, "background_mean", "Background_Mean")
        return {"T": T, "B": B, "log_specificity": T - B}
    except Exception:
        return None


def _read_trajectory_window(csv_path: Path, last_n: int) -> list[float]:
    """Return log_specificity values from last_n rows."""
    try:
        rows = list(csv.DictReader(open(csv_path, newline="")))
        values = []
        for row in rows[-last_n:]:
            T = _csv_get(row, "target_mean", "Target_Mean")
            B = _csv_get(row, "background_mean", "Background_Mean")
            values.append(T - B)
        return values
    except Exception:
        return []


def _best_sequence_from_trajectory(csv_path: Path) -> tuple[str, float]:
    """Return (best_sequence, best_log_specificity) from trajectory CSV."""
    best_seq   = ""
    best_score = -float("inf")
    try:
        for row in csv.DictReader(open(csv_path, newline="")):
            T = _csv_get(row, "target_mean", "Target_Mean")
            B = _csv_get(row, "background_mean", "Background_Mean")
            spec = T - B
            if spec > best_score:
                best_score = spec
                best_seq   = row.get("sequence", row.get("Current_Element", ""))
    except Exception:
        pass
    return best_seq, best_score


# ── Reverse-complement helper ─────────────────────────────────────────────────

def _rc(seq: str) -> str:
    comp = str.maketrans("ACGTacgt", "TGCAtgca")
    return seq.translate(comp)[::-1]


# ── TSS lookup (same as run_experiment.py) ────────────────────────────────────

def _lookup_gene_tss(gene_name: str) -> str:
    chrom = strand = None
    tss_pos = None
    opener = gzip.open if str(GTF_GZ).endswith(".gz") else open
    with opener(GTF_GZ, "rt") as fh:
        for line in fh:
            if line.startswith("#"):
                continue
            fields = line.rstrip("\n").split("\t")
            if len(fields) < 9 or fields[2] != "gene":
                continue
            attrs = fields[8]
            if (f'gene_name "{gene_name}"' in attrs or f'gene_id "{gene_name}"' in attrs):
                chrom  = fields[0]
                start  = int(fields[3])
                end    = int(fields[4])
                strand = fields[6]
                tss_pos = start if strand == "+" else end
                break
    if chrom is None:
        raise ValueError(f"Gene {gene_name!r} not found in GTF")
    half      = SEQ_LEN // 2
    reg_start = max(1, tss_pos - half)
    reg_end   = reg_start + SEQ_LEN - 1
    region    = f"{chrom}:{reg_start}-{reg_end}"
    result    = subprocess.run([SAMTOOLS, "faidx", str(GENOME_FASTA), region],
                               capture_output=True, text=True, check=True)
    lines  = result.stdout.strip().split("\n")
    seq    = "".join(lines[1:]).upper().replace("N", "A")
    if strand == "-":
        seq = _rc(seq)
    return seq[:SEQ_LEN]


# ── Start sequence resolution ─────────────────────────────────────────────────

def _resolve_start(strategy: dict) -> tuple[str, str]:
    """Return (start_ref, start_sequence)."""
    start_type = strategy["start_type"]
    if start_type == "warm":
        with open(BEST_FASTA) as fh:
            lines = [l.strip() for l in fh if not l.startswith(">")]
        return "warm", "".join(lines)
    if start_type == "endogenous":
        gene = strategy.get("start_gene")
        if not gene:
            raise ValueError("start_gene required for endogenous start")
        return gene, _lookup_gene_tss(gene)
    if start_type == "random":
        import random
        seed = int(strategy.get("start_seed", 42))
        rng  = random.Random(seed)
        seq  = "".join(rng.choices("ACGT", k=SEQ_LEN))
        return str(seed), seq
    raise ValueError(f"Unknown start_type: {start_type!r}")


# ── Phase runner: launch run_strategy.py as subprocess with plateau detection ─

def _run_phase(
    run_id: str,
    phase: int,
    start_seq: str,
    strategy: dict,
    n_steps: int,
    run_dir: Path,
    plateau_window: int,
    plateau_threshold: float,
    early_stop_checkpoints: list,
) -> tuple[Path, str, str]:
    """
    Run one ISM phase.

    Returns: (trajectory_csv, status, best_sequence)
    status: "ok" | "plateau" | "stopped_early"
    """
    phase_dir = run_dir / f"phase{phase}"
    phase_dir.mkdir(parents=True, exist_ok=True)
    traj_csv  = phase_dir / "trajectory.csv"

    v3_config = {
        "start_sequence": start_seq,
        "objective":      strategy.get("objective_mode", "simple"),
        "n_steps":        n_steps,
        "ratio_epsilon":  strategy.get("epsilon", 0.01),
    }
    config_path = phase_dir / "config.json"
    config_path.write_text(json.dumps(v3_config, indent=2))

    cmd = [
        sys.executable, str(RUN_STRATEGY),
        "--config",    str(config_path),
        "--output",    str(phase_dir),
        "--celltype",  CELLTYPE,
        "--timepoint", TIMEPOINT,
        "--seq-len",   str(SEQ_LEN),
    ]

    print(f"[v6] Phase {phase}: {n_steps} ISM rounds", file=sys.stderr)
    print(f"[v6] Phase {phase}: checkpoints {early_stop_checkpoints}", file=sys.stderr)

    proc  = subprocess.Popen(cmd)
    poll  = 20  # seconds
    initial_spec  = None
    next_chk_idx  = 0
    checkpoints   = sorted(early_stop_checkpoints)
    status        = "ok"

    try:
        while proc.poll() is None:
            time.sleep(poll)

            state = _read_trajectory_last(traj_csv)
            if state is None:
                continue

            if initial_spec is None:
                first = _read_trajectory_first(traj_csv)
                if first:
                    initial_spec = first["log_specificity"]

            cur_round = state["round"]
            cur_spec  = state["log_specificity"]
            improv    = cur_spec - (initial_spec or 0.0)
            print(f"[v6] Phase {phase} round={cur_round}  spec={cur_spec:.4f}  "
                  f"Δ={improv:+.4f}", file=sys.stderr)

            # Early stopping (improvement-based)
            while next_chk_idx < len(checkpoints):
                chk_round, min_imp = checkpoints[next_chk_idx]
                if cur_round < chk_round:
                    break
                if improv < min_imp:
                    print(f"[v6] Phase {phase} EARLY STOP: Δ={improv:+.4f} < {min_imp} "
                          f"at round {cur_round}", file=sys.stderr)
                    proc.terminate()
                    proc.wait(timeout=10)
                    status = "stopped_early"
                    break
                next_chk_idx += 1
            if status == "stopped_early":
                break

            # Plateau detection (for motif injection trigger)
            if cur_round >= plateau_window:
                window_vals = _read_trajectory_window(traj_csv, plateau_window)
                if window_vals and (max(window_vals) - min(window_vals)) < plateau_threshold:
                    print(f"[v6] Phase {phase} PLATEAU: last {plateau_window} rounds "
                          f"spread={max(window_vals)-min(window_vals):.4f} < {plateau_threshold}",
                          file=sys.stderr)
                    proc.terminate()
                    proc.wait(timeout=10)
                    status = "plateau"
                    break

    except KeyboardInterrupt:
        proc.terminate()
        raise

    proc.wait()

    best_seq, best_score = _best_sequence_from_trajectory(traj_csv)
    print(f"[v6] Phase {phase} done: status={status}  best_spec={best_score:.4f}",
          file=sys.stderr)
    return traj_csv, status, best_seq


# ── Motif injection ───────────────────────────────────────────────────────────

def _run_motif_injection(
    base_seq: str,
    traj_phase1: Path,
    inject_genes: list[str],
    n_windows: int,
    n_candidates: int,
    run_dir: Path,
) -> tuple[str, float]:
    """
    Call motif_inject.py to generate and score candidates.
    Returns (best_injected_sequence, best_log_specificity).
    """
    inject_dir    = run_dir / "injection"
    inject_dir.mkdir(parents=True, exist_ok=True)
    output_json   = inject_dir / "candidates.json"
    seq_file      = inject_dir / "base_seq.txt"
    seq_file.write_text(base_seq)

    cmd = [
        sys.executable, str(MOTIF_INJECT),
        "--sequence",       base_seq,
        "--donor-genes",    *inject_genes,
        "--trajectory",     str(traj_phase1),
        "--celltype",       CELLTYPE,
        "--timepoint",      TIMEPOINT,
        "--n-windows",      str(n_windows),
        "--max-candidates", str(n_candidates),
        "--output",         str(output_json),
        "--top-n",          "5",
    ]

    print(f"[v6] Running motif injection: {' '.join(inject_genes)}, "
          f"{n_candidates} candidates", file=sys.stderr)
    result = subprocess.run(cmd, capture_output=False)

    if result.returncode != 0 or not output_json.exists():
        print("[v6] Motif injection failed — using Phase 1 best sequence", file=sys.stderr)
        p1_seq, p1_score = _best_sequence_from_trajectory(traj_phase1)
        return p1_seq, p1_score

    data = json.loads(output_json.read_text())
    best_seq   = data.get("best_sequence", base_seq)
    best_score = data.get("best_log_specificity", 0.0)
    delta      = data.get("best_delta_spec", 0.0)

    print(f"[v6] Injection best: spec={best_score:.4f}  Δ={delta:+.4f}", file=sys.stderr)
    return best_seq, best_score


# ── Results logging ───────────────────────────────────────────────────────────

def _log_result(run_id: str, strategy: dict, start_ref: str,
                phase1_spec: float, phase2_spec: float,
                final_T: float, final_B: float, status: str):
    """Append result to RESULTS_TSV."""
    final_spec  = max(phase1_spec, phase2_spec)
    T_B_ratio   = math.exp(final_spec) if final_spec < 20 else float("inf")
    log_gap     = math.log(final_T + 0.01) - math.log(final_B + 0.01)

    row = {
        "run_id":          run_id,
        "timestamp":       datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "start_type":      strategy.get("start_type", "warm"),
        "start_ref":       start_ref,
        "objective":       strategy.get("objective_mode", "simple"),
        "epsilon":         strategy.get("epsilon", 0.01),
        "n_steps":         strategy.get("n_steps", 100),
        "phase1_spec":     f"{phase1_spec:.4f}",
        "phase2_spec":     f"{phase2_spec:.4f}",
        "log_specificity": f"{final_spec:.4f}",
        "T_B_ratio":       f"{T_B_ratio:.3f}",
        "log_gap":         f"{log_gap:.4f}",
        "T":               f"{final_T:.4f}",
        "B":               f"{final_B:.4f}",
        "n_bright":        "",
        "max_OT":          "",
        "status":          status,
        "hypothesis":      strategy.get("hypothesis", ""),
    }

    RESULTS_TSV.parent.mkdir(parents=True, exist_ok=True)
    write_header = not RESULTS_TSV.exists()
    with open(RESULTS_TSV, "a", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(row.keys()), delimiter="\t",
                                extrasaction="ignore")
        if write_header:
            writer.writeheader()
        writer.writerow(row)


def _update_best_fasta(run_id: str, seq: str, log_spec: float,
                       T: float, B: float, objective: str):
    """Overwrite BEST_FASTA if this run is better."""
    current_best = -float("inf")
    if BEST_FASTA.exists():
        for line in BEST_FASTA.read_text().splitlines():
            if line.startswith(">") and "log_specificity=" in line:
                try:
                    current_best = float(line.split("log_specificity=")[1].split()[0])
                except (IndexError, ValueError):
                    pass
    if log_spec > current_best:
        header = (f">{run_id} log_specificity={log_spec:.4f} "
                  f"T={T:.3f} B={B:.3f} objective={objective}")
        BEST_FASTA.write_text(f"{header}\n{seq}\n")
        print(f"[v6] New best saved to {BEST_FASTA}  spec={log_spec:.4f}", file=sys.stderr)


# ── Argument parsing ──────────────────────────────────────────────────────────

def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--strategy",  type=Path, required=True)
    p.add_argument("--run-id",    required=True)
    p.add_argument("--work-dir",  type=Path, default=None)
    p.add_argument("--dry-run",   action="store_true")
    return p.parse_args()


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    args = parse_args()

    # Override work-dir globals
    if args.work_dir is not None:
        work_dir = args.work_dir.resolve()
        work_dir.mkdir(parents=True, exist_ok=True)
        globals()["AUTO_DESIGN_DIR"] = work_dir
        globals()["RESULTS_TSV"]     = work_dir / "results.tsv"
        globals()["BEST_FASTA"]      = work_dir / "best_sequence.fasta"

    strategy = json.loads(args.strategy.read_text())
    run_id   = args.run_id

    run_dir = Path(f"/hpc/projects/data.science/yangjoon.kim/github_repos/"
                   f"agenticCRE-auto-design/results/auto-design/experiments/{run_id}")
    run_dir.mkdir(parents=True, exist_ok=True)

    # Save strategy copy
    (run_dir / "strategy_v6.json").write_text(json.dumps(strategy, indent=2))

    # ── V6 parameters ─────────────────────────────────────────────────────────
    phase1_steps    = strategy.get("phase1_steps",     50)
    phase2_steps    = strategy.get("phase2_steps",     50)
    plateau_window  = strategy.get("plateau_window",   15)
    plateau_thr     = strategy.get("plateau_threshold", 0.02)
    inject_genes    = strategy.get("inject_genes",     ["pax2a", "fgf8a", "gbx2"])
    inject_n_win    = strategy.get("inject_n_windows",  5)
    inject_n_cand   = strategy.get("inject_n_candidates", 80)
    default_chk     = [[20, 0.05], [40, 0.15]]
    early_stop      = strategy.get("early_stop_checkpoints", default_chk)

    # ── Resolve start sequence ────────────────────────────────────────────────
    print(f"\n[v6] ===== V6 Experiment {run_id} =====", file=sys.stderr)
    start_ref, start_seq = _resolve_start(strategy)
    print(f"[v6] Start: {strategy['start_type']}  ref={start_ref}  "
          f"seq={start_seq[:30]}...", file=sys.stderr)

    if args.dry_run:
        print("[v6] DRY RUN — skipping ISM", file=sys.stderr)
        _log_result(run_id, strategy, start_ref, 0.0, 0.0, 0.0, 0.0, "dry_run")
        return

    # ── Phase 1 ──────────────────────────────────────────────────────────────
    traj_p1, status_p1, best_p1 = _run_phase(
        run_id, phase=1,
        start_seq=start_seq,
        strategy=strategy,
        n_steps=phase1_steps,
        run_dir=run_dir,
        plateau_window=plateau_window,
        plateau_threshold=plateau_thr,
        early_stop_checkpoints=early_stop,
    )

    p1_state = _read_trajectory_last(traj_p1) or {}
    p1_spec  = p1_state.get("log_specificity", 0.0)
    p1_T     = p1_state.get("T", 0.0)
    p1_B     = p1_state.get("B", 0.0)

    # ── Motif injection ───────────────────────────────────────────────────────
    inject_seq, inject_spec = _run_motif_injection(
        base_seq=best_p1 or start_seq,
        traj_phase1=traj_p1,
        inject_genes=inject_genes,
        n_windows=inject_n_win,
        n_candidates=inject_n_cand,
        run_dir=run_dir,
    )

    print(f"[v6] Injection: spec={inject_spec:.4f}  "
          f"(Phase 1 best: {p1_spec:.4f}  "
          f"Δ={inject_spec - p1_spec:+.4f})", file=sys.stderr)

    # ── Phase 2 (from injected sequence if better, else from Phase 1 best) ───
    phase2_start = inject_seq if inject_seq else (best_p1 or start_seq)
    print(f"[v6] Phase 2 starting from "
          f"{'injection' if inject_seq and inject_spec > p1_spec else 'Phase 1 best'}",
          file=sys.stderr)

    traj_p2, status_p2, best_p2 = _run_phase(
        run_id, phase=2,
        start_seq=phase2_start,
        strategy=strategy,
        n_steps=phase2_steps,
        run_dir=run_dir,
        plateau_window=plateau_window,
        plateau_threshold=plateau_thr,
        early_stop_checkpoints=early_stop,
    )

    p2_state = _read_trajectory_last(traj_p2) or {}
    p2_spec  = p2_state.get("log_specificity", 0.0)
    p2_T     = p2_state.get("T", 0.0)
    p2_B     = p2_state.get("B", 0.0)

    # ── Final result ──────────────────────────────────────────────────────────
    if p2_spec >= p1_spec:
        final_spec = p2_spec
        final_T    = p2_T
        final_B    = p2_B
        final_seq  = best_p2 or phase2_start
        final_status = status_p2
    else:
        final_spec = p1_spec
        final_T    = p1_T
        final_B    = p1_B
        final_seq  = best_p1 or start_seq
        final_status = status_p1

    print(f"\n[v6] ===== Result =====", file=sys.stderr)
    print(f"[v6]   Phase 1 spec:    {p1_spec:.4f}", file=sys.stderr)
    print(f"[v6]   Injection spec:  {inject_spec:.4f}", file=sys.stderr)
    print(f"[v6]   Phase 2 spec:    {p2_spec:.4f}", file=sys.stderr)
    print(f"[v6]   FINAL spec:      {final_spec:.4f}  T={final_T:.4f}  B={final_B:.4f}",
          file=sys.stderr)

    _log_result(run_id, strategy, start_ref, p1_spec, p2_spec,
                final_T, final_B, final_status)
    _update_best_fasta(run_id, final_seq, final_spec, final_T, final_B,
                       strategy.get("objective_mode", "simple"))


if __name__ == "__main__":
    main()
