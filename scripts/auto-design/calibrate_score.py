#!/usr/bin/env python3
"""
calibrate_score.py — Calibrate composite score weights (α, β) from historical data.

Uses all available MHB trajectory CSVs to compute the empirical distribution of
(log_gap, target_mean) and fit weights for:

    score = α * sigmoid(log_gap) + β * sigmoid(T - 1.0),   α + β = 1

Calibration principle:
    A "user importance ratio" k > 1 says specificity is k× more important than
    expression.  We normalise each dimension to unit-variance first so that
    different natural scales don't dominate; then apply the importance ratio.

        z_spec = (spec - μ_spec) / σ_spec
        z_expr = (expr - μ_expr) / σ_expr
        score  = (k·σ_spec·spec + σ_expr·expr) / (k·σ_spec + σ_expr)   [unnormalised]
        α = k·σ_spec / (k·σ_spec + σ_expr)
        β = σ_expr   / (k·σ_spec + σ_expr)

Outputs:
    auto_design/score_weights.json     — weights + calibration metadata
    auto_design/calibration_scatter.png — scatter plot (log_gap vs T)

Usage:
    python calibrate_score.py [--k 2.0] [--show]
"""

import argparse
import csv
import json
import math
import sys
from pathlib import Path

# ── Paths ─────────────────────────────────────────────────────────────────────
SCRIPT_DIR      = Path(__file__).parent
REPO_ROOT       = SCRIPT_DIR.parent.parent
AUTO_DESIGN_DIR = REPO_ROOT / "auto_design"

# Historical data sources
SEED_EXPLORATION_DIR = Path(
    "/hpc/projects/data.science/yangjoon.kim/github_repos"
    "/agenticCRE-seed-exploration/results"
    "/seed-exploration-log-gap-midbrain_hindbrain_boundary"
)
V3_RESULTS_DIR = REPO_ROOT / "results" / "auto-design"

# Current V4 ledger
RESULTS_TSV     = AUTO_DESIGN_DIR / "results.tsv"
WEIGHTS_JSON    = AUTO_DESIGN_DIR / "score_weights.json"
SCATTER_PNG     = AUTO_DESIGN_DIR / "calibration_scatter.png"


# ── Score helpers ─────────────────────────────────────────────────────────────
def sigmoid(x: float) -> float:
    x = max(-20.0, min(20.0, x))
    return 1.0 / (1.0 + math.exp(-x))


def get_col(row: dict, *candidates) -> float:
    for c in candidates:
        if c in row and row[c] not in ("", None):
            try:
                return float(row[c])
            except ValueError:
                pass
    return 0.0


def last_row_metrics(csv_path: Path) -> dict | None:
    """Return {log_gap, T, B, source} from the last row of trajectory.csv."""
    try:
        rows = []
        with open(csv_path, newline="") as fh:
            rows = list(csv.DictReader(fh))
        if not rows:
            return None
        last = rows[-1]
        T = get_col(last, "target_mean", "Target_Mean", "target")
        B = get_col(last, "background_mean", "Background_Mean", "background")
        log_gap = math.log(T + 0.01) - math.log(B + 0.01)
        return {"log_gap": log_gap, "T": T, "B": B, "source": str(csv_path.parent.name)}
    except Exception as e:
        print(f"  [warn] Could not read {csv_path}: {e}", file=sys.stderr)
        return None


