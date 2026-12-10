#!/usr/bin/env python3
"""
Diagnostic figures for the two-step ISM → AdaLead experiment (MHB @ 16hpf).

Generates 6 figures:
  fig1_score_diversity.png  — best_score + pop_diversity over AdaLead generations
  fig2_ism_vs_adalead.png   — ISM trajectory (8 seeds) vs AdaLead (4 runs) side-by-side
  fig3_adalead_mutation_map.png — position × base heatmap of changes vs best ISM seed
  fig4_ism_mutation_map.png — ISM accepted mutation map (positive control, one seed)
  fig5_hamming_distances.png — pairwise Hamming distances between the 8 ISM seeds
  fig6_pareto_scatter.png   — log-gap vs target activity, ISM vs AdaLead
"""

import os
import glob
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.colors import LinearSegmentedColormap

# ── Paths ─────────────────────────────────────────────────────────────────────
BENCH_DIR = os.path.dirname(os.path.abspath(__file__))
SWEEP_DIR  = os.path.join(BENCH_DIR, "recomb_sweep")
# ISM_DIR points at a seed-exploration results tree that this repository does not ship; set it to your own run directory before use.
ISM_DIR    = ("/hpc/projects/data.science/yangjoon.kim/github_repos/"
              "agenticCRE-seed-exploration/results/"
              "seed-exploration-log-gap-midbrain_hindbrain_boundary")
OUT_DIR    = os.path.join(BENCH_DIR, "figures")
os.makedirs(OUT_DIR, exist_ok=True)

# ── Load AdaLead runs ─────────────────────────────────────────────────────────
ADALEAD_RUNS = {
    0.1: os.path.join(BENCH_DIR, "adalead_seed_expl", "trajectory.csv"),
    0.3: os.path.join(SWEEP_DIR, "recomb_0p3", "trajectory.csv"),
    0.7: os.path.join(SWEEP_DIR, "recomb_0p7", "trajectory.csv"),
    1.0: os.path.join(SWEEP_DIR, "recomb_1p0", "trajectory.csv"),
}
AL_COLORS = {0.1: "#9ecae1", 0.3: "#6baed6", 0.7: "#2171b5", 1.0: "#08306b"}
AL_LABELS = {r: f"rate={r}" for r in ADALEAD_RUNS}

al_dfs = {rate: pd.read_csv(path) for rate, path in ADALEAD_RUNS.items()
          if os.path.exists(path)}

# ── Load ISM runs ─────────────────────────────────────────────────────────────
ISM_SEEDS = {
    "random_seed0":   ("random",     "#e41a1c"),
    "random_seed42":  ("random",     "#ff7f00"),
    "random_seed123": ("random",     "#4daf4a"),
    "random_seed1":   ("random",     "#984ea3"),
    "random_seed999": ("random",     "#a65628"),
    "endogenous_sox19a":           ("endogenous", "#f781bf"),
    "endogenous_mbd3b":            ("endogenous", "#999999"),
    "endogenous_si:ch211-212k18.5":("endogenous", "#377eb8"),
}
ism_dfs = {}
for seed in ISM_SEEDS:
    path = os.path.join(ISM_DIR, seed, "trajectory.csv")
    if os.path.exists(path):
        ism_dfs[seed] = pd.read_csv(path)

BASELINE_SCORE = 1.1929  # AdaLead initial best (= best ISM seed score at eval time)
ISM_BEST       = 1.1785  # Best ISM final score (random_seed0)

# ── Figure 1: Score + diversity over AdaLead generations ─────────────────────
print("Generating Figure 1: score + diversity...")
fig, axes = plt.subplots(2, 1, figsize=(8, 6), sharex=True,
                          gridspec_kw={'height_ratios': [1.2, 1], 'hspace': 0.08})

ax_score, ax_div = axes

for rate, df in al_dfs.items():
    x = df['round']
    ax_score.plot(x, df['best_score'],   color=AL_COLORS[rate], lw=2,   label=AL_LABELS[rate])
    ax_score.plot(x, df['pop_mean_score'], color=AL_COLORS[rate], lw=1, ls='--', alpha=0.5)
    ax_div.plot(x, df['pop_diversity'] / 8, color=AL_COLORS[rate], lw=2)

ax_score.axhline(BASELINE_SCORE, color='black', lw=1.2, ls=':', label=f'Start / best={BASELINE_SCORE}')
ax_score.axhline(ISM_BEST,       color='gray',  lw=1.0, ls='--', label=f'Best ISM seed={ISM_BEST}')
ax_score.set_ylabel('log-gap score', fontsize=11)
ax_score.set_ylim(1.0, 1.25)
ax_score.legend(fontsize=8, loc='lower right', ncol=2)
ax_score.set_title('AdaLead warm-start: MHB @ 16hpf\n(solid = best_score, dashed = pop_mean_score)',
                   fontsize=11)

