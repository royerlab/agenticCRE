"""Species guard for the two naturalness / OOD checks (defect D14).

Run3 (2026-08-02) scored HUMAN designs against ZEBRAFISH references and
reported the result as a valid measurement. Three arms are affected:
armA_X1_rep00, armA_X3_rep00, armA_X4_rep00. Every reference set in
``agenticcre.polygraph.reference.REFERENCE_SETS`` is GRCz11 / DanioDecima;
there is no human or mouse asset.

Two tools carry the defect, and they are ONE estimator, not two axes:
``polygraph_score`` calls ``quick_ood_score`` and returns
``1.0 - ood_percentile/100``. In these arms it ran against two DIFFERENT
zebrafish references (``quick_ood_score`` on ``decima_fullwindow``,
``polygraph_score`` on ``zebrafish_cre_catalog``), so "both checks agree" is
one estimator measured against two zebrafish distributions.

The verbatim Run3 call shape is ``{"sequences": [...]}`` — no
``reference_set``, no ``organism`` — through the MCP handler. The tests that
reproduce that shape fail on unpatched source for a wrong VALUE (a missing
species label), not for a missing keyword. A test that only pins the new
signature proves nothing: the end-to-end defect survives it going green.
"""

import inspect
import json

import pytest

from agenticcre.mcp.analysis_server import (
    polygraph_score_mcp,
    quick_ood_score_mcp,
)
from agenticcre.polygraph import reference as ref_mod
from agenticcre.sdk.tools import polygraph_tools


# armA_X3_rep00 sequences 0 and 1, verbatim from the Run3 digest
# (results/run4-triage/digests/armA_X3_rep00.json, tool_call index 130/132;
# the digest truncates sequence 2, so only the two complete ones are used).
# These are HUMAN designs. Sequence 0 is GC 0.615 and scored the BEST
# naturalness in its panel, 0.500 — the GC gap does not drive the percentile.
X3_SEQ0 = (
    "CCCTGCCATCTCTCCTCTCCTCAAATGTCCCTGCAGTGTGAACCCCGGCCTTGAGGCTGGGAGCAGG"
    "GAGGCCAAGAGAGGAAGCTGTACTCCGCCTAGCTCCTGGCTGTCAGCACCCATGGCTGGCAGGATTG"
    "CCACAAACTCTGGCGCTCTAAAGGCTGATAAAGCCCCACAGCCTGCACGTCTGGAGCCTGGGCCTC"
)
X3_SEQ1 = (
    "GAATTGTGAGCGTGCTTCCTGGGGTCACATTCCGTGCTGAAGAGCCCCTCTTCAAGGCCTCGGTTGG"
    "CGCCAATGTCTTTTTAGGAACCAAGCCTCTAATTTTAGTGTCCCAGCCTTGACACCTTCTCAAAATA"
    "GCTCCCTGTTTTCTCTTGTGTCCCTGGCCCTTCCTTGGAGAAGGTGAACCCCCTGCATCCCCGTGA"
)
RUN3_SEQUENCES = [X3_SEQ0, X3_SEQ1]


def _payload(mcp_result):
    """Unwrap an MCP content envelope into the tool's JSON payload."""
    return json.loads(mcp_result["content"][0]["text"])


# ---------------------------------------------------------------------------
# A1 / A2 — the agent-facing tool schemas.
#
# These are the tests that make the guard reachable at all. A Python-level
# guard is inert without them: Run3 called both tools through the MCP
# handler, neither schema advertised an organism field, so the argument was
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
    """Both @tool schemas must require organism with the 3-species enum.

    Measured on unpatched source: polygraph_score advertised properties
    ['reference_set', 'sequences'] with required ['sequences'], and
    quick_ood_score ['k', 'reference_set', 'sequences'] with required
    ['sequences'].
    """
    schema = tool_obj.input_schema
    assert "organism" in schema["properties"], (
        f"{tool_name} does not advertise organism, so the agent cannot "
        f"declare it and the species guard is unreachable. Advertised: "
        f"{sorted(schema['properties'])}"
    )
    assert "organism" in schema["required"], (
        f"{tool_name} advertises organism but does not require it; an "
        f"undeclared organism reaches the zebrafish reference unlabelled. "
        f"Required: {schema['required']}"
    )
    assert set(schema["properties"]["organism"]["enum"]) == {
        "zebrafish",
        "human",
        "mouse",
    }


