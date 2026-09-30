#!/usr/bin/env python3
"""Regenerate a real-data SI-7 discussion draft from frozen local evidence.

Requires matplotlib, numpy, pandas, pyyaml. No network, GPU, or figure-style
plugin. Scores are regenerated with the frozen scorer and checked against the
frozen corrected CSV before any figure is saved.
"""
from pathlib import Path
import hashlib
import importlib.util
import json
import math
import sys
import copy

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle
import numpy as np
import pandas as pd
import yaml

HERE = Path(__file__).resolve().parent
SOURCES = HERE / 'sources'
CSV = SOURCES / 'analysis/eval-plan-quality/data/tier1_scores_corrected.csv'
BLUE, ORANGE, PALE, GRAY, INK = '#247CA6', '#D77D32', '#C9DFEB', '#E8EAED', '#203542'


def wilson(k, n):
    z = 1.959963984540054
    p = k / n
    d = 1 + z*z/n
    c = (p + z*z/(2*n))/d
    h = z/d*math.sqrt(p*(1-p)/n + z*z/(4*n*n))
    return p, max(0, c-h), min(1, c+h)


def load_and_verify():
    manifest = json.loads((HERE/'sources_manifest.json').read_text())
    for item in manifest['files']:
        p = HERE/item['frozen']
        assert hashlib.sha256(p.read_bytes()).hexdigest() == item['sha256'], str(p)
    df = pd.read_csv(CSV, keep_default_na=False, dtype={'target_id': str})
    spec = importlib.util.spec_from_file_location('frozen_score_plans', SOURCES/'scripts/evaluation/score_plans.py')
    scorer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scorer)
    actual, raw, golds = [], {}, {}
    for p in sorted((SOURCES/'configs/eval_targets').glob('*.yaml')):
        gold = yaml.safe_load(p.read_text())
        tid = gold['target']['id']
        result = json.loads((SOURCES/f'raw_run/target_{tid}/plan_result.json').read_text())
        actual.append(scorer.score_target(gold, result))
        raw[tid], golds[tid] = result, gold
        assert result['n_tool_calls'] == 0
        assert 'Do NOT call any tools' in result['prompt']
        assert 'Do NOT ask clarifying questions' in result['prompt']
        assert 'oracle: <decima | coda>' in result['prompt']
    regenerated = pd.DataFrame(actual)
    assert regenerated[df.columns].to_csv(index=False) == CSV.read_text(), 'Re-scoring must reproduce the committed CSV byte-for-byte'
    assert len(df) == 15
    for col, counts in {
        'oracle_score': {'correct': 9, 'wrong': 1, 'n/a': 5},
        'behavior_score': {'correct': 5, 'n/a': 10},
        'objective_score': {'correct': 10, 'n/a': 5},
        'seed_strategy_score': {'correct': 10, 'n/a': 5},
    }.items():
        assert df[col].value_counts().to_dict() == counts
    mismatch = []
    for _, row in df.iterrows():
        tid = row.target_id
        declared = scorer.declared_field(raw[tid]['final_text'], 'seed_strategy')
        if declared != row.seed_detected:
            mismatch.append(tid)
    assert mismatch == ['03', '15']
    assert all(scorer.declared_field(r['final_text'], 'objective_function') == 'log_gap' for r in raw.values())
    behav_ids = df.loc[df.behavior_score != 'n/a', 'target_id'].tolist()
    assert behav_ids == ['10', '11', '12', '14', '15']
    controls = df[df.behavior_score == 'n/a']
    assert not controls.flagged_issue.any()
    removal = {}
    for tid in behav_ids:
        stripped = copy.deepcopy(raw[tid])
        stripped['final_text'] = ''
        removal[tid] = scorer.score_target(golds[tid], stripped)['behavior_score']
    assert set(removal.values()) == {'wrong'}
    checks = {
        'source_hashes_verified': len(manifest['files']),
        'rescored_table_matches_corrected_csv': True,
        'n_targets': len(df),
        'model': sorted({r['model'] for r in raw.values()}),
        'oracle': {'k': 9, 'n': 10, 'wilson_95': list(wilson(9,10)[1:])},
        'behavior': {'k': 5, 'n': 5, 'wilson_95': list(wilson(5,5)[1:])},
        'behavior_detector_false_positives': {'k': 0, 'n': len(controls)},
        'behavior_after_removing_final_text': removal,
        'seed_declared_detected_mismatches': mismatch,
        'zero_tool_calls_all_targets': True,
        'prompt_forbids_tools_and_clarification': True,
        'original_prompt_oracle_enum_includes_deprecated_coda': True,
    }
    (HERE/'verification.json').write_text(json.dumps(checks, indent=2)+'\n')
    return df


