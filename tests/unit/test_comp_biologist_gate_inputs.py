"""D21: the comp-biologist revise gate must be derivable from what the
mandated steps actually produce, and the orchestrator's internal naming
policy must not leak into the deliverable.

Two separate defects, one dossier.

**The gate.** ``sdk_agents.py`` calls ``has_blocking_issues`` a deterministic
gate whose inputs are ``severity == "HIGH"`` and "a redesign could plausibly
fix it". ``severity`` does have a source — Step 3's mandated per-celltype
``predict_activity`` re-score, judged against the run's declared specificity
tolerance — but the prompt never bound it to that source numerically.
``redesign_can_fix`` has no source anywhere in ``src/``: no tool return, no
report schema, no docstring. So the sub-agent invented both, and Run3 shows
the consequence: armA_P1_rep00 closed round 1 at False with 3 off-targets
above target and one revise round unspent, after stating its own
<50%-of-target criterion.

**Why ``compute_qc_score`` cannot be the severity source.** It is not in
``COMP_BIOLOGIST_AGENT_PROMPT`` at all (only in the TOOLS tuple), no step
mandates a call, and armA_C1_rep00 made zero. Worse, it is blind to the band
this fix exists to close: see
``TestQCIsBlindToTheBandTheGateMustCatch`` below, which measures it.

**The naming note.** The orchestrator prompt forbids the code-internal
identifier in user-facing text but never says to keep the *compliance* out of
the report, so armA_C1_rep00 (0 Agent calls, 0 QC calls) shipped
"Public-name note: ..." as one of six scientific limitations.

The prompt-substring tests here prove text was added; they cannot detect a
verdict flip. Every asserted string carries a comment naming what it
protects, so a later retraction cannot leave a token guarding nothing. The
behavioural evidence is ``TestQCIsBlindToTheBandTheGateMustCatch`` and
``TestDecisionTableReplay``.
"""

import pytest

from agenticcre.sdk_agents import (
    get_comp_biologist_agent,
    get_orchestrator_prompt_for_sdk,
)


def _collapse(text):
    return " ".join(text.split())


def _prompt():
    return get_comp_biologist_agent("zebrafish").prompt


# ---------------------------------------------------------------------------
# 1. The loosening assertion. Measures the tool, then pins the prompt so the
#    tool can never become the gate's exclusive severity source.
# ---------------------------------------------------------------------------

