# ---
# jupyter:
#   jupytext:
#     text_representation:
#       extension: .py
#       format_name: percent
#       format_version: '1.3'
#   kernelspec:
#     display_name: gReLu
#     language: python
#     name: grelu
# ---

# %% [markdown]
# # Peak Seeds vs ISM: Pareto Front Comparison
#
# Where do ATAC peak-derived seeds land relative to ISM-optimized sequences?
#
# **Requires GPU** — run on a GPU node (interactive session or SLURM).
#
# Compares:
# - Top 10 ATAC peak seeds (unmodified 200bp from genome) → "free" baseline
# - Random seed at round 0 (before ISM)
# - ISM trajectory (seed 42, 100 rounds) — existing baselines
# - AutoDesign V3 results (8 seeds, 100 rounds each)

# %% Imports
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path

# %% [markdown]
# ## Paths

# %%
REPO_ROOT = Path("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-ATAC-peak-seeds")
SEED_EXPLORATION_ROOT = Path("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration")
MAIN_REPO = Path("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE")

# Peak seeds (pre-computed by 01 + 02)
MHB_SEEDS = REPO_ROOT / "results/peak-seeds/midbrain_hindbrain_boundary/peak_seeds.json"
ADAXIAL_SEEDS = REPO_ROOT / "results/peak-seeds/muscle/peak_seeds.json"

# Seed exploration baselines (log-gap objective, 100 rounds each)
# These contain 5 random seeds + 3 endogenous seeds per cell type
MHB_SEED_EXPLORATION = SEED_EXPLORATION_ROOT / "results/seed-exploration-log-gap-midbrain_hindbrain_boundary"
ADAXIAL_SEED_EXPLORATION = SEED_EXPLORATION_ROOT / "results/seed-exploration-log-gap-adaxial_cell"

# Verify paths exist
for name, path in [
    ("MHB peak seeds", MHB_SEEDS),
    ("Adaxial peak seeds", ADAXIAL_SEEDS),
    ("MHB seed exploration", MHB_SEED_EXPLORATION),
    ("Adaxial seed exploration", ADAXIAL_SEED_EXPLORATION),
]:
    print(f"{'OK' if path.exists() else 'MISSING':7s} {name}: {path}")

# List seed exploration conditions
for label, base_dir in [("MHB", MHB_SEED_EXPLORATION), ("Adaxial", ADAXIAL_SEED_EXPLORATION)]:
    if base_dir.exists():
        conditions = sorted([d.name for d in base_dir.iterdir()
                             if d.is_dir() and (d / "trajectory.csv").exists()])
        print(f"\n{label} seed exploration conditions ({len(conditions)}):")
        for c in conditions:
            print(f"  {c}")

# %% [markdown]
# ## 1. Load peak seeds (top 10 per tissue)

# %%
def load_top_seeds(json_path: Path, n: int = 10) -> list:
    """Load top N peak seeds sorted by ATAC log-gap."""
    with open(json_path) as f:
        data = json.load(f)
    seeds = sorted(data["seeds"], key=lambda s: s["log_gap_score"], reverse=True)
    return seeds[:n]

mhb_seeds = load_top_seeds(MHB_SEEDS, n=10)
adaxial_seeds = load_top_seeds(ADAXIAL_SEEDS, n=10)

print(f"MHB top 10 seeds (ATAC log-gap range: {mhb_seeds[-1]['log_gap_score']:.2f} – {mhb_seeds[0]['log_gap_score']:.2f}):")
for s in mhb_seeds:
    print(f"  {s['peak_id']:25s} log_gap={s['log_gap_score']:.3f}  gene={s.get('nearest_gene','?')}")

print(f"\nAdaxial top 10 seeds (ATAC log-gap range: {adaxial_seeds[-1]['log_gap_score']:.2f} – {adaxial_seeds[0]['log_gap_score']:.2f}):")
for s in adaxial_seeds:
    print(f"  {s['peak_id']:25s} log_gap={s['log_gap_score']:.3f}  gene={s.get('nearest_gene','?')}")

# %% [markdown]
# ## 2. Run DanioDecima predictions on peak seeds
#
# **This cell requires GPU.** ~20 forward passes, should take < 5 min.

