"""Cross-locus score, sequence divergence, and transfer from frozen records."""
from pathlib import Path
from itertools import combinations
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
P=Path(__file__).resolve().parent
s=pd.read_csv(P/'data/cross_locus_summary.csv');t=pd.read_csv(P/'data/cross_locus_transfer_matrix.csv');q=pd.read_csv(P/'data/endpoint_sequences.csv')
L=['MHB_default','pIGLET14a','pIGLET24b'];LAB=['chr4','pIGLET14a','pIGLET24b']
assert len(s)==len(q)==48 and len(t)==144 and q.best_sequence.str.len().eq(200).all()
assert not s.duplicated(['celltype_label','locus','condition_name']).any()
assert not t.duplicated(['celltype','condition','optimized_at','evaluated_at']).any()
assert np.allclose(s.log_gap,np.log((s.target_mean+.1)/(s.background_mean+.1)))
assert np.allclose(t.log_gap,np.log((t.target_mean+.1)/(t.background_mean+.1)))
assert np.allclose(q.target_mean,s.target_mean) and np.allclose(q.background_mean,s.background_mean)
assert q.epsilon.eq(.1).all()
ident=[]
for (ct,cond),g in q.groupby(['celltype','condition']):
    assert len(g)==3 and g.start_sequence.nunique()==1
    seq=g.set_index('locus').best_sequence
    for a,b in combinations(L,2):ident.append(dict(celltype=ct,condition=cond,pair=f'{a} / {b}',identity=100*sum(x==y for x,y in zip(seq[a],seq[b]))/200))
i=pd.DataFrame(ident);i.to_csv(P/'data/sequence_identity_derived.csv',index=False)
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'pdf.fonttype':42,'svg.fonttype':'none','axes.spines.top':False,'axes.spines.right':False})
fig,axs=plt.subplots(2,3,figsize=(13,8.5),gridspec_kw={'width_ratios':[1.12,1.05,1]},facecolor='white')
fig.subplots_adjust(left=.065,right=.95,top=.78,bottom=.20,wspace=.39,hspace=.57)
fig.text(.045,.952,'Optional SI | Locus changes sequence solutions and score transfer',fontsize=19,weight='bold',color='#203440')
fig.text(.045,.915,'DISCUSSION DRAFT  •  REAL PREDICTIONS  •  48 optimizations: 8 starts × 3 loci × 2 targets',fontsize=11,color='#8A551A')
fig.text(.045,.883,'Zebrahub Decima, 16 hpf  |  legacy EBFP context  |  5 random + 3 endogenous starts per target',fontsize=10,color='#516675')
means={}
for row,ct in enumerate(['MHB','adaxial']):
    d=s[s.celltype_label==ct];a=axs[row,0]
    for _,g in d.groupby('condition_name'):
        g=g.set_index('locus').loc[L];a.plot(range(3),g.log_gap,'o-',c='#B1C4CD',lw=.8,ms=3,alpha=.9)
    m=d.groupby('locus').log_gap.mean().loc[L];a.plot(range(3),m,'o-',c='#167B89',lw=2.2,ms=5)
    a.set_xticks(range(3),LAB,rotation=15);a.set_ylabel(f'{ct}: native log gap');a.set_title(f'{chr(65+3*row)}   After optimization at each locus',loc='left',fontsize=11,weight='bold',pad=13);a.grid(axis='y',color='#E9EDEF');a.set_axisbelow(True)
    a.set_ylim(0,max(1.5,float(d.log_gap.max())*1.12))
    a=axs[row,1];di=i[i.celltype==ct]
    for k,pair in enumerate(di.pair.unique()):
        v=di[di.pair==pair].identity.to_numpy();a.scatter(k+np.linspace(-.10,.10,len(v)),v,s=20,color='#946892',alpha=.75);a.plot([k-.19,k+.19],[v.mean()]*2,c='#203440',lw=2)
    a.set_xticks(range(3),['chr4 vs\n14a','chr4 vs\n24b','14a vs\n24b']);a.set_ylim(0,100);a.set_ylabel('Final-sequence identity (%)');a.set_title(f'{chr(66+3*row)}   Same start, different final sequence',loc='left',fontsize=10.5,weight='bold',pad=13);a.grid(axis='y',color='#E9EDEF');a.set_axisbelow(True)
    a.text(.03,.05,f'Across pairs: mean {di.identity.mean():.1f}%',transform=a.transAxes,fontsize=9,color='#516675');means[ct]=float(di.identity.mean())
    a=axs[row,2];mt=t[t.celltype==ct].pivot_table(index='optimized_at',columns='evaluated_at',values='log_gap',aggfunc='mean').loc[L,L]
    im=a.imshow(mt,cmap='Blues',vmin=0,vmax=3.3)
    for y in range(3):
        for x in range(3):a.text(x,y,f'{mt.iloc[y,x]:.2f}',ha='center',va='center',color='white' if mt.iloc[y,x]>1.8 else '#203440',fontsize=11)
    a.set_xticks(range(3),LAB,rotation=20,ha='right');a.set_yticks(range(3),LAB);a.set_xlabel('Evaluated at');a.set_ylabel('Optimized at');a.set_title(f'{chr(67+3*row)}   Mean transferred log gap',loc='left',fontsize=11,weight='bold',pad=13)
    for spine in a.spines.values():spine.set_visible(False)
fig.text(.045,.098,'Lines pair the same starting sequence across loci; mean in teal. Identity bars are means of eight matched starts.',fontsize=9,color='#516675')
fig.text(.045,.073,'Transfer cells average eight evaluated designs. Diagonal = evaluated at optimization locus; off-diagonal = moved to another locus.',fontsize=9,color='#516675')
fig.text(.045,.048,'log gap = ln[(T + 0.1)/(B + 0.1)]. Shared color scale: 0–3.3. This is locus sensitivity in one predictor, not wet-lab transfer.',fontsize=9,color='#516675')
for ext in ['pdf','png','svg']:fig.savefig(P/f'SI-X1.{ext}',dpi=180)
plt.close(fig)
(P/'verification.json').write_text(json.dumps({'optimization_rows':len(s),'transfer_rows':len(t),'sequence_rows':len(q),'mean_pairwise_identity_percent':means,'common_start_sequences_confirmed':True},indent=2)+'\n')
print(means)
