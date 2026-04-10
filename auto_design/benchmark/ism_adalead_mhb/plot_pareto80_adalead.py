#!/usr/bin/env python3
"""
plot_pareto80_adalead.py — Visualize the 80-seed Pareto AdaLead experiment.

Three-panel figure:
  Panel A (left):   Pareto scatter (log-gap on x, T on y — flipped from earlier).
                    All 80 seeds; alpha encodes estimated survival time.
                    Darker/opaque = survives longer; grey = eliminated early.
  Panel B (middle): Five population snapshots at gen 1, 5, 10, 20, 30.
                    Each snapshot: same scatter, "dead" seeds greyed out.
  Panel C (right):  Stacked area chart — fraction of population from each objective
                    at each generation (inferred from log-gap rank ordering).

Survival inference:
  AdaLead with elitist selection replaces the weakest sequences first.
  We approximate "which seed is alive at gen g" as:
    alive iff log_gap_rank(seed) <= diversity_count[g]
  i.e., the top-D seeds (by log-gap score) are the D unique sequences remaining.
"""

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches

BENCH         = Path(__file__).parent
PARETO80_JSON = BENCH / "pareto80_sequences.json"
TRAJ_CSV      = BENCH / "adalead_pareto80" / "trajectory.csv"
OUT_PNG       = BENCH / "adalead_pareto80" / "pareto_scatter_adalead.png"
OUT_PDF       = BENCH / "adalead_pareto80" / "pareto_scatter_adalead.pdf"

EPS = 0.1

OBJ_COLORS = {
    "simple":         "#E07B39",
    "log_gap_eps01":  "#2A7DB5",
    "log_gap_eps001": "#2EB86E",
    "target_only":    "#C84B4B",
}
OBJ_LABELS = {
    "simple":         "simple (T–B)",
    "log_gap_eps01":  "log_gap ε=0.1",
    "log_gap_eps001": "log_gap ε=0.01",
    "target_only":    "target_only (T)",
}
OBJ_ORDER = ["target_only", "simple", "log_gap_eps01", "log_gap_eps001"]

def log_gap(T, B, eps=EPS):
    return math.log(T + eps) - math.log(B + eps)

# ── load ──────────────────────────────────────────────────────────────────────
with open(PARETO80_JSON) as f:
    seeds = json.load(f)
for s in seeds:
    s["log_gap_01"] = log_gap(s["T"], s["B"])

traj = pd.read_csv(TRAJ_CSV)
traj["generation"] = traj["round"]
diversity_counts = traj["pop_diversity"].values.astype(int)  # length 100

# Winner = gen-1 best
winner_T  = float(traj.iloc[0]["target_mean"])
winner_B  = float(traj.iloc[0]["background_mean"])
winner_lg = float(traj.iloc[0]["specificity"])

# ── survival inference ────────────────────────────────────────────────────────
# Sort seeds by log_gap score descending: rank 1 = winner (survives all 100 gens)
seeds_sorted = sorted(seeds, key=lambda s: s["log_gap_01"], reverse=True)
for i, s in enumerate(seeds_sorted):
    s["rank"] = i + 1  # 1 = best

# Elimination generation: last gen where seed is still alive (rank <= diversity)
for s in seeds_sorted:
    r = s["rank"]
    # alive at gen g (1-indexed) if diversity_counts[g-1] >= r
    alive_at = [g + 1 for g, d in enumerate(diversity_counts) if d >= r]
    s["elim_gen"] = max(alive_at) if alive_at else 0
    # Normalise to [0,1] for alpha; winner (elim=100) → alpha=1.0
    s["alpha"] = max(0.12, s["elim_gen"] / 100.0)

# ── objective composition per generation ─────────────────────────────────────
n_gens = len(diversity_counts)
obj_counts = {obj: np.zeros(n_gens) for obj in OBJ_ORDER}
for g_idx, d in enumerate(diversity_counts):
    alive = seeds_sorted[:d]
    for obj in OBJ_ORDER:
        obj_counts[obj][g_idx] = sum(1 for s in alive if s["obj"] == obj)

# Normalise to fractions
total = np.array([diversity_counts[g] for g in range(n_gens)], dtype=float)
obj_frac = {obj: obj_counts[obj] / np.maximum(total, 1) for obj in OBJ_ORDER}

# ── figure ────────────────────────────────────────────────────────────────────
fig = plt.figure(figsize=(17, 5.5))
fig.suptitle(
    "AdaLead with 80-Seed Pareto Population — MHB @ 16hpf\n"
    "Single-objective selection eliminates cross-objective diversity within 30 generations",
    fontsize=11, y=1.01,
)

gs = fig.add_gridspec(1, 3, width_ratios=[1.1, 1.0, 1.05], wspace=0.35)
axA = fig.add_subplot(gs[0])
axB = fig.add_subplot(gs[1])
axC = fig.add_subplot(gs[2])

# ── Panel A: Pareto scatter, alpha = survival ─────────────────────────────────
for s in seeds:
    axA.scatter(s["log_gap_01"], s["T"],
                color=OBJ_COLORS[s["obj"]], s=60,
                alpha=s["alpha"], zorder=3, edgecolors="none")

# Draw connecting lines from eliminated seeds → winner (very faint arrows)
for s in seeds:
    if s["elim_gen"] < 100:  # not the winner
        axA.annotate("",
            xy=(winner_lg, winner_T),
            xytext=(s["log_gap_01"], s["T"]),
            arrowprops=dict(
                arrowstyle="-|>",
                color=OBJ_COLORS[s["obj"]],
                alpha=0.08,
                lw=0.6,
                shrinkA=4, shrinkB=6,
            ),
            zorder=2,
        )

