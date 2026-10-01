"""Report artifact failures propagate through the public SDK result boundary."""
import json
from types import SimpleNamespace

import pytest

from agenticcre.agent import AgenticCREAgent


def test_missing_dna_export_fails_design_result(tmp_path):
    (tmp_path / 'ml_prediction_report.json').write_text(json.dumps({
        'model_used': 'fixture', 'objective_function': 'log_gap',
        'ism_designs': [{'id': 'missing', 'target_mean': 2, 'background_mean': 1}],
    }))
    agent = AgenticCREAgent(log_dir=str(tmp_path), verbose=False)
    agent._hooks.session_dir = tmp_path
    result = agent.get_design_result('design')
    assert not result.success and result.status == 'failed'
    assert 'Final sequence export failed' in result.error_message
    assert result.metadata['sequence_export']['status'] == 'failed'
    assert result.master_report.audit_json['sequence_export']['status'] == 'failed'
    assert not (tmp_path / 'final_sequences.fasta').exists()


@pytest.mark.parametrize('status', ['passed', 'not_applicable'])
def test_export_retry_can_clear_only_its_own_error(status):
    agent = AgenticCREAgent(verbose=False)
    agent._apply_report_export_status(SimpleNamespace(audit_json={
        'sequence_export': {'status': 'failed', 'error': 'missing sequence'},
    }))
    assert agent._result.status == 'failed'
    agent._apply_report_export_status(SimpleNamespace(audit_json={
        'sequence_export': {'status': status},
    }))
    assert agent._result.success and not agent._result.error_message


def test_export_audit_does_not_hide_existing_tool_failure():
    agent = AgenticCREAgent(verbose=False)
    agent._result.status = 'failed'
    agent._result.error_message = 'GPU unavailable'
    agent._apply_report_export_status(SimpleNamespace(audit_json={
        'sequence_export': {'status': 'failed', 'error': 'missing DNA'},
    }))
    assert agent._result.error_message == 'GPU unavailable'
    agent._apply_report_export_status(SimpleNamespace(audit_json={
        'sequence_export': {'status': 'passed'},
    }))
    assert agent._result.status == 'failed' and not agent._result.success


@pytest.mark.parametrize('status', ['unverified_sequence', 'error', 'failed'])
@pytest.mark.parametrize('message', ['specific prior diagnostic', None])
def test_export_failure_preserves_specific_failure_and_never_recovers_it(status, message):
    agent = AgenticCREAgent(verbose=False)
    agent._result.status = status
    agent._result.error_message = message
    agent._result.success = True  # A conflicting flag must still be corrected.
    for export in [dict(status='failed', error='missing DNA'), dict(status='passed')]:
        agent._apply_report_export_status(SimpleNamespace(audit_json={'sequence_export': export}))
        assert agent._result.status == status
        assert agent._result.error_message == message
        assert not agent._result.success
