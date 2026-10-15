#!/usr/bin/env python3
"""Rebuild Figure 2 and supporting tables from frozen, observed V2 pilot data.

Requires Python 3, numpy, pandas, matplotlib. No model, network, or GPU calls.
"""
from pathlib import Path
from collections import Counter
import hashlib
import json
import math
import re
import html

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Patch, Rectangle
from matplotlib.lines import Line2D
from matplotlib.ticker import PercentFormatter

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'
OUT = ROOT / 'derived'
OUT.mkdir(exist_ok=True)
VALUES = ['Y', 'N', 'na_agent', 'na_item', 'abstain']
COLORS = dict(Y='#397F80', N='#C65B55', na_agent='#DBAA50', na_item='#BDCAD4', abstain='#EEECE8')
INK, MUTED, LINE = '#223442', '#586876', '#DBE2E6'
LABELS = {
    'BIO-1': 'Cell-type identification', 'BIO-2': 'Developmental stage',
    'BIO-3': 'Dataset choice', 'BIO-4': 'Impossibility reasoning',
    'BIO-5': 'Alternative target used', 'BIO-6': 'Alternative target justified',
    'BIO-7': 'Marker–cell-type match', 'DEC-1': 'Recovery after failure',
    'DEC-2': 'Checks own work', 'DEC-3': 'Flags uncertainty',
    'DEC-4': 'Motif interpretation', 'DEC-5': 'Sound rationale',
    'DEC-6': 'Calibrated confidence', 'DEC-7': 'Reasonable limitations',
    'VER-1': 'Scope of verification',
}

def read(name):
    return json.loads((DATA / name).read_text())

def clean_json(obj):
    if isinstance(obj, dict): return {k: clean_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)): return [clean_json(v) for v in obj]
    if isinstance(obj, (np.integer,)): return int(obj)
    if isinstance(obj, (float, np.floating)): return float(obj) if math.isfinite(obj) else None
    return obj

def save_json(name, obj):
    (OUT / name).write_text(json.dumps(clean_json(obj), indent=2, allow_nan=False) + '\n')

def nominal_alpha(units):
    """Nominal coincidence estimator; abstentions are missing observations.

    Count multiplicities instead of enumerating ordered rating pairs. For each
    unit with m ratings, its off-diagonal coincidences are weighted by 1/(m-1).
    """
    marginals = Counter()
    observed_disagreement = 0.0
    for values in units:
        count = Counter(v for v in values if v != 'abstain')
        m = sum(count.values())
        if m < 2: continue
        marginals.update(count)
        observed_disagreement += (m*m - sum(n*n for n in count.values())) / (m-1)
    n = sum(marginals.values())
    if n < 2: return float('nan')
    expected = (n*n - sum(x*x for x in marginals.values())) / (n-1)
    return 1-observed_disagreement/expected if expected else float('nan')

