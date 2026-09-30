from pathlib import Path
import json, shutil, csv, hashlib, subprocess
P=Path(__file__).resolve().parent
S=Path('/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ism-constructs-piglet/cross-locus')
W=Path('/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration')
manifest=[]
def copy(src,dst):
    dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst)
    manifest.append({'source':str(src),'frozen':str(dst.relative_to(P)),'bytes':src.stat().st_size,'sha256':hashlib.sha256(src.read_bytes()).hexdigest()})
for name in ['cross_locus_summary.csv','cross_locus_transfer_matrix.csv']:copy(S/name,P/'data'/name)
rows=list(csv.DictReader((P/'data/cross_locus_summary.csv').open()));seqs=[]
for i,r in enumerate(rows):
    ct={'MHB':'midbrain_hindbrain_boundary','adaxial':'adaxial_cell'}[r['celltype_label']]
    if r['locus']=='MHB_default':src=W/f'results/seed-exploration-log-gap-{ct}'/r['condition_name']/'summary.json'
    else:src=S/ct/r['locus']/r['condition_name']/'metadata.json'
    copy(src,P/'data/raw_metadata'/f'{i:02}.json');d=json.loads(src.read_text())
    seqs.append({'celltype':r['celltype_label'],'condition':r['condition_name'],'locus':r['locus'],'best_sequence':d['best_sequence'],'start_sequence':d['start_sequence'],'target_mean':d['target_mean'],'background_mean':d['background_mean'],'epsilon':d.get('log_gap_epsilon',d.get('ratio_epsilon',.1)),'source':str(src)})
with (P/'data/endpoint_sequences.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=seqs[0].keys());w.writeheader();w.writerows(seqs)
for name in ['plot_cross_locus_panels.py','analyze_cross_locus.py','cross_predict_scores.py','run_cross_locus_ism.py']:copy(W/'scripts/cross_locus'/name,P/'reference_scripts'/name)
for stem in ['panel_B_seqdiv_mhb','panel_D_score_vs_identity_mhb']:
    for ext in ['pdf','png']:copy(S/'figures'/f'{stem}.{ext}',P/'existing_panels'/f'{stem}.{ext}')
(P/'sources_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(f'Frozen {len(manifest)} source files; {len(seqs)} endpoint sequences.')
