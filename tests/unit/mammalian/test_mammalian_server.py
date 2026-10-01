"""Unit tests for the mammalian MCP server."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


@pytest.mark.asyncio
async def test_mammalian_predict_mcp() -> None:
    mock_mod = MagicMock()
    mock_mod.mammalian_predict.return_value = {
        "model": "mpra-gosai",
        "organism": "human",
        "summary": {"mean": 0.5},
    }

    with patch("agenticcre.mcp.mammalian_server._get_mammalian", return_value=mock_mod):
        from agenticcre.mcp.mammalian_server import mammalian_predict_mcp

        result = await mammalian_predict_mcp.handler(
            {"sequence": "A" * 200, "organism": "human", "model": "mpra-gosai"}
        )

    parsed = json.loads(result["content"][0]["text"])
    assert parsed["model"] == "mpra-gosai"
    mock_mod.mammalian_predict.assert_called_once()


@pytest.mark.asyncio
async def test_mammalian_known_cres_mcp() -> None:
    mock_mod = MagicMock()
    mock_mod.mammalian_known_cres.return_value = {
        "gene_symbol": "SOX2",
        "count": 1,
        "records": [{"cre_id": "EH38E1"}],
    }

    with patch("agenticcre.mcp.mammalian_server._get_mammalian", return_value=mock_mod):
        from agenticcre.mcp.mammalian_server import mammalian_known_cres_mcp

        result = await mammalian_known_cres_mcp.handler(
            {"gene_symbol": "SOX2", "species": "human"}
        )

    parsed = json.loads(result["content"][0]["text"])
    assert parsed["count"] == 1
    assert parsed["records"][0]["cre_id"] == "EH38E1"


@pytest.mark.asyncio
async def test_mammalian_list_celltypes_mcp() -> None:
    mock_mod = MagicMock()
    mock_mod.mammalian_list_celltypes.return_value = {
        "source": "census",
        "organism": "human",
        "top_celltypes": [{"cell_type": "cardiomyocyte", "n_cells": 100}],
    }

    with patch("agenticcre.mcp.mammalian_server._get_mammalian", return_value=mock_mod):
        from agenticcre.mcp.mammalian_server import mammalian_list_celltypes_mcp

        result = await mammalian_list_celltypes_mcp.handler(
            {"organism": "human", "model": "census", "contains": "cardio"}
        )

    parsed = json.loads(result["content"][0]["text"])
    assert parsed["source"] == "census"
    assert parsed["top_celltypes"][0]["cell_type"] == "cardiomyocyte"


@pytest.mark.asyncio
async def test_mammalian_optimize_mcp_routes_grelu_to_slurm() -> None:
    args = {
        "target_celltype": "HepG2",
        "organism": "human",
        "model": "mpra-gosai",
        "max_iterations": 5,
        "objective": "log_gap",
        "verbose": False,
    }
    mock_result = {"best_sequence": "A" * 200, "best_score": 1.0, "model": "mpra-gosai"}

    with patch(
        "agenticcre.mcp.mammalian_server.execute_with_slurm",
        new_callable=AsyncMock,
    ) as mock_slurm:
        mock_slurm.return_value = mock_result
        from agenticcre.mcp.mammalian_server import mammalian_optimize_mcp

        result = await mammalian_optimize_mcp.handler(args)

    mock_slurm.assert_called_once()
    tool_name, payload = mock_slurm.call_args.args
    assert tool_name == "grelu_optimize"
    assert payload["target_celltype"] == "HepG2"
    assert payload["organism"] == "human"
    assert payload["model"] == "mpra-gosai"
    assert payload["max_iterations"] == 5
    parsed = json.loads(result["content"][0]["text"])
    assert parsed["best_score"] == 1.0


@pytest.mark.asyncio
async def test_mammalian_optimize_mcp_decima_uses_sdk_error_path() -> None:
    mock_mod = MagicMock()
    mock_mod.normalise_mammalian_organism.return_value = "human"
    mock_mod._normalise_model.return_value = "decima"
    mock_mod.CENSUS_LIST_MODELS = {"census", "atlas"}
    mock_mod.mammalian_optimize.side_effect = NotImplementedError("Decima optimization")

    with patch("agenticcre.mcp.mammalian_server._get_mammalian", return_value=mock_mod):
        from agenticcre.mcp.mammalian_server import mammalian_optimize_mcp

        with pytest.raises(NotImplementedError, match="Decima optimization"):
            await mammalian_optimize_mcp.handler(
                {"target_celltype": "cardiomyocyte", "organism": "human", "model": "decima"}
            )


@pytest.mark.asyncio
async def test_mammalian_optimize_mcp_borzoi_adds_construct_metadata() -> None:
    args = {
        "target_celltype": "cardiomyocyte",
        "organism": "mouse",
        "model": "borzoi",
        "start_sequence": "A" * 524288,
        "max_iterations": 1,
        "verbose": False,
    }
    mock_result = {"best_sequence": "A" * 524288, "best_score": 0.8, "model": "borzoi"}

    with patch(
        "agenticcre.mcp.mammalian_server.execute_with_slurm",
        new_callable=AsyncMock,
    ) as mock_slurm:
        mock_slurm.return_value = mock_result
        from agenticcre.mcp.mammalian_server import mammalian_optimize_mcp

        result = await mammalian_optimize_mcp.handler(args)

    parsed = json.loads(result["content"][0]["text"])
    # mm10 is the mouse default: Borzoi's mouse head was trained on mm10, and
    # Rosa26_mouse carries the canonical published coordinate while the GRCm39
    # entry is a self-declared GTF-derived TSS proxy.
    assert parsed["construct"]["insertion_site"] == "Rosa26_mouse"
    assert parsed["construct"]["insertion_site_species"] == "mouse"
    assert parsed["construct"]["assembly"] == "mm10"


def test_mammalian_server_tool_count() -> None:
    with patch("agenticcre.mcp.mammalian_server.create_sdk_mcp_server") as mock_create:
        mock_create.return_value = MagicMock()
        from agenticcre.mcp.mammalian_server import create_mammalian_server

        create_mammalian_server()
        args = mock_create.call_args
        assert args[0][0] == "mammalian"
        assert len(args[1]["tools"]) == 4


def test_create_all_servers_includes_mammalian() -> None:
    with patch("agenticcre.mcp.create_prediction_server") as mock_pred, \
         patch("agenticcre.mcp.create_optimization_server") as mock_opt, \
         patch("agenticcre.mcp.create_analysis_server") as mock_ana, \
         patch("agenticcre.mcp.create_discovery_server") as mock_disc, \
         patch("agenticcre.mcp.create_synthesis_server") as mock_synth, \
         patch("agenticcre.mcp.create_mammalian_server") as mock_mammalian:

        for mock in (mock_pred, mock_opt, mock_ana, mock_disc, mock_synth, mock_mammalian):
            mock.return_value = MagicMock()

        from agenticcre.mcp import create_all_servers

        servers = create_all_servers()

    assert len(servers) == 6
    assert "mammalian" in servers


def test_stdio_mcp_configs_include_mammalian() -> None:
    from agenticcre.mcp.server_runner import get_stdio_mcp_configs

    cfg = get_stdio_mcp_configs()
    assert "mammalian" in cfg
    assert cfg["mammalian"]["args"][-1] == "mammalian"


@pytest.fixture(autouse=True)
def _direct_prediction_test_router(monkeypatch, tmp_path):
    from agenticcre.mcp import slurm_wrapper
    from agenticcre.sdk.execution import ExecutionMode, ExecutionRouter

    monkeypatch.setattr(slurm_wrapper, "_router", ExecutionRouter(mode=ExecutionMode.DIRECT, output_dir=tmp_path))