ax_div.axhline(1.0, color='gray', lw=0.8, ls=':')
ax_div.set_ylabel('Population diversity\n(unique seqs / 8)', fontsize=11)
ax_div.set_xlabel('AdaLead generation', fontsize=11)
ax_div.set_ylim(0, 1.1)
ax_div.set_xlim(1, 100)

# Legend for diversity panel
handles = [mpatches.Patch(color=AL_COLORS[r], label=AL_LABELS[r]) for r in al_dfs if r != 0.1]
ax_div.legend(handles=handles, fontsize=8, loc='upper right')

plt.savefig(os.path.join(OUT_DIR, "fig1_score_diversity.png"), dpi=150, bbox_inches='tight')
plt.close()
print("  Saved fig1_score_diversity.png")

# ── Figure 2: ISM vs AdaLead trajectory side-by-side ─────────────────────────
print("Generating Figure 2: ISM vs AdaLead...")
fig, (ax_ism, ax_al) = plt.subplots(1, 2, figsize=(12, 4.5), sharey=True)

# ISM panel
for seed, (stype, color) in ISM_SEEDS.items():
    if seed not in ism_dfs:
        continue
    df = ism_dfs[seed]
    ls = '-' if stype == 'random' else '--'
    label = seed.replace('endogenous_', 'endo: ').replace('random_', 'r')
    ax_ism.plot(df['round'], df['specificity'], color=color, lw=1.5, ls=ls,
                label=label, alpha=0.85)

ax_ism.set_xlabel('ISM round', fontsize=11)
ax_ism.set_ylabel('log-gap score', fontsize=11)
ax_ism.set_title('ISM (8 seeds, 100 rounds each)', fontsize=11)
ax_ism.legend(fontsize=7, loc='upper left', ncol=1)
ax_ism.set_xlim(1, 100)
ax_ism.set_ylim(-0.1, 1.35)
ax_ism.axhline(ISM_BEST, color='black', lw=1, ls=':', alpha=0.5)

# AdaLead panel
for rate, df in al_dfs.items():
    if rate == 0.1:
        continue  # skip 30-gen baseline for clarity
    ax_al.plot(df['round'], df['best_score'], color=AL_COLORS[rate], lw=2,
               label=f'rate={rate}')

ax_al.axhline(BASELINE_SCORE, color='black', lw=1.2, ls=':', label=f'Start = {BASELINE_SCORE}')
ax_al.set_xlabel('AdaLead generation', fontsize=11)
ax_al.set_title('AdaLead warm-start (3 recombination rates, 100 gen)', fontsize=11)
ax_al.legend(fontsize=9, loc='lower right')
ax_al.set_xlim(1, 100)

# Shade the ISM "improvement zone"
ax_ism.fill_between([1, 100], 0, ISM_BEST, alpha=0.04, color='green')
ax_al.fill_between([1, 100], BASELINE_SCORE, 1.25, alpha=0.04, color='green',
                   label='Improvement zone')

fig.suptitle('ISM discovers — AdaLead shuffles: MHB @ 16hpf', fontsize=12, fontweight='bold')
plt.tight_layout()
plt.savefig(os.path.join(OUT_DIR, "fig2_ism_vs_adalead.png"), dpi=150, bbox_inches='tight')
plt.close()
print("  Saved fig2_ism_vs_adalead.png")

# ── Figure 3: AdaLead mutation map vs best ISM seed ───────────────────────────
print("Generating Figure 3: AdaLead mutation map...")

BASE_ORDER = ['A', 'C', 'G', 'T']
BASE_IDX   = {b: i for i, b in enumerate(BASE_ORDER)}

def make_mutation_matrix(seq_start, seq_end):
    """200 x 4 boolean matrix: True where seq_end differs from seq_start."""
    mat = np.zeros((200, 4), dtype=float)
    for pos, (b_start, b_end) in enumerate(zip(seq_start, seq_end)):
        if b_start != b_end:
            mat[pos, BASE_IDX[b_end]] = 1.0
    return mat

# Best ISM seed as reference
best_ism_seed = "random_seed0"
best_ism_df = ism_dfs[best_ism_seed]
ism_start_seq = best_ism_df.iloc[0]['sequence']   # round 1 (pre-any accepted mutation actually = start)
ism_final_seq = open(os.path.join(ISM_DIR, best_ism_seed, "optimized_sequence.txt")).read().strip()

