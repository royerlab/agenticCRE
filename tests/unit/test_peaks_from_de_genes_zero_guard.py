"""Zero-result guard for ``peaks_from_de_genes``.

Before 2026-09-17 an empty result carried no machine-readable field. A harness
gating on ``error`` recorded "0 peaks for all 9 genes" as a successful run,
because the zero-ness appeared only inside the prose ``notes`` string. These
tests pin the structured contract:

* ``status`` is ``"empty"`` whenever no peak is returned.
* ``zero_reason`` names why: no rows for the gene, which filter dropped them,
  or that the TSS never resolved.
* ``error`` separates "your reference GTF is broken" (``"gtf_unresolved"``)
  from "this query genuinely has no qualifying peak"
  (``"no_peaks_returned"``).
* The widened defaults keep all four peak types and both sides, while each
  peak still reports its own strand-aware ``side``.
* A caller that passes explicit filter arguments gets the pre-fix answer.

Tests 1-6 fail against the pre-fix module (``KeyError: 'zero_reason'`` /
``KeyError: 'status'``). ``test_explicit_arguments_are_unaffected`` passes
against both, which is the point of it.

No parquet cache, no GTF and no GPU: the marker-gene loader is stubbed and the
cache / GTF paths are real but empty temp files, so only their existence
matters.
"""

from __future__ import annotations

import gzip
from typing import List

import pandas as pd
import pytest

from agenticcre.sdk.tools import peaks_parts_list_tools as ppl


TSS = 100_000
CHROM = "1"


def _row(peak_id, center, peak_type, distance, max_z):
    return {
        "peak_id": peak_id,
        "chrom": CHROM,
        "start": center - 250,
        "end": center + 250,
        "length": 500,
        "peak_type": peak_type,
        "distance_to_tss": distance,
        "linked_gene": "g1",
        "nearest_gene": "g1",
        "query_gene": "g1",
        "via_linked": True,
        "via_nearest": False,
        "top1_celltype": "somites",
        "top1_z": max_z,
        "top2_celltype": "epidermis",
        "top2_z": max_z - 1.0,
        "top3_celltype": "neural_crest",
        "top3_z": max_z - 2.0,
        "max_z": max_z,
        "tau": 0.5,
        "gini": 0.4,
        "max_accessibility": 9.0,
    }


def _df() -> pd.DataFrame:
    """Six peaks around a + strand TSS at 100 kb, one of every peak_type."""
    return pd.DataFrame(
        [
            # kept at the widened defaults
            _row("p-promoter-up", 99_000, "promoter", 1_000, 5.0),
            _row("p-intergenic-up", 90_000, "intergenic", 10_000, 4.0),
            _row("p-intronic-down", 110_000, "intronic", 10_000, 3.0),
            _row("p-exonic-down", 120_000, "exonic", 20_000, 2.5),
            # dropped by the distance filter at either default
            _row("p-intergenic-far", 40_000, "intergenic", 60_000, 6.0),
            # dropped by the min_z floor at either default
            _row("p-promoter-lowz", 101_000, "promoter", 1_000, 1.0),
        ]
    )


@pytest.fixture
def cache(tmp_path):
    """A real but empty file: only its existence is checked, the loader is stubbed."""
    p = tmp_path / "peak_metadata_cache.parquet"
    p.write_bytes(b"")
    return str(p)


@pytest.fixture
def gtf(tmp_path):
    """A real GTF holding one gene record for ``g1`` on the + strand."""
    p = tmp_path / "genes.gtf.gz"
    line = (
        f"{CHROM}\tEnsembl\tgene\t{TSS}\t{TSS + 5000}\t.\t+\t.\t"
        'gene_id "ENSG1"; gene_name "g1";\n'
    )
    with gzip.open(p, "wt") as fh:
        fh.write(line)
    return str(p)


@pytest.fixture
def stub_gtf(tmp_path):
    """A GTF that exists but holds no record for ``g1`` (the stub-file case)."""
    p = tmp_path / "stub.gtf.gz"
    with gzip.open(p, "wt") as fh:
        fh.write('9\tEnsembl\tgene\t1\t2\t.\t+\t.\tgene_id "X"; gene_name "other";\n')
    return str(p)


@pytest.fixture(autouse=True)
def stub_loader(monkeypatch):
    """Never touch the 77 MB parquet cache or the shared HPC utility."""
    holder = {"df": _df()}
    monkeypatch.setattr(ppl, "_load_marker_utility", lambda: lambda **kw: holder["df"])
    # A cold TSS memo per test, so one test cannot resolve another's gene.
    monkeypatch.setattr(ppl, "_TSS_CACHE", {})
    return holder


