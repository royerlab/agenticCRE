"""Refresh frozen SI-4 sources from their original local worktrees; not required to render."""
from pathlib import Path
import hashlib,json,shutil,subprocess
HERE=Path(__file__).resolve().parent
BASE=Path('/hpc/projects/data.science/yangjoon.kim/github_repos')
BIO=BASE/'agenticCRE-biologist-peaks-distal'
PARTS=BASE/'agenticCRE-peaks-parts-list'
W=HERE.parents[2]
items=[]
def freeze(root,rel,dst):
 src=root/rel; dest=HERE/dst; dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dest)
 tracked=bool(subprocess.run(['git','-C',str(root),'ls-files','--',rel],capture_output=True,text=True).stdout.strip())
 ignore=subprocess.run(['git','-C',str(root),'check-ignore','-v',rel],capture_output=True,text=True).stdout.strip()
 items.append(dict(original_path=str(src),frozen_path=dst,sha256=hashlib.sha256(dest.read_bytes()).hexdigest(),bytes=dest.stat().st_size,tracked=tracked,ignore_rule=ignore))
root='analysis/biologist_peaks_distal_mhb/'
freeze(BIO,root+'jaccard_report.json','data/jaccard_report.json')
freeze(BIO,root+'biologist_report_mhb_pax2a_validation.json','data/pax2a_validation_report.json')
freeze(BIO,root+'raw_peaks_response.json','data/pax2a_raw_peaks_response.json')
for name in ['decima_candidates_daniocell.csv','decima_predictions_daniocell.npy','decima_tasks_daniocell.csv','decima_predictions_daniocell.candidate_order.txt','summary_daniocell.json','slurm_33416073.out']:
 freeze(BIO,root+'zebrahub_decima_validation/'+name,'data/zebrahub/'+name)
for name in ['01_validate_mhb_pax2a.py','03_validate_candidates_daniodecima.py','04_overlay_endogenous_on_pareto.py','submit_03_validate_candidates_zebrahub_decima.sh']:
 freeze(BIO,'scripts/biologist_peaks_distal/'+name,'source_code/'+name)
freeze(BIO,'src/agenticcre/sdk/tools/decima_tools.py','source_code/decima_tools.py')
freeze(BIO,'docs/research/biologist-peaks-distal-pareto-overlay.md','source_code/original_overlay_notes.md')
for src in sorted((PARTS/'results/peaks-parts-list').glob('*/decima_validation_*.csv')):
 if src.name in {'decima_validation_zebrahub.csv','decima_validation_daniocell.csv'}:
  freeze(PARTS,str(src.relative_to(PARTS)),'data/parts_list_reference/'+src.parent.name+'/'+src.name)
(HERE/'sources_manifest.json').write_text(json.dumps(items,indent=2)+'\n')
print(f'Frozen {len(items)} source files; {sum(i["bytes"] for i in items):,} bytes')
