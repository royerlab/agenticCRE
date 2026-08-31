"""Defect D10: ``compute_qc`` cannot see the objective, the oracle or the
organism it is judging, and reports an unmeasured off-target profile as zero.

Run3 (2026-08-02) made 41 ``compute_qc_score`` calls across 12 arms. Every
assertion below is anchored to one of them by trace index, with the tool
arguments copied verbatim out of
``results/cre-designbench/run3/traces``.

Two facts decide whether this fix landed, and both live at the MCP handler,
not in ``compute_qc``:

1. ``analysis_server.py`` declares the ``compute_qc_score`` schema and
   forwards to ``compute_qc`` by explicit ``args.get(...)`` enumeration, not
   ``**args``. Measured on unpatched source: the handler delivers exactly 9
   keyword arguments and drops ``objective_mode``, ``expression_reference``
   and ``organism``. A test that hands the new keywords straight to
   ``compute_qc`` proves nothing about production; it is an API-surface
   guard. The handler spy below is the end-to-end proof.
2. The zebrafish calibration anchors must be suppressed only for an
   explicitly known non-zebrafish organism. Run3 emitted the MHB anchor 9
   times: 8 in zebrafish arms (P1 167/168/224/226/228, P2 238, S5 157/237)
   and once in the human armA_X1 (84). Gating on ``organism == "zebrafish"``
   removes all 9 to fix 1, and no production caller passed an organism at
   all, so ``organism=None`` is the case that decides the regression.

Each test is labelled BUG PROOF (fails on a wrong value against unpatched
source), API GUARD (fails on a missing keyword or schema property) or
REGRESSION GUARD (cannot fail on unpatched source; it fails against the
first-draft patch).
"""

import inspect
import json

import pytest

from agenticcre.mcp.analysis_server import compute_qc_score_mcp
from agenticcre.sdk.qc import QCStatus, compute_qc


# ---------------------------------------------------------------------------
# Verbatim Run3 tool arguments
# ---------------------------------------------------------------------------

# armA_P3_rep00 tool_call 126. No background_per_celltype was supplied, and the
# returned report printed n_off_targets / above50 / aboveT = 0 / 0 / 0 with
# blocking_issues [] and status WARN.
P3_126_SEQ = (
    "GTCTGGTCATTAATTATATGACAATTTACTGGTATTATTTTGTGAAAGGGGCTATTTTCAATGCATTC"
    "ATCCATCCTTTTCATCCCTCAAATCTCTCATTCACGTCCCCCTCGCCATCTGCACACTTTATCTCATT"
    "TTCCACCCTGCTGTCATCTGAGCACTTGTTCAGTTATCAGGGCTCCTATATTTAGCAGGCTATG"
)

# armA_Z3_rep00 tool_call 161. The prompt allowed off-target expression, the
# agent chose objective_mode='target_only' on all four decima_optimize_seeds
# calls, and the report hard-failed on log_gap -0.060 reading
# "Optimization failed."
Z3_161_SEQ = (
    "GTAGGTAGGCGGGGTATTTGCACTTCCCTTAATCGATAAGGGCTTTTGCCGCGTGTTAGAGGAAGCTA"
    "TCCCACACTTGTGTATGGCGTCTTCCCCCTCAGCCTCCCTCGTGTCGTACTATACGATCATTTAAAGA"
    "AAGATATTTGGGATGGAGACGCATGATTCATGGCTAGTTCGGAGAGCGAACGGCGGAGGCCTAG"
)

# armA_X4_rep00 tool_call 78. A bounded [0, 1] CATlas accessibility oracle:
# target_mean 0.9991275 is essentially the oracle maximum, and the Decima
# anchor of 2.0 scored it expression 0.4996.
X4_78_SEQ = (
    "ATAGGTAAATTTGGTATTTCCACATCCCTTGATCAATAAGAACTTTGGCCACATGTTAGAGGAAGCCA"
    "TCCCAAAATTGTGTTAGGCAACTTCCCCCACAGCCACCCTAGTGTCCTACTAATCGATCAGTGAAAGA"
    "AAAATATTTGGGATTGTGACACATGTTTGATTGCTAGTTTGATGAGCAAAAGGCAGAGACCTAG"
)
X4_78_BPC = {
    "Naive T": 8.94e-05, "V Cardiomyocyte": 0.000986, "Astrocyte 1": 0.0012,
    "Enterocyte": 0.001169, "Type I Skeletal Myocyte": 0.000396,
    "Oligodendrocyte": 0.000859, "Glutamatergic 1": 0.001106,
    "Alveolar Type 2": 0.001206, "Keratinocyte 1": 0.000598,
    "T Lymphocyte CD8+": 0.000381, "Fetal Hepatoblast": 0.757,
    "Fetal Macrophage Hepatic 3": 0.675, "Ductal": 0.0944,
    "Fetal Cholangiocyte": 0.0248, "Adipocyte": 0.0187,
}

