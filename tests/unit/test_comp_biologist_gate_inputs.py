"""Regression: the revise gate's two inputs must have a stated source.

``has_blocking_issues`` is declared a deterministic gate — True iff one
``blocking_issues`` entry is severity HIGH AND a redesign could plausibly fix
it — and judgement is forbidden from overriding it. Neither input had a
source the sub-agent could read:

* ``redesign_can_fix`` appeared in no tool return, no report schema and no
  docstring, so the sub-agent invented it.
* ``severity`` did have a source (the mandated Step 3 per-celltype re-score)
  but the prompt never bound it to a number, so it too was judged.

Consequence: one benchmark run closed round 1 at False with 3 off-targets above
target and 8 of 8 above 50% of target, one revise round unspent, after
stating its own <50%-of-target criterion and showing the violation.

The assertions below pin prompt tokens. Each carries a comment naming what
it protects, so a later retraction cannot leave a token guarding nothing.
They cannot detect an agent that reads the rule and ignores it.

The one measurement in this file is ``test_qc_pass_is_blind_to_the_band_the
_gate_cares_about``: it runs the real ``compute_qc`` and shows why
``compute_qc_score`` may not be allowed to clear the gate.
"""

from agenticcre import sdk_agents
from agenticcre.sdk import prompts
from agenticcre.sdk.qc import QCStatus, compute_qc
from agenticcre.sdk.result import InterpretationReport

# A clean 200 bp window: GC 0.50, longest homopolymer 3, repeat fraction
# 0.18, so none of the sequence-property checks fire and the measurement
# below isolates the off-target band.
SEQ = (
    "AAGCCCAATAAACCACTCTGACTGGCCGAATAGGGATATAGGCAACGACATGTGCGGCGACCCTTG"
    "CGACAGTGACGCTTTCGCCGTTGCCTAAACCTATTTGAAGGAGTCTAGCAGCCGCAGTAAGGCACA"
    "ATACCTCGTCCGTGTTACCAGACCAAACAAGACGTCCTCTTCAATGTTTAAATGACCCTCTCGTCATA"
)


def _collapse(text: str) -> str:
    return " ".join(text.split())


def _prompt() -> str:
    return _collapse(sdk_agents.COMP_BIOLOGIST_AGENT_PROMPT)


# =====================================================================
# The measurement. This is why a PASS may not clear the gate.
# =====================================================================
def test_qc_pass_is_blind_to_the_band_the_gate_cares_about():
    """Five off-targets at 0.99x target return PASS with an EMPTY
    blocking_issues list AND an EMPTY warnings list.

    The off-target hard fail triggers only ABOVE 1.0x target, and the
    >50%-of-target warning only above a count of 5. Making
    compute_qc_score the exclusive severity source would therefore make the
    gate necessarily False on exactly that run's band.
    """
    report = compute_qc(
        sequence=SEQ,
        target_mean=1.0,
        background_mean=0.2,
        background_per_celltype={f"ct{i}": 0.99 for i in range(5)},
        naturalness=0.9,
    )
    assert report.overall_status is QCStatus.PASS
    assert report.blocking_issues == []
    assert report.warnings == []


# =====================================================================
# severity has a bound source: the declared tolerance threshold.
# =====================================================================
def test_severity_is_bound_to_the_declared_tolerance_threshold():
    """Protects: severity is derived, not judged. The three thresholds are
    the ones CLARIFICATION_AT_START already offers the user."""
    flat = _prompt()
    assert "ONLY source of ``severity``" in flat
    assert "strict < 25% of target, balanced < 50%, permissive < 75%" in flat
    # Protects: the fallback when the clarification gate was disabled, as it
    # was in one benchmark run. Without a named default the agent judges again.
    assert "default to **balanced**" in flat


def test_the_tolerance_thresholds_match_the_clarification_gate():
    """The prompt's thresholds must be the ones the user was actually
    offered. Read from CLARIFICATION_AT_START, a different constant from the
    one under test."""
    gate = _collapse(prompts.CLARIFICATION_AT_START)
    assert "strict (off-targets must be < 25% of target)" in gate
    assert "balanced (off-targets must be < 50% of target)" in gate
    assert "permissive (off-targets must be < 75% of target)" in gate


def test_at_or_above_the_threshold_is_one_high_off_target_dominant_entry():
    flat = _prompt()
    assert '``type = "off_target_dominant"``' in flat
    assert '``severity = "HIGH"``' in flat


# =====================================================================
# redesign_can_fix: a closed list of four reasons.
# =====================================================================
def test_redesign_can_fix_defaults_true_and_has_four_named_reasons():
    """Protects: the field had no source anywhere in src/, so it was
    invented. Four reasons, and the list is closed."""
    flat = _prompt()
    assert "``redesign_can_fix`` defaults to ``true``" in flat
    for reason in (
        "model_resolution_uniform",
        "adjacent_lineage_ceiling",
        "revise_cap_reached",
        "objective_does_not_require_it",
    ):
        assert f"``{reason}``" in flat, reason
    # Protects the closedness. Without it the four reasons read as examples.
    assert "Any other ground for ``false`` is a judgement call" in flat


def test_objective_does_not_require_it_demands_a_verbatim_quote():
    """Protects: the fourth reason is the one that can be abused. It needs a
    clause from the user's own prompt, quoted, not inferred."""
    flat = _prompt()
    assert "Quote the clause verbatim" in flat
    assert "do not infer permission" in flat


