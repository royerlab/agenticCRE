"""Regression: MCP server prefixes, real tool names, honest grounding.

Four defects, all in ``sdk/prompts.py``:

1. MCP tools register as ``mcp__<server>__<name>``; the prompt never said so.
   24 of 37 benchmark traces opened on "No matching deferred tools found" for a
   tool that existed under its prefixed name (0 of 15 prefixed ``select:``
   calls failed).
2. The prompt itself named two tools registered NOWHERE: ``motif_validate``
   (real name ``validate_motifs``) and ``atlas_get_markers`` (real
   ``get_known_markers``). Landing (1)'s "a failed lookup means you dropped
   the prefix, not that the capability is missing" rule without fixing this
   would forbid the one case where "this capability does not exist" is the
   correct answer for those two names.
3. The fetch-all grounding block forbade a ``contains=`` substring query for
   the Census vocabulary, then prescribed exactly that for the ORACLE
   (model-track) vocabulary. The substring block had no fix at all.
4. The objective table's measured rationale rests on one zebrafish lightsheet
   benchmark. One benchmark run (mouse hepatocyte, Borzoi RNA, no microscope) justified
   its objective by quoting that benchmark's "4/24 off-targets" numbers.

The server map below is checked against the REAL ``@tool()`` registry parsed
from ``src/agenticcre/mcp/*_server.py``, not against a hand-written copy. The
registry is an independent source: the prompt text is the thing under test.
"""

import re
from pathlib import Path

import pytest

from agenticcre.sdk import prompts

REPO_ROOT = Path(__file__).resolve().parents[2]
MCP_DIR = REPO_ROOT / "src" / "agenticcre" / "mcp"

#: Phantom names. Neither is registered by any MCP server.
PHANTOM_TOOL_NAMES = ("motif_validate", "atlas_get_markers")


def _collapse(text: str) -> str:
    return " ".join(text.split())


def _real_registry() -> dict:
    """server name -> set of tool names, parsed from the real @tool() calls."""
    registry = {}
    for path in sorted(MCP_DIR.glob("*_server.py")):
        source = path.read_text(encoding="utf-8")
        names = set(re.findall(r'^@tool\(\s*\n?\s*"([a-z0-9_]+)"', source, re.M))
        if not names:
            continue
        server = re.search(r'create_sdk_mcp_server\(\s*\n?\s*"([a-z0-9_]+)"', source)
        assert server, f"{path.name} registers tools but names no server"
        registry[server.group(1)] = names
    assert registry, "parsed no MCP servers; the parser is broken, not the prompt"
    return registry


def _server_map_from_prompt() -> dict:
    """server prefix -> set of tool names, parsed out of REASONING_PATTERNS."""
    out = {}
    for line in prompts.REASONING_PATTERNS.splitlines():
        m = re.match(r"^- `mcp__([a-z0-9_]+)__` — (.+)$", line.strip())
        if m:
            out[m.group(1)] = {t.strip() for t in m.group(2).split(",") if t.strip()}
    return out


# =====================================================================
# 1 — the prefix rule and the server map
# =====================================================================
def test_the_prefix_rule_is_stated():
    flat = _collapse(prompts.REASONING_PATTERNS)
    assert "The name you must actually call is `mcp__<server>__<bare_name>`" in flat
    # Protects the concrete failure: ToolSearch matches the full registered
    # name, so a bare select: finds nothing.
    assert "`select:list_celltypes` finds NOTHING" in flat


def test_the_rule_does_not_forbid_reporting_a_genuinely_absent_tool():
    """Without this carve-out the prefix rule reproduces its own failure
    mode under a different label: the agent would be told to retry forever on
    a name that really is unregistered."""
    flat = _collapse(prompts.REASONING_PATTERNS)
    assert "on a name that is NOT listed above is a different situation" in flat
    assert "the capability may genuinely not exist" in flat


def test_builtin_tools_are_exempted_from_the_prefix_rule():
    flat = _collapse(prompts.REASONING_PATTERNS)
    assert "Built-in tools (`AskUserQuestion`, `Task`, `ToolSearch`) carry no server" in flat


def test_server_map_covers_every_server_and_every_registered_tool_once():
    """Read from the real registry, not from a copy of the prompt."""
    real = _real_registry()
    stated = _server_map_from_prompt()
    assert set(stated) == set(real), (
        f"server set differs: prompt {sorted(stated)} vs registry {sorted(real)}"
    )
    for server, names in real.items():
        assert stated[server] == names, (
            f"mcp__{server}__ differs.\n"
            f"  only in prompt:   {sorted(stated[server] - names)}\n"
            f"  only in registry: {sorted(names - stated[server])}"
        )


