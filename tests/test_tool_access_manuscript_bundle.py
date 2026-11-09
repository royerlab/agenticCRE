"""CPU tests for the report-only manuscript bundle and its evidence limits."""
import importlib.util
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'scripts/tool-access-evaluation/build_manuscript_bundle.py'
spec = importlib.util.spec_from_file_location('tool_access_manuscript_bundle', SOURCE)
bundle = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bundle)


def study_and_summary(tmp_path):
    tasks = [{'task_id': task, 'level': level} for task, level in (
        ('S1', 'single_operation'), ('S2', 'single_operation'),
        ('C1', 'short_composition'), ('C2', 'short_composition'),
        ('W1', 'bounded_optimization_workflow'), ('W2', 'bounded_optimization_workflow'))]
    cells = [{'run_id': f'{task["task_id"]}_{arm}_rep{rep}',
              'task_id': task['task_id'], 'arm': arm, 'rep': rep}
             for task in tasks for rep in (0, 1) for arm in ('B', 'C')]
    study = {'schema_version': 'matched-access-study-v1', 'tasks': tasks, 'cells': cells,
             'model': {'id': 'fixed-test-model'}, 'limits': {'max_turns': 40, 'timeout_seconds': 1800}}
    study_path = tmp_path / 'study.json'
    study_path.write_text(json.dumps(study))
    runs = [{**cell, 'attempted': False, 'validation_status': 'unknown', 'cost_status': 'not_started',
             'total_cost_usd': None, 'oracle_evaluations': None, 'repeated_scientific_call_count': None,
             'inline_python_bytes': None, 'C_used_curated_any': None}
            for cell in cells]
    summary = {'schema_version': 'tool-access-study-summary-v1',
               'manifest_sha256': bundle.sha256(study_path), 'planned_sessions': 24,
               'attempted_sessions': 0, 'runs': runs, 'extra_attempt_records': [],
               'by_arm': {'B': {'validation_counts': {'pass': 0, 'fail': 0, 'unknown': 12}},
                          'C': {'validation_counts': {'pass': 0, 'fail': 0, 'unknown': 12}}},
               'cost': {'known_spend_usd_all_attempts': 0.0,
                        'unknown_cost_run_ids_all_attempts': [],
                        'cost_per_validated_pass_usd_including_failed_spend': None},
               'timing': {'first_correct_available_sessions': 0, 'final_time_available_sessions': 0},
               'C_curated_uptake': {'used': 0, 'unused': 0, 'unknown': 12}}
    return study_path, study, summary


def test_bundle_preserves_unknowns_and_immutable_provenance(tmp_path):
    study_path, _, summary = study_and_summary(tmp_path)
    summary_path = tmp_path / 'summary.json'
    summary_path.write_text(json.dumps(summary))
    output = tmp_path / 'bundle'
    metadata = bundle.write_bundle(summary_path, study_path, output)
    draft = (output / 'results_methods_draft.md').read_text()
    assert '0/12 low-level-API sessions and 0/12 curated-access sessions' in draft
    assert '12 remained pending' in draft
    assert '12 retained at least one unknown verdict' not in draft
    assert 'Cost per verified completion is undefined' in draft
    assert 'not bare package installation or MCP transport alone' in draft
    assert 'full 304-head prediction vectors in JSON' in draft
    assert 'biological efficacy, or human time savings' in draft
    assert metadata['summary_sha256'] == bundle.sha256(summary_path)
    assert metadata['output_sha256']['paired_task_table.md'] == bundle.sha256(output / 'paired_task_table.md')
    assert len(json.loads((output / 'paired_task_table.json').read_text())) == 6
    try:
        bundle.write_bundle(summary_path, study_path, output)
    except FileExistsError:
        pass
    else:
        raise AssertionError('Existing bundle was overwritten')


