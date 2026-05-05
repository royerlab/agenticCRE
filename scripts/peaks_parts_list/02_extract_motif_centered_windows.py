#!/usr/bin/env python3
"""Extract 200bp sequence windows from candidate peaks.

For each candidate peak produced by 01_select_candidates.py, extracts a fixed
200bp window from GRCz11 using one of two strategies:

  - motif_centered (default): slide a 200bp window across peak-local coords,
    pick the window maximising (enriched-TF hit count, then summed hit score).
    Falls back to peak midpoint if no enriched-TF hits are found.
  - peak_midpoint: window centered on (start+end)/2.  Matches scripts/peak_seeds.

Outputs results/peaks-parts-list/{tissue}/seeds.json with a schema compatible
with scripts/seed_exploration/02_evolve_with_start_sequence.py.

Usage:
    python scripts/peaks_parts_list/02_extract_motif_centered_windows.py --tissue muscle
    python scripts/peaks_parts_list/02_extract_motif_centered_windows.py \
        --tissue midbrain_hindbrain_boundary --window-strategy peak_midpoint
"""

import argparse
import json
import re
import sys
from pathlib import Path

import pandas as pd
import yaml

try:
    import pyfaidx
except ImportError:
    print("ERROR: pyfaidx required. Install with: pip install pyfaidx", file=sys.stderr)
    sys.exit(2)


TOP_TFS_RE = re.compile(r"([A-Za-z0-9._-]+)\((\d+)\)")


def load_config(config_path: str = None) -> dict:
    if config_path is None:
        script_dir = Path(__file__).resolve().parent
        repo_root = script_dir.parent.parent
        config_path = repo_root / "configs" / "celltype_mapping_parts_list_to_decima.yaml"
    with open(config_path) as f:
        return yaml.safe_load(f)


def parse_top_tfs(top_tfs_str) -> set:
    """Parse 'HXA9(4), PKNX1(3), ...' → {'HXA9', 'PKNX1', ...}."""
    if not isinstance(top_tfs_str, str) or not top_tfs_str.strip():
        return set()
    return {m.group(1).upper() for m in TOP_TFS_RE.finditer(top_tfs_str)}


def extract_from_genome(fasta: pyfaidx.Fasta, chrom: str, start: int, end: int,
                        element_length: int) -> str | None:
    """Extract element_length bp from FASTA, clamping to chrom bounds."""
    chrom_str = str(chrom)
    if chrom_str not in fasta:
        if f"chr{chrom_str}" in fasta:
            chrom_str = f"chr{chrom_str}"
        else:
            return None
    chrom_len = len(fasta[chrom_str])

    start = max(0, start)
    end = min(chrom_len, end)
    if end - start < element_length:
        # Shift window to maintain element_length
        if start == 0:
            end = min(element_length, chrom_len)
        elif end == chrom_len:
            start = max(0, chrom_len - element_length)

    seq = str(fasta[chrom_str][start:end]).upper()
    if len(seq) != element_length:
        return None
    return seq


def pick_motif_window(motif_rows: pd.DataFrame, peak_length: int,
                      element_length: int, enriched_tfs: set,
                      min_hits: int) -> tuple[int, int, int, float] | None:
    """Return (local_start, local_end, n_hits, sum_score) for best 200bp window.

    local coords are 0-based offsets from peak start; local_end is exclusive.
    Returns None if fewer than min_hits enriched-TF hits fall anywhere in the peak.
    """
    if motif_rows.empty:
        return None
    hits = motif_rows[motif_rows["tf"].str.upper().isin(enriched_tfs)].copy()
    if len(hits) < min_hits:
        return None

    hits["center"] = (hits["hit_start"].astype(int) + hits["hit_end"].astype(int)) // 2
    centers = hits["center"].to_numpy()
    scores = hits["score"].astype(float).to_numpy()

    half = element_length // 2
    # Candidate window starts: centered on each hit, then clamped to peak bounds
    best = None
    for c in centers:
        ws = max(0, min(peak_length - element_length, c - half))
        we = ws + element_length
        in_window = (centers >= ws) & (centers < we)
        n_hits = int(in_window.sum())
        sum_score = float(scores[in_window].sum())
        key = (n_hits, sum_score)
        if best is None or key > best[0]:
            best = (key, ws, we)
    if best is None:
        return None
    (n_hits, sum_score), ws, we = best
    if n_hits < min_hits:
        return None
    return ws, we, n_hits, sum_score


