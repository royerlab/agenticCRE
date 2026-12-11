#!/usr/bin/env python3
"""Pareto scatter: parts-list candidate peaks vs ISM-optimized baselines (MHB @ 16hpf).

Extends the prior `_archive/scripts-2026-05/peak_seeds/01B_peak_seeds_vs_ism_pareto.py` comparison
but replaces the (deprecated) ATAC peak-seeds category with the V3 parts-list
peaks and pulls forward-pass predictions from
`results/peaks-parts-list/{tissue}/decima_validation.csv` instead of running
decima_predict live.

Does NOT overwrite any existing figures — writes to
`results/peaks-parts-list/{tissue}/figures/`.

Usage:
    python scripts/peaks_parts_list/07_pareto_parts_list_vs_ism.py \\
        --tissue midbrain_hindbrain_boundary

Required inputs (produced by the earlier pipeline steps):
  - results/peaks-parts-list/{tissue}/decima_validation.csv (from 03)
  - results/peaks-parts-list/{tissue}/seeds.json (from 02; used for gene labels)
  - $AGENTICCRE_SEED_EXPLORATION_ROOT/results/seed-exploration-log-gap-{celltype}/
    (ISM baselines; --exploration-root overrides the root). The repository does
    not ship these trajectories: results/ is gitignored.
"""

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


# ISM seed-exploration baselines may live in a sibling worktree. This is the
# worktree/repo ROOT; the code below appends "results/seed-exploration-...".
# Override with $AGENTICCRE_SEED_EXPLORATION_ROOT; defaults to this repo root.
_REPO_ROOT = Path(os.environ.get("AGENTICCRE_REPO_ROOT", Path(__file__).resolve().parents[2]))
SEED_EXPLORATION_ROOT = Path(
    os.environ.get("AGENTICCRE_SEED_EXPLORATION_ROOT", _REPO_ROOT)
)

# V3 celltype → directory-name slug used by seed-exploration
CELLTYPE_TO_EXPLORATION_DIR = {
    "midbrain hindbrain boundary": "midbrain_hindbrain_boundary",
    "adaxial cell": "adaxial_cell",
    "notochord": "notochord",
    "hematopoietic": "hematopoietic",
    "optic cup": "optic_cup",
}

EPSILON = 0.01
COLORS = {
    "random": "#888888",
    "endogenous": "#2ca02c",
    "parts_list": "#d62728",  # red — distinct from dodgerblue ATAC diamonds in the old plot
}
MARKERS_FINAL = {"random": "o", "endogenous": "^"}


def load_config(config_path: str | None) -> dict:
    if config_path is None:
        script_dir = Path(__file__).resolve().parent
        repo_root = script_dir.parent.parent
        config_path = repo_root / "configs" / "celltype_mapping_parts_list_to_decima.yaml"
    with open(config_path) as f:
        return yaml.safe_load(f)


def load_seed_exploration(base_dir: Path) -> dict:
    """Load random_* and endogenous_* trajectory.csv files from a seed-exploration run."""
    results: dict[str, pd.DataFrame] = {}
    if not base_dir.exists():
        print(f"WARN: {base_dir} does not exist", file=sys.stderr)
        return results
    for cond_dir in sorted(base_dir.iterdir()):
        if not cond_dir.is_dir():
            continue
        traj_path = cond_dir / "trajectory.csv"
        if not traj_path.exists():
            continue
        df = pd.read_csv(traj_path)
        name = cond_dir.name
        if name.startswith("random_"):
            df["seed_type"] = "random"
        elif name.startswith("endogenous_"):
            df["seed_type"] = "endogenous"
        else:
            continue
        df["condition"] = name
        results[name] = df
    return results


def compute_log_gap(target_mean, bg_mean, eps: float = EPSILON):
    return np.log(target_mean + eps) - np.log(bg_mean + eps)


