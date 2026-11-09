"""CPU tests for complete-denominator access-study summaries."""
import importlib.util
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / 'scripts/tool-access-evaluation/summarize_access_study.py'
spec = importlib.util.spec_from_file_location('tool_access_summary', MODULE)
summary = importlib.util.module_from_spec(spec)
spec.loader.exec_module(summary)


def manifest():
    tasks = [{'task_id': task} for task in ('S1', 'S2', 'C1', 'C2', 'W1', 'W2')]
    cells = [{'run_id': f'{task}_{arm}_rep{rep}', 'task_id': task, 'arm': arm, 'rep': rep}
             for task in ('S1', 'S2', 'C1', 'C2', 'W1', 'W2')
             for rep in (0, 1) for arm in ('B', 'C')]
    return {'tasks': tasks, 'cells': cells}


def write_run(root, name, *, status='pass', cost=1.0, with_cost=True):
    run = root / name
    (run / 'workspace').mkdir(parents=True)
    meta = {'status': 'completed', 'started_at': '2026-11-09T00:00:00+00:00',
            'finished_at': '2026-11-09T00:00:10+00:00',
            'validation_status': status, 'oracle_evaluations': 2,
            'cost_status': 'known' if with_cost else 'unknown',
            'total_cost_usd': cost if with_cost else None}
    (run / 'run_meta.json').write_text(json.dumps(meta))
    (run / 'validation.json').write_text(json.dumps({'status': status,
        'checks': {'result:S1_1': {'status': status},
                   'file_provenance': {'status': 'pass'}}}))
    (run / 'scientific_events.jsonl').write_text(
        json.dumps({'operation': 'predict', 'status': 'success', 'oracle_evaluations': 1}) + '\n' +
        json.dumps({'operation': 'predict', 'status': 'error', 'oracle_evaluations': 1}) + '\n')
    (run / 'tool_calls.jsonl').write_text(json.dumps({'tool': 'run_python',
        'input': {'code': 'print(1)'}, 'output': {'exit_code': 1}}) + '\n')
    (run / 'workspace/deliverable.json').write_text(json.dumps({'results': [
        {'candidate_id': 'S1_1', 'source_event_id': 'science-00000'}],
        'artifacts': [{'path': 'vector.json', 'sha256': 'abc'}]}))
    (run / 'workspace/integrate.py').write_text('print(1)\n')


def test_missing_runs_remain_unknown_and_unknown_cost_blocks_ratio(tmp_path):
    runs = tmp_path / 'runs'
    runs.mkdir()
    write_run(runs, 'S1_B_rep0', status='pass', cost=2.0)
    write_run(runs, 'S1_C_rep0', status='fail', cost=3.0)
    write_run(runs, 'S2_B_rep0', status='unknown', with_cost=False)
    (runs / 'S2_C_rep0').mkdir()  # attempt directory exists, metadata write failed
    result = summary.make_summary(manifest(), runs, 'manifesthash')
    assert result['planned_sessions'] == 24
    assert result['attempted_sessions'] == 4
    assert result['by_arm']['B']['validation_counts'] == {'pass': 1, 'unknown': 11, 'fail': 0}
    assert result['by_arm']['C']['validation_counts'] == {'pass': 0, 'unknown': 11, 'fail': 1}
    assert result['cost']['known_spend_usd_all_attempts'] == 5.0
    assert result['cost']['unknown_cost_run_ids_all_attempts'] == ['S2_B_rep0', 'S2_C_rep0']
    assert result['cost']['cost_per_validated_pass_usd_including_failed_spend'] is None
    assert result['timing']['first_correct_available_sessions'] == 0
    assert result['timing']['final_time_available_sessions'] == 3
    record = next(row for row in result['runs'] if row['run_id'] == 'S1_B_rep0')
    assert record['oracle_evaluations'] == 2
    assert record['tool_error_count'] == 1
    assert record['workspace_code_bytes'] == len('print(1)\n')
    assert record['inline_python_bytes'] == len('print(1)')
    assert record['provenance']['source_linked_rows'] == 1
    assert record['provenance']['file_provenance_status'] == 'pass'
    assert len(result['paired_rows']) == 12


def test_known_failed_spend_is_included_and_unplanned_attempt_flagged(tmp_path):
    runs = tmp_path / 'runs'
    runs.mkdir()
    write_run(runs, 'S1_B_rep0', status='pass', cost=2.0)
    write_run(runs, 'S1_C_rep0', status='fail', cost=3.0)
    write_run(runs, 'manual_retry', status='fail', cost=4.0)
    result = summary.make_summary(manifest(), runs, 'manifesthash')
    assert result['unplanned_attempts'] == ['manual_retry']
    assert result['cost']['known_spend_usd_all_attempts'] == 9.0
    assert result['cost']['cost_per_validated_pass_usd_including_failed_spend'] == 9.0


