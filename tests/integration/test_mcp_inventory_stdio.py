"""Inventory-linked MCP transport coverage without external scientific assets."""

import asyncio
from contextlib import asynccontextmanager
import json

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from agenticcre.mcp.server_runner import get_stdio_mcp_configs


# Every production tool is accounted for. Entries either name a behavioral
# stdio test or the missing asset/service that limits deeper transport coverage.
# Required-argument validation is exercised over real stdio for every schema.
COVERAGE_REASONS = {
    'prediction': {
        'decima_predict': 'Decima checkpoint/GPU',
        'decima_filter_tasks': 'Decima task metadata',
        'decima_list_celltypes': 'Decima task metadata',
        'grelu_predict': 'gReLU model weights',
        'grelu_list_celltypes': 'gReLU model task metadata',
        'predict_activity': 'selected model weights',
        'filter_celltypes': 'selected model task metadata',
        'list_celltypes': 'selected model task metadata',
    },
    'optimization': {
        'decima_optimize': 'Decima checkpoint/GPU',
        'decima_optimize_seeds_wait': 'live scheduler run',
        'decima_optimize_seeds': 'Decima checkpoint or scheduler',
        'similarity_optimize': 'Decima checkpoint/GPU',
        'get_similarity_weights': 'model and sequence configuration',
        'multi_init_optimize': 'Decima checkpoint/GPU',
        'compare_candidates': 'covered by real CPU stdio test',
        'rank_candidates': 'covered by real CPU stdio test',
        'grelu_optimize': 'gReLU model weights',
        'ledidi_edit': 'Ledidi and model weights',
        'ledidi_optimize': 'Ledidi and model weights',
        'ledidi_compare_to_ism': 'model weights',
        'optimize_sequence': 'selected model weights',
    },
    'analysis': {
        'jaspar_scan': 'JASPAR motif database',
        'get_jaspar_motif_info': 'JASPAR motif database',
        'summarize_motif_hits': 'covered by behavioral stdio test',
        'tfmodisco_discover': 'TF-MoDISco inputs',
        'interpret_tfmodisco_results': 'TF-MoDISco result fixture',
        'validate_motifs': 'motif database',
        'get_known_markers': 'covered by real CPU stdio test',
        'compare_to_literature': 'covered by behavioral stdio test',
        'polygraph_score': 'Polygraph model weights',
        'compare_naturalness': 'Polygraph model weights',
        'quick_ood_score': 'Polygraph model weights',
        'batch_ood_analysis': 'Polygraph model weights',
        'compute_qc_score': 'covered by behavioral stdio test',
        'fimo_scan': 'FIMO binary and motif database',
        'classify_tfs': 'motif classification reference',
        'score_motif_windows': 'motif scan inputs',
        'pareto_rank': 'covered by real CPU stdio test',
    },
    'discovery': {
        'atlas_search': 'covered by behavioral stdio test',
        'atlas_info': 'covered by behavioral stdio test',
        'atlas_check_local': 'covered by behavioral stdio test',
        'atlas_download': 'covered by behavioral stdio test',
        'list_available_species': 'covered by behavioral stdio test',
        'atac_check_availability': 'ATAC atlas asset',
        'atac_peaks_near_tss': 'ATAC atlas asset',
        'refine_promoter_boundaries': 'ATAC atlas asset',
        'de_analysis': 'expression atlas asset',
        'list_available_celltypes': 'expression atlas asset',
        'extract_promoters': 'reference genome asset',
        'extract_genomic_sequences': 'reference genome asset',
        'get_tss_coordinates': 'genome annotation asset',
        'census_browse': 'Census network dataset',
        'census_validate_expression': 'Census network dataset',
        'census_de_genes': 'Census network dataset',
        'peaks_from_de_genes': 'reference genome and DE/ATAC assets',
    },
    'synthesis': {
        'report_subagent': 'session artifact fixture',
        'verification_subagent': 'covered by operational failure stdio test',
        'record_step': 'session artifact fixture',
        'read_session_report': 'covered by scoped report stdio test',
        'write_session_report': 'covered by scoped report stdio test',
    },
    'mammalian': {
        'mammalian_predict': 'Borzoi/ATAC-CATlas/MPRA model weights',
        'mammalian_optimize': 'Borzoi/ATAC-CATlas/MPRA model weights',
        'mammalian_known_cres': 'ENCODE/NCBI network service',
        'mammalian_list_celltypes': 'Census network dataset or model weights',
    },
}


@asynccontextmanager
async def session_for(server):
    async with stdio_client(StdioServerParameters(**get_stdio_mcp_configs()[server])) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            await session.initialize()
            yield session


@pytest.mark.asyncio
@pytest.mark.parametrize('server', sorted(COVERAGE_REASONS))
async def test_complete_inventory_and_required_argument_validation_stdio(server):
    async def check():
        async with session_for(server) as session:
            inventory = {tool.name: tool for tool in (await session.list_tools()).tools}
            assert set(inventory) == set(COVERAGE_REASONS[server]), (
                f'{server}: update transport coverage when production tools change; '
                f'missing={set(COVERAGE_REASONS[server]) - set(inventory)}, '
                f'new={set(inventory) - set(COVERAGE_REASONS[server])}'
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
