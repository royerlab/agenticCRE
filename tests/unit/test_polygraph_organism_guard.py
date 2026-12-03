"""Species guard for the two naturalness / OOD checks.

A benchmark run scored HUMAN designs against ZEBRAFISH references and reported
the result as a valid measurement, labelled ``reference_available: true,
simulated_reference: false``. Every reference set in
``agenticcre.polygraph.reference.REFERENCE_SETS`` is GRCz11 / DanioDecima;
there is no human or mouse asset.

This is a DIFFERENT mechanism from the fail-closed asset probe, which asks
whether the reference FILE loads. A present zebrafish TSV passes that probe.

Two tools carry the defect, and they are ONE estimator, not two axes:
``polygraph_score`` calls ``quick_ood_score`` and returns
``1.0 - ood_percentile/100``. In the affected arms it ran against two
DIFFERENT zebrafish references (``quick_ood_score`` on ``decima_fullwindow``,
``polygraph_score`` on ``zebrafish_cre_catalog``), so "both checks agree" is
one estimator measured against two zebrafish distributions.

The call shape that produced the defect is ``{"sequences": [...]}`` -- no
``reference_set``, no ``organism`` -- through the MCP handler. The tests that
reproduce that shape fail on unpatched source for a wrong VALUE (a missing
species label), not for a missing keyword. A test that only pins the new
signature proves nothing: the end-to-end defect survives it going green.
"""

import inspect
import json
import re
import sys

import pytest

from agenticcre.mcp.analysis_server import (
    polygraph_score_mcp,
    quick_ood_score_mcp,
)
from agenticcre.polygraph import reference as ref_mod
from agenticcre.sdk.tools import polygraph_tools


# Two HUMAN design sequences, verbatim from the affected run. Sequence 0 is
# GC 0.615 and scored the BEST naturalness in its panel, 0.500 -- the GC gap
# does not drive the percentile, so this is not a composition artefact.
HUMAN_SEQ0 = (
    "CCCTGCCATCTCTCCTCTCCTCAAATGTCCCTGCAGTGTGAACCCCGGCCTTGAGGCTGGGAGCAGG"
    "GAGGCCAAGAGAGGAAGCTGTACTCCGCCTAGCTCCTGGCTGTCAGCACCCATGGCTGGCAGGATTG"
    "CCACAAACTCTGGCGCTCTAAAGGCTGATAAAGCCCCACAGCCTGCACGTCTGGAGCCTGGGCCTC"
)
HUMAN_SEQ1 = (
    "GAATTGTGAGCGTGCTTCCTGGGGTCACATTCCGTGCTGAAGAGCCCCTCTTCAAGGCCTCGGTTGG"
    "CGCCAATGTCTTTTTAGGAACCAAGCCTCTAATTTTAGTGTCCCAGCCTTGACACCTTCTCAAAATA"
    "GCTCCCTGTTTTCTCTTGTGTCCCTGGCCCTTCCTTGGAGAAGGTGAACCCCCTGCATCCCCGTGA"
)
AFFECTED_SEQUENCES = [HUMAN_SEQ0, HUMAN_SEQ1]


def _payload(mcp_result):
    """Unwrap an MCP content envelope into the tool's JSON payload."""
    return json.loads(mcp_result["content"][0]["text"])


# ---------------------------------------------------------------------------
# The agent-facing tool schemas.
#
# These are the tests that make the guard reachable at all. A Python-level
# guard is inert without them: the affected run called both tools through the
# MCP handler, neither schema advertised an organism field, so the argument was
# always absent and the guard's species conjunct never held.
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "tool_obj,tool_name",
    [
        (polygraph_score_mcp, "polygraph_score"),
        (quick_ood_score_mcp, "quick_ood_score"),
    ],
)
def test_mcp_schema_requires_organism(tool_obj, tool_name):
    schema = tool_obj.input_schema
    assert "organism" in schema["properties"], (
        f"{tool_name} does not advertise organism, so an agent cannot declare "
        f"it. Advertised: {sorted(schema['properties'])}")
    assert "organism" in schema["required"], (
        f"{tool_name} advertises organism but does not require it")
    assert set(schema["properties"]["organism"]["enum"]) == {
        "zebrafish", "human", "mouse"}


