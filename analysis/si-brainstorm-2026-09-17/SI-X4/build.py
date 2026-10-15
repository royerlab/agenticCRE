"""Preserve the original vector composite, adding review framing; do not rescore."""
from pathlib import Path
import io
import hashlib
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from pypdf import PdfReader,PdfWriter,Transformation
P=Path(__file__).resolve().parent
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'pdf.fonttype':42,'svg.fonttype':'none'})
SOURCE_HASHES = {'pdf': '4d4fd65a6c7f290d34ac2f8605ca692a29b914dc5a4426d768c75e1841b28fe2', 'png': 'aa1f258755694a3d4521c0bbb3ef8d33d107616840c5ead5108720ae6e836c39'}

SOURCE_DIR = P.parents[2]/'analysis/polygraph-validation'

def source_panel(ext):
    name = f'ood_discrimination_validation.{ext}'
    local = P/'data'/name
    path = local if local.is_file() else SOURCE_DIR/name
    if not path.is_file():
        raise FileNotFoundError(
            f'SI-X4 re-frames the polygraph OOD panel; it does not recompute it. '
            f'Neither copy of {name} is present.\n'
            f'  local copy:   {local}\n'
            f'  source panel: {SOURCE_DIR/name}\n'
            f'{SOURCE_DIR} holds the panel and the script that writes it '
            f'(run_validation.py). Restore that folder, or copy {name} into {P/"data"}.')
    if hashlib.sha256(path.read_bytes()).hexdigest() != SOURCE_HASHES[ext]:
        raise ValueError(f'Original panel differs from the audited snapshot: {path}')
    return path

def require_sources():
    """Resolve both panels before any rendering, so a missing one fails up front.

    Checked here because the PNG is read only at the end. Without this, a tree
    that holds the PDF but not the PNG writes SI-X4.pdf and then dies.
    """
    for ext in SOURCE_HASHES: source_panel(ext)

def frame():
    fig=plt.figure(figsize=(12,10.5),facecolor='white')
    fig.text(.045,.96,'Optional SI | K-mer OOD discrimination is limited',fontsize=20,weight='bold',color='#203440')
    fig.text(.045,.925,'DISCUSSION DRAFT  •  EXISTING REAL VALIDATION PANELS  •  original curves preserved',fontsize=10,color='#8A551A')
    fig.text(.045,.061,'Pooled AUROC: catalog 0.7644; full-window 0.7503. Both are below the stated 0.8 criterion.',fontsize=10,color='#8A551A')
    fig.text(.045,.039,'Strong discrimination of gross low complexity; weak separation of composition-matched negatives. Advisory QC only.',fontsize=9,color='#516675')
    fig.text(.045,.019,'146 designed sequences are an unlabelled query set, not an independent positive/negative validation cohort.',fontsize=9,color='#516675')
    return fig
require_sources()
fig=frame();buf=io.BytesIO();fig.savefig(buf,format='pdf');plt.close(fig);buf.seek(0)
page=PdfReader(buf).pages[0]
source=PdfReader(source_panel('pdf')).pages[0]
sw,sh=float(source.mediabox.width),float(source.mediabox.height)
w,h=12*72,10.5*72
scale=min(.94*w/sw,.805*h/sh);dx=(w-sw*scale)/2;dy=.10*h+(.805*h-sh*scale)/2
page.merge_transformed_page(source,Transformation().scale(scale).translate(dx,dy))
writer=PdfWriter();writer.add_page(page)
with (P/'SI-X4.pdf').open('wb') as f:writer.write(f)
fig=frame();ax=fig.add_axes([.03,.10,.94,.805]);ax.imshow(plt.imread(source_panel('png')));ax.axis('off')
fig.savefig(P/'SI-X4.png',dpi=180);fig.savefig(P/'SI-X4.svg');plt.close(fig)
print('Preserved source PDF vectors; PNG/SVG preview embeds original raster.')
