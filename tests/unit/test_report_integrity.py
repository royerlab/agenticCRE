import json
import math
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from agenticcre.report_integrity import validate_claims, claim_banner
from agenticcre.agent import AgenticCREAgent


def check(claim, rows=None):
    return validate_claims('```report_claims\n' + json.dumps([claim]) + '\n```', rows or [
        {'seq_id': 'design', 'target_mean': 1.1187, 'background_mean': .1994},
        {'seq_id': 'base', 'target_mean': .2424, 'background_mean': .1226}])


def test_pinned_regularized_value_not_unregularized():
    claim = dict(metric='log_gap', seq_ids=['design'], comparison='eq', threshold=1.4038)
    assert check(claim)['status'] == 'passed'
    claim['threshold'] = 1.7247
    assert check(claim)['status'] == 'failed'


def test_claims_bind_ml_field_to_tool_result_and_ranked_id(tmp_path):
    reported = dict(target_mean=1.1971150636672974, background_mean=0.730181872844696)
    (tmp_path / 'ml_prediction_report.json').write_text(json.dumps({
        'model_used': 'test', 'objective_function': 'test', 'optimized_sequence': 'tgca',
        'ism_designs': [dict(id='ranked_winner', sequence='TGCA', **reported)],
    }))
    agent = AgenticCREAgent(log_dir=str(tmp_path), verbose=False)
    agent._hooks.session_dir = tmp_path
    agent._result.tool_calls = [dict(tool_name='ledidi_optimize', tool_output={'best_sequence': 'TGCA'})]
    rounded = dict(target_mean=1.197, background_mean=0.730, simple_gap=0.467, log_gap=0.446)
    claims = [dict(metric=k, seq_ids=['optimized_sequence'], comparison='eq', threshold=v)
              for k, v in rounded.items()]
    agent._final_text = '```report_claims\n' + json.dumps(claims) + '\n```'
    gate = agent.get_design_result().master_report.audit_json['report_claims']
    assert gate['status'] == 'passed' and gate['prose_status'] == 'unverified'
    assert [c['resolved_seq_ids'] for c in gate['claims']] == [['ranked_winner']] * 4
    assert "ranked as ['ranked_winner']" in claim_banner(gate)

    # An unrelated ML field must never redirect a claim onto the tool's result.
    report_path = tmp_path / 'ml_prediction_report.json'
    report = json.loads(report_path.read_text())
    report['optimized_sequence'] = 'ACGT'
    report_path.write_text(json.dumps(report))
    assert agent.get_design_result().master_report.audit_json['report_claims']['status'] == 'failed'


def test_claim_aliases_require_unambiguous_evidence_and_correct_thresholds():
    row = dict(seq_id='ranked', reported_seq_id='old', sequence='ACGT', target_mean=2, background_mean=1)

    def evaluate(ids, rows, threshold=2, *, optimized='ACGT'):
        claim = dict(metric='target_mean', seq_ids=ids, comparison='eq', threshold=threshold)
        text = '```report_claims\n' + json.dumps([claim]) + '\n```'
        return validate_claims(text, rows, optimized_sequence=optimized)['claims'][0]

    assert evaluate(['old'], [row])['resolved_seq_ids'] == ['ranked']
    assert evaluate(['optimized_sequence'], [row], 99)['status'] == 'failed'
    assert evaluate(['optimized_sequence'], [row], optimized=None)['status'] == 'failed'
    assert evaluate(['optimized_sequence'], [dict(row, sequence_error='conflicting evidence')])['status'] == 'failed'
    assert evaluate(['old', 'ranked'], [row])['status'] == 'failed'
    assert evaluate(['optimized_sequence'], [row, dict(row, seq_id='second')])['status'] == 'failed'
    literal = dict(seq_id='optimized_sequence', sequence='TGCA', target_mean=2, background_mean=1)
    assert evaluate(['optimized_sequence'], [row, literal])['status'] == 'failed'
    assert evaluate(['old'], [row, dict(literal, seq_id='old')])['status'] == 'failed'


def test_false_universal_margin_and_prose_never_certified():
    claim = dict(metric='log_gap', seq_ids=['design'], baseline_ids=['base'], comparison='all_gt', threshold=2)
    result = check(claim)
    assert result['status'] == 'failed'
    assert 'recomputed=' in claim_banner(result)
    claim['threshold'] = 0
    result = check(claim)
    assert result['status'] == 'passed'
    assert 'UNVERIFIED' in claim_banner(result)


