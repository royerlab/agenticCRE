"""``agenticcre predict`` must score the construct every other path scores.

Issue #458. ``AgenticCREClient.predict`` declared ``cargo_seq: str = ""`` and
forwarded that empty string. ``decima_predict`` treats any cargo other than the
``EBFP_CARGO_SEQ`` sentinel as an explicit cargo request, so the empty string
took the branch that drops the minimal promoter: the CLI scored a bare element
at the anchor while the MCP path, the agent path and a direct
``decima_predict(sequence=...)`` all scored the realistic reporter. The two
numbers are not comparable, and nothing in the CLI output said so. The same
call also discarded ``--timepoint``.

The load-bearing assertion is the provenance comparison: it reads the construct
the predictor was handed. GPU-free -- the predictor is mocked and only the
scaffold wiring in front of it runs.
"""

from unittest.mock import patch

import numpy as np
import pytest
from typer.testing import CliRunner

from agenticcre.cli.main import app
from agenticcre.data import paths
from agenticcre.sdk.client import AgenticCREClient
from agenticcre.sdk.tools import decima_tools

# 200 bp, the element size every prediction path takes.
SEQUENCE = "ACGT" * 50

# Every key `_scaffold_provenance` emits. Compared as a whole, so a key added
# later is compared too instead of being silently skipped.
PROVENANCE_KEYS = (
    "scaffold",
    "legacy_scaffold",
    "minimal_promoter_bp",
    "cargo_bp",
    "minimal_promoter_sha256",
    "cargo_sha256",
    "insertion_site",
    "scaffold_warning",
    "placement_anchor",
    "tss_validation_status",
)


@pytest.fixture
def pinned_checkpoint(monkeypatch):
    """Pin the configured checkpoint so the stage default is determinable.

    ``decima_predict`` resolves its stage before anything else runs, and an
    undetermined checkpoint refuses to supply a default. Pinning here keeps
    this module's subject -- the scaffold -- independent of which checkpoint
    the host happens to have staged. Same seam
    ``test_decima_predict_celltype.py`` uses.
    """
    monkeypatch.setattr(
        decima_tools,
        "_detect_checkpoint",
        lambda: {"checkpoint": "daniocell", "reason": "pinned by test", "path": None},
    )
    return decima_tools.checkpoint_stage_vocabulary()


@pytest.fixture
def staged_checkpoint(monkeypatch):
    """Report the Decima checkpoint as staged, and only that artifact.

    ``agenticcre predict`` calls ``paths.require("decima_checkpoint")`` before
    it builds the payload, so on a host with nothing staged the command exits
    1 and the scaffold wiring this module tests never runs. The stub answers
    for that one key and hands every other key to the real function, so a
    different missing artifact still fails here instead of being hidden.
    """
    real_require = paths.require

    def _require(key, hint=None):
        if key == "decima_checkpoint":
            return "/staged/by/test/decima_checkpoint"
        return real_require(key, hint)

    monkeypatch.setattr(paths, "require", _require)


@pytest.fixture
def cli_payload(monkeypatch, staged_checkpoint):
    """Run the real Typer command, recording the tool payload it builds."""
    seen = {}

    def _fake_execute(self, tool_name, tool_input):
        seen["tool_name"] = tool_name
        seen["payload"] = dict(tool_input)
        return {"mean": 1.0, "max": 2.0, "min": 0.5}

    monkeypatch.setattr(AgenticCREClient, "_execute_tool", _fake_execute)

    def run(*args):
        result = CliRunner().invoke(app, ["predict", SEQUENCE, *args])
        assert result.exit_code == 0, result.output
        assert seen.get("tool_name") == "decima_predict"
        return seen["payload"]

    return run


def _provenance(payload):
    """Run ``decima_predict`` on a payload and return the construct it modeled."""
    with patch.object(decima_tools, "get_tools_instance") as gd:
        gd.return_value.predict_activity.return_value = np.array([1.0, 2.0, 3.0])
        out = decima_tools.decima_predict(**payload)
    return {key: out[key] for key in PROVENANCE_KEYS}


def test_cli_predict_payload_omits_cargo(cli_payload):
    """No cargo flag means no cargo key, so the default sentinel path runs."""
    payload = cli_payload()

    assert "cargo_seq" not in payload, (
        f"predict() forwarded a cargo argument nobody asked for: "
        f"{payload.get('cargo_seq')!r}. Any value other than the EBFP sentinel "
        "drops the minimal promoter."
    )
    assert "fp_name" not in payload


def test_cli_predict_forwards_timepoint(cli_payload, pinned_checkpoint):
    """--timepoint must reach the tool, not stop at the CLI."""
    stage = pinned_checkpoint["default"]
    payload = cli_payload("--timepoint", stage)

    assert payload.get("timepoint") == stage


def test_cli_predict_scores_the_same_construct_as_the_sdk_path(
    cli_payload, pinned_checkpoint
):
    """The CLI and a direct ``decima_predict`` must model one construct.

    This is the assertion the issue turns on. Two payloads can agree on every
    argument a caller spells out and still reach different scaffolds, because
    the scaffold is chosen from a sentinel default. The provenance block
    records the construct the predictor was handed, so comparing it catches
    that case.
    """
    cli_provenance = _provenance(cli_payload())
    sdk_provenance = _provenance({"sequence": SEQUENCE})

    assert cli_provenance == sdk_provenance, (
        "agenticcre predict scores a different construct than the SDK "
        "prediction path for the same sequence; the two numbers are not "
        "comparable."
    )
    # Pin the direction as well: equal-but-both-legacy would satisfy the
    # comparison above while still scoring the wrong construct.
    assert cli_provenance["scaffold"] == "realistic"
    assert cli_provenance["minimal_promoter_bp"] > 0
    assert cli_provenance["scaffold_warning"] is None


def test_explicit_empty_cargo_still_reaches_the_tool(monkeypatch):
    """A caller who asks for the bare element by name still gets it.

    Omitting the argument must not become "the argument cannot be set".
    """
    seen = {}
    monkeypatch.setattr(
        AgenticCREClient,
        "_execute_tool",
        lambda self, tool_name, tool_input: seen.setdefault("payload", dict(tool_input)),
    )
    client = AgenticCREClient(organism="zebrafish", verbose=False)
    client.predict(SEQUENCE, cargo_seq="")

    assert seen["payload"]["cargo_seq"] == ""
