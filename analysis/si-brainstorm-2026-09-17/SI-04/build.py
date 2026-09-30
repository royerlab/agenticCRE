"""Render SI-4 from frozen real observations. No GPU or sibling checkout required."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

HERE=Path(__file__).resolve().parent
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'axes.labelcolor':'#23323D','text.color':'#23323D','xtick.color':'#50606B','ytick.color':'#50606B','pdf.fonttype':42,'ps.fonttype':42,'svg.fonttype':'none','axes.titleweight':'bold'})
TEAL='#147D92';ORANGE='#D47A39';INK='#23323D';LIGHT='#E9F1F3'
j=json.loads((HERE/'data/jaccard_report.json').read_text())
p=HERE/'data/zebrahub';df=pd.read_csv(p/'decima_candidates_daniocell.csv');tasks=pd.read_csv(p/'decima_tasks_daniocell.csv');pred=np.load(p/'decima_predictions_daniocell.npy')
a=tasks.timepoint.eq('16hpf');b=tasks.zebrafish_anatomy_ontology_class_fine.eq('midbrain hindbrain boundary')
assert pred.shape==(14,304) and sum(a&b)==1 and sum(a&~b)==24
assert df.candidate_id.tolist()==(p/'decima_predictions_daniocell.candidate_order.txt').read_text().splitlines()
np.testing.assert_allclose(pred[:,a&b].mean(1),df.decima_target_mean,rtol=1e-6)
np.testing.assert_allclose(pred[:,a&~b].mean(1),df.decima_background_mean,rtol=1e-6)
for row in j.values():
 def interval(s):return list(map(int,s.split(':')[1].split('-')))
 h=interval(row['hand_curated']);w=interval(row['top1_window']);overlap=max(0,min(h[1],w[1])-max(h[0],w[0]));jac=overlap/(h[1]-h[0]+w[1]-w[0]-overlap)
 assert abs(jac-row['jaccard'])<.0006

fig=plt.figure(figsize=(14,8.2),facecolor='white')
fig.text(.035,.955,'SI-4  |  Marker-anchored discovery: an MHB worked example',fontsize=20,fontweight='bold')
fig.text(.035,.915,'DISCUSSION DRAFT  •  Real observations; conceptual workflow in A',fontsize=11,color=TEAL,fontweight='bold')
fig.text(.035,.877,'Prediction context: Zebrahub Decima (304 heads), 16 hpf  |  Legacy chr4 + EBFP scaffold',fontsize=10.5)
gs=fig.add_gridspec(1,3,left=.035,right=.975,bottom=.25,top=.79,width_ratios=[1.03,1,1.45],wspace=.56)
ax=fig.add_subplot(gs[0]);ax.set_axis_off();ax.set_xlim(0,1);ax.set_ylim(0,1)
ax.text(0,1.07,'A',fontsize=16,fontweight='bold',transform=ax.transAxes)
ax.text(.13,1.075,'Discovery logic',fontsize=13,fontweight='bold',transform=ax.transAxes)
steps=[('Marker genes','pax2a / en2b / wnt1 / …'),('Accessible regulatory regions','Upstream promoter or intergenic\nCell-type accessibility filter'),('Candidate fragments','500-bp windows\nMotif-informed prioritization'),('Independent prediction','Score target and background\nin a named reporter context')]
for i,(title,body) in enumerate(steps):
 y=.785-i*.237
 ax.add_patch(FancyBboxPatch((.005,y),.985,.173,boxstyle='round,pad=0.014,rounding_size=0.016',facecolor=LIGHT,edgecolor='none'))
 ax.text(.06,y+.124,title,fontsize=10.7,fontweight='bold',va='center')
 ax.text(.06,y+.057,body,fontsize=9.5,va='center',linespacing=1.45)
 if i<3:ax.annotate('',xy=(.5,y-.05),xytext=(.5,y-.016),arrowprops=dict(arrowstyle='->',color=TEAL,lw=1.8))
ax.text(.5,-.08,'Conceptual schematic\nNo numerical evidence in this panel',ha='center',fontsize=9,color='#65757E')

ax=fig.add_subplot(gs[1]);ax.text(-.10,1.07,'B',fontsize=16,fontweight='bold',transform=ax.transAxes)
ax.text(.04,1.075,'Fragment recovery',fontsize=13,fontweight='bold',transform=ax.transAxes)
labels=['Distal\nintergenic','Proximal\npromoter'];vals=[j['Candidate1_distal']['jaccard'],j['Candidate2_proximal']['jaccard']]
ax.bar([0,1],vals,width=.55,color=[TEAL,'#5A9DAD'])
for i,v in enumerate(vals):ax.text(i,v+.03,f'{v:.3f}',ha='center',fontweight='bold',fontsize=12)
ax.axhline(.5,color=ORANGE,ls='--',lw=1.5);ax.text(.98,.505,'Prespecified 0.5 threshold',transform=ax.get_yaxis_transform(),ha='right',va='bottom',color=ORANGE,fontsize=8.7)
ax.set_ylim(0,1.1);ax.set_yticks([0,.25,.5,.75,1]);ax.set_ylabel('Jaccard overlap with curated 500-bp fragment');ax.set_xticks([0,1],labels);ax.tick_params(axis='x',length=0)
ax.text(.5,-.19,'pax2a locus  •  two curated fragments\nCoordinates only; no reporter prediction',transform=ax.transAxes,ha='center',fontsize=9,color='#65757E')

ax=fig.add_subplot(gs[2]);ax.text(-.27,1.07,'C',fontsize=16,fontweight='bold',transform=ax.transAxes)
ax.text(-.14,1.075,'Discovery does not ensure specificity',fontsize=12.2,fontweight='bold',transform=ax.transAxes)
df=df.sort_values('decima_target_mean',ascending=True);y=np.arange(len(df))
for k,(_,r) in enumerate(df.iterrows()):ax.plot([r.decima_target_mean,r.decima_background_mean],[k,k],color='#C2CDD2',lw=2,zorder=1)
ax.scatter(df.decima_target_mean,y,s=45,color=TEAL,label='MHB target',zorder=3)
ax.scatter(df.decima_background_mean,y,s=45,color=ORANGE,marker='D',label='Other-cell mean',zorder=2)
labels=[f"{r.anchor_gene}  {r.candidate_id.replace('mhb_16hpf_','')}" for _,r in df.iterrows()]
ax.set_yticks(y,labels,fontsize=8.9);ax.set_xlim(0,.23);ax.set_xticks([0,.05,.10,.15,.20]);ax.set_xlabel('Predicted activity (model units)');ax.set_ylim(-.7,14.1);ax.grid(axis='x',color='#E8EBEE',lw=.7);ax.set_axisbelow(True)
ax.legend(loc='upper left',bbox_to_anchor=(-.27,-.10),ncol=2,frameon=False,fontsize=9,columnspacing=.8,handletextpad=.25)
fig.text(.68,.107,'4/14 candidates: target > background mean',fontsize=10.5,color=INK,fontweight='bold')
fig.text(.035,.073,'Reading guide: fragment recovery is an overlap check; activity is a model prediction, not a wet-lab measurement.',fontsize=10)
fig.text(.035,.038,'Scope: MHB example only. Tissue-wide parts-list assets use pIGLET14a + EBFP and are kept separate. No cross-locus effect is inferred.',fontsize=9.3,color='#65757E')
for ext in ('pdf','png','svg'):fig.savefig(HERE/f'SI-04.{ext}',dpi=180,facecolor='white')
(HERE/'verification.json').write_text(json.dumps({'n_candidates':len(df),'prediction_array_shape':list(pred.shape),'target_heads':int(sum(a&b)),'background_heads':int(sum(a&~b)),'target_greater_than_background':int((df.decima_target_mean>df.decima_background_mean).sum()),'jaccard_reported':vals,'max_background_reconstruction_error':float(np.max(abs(pred[:,a&~b].mean(1)-pd.read_csv(p/'decima_candidates_daniocell.csv').decima_background_mean))),'synthetic_data':False},indent=2)+'\n')
print('Wrote SI-04.pdf, SI-04.png, SI-04.svg; metrics verified against raw predictions and coordinates.')
