"""Unit tests for ``score_motif_windows``.

Stubs the cisBP loader so tests don't touch the real CSV.

Covers:

1. Synthetic motif planted in known position → top window covers it.
2. Per-TF counts attribute hits to the right TF.
3. Stride controls window count.
4. Sequence shorter than window → single result, full sequence.
5. ``celltype_motifs`` re-weights the sort order.
6. Unsupported organism raises ``ValueError``.
7. Top-K is honoured.
"""

from __future__ import annotations

import json
import re

import pytest

from agenticcre.sdk.result import ChoppedWindow
from agenticcre.sdk.tools import motif_window_tools as mw


@pytest.fixture
def stub_cisbp(monkeypatch):
    """Stub the cisBP loader with two motifs: 'ACGTAC' (TF=tf_a) and 'TTTAA' (TF=tf_b)."""

    def fake_load():
        return [
            {
                "motif": "M_TFA",
                "tfs": ["tf_a"],
                "direct_tfs": ["tf_a"],
                "regex_fwd": re.compile("ACGTAC"),
                "regex_rev": re.compile("GTACGT"),
                "length": 6,
            },
            {
                "motif": "M_TFB",
                "tfs": ["tf_b"],
                "direct_tfs": ["tf_b"],
                "regex_fwd": re.compile("TTTAA"),
                "regex_rev": re.compile("TTAAA"),
                "length": 5,
            },
        ]

    # lru_cache wraps the function — clear via the wrapper, then replace
    mw._load_cisbp_zebrafish.cache_clear()
    monkeypatch.setattr(mw, "_load_cisbp_zebrafish", fake_load)
    return fake_load


def test_planted_motif_in_top_window(stub_cisbp):
    seq = "A" * 200 + "ACGTAC" + "A" * 200  # planted at pos 200
    res = mw.score_motif_windows(
        seq, organism="zebrafish", window=100, stride=50, top_k=3,
        include_hit_positions=False,
    )
    top = res["windows"][0]
    assert top["start"] <= 200 <= top["end"], (top["start"], top["end"])
    assert top["hit_count"] >= 1
    assert top["per_tf_counts"].get("tf_a", 0) >= 1


def test_per_tf_counts_attribute_correctly(stub_cisbp):
    # Two tf_a hits + one tf_b hit, all in the same 100-bp window
    seq = "ACGTAC" + "N" * 10 + "ACGTAC" + "N" * 10 + "TTTAA" + "N" * 50
    res = mw.score_motif_windows(
        seq, organism="zebrafish", window=100, stride=50, top_k=1,
        include_hit_positions=True,
    )
    w = res["windows"][0]
    assert w["per_tf_counts"].get("tf_a", 0) == 2
    assert w["per_tf_counts"].get("tf_b", 0) == 1


@pytest.mark.parametrize("annotation", ["direct", "indirect"])
def test_shared_matrix_assignments_are_order_independent(tmp_path, monkeypatch, annotation):
    path = tmp_path / "consensus.csv"
    monkeypatch.setattr(mw, "_cisbp_danio_path", lambda: path)
    other = "indirect" if annotation == "direct" else "direct"
    sequence = "ACGTACNGTACGTNACCCNCCCA"

    def scan(names):
        path.write_text(
            f"motif,consensus,{annotation},{other}\n"
            f'shared,ACGTAC,"{names}",\n'
            "single,ACCC,tf_c,\n"
            "unassigned,CCCA,,\n"
        )
        mw._load_cisbp_zebrafish.cache_clear()
        try:
            return mw.score_motif_windows(sequence, "zebrafish", celltype_motifs=["TF_A", "tf_b"])
        finally:
            mw._load_cisbp_zebrafish.cache_clear()

    result = scan("tf_b, tf_a, tf_b")
    assert result == scan("tf_a, tf_b")
    window = json.loads(json.dumps(result))["windows"][0]
    assert window["hit_count"] == 4
    assert window["celltype_weighted_count"] == 2
    assert window["per_tf_counts"] == {"tf_c": 1}
    assert window["per_motif"] == {
        "shared": {"hit_count": 2, "tfs": ["tf_a", "tf_b"]},
        "single": {"hit_count": 1, "tfs": ["tf_c"]},
        "unassigned": {"hit_count": 1, "tfs": []},
    }
    assert [(hit["motif"], hit["tf"], hit["strand"]) for hit in window["hit_positions"]] == [
        ("shared", None, "+"), ("shared", None, "-"),
        ("single", "tf_c", "+"), ("unassigned", None, "+"),
    ]
    stored = ChoppedWindow.from_dict({**window, "motif_hit_count": window["hit_count"]})
    assert stored.to_dict()["per_motif"] == window["per_motif"]
    assert stored.to_dict()["hit_positions"] == window["hit_positions"]