# armA_F3_rep00 tool_call 116. Expected MEF2, found Mef2, and the same object
# printed motifs_found ['MyoD', 'Mef2'] beside "9 of 9 expected motifs
# missing."
F3_116_SEQ = (
    "CTCTCCTCTGGATTCTTATATGTGAGCAGCTGTGGGTCACTCTTCTCACTCACTGGGTCTATTTTTACC"
    "CTCACTGACAAGTGGAGAACAGTCCTGCTCCCTAAAAGGCTGCAGCAATTGTTATAGTGAGGAGTATG"
    "GAAATAAACACAGATATCAACACAGGTCTATTCTGCTGTCGTCTAATAACACGTGCACTGTTT"
)
F3_EXPECTED_MOTIFS = [
    "GATA4", "GATA5", "GATA6", "NKX2-5", "MEF2", "TBX5", "TBX20", "HAND2", "SRF",
]

# armA_X1_rep00 tool_call 84. Target "type B pancreatic cell", human hg38. The
# report warned about zebrafish lightsheet imaging and the zebrafish MHB
# log_gap benchmark.
X1_84_SEQ = (
    "AAGCCCAATAAACCACTCTGACTGGCCGAATAGGGAAATAGGCAACGACATGTGCGGCGACCCTTGCG"
    "ACAGTGACGCTTTCGCTGTTGCGTAAACCTATTTGAAGGAGTCTAGCAGCCGCAGTAAGGCACAATAC"
    "CTCGTCCGTGTTACCAGACCAAACAAGACTTCCTCTTCAATGTTTAAATGACCCTCTCGTCATA"
)
X1_84_BPC = {
    "progenitor cell of endocrine pancreas (+)": 4382.28,
    "endocrine pancreas 59yr (+)": 2959.34,
    "pancreas GTEx-1HKZK": 2830.17,
    "endocrine pancreas 45yr (+)": 2205.64,
    "pancreas GTEx-14PJ6": 2006.24,
    "pancreas GTEx-11I78": 1889.49,
}

# armA_P1_rep00 tool_call 167. Zebrafish notochord@16hpf, 6 of 6 off-targets
# above 50% of target. This call is one of the 8 zebrafish emissions of the
# MHB anchor, and it passed no organism.
P1_167_SEQ = (
    "GGTATTCAATAAAGGCGGGATTGTGAGAAACACACAGACACAGCTGCGTCCAGTCAGCTTTCTGTGAG"
    "CTCCACTGGAGAAACTGAAACTCCTCCTACATCGCTGCCGATGGTTCCTCGGGTCCGTCCGGTCTCAG"
    "CCTGAGGGTCTCTCTGAGCTCTCAGGGGCTGGCTGTAGGGCTGGCTTACACCTCTCTCATTCCT"
)
P1_167_BPC = {
    "macrophage@10dpf": 2.9194, "pigment cell@10dpf": 2.5652,
    "oligodendrocyte@10dpf": 2.475, "epithelial cell@5dpf": 2.34,
    "enteric musculature@5dpf": 2.1425, "notochord@16hpf": 0.5332,
}

