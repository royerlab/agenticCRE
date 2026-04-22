#!/usr/bin/env python3
"""
phase1_worker.py — Phase 1 screening worker for AutoDesign V9.

Runs a single ISM optimization from a seed (random or endogenous).
Called by parallel_screen.sh as a SLURM array task.

Usage:
    python phase1_worker.py --seeds seeds.json --index 5 --output-dir results/phase1

Each worker:
1. Reads seed entry from seeds.json at the given array index
2. Runs ISM (100 steps, log_gap ε=0.1) via run_strategy.py
3. Saves trajectory CSV + summary JSON to output-dir/seed_<id>/
"""

import argparse
import csv
import json
import math
import sys
import time
from datetime import datetime
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent
REPO_ROOT = SCRIPT_DIR.parent.parent


def extract_endogenous_tss(gene_name: str, seq_len: int = 200) -> str:
    """Extract TSS-centered sequence for an endogenous gene.

    Reuses the same GTF + samtools logic as run_experiment.py.
    """
    import gzip
    import subprocess

    GENOME_FASTA = Path(
        "/hpc/reference/sequencing_alignment/alignment_references"
        "/zebrafish_genome_GRCz11/fasta/genome.fa"
    )
    GTF_GZ = Path(
        "/hpc/reference/sequencing_alignment/alignment_references"
        "/zebrafish_genome_GRCz11/genes/genes.gtf.gz"
    )

    chrom = strand = tss_pos = None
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
                chrom = fields[0]
                start = int(fields[3])
                end = int(fields[4])
                strand = fields[6]
                tss_pos = start if strand == "+" else end
                break

    if chrom is None:
        raise ValueError(f"Gene '{gene_name}' not found in GTF")

    half = seq_len // 2
    reg_start = max(1, tss_pos - half)
    reg_end = reg_start + seq_len - 1
    region = f"{chrom}:{reg_start}-{reg_end}"

    result = subprocess.run(
        ["samtools", "faidx", str(GENOME_FASTA), region],
        capture_output=True, text=True, check=True,
    )
    lines = result.stdout.strip().split("\n")
    seq = "".join(lines[1:]).upper().replace("N", "A")

    if strand == "-":
        comp = str.maketrans("ACGTacgt", "TGCAtgca")
        seq = seq.translate(comp)[::-1]

    if len(seq) != seq_len:
        raise ValueError(f"Expected {seq_len}bp but got {len(seq)}bp for {region}")

    return seq


