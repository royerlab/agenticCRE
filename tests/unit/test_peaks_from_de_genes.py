"""Unit tests for ``peaks_from_de_genes``.

Covers:

1. Side filtering is strand-aware (peak_center vs TSS plus strand).
2. Peak-type filter excludes exonic + intronic (the "ignore peaks
   within gene body" rule).
3. ``organism != "zebrafish"`` raises ``NotImplementedError``.
4. ``side`` value validation.
5. Missing-cache case returns a structured error dict, not an exception.
6. ``target_celltype`` sort puts top1-matching peaks first.

These tests stub ``marker_gene_peaks.peaks_for_genes`` and the GTF
lookup so they run offline.
"""

from __future__ import annotations

from unittest import mock

import pandas as pd
import pytest

from agenticcre.sdk.tools import peaks_parts_list_tools as ppl


@pytest.fixture(autouse=True)
def local_cache_file(monkeypatch, tmp_path):
    # The scientific utility is stubbed below, but availability uses a real
    # local file so these tests never depend on a configured lab cache.
    cache = tmp_path / "fixture.parquet"
    cache.touch()
    monkeypatch.setenv("AGENTICCRE_PEAK_CACHE", str(cache))


def _make_df():
    return pd.DataFrame(
        [
            # Upstream intergenic, MHB
            {
                "peak_id": "1-1000-1500", "chrom": "1", "start": 1000, "end": 1500,
                "length": 500, "peak_type": "intergenic", "distance_to_tss": 3000,
                "linked_gene": "g1", "nearest_gene": "g1", "query_gene": "g1",
                "via_linked": True, "via_nearest": True,
                "top1_celltype": "midbrain_hindbrain_boundary", "top1_z": 3.5,
                "top2_celltype": "hindbrain", "top2_z": 2.1,
                "top3_celltype": "optic_cup", "top3_z": 1.8,
                "max_z": 3.5, "tau": 0.7, "gini": 0.6, "max_accessibility": 10.0,
            },
            # Downstream intergenic (start > tss), should be dropped by side=upstream
            {
                "peak_id": "1-6000-6500", "chrom": "1", "start": 6000, "end": 6500,
                "length": 500, "peak_type": "intergenic", "distance_to_tss": 1500,
                "linked_gene": "g1", "nearest_gene": "g1", "query_gene": "g1",
                "via_linked": True, "via_nearest": False,
                "top1_celltype": "neural", "top1_z": 2.5,
                "top2_celltype": "x", "top2_z": 1.0,
                "top3_celltype": "y", "top3_z": 0.5,
                "max_z": 2.5, "tau": 0.5, "gini": 0.4, "max_accessibility": 8.0,
            },
            # Upstream intronic — dropped by peak_type
            {
                "peak_id": "1-1700-2000", "chrom": "1", "start": 1700, "end": 2000,
                "length": 300, "peak_type": "intronic", "distance_to_tss": 2700,
                "linked_gene": "g1", "nearest_gene": "g1", "query_gene": "g1",
                "via_linked": True, "via_nearest": False,
                "top1_celltype": "midbrain_hindbrain_boundary", "top1_z": 4.0,
                "top2_celltype": "x", "top2_z": 1.0,
                "top3_celltype": "y", "top3_z": 0.5,
                "max_z": 4.0, "tau": 0.5, "gini": 0.4, "max_accessibility": 9.0,
            },
            # Upstream promoter — kept; low z
            {
                "peak_id": "1-3000-3500", "chrom": "1", "start": 3000, "end": 3500,
                "length": 500, "peak_type": "promoter", "distance_to_tss": 750,
                "linked_gene": "g1", "nearest_gene": "g1", "query_gene": "g1",
                "via_linked": True, "via_nearest": False,
                "top1_celltype": "neural", "top1_z": 2.1,
                "top2_celltype": "x", "top2_z": 1.0,
                "top3_celltype": "y", "top3_z": 0.5,
                "max_z": 2.1, "tau": 0.3, "gini": 0.2, "max_accessibility": 5.0,
            },
        ]
    )


def _patch_utility(monkeypatch, df):
    """Patch the lazy loader so the tool never touches the real cache."""
    monkeypatch.setattr(ppl, "_load_marker_utility", lambda: lambda **kw: df)


def _patch_tss(monkeypatch, tss):
    """Stub the GTF scan so these tests never read the shared reference file.

    The seam is ``_lookup_gene_loci``, the one function that reads the GTF.
    ``_lookup_tss`` derives from it, so patching the scan covers both and keeps
    the single-record case honest: one locus per symbol, or none at all.
    """
    def fake_loci(genes, gtf_path=None):
        if tss is None:
            return {gene: [] for gene in genes}
        chrom, position, strand = tss
        return {
            gene: [{
                "gene_id": f"ENS-{gene}",
                "chrom": chrom,
                "start": position,
                "end": position,
                "strand": strand,
                "tss_position": position,
            }]
            for gene in genes
        }

    monkeypatch.setattr(ppl, "_lookup_gene_loci", fake_loci)
    # Both memos key on (gene, gtf_path), and every test here queries "g1"
    # against the same resolved path, so a stale entry would leak across tests.
    monkeypatch.setattr(ppl, "_TSS_CACHE", {})
    monkeypatch.setattr(ppl, "_LOCI_CACHE", {})


