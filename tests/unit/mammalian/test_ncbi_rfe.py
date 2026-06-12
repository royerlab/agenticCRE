"""Unit tests for NCBI RefSeq Functional Elements lookup."""

from __future__ import annotations

from pathlib import Path

import pytest

# Biopython (Bio.Entrez/SeqIO) is an optional dependency (annotations/ncbi_rfe.py
# imports it under try/except). Skip when unavailable, e.g. in CI's plain-pip env.
pytest.importorskip("Bio")

from agenticcre.annotations.gene_coords import GeneWindow

FIXTURES = Path(__file__).parents[2] / "fixtures" / "mammalian"


def _window() -> GeneWindow:
    return GeneWindow(
        gene_symbol="SOX2",
        species="human",
        gene_id="6657",
        chrom="chr3",
        tss=181711924,
        start=1000,
        end=2000,
        strand="+",
        accession="NC_000003.12",
        assembly="GRCh38",
    )


def test_fetch_ncbi_rfe_cres_parses_regulatory_features(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from agenticcre.annotations import ncbi_rfe

    calls = []

    def fake_efetch(**kwargs):
        calls.append(kwargs)
        return (FIXTURES / "ncbi_rfe_sox2.gb").open()

    monkeypatch.setattr(ncbi_rfe, "resolve_gene_window", lambda *args, **kwargs: _window())
    monkeypatch.setattr(ncbi_rfe.Entrez, "efetch", fake_efetch)

    df = ncbi_rfe.fetch_ncbi_rfe_cres("SOX2", "human", window_kb=100)

    assert len(df) == 2
    assert list(df.columns) == ncbi_rfe.KNOWN_CRE_COLUMNS
    assert set(df["source"]) == {"ncbi_rfe"}
    assert list(df["biotype"]) == ["enhancer", "promoter"]
    assert df.loc[0, "chrom"] == "chr3"
    assert df.loc[0, "start"] == 1100
    assert df.loc[0, "end"] == 1180
    assert "VISTA enhancer" in df.loc[0, "evidence"]
    assert calls == [
        {
            "db": "nuccore",
            "id": "NC_000003.12",
            "rettype": "gb",
            "retmode": "text",
            "seq_start": 1000,
            "seq_stop": 2000,
        }
    ]


def test_parse_regulatory_features_returns_empty_for_no_regulatory_features(tmp_path: Path) -> None:
    from Bio import SeqIO
    from Bio.Seq import Seq
    from Bio.SeqFeature import FeatureLocation, SeqFeature
    from Bio.SeqRecord import SeqRecord

    from agenticcre.annotations import ncbi_rfe

    record = SeqRecord(Seq("A" * 100), id="NC_TEST", description="no regulatory")
    record.annotations["molecule_type"] = "DNA"
    record.features = [SeqFeature(FeatureLocation(1, 10), type="misc_feature")]
    path = tmp_path / "empty.gb"
    with path.open("w") as handle:
        SeqIO.write(record, handle, "genbank")

    with path.open() as handle:
        df = ncbi_rfe._parse_regulatory_features(handle, _window())

    assert df.empty
    assert list(df.columns) == ncbi_rfe.KNOWN_CRE_COLUMNS
