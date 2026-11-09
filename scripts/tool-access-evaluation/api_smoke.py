#!/usr/bin/env python3
"""Separate, bounded infrastructure-only API smoke; no scientific inference."""
from __future__ import annotations
import argparse
import asyncio
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

import run_access_study as runner


class DisabledScience:
    def __init__(self):
        self.events=[]
        self.oracle_evaluations=0
        self.cancelled=False
    def begin_attempt(self, task, log_dir):
        self.task=task
        self.events=[]
        self.oracle_evaluations=0
        self.cancelled=False
    def call(self, method, arguments, *, access='native'):
        return {'error':{'type':'ScienceDisabled','message':'Infrastructure smoke makes no scientific calls'}}


async def smoke(manifest_path, output_root):
    manifest_path=Path(manifest_path).resolve()
    output_root=Path(output_root).resolve()
    output_root.mkdir(parents=True,exist_ok=False)
    original=json.loads(manifest_path.read_text())
    (output_root/'source_manifest.sha256').write_text(hashlib.sha256(manifest_path.read_bytes()).hexdigest()+'\n')
    runner.SYSTEM_PROMPT='You are testing an execution interface. Use run_python to compute the requested arithmetic and write the requested local JSON file. No scientific work is needed. Finish after the file is written.'
    manifest={
        'model':original['model'],
        'context':{},
        'limits':{'max_turns':5,'timeout_seconds':180,'code_timeout_seconds':30,'total_api_budget_usd':2.0},
        'tasks':[{'task_id':'API_SMOKE','context_id':'infrastructure-only',
            'level':'single_operation','target_celltype':'none','stage':'none',
            'target_head_indices':[0],'background_head_indices':[1],
            'objective':{'mode':'target_only','epsilon':None},'candidates':[],
            'total_scientific_work_cap':{'prediction_sequences':0},
            'prompt':'Use run_python to calculate 7 * 8, then write /workspace/smoke.json containing exactly {"answer": 56}. Do not invoke scientific tools.'}],
        'cells':[{'run_id':f'API_SMOKE_{arm}','task_id':'API_SMOKE','arm':arm,'rep':0,'max_budget_usd':1.0} for arm in ['B','C']]
    }
    (output_root/'smoke_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    report={'status':'fail','purpose':'API/SDK/sandbox infrastructure only; excluded from 24 study sessions',
        'started_at':datetime.now(timezone.utc).isoformat(),'runs':[],'api_cap_usd':2.0}
    try:
        for cell in manifest['cells']:
            meta=await runner.run_attempt(manifest,cell,DisabledScience(),output_root/cell['run_id'])
            artifact=output_root/cell['run_id']/'workspace/smoke.json'
            valid=artifact.is_file() and artifact.resolve().is_relative_to(artifact.parent.resolve()) and json.loads(artifact.read_text())=={'answer':56}
            record={'run_id':cell['run_id'],'status':meta['status'],'cost_status':meta['cost_status'],
                'total_cost_usd':meta['total_cost_usd'],'smoke_file_correct':valid,
                'scientific_forwards':meta['oracle_evaluations']}
            report['runs'].append(record)
            if not valid or meta['status']!='completed' or meta['cost_status']!='known':
                raise RuntimeError(f'Infrastructure smoke failed: {record}')
        report['status']='pass'
    except BaseException as exc:
        report['error']={'type':type(exc).__name__,'message':str(exc)}
    finally:
        report['finished_at']=datetime.now(timezone.utc).isoformat()
        report['known_api_cost_usd']=sum(r['total_cost_usd'] for r in report['runs'] if r['cost_status']=='known')
        report['cost_complete']=len(report['runs'])==2 and all(r['cost_status']=='known' for r in report['runs'])
        (output_root/'api_smoke_report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
    return 0 if report['status']=='pass' else 1


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--manifest',required=True,type=Path)
    p.add_argument('--output-root',required=True,type=Path)
    a=p.parse_args()
    raise SystemExit(asyncio.run(smoke(a.manifest,a.output_root)))
if __name__=='__main__':main()
