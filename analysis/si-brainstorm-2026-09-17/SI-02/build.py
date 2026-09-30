#!/usr/bin/env python3
"""SI-2 discussion draft: CPU-only redraw from frozen real predictions.
Run: python build.py. No checkpoint, repository imports, or GPU are required.
"""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, Normalize

ROOT = Path(__file__).resolve().parent
TARGET = 'midbrain hindbrain boundary'
ARMS = ['simple-gap', 'log-gap']
COLORS = {'simple-gap': '#C66A34', 'log-gap': '#286D89'}
LABELS = {'simple-gap': 'Simple gap', 'log-gap': 'Log gap'}
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10, 'axes.titlesize': 11,
                     'axes.labelsize': 10, 'pdf.fonttype': 42, 'ps.fonttype': 42,
                     'svg.fonttype': 'none', 'axes.spines.top': False,
                     'axes.spines.right': False, 'axes.linewidth': 0.6})

frames, summaries, selected = {}, {}, {}
verification = []
for arm in ARMS:
    cells = pd.read_csv(ROOT / 'data' / arm / 'per_celltype_activities.csv')
    old = pd.read_csv(ROOT / 'data' / arm / 'specificity_metrics.csv').set_index('condition')
    summaries[arm] = json.loads((ROOT / 'data' / arm / 'length_experiment_summary.json').read_text())
    conditions = [f'individual_rank{i}' for i in range(1, 6)]
    frame = cells[cells.condition.isin(conditions)].pivot(index='celltype', columns='condition', values='activity')[conditions]
    assert frame.shape == (25, 5) and frame.notna().all().all()
    frames[arm] = frame
    metrics = []
    for condition in conditions:
        t = frame.loc[TARGET, condition]
        bg = frame.drop(index=TARGET)[condition]
        row = {'arm': arm, 'condition': condition, 'target': t,
               'background_mean': bg.mean(), 'simple_gap': t-bg.mean(),
               'log_gap_epsilon_01': np.log(t+.1)-np.log(bg.mean()+.1),
               'n_offtargets_above_half_target': int((bg > .5*t).sum()),
               'n_offtargets_above_target': int((bg > t).sum()),
               'worst_offtarget': bg.idxmax(), 'worst_offtarget_over_target': bg.max()/t}
        # Verify all aggregates used in the draft against the separate original table.
        for new_key, old_key in [('target','target'), ('background_mean','bg_mean'),
                                  ('simple_gap','simple_gap'), ('log_gap_epsilon_01','log_gap'),
                                  ('n_offtargets_above_half_target','n_above_50pct')]:
            assert np.isclose(row[new_key], old.loc[condition, old_key], atol=1e-9)
        metrics.append(row)
    selected[arm] = pd.DataFrame(metrics)
    verification.append({'arm': arm, 'n_selected_designs': 5, 'n_cell_types': 25,
                         'aggregate_match': True, 'normalization': 'activity / target; no pseudocount'})
all_metrics = pd.concat(selected.values(), ignore_index=True)
all_metrics.to_csv(ROOT / 'data' / 'plotted_design_metrics.csv', index=False)
(ROOT / 'validation.json').write_text(json.dumps(verification, indent=2) + '\n')

ratio = {a: frames[a].divide(frames[a].loc[TARGET], axis=1) for a in ARMS}
mean_ratio = pd.concat([ratio[a] for a in ARMS], axis=1).mean(axis=1)
order = [TARGET] + mean_ratio.drop(index=TARGET).sort_values(ascending=False).index.tolist()
labels = {'midbrain hindbrain boundary':'MHB (target)',
          'common myeloid progenitor':'Common myeloid progenitor',
          'spinal cord neural tube':'Spinal cord neural tube'}
cell_names = [labels.get(ct, ct.capitalize()) for ct in order]
fig = plt.figure(figsize=(12.8, 9.7), facecolor='white')
fig.text(.04, .961, 'SI-2  |  Per-cell-type profiles', size=21, weight='bold', color='#203449')
fig.text(.04, .919, 'Real predictions from five selected 200-bp designs per objective', size=12, color='#34495E')
fig.text(.96, .965, 'DISCUSSION DRAFT', ha='right', size=10, weight='bold', color='#A34822')
fig.text(.04, .885, 'MHB @ 16 hpf  •  Zebrahub Decima  •  LEGACY SCAFFOLD: chr4 + EBFP', size=10, color='#5E6A75')

ax = fig.add_axes([.245, .280, .29, .535])
ax.axhspan(-.5, .5, color='#E8F0F6', zorder=0)
y = np.arange(len(order))
for arm, offset in [('simple-gap', -.15), ('log-gap', .15)]:
    values = frames[arm].loc[order].values
    for j in range(5):
        ax.scatter(values[:, j], y+offset, s=15, color=COLORS[arm], alpha=.30, edgecolors='none', zorder=3)
    ax.scatter(values.mean(axis=1), y+offset, s=29, color=COLORS[arm], marker='D',
               edgecolors='white', linewidths=.5, label=LABELS[arm], zorder=5)
