#!/usr/bin/env python3
"""Real GPU prediction/optimization acceptance smoke; never invokes an LLM.

Run against a verified frozen snapshot. Short 32 bp sequences make executing the
actual 20-iteration ceiling economical; the async seed route uses full 200 bp
sequences for one iteration. This is infrastructure evidence, not design quality.
"""
from __future__ import annotations
import argparse
import asyncio
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import socket
import time
import threading
import traceback


def write(path, obj):
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(obj, indent=2, allow_nan=False, default=str) + '\n')
    temporary.replace(path)


def unpack(result):
    assert not result.get('isError'), result
    return json.loads(result['content'][0]['text'])


def check_design(result, ceiling):
    assert 'error' not in result, result.get('error')
    assert result['scaffold'] == 'realistic' and not result['legacy_scaffold']
    assert result['minimal_promoter_bp'] > 0 and result['insertion_site'] == 'pIGLET14a'
    assert math.isfinite(result['best_score'])
    assert 1 <= result['num_iterations'] <= ceiling
    assert set(result['best_sequence']) <= set('ACGT')
    csv_path = Path(result['output_csv'])
    assert csv_path.is_file() and csv_path.stat().st_size > 0, csv_path
    return {'path': str(csv_path), 'sha256': hashlib.sha256(csv_path.read_bytes()).hexdigest()}