# %%
from agenticcre.sdk.tools.decima_tools import (
    decima_predict,
    decima_filter_tasks,
    reset_tools_instance,
)

EPSILON = 0.01  # same as ISM baseline (log_gap ε=0.01)


def predict_seeds(seeds: list, celltype: str, timepoint: str = "16hpf") -> pd.DataFrame:
    """Run DanioDecima predictions on a list of seeds."""
    task_info = decima_filter_tasks(target_celltype=celltype, timepoint=timepoint)
    target_idx = task_info["target_indices"]
    bg_idx = task_info["background_indices"]

    rows = []
    for i, seed in enumerate(seeds):
        pred = decima_predict(sequence=seed["sequence"], return_full=True)
        preds = np.array(pred["predictions"])
        target_mean = float(np.mean(preds[target_idx]))
        bg_mean = float(np.mean(preds[bg_idx]))
        log_gap = float(np.log(target_mean + EPSILON) - np.log(bg_mean + EPSILON))

        rows.append({
            "peak_id": seed["peak_id"],
            "atac_log_gap": seed["log_gap_score"],
            "decima_target_mean": target_mean,
            "decima_background_mean": bg_mean,
            "decima_log_gap": log_gap,
            "nearest_gene": seed.get("nearest_gene", ""),
            "rank": i + 1,
        })
        print(f"  [{i+1}/{len(seeds)}] {seed['peak_id']}: "
              f"target={target_mean:.3f}, bg={bg_mean:.3f}, log_gap={log_gap:.3f}")

    return pd.DataFrame(rows)


# --- MHB ---
print("=== MHB (midbrain hindbrain boundary) ===")
df_mhb_peaks = predict_seeds(mhb_seeds, "midbrain hindbrain boundary")
reset_tools_instance()

# --- Adaxial ---
print("\n=== Adaxial cell ===")
df_adaxial_peaks = predict_seeds(adaxial_seeds, "adaxial cell")
reset_tools_instance()

# %% Quick summary
print("\nMHB peak seeds — DanioDecima log-gap (ε=0.01):")
print(df_mhb_peaks[["peak_id", "atac_log_gap", "decima_log_gap",
                     "decima_target_mean", "decima_background_mean", "nearest_gene"]].to_string(index=False))

print("\nAdaxial peak seeds — DanioDecima log-gap (ε=0.01):")
print(df_adaxial_peaks[["peak_id", "atac_log_gap", "decima_log_gap",
                         "decima_target_mean", "decima_background_mean", "nearest_gene"]].to_string(index=False))

# %% [markdown]
# ## 3. Load seed exploration baselines (random + endogenous seeds, 100 rounds ISM)
#
# From `agenticCRE-seed-exploration/results/seed-exploration-log-gap-{celltype}/`:
# - 5 random seeds: `random_seed{0,1,42,123,999}/trajectory.csv`
# - 3 endogenous seeds: `endogenous_{gene}/trajectory.csv`
#
# Each trajectory has columns: `round, position, base, specificity, target_mean,
# background_mean, sequence, time_elapsed, converged`

# %%
def load_seed_exploration(base_dir: Path) -> dict:
    """Load all seed exploration trajectories from a results directory.

    Returns dict of {condition_name: DataFrame} with seed type annotation.
    """
    results = {}
    if not base_dir.exists():
        return results

    for cond_dir in sorted(base_dir.iterdir()):
        if not cond_dir.is_dir():
            continue
        traj_path = cond_dir / "trajectory.csv"
        if not traj_path.exists():
            continue

        df = pd.read_csv(traj_path)
        # Annotate seed type
        name = cond_dir.name
        if name.startswith("random_"):
            df["seed_type"] = "random"
            df["condition"] = name
        elif name.startswith("endogenous_"):
            df["seed_type"] = "endogenous"
            df["condition"] = name
        else:
            continue

        results[name] = df

    return results


# Load all trajectories
mhb_trajectories = load_seed_exploration(MHB_SEED_EXPLORATION)
adaxial_trajectories = load_seed_exploration(ADAXIAL_SEED_EXPLORATION)