def test_no_tool_is_listed_under_two_servers():
    stated = _server_map_from_prompt()
    seen = {}
    for server, names in stated.items():
        for name in names:
            assert name not in seen, f"{name} listed under {seen[name]} and {server}"
            seen[name] = server


# =====================================================================
# 2 — the two phantom names
# =====================================================================
@pytest.mark.parametrize("phantom", PHANTOM_TOOL_NAMES)
def test_the_phantom_tool_names_are_gone(phantom):
    source = (REPO_ROOT / "src" / "agenticcre" / "sdk" / "prompts.py").read_text(
        encoding="utf-8"
    )
    assert phantom not in source, f"{phantom} is registered by no MCP server"


@pytest.mark.parametrize("phantom", PHANTOM_TOOL_NAMES)
def test_the_phantom_names_really_are_unregistered(phantom):
    """Keeps the test above honest. If one of these ever becomes a real tool,
    this fails and the rename above must be reconsidered."""
    registered = set().union(*_real_registry().values())
    assert phantom not in registered


@pytest.mark.parametrize("real_name", ("validate_motifs", "get_known_markers"))
def test_the_replacement_names_resolve_in_the_real_registry(real_name):
    registered = set().union(*_real_registry().values())
    assert real_name in registered


def test_the_risk_table_is_keyed_on_registered_names():
    """The risk tier is looked up by bare tool name in hooks.py and agent.py.
    A phantom key means the real tool silently falls back to MEDIUM."""
    registered = set().union(*_real_registry().values())
    table = prompts.TOOL_RISK_CLASSIFICATION
    assert table["validate_motifs"] == "MEDIUM"
    assert table["get_known_markers"] == "LOW"
    for phantom in PHANTOM_TOOL_NAMES:
        assert phantom not in table
    # Entries for tools no longer registered anywhere are the same defect.
    #
    # This check carried a carve-out for every name starting with "grelu_" or
    # "atlas_", plus "grelu_ism" by name. The carve-out was wide enough to hide
    # any future grelu_* or atlas_* phantom, and it did hide two of them until
    # #576. There is no carve-out now: every key must name a registered tool.
    # Measured on a3de84ac after #576: 34 keys, 0 unregistered.
    strays = {name for name in table if name not in registered}
    assert not strays, f"risk table keys nothing registers: {sorted(strays)}"


# =====================================================================
# 2b — the phantom names survived outside prompts.py
# =====================================================================
#: Modules that key behaviour on a bare tool name. A phantom here is silent:
#: ``get_tools_for_agent`` filters with ``tool.name in agent.tools`` and a name
#: that matches nothing drops out, so the agent is handed a shorter tool list
#: with no error. Measured before the fix: ``analysis-agent`` asked for 5 tools
#: and received 2.
TOOL_NAMING_MODULES = (
    "sdk/prompts.py",
    "sdk/agent_definitions.py",
    "sdk/execution.py",
    "sdk/client.py",
    "cli/orchestrator.py",
    "cli/mock_tools.py",
)

#: Legacy agent tool names that no MCP server registers. Empty since #576
#: removed the last two, ``grelu_ism`` and ``atlas_compute_profiles``. Neither
#: had a replacement: no registered tool returns per-position importance, and
#: none compares a design against natural cell-type expression profiles, so
#: both names were dropped from the agents rather than renamed.
#:
#: Written as a literal, so a NEW unresolvable name fails the test below
#: instead of joining a set the test computes for itself. Keep it empty.
KNOWN_UNRESOLVED_LEGACY_TOOLS = frozenset()

#: The two names #576 removed. They must not come back without a registered tool.
TOOLS_REMOVED_AS_UNREGISTERED = ("grelu_ism", "atlas_compute_profiles")


@pytest.mark.parametrize("module", TOOL_NAMING_MODULES)
@pytest.mark.parametrize("phantom", PHANTOM_TOOL_NAMES)
def test_no_module_that_keys_on_a_tool_name_carries_a_phantom(phantom, module):
    """``prompts.py`` was cleaned of these two names and the other five modules
    were not, which is why ``test_risk_classification_coverage`` went red: the
    risk table no longer held the phantoms and the agent definitions still
    named them.

    ``"motif_validate"`` stays legal as a MODULE label in
    ``sdk/tools/registry.py``. Only the modules above key on a tool name.
    """
    source = (REPO_ROOT / "src" / "agenticcre" / module).read_text(encoding="utf-8")
    assert f'"{phantom}"' not in source, (
        f"{module} names {phantom!r}, which no MCP server registers"
    )