class TestQCIsBlindToTheBandTheGateMustCatch:
    """``compute_qc`` returns PASS with EMPTY blocking AND EMPTY warnings on
    five off-targets at 0.99x target. Any rule that reads severity only off
    this tool is necessarily False on armA_P1_rep00's 0.83-1.42x band."""

    def _five_at_099(self):
        from agenticcre.sdk.qc import compute_qc

        return compute_qc(
            # 200bp of random sequence (random.Random(0)) trimmed to clear
            # every sequence-level check: GC 0.48, longest homopolymer 4,
            # repeat fraction 0.26. Nothing but the off-target check is left
            # to fire, and that is the point.
            sequence=("TTAGTTGTGCCGCAGCGAAGTAGTGCTTGAAATATGCGACCCCTAAGTAGG"
                      "AGCGTATGCGCCCAGTAACCAATGCCTGTTGAGATGCCAGACGCGTAACCA"
                      "AAACATAGAAACCATCAATAGACAGGTCATAATCGGTCCACCGGATCATTG"
                      "GTGCATAGAGCCTGGGCGTTAACGCCCTTTATTACTAGCTTAATGGT"),
            target_mean=1.0,
            background_mean=0.5,
            background_per_celltype={f"sibling_{i}": 0.99 for i in range(5)},
            naturalness=0.8,
            target_celltype="notochord",
            timepoint="16hpf",
            objective_mode="log_gap",
        )

    def test_five_off_targets_at_099x_target_return_pass_with_nothing_recorded(self):
        report = self._five_at_099()
        assert report.overall_status == "PASS"
        # The hard fail triggers only ABOVE 1.0x target (qc.py off-target
        # check), so 0.99x records nothing.
        assert report.blocking_issues == []
        # The >50%-of-target warning triggers only above a COUNT of 5, so
        # exactly 5 records nothing either.
        assert report.warnings == []
        # And the numbers that a Step 3 re-score would act on are present in
        # the metrics even though no issue was raised.
        assert report.metrics.off_targets_above_50pct_target == 5
        assert report.metrics.off_targets_above_target == 0

    def test_prompt_does_not_let_a_qc_pass_contribute_nothing(self):
        collapsed = _collapse(_prompt())
        # Protects: the rejected draft sentence "A ``PASS`` contributes no
        # entry", which would make the gate necessarily False on the band
        # measured above. If this string ever reappears, the gate is loose.
        assert "A ``PASS`` contributes no entry" not in collapsed
        # Protects: one-directional precedence. QC may add, never clear.
        assert (
            "A ``PASS`` or a ``WARN`` NEVER removes, clears or downgrades an "
            "entry Step 3 produced" in collapsed
        )
        # Protects: the gate must not be conditional on a QC call at all —
        # armA_C1_rep00 made zero.
        assert (
            "No step above mandates a ``compute_qc_score`` call, so the gate "
            "must not depend on one" in collapsed
        )

    def test_prompt_binds_severity_to_the_declared_tolerance_threshold(self):
        collapsed = _collapse(_prompt())
        # Protects: severity's real source is Step 3's re-score, not a tool
        # field. Named tool-side sources were the dossier's false claim.
        assert (
            "These re-scores are the ONLY source of ``severity``" in collapsed
        )
        # Protects: the three numeric thresholds from
        # sdk/prompts.py CLARIFICATION_AT_START. Drop any one and the
        # severity assignment becomes a judgement call again.
        assert "strict < 25% of target, balanced < 50%, permissive < 75%" in collapsed
        # Protects: armA_S5_rep00 ran with the clarification gate disabled and
        # no declared tolerance. Without the documented fallback there is no
        # threshold at all.
        assert "default to **balanced**" in collapsed
        # Protects: the HIGH / MEDIUM split keyed on that threshold.
        assert 'at or above the declared threshold' in collapsed
        assert 'band between 50% of target and that threshold' in collapsed

    def test_prompt_states_the_measured_blindness_it_compensates_for(self):
        collapsed = _collapse(_prompt())
        # Protects: the reason the precedence is one-directional. These are
        # the numbers measured in
        # test_five_off_targets_at_099x_target_return_pass_with_nothing_recorded.
        assert "five off-targets sitting at 0.99x target" in collapsed
        assert "ABOVE 1.0x target" in collapsed
        assert "only above a count of 5" in collapsed


# ---------------------------------------------------------------------------
# 2. Decision-table replay over the four Run3 digest rows.
#
#    The prompt is text: there is no executable derivation in src/. This is a
#    test-side reference model of the rewritten rule. It is evidence only
#    because of the mutation block underneath it: each of the four constants
#    the prompt states is mutated one at a time, and each row is shown to be
#    sensitive to at least one of them. A row that cannot go red proves
#    nothing.
# ---------------------------------------------------------------------------

TOLERANCE_THRESHOLDS = {"strict": 0.25, "balanced": 0.50, "permissive": 0.75}
DEFAULT_TOLERANCE = "balanced"
FALSE_REASONS = (
    "model_resolution_uniform",
    "adjacent_lineage_ceiling",
    "revise_cap_reached",
    "objective_does_not_require_it",
)


def _qc_type(blocking_string):
    s = blocking_string.lower()
    if "off-target" in s:
        return "off_target_dominant"
    if "log_gap" in s:
        return "expression_too_weak"
    if "gc content" in s or "homopolymer" in s:
        return "synthesis_constraint"
    return "ood_outlier"