def test_adjacent_lineage_ceiling_demands_the_plateau_numbers():
    flat = _prompt()
    assert "a completed revise round already tried to remove them and failed" in flat
    assert "numbers that show the plateau" in flat


def test_the_reason_is_recorded_on_the_entry():
    flat = _prompt()
    assert "``redesign_can_fix_reason``" in flat


# =====================================================================
# compute_qc_score corroborates; it never clears.
# =====================================================================
def test_qc_precedence_is_one_directional():
    """Protects the loosening the measurement above rules out. A rejected
    draft said "A ``PASS`` contributes no entry", which would have made the
    gate necessarily False on that run's band."""
    flat = _prompt()
    assert "A ``PASS`` or a ``WARN`` NEVER removes, clears or downgrades" in flat
    assert "A ``PASS`` contributes no entry" not in flat


def test_the_gate_does_not_depend_on_a_qc_call():
    """One benchmark run made zero compute_qc_score calls, and no step mandates
    one."""
    flat = _prompt()
    assert "the gate must not depend on one" in flat


def test_synthesis_constraint_is_medium_and_never_redelegates():
    flat = _prompt()
    assert "``synthesis_constraint`` is MEDIUM, never HIGH" in flat
    assert "never fire re-delegation" in flat


def test_missing_driver_motifs_needs_a_scan_that_loaded_pwms():
    """A scan that loaded no PWMs is not negative evidence."""
    flat = _prompt()
    assert "``metadata.n_motifs_scanned`` > 0" in flat
    assert "the CisBP pass, not JASPAR2024" in flat


def test_uniform_endogenous_weakness_outranks_a_qc_hard_fail():
    """The project rule: model_resolution_uniform records MEDIUM and does NOT
    fire blocking, even when QC called it a blocking issue."""
    flat = _prompt()
    assert "uniform-endogenous-weakness carve-out below wins" in flat
    assert "``model_resolution_uniform`` with severity MEDIUM" in flat
    assert "DO NOT fire ``has_blocking_issues = True`` for this pattern alone" in flat


# =====================================================================
# The gate stays an iff rule, and it is stated once.
# =====================================================================
def test_the_gate_is_still_an_iff_rule():
    flat = _prompt()
    assert '``has_blocking_issues = True`` iff at least one entry' in flat
    assert '``severity == "HIGH"``' in flat
    # Protects: judgement may not override the rule.
    assert "do NOT override the rule above" in flat


def test_a_false_against_your_own_last_fail_carries_a_reason():
    flat = _prompt()
    assert "``gate_cleared_reason``" in flat
    assert "Without that line the gate is ``True``" in flat


def test_the_report_schema_states_the_same_gate_as_the_prompt():
    """One statement of the gate, not three. The docstring stated the
    severity half alone, with no redesign conjunct, and listed a third type
    vocabulary ("off_target", "missing_tf", "naturalness") that appears in no
    prompt and no tool."""
    doc = _collapse(InterpretationReport.__doc__ or "")
    assert "is severity HIGH AND ``redesign_can_fix`` is true on that entry" in doc
    assert '"redesign_can_fix": bool' in doc
    for stale in ('"off_target"', '"missing_tf"', '"naturalness"'):
        assert stale not in doc, f"the retired type vocabulary {stale} is back"


def test_the_type_vocabularies_agree_across_the_three_surfaces():
    """The prompt, the report schema and the revise-loop handoff must name
    one vocabulary. Three inconsistent statements of the same shape is the
    defect class this change exists to remove."""
    doc = _collapse(InterpretationReport.__doc__ or "")
    flat = _prompt()
    for entry_type in (
        "expression_too_weak",
        "off_target_dominant",
        "ood_outlier",
        "missing_driver_motifs",
        "synthesis_constraint",
        "model_resolution_uniform",
    ):
        assert f"``{entry_type}``" in doc, f"{entry_type} missing from the schema"
        assert entry_type in flat, f"{entry_type} missing from the prompt"


def test_the_revise_handoff_carries_the_two_gate_fields():
    """The orchestrator forwards blocking_issues to the ML scientist. A
    handoff that drops redesign_can_fix cannot explain why the gate fired."""
    flat = _collapse(prompts.MASTER_REPORT_ASSEMBLY)
    assert "redesign_can_fix and redesign_can_fix_reason" in flat


# =====================================================================
# The naming note.
# =====================================================================
def test_the_naming_convention_is_not_a_scientific_limitation():
    """One benchmark run shipped the naming-convention compliance as
    limitations[5], describing a reference its report did not contain.

    Asserted on the built orchestrator prompt, because the NAMING NOTE lives
    inside the f-string that sdk_agents builds, not in a module constant.
    """
    built = sdk_agents.get_orchestrator_prompt_for_sdk(organism="zebrafish")
    flat = _collapse(built)
    assert "``limitations`` is for scientific limitations of the design" in flat
    assert "a naming convention is not one" in flat


def test_the_balanced_fallback_matches_the_clarify_disabled_default():
    """Step 3 defaults severity to the balanced threshold when the
    clarification gate is off. The orchestrator's own disabled-gate text must
    say the same thing, or the two surfaces disagree."""
    built = sdk_agents.get_orchestrator_prompt_for_sdk(
        organism="zebrafish", clarify_at_start=False
    )
    assert "tolerance = balanced" in _collapse(built)