@pytest.mark.parametrize("tool_obj", [polygraph_score_mcp, quick_ood_score_mcp])
def test_mcp_schema_organism_description_states_both_facts(tool_obj):
    """The field is ambiguous without both: whose organism it is, and that
    every reference set is zebrafish. An agent that reads it as the reference
    set's species would declare zebrafish for a human design."""
    text = tool_obj.input_schema["properties"]["organism"]["description"].lower()
    assert "design" in text, "must say the field is the DESIGN's organism"
    assert "not the species of the reference set" in text
    assert "zebrafish" in text


def test_polygraph_tool_schema_parity_with_analysis_server():
    """POLYGRAPH_TOOL_SCHEMAS and the analysis_server @tool schemas describe
    the same tools and must not diverge.

    No such binding existed, which is why a schema fix applied to one list and
    not the other was invisible. The legacy list feeds `--engine legacy`;
    analysis_server feeds the live agent.
    """
    from agenticcre.mcp import analysis_server

    server_tools = {
        "polygraph_score": analysis_server.polygraph_score_mcp,
        "compare_naturalness": analysis_server.compare_naturalness_mcp,
    }
    legacy = {s["name"]: s for s in polygraph_tools.POLYGRAPH_TOOL_SCHEMAS}

    for name, tool_obj in server_tools.items():
        assert name in legacy, f"{name} missing from POLYGRAPH_TOOL_SCHEMAS"
        legacy_schema = legacy[name]["input_schema"]
        server_schema = tool_obj.input_schema
        assert set(legacy_schema["properties"]) == set(
            server_schema["properties"]), f"{name}: property sets diverge"
        assert set(legacy_schema["required"]) == set(
            server_schema["required"]), f"{name}: required sets diverge"


# ---------------------------------------------------------------------------
# The call shape that produced the defect: {"sequences": [...]} and nothing
# else. Red on unpatched source for a wrong VALUE, not a missing keyword.
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_undeclared_organism_is_labelled_zebrafish(monkeypatch):
    """With no organism declared, the payload must name the reference species
    and mark the number unverified.

    Unpatched, this payload held {scores, mean_naturalness, n_sequences,
    reference_set, reference_available: true, simulated_reference: false,
    distribution} and no species field anywhere, so a naturalness of 0.5 on a
    human design read as a validated measurement.
    """
    from agenticcre.polygraph import scoring

    def fake_engine(sequences, reference_set="zebrafish_cre_catalog", **kw):
        # The recorded numbers for these two sequences, verbatim.
        return {
            "per_sequence": [
                {"sequence_idx": 0, "kmer_knn_distance": 0.095734,
                 "nearest_ref_distance": 0.095114, "gc_content": 0.615,
                 "ood_percentile": 50.0},
                {"sequence_idx": 1, "kmer_knn_distance": 0.096335,
                 "nearest_ref_distance": 0.095252, "gc_content": 0.53,
                 "ood_percentile": 69.4},
            ],
            "summary": {"n_sequences": 2},
            "reference_set": reference_set,
        }

    monkeypatch.setattr(scoring, "quick_ood_score", fake_engine)

    parsed = _payload(
        await polygraph_score_mcp.handler({"sequences": AFFECTED_SEQUENCES}))

    # The recorded value is reproduced, so this is the same code path.
    assert parsed["scores"][0]["naturalness"] == 0.5
    # ... and it is now labelled.
    assert parsed.get("reference_organism") == "zebrafish"
    assert parsed.get("organism_verified") is False
    assert parsed.get("organism_caveat"), "an unverified score needs a caveat"


