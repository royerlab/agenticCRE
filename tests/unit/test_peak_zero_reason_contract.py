"""``error`` must separate a broken reference from a genuinely empty query.

The pre-fix module collapsed two different situations onto one ``error``
value. Measured 2026-09-17 against the module as it stood:

* a gene whose GTF record carries strand ``'.'``, queried with
  ``side="upstream"``, returned ``n_returned=0``, ``zero_reason="tss_unresolved"``,
  ``error="no_peaks_returned"``, ``gtf_status="ok"``, ``genes_without_tss=[]``;
* a gene with a perfectly good GTF record and ``min_z=99`` returned
  ``n_returned=0``, ``zero_reason="dropped_by_min_z"``,
  ``error="no_peaks_returned"``, ``gtf_status="ok"``, ``genes_without_tss=[]``.

The first is a reference to repair and the second is a biological answer, and
on ``error`` alone they were identical. A harness gating on ``error`` filed the
broken reference as "this gene has no qualifying peak".

A second asymmetry had the same shape. The TSS table was keyed on the stripped
``query_gene`` while the per-row lookup used the raw value, so a padded symbol
(``" g1 "``) produced ``side="unknown"`` and ``strand=None`` on every row while
``genes_without_tss`` stayed empty, ``gtf_status`` stayed ``"ok"`` and ``error``
stayed ``None``. That run reported as clean.

``test_tss_unresolved_and_empty_query_differ_on_error`` is the central test and
fails against the pre-fix module, because both sides of its inequality read
``"no_peaks_returned"`` there.

No parquet cache, no GPU: the marker-gene loader is stubbed and the cache path
is a real but empty file, so only its existence matters.
"""

from __future__ import annotations

import gzip

import pandas as pd
import pytest

from agenticcre.sdk.tools import peaks_parts_list_tools as ppl


CHROM = "1"
TSS = 100_000

# Codes a caller may treat as "the query has no qualifying peak". Anything
# outside this set must be handled as a reference or configuration failure.
BIOLOGICAL_EMPTY = {"no_peaks_returned"}


