"""Observed numeric zeros must survive role-report schema normalization."""
import json

import pytest

from agenticcre.agent import AgenticCREAgent


@pytest.mark.parametrize('shape,row,expected', [
    ('ism_runs', {'seed': 0}, {'seed_index_or_id': 0}),
    ('ism_runs', {'seed_index_or_id': 0, 'seed': 42}, {'seed_index_or_id': 0}),
    ('ism_runs', {'seed_index_or_id': None, 'seed': 0}, {'seed_index_or_id': 0}),
    ('ism_runs', {'final_score': 0.0, 'best_score': 2.5}, {'final_score': 0.0}),
    ('ism_runs', {'final_score': None, 'best_score': 0.0}, {'final_score': 0.0}),
    ('ism_runs', {'n_rounds': 0, 'max_iterations': 40}, {'n_rounds': 0}),
    ('ism_runs', {'n_rounds': None, 'max_iterations': 40}, {'n_rounds': 40}),
    ('de_novo_ism', {'seed': 0}, {'seed_index_or_id': 0}),
    ('de_novo_ism', {'seed_index_or_id': 0, 'seed': 42}, {'seed_index_or_id': 0}),
    ('de_novo_ism', {'best_score': 0.0, 'final_summary': {'log_gap_vs_bg_mean_eps_0p1': 2.5}},
     {'final_score': 0.0}),
    ('de_novo_ism', {'optimizer_internal_best_score_log_gap_eps_0p1': 0.0,
                     'final_summary': {'log_gap_vs_bg_mean_eps_0p1': 2.5}}, {'final_score': 0.0}),
    ('de_novo_ism', {'final_summary': {'log_gap_vs_bg_mean_eps_0p1': 0.0,
                                      'log_gap_vs_bg_mean_eps_1e6': 2.5}}, {'final_score': 0.0}),
    ('de_novo_ism', {'final_score': None, 'best_score': -0.5}, {'final_score': -0.5}),
    ('de_novo_ism', {'n_rounds_completed': 0, 'max_iterations': 40}, {'n_rounds': 0}),
    ('de_novo_ism', {'n_rounds': 0, 'n_rounds_completed': 10, 'max_iterations': 40}, {'n_rounds': 0}),
    ('de_novo_ism', {'n_rounds': None, 'n_rounds_completed': 0, 'max_iterations': 40}, {'n_rounds': 0}),
    ('de_novo_ism', {'n_rounds_completed': None, 'max_iterations': 40}, {'n_rounds': 40}),
    ('de_novo_ism', {}, {'final_score': None, 'n_rounds': None, 'seed_index_or_id': None}),
])
def test_numeric_aliases_preserve_zero_and_use_only_nonnull_fallbacks(shape, row, expected):
    raw = {shape: [row] if shape == 'ism_runs' else row}
    original = json.dumps(raw)
    design, = AgenticCREAgent._coerce_ml_report_data(raw)['ism_designs']
    assert {key: design[key] for key in expected} == expected
    assert json.dumps(raw) == original  # caller's recorded evidence is immutable


def test_zero_aliases_survive_real_master_report_serialization(tmp_path):
    report = {
        'model_used': 'synthetic-oracle', 'objective_used': 'log_gap',
        'de_novo_ism': {
            'sequence_id': 'design_zero', 'seed': 0, 'best_score': 0.0,
            'n_rounds_completed': 0, 'max_iterations': 40,
            'final_sequence': 'ACGT' * 50, 'target_mean': 1.0, 'background_mean': 1.0,
            'final_summary': {'log_gap_vs_bg_mean_eps_0p1': 2.5},
        },
    }
    path = tmp_path / 'ml_prediction_report.json'
    path.write_text(json.dumps(report))
    agent = AgenticCREAgent(log_dir=str(tmp_path), verbose=False)
    agent._hooks.session_dir = tmp_path
    master = agent._assemble_master_report('Synthetic report serialization check')
    assert master is not None
    saved = json.loads((tmp_path / 'master_report.json').read_text())
    for section in (saved['ml'], saved['audit_json']['ml']):
        design, = section['ism_designs']
        assert design['final_score'] == 0.0
        assert design['n_rounds'] == 0
        assert design['seed_index_or_id'] == 0
        assert design['final_summary']['log_gap_vs_bg_mean_eps_0p1'] == 2.5
    assert json.loads(path.read_text()) == report