def test_sdk_client_interruptions_are_separate_from_backend_events(tmp_path):
    runs = tmp_path / 'runs'
    runs.mkdir()
    write_run(runs, 'S1_C_rep0', status='unknown')
    run = runs / 'S1_C_rep0'
    raw = [
        {'type': 'AssistantMessage', 'message': {'content': [
            {'id': 'use1', 'name': 'mcp__study__decima_predict', 'input': {}},
            {'id': 'use2', 'name': 'mcp__study__decima_predict', 'input': {}}]}},
        {'type': 'UserMessage', 'message': {'content': [
            {'tool_use_id': 'use1', 'is_error': True,
             'content': 'The tool call was interrupted before a result was received.'}]}},
    ]
    (run / 'raw_messages.jsonl').write_text(''.join(json.dumps(item) + '\n' for item in raw))
    record = summary.summarize_run({'run_id': 'S1_C_rep0', 'task_id': 'S1', 'arm': 'C', 'rep': 0}, run)
    assert record['sdk_tool_use_count'] == 2
    assert record['sdk_tool_result_count'] == 1
    assert record['sdk_client_tool_error_count'] == 1
    assert record['sdk_client_interruption_count'] == 1
    assert record['sdk_tool_unanswered_count'] == 1
    assert record['tool_call_count'] == 1
    assert record['scientific_event_count'] == 2
    assert record['sdk_tool_uses_by_name'] == {'mcp__study__decima_predict': 2}
    assert 'raw_messages.jsonl' in record['source_file_sha256']


def test_curated_uptake_and_repeated_scientific_calls_are_authoritative(tmp_path):
    runs = tmp_path / 'runs'
    runs.mkdir()
    write_run(runs, 'S1_C_rep0', status='pass')
    run = runs / 'S1_C_rep0'
    events = [
        {'access': 'native', 'method': 'predict', 'input': {'sequence': 'A' * 200},
         'operation': 'predict', 'status': 'success', 'oracle_evaluations': 1},
        {'access': 'native', 'method': 'predict', 'input': {'sequence': 'A' * 200},
         'operation': 'predict', 'status': 'success', 'oracle_evaluations': 1},
        {'access': 'curated', 'method': 'decima_predict',
         'input': {'timepoint': '16hpf', 'sequence': 'C' * 200},
         'operation': 'predict', 'status': 'success', 'oracle_evaluations': 1},
        {'access': 'curated', 'method': 'decima_predict',
         'input': {'sequence': 'C' * 200, 'timepoint': '16hpf'},
         'operation': 'predict', 'status': 'success', 'oracle_evaluations': 1},
    ]
    (run / 'scientific_events.jsonl').write_text(''.join(json.dumps(event) + '\n' for event in events))
    meta = json.loads((run / 'run_meta.json').read_text())
    meta['oracle_evaluations'] = 4
    (run / 'run_meta.json').write_text(json.dumps(meta))
    result = summary.make_summary(manifest(), runs, 'manifesthash')
    record = next(row for row in result['runs'] if row['run_id'] == 'S1_C_rep0')
    assert record['C_used_curated_any'] is True
    assert record['scientific_calls_by_access_method'] == {
        'curated': {'decima_predict': 2}, 'native': {'predict': 2}}
    assert record['unique_scientific_call_count'] == 2
    assert record['repeated_scientific_call_count'] == 2
    assert record['submitted_python_snippet_count'] == 1
    assert result['C_curated_uptake'] == {'used': 1, 'unused': 0, 'unknown': 11}


def test_curated_uptake_unknown_without_complete_access_log(tmp_path):
    runs = tmp_path / 'runs'
    runs.mkdir()
    write_run(runs, 'S1_C_rep0', status='unknown')
    run = runs / 'S1_C_rep0'
    (run / 'scientific_events.jsonl').unlink()
    missing = summary.summarize_run({'run_id': 'S1_C_rep0', 'task_id': 'S1', 'arm': 'C', 'rep': 0}, run)
    assert missing['C_used_curated_any'] is None
    assert missing['scientific_calls_by_access_method'] is None
    (run / 'scientific_events.jsonl').write_text(json.dumps({'access': 'native', 'method': 'predict',
                                                              'input': {'sequence': 'A' * 200},
                                                              'oracle_evaluations': 0}) + '\n')
    unused = summary.summarize_run({'run_id': 'S1_C_rep0', 'task_id': 'S1', 'arm': 'C', 'rep': 0}, run)
    assert unused['C_used_curated_any'] is False
    (run / 'scientific_events.jsonl').write_text(json.dumps({'method': 'predict',
                                                              'input': {'sequence': 'A' * 200},
                                                              'oracle_evaluations': 0}) + '\n')
    ambiguous = summary.summarize_run({'run_id': 'S1_C_rep0', 'task_id': 'S1', 'arm': 'C', 'rep': 0}, run)
    assert ambiguous['C_used_curated_any'] is None


