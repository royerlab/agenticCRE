"""Tests for the public known-CRE dispatcher."""

from __future__ import annotations

import pandas as pd
import pytest


def test_fetch_known_cres_combines_requested_sources(monkeypatch: pytest.MonkeyPatch) -> None:
    from agenticcre import annotations
    from agenticcre.annotations import encode_screen, ncbi_rfe

    encode_df = pd.DataFrame(
        [
            {
                "source": "encode_screen",
                "cre_id": "EH38E1",
                "chrom": "chr1",
                "start": 10,
                "end": 20,
                "biotype": "PLS",
                "evidence": "DHS",
            }
        ]
    )
    ncbi_df = pd.DataFrame(
        [
            {
                "source": "ncbi_rfe",
                "cre_id": "RFE1",
                "chrom": "chr1",
                "start": 30,
                "end": 40,
                "biotype": "enhancer",
                "evidence": "RefSeq",
            }
        ]
    )

    monkeypatch.setattr(encode_screen, "fetch_encode_screen_cres", lambda **kwargs: encode_df)
    monkeypatch.setattr(ncbi_rfe, "fetch_ncbi_rfe_cres", lambda **kwargs: ncbi_df)

    df = annotations.fetch_known_cres("SOX2", "homo_sapiens")

    assert list(df["source"]) == ["encode_screen", "ncbi_rfe"]
    assert list(df.columns) == annotations.KNOWN_CRE_ANNOTATED_COLUMNS


def test_fetch_known_cres_rejects_non_mammalian_species() -> None:
    from agenticcre.annotations import fetch_known_cres

    with pytest.raises(ValueError, match="species"):
        fetch_known_cres("sox2", "zebrafish", sources=[])


# --- Mouse runs two builds at once (issue #457) -----------------------------
#
# ENCODE SCREEN serves mouse on mm10 only; RefSeq Functional Elements exist only
# on GRCm39. Both sources are in DEFAULT_SOURCES, so a mouse frame holds rows
# from two builds. Tnnt2 coordinates below are NCBI's own, recorded in
# ``gene_coords._HISTORICAL_ASSEMBLIES``:
#     GCF_000001635.27  NC_000067.7  GRCm39  start 135,763,932  -> TSS ...933
#     GCF_000001635.26  NC_000067.6  mm10    start 135,836,314  -> TSS ...315
# The two TSS sit 72,382 bp apart, so measuring an mm10 element against the
# GRCm39 TSS moves it by that much and flips its side.
TNNT2_TSS = {"GRCm39": 135_763_933, "mm10": 135_836_315}

# An mm10 SCREEN element 10,100 bp upstream of the mm10 TSS. Against the GRCm39
# TSS the same interval reads +62,282 and "downstream" -- the number issue #457
# reports.
SCREEN_MM10_MID = TNNT2_TSS["mm10"] - 10_100
# A GRCm39 RefSeq element 5,000 bp upstream of the GRCm39 TSS.
RFE_GRCM39_MID = TNNT2_TSS["GRCm39"] - 5_000


def _mouse_frames() -> tuple[pd.DataFrame, pd.DataFrame]:
    screen = pd.DataFrame(
        [
            {
                "source": "encode_screen",
                "cre_id": "EM10E0000001",
                "chrom": "chr1",
                "start": SCREEN_MM10_MID - 50,
                "end": SCREEN_MM10_MID + 50,
                "biotype": "dELS",
                "evidence": "h3k27ac=strong",
                "assembly": "mm10",
            }
        ]
    )
    rfe = pd.DataFrame(
        [
            {
                "source": "ncbi_rfe",
                "cre_id": "RFE_TNNT2_1",
                "chrom": "chr1",
                "start": RFE_GRCM39_MID - 50,
                "end": RFE_GRCM39_MID + 50,
                "biotype": "enhancer",
                "evidence": "RefSeq",
                "assembly": "GRCm39",
            }
        ]
    )
    return screen, rfe