def test_organism_not_zebrafish_raises():
    with pytest.raises(NotImplementedError, match="human"):
        ppl.peaks_from_de_genes(genes=["g1"], organism="human")


def test_invalid_side_raises():
    with pytest.raises(ValueError, match="side must be"):
        ppl.peaks_from_de_genes(genes=["g1"], side="elsewhere")


def test_side_upstream_strand_aware_plus(monkeypatch):
    _patch_utility(monkeypatch, _make_df())
    # gene on + strand at TSS=5000 → upstream is peak_center < 5000
    _patch_tss(monkeypatch, ("1", 5000, "+"))

    res = ppl.peaks_from_de_genes(
        genes=["g1"], organism="zebrafish", min_z=0.0,
        side="upstream", peak_type_keep=["intergenic", "promoter"],
    )
    ids = {p["peak_id"] for p in res["peaks"]}
    # 1-1000-1500: center=1250 < 5000 → upstream, intergenic → kept
    # 1-6000-6500: center=6250 > 5000 → downstream → dropped
    # 1-1700-2000: intronic → dropped by peak_type
    # 1-3000-3500: center=3250 < 5000 → upstream, promoter → kept
    assert ids == {"1-1000-1500", "1-3000-3500"}
    summary = res["filter_summary"]
    assert summary["n_dropped_side"] == 1
    assert summary["n_dropped_peak_type"] == 1


def test_side_upstream_strand_aware_minus(monkeypatch):
    _patch_utility(monkeypatch, _make_df())
    # On - strand, upstream means peak_center > TSS
    _patch_tss(monkeypatch, ("1", 5000, "-"))

    res = ppl.peaks_from_de_genes(
        genes=["g1"], organism="zebrafish", min_z=0.0,
        side="upstream", peak_type_keep=["intergenic", "promoter"],
    )
    ids = {p["peak_id"] for p in res["peaks"]}
    # 1-6000-6500: center > 5000 → upstream on - strand → kept
    # 1-1000-1500, 1-3000-3500: center < 5000 → downstream → dropped
    assert ids == {"1-6000-6500"}


def test_peak_type_filter_excludes_intronic_exonic(monkeypatch):
    _patch_utility(monkeypatch, _make_df())
    _patch_tss(monkeypatch, ("1", 5000, "+"))

    res = ppl.peaks_from_de_genes(
        genes=["g1"], organism="zebrafish", min_z=0.0, side="both",
        peak_type_keep=["intergenic", "promoter"],
    )
    types = {p["peak_type"] for p in res["peaks"]}
    assert "intronic" not in types
    assert "exonic" not in types


def test_min_z_floor(monkeypatch):
    _patch_utility(monkeypatch, _make_df())
    _patch_tss(monkeypatch, ("1", 5000, "+"))

    res = ppl.peaks_from_de_genes(
        genes=["g1"], organism="zebrafish", min_z=3.0,
        side="upstream", peak_type_keep=["intergenic", "promoter"],
    )
    # Only 1-1000-1500 (z=3.5) passes; 1-3000-3500 (z=2.1) dropped
    ids = [p["peak_id"] for p in res["peaks"]]
    assert ids == ["1-1000-1500"]
    assert res["filter_summary"]["n_dropped_min_z"] == 1


def test_target_celltype_sort_puts_matches_first(monkeypatch):
    _patch_utility(monkeypatch, _make_df())
    _patch_tss(monkeypatch, ("1", 5000, "+"))

    res = ppl.peaks_from_de_genes(
        genes=["g1"], organism="zebrafish", min_z=0.0, side="upstream",
        peak_type_keep=["intergenic", "promoter"],
        target_celltype="midbrain hindbrain boundary",  # hyphen/space
    )
    ids = [p["peak_id"] for p in res["peaks"]]
    # MHB-matching peak first regardless of max_z
    assert ids[0] == "1-1000-1500"


def test_missing_cache_returns_error_dict(monkeypatch):
    monkeypatch.setattr(ppl.os.path, "exists", lambda p: False)
    res = ppl.peaks_from_de_genes(genes=["g1"], cache_path="/nonexistent.parquet")
    assert res["error"] == "cache_not_found"
    assert res["peaks"] == []
    assert res["n_returned"] == 0


def test_max_distance_filter(monkeypatch):
    _patch_utility(monkeypatch, _make_df())
    _patch_tss(monkeypatch, ("1", 5000, "+"))

    res = ppl.peaks_from_de_genes(
        genes=["g1"], organism="zebrafish", min_z=0.0, side="both",
        peak_type_keep=["intergenic", "promoter"],
        max_distance_bp=1000,  # drops anything > 1 kb away
    )
    # 1-3000-3500 has distance_to_tss=750 → kept
    # others have > 1000 → dropped
    ids = [p["peak_id"] for p in res["peaks"]]
    assert ids == ["1-3000-3500"]
    assert res["filter_summary"]["n_dropped_distance"] >= 1


def test_unknown_strand_drops_under_side_filter(monkeypatch):
    _patch_utility(monkeypatch, _make_df())
    _patch_tss(monkeypatch, None)  # GTF lookup fails

    res = ppl.peaks_from_de_genes(
        genes=["g1"], organism="zebrafish", min_z=0.0, side="upstream",
        peak_type_keep=["intergenic", "promoter"],
    )
    # All rows have side="unknown" → dropped by side=upstream
    assert res["n_returned"] == 0
    assert "GTF lookup failed" in res["notes"]