def test_unplanned_attempt_without_metadata_keeps_cost_unknown(tmp_path):
    runs = tmp_path / 'runs'
    runs.mkdir()
    write_run(runs, 'S1_B_rep0', status='pass', cost=2.0)
    (runs / 'aborted_retry').mkdir()
    result = summary.make_summary(manifest(), runs, 'manifesthash')
    assert result['unplanned_attempts'] == ['aborted_retry']
    assert result['attempted_sessions'] == 2
    assert result['cost']['unknown_cost_run_ids_all_attempts'] == ['aborted_retry']
    assert result['cost']['cost_per_validated_pass_usd_including_failed_spend'] is None


def test_no_runs_has_no_effect_claim_and_output_is_immutable(tmp_path):
    runs = tmp_path / 'runs'
    runs.mkdir()
    path = tmp_path / 'study.json'
    path.write_text(json.dumps(manifest()))
    output = tmp_path / 'summary'
    result = summary.write_summary(path, runs, output)
    assert result['attempted_sessions'] == 0
    assert 'no observed agent runs' in result['manuscript_paragraph']
    assert (output / 'summary.json').is_file()
    try:
        summary.write_summary(path, runs, output)
    except FileExistsError:
        pass
    else:
        raise AssertionError('Existing summary directory was overwritten')


def test_first_correct_requires_hash_verified_snapshot_and_meta_agreement(tmp_path):
    runs = tmp_path / 'runs'
    runs.mkdir()
    write_run(runs, 'S1_B_rep0', status='pass', cost=1.0)
    run = runs / 'S1_B_rep0'
    saved_dir = run / 'deliverable_snapshots/0001'
    saved_dir.mkdir(parents=True)
    saved = saved_dir / 'deliverable.json'
    saved.write_text((run / 'workspace/deliverable.json').read_text())
    index = {'timestamp': '2026-11-09T00:00:05+00:00',
             'snapshot': 'deliverable_snapshots/0001',
             'deliverable_sha256': summary.file_hash(saved),
             'scientific_event_count': 2}
    (run / 'snapshot_index.jsonl').write_text(json.dumps(index) + '\n')
    (run / 'snapshot_validation.json').write_text(json.dumps([
        {**index, 'validation': {'status': 'pass'}}]))
    meta = json.loads((run / 'run_meta.json').read_text())
    meta['first_verified_deliverable_at'] = index['timestamp']
    (run / 'run_meta.json').write_text(json.dumps(meta))
    record = summary.summarize_run({'run_id': 'S1_B_rep0', 'task_id': 'S1', 'arm': 'B', 'rep': 0}, run)
    assert record['first_correct_seconds'] == 5.0
    assert record['first_correct_instrumented']
    saved.write_text('{}')
    record = summary.summarize_run({'run_id': 'S1_B_rep0', 'task_id': 'S1', 'arm': 'B', 'rep': 0}, run)
    assert record['first_correct_seconds'] is None
    assert any('hash-mismatched' in message for message in record['read_errors'])


def test_symlinked_workspace_code_and_deliverable_are_not_read(tmp_path):
    runs = tmp_path / 'runs'
    runs.mkdir()
    write_run(runs, 'S1_B_rep0', status='pass')
    run = runs / 'S1_B_rep0'
    outside = tmp_path / 'outside.py'
    outside.write_text('secret code outside workspace\n')
    (run / 'workspace/outside.py').symlink_to(outside)
    (run / 'workspace/deliverable.json').unlink()
    (run / 'workspace/deliverable.json').symlink_to(outside)
    record = summary.summarize_run({'run_id': 'S1_B_rep0', 'task_id': 'S1', 'arm': 'B', 'rep': 0}, run)
    assert record['workspace_code_file_count'] == 1
    assert record['workspace_code_bytes'] == len('print(1)\n')
    assert record['provenance']['source_linked_rows'] is None
    assert 'workspace/deliverable.json' not in record['source_file_sha256']
    assert any('unsafe workspace file' in message for message in record['read_errors'])