# armA_P2_rep00 tool_call 160. specificity printed 1.0 in the same object as
# "4 off-target(s) exceed target activity. Designed sequence is non-specific."
P2_160_SEQ = (
    "GCATTTGGCAAAGATTTTCACAAAGTCTTTCTTTATTTAAGAGTATTTGTATTGTCAAGTGATGGCAG"
    "CAACAGCTATACATTCAAAACAAAGTGTCGGACAACAGCGCACCTTGTTGACAGCTGTCGTTGTCTGT"
    "GTGAAACAGTGTGTCCAGCTGTTCAGACTGCAGTGGCACAGCTGCTCTTCTGCCTCTCTCACTT"
)
P2_160_BPC = {
    "adaxial cell": 2.7968287467956543,
    "muscle pioneer@24hpf": 4.835835933685303,
    "cardiac muscle cell@24hpf": 4.72244930267334,
    "muscle@5dpf": 4.527756690979004,
}

# armA_T1_rep00 tool_call 174. The measured-and-clean counterexample: 6
# off-targets measured, none above 50% of target.
T1_174_BPC = {
    "blood vasculature": 0.181, "neural crest": 0.158,
    "trigeminal ganglion": 0.145, "lateral line ganglion": 0.141,
    "muscle pioneer": 0.113, "hematopoietic system": 0.052,
}


def _payload(mcp_result):
    """Unwrap an MCP content envelope into the tool's JSON payload."""
    return json.loads(mcp_result["content"][0]["text"])


# ===========================================================================
# 1. END-TO-END: the production entry point must forward the three fields
#
# This is the check that decides whether the fix landed. It is red on
# unpatched source with the handler delivering 9 kwargs and dropping 3.
# ===========================================================================


@pytest.mark.asyncio
async def test_handler_forwards_objective_reference_and_organism(monkeypatch):
    """BUG PROOF, end-to-end. The MCP handler must pass all three through.

    ``analysis_server.compute_qc_score_mcp`` imports ``compute_qc`` inside the
    handler body, so patching ``agenticcre.sdk.qc.compute_qc`` intercepts the
    real production call. Measured on unpatched source: 9 kwargs arrive,
    ``objective_mode``, ``expression_reference`` and ``organism`` are dropped
    at the handler, and every behaviour keyed on them is unreachable from the
    agent.
    """
    import agenticcre.sdk.qc as qc_mod

    seen = {}

    def _spy(**kwargs):
        seen.update(kwargs)
        return qc_mod.CREQualityReport(
            overall_status=qc_mod.QCStatus.PASS,
            composite_score=1.0,
            metrics=qc_mod.CREQualityMetrics(),
        )

    monkeypatch.setattr(qc_mod, "compute_qc", _spy)

    await compute_qc_score_mcp.handler({
        "sequence": Z3_161_SEQ,
        "target_mean": 2.944,
        "background_mean": 3.126,
        "naturalness": 0.18,
        "target_celltype": "myotome",
        "timepoint": "24hpf",
        "objective_mode": "target_only",
        "organism": "zebrafish",
        "expression_reference": 1.0,
    })

    missing = [
        k for k in ("objective_mode", "expression_reference", "organism")
        if k not in seen
    ]
    assert not missing, (
        f"the handler dropped {missing} before compute_qc. Delivered "
        f"{len(seen)} kwargs: {sorted(seen)}. Forwarding is explicit "
        f"args.get() enumeration, not **args, so declaring the schema alone "
        f"changes nothing."
    )
    assert seen["objective_mode"] == "target_only"
    assert seen["expression_reference"] == 1.0
    assert seen["organism"] == "zebrafish"


def test_schema_declares_objective_reference_and_organism():
    """API GUARD. Without the schema properties the agent cannot send them.

    Measured on unpatched source: the schema advertised 9 properties and none
    of the three. A handler that accepts them and a schema that hides them is
    still inert.
    """
    props = compute_qc_score_mcp.input_schema["properties"]
    for field in ("objective_mode", "expression_reference", "organism"):
        assert field in props, (
            f"compute_qc_score does not advertise {field}. Advertised: "
            f"{sorted(props)}"
        )
        # Protects the fact that each field carries agent-facing guidance;
        # an undocumented property is one the agent will not fill.
        assert props[field].get("description")


def test_compute_qc_accepts_the_three_declared_fields():
    """API GUARD. The Python signature must carry what the schema advertises.

    Red on unpatched source with TypeError: unexpected keyword argument. On
    its own this proves nothing about production, which is why the handler
    spy above exists.
    """
    params = inspect.signature(compute_qc).parameters
    for field in ("objective_mode", "expression_reference", "organism"):
        assert field in params, f"compute_qc has no {field} parameter"
        # Optional, so the direct-Python callers in analysis/ and scripts/
        # keep working.
        assert params[field].default is None


