import json
import math
from types import SimpleNamespace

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