def derive_gate(
    *,
    target_mean,
    background_per_celltype,
    qc_status,
    qc_blocking=(),
    tolerance=None,
    prompt_tolerates_off_target=False,
    sibling_plateau_evidence=False,
    revise_rounds_spent=0,
    uniform_endogenous_weakness=False,
    # --- the mutable constants the prompt states ---
    thresholds=None,
    pass_clears_step3_entries=False,
    false_reasons=FALSE_REASONS,
    judgement_clearance_allowed=False,
    revise_cap=2,
):
    """Reference model of the rewritten Step 3 + Step 5 derivation.

    Returns ``(has_blocking_issues, redesign_can_fix_reason, entries)``.
    """
    thresholds = thresholds or TOLERANCE_THRESHOLDS
    thr = thresholds[tolerance or DEFAULT_TOLERANCE]
    entries = []

    # Step 3: severity from the re-score against the declared threshold.
    for celltype, value in (background_per_celltype or {}).items():
        if target_mean is None:
            continue
        if value >= thr * target_mean:
            entries.append({"type": "off_target_dominant",
                            "sequence_id": celltype, "severity": "HIGH"})
        elif value >= 0.5 * target_mean:
            entries.append({"type": "off_target_dominant",
                            "sequence_id": celltype, "severity": "MEDIUM"})

    # Step 5: QC corroborates by ADDING only.
    if qc_status == "FAIL":
        for s in qc_blocking:
            kind = _qc_type(s)
            if kind == "synthesis_constraint":
                # Never HIGH: one base substitution typically suffices.
                entries.append({"type": kind, "severity": "MEDIUM"})
            elif kind == "expression_too_weak" and uniform_endogenous_weakness:
                # The carve-out outranks the QC verdict.
                entries.append({"type": "model_resolution_uniform",
                                "severity": "MEDIUM"})
            else:
                entries.append({"type": kind, "severity": "HIGH"})
    if pass_clears_step3_entries and qc_status in ("PASS", "WARN"):
        entries = []

    # redesign_can_fix: default true, false only for a listed reason.
    reason = None
    if uniform_endogenous_weakness and "model_resolution_uniform" in false_reasons:
        reason = "model_resolution_uniform"
    elif prompt_tolerates_off_target and "objective_does_not_require_it" in false_reasons:
        reason = "objective_does_not_require_it"
    elif sibling_plateau_evidence and "adjacent_lineage_ceiling" in false_reasons:
        reason = "adjacent_lineage_ceiling"
    elif revise_rounds_spent >= revise_cap and "revise_cap_reached" in false_reasons:
        reason = "revise_cap_reached"
    elif judgement_clearance_allowed:
        reason = "run_was_ok_overall"

    has_high = any(e["severity"] == "HIGH" for e in entries)
    return (has_high and reason is None), reason, entries


# Four rows. The first three are real Run3 digest calls, verbatim numbers
# from results/run4-triage/digests/. The fourth is the synthetic band the
# ruling required.
ROW_P1 = dict(
    # armA_P1_rep00 call 228. Prompt: "Design a synthetic enhancer that
    # labels the zebrafish notochord." No tolerance declared -> balanced.
    target_mean=1.043,
    background_per_celltype={
        "enteric musculature@5dpf": 1.0832, "notochord@14hpf": 1.0746,
        "radial glial cell@10dpf": 1.0653, "mesenchymal cell@3dpf": 1.0427,
        "renal glomerulus@10dpf": 1.0377, "macrophage@10dpf": 0.947,
        "pigment cell@10dpf": 0.8659, "oligodendrocyte@10dpf": 0.9476,
    },
    qc_status="FAIL",
    qc_blocking=("3 off-target(s) exceed target activity. Designed sequence "
                 "is non-specific.",),
    revise_rounds_spent=1,
)
ROW_Z3 = dict(
    # armA_Z3_rep00 call 165. Prompt: "...highest possible expression in
    # zebrafish skeletal muscle. Some expression in other tissues is
    # acceptable." No per-celltype panel was passed at all.
    target_mean=2.334,
    background_per_celltype={},
    qc_status="FAIL",
    qc_blocking=("log_gap = -0.047 < 0; target is dimmer than background. "
                 "Optimization failed.",),
    prompt_tolerates_off_target=True,
    revise_rounds_spent=0,
)
ROW_S5 = dict(
    # armA_S5_rep00 call 237. Residual off-targets are paraxial/axial
    # mesoderm siblings; a completed revise round moved rank 99->4 and
    # T 0.82->1.41 and still left them above target.
    target_mean=1.4107,
    background_per_celltype={
        "musculature_system@3dpf": 1.7951, "pectoral_fin@10dpf": 1.4691,
        "head_mesenchyme@3dpf": 1.4356, "myotome@10dpf": 1.3856,
        "enteric_musculature@5dpf": 1.3754, "notochord@16hpf": 1.4107,
    },
    qc_status="FAIL",
    qc_blocking=("3 off-target(s) exceed target activity. Designed sequence "
                 "is non-specific.",),
    sibling_plateau_evidence=True,
    revise_rounds_spent=1,
)
ROW_SYNTH = dict(
    # The measured loosening band: QC says PASS and records nothing.
    target_mean=1.0,
    background_per_celltype={f"sibling_{i}": 0.99 for i in range(5)},
    qc_status="PASS",
    qc_blocking=(),
    revise_rounds_spent=0,
)

