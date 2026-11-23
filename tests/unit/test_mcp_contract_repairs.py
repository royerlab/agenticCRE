"""Offline contracts for atlas/literature discovery and operational MCP results."""
from copy import deepcopy
import json

import pytest

from agenticcre.mcp.server_factory import normalize_tool_result
from agenticcre.sdk.tools import atlas_tools


@pytest.mark.parametrize('payload,failed', [
    ({'error': 'Unknown run_id: actionable next step'}, True),
    ({'status': 'failed', 'message': 'worker stopped'}, True),
    ({'status': 'cancelled'}, True),
    ({'atlases': [], 'n_atlases': 0}, False),
    ({'motifs': [], 'n_motifs': 0}, False),
    ({'error': None}, False),
    ({'error': 0.12}, False),
    ({'status': 'download_required'}, False),
    ({'available': False, 'warning': 'manual acquisition required'}, False),
    ({'status': 'completed', 'seeds': [{'error': 'one failed'}]}, False),
    ({'report': {'error': 'reported finding'}}, False),
])
def test_error_normalization_preserves_payload(payload, failed):
    envelope = {'content': [{'type': 'text', 'text': json.dumps(payload)}]}
    before = deepcopy(envelope)
    result = normalize_tool_result(envelope).model_dump(by_alias=True)
    assert result['isError'] is failed
    assert json.loads(result['content'][0]['text']) == payload
    assert envelope == before


def test_preserve_explicit_error_structured_content_and_resource_metadata():
    envelope = {'isError': True, 'content': [{'type': 'text', 'text': 'Permission denied: choose a session path'}],
                'structuredContent': {'why': 'out of workspace'}, '_meta': {'audit': 'kept'}}
    result = normalize_tool_result(envelope).model_dump(by_alias=True)
    assert result['isError'] is True
    assert result['content'][0]['text'] == envelope['content'][0]['text']
    assert result['structuredContent'] == envelope['structuredContent']
    assert result['_meta'] == envelope['_meta']
    structured = normalize_tool_result({'content': [], 'structuredContent': {'error': 'missing input'}})
    assert structured.model_dump(by_alias=True)['isError'] is True


def test_committed_registry_and_fallback_resolve_same_model_axes(monkeypatch):
    monkeypatch.delenv('ATLAS_REGISTRY_PATH', raising=False)
    default = atlas_tools._load_registry()
    # Ask for the built-in registry directly. Routing through a missing path no
    # longer reaches it: an explicitly chosen path that does not exist raises,
    # so a wrong $ATLAS_REGISTRY_PATH cannot serve different citations in
    # silence (issue #450).
    fallback = atlas_tools._validate_registry(atlas_tools._get_builtin_registry())
    for atlas_id in ('zebrahub', 'daniocell'):
        actual = default['zebrafish'][atlas_id]
        builtin = fallback['zebrafish'][atlas_id]
        for field in ('timepoints', 'model_stage_axis', 'source_stage_axis', 'timepoint_axis'):
            assert actual[field] == builtin[field]
        assert actual['timepoints'] == actual['model_stage_axis']['values']
        assert actual['timepoint_axis'] == 'model_heads'
        assert actual['source_stage_axis']['values'] is None
        assert actual['source_stage_axis']['status'] == 'not_validated'
        assert actual['model_stage_axis']['provenance']['source']
    assert default['zebrafish']['daniocell']['model_stage_axis']['column'] == 'stage.group'
    assert default['zebrafish']['daniocell']['model_stage_axis']['task_schema'] == 'V3'
    assert default['zebrafish']['zebrahub']['model_stage_axis']['task_schema'] == 'V2'
    assert ' 24-34' in default['zebrafish']['daniocell']['timepoints']
    assert '24-34' not in default['zebrafish']['daniocell']['timepoints']
    assert '18hpf' not in default['zebrafish']['zebrahub']['timepoints']


@pytest.mark.parametrize('stage,atlas_id', [('19hpf','zebrahub'), ('12hpf','zebrahub'),
                                          ('2dpf','zebrahub'), (' 24-34','daniocell')])
def test_default_discovery_uses_validated_stages(monkeypatch, stage, atlas_id):
    monkeypatch.delenv('ATLAS_REGISTRY_PATH', raising=False)
    found = {entry['id']: entry for entry in atlas_tools.atlas_search('zebrafish', stage)['atlases']}
    assert atlas_id in found
    assert found[atlas_id]['timepoint_axis'] == 'model_heads'
    assert found[atlas_id]['model_stage_axis']['provenance']