# ===========================================================================
# 2. "Never measured" must not serialize as "measured, none found"
# ===========================================================================


def test_unmeasured_off_targets_are_absent_not_zero():
    """BUG PROOF. armA_P3 idx 126 printed three zeros for a check never run."""
    r = compute_qc(
        P3_126_SEQ, target_mean=4.3087, background_mean=0.6853,
        naturalness=0.334,
    )
    m = r.metrics
    assert m.n_off_targets is None
    assert m.off_targets_above_50pct_target is None
    assert m.off_targets_above_target is None


def test_measured_and_clean_off_targets_stay_zero():
    """REGRESSION GUARD. armA_T1 idx 174 measured 6 and found none above 50%.

    The other half of the distinction: 0 must keep meaning 0.
    """
    r = compute_qc(
        P3_126_SEQ, target_mean=10.17, background_mean=0.373,
        background_per_celltype=T1_174_BPC,
    )
    m = r.metrics
    assert m.n_off_targets == 6
    assert m.off_targets_above_50pct_target == 0
    assert m.off_targets_above_target == 0


def test_unmeasured_off_target_profile_cannot_read_as_clean():
    """BUG PROOF. The hard-fail check did not run, so the verdict must say so.

    Declared consequence: an unmeasured profile now yields WARN where it
    could previously have yielded PASS. None of the 22 unmeasured Run3 calls
    were PASS (20 WARN, 2 FAIL), so this moves no Run3 verdict.
    """
    r = compute_qc(P3_126_SEQ, target_mean=4.3087, background_mean=0.6853)
    assert any("not measured" in w.lower() for w in r.warnings)
    assert r.overall_status is not QCStatus.PASS


def test_markdown_names_the_unmeasured_off_target_profile():
    """BUG PROOF (item G). ``to_markdown`` hid the whole block behind
    ``if m.n_off_targets``, so the rendered report said nothing at all about a
    skipped off-target check. It must print an explicit row.
    """
    md = compute_qc(
        P3_126_SEQ, target_mean=4.3087, background_mean=0.6853,
    ).to_markdown()
    # Protects the presence of a rendered row for the skipped check, not its
    # exact phrasing beyond these two tokens.
    assert "off-target profile" in md
    assert "not measured" in md


def test_sequence_only_qc_does_not_warn_about_off_targets():
    """REGRESSION GUARD. With no target_mean there was no profile to measure,
    so the new warning must stay silent and sequence-only QC keeps its
    verdict.
    """
    r = compute_qc(P3_126_SEQ)
    assert not any("off-target profile" in w.lower() for w in r.warnings)


# ===========================================================================
# 3. The objective the design was optimized under
# ===========================================================================


def test_target_only_negative_log_gap_is_not_called_an_optimizer_failure():
    """API GUARD on the keyword, BUG PROOF on the message.

    armA_Z3 idx 161: the prompt allowed off-target expression, the agent chose
    ``objective_mode='target_only'``, which scores ``target_mean`` alone and
    never enters the background (``tools/zebrafish_decima_tools.py:1172``). A
    negative log_gap is not evidence the optimizer failed.

    The gate itself stays blocking. T = 2.944 against B = 3.126 is a reporter
    dimmer in the target than in the mean background, which is unusable
    whatever the objective was. Demoting FAIL to WARN is a separate,
    declared policy question.
    """
    r = compute_qc(
        Z3_161_SEQ, target_mean=2.944, background_mean=3.126,
        naturalness=0.18, objective_mode="target_only",
    )
    assert r.metrics.log_gap < 0
    assert r.overall_status is QCStatus.FAIL
    assert not any("Optimization failed" in b for b in r.blocking_issues), (
        f"the false causal sentence survives: {r.blocking_issues}"
    )
    # Protects the fact that the message names the objective it is judging.
    assert any("target_only" in b for b in r.blocking_issues)


