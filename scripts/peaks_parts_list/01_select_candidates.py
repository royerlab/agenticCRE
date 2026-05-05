#!/usr/bin/env python3
"""Select candidate peaks from the V3 parts list for a target tissue.

Reads V3_all_celltypes_top200_peaks_with_motifs.csv, filters to a single
v3_celltype (plus an optional alternate), applies peak-type and motif-support
filters, ranks by V3_zscore, and writes the top-N rows to
results/peaks-parts-list/{tissue}/candidates.csv.

Usage:
    # All tissues from config
    python scripts/peaks_parts_list/01_select_candidates.py

    # Single tissue
    python scripts/peaks_parts_list/01_select_candidates.py --tissue midbrain_hindbrain_boundary

    # Ablation: ignore motif_support flag
    python scripts/peaks_parts_list/01_select_candidates.py --tissue muscle --no-motif-filter
"""

import argparse
import sys
from pathlib import Path

import pandas as pd
import yaml


def load_config(config_path: str = None) -> dict:
    if config_path is None:
        script_dir = Path(__file__).resolve().parent
        repo_root = script_dir.parent.parent
        config_path = repo_root / "configs" / "celltype_mapping_parts_list_to_decima.yaml"
    with open(config_path) as f:
        return yaml.safe_load(f)


def select_for_tissue(
    tissue_name: str,
    tissue_config: dict,
    parts_list_df: pd.DataFrame,
    filter_config: dict,
    output_dir: Path,
    require_motif: bool,
    include_alt: bool,
) -> pd.DataFrame:
    """Pick top candidate peaks for one tissue and write candidates.csv."""
    v3_celltype = tissue_config["v3_celltype"]
    alt = tissue_config.get("v3_celltype_alt")

    targets = {v3_celltype}
    if include_alt and alt:
        targets.add(alt)

    df = parts_list_df[parts_list_df["celltype"].isin(targets)].copy()
    print(f"\n=== {tissue_name} ({tissue_config['tissue_label']}) ===")
    print(f"  V3 celltypes queried: {sorted(targets)}")
    print(f"  Rows before filters: {len(df)}")

    # Record reason for drops
    reasons = []
    exclude_types = set(filter_config.get("exclude_peak_types", []))

    kept = df.copy()
    if exclude_types:
        mask = ~kept["peak_type"].isin(exclude_types)
        dropped = kept[~mask]
        for _, r in dropped.iterrows():
            reasons.append((r["peak_id"], f"peak_type={r['peak_type']}"))
        kept = kept[mask]
        print(f"  After peak_type filter ({sorted(exclude_types)} excluded): {len(kept)}")

    if require_motif:
        mask = kept["has_motif_support"].astype(bool)
        dropped = kept[~mask]
        for _, r in dropped.iterrows():
            reasons.append((r["peak_id"], "has_motif_support=False"))
        kept = kept[mask]
        print(f"  After has_motif_support=True filter: {len(kept)}")

    kept = kept.sort_values("V3_zscore", ascending=False).reset_index(drop=True)

    top_n = int(filter_config.get("top_n", 20))
    kept = kept.head(top_n).copy()
    kept["filter_reason"] = "kept"
    kept["selection_rank"] = range(1, len(kept) + 1)
    print(f"  Top-{top_n} kept: {len(kept)}")
    if len(kept):
        print(f"  V3_zscore range: [{kept['V3_zscore'].min():.2f}, {kept['V3_zscore'].max():.2f}]")

    out_dir = output_dir / tissue_name
    out_dir.mkdir(parents=True, exist_ok=True)
    candidates_path = out_dir / "candidates.csv"
    kept.to_csv(candidates_path, index=False)
    print(f"  Wrote {candidates_path}")

    if reasons:
        drops_path = out_dir / "candidates_dropped.csv"
        pd.DataFrame(reasons, columns=["peak_id", "reason"]).to_csv(drops_path, index=False)

    return kept


def main() -> int:
    parser = argparse.ArgumentParser(description="Select candidate peaks from V3 parts list")
    parser.add_argument("--config", type=str, default=None)
    parser.add_argument("--tissue", type=str, default=None)
    parser.add_argument("--output-dir", type=str, default=None)
    parser.add_argument("--no-motif-filter", action="store_true",
                        help="Disable has_motif_support filter (ablation)")
    parser.add_argument("--include-alt-celltype", action="store_true",
                        help="Also pull peaks from v3_celltype_alt (union)")
    args = parser.parse_args()

    config = load_config(args.config)

    script_dir = Path(__file__).resolve().parent
    repo_root = script_dir.parent.parent
    output_dir = Path(args.output_dir) if args.output_dir else repo_root / "results" / "peaks-parts-list"

    pl_cfg = config["parts_list"]
    csv_path = Path(pl_cfg["base_path"]) / pl_cfg["peaks_with_motifs"]
    if not csv_path.exists():
        print(f"ERROR: parts list CSV not found: {csv_path}", file=sys.stderr)
        return 2
    print(f"Loading {csv_path}")
    parts_list_df = pd.read_csv(csv_path)
    print(f"  Total rows: {len(parts_list_df)}, celltypes: {parts_list_df['celltype'].nunique()}")

    tissues = config["tissue_types"]
    if args.tissue:
        if args.tissue not in tissues:
            print(f"Unknown tissue '{args.tissue}'. Available: {list(tissues.keys())}")
            return 1
        tissues = {args.tissue: tissues[args.tissue]}

    require_motif = not args.no_motif_filter
    if config.get("candidate_filter", {}).get("require_motif_support") is False:
        require_motif = False

    total = 0
    for name, tcfg in tissues.items():
        df = select_for_tissue(
            name, tcfg, parts_list_df,
            config.get("candidate_filter", {}),
            output_dir, require_motif, args.include_alt_celltype,
        )
        total += len(df)

    print(f"\nDone. {total} candidate peaks selected across {len(tissues)} tissue(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
