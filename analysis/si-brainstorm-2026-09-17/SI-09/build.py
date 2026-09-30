#!/usr/bin/env python3
"""Render SI-09 discussion layout. Every result is synthetic; only inventory is observed.

Offline regeneration: python build.py
This intentionally has no --real switch: validated results require a new data path,
provenance review, and caption update, so changing CSV numbers cannot silently
remove the synthetic labels.
"""
from pathlib import Path
import csv, math, shutil
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Rectangle

D = Path(__file__).resolve().parent
CELLS = ['cardiomyocyte_heart','tuft_small_intestine','beta_cell_pancreas','pneumocyte_lung']
LABELS = ['Cardiomyocyte','Tuft cell','Beta cell','Pneumocyte']
MODES = ['substring','fetch_all']
COLORS = ['#4D74A6','#BD7154']
INK = '#24364B'; GREY = '#667484'; ORANGE = '#99461D'; WARM = '#FFF4E8'; TEAL = '#1F7368'

def read_csv(name):
    with (D/'data'/name).open() as f: return list(csv.DictReader(f))

def wilson(k,n):
    z=1.96;p=k/n;den=1+z*z/n
    center=(p+z*z/(2*n))/den
    half=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return max(0,center-half), min(1,center+half)

# Deliberately invented deterministic counts, distinct from the historic table.
# These are not estimated from logs, and no narrative conclusion is inferred.
def write_synthetic_counts():
    specs={
      'substring':[(12,9,2,1,0),(10,10,3,1,1),(11,11,2,1,1),(9,7,4,1,1)],
      'fetch_all':[(11,8,3,1,0),(12,12,2,1,0),(10,10,3,1,1),(12,10,1,1,1)],
    }
    rows=[]
    for mode in MODES:
        for cell,(correct,modal,abstain,unresolved,wrong) in zip(CELLS,specs[mode]):
            assert correct+abstain+unresolved+wrong==15
            rows.append(dict(evidence='SYNTHETIC_PLACEHOLDER_NOT_EVIDENCE',mode=mode,cell=cell,n=15,correct=correct,modal_equivalence=modal,abstention=abstain,unresolved=unresolved,wrong_commit=wrong))
    with (D/'data/synthetic_placeholder_counts.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    return rows


def title(ax,letter,name):
    ax.text(-.01,1.10,letter,transform=ax.transAxes,fontsize=16,fontweight='bold',color=INK)
    ax.text(.052,1.10,name,transform=ax.transAxes,fontsize=12,fontweight='bold',color=INK)


def synthetic(ax):
    ax.set_facecolor(WARM)
    ax.text(.5,.985,'SYNTHETIC PLACEHOLDER — NOT EVIDENCE',ha='center',va='top',transform=ax.transAxes,fontsize=8.4,fontweight='bold',color=ORANGE,
      bbox=dict(facecolor=WARM,edgecolor='none',alpha=.96,pad=3))


def result_bars(ax,rows,field,letter,name,ylabel):
    title(ax,letter,name)
    x=np.arange(4);width=.29
    for j,mode in enumerate(MODES):
        group=[next(r for r in rows if r['cell']==c and r['mode']==mode) for c in CELLS]
        y=np.array([r[field]/r['n'] for r in group])
        bounds=[wilson(r[field],r['n']) for r in group]
        err=np.array([[p-lo for p,(lo,hi) in zip(y,bounds)],[hi-p for p,(lo,hi) in zip(y,bounds)]])
        xs=x+(j-.5)*.36
        ax.bar(xs,y,width,color=COLORS[j],alpha=.85,hatch='//',label=mode,edgecolor='white',linewidth=.8,zorder=3)
        if field == 'correct':
            ax.errorbar(xs,y,yerr=err,fmt='none',ecolor=INK,elinewidth=1,capsize=3,zorder=4)
        for xx,r in zip(xs,group):ax.text(xx,.035,f"{r[field]}/15",ha='center',va='bottom',color='white',fontweight='bold',fontsize=8,rotation=0)
    ax.set_ylim(0,1.20);ax.set_yticks([0,.25,.5,.75,1],['0','25','50','75','100'])
    ax.set_xticks(x,LABELS,fontsize=9);ax.set_ylabel(ylabel,fontsize=10)
    ax.grid(axis='y',color='#E6E0D9',linewidth=.7,zorder=0)
    ax.spines[['top','right']].set_visible(False)
    for spine in ['left','bottom']:ax.spines[spine].set_color('#C4CAD0')
    ax.tick_params(length=0,pad=6,labelcolor=GREY)
    synthetic(ax)


def main():
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'pdf.fonttype':42,'ps.fonttype':42,'svg.fonttype':'none'})
    rows=write_synthetic_counts(); inventory=read_csv('observed_inventory.csv')
    fig=plt.figure(figsize=(15,9.4),facecolor='#FCFDFC')
    fig.text(.055,.952,'SI–9  |  Grounding a biological target',fontsize=23,fontweight='bold',color=INK)
    fig.text(.055,.914,'Compare correctness, label consistency, and abstention across cell-type resolution modes.',fontsize=12,color=GREY)
    fig.add_artist(Rectangle((.055,.858),.89,.038,transform=fig.transFigure,facecolor=WARM,edgecolor='#E1C8B0'))
    fig.text(.068,.872,'DISCUSSION DRAFT  •  SYNTHETIC RESULTS IN B–D  •  Panel A is observed file inventory',fontsize=10,fontweight='bold',color=ORANGE)
    gs=fig.add_gridspec(2,2,left=.066,right=.945,top=.786,bottom=.126,hspace=.57,wspace=.28,width_ratios=[.91,1.09])
    axa=fig.add_subplot(gs[0,0]); axa.axis('off'); title(axa,'A','A balanced source corpus survives')
    axa.text(.01,1.01,'OBSERVED INVENTORY',fontsize=9,fontweight='bold',color=TEAL)
    axa.text(.01,.81,'120',fontsize=40,fontweight='bold',color=INK)
    axa.text(.235,.85,'final-text files\n603,690 bytes preserved',fontsize=11,color=GREY,va='center',linespacing=1.5)
    xcenters=[.30,.49,.68,.88]
    for x,label in zip(xcenters,['Cardiac','Tuft','Beta','Lung']): axa.text(x,.64,label,ha='center',fontsize=10,color=INK)
    for j,mode in enumerate(MODES):
        y=.50-j*.17;axa.text(.01,y,mode,va='center',fontsize=10,color=INK)
        for x,cell in zip(xcenters,CELLS):
            n=int(next(r['n_final_text'] for r in inventory if r['mode']==mode and r['cell']==cell))
            axa.add_patch(Rectangle((x-.078,y-.065),.156,.13,facecolor='#E6F1EE',edgecolor='white'))
            axa.text(x,y,str(n),ha='center',va='center',fontweight='bold',fontsize=13,color=TEAL)
    axa.text(.01,.105,'Counts indicate available outputs, not successful resolutions.',fontsize=9.3,color=GREY)
    axa.text(.01,.015,'Saved adjudicated extraction: not located in the audited sources.',fontsize=9.3,fontweight='bold',color=INK)
    axb=fig.add_subplot(gs[0,1]);result_bars(axb,rows,'correct','B','Correct target commitments','Correct commitment (%)')
    axb.legend(frameon=False,ncol=2,loc='upper right',bbox_to_anchor=(1,1.25),fontsize=9)
    axd=fig.add_subplot(gs[1,0]);axd.axis('off');title(axd,'C','Keep abstention visible')
    synthetic(axd)
    axd.add_patch(Rectangle((0,0),1,1,transform=axd.transAxes,facecolor=WARM,zorder=-1))
    for x,label in zip(xcenters,['Cardiac','Tuft','Beta','Lung']):axd.text(x,.78,label,ha='center',fontsize=10,color=INK)
    for j,mode in enumerate(MODES):
        y=.61-j*.24;axd.text(.01,y,mode,va='center',fontsize=10,color=INK)
        for x,cell in zip(xcenters,CELLS):
            r=next(r for r in rows if r['mode']==mode and r['cell']==cell)
            axd.text(x,y,f"{r['abstention']}/15",ha='center',va='center',fontweight='bold',fontsize=15,color=ORANGE)
            axd.text(x,y-.10,f"U: {r['unresolved']}  W: {r['wrong_commit']}",ha='center',va='center',fontsize=8.5,color=GREY)
    axd.text(.01,.13,'Abstentions / all runs; U = unresolved extraction; W = wrong target.',fontsize=8.9,color=GREY)
    axd.text(.01,.025,'All counts in this panel are invented layout examples.',fontsize=9,fontweight='bold',color=ORANGE)
    axc=fig.add_subplot(gs[1,1]);result_bars(axc,rows,'modal_equivalence','D','Consistency after synonym grouping','Modal-class agreement (%)')
    fig.text(.055,.060,'B–D use invented counts. B: Wilson 95% intervals for correctness (n = 15). D: descriptive modal fractions, no intervals.',fontsize=10,color=ORANGE)
    fig.text(.055,.031,'Replace only after run-level adjudication, evidence review, and a metric audit. Tuft synonyms share one class; AT1 and AT2 remain distinct.',fontsize=9.5,color=GREY)
    for ext in ['pdf','png','svg']:
        dest=D/f'draft_synthetic_results.{ext}'
        fig.savefig(dest,dpi=190,facecolor=fig.get_facecolor())
        shutil.copyfile(dest,D/f'SI-09.{ext}')
    plt.close(fig)
    print('Rendered observed inventory + unmistakably synthetic result layout.')

if __name__=='__main__':main()
