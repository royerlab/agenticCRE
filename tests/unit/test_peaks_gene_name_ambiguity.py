"""A gene symbol carried by two GTF gene records must not resolve to one of them.

``gene_name`` is not a key in the GRCz11 GTF. Measured in this session on
``/hpc/reference/sequencing_alignment/alignment_references/zebrafish_genome_GRCz11/genes/genes.gtf.gz``:
32,057 ``gene`` features carry 31,249 distinct ``gene_name`` values, and 545 of
those names are carried by more than one gene record, covering 1,276 records.
``csmd3a`` is one of them:

* ``ENSDARG00000077905``  chr16:47,531,516-48,074,540  strand ``-``
* ``ENSDARG00000077920``  chr19:44,123,618-44,955,710  strand ``-``

The pre-fix ``_lookup_tss`` returned on the first matching record, so every
``csmd3a`` peak was oriented against the chr16 locus. Peaks at the chr19 locus
came back ``side="different_chrom"`` and the side filter dropped them, while
``gtf_status`` read ``"ok"``, ``reference_ok`` was ``True`` and
``genes_without_tss`` was empty. Nothing in the return said a choice had been
made.

These tests use a fixture GTF with the two real ``csmd3a`` loci and a second,
unique symbol. No parquet cache and no GPU: the marker-gene loader is stubbed
and the cache path is a real but empty file, so only its existence matters.
"""

from __future__ import annotations

import gzip

import pandas as pd
import pytest

from agenticcre.sdk.tools import peaks_parts_list_tools as ppl


# The two real csmd3a gene records, read from the GRCz11 GTF in this session.
AMBIGUOUS = "csmd3a"
LOCUS_A = ("16", 47_531_516, 48_074_540, "-", "ENSDARG00000077905")
LOCUS_B = ("19", 44_123_618, 44_955_710, "-", "ENSDARG00000077920")
# The TSS the pre-fix code picked: the '-' strand end of the first record.
FIRST_RECORD_TSS = 48_074_540

# A symbol with exactly one record, on the same chromosome as LOCUS_B.
UNIQUE = "sole1"
LOCUS_UNIQUE = ("19", 10_000_000, 10_050_000, "+", "ENSDARG00000000001")
UNIQUE_TSS = 10_000_000


def _gtf_line(chrom, start, end, strand, gene_id, gene_name):
    return (
        f"{chrom}\tEnsembl\tgene\t{start}\t{end}\t.\t{strand}\t.\t"
        f'gene_id "{gene_id}"; gene_version "1"; gene_name "{gene_name}"; '
        f'gene_source "ensembl_havana"; gene_biotype "protein_coding";\n'
    )


def _write_gtf(path, loci):
    with gzip.open(path, "wt") as fh:
        for chrom, start, end, strand, gene_id, gene_name in loci:
            fh.write(_gtf_line(chrom, start, end, strand, gene_id, gene_name))
    return str(path)


@pytest.fixture
def gtf(tmp_path):
    """Both ``csmd3a`` records plus one unique symbol, in file order."""
    return _write_gtf(
        tmp_path / "two_loci.gtf.gz",
        [
            LOCUS_A + (AMBIGUOUS,),
            LOCUS_UNIQUE + (UNIQUE,),
            LOCUS_B + (AMBIGUOUS,),
        ],
    )


@pytest.fixture
def gtf_unique_only(tmp_path):
    """The same file with the second ``csmd3a`` record removed."""
    return _write_gtf(
        tmp_path / "one_locus.gtf.gz",
        [LOCUS_A + (AMBIGUOUS,), LOCUS_UNIQUE + (UNIQUE,)],
    )


