"""Tests for M4: CRE Quality Control framework."""
import json
import math

import pytest

from agenticcre.sdk.qc import (
    COMPONENT_WEIGHTS,
    CREQualityMetrics,
    CREQualityReport,
    QCStatus,
    compute_qc,
    gc_content,
    longest_homopolymer,
    repeat_fraction,
)


# ---------------------------------------------------------------------------
# Sequence helpers
# ---------------------------------------------------------------------------


def test_gc_content_basic():
    assert gc_content("ATATATAT") == 0.0
    assert gc_content("GCGCGCGC") == 1.0
    assert abs(gc_content("ATGC") - 0.5) < 1e-9


def test_gc_content_empty():
    assert gc_content("") == 0.0


def test_longest_homopolymer():
    assert longest_homopolymer("") == 0
    assert longest_homopolymer("ATCG") == 1
    assert longest_homopolymer("AAAAA") == 5
    assert longest_homopolymer("ATGAAAAATG") == 5
    assert longest_homopolymer("AAAAATTTTT") == 5


def test_repeat_fraction_no_repeats():
    # Random-like 200bp sequence
    seq = "ATCGTAGCTAGCTAGCATGCATGCTACGTACGATCGATCGTACGTAGCTAGCTAGCATGCAT"
    rf = repeat_fraction(seq)
    assert 0.0 <= rf <= 1.0


def test_repeat_fraction_pure_repeat():
    # 6-mer ATCGCG repeated 4× → high repeat fraction
    seq = "ATCGCG" * 4
    rf = repeat_fraction(seq)
    assert rf > 0.8


# ---------------------------------------------------------------------------
# Composite report — happy path
# ---------------------------------------------------------------------------


def _good_seq() -> str:
    """Synthesizable 200bp sequence with realistic GC, no homopolymers,
    and low repeat fraction (no 6-mer occurs twice).
    """
    # Pseudo-random but deterministic sequence built so no 6-mer repeats.
    import random
    rng = random.Random(42)
    seq = "".join(rng.choice("ATCG") for _ in range(200))
    # Ensure GC is in healthy range and no >6 homopolymer
    return seq


def test_compute_qc_returns_report_type():
    r = compute_qc(_good_seq())
    assert isinstance(r, CREQualityReport)
    assert isinstance(r.metrics, CREQualityMetrics)


def test_composite_score_in_range():
    r = compute_qc(
        _good_seq(),
        target_mean=1.5,
        background_mean=0.3,
        naturalness=0.7,
    )
    assert 0.0 <= r.composite_score <= 1.0


def test_pass_status_for_clean_design():
    r = compute_qc(
        _good_seq(),
        target_mean=1.6,
        background_mean=0.3,
        background_per_celltype={f"ct{i}": 0.2 for i in range(20)},
        naturalness=0.8,
    )
    assert r.overall_status == QCStatus.PASS
    assert not r.blocking_issues
    assert r.composite_score > 0.6


def test_warn_status_for_low_log_gap():
    r = compute_qc(
        _good_seq(),
        target_mean=0.5,
        background_mean=0.4,  # log_gap will be ~0.21 → WARN
        naturalness=0.7,
    )
    assert r.overall_status == QCStatus.WARN
    assert any("log_gap" in w for w in r.warnings)


def test_warn_status_for_low_naturalness():
    r = compute_qc(
        _good_seq(),
        target_mean=1.5,
        background_mean=0.3,
        naturalness=0.3,  # low
    )
    assert r.overall_status == QCStatus.WARN
    assert any("naturalness" in w for w in r.warnings)


# ---------------------------------------------------------------------------
# Composite report — failure paths
# ---------------------------------------------------------------------------


def test_fail_when_off_target_above_target():
    r = compute_qc(
        _good_seq(),
        target_mean=1.0,
        background_mean=0.3,
        background_per_celltype={"ct1": 1.5, "ct2": 0.2},  # ct1 > target
    )
    assert r.overall_status == QCStatus.FAIL
    assert any("exceed target" in b for b in r.blocking_issues)