# AdaLead: compare gen-1 best (= initial ISM warm-start best) vs gen-100 best
sweep_runs = [(0.3, "recomb_0p3"), (0.7, "recomb_0p7"), (1.0, "recomb_1p0")]

fig, axes = plt.subplots(3, 1, figsize=(14, 6), sharex=True)
fig.suptitle("AdaLead: changes in best sequence (gen 1 → gen 100)\nvs initial population best (random_seed0 ISM final)",
             fontsize=11, fontweight='bold')

for ax, (rate, tag) in zip(axes, sweep_runs):
    df = pd.read_csv(os.path.join(SWEEP_DIR, tag, "trajectory.csv"))
    seq_gen1  = df.iloc[0]['sequence']
    seq_gen100 = df.iloc[-1]['sequence']

    mat = make_mutation_matrix(seq_gen1, seq_gen100)
    n_changes = int(mat.sum())

    cmap = LinearSegmentedColormap.from_list('mut', ['white', AL_COLORS[rate]])
    im = ax.imshow(mat.T, aspect='auto', cmap=cmap, vmin=0, vmax=1,
                   interpolation='nearest', extent=[0, 200, -0.5, 3.5])
    ax.set_yticks([0, 1, 2, 3])
    ax.set_yticklabels(BASE_ORDER, fontsize=9)
    ax.set_ylabel(f'rate={rate}', fontsize=10)
    ax.set_title(f'rate={rate}: {n_changes} positions changed (gen 1 → gen 100)', fontsize=9)

axes[-1].set_xlabel('Position (bp)', fontsize=11)
plt.tight_layout()
plt.savefig(os.path.join(OUT_DIR, "fig3_adalead_mutation_map.png"), dpi=150, bbox_inches='tight')
plt.close()
print("  Saved fig3_adalead_mutation_map.png")

# ── Figure 4: ISM mutation map (positive control) ─────────────────────────────
print("Generating Figure 4: ISM mutation map...")

N_SEEDS_TO_SHOW = 4
ism_seeds_ordered = [
    "random_seed0", "random_seed42", "endogenous_sox19a", "endogenous_mbd3b"
]
ism_colors_map = {s: ISM_SEEDS[s][1] for s in ism_seeds_ordered if s in ISM_SEEDS}

fig, axes = plt.subplots(len(ism_seeds_ordered), 1, figsize=(14, 8), sharex=True)
fig.suptitle("ISM: accepted mutations over 100 rounds\n(color = Δlog-gap at each accepted mutation)",
             fontsize=11, fontweight='bold')

for ax, seed in zip(axes, ism_seeds_ordered):
    if seed not in ism_dfs:
        ax.set_visible(False)
        continue
    df = ism_dfs[seed]

    # Build delta-specificity matrix
    delta_mat = np.full((200, 4), np.nan)
    prev_spec = df.iloc[0]['specificity']
    for _, row in df.iterrows():
        pos  = int(row['position'])
        base = str(row['base'])
        if base not in BASE_IDX:
            continue
        delta = float(row['specificity']) - prev_spec
        delta_mat[pos, BASE_IDX[base]] = max(delta, 0)  # show positive contributions
        prev_spec = float(row['specificity'])

    # Mask NaN
    masked = np.ma.masked_invalid(delta_mat)
    cmap = LinearSegmentedColormap.from_list('ism', ['white', ism_colors_map.get(seed, '#333333')])
    ax.imshow(masked.T, aspect='auto', cmap=cmap, vmin=0, vmax=0.05,
              interpolation='nearest', extent=[0, 200, -0.5, 3.5])
    ax.set_yticks([0, 1, 2, 3])
    ax.set_yticklabels(BASE_ORDER, fontsize=9)
    n_muts = len(df)
    final_score = df['specificity'].iloc[-1]
    label = seed.replace('endogenous_', 'endo: ').replace('random_', 'rand: seed=')
    ax.set_ylabel(label, fontsize=8)
    ax.set_title(f'{label} | {n_muts} accepted mutations | final score={final_score:.4f}', fontsize=8)

axes[-1].set_xlabel('Position (bp)', fontsize=11)
plt.tight_layout()
plt.savefig(os.path.join(OUT_DIR, "fig4_ism_mutation_map.png"), dpi=150, bbox_inches='tight')
plt.close()
print("  Saved fig4_ism_mutation_map.png")

# ── Figure 5: Pairwise Hamming distances between initial 8 ISM seeds ──────────
print("Generating Figure 5: pairwise Hamming distances...")

seed_names = list(ism_dfs.keys())
final_seqs = {}
for seed in seed_names:
    opt = os.path.join(ISM_DIR, seed, "optimized_sequence.txt")
    final_seqs[seed] = open(opt).read().strip()