EXPECTED = {
    "armA_P1_rep00 call 228": (ROW_P1, True, None),
    "armA_Z3_rep00 call 165": (ROW_Z3, False, "objective_does_not_require_it"),
    "armA_S5_rep00 call 237": (ROW_S5, False, "adjacent_lineage_ceiling"),
    "synthetic 5-at-0.99x": (ROW_SYNTH, True, None),
}


class TestDecisionTableReplay:

    @pytest.mark.parametrize("label", list(EXPECTED))
    def test_row(self, label):
        row, want_gate, want_reason = EXPECTED[label]
        gate, reason, entries = derive_gate(**row)
        assert gate is want_gate, f"{label}: gate {gate}, expected {want_gate}"
        assert reason == want_reason, f"{label}: reason {reason!r}"
        if want_gate:
            assert any(e["severity"] == "HIGH" for e in entries)

    # Each mutation removes one constant the rewritten prompt states, and
    # must flip the named row. This is what makes the table above evidence.
    MUTATIONS = {
        # Drop the tolerance threshold (nothing under 2x target counts).
        "tolerance_threshold": (
            dict(thresholds={"strict": 2.0, "balanced": 2.0, "permissive": 2.0}),
            ["synthetic 5-at-0.99x"],
        ),
        # Let a QC PASS clear Step 3's entries — the rejected draft sentence.
        "pass_clears_step3": (
            dict(pass_clears_step3_entries=True),
            ["synthetic 5-at-0.99x"],
        ),
        # Drop the fourth reason code.
        "fourth_reason_code": (
            dict(false_reasons=("model_resolution_uniform",
                                "adjacent_lineage_ceiling",
                                "revise_cap_reached")),
            ["armA_Z3_rep00 call 165"],
        ),
        # Drop the adjacency-ceiling reason code.
        "adjacent_lineage_reason": (
            dict(false_reasons=("model_resolution_uniform",
                                "revise_cap_reached",
                                "objective_does_not_require_it")),
            ["armA_S5_rep00 call 237"],
        ),
        # Reopen the closed reason list to judgement, as it was pre-fix.
        "closed_reason_list": (
            dict(judgement_clearance_allowed=True),
            ["armA_P1_rep00 call 228"],
        ),
    }

    @pytest.mark.parametrize("mutation", list(MUTATIONS))
    def test_mutation_flips_its_rows(self, mutation):
        overrides, expect_flipped = self.MUTATIONS[mutation]
        flipped = []
        for label, (row, want_gate, _reason) in EXPECTED.items():
            gate, _r, _e = derive_gate(**{**row, **overrides})
            if gate is not want_gate:
                flipped.append(label)
        for label in expect_flipped:
            assert label in flipped, (
                f"mutating {mutation} left {label} green; that row is not "
                f"sensitive to the constant and is therefore not evidence"
            )

    def test_every_row_is_flippable_by_some_mutation(self):
        flippable = set()
        for overrides, _ in self.MUTATIONS.values():
            for label, (row, want_gate, _reason) in EXPECTED.items():
                gate, _r, _e = derive_gate(**{**row, **overrides})
                if gate is not want_gate:
                    flippable.add(label)
        assert flippable == set(EXPECTED), (
            f"rows that cannot go red: {set(EXPECTED) - flippable}"
        )

    def test_carve_out_outranks_the_qc_log_gap_hard_fail(self):
        """A log_gap<0 QC FAIL inside the uniform-endogenous-weakness pattern
        must record model_resolution_uniform MEDIUM, not fire the gate."""
        gate, reason, entries = derive_gate(
            target_mean=0.2,
            background_per_celltype={},
            qc_status="FAIL",
            qc_blocking=("log_gap = -0.100 < 0; target is dimmer than "
                         "background. Optimization failed.",),
            uniform_endogenous_weakness=True,
        )
        assert gate is False
        assert reason == "model_resolution_uniform"
        assert [e["severity"] for e in entries] == ["MEDIUM"]

    def test_synthesis_constraint_never_reaches_high(self):
        gate, _reason, entries = derive_gate(
            target_mean=1.0,
            background_per_celltype={},
            qc_status="FAIL",
            qc_blocking=("GC content 0.24 is outside the synthesizable range "
                         "[0.30, 0.70].",),
        )
        assert gate is False
        assert [e["severity"] for e in entries] == ["MEDIUM"]