print(f"MHB: {len(mhb_trajectories)} trajectories loaded")
for name, df in mhb_trajectories.items():
    r0 = df.iloc[0]
    rN = df.iloc[-1]
    print(f"  {name:35s} rounds={len(df):3d}  "
          f"start={r0['specificity']:.3f} → final={rN['specificity']:.3f}  "
          f"(target={rN['target_mean']:.3f}, bg={rN['background_mean']:.3f})")

print(f"\nAdaxial: {len(adaxial_trajectories)} trajectories loaded")
for name, df in adaxial_trajectories.items():
    r0 = df.iloc[0]
    rN = df.iloc[-1]
    print(f"  {name:35s} rounds={len(df):3d}  "
          f"start={r0['specificity']:.3f} → final={rN['specificity']:.3f}  "
          f"(target={rN['target_mean']:.3f}, bg={rN['background_mean']:.3f})")

# %% Summarize by seed type
def summarize_by_seed_type(trajectories: dict) -> pd.DataFrame:
    """Summarize final scores grouped by seed type (random vs endogenous)."""
    rows = []
    for name, df in trajectories.items():
        rN = df.iloc[-1]
        r0 = df.iloc[0]
        rows.append({
            "condition": name,
            "seed_type": df.iloc[0]["seed_type"],
            "start_specificity": r0["specificity"],
            "final_specificity": rN["specificity"],
            "final_target_mean": rN["target_mean"],
            "final_background_mean": rN["background_mean"],
            "n_rounds": len(df),
        })
    return pd.DataFrame(rows)


df_mhb_summary = summarize_by_seed_type(mhb_trajectories)
df_adaxial_summary = summarize_by_seed_type(adaxial_trajectories)

print("\nMHB — Final scores by seed type:")
print(df_mhb_summary.groupby("seed_type")[["start_specificity", "final_specificity",
                                             "final_target_mean", "final_background_mean"]].agg(["mean", "std"]).round(3))

print("\nAdaxial — Final scores by seed type:")
print(df_adaxial_summary.groupby("seed_type")[["start_specificity", "final_specificity",
                                                 "final_target_mean", "final_background_mean"]].agg(["mean", "std"]).round(3))

# %% [markdown]
# ## 4. Pareto Front: Peak Seeds vs ISM-optimized (random + endogenous)
#
# The key comparison: unmodified ATAC peak sequences (zero compute) vs
# synthetically optimized sequences (100 rounds ISM from random or endogenous seeds).
#
# **Markers:**
# - Gray circles = random seed ISM trajectories (round 0 → 100)
# - Green triangles = endogenous seed ISM trajectories (round 0 → 100)
# - Blue diamonds = ATAC peak seeds (no optimization, free baseline)
# - Stars = ISM final endpoints (round 100)

# %%
def compute_log_gap(target_mean, bg_mean, eps=0.01):
    """Compute log-gap from target and background means."""
    return np.log(target_mean + eps) - np.log(bg_mean + eps)


