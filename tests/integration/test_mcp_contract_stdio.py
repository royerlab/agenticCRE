"""Production schemas and tools exercised through real stdio tools/call transport."""
import asyncio
from contextlib import asynccontextmanager
import json

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from agenticcre.mcp.server_runner import get_stdio_mcp_configs
from agenticcre.tool_results import tool_call_outcome


@asynccontextmanager
async def session_for(server, env=None):
    config = get_stdio_mcp_configs()[server]
    if env:
        config['env'].update(env)
    async with stdio_client(StdioServerParameters(**config)) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            await session.initialize()
            yield session


def payload(result, error=False):
    wire = result.model_dump(by_alias=True)
    assert wire.get('isError', False) is error, wire
    assert tool_call_outcome({'tool_output': wire}) == ('failure' if error else 'success')
    return json.loads(result.content[0].text)


@pytest.mark.asyncio
async def test_literature_real_implementation_stdio():
    async def check():
        async with session_for('analysis') as session:
            inventory = {item.name: item for item in (await session.list_tools()).tools}
            schema = inventory['compare_to_literature'].model_dump(by_alias=True)['inputSchema']
            assert {'tf_list','target_celltype'} == set(schema['required'])
            assert 'species' in schema['properties']
            result = payload(await session.call_tool('compare_to_literature', {
                'tf_list': ['MYOD1','MYOG','UNRELATED_TF'], 'target_celltype': 'myotome', 'species': 'zebrafish',
            }))
            assert result['n_comparisons'] == 3
            assert [x['is_known_marker'] for x in result['comparisons']] == [True,True,False]
            empty = payload(await session.call_tool('compare_to_literature', {'tf_list': [],'target_celltype':'myotome'}))
            assert empty['comparisons'] == [] and empty['n_comparisons'] == 0
            # This cell type is zebrafish-specific: choosing another species
            # must reach the actual marker lookup and retain its original error.
            from agenticcre.sdk.tools.motif_validate_tools import compare_to_literature
            expected = compare_to_literature('MYOD1','myotome','unsupported_species')
            wrong_species = payload(await session.call_tool('compare_to_literature', {
                'tf_list':['MYOD1'],'target_celltype':'myotome','species':'unsupported_species',
            }), error=True)
            assert wrong_species['comparisons'] == [expected]
            assert wrong_species['error'] == expected['error']
            for args in ({'tf_list':'MYOD1','target_celltype':'myotome'},
                         {'tf_list':['MYOD1']}, {'tf_list':[3],'target_celltype':'myotome'},
                         {'tf_list':['MYOD1'],'target_celltype':'myotome','unexpected':True}):
                wire = (await session.call_tool('compare_to_literature', args)).model_dump(by_alias=True)
                assert wire['isError'] is True
                assert 'validation' in wire['content'][0]['text'].lower()
            missing = payload(await session.call_tool('summarize_motif_hits', {'motifs':[]}), error=True)
            assert missing['error'] == 'No motifs to summarize'
            summary = payload(await session.call_tool('summarize_motif_hits', {'motifs':[{'tf_name':'MYOD1','tf_family':'bHLH'}]}))
            assert summary['n_motifs'] == 1
    await asyncio.wait_for(check(), timeout=45)