@pytest.mark.asyncio
async def test_quick_ood_score_undeclared_is_labelled_zebrafish(monkeypatch):
    """quick_ood_score is the prompt-designated primary check and carried the
    same defect: it returned an ood_percentile with payload keys
    ['k', 'n_neighbors', 'per_sequence', 'reference_set', 'summary'] and no
    species field."""
    pytest.importorskip("polygraph")  # Genentech polygraph pkg
    import numpy as np

    from agenticcre.polygraph import scoring

    # Pre-seed the module caches so the real function runs on a tiny in-memory
    # reference instead of a 20k-row TSV and a ~120 s null build.
    monkeypatch.setitem(
        scoring._ref_kmer_cache, "decima_fullwindow_k6",
        np.random.RandomState(0).rand(40, 4096) / 4096.0)
    monkeypatch.setitem(
        scoring._ref_seq_cache, "decima_fullwindow", ["ACGT" * 50] * 40)
    monkeypatch.setitem(
        scoring._ref_self_dist_cache, "decima_fullwindow_k6_nn10",
        np.linspace(0.0, 0.01, 100))

    parsed = _payload(
        await quick_ood_score_mcp.handler({"sequences": AFFECTED_SEQUENCES}))

    assert parsed["reference_set"] == "decima_fullwindow"
    assert parsed.get("reference_organism") == "zebrafish"
    assert parsed.get("organism_verified") is False
    assert parsed.get("organism_caveat"), "an unverified score needs a caveat"


# ---------------------------------------------------------------------------
# The refusal path. On unpatched source these fail with "TypeError: unexpected
# keyword argument 'organism'", i.e. for a missing API rather than a wrong
# value, so they are NOT the red proof for this defect -- the two tests above
# are. They lock the behaviour in place once the keyword exists.
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_polygraph_score_refuses_a_human_design():
    """A declared human design must get no naturalness number at all."""
    parsed = _payload(
        await polygraph_score_mcp.handler(
            {"sequences": [HUMAN_SEQ0], "organism": "human"}))

    assert parsed["scores"] == []
    assert parsed["reference_available"] is False
    assert parsed["organism_verified"] is False
    assert parsed["reference_organism"] == "zebrafish"
    assert parsed["requested_organism"] == "human"
    assert "zebrafish" in parsed.get("error", "").lower()
    # No naturalness NUMBER may survive anywhere in the payload. The word
    # itself appears in the refusal prose, so match on keys, not on text.
    numeric = {key for key in parsed
               if "naturalness" in key and key != "naturalness_unavailable_reason"}
    assert not numeric, f"a naturalness value survived the refusal: {numeric}"


@pytest.mark.asyncio
async def test_quick_ood_score_refuses_a_human_design():
    """A declared human design must get no ood_percentile."""
    parsed = _payload(
        await quick_ood_score_mcp.handler(
            {"sequences": [HUMAN_SEQ0], "organism": "human"}))

    assert parsed["per_sequence"] == []
    assert parsed["organism_verified"] is False
    assert parsed["reference_organism"] == "zebrafish"
    assert "zebrafish" in parsed.get("error", "").lower()
    assert "ood_percentile" not in json.dumps(parsed)


@pytest.mark.asyncio
async def test_the_refusal_does_not_need_the_engine_package():
    """The refusal must not import the Genentech ``polygraph`` package.

    That package is an optional dependency: present in the HPC gReLu env,
    absent on a CI runner. ``quick_ood_score`` imported it as its first
    statement, three lines above the guard, so a declared human design raised
    ``ModuleNotFoundError`` instead of returning the refusal. The test above
    could not see it, because on HPC the import it must not reach succeeds.

    Blocking the package here makes the check fire on both machines. Without
    the fix in ``polygraph/scoring.py`` this test fails on HPC too.
    """
    blocked = {k: None for k in ("polygraph", "polygraph.sequence")}
    saved = {k: sys.modules.get(k) for k in blocked}
    sys.modules.update(blocked)
    try:
        parsed = _payload(
            await quick_ood_score_mcp.handler(
                {"sequences": [HUMAN_SEQ0], "organism": "human"}))
    finally:
        for key, value in saved.items():
            if value is None:
                sys.modules.pop(key, None)
            else:
                sys.modules[key] = value

    assert parsed["per_sequence"] == []
    assert parsed["ood_unavailable_reason"] == "species_mismatch"
    assert parsed["organism_verified"] is False
    assert "ood_percentile" not in json.dumps(parsed)