def _patch_mouse_sources(monkeypatch: pytest.MonkeyPatch) -> list[str | None]:
    """Patch both source clients plus a build-aware ``resolve_gene_window``."""
    from agenticcre.annotations import encode_screen, gene_coords, ncbi_rfe

    screen, rfe = _mouse_frames()
    monkeypatch.setattr(encode_screen, "fetch_encode_screen_cres", lambda **kwargs: screen)
    monkeypatch.setattr(ncbi_rfe, "fetch_ncbi_rfe_cres", lambda **kwargs: rfe)

    asked: list[str | None] = []

    def fake_resolve(gene_symbol, species, window_kb=100, assembly=None):
        asked.append(assembly)
        want = (assembly or "GRCm39").strip().lower()
        build = "mm10" if want in {"mm10", "grcm38"} else "GRCm39"
        tss = TNNT2_TSS[build]
        return gene_coords.GeneWindow(
            gene_symbol=gene_symbol,
            species=species,
            gene_id="21956",
            chrom="chr1",
            tss=tss,
            start=tss - window_kb * 1000,
            end=tss + window_kb * 1000,
            strand="+",
            accession="NC_000067.7" if build == "GRCm39" else "NC_000067.6",
            assembly=build,
        )

    monkeypatch.setattr(gene_coords, "resolve_gene_window", fake_resolve)
    return asked


def test_mouse_known_cres_keeps_the_build_per_row(monkeypatch: pytest.MonkeyPatch) -> None:
    """A mixed-build mouse frame must say which build each row is on."""
    from agenticcre import annotations

    _patch_mouse_sources(monkeypatch)

    df = annotations.fetch_known_cres("Tnnt2", "mouse")

    assert "assembly" in df.columns, "mixed-build frame carries no per-row build"
    by_source = dict(zip(df["source"], df["assembly"]))
    assert by_source == {"encode_screen": "mm10", "ncbi_rfe": "GRCm39"}


def test_mm10_row_distance_is_measured_on_mm10(monkeypatch: pytest.MonkeyPatch) -> None:
    """The SCREEN row's distance must come from the mm10 TSS, not GRCm39's."""
    from agenticcre import annotations

    _patch_mouse_sources(monkeypatch)

    df = annotations.fetch_known_cres("Tnnt2", "mouse")
    screen_row = df[df["source"] == "encode_screen"].iloc[0]
    rfe_row = df[df["source"] == "ncbi_rfe"].iloc[0]

    # Against the GRCm39 TSS this interval reads +62,282 / downstream.
    assert int(screen_row["distance_to_tss"]) != 62_282
    assert screen_row["side"] == "upstream"
    assert int(screen_row["distance_to_tss"]) == -10_100
    assert int(screen_row["tss"]) == TNNT2_TSS["mm10"]

    assert int(rfe_row["distance_to_tss"]) == -5_000
    assert rfe_row["side"] == "upstream"
    assert int(rfe_row["tss"]) == TNNT2_TSS["GRCm39"]


def test_mixed_build_frame_resolves_a_tss_per_build(monkeypatch: pytest.MonkeyPatch) -> None:
    """One TSS lookup per build present, so neither build borrows the other's."""
    from agenticcre import annotations

    asked = _patch_mouse_sources(monkeypatch)

    annotations.fetch_known_cres("Tnnt2", "mouse")

    builds = {(a or "GRCm39").strip().lower() for a in asked}
    assert builds == {"mm10", "grcm39"}