LEGACY_KW = dict(
    organism="zebrafish",
    min_z=2.0,
    max_distance_bp=50_000,
    peak_type_keep=["intergenic", "promoter"],
    side="upstream",
    include_linked=True,
    include_nearest=False,
)


# ---------------------------------------------------------------------------
# 1-6: the structured zero contract (all six fail against the pre-fix module)
# ---------------------------------------------------------------------------

def test_zero_from_unresolvable_gtf_is_named(cache):
    """The exact pre-fix silent failure: side='upstream' with a missing GTF."""
    res = ppl.peaks_from_de_genes(
        genes=["g1"], cache_path=cache, gtf_path="/nonexistent/genes.gtf.gz", **LEGACY_KW
    )
    assert res["n_returned"] == 0
    assert res["status"] == "empty"
    assert res["error"] == "gtf_unresolved"
    assert res["zero_reason"] == "gtf_unresolved"
    assert res["gtf_status"] == "not_found"
    # Every row died on an uncomputable side, and that is counted, not narrated.
    assert res["filter_summary"]["n_dropped_side_unknown"] == res["n_total"]


def test_zero_from_unconfigured_gtf_is_named(cache, monkeypatch):
    """No GTF configured at all is reported as a broken reference, not as no peaks."""
    monkeypatch.setattr(ppl, "_resolve_gtf_path", lambda: None)
    res = ppl.peaks_from_de_genes(genes=["g1"], cache_path=cache, **LEGACY_KW)
    assert res["n_returned"] == 0
    assert res["error"] == "gtf_unresolved"
    assert res["zero_reason"] == "gtf_unresolved"
    assert res["gtf_status"] == "not_configured"


def test_zero_from_a_filter_names_that_filter(cache, gtf):
    """A genuine empty result is distinguishable from a broken GTF.

    ``max_distance_bp`` is raised so the min_z floor is the ONLY filter that
    fires; otherwise the far peak dies on distance first and the reason is
    correctly reported as ``dropped_by_multiple_filters``.
    """
    res = ppl.peaks_from_de_genes(
        genes=["g1"], cache_path=cache, gtf_path=gtf, min_z=99.0,
        max_distance_bp=1_000_000,
    )
    assert res["n_returned"] == 0
    assert res["status"] == "empty"
    assert res["zero_reason"] == "dropped_by_min_z"
    assert res["error"] == "no_peaks_returned"
    assert res["gtf_status"] == "ok"
    assert res["filter_summary"]["n_dropped_min_z"] == res["n_total"]


def test_zero_from_two_filters_says_so(cache, gtf):
    """When more than one filter fired, no single one is blamed."""
    res = ppl.peaks_from_de_genes(
        genes=["g1"], cache_path=cache, gtf_path=gtf, min_z=99.0
    )
    assert res["n_returned"] == 0
    assert res["zero_reason"] == "dropped_by_multiple_filters"
    assert res["error"] == "no_peaks_returned"
    fs = res["filter_summary"]
    assert fs["n_dropped_distance"] == 1
    assert fs["n_dropped_min_z"] == 5


def test_drop_counters_account_for_every_row(cache, gtf):
    """n_total = n_returned + the four drop counters, at the defaults.

    Without this, a row lost to a bug would look like a filtered row.
    """
    res = ppl.peaks_from_de_genes(genes=["g1"], cache_path=cache, gtf_path=gtf)
    fs = res["filter_summary"]
    dropped = (
        fs["n_dropped_side"]
        + fs["n_dropped_distance"]
        + fs["n_dropped_peak_type"]
        + fs["n_dropped_min_z"]
    )
    assert res["n_total"] - dropped == res["n_returned"]


def test_zero_rows_for_gene_is_named(cache, gtf, stub_loader):
    """No cache row for the symbol at all (usually a case / spelling error)."""
    stub_loader["df"] = _df().iloc[:0]
    res = ppl.peaks_from_de_genes(genes=["g1"], cache_path=cache, gtf_path=gtf)
    assert res["n_total"] == 0
    assert res["status"] == "empty"
    assert res["zero_reason"] == "no_rows_for_genes"
    assert res["error"] == "no_peaks_returned"


def test_missing_cache_is_named(tmp_path, gtf):
    res = ppl.peaks_from_de_genes(
        genes=["g1"], cache_path=str(tmp_path / "absent.parquet"), gtf_path=gtf
    )
    assert res["status"] == "empty"
    assert res["error"] == "cache_not_found"
    assert res["zero_reason"] == "cache_not_found"
    assert res["peaks"] == []


