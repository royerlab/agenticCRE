"""D10 regression: compute_qc must see the objective, the oracle anchor and
the organism, and must not report an unmeasured off-target profile as zero.

Two halves, and the second is where the previous attempt at this fix died.

1. ``qc.py`` judged every design against zebrafish-Decima-log_gap assumptions
   it could not see past. The three off-target counters defaulted to ``0`` and
   were populated only when a per-celltype background was supplied, so the
   off-target hard fail could not fire on a profile that was never measured,
   and neither the verdict text nor ``to_markdown`` said the check had been
   skipped. ``_score_expression`` divided by a hardcoded Decima anchor of 2.0
   on every oracle. ``compute_qc`` took no ``objective_mode``, so log_gap < 0
   always read "Optimization failed." The lightsheet and MHB sentences were
   unconditional. Motif comparison was case-sensitive.

2. ``mcp/analysis_server.py`` is the only production caller and forwards to
   ``compute_qc`` by explicit ``args.get()`` enumeration, not ``**args``.
   Adding parameters to ``compute_qc`` alone changes nothing the agent can
   reach.
"""
import asyncio
import json

import pytest

from agenticcre.sdk import qc as qc_mod
from agenticcre.sdk.qc import QCStatus, compute_qc

SEQ = ("ACGTACGTAGCTAGCATCGATCGTAGCTAGCTAACGTACGTAGCTAGCATCGATCGTAGCTAGCTA"
       "ACGTACGTAGCTAGCATCGATCGTAGCTAGCTAACGTACGTAGCTAGCATCGATCGTAGCTAGCTA"
       "ACGTACGTAGCTAGCATCGATCGTAGCTAGCTAACGTACGTAGCTAGCATCGATCGTAGCTAGCTA")


def _call_handler(**args):
    from agenticcre.mcp.analysis_server import compute_qc_score_mcp

    out = asyncio.run(compute_qc_score_mcp.handler(args))
    return json.loads(out["content"][0]["text"])


# =====================================================================
# Half 2 — the production entry point. This is the decisive check.
# =====================================================================
def test_the_mcp_handler_forwards_the_declared_context(monkeypatch):
    """Runs through the production entry point, never compute_qc directly.

    The handler enumerates its forwards, so a parameter added to compute_qc
    and not added here is unreachable from the agent. Before this fix the
    handler delivered 9 kwargs and dropped all four new ones.
    """
    captured = {}

    def _spy(**kwargs):
        captured.update(kwargs)
        return compute_qc(**kwargs)

    monkeypatch.setattr(qc_mod, "compute_qc", _spy)
    _call_handler(
        sequence=SEQ,
        target_mean=1.0,
        background_mean=0.5,
        objective_mode="target_only",
        expression_reference=1.0,
        organism="human",
        naturalness_unavailable_reason="species_mismatch",
    )
    wanted = [
        "objective_mode",
        "expression_reference",
        "organism",
        "naturalness_unavailable_reason",
    ]
    dropped = [k for k in wanted if k not in captured]
    assert not dropped, (
        f"the handler dropped {dropped} before compute_qc. Delivered "
        f"{sorted(captured)}"
    )
    assert captured["objective_mode"] == "target_only"
    assert captured["expression_reference"] == 1.0
    assert captured["organism"] == "human"
    assert captured["naturalness_unavailable_reason"] == "species_mismatch"


def test_the_published_schema_advertises_the_declared_context():
    """A handler that accepts a field nobody can see is still unreachable."""
    from agenticcre.mcp.analysis_server import compute_qc_score_mcp

    props = compute_qc_score_mcp.input_schema["properties"]
    for name in (
        "objective_mode",
        "expression_reference",
        "organism",
        "naturalness_unavailable_reason",
    ):
        assert name in props, f"{name} is not published in the tool schema"


# =====================================================================
# Half 1 — an unmeasured off-target profile is absent, not zero.
# =====================================================================
def test_unmeasured_off_target_counters_are_none_not_zero():
    r = compute_qc(sequence=SEQ, target_mean=1.0, background_mean=0.2)
    assert r.metrics.n_off_targets is None
    assert r.metrics.off_targets_above_50pct_target is None
    assert r.metrics.off_targets_above_target is None


