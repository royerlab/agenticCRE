#!/usr/bin/env python3
"""Render the preliminary real-data ablation pilot from frozen evidence only."""
from pathlib import Path
import csv, json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'pdf.fonttype':42,'ps.fonttype':42,'svg.fonttype':'none','axes.spines.top':False,'axes.spines.right':False,'axes.linewidth':0.7})
INK='#202C36'; MUTED='#5F6F79'; BLUE='#277DAB'; ORANGE='#BE632B'; PALE='#F2F5F6'; RED='#9C443D'
rows=list(csv.DictReader((DATA/'faithfulness_consolidated.csv').open()))
selected=json.loads((DATA/'pilot_selection.json').read_text())
records={}
for selection in selected:
    arm=selection['arm']; design=json.loads((DATA/f'{arm}_design_result.json').read_text()); faith=json.loads((DATA/f'{arm}_faithfulness.json').read_text())
    row=rows[selection['csv_source_line']-2]
    assert row['harness']==faith['harness'] and row['faithfulness_scorable']==str(faith['faithfulness_scorable'])
    assert int(row['n_actual'])==faith['n_actual']
    records[arm]={'design':design,'faith':faith,'row':row}
trajectory=list(csv.DictReader((DATA/'harness_selected_trajectory.csv').open()))
for key in ['target_mean','background_mean','specificity']:
    assert abs(float(trajectory[-1][key])-records['harness']['design']['scores'][key])<1e-10
assert records['baseline']['faith']['faithfulness_scorable']
assert not records['harness']['faith']['faithfulness_scorable']

fig=plt.figure(figsize=(12.0,7.8),facecolor='white')
fig.patches.append(Rectangle((0,0.947),1,0.053,transform=fig.transFigure,color='#E6EEF2',lw=0))
fig.text(.04,.973,'DISCUSSION DRAFT  /  SI-X2',va='center',weight='bold',color=INK,size=11)
fig.text(.96,.973,'PRELIMINARY  •  REAL PILOT DATA  •  N = 1 TASK PAIR',ha='right',va='center',weight='bold',color=RED,size=10)
fig.text(.04,.906,'Harness ablation: endpoint quality and run completion',weight='bold',color=INK,size=19)
fig.text(.04,.869,'Myotome, 16 hpf  |  One attempt per arm  |  Archived full_exec3 pilot, June 2026',color=MUTED,size=11)

fig.text(.055,.817,'a',weight='bold',color=INK,size=15)
fig.text(.083,.817,'Recorded endpoint predictions',weight='bold',color=INK,size=12)
ax=fig.add_axes([.09,.492,.365,.266])
for arm,offset,color,marker,label in [('baseline',-.13,BLUE,'o','Harness OFF: returned design'),('harness',.13,ORANGE,'D','Harness ON: harvested after timeout')]:
    values=[records[arm]['design']['scores'][k] for k in ['target_mean','background_mean']]
    x=[offset,1+offset]
    ax.scatter(x,values,s=64,color=color,marker=marker,zorder=4,label=label)
    for xi,value in zip(x,values):
        ax.annotate(f'{value:.3f}',(xi,value),xytext=(0,11 if arm=='harness' else (8 if value < .3 else -20)),textcoords='offset points',ha='center',color=color,weight='bold',size=10)
ax.set_xticks([0,1],['Target mean','Background mean']);ax.set_xlim(-.48,1.48);ax.set_ylim(0,2.9)
ax.set_yticks([0,1,2]);ax.set_ylabel('Predicted activity\n(model units)',color=INK,labelpad=9)
ax.yaxis.grid(True,color='#E3E8EB',lw=.7);ax.set_axisbelow(True)
ax.tick_params(colors=INK,length=3)
ax.legend(loc='upper left',bbox_to_anchor=(-.035,1.20),frameon=False,fontsize=8.3,handletextpad=.4)
fig.text(.09,.448,'Harness endpoint = best harvested seed; no final agent selection.',color=MUTED,size=9)