def plot_pareto(df_peaks, trajectories, celltype_label, ax):
    """Plot Pareto front: target_mean vs log_gap, with all seed exploration baselines."""

    colors_seed = {"random": "#888888", "endogenous": "#2ca02c"}
    markers_final = {"random": "o", "endogenous": "^"}
    legend_added = {"random_traj": False, "endogenous_traj": False,
                    "random_final": False, "endogenous_final": False}

    # Plot each ISM trajectory
    for name, df in trajectories.items():
        seed_type = df.iloc[0]["seed_type"]
        target = df["target_mean"].values
        bg = df["background_mean"].values
        lg = compute_log_gap(target, bg)
        color = colors_seed[seed_type]

        # Trajectory line (faint)
        traj_label = f"{seed_type.capitalize()} ISM trajectory" if not legend_added[f"{seed_type}_traj"] else None
        ax.plot(target, lg, color=color, alpha=0.25, linewidth=1.2, label=traj_label, zorder=2)
        legend_added[f"{seed_type}_traj"] = True

        # Start point (round 0) — small marker
        ax.scatter(target[0], lg[0], s=25, c=color, marker="s", alpha=0.4, zorder=3)

        # Final point (round 100) — larger marker with edge
        final_label = f"{seed_type.capitalize()} ISM final (r{len(df)})" if not legend_added[f"{seed_type}_final"] else None
        ax.scatter(target[-1], lg[-1], s=80, c=color,
                   marker=markers_final[seed_type], edgecolors="black", linewidths=0.5,
                   zorder=5, label=final_label)
        legend_added[f"{seed_type}_final"] = True

        # Annotate endogenous final points with gene name
        if seed_type == "endogenous":
            gene = name.replace("endogenous_", "")
            ax.annotate(gene, (target[-1], lg[-1]),
                        textcoords="offset points", xytext=(5, 5), fontsize=6,
                        color=color, alpha=0.8)

    # Peak seeds (blue diamonds)
    ax.scatter(df_peaks["decima_target_mean"], df_peaks["decima_log_gap"],
               s=90, c="dodgerblue", marker="D", edgecolors="black", linewidths=0.7,
               zorder=7, label="ATAC peak seeds (no ISM)")

    # Annotate top 3 peak seeds
    df_sorted = df_peaks.sort_values("decima_log_gap", ascending=False)
    for _, row in df_sorted.head(3).iterrows():
        gene = row["nearest_gene"]
        if gene == "nan" or pd.isna(gene):
            gene = row["peak_id"][:15]
        ax.annotate(f"{gene}\n({row['decima_log_gap']:.2f})",
                    (row["decima_target_mean"], row["decima_log_gap"]),
                    textcoords="offset points", xytext=(8, 5), fontsize=7,
                    color="dodgerblue", fontweight="bold")

    ax.set_xlabel("Target Mean Expression")
    ax.set_ylabel("Log-gap (ε=0.01)")
    ax.set_title(celltype_label)
    ax.legend(fontsize=7, loc="lower right")
    ax.axhline(0, color="gray", linestyle=":", alpha=0.3)
    ax.grid(True, alpha=0.2)


fig, axes = plt.subplots(1, 2, figsize=(15, 6))

plot_pareto(df_mhb_peaks, mhb_trajectories, "MHB @ 16hpf", axes[0])
plot_pareto(df_adaxial_peaks, adaxial_trajectories, "Adaxial Cell @ 16hpf", axes[1])

fig.suptitle("ATAC Peak Seeds (no optimization) vs ISM-Optimized Sequences (100 rounds)",
             fontsize=13, y=1.02)
fig.tight_layout()
plt.savefig(REPO_ROOT / "results/peak-seeds/figures/pareto_peak_vs_ism.png",
            dpi=200, bbox_inches="tight")
plt.show()

print("Saved: results/peak-seeds/figures/pareto_peak_vs_ism.png")

# %% [markdown]
# ## 5. Where do peak seeds rank relative to ISM trajectories?
#
# For each peak seed, find the ISM round at which each random/endogenous seed
# reaches the same log-gap. This tells us how many ISM rounds the peak seed
# is "worth" — the free head start from using biological priors.

# %%
def find_equivalent_round(trajectory_df, target_log_gap):
    """Find the earliest ISM round that reaches or exceeds target_log_gap."""
    target = trajectory_df["target_mean"].values
    bg = trajectory_df["background_mean"].values
    ism_gaps = compute_log_gap(target, bg)

    for i, gap in enumerate(ism_gaps):
        if gap >= target_log_gap:
            return i
    return None  # ISM never reaches this score


