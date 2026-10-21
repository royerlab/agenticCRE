"""Offline checks for preserving verdicts and validating diagnostic evidence."""
import importlib.util
import json
from pathlib import Path
import pytest
SCRIPT = Path(__file__).resolve().parents[2] / 'scripts/harness-comparison/build_dimension_report.py'
SPEC = importlib.util.spec_from_file_location('dimension_report', SCRIPT)
reporter = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(reporter)

def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data))

@pytest.fixture
def inputs(tmp_path):
    study = tmp_path/'study'
    attempt = study/'P1/on/rep0/attempt0001'
    attempt.mkdir(parents=True)
    evidence = attempt/'raw.json'
    save(evidence, {'items': [{'value': 1}]})
    review = tmp_path/'review/deferred_analysis/astra_review.json'
    resources = review.with_name('resource_summary.json')
    annotations = tmp_path/'review/implementation/annotations.json'
    original = {
        'task_id': 'P1', 'arm': 'on',
        'execution_judgment': {'status': 'accepted', 'reason': 'Complete'},
        'task_outcome': {'status': 'fail', 'reason': 'Unsupported claim'},
        'biological_checks': [{'id': 'P1.claims_supported', 'status': 'fail'}],
        'requested_design_completed': True, 'proxy_candidate_delivered': False,
        'outcome_kind': 'supported_design', 'decisions': {'selected_sequence_sha256': 'a'*64},
    }
    save(review, {'cells': [original]})
    save(resources, {'rows': [{'task_id': 'P1', 'arm': 'on', 'source_attempt': str(attempt), 'api_cost_usd': None, 'cost_status': 'unknown', 'gpu_allocated_hours': 1.25}]})
    annotation = {
        'schema_version': 'harness-dimensions-v1', 'assessment_scope': 'post_pilot_diagnostic',
        'review_sha256': reporter.sha256(review), 'study_root': str(study), 'assessor': 'Test reviewer',
        'cells': [{'task_id': 'P1', 'arm': 'on', 'replicate': 0, 'dimensions': {
            d: {'status': 'pass', 'reason': 'Verified <value> & source', 'evidence': [str(evidence)+'#/items/0/value']}
            for d in reporter.DIMENSIONS
        }}],
    }
    save(annotations, annotation)
    return review, resources, annotations

def test_preserves_failed_original_even_when_diagnostics_pass(inputs, tmp_path):
    before = {str(p): reporter.sha256(p) for p in inputs}
    report = reporter.build_report(*inputs)
    original = json.loads(inputs[0].read_text())['cells'][0]
    cell = report['cells'][0]
    assert cell['original_task_outcome'] == original['task_outcome']
    assert cell['original_biological_checks'] == original['biological_checks']
    assert cell['requested_design_completed'] is True
    assert all(item['status'] == 'pass' for item in cell['dimensions'].values())
    assert report['arm_descriptive_summaries']['on']['frozen_task_outcomes'] == {'fail': 1}
    reporter.write_outputs(report, tmp_path/'new_report')
    assert before == {str(p): reporter.sha256(p) for p in inputs}

def test_unknown_cost_remains_unknown_not_zero(inputs):
    report = reporter.build_report(*inputs)
    summary = report['arm_descriptive_summaries']['on']
    assert summary['api_cost_total_usd'] is None
    assert summary['recorded_api_cost_known_sum_usd'] is None
    assert summary['api_cost_unknown_cells'] == 1
    assert 'unknown' in reporter.csv_text(report)
    assert report['cells'][0]['tool_diagnostics'] is None

def test_mismatched_review_hash_rejected(inputs):
    data = json.loads(inputs[0].read_text())
    data['cells'][0]['task_outcome']['status'] = 'pass'
    save(inputs[0], data)
    with pytest.raises(ValueError, match='hash changed'):
        reporter.build_report(*inputs)

@pytest.mark.parametrize('change', ['duplicate', 'missing', 'wrong_arm'])
def test_annotation_cell_scope_must_match(inputs, change):
    data = json.loads(inputs[2].read_text())
    if change == 'duplicate': data['cells'].append(data['cells'][0])
    elif change == 'missing': data['cells'] = []
    else: data['cells'][0]['arm'] = 'off'
    save(inputs[2], data)
    with pytest.raises(ValueError): reporter.build_report(*inputs)

@pytest.mark.parametrize('change', ['missing_file', 'bad_pointer', 'no_evidence', 'invalid_status'])
def test_assessed_dimension_requires_valid_evidence(inputs, change):
    data = json.loads(inputs[2].read_text())
    d = data['cells'][0]['dimensions']['provenance']
    if change == 'missing_file': d['evidence'] = [data['study_root']+'/missing.json']
    elif change == 'bad_pointer': d['evidence'][0] = d['evidence'][0].replace('/items/0/value', '/items/7/value')
    elif change == 'no_evidence': d['evidence'] = []
    else: d['status'] = 'probably'
    save(inputs[2], data)
    with pytest.raises(ValueError): reporter.build_report(*inputs)

def test_not_assessed_is_not_inferred_from_artifact_or_tool_success(inputs):
    data = json.loads(inputs[2].read_text())
    data['cells'][0]['dimensions']['claim_support'] = {'status': 'not_assessed', 'reason': 'No assessment available', 'evidence': []}
    save(inputs[2], data)
    report = reporter.build_report(*inputs)
    assert report['cells'][0]['dimensions']['claim_support']['status'] == 'not_assessed'

def test_source_attempt_must_belong_to_same_cell(inputs):
    data = json.loads(inputs[1].read_text())
    data['rows'][0]['source_attempt'] = data['rows'][0]['source_attempt'].replace('/on/', '/off/')
    save(inputs[1], data)
    with pytest.raises(ValueError, match='source_attempt'): reporter.build_report(*inputs)

@pytest.mark.parametrize('number', [-1, float('nan'), float('inf'), True])
def test_invalid_resource_counters_rejected(inputs, number):
    data = json.loads(inputs[1].read_text())
    data['rows'][0]['api_cost_usd'] = number
    save(inputs[1], data)
    with pytest.raises(ValueError, match='resource quantity'): reporter.build_report(*inputs)

def test_outputs_protect_study_and_previous_report(inputs, tmp_path):
    report = reporter.build_report(*inputs)
    with pytest.raises(ValueError, match='outside the frozen study'):
        reporter.write_outputs(report, Path(report['study_root'])/'reports')
    output = tmp_path/'new_report'
    reporter.write_outputs(report, output)
    with pytest.raises(FileExistsError): reporter.write_outputs(report, output)

def test_html_escapes_annotations_and_preserves_limits(inputs):
    report = reporter.build_report(*inputs)
    page = reporter.html_text(report)
    assert '&lt;value&gt; &amp; source' in page
    assert 'not active GPU time' in page
    assert 'post-pilot' in page
    assert report['evidence_manifest'][0]['sha256']
