"""Offline round trip through the real synthesis MCP subprocess."""
import asyncio
import json

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from agenticcre.agent import AgenticCREAgent


@pytest.mark.asyncio
async def test_scoped_report_stdio_round_trip(tmp_path, monkeypatch):
    monkeypatch.setattr("agenticcre.agent.tempfile.tempdir", str(tmp_path))
    agent = AgenticCREAgent(verbose=False, enable_sdk_hooks=False)
    config = agent._build_options("Report test").mcp_servers["synthesis"]

    async def smoke():
        async with stdio_client(StdioServerParameters(**config)) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                inventory = await session.list_tools()
                names = {tool.name for tool in inventory.tools}
                assert {"read_session_report", "write_session_report"} <= names
                payload = {"model_used": "decima", "objective_function": "log_gap"}
                written = await session.call_tool("write_session_report", {
                    "report_name": "ml_prediction_report.json", "report": payload,
                })
                # Inspect MCP wire aliases, independent of Python attribute
                # naming in the installed MCP SDK version.
                assert written.model_dump(by_alias=True).get("isError", False) is False
                assert json.loads(written.content[0].text)["status"] == "written"
                received = await session.call_tool("read_session_report", {
                    "report_name": "ml_prediction_report.json",
                })
                assert received.model_dump(by_alias=True).get("isError", False) is False
                assert json.loads(received.content[0].text)["report"] == payload
                rejected = await session.call_tool("write_session_report", {
                    "report_name": "../escape.json", "report": {},
                })
                assert rejected.model_dump(by_alias=True)["isError"] is True
                assert not (agent._session_dir().parent / "escape.json").exists()

    await asyncio.wait_for(smoke(), timeout=30)