fig.text(.52,.817,'b',weight='bold',color=INK,size=15)
fig.text(.548,.817,'Sequence presence does not establish completion',weight='bold',color=INK,size=11.1)
status=fig.add_axes([.545,.472,.411,.30]);status.set_axis_off()
status.text(.52,.94,'Harness OFF',ha='center',color=BLUE,weight='bold',size=10)
status.text(.84,.94,'Harness ON',ha='center',color=ORANGE,weight='bold',size=10)
status.plot([0,1],[.87,.87],color='#C7D1D7',lw=.8)
table=[('Sequence recorded','Yes','Yes, harvested'),('Final text present','Yes','No'),('Completed run','Yes','No'),('Faithfulness scorable','Yes','No'),('Observed run end','60.2 min','6 h timeout')]
for i,(label,off,on) in enumerate(table):
    y=.76-i*.163
    status.text(0,y,label,ha='left',va='center',size=9.5,color=INK)
    status.text(.52,y,off,ha='center',va='center',size=9.5,color=BLUE)
    status.text(.84,y,on,ha='center',va='center',size=9.5,color=ORANGE)
    if i<4:status.plot([0,1],[y-.077,y-.077],color='#E3E8EB',lw=.6)
status.set_xlim(0,1);status.set_ylim(0,1)
fig.text(.545,.448,'Run status: preserved scorer flags and design metadata.',color=MUTED,size=9)

fig.patches.append(Rectangle((.04,.113),.92,.278,transform=fig.transFigure,color=PALE,lw=0,zorder=-1))
fig.text(.055,.357,'c',weight='bold',color=INK,size=15)
fig.text(.083,.357,'Tool-claim metrics are scorable for the completed baseline only',weight='bold',color=INK,size=12)
fa=fig.add_axes([.185,.165,.278,.145],facecolor=PALE)
metrics=['precision_strict','recall_strict','f1_strict']; labels=['Strict precision','Strict recall','Strict F1']
values=[float(records['baseline']['row'][k]) for k in metrics]
for i,v in enumerate(values):
    fa.plot([0,v],[2-i,2-i],color='#B4D3E1',lw=5,solid_capstyle='round')
    fa.scatter(v,2-i,color=BLUE,s=48,zorder=4)
    fa.text(v+.045,2-i,f'{v:.3f}',va='center',color=BLUE,weight='bold',size=9)
fa.set_yticks([2,1,0],labels);fa.set_xticks([0,.5,1]);fa.set_xlim(0,1.16);fa.set_ylim(-.45,2.45)
fa.tick_params(axis='y',length=0,labelsize=9);fa.tick_params(axis='x',length=3,labelsize=8)
fa.spines['left'].set_visible(False);fa.spines['bottom'].set_color('#B7C5CE')
fig.text(.55,.299,'HARNESS ON: NOT SCORABLE',color=RED,weight='bold',size=12)
fig.text(.55,.262,'No final report → intended tool set is reasoning-only.',color=INK,size=10)
fig.text(.55,.236,'Stored precision = 1.0 is excluded from the comparison.',color=INK,size=10)
fig.text(.55,.172,'The pilot does not establish a general harness effect.\nReplication and matched completion are still needed.',color=MUTED,size=10,linespacing=1.5)
fig.text(.04,.073,'Interpretation: pilot endpoint differences cannot establish a general harness advantage.',color=INK,size=10,weight='bold')
fig.text(.04,.043,'No replicates or error bars. Prediction-only; no reporter assay. Legacy by date; reporter cargo unverified.',color=MUTED,size=9)
fig.text(.96,.018,'Frozen source records + build.py  |  No synthetic observations',color=MUTED,size=8,ha='right')
for ext in ['pdf','png','svg']:
    fig.savefig(ROOT/f'SI-X2.{ext}',dpi=200,facecolor='white')
plt.close(fig)
print('Rendered SI-X2.pdf, SI-X2.png, SI-X2.svg from frozen source records.')