def test_broken_gtf_is_loud_even_when_peaks_come_back(cache):
    """At the widened defaults a broken GTF still returns rows.

    Every ``side`` is then "unknown", so the run is flagged through ``error``
    rather than looking like a clean success.
    """
    res = ppl.peaks_from_de_genes(
        genes=["g1"], cache_path=cache, gtf_path="/nonexistent/genes.gtf.gz"
    )
    assert res["n_returned"] > 0
    assert res["status"] == "ok"
    assert res["error"] == "gtf_unresolved"
    assert res["gtf_status"] == "not_found"
    assert res["zero_reason"] is None
    assert set(res["side_summary"]) == {"unknown"}
    assert res["genes_without_tss"] == ["g1"]


def test_stub_gtf_reports_no_genes_resolved(cache, stub_gtf):
    """A GTF that exists but resolves nothing (the 80-byte placeholder case)."""
    res = ppl.peaks_from_de_genes(genes=["g1"], cache_path=cache, gtf_path=stub_gtf)
    assert res["gtf_status"] == "no_genes_resolved"
    assert res["error"] == "gtf_unresolved"
    assert res["genes_without_tss"] == ["g1"]


# ---------------------------------------------------------------------------
# Widened defaults, with the side field still reported
# ---------------------------------------------------------------------------

def test_defaults_keep_all_peak_types_and_both_sides(cache, gtf):
    res = ppl.peaks_from_de_genes(genes=["g1"], cache_path=cache, gtf_path=gtf)
    assert res["status"] == "ok"
    assert res["error"] is None
    assert res["zero_reason"] is None
    ids = {p["peak_id"] for p in res["peaks"]}
    assert ids == {
        "p-promoter-up",
        "p-intergenic-up",
        "p-intronic-down",
        "p-exonic-down",
    }
    assert set(res["peak_type_summary"]) == {"promoter", "intergenic", "intronic", "exonic"}
    # Only the distance and min_z filters fire at the defaults.
    assert res["filter_summary"]["n_dropped_side"] == 0
    assert res["filter_summary"]["n_dropped_peak_type"] == 0
    assert res["filter_summary"]["n_dropped_distance"] == 1
    assert res["filter_summary"]["n_dropped_min_z"] == 1


def test_side_is_still_reported_when_the_side_filter_is_off(cache, gtf):
    """Widening the filter must not stop reporting the strand-aware side."""
    res = ppl.peaks_from_de_genes(genes=["g1"], cache_path=cache, gtf_path=gtf)
    by_id = {p["peak_id"]: p for p in res["peaks"]}
    assert by_id["p-promoter-up"]["side"] == "upstream"
    assert by_id["p-intergenic-up"]["side"] == "upstream"
    assert by_id["p-intronic-down"]["side"] == "downstream"
    assert by_id["p-exonic-down"]["side"] == "downstream"
    assert res["side_summary"] == {"upstream": 2, "downstream": 2}
    for p in res["peaks"]:
        assert p["strand"] == "+"
        assert p["tss_position"] == TSS


def test_declared_defaults_match_the_signature():
    import inspect

    sig = inspect.signature(ppl.peaks_from_de_genes)
    assert sig.parameters["side"].default == "both"
    assert sig.parameters["peak_type_keep"].default is None
    assert ppl.DEFAULT_PEAK_TYPE_KEEP == ["promoter", "intergenic", "intronic", "exonic"]
    assert ppl.LEGACY_PEAK_TYPE_KEEP == ["intergenic", "promoter"]


# ---------------------------------------------------------------------------
# Backward compatibility: this one passes against the pre-fix module too
# ---------------------------------------------------------------------------

def test_explicit_arguments_are_unaffected(cache, gtf):
    """An explicit-argument caller gets the pre-fix rows and drop counters."""
    res = ppl.peaks_from_de_genes(
        genes=["g1"], cache_path=cache, gtf_path=gtf, **LEGACY_KW
    )
    ids: List[str] = [p["peak_id"] for p in res["peaks"]]
    # max_z desc: promoter-up (5.0) then intergenic-up (4.0)
    assert ids == ["p-promoter-up", "p-intergenic-up"]
    fs = res["filter_summary"]
    assert fs["n_dropped_side"] == 3          # the 3 downstream peaks
    assert fs["n_dropped_distance"] == 1      # p-intergenic-far
    assert fs["n_dropped_peak_type"] == 0     # intronic/exonic already gone on side
    assert fs["n_dropped_min_z"] == 0         # p-promoter-lowz already gone on side
    assert res["n_total"] == 6
    assert res["n_returned"] == 2


def test_explicit_narrow_args_still_drop_intronic_and_exonic(cache, gtf):
    res = ppl.peaks_from_de_genes(
        genes=["g1"], cache_path=cache, gtf_path=gtf, min_z=0.0, side="both",
        peak_type_keep=["intergenic", "promoter"],
    )
    types = {p["peak_type"] for p in res["peaks"]}
    assert "intronic" not in types
    assert "exonic" not in types
    assert res["filter_summary"]["n_dropped_peak_type"] == 2
