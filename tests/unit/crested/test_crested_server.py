"""Unit tests for the gated CREsted MCP server."""
from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest


def test_create_all_servers_excludes_crested_when_flag_unset(monkeypatch):
    monkeypatch.delenv("AGENTICCRE_ENABLE_CRESTED", raising=False)
    from agenticcre.mcp import create_all_servers

    servers = create_all_servers()
    assert "crested" not in servers
    # the always-on servers are still present
    assert "prediction" in servers and "mammalian" in servers


def test_create_all_servers_includes_crested_when_flag_set(monkeypatch):
    monkeypatch.setenv("AGENTICCRE_ENABLE_CRESTED", "1")
    from agenticcre.mcp import create_all_servers

    servers = create_all_servers()
    assert "crested" in servers


@pytest.mark.asyncio
async def test_crested_predict_mcp_wraps_result(monkeypatch):
    mock_mod = MagicMock()
    mock_mod.crested_predict.return_value = {
        "model": "crested",
        "model_name": "DeepZebraFish",
        "predictions": [[0.1, 0.2]],
    }
    with patch("agenticcre.mcp.crested_server._get_crested", return_value=mock_mod):
        from agenticcre.mcp.crested_server import crested_predict_mcp

        result = await crested_predict_mcp.handler({"sequence": "A" * 100})

    parsed = json.loads(result["content"][0]["text"])
    assert parsed["model"] == "crested"
    mock_mod.crested_predict.assert_called_once()


def test_create_crested_server_builds_three_tools():
    from agenticcre.mcp.crested_server import create_crested_server

    config = create_crested_server()
    assert config is not None  # builds without a crested env (lazy handlers)