# ── Data collection ────────────────────────────────────────────────────────────
def collect_historical() -> list[dict]:
    data = []

    # 1. Seed-exploration runs
    if SEED_EXPLORATION_DIR.exists():
        csvs = sorted(SEED_EXPLORATION_DIR.glob("*/trajectory.csv"))
        print(f"[calibrate] Seed-exploration: {len(csvs)} trajectories")
        for csv_path in csvs:
            m = last_row_metrics(csv_path)
            if m:
                m["dataset"] = "seed_exploration"
                data.append(m)
    else:
        print(f"[calibrate] WARNING: seed-exploration dir not found: {SEED_EXPLORATION_DIR}")

    # 2. AutoDesign V1-V3 runs
    if V3_RESULTS_DIR.exists():
        csvs = sorted(
            p for p in V3_RESULTS_DIR.rglob("trajectory.csv")
            if "experiments" not in str(p)   # skip V4 experiments subdir
        )
        print(f"[calibrate] AutoDesign V1-V3: {len(csvs)} trajectories")
        for csv_path in csvs:
            m = last_row_metrics(csv_path)
            if m:
                m["dataset"] = "autodesign_v1v3"
                data.append(m)
    else:
        print(f"[calibrate] WARNING: V3 results dir not found: {V3_RESULTS_DIR}")

    # 3. AutoDesign V4 (results.tsv)
    if RESULTS_TSV.exists():
        with open(RESULTS_TSV, newline="") as fh:
            reader = csv.DictReader(fh, delimiter="\t")
            for row in reader:
                try:
                    data.append({
                        "log_gap": float(row["log_gap"]),
                        "T":       float(row["T"]),
                        "B":       float(row["B"]),
                        "source":  row["run_id"],
                        "dataset": "autodesign_v4",
                    })
                except (ValueError, KeyError):
                    pass
        v4_count = sum(1 for d in data if d["dataset"] == "autodesign_v4")
        print(f"[calibrate] AutoDesign V4: {v4_count} experiments")

    return data


# ── Calibration ───────────────────────────────────────────────────────────────
def calibrate(data: list[dict], k: float) -> dict:
    """
    Fit α, β for score = α * sigmoid(log_gap) + β * sigmoid(T - 1.0).

    k = importance ratio: how many times more important is specificity vs expression.
    """
    spec_scores = [sigmoid(d["log_gap"]) for d in data]
    expr_scores = [sigmoid(d["T"] - 1.0)  for d in data]

    n = len(spec_scores)
    μ_spec = sum(spec_scores) / n
    μ_expr = sum(expr_scores) / n
    σ_spec = math.sqrt(sum((x - μ_spec) ** 2 for x in spec_scores) / n)
    σ_expr = math.sqrt(sum((x - μ_expr) ** 2 for x in expr_scores) / n)

    # σ=0 guard
    σ_spec = max(σ_spec, 1e-6)
    σ_expr = max(σ_expr, 1e-6)

    α = (k * σ_spec) / (k * σ_spec + σ_expr)
    β = 1.0 - α

    return {
        "alpha": round(α, 4),
        "beta":  round(β, 4),
        "k_importance_ratio": k,
        "calibration": {
            "n_experiments": n,
            "mu_spec":  round(μ_spec, 4),
            "mu_expr":  round(μ_expr, 4),
            "sigma_spec": round(σ_spec, 4),
            "sigma_expr": round(σ_expr, 4),
            "log_gap_range": [
                round(min(d["log_gap"] for d in data), 4),
                round(max(d["log_gap"] for d in data), 4),
            ],
            "T_range": [
                round(min(d["T"] for d in data), 4),
                round(max(d["T"] for d in data), 4),
            ],
        },
    }


