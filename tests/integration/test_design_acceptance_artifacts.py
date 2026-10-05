"""Exercise acceptance with actual SDK event capture, report assembly and CLI files.

Only scientific tool output and specialist role inputs are fixtures. No LLM or
model is invoked; the application writes all artifacts inspected by the checker.
"""
import importlib.util
import json
from pathlib import Path

import pytest
from claude_agent_sdk import AssistantMessage, ToolResultBlock, ToolUseBlock

from agenticcre.agent import AgenticCREAgent
from agenticcre.cli.main import _save_results


SPEC = importlib.util.spec_from_file_location(
    'artifact_acceptance', Path(__file__).parents[2] / 'scripts/check_design_acceptance.py',
)
acceptance = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(acceptance)
SEQUENCE = 'ACGT' * 50


@pytest.fixture
def production_artifacts(tmp_path, monkeypatch):
    monkeypatch.setenv('AGENTICCRE_DATA_DIR', str(tmp_path / 'data'))
    goal = 'Synthetic myotome design for artifact contract verification'
    case = tmp_path / 'case.json'
    case.write_text(json.dumps({
        'goal': goal, 'organism': 'zebrafish', 'llm_model': 'fixture-model',
        'target_celltype': 'myotome', 'timepoint': '24hpf',
        'required_score_keys': ['specificity', 'improvement'], 'expected_dna_length': 200,
        'max_turns': 2, 'timeout_seconds': 10, 'optimizer': 'ism', 'full_role_workflow': True,
    }))
    output = tmp_path / 'run'
    agent = AgenticCREAgent(organism='zebrafish', log_dir=str(output), verbose=False, interactive=False)
    agent._build_options(goal)  # Actual session initialization, without SDK execution.
    session = agent._session_dir()
    try:
        (session / 'biologist_report.json').write_text(json.dumps({
            'organism': 'zebrafish', 'target_celltype': 'myotome', 'timepoint': '24hpf',
            'de_genes': [], 'atac_available': False, 'candidates': [],
            'notes': 'Synthetic test; no biological discovery performed.',
        }))
        (session / 'ml_prediction_report.json').write_text(json.dumps({
            'model_used': 'synthetic-oracle', 'objective_used': 'log_gap',
            'de_novo_ism': {
                'sequence_id': 'design_zero', 'seed': 0, 'best_score': 0.0,
                'n_rounds_completed': 0, 'max_iterations': 40,
                'final_sequence': SEQUENCE, 'target_mean': 1.0, 'background_mean': 1.0,
                'final_summary': {'log_gap_vs_bg_mean_eps_0p1': 2.5},
            },
        }))
        (session / 'interpretation_report.json').write_text(json.dumps({
            'per_sequence': [], 'naturalness_per_sequence': {},
            'has_blocking_issues': False, 'blocking_issues': [],
            'notes': 'Synthetic test; no motif/biological validation performed.',
        }))
        agent._process_message(AssistantMessage(model='fixture-model', content=[ToolUseBlock(
            id='fixture-design', name='mcp__optimization__decima_optimize',
            input={'target_celltype': 'myotome', 'timepoint': '24hpf'},
        )]))
        agent._process_message(ToolResultBlock(tool_use_id='fixture-design', is_error=False, content=json.dumps({
            'best_sequence': SEQUENCE, 'target_celltype': 'myotome', 'timepoint': '24hpf',
            'best_score': 0.0, 'start_score': 0.0, 'improvement': 0.0,
            'target_mean': 1.0, 'background_mean': 1.0,
        })))
        result = agent.get_design_result(goal)
        _save_results(result, output)
        agent._hooks.end_session(result)
        (output / 'run_metadata.json').write_text(json.dumps({
            'case_sha256': acceptance.sha256(case), 'returncode': 0, 'timed_out': False,
        }))
        yield case, output, session
    finally:
        agent._hooks._restore_session_dir_env()


def test_acceptance_consumes_actual_application_artifacts(production_artifacts):
    case, output, session = production_artifacts
    verified = acceptance.check(case, output)
    assert verified['artifact_contract_passed'] is True
    assert verified['scientific_validation'] == 'not_assessed'
    assert verified['selected_seq_id'] == 'design_zero'
    master = json.loads((session / 'master_report.json').read_text())
    assert len(master['final_picks']) >= 3  # Same sequence validly wins multiple Pareto roles.
    assert {p['seq_id'] for p in master['final_picks']} == {'design_zero'}
    design, = master['ml']['ism_designs']
    assert (design['final_score'], design['n_rounds'], design['seed_index_or_id']) == (0.0, 0, 0)


@pytest.mark.parametrize('artifact', ['final_sequences.fasta', 'sequence.txt'])
def test_acceptance_rejects_corrupted_application_exports(production_artifacts, artifact):
    case, output, session = production_artifacts
    path = (session if artifact.endswith('.fasta') else output) / artifact
    path.write_text(path.read_text().replace(SEQUENCE, 'T' * 200))
    with pytest.raises(acceptance.ContractError, match='FASTA|sequence.txt'):
        acceptance.check(case, output)