@pytest.mark.parametrize('override', [dict(metric='count'), dict(seq_ids=[]), dict(seq_ids=['missing']), dict(seq_ids=['design','design']), dict(threshold=True), dict(threshold=float('nan')), dict(comparison='approximately'), dict(extra='unsupported')])
def test_unsupported_claims_fail(override):
    claim = dict(metric='target_mean', seq_ids=['design'], comparison='eq', threshold=1.1187)
    claim.update(override)
    assert check(claim)['status'] == 'failed'


@pytest.mark.parametrize('text', ['All 5 designs beat baselines by 0.8.', '```report_claims\n[]\n```', '```report_claims\nnot json\n```'])
def test_missing_malformed_contract_fails(text):
    assert validate_claims(text, [])['status'] == 'failed'


@pytest.mark.parametrize('value', [True, '1', float('inf'), -1])
def test_invalid_evidence_fails(value):
    assert check(dict(metric='target_mean', seq_ids=['x'], comparison='eq', threshold=1),
                 [{'seq_id':'x', 'target_mean':value, 'background_mean':1}])['status'] == 'failed'


def test_same_id_recovery_preserves_interp_scores_and_csv(tmp_path):
    interp = SimpleNamespace(per_sequence=[dict(id='x', target_mean=2, background_mean=1)])
    ml = SimpleNamespace(ism_designs=[dict(id='x', sequence='acgt', target_mean=99, background_mean=3)])
    rows = AgenticCREAgent._build_candidate_union(ml, interp)
    assert rows[0]['target_mean'] == 2
    assert rows[0]['sequence'] == 'ACGT'
    AgenticCREAgent._write_final_sequences(tmp_path, rows, [])
    assert 'ACGT' in (tmp_path / 'ranked_candidates.csv').read_text()


@pytest.mark.parametrize('dna', [None, 'ACNT', 'ACGT\n', 123, 'TTTT'])
def test_missing_malformed_conflicting_dna_fails_export(tmp_path, dna):
    interp = SimpleNamespace(per_sequence=[dict(id='x', target_mean=2, background_mean=1, sequence=dna)])
    ml = SimpleNamespace(ism_designs=[] if dna is None else [dict(id='x', sequence='ACGT')])
    rows = AgenticCREAgent._build_candidate_union(ml, interp)
    (tmp_path / 'final_sequences.fasta').write_text('stale')
    with pytest.raises(ValueError):
        AgenticCREAgent._write_final_sequences(tmp_path, rows, [])
    assert not (tmp_path / 'final_sequences.fasta').exists()
    assert (tmp_path / 'final_sequences.MISSING').read_text()


def test_empty_export_fails(tmp_path):
    with pytest.raises(ValueError, match='no ranked'):
        AgenticCREAgent._write_final_sequences(tmp_path, [], [])


def test_duplicate_dna_distinct_ids_allowed_but_duplicate_ids_rejected(tmp_path):
    rows = [dict(seq_id=s, sequence='ACGT') for s in ('a', 'b')]
    AgenticCREAgent._write_final_sequences(tmp_path, rows, [])
    assert (tmp_path / 'final_sequences.fasta').read_text().count('>') == 2
    with pytest.raises(ValueError, match='duplicate'):
        AgenticCREAgent._write_final_sequences(tmp_path, rows + rows[:1], [])


def test_observed_five_design_margin_failure():
    # Issue #338's regularized margins; distinct IDs can share DNA and remain
    # explicit records, never silently interpreted as unique DNA counts.
    margins = [1.0, .99, .7668, .6942, .6097]
    rows = [dict(seq_id='base', target_mean=1, background_mean=1)]
    rows += [dict(seq_id=str(i), target_mean=1.1*math.exp(v)-.1, background_mean=1)
             for i, v in enumerate(margins)]
    claim = dict(metric='log_gap', seq_ids=[str(i) for i in range(5)],
                 baseline_ids=['base'], comparison='all_gt', threshold=.8)
    result = check(claim, rows)
    assert result['status'] == 'failed'
    assert result['claims'][0]['recomputed'] == pytest.approx(margins)