def plot_pareto(df_parts: pd.DataFrame, trajectories: dict, celltype_label: str,
                ax, highlight_peak_id: str | None = None) -> None:
    legend_added = {f"{k}_{s}": False for k in ("random", "endogenous") for s in ("traj", "final")}

    for name, df in trajectories.items():
        seed_type = df.iloc[0]["seed_type"]
        target = df["target_mean"].values
        bg = df["background_mean"].values
        lg = compute_log_gap(target, bg)
        color = COLORS[seed_type]

        traj_label = f"{seed_type.capitalize()} ISM trajectory" if not legend_added[f"{seed_type}_traj"] else None
        ax.plot(target, lg, color=color, alpha=0.25, linewidth=1.2, label=traj_label, zorder=2)
        legend_added[f"{seed_type}_traj"] = True

        # Round-0 start point
        ax.scatter(target[0], lg[0], s=25, c=color, marker="s", alpha=0.4, zorder=3)

        # Final point
        final_label = f"{seed_type.capitalize()} ISM final (r{len(df)-1})" if not legend_added[f"{seed_type}_final"] else None
        ax.scatter(target[-1], lg[-1], s=80, c=color,
                   marker=MARKERS_FINAL[seed_type], edgecolors="black", linewidths=0.5,
                   zorder=5, label=final_label)
        legend_added[f"{seed_type}_final"] = True

        if seed_type == "endogenous":
            gene = name.replace("endogenous_", "")
            ax.annotate(gene, (target[-1], lg[-1]),
                        textcoords="offset points", xytext=(5, 5), fontsize=6,
                        color=color, alpha=0.8)

    # Parts-list peaks (red diamonds)
    ax.scatter(df_parts["decima_target_mean"], df_parts["decima_log_gap"],
               s=90, c=COLORS["parts_list"], marker="D", edgecolors="black", linewidths=0.7,
               zorder=7, label=f"Parts-list peaks (no ISM, n={len(df_parts)})")

    # Annotate top 3 by log_gap
    df_sorted = df_parts.sort_values("decima_log_gap", ascending=False)
    for _, row in df_sorted.head(3).iterrows():
        gene = row.get("nearest_gene", "") or row.get("linked_gene", "") or ""
        if isinstance(gene, float) and np.isnan(gene):
            gene = ""
        if not gene or gene == "nan":
            gene = str(row["peak_id"])[:18]
        ax.annotate(f"{gene}\n({row['decima_log_gap']:.2f})",
                    (row["decima_target_mean"], row["decima_log_gap"]),
                    textcoords="offset points", xytext=(8, 5), fontsize=7,
                    color=COLORS["parts_list"], fontweight="bold")

    # Highlight a specific peak_id (user-requested)
    if highlight_peak_id and (df_parts["peak_id"] == highlight_peak_id).any():
        r = df_parts[df_parts["peak_id"] == highlight_peak_id].iloc[0]
        ax.scatter(r["decima_target_mean"], r["decima_log_gap"],
                   s=280, facecolors="none", edgecolors="black", linewidths=1.5, zorder=8,
                   label=f"Requested: {highlight_peak_id}")

    ax.set_xlabel("Target Mean Expression")
    ax.set_ylabel("Log-gap (ε=0.01)")
    ax.set_title(celltype_label)
    ax.legend(fontsize=7, loc="lower right")
    ax.axhline(0, color="gray", linestyle=":", alpha=0.3)
    ax.grid(True, alpha=0.2)


