"""
Unit tests for agenticcre.polygraph.scoring.quick_ood_score.

Covers the shared-RNG determinism bug fix: edit_distance_to_nearest must be
independent of a sequence's position within the input batch (each sequence
should sample the same deterministic reference subset for its edit-distance
calculation, regardless of how many sequences preceded it).
"""

import inspect

import pytest

from agenticcre.polygraph.scoring import quick_ood_score

REF = "zebrafish_cre_catalog"


def test_quick_ood_default_is_decima_fullwindow():
    from agenticcre.polygraph import scoring
    sig = inspect.signature(scoring.quick_ood_score)
    assert sig.parameters["reference_set"].default == "decima_fullwindow"


def test_batch_ood_default_is_decima_fullwindow():
    # batch_ood_analysis is quick_ood_score's batch sibling; its default must
    # track the same oracle-in-distribution reference (guards analysis.py:25).
    from agenticcre.polygraph import analysis
    sig = inspect.signature(analysis.batch_ood_analysis)
    assert sig.parameters["reference_set"].default == "decima_fullwindow"


def test_identical_to_reference_is_in_distribution():
    pytest.importorskip("polygraph")  # Genentech polygraph pkg; absent in plain-pip CI
    from agenticcre.polygraph.reference import load_reference_sequences
    ref_seq = load_reference_sequences(REF, max_sequences=50)["Sequence"].iloc[0]
    r = quick_ood_score([ref_seq], reference_set=REF, compute_edit_distance=False)
    # A sequence drawn from the reference should look in-distribution (low percentile)
    assert r["per_sequence"][0]["ood_percentile"] <= 50.0


def test_edit_distance_is_order_independent():
    pytest.importorskip("polygraph")  # Genentech polygraph pkg; absent in plain-pip CI
    a = "ACGT" * 50
    b = "GGCC" * 50
    r_ab = quick_ood_score([a, b], reference_set=REF, compute_edit_distance=True)
    r_ba = quick_ood_score([b, a], reference_set=REF, compute_edit_distance=True)
    # Same sequence must get the same edit distance regardless of position in the batch.
    ed = {s["sequence_idx"]: s.get("edit_distance_to_nearest") for s in r_ab["per_sequence"]}
    ed_rev = {s["sequence_idx"]: s.get("edit_distance_to_nearest") for s in r_ba["per_sequence"]}
    assert ed[0] == ed_rev[1]   # 'a' first vs 'a' second
    assert ed[1] == ed_rev[0]   # 'b' second vs 'b' first


def test_null_distribution_cached_across_calls(monkeypatch):
    """The self-distance null is built once and reused (perf), bit-identically."""
    pytest.importorskip("polygraph")  # Genentech polygraph pkg; absent in plain-pip CI
    from agenticcre.polygraph import scoring

    scoring._ref_self_dist_cache.clear()  # isolate the null cache only

    calls = {"n": 0}
    real_rs = scoring.np.random.RandomState

    def spy_rs(seed=None):
        if seed == 42:
            calls["n"] += 1
        return real_rs(seed)

    monkeypatch.setattr(scoring.np.random, "RandomState", spy_rs)

    seqs = ["ACGT" * 50]
    r1 = scoring.quick_ood_score(seqs, reference_set=REF, k=6, n_neighbors=10,
                                 compute_edit_distance=False)
    r2 = scoring.quick_ood_score(seqs, reference_set=REF, k=6, n_neighbors=10,
                                 compute_edit_distance=False)

    # Null RandomState(42) constructed on the first call only; second is a cache hit.
    assert calls["n"] == 1
    # Output is bit-identical across the two calls.
    assert (r1["summary"]["reference_self_distance_median"]
            == r2["summary"]["reference_self_distance_median"])
    assert (r1["per_sequence"][0]["ood_percentile"]
            == r2["per_sequence"][0]["ood_percentile"])