def test_committed_species_and_lookup_errors_exclude_metadata(monkeypatch):
    monkeypatch.delenv('ATLAS_REGISTRY_PATH', raising=False)
    result = atlas_tools.list_available_species()
    assert result['n_species'] == 3
    assert {entry['species']: entry['n_atlases'] for entry in result['species']} == {
        'zebrafish': 4, 'human': 2, 'mouse': 2,
    }
    assert set(atlas_tools.atlas_search('absent')['available_species']) == {'zebrafish','human','mouse'}
    assert set(atlas_tools.atlas_info('any','_metadata')['available_species']) == {'zebrafish','human','mouse'}


@pytest.mark.parametrize('registry,message', [
    ([], 'must be an object'),
    ({'_metadata': 'bad'}, '_metadata must be an object'),
    ({'zebrafish': 'bad'}, "species 'zebrafish'"),
    ({'_unexpected': {}}, "species '_unexpected'"),
    ({'zebrafish': {'broken': 'bad'}}, 'zebrafish/broken'),
    ({'zebrafish': {'broken': {'name': 'X', 'timepoints': '18hpf'}}}, 'timepoints'),
    ({'zebrafish': {'broken': {'name': 'X', 'local_paths': {'RNA': None}}}}, 'local_paths'),
    ({'zebrafish': {'broken': {'name': 'X', 'stage_vocabulary': 'unknown'}}}, 'Unknown model stage'),
    ({'zebrafish': {'broken': {'name': 'X', 'stage_vocabulary': 'zebrahub-decima-v2', 'timepoints': ['18hpf']}}}, 'conflicts'),
])
def test_registry_rejects_malformed_records_with_context(tmp_path, registry, message):
    path = tmp_path/'registry.json'
    path.write_text(json.dumps(registry))
    with pytest.raises(ValueError, match=message):
        atlas_tools._load_registry(str(path))


@pytest.mark.asyncio
async def test_literature_does_not_mutate_arguments():
    from agenticcre.mcp.analysis_server import compare_to_literature_mcp
    args = {'tf_list': ['MYOD1','MYOG'], 'target_celltype': 'myotome', 'species': 'zebrafish'}
    before = deepcopy(args)
    result = json.loads((await compare_to_literature_mcp.handler(args))['content'][0]['text'])
    assert args == before
    assert [entry['tf_name'] for entry in result['comparisons']] == args['tf_list']
    assert all(entry['is_known_marker'] for entry in result['comparisons'])


@pytest.mark.asyncio
async def test_factory_protects_caller_arguments_and_inventory():
    from claude_agent_sdk import tool
    from mcp.types import CallToolRequest, CallToolRequestParams
    from agenticcre.mcp.server_factory import create_sdk_mcp_server

    @tool('mutating', 'Test legacy mutation isolation', {
        'type': 'object', 'properties': {'nested': {'type':'array'}}, 'required': ['nested'],
    })
    async def mutating(args):
        args['nested'].append('changed')
        args.pop('nested')
        return {'content': [{'type':'text', 'text':'{"status":"completed"}'}]}

    server = create_sdk_mcp_server('test', tools=[mutating])['instance']
    request = CallToolRequest(params=CallToolRequestParams(name='mutating', arguments={'nested':['original']}))
    before = deepcopy(request.params.arguments)
    if hasattr(server, 'request_handlers'):
        response = await server.request_handlers[CallToolRequest](request)
    else:
        response = await server.get_request_handler('tools/call').handler(None, request.params)
    assert response.model_dump(by_alias=True)['isError'] is False
    assert request.params.arguments == before


@pytest.mark.asyncio
async def test_factory_advertises_configured_result_size_metadata(monkeypatch):
    from claude_agent_sdk import tool
    from mcp.types import ListToolsRequest, PaginatedRequestParams
    from agenticcre.mcp.server_factory import create_sdk_mcp_server

    @tool("metadata", "Metadata preservation", {"type": "object", "properties": {}})
    async def metadata_tool(args):
        return {"content": [{"type": "text", "text": "ok"}]}

    metadata_tool.meta = {"existing-key": "preserved"}
    monkeypatch.setenv("AGENTICCRE_MCP_MAX_RESULT_SIZE_CHARS", "200000")
    server = create_sdk_mcp_server("metadata-test", tools=[metadata_tool])["instance"]
    if hasattr(server, "request_handlers"):
        response = await server.request_handlers[ListToolsRequest](ListToolsRequest(method="tools/list"))
        listed = response.root
    else:
        listed = await server.get_request_handler("tools/list").handler(None, PaginatedRequestParams())
    wire = next(item.model_dump(by_alias=True) for item in listed.tools if item.name == "metadata")
    assert wire["_meta"] == {
        "existing-key": "preserved",
        "anthropic/maxResultSizeChars": 200000,
    }
    assert metadata_tool.meta == {"existing-key": "preserved"}


