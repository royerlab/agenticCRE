"""Unit tests for NCBI gene-coordinate helpers."""

from __future__ import annotations

import io

import pytest

# Biopython (Bio.Entrez) is an optional dependency (annotations/gene_coords.py
# imports it under try/except). Skip when it is unavailable, e.g. in CI's
# plain-pip environment.
pytest.importorskip("Bio")


def test_resolve_gene_window_parses_ncbi_gene_summary(monkeypatch: pytest.MonkeyPatch) -> None:
    from agenticcre.annotations import gene_coords

    def fake_esearch(**kwargs):
        assert kwargs["db"] == "gene"
        assert "9606[Taxonomy ID]" in kwargs["term"]
        return io.StringIO("search")

    def fake_esummary(**kwargs):
        assert kwargs["db"] == "gene"
        assert kwargs["id"] == "6657"
        return io.StringIO("summary")

    reads = [
        {"IdList": ["6657"]},
        {
            "DocumentSummarySet": {
                "DocumentSummary": [
                    {
                        "Chromosome": "3",
                        "GenomicInfo": [
                            {
                                "ChrLoc": "3",
                                "ChrAccVer": "NC_000003.12",
                                "ChrStart": "181711923",
                                "ChrStop": "181714436",
                            }
                        ],
                    }
                ]
            }
        },
    ]

    monkeypatch.setattr(gene_coords.Entrez, "esearch", fake_esearch)
    monkeypatch.setattr(gene_coords.Entrez, "esummary", fake_esummary)
    monkeypatch.setattr(gene_coords.Entrez, "read", lambda handle: reads.pop(0))
    monkeypatch.setattr(gene_coords, "throttle_entrez", lambda *args, **kwargs: None)

    window = gene_coords.resolve_gene_window("SOX2", "human", window_kb=100)

    assert window.gene_id == "6657"
    assert window.chrom == "chr3"
    assert window.tss == 181711924
    assert window.start == 181611924
    assert window.end == 181811924
    assert window.accession == "NC_000003.12"


def test_normalise_species_aliases_and_rejects_zebrafish() -> None:
    from agenticcre.annotations.gene_coords import normalise_species

    assert normalise_species("homo_sapiens") == "human"
    assert normalise_species("mus musculus") == "mouse"
    with pytest.raises(ValueError, match="species"):
        normalise_species("zebrafish")