# Re-draw filled dots on top (so arrows don't obscure them)
for s in seeds:
    axA.scatter(s["log_gap_01"], s["T"],
                color=OBJ_COLORS[s["obj"]], s=60,
                alpha=s["alpha"], zorder=4, edgecolors="none")

# Winner star
axA.scatter([winner_lg], [winner_T],
            marker="*", s=420, color="gold", edgecolors="black",
            linewidths=0.9, zorder=7,
            label=f"AdaLead winner\n(lg={winner_lg:.3f}, T={winner_T:.2f})")
axA.annotate("All paths\nlead here",
             xy=(winner_lg, winner_T),
             xytext=(winner_lg - 0.42, winner_T + 1.1),
             fontsize=7.5, ha="center",
             arrowprops=dict(arrowstyle="->", lw=0.8, color="#444"))

# Legend patches
legend_handles = [
    mpatches.Patch(color=OBJ_COLORS[obj], label=OBJ_LABELS[obj])
    for obj in OBJ_ORDER
] + [plt.scatter([], [], marker="*", s=120, color="gold",
                 edgecolors="black", linewidths=0.7, label="AdaLead winner")]
axA.legend(handles=legend_handles, fontsize=7.5, framealpha=0.85, loc="upper right")

axA.set_xlabel(f"Specificity  log-gap  (ε={EPS})", fontsize=10)
axA.set_ylabel("Target activity  T  (mean log-count)", fontsize=10)
axA.set_title("A.  All 80 seeds — arrow shows selection pressure\n"
              "(alpha = fraction of 100 generations survived)", fontsize=9)
axA.grid(True, alpha=0.3, lw=0.5)
axA.set_ylim(bottom=0)
axA.set_xlim(left=-0.2)

# ── Panel B: Five population snapshots ───────────────────────────────────────
SNAP_GENS = [1, 5, 10, 20, 30]
SNAP_CMAP = plt.cm.plasma(np.linspace(0.15, 0.85, len(SNAP_GENS)))

# Background: final state (winner only), grey
axB.scatter([winner_lg], [winner_T],
            marker="*", s=420, color="gold", edgecolors="black",
            linewidths=0.9, zorder=10)

for snap_i, gen in enumerate(SNAP_GENS):
    g_idx  = gen - 1
    d      = diversity_counts[g_idx]
    alive  = {s["rank"] for s in seeds_sorted[:d]}
    color  = SNAP_CMAP[snap_i]
    offset = 0.04 * (snap_i - 2)  # slight horizontal jitter to reduce overlap

    for s in seeds:
        if s["rank"] in alive:
            axB.scatter(s["log_gap_01"] + offset, s["T"],
                        color=color, s=28, alpha=0.7,
                        zorder=5 + snap_i, edgecolors="none")
        else:
            # Grey "ghost" — eliminated by this generation
            axB.scatter(s["log_gap_01"] + offset, s["T"],
                        color="#cccccc", s=18, alpha=0.4,
                        zorder=2, edgecolors="none")

# Custom legend: one entry per snapshot generation
snap_handles = [
    mpatches.Patch(color=SNAP_CMAP[i],
                   label=f"gen {g}  ({diversity_counts[g-1]}/80 alive)")
    for i, g in enumerate(SNAP_GENS)
] + [mpatches.Patch(color="#cccccc", label="eliminated")]
axB.legend(handles=snap_handles, fontsize=7.5, framealpha=0.85, loc="upper right")

axB.set_xlabel(f"Specificity  log-gap  (ε={EPS})", fontsize=10)
axB.set_ylabel("Target activity  T  (mean log-count)", fontsize=10)
axB.set_title("B.  Population snapshots at key generations\n"
              "(grey = eliminated by that generation)", fontsize=9)
axB.grid(True, alpha=0.3, lw=0.5)
axB.set_ylim(bottom=0)
axB.set_xlim(left=-0.2)

# ── Panel C: Objective composition stacked area ───────────────────────────────
gens = np.arange(1, n_gens + 1)

bottom = np.zeros(n_gens)
for obj in OBJ_ORDER:
    axC.fill_between(gens, bottom, bottom + obj_frac[obj],
                     color=OBJ_COLORS[obj], alpha=0.82,
                     label=OBJ_LABELS[obj])
    bottom += obj_frac[obj]

# Vertical markers
axC.axvline(10, color="white", lw=1.0, ls=":", alpha=0.8)
axC.axvline(30, color="white", lw=1.5, ls="--", alpha=0.8)
axC.text(10.5, 0.55, "gen 10", fontsize=7.5, color="white", rotation=90, va="center")
axC.text(30.5, 0.55, "gen 30\n(monoculture)", fontsize=7.5, color="white",
         rotation=90, va="center")

axC.set_xlabel("Generation", fontsize=10)
axC.set_ylabel("Fraction of surviving population", fontsize=10)
axC.set_title("C.  Objective composition of surviving population\n"
              "(inferred from log-gap rank order)", fontsize=9)
axC.set_xlim(1, 100)
axC.set_ylim(0, 1)
axC.legend(fontsize=7.5, loc="upper right", framealpha=0.85)
axC.grid(False)

plt.tight_layout()
fig.savefig(OUT_PNG, dpi=150, bbox_inches="tight")
fig.savefig(OUT_PDF, bbox_inches="tight")
print(f"Saved: {OUT_PNG}")
print(f"Saved: {OUT_PDF}")