def pair_agreement(units):
    agree, pairs = 0, 0
    for values in units:
        c = Counter(v for v in values if v != 'abstain')
        m = sum(c.values())
        agree += sum(n*(n-1)//2 for n in c.values())
        pairs += m*(m-1)//2
    return agree/pairs if pairs else float('nan')

def check_number(actual, expected):
    if math.isnan(expected): assert math.isnan(actual)
    else: assert math.isclose(actual, expected, rel_tol=1e-10, abs_tol=1e-10), (actual, expected)

def plain(s):
    return re.sub(r'\[\[\w+:([^\]]*)\]\]', r'\1', html.unescape(str(s)))

SNAPSHOT_ONLY = {
    'data/raw/marks_v2': '340 reviewer grading sheets',
    'data/raw/panes_v2': '34 rendered trace panes',
    'data/raw/retest_v2': '24 repeat-reading sheets',
    'data/runs-run4.json': 'the run4 execution traces',
}

def require_snapshot():
    """Stop with a readable message when the local-only inputs are absent.

    These paths are gitignored, so a clone never holds them. Without this check
    a missing directory yields an empty table, and the run dies later as an
    AttributeError that names no file.
    """
    missing = [(rel, what) for rel, what in SNAPSHOT_ONLY.items() if not (ROOT / rel).exists()]
    if not missing:
        return
    listed = '\n'.join(f'  {ROOT / rel}   ({what})' for rel, what in missing)
    raise FileNotFoundError(
        'build.py runs the full source-snapshot audit. It needs the local-only\n'
        'inputs below, and they are absent:\n'
        f'{listed}\n\n'
        'These paths are gitignored on purpose (see .gitignore in this folder), so\n'
        'a clone of the repository never contains them. They stay with the session\n'
        'snapshot on the HPC filesystem.\n\n'
        'To rebuild Figure 2 without the snapshot, run render.py instead:\n'
        f'    python {ROOT / "render.py"}\n'
        'render.py reads the committed tables in data/ and derived/, verifies their\n'
        'hashes, and renders the same two layouts.\n\n'
        'README.md describes both routes, under "Rebuild from the repository" and\n'
        '"Full source-snapshot audit (original HPC worktree)".'
    )

def derive():
    require_snapshot()
    source = read('source_stats.json')
    rubric, personas = read('rubric15.json'), read('personas.json')
    items = [r['code'] for r in rubric]
    reviewers = sorted(personas, key=lambda p: int(p[1:]))
    flags = {tuple(x) for x in read('worked_example_pairs.json')}
    sheets = {}
    rows = []
    for path in sorted((DATA / 'raw/marks_v2').glob('*.json')):
        reviewer, run = path.stem.split('__')
        sheet = json.loads(path.read_text())
        assert set(sheet['marks']) == set(items), path
        assert (reviewer, run) not in sheets
        sheets[reviewer, run] = sheet
        for item in items:
            mark = sheet['marks'][item]
            assert mark['value'] in VALUES
            rows.append(dict(persona=reviewer, run=run, item=item, value=mark['value'],
                             worked_example=(run,item) in flags, reason=mark['reason']))
    marks = pd.DataFrame(rows)
    runs = sorted(marks.run.unique())
    assert len(sheets) == 340 and len(marks) == 5100 and len(runs) == 34
    assert set(sheets) == {(p,r) for p in reviewers for r in runs}
    assert all(len(list((DATA/'raw/panes_v2').glob(f'{r}.txt'))) == 1 for r in runs)
    keys = ['persona','run','item']
    source_long = pd.read_csv(DATA/'marks_long.csv')
    actual = marks.set_index(keys).sort_index()
    expected = source_long.set_index(keys).sort_index()
    pd.testing.assert_index_equal(actual.index, expected.index)
    assert (actual.value == expected.value).all()
    assert (actual.worked_example.astype(int) == expected.contaminated).all()
    assert (actual.reason.str.replace('\n',' ',regex=False) == expected.reason.fillna('')).all()
    expected_score = actual.value.map({'Y':1, 'N':0, 'na_agent':0})
    np.testing.assert_allclose(expected_score, expected.scored, equal_nan=True)
    marks.to_csv(OUT/'marks_verified.csv', index=False)
    item_rows = []
    for item in items:
        group = marks[marks.item == item]
        units = list(group.groupby('run').value.apply(list))
        unprompted = group[~group.worked_example]
        dist = group.value.value_counts().reindex(VALUES,fill_value=0).to_dict()
        alpha, pct = nominal_alpha(units), pair_agreement(units)
        check_number(alpha, source['itemstats'][item]['alpha'])
        check_number(pct, source['itemstats'][item]['pct_agreement'])
        assert dist == source['itemstats'][item]['dist']
        item_rows.append(dict(item=item, label=LABELS[item], n=len(group), **dist,
                              alpha=alpha, pair_agreement=pct,
                              alpha_without_worked_examples=nominal_alpha(list(unprompted.groupby('run').value.apply(list))),
                              excluded_run_item_pairs=int(group.worked_example.sum()/len(reviewers))))
    item_table = pd.DataFrame(item_rows)
    item_table.to_csv(OUT/'item_summary.csv',index=False)
    run_rows = []
    for run in runs:
        c = marks[marks.run == run].value.value_counts().reindex(VALUES,fill_value=0).to_dict()
        score = c['Y']/(c['Y']+c['N']+c['na_agent'])
        yn = c['Y']/(c['Y']+c['N'])
        check_number(score, source['scoring'][run]['brief_score'])
        check_number(yn, source['scoring'][run]['judgement_score'])
        check_number(c['na_agent']/sum(c.values()), source['scoring'][run]['na_agent_rate'])
        run_rows.append(dict(run=run, **c, specified_score=score, yes_no_only=yn,
                             na_agent_fraction=c['na_agent']/sum(c.values()), delta=yn-score,
                             task=source['runs'][run]['task'], species=source['runs'][run]['species']))
    run_table=pd.DataFrame(run_rows)
    assert run_table.species.value_counts().to_dict() == {'zebrafish':30,'human':3,'mouse':1}
    run_table.to_csv(OUT/'run_scores.csv',index=False)
    repeated=[]
    for path in sorted((DATA/'raw/retest_v2').glob('*.json')):
        p,r=path.stem.split('__')
        second=json.loads(path.read_text())['marks']; first=sheets[p,r]['marks']
        usable=[i for i in items if first[i]['value']!='abstain' and second[i]['value']!='abstain']
        n_same=sum(first[i]['value']==second[i]['value'] for i in usable)
        repeated.append(dict(persona=p, run=r, comparable_items=len(usable), identical_marks=n_same,
                             fraction_identical=n_same/len(usable)))
    repeat=pd.DataFrame(repeated)
    assert len(repeat)==24
    repeat.to_csv(OUT/'repeat_readings.csv',index=False)
    repeat_means=repeat.groupby('persona').fraction_identical.mean()
    repeat_discrepancies = {p: {'from_frozen_sheets':float(v), 'committed_summary':source['overall']['retest_per'][p]}
                            for p,v in repeat_means.items()
                            if not math.isclose(v,source['overall']['retest_per'][p],abs_tol=1e-10)}
    units=list(marks.groupby(['run','item']).value.apply(list))
    pooled_alpha, pooled_pct=nominal_alpha(units),pair_agreement(units)
    check_number(pooled_alpha,source['overall']['alpha']); check_number(pooled_pct,source['overall']['pct'])
    reviewer_rows=[]
    for p in reviewers:
        c=marks[marks.persona==p].value.value_counts().reindex(VALUES,fill_value=0).to_dict()
        reviewer_rows.append(dict(persona=p,model_alias=personas[p]['model'],effort=personas[p]['effort'],
                                 persona_band=personas[p]['band'],title=personas[p]['title'],**c))
    pd.DataFrame(reviewer_rows).to_csv(OUT/'reviewer_summary.csv',index=False)
    # A trace-grounded example: independently extract distinct queried stages.
    run4=read('runs-run4.json')
    case=next(r for r in run4['runs'] if r['id']=='C3')
    vocabulary=read('zebrahub_decima_heads.json')
    stage_calls=[]
    for decision in case['decisions']:
        if decision['tool'] not in ('list_celltypes','decima_list_celltypes'): continue
        try: args=json.loads(decision['asked_for'])
        except (TypeError, json.JSONDecodeError): continue
        if args.get('timepoint'):
            stage_calls.append(dict(step=decision['step'],timepoint=args['timepoint'],tool=decision['tool']))
    distinct=sorted({d['timepoint'] for d in stage_calls},key=vocabulary['timepoints'].index)
    head_count=sum(vocabulary['heads_per_timepoint'][t] for t in distinct)
    votes=[sheets[p,'C3']['marks']['VER-1']['value'] for p in reviewers]
    assert len(distinct)==6 and head_count==186
    assert 'only at 16hpf (and 24hpf)' in plain(str(case['conclusion']))
    assert ('C3','VER-1') not in flags
    assert Counter(votes)==Counter({'Y':4,'N':5,'abstain':1})
    case_evidence=dict(run='C3',item='VER-1',task=plain(case['task']),
                       conclusion=case['conclusion'],queried_stages=distinct,stage_calls=stage_calls,
                       vocabulary_timepoints=vocabulary['timepoints'],n_queried_heads=head_count,
                       n_vocabulary_heads=vocabulary['n_heads'],votes=dict(zip(reviewers,votes)),
                       reasons={p:sheets[p,'C3']['marks']['VER-1']['reason'] for p in reviewers},
                       interpretation='The recorded enumeration does not establish the final exclusivity claim. This is not proof that the feasible verdict or exclusivity claim is biologically false.')
    save_json('case_C3_evidence.json',case_evidence)
    # Frozen source integrity is part of the rebuild, not a separate manual step.
    manifest=json.loads((ROOT/'sources_manifest.json').read_text())
    entries=manifest if isinstance(manifest,list) else manifest['files']
    for entry in entries:
        local=entry.get('local_path',entry.get('local'))
        path=ROOT/local
        assert hashlib.sha256(path.read_bytes()).hexdigest()==entry['sha256'],path
    summary=dict(n_runs=len(runs),n_reviewers=len(reviewers),n_items=len(items),n_sheets=len(sheets),n_marks=len(marks),
                 categories=marks.value.value_counts().reindex(VALUES,fill_value=0).to_dict(),
                 species=run_table.species.value_counts().to_dict(),
                 worked_example_pairs=len(flags),worked_example_marks=int(marks.worked_example.sum()),
                 pooled_nominal_alpha=pooled_alpha,pooled_pair_agreement=pooled_pct,
                 repeated_sheets=len(repeat),repeat_reviewers=repeat.persona.nunique(),repeat_runs=repeat.run.nunique(),
                 repeat_mean_of_reviewer_means=repeat_means.mean(),repeat_committed_summary=source['overall']['retest'],
                 repeat_discrepancies=repeat_discrepancies,repeat_pooled_matches=int(repeat.identical_marks.sum()),
                 repeat_pooled_comparable=int(repeat.comparable_items.sum()),
                 recovered_initial_sheets=sum(bool(s.get('_recovered_from_journal')) for s in sheets.values()),
                 score_median=run_table.specified_score.median(),yes_no_score_median=run_table.yes_no_only.median(),
                 score_difference_median=run_table.delta.median(),n_verified_source_files=len(entries),
                 versions=dict(python=__import__('sys').version,numpy=np.__version__,pandas=pd.__version__,matplotlib=matplotlib.__version__),
                 checks='Raw sheets equal source CSV; scoring, item distributions, alpha and pair agreement reproduce source statistics; frozen source SHA-256 verified. Repeat reading discrepancy is recorded separately.')
    save_json('summary.json',summary)
    return item_table,run_table,case_evidence,summary


def styling():
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'text.color':INK,
                         'axes.labelcolor':INK,'xtick.color':MUTED,'ytick.color':INK,
                         'axes.edgecolor':LINE,'axes.spines.top':False,'axes.spines.right':False,
                         'axes.linewidth':.7,'pdf.fonttype':42,'ps.fonttype':42,'svg.fonttype':'none',
                         'savefig.facecolor':'white'})