@pytest.mark.asyncio
async def test_atlas_download_and_registry_stdio(tmp_path):
    # Deterministic real atlas implementation: no download or data/network access.
    local = tmp_path/'atlas.h5ad'
    local.write_text('synthetic availability sentinel')
    registry = tmp_path/'registry.json'
    registry.write_text(json.dumps({'test_species': {'test_atlas': {
        'name':'Fixture atlas','url':'https://example.invalid/atlas',
        'modalities':['RNA'],'local_paths':{'RNA':str(local)},
    }}, '_metadata': {'version':'test'}}))
    async def check():
        async with session_for('discovery', {'ATLAS_REGISTRY_PATH':str(registry)}) as session:
            inventory = {item.name: item for item in (await session.list_tools()).tools}
            schema = inventory['atlas_download'].model_dump(by_alias=True)['inputSchema']
            assert schema['required'] == ['atlas_id']
            assert {'atlas_id','output_dir','species','modality','force'} == set(schema['properties'])
            args = {'atlas_id':'test_atlas','species':'test_species','modality':'RNA','output_dir':str(tmp_path/'target')}
            info = payload(await session.call_tool('atlas_info', {
                'atlas_id':'test_atlas','species':'test_species',
            }))
            assert info['id'] == 'test_atlas' and info['has_local_data'] is True
            assert info['local_data']['RNA']['path'] == str(local)
            checked = payload(await session.call_tool('atlas_check_local', {
                'atlas_id':'test_atlas','species':'test_species','modality':'RNA',
            }))
            assert checked['ready_to_use'] is True and checked['path'] == str(local)
            unconfigured = payload(await session.call_tool('atlas_check_local', {
                'atlas_id':'test_atlas','species':'test_species','modality':'ATAC',
            }),error=True)
            assert "Modality 'ATAC' not configured" in unconfigured['error']
            available = payload(await session.call_tool('atlas_download', args))
            assert available['status'] == 'already_available' and available['path'] == str(local)
            manual = payload(await session.call_tool('atlas_download', {**args,'force':True}))
            assert manual['status'] == 'download_required'
            assert str(tmp_path/'target') in manual['instructions'][2]
            assert 'not implemented' in manual['note']
            assert not (tmp_path/'target').exists()
            missing = payload(await session.call_tool('atlas_download', {**args,'atlas_id':'missing'}),error=True)
            assert "Atlas 'missing' not found" in missing['error']
            invalid = (await session.call_tool('atlas_download',{'atlas_name':'test_atlas'})).model_dump(by_alias=True)
            assert invalid['isError'] is True
            assert 'validation' in invalid['content'][0]['text'].lower()
        # Explicitly use the committed registry, rather than builtin fallback.
        from agenticcre.sdk.tools.atlas_tools import DEFAULT_REGISTRY_PATH
        async with session_for('discovery', {'ATLAS_REGISTRY_PATH':DEFAULT_REGISTRY_PATH}) as session:
            species = payload(await session.call_tool('list_available_species',{}))
            assert species['n_species'] == 3
            assert {x['species'] for x in species['species']} == {'zebrafish','human','mouse'}
            for stage,atlas_id in [('19hpf','zebrahub'),(' 24-34','daniocell')]:
                found = payload(await session.call_tool('atlas_search',{'species':'zebrafish','timepoint':stage}))
                assert atlas_id in [x['id'] for x in found['atlases']]
            invalid = payload(await session.call_tool('atlas_search', {'query': 'Zebrahub'}), error=True)
            assert 'query' in invalid['error']
            assert set(invalid['accepted_arguments']) == {'species', 'timepoint', 'modality'}
            empty = payload(await session.call_tool('atlas_search',{'species':'zebrafish','timepoint':'absent-stage'}))
            assert empty['atlases'] == []
    await asyncio.wait_for(check(), timeout=45)


@pytest.mark.asyncio
@pytest.mark.parametrize('server,tool,args,error_text',[
    ('optimization','decima_optimize_seeds_wait',{'run_id':'missing-run'},'Unknown run_id'),
    ('synthesis','verification_subagent',{'session_dir':'/definitely/nonexistent/audit-session'},'session_dir does not exist'),
])
async def test_operational_failures_survive_stdio(server,tool,args,error_text):
    async def check():
        async with session_for(server) as session:
            result = payload(await session.call_tool(tool,args),error=True)
            assert error_text in result['error']
    await asyncio.wait_for(check(), timeout=45)


@pytest.mark.asyncio
async def test_factory_structured_and_informational_results_stdio():
    """Exercise SDK's actual low-level adapter with envelope shapes production uses."""
    server_code = '''
import asyncio, json
from claude_agent_sdk import tool
from mcp.server.stdio import stdio_server
from agenticcre.mcp.server_factory import create_sdk_mcp_server
@tool('probe', 'Offline result transport probe', {
    'type':'object','properties':{'mode':{'type':'string'}},'required':['mode'],
})
async def probe(args):
    mode = args['mode']
    if mode == 'explicit':
        return {'content':[{'type':'text','text':'Permission denied: choose another directory'}], 'isError':True}
    if mode == 'structured':
        return {'content':[], 'structuredContent':{'error':'Required report is missing'}, '_meta':{'audit':'retained'}}
    if mode == 'mixed':
        return {'content':[{'type':'text','text':'Context retained'}, {'type':'text','text':json.dumps({'error':'Unknown run; submit first'})}]}
    if mode == 'raise':
        raise ValueError('Invalid input: choose an existing atlas')
    if mode == 'resource':
        return {'content':[{'type':'resource','resource':{'uri':'file:///synthetic/report.txt','mimeType':'text/plain','text':'Scientific summary'}}]}
    data = {'empty': {'motifs':[], 'n_motifs':0},
            'nested': {'status':'completed', 'seeds':[{'error':'one seed failed'}]},
            'notice': {'available':False,'status':'download_required','note':'Manual download needed'}}[mode]
    return {'content':[{'type':'text','text':json.dumps(data)}]}
server = create_sdk_mcp_server('probe-server',tools=[probe])['instance']
async def main():
    async with stdio_server() as (reader,writer):
        await server.run(reader,writer,server.create_initialization_options())
asyncio.run(main())
'''
    async def check():
        config = get_stdio_mcp_configs()['analysis']
        config['args'] = ['-c', server_code]
        async with stdio_client(StdioServerParameters(**config)) as (reader,writer):
            async with ClientSession(reader,writer) as session:
                await session.initialize()
                for mode,text in [('explicit','Permission denied: choose another directory'),
                                  ('structured','Required report is missing'),
                                  ('mixed','Unknown run; submit first'),
                                  ('raise','Invalid input: choose an existing atlas')]:
                    result = await session.call_tool('probe',{'mode':mode})
                    wire = result.model_dump(by_alias=True)
                    assert wire['isError'] is True
                    assert text in json.dumps(wire)
                    if mode == 'structured':
                        assert wire['structuredContent'] == {'error':'Required report is missing'}
                        assert wire['_meta'] == {'audit':'retained'}
                    if mode == 'mixed':
                        assert wire['content'][0]['text'] == 'Context retained'
                for mode in ['empty','nested','notice','resource']:
                    wire = (await session.call_tool('probe',{'mode':mode})).model_dump(by_alias=True)
                    assert wire.get('isError',False) is False
                    if mode == 'resource':
                        assert wire['content'][0]['resource']['text'] == 'Scientific summary'
                unknown = (await session.call_tool('absent',{})).model_dump(by_alias=True)
                assert unknown['isError'] is True
                assert "Tool 'absent' not found" in unknown['content'][0]['text']
    await asyncio.wait_for(check(),timeout=30)


