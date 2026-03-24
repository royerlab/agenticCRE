#!/usr/bin/env python3
"""
plot_progress.py — Autoresearch-style experiment progress plot.

Generates a chart showing composite score vs experiment number, with:
  - Grey dots:  "discarded" (didn't beat running best)
  - Green dots: "kept" (new best)
  - Green line: running best trajectory
  - Labels on kept experiments (run_id / seed / hypothesis snippet)

Data sources (in temporal order):
  1. Seed-exploration runs (agenticCRE-seed-exploration, historical)
  2. AutoDesign V1–V3 runs (results/auto-design/, historical)
  3. AutoDesign V4 (auto_design/results.tsv, ongoing)

Weights loaded from auto_design/score_weights.json (run calibrate_score.py first).
Falls back to α=0.7, β=0.3 if weights file not found.

Usage:
    python plot_progress.py [--show] [--output auto_design/progress.png]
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

SEED_EXPLORATION_DIR = Path(
    "/hpc/projects/data.science/yangjoon.kim/github_repos"
    "/agenticCRE-seed-exploration/results"
    "/seed-exploration-log-gap-midbrain_hindbrain_boundary"
)
V3_RESULTS_DIR  = REPO_ROOT / "results" / "auto-design"
RESULTS_TSV     = AUTO_DESIGN_DIR / "results.tsv"
WEIGHTS_JSON    = AUTO_DESIGN_DIR / "score_weights.json"


# ── Helpers ───────────────────────────────────────────────────────────────────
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


def load_weights() -> tuple[float, float]:
    if WEIGHTS_JSON.exists():
        with open(WEIGHTS_JSON) as fh:
            w = json.load(fh)
        α, β = float(w["alpha"]), float(w["beta"])
        print(f"[plot] Weights: α={α:.3f}, β={β:.3f} (from {WEIGHTS_JSON.name})")
        return α, β
    print("[plot] WARNING: score_weights.json not found — using defaults α=0.70, β=0.30")
    return 0.70, 0.30


def composite_score(log_gap: float, T: float, α: float, β: float) -> float:
    return α * sigmoid(log_gap) + β * sigmoid(T - 1.0)


# ── Data loading ──────────────────────────────────────────────────────────────
def last_row_metrics(csv_path: Path) -> dict | None:
    try:
        with open(csv_path, newline="") as fh:
            rows = list(csv.DictReader(fh))
        if not rows:
            return None
        last = rows[-1]
        T = get_col(last, "target_mean", "Target_Mean")
        B = get_col(last, "background_mean", "Background_Mean")
        log_gap = math.log(T + 0.01) - math.log(B + 0.01)
        return {"log_gap": log_gap, "T": T, "B": B}
    except Exception:
        return None


def load_all_experiments(α: float, β: float) -> list[dict]:
    """
    Returns list of experiment dicts, sorted historically.
    Each dict: {label, log_gap, T, score, dataset}
    """
    experiments = []

    # 1. Seed-exploration (sorted for reproducibility)
    if SEED_EXPLORATION_DIR.exists():
        for csv_path in sorted(SEED_EXPLORATION_DIR.glob("*/trajectory.csv")):
            m = last_row_metrics(csv_path)
            if m:
                m["label"]   = csv_path.parent.name
                m["dataset"] = "seed_exploration"
                m["score"]   = composite_score(m["log_gap"], m["T"], α, β)
                m["hypothesis"] = ""
                experiments.append(m)
        print(f"[plot] Seed-exploration: {sum(1 for e in experiments if e['dataset']=='seed_exploration')} experiments")

    # 2. AutoDesign V1-V3 (sorted by dir name ~ timestamp)
    if V3_RESULTS_DIR.exists():
        v3_csvs = sorted(
            p for p in V3_RESULTS_DIR.rglob("trajectory.csv")
            if "experiments" not in str(p)
        )
        for csv_path in v3_csvs:
            m = last_row_metrics(csv_path)
            if not m:
                continue
            # Try to get seed from strategy.json
            strat_path = csv_path.parent / "strategy.json"
            label = csv_path.parent.name
            if strat_path.exists():
                try:
                    with open(strat_path) as fh:
                        s = json.load(fh)
                    label = f"seed={s.get('seed_value', '?')}"
                except Exception:
                    pass
            m["label"]   = label
            m["dataset"] = "autodesign_v1v3"
            m["score"]   = composite_score(m["log_gap"], m["T"], α, β)
            m["hypothesis"] = ""
            experiments.append(m)
        v3_n = sum(1 for e in experiments if e["dataset"] == "autodesign_v1v3")
        print(f"[plot] AutoDesign V1-V3: {v3_n} experiments")

    # 3. AutoDesign V4
    if RESULTS_TSV.exists():
        with open(RESULTS_TSV, newline="") as fh:
            for row in csv.DictReader(fh, delimiter="\t"):
                if row.get("status") not in ("ok", ""):
                    continue
                try:
                    lg = float(row["log_gap"])
                    T  = float(row["T"])
                except (ValueError, KeyError):
                    continue
                short_hyp = row.get("hypothesis", "")[:50]
                label = f"{row.get('run_id', '?')} ({row.get('start_type','?')}/{row.get('start_ref','?')})"
                experiments.append({
                    "log_gap":    lg,
                    "T":         T,
                    "B":         float(row.get("B", 0) or 0),
                    "score":     composite_score(lg, T, α, β),
                    "label":     label,
                    "hypothesis": short_hyp,
                    "dataset":   "autodesign_v4",
                })
        v4_n = sum(1 for e in experiments if e["dataset"] == "autodesign_v4")
        print(f"[plot] AutoDesign V4: {v4_n} experiments")

    return experiments


# ── Plot ──────────────────────────────────────────────────────────────────────
def plot_progress(experiments: list[dict], α: float, β: float,
                  output: Path, show: bool = False) -> None:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import matplotlib.patheffects as pe
    except ImportError:
        print("[plot] matplotlib not available")
        return

    fig, ax = plt.subplots(figsize=(16, 7))

    scores = [e["score"] for e in experiments]
    n      = len(scores)

    # Compute running-best and kept/discarded classification
    running_best   = []
    kept_indices   = []
    current_best   = -1e9
    for i, s in enumerate(scores):
        if s > current_best:
            current_best = s
            kept_indices.append(i)
        running_best.append(current_best)

    kept_set = set(kept_indices)

    # ── Dataset boundary markers ──────────────────────────────────────────────
    dataset_colors = {
        "seed_exploration": "#78909C",
        "autodesign_v1v3":  "#9E9E9E",
        "autodesign_v4":    "#4CAF50",
    }

    # Background shading by dataset phase
    phases = []
    cur_ds, start_i = experiments[0]["dataset"], 0
    for i, e in enumerate(experiments[1:], 1):
        if e["dataset"] != cur_ds:
            phases.append((cur_ds, start_i, i - 1))
            cur_ds, start_i = e["dataset"], i
    phases.append((cur_ds, start_i, n - 1))

    phase_bg = {
        "seed_exploration": "#ECEFF1",
        "autodesign_v1v3":  "#F5F5F5",
        "autodesign_v4":    "#E8F5E9",
    }
    phase_labels = {
        "seed_exploration": "Seed exploration (historical)",
        "autodesign_v1v3":  "AutoDesign V1–V3 (historical)",
        "autodesign_v4":    "AutoDesign V4",
    }
    for ds, s_i, e_i in phases:
        ax.axvspan(s_i - 0.5, e_i + 0.5, alpha=0.35, color=phase_bg.get(ds, "#FFF"),
                   label=phase_labels.get(ds, ds), zorder=1)

    # ── Running best line ─────────────────────────────────────────────────────
    ax.plot(range(n), running_best, color="#2E7D32", linewidth=2.5, zorder=4, label="Running best")

    # ── Discarded dots ────────────────────────────────────────────────────────
    disc_x = [i for i in range(n) if i not in kept_set]
    disc_y = [scores[i] for i in disc_x]
    ax.scatter(disc_x, disc_y, color="#BDBDBD", s=45, zorder=3, label="Discarded")

    # ── Kept dots + labels ────────────────────────────────────────────────────
    kept_x = list(kept_indices)
    kept_y = [scores[i] for i in kept_x]
    ax.scatter(kept_x, kept_y, color="#43A047", s=80, zorder=5, label="Kept (new best)")

    for xi, yi, idx in zip(kept_x, kept_y, kept_indices):
        exp   = experiments[idx]
        label = exp["label"]
        # Shorten label for readability
        if len(label) > 35:
            label = label[:33] + "…"
        ax.annotate(
            label,
            xy=(xi, yi), xytext=(xi + 0.3, yi + 0.003),
            fontsize=7.5, color="#1B5E20",
            rotation=25, rotation_mode="anchor",
            ha="left", va="bottom",
            path_effects=[pe.withStroke(linewidth=2.5, foreground="white")],
        )

    # ── V4 start line ─────────────────────────────────────────────────────────
    v4_start = next((i for i, e in enumerate(experiments) if e["dataset"] == "autodesign_v4"), None)
    if v4_start is not None:
        ax.axvline(v4_start - 0.5, color="#388E3C", linestyle="--", linewidth=1.5,
                   alpha=0.8, label="V4 start")

    # ── Axis labels & title ───────────────────────────────────────────────────
    n_kept = len(kept_indices)
    n_disc = n - n_kept
    ax.set_xlabel("Experiment #", fontsize=13)
    ax.set_ylabel(
        f"Composite score  "
        f"[{α:.2f}·sigmoid(log_gap) + {β:.2f}·sigmoid(T−1)]",
        fontsize=11,
    )
    ax.set_title(
        f"AutoDesign Progress: {n} Experiments, {n_kept} Kept Improvements\n"
        f"MHB @ 16hpf — 200bp synthetic CRE specificity optimization",
        fontsize=13, fontweight="bold",
    )
    ax.legend(loc="lower right", fontsize=9, framealpha=0.9)
    ax.grid(True, alpha=0.3, zorder=0)
    ax.set_xlim(-1, n + 1)

    y_min = min(scores) - 0.02
    y_max = max(scores) + 0.04
    ax.set_ylim(y_min, y_max)

    plt.tight_layout()
    output.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output, dpi=150, bbox_inches="tight")
    print(f"[plot] Progress plot saved to {output}")

    if show:
        matplotlib.use("TkAgg")
        plt.show()

    plt.close()


# ── Summary table ─────────────────────────────────────────────────────────────
def print_summary(experiments: list[dict], α: float, β: float) -> None:
    print(f"\n{'#':>4}  {'Dataset':20s}  {'Label':40s}  {'log_gap':>8}  {'T':>6}  {'Score':>7}")
    print("-" * 100)
    running_best = -1e9
    for i, e in enumerate(experiments):
        s      = e["score"]
        kept   = "✓" if s > running_best else " "
        if s > running_best:
            running_best = s
        print(
            f"{i:>4}  {e['dataset']:20s}  {e['label'][:40]:40s}  "
            f"{e['log_gap']:8.4f}  {e['T']:6.3f}  {s:7.4f} {kept}"
        )


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, default=AUTO_DESIGN_DIR / "progress.png")
    p.add_argument("--show",   action="store_true", help="Show plot interactively")
    args = p.parse_args()

    α, β = load_weights()
    experiments = load_all_experiments(α, β)

    if not experiments:
        print("[plot] No experiments found. Run calibrate_score.py first.")
        sys.exit(1)

    print(f"[plot] Total: {len(experiments)} experiments")
    print_summary(experiments, α, β)
    plot_progress(experiments, α, β, output=args.output, show=args.show)


if __name__ == "__main__":
    main()
