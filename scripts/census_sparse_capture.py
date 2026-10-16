#!/usr/bin/env python3
"""Read a previously selected small Census sparse sample without aggregation."""
import argparse
import hashlib
import importlib.metadata
import json
import pathlib
import sys
import time

started=time.monotonic()
def emit(event, **fields):
    print(json.dumps({"event":event,"elapsed_s":round(time.monotonic()-started,4),**fields},allow_nan=False,default=str),flush=True)

p=argparse.ArgumentParser()
p.add_argument('--case',required=True)
p.add_argument('--joinids-json',type=pathlib.Path,required=True)
p.add_argument('--profile-log',type=pathlib.Path,required=True)
p.add_argument('--genes',nargs='+',required=True)
p.add_argument('--artifact-dir',type=pathlib.Path,required=True)
a=p.parse_args()
import numpy as np
import pyarrow as pa
import cellxgene_census
import tiledbsoma
from agenticcre.tools.census_tools import DEFAULT_CENSUS_VERSION, EXPRESSION_TILEDB_CONFIG
from agenticcre.tools.census_tools import _normalize_organism
import agenticcre.tools.census_tools as source
emit('imports_complete',python=sys.version,source=str(source.__file__),
     source_sha256=hashlib.sha256(pathlib.Path(source.__file__).read_bytes()).hexdigest(),
     versions={x:importlib.metadata.version(x) for x in ['cellxgene-census','tiledbsoma','numpy','pandas']})
joinids=json.loads(a.joinids_json.read_text())
ids=np.asarray(joinids['selected_joinids'],dtype=np.int64)
_,org_api=_normalize_organism('human')
org_tiledb,_=_normalize_organism('human')
var_filter='feature_id in ['+', '.join(repr(g) for g in a.genes)+']'
profile_events=[json.loads(line) for line in a.profile_log.read_text().splitlines() if line.startswith('{')]
tool_genes=next(e['genes'] for e in profile_events if e.get('event')=='join_and_output_finished')
profile_sample_hash=next(e['selected_joinids_sha256'] for e in profile_events if e.get('event')=='sampling_finished')
input_sample_hash=hashlib.sha256(np.sort(ids).astype('<i8').tobytes()).hexdigest()
if input_sample_hash != profile_sample_hash:
    raise AssertionError('saved selected IDs do not match profile sampling hash')
with cellxgene_census.open_soma(census_version=DEFAULT_CENSUS_VERSION,
                                tiledb_config=dict(EXPRESSION_TILEDB_CONFIG)) as census:
    with census['census_data'][org_tiledb].axis_query(
        measurement_name='RNA',obs_query=tiledbsoma.AxisQuery(coords=(ids,)),
        var_query=tiledbsoma.AxisQuery(value_filter=var_filter)) as query:
        t=time.monotonic()
        n_obs,n_vars=int(query.n_obs),int(query.n_vars)
        if n_obs != len(ids) or n_vars != len(a.genes):
            raise AssertionError(f"query shape {(n_obs,n_vars)} != {(len(ids),len(a.genes))}")
        obs_joinids=np.sort(np.asarray(query.obs_joinids(),dtype=np.int64))
        if not np.array_equal(obs_joinids,np.sort(ids)):
            raise AssertionError("raw query obs IDs do not equal selected IDs")
        query_var_joinids=np.asarray(query.var_joinids(),dtype=np.int64)
        tables=list(query.X('raw').tables())
        table=pa.concat_tables(tables) if tables else pa.table({})
        emit('raw_stream_finished',seconds=round(time.monotonic()-t,4),nnz=len(table),
             n_obs=query.n_obs,n_vars=query.n_vars)
        cols=set(table.column_names)
        dim0=next(c for c in ('soma_dim_0','soma_joinid') if c in cols)
        dim1=next(c for c in ('soma_dim_1','soma_var_joinid') if c in cols)
        data_col=next(c for c in ('soma_data','data') if c in cols)
        var_joinids=query_var_joinids
        var=(query.var(column_names=['feature_id','feature_name','soma_joinid'])
             .concat().to_pandas().to_dict(orient='records'))
        if (len(var) != len(a.genes) or {str(row['feature_id']) for row in var} != set(a.genes)
            or {int(row['soma_joinid']) for row in var} != set(map(int, query_var_joinids))):
            raise AssertionError(f"var metadata does not map requested features: {var}")
        data=np.asarray(table[data_col].to_numpy())
        if not np.isfinite(data).all():
            raise AssertionError('sparse data contains nonfinite values')
        if any(not np.isfinite(float(g['mean'])) or not np.isfinite(float(g['variance'])) for g in tool_genes):
            raise AssertionError(f"tool stats contain nonfinite values: {tool_genes}")
        import hashlib as _hashlib
        selected_hash=_hashlib.sha256(np.sort(ids).astype('<i8').tobytes()).hexdigest()
        if selected_hash != hashlib.sha256(obs_joinids.astype('<i8').tobytes()).hexdigest() or selected_hash != profile_sample_hash:
            raise AssertionError('query obs ID hash does not match selected sample hash')
        a.artifact_dir.mkdir(parents=True,exist_ok=True)
        np.savez_compressed(a.artifact_dir/f'{a.case}_sparse.npz',
            obs_joinids=obs_joinids,var_joinids=var_joinids,
            soma_dim_0=np.asarray(table[dim0].to_numpy(),dtype=np.int64),
            soma_dim_1=np.asarray(table[dim1].to_numpy(),dtype=np.int64),
            soma_data=data)
        (a.artifact_dir/f'{a.case}_genes.json').write_text(json.dumps({
            'tool_genes':tool_genes,'var_metadata':var,
            'sparse_columns':{'obs':dim0,'var':dim1,'data':data_col},
            'dimensions_are':'global SOMA join IDs'},allow_nan=False))
        emit('exported',case=a.case,obs_joinids=len(obs_joinids),var_joinids=len(var_joinids),
             raw_nnz=len(table),sparse_columns={'obs':dim0,'var':dim1,'data':data_col},
             selected_sha256=selected_hash)