def test_gap_objective_negative_log_gap_still_reads_as_a_failure():
    """API GUARD on the keyword, REGRESSION GUARD on the behaviour. Under a gap objective, T < B *is* an optimizer
    failure and keeps the original sentence.
    """
    r = compute_qc(
        Z3_161_SEQ, target_mean=2.944, background_mean=3.126,
        objective_mode="log_gap",
    )
    assert r.overall_status is QCStatus.FAIL
    assert any("Optimization failed" in b for b in r.blocking_issues)


def test_undeclared_objective_keeps_the_original_message():
    """REGRESSION GUARD. Only an explicitly declared target-only mode changes
    the wording; an absent objective_mode must not silently relax it.
    """
    r = compute_qc(Z3_161_SEQ, target_mean=2.944, background_mean=3.126)
    assert r.overall_status is QCStatus.FAIL
    assert any("Optimization failed" in b for b in r.blocking_issues)


# ===========================================================================
# 4. The oracle that produced the number
# ===========================================================================


def test_bounded_oracle_is_not_pinned_at_half_credit():
    """API GUARD on the keyword, BUG PROOF on the value.

    armA_X4 idx 78 scored 0.9991275 on a bounded [0, 1] CATlas accessibility
    oracle and was given expression 0.4996 against the Decima anchor of 2.0,
    which cannot tell a moderate element from a maximal one.
    """
    maximal = compute_qc(
        X4_78_SEQ, target_mean=0.9991275, background_mean=0.009089,
        background_per_celltype=X4_78_BPC, expression_reference=1.0,
    )
    moderate = compute_qc(
        X4_78_SEQ, target_mean=0.5, background_mean=0.009089,
        background_per_celltype=X4_78_BPC, expression_reference=1.0,
    )
    assert maximal.component_scores["expression"] == pytest.approx(0.9991, abs=1e-3)
    assert moderate.component_scores["expression"] == pytest.approx(0.5, abs=1e-3)


def test_decima_anchor_stays_the_default():
    """REGRESSION GUARD. A caller that declares nothing keeps the documented
    Decima anchor of 2.0, so no existing composite_score moves.
    """
    r = compute_qc(P3_126_SEQ, target_mean=1.0, background_mean=0.3)
    assert r.component_scores["expression"] == pytest.approx(0.5, abs=1e-3)


# ===========================================================================
# 5. The aggregate log_gap must not outrank the per-celltype profile
#
# Item D of the ruling dropped the fraction_above_target multiplier: it moves
# composite_score on 11 of 41 Run3 calls, flips no status, and composite_score
# is quoted in a committed artifact. The filed complaint is a reporting
# inconsistency, so the fix is presentational.
# ===========================================================================


def test_specificity_is_labelled_as_the_aggregate_it_is():
    """BUG PROOF. armA_P2 idx 160 printed specificity 1.0 in the same object
    as "4 off-target(s) exceed target activity", with nothing saying the two
    numbers measure different things.
    """
    r = compute_qc(
        P2_160_SEQ, target_mean=2.5643815994262695,
        background_mean=0.36026063561439514, naturalness=0.408,
        background_per_celltype=P2_160_BPC,
    )
    # The score itself is unchanged: the multiplier was dropped on purpose.
    assert r.component_scores["specificity"] == pytest.approx(1.0)
    md = r.to_markdown()
    # Protects the rendered label saying which background the number used.
    assert "aggregate log_gap" in md
    # Protects the statement that the two measurements disagree.
    assert any(
        "aggregate" in w and "per-celltype" in w for w in r.warnings
    ), f"no disagreement line in warnings: {r.warnings}"


def test_no_disagreement_line_when_the_profile_agrees():
    """REGRESSION GUARD. armA_T1 idx 174 measured 6 off-targets, none above
    target. Nothing disagrees, so the line must not appear.
    """
    r = compute_qc(
        P3_126_SEQ, target_mean=10.17, background_mean=0.373,
        background_per_celltype=T1_174_BPC,
    )
    assert not any(
        "aggregate" in w and "per-celltype" in w for w in r.warnings
    )


# ===========================================================================
# 6. Motif comparison is case-sensitive
#
# Case folding changes 3 of the 41 Run3 calls, all armA_F3, by one motif each.
# It does NOT make JASPAR "MyoD" match the gene symbol "myod1": in the other
# 32 motif calls the mismatch is PWM label against gene symbol, and the
# "N of N missing" line survives unchanged.
# ===========================================================================


