"""Schema/implementation contract tests for the analysis MCP server (D13).

Each test here pins a property that a *schema-conformant* MCP call must
have. The five checks map one-to-one onto the D13 ruling:

1. ``compare_to_literature`` is reachable through its own published
   schema (it forwarded ``**args`` into a one-TF-at-a-time signature).
2. ``species`` actually reaches the inner marker lookup. Asserted on
   BEHAVIOUR (is_known_marker / the per-TF error text), not on the
   echoed ``species`` field, which the wrapper copies from ``args``
   unconditionally and which therefore passes even if the inner call
   hardcodes a species.
3. ``fimo_scan``'s ``motif_db`` enum equals ``SUPPORTED_MOTIF_DBS``.
4. The ``motif_db`` default is BINDING. The JSON-schema ``default`` key
   is advice to the model, not a mechanism: the Claude Agent SDK passes
   the tool arguments to the handler verbatim
   (``claude_agent_sdk/__init__.py:296``) and injects no schema
   defaults. So the default is asserted through the returned
   ``metadata``, and the assertion goes red when the handler's
   ``args.setdefault`` line is removed.
5. Invalid input stays FAIL-LOUD on the MCP path. A malformed sequence
   must not come back shaped like a zero-motif scan, because the agent
   reads an empty match list as negative motif evidence.
"""

import json

import pytest


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _payload(mcp_result):
    """Unwrap the MCP content envelope into the tool's JSON payload."""
    return json.loads(mcp_result["content"][0]["text"])


# ---------------------------------------------------------------------------
# 1. compare_to_literature reachability
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_every_required_property_of_compare_to_literature_is_reachable():
    """A call built only from the published schema must return data.

    The schema publishes ``tf_list`` (array) and ``target_celltype`` as
    required. The underlying function takes ``tf_name: str``. Before the
    fix the wrapper forwarded ``**args`` and every schema-conformant call
    raised ``TypeError: got an unexpected keyword argument 'tf_list'``,
    which the SDK delivered to the agent as a bare string with ok:true.
    """
    from agenticcre.mcp.analysis_server import compare_to_literature_mcp

    schema = compare_to_literature_mcp.input_schema
    assert schema["required"] == ["tf_list", "target_celltype"]
    assert schema["properties"]["tf_list"]["type"] == "array"

    result = await compare_to_literature_mcp.handler(
        {"tf_list": ["MyoD", "Mef2", "SRF"], "target_celltype": "myotome"}
    )
    payload = _payload(result)

    assert "per_tf" in payload, payload
    assert len(payload["per_tf"]) == 3, payload
    assert {entry["tf_name"] for entry in payload["per_tf"]} == {
        "MyoD",
        "Mef2",
        "SRF",
    }


# ---------------------------------------------------------------------------
# 2. species reaches the inner call (behavioural, not the echoed field)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_compare_to_literature_species_reaches_the_inner_marker_lookup():
    """``species`` must change the marker table that is consulted.

    Discriminator verified by hand on the real module:
      compare_to_literature("MYOD1", "muscle", species="human")
          -> is_known_marker True   ("muscle" is the ONE human entry)
      compare_to_literature("MYOD1", "muscle", species="zebrafish")
          -> {"error": "Cell type 'muscle' not found in zebrafish database"}

    Asserting only ``payload["species"] == "human"`` would measure the
    proxy: the wrapper echoes that field from ``args`` regardless of what
    the inner call received.
    """
    from agenticcre.mcp.analysis_server import compare_to_literature_mcp

    assert "species" in compare_to_literature_mcp.input_schema["properties"]

    human = _payload(
        await compare_to_literature_mcp.handler(
            {
                "tf_list": ["MYOD1"],
                "target_celltype": "muscle",
                "species": "human",
            }
        )
    )
    assert human["n_known_markers"] == 1, human
    assert human["per_tf"][0]["is_known_marker"] is True, human
    assert human["n_errors"] == 0, human
    assert human["celltype_resolved"] is True, human

    zebrafish = _payload(
        await compare_to_literature_mcp.handler(
            {
                "tf_list": ["MYOD1"],
                "target_celltype": "muscle",
                "species": "zebrafish",
            }
        )
    )
    assert zebrafish["n_known_markers"] == 0, zebrafish
    assert zebrafish["n_errors"] == 1, zebrafish
    assert zebrafish["celltype_resolved"] is False, zebrafish
    assert "zebrafish" in zebrafish["per_tf"][0]["error"], zebrafish


# ---------------------------------------------------------------------------
# 3. cisbp is in the enum
# ---------------------------------------------------------------------------

def test_fimo_scan_motif_db_enum_equals_supported_motif_dbs():
    """The published enum must expose every DB the implementation supports.

    ``cisbp`` was missing, so fimo_scan's CisBP PWM path was unreachable
    through MCP even though it resolves and works.
    """
    from agenticcre.mcp.analysis_server import fimo_scan_mcp
    from agenticcre.sdk.tools import comp_bio_tools

    enum = set(fimo_scan_mcp.input_schema["properties"]["motif_db"]["enum"])
    assert enum == set(comp_bio_tools.SUPPORTED_MOTIF_DBS)
    assert "cisbp" in enum


