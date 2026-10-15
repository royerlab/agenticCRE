#!/usr/bin/env python3
"""Render the audited Figure 2 tables without the local-only full trace snapshot.

Recheck all initial-round plot statistics against the committed long-form marks.
Full raw-sheet and repeat-reading audits remain in build.py for the HPC snapshot.
"""
from collections import Counter
import hashlib
import json
import math
import pandas as pd
import build

ROOT = build.ROOT

def main():
    manifest=json.loads((ROOT/'repository_inputs.json').read_text())
    for entry in manifest:
        path=ROOT/entry['path']
        if hashlib.sha256(path.read_bytes()).hexdigest()!=entry['sha256']:
            raise ValueError(f'Plot input changed since its source audit: {path}')
    marks=pd.read_csv(ROOT/'data/marks_long.csv')
    items=pd.read_csv(ROOT/'derived/item_summary.csv')
    runs=pd.read_csv(ROOT/'derived/run_scores.csv')
    case=json.loads((ROOT/'derived/case_C3_evidence.json').read_text())
    summary=json.loads((ROOT/'derived/summary.json').read_text())
    assert len(marks)==5100 and not marks.duplicated(['persona','run','item']).any()
    assert len(items)==15 and len(runs)==34
    assert marks.groupby(['persona','run']).size().eq(15).all()
    for row in items.itertuples():
        group=marks[marks.item==row.item]
        for value in build.VALUES:
            assert int((group.value==value).sum())==getattr(row,value)
        units=list(group.groupby('run').value.apply(list))
        build.check_number(build.nominal_alpha(units),row.alpha)
        build.check_number(build.pair_agreement(units),row.pair_agreement)
        subset=group[group.contaminated==0]
        build.check_number(build.nominal_alpha(list(subset.groupby('run').value.apply(list))),row.alpha_without_worked_examples)
    for row in runs.itertuples():
        count=Counter(marks[marks.run==row.run].value)
        assert sum(count.values())==150
        build.check_number(count['Y']/(count['Y']+count['N']+count['na_agent']),row.specified_score)
        build.check_number(count['Y']/(count['Y']+count['N']),row.yes_no_only)
        build.check_number(count['na_agent']/150,row.na_agent_fraction)
    units=list(marks.groupby(['run','item']).value.apply(list))
    build.check_number(build.nominal_alpha(units),summary['pooled_nominal_alpha'])
    build.check_number(build.pair_agreement(units),summary['pooled_pair_agreement'])
    excerpt=json.loads((ROOT/'data/case_C3_trace_excerpt.json').read_text())
    vocab=json.loads((ROOT/'data/zebrahub_decima_heads.json').read_text())
    stages={json.loads(c['asked_for']).get('timepoint') for c in excerpt['stage_list_calls']}
    stages.discard(None)
    assert stages==set(case['queried_stages']) and len(stages)==6
    assert sum(vocab['heads_per_timepoint'][s] for s in stages)==case['n_queried_heads']==186
    assert vocab['n_heads']==case['n_vocabulary_heads']==304
    assert 'only at 16hpf (and 24hpf)' in build.plain(excerpt['final_rationale'])
    votes=marks[(marks.run=='C3')&(marks.item=='VER-1')].set_index('persona').value.to_dict()
    assert votes==case['votes'] and Counter(votes.values())=={'Y':4,'N':5,'abstain':1}
    build.figure(items,runs,case,summary)
    build.framework(summary)
    print(f'Rendered Figure 2 and framework: {len(manifest)} input hashes and all 5,100 initial marks checked. Repeat discrepancy retained in the audit.')

if __name__=='__main__':
    main()
