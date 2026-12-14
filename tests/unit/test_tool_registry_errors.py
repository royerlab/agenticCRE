"""Only missing external data adds setup details to a tool error (issue #690)."""

from unittest.mock import Mock

import pytest

from agenticcre.data.paths import MissingExternalDataError
from agenticcre.sdk.tools.registry import ToolRegistry


@pytest.mark.parametrize(
    "error, details",
    [
        (
            MissingExternalDataError("missing", "decima_checkpoint", "daniodecima_checkpoint"),
            {
                "missing_path_key": "decima_checkpoint",
                "missing_artifact": "daniodecima_checkpoint",
                "fetch_command": "agenticcre fetch-data --artifact daniodecima_checkpoint",
            },
        ),
        (
            MissingExternalDataError("missing", "ledidi_repo"),
            {
                "missing_path_key": "ledidi_repo",
                "missing_artifact": None,
                "fetch_command": None,
            },
        ),
        (RuntimeError("missing"), {}),
    ],
)
def test_handle_tool_call_preserves_error_details(error, details):
    registry = ToolRegistry()
    registry.register_tool("lookup", Mock(side_effect=error), schema={}, module="test")
    payload = {"timepoint": "24hpf"}

    assert registry.handle_tool_call("lookup", payload) == {
        "error": "missing",
        "tool_name": "lookup",
        "tool_input": payload,
        **details,
    }