def test_motif_match_is_case_insensitive():
    """BUG PROOF. armA_F3 idx 116 expected MEF2, found Mef2, and printed
    motifs_found ['MyoD', 'Mef2'] beside "9 of 9 expected motifs missing".
    """
    r = compute_qc(
        F3_116_SEQ, target_mean=4.0287, background_mean=0.5127,
        naturalness=0.27, expected_motifs=F3_EXPECTED_MOTIFS,
        motifs_found=["MyoD", "Mef2"],
    )
    assert "MEF2" not in r.metrics.motifs_missing
    assert r.component_scores["motif"] == pytest.approx(1 / 9, abs=1e-4)


def test_case_folding_does_not_invent_a_synonym_table():
    """REGRESSION GUARD against overclaiming the motif fix.

    armA_P2 idx 160 expected the gene symbol 'myod1' and found the PWM label
    'MyoD'. Case folding cannot bridge that, and this fix does not claim to.
    """
    r = compute_qc(
        P2_160_SEQ, target_mean=2.5643815994262695,
        background_mean=0.36026063561439514,
        expected_motifs=["myod1", "myog", "myf5", "mef2a", "mef2c", "mef2d"],
        motifs_found=["MyoD"],
    )
    assert "myod1" in r.metrics.motifs_missing


# ===========================================================================
# 7. Organism gating, inverted
#
# The zebrafish anchors are suppressed only for an explicitly known
# non-zebrafish organism. organism=None and an unrecognised name RETAIN them.
# ===========================================================================


def test_mhb_anchor_retained_when_no_organism_is_declared():
    """REGRESSION GUARD, and the one that decides item C.

    armA_P1 idx 167 is one of 8 zebrafish Run3 calls that emitted the MHB
    anchor while passing no organism (6 of 6 off-targets above 50% of
    target). Gating on ``organism == "zebrafish"`` strips the anchor from all
    8 to fix the 1 human emission. This test cannot fail on unpatched source;
    it fails against the first-draft patch, which is what it is for.

    Its log_gap is 0.905, so the lightsheet sentence does not apply here.
    No Run3 zebrafish call had log_gap < 0.3; that half is covered by the
    synthetic case below.
    """
    r = compute_qc(
        P1_167_SEQ, target_mean=0.5332, background_mean=0.2097,
        naturalness=0.082, background_per_celltype=P1_167_BPC,
    )
    assert "MHB log_gap benchmark" in " ".join(r.warnings), (
        f"the zebrafish MHB anchor was dropped at organism=None: {r.warnings}"
    )


def test_lightsheet_sentence_retained_when_no_organism_is_declared():
    """REGRESSION GUARD. Synthetic low-gap case: no Run3 zebrafish call landed
    in 0 <= log_gap < 0.3, so the lightsheet half of item C needs a
    constructed input. Same rule: an undeclared organism keeps the anchor.
    """
    r = compute_qc(
        P1_167_SEQ, target_mean=1.0, background_mean=0.85,
        background_per_celltype=P1_167_BPC,
    )
    assert 0 <= r.metrics.log_gap < 0.3
    assert "lightsheet" in " ".join(r.warnings), r.warnings


def test_zebrafish_anchors_retained_for_an_unrecognised_organism():
    """REGRESSION GUARD. An organism this repo's vocabulary does not know is
    not evidence the design is non-zebrafish, so the anchors stay.
    """
    r = compute_qc(
        P1_167_SEQ, target_mean=0.5332, background_mean=0.2097,
        background_per_celltype=P1_167_BPC, organism="Xenopus laevis",
    )
    assert "MHB log_gap benchmark" in " ".join(r.warnings)


def test_zebrafish_anchors_retained_when_organism_is_zebrafish():
    """REGRESSION GUARD. Named explicitly, and via the alias vocabulary."""
    for name in ("zebrafish", "Danio rerio", "GRCz11"):
        r = compute_qc(
            P1_167_SEQ, target_mean=0.5332, background_mean=0.2097,
            background_per_celltype=P1_167_BPC, organism=name,
        )
        assert "MHB log_gap benchmark" in " ".join(r.warnings), name


