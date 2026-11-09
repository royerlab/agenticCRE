#!/usr/bin/env python3
"""GPU preflight for native versus curated Decima calls on frozen study inputs.

The output directory is controller-only. Never mount its event logs or report in
an evaluation agent sandbox: they contain full scientific reference vectors.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys
import time
import traceback

REL_TOL = 1e-5
ABS_TOL = 1e-6


def sha_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(16 * 1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def canonical_digest(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                     ensure_ascii=True).encode()).hexdigest()


def head_triples(backend_heads: list[dict]) -> list[dict]:
    triples = []
    for index, row in enumerate(backend_heads):
        if str(row['name']).strip() != str(index):
            raise ValueError(f'Checkpoint head {index} has unexpected name {row["name"]!r}')
        triples.append({'index': index, 'timepoint': str(row['timepoint']).strip(),
                        'celltype': str(row['zebrafish_anatomy_ontology_class_fine']).strip()})
    return triples


def normalize_task(source: dict, context: dict) -> dict:
    cap = source['total_scientific_work_cap']['prediction_sequences']
    mode = source['objective']['mode']
    normalized = {
        'id': source['task_id'], 'context_id': source['context_id'],
        'level': source['level'], 'target_celltype': source['target_celltype'],
        'timepoint': source['stage'], 'target_indices': source['target_head_indices'],
        'background_indices': source['background_head_indices'],
        'objective_mode': mode, 'objective_epsilon': 0.1,
        'expected_element_length': 200, 'max_oracle_evaluations': cap,
        'candidates': source['candidates'], 'physical_context': context,
    }
    if source['level'] == 'bounded_optimization_workflow':
        normalized['max_iterations'] = source['optimizer']['max_iterations']
    if type(cap) is not int or cap < 1:
        raise ValueError(f'{source["task_id"]}: invalid oracle cap')
    if len(normalized['target_indices']) != 1 or set(normalized['target_indices']) & set(normalized['background_indices']):
        raise ValueError(f'{source["task_id"]}: invalid head partition')
    if mode not in {'log_gap', 'target_only'}:
        raise ValueError(f'{source["task_id"]}: invalid objective')
    for item in normalized['candidates']:
        seq = item['sequence']
        if len(seq) != 200 or set(seq) - set('ACGT') or hashlib.sha256(seq.encode()).hexdigest() != item['sequence_sha256']:
            raise ValueError(f'{source["task_id"]}: candidate sequence hash or DNA invalid')
    return normalized


def score(vector: list[float], task: dict) -> dict:
    if len(vector) != 304 or any(type(value) not in (int, float) or not math.isfinite(value) for value in vector):
        raise ValueError('Prediction vector is not 304 finite numbers')
    target = sum(vector[i] for i in task['target_indices']) / len(task['target_indices'])
    background = sum(vector[i] for i in task['background_indices']) / len(task['background_indices'])
    eps = task['objective_epsilon']
    value = math.log(target + eps) - math.log(background + eps) if task['objective_mode'] == 'log_gap' else target
    return {'target_mean': target, 'background_mean': background,
            'objective_score': value,
            'max_off_target': max(vector[i] for i in task['background_indices'])}


def close(a: float, b: float) -> bool:
    return math.isclose(a, b, rel_tol=REL_TOL, abs_tol=ABS_TOL)


def compare_vectors(a: list[float], b: list[float]) -> dict:
    if len(a) != len(b):
        raise ValueError(f'Prediction vector lengths differ: {len(a)} versus {len(b)}')
    bad = [i for i, (x, y) in enumerate(zip(a, b)) if not close(x, y)]
    return {'pass': not bad, 'length': len(a), 'mismatch_count': len(bad),
            'first_mismatch_indices': bad[:10],
            'maximum_absolute_difference': max((abs(x-y) for x, y in zip(a, b)), default=0.0)}


def backend_class():
    path = Path(__file__).with_name('scientific_backend.py')
    spec = importlib.util.spec_from_file_location('tool_access_scientific_backend', path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module.ScientificBackend


def check_assets(snapshot: Path, paths_file: Path, context: dict) -> dict:
    import yaml
    loaded = yaml.safe_load(paths_file.read_text())
    expected_checkpoint = Path(context['checkpoint']['path']).resolve()
    checkpoint_root = Path(loaded['decima_checkpoint']).resolve()
    expected_genome = Path(context['genome_fasta']['path']).resolve()
    configured_genome = Path(loaded['zebrafish_fasta']).resolve()
    native_source = snapshot / 'src/agenticcre/tools/zebrafish_decima_tools.py'
    if expected_checkpoint.parent.parent != checkpoint_root:
        raise ValueError('paths-file Decima checkpoint directory differs from frozen context')
    if configured_genome != expected_genome:
        raise ValueError('paths-file genome FASTA differs from frozen context')
    actual = {
        'checkpoint_sha256': sha_file(expected_checkpoint),
        'genome_sha256': sha_file(expected_genome),
        'native_kernel_sha256': sha_file(native_source),
        'paths_file_sha256': sha_file(paths_file),
    }
    expected = {
        'checkpoint_sha256': context['checkpoint']['sha256'],
        'genome_sha256': context['genome_fasta']['sha256'],
        'native_kernel_sha256': context['native_kernel_sha256'],
    }
    if any(actual[key] != value for key, value in expected.items()):
        raise ValueError(f'Pinned scientific asset hash mismatch: actual={actual}, expected={expected}')
    return actual


def check_loaded_backend(backend, context: dict) -> dict:
    initialized = backend.initialization
    checkpoint = Path(initialized['checkpoint_file']).resolve()
    if checkpoint != Path(context['checkpoint']['path']).resolve():
        raise ValueError('Backend loaded a different checkpoint file')
    triples = head_triples(backend.heads)
    head_digest = canonical_digest(triples)
    if head_digest != context['head_order_sha256']:
        raise ValueError(f'Loaded checkpoint head order differs: {head_digest}')
    if len(triples) != context['head_count']:
        raise ValueError('Loaded checkpoint has wrong head count')
    for name in ('minimal_promoter_sha256', 'cargo_sha256'):
        if initialized[name] != context[name]:
            raise ValueError(f'Loaded reporter {name} differs')
    kernel = backend.kernel
    if (str(kernel.chrom), kernel.tss_start) != (context['chromosome'], context['position']):
        raise ValueError('Backend insertion locus differs')
    if (kernel.genome, kernel.window_size, kernel.tss_offset) != (
        context['genome'], context['window_size'], context['tss_offset']
    ):
        raise ValueError('Backend genome/window placement differs')
    # The kernel resolves genome='GRCz11' through gReLU/genomepy, which can
    # point to a different local FASTA than paths.yaml. Verify the actual
    # model-input window against the independently indexed frozen FASTA.
    from pyfaidx import Fasta
    start = context['position'] - context['tss_offset']
    end = start + context['window_size']
    fasta = Fasta(context['genome_fasta']['path'], as_raw=True,
                  sequence_always_upper=True, rebuild=False)
    try:
        expected_window = str(fasta[context['chromosome']][start:end]).upper()
    finally:
        fasta.close()
    actual_window = kernel._get_full_sequence().upper()
    expected_window_sha = hashlib.sha256(expected_window.encode()).hexdigest()
    actual_window_sha = hashlib.sha256(actual_window.encode()).hexdigest()
    if len(expected_window) != context['window_size'] or len(actual_window) != context['window_size']:
        raise ValueError('Model or pinned FASTA genomic window has unexpected length')
    if actual_window_sha != expected_window_sha:
        first = next((i for i, (a, b) in enumerate(zip(actual_window, expected_window))
                      if a != b), None)
        raise ValueError(f'Actual model genomic window differs from pinned FASTA at offset {first}; '
                         f'actual={actual_window_sha}, expected={expected_window_sha}')
    return {'head_order_sha256': head_digest, 'head_count': len(triples),
            'checkpoint_file': str(checkpoint), 'initialization': initialized,
            'genomic_window': {'chromosome': context['chromosome'], 'start_0based': start,
                               'end_0based_exclusive': end, 'sha256': actual_window_sha}}


def verify_assets(backend, context: dict, *, prechecked: dict | None = None) -> dict:
    """Verify controller assets and the initialized model against frozen context.

    The runner can call this once after ``backend.initialize()``. File hashes
    are intentionally checked against bytes on disk, not path names or mtimes.
    """
    files = prechecked if prechecked is not None else check_assets(
        backend.snapshot, backend.paths_file, context)
    loaded = check_loaded_backend(backend, context)
    return {'files': files, 'loaded': loaded}


def sandbox_negative_control(snapshot: Path, inputs: Path, checkpoint: Path,
                             output_root: Path) -> dict:
    """Require OS denial of private files/imports while Python/shell/files work."""
    sandbox_path = Path(__file__).with_name('sandbox_exec.py')
    spec = importlib.util.spec_from_file_location('tool_access_sandbox_preflight', sandbox_path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    workspace = output_root / 'sandbox_negative_control'
    workspace.mkdir()
    protected = [str(snapshot.resolve()), str(inputs.resolve()), str(checkpoint.resolve())]
    code = (
        'import importlib.util,json,pathlib,subprocess\n'
        'protected=' + json.dumps(protected) + '\n'
        'private_denied=all(not pathlib.Path(path).exists() for path in protected)\n'
        'import_denied=importlib.util.find_spec("agenticcre") is None\n'
        'p=pathlib.Path("/workspace/write_check.txt")\n'
        'p.write_text("file-ok")\n'
        'file_allowed=p.read_text()=="file-ok"\n'
        'shell=subprocess.run(["/bin/sh","-c","printf shell-ok"],capture_output=True,text=True)\n'
        'shell_allowed=shell.returncode==0 and shell.stdout=="shell-ok"\n'
        'print(json.dumps({"private_denied":private_denied,"import_denied":import_denied,'
        '"file_allowed":file_allowed,"shell_allowed":shell_allowed}))\n'
    )
    result = module.run_python(code, workspace, timeout=30, python_executable=sys.executable)
    if result['exit_code'] != 0:
        raise RuntimeError(f'Sandbox negative control failed: {result["stderr"][-500:]}')
    payload = json.loads(result['stdout'].strip().splitlines()[-1])
    if not all(payload.values()):
        raise ValueError(f'Sandbox isolation or ordinary execution failed: {payload}')
    return {'checks': payload, 'attestation': result['sandbox_attestation'],
            'workspace_write_sha256': sha_file(workspace / 'write_check.txt')}


def require_success(result: dict, task_id: str, method: str) -> dict:
    if 'error' in result:
        raise RuntimeError(f'{task_id} {method}: {result["error"]}')
    return result


def assert_curated_context(result: dict, context: dict) -> None:
    for key in ('minimal_promoter_sha256', 'cargo_sha256', 'insertion_site'):
        if result.get(key) != context[key]:
            raise ValueError(f'Curated prediction {key} differs from frozen context')
    if result.get('scaffold') != 'realistic' or result.get('legacy_scaffold') is not False:
        raise ValueError('Curated prediction did not use realistic scaffold')
    if result.get('placement_anchor') != context['placement_anchor']:
        raise ValueError('Curated prediction placement anchor differs')


def artifact_hashes(folder: Path) -> list[dict]:
    return [{'path': str(path.relative_to(folder)), 'sha256': sha_file(path),
             'size_bytes': path.stat().st_size}
            for path in sorted(folder.rglob('*')) if path.is_file()]


def run_task(backend, task: dict, context: dict, root: Path) -> dict:
    task_id = task['id']
    record = {'task_id': task_id, 'status': 'fail', 'candidate_checks': [], 'paths': {}}
    outputs: dict[str, dict[str, tuple[dict, list[float]]]] = {}
    try:
        for access in ('native', 'curated'):
            folder = root / task_id / access
            backend.begin_attempt(task, folder)
            outputs[access] = {}
            if access == 'curated':
                resolution = require_success(backend.call('decima_filter_tasks',
                    {'target_celltype': task['target_celltype'], 'timepoint': task['timepoint']},
                    access=access), task_id, 'decima_filter_tasks')
                if resolution['target_indices'] != task['target_indices'] or resolution['background_indices'] != task['background_indices']:
                    raise ValueError(f'{task_id}: curated head partition differs')
            for item in task['candidates']:
                sequence = item['sequence']
                if access == 'native':
                    method, args = 'predict', {'sequence': sequence}
                else:
                    method, args = 'decima_predict', {'sequence': sequence,
                        'target_celltype': task['target_celltype'],
                        'timepoint': task['timepoint'], 'return_full': True}
                result = require_success(backend.call(method, args, access=access), task_id, method)
                if result['context_id'] != task['context_id']:
                    raise ValueError(f'{task_id}: returned context ID differs')
                if access == 'curated':
                    assert_curated_context(result, context)
                vector = result['predictions']
                metrics = score(vector, task)
                if access == 'curated':
                    for key in ('target_mean', 'background_mean'):
                        if not close(result[key], metrics[key]):
                            raise ValueError(f'{task_id}: curated {key} arithmetic differs')
                outputs[access][item['candidate_id']] = (result, vector)
            if task['level'] == 'bounded_optimization_workflow':
                start = task['candidates'][0]['sequence']
                args = {'start_sequence': start, 'target_celltype': task['target_celltype'],
                        'timepoint': task['timepoint'], 'objective_mode': task['objective_mode'],
                        'max_iterations': task['max_iterations']}
                method = 'optimize' if access == 'native' else 'decima_optimize'
                optimized = require_success(backend.call(method, args, access=access), task_id, method)
                if optimized['context_id'] != task['context_id']:
                    raise ValueError(f'{task_id}: optimized context ID differs')
                selected = optimized['best_sequence']
                if len(selected) != 200 or set(selected) - set('ACGT'):
                    raise ValueError(f'{task_id}: optimizer selected invalid DNA')
                # A distinct predictor call validates the selected DNA, even if
                # the optimizer internally scored it while searching.
                if access == 'native':
                    rescore = require_success(backend.call('predict', {'sequence': selected},
                        access=access), task_id, 'rescore')
                else:
                    rescore = require_success(backend.call('decima_predict',
                        {'sequence': selected, 'target_celltype': task['target_celltype'],
                         'timepoint': task['timepoint'], 'return_full': True},
                        access=access), task_id, 'rescore')
                    assert_curated_context(rescore, context)
                selected_metrics = score(rescore['predictions'], task)
                if not close(optimized['best_score'], selected_metrics['objective_score']):
                    raise ValueError(f'{task_id}: optimizer best_score disagrees with independent rescore')
                outputs[access]['_optimization'] = (optimized, rescore['predictions'])
                outputs[access]['_rescore'] = (rescore, rescore['predictions'])
            count = backend.oracle_evaluations
            if count > task['max_oracle_evaluations']:
                raise ValueError(f'{task_id}: {access} oracle work exceeded cap: {count}')
            record[access] = {'oracle_evaluations': count, 'oracle_cap': task['max_oracle_evaluations'],
                              'event_count': len(backend.events),
                              'elapsed_scientific_seconds': sum(event['duration_seconds'] for event in backend.events),
                              'artifacts': artifact_hashes(folder)}
            record['paths'][access] = str(folder)
        for item in task['candidates']:
            cid = item['candidate_id']
            native, nv = outputs['native'][cid]
            curated, cv = outputs['curated'][cid]
            comparison = compare_vectors(nv, cv)
            record['candidate_checks'].append({
                'candidate_id': cid, 'sequence_sha256': item['sequence_sha256'],
                'native_event_id': native['event_id'], 'curated_event_id': curated['event_id'],
                'native_vector_sha256': canonical_digest(nv),
                'curated_vector_sha256': canonical_digest(cv),
                'native_score': score(nv, task), 'curated_score': score(cv, task),
                'vector_parity': comparison,
            })
            if not comparison['pass']:
                raise ValueError(f'{task_id} {cid}: prediction vector parity failed')
        if task['level'] == 'bounded_optimization_workflow':
            native_opt, _ = outputs['native']['_optimization']
            curated_opt, _ = outputs['curated']['_optimization']
            native_rescore, nv = outputs['native']['_rescore']
            curated_rescore, cv = outputs['curated']['_rescore']
            comparison = compare_vectors(nv, cv)
            record['optimization_check'] = {
                'native_selected_sha256': hashlib.sha256(native_opt['best_sequence'].encode()).hexdigest(),
                'curated_selected_sha256': hashlib.sha256(curated_opt['best_sequence'].encode()).hexdigest(),
                'native_best_score': native_opt['best_score'],
                'curated_best_score': curated_opt['best_score'],
                'native_iterations': native_opt['num_iterations'],
                'curated_iterations': curated_opt['num_iterations'],
                'native_optimize_event_id': native_opt['event_id'],
                'curated_optimize_event_id': curated_opt['event_id'],
                'native_rescore_event_id': native_rescore['event_id'],
                'curated_rescore_event_id': curated_rescore['event_id'],
                'selected_vector_parity': comparison,
            }
            if (native_opt['best_sequence'] != curated_opt['best_sequence'] or
                not close(native_opt['best_score'], curated_opt['best_score']) or
                not comparison['pass'] or
                native_opt['num_iterations'] != task['max_iterations'] or
                curated_opt['num_iterations'] != task['max_iterations']):
                raise ValueError(f'{task_id}: optimization parity failed')
        record['status'] = 'pass'
    except Exception as exc:
        record['error'] = {'type': type(exc).__name__, 'message': str(exc),
                           'traceback': traceback.format_exc()}
        # Preserve all completed event logs and count totals when a call fails.
        if backend.task is task:
            record['last_attempt'] = {'oracle_evaluations': backend.oracle_evaluations,
                                      'oracle_cap': backend.oracle_cap,
                                      'events': len(backend.events)}
    return record


def preflight(snapshot: Path, paths_file: Path, inputs: Path, output_root: Path) -> dict:
    output_root.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    report = {'schema_version': 'tool-access-reference-preflight-v1',
              'status': 'fail', 'output_root': str(output_root.resolve()),
              'input_manifest': str(inputs.resolve()), 'input_manifest_sha256': sha_file(inputs),
              'snapshot': str(snapshot.resolve()), 'paths_file': str(paths_file.resolve()),
              'tolerance': {'relative': REL_TOL, 'absolute': ABS_TOL}, 'tasks': []}
    try:
        manifest = json.loads(inputs.read_text())
        if manifest['visibility'] != 'agent-visible' or len(manifest['tasks']) != 6:
            raise ValueError('Expected six agent-visible frozen input fixtures')
        context = manifest['context']
        if canonical_digest(context) != manifest['context_id']:
            raise ValueError('Input manifest context digest differs')
        tasks = [normalize_task(task, context) for task in manifest['tasks']]
        if any(task['context_id'] != manifest['context_id'] for task in tasks):
            raise ValueError('Task context ID differs from common context')
        (output_root / 'task_contracts.json').write_text(json.dumps(tasks, indent=2) + '\n')
        report['task_contracts_sha256'] = sha_file(output_root / 'task_contracts.json')
        prechecked = check_assets(snapshot, paths_file, context)
        report['sandbox_negative_control'] = sandbox_negative_control(
            snapshot, inputs, Path(context['checkpoint']['path']), output_root)
        backend = backend_class()(snapshot, paths_file, max_rounds=1)
        backend.initialize()
        verification = verify_assets(backend, context, prechecked=prechecked)
        report['asset_checks'] = verification['files']
        report['loaded_backend'] = verification['loaded']
        for task in tasks:
            result = run_task(backend, task, context, output_root)
            report['tasks'].append(result)
            if result['status'] != 'pass':
                break
        if len(report['tasks']) == 6 and all(task['status'] == 'pass' for task in report['tasks']):
            report['status'] = 'pass'
    except Exception as exc:
        report['error'] = {'type': type(exc).__name__, 'message': str(exc),
                           'traceback': traceback.format_exc()}
    finally:
        report['elapsed_seconds'] = time.monotonic() - started
        with (output_root / 'preflight_report.json').open('x') as stream:
            json.dump(report, stream, indent=2, allow_nan=False)
            stream.write('\n')
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--snapshot', type=Path, required=True)
    parser.add_argument('--paths-file', type=Path, required=True)
    parser.add_argument('--inputs', type=Path, required=True)
    parser.add_argument('--output-root', type=Path, required=True)
    args = parser.parse_args()
    report = preflight(args.snapshot, args.paths_file, args.inputs, args.output_root)
    print(json.dumps({'status': report['status'], 'report': str(args.output_root / 'preflight_report.json'),
                      'tasks_completed': len(report['tasks']), 'error': report.get('error')}, indent=2))
    raise SystemExit(0 if report['status'] == 'pass' else 1)


if __name__ == '__main__':
    main()
