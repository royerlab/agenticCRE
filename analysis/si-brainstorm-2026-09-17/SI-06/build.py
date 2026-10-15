#!/usr/bin/env python3
"""Rebuild SI-6 from frozen, observed candidate-level data; CPU only.

Usage: python build.py
Dependencies: numpy, pandas, scipy, matplotlib.
No fitted or synthetic observations are created.
"""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

HERE = Path(__file__).resolve().parent
DATA = HERE / 'data'
MODELS = ['zebrahub', 'daniocell']
MODEL_NAMES = {'zebrahub': 'Zebrahub', 'daniocell': 'DanioCell'}
ORDER = ['midbrain_hindbrain_boundary', 'epidermis', 'neural_crest',
         'hemangioblasts', 'hindbrain', 'optic_cup', 'hatching_gland']
LABELS = ['MHB', 'Epidermis', 'Neural crest', 'Hemangioblasts',
          'Hindbrain', 'Optic cup', 'Hatching gland']
COLORS = ['#604B9E', '#D4872C', '#168574', '#B94853', '#4789AE', '#948535', '#8E6475']
COLOR = dict(zip(ORDER, COLORS))
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10,
    'axes.titlesize': 12, 'axes.labelsize': 10, 'axes.spines.top': False,
    'axes.spines.right': False, 'axes.edgecolor': '#A2AAB2',
    'axes.labelcolor': '#273B4B', 'text.color': '#273B4B',
    'xtick.color': '#455866', 'ytick.color': '#455866',
    'pdf.fonttype': 42, 'ps.fonttype': 42, 'svg.fonttype': 'none',
    'savefig.facecolor': 'white'})

