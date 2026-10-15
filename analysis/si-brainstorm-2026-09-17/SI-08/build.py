#!/usr/bin/env python3
"""Rebuild SI-8 using only frozen data; no model calls or repository imports."""
from pathlib import Path
from collections import Counter
import csv
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap, BoundaryNorm
from matplotlib.patches import FancyBboxPatch

HERE = Path(__file__).resolve().parent
AXES = ['oracle', 'objective_function', 'seed_strategy', 'insertion_site', 'optimizer']
MODELS = ['sonnet', 'opus']
NAMES = {'sonnet': 'Claude Sonnet 4.5', 'opus': 'Claude Opus 4.7'}
TARGETS = ['01', '06', '10']
LABELS = ['01  MHB, 16 hpf', '06  Neurons, 24 hpf', '10  Muscle, underspecified']
INK, MUTED, TEAL, ORANGE = '#192c3d', '#617080', '#287f83', '#c97952'
plt.rcParams.update({'font.family':'DejaVu Sans', 'font.size':10, 'axes.labelcolor':INK,
 'text.color':INK,'xtick.color':MUTED,'ytick.color':INK,'pdf.fonttype':42,'ps.fonttype':42,
 'svg.fonttype':'none','axes.spines.top':False,'axes.spines.right':False})

def derive():
    rows=list(csv.DictReader((HERE/'data/all_decisions_summary.csv').open()))
    assert len(rows)==60 and all(int(r['n_tool_calls'])==0 for r in rows)
    assert len({(r['model'],r['target_id'],r['run_idx']) for r in rows})==60
    result={}
    for model in MODELS:
        doc=json.loads((HERE/f'data/reproducibility_summary.{model}.json').read_text())
        assert doc['model']=={'sonnet':'claude-sonnet-4-5','opus':'claude-opus-4-7'}[model]
        assert set(doc['all_results'])==set(TARGETS)
        grid=[]; modes=[]; full=0; optional={}
        for tid in TARGETS:
            runs=doc['all_results'][tid]['runs']
            assert len(runs)==10 and {r['run_idx'] for r in runs}==set(range(10))
            rr=[r for r in rows if r['model']==model and r['target_id']==tid]
            mm={a:Counter(r['decisions'][a] for r in runs).most_common(1)[0][0] for a in AXES}
            counts=[]
            for a in AXES:
                counts.append(sum(r['decisions'][a]==mm[a] for r in runs))
                assert counts[-1]==doc['summary'][tid][a]['mode_count']
            for r in runs:
                ref=next(x for x in rr if int(x['run_idx'])==r['run_idx'])
                assert all(ref[a]==r['decisions'][a] for a in AXES)
            full+=sum(all(r['decisions'][a]==mm[a] for a in AXES) for r in runs)
            grid.append(counts); modes.append([mm[a] for a in AXES])
            optional[tid]=dict(Counter(str(r['decisions'].get('n_seeds')) for r in runs))
        arr=np.array(grid)
        result[model]={'counts':grid,'modes':modes,'modal_decisions':int(arr.sum()),
                       'perfect_axis_instances':int((arr==10).sum()),'fully_matching_runs':full,
                       'n_seeds_distribution_excluded_from_metric':optional}
    # Independent checks guard against denominator conflation in older prose.
    assert [result['sonnet'][k] for k in ['modal_decisions','perfect_axis_instances','fully_matching_runs']]==[146,12,26]
    assert [result['opus'][k] for k in ['modal_decisions','perfect_axis_instances','fully_matching_runs']]==[150,15,30]
    result['scope']={'targets':3,'repeats_per_target_per_model':10,'models':2,'decision_axes':AXES,
                     'recorded_tool_calls':0,'sequence_edit_distance':'not measured',
                     'definition':'Matches to the within-target, within-model mode; descriptive repeat consistency, not accuracy.'}
    return result