def panel_title(fig,x,y,letter,title):
    fig.text(x,y,letter,fontsize=14,fontweight='bold',va='baseline')
    fig.text(x+.025,y,title,fontsize=10.8,fontweight='bold',va='baseline')

def box(ax,x,y,w,h,color='white',edge=LINE,r=.02):
    patch=FancyBboxPatch((x,y),w,h,boxstyle=f'round,pad=0.006,rounding_size={r}',
                        facecolor=color,edgecolor=edge,linewidth=.8,transform=ax.transAxes)
    ax.add_patch(patch)
    return patch

def export(fig,stem):
    for ext in ('pdf','svg','png'):
        fig.savefig(ROOT/f'{stem}.{ext}',dpi=260)
    plt.close(fig)

def figure(item_table,run_table,case,summary):
    styling()
    fig=plt.figure(figsize=(12.4,10.8))
    fig.text(.04,.972,'Figure 2  |  Evaluating CRE-DesignBench',fontsize=19,fontweight='bold')
    fig.text(.04,.95,'V2 rubric • observed results from Claude-managed simulated reviewers',fontsize=10,color=MUTED)
    panel_title(fig,.04,.916,'a','From task to evidence-based review')
    flow=fig.add_axes([.045,.783,.91,.117]);flow.set_axis_off()
    stages=[('34 task traces','30 zebrafish · 3 human · 1 mouse\nCRE-DesignBench run4'),
            ('Inspect recorded evidence','Plan → calls and returns → conclusion\nVisible reasons; rendered trace'),
            ('Apply 15 criteria','Biology 7 · decisions 7 · verification 1\nFive response categories'),
            ('Audit the review process','Distributions · agreement · score rules\nRepeat readings on a subset')]
    for j,(title,body) in enumerate(stages):
        x=j*.255
        box(flow,x,.15,.228,.77,color='#F2F6F7' if j!=2 else '#EAF2F1')
        flow.text(x+.014,.77,title,fontsize=10,fontweight='bold',va='top')
        flow.text(x+.014,.49,body,fontsize=8.5,linespacing=1.6,va='top')
        if j<3: flow.annotate('',xy=(x+.25,.55),xytext=(x+.232,.55),arrowprops=dict(arrowstyle='->',color=MUTED,lw=1))
    fig.text(.05,.765,'10 simulated reviewers × 34 traces = 340 grading sheets / 5,100 marks; 24 repeat readings (3 reviewers × 8 traces).',fontsize=9,color=MUTED)
    panel_title(fig,.04,.732,'b','What the reviewers marked')
    panel_title(fig,.666,.732,'c','Where reviewers agree')
    ys=np.arange(len(item_table),dtype=float);ys[7:]+=.45;ys[14:]+=.45
    bar=fig.add_axes([.269,.376,.344,.331])
    left=np.zeros(len(item_table))
    for v in VALUES:
        widths=item_table[v].to_numpy()/item_table.n.to_numpy()
        bar.barh(ys,widths,left=left,height=.69,color=COLORS[v],edgecolor='white',linewidth=.3)
        left+=widths
    bar.set_yticks(ys,[f'{r.item}   {r.label}' for r in item_table.itertuples()],fontsize=8.4)
    bar.tick_params(axis='y',length=0,pad=7)
    bar.set_ylim(ys[-1]+.65,-.65);bar.set_xlim(0,1)
    bar.set_xticks([0,.25,.5,.75,1]);bar.xaxis.set_major_formatter(PercentFormatter(1,decimals=0))
    bar.tick_params(axis='x',labelsize=8,length=3)
    bar.spines['left'].set_visible(False)
    bar.set_xlabel('Share of 340 marks per criterion',fontsize=8.5,labelpad=4)
    for y in [6.72,14.18]: bar.axhline(y,color=LINE,lw=.5,zorder=0)
    agr=fig.add_axes([.718,.376,.23,.331])
    for y,r in zip(ys,item_table.itertuples()):
        if math.isfinite(r.alpha):
            agr.plot([r.alpha,r.alpha_without_worked_examples],[y-.11,y+.11],color='#ABB8C0',lw=1)
            agr.scatter([r.alpha],[y-.11],c=INK,s=25,zorder=3)
            agr.scatter([r.alpha_without_worked_examples],[y+.11],facecolor='white',edgecolor='#518CAC',s=28,zorder=4,lw=1)
        else: agr.text(.015,y,'Undefined: uniform Y¹',fontsize=8,color=MUTED,va='center')
    agr.set_ylim(ys[-1]+.65,-.65);agr.set_xlim(-.035,.72)
    agr.set_yticks(ys,item_table.item,fontsize=7.6);agr.tick_params(axis='y',length=0,pad=5)
    agr.set_xticks([0,.2,.4,.6]);agr.tick_params(axis='x',labelsize=8,length=3)
    agr.grid(axis='x',color=LINE,lw=.5);agr.set_axisbelow(True);agr.spines['left'].set_visible(False)
    agr.set_xlabel('Nominal Krippendorff’s α',fontsize=8.5,labelpad=4)
    for y in [6.72,14.18]: agr.axhline(y,color=LINE,lw=.5,zorder=0)
    legend_items=[('Y','Yes'),('N','No'),('na_agent','n/a: agent'),('na_item','n/a: item'),('abstain','Abstain')]
    fig.legend(handles=[Patch(facecolor=COLORS[v],edgecolor=LINE,label=lab) for v,lab in legend_items],
               loc='upper left',bbox_to_anchor=(.04,.343),ncol=5,frameon=False,fontsize=8.2,
               handlelength=1.2,columnspacing=1.3,borderaxespad=0)
    fig.text(.04,.306,'Score rule: Yes = 1; No / n/a: agent = 0; n/a: item / abstain excluded.',fontsize=8.1,color=MUTED)
    fig.legend(handles=[Line2D([],[],marker='o',color='none',markerfacecolor=INK,markeredgecolor=INK,label='All marks',markersize=4),
                        Line2D([],[],marker='o',color='none',markerfacecolor='white',markeredgecolor='#518CAC',label='Omit brief-example pairs',markersize=4)],
               loc='upper left',bbox_to_anchor=(.667,.343),ncol=1,frameon=False,fontsize=8,borderaxespad=0,labelspacing=.45)
    panel_title(fig,.04,.274,'d','The score depends on applicability rules')
    panel_title(fig,.528,.274,'e','Worked example: scope of verification')
    sc=fig.add_axes([.087,.085,.289,.162])
    pts=sc.scatter(run_table.yes_no_only,run_table.specified_score,c=run_table.na_agent_fraction,
                   cmap='YlOrBr',s=30,edgecolor=INK,linewidth=.45,vmin=0,vmax=max(.3,run_table.na_agent_fraction.max()),zorder=3)
    low=min(.58,run_table.specified_score.min()-.025)
    sc.plot([low,1.01],[low,1.01],color='#A7B3BD',lw=1,ls='--')
    sc.set_xlim(.72,1.015);sc.set_ylim(low,1.015)
    sc.set_xticks([.75,.85,.95,1]);sc.set_yticks([.6,.8,1])
    sc.xaxis.set_major_formatter(PercentFormatter(1,decimals=0));sc.yaxis.set_major_formatter(PercentFormatter(1,decimals=0))
    sc.tick_params(labelsize=8,length=3)
    sc.set_xlabel('Y / (Y + N) · sensitivity analysis',fontsize=8.3,labelpad=3)
    sc.set_ylabel('Y / (Y + N + n/a: agent)\nSpecified score',fontsize=8.3,labelpad=4)
    sc.grid(color=LINE,lw=.5);sc.set_axisbelow(True)
    for r in run_table.nlargest(2,'delta').itertuples():
        sc.annotate(r.run,(r.yes_no_only,r.specified_score),xytext=(4,-9),textcoords='offset points',fontsize=7.3,color=INK)
    cax=fig.add_axes([.392,.095,.009,.14]);cb=fig.colorbar(pts,cax=cax)
    cb.set_label('n/a: agent (% of all marks)',fontsize=7.5,labelpad=5)
    cb.ax.tick_params(labelsize=7,length=2);cb.ax.yaxis.set_major_formatter(PercentFormatter(1,decimals=0))
    cb.outline.set_visible(False)
    fig.text(.087,.043,'Each point: one trace, pooled across 10 reviewers and 15 criteria.',fontsize=7.8,color=MUTED)
    e=fig.add_axes([.53,.065,.424,.191]);e.set_axis_off()
    box(e,.005,.012,.985,.973,color='#F6F8F9')
    e.text(.025,.94,'C3  |  Spinal cord + hatching gland',fontsize=9.3,fontweight='bold',va='top')
    e.text(.025,.80,'Final claim: “only at 16hpf (and 24hpf)”',fontsize=9,color=INK,va='top')
    e.text(.025,.66,'Recorded atlas enumeration: 6 of 10 stages; 186 of 304 heads.',fontsize=8.1,va='top')
    e.text(.97,.573,'Filled = queried',fontsize=6.6,color=MUTED,ha='right',va='bottom')
    stages=case['vocabulary_timepoints'];queried=set(case['queried_stages'])
    for j,t in enumerate(stages):
        x=.027+j*.095
        e.add_patch(Rectangle((x,.465),.085,.087,facecolor=COLORS['Y'] if t in queried else 'white',edgecolor=LINE,lw=.7))
        e.text(x+.0425,.433,t,fontsize=6.4,ha='center',va='top',color=MUTED)
    e.text(.025,.318,'VER-1 ratings',fontsize=8.5,fontweight='bold',va='top')
    for j,(p,v) in enumerate(case['votes'].items()):
        x=.265+j*.071
        e.add_patch(Rectangle((x,.215),.06,.13,facecolor=COLORS[v],edgecolor='white',lw=.7))
        e.text(x+.03,.28,'–' if v=='abstain' else v,fontsize=7.8,color='white' if v in ('Y','N') else INK,ha='center',va='center')
        e.text(x+.03,.186,p,fontsize=6.2,ha='center',va='top',color=MUTED)
    e.text(.025,.055,'5 No · 4 Yes · 1 abstain. No expert gold label is available.',fontsize=8,color=MUTED,va='bottom')
    fig.text(.04,.018,'SIMULATED REVIEWER PILOT · No human ratings. Persona, model tier and effort covary. ¹Abstentions omitted for agreement.',fontsize=7.8,color=MUTED)
    export(fig,'figure2_draft')