@pytest.mark.asyncio
async def test_factory_leaves_result_metadata_unchanged_by_default(monkeypatch):
    from claude_agent_sdk import tool
    from mcp.types import ListToolsRequest, PaginatedRequestParams
    from agenticcre.mcp.server_factory import create_sdk_mcp_server

    @tool("default-metadata", "Default metadata", {"type": "object", "properties": {}})
    async def metadata_tool(args):
        return {"content": [{"type": "text", "text": "ok"}]}

    metadata_tool.meta = {"existing-key": "preserved"}
    monkeypatch.delenv("AGENTICCRE_MCP_MAX_RESULT_SIZE_CHARS", raising=False)
    server = create_sdk_mcp_server("metadata-default-test", tools=[metadata_tool])["instance"]
    if hasattr(server, "request_handlers"):
        response = await server.request_handlers[ListToolsRequest](ListToolsRequest(method="tools/list"))
        listed = response.root
    else:
        listed = await server.get_request_handler("tools/list").handler(None, PaginatedRequestParams())
    wire = next(item.model_dump(by_alias=True) for item in listed.tools if item.name == "default-metadata")
    # Default behavior follows the installed SDK, including versions that
    # already preserve definition metadata on the wire.
    from claude_agent_sdk import create_sdk_mcp_server as sdk_server
    baseline = sdk_server("metadata-default-baseline", tools=[metadata_tool])["instance"]
    if hasattr(baseline, "request_handlers"):
        baseline_response = await baseline.request_handlers[ListToolsRequest](ListToolsRequest(method="tools/list"))
        baseline_listed = baseline_response.root
    else:
        baseline_listed = await baseline.get_request_handler("tools/list").handler(None, PaginatedRequestParams())
    baseline_wire = next(item.model_dump(by_alias=True) for item in baseline_listed.tools if item.name == "default-metadata")
    assert wire["_meta"] == baseline_wire["_meta"]
    assert metadata_tool.meta == {"existing-key": "preserved"}


@pytest.mark.parametrize("value", ["0", "-1", "not-an-integer", "500001"])
def test_factory_rejects_invalid_result_size_metadata_cap(monkeypatch, value):
    from agenticcre.mcp.server_factory import create_sdk_mcp_server
    from claude_agent_sdk import tool

    @tool("invalid-limit", "Invalid limit", {"type": "object", "properties": {}})
    async def no_op(args):
        return {"content": []}

    monkeypatch.setenv("AGENTICCRE_MCP_MAX_RESULT_SIZE_CHARS", value)
    with pytest.raises(ValueError, match="AGENTICCRE_MCP_MAX_RESULT_SIZE_CHARS"):
        create_sdk_mcp_server("invalid-limit-test", tools=[no_op])


@pytest.mark.asyncio
async def test_result_size_metadata_public_handler_registration_preserves_wire_metadata():
    """Exercise the MCP 2.x registration interface without replacing installed MCP."""
    from types import SimpleNamespace
    from mcp.types import ListToolsResult, PaginatedRequestParams, Tool
    from agenticcre.mcp.server_factory import _decorate_wire_tools

    original_tool = Tool.model_validate({
        "name": "public-tool", "inputSchema": {"type": "object"},
        "_meta": {"wire-key": "preserved", "shared-key": "wire-value"},
    })
    calls = []

    async def original_handler(ctx, params):
        calls.append((ctx, params))
        return ListToolsResult(tools=[original_tool])

    class PublicServer:
        def __init__(self):
            self.handlers = {"tools/list": SimpleNamespace(handler=original_handler)}
            self.registered_params = None

        def get_request_handler(self, method):
            return self.handlers[method]

        def add_request_handler(self, method, params_type, handler):
            self.registered_params = params_type
            self.handlers[method] = SimpleNamespace(handler=handler)

    source = SimpleNamespace(name="public-tool", meta={
        "source-key": "preserved", "shared-key": "source-value",
    })
    server = PublicServer()
    _decorate_wire_tools(server, 200000, [source])
    params = PaginatedRequestParams()
    response = await server.get_request_handler("tools/list").handler("context", params)
    assert server.registered_params is PaginatedRequestParams
    assert calls == [("context", params)]
    assert response.tools[0].model_dump(by_alias=True)["_meta"] == {
        "source-key": "preserved", "shared-key": "wire-value",
        "wire-key": "preserved", "anthropic/maxResultSizeChars": 200000,
    }
    assert original_tool.meta == {"wire-key": "preserved", "shared-key": "wire-value"}
    assert source.meta == {"source-key": "preserved", "shared-key": "source-value"}