def test_measured_empty_off_target_profile_still_counts_as_measured():
    """0 measured off-targets above threshold is a different fact from an
    unmeasured profile. The counters must be 0, not None."""
    r = compute_qc(
        sequence=SEQ,
        target_mean=1.0,
        background_mean=0.2,
        background_per_celltype={"a": 0.1, "b": 0.2},
    )
    assert r.metrics.n_off_targets == 2
    assert r.metrics.off_targets_above_target == 0


def test_unmeasured_off_target_profile_warns():
    r = compute_qc(sequence=SEQ, target_mean=1.0, background_mean=0.2)
    assert any("not measured" in w for w in r.warnings), r.warnings
    assert r.overall_status is not QCStatus.PASS


def test_unmeasured_off_target_profile_is_named_in_the_markdown():
    """The whole off-target block used to hide behind ``if m.n_off_targets``,
    so a skipped check left no trace in the rendered report."""
    md = compute_qc(sequence=SEQ, target_mean=1.0, background_mean=0.2).to_markdown()
    assert "| off-target profile | not measured |" in md


def test_unmeasured_components_are_listed():
    r = compute_qc(sequence=SEQ, target_mean=1.0, background_mean=0.2)
    assert "ot_safety" in r.unmeasured_components
    assert "naturalness" in r.unmeasured_components
    assert "expression" not in r.unmeasured_components
    assert "unmeasured_components" in r.to_dict()


# =====================================================================
# Half 1 — the oracle's own full-credit anchor.
# =====================================================================
def test_expression_reference_rescales_a_bounded_oracle():
    """A bounded [0,1] accessibility oracle scored against the Decima anchor
    of 2.0 is pinned at half credit and cannot tell a moderate element from a
    maximal one."""
    decima_anchor = compute_qc(sequence=SEQ, target_mean=0.999)
    bounded = compute_qc(sequence=SEQ, target_mean=0.999, expression_reference=1.0)
    assert decima_anchor.component_scores["expression"] == pytest.approx(0.4995, abs=1e-4)
    assert bounded.component_scores["expression"] == pytest.approx(0.999, abs=1e-4)


def test_expression_reference_defaults_to_the_decima_anchor():
    assert qc_mod.DECIMA_EXPRESSION_REFERENCE == 2.0
    r = compute_qc(sequence=SEQ, target_mean=2.0)
    assert r.component_scores["expression"] == pytest.approx(1.0)


# =====================================================================
# Half 1 — objective_mode.
# =====================================================================
def test_target_only_negative_log_gap_is_not_called_an_optimizer_failure():
    """Under target_only the background never entered the score, so
    "Optimization failed." is false. The gate still fires."""
    r = compute_qc(
        sequence=SEQ,
        target_mean=2.944,
        background_mean=3.126,
        objective_mode="target_only",
    )
    assert r.overall_status is QCStatus.FAIL
    joined = " ".join(r.blocking_issues)
    assert "Optimization failed." not in joined
    assert "not an optimizer failure" in joined


def test_a_gap_objective_keeps_the_optimizer_failure_wording():
    r = compute_qc(
        sequence=SEQ,
        target_mean=2.944,
        background_mean=3.126,
        objective_mode="log_gap",
    )
    assert any("Optimization failed." in b for b in r.blocking_issues)


def test_an_undeclared_objective_keeps_the_optimizer_failure_wording():
    r = compute_qc(sequence=SEQ, target_mean=2.944, background_mean=3.126)
    assert any("Optimization failed." in b for b in r.blocking_issues)


# =====================================================================
# Half 1 — organism gating. The default is INVERTED against the obvious
# reading: anchors are kept unless a KNOWN non-zebrafish organism is named.
# =====================================================================
def _low_gap_report(**kw):
    return compute_qc(sequence=SEQ, target_mean=1.0, background_mean=0.95, **kw)


def test_lightsheet_sentence_retained_when_no_organism_is_declared():
    """In an earlier benchmark no call declared an organism and most anchor
    emissions were on zebrafish designs. Gating on organism == 'zebrafish'
    would have removed nearly all of them."""
    assert any("lightsheet" in w for w in _low_gap_report().warnings)


