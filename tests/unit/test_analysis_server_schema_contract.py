"""D13 regression (part): fimo_scan's published schema must reach every
database the loader supports, and must not recommend an unprovisioned one.

``comp_bio_tools.SUPPORTED_MOTIF_DBS`` holds four databases. The MCP enum
held three: ``cisbp`` was missing, so the one database installed with no
extra configuration for zebrafish was unreachable through MCP.

The schema also advertised ``hocomoco_v12`` as the default, and the
comp-biologist prompt told the agent to prefer it. HOCOMOCO needs
``AGENTICCRE_HOCOMOCO_V12_PWM_DIR``, which has no ``DEFAULT_PWM_DIRS``
fallback, and 26 explicit hocomoco_v12 calls across 16 Run3 runs all
returned ``n_motifs_scanned=0``.

Not ported from the source commit: it bound the handler default to
``jaspar_2024``. On main the loader already resolves ``motif_db=None``
through ``DEFAULT_MOTIF_DB_BY_ORGANISM``, which sends zebrafish to CisBP. A
handler-side default of jaspar_2024 would override that and pin every
zebrafish scan to the database that misses the MHB homeobox families. The
schema instead says to omit the field, which is what makes the loader's
default fire.
"""

from agenticcre.mcp.analysis_server import fimo_scan_mcp
from agenticcre.sdk.tools.comp_bio_tools import (
    DEFAULT_MOTIF_DB_BY_ORGANISM,
    DEFAULT_PWM_DIRS,
    MOTIF_DB_ORGANISM_SUPPORT,
    SUPPORTED_MOTIF_DBS,
)


def _motif_db_field():
    return fimo_scan_mcp.input_schema["properties"]["motif_db"]


def test_the_enum_equals_the_databases_the_loader_supports():
    """Read from SUPPORTED_MOTIF_DBS, the loader's own list — an independent
    source from the schema under test."""
    assert set(_motif_db_field()["enum"]) == set(SUPPORTED_MOTIF_DBS)


def test_cisbp_is_reachable_through_mcp():
    """The specific name that was missing. Spelled out so a future edit that
    empties the enum cannot satisfy the set comparison above by shrinking
    both sides."""
    assert "cisbp" in _motif_db_field()["enum"]
    assert "cisbp" in SUPPORTED_MOTIF_DBS


def test_the_schema_publishes_no_single_default():
    """The real default depends on `organism`, so a single JSON-schema
    default can only be wrong for one organism. Omitting the field is what
    makes the loader's organism-aware default fire."""
    assert "default" not in _motif_db_field()
    assert "OMIT this field" in _motif_db_field()["description"]


def test_the_described_default_matches_the_loader():
    """The description names two concrete defaults. Both are read back from
    DEFAULT_MOTIF_DB_BY_ORGANISM, not restated."""
    text = _motif_db_field()["description"]
    assert DEFAULT_MOTIF_DB_BY_ORGANISM["zebrafish"] == "cisbp"
    assert DEFAULT_MOTIF_DB_BY_ORGANISM["human"] == "jaspar_2024"
    assert f"zebrafish -> '{DEFAULT_MOTIF_DB_BY_ORGANISM['zebrafish']}'" in text
    assert f"human / mouse -> '{DEFAULT_MOTIF_DB_BY_ORGANISM['human']}'" in text


def test_hocomoco_is_still_offered_and_still_marked_unprovisioned():
    """It stays in the enum — it works once its env var is set — but nothing
    may present it as the default or as preferred."""
    field = _motif_db_field()
    assert "hocomoco_v12" in field["enum"]
    assert "hocomoco_v12" not in DEFAULT_PWM_DIRS
    assert "unprovisioned" in field["description"]


def test_the_tool_description_no_longer_prefers_hocomoco_for_zebrafish():
    desc = fimo_scan_mcp.description
    assert "HOCOMOCO v12 is preferred for zebrafish" not in desc
    assert "Request cisbp explicitly for the zebrafish MHB driver families" in desc


def test_the_tool_description_names_both_empty_result_tells():
    """metadata.error alone is not the tell: a scan that loaded no PWMs
    returns 0 matches with no error key."""
    desc = fimo_scan_mcp.description
    assert "metadata.n_motifs_scanned" in desc
    assert "metadata.error" in desc


def test_the_comp_biologist_prompt_sends_zebrafish_to_cisbp():
    from agenticcre import sdk_agents

    flat = " ".join(sdk_agents.COMP_BIOLOGIST_AGENT_PROMPT.split())
    assert 'For a zebrafish design request ``motif_db="cisbp"``' in flat
    assert "Do NOT request ``hocomoco_v12``" in flat
    # The retired instruction, pinned so it cannot come back.
    assert "HOCOMOCO v12 preferred over JASPAR2024" not in flat
    assert "prefer it for fine-grained TF identification" not in flat


def test_cisbp_is_zebrafish_only_and_the_schema_says_so():
    """Adding cisbp to the enum newly makes a (cisbp, human) call
    schema-conformant. The loader rejects it; the description warns first."""
    assert MOTIF_DB_ORGANISM_SUPPORT["cisbp"] == {"zebrafish"}
    assert "zebrafish PFMs only" in _motif_db_field()["description"]


def test_the_error_block_does_not_invent_a_database_name():
    """The missing-PWM fallback used to label itself 'hocomoco_v12' whatever
    the caller asked for, so a refusal named a database nobody requested."""
    import inspect

    import agenticcre.mcp.analysis_server as mod

    source = inspect.getsource(mod.fimo_scan_mcp.handler)
    assert 'args.get("motif_db", "hocomoco_v12")' not in source
    assert 'args.get("motif_db")' in source