def process_tissue(tissue_name: str, tissue_config: dict, config: dict,
                   input_dir: Path, output_dir: Path,
                   motif_positions_df: pd.DataFrame,
                   fasta: pyfaidx.Fasta,
                   window_strategy: str) -> dict | None:
    filter_cfg = config.get("candidate_filter", {})
    element_length = int(filter_cfg.get("element_length", 200))
    min_hits = int(filter_cfg.get("min_enriched_hits", 3))

    print(f"\n=== {tissue_name} ({tissue_config['tissue_label']}) ===")

    candidates_path = input_dir / tissue_name / "candidates.csv"
    if not candidates_path.exists():
        print(f"  WARNING: {candidates_path} not found; run 01_select_candidates.py first.")
        return None

    candidates = pd.read_csv(candidates_path)
    print(f"  Loaded {len(candidates)} candidates")

    # Pre-group motif positions by peak_id for fast lookup
    mp_grouped = dict(list(motif_positions_df.groupby("peak_id")))

    seeds = []
    n_motif_centered = 0
    n_fallback_midpoint = 0
    n_skipped = 0

    for _, row in candidates.iterrows():
        peak_id = str(row["peak_id"])
        chrom = str(row["chrom"])
        peak_start = int(row["start"])
        peak_end = int(row["end"])
        peak_length = peak_end - peak_start
        enriched_tfs = parse_top_tfs(row.get("top_tfs", ""))

        window_mode_used = window_strategy
        local_window = None
        n_hits = 0
        sum_score = 0.0

        if window_strategy == "motif_centered":
            motif_rows = mp_grouped.get(peak_id, pd.DataFrame())
            pick = pick_motif_window(motif_rows, peak_length, element_length,
                                     enriched_tfs, min_hits)
            if pick is not None:
                ls, le, n_hits, sum_score = pick
                local_window = (ls, le)
            else:
                window_mode_used = "peak_midpoint_fallback"
                n_fallback_midpoint += 1

        if local_window is None:
            # peak_midpoint (explicit or fallback)
            center_local = peak_length // 2
            ls = max(0, center_local - element_length // 2)
            le = ls + element_length
            if le > peak_length:
                # Peak shorter than element_length; center the window on peak midpoint
                # in genomic space and let extract_from_genome clamp.
                ls = peak_length // 2 - element_length // 2
                le = ls + element_length
            local_window = (ls, le)
        else:
            n_motif_centered += 1

        # Convert peak-local coords to genomic coords (cast to native int for JSON)
        ls, le = int(local_window[0]), int(local_window[1])
        local_window = (ls, le)
        g_start = peak_start + ls
        g_end = peak_start + le

        seq = extract_from_genome(fasta, chrom, g_start, g_end, element_length)
        if seq is None:
            print(f"  WARNING: could not extract {element_length}bp for {peak_id} "
                  f"(chrom={chrom}, {g_start}-{g_end}); skipping")
            n_skipped += 1
            continue

        n_count = seq.count("N")
        if n_count > element_length * 0.1:
            print(f"  WARNING: {peak_id} has {n_count} Ns; skipping")
            n_skipped += 1
            continue
        if n_count > 0:
            import random as _r
            _r.seed(42)
            seq = "".join(_r.choice("ACGT") if b == "N" else b for b in seq)

        seeds.append({
            "peak_id": peak_id,
            "chrom": chrom,
            "peak_start": peak_start,
            "peak_end": peak_end,
            "peak_length": peak_length,
            "window_start_genomic": g_start,
            "window_end_genomic": g_end,
            "window_start_local": local_window[0],
            "window_end_local": local_window[1],
            "window_mode": window_mode_used,
            "sequence": seq,
            "v3_zscore": float(row["V3_zscore"]),
            "selection_rank": int(row.get("selection_rank", -1)),
            "peak_type": str(row.get("peak_type", "")),
            "linked_gene": str(row.get("linked_gene", "")) if not pd.isna(row.get("linked_gene", "")) else "",
            "nearest_gene": str(row.get("nearest_gene", "")) if not pd.isna(row.get("nearest_gene", "")) else "",
            "associated_gene": str(row.get("associated_gene", "")) if not pd.isna(row.get("associated_gene", "")) else "",
            "top_tfs": row.get("top_tfs", ""),
            "n_enriched_hits_in_window": int(n_hits),
            "sum_score_in_window": float(sum_score),
            "has_motif_support": bool(row.get("has_motif_support", False)),
        })

    print(f"  Extracted {len(seeds)} sequences "
          f"(motif_centered={n_motif_centered}, fallback_midpoint={n_fallback_midpoint}, "
          f"skipped={n_skipped})")

    out_dir = output_dir / tissue_name
    out_dir.mkdir(parents=True, exist_ok=True)

    json_data = {
        "tissue": tissue_name,
        "celltype": tissue_config["decima_celltype"],
        "v3_celltype": tissue_config["v3_celltype"],
        "timepoint": tissue_config["decima_timepoint"],
        "tissue_label": tissue_config["tissue_label"],
        "element_length": element_length,
        "window_strategy": window_strategy,
        "min_enriched_hits": min_hits,
        "genome_assembly": "GRCz11",
        "n_sequences": len(seeds),
        "sequences": seeds,
    }
    json_path = out_dir / "seeds.json"
    with open(json_path, "w") as f:
        json.dump(json_data, f, indent=2)
    print(f"  Wrote {json_path}")

    fasta_records = []
    for s in seeds:
        header = (f">{s['peak_id']} chrom={s['chrom']} "
                  f"window={s['window_start_genomic']}-{s['window_end_genomic']} "
                  f"mode={s['window_mode']} v3z={s['v3_zscore']:.2f} "
                  f"hits={s['n_enriched_hits_in_window']} gene={s['nearest_gene']}")
        fasta_records.append(header)
        fasta_records.append(s["sequence"])
    fasta_path = out_dir / "seeds.fasta"
    with open(fasta_path, "w") as f:
        f.write("\n".join(fasta_records) + "\n")
    print(f"  Wrote {fasta_path}")

    return json_data


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract motif-centered 200bp windows")
    parser.add_argument("--config", type=str, default=None)
    parser.add_argument("--tissue", type=str, default=None)
    parser.add_argument("--input-dir", type=str, default=None)
    parser.add_argument("--output-dir", type=str, default=None)
    parser.add_argument("--window-strategy", type=str, default=None,
                        choices=["motif_centered", "peak_midpoint"],
                        help="Override config value")
    args = parser.parse_args()

    config = load_config(args.config)

    script_dir = Path(__file__).resolve().parent
    repo_root = script_dir.parent.parent
    input_dir = Path(args.input_dir) if args.input_dir else repo_root / "results" / "peaks-parts-list"
    output_dir = Path(args.output_dir) if args.output_dir else input_dir

    window_strategy = args.window_strategy or config.get("candidate_filter", {}).get(
        "window_strategy", "motif_centered")

    # Motif positions — only needed for motif_centered mode, but loading is cheap.
    pl_cfg = config["parts_list"]
    mp_path = Path(pl_cfg["base_path"]) / pl_cfg["motif_positions"]
    print(f"Loading motif positions: {mp_path}")
    motif_positions_df = pd.read_csv(mp_path, usecols=["peak_id", "tf", "hit_start", "hit_end", "score"])
    print(f"  {len(motif_positions_df)} motif hits")

    fasta_path = config["genome"]["fasta"]
    fasta = pyfaidx.Fasta(fasta_path)

    tissues = config["tissue_types"]
    if args.tissue:
        if args.tissue not in tissues:
            print(f"Unknown tissue '{args.tissue}'. Available: {list(tissues.keys())}")
            return 1
        tissues = {args.tissue: tissues[args.tissue]}

    total = 0
    for name, tcfg in tissues.items():
        result = process_tissue(name, tcfg, config, input_dir, output_dir,
                                motif_positions_df, fasta, window_strategy)
        if result:
            total += result["n_sequences"]

    fasta.close()
    print(f"\nDone. {total} sequences extracted across {len(tissues)} tissue(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