def test_one_build_spelled_two_ways_resolves_once(monkeypatch: pytest.MonkeyPatch) -> None:
    """mm10 and MM10 are one build, so one TSS lookup, not two.

    The grouping keyed on the exact string, so a frame carrying both spellings
    asked NCBI twice for the same window.
    """
    import pandas as pd

    from agenticcre import annotations
    from agenticcre.annotations import gene_coords

    calls: list[str | None] = []

    def fake_resolve(gene_symbol, species, window_kb=100, assembly=None):
        calls.append(assembly)
        return gene_coords.GeneWindow(
            gene_symbol=gene_symbol,
            species=species,
            gene_id="21956",
            chrom="chr1",
            tss=TNNT2_TSS["mm10"],
            start=TNNT2_TSS["mm10"] - 100_000,
            end=TNNT2_TSS["mm10"] + 100_000,
            strand="+",
            accession="NC_000067.6",
            assembly="mm10",
        )

    monkeypatch.setattr(gene_coords, "resolve_gene_window", fake_resolve)

    df = pd.DataFrame(
        [
            {
                "source": "encode_screen",
                "cre_id": "A",
                "chrom": "chr1",
                "start": SCREEN_MM10_MID - 50,
                "end": SCREEN_MM10_MID + 50,
                "biotype": "dELS",
                "evidence": None,
                "assembly": "mm10",
            },
            {
                "source": "encode_screen",
                "cre_id": "B",
                "chrom": "chr1",
                "start": SCREEN_MM10_MID - 150,
                "end": SCREEN_MM10_MID - 50,
                "biotype": "dELS",
                "evidence": None,
                "assembly": "MM10",
            },
        ]
    )

    out = annotations._annotate_tss_relation(df, "Tnnt2", "mouse")

    assert len(calls) == 1, f"one build asked for {len(calls)} times: {calls}"
    # Both rows still get measured, against that one build's TSS.
    assert list(out["tss"]) == [TNNT2_TSS["mm10"], TNNT2_TSS["mm10"]]


def test_annotation_boundaries_round_trip_to_reference_bases(tmp_path, monkeypatch):
    """The same feature from either source extracts exactly its three bases."""
    pytest.importorskip("pyfaidx")
    pytest.importorskip("Bio")
    from Bio.SeqFeature import FeatureLocation, SeqFeature

    from agenticcre import annotations
    from agenticcre.annotations import encode_screen, gene_coords, ncbi_rfe
    from agenticcre.sdk.tools.promoter_tools import extract_genomic_sequences

    window = gene_coords.GeneWindow(
        gene_symbol="TEST", species="human", gene_id="1", chrom="chr1",
        tss=3, start=3, end=8, strand="-", accession="NC_TEST", assembly="GRCh38",
    )
    monkeypatch.setattr(gene_coords, "resolve_gene_window", lambda *a, **kw: window)
    # GenBank feature 1..3 in a window starting at genomic base 3. In
    # SCREEN's BED coordinates, the same three bases are interval [2, 5).
    feature = SeqFeature(FeatureLocation(0, 3), type="regulatory")
    refseq = ncbi_rfe._feature_to_row(feature, window)
    screen = encode_screen._normalise_row({"chromStart": 2, "chromEnd": 5}, window)
    frame = annotations._annotate_tss_relation(pd.DataFrame([refseq, screen]), "TEST", "human")
    assert list(frame["start"]) == [3, 3]
    assert list(frame["end"]) == [5, 5]
    assert list(frame["side"]) == ["overlapping_tss", "overlapping_tss"]
    assert list(frame["distance_to_tss"]) == [-1, -1]

    fasta = tmp_path / "reference.fa"
    fasta.write_text(">chr1\nATCCGTGA\n")
    result = extract_genomic_sequences(
        frame.to_dict("records"), species="human", assembly="GRCh38", fasta_path=str(fasta),
    )
    assert [row["sequence"] for row in result["sequences"]] == ["CCG", "CCG"]
    # A BED peak ending just before the first base in the search window
    # or starting immediately after the last base does not overlap it.
    assert encode_screen._normalise_row({"start": 0, "end": 2}, window) is None
    assert encode_screen._normalise_row({"start": 8, "end": 9}, window) is None