@pytest.mark.asyncio
async def test_species_mismatch_reason_is_machine_readable():
    """``scores == []`` on a species mismatch otherwise looks identical to a
    run where naturalness was never checked, because the result-extraction
    sites all gate on ``if scores:`` and sdk/qc.py re-normalizes the
    naturalness weight away."""
    parsed = _payload(
        await polygraph_score_mcp.handler(
            {"sequences": [HUMAN_SEQ0], "organism": "mouse"}))
    assert parsed["naturalness_unavailable_reason"] == "species_mismatch"


# ---------------------------------------------------------------------------
# The vocabulary. The one species that HAS an asset must not be told its asset
# is missing, and a filter that matched nothing would do exactly that.
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("spelling", [
    "zebrafish", "Danio", "Danio rerio", "Danio rerio (zebrafish)",
    "zebra fish", "GRCz11 zebrafish", "danio_rerio", "GRCz11",
])
def test_zebrafish_synonyms_resolve_to_the_zebrafish_asset(spelling):
    """Each of these names the species with the only reference asset in the
    repo. A lower-cased pass-through would make each of them return
    "No <name> naturalness reference exists"."""
    assert ref_mod.normalize_organism(spelling) == "zebrafish"

    guard = ref_mod.check_reference_organism("zebrafish_cre_catalog", spelling)
    assert guard["organism_verified"] is True
    assert "error" not in guard


@pytest.mark.parametrize("spelling", [
    "human", "Homo sapiens", "hg38", "GRCh38",
    "mouse", "Mus musculus", "mm10", "GRCm39",
])
def test_every_mammalian_alias_is_refused(spelling):
    """The other half of the vocabulary. A guard that fired on nothing would
    pass every one of these, and a zero from a dead alias table looks exactly
    like a zero from clean data."""
    canonical = ref_mod.normalize_organism(spelling)
    assert canonical in ("human", "mouse")
    guard = ref_mod.check_reference_organism("zebrafish_cre_catalog", spelling)
    assert guard["organism_verified"] is False
    assert guard["unavailable_reason"] == "species_mismatch"


def test_unrecognised_organism_names_the_vocabulary():
    """An unrecognised spelling is a caller error. Reporting it as "no
    reference exists for X" would assert an absence that was never checked."""
    guard = ref_mod.check_reference_organism("zebrafish_cre_catalog", "axolotl")
    assert guard["unavailable_reason"] == "unrecognised_organism"
    for name in ref_mod.SUPPORTED_ORGANISMS:
        assert name in guard["error"]
    assert "no reference" not in guard["error"].lower()


def test_an_undeclared_organism_scores_with_a_caveat_rather_than_refusing():
    """The guard must not refuse a call that simply did not declare. Both
    in-repo Python callers omit organism, and a refusal would turn them into
    hard failures."""
    guard = ref_mod.check_reference_organism("zebrafish_cre_catalog", None)
    assert "error" not in guard
    assert guard["organism_verified"] is False
    assert guard["caveat"]


def test_a_custom_tsv_has_no_recorded_organism():
    """A path is not a REFERENCE_SETS key, so the species is unknown rather
    than mismatched. Refusing here would block a legitimate custom reference."""
    guard = ref_mod.check_reference_organism("/tmp/my_refs.tsv", "human")
    assert guard["reference_organism"] is None
    assert "error" not in guard
    assert guard["caveat"]


def test_every_bundled_reference_set_declares_an_organism():
    """Read the full universe from the source, not from a copied list. A set
    added without an organism key would silently never be species-checked."""
    for name, entry in ref_mod.REFERENCE_SETS.items():
        assert entry.get("organism") == "zebrafish", (
            f"{name} has no organism key, so it cannot be species-checked")
        assert ref_mod.get_reference_organism(name) == "zebrafish"


def test_organism_is_optional_in_both_python_signatures():
    """The requirement lives in the two tool schemas, not in Python. A
    mandatory Python parameter would turn the in-repo positional callers into
    hard failures."""
    from agenticcre.polygraph.scoring import quick_ood_score

    for fn in (polygraph_tools.polygraph_score, quick_ood_score):
        param = inspect.signature(fn).parameters["organism"]
        assert param.default is None, f"{fn.__name__}: organism must default to None"