def test_assembly_persists_failed_gate_and_export_audit(tmp_path):
    (tmp_path / 'ml_prediction_report.json').write_text(json.dumps({
        'model_used': 'test', 'objective_function': 'log_gap',
        'ism_designs': [dict(id='x', target_mean=2, background_mean=1)]}))
    agent = AgenticCREAgent(log_dir=str(tmp_path), verbose=False)
    agent._hooks.session_dir = tmp_path
    agent._final_text = 'All 5 designs exceed 0.8.'
    master = agent._assemble_master_report('test')
    persisted = json.loads((tmp_path / 'master_report.json').read_text())
    assert persisted['audit_json']['sequence_export']['status'] == 'failed'
    assert persisted['audit_json']['report_claims']['status'] == 'failed'
    assert persisted['summary_markdown'] == (tmp_path / 'master_report.md').read_text()
    assert 'UNVERIFIED' in master.summary_markdown
    assert not (tmp_path / 'final_sequences.fasta').exists()
    assert (tmp_path / 'master_report_claims.json').exists()


def test_partial_export_is_not_reported_success(tmp_path):
    rows = [dict(seq_id='good', sequence='ACGT'), dict(seq_id='missing', sequence='')]
    with pytest.raises(ValueError, match='missing'):
        AgenticCREAgent._write_final_sequences(tmp_path, rows, [])
    assert not (tmp_path / 'final_sequences.fasta').exists()


def test_assembly_recovers_raw_endogenous_and_biologist_exact_ids(tmp_path):
    (tmp_path / 'ml_prediction_report.json').write_text(json.dumps({
        'model_used': 'test', 'objective_function': 'log_gap',
        'endogenous_predictions': [dict(id='endo', sequence='ACGT')],
        'ism_designs': [dict(id='design', sequence='TGCA')]}))
    (tmp_path / 'interpretation_report.json').write_text(json.dumps({
        'per_sequence': [dict(id=sid, target_mean=2, background_mean=1)
                         for sid in ('endo', 'design')]}))
    agent = AgenticCREAgent(log_dir=str(tmp_path), verbose=False)
    agent._hooks.session_dir = tmp_path
    master = agent._assemble_master_report('test')
    assert master.audit_json['sequence_export'] == dict(status='passed', records=2)
    assert 'ACGT' in (tmp_path / 'final_sequences.fasta').read_text()


@pytest.mark.parametrize('invalid', [False, 0, [], {}])
def test_invalid_dna_is_not_ignored_when_valid_copy_exists(invalid):
    from agenticcre.report_integrity import recover_sequences
    rows = recover_sequences([dict(seq_id='x')], [dict(id='x', sequence=invalid), dict(id='x', sequence='ACGT')])
    assert rows[0]['sequence_error']


def test_malformed_ids_and_nonmapping_sources_do_not_crash():
    from agenticcre.report_integrity import recover_sequences
    rows = recover_sequences([dict(seq_id=['x'])], [None, 'bad', dict(id=['x'], sequence='ACGT')])
    assert rows[0]['sequence_error'] == 'invalid sequence ID'


def test_finite_extreme_claim_uses_overflow_safe_log_difference():
    result = check(dict(metric='log_gap', seq_ids=['x'], comparison='all_gt', threshold=1000),
                   [dict(seq_id='x', target_mean=1e308, background_mean=0)])
    assert result['status'] == 'failed'
    assert math.isfinite(result['claims'][0]['recomputed'][0])


def test_candidate_id_alias_and_malformed_metric_do_not_crash():
    rows = AgenticCREAgent._build_candidate_union(None, SimpleNamespace(per_sequence=[None,
        dict(candidate_id='x', sequence='ACGT', target_mean='not measured', background_mean=1)]))
    assert rows[0]['seq_id'] == 'x' and rows[0]['sequence'] == 'ACGT'
    assert not rows[0]['metric_input_valid']


@pytest.mark.parametrize('attempted', [False, True])
def test_empty_analysis_vs_attempted_design_export(tmp_path, attempted):
    (tmp_path / 'ml_prediction_report.json').write_text(json.dumps({
        'model_used':'test', 'objective_function':'log_gap',
        'ism_designs': [dict(id='failed')] if attempted else []}))
    agent = AgenticCREAgent(log_dir=str(tmp_path), verbose=False)
    agent._hooks.session_dir = tmp_path
    master = agent._assemble_master_report('analysis')
    assert master.audit_json['sequence_export']['status'] == ('failed' if attempted else 'not_applicable')


