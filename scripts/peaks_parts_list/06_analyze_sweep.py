#!/usr/bin/env python3
"""Aggregate a parts-list ISM sweep and produce per-tissue report.

Reads all condition_meta.json + optimization.csv files under
results/peaks-parts-list/{tissue}/ism_sweep/ and produces:

  - aggregate.csv : one row per condition, columns = metadata + trajectory summary
  - trajectories.png : per-arm median/max curves across rounds
  - final_boxplot.png : final log-gap distribution by arm
  - report.md : short summary with arm means, SDs, and the winning peak/gene

Usage:
    python scripts/peaks_parts_list/06_analyze_sweep.py --tissue muscle
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    _HAS_MPL = True
except ImportError:
    _HAS_MPL = False


ARM_ORDER = ["A", "B", "C"]
ARM_LABELS = {"A": "Random", "B": "Endogenous", "C": "Parts-list"}
ARM_COLORS = {"A": "#888888", "B": "#4477aa", "C": "#ee6677"}


def load_config(config_path: str = None) -> dict:
    if config_path is None:
        script_dir = Path(__file__).resolve().parent
        repo_root = script_dir.parent.parent
        config_path = repo_root / "configs" / "celltype_mapping_parts_list_to_decima.yaml"
    with open(config_path) as f:
        return yaml.safe_load(f)


def collect_rows(sweep_dir: Path) -> pd.DataFrame:
    rows = []
    for meta_path in sorted(sweep_dir.glob("*/condition_meta.json")):
        with open(meta_path) as f:
            meta = json.load(f)
        cond_dir = meta_path.parent
        traj_path = cond_dir / "optimization.csv"
        row = dict(meta)
        row["_condition_dir"] = str(cond_dir)
        if traj_path.exists():
            row["_traj_path"] = str(traj_path)
        rows.append(row)
    return pd.DataFrame(rows)


def plot_trajectories(df: pd.DataFrame, out_path: Path) -> None:
    if not _HAS_MPL or df.empty:
        return
    fig, ax = plt.subplots(figsize=(8, 5))
    for arm in ARM_ORDER:
        arm_rows = df[df["arm"] == arm]
        if arm_rows.empty:
            continue
        curves = []
        for _, row in arm_rows.iterrows():
            p = row.get("_traj_path")
            if not p:
                continue
            t = pd.read_csv(p)
            score_col = "Specificity" if "Specificity" in t.columns else "specificity"
            round_col = "Round" if "Round" in t.columns else "round"
            if score_col not in t.columns or round_col not in t.columns:
                continue
            best_so_far = t[score_col].cummax()
            curves.append(pd.Series(best_so_far.values, index=t[round_col].values))
        if not curves:
            continue
        aligned = pd.concat(curves, axis=1).sort_index().ffill()
        median = aligned.median(axis=1)
        q25 = aligned.quantile(0.25, axis=1)
        q75 = aligned.quantile(0.75, axis=1)
        ax.plot(median.index, median.values, label=ARM_LABELS[arm],
                color=ARM_COLORS[arm], linewidth=2)
        ax.fill_between(median.index, q25.values, q75.values,
                        color=ARM_COLORS[arm], alpha=0.15)

    ax.set_xlabel("ISM round")
    ax.set_ylabel("Log-gap (best so far)")
    ax.set_title("Trajectory comparison by arm")
    ax.legend()
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def plot_final_box(df: pd.DataFrame, out_path: Path) -> None:
    if not _HAS_MPL or df.empty:
        return
    fig, ax = plt.subplots(figsize=(6, 5))
    data = []
    labels = []
    colors = []
    for arm in ARM_ORDER:
        s = df[df["arm"] == arm]["best_score"].dropna()
        if s.empty:
            continue
        data.append(s.values)
        labels.append(f"{ARM_LABELS[arm]}\nn={len(s)}")
        colors.append(ARM_COLORS[arm])
    bp = ax.boxplot(data, labels=labels, patch_artist=True, showfliers=False)
    for patch, c in zip(bp["boxes"], colors):
        patch.set_facecolor(c)
        patch.set_alpha(0.6)
    # Overlay individual points
    for i, vals in enumerate(data):
        x = np.random.normal(i + 1, 0.05, size=len(vals))
        ax.scatter(x, vals, color=colors[i], alpha=0.9, s=24, edgecolor="black", linewidth=0.4)
    ax.set_ylabel("Final log-gap")
    ax.set_title("Final log-gap by arm")
    ax.grid(True, axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def write_report(tissue: str, tissue_config: dict, df: pd.DataFrame,
                 out_path: Path) -> None:
    lines = [f"# Parts-list ISM sweep: {tissue}", ""]
    lines.append(f"- Decima celltype: **{tissue_config['decima_celltype']}**")
    lines.append(f"- Timepoint: {tissue_config['decima_timepoint']}")
    lines.append(f"- Conditions: {len(df)}")
    lines.append("")
    lines.append("## Final log-gap by arm")
    lines.append("")
    lines.append("| Arm | Label | n | mean | std | min | max |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for arm in ARM_ORDER:
        s = df[df["arm"] == arm]["best_score"].dropna()
        if s.empty:
            continue
        lines.append(f"| {arm} | {ARM_LABELS[arm]} | {len(s)} | "
                     f"{s.mean():.3f} | {s.std():.3f} | {s.min():.3f} | {s.max():.3f} |")
    lines.append("")

    # Per-condition table
    keep_cols = ["condition", "arm", "seed_type", "start_score", "best_score",
                 "improvement", "num_iterations", "peak_id", "gene", "random_seed",
                 "v3_zscore", "window_mode"]
    present = [c for c in keep_cols if c in df.columns]
    if present:
        lines.append("## Conditions (sorted by best_score)")
        lines.append("")
        ordered = df.sort_values("best_score", ascending=False)[present]
        lines.append(ordered.to_markdown(index=False, floatfmt=".3f"))
        lines.append("")

    # Winner
    if "best_score" in df.columns and df["best_score"].notna().any():
        winner = df.sort_values("best_score", ascending=False).iloc[0]
        lines.append("## Winner")
        lines.append("")
        lines.append(f"- Condition: `{winner['condition']}` (arm {winner['arm']})")
        lines.append(f"- Best score: **{winner['best_score']:.3f}** "
                     f"(start: {winner.get('start_score', float('nan')):.3f})")
        if "peak_id" in winner and isinstance(winner["peak_id"], str):
            lines.append(f"- Peak: {winner['peak_id']}  "
                         f"(V3 z-score: {winner.get('v3_zscore', float('nan')):.2f})")
        if "gene" in winner and isinstance(winner["gene"], str):
            lines.append(f"- Gene: {winner['gene']}")
        lines.append("")

    out_path.write_text("\n".join(lines))


def main() -> int:
    parser = argparse.ArgumentParser(description="Aggregate a parts-list ISM sweep")
    parser.add_argument("--config", type=str, default=None)
    parser.add_argument("--tissue", type=str, required=True)
    parser.add_argument("--input-dir", type=str, default=None)
    args = parser.parse_args()

    config = load_config(args.config)
    if args.tissue not in config["tissue_types"]:
        print(f"Unknown tissue '{args.tissue}'. Available: {list(config['tissue_types'].keys())}")
        return 1
    tissue_config = config["tissue_types"][args.tissue]

    script_dir = Path(__file__).resolve().parent
    repo_root = script_dir.parent.parent
    input_dir = Path(args.input_dir) if args.input_dir else repo_root / "results" / "peaks-parts-list"

    sweep_dir = input_dir / args.tissue / "ism_sweep"
    if not sweep_dir.exists():
        print(f"No sweep directory at {sweep_dir}")
        return 1

    df = collect_rows(sweep_dir)
    if df.empty:
        print(f"No condition_meta.json files found under {sweep_dir}")
        return 1

    agg_path = sweep_dir / "aggregate.csv"
    df.drop(columns=[c for c in df.columns if c.startswith("_")],
            errors="ignore").to_csv(agg_path, index=False)
    print(f"Wrote {agg_path}  (n={len(df)})")

    if _HAS_MPL:
        plot_trajectories(df, sweep_dir / "trajectories.png")
        plot_final_box(df, sweep_dir / "final_boxplot.png")
        print(f"Wrote figures to {sweep_dir}")

    write_report(args.tissue, tissue_config, df, sweep_dir / "report.md")
    print(f"Wrote {sweep_dir / 'report.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
