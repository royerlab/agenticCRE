"""Shared infrastructure for MHB objective function benchmark figures.

Provides paths, color palette, style setup, data loading, and figure saving
utilities used by all 6 publication figure scripts.
"""

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parents[2]  # repo root
RESULTS_DIR = BASE_DIR / "results"
FIGURES_DIR = BASE_DIR / "figures"
FIGURES_DIR.mkdir(exist_ok=True)

TRAJECTORY_PATHS = {
    "Simple": RESULTS_DIR / "reproduce-mhb" / "evolved_promoter_Human_Decima_0_seed42_midbrain_hindbrain_boundary_16hpf_single.csv",
    "Similarity-weighted": RESULTS_DIR / "mhb_similarity_weighted" / "trajectory.csv",
    "Min-gap": RESULTS_DIR / "mhb_min_gap" / "trajectory.csv",
    "Hybrid ratio": RESULTS_DIR / "mhb_hybrid_ratio" / "trajectory.csv",
    "Two-phase": RESULTS_DIR / "mhb_two_phase" / "trajectory.csv",
    "Bent min-gap": RESULTS_DIR / "mhb_bent_min_gap" / "trajectory.csv",
    "Bent mean-gap": RESULTS_DIR / "mhb_bent_mean_gap" / "trajectory.csv",
    "Bent offtarget-gap": RESULTS_DIR / "mhb_bent_offtarget_gap" / "trajectory.csv",
    "Log-gap": RESULTS_DIR / "mhb_log_gap" / "trajectory.csv",
}

PROFILE_CSV = RESULTS_DIR / "celltype_profile_comparison" / "per_celltype_predictions.csv"
SUMMARY_JSON = RESULTS_DIR / "celltype_profile_comparison" / "summary.json"

# Map from display names to profile CSV column names
PROFILE_COL_MAP = {
    "Simple": "simple_baseline",
    "Similarity-weighted": "similarity_weighted",
    "Min-gap": "min_gap",
    "Hybrid ratio": None,       # not profiled
    "Two-phase": "two_phase",
    "Bent min-gap": None,       # not profiled
    "Bent mean-gap": "bent_mean_gap",
    "Bent offtarget-gap": None, # not profiled
    "Log-gap": "log_gap",
}

# Objectives that have per-celltype profile data
PROFILED_OBJECTIVES = [k for k, v in PROFILE_COL_MAP.items() if v is not None]

# ---------------------------------------------------------------------------
# Color palette & line styles  (9 objectives)
# ---------------------------------------------------------------------------
PALETTE = {
    "Simple":              ("black",   "-"),
    "Similarity-weighted": ("#1f77b4", "--"),
    "Min-gap":             ("#d62728", ":"),
    "Hybrid ratio":        ("#2ca02c", "-."),
    "Two-phase":           ("#ff7f0e", "-"),
    "Bent min-gap":        ("#9467bd", "-"),
    "Bent mean-gap":       ("#e377c2", "--"),
    "Bent offtarget-gap":  ("#7f7f7f", ":"),
    "Log-gap":             ("#8c564b", "--"),
}

# ---------------------------------------------------------------------------
# Style setup
# ---------------------------------------------------------------------------
def setup_style():
    """Apply publication-quality matplotlib style."""
    try:
        plt.style.use("seaborn-v0_8-whitegrid")
    except OSError:
        plt.style.use("seaborn-whitegrid")

    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
        "font.size": 10,
        "axes.titlesize": 12,
        "axes.labelsize": 12,
        "legend.fontsize": 8,
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
        "figure.dpi": 150,
        "savefig.dpi": 300,
        "savefig.bbox": "tight",
        "savefig.pad_inches": 0.1,
    })

# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------
def load_trajectory(label: str) -> pd.DataFrame:
    """Load and normalize a trajectory CSV.

    Lowercases column names, renames 'current_element' -> 'sequence',
    converts 'converged' column, and ensures 'round' is int starting at 1.
    """
    path = TRAJECTORY_PATHS[label]
    df = pd.read_csv(path)
    df.columns = [c.strip().lower() for c in df.columns]

    # Rename old format column
    if "current_element" in df.columns and "sequence" not in df.columns:
        df = df.rename(columns={"current_element": "sequence"})
    if "convergence_status" in df.columns and "converged" not in df.columns:
        df["converged"] = df["convergence_status"].str.strip().str.lower() == "converged"

    # Ensure round column is numeric
    df["round"] = pd.to_numeric(df["round"], errors="coerce").astype(int)

    return df


def load_all_trajectories() -> dict[str, pd.DataFrame]:
    """Load all 9 trajectory CSVs. Returns {label: df}."""
    return {label: load_trajectory(label) for label in TRAJECTORY_PATHS}


def load_profile() -> pd.DataFrame:
    """Load per-celltype predictions CSV."""
    return pd.read_csv(PROFILE_CSV)


def load_summary() -> dict:
    """Load summary.json with per-objective statistics."""
    with open(SUMMARY_JSON) as f:
        return json.load(f)

# ---------------------------------------------------------------------------
# Figure saving
# ---------------------------------------------------------------------------
def save_fig(fig, stem: str):
    """Save figure as both PDF and PNG at 300 DPI."""
    for ext in ("pdf", "png"):
        out = FIGURES_DIR / f"{stem}.{ext}"
        fig.savefig(out, dpi=300, bbox_inches="tight")
        print(f"  Saved: {out}")
