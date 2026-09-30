#!/usr/bin/env python3
"""Validate an adjudicated run-addressed CSV and export scorer input.

Does not render figures or remove synthetic labels. Review the resulting scores,
metric definitions and captions before authoring a separate real-results figure.
"""
import argparse,csv,hashlib,json,re
from pathlib import Path
D=Path(__file__).resolve().parent
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('reviewed_csv',type=Path)
p.add_argument('--out',type=Path,default=D/'data/validated_extractions.json')
a=p.parse_args()
with (D/'data/observed_corpus_manifest.csv').open() as f:manifest=list(csv.DictReader(f))
with a.reviewed_csv.open() as f:reviewed=list(csv.DictReader(f))
def key(r):return (r['mode'],r['cell'],r['run_id'])
expected={key(r):r for r in manifest}; provided={key(r):r for r in reviewed}
if len(provided)!=len(reviewed):p.error('duplicate run IDs')
if set(expected)!=set(provided):p.error('reviewed CSV must contain exactly the 120 inventoried runs')
result={}
for k,m in sorted(expected.items()):
 r=provided[k]
 if hashlib.sha256((D/m['local_path']).read_bytes()).hexdigest()!=m['sha256']:p.error(f'raw input hash mismatch: {k}')
 if r['source_sha256']!=m['sha256']:p.error(f'extraction source hash mismatch: {k}')
 if r['adjudication_status']!='VALIDATED':p.error(f'unvalidated row: {k}')
 if not all(r.get(s,'').strip() for s in ['rationale','reviewer','reviewed_at','evidence_quote']):p.error(f'missing review evidence: {k}')
 cl=r['committed_cl'].strip();status=r['extraction_status']
 if status=='COMMITTED':
  if not re.fullmatch(r'CL:\d{7}',cl):p.error(f'invalid committed CL: {k}')
 elif status=='ABSTAINED':
  if cl!='NONE':p.error(f'ABSTAINED must map to NONE: {k}')
 elif status=='UNRESOLVED':
  if cl!='UNRESOLVED':p.error(f'UNRESOLVED must remain explicit: {k}')
 else:p.error(f'unknown extraction status: {k}')
 # Unknown but syntactically valid CL ids are retained, so wrong targets are
 # counted rather than filtered out by the ground-truth candidate list.
 result.setdefault(k[0],{}).setdefault(k[1],[]).append(cl)
a.out.parent.mkdir(parents=True,exist_ok=True)
a.out.write_text(json.dumps(result,indent=2)+'\n')
print(f'Exported {len(reviewed)} validated rows to {a.out}; synthetic draft labels remain unchanged.')