async def smoke(out, report):
    import torch
    from agenticcre.construct import build_scaffold
    from agenticcre.sdk.tools import decima_tools
    from agenticcre.mcp import optimization_server
    from agenticcre.mcp.slurm_wrapper import execute_with_slurm, get_router
    assert torch.cuda.is_available(), 'GPU required'
    assert os.environ['AGENTICCRE_MAX_OPT_ITERS'] == '20'
    assert os.environ['AGENTICCRE_MAX_OPT_INITS'] == '2'
    assert os.environ['AGENTICCRE_EXECUTION_MODE'] == 'direct'
    # Exercise loaders for restored root assets, rather than just checking names.
    from agenticcre.design.temporal_objective import load_task_mappings
    from agenticcre.sdk.tools.similarity_optimize_tools import _load_similarity_data
    from agenticcre.polygraph.reference import load_reference_sequences
    from agenticcre.utils.gene_lookup import _load_tissue_groups
    task_mapping, grouped_mapping = load_task_mappings()
    similarity, similarity_mapping = _load_similarity_data()
    reference = load_reference_sequences('zebrafish_atac', max_sequences=2)
    tissue_groups = _load_tissue_groups()
    assert task_mapping and grouped_mapping and similarity_mapping
    assert not similarity.empty and len(reference) == 2 and tissue_groups
    report['runtime_asset_loaders'] = {'task_mapping_heads': len(task_mapping),
        'similarity_shape': list(similarity.shape), 'reference_sequences_loaded': len(reference),
        'tissue_group_sections': len(tissue_groups)}
    scaffold = build_scaffold()
    assert scaffold.minimal_promoter_seq and scaffold.transcript_body
    report.update(gpu=torch.cuda.get_device_name(0), router_mode=get_router().mode.value,
                  minimal_promoter_bp=len(scaffold.minimal_promoter_seq))
    assert report['router_mode'] == 'direct'
    sequence = decima_tools.generate_random_sequence(200, 20261008)
    prediction = await execute_with_slurm('decima_predict', {
        'sequence': sequence, 'target_celltype': 'notochord', 'timepoint': '16hpf'})
    assert 'error' not in prediction, prediction
    assert prediction['scaffold'] == 'realistic' and prediction['minimal_promoter_bp'] > 0
    assert prediction['target_count'] > 0 and math.isfinite(prediction['log_gap'])
    report['prediction'] = prediction
    write(out / 'preflight.json', report)
    print('Default-scaffold GPU prediction passed', flush=True)
    # Observe the actual worker boundary without changing arguments or results.
    instance = decima_tools._tools_instance
    report['model_device'] = str(next(instance.model.parameters()).device)
    assert report['model_device'].startswith('cuda')
    checkpoint = Path(instance._find_checkpoint_file())
    report['checkpoint'] = {'path': str(checkpoint), 'size_bytes': checkpoint.stat().st_size,
                            'mtime_ns': checkpoint.stat().st_mtime_ns}
    original = instance.optimize_sequence
    boundaries = []
    boundary_lock = threading.Lock()
    def observe(*args, **kwargs):
        with boundary_lock:
            boundaries.append({'max_iterations': kwargs['max_iterations'],
                               'sequence_bp': len(kwargs['start_sequence']),
                               'output_csv': kwargs['output_csv']})
            write(out / 'worker_boundaries.json', boundaries)
        return original(*args, **kwargs)
    instance.optimize_sequence = observe
    direct = await execute_with_slurm('decima_optimize', {
        'target_celltype': 'notochord', 'timepoint': '16hpf',
        'start_sequence': decima_tools.generate_random_sequence(32, 20261008),
        'max_iterations': 100, 'early_stopping_patience': 100,
        'min_improvement': 0, 'output_csv': str(out / 'direct_cap.csv')})
    report['direct'] = direct
    report.setdefault('artifacts', []).append(check_design(direct, 20))
    assert boundaries[0]['max_iterations'] == 20, boundaries
    assert direct['num_iterations'] == 20, 'Real worker did not execute all 20 capped rounds'
    write(out / 'preflight.json', report)
    print('Direct GPU optimizer executed 20 capped rounds', flush=True)
    submitted = unpack(await optimization_server.decima_optimize_seeds_mcp.handler({
        'target_celltype': 'notochord', 'timepoint': '16hpf', 'seeds': [
            {'start_sequence': decima_tools.generate_random_sequence(200, seed),
             'max_iterations': 1} for seed in (11, 12, 13)]}))
    report['async_submission'] = submitted
    assert submitted['n_seeds'] == 2
    write(out / 'preflight.json', report)
    collected = unpack(await optimization_server.decima_optimize_seeds_wait_mcp.handler({
        'run_id': submitted['run_id']}))
    report['async_collection'] = collected
    assert len(collected['seeds']) == 2
    for seed in collected['seeds']:
        assert seed['status'] == 'completed', seed
        assert len(seed['best_sequence']) == 200
        report['artifacts'].append(check_design(seed, 1))
    assert len(boundaries) == 3 and [b['max_iterations'] for b in boundaries] == [20, 1, 1]
    assert submitted['run_id'] not in optimization_server._pending_seed_tasks
    report['worker_boundaries'] = boundaries
    report['actual_model_sequences_scored'] = instance.oracle_calls
    assert instance.oracle_calls >= 20 * 32 * 3 + 2 * 200 * 3
    report['gpu_max_memory_allocated_bytes'] = torch.cuda.max_memory_allocated()
    assert report['gpu_max_memory_allocated_bytes'] > 0
    report['status'] = 'passed'
    print('Async/direct GPU route collected 2 of 3 requested seeds with durable trajectories', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    os.environ['AGENTICCRE_SLURM_OUTPUT_DIR'] = str(out)
    start = time.monotonic()
    report = {'status': 'running', 'started_at': datetime.now(timezone.utc).isoformat(),
              'slurm_job_id': os.environ.get('SLURM_JOB_ID'), 'node': socket.gethostname(),
              'source_root': os.environ.get('AGENTICCRE_REPO_ROOT'),
              'llm_calls': 0, 'scope': 'GPU infrastructure smoke, not a benchmark task or scientific-quality assessment'}
    write(out / 'preflight.json', report)
    try:
        asyncio.run(smoke(out, report))
    except BaseException as exc:
        report.update(status='failed', error=f'{type(exc).__name__}: {exc}', traceback=traceback.format_exc())
        raise
    finally:
        report['wall_seconds'] = round(time.monotonic() - start, 3)
        report['finished_at'] = datetime.now(timezone.utc).isoformat()
        write(out / 'preflight.json', report)

if __name__ == '__main__':
    main()
