#!/usr/bin/env python
"""Assemble per-figure drafts, evidence notes, contact sheet, and reproducibility inventory.
Run after each SI-*/build.py. No experiment or source-worktree writes are performed.
"""
from pathlib import Path
import csv, hashlib, io, json, math, re, textwrap
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from PIL import Image
from pypdf import PdfReader, PdfWriter
ROOT=Path(__file__).resolve().parent
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'pdf.fonttype':42,'svg.fonttype':'none'})
ORDER=[f'SI-{i:02}' for i in range(1,10)]+['SI-Table-1','SI-X1','SI-X2','SI-X3','SI-X4']
STATUS={'REAL_DATA':'#217C72','EXISTING_PANELS':'#3670A0','MIXED':'#B07620','SYNTHETIC':'#AB4E65'}

def plain(s):
    s=re.sub(r'\[([^\]]+)\]\([^)]+\)',r'\1',s)
    return s.replace('**','').replace('`','').replace('### ','').replace('## ','').replace('# ','')

def note_pages(title,lines):
    wrapped=[]
    for line in lines:
        wrapped+=textwrap.wrap(plain(str(line)),100,break_long_words=True,replace_whitespace=False) or ['']
    pages=[]
    for start in range(0,max(1,len(wrapped)),43):
        fig=plt.figure(figsize=(8.5,11),facecolor='white')
        fig.text(.07,.945,title if start==0 else title+' (continued)',fontsize=16,weight='bold',color='#203440')
        fig.text(.07,.895,'\n'.join(wrapped[start:start+43]),fontsize=9.5,va='top',linespacing=1.45,color='#263B44')
        fig.text(.07,.04,'AgenticCRE  •  discussion draft  •  17 September 2026',fontsize=9,color='#6F7981')
        buf=io.BytesIO();fig.savefig(buf,format='pdf');plt.close(fig);buf.seek(0);pages.append(buf)
    return pages

