#!/usr/bin/env python3
"""
motif_inject.py — Motif-injection candidate scoring for AutoDesign V6.

Given a base sequence and donor genes (MHB markers), generates candidate
sequences by replacing 12bp windows in the base sequence with windows from
known MHB gene TSS regions, then scores each with DanioDecima.

The key insight: ISM optimizes one base at a time and can never insert a
functional TF binding motif (which requires 8-12 simultaneous changes).
Motif injection makes multi-base replacements that ISM cannot discover
greedily, providing an escape route from local optima.

Usage (standalone):
    python motif_inject.py \\
        --sequence ATCG...  \\
        --donor-genes pax2a fgf8a gbx2 \\
        --trajectory path/to/trajectory.csv \\
        --celltype "midbrain hindbrain boundary" \\
        --output candidates.json

Returns JSON with top candidates sorted by log_specificity.
"""
import argparse
import csv
import json
import sys
from pathlib import Path


# ── Injection parameters ──────────────────────────────────────────────────────

WINDOW_SIZE    = 12    # bp window to replace in base sequence
WINDOWS_PER_GENE = 5  # number of windows to extract per donor gene
TRY_EVERY_N    = 15   # try injection every N positions (stride)


# ── TSS lookup (shared with run_experiment.py) ────────────────────────────────

def _get_frozen_positions(trajectory_csv: Path, seq_len: int = 200) -> list[int]:
    """Return positions NOT edited in the trajectory (ISM never touched them)."""
    edited = set()
    try:
        with open(trajectory_csv, newline="") as fh:
            reader = csv.DictReader(fh)
            for row in reader:
                pos = row.get("position") or row.get("Position")
                if pos is not None:
                    try:
                        edited.add(int(pos))
                    except ValueError:
                        pass
    except (FileNotFoundError, OSError):
        pass
    return [p for p in range(0, seq_len - WINDOW_SIZE, TRY_EVERY_N) if p not in edited]