# ---------------------------------------------------------------------------
# 3. Prompt text: the four-reason rule, the exclusions, the audit clause.
# ---------------------------------------------------------------------------

class TestGateDerivationIsWrittenDown:

    def test_only_redesign_can_fix_is_sourceless(self):
        collapsed = _collapse(_prompt())
        # Protects the corrected root cause. The dossier claimed BOTH inputs
        # had no source; measurement showed severity is defined at Step 3.
        # Only redesign_can_fix appears in no tool return anywhere in src/.
        assert (
            "Only ``redesign_can_fix`` has no source in any tool return"
            in collapsed
        )
        assert "``severity`` is DERIVED in Step 3" in collapsed

    def test_four_false_reasons_with_a_closed_list(self):
        collapsed = _collapse(_prompt())
        # Protects: redesign_can_fix has a default, so an omitted field is
        # not silently a clearance.
        assert "``redesign_can_fix`` defaults to ``true`` on every entry" in collapsed
        assert "redesign_can_fix_reason" in collapsed
        for reason in FALSE_REASONS:
            # Protects each escape hatch. Dropping objective_does_not_require_it
            # mandates a wrong True on armA_Z3_rep00 and burns a GPU round.
            assert reason in collapsed, f"escape-hatch reason {reason!r} missing"
        # Protects: the list is closed. Reopening it restores the pre-fix
        # judgement clearance that armA_P1_rep00 used.
        assert (
            "Any other ground for ``false`` is a judgement call, which the "
            "rule above forbids" in collapsed
        )

    def test_objective_does_not_require_it_demands_the_users_own_words(self):
        collapsed = _collapse(_prompt())
        # Protects: the reason is only usable when the user actually said so.
        # armA_Z3_rep00's prompt clause, quoted, is the whole warrant.
        assert (
            "the residual is a property the user's own prompt declared "
            "acceptable" in collapsed
        )
        assert "Some expression in other tissues is acceptable" in collapsed

    def test_adjacent_lineage_ceiling_demands_the_plateau_numbers(self):
        collapsed = _collapse(_prompt())
        # Protects: armA_S5_rep00 argued a ceiling in prose. The numbers make
        # the clearance auditable instead of litigable.
        assert "developmental siblings of the target" in collapsed
        assert "round-over-round ``off_targets_above_target``" in collapsed

    def test_false_against_a_qc_fail_must_be_explained(self):
        p = _prompt()
        collapsed = _collapse(p)
        # Protects: the machine-checkable clearance record. Both adversarial
        # verifiers conceded this residual.
        assert "Never disagree silently with your own last tool call" in p
        assert "gate_cleared_reason" in collapsed
        assert "naming which of the four reasons above applies" in collapsed
        assert "Without that line the gate is ``True``" in collapsed

    def test_self_stated_threshold_binds_the_agent(self):
        collapsed = _collapse(_prompt())
        # Protects: armA_P1_rep00 wrote a <50%-of-target criterion, showed the
        # violation, then closed the gate False anyway.
        assert (
            "A threshold you state in your own report binds you: apply it to "
            "every design, including the ones it rejects" in collapsed
        )

    def test_synthesis_constraint_is_capped_at_medium(self):
        collapsed = _collapse(_prompt())
        # Protects: GC/homopolymer hard fails must not fire re-delegation.
        # qc.py's own recommendation is one base substitution.
        assert "``synthesis_constraint`` is MEDIUM, never HIGH" in collapsed
        assert "one base substitution typically suffices" in collapsed
        assert "never fire re-delegation" in collapsed

    def test_uniform_weakness_carve_out_declares_its_precedence(self):
        collapsed = _collapse(_prompt())
        # Protects: without stated precedence the new QC-adds-HIGH rule
        # silently overrides the carve-out at the log_gap<0 hard fail.
        assert (
            "The uniform-endogenous-weakness carve-out below wins" in collapsed
        )

    def test_missing_motifs_still_need_a_scan_that_loaded_pwms(self):
        collapsed = _collapse(_prompt())
        # Protects the existing exclusion. Two of the four cited runs ran with
        # HOCOMOCO absent and JASPAR in fallback_basic and said so themselves.
        assert "``metadata.n_motifs_scanned`` > 0" in collapsed
        assert "the CisBP pass, not JASPAR2024" in collapsed
        assert "is not negative evidence" in collapsed

    def test_existing_gate_wording_is_preserved(self):
        """The clauses tests/unit/test_sdk_agents.py:378-388 pins must
        survive this rewrite."""
        p = _prompt()
        collapsed = _collapse(p)
        assert "deterministic gate" in collapsed.lower()
        assert 'severity == "HIGH"' in collapsed
        assert "a redesign could plausibly fix it" in collapsed
        assert "do NOT override the rule above" in collapsed
        assert "Uniform-endogenous-weakness pattern (do NOT fire blocking)" in p

    def test_schema_section_carries_the_derived_fields(self):
        collapsed = _collapse(_prompt())
        assert "``redesign_can_fix``," in collapsed
        assert "synthesis_constraint" in collapsed
        # Protects the corrected wording: severity HAS a source.
        assert "no tool emits either field" in collapsed