def equivalent_round_analysis(df_peaks, trajectories, celltype_label):
    """For each peak seed, compare against all ISM trajectories."""
    print(f"\n{'='*75}")
    print(f"  {celltype_label}: Peak seed ↔ ISM equivalent round")
    print(f"{'='*75}")

    # Get random-seed trajectories for reference
    random_trajs = {k: v for k, v in trajectories.items() if v.iloc[0]["seed_type"] == "random"}
    endogenous_trajs = {k: v for k, v in trajectories.items() if v.iloc[0]["seed_type"] == "endogenous"}

    # Also collect ISM final scores for context
    random_finals = []
    endogenous_finals = []
    for name, df in random_trajs.items():
        rN = df.iloc[-1]
        random_finals.append(compute_log_gap(rN["target_mean"], rN["background_mean"]))
    for name, df in endogenous_trajs.items():
        rN = df.iloc[-1]
        endogenous_finals.append(compute_log_gap(rN["target_mean"], rN["background_mean"]))

    print(f"\n  Reference — ISM final log-gaps (round 100):")
    if random_finals:
        print(f"    Random seeds:      {np.mean(random_finals):.3f} +/- {np.std(random_finals):.3f}  "
              f"(range: {np.min(random_finals):.3f} – {np.max(random_finals):.3f})")
    if endogenous_finals:
        print(f"    Endogenous seeds:  {np.mean(endogenous_finals):.3f} +/- {np.std(endogenous_finals):.3f}  "
              f"(range: {np.min(endogenous_finals):.3f} – {np.max(endogenous_finals):.3f})")

    print(f"\n  Peak seed log-gaps vs ISM equivalent rounds:")
    print(f"  {'Peak':25s} {'log_gap':>8s}  {'vs best random':>16s}  {'vs median random':>18s}  {'vs endogenous':>15s}")

    for _, row in df_peaks.sort_values("decima_log_gap", ascending=False).iterrows():
        gene = row["nearest_gene"]
        if pd.isna(gene) or gene == "nan":
            gene = row["peak_id"][:20]
        lg = row["decima_log_gap"]

        # Equivalent round in each random trajectory
        eq_rounds_random = []
        for name, traj in random_trajs.items():
            eq = find_equivalent_round(traj, lg)
            eq_rounds_random.append(eq)

        # Equivalent round in each endogenous trajectory
        eq_rounds_endo = []
        for name, traj in endogenous_trajs.items():
            eq = find_equivalent_round(traj, lg)
            eq_rounds_endo.append(eq)

        # Summarize
        valid_random = [r for r in eq_rounds_random if r is not None]
        valid_endo = [r for r in eq_rounds_endo if r is not None]

        if valid_random:
            rand_best = f"r{min(valid_random)}"
            rand_med = f"r{int(np.median(valid_random))}"
        else:
            rand_best = "never"
            rand_med = "never"

        if valid_endo:
            endo_str = f"r{int(np.median(valid_endo))}"
        else:
            endo_str = "never"

        n_never_random = sum(1 for r in eq_rounds_random if r is None)
        note = f"  ({n_never_random}/{len(eq_rounds_random)} never)" if n_never_random > 0 else ""

        print(f"  {gene:25s} {lg:8.3f}  {rand_best:>16s}  {rand_med:>18s}  {endo_str:>15s}{note}")


equivalent_round_analysis(df_mhb_peaks, mhb_trajectories, "MHB @ 16hpf")
equivalent_round_analysis(df_adaxial_peaks, adaxial_trajectories, "Adaxial @ 16hpf")

# %% [markdown]
# ## 6. Target vs Background scatter (complementary view)

# %%
fig, axes = plt.subplots(1, 2, figsize=(15, 6))

for ax, df_peaks, trajectories, label in [
    (axes[0], df_mhb_peaks, mhb_trajectories, "MHB @ 16hpf"),
    (axes[1], df_adaxial_peaks, adaxial_trajectories, "Adaxial @ 16hpf"),
]:
    colors_seed = {"random": "#888888", "endogenous": "#2ca02c"}

    # ISM trajectories — final points
    for name, df in trajectories.items():
        seed_type = df.iloc[0]["seed_type"]
        rN = df.iloc[-1]
        r0 = df.iloc[0]
        color = colors_seed[seed_type]

        # Trajectory line
        ax.plot(df["background_mean"], df["target_mean"],
                color=color, alpha=0.2, linewidth=1, zorder=2)

        # Final point
        marker = "o" if seed_type == "random" else "^"
        ax.scatter(rN["background_mean"], rN["target_mean"],
                   s=60, c=color, marker=marker, edgecolors="black", linewidths=0.5, zorder=5)

    # Peak seeds
    ax.scatter(df_peaks["decima_background_mean"], df_peaks["decima_target_mean"],
               s=90, c="dodgerblue", marker="D", edgecolors="black", linewidths=0.7,
               zorder=7, label="ATAC peak seeds")

    # Diagonal (target = background)
    lims = [0, max(ax.get_xlim()[1], ax.get_ylim()[1]) * 1.1]
    ax.plot(lims, lims, "k--", alpha=0.2, label="T = B (no specificity)")

    # Legend with proxy artists
    from matplotlib.lines import Line2D
    legend_elements = [
        Line2D([0], [0], marker="D", color="w", markerfacecolor="dodgerblue",
               markeredgecolor="black", markersize=8, label="ATAC peak seeds (no ISM)"),
        Line2D([0], [0], marker="o", color="w", markerfacecolor="#888888",
               markeredgecolor="black", markersize=8, label="Random ISM final (r100)"),
        Line2D([0], [0], marker="^", color="w", markerfacecolor="#2ca02c",
               markeredgecolor="black", markersize=8, label="Endogenous ISM final (r100)"),
        Line2D([0], [0], color="k", linestyle="--", alpha=0.3, label="T = B"),
    ]
    ax.legend(handles=legend_elements, fontsize=7, loc="upper left")

    ax.set_xlabel("Background Mean Expression")
    ax.set_ylabel("Target Mean Expression")
    ax.set_title(label)
    ax.grid(True, alpha=0.2)