@pytest.mark.parametrize("phantom", PHANTOM_TOOL_NAMES)
def test_the_agent_prompts_do_not_name_a_phantom_either(phantom):
    """The agent definitions carry prompt TEXT as well as a ``tools`` list, and
    the text is what the model reads. Before the fix the analysis agent's
    prompt said ``- atlas_get_markers: Get marker genes for a cell type`` and
    ``Biological validation → motif_validate``, so the model was instructed to
    call two names that resolve to nothing.

    Checked unquoted, because a prompt mentions a tool as prose. This file
    names no Python module, so a bare occurrence is always a tool reference.
    """
    source = (REPO_ROOT / "src/agenticcre/sdk/agent_definitions.py").read_text(
        encoding="utf-8"
    )
    assert phantom not in source, (
        f"sdk/agent_definitions.py tells an agent to call {phantom!r}, "
        "which no MCP server registers"
    )


def test_every_legacy_agent_tool_resolves_to_a_registered_tool():
    """The question ``test_risk_classification_coverage`` does not ask.

    That test checks the agent tools against TOOL_RISK_CLASSIFICATION, so a
    name can pass it by being added to a dict while still matching no tool.
    This one checks them against the real ``@tool()`` registry.
    """
    from agenticcre.sdk.agent_definitions import get_all_agents

    registered = set().union(*_real_registry().values())
    asked = set()
    for agent in get_all_agents().values():
        asked.update(agent.tools)

    unresolved = asked - registered
    assert unresolved == set(KNOWN_UNRESOLVED_LEGACY_TOOLS), (
        "legacy agent tool names that resolve to nothing changed.\n"
        f"  newly unresolvable: {sorted(unresolved - KNOWN_UNRESOLVED_LEGACY_TOOLS)}\n"
        f"  now resolvable:     {sorted(KNOWN_UNRESOLVED_LEGACY_TOOLS - unresolved)}"
    )


def test_every_agent_receives_every_tool_it_asks_for():
    """The count that the defect actually moved.

    ``get_tools_for_agent`` filters with ``tool.name in agent.tools``, so an
    unregistered name drops out with no error and the agent is handed a shorter
    list. Measured on e06a7281: analysis-agent asked 5 and received 2.
    After #553: 4. After #576 every agent receives all of them.
    """
    from agenticcre.sdk.agent_definitions import get_all_agents

    registered = set().union(*_real_registry().values())
    short = {
        name: sorted(set(agent.tools) - registered)
        for name, agent in get_all_agents().items()
        if set(agent.tools) - registered
    }
    assert not short, f"agents asking for tools nothing registers: {short}"


@pytest.mark.parametrize("name", TOOLS_REMOVED_AS_UNREGISTERED)
def test_the_removed_names_stay_gone_until_a_tool_registers_them(name):
    """#576 removed these two from the agents, the prompts and the risk table.

    Each may come back only together with a registered tool of that name. This
    fails either way round: if the name reappears while still unregistered, or
    if a tool registers it and nothing re-adds the agent wiring.
    """
    from agenticcre.sdk.agent_definitions import get_all_agents

    registered = set().union(*_real_registry().values())
    asked = set()
    for agent in get_all_agents().values():
        asked.update(agent.tools)

    if name in registered:
        pytest.fail(
            f"{name!r} is now a registered tool. Re-add it to the agent that "
            "needs it and to TOOL_RISK_CLASSIFICATION, then drop it from "
            "TOOLS_REMOVED_AS_UNREGISTERED."
        )
    assert name not in asked, f"{name!r} is back in an agent and still registers nothing"
    assert name not in prompts.TOOL_RISK_CLASSIFICATION


# =====================================================================
# sdk_agents.py — the retired specialists, #583
#
# `_real_registry()` globs "*_server.py" and therefore misses
# src/agenticcre/mcp/session_reports.py. The helper below reads every .py in
# that directory instead, so the universe here is the real one. Measured at
# ff75beeb: 66 through the glob, 68 in full.
# =====================================================================

#: The two names the "*_server.py" glob cannot see. The synthesis server
#: imports both, so it serves 5 tools while its own file declares 3.
TOOLS_OUTSIDE_THE_SERVER_GLOB = ("write_session_report", "read_session_report")

#: The five names #583 removed from the three retired specialists. Each may
#: come back only together with a registered tool of that name.
SPECIALIST_TOOLS_REMOVED_AS_UNREGISTERED = (
    "coda_predict",
    "coda_list_celltypes",
    "coda_optimize",
    "motif_scan",
    "motif_interpret",
)