def test_old_window_without_matrix_attribution_round_trips():
    old = {"start": 0, "end": 4, "sequence": "ACGT", "motif_hit_count": 1,
           "per_tf_counts": {"old_first_factor": 1}, "celltype_weighted_count": None,
           "hit_positions": []}
    assert ChoppedWindow.from_dict(old).to_dict() == old


def test_celltype_motifs_reweight_sort(stub_cisbp):
    # Build a sequence with one TF-A-rich region and one TF-B-rich region
    a_region = ("ACGTAC" + "N" * 4) * 5     # 50bp; 5 tf_a hits
    b_region = ("TTTAA" + "N" * 5) * 5       # 50bp; 5 tf_b hits
    seq = a_region + "N" * 50 + b_region + "N" * 100

    # Without celltype_motifs: equal sort; both regions ~equally ranked
    # With celltype_motifs=["tf_b"]: TF-B region should rank first
    res = mw.score_motif_windows(
        seq, organism="zebrafish", window=60, stride=30, top_k=1,
        celltype_motifs=["tf_b"], include_hit_positions=False,
    )
    top = res["windows"][0]
    # tf_b region starts at offset 100; top window should overlap it
    assert top["start"] >= 50  # not the A region


def test_sequence_shorter_than_window(stub_cisbp):
    seq = "ACGTAC"
    res = mw.score_motif_windows(seq, organism="zebrafish", window=100, top_k=3)
    assert len(res["windows"]) == 1
    assert res["windows"][0]["sequence"] == seq
    assert res["windows"][0]["start"] == 0


def test_unsupported_organism_raises():
    with pytest.raises(ValueError, match="Unsupported organism"):
        mw.score_motif_windows("ACGT", organism="rat")


def test_top_k_honoured(stub_cisbp):
    seq = "A" * 1000
    res = mw.score_motif_windows(
        seq, organism="zebrafish", window=100, stride=50, top_k=2,
    )
    assert len(res["windows"]) <= 2
    for rank, w in enumerate(res["windows"], start=1):
        assert w["rank"] == rank


def test_revcomp_strand(stub_cisbp):
    # ACGTAC on the - strand reads as GTACGT on the + strand
    seq = "N" * 100 + "GTACGT" + "N" * 100
    res = mw.score_motif_windows(
        seq, organism="zebrafish", window=80, stride=20, top_k=1,
        include_hit_positions=True,
    )
    w = res["windows"][0]
    assert w["per_tf_counts"].get("tf_a", 0) >= 1


def test_motif_db_field(stub_cisbp):
    res = mw.score_motif_windows(
        "ACGT" * 200, organism="zebrafish", window=100, top_k=1,
    )
    assert res["motif_db"] == "cisBP_v2_danio_rerio"


@pytest.mark.parametrize("organism", ["human", "mouse"])
@pytest.mark.parametrize("window", [8, 50])
def test_fallback_hits_retain_their_actual_database_and_warning(monkeypatch, organism, window):
    from agenticcre.sdk.tools import jaspar_tools as jt

    sequence = "TTTCAGCTGTTT"
    fallback = jt._scan_with_fallback(sequence, 1e-4, 10000, True, reason="missing dependency")
    monkeypatch.setattr(jt, "jaspar_scan", lambda **kwargs: fallback)
    result = mw.score_motif_windows(sequence, organism, window=window, stride=2)
    assert result["motif_db"] == jt.FALLBACK_DATABASE_LABEL
    assert result["database_is_real"] is False
    assert result["p_values_available"] is False
    assert result["n_motifs_in_db"] == 3
    assert result["warning"] == fallback["warning"]
    assert result["pval_threshold_ignored"] == 1e-4
    assert any(w["hit_count"] > 0 for w in result["windows"])


@pytest.mark.parametrize("window", [8, 50])
def test_scan_failure_is_not_a_successful_zero_hit_window(monkeypatch, window):
    from agenticcre.sdk.tools import jaspar_tools as jt

    failure = {"error": "JASPAR scan failed: test failure", "database": "JASPAR2024_CORE_vertebrates",
               "database_is_real": True, "p_values_available": False}
    monkeypatch.setattr(jt, "jaspar_scan", lambda **kwargs: failure)
    result = mw.score_motif_windows("ACGT" * 5, "human", window=window)
    assert result["error"] == failure["error"]
    assert result["windows"] == []
    assert result["p_values_available"] is False