def _get_tss_windows(gene_name: str, window_size: int = WINDOW_SIZE,
                     n_windows: int = WINDOWS_PER_GENE) -> list[str]:
    """Extract windows from the TSS of a donor gene using the same
    infrastructure as run_experiment.py.
    """
    sys.path.insert(0, str(Path(__file__).parent))
    from run_experiment import _lookup_gene_tss
    try:
        tss_seq = _lookup_gene_tss(gene_name, 200)
    except Exception as e:
        print(f"[motif_inject] WARNING: could not fetch TSS for {gene_name}: {e}",
              file=sys.stderr)
        return []
    # Slide a window across the TSS, pick evenly-spaced windows
    step = max(1, (len(tss_seq) - window_size) // max(n_windows - 1, 1))
    windows = []
    for i in range(0, len(tss_seq) - window_size + 1, step):
        w = tss_seq[i : i + window_size]
        if len(w) == window_size and "N" not in w:
            windows.append(w)
        if len(windows) >= n_windows:
            break
    return windows


# ── DanioDecima scoring ───────────────────────────────────────────────────────

def _build_scorer(celltype: str, timepoint: str):
    """Build a scoring function that returns (T, B, log_specificity) for a sequence."""
    from agenticcre.sdk.tools.decima_tools import get_tools_instance, decima_filter_tasks

    tools = get_tools_instance()
    filter_result = decima_filter_tasks(celltype, timepoint)
    target_idx = filter_result["target_indices"]
    background_idx = filter_result["background_indices"]

    import numpy as np
    from agenticcre.construct import get_fp_sequence
    cargo = get_fp_sequence("EBFP")

    def score(seq: str) -> dict:
        preds = tools.predict_activity(element_sequence=seq, cargo_seq=cargo)
        T = float(np.mean(preds[target_idx]))
        B = float(np.mean(preds[background_idx]))
        return {"T": T, "B": B, "log_specificity": T - B}

    return score


# ── Main injection logic ──────────────────────────────────────────────────────

def score_injection_candidates(
    base_seq: str,
    donor_genes: list[str],
    trajectory_csv: Path | None,
    celltype: str,
    timepoint: str,
    window_size: int = WINDOW_SIZE,
    n_windows: int = WINDOWS_PER_GENE,
    try_every_n: int = TRY_EVERY_N,
    max_candidates: int = 100,
) -> list[dict]:
    """
    Generate and score motif-injected candidate sequences.

    Args:
        base_seq:       Current best sequence (200bp)
        donor_genes:    MHB marker genes to extract windows from
        trajectory_csv: Phase 1 trajectory to find frozen positions
        celltype:       Target cell type for DanioDecima
        timepoint:      Developmental timepoint
        window_size:    Length of window to replace (bp)
        n_windows:      Windows to extract per donor gene
        try_every_n:    Stride for positions to try (smaller = more candidates)
        max_candidates: Cap on total candidates scored

    Returns:
        List of dicts (sorted by log_specificity desc):
          {"sequence", "position", "donor_gene", "window", "T", "B", "log_specificity"}
    """
    seq_len = len(base_seq)

    # ── Determine which positions to try ──────────────────────────────────────
    if trajectory_csv and trajectory_csv.exists():
        positions = _get_frozen_positions(trajectory_csv, seq_len)
        print(f"[motif_inject] {len(positions)} frozen positions from trajectory", file=sys.stderr)
    else:
        positions = list(range(0, seq_len - window_size, try_every_n))
        print(f"[motif_inject] No trajectory; trying {len(positions)} positions (stride={try_every_n})",
              file=sys.stderr)

    # ── Collect motif windows from donor genes ─────────────────────────────────
    motifs: list[tuple[str, str]] = []  # (gene_name, window_seq)
    for gene in donor_genes:
        windows = _get_tss_windows(gene, window_size, n_windows)
        print(f"[motif_inject] {gene}: {len(windows)} windows extracted", file=sys.stderr)
        for w in windows:
            motifs.append((gene, w))

    if not motifs:
        print("[motif_inject] ERROR: no motif windows available", file=sys.stderr)
        return []

    # ── Build candidate list (capped) ─────────────────────────────────────────
    all_pairs = [(pos, gene, win) for pos in positions for gene, win in motifs]
    if len(all_pairs) > max_candidates:
        # Subsample: spread positions evenly, keep all motifs
        import random
        random.seed(42)
        all_pairs = random.sample(all_pairs, max_candidates)

    print(f"[motif_inject] Scoring {len(all_pairs)} candidates "
          f"({len(positions)} positions × {len(motifs)} windows, capped at {max_candidates})",
          file=sys.stderr)

    # ── Score with DanioDecima ─────────────────────────────────────────────────
    scorer = _build_scorer(celltype, timepoint)

    base_scores = scorer(base_seq)
    print(f"[motif_inject] Base sequence: T={base_scores['T']:.4f}  "
          f"B={base_scores['B']:.4f}  spec={base_scores['log_specificity']:.4f}",
          file=sys.stderr)

    candidates = []
    for i, (pos, gene, win) in enumerate(all_pairs):
        if pos + window_size > seq_len:
            continue
        candidate_seq = base_seq[:pos] + win + base_seq[pos + window_size:]
        if len(candidate_seq) != seq_len:
            continue
        scores = scorer(candidate_seq)
        entry = {
            "sequence":        candidate_seq,
            "position":        pos,
            "donor_gene":      gene,
            "window":          win,
            **scores,
            "delta_spec":      scores["log_specificity"] - base_scores["log_specificity"],
        }
        candidates.append(entry)
        if (i + 1) % 10 == 0 or (i + 1) == len(all_pairs):
            best_so_far = max(c["log_specificity"] for c in candidates)
            print(f"[motif_inject]   {i+1}/{len(all_pairs)} scored  "
                  f"best_spec={best_so_far:.4f}  "
                  f"[{gene}@{pos}] spec={scores['log_specificity']:.4f}  "
                  f"Δ={entry['delta_spec']:+.4f}",
                  file=sys.stderr)

    candidates.sort(key=lambda x: x["log_specificity"], reverse=True)
    print(f"\n[motif_inject] Top candidate: "
          f"{candidates[0]['donor_gene']}@{candidates[0]['position']}  "
          f"spec={candidates[0]['log_specificity']:.4f}  "
          f"Δ={candidates[0]['delta_spec']:+.4f}",
          file=sys.stderr)
    return candidates


# ── CLI entry point ───────────────────────────────────────────────────────────

def main():
    p = argparse.ArgumentParser(description="Score motif-injected candidates with DanioDecima")
    p.add_argument("--sequence",     required=True, help="Base 200bp sequence")
    p.add_argument("--donor-genes",  nargs="+", default=["pax2a", "fgf8a", "gbx2"],
                   help="MHB marker genes to extract motif windows from")
    p.add_argument("--trajectory",   type=Path, default=None,
                   help="Phase 1 trajectory CSV (to identify frozen positions)")
    p.add_argument("--celltype",     default="midbrain hindbrain boundary")
    p.add_argument("--timepoint",    default="16hpf")
    p.add_argument("--window-size",  type=int, default=WINDOW_SIZE)
    p.add_argument("--n-windows",    type=int, default=WINDOWS_PER_GENE)
    p.add_argument("--max-candidates", type=int, default=100)
    p.add_argument("--output",       type=Path, default=None,
                   help="Write JSON output here (default: stdout)")
    p.add_argument("--top-n",        type=int, default=5,
                   help="Number of top candidates to include in output")
    args = p.parse_args()

    candidates = score_injection_candidates(
        base_seq=args.sequence,
        donor_genes=args.donor_genes,
        trajectory_csv=args.trajectory,
        celltype=args.celltype,
        timepoint=args.timepoint,
        window_size=args.window_size,
        n_windows=args.n_windows,
        max_candidates=args.max_candidates,
    )

    top = candidates[: args.top_n]
    output = {
        "base_log_specificity": None,
        "n_candidates_scored":  len(candidates),
        "top_candidates": [
            {k: v for k, v in c.items() if k != "sequence"} | {"sequence_prefix": c["sequence"][:40]}
            for c in top
        ],
        "best_sequence": top[0]["sequence"] if top else args.sequence,
        "best_log_specificity": top[0]["log_specificity"] if top else None,
        "best_delta_spec":      top[0]["delta_spec"] if top else 0.0,
    }

    out_str = json.dumps(output, indent=2)
    if args.output:
        args.output.write_text(out_str)
        print(f"[motif_inject] Results written to {args.output}", file=sys.stderr)
    else:
        print(out_str)


if __name__ == "__main__":
    main()