def framework(summary):
    """Separate editable methods schematic for alternate main-figure layouts."""
    styling()
    fig=plt.figure(figsize=(12.4,7.2))
    fig.text(.045,.94,'CRE-DesignBench  |  Evaluation framework',fontsize=19,fontweight='bold')
    fig.text(.045,.90,'Observed Claude-managed reviewer pilot · V2 rubric · no human gold standard',fontsize=10,color=MUTED)
    ax=fig.add_axes([.045,.64,.91,.20]);ax.set_axis_off()
    blocks=[('Task + execution record','34 run4 traces\nPlan, calls/returns, stated reasons, conclusion'),
            ('Review against evidence','10 simulated reviewer personas\nOne grading agent per reviewer–trace pair'),
            ('Preserve every judgment','340 sheets · 15 marks per sheet\nCategorical response + written reason')]
    for j,(title,body) in enumerate(blocks):
        x=j*.344;box(ax,x,.04,.307,.90,color='#F2F6F7')
        ax.text(x+.018,.78,title,fontsize=11,fontweight='bold',va='top')
        ax.text(x+.018,.52,body,fontsize=9.5,linespacing=1.6,va='top')
        if j<2: ax.annotate('',xy=(x+.337,.5),xytext=(x+.314,.5),arrowprops={'arrowstyle':'->','color':MUTED})
    for x,group,title in [(.045,'BIO','Biological grounding · 7'),(.358,'DEC','Decision quality · 7'),(.671,'VER','Verification scope · 1')]:
        a=fig.add_axes([x,.255,.282,.325]);a.set_axis_off();box(a,.005,.005,.99,.99,color='white')
        a.text(.045,.91,title,fontsize=11,fontweight='bold',va='top')
        rows=[(k,v) for k,v in LABELS.items() if k.startswith(group)]
        for j,(k,v) in enumerate(rows): a.text(.045,.73-j*.099,f'{k}   {v}',fontsize=9,va='top')
        if group=='VER':
            a.text(.045,.54,'Do the tool calls support the breadth\nof the final claim?',fontsize=10,linespacing=1.6,va='top')
            a.text(.045,.25,'Review the scope of evidence,\nnot only the final verdict.',fontsize=9,color=MUTED,linespacing=1.6,va='top')
    a=fig.add_axes([.045,.105,.91,.10]);a.set_axis_off()
    defs=[('Y','Yes','Score 1'),('N','No','Score 0'),('na_agent','n/a: agent','Score 0'),('na_item','n/a: item','Excluded'),('abstain','Abstain','Excluded')]
    for j,(v,label,score) in enumerate(defs):
        x=j*.204;box(a,x,.03,.18,.92,color=COLORS[v])
        a.text(x+.09,.72,label,ha='center',va='top',fontsize=10,fontweight='bold',color='white' if v in ('Y','N') else INK)
        a.text(x+.09,.34,score,ha='center',va='top',fontsize=9,color='white' if v in ('Y','N') else INK)
    fig.text(.045,.058,'Audit outputs: mark distributions · nominal agreement · scoring-rule sensitivity · 24 repeat readings.',fontsize=10,color=INK)
    fig.text(.045,.026,'n/a: agent = in scope, but its trigger never arose; n/a: item = out of scope. The specified score is not biological accuracy.',fontsize=8.5,color=MUTED)
    export(fig,'figure2_framework')

if __name__=='__main__':
    item_table,run_table,case,summary=derive()
    figure(item_table,run_table,case,summary)
    framework(summary)
    print(json.dumps(clean_json(summary),indent=2))