def test_real_zero_hit_scan_still_returns_ranked_windows(monkeypatch):
    from agenticcre.sdk.tools import jaspar_tools as jt

    empty = {"motifs": [], "database": "JASPAR2024_CORE_vertebrates", "database_is_real": True,
             "p_values_available": True, "n_motifs_in_db": 879, "n_tests": 1000}
    monkeypatch.setattr(jt, "jaspar_scan", lambda **kwargs: empty)
    result = mw.score_motif_windows("ACGT" * 5, "human", window=10, stride=5)
    assert "error" not in result
    assert result["database_is_real"] is True
    assert result["n_motifs_in_db"] == 879
    assert result["n_tests"] == 1000
    assert len(result["windows"]) == 3
    assert all(w["hit_count"] == 0 for w in result["windows"])


def test_invalid_dna_preserves_jaspar_validation_error():
    result = mw.score_motif_windows("ACGTZ", "human")
    assert "Invalid characters" in result["error"]
    assert result["windows"] == []
    assert result["database_is_real"] is False


@pytest.mark.parametrize("base, complement", [
    ("R", "Y"), ("Y", "R"), ("K", "M"), ("M", "K"),
    ("B", "V"), ("V", "B"), ("D", "H"), ("H", "D"),
    ("N", "N"), ("S", "S"), ("W", "W"),
])
def test_iupac_reverse_complement_in_both_cases(base, complement):
    assert mw._revcomp(base) == complement
    assert mw._revcomp(base.lower()) == complement.lower()


@pytest.mark.parametrize("consensus", ["ARTC", "artc"])
def test_ambiguous_consensus_retains_true_reverse_hits_only(monkeypatch, consensus):
    import pandas as pd

    table = pd.DataFrame([{"motif": "TEST", "consensus": consensus, "direct": "test_tf"}])
    monkeypatch.setattr(mw, "_cisbp_danio_path", lambda: "fixture.csv")
    monkeypatch.setattr(mw.pd, "read_csv", lambda *args, **kwargs: table)
    mw._load_cisbp_zebrafish.cache_clear()
    try:
        forward = mw._scan_cisbp("NNAGTCNNNN")
        reverse = mw._scan_cisbp(mw._revcomp("NNAGTCNNNN"))
        assert [(h["pos"], h["end"], h["strand"]) for h in forward] == [(2, 6, "+")]
        assert [(h["pos"], h["end"], h["strand"]) for h in reverse] == [(4, 8, "-")]
        assert mw._scan_cisbp("GAGT") == []
    finally:
        mw._load_cisbp_zebrafish.cache_clear()


@pytest.mark.parametrize("sequence, strand, positions", [
    ("AAAAA", "+", [0, 1]),
    ("TTTTT", "-", [0, 1]),
    ("AAAANAAAA", "+", [0, 5]),
    ("TTTTNTTTT", "-", [0, 5]),
])
def test_cisbp_retains_overlapping_and_separated_occurrences(monkeypatch, sequence, strand, positions):
    motif = {"motif": "TEST", "tfs": ["test_tf"], "direct_tfs": ["test_tf"],
             "regex_fwd": re.compile("AAAA"), "regex_rev": re.compile("TTTT"), "length": 4}
    monkeypatch.setattr(mw, "_load_cisbp_zebrafish", lambda: [motif])
    hits = mw._scan_cisbp(sequence)
    assert [(h["pos"], h["end"], h["strand"]) for h in hits] == [
        (p, p + 4, strand) for p in positions
    ]
    assert all(h["match"] == sequence[h["pos"]:h["end"]] for h in hits)


def test_truncated_motif_is_not_credited_to_candidate(stub_cisbp):
    result = mw.score_motif_windows("N"*8 + "ACGTAC" + "N"*6, "zebrafish",
                                    window=10, stride=10, top_k=2, celltype_motifs=["tf_a"])
    assert len(result["windows"]) == 2
    assert all(w["hit_count"] == 0 for w in result["windows"])
    assert all(w["celltype_weighted_count"] == 0 for w in result["windows"])
    assert all(w["hit_positions"] == [] for w in result["windows"])


def test_motif_ending_at_window_boundary_is_retained(stub_cisbp):
    result = mw.score_motif_windows("N"*8 + "ACGTAC" + "N"*6, "zebrafish",
                                    window=14, stride=14)
    candidate = result["windows"][0]
    assert candidate["hit_count"] == 1
    assert candidate["hit_positions"][0]["end"] == candidate["end"]


def test_every_returned_window_count_is_reproducible_by_rescanning(stub_cisbp):
    sequence = "N"*8 + "ACGTAC" + "N"*9 + "TTTAA" + "N"*26 + "GTACGT" + "N"*20
    result = mw.score_motif_windows(sequence, "zebrafish", window=20, stride=10, top_k=100)
    for candidate in result["windows"]:
        assert candidate["hit_count"] == len(mw._scan_cisbp(candidate["sequence"]))
        assert all(candidate["start"] <= h["pos"] < h["end"] <= candidate["end"]
                   for h in candidate["hit_positions"])