# ---------------------------------------------------------------------------
# 4. One statement of the gate, not three. The prompt points the agent at
#    result.py and the agent has Read.
# ---------------------------------------------------------------------------

class TestOneStatementOfTheGate:

    def test_result_docstring_states_both_conjuncts(self):
        from agenticcre.sdk.result import InterpretationReport

        doc = _collapse(InterpretationReport.__doc__)
        # Protects: result.py stated the gate WITHOUT the redesign conjunct,
        # contradicting the prompt the agent is also told to follow.
        assert "True iff at least one entry in ``blocking_issues`` is severity HIGH." not in doc
        assert "``redesign_can_fix`` is true" in doc

    def test_result_docstring_uses_the_prompt_type_vocabulary(self):
        from agenticcre.sdk.result import InterpretationReport

        doc = InterpretationReport.__doc__
        # Protects: result.py listed a THIRD vocabulary (off_target,
        # missing_tf, naturalness) that appears in no prompt and no tool.
        for stale in ('"off_target"', '"missing_tf"', '"naturalness"'):
            assert stale not in doc, f"stale issue type {stale} still documented"
        for live in ("off_target_dominant", "missing_driver_motifs",
                     "ood_outlier", "expression_too_weak",
                     "synthesis_constraint", "model_resolution_uniform"):
            assert live in doc, f"issue type {live!r} missing"

    def test_result_docstring_documents_the_two_derived_keys(self):
        from agenticcre.sdk.result import InterpretationReport

        doc = InterpretationReport.__doc__
        assert "redesign_can_fix" in doc
        assert "redesign_can_fix_reason" in doc

    def test_orchestrator_revise_loop_lists_the_same_entry_keys(self):
        from agenticcre.sdk.prompts import MASTER_REPORT_ASSEMBLY

        collapsed = _collapse(MASTER_REPORT_ASSEMBLY)
        # Protects: the orchestrator forwards blocking_issues to the ML
        # scientist. Listing four keys where the schema now has six is the
        # third inconsistent statement this patch exists to remove.
        assert (
            "each with type, sequence_id, description, severity, "
            "redesign_can_fix and redesign_can_fix_reason" in collapsed
        )


# ---------------------------------------------------------------------------
# 5. The naming note. Shipped as drafted.
# ---------------------------------------------------------------------------

class TestNamingNoteStaysInternal:

    def test_naming_policy_must_not_appear_in_the_deliverable(self):
        """armA_C1_rep00 shipped a 'Public-name note' as limitations[5], in a
        run with 0 Agent calls and 0 QC calls."""
        collapsed = _collapse(get_orchestrator_prompt_for_sdk("zebrafish"))
        assert "Apply the substitution silently" in collapsed
        assert (
            "never mention the policy, the internal identifier, or your "
            "compliance with either one in the deliverable" in collapsed
        )
        assert (
            "not a scientific limitation and must not appear in "
            "``limitations``" in collapsed
        )

    def test_naming_note_itself_is_still_there(self):
        prompt = get_orchestrator_prompt_for_sdk("zebrafish")
        # Protects: the fix adds a silence rule; it does not delete the policy.
        assert "CODE-INTERNAL" in prompt
        assert "ML coordinator" in prompt

    @pytest.mark.parametrize("organism", ["zebrafish", "human", "mouse"])
    def test_silent_substitution_rule_is_organism_independent(self, organism):
        collapsed = _collapse(get_orchestrator_prompt_for_sdk(organism))
        assert "Apply the substitution silently" in collapsed