def test_malformed_ranked_id_fails_claim_gate_without_crash():
    assert check(dict(metric='target_mean', seq_ids=['x'], comparison='eq', threshold=1),
                 [dict(seq_id=['x'], target_mean=1, background_mean=1)])['status'] == 'failed'


def test_rejected_prediction_candidates_are_export_failure(tmp_path):
    (tmp_path / 'ml_prediction_report.json').write_text(json.dumps({
        'model_used':'test', 'objective_function':'log_gap',
        'candidate_predictions': [dict(id='incomplete', sequence='ACGT')]}))
    agent = AgenticCREAgent(log_dir=str(tmp_path), verbose=False)
    agent._hooks.session_dir = tmp_path
    master = agent._assemble_master_report('analysis')
    assert master.audit_json['sequence_export']['status'] == 'failed'


@pytest.mark.parametrize('value', [float('nan'), float('inf'), True, -1, 'not measured', '2.0'])
@pytest.mark.parametrize('metric', ['target_mean', 'background_mean'])
def test_invalid_metric_rejects_entire_ranked_population_and_result(tmp_path, value, metric):
    bad = dict(id='bad', sequence='ACGT', target_mean=2, background_mean=1)
    bad[metric] = value
    good = dict(id='good', sequence='TGCA', target_mean=3, background_mean=1)
    (tmp_path / 'ml_prediction_report.json').write_text(json.dumps({
        'model_used': 'test', 'objective_function': 'log_gap', 'ism_designs': [good, bad]}))
    agent = AgenticCREAgent(log_dir=str(tmp_path), verbose=False)
    agent._hooks.session_dir = tmp_path
    agent._final_text = '```report_claims\n' + json.dumps([dict(
        metric='target_mean', seq_ids=['good'], comparison='eq', threshold=3)]) + '\n```'
    result = agent.get_design_result()
    master = result.master_report
    assert master.ranked_candidates == master.final_picks == master.pareto_front == []
    assert master.audit_json['ranking']['status'] == 'failed'
    assert master.audit_json['ranking']['invalid_candidates'][0]['seq_id'] == 'bad'
    assert master.audit_json['report_claims']['status'] == 'failed'
    assert master.audit_json['sequence_export']['status'] == 'failed'
    assert result.status == 'failed' and not result.success
    assert not (tmp_path / 'final_sequences.fasta').exists()
    assert (tmp_path / 'final_sequences.MISSING').exists()
    assert 'bad' not in (tmp_path / 'ranked_candidates.csv').read_text()


def test_master_report_persists_final_task_outcome(tmp_path):
    (tmp_path / 'biologist_report.json').write_text(json.dumps({
        'target_celltype': 'myotome', 'organism': 'zebrafish',
    }))
    agent = AgenticCREAgent(log_dir=str(tmp_path), verbose=False)
    agent._hooks.session_dir = tmp_path
    agent._result.tool_calls = [
        {'tool_name': 'decima_predict', 'tool_output': {'error': 'GPU unavailable'}},
        {'tool_name': 'write_session_report', 'tool_output': {'status': 'written'}},
    ]
    result = agent.get_design_result(user_goal='Design a myotome enhancer')
    report = json.loads((tmp_path / 'master_report.json').read_text())
    assert result.status == 'failed' and not result.success
    assert report['audit_json']['task_outcome']['status'] == 'failed'
    assert report['summary_markdown'] == (tmp_path / 'master_report.md').read_text()
    assert 'Task outcome: FAILED' in report['summary_markdown']
    agent._hooks.end_session(result)
    trace = json.loads((tmp_path / 'reasoning_trace.json').read_text())
    assert trace['metadata']['task_outcome']['status'] == 'failed'


def test_final_report_write_failure_revokes_success(tmp_path):
    agent = AgenticCREAgent(verbose=False)
    agent._runtime_session_dir = tmp_path
    agent._result.status = 'completed'
    agent._result.success = True
    master = SimpleNamespace(audit_json={}, summary_markdown='analysis',
                             to_json=lambda: '{}')
    with patch.object(Path, 'write_text', side_effect=OSError('disk full')):
        agent._record_final_outcome(master)
    assert agent._result.status == 'failed' and not agent._result.success
    assert 'disk full' in agent._result.error_message
    assert master.audit_json['task_outcome']['status'] == 'failed'