def main() -> int:
    parser = argparse.ArgumentParser(description="Pareto scatter for parts-list peaks vs ISM")
    parser.add_argument("--config", type=str, default=None)
    parser.add_argument("--tissue", type=str, default="midbrain_hindbrain_boundary")
    parser.add_argument("--input-dir", type=str, default=None)
    parser.add_argument("--output-dir", type=str, default=None,
                        help="Figure directory (default: results/peaks-parts-list/{tissue}/figures/)")
    parser.add_argument("--highlight", type=str, default="6-49647920-49648959",
                        help="Peak ID to circle on the plot; set empty to disable")
    parser.add_argument("--exploration-root", type=str, default=str(SEED_EXPLORATION_ROOT),
                        help="Root of agenticCRE-seed-exploration worktree")
    args = parser.parse_args()

    config = load_config(args.config)
    if args.tissue not in config["tissue_types"]:
        print(f"Unknown tissue '{args.tissue}'. Available: {list(config['tissue_types'].keys())}")
        return 1
    tissue_config = config["tissue_types"][args.tissue]
    celltype = tissue_config["decima_celltype"]

    script_dir = Path(__file__).resolve().parent
    repo_root = script_dir.parent.parent
    input_dir = Path(args.input_dir) if args.input_dir else repo_root / "results" / "peaks-parts-list"
    output_dir = Path(args.output_dir) if args.output_dir else input_dir / args.tissue / "figures"
    output_dir.mkdir(parents=True, exist_ok=True)

    # Parts-list candidates (with Decima log-gap)
    val_path = input_dir / args.tissue / "decima_validation.csv"
    if not val_path.exists():
        print(f"ERROR: {val_path} not found. Run 03_validate_seeds_decima.py first.",
              file=sys.stderr)
        return 2
    df_parts = pd.read_csv(val_path)
    print(f"Loaded {len(df_parts)} parts-list peaks with Decima predictions")

    # Annotate each row with gene if missing and seeds.json has it
    seeds_path = input_dir / args.tissue / "seeds.json"
    if seeds_path.exists():
        with open(seeds_path) as f:
            seeds_data = json.load(f)
        gene_lookup = {}
        for s in seeds_data["sequences"]:
            g = s.get("linked_gene") or s.get("nearest_gene") or s.get("associated_gene") or ""
            gene_lookup[str(s["peak_id"])] = g
        if "nearest_gene" not in df_parts.columns:
            df_parts["nearest_gene"] = df_parts["peak_id"].map(gene_lookup)

    # Seed-exploration trajectories
    exploration_root = Path(args.exploration_root)
    exp_slug = CELLTYPE_TO_EXPLORATION_DIR.get(celltype, args.tissue)
    traj_dir = exploration_root / "results" / f"seed-exploration-log-gap-{exp_slug}"
    trajectories = load_seed_exploration(traj_dir)
    print(f"Loaded {len(trajectories)} ISM trajectories from {traj_dir}")
    if not trajectories:
        print("WARN: no ISM trajectories found; the plot will show only parts-list peaks.")

    # Highlight check
    highlight = args.highlight.strip() or None
    if highlight:
        if (df_parts["peak_id"] == highlight).any():
            print(f"'{highlight}' is in the top {len(df_parts)}; will be circled on the plot.")
        else:
            print(f"WARN: '{highlight}' not in parts-list top {len(df_parts)} — skipping highlight.")
            highlight = None

    fig, ax = plt.subplots(figsize=(9, 6))
    plot_pareto(df_parts, trajectories, f"{tissue_config['tissue_label']} @ 16hpf — Parts-list vs ISM", ax,
                highlight_peak_id=highlight)

    fig.suptitle("V3 parts-list candidate peaks (no ISM) vs ISM-optimized sequences (100 rounds)",
                 fontsize=12, y=1.00)
    fig.tight_layout()

    png_path = output_dir / "pareto_parts_list_vs_ism.png"
    pdf_path = output_dir / "pareto_parts_list_vs_ism.pdf"
    fig.savefig(png_path, dpi=200, bbox_inches="tight")
    fig.savefig(pdf_path, bbox_inches="tight")
    plt.close(fig)
    print(f"Wrote {png_path}")
    print(f"Wrote {pdf_path}")

    # Quick summary printed to stdout
    print("\nParts-list peaks — Decima predictions:")
    cols = ["peak_id", "v3_zscore", "decima_log_gap",
            "decima_target_mean", "decima_background_mean", "nearest_gene"]
    present = [c for c in cols if c in df_parts.columns]
    ranked = df_parts.sort_values("decima_log_gap", ascending=False)[present]
    print(ranked.to_string(index=False))

    return 0


if __name__ == "__main__":
    sys.exit(main())
