"""Reject release claims that lack the evidence promised by the matrix schema."""
import copy
import json
from pathlib import Path

import jsonschema
import pytest

SCHEMA = json.loads((Path(__file__).resolve().parents[2] /
                     'docs/reference/installation-validation.schema.json').read_text())


def report():
    return {
        'schema_version': 1, 'source_revision': 'a' * 40, 'limitations': [],
        'runs': [{
            'id': 'linux-base', 'status': 'passed', 'scope': 'base_installation',
            'environment': {'os': 'Linux', 'architecture': 'x86_64', 'python': '3.11.3',
                            'isolation': 'fresh_venv', 'system_site_packages': False},
            'wheel': {'name': 'agenticcre.whl', 'sha256': 'b' * 64},
            'checks': {name: {'status': 'passed', 'details': 'Observed by installed smoke'}
                       for name in ('pip_check', 'installed_origin', 'cli', 'mcp_transport')},
            'artifacts': {}, 'limitations': [],
        }],
    }


def test_schema_and_base_evidence_are_valid():
    jsonschema.Draft202012Validator.check_schema(SCHEMA)
    jsonschema.validate(report(), SCHEMA)


@pytest.mark.parametrize('mutation', ['skipped_check', 'site_packages', 'missing_wheel', 'missing_mcp', 'existing_environment'])
def test_incomplete_installation_cannot_be_reported_as_passed(mutation):
    data = report()
    run = data['runs'][0]
    if mutation == 'skipped_check':
        run['checks']['mcp_transport']['status'] = 'not_run'
    elif mutation == 'site_packages':
        run['environment']['system_site_packages'] = True
    elif mutation == 'existing_environment':
        run['environment']['isolation'] = 'existing_environment'
    elif mutation == 'missing_wheel':
        run['wheel'] = None
    else:
        del run['checks']['mcp_transport']
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(data, SCHEMA)


def test_import_or_base_smoke_cannot_be_relabelled_pretrained_inference():
    data = report()
    data['runs'][0]['scope'] = 'pretrained_inference'
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(data, SCHEMA)


def test_pretrained_pass_requires_hashes_and_all_inference_checks():
    data = report()
    run = data['runs'][0]
    run['scope'] = 'pretrained_inference'
    run['model'] = {'name': 'example', 'weights_sha256': 'c' * 64,
                    'source': 'https://example.org/immutable-model', 'input_sha256': 'd' * 64,
                    'output_shape': [1, 3], 'device': 'cpu'}
    names = ('weights_verified', 'production_wrapper', 'finite_output', 'output_shape',
             'repeatability', 'input_sensitivity')
    run['checks'] = {name: {'status': 'passed', 'details': 'Observed'} for name in names}
    jsonschema.validate(data, SCHEMA)
    run['model']['auxiliary_weights'] = [{
        'name': 'initialization-weights', 'source': 'https://example.org/pinned-weights',
        'revision': 'e' * 40, 'weights_sha256': 'f' * 64,
    }]
    jsonschema.validate(data, SCHEMA)
    invalid_auxiliary = copy.deepcopy(data)
    invalid_auxiliary['runs'][0]['model']['auxiliary_weights'][0]['weights_sha256'] = 'unknown'
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(invalid_auxiliary, SCHEMA)
    for name in names:
        partial = copy.deepcopy(data)
        del partial['runs'][0]['checks'][name]
        with pytest.raises(jsonschema.ValidationError):
            jsonschema.validate(partial, SCHEMA)


def test_unavailable_platform_can_be_recorded_without_inventing_a_wheel():
    data = report()
    run = data['runs'][0]
    run.update(status='blocked', wheel=None,
               checks={'environment': {'status': 'blocked', 'details': 'Runner unavailable'}})
    jsonschema.validate(data, SCHEMA)


@pytest.mark.parametrize('scope', ['runtime_import', 'synthetic_inference'])
def test_other_scopes_require_their_own_evidence(scope):
    data = report()
    data['runs'][0]['scope'] = scope
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(data, SCHEMA)
