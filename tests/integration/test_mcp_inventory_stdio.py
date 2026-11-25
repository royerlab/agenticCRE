"""Inventory-linked MCP transport coverage without external scientific assets."""

import ast
import asyncio
from contextlib import asynccontextmanager
import json
from pathlib import Path

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from agenticcre.mcp.server_runner import get_stdio_mcp_configs


# Every public tool links to a real stdio success/error test. Expensive SDK
# backends use explicit fixtures; local helpers and report files run for real.
# These are transport contracts, not evidence of scientific model accuracy.
BEHAVIOR_TESTS = {
    'prediction': {
        'decima_predict': (
            'test_mcp_model_dispatch_stdio.py::test_model_backend_dispatch_success_and_operational_failure_stdio'
        ),
        'decima_filter_tasks': (
            'test_mcp_model_dispatch_stdio.py::test_model_backend_dispatch_success_and_operational_failure_stdio'
        ),
        'decima_list_celltypes': (
            'test_mcp_model_dispatch_stdio.py::test_model_backend_dispatch_success_and_operational_failure_stdio'
        ),
        'grelu_predict': (
            'test_mcp_model_dispatch_stdio.py::test_model_backend_dispatch_success_and_operational_failure_stdio'
        ),
        'grelu_list_celltypes': (
            'test_mcp_model_dispatch_stdio.py::test_model_backend_dispatch_success_and_operational_failure_stdio'
        ),
        'predict_activity': (
            'test_mcp_model_dispatch_stdio.py::test_model_backend_dispatch_success_and_operational_failure_stdio'
        ),
        'filter_celltypes': (
            'test_mcp_model_dispatch_stdio.py::test_model_backend_dispatch_success_and_operational_failure_stdio'
        ),
        'list_celltypes': (
            'test_mcp_model_dispatch_stdio.py::test_model_backend_dispatch_success_and_operational_failure_stdio'
        ),
        # list_models takes no arguments and loads no model, so the fixture
        # runner in test_mcp_model_dispatch_stdio.py has nothing to echo and no
        # argument to turn into an error sentinel. It runs for real instead.
        'list_models': 'test_mcp_inventory_stdio.py::test_list_models_real_registry_stdio',
    },
    'optimization': {
        'decima_optimize': (
            'test_mcp_model_dispatch_stdio.py::test_model_backend_dispatch_success_and_operational_failure_stdio'
        ),
        'decima_optimize_seeds_wait': (
            'test_mcp_model_dispatch_stdio.py::test_model_seed_submit_wait_and_cpu_ranking_stdio'
        ),
        'decima_optimize_seeds': 'test_mcp_model_dispatch_stdio.py::test_model_seed_submit_wait_and_cpu_ranking_stdio',
        'similarity_optimize': (
            'test_mcp_model_dispatch_stdio.py::test_model_backend_dispatch_success_and_operational_failure_stdio'
        ),
        'get_similarity_weights': (
            'test_mcp_model_dispatch_stdio.py::test_model_backend_dispatch_success_and_operational_failure_stdio'
        ),
        'multi_init_optimize': (
            'test_mcp_model_dispatch_stdio.py::test_model_backend_dispatch_success_and_operational_failure_stdio'
        ),
        'compare_candidates': 'test_mcp_model_dispatch_stdio.py::test_model_seed_submit_wait_and_cpu_ranking_stdio',
        'rank_candidates': 'test_mcp_model_dispatch_stdio.py::test_model_seed_submit_wait_and_cpu_ranking_stdio',
        'grelu_optimize': (
            'test_mcp_model_dispatch_stdio.py::test_model_backend_dispatch_success_and_operational_failure_stdio'
        ),
        'ledidi_edit': (
            'test_mcp_model_dispatch_stdio.py::test_model_backend_dispatch_success_and_operational_failure_stdio'
        ),
        'ledidi_optimize': (
            'test_mcp_model_dispatch_stdio.py::test_model_backend_dispatch_success_and_operational_failure_stdio'
        ),
        'ledidi_compare_to_ism': (
            'test_mcp_model_dispatch_stdio.py::test_model_backend_dispatch_success_and_operational_failure_stdio'
        ),
        'optimize_sequence': (
            'test_mcp_model_dispatch_stdio.py::test_model_backend_dispatch_success_and_operational_failure_stdio'
        ),
    },
    'analysis': {
        'jaspar_scan': 'test_mcp_data_dispatch_stdio.py::test_data_backend_dispatch_and_failures_stdio',
        'get_jaspar_motif_info': 'test_mcp_data_dispatch_stdio.py::test_data_backend_dispatch_and_failures_stdio',
        'summarize_motif_hits': 'test_mcp_data_dispatch_stdio.py::test_data_backend_dispatch_and_failures_stdio',
        'tfmodisco_discover': 'test_mcp_data_dispatch_stdio.py::test_data_backend_dispatch_and_failures_stdio',
        'interpret_tfmodisco_results': 'test_mcp_data_dispatch_stdio.py::test_data_backend_dispatch_and_failures_stdio',
        'validate_motifs': 'test_mcp_data_dispatch_stdio.py::test_data_backend_dispatch_and_failures_stdio',
        'get_known_markers': 'test_mcp_data_dispatch_stdio.py::test_data_backend_dispatch_and_failures_stdio',
        'compare_to_literature': 'test_mcp_data_dispatch_stdio.py::test_data_backend_dispatch_and_failures_stdio',
        'polygraph_score': 'test_mcp_data_dispatch_stdio.py::test_data_backend_dispatch_and_failures_stdio',
        'compare_naturalness': 'test_mcp_data_dispatch_stdio.py::test_data_backend_dispatch_and_failures_stdio',
        'quick_ood_score': 'test_mcp_data_dispatch_stdio.py::test_data_backend_dispatch_and_failures_stdio',
        'batch_ood_analysis': 'test_mcp_data_dispatch_stdio.py::test_data_backend_dispatch_and_failures_stdio',
        'compute_qc_score': 'test_mcp_data_dispatch_stdio.py::test_data_local_analysis_dispatch_and_errors_stdio',
        'fimo_scan': 'test_mcp_data_dispatch_stdio.py::test_data_backend_dispatch_and_failures_stdio',
        'classify_tfs': 'test_mcp_data_dispatch_stdio.py::test_data_backend_dispatch_and_failures_stdio',
        'score_motif_windows': 'test_mcp_data_dispatch_stdio.py::test_data_backend_dispatch_and_failures_stdio',
        'pareto_rank': 'test_mcp_data_dispatch_stdio.py::test_data_local_analysis_dispatch_and_errors_stdio',
    },
    'discovery': {
        'atlas_search': 'test_mcp_data_dispatch_stdio.py::test_data_backend_dispatch_and_failures_stdio',
        'atlas_info': 'test_mcp_data_dispatch_stdio.py::test_data_backend_dispatch_and_failures_stdio',
        'atlas_check_local': 'test_mcp_data_dispatch_stdio.py::test_data_backend_dispatch_and_failures_stdio',
        'atlas_download': 'test_mcp_data_dispatch_stdio.py::test_data_backend_dispatch_and_failures_stdio',
        'list_available_species': 'test_mcp_data_dispatch_stdio.py::test_data_backend_dispatch_and_failures_stdio',
        'atac_check_availability': 'test_mcp_data_dispatch_stdio.py::test_data_backend_dispatch_and_failures_stdio',
        'atac_peaks_near_tss': 'test_mcp_data_dispatch_stdio.py::test_data_backend_dispatch_and_failures_stdio',
        'refine_promoter_boundaries': 'test_mcp_data_dispatch_stdio.py::test_data_backend_dispatch_and_failures_stdio',
        'de_analysis': 'test_mcp_data_dispatch_stdio.py::test_data_backend_dispatch_and_failures_stdio',
        'list_available_celltypes': 'test_mcp_data_dispatch_stdio.py::test_data_backend_dispatch_and_failures_stdio',
        'extract_promoters': 'test_mcp_data_dispatch_stdio.py::test_data_backend_dispatch_and_failures_stdio',
        'extract_genomic_sequences': 'test_mcp_data_dispatch_stdio.py::test_data_backend_dispatch_and_failures_stdio',
        'get_tss_coordinates': 'test_mcp_data_dispatch_stdio.py::test_data_backend_dispatch_and_failures_stdio',
        'census_browse': 'test_mcp_data_dispatch_stdio.py::test_data_backend_dispatch_and_failures_stdio',
        'census_validate_expression': 'test_mcp_data_dispatch_stdio.py::test_data_backend_dispatch_and_failures_stdio',
        'zebrahub_list_datasets': 'test_mcp_data_dispatch_stdio.py::test_data_backend_dispatch_and_failures_stdio',
        'zebrahub_list_celltypes': 'test_mcp_data_dispatch_stdio.py::test_data_backend_dispatch_and_failures_stdio',
        'zebrahub_de_genes': 'test_mcp_data_dispatch_stdio.py::test_data_backend_dispatch_and_failures_stdio',
        'census_de_genes': 'test_mcp_data_dispatch_stdio.py::test_data_backend_dispatch_and_failures_stdio',
        'peaks_from_de_genes': 'test_mcp_data_dispatch_stdio.py::test_data_backend_dispatch_and_failures_stdio',
    },
    'synthesis': {
        'report_subagent': 'test_mcp_data_dispatch_stdio.py::test_data_synthesis_artifacts_and_errors_stdio',
        'verification_subagent': 'test_mcp_data_dispatch_stdio.py::test_data_synthesis_artifacts_and_errors_stdio',
        'record_step': 'test_mcp_data_dispatch_stdio.py::test_data_synthesis_artifacts_and_errors_stdio',
        'read_session_report': 'test_mcp_data_dispatch_stdio.py::test_data_synthesis_artifacts_and_errors_stdio',
        'write_session_report': 'test_mcp_data_dispatch_stdio.py::test_data_synthesis_artifacts_and_errors_stdio',
    },
    'mammalian': {
        'mammalian_predict': (
            'test_mcp_model_dispatch_stdio.py::test_model_backend_dispatch_success_and_operational_failure_stdio'
        ),
        'mammalian_optimize': (
            'test_mcp_model_dispatch_stdio.py::test_model_backend_dispatch_success_and_operational_failure_stdio'
        ),
        'mammalian_known_cres': (
            'test_mcp_model_dispatch_stdio.py::test_model_backend_dispatch_success_and_operational_failure_stdio'
        ),
        'mammalian_list_celltypes': (
            'test_mcp_model_dispatch_stdio.py::test_model_backend_dispatch_success_and_operational_failure_stdio'
        ),
    },
}