n = len(seed_names)
hamming = np.zeros((n, n))
for i, s1 in enumerate(seed_names):
    for j, s2 in enumerate(seed_names):
        hamming[i, j] = sum(a != b for a, b in zip(final_seqs[s1], final_seqs[s2]))

short_names = []
for s in seed_names:
    s2 = s.replace('endogenous_si:ch211-212k18.5', 'endo_si:..')
    s2 = s2.replace('endogenous_', 'endo_')
    s2 = s2.replace('random_', 'r')
    short_names.append(s2)

fig, ax = plt.subplots(figsize=(7, 6))
im = ax.imshow(hamming, cmap='YlOrRd', vmin=0, vmax=200)
ax.set_xticks(range(n)); ax.set_xticklabels(short_names, rotation=45, ha='right', fontsize=8)
ax.set_yticks(range(n)); ax.set_yticklabels(short_names, fontsize=8)
for i in range(n):
    for j in range(n):
        ax.text(j, i, f'{int(hamming[i,j])}', ha='center', va='center', fontsize=7,
                color='white' if hamming[i,j] > 120 else 'black')
plt.colorbar(im, ax=ax, label='Hamming distance (bp different out of 200)')
ax.set_title("Pairwise Hamming distances between 8 ISM-optimized seeds\n"
             "(diverse in sequence space, similar in fitness)", fontsize=10)
plt.tight_layout()
plt.savefig(os.path.join(OUT_DIR, "fig5_hamming_distances.png"), dpi=150, bbox_inches='tight')
plt.close()
print("  Saved fig5_hamming_distances.png")

print(f"\nAll figures saved to: {OUT_DIR}")

# ── Figure 6: Pareto front — log-gap vs target_activity ──────────────────────
print("Generating Figure 6: Pareto scatter (log-gap vs target_activity)...")

fig, ax = plt.subplots(figsize=(7, 6))

# ISM: collect ALL rounds from all 8 seeds (full trajectory, not just final)
for seed, (stype, color) in ISM_SEEDS.items():
    if seed not in ism_dfs:
        continue
    df = ism_dfs[seed]
    marker = 'o' if stype == 'random' else 's'
    # Plot every accepted round as a faint point, final round highlighted
    ax.scatter(df['target_mean'], df['specificity'],
               color=color, alpha=0.15, s=8, marker=marker, zorder=2)
    # Final point — larger, full opacity
    final = df.iloc[-1]
    label = seed.replace('endogenous_','endo: ').replace('random_seed','r')
    ax.scatter(final['target_mean'], final['specificity'],
               color=color, s=80, marker=marker, edgecolors='black',
               linewidths=0.6, zorder=4, label=label)

# AdaLead: all 4 runs — every generation's best
for rate, df in al_dfs.items():
    if rate == 0.1:
        continue  # skip 30-gen baseline
    ax.scatter(df['target_mean'], df['specificity'],
               color=AL_COLORS[rate], alpha=0.25, s=10, marker='^', zorder=3)
    final = df.iloc[-1]
    ax.scatter(final['target_mean'], final['specificity'],
               color=AL_COLORS[rate], s=100, marker='^', edgecolors='black',
               linewidths=0.6, zorder=5, label=f'AdaLead rate={rate} (final)')

# Legend separators
from matplotlib.lines import Line2D
legend_extras = [
    Line2D([0],[0], marker='o', color='w', markerfacecolor='gray',
           markersize=8, label='ISM random (final = large)'),
    Line2D([0],[0], marker='s', color='w', markerfacecolor='gray',
           markersize=8, label='ISM endogenous (final = large)'),
    Line2D([0],[0], marker='^', color='w', markerfacecolor='steelblue',
           markersize=8, label='AdaLead (final = large)'),
]

handles, labels = ax.get_legend_handles_labels()
ax.legend(handles=handles + legend_extras, labels=labels + [h.get_label() for h in legend_extras],
          fontsize=7, loc='lower right', ncol=2, framealpha=0.9)

ax.set_xlabel('Target activity (mean DanioDecima prediction, MHB)', fontsize=11)
ax.set_ylabel('Specificity (log-gap)', fontsize=11)
ax.set_title('Pareto front: log-gap vs target activity\nISM (circles/squares) vs AdaLead (triangles)',
             fontsize=11, fontweight='bold')
ax.axvline(0, color='gray', lw=0.5, ls=':')
ax.axhline(0, color='gray', lw=0.5, ls=':')

plt.tight_layout()
plt.savefig(os.path.join(OUT_DIR, "fig6_pareto_scatter.png"), dpi=150, bbox_inches='tight')
plt.close()
print("  Saved fig6_pareto_scatter.png")
print(f"\nAll figures: {OUT_DIR}")
