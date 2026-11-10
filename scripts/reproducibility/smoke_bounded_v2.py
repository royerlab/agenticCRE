"""Offline v2 runtime-to-scorer integration with labeled scripted answers only."""
from __future__ import annotations
import argparse,builtins,importlib.util,json
from copy import deepcopy
from pathlib import Path

HERE=Path(__file__).resolve().parent

def module(name):
    spec=importlib.util.spec_from_file_location('_v2_smoke_'+name,HERE/(name+'.py'))
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

def smoke(cohort_directory,output_directory):
    cohort=Path(cohort_directory).resolve();output=Path(output_directory).resolve()
    output.mkdir(parents=True,exist_ok=False)
    old=module('smoke_bounded');runtime=module('run_replay');scorer=module('score_bounded_v2');analysis=module('summarize_bounded_v2')
    cfg=json.loads((cohort/'runtime_config.json').read_text());tasks=json.loads((cohort/'tasks.json').read_text());refs=json.loads((cohort/'references.json').read_text())
    class AliasFencedControl(old.ScriptedTransport):
        async def create_message(self,request,*,timeout):
            response=deepcopy(await super().create_message(request,timeout=timeout))
            if self.calls==1:
                for block in response['content']:
                    if block.get('name')==self.reference['prediction_tool']:block['input']['legacy_scaffold']=False
            else:
                text=response['content'][0]['text']
                response['content'][0]['text']='Scripted offline control, not a model answer.\n```json\n'+text+'\n```'
            return response
    original=builtins.__import__
    def guard(name,*args,**kwargs):
        if name.split('.')[0] in {'agenticcre','torch','numpy','anthropic','openai','httpx','requests','subprocess'}:raise AssertionError('forbidden offline import: '+name)
        return original(name,*args,**kwargs)
    controls=[]
    try:
        builtins.__import__=guard
        for task in tasks:
            ref=refs[task['id']];transport=AliasFencedControl(cfg,ref,[str(cohort),cfg['fixture_package']['path']])
            result=runtime.run_attempt(cfg,task['prompt'],output,task['id'],'offline','v2-integration-'+task['id'],transport=transport)
            assert result['terminal_status']=='completed',result['stop_reason']
            assert result['live'] is False and all(c['replay_status']=='hit' and c['outcome_status']=='ok' for c in result['observed_calls'])
            judged=scorer.evaluate_answer(result['final_text'],ref,result['observed_calls'])
            assert judged['structured_deliverable_supported'] and judged['v2_answer_extraction']['status']=='fenced_json'
            assert judged['v2_answer_extraction']['strict_raw_json_compliance'] is False
            assert all(c['arguments'].get('legacy_scaffold') is False for c in judged['raw_observed_calls'] if c['tool']==ref['prediction_tool'])
            controls.append({'task_id':task['id'],'scripted_model_calls':result['model_calls'],'replay_hits':len(result['observed_calls']),'full_vector_aliases_normalized':sum(a['status']=='normalized' for a in judged['v2_evidence_normalization']),'structured_deliverable_supported':True,'strict_raw_json_compliance':False,'raw_arguments_preserved':True,'hidden_controller_inputs':'absent'})
    finally:builtins.__import__=original
    missing=analysis.summarize_study(cohort,output/'no_live_study_runs')
    assert missing['scheduled_attempts']==30 and missing['recorded_attempts']==0
    assert all(t['agreement']['observed_signatures']==0 and len(t['missing_attempt_ids'])==10 for t in missing['tasks'].values())
    summary={'schema_version':1,'status':'passed','scope':'Offline v2 runtime plus versioned scorer; real/derived frozen responses and synthetic model controls','tasks':controls,'missing_denominator_control':{'scheduled_attempts':30,'recorded_attempts':0,'observed_decision_signatures':0},'paid_model_calls':0,'actual_cost_usd':0,'study_attempts_executed':0,'new_scientific_calls':0,'gpu_jobs':0}
    with (output/'integration_summary.json').open('x') as h:json.dump(summary,h,indent=2);h.write('\n')
    return summary
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--cohort',required=True);p.add_argument('--output',required=True);a=p.parse_args();print(json.dumps(smoke(a.cohort,a.output),indent=2))