def _row(peak_id, chrom, center, query_gene, max_z=5.0, distance=5_000):
    return {
        "peak_id": peak_id,
        "chrom": chrom,
        "start": center - 250,
        "end": center + 250,
        "length": 500,
        "peak_type": "intergenic",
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


def _df_ambiguous():
    """Two peaks at the chr19 ``csmd3a`` locus, 5 kb 5' of its TSS."""
    return pd.DataFrame(
        [
            _row("19-a", "19", LOCUS_B[2] + 5_000, AMBIGUOUS),
            _row("19-b", "19", LOCUS_B[2] + 20_000, AMBIGUOUS, max_z=4.0,
                 distance=20_000),
        ]
    )


def _df_unique():
    """One peak 5 kb 5' of the unique symbol's ``+`` strand TSS."""
    return pd.DataFrame([_row("19-u", "19", UNIQUE_TSS - 5_000, UNIQUE)])


@pytest.fixture
def cache(tmp_path):
    p = tmp_path / "peak_metadata_cache.parquet"
    p.write_bytes(b"")
    return str(p)


@pytest.fixture(autouse=True)
def stub_loader(monkeypatch):
    """Never touch the 77 MB parquet cache or the shared HPC utility."""
    holder = {"df": _df_ambiguous()}
    monkeypatch.setattr(ppl, "_load_marker_utility", lambda: lambda **kw: holder["df"])
    monkeypatch.setattr(ppl, "_TSS_CACHE", {})
    # raising=False so the pre-fix module fails on an assertion, not here.
    monkeypatch.setattr(ppl, "_LOCI_CACHE", {}, raising=False)
    return holder


# ---------------------------------------------------------------------------
# The central test
# ---------------------------------------------------------------------------

def test_ambiguous_symbol_is_reported_rather_than_resolved(cache, gtf):
    """Fails pre-fix: the tool picks ``LOCUS_A`` and says nothing about it."""
    res = ppl.peaks_from_de_genes(
        genes=[AMBIGUOUS], cache_path=cache, gtf_path=gtf, include_nearest=True
    )

    # The symbol is named, with both competing records.
    ambiguous = {entry["gene"]: entry for entry in res["genes_ambiguous"]}
    assert AMBIGUOUS in ambiguous
    assert sorted(ambiguous[AMBIGUOUS]["gene_ids"]) == [LOCUS_A[4], LOCUS_B[4]]
    loci = {(locus["chrom"], locus["start"], locus["end"], locus["strand"])
            for locus in ambiguous[AMBIGUOUS]["loci"]}
    assert loci == {LOCUS_A[:4], LOCUS_B[:4]}

    # The run is not reported as clean.
    assert res["error"] == "tss_ambiguous"
    assert res["reference_ok"] is False
    assert res["gtf_status"] == "gene_name_ambiguous"
    assert res["genes_without_tss"] == [AMBIGUOUS]
    # The strand of each record is fine; which record to read is not.
    assert res["genes_without_strand"] == []

    # No peak is annotated from an arbitrary choice.
    assert res["n_returned"] == 2
    for peak in res["peaks"]:
        assert peak["tss_position"] is None, peak["peak_id"]
        assert peak["strand"] is None, peak["peak_id"]
        assert peak["side"] == "unknown", peak["peak_id"]
    assert FIRST_RECORD_TSS not in {p["tss_position"] for p in res["peaks"]}


def test_unique_symbol_still_resolves(cache, gtf, stub_loader):
    """The other direction: one record per symbol is unchanged."""
    stub_loader["df"] = _df_unique()
    res = ppl.peaks_from_de_genes(
        genes=[UNIQUE], cache_path=cache, gtf_path=gtf, include_nearest=True
    )

    assert res["genes_ambiguous"] == []
    assert res["error"] is None
    assert res["reference_ok"] is True
    assert res["gtf_status"] == "ok"
    assert res["genes_without_tss"] == []
    assert res["n_returned"] == 1
    peak = res["peaks"][0]
    assert peak["tss_position"] == UNIQUE_TSS
    assert peak["strand"] == "+"
    # Peak centre is 5 kb below a '+' strand TSS, so it is 5' of the gene.
    assert peak["side"] == "upstream"


def test_dropping_the_second_record_makes_the_symbol_resolve(
    cache, gtf_unique_only
):
    """Ambiguity, not the symbol itself, is what blocks the lookup."""
    res = ppl.peaks_from_de_genes(
        genes=[AMBIGUOUS], cache_path=cache, gtf_path=gtf_unique_only,
        include_nearest=True,
    )
    assert res["genes_ambiguous"] == []
    assert res["error"] is None
    assert res["reference_ok"] is True
    for peak in res["peaks"]:
        assert peak["tss_position"] == FIRST_RECORD_TSS
        assert peak["strand"] == "-"


# ---------------------------------------------------------------------------
# The side filter must not drop rows on an arbitrary choice
# ---------------------------------------------------------------------------

def test_side_filter_zero_is_named_as_ambiguity(cache, gtf):
    """Pre-fix this returned ``error="no_peaks_returned"``, a biological answer.

    Every row sits at the chr19 locus. Oriented against the chr16 record they
    read ``side="different_chrom"`` and the ``upstream`` filter dropped all of
    them, which a caller gating on ``error`` filed as "no qualifying peak".
    """
    res = ppl.peaks_from_de_genes(
        genes=[AMBIGUOUS], cache_path=cache, gtf_path=gtf,
        side="upstream", include_nearest=True,
    )
    assert res["n_returned"] == 0
    assert res["zero_reason"] == "tss_ambiguous"
    assert res["error"] == "tss_ambiguous"
    assert res["error"] != "no_peaks_returned"
    assert res["reference_ok"] is False
    assert res["filter_summary"]["n_dropped_side_unknown"] == res["n_total"]


# ---------------------------------------------------------------------------
# Mixed queries and return shape
# ---------------------------------------------------------------------------

def test_one_ambiguous_gene_does_not_block_a_clean_one(cache, gtf, stub_loader):
    """The clean symbol keeps its TSS; only the ambiguous one goes unannotated."""
    stub_loader["df"] = pd.concat(
        [_df_ambiguous(), _df_unique()], ignore_index=True
    )
    res = ppl.peaks_from_de_genes(
        genes=[AMBIGUOUS, UNIQUE], cache_path=cache, gtf_path=gtf,
        include_nearest=True,
    )
    by_id = {peak["peak_id"]: peak for peak in res["peaks"]}
    assert by_id["19-u"]["tss_position"] == UNIQUE_TSS
    assert by_id["19-u"]["side"] == "upstream"
    assert by_id["19-a"]["tss_position"] is None
    assert by_id["19-a"]["side"] == "unknown"
    assert [entry["gene"] for entry in res["genes_ambiguous"]] == [AMBIGUOUS]
    assert res["genes_without_tss"] == [AMBIGUOUS]


def test_every_return_carries_genes_ambiguous(cache, gtf, tmp_path, stub_loader):
    """Including the early exits, so a caller can read one key everywhere."""
    full = ppl.peaks_from_de_genes(
        genes=[AMBIGUOUS], cache_path=cache, gtf_path=gtf, include_nearest=True
    )
    missing_cache = ppl.peaks_from_de_genes(
        genes=[AMBIGUOUS], cache_path=str(tmp_path / "absent.parquet"),
        gtf_path=gtf,
    )
    stub_loader["df"] = _df_ambiguous().iloc[:0]
    no_rows = ppl.peaks_from_de_genes(
        genes=[AMBIGUOUS], cache_path=cache, gtf_path=gtf
    )
    for res in (full, missing_cache, no_rows):
        assert "genes_ambiguous" in res
        assert isinstance(res["genes_ambiguous"], list)


def test_notes_name_the_ambiguous_symbol(cache, gtf):
    res = ppl.peaks_from_de_genes(
        genes=[AMBIGUOUS], cache_path=cache, gtf_path=gtf, include_nearest=True
    )
    assert AMBIGUOUS in res["notes"]
    assert LOCUS_A[4] in res["notes"]
    assert LOCUS_B[4] in res["notes"]


# ---------------------------------------------------------------------------
# The helper itself
# ---------------------------------------------------------------------------

def test_lookup_tss_refuses_an_ambiguous_symbol(gtf):
    assert ppl._lookup_tss(AMBIGUOUS, gtf_path=gtf) is None
    assert ppl._lookup_tss(UNIQUE, gtf_path=gtf) == ("19", UNIQUE_TSS, "+")


def test_lookup_gene_loci_returns_every_record(gtf):
    loci = ppl._lookup_gene_loci([AMBIGUOUS, UNIQUE, "absent9"], gtf_path=gtf)
    assert [rec["gene_id"] for rec in loci[AMBIGUOUS]] == [LOCUS_A[4], LOCUS_B[4]]
    assert [rec["gene_id"] for rec in loci[UNIQUE]] == [LOCUS_UNIQUE[4]]
    assert loci.get("absent9", []) == []
    # A '-' strand TSS is the gene end; a '+' strand TSS is the gene start.
    assert loci[AMBIGUOUS][0]["tss_position"] == LOCUS_A[2]
    assert loci[UNIQUE][0]["tss_position"] == LOCUS_UNIQUE[1]