def test_zebrafish_anchors_retained_for_an_unrecognised_organism():
    """An unrecognised name is not evidence the design is non-zebrafish."""
    assert any(
        "lightsheet" in w for w in _low_gap_report(organism="Xenopus laevis").warnings
    )


def test_lightsheet_sentence_kept_for_zebrafish():
    assert any("lightsheet" in w for w in _low_gap_report(organism="zebrafish").warnings)


def test_lightsheet_sentence_dropped_for_a_known_non_zebrafish_organism():
    warns = _low_gap_report(organism="human").warnings
    assert not any("lightsheet" in w for w in warns), warns
    # The measurement itself survives; only the zebrafish calibration goes.
    assert any("log_gap" in w and "is low" in w for w in warns), warns


def test_mhb_anchor_retained_when_no_organism_is_declared():
    r = compute_qc(
        sequence=SEQ,
        target_mean=1.0,
        background_mean=0.8,
        background_per_celltype={f"ct{i}": 0.9 for i in range(6)},
    )
    assert any("MHB" in w for w in r.warnings), r.warnings


def test_mhb_anchor_dropped_for_a_known_non_zebrafish_organism():
    r = compute_qc(
        sequence=SEQ,
        target_mean=1.0,
        background_mean=0.8,
        background_per_celltype={f"ct{i}": 0.9 for i in range(6)},
        organism="mouse",
    )
    assert not any("MHB" in w for w in r.warnings), r.warnings
    # The count and its denominator survive.
    assert any("6 of 6 off-target(s)" in w for w in r.warnings), r.warnings


def test_the_above_50pct_warning_carries_its_denominator():
    r = compute_qc(
        sequence=SEQ,
        target_mean=1.0,
        background_mean=0.8,
        background_per_celltype={f"ct{i}": 0.9 for i in range(6)},
    )
    assert any("6 of 6 off-target(s)" in w for w in r.warnings), r.warnings


# =====================================================================
# Half 1 — motif case folding, and the limit of that claim.
# =====================================================================
def test_motif_match_is_case_insensitive():
    r = compute_qc(
        sequence=SEQ,
        expected_motifs=["MYOD", "MEF2"],
        motifs_found=["MyoD", "Mef2"],
    )
    assert r.metrics.motifs_missing == []
    assert r.component_scores["motif"] == pytest.approx(1.0)


def test_case_folding_does_not_bridge_a_pwm_label_to_a_gene_symbol():
    """The limit of the claim, pinned so it cannot drift: JASPAR 'MyoD' still
    does not match the gene symbol 'myod1'."""
    r = compute_qc(sequence=SEQ, expected_motifs=["myod1"], motifs_found=["MyoD"])
    assert r.metrics.motifs_missing == ["myod1"]


# =====================================================================
# Half 1 — the aggregate specificity component disagrees with the profile.
# =====================================================================
def test_aggregate_specificity_disagreement_is_stated():
    r = compute_qc(
        sequence=SEQ,
        target_mean=1.0,
        background_mean=0.2,
        background_per_celltype={"a": 1.5, "b": 0.1},
    )
    assert r.overall_status is QCStatus.FAIL
    assert any("disagrees with the per-celltype profile" in w for w in r.warnings)


def test_the_specificity_component_is_labelled_in_the_markdown():
    md = compute_qc(sequence=SEQ, target_mean=1.0, background_mean=0.2).to_markdown()
    assert "specificity (aggregate log_gap)" in md
    # The dict key is unchanged: COMPONENT_WEIGHTS, cli/review.py and
    # synthesis_server.py all index by it.
    assert "specificity" in qc_mod.COMPONENT_WEIGHTS


# =====================================================================
# Half 1 — naturalness: refused is not the same as never checked.
# =====================================================================
def test_naturalness_refusal_reason_reaches_the_markdown():
    md = compute_qc(
        sequence=SEQ,
        target_mean=1.0,
        naturalness_unavailable_reason="species_mismatch",
    ).to_markdown()
    assert "| naturalness | not measured (species_mismatch) |" in md


def test_naturalness_never_checked_prints_no_reason():
    """Without a reason the metrics table stays silent. Only the component
    table shows the dropped axis, as 'n/a'."""
    md = compute_qc(sequence=SEQ, target_mean=1.0).to_markdown()
    assert "not measured (" not in md
    assert "| naturalness | n/a | 0.15 |" in md