def test_prompts_say_mammalian_naturalness_is_unavailable():
    """An unexplained refusal is indistinguishable from a tool failure, and
    the predictable move is to retry or to lean on whichever number still came
    back."""
    from agenticcre.sdk import prompts
    from agenticcre import sdk_agents

    for text in (prompts.ORCHESTRATOR_SYSTEM_PROMPT,
                 sdk_agents.ANALYSIS_SPECIALIST_PROMPT):
        low = text.lower()
        assert "no mammalian naturalness reference" in low, (
            "the prompt does not state the coverage gap")
        assert "coverage gap" in low


# ---------------------------------------------------------------------------
# The LIVE prompt. The three prose sites above are:
#   sdk/prompts.py            ORCHESTRATOR_SYSTEM_PROMPT   — live
#   sdk_agents.py             ANALYSIS_SPECIALIST_PROMPT   — RETIRED
#   sdk/agent_definitions.py  VALIDATION_AGENT             — legacy config
#
# sdk_agents.py marks the specialists retired: only three role agents are
# active. The agent that actually calls both tools is the comp-biologist,
# whose live prompt is COMP_BIOLOGIST_AGENT_PROMPT. Its Step 4 was left telling
# the agent the two checks "test different things" and said nothing about the
# refusal, so the guard reached the agent as an unexplained tool failure.
# These tests pin the live surface.
# ---------------------------------------------------------------------------

def _live_comp_biologist_prompt() -> str:
    """Whitespace-collapsed text of the prompt the running agent is given."""
    from agenticcre import sdk_agents

    return " ".join(sdk_agents.COMP_BIOLOGIST_AGENT_PROMPT.split())


def test_live_comp_biologist_prompt_states_the_mammalian_gap():
    """The refusal must not read to the running agent as a tool failure.

    Asserted on COMP_BIOLOGIST_AGENT_PROMPT specifically, not on
    ANALYSIS_SPECIALIST_PROMPT: an edit to the retired specialist is invisible
    to every live run, so a test that accepts either site cannot tell a shipped
    fix from an inert one.
    """
    flat = _live_comp_biologist_prompt()

    assert "no human or mouse naturalness asset" in flat
    assert "NOT a tool failure" in flat
    assert "do not retry" in flat
    # The two machine-readable reason keys the agent must recognise, so it can
    # record them instead of inventing a number.
    assert "naturalness_unavailable_reason" in flat
    assert "ood_unavailable_reason" in flat


def test_live_comp_biologist_prompt_no_longer_calls_the_two_checks_independent():
    """One estimator, two zebrafish references — not two axes.

    ``polygraph_score`` returns ``1 - ood_percentile/100`` from
    ``quick_ood_score``'s engine. The old Step 4 told the agent they "test
    different things" and that a divergence "is itself diagnostic", and one arm
    justified a revise decision on their agreement.
    """
    flat = _live_comp_biologist_prompt()

    assert "they test different things" not in flat
    assert "ONE estimator, not two independent axes" in flat
    assert "1 - ood_percentile/100" in flat
    assert "both reference sets are zebrafish" in flat


def test_the_one_estimator_claim_matches_the_implementation():
    """Non-vacuity for the two tests above: the prompt's formula is real.

    A prose assertion pins the token, not the claim. This reads the formula off
    the source instead, so the prompt cannot drift away from the code without a
    second test going red. It passes on both sides of the prompt edit on
    purpose; it is the anchor, not the evidence.
    """
    import inspect

    from agenticcre.sdk.tools import polygraph_tools

    body = inspect.getsource(polygraph_tools.polygraph_score)
    assert "quick_ood_score(" in body, "polygraph_score no longer wraps the engine"
    assert '1.0 - s["ood_percentile"] / 100.0' in body, (
        "the naturalness formula changed; the prompt's "
        "'1 - ood_percentile/100' claim must be re-derived")