# ── Scatter plot ──────────────────────────────────────────────────────────────
def plot_scatter(data: list[dict], weights: dict, show: bool = False) -> None:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import numpy as np
    except ImportError:
        print("[calibrate] matplotlib not available — skipping scatter plot")
        return

    α = weights["alpha"]
    β = weights["beta"]

    fig, axes = plt.subplots(1, 2, figsize=(14, 6))

    # ── Left: scatter log_gap vs T, coloured by composite score ──────────────
    ax = axes[0]
    colours = {"seed_exploration": "#2196F3", "autodesign_v1v3": "#9E9E9E",
               "autodesign_v4":    "#4CAF50"}
    labels  = {"seed_exploration": "Seed exploration", "autodesign_v1v3": "AutoDesign V1–V3",
               "autodesign_v4":    "AutoDesign V4"}

    lg_vals = [d["log_gap"] for d in data]
    t_vals  = [d["T"]       for d in data]
    scores  = [α * sigmoid(d["log_gap"]) + β * sigmoid(d["T"] - 1.0) for d in data]

    for dataset, colour, label in [
        ("seed_exploration", "#2196F3", "Seed exploration"),
        ("autodesign_v1v3",  "#9E9E9E", "AutoDesign V1–V3"),
        ("autodesign_v4",    "#4CAF50", "AutoDesign V4"),
    ]:
        pts = [d for d in data if d["dataset"] == dataset]
        if not pts:
            continue
        ax.scatter(
            [d["log_gap"] for d in pts],
            [d["T"]       for d in pts],
            c=colour, label=label, alpha=0.7, s=60, zorder=3,
        )

    # Detection threshold line
    ax.axhline(1.0, color="orange", linestyle="--", linewidth=1.2, label="T threshold (1.0)")
    ax.axvline(weights["calibration"]["mu_spec"] / 0.1, color="grey",
               linestyle=":", linewidth=1, alpha=0.5)  # rough guide

    ax.set_xlabel("log_gap  (specificity)", fontsize=12)
    ax.set_ylabel("T  (target expression)", fontsize=12)
    ax.set_title(
        f"Historical data: {len(data)} experiments\n"
        f"Calibrated weights: α={α:.2f} (spec), β={β:.2f} (expr)",
        fontsize=11,
    )
    ax.legend(fontsize=10)
    ax.grid(True, alpha=0.3)

    # ── Right: composite score distribution ──────────────────────────────────
    ax2 = axes[1]
    best_score = max(scores)
    colours_list = [
        colours.get(d["dataset"], "#9E9E9E") for d in data
    ]
    ax2.scatter(
        range(len(data)), scores,
        c=colours_list, alpha=0.7, s=60, zorder=3,
    )
    ax2.axhline(best_score, color="green", linestyle="--", linewidth=1.2,
                label=f"Best = {best_score:.3f}")
    ax2.set_xlabel("Historical experiment #", fontsize=12)
    ax2.set_ylabel("Composite score", fontsize=12)
    ax2.set_title(
        f"Composite score = {α:.2f}·sigmoid(log_gap) + {β:.2f}·sigmoid(T−1)\n"
        f"k = {weights['k_importance_ratio']} (specificity importance ratio)",
        fontsize=11,
    )
    ax2.legend(fontsize=10)
    ax2.grid(True, alpha=0.3)

    plt.tight_layout()
    AUTO_DESIGN_DIR.mkdir(parents=True, exist_ok=True)
    plt.savefig(SCATTER_PNG, dpi=150, bbox_inches="tight")
    print(f"[calibrate] Scatter saved to {SCATTER_PNG}")
    if show:
        plt.show()
    plt.close()


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--k", type=float, default=2.0,
                   help="Specificity importance ratio (default: 2.0 = 2× more important than expression)")
    p.add_argument("--show", action="store_true", help="Show plot interactively")
    args = p.parse_args()

    print(f"[calibrate] Loading historical data ...")
    data = collect_historical()

    if not data:
        print("[calibrate] ERROR: no data found. Check paths.")
        sys.exit(1)

    print(f"[calibrate] Total: {len(data)} experiments")
    print(f"[calibrate] Calibrating with importance ratio k={args.k} ...")

    weights = calibrate(data, args.k)

    print(f"\n[calibrate] === Results ===")
    print(f"  α (specificity weight): {weights['alpha']}")
    print(f"  β (expression weight):  {weights['beta']}")
    print(f"  σ_spec = {weights['calibration']['sigma_spec']:.4f}")
    print(f"  σ_expr = {weights['calibration']['sigma_expr']:.4f}")
    print(f"  log_gap range: {weights['calibration']['log_gap_range']}")
    print(f"  T range:       {weights['calibration']['T_range']}")
    print(f"\n  score = {weights['alpha']}·sigmoid(log_gap) + {weights['beta']}·sigmoid(T−1.0)")

    # Check: what do the best-known results score?
    print(f"\n[calibrate] Scoring known results:")
    known = [
        ("ISM baseline (seed=42, ε=0.01)", 1.324, 1.682),
        ("V3 best (seed=73, ε=0.1)",        0.972, 0.455),
        ("V3 seed=512",                      0.596, 0.251),
        ("V3 seed=42, ε=0.1",               0.251, 0.377),
    ]
    α, β = weights["alpha"], weights["beta"]
    for name, lg, t in known:
        s = α * sigmoid(lg) + β * sigmoid(t - 1.0)
        print(f"  {name:40s}  log_gap={lg:.3f}  T={t:.3f}  score={s:.4f}")

    # Save weights
    AUTO_DESIGN_DIR.mkdir(parents=True, exist_ok=True)
    with open(WEIGHTS_JSON, "w") as fh:
        json.dump(weights, fh, indent=2)
    print(f"\n[calibrate] Weights saved to {WEIGHTS_JSON}")

    # Plot
    plot_scatter(data, weights, show=args.show)


if __name__ == "__main__":
    main()
