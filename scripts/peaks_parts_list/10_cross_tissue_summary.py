#!/usr/bin/env python3
"""Aggregate decima_validation_*.csv across multiple tissues and both models.

For every tissue dir under results/peaks-parts-list/ that contains both
decima_validation_zebrahub.csv and decima_validation_daniocell.csv, this
collates per-peak rows and emits:

  - summary_cross_tissue.csv         : one row per (tissue, model) with
                                       mean / std / range / Spearman(V3, log-gap)
  - all_peaks_cross_tissue.csv       : tall table, one row per (peak, model)
  - figures/cross_tissue_logap_box.png   : boxplot, log-gap distribution per
                                            (tissue × model)
  - figures/cross_tissue_v3_vs_decima.png : scatter V3 z-score → Decima log-gap,
                                             one panel per model, colored by tissue

Usage:
    python scripts/peaks_parts_list/10_cross_tissue_summary.py
    python scripts/peaks_parts_list/10_cross_tissue_summary.py \\
        --tissues midbrain_hindbrain_boundary epidermis neural_crest
"""

import argparse
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import yaml
from scipy import stats


VERSIONS = ("zebrahub", "daniocell")
MODEL_COLOR = {"zebrahub": "#1f77b4", "daniocell": "#d62728"}


def load_config(config_path: str | None = None) -> dict:
    if config_path is None:
        script_dir = Path(__file__).resolve().parent
        repo_root = script_dir.parent.parent
        config_path = repo_root / "configs" / "celltype_mapping_parts_list_to_decima.yaml"
    with open(config_path) as f:
        return yaml.safe_load(f)


def collect_tissue_data(input_dir: Path, tissue: str, tissue_config: dict) -> list[pd.DataFrame]:
    """Return up to two DataFrames (zebrahub, daniocell) for one tissue."""
    out = []
    for v in VERSIONS:
        path = input_dir / tissue / f"decima_validation_{v}.csv"
        if not path.exists():
            continue
        df = pd.read_csv(path)
        df["tissue"] = tissue
        df["tissue_label"] = tissue_config.get("tissue_label", tissue)
        df["model"] = v
        out.append(df)
    return out


def summarize(df: pd.DataFrame) -> dict:
    rho, pv = stats.spearmanr(df["v3_zscore"], df["decima_log_gap"])
    return {
        "n": len(df),
        "logap_mean": float(df["decima_log_gap"].mean()),
        "logap_std": float(df["decima_log_gap"].std()),
        "logap_min": float(df["decima_log_gap"].min()),
        "logap_max": float(df["decima_log_gap"].max()),
        "n_positive": int((df["decima_log_gap"] > 0).sum()),
        "v3_zscore_mean": float(df["v3_zscore"].mean()),
        "v3_zscore_min": float(df["v3_zscore"].min()),
        "v3_zscore_max": float(df["v3_zscore"].max()),
        "spearman_rho": float(rho),
        "spearman_p": float(pv),
    }