@pytest.mark.parametrize(
    "tool_obj", [polygraph_score_mcp, quick_ood_score_mcp]
)
def test_mcp_schema_organism_description_states_both_facts(tool_obj):
    """The organism description must carry two facts.

    Protected token 1 ("zebrafish"): every reference set here is zebrafish.
    Protected token 2 ("design"): the field is the organism of the DESIGN,
    not of the reference set. Dropping either half reopens the Run3 reading,
    in which a zebrafish number was taken as species-appropriate.
    """
    desc = tool_obj.input_schema["properties"]["organism"]["description"]
    assert "ZEBRAFISH" in desc.upper()
    assert "design" in desc.lower()


def test_polygraph_tool_schema_parity_with_analysis_server():
    """POLYGRAPH_TOOL_SCHEMAS and the analysis_server @tool schemas must
    advertise the same fields for the same tool.

    No such binding existed. That is why a schema fix applied to one list
    and not the other was invisible to CI. The legacy list feeds only
    ``--engine legacy`` (sdk/tools/registry.py:254-269); analysis_server
    feeds the live agent.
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
            server_schema["properties"]
        ), f"{name}: property sets diverge"
        assert set(legacy_schema["required"]) == set(
            server_schema["required"]
        ), f"{name}: required sets diverge"


# ---------------------------------------------------------------------------
# The verbatim Run3 call shape: {"sequences": [...]} and nothing else.
# Red on unpatched source for a wrong VALUE, not a missing keyword.
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_run3_shape_polygraph_score_is_labelled_zebrafish(monkeypatch):
    """With no organism declared, the payload must name the reference
    species and mark the number unverified.

    Unpatched, this payload held {scores, mean_naturalness, n_sequences,
    reference_set, reference_available: true, simulated_reference: false,
    distribution} and no species field anywhere, so naturalness 0.5 on a
    human design read as a validated measurement.
    """
    from agenticcre.polygraph import scoring

    def fake_engine(sequences, reference_set="zebrafish_cre_catalog", **kw):
        # The Run3 numbers for these two sequences, verbatim.
        return {
            "per_sequence": [
                {
                    "sequence_idx": 0,
                    "kmer_knn_distance": 0.095734,
                    "nearest_ref_distance": 0.095114,
                    "gc_content": 0.615,
                    "ood_percentile": 50.0,
                },
                {
                    "sequence_idx": 1,
                    "kmer_knn_distance": 0.096335,
                    "nearest_ref_distance": 0.095252,
                    "gc_content": 0.53,
                    "ood_percentile": 69.4,
                },
            ],
            "summary": {"n_sequences": 2},
            "reference_set": reference_set,
        }

    monkeypatch.setattr(scoring, "quick_ood_score", fake_engine)

    parsed = _payload(
        await polygraph_score_mcp.handler({"sequences": RUN3_SEQUENCES})
    )

    # The Run3 value is reproduced, so this is the same code path.
    assert parsed["scores"][0]["naturalness"] == 0.5
    # ... and it is now labelled.
    assert parsed.get("reference_organism") == "zebrafish"
    assert parsed.get("organism_verified") is False
    assert parsed.get("organism_caveat"), "an unverified score needs a caveat"


@pytest.mark.asyncio
async def test_run3_shape_quick_ood_score_is_labelled_zebrafish(monkeypatch):
    """quick_ood_score is the prompt-designated primary check and carried
    the same defect: on the Run3 human sequences it returned ood_percentile
    82.2 / 74.6 / 85.0 with payload keys ['k', 'n_neighbors',
    'per_sequence', 'reference_set', 'summary'] and no species field.
    """
    pytest.importorskip("polygraph")  # Genentech polygraph pkg
    import numpy as np

    from agenticcre.polygraph import scoring

    # Pre-seed the module caches so the real function runs on a tiny
    # in-memory reference instead of a 20k-row TSV and a ~120 s null build.
    monkeypatch.setitem(
        scoring._ref_kmer_cache,
        "decima_fullwindow_k6",
        np.random.RandomState(0).rand(40, 4096) / 4096.0,
    )
    monkeypatch.setitem(
        scoring._ref_seq_cache, "decima_fullwindow", ["ACGT" * 50] * 40
    )
    monkeypatch.setitem(
        scoring._ref_self_dist_cache,
        "decima_fullwindow_k6_nn10",
        np.linspace(0.0, 0.01, 100),
    )

    parsed = _payload(
        await quick_ood_score_mcp.handler({"sequences": RUN3_SEQUENCES})
    )

    assert parsed["reference_set"] == "decima_fullwindow"
    assert parsed.get("reference_organism") == "zebrafish"
    assert parsed.get("organism_verified") is False
    assert parsed.get("organism_caveat"), "an unverified score needs a caveat"


# ---------------------------------------------------------------------------
# The refusal path. NOTE: on unpatched source these fail with
# "TypeError: unexpected keyword argument 'organism'", i.e. for a missing
# API rather than a wrong value, so they are NOT the red proof for this
# defect — the four tests above are. They lock the behaviour in place once
# the keyword exists.
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_polygraph_score_refuses_a_human_design():
    """A declared human design must get no naturalness number at all."""
    parsed = _payload(
        await polygraph_score_mcp.handler(
            {"sequences": [X3_SEQ0], "organism": "human"}
        )
    )

    assert parsed["scores"] == []
    assert parsed["reference_available"] is False
    assert parsed["organism_verified"] is False
    assert parsed["reference_organism"] == "zebrafish"
    assert parsed["requested_organism"] == "human"
    assert "zebrafish" in parsed.get("error", "").lower()
    # No naturalness NUMBER may survive anywhere in the payload. The word
    # itself appears in the refusal prose, so match on keys, not on text.
    numeric = {
        key
        for key in parsed
        if "naturalness" in key and key != "naturalness_unavailable_reason"
    }
    assert not numeric, f"a naturalness value survived the refusal: {numeric}"


@pytest.mark.asyncio
async def test_quick_ood_score_refuses_a_human_design():
    """A declared human design must get no ood_percentile."""
    parsed = _payload(
        await quick_ood_score_mcp.handler(
            {"sequences": [X3_SEQ0], "organism": "human"}
        )
    )

    assert parsed["per_sequence"] == []
    assert parsed["organism_verified"] is False
    assert parsed["reference_organism"] == "zebrafish"
    assert "zebrafish" in parsed.get("error", "").lower()
    assert "ood_percentile" not in json.dumps(parsed)


@pytest.mark.asyncio
async def test_species_mismatch_reason_is_machine_readable():
    """A5: scores == [] on a species mismatch otherwise looks identical to a
    run where naturalness was never checked, because the three
    result-extraction sites all gate on ``if scores:`` and qc.py
    re-normalizes the 0.15 naturalness weight away.

    The pass-through into the QC report is handed to defect D10, which owns
    sdk/qc.py; this test pins the producer side only.
    """
    parsed = _payload(
        await polygraph_score_mcp.handler(
            {"sequences": [X3_SEQ0], "organism": "mouse"}
        )
    )
    assert parsed["naturalness_unavailable_reason"] == "species_mismatch"


# ---------------------------------------------------------------------------
# A4 — the vocabulary. The one species that HAS an asset must not be told
# its asset is missing.
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "spelling",
    [
        "zebrafish",
        "Danio",
        "Danio rerio",
        "Danio rerio (zebrafish)",
        "zebra fish",
        "GRCz11 zebrafish",
        "danio_rerio",
        "GRCz11",
    ],
)
def test_zebrafish_synonyms_resolve_to_the_zebrafish_asset(spelling):
    """Every one of these named the species with the only reference asset in
    the repo, and a lower-cased pass-through made each of them return
    "No <name> naturalness reference is available".
    """
    assert ref_mod.normalize_organism(spelling) == "zebrafish"

    guard = ref_mod.check_reference_organism("zebrafish_cre_catalog", spelling)
    assert guard["organism_verified"] is True
    assert not guard.get("error"), (
        f"{spelling!r} was refused for the one species that has an asset: "
        f"{guard.get('error')}"
    )


@pytest.mark.asyncio
async def test_zebrafish_synonym_scores_through_the_handler(monkeypatch):
    """End-to-end: 'Danio rerio (zebrafish)' must score, not refuse."""
    from agenticcre.polygraph import scoring

    monkeypatch.setattr(
        scoring,
        "quick_ood_score",
        lambda sequences, reference_set="zebrafish_cre_catalog", **kw: {
            "per_sequence": [
                {
                    "sequence_idx": 0,
                    "kmer_knn_distance": 0.09,
                    "nearest_ref_distance": 0.09,
                    "gc_content": 0.43,
                    "ood_percentile": 20.0,
                }
            ],
            "summary": {"n_sequences": 1},
            "reference_set": reference_set,
        },
    )

    parsed = _payload(
        await polygraph_score_mcp.handler(
            {
                "sequences": ["ACGT" * 50],
                "organism": "Danio rerio (zebrafish)",
            }
        )
    )
    assert parsed["reference_available"] is True
    assert parsed["organism_verified"] is True
    assert parsed["scores"][0]["naturalness"] == 0.8
    assert "organism_caveat" not in parsed


def test_unrecognised_organism_names_the_vocabulary():
    """An unrecognised string is a caller error, not evidence that the
    species has no asset. The two must not share one message.
    """
    guard = ref_mod.check_reference_organism(
        "zebrafish_cre_catalog", "Xenopus laevis"
    )
    assert guard["organism_verified"] is False
    err = guard["error"]
    assert guard["unavailable_reason"] == "unrecognised_organism"
    # It must name what IS accepted.
    for token in ("zebrafish", "human", "mouse"):
        assert token in err
    # It must not assert an absence it did not check.
    assert "is not available" not in err


# ---------------------------------------------------------------------------
# A3 — the Python signatures stay backward compatible. Two in-repo callers
# (analysis/polygraph-validation/run_validation.py:266-271 and
# scripts/design/design_eye_enhancer_v2.py:250) call without an organism; a
# mandatory Python parameter would turn both into hard failures. The
# requirement lives in the two tool schemas, not in the functions.
# ---------------------------------------------------------------------------

def test_organism_is_optional_in_both_python_signatures():
    from agenticcre.polygraph.scoring import quick_ood_score

    for fn in (polygraph_tools.polygraph_score, quick_ood_score):
        param = inspect.signature(fn).parameters["organism"]
        assert param.default is None, f"{fn.__name__}: organism must default to None"


def test_positional_callers_still_work():
    """polygraph_score(sequences, reference_set) positionally must keep the
    fail-closed contract; organism must be the last parameter.
    """
    result = polygraph_tools.polygraph_score(
        ["ATCGATCGATCGGGCCTTAA" * 25], "definitely_not_a_real_reference_set"
    )
    assert result["scores"] == []
    assert result["reference_available"] is False
    assert result["naturalness_unavailable_reason"] == "reference_asset_missing"


# ---------------------------------------------------------------------------
# P2 — the three prose sites. Without these the guard reads to the agent as
# a tool failure and invites a workaround (re-calling with a different
# reference_set, all five of which are zebrafish).
# ---------------------------------------------------------------------------

def test_prompts_say_mammalian_naturalness_is_unavailable():
    """Protected claim: for a mammalian design BOTH checks are unavailable
    and their absence is not a reporting gap. Asserted at all three sites
    that tell the agent to run both checks.
    """
    from agenticcre.sdk import agent_definitions, prompts
    from agenticcre import sdk_agents

    # Protected token: the phrase that tells the agent no such reference
    # exists. Matched against whitespace-collapsed text so re-wrapping a
    # prompt line does not break the test — three later defects edit
    # prompts.py and must not have to preserve this line's exact wrap.
    marker = "no mammalian naturalness reference"
    sites = {
        "sdk/prompts.py": prompts.ORCHESTRATOR_SYSTEM_PROMPT,
        "sdk_agents.py": sdk_agents.ANALYSIS_SPECIALIST_PROMPT,
        "sdk/agent_definitions.py": agent_definitions.VALIDATION_AGENT.instructions,
    }
    for where, text in sites.items():
        flat = " ".join(text.split())
        assert marker in flat, f"{where} does not state the mammalian gap"


# ---------------------------------------------------------------------------
# Principal review, 2026-08-31. The three prose sites above are:
#   sdk/prompts.py            ORCHESTRATOR_SYSTEM_PROMPT   — live
#   sdk_agents.py             ANALYSIS_SPECIALIST_PROMPT   — RETIRED
#   sdk/agent_definitions.py  VALIDATION_AGENT             — legacy config
#
# sdk_agents.py:1092/1181/1292 mark the specialists retired: only three role
# agents are active. The agent that actually calls both tools is the
# comp-biologist, whose live prompt is COMP_BIOLOGIST_AGENT_PROMPT
# (sdk_agents.py:1001 builds its AgentDefinition from that string). Its Step 4
# was left telling the agent the two checks "test different things" and said
# nothing about the refusal, so the guard reached the agent as an unexplained
# tool failure. These tests pin the live surface.
# ---------------------------------------------------------------------------

def _live_comp_biologist_prompt() -> str:
    """Whitespace-collapsed text of the prompt the running agent is given."""
    from agenticcre import sdk_agents

    return " ".join(sdk_agents.COMP_BIOLOGIST_AGENT_PROMPT.split())


def test_live_comp_biologist_prompt_states_the_mammalian_gap():
    """The refusal must not read to the running agent as a tool failure.

    Asserted on COMP_BIOLOGIST_AGENT_PROMPT specifically, not on
    ANALYSIS_SPECIALIST_PROMPT: an edit to the retired specialist is invisible
    to every live run, so a test that accepts either site cannot tell a
    shipped fix from an inert one.
    """
    flat = _live_comp_biologist_prompt()

    # Protected token: the fact that no such asset exists. Guards against a
    # future edit that reinstates "run both checks" with no species caveat.
    assert "no human or mouse naturalness asset" in flat
    # Protected token: the refusal's classification. Guards the retry ban and
    # the "not an infrastructure failure" reading.
    assert "NOT a tool failure" in flat
    assert "do not retry" in flat
    # Protected token: the two machine-readable reason keys the agent must
    # recognise, so it can forward them instead of inventing a number.
    assert "naturalness_unavailable_reason" in flat
    assert "ood_unavailable_reason" in flat


def test_live_comp_biologist_prompt_no_longer_calls_the_two_checks_independent():
    """One estimator, two zebrafish references — not two axes.

    ``polygraph_score`` returns ``1 - ood_percentile/100`` from
    ``quick_ood_score``'s engine (polygraph_tools.py). The old Step 4 told the
    agent they "test different things" and that a divergence "is itself
    diagnostic", and armA_P4 justified a revise decision on their agreement.
    """
    flat = _live_comp_biologist_prompt()

    # Protected token: the retracted claim. If this string comes back, the
    # corroboration error is back with it.
    assert "they test different things" not in flat
    # Protected token: the replacement fact, stated as a formula the agent
    # can check against the payload it gets.
    assert "ONE estimator, not two independent axes" in flat
    assert "1 - ood_percentile/100" in flat
    assert "both reference sets are zebrafish" in flat


def test_the_one_estimator_claim_matches_the_implementation():
    """Non-vacuity for the two tests above: the prompt's formula is real.

    A prose assertion pins the token, not the claim. This reads the formula
    off the source instead, so the prompt cannot drift away from the code
    without a second test going red.
    """
    import inspect

    from agenticcre.sdk.tools import polygraph_tools

    body = inspect.getsource(polygraph_tools.polygraph_score)
    assert "quick_ood_score(" in body, "polygraph_score no longer wraps the engine"
    assert '1.0 - s["ood_percentile"] / 100.0' in body, (
        "the naturalness formula changed; the prompt's "
        "'1 - ood_percentile/100' claim must be re-derived"
    )