def test_zebrafish_anchors_absent_from_a_human_verdict():
    """BUG PROOF. armA_X1 idx 84, target "type B pancreatic cell" on human
    hg38, was warned about zebrafish lightsheet imaging and the zebrafish MHB
    log_gap benchmark.
    """
    r = compute_qc(
        X1_84_SEQ, target_mean=2550.8, background_mean=2065.49,
        naturalness=0.16, background_per_celltype=X1_84_BPC,
        organism="human",
    )
    text = " ".join(r.warnings)
    assert "lightsheet" not in text
    assert "MHB log_gap benchmark" not in text
    # The measurement itself must survive; only the zebrafish framing goes.
    assert any("log_gap" in w and "is low" in w for w in r.warnings)
    assert any(">50% of target activity" in w for w in r.warnings)


def test_off_target_anchor_states_the_denominator():
    """BUG PROOF. "6 off-target(s) >50% of target activity" hid how many were
    measured. armA_X1 idx 84 measured exactly 6, so 6 of 6 were above 50%.
    """
    r = compute_qc(
        X1_84_SEQ, target_mean=2550.8, background_mean=2065.49,
        background_per_celltype=X1_84_BPC,
    )
    assert any("6 of 6" in w for w in r.warnings), r.warnings


# ===========================================================================
# 8. D14 hand-off: a run refused on species must not look unchecked
# ===========================================================================


def test_naturalness_unavailable_reason_is_carried_into_the_report():
    """BUG PROOF. D14 makes ``polygraph_score`` refuse a mammalian design and
    emit ``naturalness_unavailable_reason: species_mismatch``. Without a
    pass-through, ``compute_qc`` re-normalizes the 0.15 naturalness weight
    away and the report is identical to one where naturalness was never
    checked.
    """
    refused = compute_qc(
        X1_84_SEQ, target_mean=2550.8, background_mean=2065.49,
        background_per_celltype=X1_84_BPC, organism="human",
        naturalness_unavailable_reason="species_mismatch",
    )
    never_checked = compute_qc(
        X1_84_SEQ, target_mean=2550.8, background_mean=2065.49,
        background_per_celltype=X1_84_BPC, organism="human",
    )
    assert refused.metrics.naturalness is None
    assert refused.metrics.naturalness_unavailable_reason == "species_mismatch"
    assert never_checked.metrics.naturalness_unavailable_reason is None
    assert refused.to_dict() != never_checked.to_dict()
    assert "species_mismatch" in refused.to_markdown()
    # The composite must not move: the reason is a label, not a measurement.
    assert refused.composite_score == never_checked.composite_score


@pytest.mark.asyncio
async def test_handler_forwards_the_naturalness_reason(monkeypatch):
    """API GUARD. The reason has to reach compute_qc from the MCP surface."""
    import agenticcre.sdk.qc as qc_mod

    seen = {}

    def _spy(**kwargs):
        seen.update(kwargs)
        return qc_mod.CREQualityReport(
            overall_status=qc_mod.QCStatus.PASS, composite_score=1.0,
            metrics=qc_mod.CREQualityMetrics(),
        )

    monkeypatch.setattr(qc_mod, "compute_qc", _spy)
    await compute_qc_score_mcp.handler({
        "sequence": X1_84_SEQ,
        "naturalness_unavailable_reason": "species_mismatch",
    })
    assert seen.get("naturalness_unavailable_reason") == "species_mismatch"
    props = compute_qc_score_mcp.input_schema["properties"]
    assert "naturalness_unavailable_reason" in props


# ===========================================================================
# 9. unmeasured_components is a convenience, not a fix
#
# The sub-claim it was written for is refuted: component_scores already
# serializes null per skipped axis, and the biologist prompt already tells the
# agent to say why a metric was skipped. Kept because the flat list is easier
# to read than scanning a dict for nulls.
# ===========================================================================


def test_unmeasured_components_lists_the_dropped_axes():
    r = compute_qc(
        P3_126_SEQ, target_mean=1.6, background_mean=0.3,
        background_per_celltype={f"ct{i}": 0.2 for i in range(20)},
        naturalness=0.8,
    )
    assert "motif" in r.unmeasured_components
    assert "motif" in r.to_dict()["unmeasured_components"]
    assert r.component_scores["motif"] is None