@asynccontextmanager
async def session_for(server):
    async with stdio_client(StdioServerParameters(**get_stdio_mcp_configs()[server])) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            await session.initialize()
            yield session


@pytest.mark.asyncio
@pytest.mark.parametrize('server', sorted(BEHAVIOR_TESTS))
async def test_complete_inventory_and_required_argument_validation_stdio(server):
    async def check():
        async with session_for(server) as session:
            inventory = {tool.name: tool for tool in (await session.list_tools()).tools}
            assert set(inventory) == set(BEHAVIOR_TESTS[server]), (
                f'{server}: update transport coverage when production tools change; '
                f'missing={set(BEHAVIOR_TESTS[server]) - set(inventory)}, '
                f'new={set(inventory) - set(BEHAVIOR_TESTS[server])}'
            )
            for name, item in inventory.items():
                schema = item.model_dump(by_alias=True)['inputSchema']
                assert schema['type'] == 'object'
                assert set(schema.get('required', [])) <= set(schema.get('properties', {}))
                if schema.get('required'):
                    wire = (await session.call_tool(name, {})).model_dump(by_alias=True)
                    assert wire.get('isError') is True, (server, name, wire)
                    assert 'validation' in json.dumps(wire).lower(), (server, name, wire)
    await asyncio.wait_for(check(), timeout=90)


