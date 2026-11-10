#!/usr/bin/env python3
"""Summarize every planned tool-access session without dropping failures.

Read-only input; output directory must not exist. No model, API, or evaluator is
called. The denominator is the frozen 24-cell manifest, including missing runs.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path


CODE_SUFFIXES = {'.py', '.sh', '.R', '.js', '.ts', '.ipynb'}
VALID_STATUSES = {'pass', 'unknown', 'fail'}


def file_hash(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def read_json(path: Path, errors: list[str]) -> dict | None:
    if not path.is_file():
        return None
    try:
        value = json.loads(path.read_text())
        if not isinstance(value, dict):
            raise ValueError('Expected a JSON object')
        return value
    except (OSError, ValueError) as exc:
        errors.append(f'{path}: {type(exc).__name__}: {exc}')
        return None


def read_jsonl(path: Path, errors: list[str]) -> list[dict] | None:
    if not path.is_file():
        return None
    rows = []
    try:
        with path.open() as stream:
            for number, line in enumerate(stream, 1):
                if line.strip():
                    value = json.loads(line)
                    if not isinstance(value, dict):
                        raise ValueError(f'line {number} is not an object')
                    rows.append(value)
        return rows
    except (OSError, ValueError) as exc:
        errors.append(f'{path}: {type(exc).__name__}: {exc}')
        return None


def parse_time(value) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return parsed if parsed.tzinfo is not None else None
    except ValueError:
        return None


def duration(start, finish) -> float | None:
    a, b = parse_time(start), parse_time(finish)
    if a is None or b is None:
        return None
    seconds = (b-a).total_seconds()
    return seconds if seconds >= 0 else None


def finite_nonnegative(value) -> bool:
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def tool_error(output) -> bool:
    if not isinstance(output, dict):
        return False
    if output.get('error') or output.get('rpc_error'):
        return True
    code = output.get('exit_code')
    return type(code) is int and code != 0


def safe_workspace_file(path: Path, workspace: Path) -> bool:
    if not path.is_file() or path.is_symlink() or workspace.is_symlink():
        return False
    root = workspace.resolve()
    try:
        return path.resolve(strict=True).is_relative_to(root)
    except (OSError, RuntimeError):
        return False


def first_correct_seconds(run_dir: Path, started_at, meta: dict | None,
                          errors: list[str]) -> float | None:
    """Use only hash-verified deliverable snapshots with a passing verdict."""
    index_path = run_dir / 'snapshot_index.jsonl'
    validation_path = run_dir / 'snapshot_validation.json'
    indices = read_jsonl(index_path, errors)
    if not validation_path.is_file() or indices is None:
        if meta and meta.get('first_verified_deliverable_at'):
            errors.append(f'{run_dir}: first_verified_deliverable_at lacks snapshot evidence')
        return None
    try:
        graded = json.loads(validation_path.read_text())
        if not isinstance(graded, list):
            raise ValueError('snapshot_validation must be a list')
    except (OSError, ValueError) as exc:
        errors.append(f'{validation_path}: {type(exc).__name__}: {exc}')
        return None
    if len(graded) != len(indices):
        errors.append(f'{validation_path}: snapshot count differs from index')
        return None
    passing = []
    for indexed, grade in zip(indices, graded):
        if not isinstance(grade, dict) or any(grade.get(key) != indexed.get(key)
                                               for key in ('timestamp', 'snapshot', 'deliverable_sha256', 'scientific_event_count')):
            errors.append(f'{validation_path}: graded snapshot differs from index')
            continue
        relative = Path(str(indexed.get('snapshot', '')))
        saved = run_dir / relative / 'deliverable.json'
        if (relative.is_absolute() or '..' in relative.parts or
            not safe_workspace_file(saved, run_dir / 'deliverable_snapshots') or
            file_hash(saved) != indexed.get('deliverable_sha256')):
            errors.append(f'{validation_path}: snapshot file missing, external, or hash-mismatched')
            continue
        verdict = grade.get('validation')
        if isinstance(verdict, dict) and verdict.get('status') == 'pass':
            elapsed = duration(started_at, indexed.get('timestamp'))
            if elapsed is not None:
                passing.append((indexed['timestamp'], elapsed))
    first = min(passing, key=lambda row: row[1]) if passing else None
    stated = meta.get('first_verified_deliverable_at') if meta else None
    if stated is not None and (first is None or stated != first[0]):
        errors.append(f'{run_dir}: run_meta first_verified_deliverable_at differs from verified snapshots')
        return None
    return first[1] if first else None


def scientific_call_diagnostics(events: list[dict] | None, arm: str) -> dict:
    """Count controller-logged access paths and exact repeated method/input calls."""
    if events is None:
        return {'scientific_calls_by_access_method': None,
                'C_used_curated_any': None, 'unique_scientific_call_count': None,
                'repeated_scientific_call_count': None}
    counts: dict[str, Counter] = defaultdict(Counter)
    fingerprints = Counter()
    complete_fingerprints = True
    unknown_access = False
    curated_seen = False
    for event in events:
        access = event.get('access') if isinstance(event.get('access'), str) else 'unknown'
        method = event.get('method') if isinstance(event.get('method'), str) else 'unknown'
        counts[access][method] += 1
        curated_seen |= access == 'curated'
        unknown_access |= access == 'unknown'
        if method == 'unknown' or 'input' not in event:
            complete_fingerprints = False
        else:
            try:
                canonical = json.dumps([method, event['input']], sort_keys=True,
                                       separators=(',', ':'), allow_nan=False)
                fingerprints[canonical] += 1
            except (TypeError, ValueError):
                complete_fingerprints = False
    use = (True if curated_seen else None if unknown_access else False) if arm == 'C' else None
    return {'scientific_calls_by_access_method': {access: dict(methods)
                                                   for access, methods in sorted(counts.items())},
            'C_used_curated_any': use,
            'unique_scientific_call_count': len(fingerprints) if complete_fingerprints else None,
            'repeated_scientific_call_count':
                sum(count - 1 for count in fingerprints.values()) if complete_fingerprints else None}


def sdk_tool_diagnostics(messages: list[dict] | None) -> dict:
    """Count SDK-visible tool uses/results, including errors before handler dispatch."""
    if messages is None:
        return {'sdk_tool_use_count': None, 'sdk_tool_uses_by_name': None,
                'sdk_tool_result_count': None, 'sdk_client_tool_error_count': None,
                'sdk_client_interruption_count': None, 'sdk_tool_unanswered_count': None}
    uses = {}
    results = {}
    names = Counter()
    errors = interruptions = 0
    for row in messages:
        message = row.get('message')
        if not isinstance(message, dict) or not isinstance(message.get('content'), list):
            continue
        if row.get('type') == 'AssistantMessage':
            for block in message['content']:
                if (isinstance(block, dict) and isinstance(block.get('id'), str) and
                    isinstance(block.get('name'), str) and block['name'].startswith('mcp__study__')):
                    uses[block['id']] = block['name']
                    names[block['name']] += 1
        elif row.get('type') == 'UserMessage':
            for block in message['content']:
                if not isinstance(block, dict) or not isinstance(block.get('tool_use_id'), str):
                    continue
                results[block['tool_use_id']] = block
                if block.get('is_error') is True:
                    errors += 1
                    content = block.get('content')
                    if isinstance(content, str) and 'interrupted before a result was received' in content:
                        interruptions += 1
    return {'sdk_tool_use_count': sum(names.values()),
            'sdk_tool_uses_by_name': dict(names),
            'sdk_tool_result_count': len(results),
            'sdk_client_tool_error_count': errors,
            'sdk_client_interruption_count': interruptions,
            'sdk_tool_unanswered_count': len(set(uses) - set(results))}


def summarize_run(cell: dict, run_dir: Path) -> dict:
    errors: list[str] = []
    meta_path = run_dir / 'run_meta.json'
    validation_path = run_dir / 'validation.json'
    events_path = run_dir / 'scientific_events.jsonl'
    tools_path = run_dir / 'tool_calls.jsonl'
    raw_path = run_dir / 'raw_messages.jsonl'
    deliverable_path = run_dir / 'workspace/deliverable.json'
    meta = read_json(meta_path, errors)
    validation = read_json(validation_path, errors)
    events = read_jsonl(events_path, errors)
    tools = read_jsonl(tools_path, errors)
    sdk_messages = read_jsonl(raw_path, errors)
    workspace = run_dir / 'workspace'
    if deliverable_path.exists() and not safe_workspace_file(deliverable_path, workspace):
        errors.append(f'{deliverable_path}: unsafe workspace file or symlink')
        deliverable = None
    else:
        deliverable = read_json(deliverable_path, errors)
    if meta is None:
        outcome = 'unknown'
        run_state = 'not_started' if not run_dir.exists() else 'metadata_missing'
    else:
        outcome = validation.get('status') if validation else 'unknown'
        if outcome not in VALID_STATUSES:
            errors.append(f'{validation_path}: invalid or missing validation status')
            outcome = 'unknown'
        run_state = meta.get('status', 'unknown')
        if meta.get('validation_status') in VALID_STATUSES and meta['validation_status'] != outcome:
            errors.append(f'{meta_path}: validation_status differs from validation.json')
    known_cost = (meta is not None and meta.get('cost_status') == 'known' and
                  finite_nonnegative(meta.get('total_cost_usd')))
    attempted = run_dir.is_dir()
    if meta is not None and meta.get('cost_status') == 'known' and not known_cost:
        errors.append(f'{meta_path}: known cost is missing or nonfinite')
    forwards = None
    scientific_errors = None
    operations = None
    if events is not None:
        counts = [event.get('oracle_evaluations') for event in events]
        if all(type(count) is int and count >= 0 for count in counts):
            forwards = sum(counts)
        else:
            errors.append(f'{events_path}: invalid oracle evaluation count')
        scientific_errors = sum(event.get('status') == 'error' for event in events)
        operations = dict(Counter(event.get('operation', 'unknown') for event in events))
    if meta is not None and type(meta.get('oracle_evaluations')) is int:
        if forwards is None:
            forwards = meta['oracle_evaluations']
        elif forwards != meta['oracle_evaluations']:
            errors.append(f'{events_path}: forward sum differs from run_meta')
    call_diagnostics = scientific_call_diagnostics(events, cell['arm'])
    client_diagnostics = sdk_tool_diagnostics(sdk_messages)
    tool_calls = len(tools) if tools is not None else None
    submitted_python_snippet_count = (sum(item.get('tool') == 'run_python' and
                                          isinstance(item.get('input'), dict) and
                                          isinstance(item['input'].get('code'), str)
                                          for item in tools) if tools is not None else None)
    tool_errors = sum(tool_error(item.get('output')) for item in tools) if tools is not None else None
    inline_bytes = sum(len(item.get('input', {}).get('code', '').encode())
                       for item in (tools or []) if isinstance(item.get('input'), dict)
                       and isinstance(item['input'].get('code'), str)) if tools is not None else None
    workspace_safe = workspace.is_dir() and not workspace.is_symlink()
    if workspace.is_symlink():
        errors.append(f'{workspace}: workspace symlink refused')
    code_files = [path for path in workspace.rglob('*')
                  if path.suffix in CODE_SUFFIXES and safe_workspace_file(path, workspace)] if workspace_safe else []
    workspace_code_bytes = sum(path.stat().st_size for path in code_files) if workspace_safe else None
    checks = validation.get('checks') if isinstance(validation, dict) else None
    check_counts = dict(Counter(check.get('status', 'unknown') for check in checks.values()
                                if isinstance(check, dict))) if isinstance(checks, dict) else None
    result_checks = {key: value.get('status') for key, value in checks.items()
                     if key.startswith('result:') and not key.endswith(':off_target_head')
                     and isinstance(value, dict)} if isinstance(checks, dict) else None
    results = deliverable.get('results') if isinstance(deliverable, dict) else None
    source_linked_rows = (sum(isinstance(row, dict) and isinstance(row.get('source_event_id'), str)
                              for row in results) if isinstance(results, list) else None)
    artifact_claims = deliverable.get('artifacts') if isinstance(deliverable, dict) else None
    artifact_claim_count = len(artifact_claims) if isinstance(artifact_claims, list) else None
    hashes = {str(path.relative_to(run_dir)): file_hash(path)
              for path in (meta_path, validation_path, events_path, tools_path, raw_path,
                           run_dir / 'snapshot_index.jsonl', run_dir / 'snapshot_validation.json')
              if path.is_file() and not path.is_symlink()}
    if safe_workspace_file(deliverable_path, workspace):
        hashes[str(deliverable_path.relative_to(run_dir))] = file_hash(deliverable_path)
    return {
        'run_id': cell['run_id'], 'task_id': cell['task_id'], 'arm': cell['arm'],
        'rep': cell.get('rep'), 'run_dir': str(run_dir), 'attempted': attempted,
        'run_status': run_state, 'validation_status': outcome,
        'cost_status': 'known' if known_cost else 'unknown' if attempted else 'not_started',
        'total_cost_usd': float(meta['total_cost_usd']) if known_cost else None,
        'sdk_usage': meta.get('usage') if meta else None,
        'final_elapsed_seconds': duration(meta.get('started_at'), meta.get('finished_at')) if meta else None,
        'first_correct_seconds': first_correct_seconds(run_dir, meta.get('started_at') if meta else None, meta, errors),
        'first_correct_instrumented': (run_dir / 'snapshot_index.jsonl').is_file() and (run_dir / 'snapshot_validation.json').is_file(),
        'oracle_evaluations': forwards, 'scientific_event_count': len(events) if events is not None else None,
        'scientific_error_count': scientific_errors, 'scientific_operations': operations,
        **call_diagnostics, **client_diagnostics,
        'tool_call_count': tool_calls, 'tool_error_count': tool_errors,
        'submitted_python_snippet_count': submitted_python_snippet_count,
        'inline_python_bytes': inline_bytes, 'workspace_code_bytes': workspace_code_bytes,
        'workspace_code_file_count': len(code_files) if workspace_safe else None,
        'provenance': {
            'validator_check_status_counts': check_counts,
            'result_check_statuses': result_checks,
            'source_linked_rows': source_linked_rows,
            'artifact_claim_count': artifact_claim_count,
            'file_provenance_status': checks.get('file_provenance', {}).get('status') if isinstance(checks, dict) else None,
        },
        'source_file_sha256': hashes, 'read_errors': errors,
    }


def make_summary(manifest: dict, runs_root: Path, manifest_sha256: str) -> dict:
    cells = manifest.get('cells')
    if not isinstance(cells, list) or len(cells) != 24:
        raise ValueError('Expected exactly 24 planned cells in frozen manifest')
    ids = [cell.get('run_id') for cell in cells]
    if len(ids) != len(set(ids)) or any(not isinstance(i, str) or not i for i in ids):
        raise ValueError('Planned run IDs are absent or duplicated')
    if Counter(cell.get('arm') for cell in cells) != {'B': 12, 'C': 12}:
        raise ValueError('Expected 12 planned sessions per arm')
    task_order = [task.get('task_id', task.get('id')) for task in manifest.get('tasks', [])]
    if len(task_order) != 6 or len(set(task_order)) != 6:
        raise ValueError('Expected six distinct frozen task identities')
    expected_pairs = Counter((task_id, rep, arm)
                             for task_id in task_order for rep in (0, 1) for arm in ('B', 'C'))
    actual_pairs = Counter((cell.get('task_id'), cell.get('rep'), cell.get('arm')) for cell in cells)
    if actual_pairs != expected_pairs:
        raise ValueError('Frozen schedule is not exactly two B/C repetitions per task')
    records = [summarize_run(cell, runs_root / cell['run_id']) for cell in cells]
    extras = []
    for path in sorted(runs_root.iterdir()) if runs_root.is_dir() else []:
        if path.is_dir() and not path.is_symlink() and path.name not in ids:
            extra = summarize_run({'run_id': path.name,
                                   'task_id': 'unplanned', 'arm': 'unplanned', 'rep': None}, path)
            extras.append(extra)
    all_attempts = [record for record in records + extras if record['attempted']]
    known = [record for record in all_attempts if record['cost_status'] == 'known']
    unknown_cost = [record['run_id'] for record in all_attempts if record['cost_status'] != 'known']
    passes = sum(record['validation_status'] == 'pass' for record in records)
    known_spend = sum(record['total_cost_usd'] for record in known)
    cost_per_pass = known_spend / passes if passes and not unknown_cost else None
    by_arm = {}
    for arm in ('B', 'C'):
        subset = [record for record in records if record['arm'] == arm]
        by_arm[arm] = {
            'planned': len(subset), 'attempted': sum(record['attempted'] for record in subset),
            'validation_counts': dict(Counter(record['validation_status'] for record in subset)),
            'known_cost_usd': sum(record['total_cost_usd'] for record in subset if record['cost_status'] == 'known'),
            'unknown_cost_run_ids': [record['run_id'] for record in subset if record['cost_status'] == 'unknown'],
            'known_forwards': sum(record['oracle_evaluations'] for record in subset if record['oracle_evaluations'] is not None),
            'unknown_forwards_run_ids': [record['run_id'] for record in subset if record['attempted'] and record['oracle_evaluations'] is None],
        }
        for state in ('pass', 'unknown', 'fail'):
            by_arm[arm]['validation_counts'].setdefault(state, 0)
    by_task_arm = []
    for task_id in task_order:
        for arm in ('B', 'C'):
            subset = [record for record in records if record['task_id'] == task_id and record['arm'] == arm]
            by_task_arm.append({'task_id': task_id, 'arm': arm, 'planned': len(subset),
                                'pass': sum(row['validation_status'] == 'pass' for row in subset),
                                'unknown': sum(row['validation_status'] == 'unknown' for row in subset),
                                'fail': sum(row['validation_status'] == 'fail' for row in subset)})
    pairs = defaultdict(dict)
    for record in records:
        pairs[(record['task_id'], record['rep'])][record['arm']] = record
    paired_rows = []
    for task_id in task_order:
        reps = sorted({cell.get('rep') for cell in cells if cell['task_id'] == task_id})
        for rep in reps:
            row = {'task_id': task_id, 'rep': rep}
            for arm in ('B', 'C'):
                item = pairs[(task_id, rep)].get(arm)
                row[arm] = ({key: item[key] for key in ('run_id', 'validation_status',
                    'cost_status', 'total_cost_usd', 'final_elapsed_seconds',
                    'first_correct_seconds', 'oracle_evaluations', 'tool_error_count')}
                    if item else None)
            paired_rows.append(row)
    curated_uptake = dict(Counter('used' if record['C_used_curated_any'] is True else
                                  'unused' if record['C_used_curated_any'] is False else 'unknown'
                                  for record in records if record['arm'] == 'C'))
    for state in ('used', 'unused', 'unknown'):
        curated_uptake.setdefault(state, 0)
    if not all_attempts:
        paragraph = ('The prespecified 24-session comparison has no observed agent runs yet. '
                     'Completion, cost, execution time, and any access-layer effect remain unmeasured.')
    else:
        b, c = by_arm['B']['validation_counts'], by_arm['C']['validation_counts']
        paragraph = (f'In the prespecified 24-session comparison, {by_arm["B"]["attempted"]} of 12 B sessions '
                     f'and {by_arm["C"]["attempted"]} of 12 C sessions have run. '
                     f'Validated completion is {b["pass"]}/12 for B and {c["pass"]}/12 for C; '
                     f'unknown outcomes remain {b["unknown"]} and {c["unknown"]}, respectively. '
                     'These six selected tasks measure bounded computational execution and provenance, '
                     'not biological efficacy or unconstrained design planning.')
    return {
        'schema_version': 'tool-access-study-summary-v1',
        'manifest_sha256': manifest_sha256, 'runs_root': str(runs_root.resolve()),
        'planned_sessions': 24, 'attempted_sessions': len(all_attempts),
        'unplanned_attempts': [record['run_id'] for record in extras],
        'by_arm': by_arm, 'by_task_arm': by_task_arm, 'paired_rows': paired_rows,
        'C_curated_uptake': curated_uptake,
        'cost': {'known_spend_usd_all_attempts': known_spend,
                 'known_cost_attempt_count': len(known),
                 'unknown_cost_run_ids_all_attempts': unknown_cost,
                 'cost_per_validated_pass_usd_including_failed_spend': cost_per_pass,
                 'cost_per_pass_status': ('observed_known_partial' if cost_per_pass is not None and len(all_attempts) < 24 else
                                          'known' if cost_per_pass is not None else
                                          'unknown_cost' if unknown_cost else 'no_validated_pass')},
        'timing': {'first_correct_available_sessions': sum(record['first_correct_seconds'] is not None for record in records),
                   'final_time_available_sessions': sum(record['final_elapsed_seconds'] is not None for record in records),
                   'policy': 'Use first-correct only from validated deliverable snapshots; otherwise report final elapsed time.'},
        'runs': records, 'extra_attempt_records': extras,
        'manuscript_paragraph': paragraph,
        'limitations': ['Missing planned runs remain unknown in the 24-session denominator.',
                        'Unknown API costs prevent a complete cost-per-pass estimate.',
                        'Predictions and computational deliverables do not establish biological efficacy.'],
    }


def write_summary(manifest_path: Path, runs_root: Path, output_dir: Path) -> dict:
    manifest = json.loads(manifest_path.read_text())
    summary = make_summary(manifest, runs_root, file_hash(manifest_path))
    output_dir.mkdir(parents=True, exist_ok=False)
    with (output_dir / 'summary.json').open('x') as stream:
        json.dump(summary, stream, indent=2, allow_nan=False)
        stream.write('\n')
    lines = [summary['manuscript_paragraph'], '',
             f"Planned: {summary['planned_sessions']}; attempted: {summary['attempted_sessions']}.",
             f"Known API spend across all attempts: ${summary['cost']['known_spend_usd_all_attempts']:.4f}; "
             f"unknown costs: {len(summary['cost']['unknown_cost_run_ids_all_attempts'])}.",
             f"Cost per validated pass: {summary['cost']['cost_per_validated_pass_usd_including_failed_spend'] if summary['cost']['cost_per_validated_pass_usd_including_failed_spend'] is not None else 'unavailable'}.",
             f"First-correct times instrumented: {summary['timing']['first_correct_available_sessions']}; "
             f"final times available: {summary['timing']['final_time_available_sessions']}.",
             f"Curated-arm uptake (trusted scientific events): used {summary['C_curated_uptake']['used']}, "
             f"unused {summary['C_curated_uptake']['unused']}, "
             f"unknown {summary['C_curated_uptake']['unknown']} of 12.", '']
    (output_dir / 'summary.md').write_text('\n'.join(lines))
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--runs-root', type=Path, required=True)
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    summary = write_summary(args.manifest, args.runs_root, args.output_dir)
    print(json.dumps({'planned_sessions': summary['planned_sessions'],
                      'attempted_sessions': summary['attempted_sessions'],
                      'output_dir': str(args.output_dir)}, indent=2))


if __name__ == '__main__':
    main()
