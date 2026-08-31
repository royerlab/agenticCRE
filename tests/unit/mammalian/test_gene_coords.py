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


def _doc_with_history():
    """An esummary doc shaped like NCBI's real Tnnt2 response.

    Coordinates are NCBI's own, verified live:
      GCF_000001635.27 / NC_000067.7  GRCm39  135,763,932
      GCF_000001635.26 / NC_000067.6  mm10    135,836,314
    """
    return {
        "GenomicInfo": [{
            "ChrAccVer": "NC_000067.7", "ChrStart": "135763932",
            "ChrStop": "135780005", "ChrLoc": "1", "Strand": "plus",
        }],
        "LocationHist": [
            {"AssemblyAccVer": "GCF_000001635.27", "ChrAccVer": "NC_000067.7",
             "ChrStart": "135763932", "ChrStop": "135780005", "ChrLoc": "1"},
            {"AssemblyAccVer": "GCF_000001635.26", "ChrAccVer": "NC_000067.6",
             "ChrStart": "135836314", "ChrStop": "135852267", "ChrLoc": "1"},
        ],
        "Chromosome": "1",
    }


def _patched_resolve(monkeypatch, doc):
    import types
    import agenticcre.annotations.gene_coords as gc
    # The module evaluates `entrez.esearch` before handing it to entrez_request,
    # so the stub needs those attributes to exist.
    stub = types.SimpleNamespace(esearch=lambda **kw: None, esummary=lambda **kw: None)
    monkeypatch.setattr(gc, "configure_entrez", lambda: stub)
    monkeypatch.setattr(gc, "entrez_request", lambda fn, **kw: None)
    monkeypatch.setattr(gc, "_read_entrez", lambda h: None)
    monkeypatch.setattr(gc, "_first_id", lambda *a, **k: "21956")
    monkeypatch.setattr(gc, "_document_summaries", lambda r: [doc])
    return gc


def test_assembly_arg_selects_a_historical_build(monkeypatch):
    """assembly='mm10' must return NCBI's OWN mm10 coordinates, not converted ones.

    ENCODE SCREEN serves mouse on mm10 only, so a GRCm39 window asks the right
    database about the wrong locus -- and gets real cCREs back from ~72 kb away
    rather than an error. NCBI's LocationHist carries the mm10 record, so this is
    a lookup, not a liftover: nothing is converted and no interval is dropped.
    """
    gc = _patched_resolve(monkeypatch, _doc_with_history())

    current = gc.resolve_gene_window("Tnnt2", "mouse")
    assert current.assembly == "GRCm39"
    assert current.accession == "NC_000067.7"

    legacy = gc.resolve_gene_window("Tnnt2", "mouse", assembly="mm10")
    assert legacy.assembly == "mm10"
    assert legacy.accession == "NC_000067.6"
    # Genuinely different coordinates, not a relabelling of the same numbers.
    assert legacy.tss != current.tss
    assert abs(legacy.tss - current.tss) > 70_000


def test_missing_historical_build_raises_instead_of_falling_back(monkeypatch):
    """A wrong-build window is undetectable downstream -- it returns real
    sequence from the wrong locus. Refuse rather than silently substitute."""
    doc = _doc_with_history()
    doc["LocationHist"] = [doc["LocationHist"][0]]  # current build only
    gc = _patched_resolve(monkeypatch, doc)

    with pytest.raises(LookupError, match="no mm10"):
        gc.resolve_gene_window("Tnnt2", "mouse", assembly="mm10")

    with pytest.raises(ValueError, match="No historical NCBI assembly mapping"):
        gc.resolve_gene_window("Tnnt2", "mouse", assembly="hg38")