@pytest.mark.asyncio
async def test_qc_real_cpu_implementation_stdio():
    async def check():
        async with session_for('analysis') as session:
            result = (await session.call_tool('compute_qc_score', {
                'sequence': 'ACGT' * 50, 'target_mean': 2.0,
                'background_mean': 0.5, 'target_celltype': 'myotome',
            })).model_dump(by_alias=True)
            assert result.get('isError', False) is False
            report = json.loads(result['content'][0]['text'])
            assert report['target_celltype'] == 'myotome'
            assert report['sequence_length'] == 200
            assert 0 <= report['composite_score'] <= 1
    await asyncio.wait_for(check(), timeout=45)


@pytest.mark.asyncio
async def test_list_models_real_registry_stdio():
    """list_models reads the two registries over the wire. No weights, no network.

    The four built-in entries are asserted by name. The custom count is not:
    a developer may have registered a checkpoint in configs/custom_models.yaml
    or in AGENTICCRE_CUSTOM_MODELS, which the child process inherits.
    """
    async def check():
        async with session_for('prediction') as session:
            result = (await session.call_tool('list_models', {})).model_dump(by_alias=True)
            assert result.get('isError', False) is False, result
            report = json.loads(result['content'][0]['text'])

            assert report['builtin_count'] == 4
            builtin = {
                (row['model'], row['organism'])
                for row in report['models'] if row['builtin']
            }
            assert builtin == {
                ('borzoi', 'human'), ('borzoi', 'mouse'),
                ('catlas', 'human'), ('mpra-gosai', 'human'),
            }
            for row in report['models']:
                if row['builtin']:
                    assert row['source'] == 'huggingface'
                    assert row['repo_id'].startswith('Genentech/')
            assert {'grelu-borzoi', 'grelu-catlas', 'grelu-mpra-gosai'} <= set(
                report['dispatcher_names']
            )
    await asyncio.wait_for(check(), timeout=45)


def test_behavior_manifest_references_existing_tests():
    """Coverage decisions must point to existing test functions; CI also guards their execution."""
    functions = {}
    for server in BEHAVIOR_TESTS.values():
        for reference in server.values():
            filename, function = reference.split("::")
            if filename not in functions:
                module = ast.parse(Path(__file__).with_name(filename).read_text())
                functions[filename] = {
                    node.name for node in module.body
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                }
            assert function.startswith("test_") and function in functions[filename], reference