def _row(peak_id, center, peak_type, distance, max_z, query_gene="g1"):
    return {
        "peak_id": peak_id,
        "chrom": CHROM,
        "start": center - 250,
        "end": center + 250,
        "length": 500,
        "peak_type": peak_type,
        "distance_to_tss": distance,
        "linked_gene": query_gene,
        "nearest_gene": query_gene,
        "query_gene": query_gene,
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


def _df(query_gene="g1") -> pd.DataFrame:
    """Two peaks upstream of a TSS at 100 kb, both inside every default."""
    return pd.DataFrame(
        [
            _row("p-promoter-up", 99_000, "promoter", 1_000, 5.0, query_gene),
            _row("p-intergenic-up", 90_000, "intergenic", 10_000, 4.0, query_gene),
        ]
    )


def _write_gtf(path, strand, gene_name="g1"):
    line = (
        f"{CHROM}\tEnsembl\tgene\t{TSS}\t{TSS + 5000}\t.\t{strand}\t.\t"
        f'gene_id "ENSG1"; gene_name "{gene_name}";\n'
    )
    with gzip.open(path, "wt") as fh:
        fh.write(line)
    return str(path)


@pytest.fixture
def cache(tmp_path):
    p = tmp_path / "peak_metadata_cache.parquet"
    p.write_bytes(b"")
    return str(p)


@pytest.fixture
def gtf_plus(tmp_path):
    """A usable GTF: one ``g1`` record on the ``+`` strand."""
    return _write_gtf(tmp_path / "plus.gtf.gz", "+")


@pytest.fixture
def gtf_strandless(tmp_path):
    """A readable GTF whose ``g1`` record has no orientation (strand ``'.'``)."""
    return _write_gtf(tmp_path / "dot.gtf.gz", ".")


@pytest.fixture(autouse=True)
def stub_loader(monkeypatch):
    """Never touch the 77 MB parquet cache or the shared HPC utility."""
    holder = {"df": _df()}
    monkeypatch.setattr(ppl, "_load_marker_utility", lambda: lambda **kw: holder["df"])
    monkeypatch.setattr(ppl, "_TSS_CACHE", {})
    return holder


# ---------------------------------------------------------------------------
# The central test: one `error` value cannot cover both situations
# ---------------------------------------------------------------------------

def test_tss_unresolved_and_empty_query_differ_on_error(
    cache, gtf_plus, gtf_strandless
):
    """Fails pre-fix: both branches read ``error="no_peaks_returned"``.

    Left: a reference defect (strand ``'.'``, so no side can be computed).
    Right: a real biological answer (the min_z floor dropped every peak).
    Both return zero peaks. Their ``error`` values must not match, and a
    caller must be able to act on ``error`` alone.
    """
    broken = ppl.peaks_from_de_genes(
        genes=["g1"], cache_path=cache, gtf_path=gtf_strandless,
        side="upstream", min_z=2.0, max_distance_bp=50_000,
    )
    genuine = ppl.peaks_from_de_genes(
        genes=["g1"], cache_path=cache, gtf_path=gtf_plus,
        min_z=99.0, max_distance_bp=1_000_000,
    )

    assert broken["n_returned"] == 0
    assert genuine["n_returned"] == 0
    assert broken["error"] != genuine["error"]

    # The caller's gate, written the obvious way, must reach opposite verdicts.
    assert broken["error"] not in BIOLOGICAL_EMPTY
    assert genuine["error"] in BIOLOGICAL_EMPTY
    assert broken["reference_ok"] is False
    assert genuine["reference_ok"] is True


def test_tss_unresolved_reports_its_own_error_code(cache, gtf_strandless):
    """The reference defect is named, and the three fields agree with it."""
    res = ppl.peaks_from_de_genes(
        genes=["g1"], cache_path=cache, gtf_path=gtf_strandless,
        side="upstream", min_z=2.0, max_distance_bp=50_000,
    )
    assert res["status"] == "empty"
    assert res["zero_reason"] == "tss_unresolved"
    assert res["error"] == "tss_unresolved"
    # gtf_status agrees: pre-fix this said "ok" while zero_reason said otherwise.
    assert res["gtf_status"] == "tss_unusable"
    # genes_without_tss agrees: pre-fix this was empty.
    assert res["genes_without_tss"] == ["g1"]
    assert res["genes_without_strand"] == ["g1"]
    assert res["filter_summary"]["n_dropped_side_unknown"] == res["n_total"]


def test_strandless_record_is_loud_even_when_peaks_come_back(
    cache, gtf_strandless
):
    """At the default ``side="both"`` the rows survive, so the flag must not.

    Every returned peak reports ``side="unknown"``, which is the same silent
    shape the padded-symbol bug produced. The run is flagged through ``error``.
    """
    res = ppl.peaks_from_de_genes(
        genes=["g1"], cache_path=cache, gtf_path=gtf_strandless
    )
    assert res["n_returned"] == 2
    assert res["status"] == "ok"
    assert res["zero_reason"] is None
    assert res["error"] == "tss_unresolved"
    assert res["reference_ok"] is False
    assert res["gtf_status"] == "tss_unusable"
    assert set(res["side_summary"]) == {"unknown"}
    for peak in res["peaks"]:
        assert peak["strand"] is None
        assert peak["tss_position"] is None


def test_every_reference_failure_avoids_the_biological_code(cache, tmp_path):
    """No reference failure may borrow ``no_peaks_returned``."""
    missing_gtf = ppl.peaks_from_de_genes(
        genes=["g1"], cache_path=cache, gtf_path="/nonexistent/genes.gtf.gz",
        side="upstream",
    )
    missing_cache = ppl.peaks_from_de_genes(
        genes=["g1"], cache_path=str(tmp_path / "absent.parquet"),
        gtf_path="/nonexistent/genes.gtf.gz",
    )
    for res in (missing_gtf, missing_cache):
        assert res["error"] not in BIOLOGICAL_EMPTY
        assert res["reference_ok"] is False


def test_genuinely_empty_query_is_not_flagged_as_a_reference_problem(
    cache, gtf_plus
):
    """The converse direction: a real empty answer must stay actionable."""
    res = ppl.peaks_from_de_genes(
        genes=["g1"], cache_path=cache, gtf_path=gtf_plus,
        min_z=99.0, max_distance_bp=1_000_000,
    )
    assert res["error"] == "no_peaks_returned"
    assert res["reference_ok"] is True
    assert res["gtf_status"] == "ok"
    assert res["zero_reason"] == "dropped_by_min_z"
    assert res["genes_without_tss"] == []
    assert res["genes_without_strand"] == []


def test_no_rows_for_gene_stays_a_biological_empty(cache, gtf_plus, stub_loader):
    """A symbol absent from the cache is the caller's problem, not the GTF's."""
    stub_loader["df"] = _df().iloc[:0]
    res = ppl.peaks_from_de_genes(genes=["g1"], cache_path=cache, gtf_path=gtf_plus)
    assert res["zero_reason"] == "no_rows_for_genes"
    assert res["error"] == "no_peaks_returned"
    assert res["reference_ok"] is True


# ---------------------------------------------------------------------------
# The padded-symbol asymmetry
# ---------------------------------------------------------------------------

def test_padded_symbol_resolves_the_same_tss_as_the_bare_one(
    cache, gtf_plus, stub_loader
):
    """Fails pre-fix: the table was keyed stripped, the row lookup was not.

    The padded run reported ``side="unknown"`` on every row with an empty
    ``genes_without_tss`` and ``error=None`` — a clean-looking run carrying no
    side information.
    """
    stub_loader["df"] = _df(query_gene="g1")
    bare = ppl.peaks_from_de_genes(genes=["g1"], cache_path=cache, gtf_path=gtf_plus)

    ppl._TSS_CACHE.clear()
    stub_loader["df"] = _df(query_gene="  g1  ")
    padded = ppl.peaks_from_de_genes(
        genes=["  g1  "], cache_path=cache, gtf_path=gtf_plus
    )

    assert padded["side_summary"] == bare["side_summary"]
    assert padded["side_summary"] == {"upstream": 2}
    for peak in padded["peaks"]:
        assert peak["side"] == "upstream"
        assert peak["strand"] == "+"
        assert peak["tss_position"] == TSS
        assert peak["gene"] == "g1"
    assert padded["gtf_status"] == "ok"
    assert padded["error"] is None
    assert padded["genes_without_tss"] == []


def test_padded_symbol_does_not_silently_lose_the_side_filter(
    cache, gtf_plus, stub_loader
):
    """With ``side="upstream"`` the padded rows must survive, not vanish.

    Pre-fix every row scored ``side="unknown"``, so the side filter dropped all
    of them and the result read ``zero_reason="tss_unresolved"`` with
    ``error="no_peaks_returned"`` and ``gtf_status="ok"``.
    """
    stub_loader["df"] = _df(query_gene=" g1 ")
    res = ppl.peaks_from_de_genes(
        genes=[" g1 "], cache_path=cache, gtf_path=gtf_plus,
        side="upstream", min_z=2.0, max_distance_bp=50_000,
    )
    assert res["n_returned"] == 2
    assert res["status"] == "ok"
    assert res["error"] is None
    assert res["reference_ok"] is True
    assert res["filter_summary"]["n_dropped_side_unknown"] == 0


def test_blank_query_gene_is_counted_not_hidden(cache, gtf_plus, stub_loader):
    """A blank symbol has no TSS and cannot pass as a resolved gene.

    It is never a key in the TSS table, so before the counter existed its rows
    reported ``side="unknown"`` with nothing in ``genes_without_tss`` to say
    why.
    """
    df = _df(query_gene="g1")
    df.loc[1, "query_gene"] = "   "
    stub_loader["df"] = df
    res = ppl.peaks_from_de_genes(genes=["g1"], cache_path=cache, gtf_path=gtf_plus)
    assert res["filter_summary"]["n_rows_no_gene_symbol"] == 1
    assert res["side_summary"] == {"upstream": 1, "unknown": 1}
    # The resolvable gene is still resolved, so the GTF itself is fine.
    assert res["gtf_status"] == "ok"
    assert res["genes_without_tss"] == []


def test_norm_gene_is_the_one_key_spelling():
    assert ppl._norm_gene(" pax2a ") == "pax2a"
    assert ppl._norm_gene("pax2a") == "pax2a"
    assert ppl._norm_gene(None) == ""
    assert ppl._norm_gene("   ") == ""


# ---------------------------------------------------------------------------
# Shape and backward compatibility
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "kwargs",
    [
        {},                                        # the full path
        {"min_z": 99.0, "max_distance_bp": 10**9},  # the empty-after-filters path
    ],
)
def test_every_return_carries_the_same_gate_fields(cache, gtf_plus, kwargs):
    res = ppl.peaks_from_de_genes(
        genes=["g1"], cache_path=cache, gtf_path=gtf_plus, **kwargs
    )
    for key in ("status", "error", "reference_ok", "zero_reason", "gtf_status",
                "genes_without_tss", "genes_without_strand", "filter_summary"):
        assert key in res, key
    assert "n_rows_no_gene_symbol" in res["filter_summary"]