def _every_registered_tool_name() -> set:
    """Every ``@tool()`` name under src/agenticcre/mcp/, not only ``*_server.py``."""
    names = set()
    for path in sorted(MCP_DIR.glob("*.py")):
        source = path.read_text(encoding="utf-8")
        names.update(re.findall(r'^@tool\(\s*\n?\s*"([a-z0-9_]+)"', source, re.M))
    assert names, "parsed no tool names; the parser is broken, not the source"
    return names


def _specialist_tool_lists() -> dict:
    """name -> set of bare tool names, for every ``*_SPECIALIST_TOOLS`` tuple."""
    from agenticcre import sdk_agents

    out = {}
    for attr in dir(sdk_agents):
        if not attr.endswith("_SPECIALIST_TOOLS"):
            continue
        out[attr] = {
            entry.split("__")[-1] if entry.startswith("mcp__") else entry
            for entry in getattr(sdk_agents, attr)
        }
    assert out, "found no *_SPECIALIST_TOOLS tuples; this guard stopped guarding"
    return out


def test_the_server_glob_misses_exactly_the_session_report_tools():
    """Proves the gap this section exists for, and fails if it closes quietly.

    A wrong total is how #576 and #580 came to be written against 66 names.
    If session_reports.py is renamed to match the glob, this fails and the
    constant above should go.
    """
    through_glob = set().union(*_real_registry().values())
    in_full = _every_registered_tool_name()

    assert in_full - through_glob == set(TOOLS_OUTSIDE_THE_SERVER_GLOB), (
        "the set of tools outside the '*_server.py' glob changed.\n"
        f"  newly hidden: {sorted((in_full - through_glob) - set(TOOLS_OUTSIDE_THE_SERVER_GLOB))}\n"
        f"  now visible:  {sorted(set(TOOLS_OUTSIDE_THE_SERVER_GLOB) - (in_full - through_glob))}"
    )


def test_every_retired_specialist_tool_resolves_to_a_registered_tool():
    """#583. The same defect as #553 and #576, in a file no test walked.

    The grounding tests above import ``get_all_agents`` from
    ``sdk/agent_definitions.py`` and never read ``sdk_agents.py``. Measured at
    ff75beeb before the fix: 7 unresolved asks across 5 names and 3 specialists.
    """
    registered = _every_registered_tool_name()
    short = {
        name: sorted(asked - registered)
        for name, asked in _specialist_tool_lists().items()
        if asked - registered
    }
    assert not short, f"retired specialists asking for tools nothing registers: {short}"


@pytest.mark.parametrize("name", SPECIALIST_TOOLS_REMOVED_AS_UNREGISTERED)
def test_the_removed_specialist_names_stay_gone(name):
    """Fails either way round, like its #576 counterpart above.

    Either the name returns to a specialist while still registering nothing, or
    a tool registers it and nothing re-adds the wiring.
    """
    registered = _every_registered_tool_name()
    asked = set().union(*_specialist_tool_lists().values())

    if name in registered:
        pytest.fail(
            f"{name!r} is now a registered tool. Re-add it to the specialist "
            "that needs it, then drop it from "
            "SPECIALIST_TOOLS_REMOVED_AS_UNREGISTERED."
        )
    assert name not in asked, f"{name!r} is back in a specialist and still registers nothing"


# =====================================================================
# 3 — the oracle vocabulary is not queried by keyword either
# =====================================================================
@pytest.mark.parametrize(
    "block_name", ("_GROUNDING_FETCH_ALL", "_GROUNDING_SUBSTRING")
)
def test_neither_grounding_block_prescribes_a_contains_probe_for_the_oracle(block_name):
    """The fetch-all block forbade `contains=` for Census in its first
    paragraph and then prescribed it for the oracle. Both blocks now slice by
    assay instead."""
    flat = _collapse(getattr(prompts, block_name))
    assert 'mammalian_list_celltypes(model="borzoi", assay=' in flat
    assert 'mammalian_list_celltypes(model="borzoi", contains=' not in flat


@pytest.mark.parametrize(
    "block_name", ("_GROUNDING_FETCH_ALL", "_GROUNDING_SUBSTRING")
)
def test_both_blocks_require_the_columns_check_before_quoting_filtered_count(block_name):
    """`assay=` is a no-op when the model's task table has no `assay` column,
    and `filtered_count` then equals `total_tracks` while looking sliced."""
    flat = _collapse(getattr(prompts, block_name))
    assert "Read the returned `columns` FIRST" in flat
    assert "`filtered_count` then equals `total_tracks`" in flat