def run_phase1_screen(seed_entry: dict, output_dir: Path,
                      n_steps: int = 100, objective: str = "log_gap",
                      epsilon: float = 0.1, optimizer: str = "ism") -> dict:
    """Run Phase 1 screening for a single seed.

    Args:
        seed_entry: Dict with keys {id, sequence, source, gene?}
        output_dir: Directory for this seed's output
        n_steps: ISM steps (default: 100)
        objective: Objective mode (default: log_gap)
        epsilon: Ratio epsilon (default: 0.1)
        optimizer: Optimizer to use (default: ism)

    Returns:
        Summary dict with final metrics.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / "trajectory.csv"

    # Resolve start sequence
    seed_id = seed_entry["id"]
    source = seed_entry["source"]

    if source == "endogenous":
        gene = seed_entry.get("gene", seed_id)
        print(f"[phase1] Extracting TSS for gene={gene}", flush=True)
        start_seq = extract_endogenous_tss(gene)
        start_ref = gene
    elif seed_entry.get("sequence"):
        start_seq = seed_entry["sequence"]
        start_ref = seed_id
    else:
        raise ValueError(f"Seed {seed_id} has no sequence and is not endogenous")

    print(f"[phase1] Seed: {seed_id} ({source})", flush=True)
    print(f"[phase1] Sequence: {start_seq[:40]}... ({len(start_seq)}bp)", flush=True)
    print(f"[phase1] Optimizer: {optimizer}, Objective: {objective} ε={epsilon}", flush=True)
    print(f"[phase1] Steps: {n_steps}", flush=True)

    # Build config for run_strategy.py
    config = {
        "start_sequence": start_seq,
        "n_steps": n_steps,
        "objective": objective,
        "ratio_epsilon": epsilon,
        "optimizer": optimizer,
    }

    # Import and run
    sys.path.insert(0, str(SCRIPT_DIR))
    from run_strategy import run_optimization

    celltype = "midbrain hindbrain boundary"  # DanioDecima celltype name for MHB
    timepoint = "16hpf"
    seq_len = len(start_seq)

    start_time = time.time()
    traj_path = run_optimization(config, celltype, timepoint, seq_len, output_dir)
    elapsed = time.time() - start_time

    # Score the result
    best_T, best_B, best_logspec = 0.0, 0.0, -999.0
    best_seq = start_seq
    best_round = 0
    with open(traj_path, newline="") as fh:
        for row in csv.DictReader(fh):
            T = float(row.get("target_mean", 0))
            B = float(row.get("background_mean", 0))
            logspec = T - B
            if logspec > best_logspec:
                best_logspec = logspec
                best_T = T
                best_B = B
                best_seq = row.get("sequence", "")
                best_round = row.get("round", 0)

    # Count total rounds
    n_rounds = int(best_round)
    with open(traj_path, newline="") as fh:
        n_rounds = sum(1 for _ in csv.DictReader(fh))

    summary = {
        "seed_id": seed_id,
        "source": source,
        "gene": seed_entry.get("gene", ""),
        "optimizer": optimizer,
        "objective": objective,
        "epsilon": epsilon,
        "n_steps": n_steps,
        "n_rounds": n_rounds,
        "log_specificity": round(best_logspec, 4),
        "T": round(best_T, 4),
        "B": round(best_B, 4),
        "best_round": int(best_round),
        "best_sequence": best_seq,
        "elapsed_seconds": round(elapsed, 1),
        "trajectory_csv": str(traj_path),
        "timestamp": datetime.now().isoformat(),
    }

    # Save summary
    summary_path = output_dir / "summary.json"
    with open(summary_path, "w") as f:
        json.dump(summary, f, indent=2)
    print(f"[phase1] Done: log_spec={best_logspec:.4f} T={best_T:.4f} "
          f"({n_rounds} rounds, {elapsed:.0f}s)", flush=True)

    return summary


def main():
    parser = argparse.ArgumentParser(description="Phase 1 screening worker")
    parser.add_argument("--seeds", required=True,
                       help="Path to seeds JSON file")
    parser.add_argument("--index", type=int, required=True,
                       help="Array index (0-based) into seeds file")
    parser.add_argument("--output-dir", required=True,
                       help="Base output directory for phase 1 results")
    parser.add_argument("--n-steps", type=int, default=100,
                       help="ISM steps per seed (default: 100)")
    parser.add_argument("--objective", default="log_gap",
                       help="Objective mode (default: log_gap)")
    parser.add_argument("--epsilon", type=float, default=0.1,
                       help="Ratio epsilon (default: 0.1)")
    parser.add_argument("--optimizer", default="ism",
                       choices=["ism", "sa", "stochastic_hc"],
                       help="Optimizer (default: ism)")
    args = parser.parse_args()

    # Load seeds
    with open(args.seeds) as f:
        seeds = json.load(f)

    if args.index >= len(seeds):
        print(f"ERROR: index {args.index} >= len(seeds) {len(seeds)}", file=sys.stderr)
        sys.exit(1)

    seed_entry = seeds[args.index]
    seed_id = seed_entry["id"]
    seed_dir = Path(args.output_dir) / seed_id

    summary = run_phase1_screen(
        seed_entry, seed_dir,
        n_steps=args.n_steps,
        objective=args.objective,
        epsilon=args.epsilon,
        optimizer=args.optimizer,
    )

    # Print TSV line for easy aggregation
    print(f"PHASE1_RESULT\t{summary['seed_id']}\t{summary['source']}\t"
          f"{summary['log_specificity']}\t{summary['T']}\t{summary['B']}\t"
          f"{summary['n_rounds']}\t{summary['elapsed_seconds']}")


if __name__ == "__main__":
    main()
