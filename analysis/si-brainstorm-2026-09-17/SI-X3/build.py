"""Replot recorded temporal predictions; no model inference or QC scores."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
P=Path(__file__).resolve().parent
df=pd.read_csv(P/'data/noto_temporal_daniocell.csv')
assert len(df)==30 and df.sequence.nunique()==3 and df.stage.nunique()==10
assert np.allclose(df.frac_50pct,(100*df.n_above_50pct/df.n_celltypes_bg).round(1))
assert not df.duplicated(['sequence','stage']).any()
stages=sorted(df.stage.unique(),key=lambda s:int(s.split('-')[0]));x=np.arange(10)
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'pdf.fonttype':42,'svg.fonttype':'none','axes.spines.top':False,'axes.spines.right':False})
fig=plt.figure(figsize=(12,8.5),facecolor='white')
fig.text(.055,.95,'Optional SI | Temporal profiles on the real reporter',fontsize=20,weight='bold',color='#203440')
fig.text(.055,.91,'DISCUSSION DRAFT  •  REAL MODEL PREDICTIONS  •  three historical notochord leads',fontsize=11,color='#8A551A')
ax=fig.add_axes([.055,.72,.89,.14]);ax.axis('off')
ax.text(0,1.02,'A   Construct and evaluation context',weight='bold',fontsize=12,transform=ax.transAxes)
blocks=[('CRE\n200 bp',.0,.18,'#D4E7E8'),('mouse β-globin minP\n129 bp',.24,.25,'#E0E8F0'),('mNeonGreen\n711 bp',.55,.22,'#CFE5DC'),('SV40 polyA',.83,.16,'#EEE4D4')]
for label,l,w,c in blocks:
    ax.add_patch(FancyBboxPatch((l,.28),w,.45,boxstyle='round,pad=.007',facecolor=c,edgecolor='none'))
    ax.text(l+w/2,.505,label,ha='center',va='center',fontsize=10)
for a,b in [(.18,.24),(.49,.55),(.77,.83)]:ax.annotate('',xy=(b-.01,.5),xytext=(a+.01,.5),arrowprops={'arrowstyle':'->','color':'#516675'})
ax.text(0,-.12,'pIGLET14a (chr14:32,826,253)  |  designed with Zebrahub; evaluated across DanioCell stage bins',fontsize=10,color='#516675')
axs=[fig.add_axes([.075,.245,.39,.38]),fig.add_axes([.565,.245,.39,.38])]
colors=['#127E88','#8D658D','#B78135']
labels={'NOTO_v2_ISM_random_seed_42':'random seed 42','NOTO_v2_ISM_NOTO16_C02_noto_v2':'noto_v2','NOTO_v2_ISM_NOTO16_C03_foxa2':'foxa2'}
for (sid,g),c in zip(df.groupby('sequence',sort=False),colors):
    g=g.set_index('stage').loc[stages]
    axs[0].plot(x,g.target_mean,'o-',c=c,lw=1.7,ms=4,label=labels.get(sid,sid))
    axs[1].plot(x,g.frac_50pct,'o-',c=c,lw=1.7,ms=4,label=labels.get(sid,sid))
for a in axs:
    a.set_xticks(x,stages,rotation=45,ha='right');a.set_xlabel('DanioCell developmental bin (hpf)');a.grid(axis='y',color='#E7EBEF');a.set_axisbelow(True)
axs[0].set_title('B   Predicted notochord activity',loc='left',weight='bold',pad=15)
axs[1].set_title('C   Off-target burden',loc='left',weight='bold',pad=15)
axs[0].set_ylabel('Target mean (model units)');axs[1].set_ylabel('Cell types above 50% of target (%)')
axs[0].set_ylim(bottom=0);axs[1].set_ylim(0,65);axs[0].legend(frameon=False,fontsize=9,loc='upper left')
fig.text(.055,.095,'DanioCell has ten recorded bins ending at 120 hpf (5 dpf). Bins are categorical, not equally spaced time intervals.',fontsize=9,color='#516675')
fig.text(.055,.07,f'Off-target denominator varies by bin ({df.n_celltypes_bg.min()}–{df.n_celltypes_bg.max()} cell types); changing cell-type coverage affects comparison.',fontsize=9,color='#516675')
fig.text(.055,.045,'No wet-lab validation or lead recommendation is implied. Historical Polygraph/QC values are excluded and remain unresolved.',fontsize=9,color='#8A551A')
for ext in ['pdf','png','svg']:fig.savefig(P/f'SI-X3.{ext}',dpi=180)
plt.close(fig)
print(df[['n_celltypes_bg','frac_50pct','target_mean']].agg(['min','max']).to_dict())