# Verbs that mark a sentence as an instruction about what goes INTO a
# compute_qc_score call. A sentence that only refers to the result of an
# earlier call ("if the last ``compute_qc_score`` returned FAIL, write a
# ``gate_cleared_reason`` line") carries none of them, and the identifiers it
# names belong to the report, not to the tool's argument list.
#
# "call" is deliberately absent: the prompt heading "Never disagree silently
# with your own last tool call" would drag the gate sentence back in.
_ARGUMENT_CUE = re.compile(
    r"\b(pass|passes|passed|passing"
    r"|omit|omits|omitted|omitting"
    r"|forward|forwards|forwarded|forwarding"
    r"|supply|supplies|supplied|supplying"
    r"|provide|provides|provided|providing)\b",
    re.IGNORECASE,
)

# Sentence boundary, kept from #607. A terminator followed by whitespace does
# not fire inside a decimal ("GC outside [0.30, 0.70]") or inside a dotted
# identifier, both of which the earlier ``[^.]*\.`` span split on.
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")

# A markdown heading carries no terminator, so it merges into the sentence
# below it and donates its identifiers to that sentence. Headings in this
# prompt are labels, not instructions, so dropping them loses no instruction
# and removes a false positive. The cost is that an argument instruction
# written entirely inside a heading would go unread.
_MARKDOWN_HEADING = re.compile(r"^[ \t]*#{1,6}[ \t].*$", re.MULTILINE)


def _compute_qc_score_argument_instructions(prompt: str) -> list:
    """Sentences of ``prompt`` that instruct the agent on compute_qc_score args.

    A sentence qualifies when it names ``compute_qc_score`` AND carries an
    argument-passing verb. The whole prompt is read, not one section: an
    instruction that claims a parameter is wrong wherever it is written.
    """
    body = _MARKDOWN_HEADING.sub("", prompt)
    return [
        sentence
        for sentence in _SENTENCE_SPLIT.split(body)
        if re.search(r"\bcompute_qc_score\b", sentence)
        and _ARGUMENT_CUE.search(sentence)
    ]


def test_the_prompt_never_names_a_compute_qc_score_field_that_does_not_exist():
    """Check the prompt's QC call instructions against the live schema.

    The upstream version told the agent to forward the refusal reason to
    ``compute_qc_score`` as a parameter the tool did not have, which would
    send the agent at an argument the tool rejects.

    Derived from the live schema rather than asserted as a constant: any
    ``compute_qc_score`` field the prompt names must be one the tool accepts.
    That identifier is no longer a reproduction case: commit 358aec49 added
    ``naturalness_unavailable_reason`` to the tool, after this test landed.
    Construct a field the tool genuinely lacks to exercise this guard.

    Scoped by MEANING, not by location. #607 read only the Step 4 section,
    because the Step 5 gate sentence names ``compute_qc_score`` and
    ``gate_cleared_reason`` in one sentence (issue #604). That excluded the
    gate sentence by where it sits, so a result-referencing sentence written
    inside Step 4 failed the same way, and an argument instruction written
    outside Step 4 went unread. Selecting on the argument-passing verb closes
    both.
    """
    from agenticcre.mcp import analysis_server
    from agenticcre import sdk_agents

    accepted = set(
        analysis_server.compute_qc_score_mcp.input_schema["properties"])
    assert accepted, "compute_qc_score advertises no properties"

    instructions = _compute_qc_score_argument_instructions(
        sdk_agents.COMP_BIOLOGIST_AGENT_PROMPT)
    # Non-vacuity, first half: a filter that matches nothing cannot guard
    # anything. If a rewrite drops every argument instruction, or rewords one
    # past _ARGUMENT_CUE, this goes red instead of passing on an empty loop.
    assert instructions, (
        "no compute_qc_score argument instruction found in the prompt; "
        "either the instruction was removed or _ARGUMENT_CUE no longer "
        "matches how it is worded")

    fields = set(re.findall(r"``([a-z_][a-z_0-9]*)``", "\n".join(instructions)))
    fields.discard("compute_qc_score")
    # Non-vacuity, second half, kept from #607: an instruction that names no
    # field at all would satisfy the subset check below for free.
    assert fields, "the argument instructions should name a compute_qc_score input"
    assert fields <= accepted, (
        f"the prompt names unsupported compute_qc_score inputs "
        f"{sorted(fields - accepted)}. The tool accepts {sorted(accepted)}")