def test_paired_verdicts_and_failed_spend_are_distinct(tmp_path):
    study_path, study, summary = study_and_summary(tmp_path)
    by_id = {row['run_id']: row for row in summary['runs']}
    for name, status, cost, arm in (
        ('S1_B_rep0', 'pass', 2.0, 'B'), ('S1_C_rep0', 'fail', 3.0, 'C'),
            ('S1_B_rep1', 'fail', 4.0, 'B'), ('S1_C_rep1', 'pass', 5.0, 'C')):
        row = by_id[name]
        row.update(attempted=True, run_status='completed', final_elapsed_seconds=10.0,
                   validation_status=status, cost_status='known',
                   total_cost_usd=cost, oracle_evaluations=1,
                   repeated_scientific_call_count=0, inline_python_bytes=10,
                   C_used_curated_any=True if arm == 'C' else None)
    summary['attempted_sessions'] = 4
    summary['by_arm']['B']['validation_counts'] = {'pass': 1, 'fail': 1, 'unknown': 10}
    summary['by_arm']['C']['validation_counts'] = {'pass': 1, 'fail': 1, 'unknown': 10}
    summary['cost']['known_spend_usd_all_attempts'] = 14.0
    summary['cost']['cost_per_validated_pass_usd_including_failed_spend'] = 7.0
    summary['C_curated_uptake'] = {'used': 2, 'unused': 0, 'unknown': 10}
    draft, rows = bundle.make_bundle(summary, study, study_path)
    assert rows[0]['pair_outcomes'] == {
        'both_pass': 0, 'B_pass_C_fail': 1, 'C_pass_B_fail': 1,
        'both_fail': 0, 'unresolved': 0}
    assert rows[0]['B_known_spend_usd'] == 6.0
    assert rows[0]['C_known_spend_usd'] == 8.0
    assert 'including failures and unplanned attempts; pooled cost per verified completion was $7.00' in draft
    assert '1 had B only, 1 had C only' in draft
    assert '12 retained at least one unknown verdict' not in draft


def test_infrastructure_sidecar_and_controller_continuation_disclose_invalid_contrast(tmp_path):
    study_path, _, summary = study_and_summary(tmp_path)
    summary_path = tmp_path / 'summary.json'
    summary_path.write_text(json.dumps(summary))
    sidecar = tmp_path / 'infrastructure.json'
    sidecar.write_text(json.dumps({
        'schema_version': 'tool-access-infrastructure-designation-v1',
        'designation': 'invalid_performance_contrast',
        'reason': 'SDK tool-result interruptions affected curated sessions.'}))
    output = tmp_path / 'bundle'
    metadata = bundle.write_bundle(summary_path, study_path, output,
                                   'The controller resumed the frozen cell schedule after a scheduler stop.',
                                   sidecar)
    draft = (output / 'results_methods_draft.md').read_text()
    assert 'cannot support an arm performance or curated-access effect claim' in draft
    assert 'SDK tool-result interruptions affected curated sessions' in draft
    assert 'Controller-only continuation: The controller resumed the frozen cell schedule' in draft
    assert metadata['infrastructure_sidecar_sha256'] == bundle.sha256(sidecar)
    assert metadata['infrastructure_designation']['designation'] == 'invalid_performance_contrast'


def test_terminal_turn_limit_is_endpoint_noncompletion_but_verdict_stays_unknown(tmp_path):
    study_path, study, summary = study_and_summary(tmp_path)
    by_id = {row['run_id']: row for row in summary['runs']}
    b = by_id['S1_B_rep0']
    c = by_id['S1_C_rep0']
    b.update(attempted=True, run_status='completed', final_elapsed_seconds=10.0,
             validation_status='pass', cost_status='known', total_cost_usd=1.0)
    c.update(attempted=True, run_status='time_limit', final_elapsed_seconds=1800.0,
             validation_status='unknown', cost_status='known', total_cost_usd=1.0)
    summary['attempted_sessions'] = 2
    summary['by_arm']['B']['validation_counts'] = {'pass': 1, 'fail': 0, 'unknown': 11}
    summary['cost']['known_spend_usd_all_attempts'] = 2.0
    summary['cost']['cost_per_validated_pass_usd_including_failed_spend'] = 2.0
    draft, rows = bundle.make_bundle(summary, study, study_path)
    assert rows[0]['primary_endpoint']['pairs']['B_only'] == 1
    assert rows[0]['pair_outcomes']['unresolved'] == 2
    assert 'terminal resource limit or absent artifact is observed endpoint noncompletion' in draft.lower()
    assert 'unknown scientific or evidence verdict remains unknown' in draft.lower()


def test_unknown_cost_and_mismatched_study_are_refused(tmp_path):
    study_path, study, summary = study_and_summary(tmp_path)
    row = summary['runs'][0]
    row.update(attempted=True, run_status='completed', final_elapsed_seconds=10.0,
               validation_status='pass', cost_status='unknown')
    summary['attempted_sessions'] = 1
    summary['by_arm'][row['arm']]['validation_counts'] = {'pass': 1, 'fail': 0, 'unknown': 11}
    summary['cost']['unknown_cost_run_ids_all_attempts'] = [row['run_id']]
    draft, _ = bundle.make_bundle(summary, study, study_path)
    assert 'Total cost per verified completion is therefore unavailable' in draft
    study_path.write_text(study_path.read_text() + '\n')
    try:
        bundle.make_bundle(summary, study, study_path)
    except ValueError as exc:
        assert 'different frozen study' in str(exc)
    else:
        raise AssertionError('Changed study hash was accepted')
