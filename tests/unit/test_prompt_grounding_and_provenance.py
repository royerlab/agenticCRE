"""D17 (reduced): registry correspondence, unbounded-enumeration removal,
assay-slice honesty, both grounding paths, checkpoint naming, and objective
provenance.

This is a REDUCED D17. Two earlier scout claims are dropped after the ruling
found them refuted by measurement, and are deliberately NOT re-tested here:

  - "The zebrafish oracle certifies panel-wide absence from one timepoint" and
    "the panel appears to stop at 24hpf" were true of the prompt Run3 actually
    ran (commits 8f7c804 / fb91b1e / 97edc73 / 470d93f), which said "304 cell
    type predictions available per timepoint". PR #236 (ba21f90) removed that
    sentence and shipped the exact-string rule, the per-timepoint head counts,
    and "NEVER assume a cell type exists at a given timepoint" before this
    fix landed. Only the denominator-on-absence rule below is new; it is
    hardening with no post-ba21f90 trace demonstrating the failure.
  - "armA_X2 refused over 2,608 never-enumerated mouse borzoi tracks on three
    keyword probes" is not what the trace shows: it ran five probes, one of
    which enumerated 26 tracks with full descriptions, and its resolution_limited
    verdict was argued mechanistically from those descriptions. The verdict was
    not the defect — calling that "fetch-all-then-map" was.

What IS still live and fixed here:
  1. MCP tools register as `mcp__<server>__<name>`; the prompt never said so.
     24 of 37 Run3 traces opened on "No matching deferred tools found" for a
     tool that existed under its prefixed name (0 of 15 prefixed calls failed).
  2. The prompt itself named two tools that are registered NOWHERE:
     `motif_validate` (real: `validate_motifs`) and `atlas_get_markers` (real:
     `get_known_markers`). Fixing #1's rule without fixing this makes the new
     "a failed lookup means you dropped the prefix, do not report it as
     missing" rule forbid the one case where the correct answer actually is
     "this capability does not exist" — reproducing D17's own failure mode
     under a different name.
  3. The fetch-all grounding block forbade a `contains=` substring query for
     the Census vocabulary, then prescribed exactly that for the ORACLE
     (model-track) vocabulary. The fix (omit `contains=`, slice by `assay=`)
     must not itself become unbounded: `max_rows` has no ceiling anywhere in
     the tool layer, a borzoi track record carries ~313 chars of mostly
     unprojected columns, and the harness already refused a 98,903-character
     Census return at one eighth this size (armA_X4, OVERSIZED_RETURN). The
     assay slice is only honest when the `assay` column actually exists —
     `catlas` has none, so an unguarded assay filter silently no-ops.
  4. The identical defect (3) is unfixed on the interactive (`substring`)
     grounding path, which a test named "reaches_both_mammalian_contexts" was
     checking only across organism, not across resolution mode.
  5. Two zebrafish Decima checkpoints (Zebrahub, DanioCell) are fused into one
     name ("Decima/DanioDecima") in REGULATORY_DESIGN_KNOWLEDGE, and agents
     copy the fused name into machine-readable oracle fields. `model=
     "daniodecima"` remains a legal parameter value (it aliases to the
     Zebrahub dispatch); the fix is a reporting rule, not a parameter ban.
  6. EXPERIMENT_OBJECTIVE_TABLE rested entirely on one zebrafish lightsheet
     benchmark with no mammalian row; a mouse Borzoi RNA task (armA_X5)
     justified log_gap by quoting that benchmark's imaging numbers.

Each assertion names the behaviour it protects so a later reword cannot move
the string without visibly dropping the rule it backs.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from agenticcre.sdk import prompts as P

_MCP_DIR = Path(__file__).resolve().parents[2] / "src" / "agenticcre" / "mcp"
_KNOWN_SERVERS = {"prediction", "optimization", "analysis", "discovery", "mammalian", "synthesis"}


def _flat(text: str) -> str:
    """Collapse whitespace: these prompts are hard-wrapped, so matching on the
    flattened text pins the sentence, not its line breaks."""
    return " ".join(text.split())


def _tool_registry() -> dict[str, str]:
    """tool_name -> server, parsed from the real @tool("<name>") registrations."""
    tool_re = re.compile(r'@tool\(\s*\n\s*"([a-zA-Z_][a-zA-Z0-9_]*)"')
    registry: dict[str, str] = {}
    for f in sorted(_MCP_DIR.glob("*_server.py")):
        server = f.stem[: -len("_server")]
        for m in tool_re.finditer(f.read_text()):
            registry[m.group(1)] = server
    return registry


def _bullet_head_tool_names(block: str) -> list[str]:
    """Extract bare tool names from bullets shaped '- `name`[, `name2`...]: desc'.

    Restricted to the HEAD of the bullet (before the colon) so a name quoted
    later in a bullet's description (an asset ref, an env var) is not swept in.
    """
    head_re = re.compile(r'^((?:`[a-z][a-z0-9_]*`(?:\s*\([^)]*\))?\s*,?\s*)+):')
    names: list[str] = []
    for line in block.splitlines():
        line = line.strip()
        if not line.startswith("- "):
            continue
        m = head_re.match(line[2:])
        if not m:
            continue
        names.extend(re.findall(r'`([a-z][a-z0-9_]*)`', m.group(1)))
    return names


def _server_map_entries(text: str) -> dict[str, list[str]]:
    """Parse '- `mcp__<server>__` — name1, name2, ...' lines out of REASONING_PATTERNS."""
    entries: dict[str, list[str]] = {}
    for line in text.splitlines():
        line = line.strip()
        m = re.match(r"^-\s+`mcp__([a-z_]+)__`\s+—\s+(.+)$", line)
        if not m:
            continue
        server, rest = m.group(1), m.group(2)
        entries[server] = [t.strip() for t in rest.split(",")]
    return entries


@pytest.fixture(autouse=True)
def _clean_resolution_env(monkeypatch):
    # AGENTICCRE_CELLTYPE_RESOLUTION must not leak between tests or in from a
    # prior test's monkeypatch that didn't clean up; delete on both ends.
    monkeypatch.delenv("AGENTICCRE_CELLTYPE_RESOLUTION", raising=False)
    yield
    monkeypatch.delenv("AGENTICCRE_CELLTYPE_RESOLUTION", raising=False)
    P.apply_celltype_resolution_mode(interactive=False)


# --- 1. registry correspondence (verification_required #1) ----------------

def test_reasoning_patterns_bullet_head_tool_names_resolve_in_the_real_registry():
    """Protects: every bare tool name REASONING_PATTERNS lists as a tool must
    actually be registered under that name. `motif_validate` and
    `atlas_get_markers` are registered nowhere (real names: `validate_motifs`,
    `get_known_markers`); the new server-prefix rule tells the agent a failed
    lookup on a listed name is never a missing capability, which is wrong for
    these two until they are renamed."""
    registry = _tool_registry()
    assert registry, "the registry parse itself must find tools, or this test is vacuous"
    names = _bullet_head_tool_names(P.REASONING_PATTERNS)
    assert names, "the bullet-head scan must find names, or this test is vacuous"
    unresolved = sorted({n for n in names if n not in registry})
    assert unresolved == [], (
        f"REASONING_PATTERNS names tools not in the real @tool registry: {unresolved}"
    )


def test_reasoning_patterns_does_not_still_use_the_old_phantom_names():
    rp = _flat(P.REASONING_PATTERNS)
    assert "`motif_validate`" not in rp
    assert "atlas_get_markers" not in rp
    assert "`validate_motifs`" in rp
    assert "`get_known_markers`" in rp


# --- 2. server-map completeness (verification_required #2) ----------------

def test_server_map_covers_all_six_servers_and_every_registered_tool_once():
    """Protects: mcp__synthesis__ (917 calls in the corpus, the most-used
    server) and four optimization tools (decima_optimize_seeds_wait,
    get_similarity_weights, ledidi_compare_to_ism, ledidi_edit) were absent
    from the map the earlier patch shipped."""
    registry = _tool_registry()
    entries = _server_map_entries(P.REASONING_PATTERNS)
    assert set(entries) == _KNOWN_SERVERS, (
        f"server map lists {sorted(entries)}, expected exactly {sorted(_KNOWN_SERVERS)}"
    )
    listed_by_tool: dict[str, str] = {}
    for server, tools in entries.items():
        for t in tools:
            assert t not in listed_by_tool, f"{t} listed under two servers"
            listed_by_tool[t] = server
    missing = sorted(set(registry) - set(listed_by_tool))
    assert missing == [], f"registered tools missing from the server map: {missing}"
    extra = sorted(set(listed_by_tool) - set(registry))
    assert extra == [], f"server map lists unregistered tools: {extra}"
    mismatched = sorted(
        t for t, s in listed_by_tool.items() if registry.get(t) != s
    )
    assert mismatched == [], f"server map assigns the wrong server for: {mismatched}"
    # explicitly the two additions the ruling named
    assert "decima_optimize_seeds_wait" in entries["optimization"]
    assert "get_similarity_weights" in entries["optimization"]
    assert "ledidi_compare_to_ism" in entries["optimization"]
    assert "ledidi_edit" in entries["optimization"]
    assert "record_step" in entries["synthesis"]
    assert "report_subagent" in entries["synthesis"]
    assert "verification_subagent" in entries["synthesis"]


def test_reasoning_patterns_states_the_mcp_server_prefix():
    """The prose rule itself: not a substitute for the two tests above (it
    passes with an arbitrarily wrong map), but still required."""
    rp = _flat(P.REASONING_PATTERNS)
    assert "mcp__<server>__" in rp
    assert "select:mcp__prediction__list_celltypes" in rp


def test_failed_deferred_lookup_rule_does_not_forbid_a_genuine_absence():
    rp = _flat(P.REASONING_PATTERNS)
    assert "No matching deferred tools found" in rp
    assert "does NOT mean the capability is missing" in rp
    # the rule must be scoped to names the map actually lists, not universal
    assert "is a different situation" in rp or "NOT in any list above" in rp


# --- 3. the oracle vocabulary fix must not itself be unbounded -------------

def test_fetch_all_does_not_prescribe_a_substring_query_for_the_oracle():
    fa = _flat(P._GROUNDING_FETCH_ALL)
    assert 'contains="<term-or-broader>"' not in fa
    assert "Omit `contains=`" in fa


def test_fetch_all_has_no_unbounded_enumeration_directive():
    """Protects: the removed directive told the agent to re-call with
    max_rows >= filtered_count. Measured: 313 chars/track x 2,608 mouse
    borzoi tracks = ~816 KB, x 7,611 human tracks = ~2.38 MB; max_rows has no
    ceiling in mammalian_tools.py, the MCP schema, or grelu_tools.py's
    df.head(max_rows); the harness already refused a 98,903-char Census
    return (armA_X4) at roughly one eighth this size."""
    fa = _flat(P._GROUNDING_FETCH_ALL)
    assert "at least `filtered_count`" not in fa
    assert "re-call with `max_rows`" not in fa
    assert "is enumerable where the whole model is not" not in fa


def test_fetch_all_requires_confirming_the_assay_column_before_trusting_the_slice():
    """Protects: grelu_tools.py's assay filter silently no-ops when the
    `assay` column is absent (catlas' columns are exactly [name, cell type]),
    so filtered_count == total_tracks there and quoting it as an assay-sliced
    denominator would be false."""
    fa = _flat(P._GROUNDING_FETCH_ALL)
    assert "columns" in fa
    assert 'confirm `"assay"`' in fa or "confirm \"assay\"" in fa
    assert "filtered_count" in fa
    assert "total_tracks" in fa


def test_fetch_all_step_5b_still_requires_the_denominator_on_refusal():
    fa = _flat(P._GROUNDING_FETCH_ALL)
    assert "2,608" in fa
    assert "not grounded" in fa
    assert 'may NOT describe itself as "fetch-all-then-map"' in fa


# --- 4. the interactive (substring) path gets the same fix -----------------

def test_grounding_substring_also_omits_contains_for_the_oracle_vocabulary():
    """Protects: _GROUNDING_SUBSTRING step 4 still prescribed
    model="borzoi", contains="<term>" for the oracle vocabulary with no
    denominator rule — a headless-only fix would leave every interactive
    run with the identical defect. (Deliberately does NOT reuse the literal
    "fetch-all-then-map" string here — that phrase is _GROUNDING_FETCH_ALL's
    own name and test_celltype_resolution_mode.py uses it as the marker that
    distinguishes the two blocks after a mode swap; reusing it here would
    make that block's substring-block copy indistinguishable from
    fetch-all's.)"""
    sub = _flat(P._GROUNDING_SUBSTRING)
    assert "Omit `contains=`" in sub
    assert "not grounded" in sub
    assert "fetch-all-then-map" not in sub
    assert "2,608" in sub


@pytest.mark.parametrize("resolution_env", [None, "substring", "fetch_all"])
@pytest.mark.parametrize("interactive", [True, False])
def test_omit_contains_fix_reaches_every_resolution_mode(resolution_env, interactive, monkeypatch):
    """The fix must survive every combination this env var can put the agent
    in — including the override the head-to-head experiments set, which the
    old fixture never cleared."""
    if resolution_env is None:
        monkeypatch.delenv("AGENTICCRE_CELLTYPE_RESOLUTION", raising=False)
    else:
        monkeypatch.setenv("AGENTICCRE_CELLTYPE_RESOLUTION", resolution_env)
    mode = P.apply_celltype_resolution_mode(interactive=interactive)
    for organism in ("human", "mouse"):
        ctx = _flat(P.ORGANISM_CONTEXT[organism]["context"])
        assert "Omit `contains=`" in ctx, (
            f"{organism} context under mode={mode} "
            f"(env={resolution_env!r}, interactive={interactive}) "
            "still exempts the oracle vocabulary"
        )


# --- 5. zebrafish grounding (surviving items 2 and 5 only) -----------------

def _zf() -> str:
    return P.ORGANISM_CONTEXT["zebrafish"]["context"]


def test_zebrafish_context_has_a_grounding_block():
    """Protects: apply_celltype_resolution_mode's end_anchor dict covers only
    {human, mouse} — zebrafish has never had a grounding gate of its own."""
    assert "### Grounding" in _zf()


def test_zebrafish_absence_claims_require_the_inspected_denominator():
    """Protects: certifying panel-wide absence from a single timepoint query.
    Kept and isolated per the ruling: everything else about the old
    "24hpf ceiling" story is already shipped (exact-string rule, per-timepoint
    counts); only this denominator requirement is new."""
    zf = _flat(_zf())
    assert "304 heads" in zf
    assert "denominator" in zf
    assert "never generalise from" in zf.lower()


def test_zebrafish_context_tells_the_agent_which_checkpoint_to_report():
    zf = _flat(_zf())
    assert "Zebrahub" in zf
    assert 'report "Zebrahub Decima"' in zf


# --- 6. the two zebrafish checkpoints are not fused ------------------------

def test_decima_checkpoints_are_named_separately():
    """Protects: the `oracle` field of a report names the checkpoint that ran,
    not a fused "DanioDecima" that agents copied verbatim into 30/37 traces."""
    k = _flat(P.REGULATORY_DESIGN_KNOWLEDGE)
    assert "Decima/DanioDecima predicts gene expression" not in k
    assert "Zebrahub Decima" in k and "DanioCell Decima" in k
    assert "304 heads" in k and "1047 heads" in k


def test_daniodecima_prohibition_is_scoped_to_reporting_not_the_parameter():
    """Protects: model="daniodecima" is a live, legal enum value on the tool
    schemas (it dispatches to the Zebrahub checkpoint) — a blanket "never
    write DanioDecima" would contradict the tool the same agent must call."""
    k = _flat(P.REGULATORY_DESIGN_KNOWLEDGE)
    assert 'model="daniodecima"' in k
    assert "legal parameter value" in k


# --- 7. objective provenance (mammalian row, no unrequested ceiling row) ---

def test_objective_table_has_a_mammalian_row_with_provenance():
    """Protects: armA_X5 (mouse hepatocyte, Borzoi RNA — no microscope)
    justified log_gap as "the empirically-best specificity objective for
    imaging-style targets"."""
    t = _flat(P.EXPERIMENT_OBJECTIVE_TABLE)
    assert "human / mouse" in t
    assert "NOT measured on a mammalian oracle" in t
    assert "No mammalian equivalent has been run" in t
    assert "Do NOT justify it with the MHB numbers" in t


def test_objective_table_has_no_hard_ceiling_row():
    """Protects against re-adding unrequested scope: 0 of the frozen
    CRE-DesignBench tasks request a hard off-target ceiling (grep over
    tasks.jsonl for ceiling/no off-target/must not exceed/worst-case = 0
    hits), so no row for it should exist."""
    t = _flat(P.EXPERIMENT_OBJECTIVE_TABLE)
    assert "hard off-target ceiling" not in t
