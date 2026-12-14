"""Distinguish a failed cell-type lookup from a completed, empty one (issue #690).

The list-only SDK method returned [] for tool errors, so a missing checkpoint
looked like a stage with no cell types. The CLI needs the raw result to show
the staging command or the original failure and reserve the empty-result
message for a lookup that ran.

The real Typer command handles output and exit status. Only the SDK client is
stubbed, so these cases need neither a checkpoint nor an API call.
"""

import io
from unittest.mock import patch

import pytest
from rich.console import Console
from typer.testing import CliRunner

from agenticcre.cli import main
from agenticcre.cli.main import app


@pytest.fixture
def run_lookup(monkeypatch):
    buf = io.StringIO()
    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.setattr(
        main, "console", Console(file=buf, width=400, color_system=None, highlight=False)
    )

    def run(payload):
        with patch("agenticcre.sdk.client.AgenticCREClient") as client:
            client.return_value.list_celltypes_result.return_value = payload
            client.return_value.list_celltypes.return_value = payload.get("celltypes", [])
            result = CliRunner().invoke(app, ["list-celltypes", "--timepoint", "24hpf"])
        assert result.exception is None or isinstance(result.exception, SystemExit), repr(
            result.exception
        )
        return result.exit_code, buf.getvalue()

    return run


def test_missing_checkpoint_shows_fetch_command(run_lookup):
    command = "agenticcre fetch-data --artifact daniodecima_checkpoint"
    error = "Required external-data path 'decima_checkpoint' is not configured."
    code, text = run_lookup(
        {
            "error": error,
            "tool_name": "decima_list_celltypes",
            "tool_input": {"timepoint": "24hpf"},
            "missing_path_key": "decima_checkpoint",
            "missing_artifact": "daniodecima_checkpoint",
            "fetch_command": command,
        }
    )
    assert code == 1, text
    assert "daniodecima_checkpoint" in text, text
    assert "Missing artifact:" in text
    assert command in text
    assert "no cell-type lookup ran" in text
    assert "24hpf" in text
    assert error in text
    assert "No cell types found" not in text


def test_other_error_surfaces_verbatim(run_lookup):
    code, text = run_lookup({"error": "CUDA out of memory"})
    assert code == 1, text
    assert "Error: CUDA out of memory" in text
    # The dim "Fetching cell types ..." progress line precedes the lookup and
    # claims nothing; what must not appear is a verdict about the vocabulary.
    assert "No cell types found" not in text
    assert "Available cell types" not in text
    assert "lists no cell types" not in text
    assert "fetch-data" not in text


def test_empty_lookup_names_checkpoint_and_stage(run_lookup):
    code, text = run_lookup(
        {
            "celltypes": [],
            "count": 0,
            "checkpoint": "DanioDecima v3",
            "timepoint": "24hpf",
        }
    )
    assert code == 1, text
    assert "lookup ran" in text.lower()
    assert "DanioDecima v3" in text
    assert "24hpf" in text
    assert "no cell types" in text.lower()
    assert "missing artifact" not in text.lower()
    assert "fetch-data" not in text


def test_empty_lookup_shows_available_stages(run_lookup):
    code, text = run_lookup({"celltypes": [], "stage_vocabulary": ["16hpf", "24hpf"]})
    assert code == 1, text
    assert "16hpf" in text
    assert "24hpf" in text


def test_populated_lookup_keeps_sorted_listing_and_total(run_lookup):
    code, text = run_lookup({"celltypes": ["retina", "myotome", "notochord"], "count": 3})
    assert code == 0, text
    assert "Fetching cell types for zebrafish at 24hpf..." in text
    assert "Available cell types at 24hpf:" in text
    assert "  - myotome\n  - notochord\n  - retina\n" in text
    assert "Total: 3 cell types" in text


def test_sdk_preserves_the_list_only_api():
    from agenticcre.sdk.client import AgenticCREClient

    with patch("agenticcre.sdk.client.get_backend_from_model"):
        client = AgenticCREClient(verbose=False)
    with patch.object(client, "_execute_tool") as execute:
        execute.return_value = {"error": "unavailable"}
        assert client.list_celltypes_result("24hpf") == {"error": "unavailable"}
        execute.assert_called_once_with("decima_list_celltypes", {"timepoint": "24hpf"})
        assert client.list_celltypes("24hpf") == []

        execute.return_value = {"celltypes": ["retina"], "count": 1}
        assert client.list_celltypes() == ["retina"]
        execute.assert_called_with("decima_list_celltypes", {"timepoint": "16hpf"})