fig.suptitle("Target vs Background Expression", fontsize=14, y=1.02)
fig.tight_layout()
plt.savefig(REPO_ROOT / "results/peak-seeds/figures/target_vs_background.png",
            dpi=200, bbox_inches="tight")
plt.show()

# %% [markdown]
# ## 7. Comparison table: Peak seeds vs all ISM baselines

# %%
def make_comparison_table(df_peaks, trajectories, celltype_label):
    """Build comparison table: peak seeds vs all ISM endpoints."""
    rows = []

    # All ISM endpoints
    for name, df in trajectories.items():
        seed_type = df.iloc[0]["seed_type"]
        r0 = df.iloc[0]
        rN = df.iloc[-1]

        # Round 0 (starting point)
        rows.append({
            "Source": f"{name} (r0)",
            "Seed Type": seed_type,
            "Target Mean": r0["target_mean"],
            "Background Mean": r0["background_mean"],
            "Log-gap": compute_log_gap(r0["target_mean"], r0["background_mean"]),
            "ISM rounds": 0,
        })

        # Round 100 (final)
        rows.append({
            "Source": f"{name} (r{len(df)})",
            "Seed Type": seed_type,
            "Target Mean": rN["target_mean"],
            "Background Mean": rN["background_mean"],
            "Log-gap": compute_log_gap(rN["target_mean"], rN["background_mean"]),
            "ISM rounds": len(df),
        })

    # Peak seeds (all 10)
    for _, row in df_peaks.sort_values("decima_log_gap", ascending=False).iterrows():
        gene = row["nearest_gene"]
        if pd.isna(gene) or gene == "nan":
            gene = row["peak_id"][:20]
        rows.append({
            "Source": f"Peak: {gene}",
            "Seed Type": "atac_peak",
            "Target Mean": row["decima_target_mean"],
            "Background Mean": row["decima_background_mean"],
            "Log-gap": row["decima_log_gap"],
            "ISM rounds": 0,
        })

    df = pd.DataFrame(rows)

    # Show summary: grouped by seed type
    print(f"\n{'='*80}")
    print(f"  {celltype_label} — Log-gap summary by seed type")
    print(f"{'='*80}")

    # Final ISM scores (round 100) only
    finals = df[(df["ISM rounds"] > 0) | (df["Seed Type"] == "atac_peak")]
    summary = finals.groupby("Seed Type")["Log-gap"].agg(["count", "mean", "std", "min", "max"])
    print(summary.round(3).to_string())

    # Full table sorted by log-gap
    print(f"\n  All entries sorted by log-gap:")
    show_cols = ["Source", "Seed Type", "Target Mean", "Background Mean", "Log-gap", "ISM rounds"]
    df_sorted = df.sort_values("Log-gap", ascending=False)
    print(df_sorted[show_cols].to_string(index=False, float_format="%.3f"))
    return df_sorted


table_mhb = make_comparison_table(df_mhb_peaks, mhb_trajectories, "MHB @ 16hpf")
table_adaxial = make_comparison_table(df_adaxial_peaks, adaxial_trajectories, "Adaxial @ 16hpf")

# %% [markdown]
# ## 8. Specificity ranking: endogenous peaks vs ISM-optimized vs random
#
# How do **unmodified endogenous peaks** (from the ATAC UMAP) compare to
# **synthetically optimized sequences** (100 rounds ISM)?
#
# Three regimes:
# 1. **Random seed r0**: No biological information, no optimization
# 2. **ATAC peak seeds**: Biological information (cell-type-specific accessibility), no optimization
# 3. **Endogenous seed r0**: Promoter region biological information, no optimization
# 4. **Random/endogenous ISM final**: Biological information (or not) + 100 rounds ISM
#
# The key question: can biology (ATAC peaks) substitute for compute (ISM rounds)?