# ---------------------------------------------------------------------------
# 4. the motif_db default is binding, and is proved by behaviour
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_fimo_scan_default_motif_db_is_bound_by_the_handler():
    """Omitting ``motif_db`` must resolve to jaspar_2024 in the handler.

    organism="human" is used deliberately: it keeps the assertion fast on
    BOTH sides of the fix. Unbound, an omitted ``motif_db`` reaches
    ``comp_bio_tools.fimo_scan(motif_db=None)`` and resolves through
    DEFAULT_MOTIF_DB_BY_ORGANISM, which is jaspar_2024 for human and
    cisbp for zebrafish (cisbp takes >5 min on a 200 bp sequence).

    ``metadata.motif_db_default`` is the discriminator: it is the
    implementation's own record of whether ITS organism-aware fallback
    fired. False means the handler bound the value before the call.
    """
    from agenticcre.mcp.analysis_server import fimo_scan_mcp

    result = await fimo_scan_mcp.handler(
        {"sequence": "ACGT" * 50, "organism": "human"}
    )
    metadata = _payload(result)["metadata"]

    assert metadata["motif_db"] == "jaspar_2024", metadata
    assert metadata["motif_db_default"] is False, metadata


@pytest.mark.asyncio
async def test_fimo_scan_binds_the_default_before_the_inner_call():
    """The bound value must reach the inner call for EVERY organism.

    Covers zebrafish, which the end-to-end test above cannot exercise
    without a >5 min CisBP scan on unpatched code.
    """
    from unittest.mock import MagicMock, patch

    from agenticcre.mcp.analysis_server import fimo_scan_mcp
    from agenticcre.sdk.tools import comp_bio_tools

    for organism in ("zebrafish", "human", "mouse"):
        stub = MagicMock()
        stub.SUPPORTED_MOTIF_DBS = comp_bio_tools.SUPPORTED_MOTIF_DBS
        stub.MOTIF_DB_ORGANISM_SUPPORT = comp_bio_tools.MOTIF_DB_ORGANISM_SUPPORT
        stub.COVERAGE_CAVEAT = comp_bio_tools.COVERAGE_CAVEAT
        stub.fimo_scan.return_value = {"matches": [], "metadata": {}}

        with patch(
            "agenticcre.mcp.analysis_server._get_fimo", return_value=stub
        ):
            await fimo_scan_mcp.handler(
                {"sequence": "ACGT" * 50, "organism": organism}
            )

        kwargs = stub.fimo_scan.call_args.kwargs
        assert kwargs["motif_db"] == "jaspar_2024", (organism, kwargs)


def test_fimo_scan_schema_default_matches_the_handler_binding():
    """The advisory schema string must not contradict the binding default.

    The schema ``default`` key is what the model reads; the handler's
    ``args.setdefault`` is what actually binds. They must agree.
    """
    from agenticcre.mcp.analysis_server import (
        FIMO_SCAN_DEFAULT_MOTIF_DB,
        fimo_scan_mcp,
    )

    schema_default = fimo_scan_mcp.input_schema["properties"]["motif_db"][
        "default"
    ]
    assert schema_default == FIMO_SCAN_DEFAULT_MOTIF_DB == "jaspar_2024"


# ---------------------------------------------------------------------------
# 5. invalid input stays fail-loud on the MCP path
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
@pytest.mark.parametrize("bad_sequence", ["ACGTXQZ!!!", None])
async def test_fimo_scan_mcp_stays_fail_loud_on_invalid_sequence(bad_sequence):
    """A malformed sequence must NOT return a zero-motif scan block.

    ``tests/unit/test_fimo_scan.py`` pins this contract on the direct
    function only. Nothing pinned it on the MCP path, so widening the
    handler's ``except FileNotFoundError`` to also catch ValueError turns
    input validation from fail-loud into a result shaped exactly like the
    missing-PWM block the agent reads as negative motif evidence.
    """
    from agenticcre.mcp.analysis_server import fimo_scan_mcp

    with pytest.raises(ValueError):
        await fimo_scan_mcp.handler(
            {"sequence": bad_sequence, "motif_db": "jaspar_2024"}
        )


@pytest.mark.asyncio
async def test_fimo_scan_mcp_returns_a_structured_block_for_an_unsupported_pair():
    """cisbp is zebrafish-only; the newly reachable pair needs a clean answer.

    Adding cisbp to the enum makes ``motif_db='cisbp', organism='human'``
    a schema-conformant call for the first time. The wrapper checks the
    pair against MOTIF_DB_ORGANISM_SUPPORT before the call, so this one
    case returns a structured block instead of a raw traceback string -
    without swallowing any other ValueError.
    """
    from agenticcre.mcp.analysis_server import fimo_scan_mcp

    payload = _payload(
        await fimo_scan_mcp.handler(
            {
                "sequence": "ACGT" * 50,
                "motif_db": "cisbp",
                "organism": "human",
            }
        )
    )
    metadata = payload["metadata"]
    assert payload["matches"] == []
    assert metadata["n_motifs_scanned"] == 0
    assert metadata["unsupported_motif_db_organism_pair"] is True
    assert "human" in metadata["error"]