@pytest.mark.asyncio
async def test_ranking_invalid_candidates_and_json_string_nan_stdio():
    """Real public MCP tools must not promote failed rows or JSON-string NaN."""
    async def check():
        async with session_for('optimization') as session:
            failed = {'gene':'failed','final_score':99,'error':'optimizer failed'}
            good = {'gene':'good','final_score':0}
            ranked = await session.call_tool('rank_candidates', {'candidates':[failed,good]})
            assert ranked.model_dump(by_alias=True)['isError'] and 'candidate[0]' in ranked.content[0].text
            compared = payload(await session.call_tool('compare_candidates', {
                'candidates':[failed,good,{'gene':'missing'}],
            }))
            assert compared['best_gene'] == 'good' and compared['best_score'] == 0
            assert compared['n_excluded'] == 2
            missing = payload(await session.call_tool('compare_candidates', {
                'candidates':[{'gene':'missing'}],
            }), error=True)
            assert 'No valid completed candidates' in missing['error']
        async with session_for('analysis') as session:
            invalid = await session.call_tool('pareto_rank', {'population':[
                {'seq_id':'invalid','target_mean':'NaN','background_mean':0.1},
            ]})
            assert invalid.model_dump(by_alias=True)['isError'] and 'target_mean' in invalid.content[0].text
            good = payload(await session.call_tool('pareto_rank', {'population':[
                {'seq_id':'zero','target_mean':0,'background_mean':0},
            ], 'target_floor':0}))
            assert good['picks']['max_activity'] == 'zero'
            assert good['ranked'][0]['log_gap'] == 0
    await asyncio.wait_for(check(), timeout=90)


@pytest.mark.asyncio
async def test_atac_h5ad_without_bed_is_real_backend_failure_stdio(tmp_path):
    # Exercise the production SDK implementation, not a backend fixture.
    # Presence of an H5AD used to reach random simulated peaks without a BED.
    h5ad = tmp_path / 'atac.h5ad'
    h5ad.touch()
    env = {
        'AGENTICCRE_DATA_DIR': str(tmp_path / 'empty-cache'),
        'AGENTICCRE_REPO_ROOT': str(tmp_path / 'empty-repo'),
        'AGENTICCRE_PATHS_FILE': str(tmp_path / 'missing-config.yaml'),
        'AGENTICCRE_ZEBRAHUB_ATAC': str(h5ad),
        'AGENTICCRE_ATAC_PEAKS_BED': str(tmp_path / 'missing.bed'),
        'AGENTICCRE_ATAC_BAM_DIR': str(tmp_path / 'missing-bams'),
    }
    async def check():
        async with session_for('discovery', env) as session:
            availability = payload(await session.call_tool('atac_check_availability', {
                'atlas_id': 'zebrahub', 'timepoint': '15somites',
            }))
            assert availability['available'] is True
            assert availability['peak_query_available'] is False
            result = payload(await session.call_tool('atac_peaks_near_tss', {
                'genes': ['myod1'], 'atlas_id': 'zebrahub', 'timepoint': '15somites',
            }), error=True)
            assert 'require a BED file' in result['error']
            assert result['peaks'] == []
    await asyncio.wait_for(check(), timeout=30)
