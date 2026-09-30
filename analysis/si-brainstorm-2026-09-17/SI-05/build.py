#!/usr/bin/env python3
"""Regenerate SI-5 from frozen observed model outputs. No model calls or random data."""
from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd

HERE=Path(__file__).resolve().parent
m=pd.read_csv(HERE/'data/metrics.csv')
p=pd.read_csv(HERE/'data/picked3_summary.csv')
g=pd.read_csv(HERE/'data/all_seqs_mhb_score.csv').set_index('sequence')
assert len(m)==146 and m.sequence.nunique()==146
assert m.native_locus.value_counts().to_dict()=={'MHB_default':130,'pIGLET24b':8,'pIGLET14a':8}
assert np.allclose(m.log_gap,np.log((m.target_mean+.1)/(m.background_mean+.1)))
for _,r in p.iterrows():
    s=m.set_index('seq_id').loc[r.seq_id]
    assert s.sequence==r.sequence
    assert np.allclose(s[['target_mean','background_mean','log_gap']].astype(float),r[['target_mean','background_mean','log_gap']].astype(float))
    assert g.loc[r.seq_id,'mhb_score']==r.mhb_score

plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.titlesize':11,'axes.labelsize':10,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42,'ps.fonttype':42,'svg.fonttype':'none','savefig.facecolor':'white'})
fig=plt.figure(figsize=(13.3,9.3),facecolor='white')
fig.text(.055,.957,'SI-5  |  Candidate trade-offs and motif evidence',fontsize=19,weight='bold',color='#152d3b')
fig.text(.055,.927,'DISCUSSION DRAFT  •  REAL MODEL OUTPUTS  •  17 SEP 2026',fontsize=10,weight='bold',color='#a34523')
fig.text(.055,.901,'Legacy EBFP contexts; mixed insertion loci. These predictions do not establish performance on the current reporter scaffold.',fontsize=10,color='#4d5961')
colors=['#226d91','#cf7942','#7563a4']; loci=['MHB_default','pIGLET14a','pIGLET24b']; names=['chr4 / MHB_default','pIGLET14a','pIGLET24b']
fig.text(.055,.86,'A',fontsize=14,weight='bold'); fig.text(.078,.86,'Activity–specificity landscapes, separated by locus',fontsize=12,weight='bold')
axes=[]
for j,(l,n,c) in enumerate(zip(loci,names,colors)):
    ax=fig.add_axes([.082+j*.30,.575,.25,.232]); axes.append(ax)
    s=m[m.native_locus.eq(l)]
    x=s.log_gap.to_numpy(); y=s.target_mean.to_numpy()
    front=np.array([not np.any((x>=a)&(y>=b)&((x>a)|(y>b))) for a,b in zip(x,y)])
    ax.scatter(x,y,s=28,c=c,alpha=.68,edgecolors='white',linewidths=.35)
    sf=s.loc[front].sort_values('log_gap')
    ax.plot(sf.log_gap,sf.target_mean,color=c,lw=1.6,alpha=.85)
    ax.set(xlim=(-.06,1.40),ylim=(-.15,7.9),xlabel='log gap',title=f'{n}  •  n = {len(s)}')
    ax.grid(axis='y',color='#e8ecee',lw=.6); ax.set_axisbelow(True)
    if j==0:
        ax.set_ylabel('Target activity (model units)')
        for k,r in p.iterrows():
            ax.scatter(r.log_gap,r.target_mean,s=100,facecolors='white',edgecolors='#182f3e',linewidths=1.4,zorder=5)
            ax.text(r.log_gap,r.target_mean,str(k+1),fontsize=8,ha='center',va='center',weight='bold',zorder=6)
    else: ax.tick_params(labelleft=False)
fig.text(.082,.507,'Lines join candidates that are non-dominated within each locus. Cross-locus extremes are not a shared ranking.',fontsize=9,color='#55636b')
fig.text(.055,.466,'B',fontsize=14,weight='bold'); fig.text(.078,.466,'Three recorded picks; all have scored rows',fontsize=12,weight='bold')
ax=fig.add_axes([.19,.22,.33,.192])
y=np.arange(3)
for i,r in p.iterrows():
    ax.plot([r.background_mean,r.target_mean],[i,i],color='#a6b7bf',lw=2)
ax.scatter(p.background_mean,y,s=47,color='#b4c0c7',edgecolor='white',label='Background mean',zorder=3)
ax.scatter(p.target_mean,y,s=55,color='#226d91',edgecolor='white',label='Target mean',zorder=3)
ax.set(xlim=(0,5.7),ylim=(2.55,-.6),xlabel='Predicted activity (model units)')
ax.set_yticks(y,['1  random_seed42','2  simple-seed_888','3  her5_c1_C'])
ax.grid(axis='x',color='#e8ecee',lw=.6); ax.set_axisbelow(True)
for i,r in p.iterrows():
    ax.text(5.64,i,f'{r.log_gap:.3f}',ha='right',va='center',fontsize=10,color='#152d3b',weight='bold')
ax.text(5.64,-.56,'log gap',ha='right',fontsize=9,color='#55636b')
ax.legend(frameon=False,ncols=2,fontsize=9,loc='upper center',bbox_to_anchor=(.36,-.37),handletextpad=.3,columnspacing=1.2)
fig.text(.568,.466,'C',fontsize=14,weight='bold'); fig.text(.594,.466,'Motif counts provide descriptive context',fontsize=12,weight='bold')
fams=['PAX','MEIS_PKNOX','HES_BHLH','LEF_TCF','BARHL','LHX_ISL','POU','SOX','HOX','GATA','RHOX_GFI','IRF_NFKB']
v=g.loc[p.seq_id,fams].to_numpy(dtype=int)
axh=fig.add_axes([.61,.268,.335,.14]); im=axh.imshow(v,cmap='Blues',vmin=0,vmax=max(1,v.max()),aspect='auto')
axh.set_xticks(range(len(fams)),[x.replace('_','/') for x in fams],rotation=55,ha='right',fontsize=8)
axh.set_yticks(range(3),['Pick 1','Pick 2','Pick 3'],fontsize=9)
axh.tick_params(length=0)
for i in range(3):
    for j in range(len(fams)):
        axh.text(j,i,str(v[i,j]),ha='center',va='center',fontsize=8,color='white' if v[i,j]>=v.max()*.55 else '#253d4a')
for sp in axh.spines.values(): sp.set_visible(False)
fig.text(.61,.152,'Weighted motif scores:  −2.5 / 22.5 / 19.0 for picks 1 / 2 / 3.',fontsize=9,color='#55636b')
fig.text(.61,.13,'Heuristic scores and scan hits are not validated regulatory activity.',fontsize=9,color='#55636b')
fig.text(.055,.079,'Pick IDs: 1 ISM-random_seed42  |  2 ISMps-simple-seed_888  |  3 AD-exploit-her5_c1_C',fontsize=9,color='#3b505c')
fig.text(.055,.055,'log gap = ln[(target mean + 0.1)/(background mean + 0.1)]. n denotes candidates, not biological replicates.',fontsize=9,color='#55636b')
fig.text(.055,.033,'Frozen inputs: metrics.csv, picked3_summary.csv, all_seqs_mhb_score.csv. Full provenance and caveats accompany this draft.',fontsize=8,color='#77858d')
for ext in ['pdf','png','svg']:
    fig.savefig(HERE/f'SI-05.{ext}',dpi=180)
plt.close(fig)
print('Validated all three exact sequence joins; rendered SI-05.pdf, SI-05.png, SI-05.svg.')
