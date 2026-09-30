#!/usr/bin/env python3
"""Rebuild SI-3 discussion draft entirely from frozen data, without GPU or repo imports."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

HERE = Path(__file__).resolve().parent
DATA = HERE / 'data'
METHODS = ['adalead', 'ism', 'sa', 'ledidi', 'fastseqprop_ste']
LABELS = {'adalead':'AdaLead', 'ism':'ISM', 'sa':'SA', 'ledidi':'Ledidi', 'fastseqprop_ste':'FastSeqProp-STE'}
COLORS = dict(zip(METHODS, ['#008078','#3269AA','#C97A27','#9164AA','#B85266']))
T4 = 2.7764451051977987

def load_and_validate():
    df = pd.read_csv(DATA / 'si3_replication_results.csv')
    assert len(df) == 25 and not df.duplicated(['method','seed_index']).any()
    assert set(df.method) == set(METHODS)
    assert (df.groupby('method').seed_index.nunique() == 5).all()
    assert set(df.seed_index) == set(range(5))
    assert set(df.scaffold) == {'pIGLET14a'}
    assert set(df.objective_mode) == {'log_gap'} and (df.ratio_epsilon == .1).all()
    assert np.allclose(df.log_gap, np.log((df.target_mean+.1)/(df.background_mean+.1)), rtol=0, atol=1e-12)
    starts = {}
    for r in df.itertuples():
        suffix = '_ybar5' if r.method == 'ledidi' else ''
        s = json.loads((DATA/'raw_summaries'/f'{r.method}_real_s{r.seed_index}{suffix}.json').read_text())
        assert s['method'] == r.method and s['start']['index'] == r.seed_index
        assert s['scaffold']['kind'] == 'real'
        assert s['scaffold']['minimal_promoter'] == 'beta_globin_min'
        assert s['scaffold']['fluorescent_protein'] == 'mNeonGreen' and s['scaffold']['sv40_polya']
        seq = s['start']['sequence']
        assert len(seq) == 200
        if r.seed_index in starts: assert starts[r.seed_index] == seq
        starts[r.seed_index] = seq
        assert s['celltype_panel']['n_celltypes'] == 25
        assert sum(s['celltype_panel']['is_target']) == 1
        for key in ('log_gap','target_mean','background_mean'):
            assert abs(s['best'][key] - getattr(r,key)) < 1e-12
        counts = [s['oracle_calls'].get(k) for k in ['model_forward_rows','optimizer_forward_rows']]
        assert max(c for c in counts if isinstance(c,int)) == r.forward_passes
        if r.method == 'ledidi': assert s['hparams']['target_specificity'] == 5
    return df

def main():
    df = load_and_validate()
    st = df.groupby('method').log_gap.agg(['mean','std','count']).loc[METHODS]
    st['ci95_halfwidth'] = T4 * st['std'] / np.sqrt(st['count'])
    st.to_csv(HERE/'summary_statistics.csv')
    pv = df.pivot(index='seed_index', columns='method', values='log_gap')
    paired = []
    for m in METHODS:
        if m == 'ism': continue
        d = pv[m] - pv.ism
        hw = T4 * d.std(ddof=1) / np.sqrt(len(d))
        paired.append({'method':m,'n_pairs':5,'mean_delta':d.mean(),'ci95_low':d.mean()-hw,'ci95_high':d.mean()+hw})
    ps = pd.DataFrame(paired)
    ps.to_csv(HERE/'paired_differences.csv',index=False)
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.labelsize':10,
        'axes.titlesize':12,'axes.titleweight':'bold','axes.spines.top':False,
        'axes.spines.right':False,'axes.linewidth':.7,'pdf.fonttype':42,'ps.fonttype':42,
        'svg.fonttype':'none','savefig.facecolor':'white'})
    fig = plt.figure(figsize=(13,9.4),facecolor='white')
    gs = fig.add_gridspec(2,2,left=.09,right=.96,bottom=.16,top=.77,wspace=.28,hspace=.59)
    a,b,c,d = [fig.add_subplot(gs[i,j]) for i,j in [(0,0),(0,1),(1,0),(1,1)]]
    fig.text(.07,.962,'SI-3  |  Optimizer choice on the real reporter',fontsize=20,weight='bold',color='#172B3A')
    fig.text(.07,.926,'DISCUSSION DRAFT  •  REAL MODEL PREDICTIONS  •  25 runs / 5 shared random starts',fontsize=10.5,color='#8B572A',weight='bold')
    fig.text(.07,.891,'MHB at 16 hpf · Zebrahub DanioDecima · 200 bp CRE upstream of mouse β-globin minimal promoter',fontsize=10.5,color='#435564')
    fig.text(.07,.867,'pIGLET14a (chr14:32,826,253) · mNeonGreen + SV40 polyA · one target / 24 background heads',fontsize=10.5,color='#435564')
    handles=[Line2D([],[],marker='o',linestyle='',color=COLORS[m],label=LABELS[m],markersize=7) for m in METHODS]
    fig.legend(handles=handles,loc='upper left',bbox_to_anchor=(.066,.845),ncol=5,frameon=False,columnspacing=2)
    # A: endpoints; deterministic seed offsets, means and t intervals.
    for i,m in enumerate(METHODS):
        sub=df[df.method==m].sort_values('seed_index')
        a.scatter(i+np.linspace(-.16,.16,5),sub.log_gap,s=28,color=COLORS[m],alpha=.85,zorder=3)
        a.errorbar(i,st.loc[m,'mean'],yerr=st.loc[m,'ci95_halfwidth'],fmt='_',markersize=19,
                   color='#172B3A',elinewidth=1.2,capsize=4,zorder=4)
    a.set_xticks(range(5),['AdaLead','ISM','SA','Ledidi','FastSeqProp\nSTE'])
    a.set_ylim(.955,1.19)
    a.set_ylabel('Returned-sequence log gap')
    a.set_title('A   Endpoints across five starts',loc='left',pad=13)
    a.text(.02,.96,'Points: runs  |  black: mean ± 95% t CI',transform=a.transAxes,fontsize=9,color='#52636D',va='top')
    # B: paired contrasts, making shared starts explicit.
    comp=[m for m in METHODS if m!='ism']
    for i,m in enumerate(comp):
        x=pv[m]-pv.ism
        b.scatter(x,np.full(5,i)+np.linspace(-.12,.12,5),s=19,color=COLORS[m],alpha=.7,zorder=3)
        row=ps[ps.method==m].iloc[0]
        b.errorbar(row.mean_delta,i,xerr=[[row.mean_delta-row.ci95_low],[row.ci95_high-row.mean_delta]],
                   fmt='D',markersize=4,color='#172B3A',capsize=4,elinewidth=1.2,zorder=4)
    b.axvline(0,color='#566773',ls='--',lw=.8)
    b.set_yticks(range(4),[LABELS[m] for m in comp])
    b.invert_yaxis(); b.set_ylim(3.55,-.55)
    b.set_xlim(-.18,.08)
    b.set_xlabel('Paired log gap difference (method − ISM)')
    b.set_title('B   Compare the same starting sequences',loc='left',pad=13)
    b.text(.02,-.32,'Five paired differences; descriptive 95% t CIs (df = 4).\nAdaLead − ISM: +0.013 [−0.024, +0.050].',transform=b.transAxes,fontsize=9,color='#52636D')
    # C: observed forward work, explicitly not total compute.
    for m in METHODS:
        sub=df[df.method==m]
        c.scatter(sub.forward_passes,sub.log_gap,s=29,color=COLORS[m],alpha=.82,zorder=3)
    c.set_xscale('log'); c.set_xlim(350,100000); c.set_ylim(.955,1.19)
    c.set_xticks([551,1000,10000,60000],['551','1,000','10,000','60,000']); c.set_xticks([],minor=True)
    c.set_ylabel('Returned-sequence log gap')
    c.set_xlabel('Measured forward rows during optimization (log scale)')
    c.set_title('C   Score versus observed forward work',loc='left',pad=13)
    c.text(.035,.95,'Gradient backward work is additional.\nThese arms do not have equal total compute.',transform=c.transAxes,fontsize=9,color='#52636D',va='top')
    # D: actual endpoint predictions, no extrapolated activities.
    bg=np.linspace(.22,.52,200)
    for level in [1.0,1.1]:
        tg=(bg+.1)*np.exp(level)-.1
        d.plot(bg,tg,color='#CDD5DA',lw=1,zorder=1)
        x=.47; y=(x+.1)*np.exp(level)-.1
        d.text(x,y,f'{level:.1f}',color='#84949E',fontsize=8,rotation=39,va='bottom')
    for m in METHODS:
        sub=df[df.method==m]
        d.scatter(sub.background_mean,sub.target_mean,s=30,color=COLORS[m],alpha=.84,zorder=3)
    d.set_xlim(.225,.51);d.set_ylim(.77,1.67)
    d.set_xlabel('Mean background prediction (24 heads)')
    d.set_ylabel('Target prediction (MHB)')
    d.set_title('D   Specificity and predicted brightness',loc='left',pad=13)
    d.text(.02,.97,'Grey lines: equal log gap',transform=d.transAxes,fontsize=9,color='#52636D',va='top')
    for ax in [a,b,c,d]:
        ax.tick_params(labelsize=9)
        ax.set_axisbelow(True)
        ax.grid(axis='x' if ax is b else 'y',color='#E6EBEE',lw=.6)
    fig.text(.07,.080,'log gap = ln[(T + 0.1)/(B + 0.1)]. Intervals describe variation across five starts; they are not equivalence tests.',fontsize=9,color='#435564')
    fig.text(.07,.057,'Discrete forward rows: 59,994–60,001. Ledidi: 839–1,004 (corrected setpoint 5.0); FastSeqProp-STE: 551.',fontsize=9,color='#435564')
    fig.text(.07,.034,'One target, timepoint and reporter; mixed GPUs. No wall-clock ranking or experimental expression claim is supported.',fontsize=9,color='#435564')
    for ext in ['png','pdf','svg']:
        fig.savefig(HERE/f'SI-03.{ext}',dpi=180)
    plt.close(fig)
    (HERE/'validation.json').write_text(json.dumps({'rows':25,'shared_starts':5,'source_summaries_verified':25,
        'score_formula_max_abs_error':float(np.max(np.abs(df.log_gap-np.log((df.target_mean+.1)/(df.background_mean+.1))))),
        'real_scaffold_verified':True,'ledidi_corrected_setpoint':5.0,'synthetic_values':False},indent=2)+'\n')
    print('Verified 25 endpoints, shared starts, reporter and counters. Wrote SI-03.pdf/png/svg.')

if __name__=='__main__': main()
