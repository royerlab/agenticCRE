"""Operational failure classification for MCP and SDK result envelopes."""
import json

import pytest

from agenticcre.tool_results import tool_call_error, tool_call_outcome


def call(payload, **flags):
    return {"tool_output": {"content": [{"type": "text", "text": json.dumps(payload)}]}, **flags}


@pytest.mark.parametrize("value", [0.03, 0, "", "   ", None, False])
def test_data_scientific_and_blank_error_values_are_success(value):
    wrapped = call({"status": "completed", "error": value, "scores": [1.0]})
    assert tool_call_error(wrapped) is None
    assert tool_call_outcome(wrapped) == "success"


@pytest.mark.parametrize("payload,message", [
    ({"error": "reference unavailable"}, "reference unavailable"),
    ({"status": "error", "message": "backend unavailable"}, "backend unavailable"),
    ({"status": "failed"}, "failed"),
    ({"status": "cancelled"}, "cancelled"),
])
def test_data_operational_payload_failure_retains_diagnostic(payload, message):
    wrapped = call(payload)
    assert tool_call_error(wrapped) == message
    assert tool_call_outcome(wrapped) == "failure"


@pytest.mark.parametrize("flag", [
    {"is_error": True}, {"success": False},
])
def test_data_sdk_failure_flags_remain_authoritative(flag):
    wrapped = call({"error": 0.03}, **flag)
    assert tool_call_error(wrapped)
    assert tool_call_outcome(wrapped) == "failure"


def test_data_mcp_is_error_flag_remains_authoritative():
    wrapped = call({"error": 0.03})
    wrapped["tool_output"]["isError"] = True
    assert tool_call_error(wrapped)
    assert tool_call_outcome(wrapped) == "failure"


def test_data_plain_text_explicit_error_keeps_diagnostic():
    wrapped = {"tool_output": "permission denied", "is_error": True}
    assert tool_call_error(wrapped) == "permission denied"
    assert tool_call_outcome(wrapped) == "failure"