def plot_box(all_peaks: pd.DataFrame, tissues_ordered: list[str],
             tissue_labels: dict, out_path: Path) -> None:
    fig, ax = plt.subplots(figsize=(max(8, 1.2 * len(tissues_ordered)), 5.5))
    width = 0.36
    offsets = {"zebrahub": -width / 2, "daniocell": +width / 2}
    xs = np.arange(len(tissues_ordered))

    for v in VERSIONS:
        positions = []
        data = []
        for i, t in enumerate(tissues_ordered):
            sub = all_peaks[(all_peaks["tissue"] == t) & (all_peaks["model"] == v)]
            if sub.empty:
                continue
            positions.append(i + offsets[v])
            data.append(sub["decima_log_gap"].values)
        if not data:
            continue
        bp = ax.boxplot(
            data, positions=positions, widths=width, patch_artist=True,
            medianprops={"color": "black", "linewidth": 1.5},
            flierprops={"marker": "o", "markersize": 3, "alpha": 0.6},
        )
        for box in bp["boxes"]:
            box.set_facecolor(MODEL_COLOR[v])
            box.set_alpha(0.55)
        # Strip-plot dots
        for pos, vec in zip(positions, data):
            jitter = np.random.normal(pos, 0.04, size=len(vec))
            ax.scatter(jitter, vec, s=14, color=MODEL_COLOR[v],
                       edgecolor="black", linewidth=0.3, alpha=0.85, zorder=3)

    ax.axhline(0, color="black", linestyle=":", alpha=0.45)
    ax.set_xticks(xs)
    ax.set_xticklabels([tissue_labels.get(t, t) for t in tissues_ordered],
                       rotation=20, ha="right")
    ax.set_ylabel("Decima log-gap (ε=0.01)")
    ax.set_title("Parts-list peaks — Decima log-gap across tissues, two model checkpoints")

    handles = [plt.Rectangle((0, 0), 1, 1, fc=MODEL_COLOR[v], alpha=0.55) for v in VERSIONS]
    ax.legend(handles, [v.capitalize() for v in VERSIONS], loc="lower right")
    ax.grid(True, axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(out_path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def plot_v3_vs_decima(all_peaks: pd.DataFrame, tissues_ordered: list[str],
                      tissue_labels: dict, out_path: Path) -> None:
    cmap = plt.get_cmap("tab10")
    color_for = {t: cmap(i % 10) for i, t in enumerate(tissues_ordered)}

    fig, axes = plt.subplots(1, 2, figsize=(13, 5.5), sharey=False)
    for ax, v in zip(axes, VERSIONS):
        sub = all_peaks[all_peaks["model"] == v]
        for t in tissues_ordered:
            tsub = sub[sub["tissue"] == t]
            if tsub.empty:
                continue
            ax.scatter(tsub["v3_zscore"], tsub["decima_log_gap"],
                       s=42, color=color_for[t], alpha=0.85,
                       edgecolor="black", linewidth=0.4,
                       label=tissue_labels.get(t, t))
        ax.axhline(0, color="black", linestyle=":", alpha=0.4)
        rho, pv = stats.spearmanr(sub["v3_zscore"], sub["decima_log_gap"])
        ax.set_title(f"{v.capitalize()} (pooled ρ={rho:.2f}, p={pv:.1e})")
        ax.set_xlabel("V3 z-score")
        ax.set_ylabel("Decima log-gap (ε=0.01)")
        ax.grid(True, alpha=0.25)
        ax.legend(fontsize=7, loc="best")

    fig.suptitle("V3 z-score vs Decima log-gap across tissues", fontsize=12)
    fig.tight_layout()
    fig.savefig(out_path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def main() -> int:
    parser = argparse.ArgumentParser(description="Cross-tissue Decima validation summary")
    parser.add_argument("--config", type=str, default=None)
    parser.add_argument("--tissues", nargs="*", default=None,
                        help="Restrict to these tissue keys (default: every tissue with both CSVs)")
    parser.add_argument("--input-dir", type=str, default=None)
    parser.add_argument("--output-dir", type=str, default=None)
    args = parser.parse_args()

    config = load_config(args.config)
    script_dir = Path(__file__).resolve().parent
    repo_root = script_dir.parent.parent
    input_dir = Path(args.input_dir) if args.input_dir else repo_root / "results" / "peaks-parts-list"
    output_dir = Path(args.output_dir) if args.output_dir else input_dir
    fig_dir = output_dir / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)

    if args.tissues is None:
        tissues = list(config["tissue_types"].keys())
    else:
        tissues = args.tissues

    all_rows: list[pd.DataFrame] = []
    summary_rows: list[dict] = []
    tissue_labels = {t: config["tissue_types"][t].get("tissue_label", t)
                     for t in tissues if t in config["tissue_types"]}

    keep_tissues = []
    for t in tissues:
        tcfg = config["tissue_types"].get(t)
        if tcfg is None:
            print(f"WARN: tissue '{t}' not in config; skipping")
            continue
        rows = collect_tissue_data(input_dir, t, tcfg)
        if len(rows) < 2:
            print(f"WARN: '{t}' missing one or both validation CSVs; "
                  f"have {len(rows)}/2; skipping")
            continue
        keep_tissues.append(t)
        for df in rows:
            all_rows.append(df)
            summary_rows.append({
                "tissue": t,
                "tissue_label": tcfg["tissue_label"],
                "model": df["model"].iloc[0],
                "decima_celltype":
                    tcfg["decima_celltype"] if df["model"].iloc[0] == "zebrahub"
                    else tcfg["daniocell_celltype"],
                "timepoint":
                    tcfg["decima_timepoint"] if df["model"].iloc[0] == "zebrahub"
                    else tcfg["daniocell_timepoint"],
                **summarize(df),
            })

    if not all_rows:
        print("No tissue with both CSVs found.", file=sys.stderr)
        return 1

    all_peaks = pd.concat(all_rows, ignore_index=True)
    summary = pd.DataFrame(summary_rows).sort_values(
        ["tissue", "model"]).reset_index(drop=True)

    # Save tables
    all_peaks_path = output_dir / "all_peaks_cross_tissue.csv"
    summary_path = output_dir / "summary_cross_tissue.csv"
    all_peaks.to_csv(all_peaks_path, index=False)
    summary.to_csv(summary_path, index=False)
    print(f"Wrote {summary_path}")
    print(f"Wrote {all_peaks_path}")

    # Pretty print summary
    cols = ["tissue_label", "model", "decima_celltype", "timepoint",
            "n", "logap_mean", "logap_std", "logap_min", "logap_max",
            "n_positive", "spearman_rho", "spearman_p"]
    print("\n" + summary[cols].to_string(
        index=False, float_format=lambda v: f"{v:.3f}"))

    # Order tissues by mean Zebrahub log-gap descending so figure reads left-to-right
    z_means = (summary[summary["model"] == "zebrahub"]
               .set_index("tissue")["logap_mean"])
    keep_tissues_ordered = sorted(keep_tissues, key=lambda t: -z_means.get(t, 0))

    box_path = fig_dir / "cross_tissue_logap_box.png"
    scatter_path = fig_dir / "cross_tissue_v3_vs_decima.png"
    plot_box(all_peaks, keep_tissues_ordered, tissue_labels, box_path)
    plot_v3_vs_decima(all_peaks, keep_tissues_ordered, tissue_labels, scatter_path)
    print(f"Wrote {box_path}")
    print(f"Wrote {scatter_path}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
