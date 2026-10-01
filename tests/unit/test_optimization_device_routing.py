"""gReLU device selection is preserved by native and model-agnostic tools."""
from unittest.mock import AsyncMock
import pytest
from agenticcre.mcp import optimization_server as server


@pytest.mark.asyncio
async def test_explicit_grelu_device_forwarded_by_both_optimization_entrypoints(monkeypatch):
    execute = AsyncMock(return_value={"best_sequence": "ACGT", "best_score": 1.0})
    monkeypatch.setattr(server, 'execute_with_slurm', execute)
    for tool, model in [(server.grelu_optimize_mcp, 'mpra-gosai'), (server.optimize_sequence_mcp, 'grelu-mpra-gosai')]:
        assert 'device' in tool.input_schema['properties']
        await tool.handler({'target_celltype': 'HepG2', 'model': model, 'device': 'cpu'})
        assert execute.call_args.args[1]['device'] == 'cpu'
    await server.optimize_sequence_mcp.handler({'target_celltype': 'myotome', 'model': 'decima', 'device': 'cpu'})
    assert 'device' not in execute.call_args.args[1]


