#!/usr/bin/env python3
"""Time one or more identical calls via the core CensusTools production API."""
import argparse
import hashlib
import importlib.metadata
import json
import pathlib
import resource
import sys
import time

started = time.monotonic()
def emit(event, **fields):
    print(json.dumps({"event": event, "elapsed_s": round(time.monotonic()-started, 4), **fields}, allow_nan=False, default=str), flush=True)
def rss_bytes():
    try:
        for line in pathlib.Path('/proc/self/status').read_text().splitlines():
            if line.startswith('VmRSS:'):
                return int(line.split()[1]) * 1024
    except OSError:
        return None
    return None

p = argparse.ArgumentParser()
p.add_argument('--cells', type=int, required=True)
p.add_argument('--case', required=True)
p.add_argument('--target', required=True)
p.add_argument('--tissue', default=None)
p.add_argument('--genes', nargs='+', required=True)
p.add_argument('--repeats', type=int, default=2)
a = p.parse_args()
if a.cells < 2 or a.repeats < 1 or not a.genes or len(set(a.genes)) != len(a.genes):
    p.error('cells must be >=2, repeats >=1, and genes must be nonempty and unique')
core_import_started = time.monotonic()
from agenticcre.tools.census_tools import CensusTools
from census_profile_validation import validate_expression_result
import agenticcre.tools.census_tools as source
emit('core_import_complete', seconds=round(time.monotonic()-core_import_started, 4),
     source=str(pathlib.Path(source.__file__).resolve()),
     source_sha256=hashlib.sha256(pathlib.Path(source.__file__).read_bytes()).hexdigest(),
     python=sys.version,
     versions={x:importlib.metadata.version(x) for x in ['cellxgene-census','tiledbsoma','numpy','pandas']})
tools = CensusTools(census_version='2025-11-08')
results=[]
for i in range(a.repeats):
    label='first_in_process' if i == 0 else f'repeat_same_process_{i}'
    params={'gene_ids':a.genes,'target_celltype':a.target,'organism':'human','tissue':a.tissue,
            'max_cells':a.cells,'seed':0}
    before_rss=rss_bytes()
    emit('call_started',case=a.case,condition=label,parameters={**params,'census_version':'2025-11-08'},rss_before_bytes=before_rss)
    call_started=time.monotonic()
    result=tools.validate_expression(**params)
    call_seconds=time.monotonic()-call_started
    after_rss=rss_bytes()
    validate_expression_result(result, a.genes, a.cells)
    receipt={'case':a.case,'condition':label,'call_seconds':round(call_seconds,4),
             'rss_before_bytes':before_rss,'rss_after_bytes':after_rss,
             'n_cells':result['n_cells'],'n_cells_matching':result.get('n_cells_matching'),
             'n_genes_found':result['n_genes_found'],'genes':result['genes'],
             'selected_joinids_sha256':result.get('sample_joinids_sha256'),
             'sampling_method':result.get('sampling_method'),
             'census_version':result.get('census_version')}
    emit('call_finished',**receipt)
    results.append(receipt)
if len(results)>1:
    first=results[0]
    for other in results[1:]:
        if (first['n_cells'],first['n_cells_matching'],first['selected_joinids_sha256'],first['genes']) != \
           (other['n_cells'],other['n_cells_matching'],other['selected_joinids_sha256'],other['genes']):
            raise AssertionError(f"same-process repeat changed result: {first} vs {other}")
emit('completed',status='passed',calls=len(results),max_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024)