def main():
    dirs=sorted([p.parent for p in ROOT.glob('*/metadata.json')],key=lambda p:ORDER.index(p.name) if p.name in ORDER else 99)
    records=[]
    for folder in dirs:
        m=json.loads((folder/'metadata.json').read_text());m['folder']=folder.name
        for name in [f'{folder.name}.pdf',f'{folder.name}.png','build.py','audit.md','caption.md']:
            if not (folder/name).is_file():raise FileNotFoundError(folder/name)
        m['pdf_pages']=len(PdfReader(folder/f'{folder.name}.pdf').pages)
        with Image.open(folder/f'{folder.name}.png') as im:m['image_size']=list(im.size)
        records.append(m)
    (ROOT/'manifest.json').write_text(json.dumps(records,indent=2,ensure_ascii=False)+'\n')
    writer=PdfWriter()
    intro=['Review packet • figures, evidence limits, and editable source files','',
           'This packet branches from si-figures at 6ceb266 and incorporates explicitly sourced newer assets. It is a brainstorming draft. REAL_DATA labels mean surviving experimental or computational outputs; they do not mean biological validation. Synthetic plots are layout proposals and are labelled inside their panels.','',
           'Each figure is followed by its caption and limitations. Full audits, source snapshots, and standalone build.py files are in the corresponding folder. PDF outline bookmarks jump to each figure.','',
           'Review in order: (1) agree on the claim, (2) choose the panels, (3) resolve the listed scientific gaps, (4) replace any synthetic panels before manuscript use.','',
           'Contents:']
    intro += [f"{m['id']}: {m['title']} [{m['status']}]" for m in records]
    for buf in note_pages('AgenticCRE | Supplementary figures',intro):writer.append(PdfReader(buf))
    for m in records:
        folder=ROOT/m['folder'];page=len(writer.pages)
        writer.append(str(folder/f'{folder.name}.pdf'));writer.add_outline_item(f"{m['id']} | {m['title']}",page)
        cap=(folder/'caption.md').read_text().splitlines()
        lines=['EVIDENCE STATUS: '+m['status'],'',*cap,'','Limits / replacement work:']
        lines += ['• '+str(x) for x in m.get('limitations',[])]
        lines += ['',f"Full audit: {folder.name}/audit.md",f"Rebuild: {folder.name}/build.py"]
        for buf in note_pages(m['id']+' | Caption & evidence',lines):writer.append(PdfReader(buf))
    writer.add_metadata({'/Title':'AgenticCRE SI discussion packet — 2026-09-17','/Subject':'Draft figures and explicit evidence status; synthetic plots are not evidence'})
    with (ROOT/'SI_discussion_packet.pdf').open('wb') as f:writer.write(f)
    nrow=math.ceil(len(records)/3)
    fig,axes=plt.subplots(nrow,3,figsize=(15,nrow*4.5),squeeze=False,facecolor='#F4F6F6')
    for ax in axes.flat:ax.axis('off')
    for ax,m in zip(axes.flat,records):
        ax.imshow(Image.open(ROOT/m['folder']/f"{m['folder']}.png"))
        ax.set_title(f"{m['id']} • {m['title']}\n{m['status']}",fontsize=9.5,color=STATUS.get(m['status'],'#263B44'),pad=8)
    fig.suptitle('AgenticCRE | SI discussion contact sheet',fontsize=20,weight='bold',color='#203440',y=.997)
    fig.tight_layout(pad=1.4,rect=(0,0,1,.98))
    for ext in ['png','pdf']:fig.savefig(ROOT/f'contact_sheet.{ext}',dpi=130)
    plt.close(fig)
    # Read human-maintained review fields; rebuilding never writes this CSV.
    with (ROOT/'review_tracker.csv').open(newline='') as f:
        review_rows=list(csv.DictReader(f))
    assert len({r['figure_id'] for r in review_rows})==len(review_rows), 'Duplicate review ID'
    by_id={r['figure_id']:r for r in review_rows}
    assert all(m['id'] in by_id for m in records), 'Missing SI review row'
    def cell(s):
        return str(s).replace('|','\\|').replace('\n','<br>') or '—'
    def review_table(rows):
        out=['| Figure / preview | Title | Evidence | Review / version | Next decision | Feedback | Files |',
             '|---|---|---|---|---|---|---|']
        for r in rows:
            out.append(f"| [{r['figure_id']}]({r['png']}) | {cell(r['title'])} | {cell(r['evidence'])} | {cell(r['review_status'])} · {cell(r['revision'])} | {cell(r['next_decision'])} | {cell(r['feedback'])} | [PDF]({r['pdf']}) · [SVG]({r['svg']}) · [Caption]({r['caption']}) · [Audit]({r['audit']}) |")
        return out
    lines=['# AgenticCRE figure review tracker','',
           'Review index updated 2026-10-05. Figure revisions and update dates are recorded in review_tracker.csv. SI-01 v03 proposes a shared style; the other drafts retain their existing layouts pending review.','',
           '[Contact sheet](contact_sheet.png) · [Complete SI packet](SI_discussion_packet.pdf) · [Editable review tracker (CSV)](review_tracker.csv) · [Review questions](review_questions.md) · [Evidence audit](AUDIT_SUMMARY.md)','',
           'Click a figure ID to open its PNG. Each SI folder now uses its identifier as the filename, for example `SI-01/SI-01.png`, with matching PDF and SVG. `SI-X1`–`SI-X4` remain optional promotion candidates, not assigned final SI numbers.','',
           'To give feedback, reply with the figure ID and panel, for example: **SI-03, panel B: enlarge the axis labels; keep panel A.** Or edit `feedback`, `review_status`, `priority`, `owner`, and `next_decision` in `review_tracker.csv`, then run `python build_packet.py` to refresh this table. Builds preserve that CSV.','',
           'Suggested review states: **Awaiting review → Changes requested → Revised → Approved**; use **Hold** or **Drop** when appropriate. “Approved” records a review decision, not a claim that all scientific limitations are resolved. No individual figure approvals are inferred from earlier general feedback.','',
           '## Supplementary figures and table','',
           'Evidence describes the plotted material; review status describes your iteration decisions. Recorded computational predictions are not wet-lab validation. **SI-09 has observed inventory in panel A and synthetic result placeholders in B–D.**','']
    lines+=review_table([by_id[m['id']] for m in records])
    extras=[r for r in review_rows if r['figure_id'] not in {m['id'] for m in records}]
    if extras:
        lines+=['','## Main-figure drafts from this thread','']+review_table(extras)
    lines+=['','## Rebuild and provenance','',
            '**Style proposal:** SI-01 v03 uses the requested figure-style plugin, with unmodified helpers and mplstyle frozen in `style/`. It uses explicit definition spacing, a rectangular colorbar, 8/6 pt typography, and 18 passing style checks. The v03 layout brings b closer to a with square response plots and shifts the heatmap left. Review S1 before applying this profile to the other SI items.','',
            '**Repository policy:** PNG, PDF, and SVG files in these two draft folders are ignored. Image links become available after a local rebuild. Scripts, compact evidence, captions, audits, and feedback are tracked. The full SI-09 response corpus and scheduler logs remain in the original HPC snapshot. SI-X4 reuses the already-tracked original Polygraph panels and verifies their hashes. Figure 2 uses `render.py` for a fresh-checkout rebuild; its full source-snapshot audit remains available separately.','',
            'PR branch: `figures/si-review-drafts`, based on current `main`; the original drafts used `si-figures` at `6ceb266`. Each SI folder contains its own `build.py` and frozen inputs. The renamed output filenames are used by all 14 builders and the packet assembler.','',
            'Run an individual figure builder after a figure edit, then run `python build_packet.py` here to refresh the packet, contact sheet, review table, manifest, and checksums. `rebuild_all.py` redraws all SI figures before assembly. Figure 2 has its own builder in its linked folder.','',
            'Verified HPC interpreter: `/home/yang-joon.kim/.conda/envs/gReLu/bin/python`. Some SciPy imports need `LD_LIBRARY_PATH=/home/yang-joon.kim/.conda/envs/gReLu/lib`.','',
            '`manifest.json` records panel-level evidence. `file_inventory.csv` records file sizes and SHA-256 checksums. The local-only `filename_changes_2026-09-30.json` maps the 42 old output names to their new names and preserves their unchanged-content hashes. Original source paths and tracking status remain in each audit.','',
            'Review feedback is maintained in `review_tracker.csv`; this README is generated from it. Figure revision dates are changed when figure contents change, not when files are renamed.']
    (ROOT/'README.md').write_text('\n'.join(lines)+'\n')
    inventory=[]
    for p in sorted(ROOT.rglob('*')):
        if p.is_file() and p.name!='file_inventory.csv' and '__pycache__' not in p.parts:
            inventory.append({'file':str(p.relative_to(ROOT)),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
    with (ROOT/'file_inventory.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=['file','bytes','sha256']);w.writeheader();w.writerows(inventory)
    print(f"Assembled {len(records)} items into {len(writer.pages)} PDF pages; inventoried {len(inventory)} files.")
if __name__=='__main__':main()
