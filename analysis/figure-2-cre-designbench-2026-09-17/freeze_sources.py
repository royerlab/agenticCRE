"""Preserve the existing reviewer simulation; does not launch any agents or experiments."""
from pathlib import Path
import json,shutil,hashlib,subprocess
P=Path(__file__).resolve().parent
W=Path('/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-simulated-eval')
E=W/'analysis/simulated-reviewer-panel'
S=Path('/tmp/claude-5223/-hpc-projects-data-science-yangjoon-kim-github-repos-agenticCRE/dda4f23a-cce4-46ac-b51b-c4211a0c28be/scratchpad/eval')
C=Path('/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-cre-designbench')
manifest=[]
def freeze(src,rel,tracking):
 dst=P/rel;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst)
 manifest.append({'source':str(src),'local':rel,'bytes':src.stat().st_size,'sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'source_tracking':tracking})
for src,rel in [('findings/v2/marks_long.csv','data/marks_long.csv'),('findings/v2/stats.json','data/source_stats.json'),('harness/v2/rubric15.json','data/rubric15.json'),('harness/personas.json','data/personas.json'),('harness/v2/BRIEF_V2.md','source_code/BRIEF_V2.md'),('harness/v2/build_v2.py','source_code/original_build_v2.py'),('harness/v2/panel_v2.wf.js','source_code/panel_v2.wf.js'),('README.md','source_code/source_README.md')]:freeze(E/src,rel,'tracked in eval/simulated-reviewer-panel at 2818dbd')
for group in ['marks_v2','retest_v2','panes_v2']:
 for f in sorted((S/group).glob('*')):
  if f.is_file():freeze(f,f'data/raw/{group}/{f.name}','temporary Claude session; outside Git')
freeze(S/'contaminated_v2.json','data/worked_example_pairs.json','temporary Claude session; outside Git')
for group in ['audits','feedback']:
 for f in sorted((E/f'findings/v2/{group}').glob('*.json')):freeze(f,f'data/{group}/{f.name}','tracked in eval/simulated-reviewer-panel at 2818dbd')
freeze(C/'analysis/designbench-review/runs-run4.json','data/runs-run4.json','tracked in designbench-rail-13rows at 260a73b')
freeze(W/'scripts/cre-designbench/tasks/zebrahub_decima_heads.json','data/zebrahub_decima_heads.json','tracked in eval/simulated-reviewer-panel at 2818dbd')
(P/'sources_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
(P/'data/source_revisions.json').write_text(json.dumps({str(x):subprocess.check_output(['git','-C',str(x),'rev-parse','HEAD'],text=True).strip() for x in [W,C]},indent=2)+'\n')
print(f'Preserved {len(manifest)} source files ({sum(x["bytes"] for x in manifest):,} bytes).')