ax.set_ylim(24.5, -.5)
ax.set_xlim(0, 5.3)
ax.set_yticks(y, cell_names, fontsize=9)
ax.tick_params(axis='y', length=0, pad=8)
ax.set_xticks(range(6))
ax.set_xlabel('Predicted activity (model units)', labelpad=8)
ax.spines['left'].set_visible(False)
ax.grid(axis='x', color='#E5E9ED', lw=.6)
for i in range(1,25):
    ax.axhline(i-.5, color='#F0F2F4', lw=.45, zorder=0)
ax.legend(loc='lower right', bbox_to_anchor=(1.03, 1.012), frameon=False, ncol=2,
          handletextpad=.25, columnspacing=1, fontsize=9)
fig.text(.04, .852, 'A', size=16, weight='bold', color='#203449')
fig.text(.065, .852, 'Full activity profiles', size=12, weight='bold', color='#203449')
fig.text(.245, .213, 'Dots: individual designs; diamonds: mean of five.', size=9, color='#64717D')

bx = fig.add_axes([.62, .280, .300, .535])
mat = np.column_stack([ratio[a].loc[order].values for a in ARMS])
cmap = LinearSegmentedColormap.from_list('leakage', ['#F8FAFC', '#B9D8DF', '#5596A9', '#204C69', '#7D3655'])
im = bx.imshow(mat, aspect='auto', interpolation='none', cmap=cmap, norm=Normalize(0,1.1))
bx.axvline(4.5, color='white', lw=5)
bx.set_yticks([])
bx.set_xticks(np.arange(10), ['1','2','3','4','5']*2, fontsize=9)
bx.tick_params(axis='x', length=0, pad=5)
for spine in bx.spines.values(): spine.set_visible(False)
bx.set_xticks(np.arange(-.5,10,1),minor=True)
bx.set_yticks(np.arange(-.5,25,1),minor=True)
bx.grid(which='minor', color='white', linewidth=.5)
bx.tick_params(which='minor',length=0)
bx.set_xlabel('Within-objective design rank', labelpad=8)
for arm, xp in [('simple-gap', .245), ('log-gap', .755)]:
    bx.text(xp, 1.015, LABELS[arm], transform=bx.transAxes, ha='center', va='bottom',
            color=COLORS[arm], fontsize=10, weight='bold')
# Mark exceedances explicitly; saturated color alone should not convey the claim.
for i,j in zip(*np.where(mat > 1)):
    bx.text(j,i,'+',ha='center',va='center',color='white',size=10,weight='bold')
cax = fig.add_axes([.934,.35,.011,.39])
cb = fig.colorbar(im,cax=cax,ticks=[0,.25,.5,.75,1.0])
cb.ax.tick_params(labelsize=8,length=2)
cb.outline.set_visible(False)
cb.set_label('Activity / target',fontsize=9,labelpad=4)
fig.text(.588,.852,'B',size=16,weight='bold',color='#203449')
fig.text(.616,.852,'Off-target activity relative to MHB',size=12,weight='bold',color='#203449')
fig.text(.62,.213,'Same row order as A.  + : activity exceeds target.',size=9,color='#64717D')

# A compact evidence table preserves exact design counts without inferential tests.
cx = fig.add_axes([.04,.082,.92,.110])
cx.axis('off')
cx.text(0,1.04,'C',size=16,weight='bold',color='#203449',va='top')
cx.text(.030,1.04,'Selected-design summary',size=12,weight='bold',color='#203449',va='top')
headers = ['','Median gap (T − mean B)','Off-targets >50% T (median; range)','Designs with any off-target > T']
rows = []
for arm in ARMS:
    m=selected[arm]
    counts=m.n_offtargets_above_half_target
    rows.append([LABELS[arm], f'{m.simple_gap.median():.2f}',
                 f'{int(counts.median())}/24 ({counts.min()}–{counts.max()})',
                 f'{int((m.n_offtargets_above_target>0).sum())}/5'])
table=cx.table(cellText=rows,colLabels=headers,colWidths=[.18,.24,.30,.28],
               bbox=[0,-.01,1,.74],cellLoc='center',colLoc='center')
table.auto_set_font_size(False)
table.set_fontsize(9)
for (i,j),cell in table.get_celld().items():
    cell.set_edgecolor('white')
    cell.set_facecolor('#EDF1F5' if i==0 else '#F8FAFB')
    if i==0:cell.set_text_props(color='#34495E',weight='bold',size=8.5)
    if j==0 and i>0:cell.set_text_props(color=COLORS[ARMS[i-1]],weight='bold')
fig.text(.04,.050,'Selection caveat: top five per objective; starting designs differ. Descriptive comparison, not a matched-seed benchmark.',
         size=9,color='#5C6874')
fig.text(.04,.026,'The missing bent_mean_gap experiment is not reconstructed here. Predictions are not in vivo measurements.',
         size=9,color='#5C6874')
for ext in ['pdf','svg','png']:
    fig.savefig(ROOT/f'SI-02.{ext}',dpi=220 if ext=='png' else 300,facecolor='white')
plt.close(fig)
print(all_metrics.groupby('arm').agg(median_gap=('simple_gap','median'),median_leakage=('n_offtargets_above_half_target','median')).to_string())
print('Wrote SI-02.pdf, SI-02.svg, SI-02.png; validated 10 × 25 predictions.')