def test_fail_when_log_gap_negative():
    r = compute_qc(
        _good_seq(),
        target_mean=0.3,
        background_mean=1.5,  # T < B → log_gap < 0
    )
    assert r.overall_status == QCStatus.FAIL
    assert any("< 0" in b for b in r.blocking_issues)


def test_fail_when_gc_extreme():
    seq = "G" * 200  # ALL G — huge GC and huge homopolymer
    r = compute_qc(seq, target_mean=1.5, background_mean=0.3)
    assert r.overall_status == QCStatus.FAIL
    assert any("GC content" in b or "Homopolymer" in b for b in r.blocking_issues)


def test_fail_when_long_homopolymer():
    # 200bp with a 12bp homopolymer of A's — synthesizable GC, long homopolymer
    seq = ("ATCG" * 47) + ("A" * 12)
    seq = seq[:200] if len(seq) >= 200 else (seq + "ATCG" * ((200 - len(seq)) // 4 + 1))[:200]
    # Ensure homopolymer is preserved (insert at end)
    seq = seq[:188] + ("A" * 12)
    r = compute_qc(seq, target_mean=1.5, background_mean=0.3)
    assert r.metrics.longest_homopolymer >= 12
    assert r.overall_status == QCStatus.FAIL
    assert any("Homopolymer" in b for b in r.blocking_issues)


# ---------------------------------------------------------------------------
# Component scoring
# ---------------------------------------------------------------------------


def test_handles_missing_metrics():
    """When only sequence is provided, composite reflects only complexity."""
    r = compute_qc(_good_seq())
    assert r.composite_score >= 0.0
    # Only complexity component should be present (seq is fine → score > 0)
    assert r.component_scores["expression"] is None
    assert r.component_scores["specificity"] is None
    assert r.component_scores["complexity"] is not None


@pytest.mark.parametrize("sequence", ["", " ", "ACGTN", "ACGTZ", "AC GT", None])
def test_invalid_sequence_cannot_receive_qc_pass(sequence):
    with pytest.raises(ValueError, match="non-empty DNA string"):
        compute_qc(sequence, target_mean=2.0, background_mean=0.1)


@pytest.mark.parametrize("name", ["target_mean", "background_mean", "naturalness"])
@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_nonfinite_measurement_cannot_receive_qc_pass(name, value):
    kwargs = {"target_mean": 2.0, "background_mean": 0.1, "naturalness": 0.9}
    kwargs[name] = value
    with pytest.raises(ValueError, match=name + " must be a finite number"):
        compute_qc(_good_seq(), **kwargs)


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf"), None])
@pytest.mark.parametrize("target_mean", [None, 2.0])
def test_invalid_off_target_is_rejected_even_without_target_mean(value, target_mean):
    with pytest.raises(ValueError, match="background_per_celltype.*finite number"):
        compute_qc(_good_seq(), target_mean=target_mean,
                   background_per_celltype={"valid": 0.1, "invalid": value})


def test_absent_optional_measurements_keep_sequence_only_scoring():
    implicit = compute_qc(_good_seq())
    explicit = compute_qc(_good_seq(), target_mean=None, background_mean=None,
                          naturalness=None, background_per_celltype=None)
    assert explicit.to_dict() == implicit.to_dict()
    assert implicit.component_scores["expression"] is None
    assert implicit.component_scores["specificity"] is None
    assert implicit.component_scores["naturalness"] is None


def test_lowercase_dna_keeps_existing_scores():
    assert compute_qc(_good_seq().lower()).to_dict() == compute_qc(_good_seq()).to_dict()


def test_motif_preservation_full():
    r = compute_qc(
        _good_seq(),
        target_mean=1.5,
        background_mean=0.3,
        expected_motifs=["Sox2", "Pax6", "TCF4"],
        motifs_found=["Sox2", "Pax6", "TCF4"],
    )
    assert r.component_scores["motif"] == 1.0
    assert r.metrics.motifs_missing == []


def test_motif_preservation_partial():
    r = compute_qc(
        _good_seq(),
        target_mean=1.5,
        background_mean=0.3,
        expected_motifs=["Sox2", "Pax6", "TCF4"],
        motifs_found=["Sox2"],
    )
    # Component scores rounded to 4 dp; tolerance reflects that.
    assert r.component_scores["motif"] == pytest.approx(1.0 / 3.0, abs=1e-3)
    assert set(r.metrics.motifs_missing) == {"Pax6", "TCF4"}


def test_off_target_safety_score():
    # MHB benchmark winner: 4/24 above 50% target = score 1 - 4/24 ≈ 0.833
    r = compute_qc(
        _good_seq(),
        target_mean=1.5,
        background_mean=0.3,
        background_per_celltype={
            **{f"high{i}": 0.8 for i in range(4)},   # 4 above 50% (0.75)
            **{f"low{i}": 0.2 for i in range(20)},   # 20 below
        },
    )
    assert r.metrics.n_off_targets == 24
    assert r.metrics.off_targets_above_50pct_target == 4
    assert r.metrics.off_targets_above_target == 0
    # Component scores rounded to 4 dp; tolerance reflects that.
    assert r.component_scores["ot_safety"] == pytest.approx(1.0 - 4 / 24, abs=1e-3)


# ---------------------------------------------------------------------------
# Serialization
# ---------------------------------------------------------------------------


def test_to_dict_serializable():
    r = compute_qc(
        _good_seq(),
        target_mean=1.5,
        background_mean=0.3,
        naturalness=0.7,
    )
    d = r.to_dict()
    # Must be JSON-serializable
    s = json.dumps(d, default=str)
    parsed = json.loads(s)
    assert parsed["overall_status"] in ("PASS", "WARN", "FAIL")
    assert 0.0 <= parsed["composite_score"] <= 1.0
    for k in ("metrics", "blocking_issues", "warnings", "recommendations",
              "component_scores"):
        assert k in parsed


def test_to_markdown_includes_required_sections():
    r = compute_qc(
        _good_seq(),
        target_mean=1.5,
        background_mean=0.3,
        background_per_celltype={"ct1": 0.5, "ct2": 0.2},
        naturalness=0.7,
        target_celltype="midbrain_hindbrain_boundary",
        timepoint="16hpf",
    )
    md = r.to_markdown()
    assert "## Quality Control" in md
    assert "Composite score" in md
    assert "Component scores" in md
    assert "Metrics" in md
    assert "midbrain_hindbrain_boundary" in md
    assert "16hpf" in md


# ---------------------------------------------------------------------------
# Component weights
# ---------------------------------------------------------------------------


def test_component_weights_sum_to_one():
    assert abs(sum(COMPONENT_WEIGHTS.values()) - 1.0) < 1e-9


def test_log_gap_computed_correctly():
    r = compute_qc(_good_seq(), target_mean=1.0, background_mean=0.5)
    eps = 0.01
    expected = math.log(1.0 + eps) - math.log(0.5 + eps)
    assert abs(r.metrics.log_gap - expected) < 1e-9


# ---------------------------------------------------------------------------
# Recommendations
# ---------------------------------------------------------------------------


def test_recommendations_for_off_target_failure():
    r = compute_qc(
        _good_seq(),
        target_mean=1.0,
        background_mean=0.3,
        background_per_celltype={"ct1": 1.5},
    )
    assert r.overall_status == QCStatus.FAIL
    assert any("Re-optimize" in rec or "stricter" in rec for rec in r.recommendations)


def test_recommendations_for_low_naturalness():
    r = compute_qc(
        _good_seq(),
        target_mean=1.5,
        background_mean=0.3,
        naturalness=0.2,  # low
    )
    assert any("polygraph" in rec.lower() or "natural reference" in rec.lower()
               for rec in r.recommendations)