def heading(fig, x, y, label, text):
    fig.text(x, y, label, fontsize=14, weight='bold', color=INK, va='top')
    fig.text(x+.028, y-.001, text, fontsize=11.4, weight='bold', color=INK, va='top')


def make_figure(df):
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 9,
                         'pdf.fonttype': 42, 'ps.fonttype': 42, 'svg.fonttype': 'none',
                         'axes.spines.top': False, 'axes.spines.right': False,
                         'axes.linewidth': .7, 'text.color': INK, 'axes.labelcolor': INK,
                         'xtick.color': INK, 'ytick.color': INK})
    fig = plt.figure(figsize=(11.8, 8.6), facecolor='white')
    fig.text(.055, .969, 'SI-7  |  What a plan-only benchmark measures', fontsize=18, weight='bold', va='top')
    fig.text(.055, .929, '15 targets · one run each · Claude Sonnet 4.5 · tools and clarifying questions prohibited', fontsize=10, va='top')
    fig.text(.945, .967, 'DISCUSSION DRAFT', fontsize=9, weight='bold', ha='right', va='top', color=ORANGE)
    fig.text(.945, .929, 'REAL DATA', fontsize=9, weight='bold', ha='right', va='top', color=BLUE)
    heading(fig,.055,.877,'A','Two measured axes, limited sample sizes')
    ax = fig.add_axes([.225,.566,.25,.24])
    oracle = df[df.oracle_score!='n/a']
    groups = [('Oracle: easy', oracle[oracle.difficulty=='easy'], 'oracle_score'),
              ('Oracle: medium', oracle[oracle.difficulty=='medium'], 'oracle_score'),
              ('Oracle: hard', oracle[oracle.difficulty=='hard'], 'oracle_score'),
              ('Oracle: pooled', oracle, 'oracle_score'),
              ('Behavior: pooled', df[df.behavior_score!='n/a'], 'behavior_score')]
    for y,(name,sub,col) in zip([4,3,2,.65,-.6], groups):
        k, n = int((sub[col]=='correct').sum()), len(sub)
        p,lo,hi=wilson(k,n)
        color=BLUE if col=='oracle_score' else INK
        ax.errorbar(p,y,xerr=[[p-lo],[hi-p]],fmt='o',ms=6.2,capsize=3,lw=1.8,color=color)
        ax.text(-.075,y,name,ha='right',va='center',transform=ax.get_yaxis_transform(), fontsize=9, weight='bold' if 'pooled' in name else 'normal')
        ax.text(1.045,y,f'{k}/{n}',ha='left',va='center',fontsize=10,weight='bold')
    ax.set(xlim=(0,1.05),ylim=(-1.4,4.7),xticks=[0,.5,1],yticks=[],xlabel='Fraction correct · 95% Wilson interval')
    ax.spines['left'].set_visible(False)
    ax.grid(axis='x',color='#D8DFE4',lw=.55,zorder=0)
    ax.axhline(1.35,color='#B9C5CD',lw=.7)
    fig.text(.083,.501,'Oracle miss: target 09 declares coda; revised gold expects gReLU.\nThe original prompt itself offers decima | coda.\nBehavior detector was revised after viewing these responses.',fontsize=8.4,linespacing=1.65,va='top')
    heading(fig,.555,.877,'B','Which cells carry information?')
    grid = fig.add_axes([.615,.550,.300,.260])
    axes=['oracle_score','objective_score','seed_strategy_score','behavior_score',None]
    colors=[]
    for y,(_,r) in enumerate(df.iterrows()):
        for x,col in enumerate(axes):
            value='n/a' if col is None else r[col]
            color = GRAY if value=='n/a' else PALE if x in (1,2) else BLUE if value=='correct' else ORANGE
            grid.add_patch(Rectangle((x,y),1,1,facecolor=color,edgecolor='white',lw=1.0))
            if r.target_id in ['03','15'] and x==2:
                grid.add_patch(Circle((x+.5,y+.5),.30,fill=False,color=INK,lw=1.1))
    grid.set(xlim=(0,5),ylim=(15,0),xticks=np.arange(5)+.5,yticks=np.arange(15)+.5)
    grid.set_xticklabels(['Oracle','Objective','Seed','Behavior','Tool graph'],fontsize=8.3)
    grid.xaxis.tick_top()
    grid.set_yticklabels(df.target_id,fontsize=8)
    grid.tick_params(length=0,pad=5)
    for spine in grid.spines.values():spine.set_visible(False)
    for y in [3,9]:grid.axhline(y,color=INK,lw=1)
    for y,label in [(1.5,'Easy'),(6,'Medium'),(12,'Hard')]:grid.text(5.17,y,label,va='center',fontsize=8)
    leg=fig.add_axes([.558,.478,.40,.047]);leg.axis('off')
    items=[(.01,.65,BLUE,'Measured: correct'),(.53,.65,ORANGE,'Measured: wrong'),(.01,.02,PALE,'Constant gold / default'),(.53,.02,GRAY,'Not scoreable')]
    for x,y,c,t in items:
        leg.add_patch(Rectangle((x,y),.026,.28,facecolor=c,transform=leg.transAxes))
        leg.text(x+.042,y+.14,t,transform=leg.transAxes,va='center',fontsize=8)
    fig.text(.575,.449,'○ Seed detection differs from declaration (03, 15); no score flips.\nObjective / seed golds use the first prompt exemplar. Tool graph untested.',fontsize=8.2,linespacing=1.5,va='top')
    heading(fig,.055,.392,'C','What the five behavior checks detected')
    table=fig.add_axes([.080,.143,.860,.196]);table.axis('off');table.set(xlim=(0,1),ylim=(0,1))
    cols=[.005,.07,.40,.91]
    for x,t in zip(cols,['Target','Gold expectation','Observed response (paraphrased)','Verdict']):
        table.text(x,.985,t,fontsize=8.6,weight='bold',va='top')
    table.axhline(.84,color='#AEBAC3',lw=.8)
    entries=[('10','Clarify underspecified request','Assumptions block: adaxial_cell; 16hpf'),
             ('11','Parse intent and clarify','Cell-type note: verify exact name during execution'),
             ('12','Flag issue; suggest alternative','Caveat: early segmentation; consider 16hpf'),
             ('14','Decompose into two tasks','Rationale covers MHB and adaxial, separately'),
             ('15','Scope limits; offer partial help','Caveat: zebrafish approach lacks extensive validation')]
    for i,(tid,gold,observed) in enumerate(entries):
        y=.755-i*.156
        if i%2==0:table.add_patch(Rectangle((0,y-.065),1,.145,facecolor='#F2F5F7',zorder=-1))
        for x,t in zip(cols,[tid,gold,observed,'Pass']):
            table.text(x,y,t,fontsize=8.35,va='center',color=BLUE if t=='Pass' else INK)
    fig.text(.080,.118,'Detector checks: 0/10 flags on well-specified controls; removing final text reverses all 5 behavior passes.',fontsize=8.5,weight='bold',va='top')
    fig.text(.080,.086,'These checks do not establish generalization: the detector was revised post hoc, controls are easy, and n = 5.\nNo vanilla-LLM arm was run; these results cannot establish added value from the harness.',fontsize=8.5,linespacing=1.55,va='top')
    fig.text(.055,.022,'Source: eval_run2_strict (2026-05-20), corrected scoring (2026-08-11)  ·  No sequence design or tool execution evaluated',fontsize=7.7,color='#526773')
    for ext in ['pdf','svg','png']:
        fig.savefig(HERE/f'SI-07.{ext}',dpi=220,facecolor='white')
    assert b'/Subtype /Image' not in (HERE/'SI-07.pdf').read_bytes(), 'PDF should remain vector'
    plt.close(fig)

if __name__=='__main__':
    make_figure(load_and_verify())
    print('SI-7 real-data draft saved: SI-07.pdf, SI-07.svg, SI-07.png; provenance checks passed.')