def test_early_exit_paths_carry_the_gate_fields_too(tmp_path, gtf_plus, stub_loader):
    """The cache-missing and no-rows exits must not return a narrower dict."""
    missing_cache = ppl.peaks_from_de_genes(
        genes=["g1"], cache_path=str(tmp_path / "absent.parquet"), gtf_path=gtf_plus
    )
    cache_file = tmp_path / "c.parquet"
    cache_file.write_bytes(b"")
    stub_loader["df"] = _df().iloc[:0]
    no_rows = ppl.peaks_from_de_genes(
        genes=["g1"], cache_path=str(cache_file), gtf_path=gtf_plus
    )
    for res in (missing_cache, no_rows):
        for key in ("reference_ok", "genes_without_strand"):
            assert key in res, key
        assert "n_rows_no_gene_symbol" in res["filter_summary"]


def test_explicit_arguments_still_give_the_pre_fix_rows(cache, gtf_plus):
    """A caller passing explicit filters is unaffected by any of this."""
    res = ppl.peaks_from_de_genes(
        genes=["g1"], cache_path=cache, gtf_path=gtf_plus,
        organism="zebrafish", min_z=2.0, max_distance_bp=50_000,
        peak_type_keep=["intergenic", "promoter"], side="upstream",
        include_linked=True, include_nearest=False,
    )
    assert [p["peak_id"] for p in res["peaks"]] == [
        "p-promoter-up", "p-intergenic-up"
    ]
    assert res["n_total"] == 2
    assert res["n_returned"] == 2
    assert res["error"] is None
    assert res["gtf_status"] == "ok"