# %% Bar chart: seed type comparison
fig, axes = plt.subplots(1, 2, figsize=(14, 5))

for ax, df_peaks, trajectories, label in [
    (axes[0], df_mhb_peaks, mhb_trajectories, "MHB @ 16hpf"),
    (axes[1], df_adaxial_peaks, adaxial_trajectories, "Adaxial @ 16hpf"),
]:
    # Collect scores by category
    categories = {}

    # Random seed round 0
    r0_scores = []
    for name, df in trajectories.items():
        if df.iloc[0]["seed_type"] == "random":
            r0 = df.iloc[0]
            r0_scores.append(compute_log_gap(r0["target_mean"], r0["background_mean"]))
    categories["Random\n(r0)"] = r0_scores

    # Endogenous seed round 0
    e0_scores = []
    for name, df in trajectories.items():
        if df.iloc[0]["seed_type"] == "endogenous":
            r0 = df.iloc[0]
            e0_scores.append(compute_log_gap(r0["target_mean"], r0["background_mean"]))
    categories["Endogenous\n(r0)"] = e0_scores

    # ATAC peak seeds
    categories["ATAC peaks\n(no ISM)"] = df_peaks["decima_log_gap"].tolist()

    # Random ISM final
    rf_scores = []
    for name, df in trajectories.items():
        if df.iloc[0]["seed_type"] == "random":
            rN = df.iloc[-1]
            rf_scores.append(compute_log_gap(rN["target_mean"], rN["background_mean"]))
    categories["Random\nISM (r100)"] = rf_scores

    # Endogenous ISM final
    ef_scores = []
    for name, df in trajectories.items():
        if df.iloc[0]["seed_type"] == "endogenous":
            rN = df.iloc[-1]
            ef_scores.append(compute_log_gap(rN["target_mean"], rN["background_mean"]))
    categories["Endogenous\nISM (r100)"] = ef_scores

    # Plot
    colors = ["#cccccc", "#a5d6a7", "#64b5f6", "#ef9a9a", "#81c784"]
    positions = range(len(categories))
    for i, (cat_name, scores) in enumerate(categories.items()):
        bp = ax.boxplot([scores], positions=[i], widths=0.5, patch_artist=True,
                        showfliers=False, medianprops=dict(color="black", linewidth=1.5))
        bp["boxes"][0].set_facecolor(colors[i])
        bp["boxes"][0].set_alpha(0.7)
        # Overlay individual points
        ax.scatter([i] * len(scores), scores, s=25, c="black", alpha=0.5, zorder=5)

    ax.set_xticks(positions)
    ax.set_xticklabels(list(categories.keys()), fontsize=8)
    ax.set_ylabel("Log-gap (ε=0.01)")
    ax.set_title(label)
    ax.axhline(0, color="gray", linestyle=":", alpha=0.3)
    ax.grid(True, axis="y", alpha=0.2)

fig.suptitle("Specificity Comparison: Endogenous Peaks vs Synthetically Optimized Sequences",
             fontsize=13, y=1.02)
fig.tight_layout()
plt.savefig(REPO_ROOT / "results/peak-seeds/figures/seed_type_comparison_boxplot.png",
            dpi=200, bbox_inches="tight")
plt.show()

# %% [markdown]
# ## Key takeaways
#
# **Question**: How specific are endogenous ATAC peak sequences compared to
# synthetically optimized (ISM) sequences?
#
# - If ATAC peaks >> random r0: biology provides a meaningful head start
# - If ATAC peaks ≈ endogenous r0: peaks are comparable to promoter sequences
# - If ATAC peaks ≈ ISM rK: peaks are equivalent to K rounds of ISM (free compute)
# - If ATAC peaks ≈ ISM r100: endogenous sequences are already near-optimal (!)
#
# This comparison informs whether ISM polishing (Strategy 2) or GA recombination
# (Strategy 3) are worth the GPU cost, or whether curated peak selection alone
# produces biologically functional CREs.