def main():
    df = pd.read_csv(DATA / 'all_peaks_cross_tissue.csv')
    assert len(df) == 280 and not df.duplicated(['tissue', 'model', 'peak_id']).any()
    assert df[['v3_zscore', 'decima_log_gap']].notna().all().all()
    assert df.groupby(['tissue', 'model']).size().eq(20).all()
    np.testing.assert_allclose(np.log(df.decima_target_mean + .01) -
        np.log(df.decima_background_mean + .01), df.decima_log_gap, atol=1e-12)
    pooled, within = [], []
    for model in MODELS:
        g = df[df.model == model]
        rho, p = spearmanr(g.v3_zscore, g.decima_log_gap)
        pooled.append({'model': model, 'n': len(g), 'rho': rho, 'p': p})
        for tissue in ORDER:
            x = g[g.tissue == tissue]
            rho, p = spearmanr(x.v3_zscore, x.decima_log_gap)
            within.append({'tissue': tissue, 'model': model, 'n': len(x),
                'timepoint': x.target_timepoint.iloc[0], 'rho': rho, 'p': p})
    within = pd.DataFrame(within)
    # Benjamini-Hochberg across all fourteen within-tissue hypotheses.
    order = np.argsort(within.p.to_numpy())
    adjusted = np.minimum.accumulate((within.p.to_numpy()[order] * len(within) /
        np.arange(1, len(within) + 1))[::-1])[::-1]
    within['q_bh_14'] = np.nan
    within.loc[order, 'q_bh_14'] = np.minimum(adjusted, 1)
    within.to_csv(DATA / 'correlations_recomputed.csv', index=False)
    result = {'pooled': pooled, 'within_tissue_tests': len(within),
        'nominal_p_lt_005': int((within.p < .05).sum()),
        'bh_q_lt_005': int((within.q_bh_14 < .05).sum()),
        'method': 'scipy.stats.spearmanr, two-sided asymptotic p-values; BH across 14 within-tissue tests'}
    (DATA / 'statistics.json').write_text(json.dumps(result, indent=2) + '\n')

    fig = plt.figure(figsize=(15.5, 7.2), facecolor='white')
    fig.text(.055, .950, 'SI-6  |  Accessibility rank and predicted expression specificity',
             fontsize=19, weight='bold', va='top')
    fig.text(.055, .905, 'Observed association depends on checkpoint and level of pooling',
             fontsize=12, color='#5B6D79', va='top')
    fig.text(.945, .985, 'DISCUSSION DRAFT  •  REAL DATA', ha='right', va='top',
             fontsize=9, weight='bold', color='#8C5F1E')
    axes = [fig.add_axes([.070, .34, .235, .43]),
            fig.add_axes([.370, .34, .235, .43]),
            fig.add_axes([.755, .34, .200, .43])]
    y0, y1 = min(-2.0, df.decima_log_gap.min() - .2), df.decima_log_gap.max() + .35
    for i, (model, ax) in enumerate(zip(MODELS, axes[:2])):
        g = df[df.model == model]
        for tissue in ORDER:
            x = g[g.tissue == tissue]
            ax.scatter(x.v3_zscore, x.decima_log_gap, s=34, color=COLOR[tissue],
                       edgecolors='white', linewidths=.45, alpha=.85, zorder=3)
        ax.axhline(0, color='#9AA8B4', lw=.8, linestyle='--')
        ax.set(xlabel='Accessibility score (V3 z-score)',
               ylabel='Predicted expression specificity\nlog(T + 0.01) − log(B + 0.01)',
               xlim=(0, 250), ylim=(y0, y1))
        ax.set_xticks([0, 50, 100, 150, 200, 250])
        ax.grid(axis='y', color='#E9EDF0', lw=.65)
        ax.set_axisbelow(True)
        ax.text(-.18, 1.20, chr(65 + i), transform=ax.transAxes,
                fontsize=17, weight='bold')
        ax.text(0, 1.20, MODEL_NAMES[model] + ' checkpoint', transform=ax.transAxes,
                fontsize=13, weight='bold')
        stage = '16 hpf; epidermis / hindbrain: 19 hpf' if model == 'zebrahub' else '14–21 hpf stage bin'
        ax.text(0, 1.12, stage, transform=ax.transAxes, fontsize=9, color='#5B6D79')
        stats = pooled[i]
        ptext = f'{stats["p"]:.3f}' if stats['p'] >= .001 else f'{stats["p"]:.2e}'
        ax.text(0, 1.025, f'Pooled ρ = {stats["rho"]:+.3f}  |  p = {ptext}  |  n = {stats["n"]}',
                transform=ax.transAxes, va='bottom', fontsize=9)
    ax = axes[2]
    ax.axvline(0, color='#9AA8B4', lw=1, linestyle='--')
    model_style = [('zebrahub', -.15, 'o', '#246B8E'), ('daniocell', .15, 's', '#C37B26')]
    for model, offset, marker, color in model_style:
        s = within[within.model == model].set_index('tissue').loc[ORDER]
        ax.scatter(s.rho, np.arange(7) + offset, s=48, marker=marker, color=color,
                   edgecolors='white', linewidths=.6, zorder=3)
        for j, (_, row) in enumerate(s.iterrows()):
            if row.p < .05:
                ax.text(row.rho + .045, j + offset, '*', fontsize=17,
                        weight='bold', va='center', color=color)
    ax.set(yticks=np.arange(7), yticklabels=LABELS, xlim=(-.6, .65),
           ylim=(6.6, -.6), xlabel='Within-tissue Spearman ρ')
    ax.set_xticks([-.5, 0, .5])
    ax.grid(axis='y', color='#EEF1F3', linewidth=.7)
    ax.set_axisbelow(True)
    ax.tick_params(axis='y', length=0, pad=8)
    ax.text(-.17, 1.20, 'C', transform=ax.transAxes, fontsize=17, weight='bold')
    ax.text(0, 1.20, 'Within each tissue', transform=ax.transAxes,
            fontsize=13, weight='bold')
    ax.text(0, 1.12, '20 selected peaks per tissue × checkpoint', transform=ax.transAxes,
            fontsize=9, color='#5B6D79')
    mh = [Line2D([], [], marker=m, color=c, ls='', markersize=7,
            label=MODEL_NAMES[k]) for k, off, m, c in model_style]
    ax.legend(handles=mh, loc='upper center', bbox_to_anchor=(.45, -.21),
              ncol=2, frameon=False, fontsize=9, handletextpad=.35, columnspacing=1.0)
    th = [Line2D([], [], marker='o', color=COLOR[t], ls='', markersize=6,
                 label=l) for t, l in zip(ORDER, LABELS)]
    fig.legend(handles=th, loc='center', bbox_to_anchor=(.35, .245),
               ncol=4, frameon=False, fontsize=9, columnspacing=1.2, handletextpad=.35)
    fig.text(.755, .212, '* Optic cup / DanioCell: p = 0.045\n0 / 14 pass BH correction at q < 0.05',
             fontsize=9, color='#5B6D79', va='top')
    # Bottom interpretation box keeps the claim attached to the plots in exports.
    fig.add_artist(plt.Rectangle((.055, .072), .90, .10,
        transform=fig.transFigure, color='#F1F5F7', ec='none'))
    fig.text(.069, .145, 'Pooling deserves care.', fontsize=11, weight='bold', va='top')
    fig.text(.205, .145,
        'DanioCell has a positive pooled association; within-tissue evidence is limited in these selected peaks.',
        fontsize=10.5, va='top')
    fig.text(.069, .110,
        'Legacy pIGLET14a + EBFP scaffold  •  200 bp motif-centered windows  •  7 tissues × 20 peaks × 2 checkpoints',
        fontsize=9.5, color='#5B6D79', va='top')
    for ext in ('pdf', 'png', 'svg'):
        fig.savefig(HERE / f'SI-06.{ext}', dpi=220)
    plt.close(fig)
    print(json.dumps(result, indent=2))

if __name__ == '__main__':
    main()