@pytest.mark.parametrize(
    "block_name", ("_GROUNDING_FETCH_ALL", "_GROUNDING_SUBSTRING")
)
def test_both_blocks_require_a_denominator_before_a_refusal(block_name):
    flat = _collapse(getattr(prompts, block_name))
    assert "report the denominator you searched" in flat
    assert "A refusal argued from keyword probes alone is not grounded" in flat


def test_the_columns_rule_matches_what_the_tool_actually_returns():
    """The prose names three keys. They must be the ones the loader emits, or
    the instruction sends the agent to a field that does not exist."""
    source = (
        REPO_ROOT / "src" / "agenticcre" / "tools" / "grelu_tools.py"
    ).read_text(encoding="utf-8")
    for key in ("total_tracks", "columns", "filtered_count"):
        assert f'"{key}"' in source, f"{key} is not a key grelu list_celltypes returns"
    # And the assay filter really is skipped when the column is absent.
    assert 'if assay is not None and "assay" in df.columns:' in source


def test_no_unbounded_enumeration_directive():
    """A "re-call with max_rows at least filtered_count" directive would ask
    for a multi-megabyte return; the harness already refused a 98,903-char
    Census return at roughly an eighth that size."""
    for block_name in ("_GROUNDING_FETCH_ALL", "_GROUNDING_SUBSTRING"):
        flat = _collapse(getattr(prompts, block_name))
        assert "max_rows at least" not in flat
        assert "max_rows=filtered_count" not in flat


# =====================================================================
# 4 — the objective table's provenance
# =====================================================================
def test_the_objective_table_names_its_single_benchmark():
    flat = _collapse(prompts.EXPERIMENT_OBJECTIVE_TABLE)
    assert "rests on ONE benchmark" in flat
    assert "No mammalian equivalent has been run" in flat


def test_the_mhb_imaging_numbers_may_not_justify_a_mammalian_objective():
    """One benchmark run was a mouse hepatocyte Borzoi RNA task with no microscope."""
    flat = _collapse(prompts.EXPERIMENT_OBJECTIVE_TABLE)
    assert 'Do NOT justify a mammalian objective with the MHB numbers' in flat
    assert '"4/24 off-targets"' in flat


def test_the_provenance_note_does_not_contradict_the_grelu_convention():
    """The source commit added a `human / mouse -> log_gap` row. main's
    GRELU_OBJECTIVE_GUIDANCE says mammalian gReLU uses objective="difference",
    so that row would have shipped a contradiction. It is not ported."""
    table = prompts.EXPERIMENT_OBJECTIVE_TABLE
    assert "| human / mouse (any readout) | log_gap" not in table
    assert 'use objective="difference" by default' in _collapse(table)


# =====================================================================
# Zebrafish grounding: a denominator, and the checkpoint by name
# =====================================================================
def _zebrafish_context() -> str:
    return _collapse(prompts.ORGANISM_CONTEXT["zebrafish"]["context"])


def test_zebrafish_has_a_grounding_block():
    """apply_celltype_resolution_mode's end_anchor covers only human and
    mouse, so zebrafish had no grounding block at all."""
    assert "### Grounding (MANDATORY before you name a target, refuse a target" in (
        prompts.ORGANISM_CONTEXT["zebrafish"]["context"]
    )


def test_zebrafish_absence_claims_need_a_denominator():
    flat = _zebrafish_context()
    assert "report the denominator you actually inspected" in flat
    assert "takes ONE stage per call" in flat


def test_zebrafish_grounding_demands_the_checkpoint_name_in_every_report():
    flat = _zebrafish_context()
    assert "Name the checkpoint in every reported score" in flat
    assert 'Never report the fused name "DanioDecima" or "Decima/DanioDecima"' in flat


def test_the_reporting_rule_does_not_outlaw_the_parameter_value():
    """`model="daniodecima"` is a legal argument on the tool schemas. A
    blanket ban would contradict them."""
    flat = _zebrafish_context()
    assert '`model="daniodecima"` stays a legal PARAMETER value' in flat
    assert "this rule is about REPORTING, not about the argument you pass" in flat


def test_the_zebrafish_grounding_does_not_hardcode_one_checkpoints_head_count():
    """main renders this context per configured checkpoint. Writing Zebrahub's
    304 heads and 10 timepoints into it would state the wrong numbers under a
    DanioCell configuration."""
    raw = prompts._ZEBRAFISH_CONTEXT_TEMPLATE
    grounding = raw.split("### Grounding", 1)[1].split("Common early", 1)[0]
    assert "304" not in grounding
    assert "10 timepoints" not in grounding
    assert "18hpf" not in grounding
