#!/usr/bin/env python3
"""Compute per-peak log-gap across all timepoint bins from a saved prediction array.

Reads
  - results/peaks-parts-list/{tissue}/decima_predictions_{version}.npy   (n_peaks × n_tasks)
  - results/peaks-parts-list/{tissue}/decima_tasks_{version}.csv         (one row per task)
  - results/peaks-parts-list/{tissue}/decima_predictions_{version}.peak_order.txt

For each (timepoint × target celltype) bin in the task table:
  target_idx     = tasks where cell_type == target_celltype  AND timepoint == t
  background_idx = tasks where cell_type != target_celltype  AND timepoint == t
  log_gap[i,t]   = log(mean(preds[i, target_idx]) + ε) - log(mean(preds[i, background_idx]) + ε)

Saves:
  - results/peaks-parts-list/{tissue}/decima_logap_by_timepoint_{version}.csv
    (columns: peak_id, timepoint, n_target_tasks, n_background_tasks,
              target_mean, background_mean, log_gap)

Plus a quick figure: per-peak log-gap line plot across timepoints.

Usage:
  python scripts/peaks_parts_list/08_logap_by_timepoint.py \\
      --tissue midbrain_hindbrain_boundary --decima-version daniocell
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


EPSILON = 0.01


def load_config(config_path: str | None = None) -> dict:
    if config_path is None:
        script_dir = Path(__file__).resolve().parent
        repo_root = script_dir.parent.parent
        config_path = repo_root / "configs" / "celltype_mapping_parts_list_to_decima.yaml"
    with open(config_path) as f:
        return yaml.safe_load(f)


def resolve_celltype(tissue_config: dict, decima_version: str) -> str:
    if decima_version == "zebrahub":
        return tissue_config["decima_celltype"]
    if decima_version == "daniocell":
        return tissue_config["daniocell_celltype"]
    raise ValueError(f"Unknown decima version '{decima_version}'")


def _ordered_unique(values) -> list[str]:
    """Sort timepoints in a stable, mostly-numeric way ('14-21 hpf' < '24-34 hpf')."""
    def keyfn(s: str):
        # Pull leading integer
        digits = ""
        for ch in s:
            if ch.isdigit():
                digits += ch
            else:
                break
        return (int(digits) if digits else 0, s)
    return sorted(set(values), key=keyfn)


def main() -> int:
    parser = argparse.ArgumentParser(description="Per-peak log-gap across timepoints")
    parser.add_argument("--config", type=str, default=None)
    parser.add_argument("--tissue", type=str, required=True)
    parser.add_argument("--decima-version", type=str, default="daniocell",
                        choices=("zebrahub", "daniocell"))
    parser.add_argument("--input-dir", type=str, default=None)
    parser.add_argument("--output-dir", type=str, default=None)
    parser.add_argument("--celltype-col", type=str, default=None,
                        help="Override the celltype column name in tasks CSV "
                             "(default: zebrafish_anatomy_ontology_class_fine, fall back to cell_type)")
    args = parser.parse_args()

    config = load_config(args.config)
    if args.tissue not in config["tissue_types"]:
        print(f"Unknown tissue '{args.tissue}'.", file=sys.stderr)
        return 1
    tissue_config = config["tissue_types"][args.tissue]
    target_celltype = resolve_celltype(tissue_config, args.decima_version)

    script_dir = Path(__file__).resolve().parent
    repo_root = script_dir.parent.parent
    input_dir = Path(args.input_dir) if args.input_dir else repo_root / "results" / "peaks-parts-list"
    output_dir = Path(args.output_dir) if args.output_dir else input_dir

    tissue_dir = input_dir / args.tissue
    npy_path = tissue_dir / f"decima_predictions_{args.decima_version}.npy"
    tasks_path = tissue_dir / f"decima_tasks_{args.decima_version}.csv"
    order_path = tissue_dir / f"decima_predictions_{args.decima_version}.peak_order.txt"

    for p in (npy_path, tasks_path, order_path):
        if not p.exists():
            print(f"ERROR: {p} not found. Run 03_validate_seeds_decima.py first.",
                  file=sys.stderr)
            return 2

    predictions = np.load(npy_path)  # (n_peaks, n_tasks)
    tasks = pd.read_csv(tasks_path)
    peak_order = order_path.read_text().strip().splitlines()

    # Resolve celltype column (V1: cell_type, V2: zebrafish_anatomy_ontology_class_fine,
    # V3 daniocell: identity.super)
    celltype_col = args.celltype_col
    if celltype_col is None:
        for cand in ("zebrafish_anatomy_ontology_class_fine", "identity.super", "cell_type"):
            if cand in tasks.columns:
                celltype_col = cand
                break
        if celltype_col is None:
            print(f"ERROR: tasks CSV missing celltype column. "
                  f"Got: {list(tasks.columns)[:10]}...", file=sys.stderr)
            return 3

    # Timepoint column: 'timepoint' (Zebrahub) or 'stage.group' (DanioCell)
    timepoint_col = "timepoint" if "timepoint" in tasks.columns else \
                    ("stage.group" if "stage.group" in tasks.columns else None)
    if timepoint_col is None:
        print(f"ERROR: tasks CSV missing timepoint column. "
              f"Got: {list(tasks.columns)[:10]}...", file=sys.stderr)
        return 3
    # Strip whitespace (DanioCell stage.group has leading spaces)
    tasks[timepoint_col] = tasks[timepoint_col].astype(str).str.strip()

    print(f"predictions shape: {predictions.shape}")
    print(f"n peaks (from order file): {len(peak_order)}")
    print(f"n tasks: {len(tasks)}; celltype column: '{celltype_col}'")
    print(f"target celltype: '{target_celltype}'")

    timepoints = _ordered_unique(tasks[timepoint_col].astype(str).tolist())
    print(f"timepoints found: {timepoints}")

    is_target = tasks[celltype_col].astype(str) == target_celltype
    if not is_target.any():
        print(f"ERROR: no tasks match celltype '{target_celltype}' in column '{celltype_col}'",
              file=sys.stderr)
        # show top 10 alternatives by frequency
        sample = tasks[celltype_col].value_counts().head(15)
        print("Top 15 celltype values present:\n", sample.to_string(), file=sys.stderr)
        return 4

    rows = []
    for tp in timepoints:
        tp_mask = tasks[timepoint_col].astype(str) == tp
        target_idx = np.where(tp_mask & is_target)[0]
        bg_idx = np.where(tp_mask & ~is_target)[0]
        if len(target_idx) == 0 or len(bg_idx) == 0:
            continue
        for i, peak_id in enumerate(peak_order):
            tgt_mean = float(np.mean(predictions[i, target_idx]))
            bg_mean = float(np.mean(predictions[i, bg_idx]))
            log_gap = float(np.log(tgt_mean + EPSILON) - np.log(bg_mean + EPSILON))
            rows.append({
                "peak_id": peak_id,
                "timepoint": tp,
                "n_target_tasks": int(len(target_idx)),
                "n_background_tasks": int(len(bg_idx)),
                "target_mean": tgt_mean,
                "background_mean": bg_mean,
                "log_gap": log_gap,
            })

    df = pd.DataFrame(rows)
    out_dir = output_dir / args.tissue
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = out_dir / f"decima_logap_by_timepoint_{args.decima_version}.csv"
    df.to_csv(csv_path, index=False)
    print(f"Wrote {csv_path}  rows={len(df)}")

    # Quick line plot: one trace per peak across timepoints
    fig, ax = plt.subplots(figsize=(8, 5))
    timepoints_present = _ordered_unique(df["timepoint"].tolist())
    x_lookup = {tp: i for i, tp in enumerate(timepoints_present)}
    for peak_id, sub in df.groupby("peak_id"):
        sub = sub.sort_values("timepoint", key=lambda s: s.map(x_lookup))
        xs = sub["timepoint"].map(x_lookup)
        ax.plot(xs, sub["log_gap"], alpha=0.55, linewidth=1.0)
        # Mark endpoints
        ax.scatter(xs.iloc[-1], sub["log_gap"].iloc[-1], s=12, alpha=0.5)
    ax.axhline(0, color="black", linestyle=":", alpha=0.4)
    ax.set_xticks(list(x_lookup.values()))
    ax.set_xticklabels(timepoints_present, rotation=30, ha="right")
    ax.set_xlabel("Timepoint bin")
    ax.set_ylabel("Log-gap (ε=0.01)")
    ax.set_title(f"{tissue_config['tissue_label']} @ '{target_celltype}' — log-gap per peak across timepoints "
                 f"({args.decima_version})")
    ax.grid(True, alpha=0.25)
    fig.tight_layout()
    fig_dir = out_dir / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    fig_path = fig_dir / f"logap_by_timepoint_{args.decima_version}.png"
    fig.savefig(fig_path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print(f"Wrote {fig_path}")

    # Summary table
    summary = (df.groupby("timepoint")["log_gap"]
                 .agg(["mean", "std", "min", "max", "count"])
                 .reset_index())
    summary["timepoint_order"] = summary["timepoint"].map(x_lookup)
    summary = summary.sort_values("timepoint_order").drop(columns="timepoint_order")
    print("\nLog-gap summary by timepoint:")
    print(summary.to_string(index=False, float_format=lambda v: f"{v:.3f}"))

    return 0


if __name__ == "__main__":
    sys.exit(main())