def main():
    result=derive()
    (HERE/'computed_metrics.json').write_text(json.dumps(result,indent=2)+'\n')
    fig=plt.figure(figsize=(13.6,8.4),facecolor='white')
    fig.text(.047,.958,'SI–8  |  Plan consistency across repeated runs',size=21,weight='bold')
    fig.text(.047,.922,'Three prompts × 10 repeats × two models · five selected categorical decisions',size=11,color=MUTED)
    fig.text(.95,.965,'DISCUSSION DRAFT',ha='right',size=9,weight='bold',color=ORANGE)
    fig.text(.95,.939,'REAL DATA',ha='right',size=8,color=TEAL)
    cmap=ListedColormap(['#f6e3c2','#8dc7c4','#287f83'])
    norm=BoundaryNorm([7.5,8.5,9.5,10.5],3)
    positions=[[.197,.556,.327,.272],[.622,.556,.327,.272]]
    for mi,model in enumerate(MODELS):
        ax=fig.add_axes(positions[mi]); arr=np.array(result[model]['counts'])
        ax.imshow(arr,cmap=cmap,norm=norm,aspect='auto',interpolation='nearest')
        ax.set_xticks(range(5),['Oracle','Objective','Seed\nstrategy','Insertion\nsite','Optimizer'],fontsize=9)
        ax.set_yticks(range(3),LABELS if mi==0 else ['01','06','10'],fontsize=9)
        ax.tick_params(axis='both',length=0,pad=8)
        ax.set_xticks(np.arange(-.5,5,1),minor=True); ax.set_yticks(np.arange(-.5,3,1),minor=True)
        ax.grid(which='minor',color='white',linewidth=3); ax.tick_params(which='minor',length=0)
        for s in ax.spines.values():s.set_visible(False)
        for i in range(3):
            for j in range(5):
                value=result[model]['modes'][i][j].replace('MHB_default','MHB default')
                color='white' if arr[i,j]==10 else INK
                ax.text(j,i-.13,f'{arr[i,j]}/10',ha='center',va='center',size=13,weight='bold',color=color)
                ax.text(j,i+.20,value,ha='center',va='center',size=7.4,color=color)
        ax.set_title(NAMES[model],loc='left',pad=17,size=13,weight='bold')
        fig.text(positions[mi][0]-.023,.86,'AB'[mi],weight='bold',size=16)
    fig.text(.197,.478,'Each cell: repeats choosing the most common value for that target and model.',size=9,color=MUTED)
    fig.text(.047,.406,'C',weight='bold',size=16)
    fig.text(.072,.408,'Consistency depends on the unit counted',weight='bold',size=13)
    ax=fig.add_axes([.233,.16,.363,.205])
    measures=[('modal_decisions',150),('perfect_axis_instances',15),('fully_matching_runs',30)]
    for mi,model in enumerate(MODELS):
        offset=.11 if mi==0 else -.11
        yy=np.arange(3)+offset
        vals=[result[model][key]/denom*100 for key,denom in measures]
        col=TEAL if mi==0 else ORANGE
        ax.scatter(vals,yy,s=62,color=col,label=NAMES[model],zorder=3)
        for y,v,(key,d) in zip(yy,vals,measures):
            n=result[model][key]
            ax.annotate(f'{n}/{d}  ({v:.1f}%)',(v,y),xytext=(9,0),textcoords='offset points',va='center',size=9,color=col)
    ax.set_yticks(range(3),['Individual decisions\nmatching the mode','Target–axis combinations\nwith 10/10 repeats matching','Runs with all five\ndecisions matching'],fontsize=9)
    ax.set_xlim(0,130);ax.set_ylim(2.5,-.5);ax.set_xticks([0,25,50,75,100]);ax.set_xlabel('Fraction matching (%)',size=9)
    ax.spines['left'].set_visible(False);ax.spines['bottom'].set_bounds(0,100)
    ax.tick_params(axis='y',length=0,pad=10);ax.grid(axis='x',color='#e5e9ed',linewidth=.8,zorder=0)
    ax.legend(loc='upper left',bbox_to_anchor=(-.02,1.21),frameon=False,ncol=2,fontsize=8,handletextpad=.35,columnspacing=1.5)
    box=FancyBboxPatch((.667,.149),.28,.235,boxstyle='round,pad=0.012',transform=fig.transFigure,facecolor='#f1f5f6',edgecolor='none')
    fig.add_artist(box)
    fig.text(.680,.353,'WHAT THESE RUNS MEASURE',size=9,weight='bold',color=TEAL)
    fig.text(.680,.314,'Repeated plan choices',size=13,weight='bold')
    fig.text(.680,.274,'60 plan-only runs; 0 recorded tool calls.\nNo designed sequences in these runs.\nConsistency does not establish accuracy.',size=10,linespacing=1.6,va='top')
    fig.text(.680,.177,'n_seeds and free text vary and are excluded.',size=8.4,color=MUTED)
    fig.text(.047,.064,'Scope: MHB at 16 hpf, neurons at 24 hpf, and one underspecified muscle request. Modal choices agree between models.',size=9,color=MUTED)
    fig.text(.047,.034,'Source: archived repeat-level decisions, independently checked against both preserved run summaries. No synthetic measurements.',size=8,color=MUTED)
    for ext in ['pdf','svg','png']:
        fig.savefig(HERE/f'SI-08.{ext}',dpi=200,facecolor='white')
    plt.close(fig)
    print(json.dumps({m:{k:result[m][k] for k in ['modal_decisions','perfect_axis_instances','fully_matching_runs']} for m in MODELS}))

if __name__=='__main__':main()
