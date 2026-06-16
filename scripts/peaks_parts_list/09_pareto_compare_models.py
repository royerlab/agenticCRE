#!/usr/bin/env python3
"""Side-by-side Pareto: parts-list peaks vs ISM-optimized seeds, Zebrahub | DanioCell.

Reads predictions from:
  - results/peaks-parts-list/{tissue}/decima_validation_zebrahub.csv
  - results/peaks-parts-list/{tissue}/decima_validation_daniocell.csv

ISM trajectories from (paths overridable via env vars; see below):
  - Zebrahub: $AGENTICCRE_SEED_EXPLORATION_DIR/seed-exploration-log-gap-{slug}/
              (random_seed*, endogenous_*)
  - DanioCell: $AGENTICCRE_DANIOCELL_EXPLORATION_DIR/seed_exploration_mhb/
               (seed_*, endogenous_*)

Saves the figure to results/peaks-parts-list/{tissue}/figures/
without overwriting the existing single-panel zebrahub plot.

Usage:
    python scripts/peaks_parts_list/09_pareto_compare_models.py \\
        --tissue midbrain_hindbrain_boundary
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import yaml

EPSILON = 0.01

# ISM trajectory dirs (per model). These often live in sibling worktrees /
# scratch. Each base has a tissue slug appended below; override via env var.
_REPO_ROOT = Path(os.environ.get("AGENTICCRE_REPO_ROOT", Path(__file__).resolve().parents[2]))
ZEBRAHUB_EXPLORATION_BASE = Path(
    os.environ.get("AGENTICCRE_SEED_EXPLORATION_DIR", _REPO_ROOT / "results")
)
DANIOCELL_EXPLORATION_BASE = Path(
    os.environ.get(
        "AGENTICCRE_DANIOCELL_EXPLORATION_DIR",
        _REPO_ROOT / "results" / "ISM-design-daniocell",
    )
)

# tissue → directory slug mapping per model
ZEBRAHUB_DIR_SLUG = {
    "midbrain_hindbrain_boundary": "seed-exploration-log-gap-midbrain_hindbrain_boundary",
}
DANIOCELL_DIR_SLUG = {
    "midbrain_hindbrain_boundary": "seed_exploration_mhb",
}

COLORS = {
    "random": "#888888",
    "endogenous": "#2ca02c",
    "parts_list": "#d62728",
}
MARKERS_FINAL = {"random": "o", "endogenous": "^"}


def load_config(config_path: str | None = None) -> dict:
    if config_path is None:
        script_dir = Path(__file__).resolve().parent
        repo_root = script_dir.parent.parent
        config_path = repo_root / "configs" / "celltype_mapping_parts_list_to_decima.yaml"
    with open(config_path) as f:
        return yaml.safe_load(f)


def load_seed_exploration(base_dir: Path) -> dict:
    """Load all trajectory.csv files; classify by directory name prefix."""
    results: dict[str, pd.DataFrame] = {}
    if not base_dir.exists():
        return results
    for cond_dir in sorted(base_dir.iterdir()):
        if not cond_dir.is_dir():
            continue
        traj_path = cond_dir / "trajectory.csv"
        if not traj_path.exists():
            continue
        df = pd.read_csv(traj_path)
        name = cond_dir.name
        if re.match(r"^(random_seed|seed_)\d+", name):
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


def plot_panel(ax, df_parts: pd.DataFrame, trajectories: dict, title: str,
               highlight_peak_id: str | None = None) -> None:
    """One panel: ISM trajectories + parts-list peaks; same code path as 07."""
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

        ax.scatter(target[0], lg[0], s=25, c=color, marker="s", alpha=0.4, zorder=3)
        final_label = f"{seed_type.capitalize()} ISM final" if not legend_added[f"{seed_type}_final"] else None
        ax.scatter(target[-1], lg[-1], s=80, c=color,
                   marker=MARKERS_FINAL[seed_type], edgecolors="black", linewidths=0.5,
                   zorder=5, label=final_label)
        legend_added[f"{seed_type}_final"] = True
        if seed_type == "endogenous":
            gene = name.replace("endogenous_", "")
            ax.annotate(gene, (target[-1], lg[-1]),
                        textcoords="offset points", xytext=(5, 5), fontsize=6,
                        color=color, alpha=0.8)

    ax.scatter(df_parts["decima_target_mean"], df_parts["decima_log_gap"],
               s=90, c=COLORS["parts_list"], marker="D", edgecolors="black", linewidths=0.7,
               zorder=7, label=f"Parts-list peaks (no ISM, n={len(df_parts)})")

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

    if highlight_peak_id and (df_parts["peak_id"] == highlight_peak_id).any():
        r = df_parts[df_parts["peak_id"] == highlight_peak_id].iloc[0]
        ax.scatter(r["decima_target_mean"], r["decima_log_gap"],
                   s=280, facecolors="none", edgecolors="black", linewidths=1.5, zorder=8,
                   label=f"Requested: {highlight_peak_id}")

    ax.set_xlabel("Target Mean Expression")
    ax.set_ylabel("Log-gap (ε=0.01)")
    ax.set_title(title)
    ax.legend(fontsize=7, loc="lower right")
    ax.axhline(0, color="gray", linestyle=":", alpha=0.3)
    ax.grid(True, alpha=0.2)


def main() -> int:
    parser = argparse.ArgumentParser(description="2-panel Pareto: Zebrahub vs DanioCell")
    parser.add_argument("--config", type=str, default=None)
    parser.add_argument("--tissue", type=str, default="midbrain_hindbrain_boundary")
    parser.add_argument("--input-dir", type=str, default=None)
    parser.add_argument("--output-dir", type=str, default=None)
    parser.add_argument("--highlight", type=str, default="6-49647920-49648959")
    args = parser.parse_args()

    config = load_config(args.config)
    if args.tissue not in config["tissue_types"]:
        print(f"Unknown tissue '{args.tissue}'.")
        return 1
    tissue_config = config["tissue_types"][args.tissue]

    script_dir = Path(__file__).resolve().parent
    repo_root = script_dir.parent.parent
    input_dir = Path(args.input_dir) if args.input_dir else repo_root / "results" / "peaks-parts-list"
    output_dir = Path(args.output_dir) if args.output_dir else input_dir / args.tissue / "figures"
    output_dir.mkdir(parents=True, exist_ok=True)

    z_csv = input_dir / args.tissue / "decima_validation_zebrahub.csv"
    d_csv = input_dir / args.tissue / "decima_validation_daniocell.csv"
    for p in (z_csv, d_csv):
        if not p.exists():
            print(f"ERROR: {p} missing. Run 03_validate_seeds_decima.py for both versions.",
                  file=sys.stderr)
            return 2

    df_zebrahub = pd.read_csv(z_csv)
    df_daniocell = pd.read_csv(d_csv)
    print(f"Zebrahub: {len(df_zebrahub)} peaks, log_gap range "
          f"[{df_zebrahub['decima_log_gap'].min():.3f}, {df_zebrahub['decima_log_gap'].max():.3f}]")
    print(f"DanioCell: {len(df_daniocell)} peaks, log_gap range "
          f"[{df_daniocell['decima_log_gap'].min():.3f}, {df_daniocell['decima_log_gap'].max():.3f}]")

    # Backfill nearest_gene if missing
    seeds_path = input_dir / args.tissue / "seeds.json"
    if seeds_path.exists():
        with open(seeds_path) as f:
            seeds_data = json.load(f)
        gene_lookup = {str(s["peak_id"]):
                       (s.get("linked_gene") or s.get("nearest_gene") or s.get("associated_gene") or "")
                       for s in seeds_data["sequences"]}
        for df_ in (df_zebrahub, df_daniocell):
            if "nearest_gene" not in df_.columns or df_["nearest_gene"].isna().all():
                df_["nearest_gene"] = df_["peak_id"].map(gene_lookup)

    z_traj_dir = ZEBRAHUB_EXPLORATION_BASE / ZEBRAHUB_DIR_SLUG.get(args.tissue, "")
    d_traj_dir = DANIOCELL_EXPLORATION_BASE / DANIOCELL_DIR_SLUG.get(args.tissue, "")
    z_traj = load_seed_exploration(z_traj_dir)
    d_traj = load_seed_exploration(d_traj_dir)
    print(f"Zebrahub trajectories ({z_traj_dir}): {len(z_traj)}")
    print(f"DanioCell trajectories ({d_traj_dir}): {len(d_traj)}")

    highlight = args.highlight.strip() or None

    fig, axes = plt.subplots(1, 2, figsize=(15, 6.2), constrained_layout=True)
    plot_panel(axes[0], df_zebrahub, z_traj,
               f"{tissue_config['tissue_label']} — Zebrahub Decima @ "
               f"{tissue_config['decima_timepoint']}",
               highlight_peak_id=highlight)
    plot_panel(axes[1], df_daniocell, d_traj,
               f"{tissue_config['tissue_label']} — DanioCell Decima @ "
               f"{tissue_config['daniocell_timepoint']}",
               highlight_peak_id=highlight)
    fig.suptitle("V3 parts-list peaks (no ISM) vs ISM-optimized sequences (100 rounds): "
                 "Zebrahub vs DanioCell models",
                 fontsize=12)
    png_path = output_dir / "pareto_parts_list_zebrahub_vs_daniocell.png"
    pdf_path = output_dir / "pareto_parts_list_zebrahub_vs_daniocell.pdf"
    fig.savefig(png_path, dpi=200, bbox_inches="tight")
    fig.savefig(pdf_path, bbox_inches="tight")
    plt.close(fig)
    print(f"Wrote {png_path}")
    print(f"Wrote {pdf_path}")

    # Side-by-side summary table
    summary = pd.DataFrame({
        "peak_id": df_zebrahub["peak_id"],
        "v3_zscore": df_zebrahub["v3_zscore"],
        "zebrahub_log_gap": df_zebrahub["decima_log_gap"],
        "zebrahub_target": df_zebrahub["decima_target_mean"],
        "daniocell_log_gap": df_daniocell.set_index("peak_id").loc[df_zebrahub["peak_id"], "decima_log_gap"].values,
        "daniocell_target": df_daniocell.set_index("peak_id").loc[df_zebrahub["peak_id"], "decima_target_mean"].values,
        "nearest_gene": df_zebrahub.get("nearest_gene", pd.Series([""] * len(df_zebrahub))),
    }).sort_values("zebrahub_log_gap", ascending=False)
    out_csv = output_dir.parent / "decima_validation_zebrahub_vs_daniocell.csv"
    summary.to_csv(out_csv, index=False)
    print(f"\nWrote side-by-side: {out_csv}")
    print(summary.to_string(index=False, float_format=lambda v: f"{v:.3f}"))

    return 0


if __name__ == "__main__":
    sys.exit(main())
