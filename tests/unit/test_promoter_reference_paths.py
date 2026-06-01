"""Tests for species reference path resolution in promoter tools."""

from __future__ import annotations

from pathlib import Path

from agenticcre.sdk.tools.promoter_tools import _get_genome_paths, extract_promoters, get_tss_coordinates


def test_mouse_default_reference_points_to_grcm39_cellranger() -> None:
    paths = _get_genome_paths("mouse")
    assert "mouse_gencode_M31_GRCm39_cellranger" in paths["fasta"]
    assert "mouse_gencode_M31_GRCm39_cellranger" in paths["gtf"]
    assert paths["assembly"] == "GRCm39"


def test_reference_env_overrides(monkeypatch, tmp_path: Path) -> None:
    fasta = tmp_path / "custom.fa"
    gtf = tmp_path / "custom.gtf"
    fasta.write_text(">chr1\nACGT\n")
    gtf.write_text("")
    monkeypatch.setenv("AGENTICCRE_MOUSE_FASTA", str(fasta))
    monkeypatch.setenv("AGENTICCRE_MOUSE_GTF", str(gtf))

    paths = _get_genome_paths("mouse")
    assert paths["fasta"] == str(fasta)
    assert paths["gtf"] == str(gtf)


def test_mouse_grcm39_reference_extracts_real_promoters_if_available() -> None:
    """HPC integration smoke for the provided GRCm39 CellRanger reference."""
    paths = _get_genome_paths("mouse")
    if not Path(paths["fasta"]).exists() or not Path(paths["gtf"]).exists():
        return

    tss = get_tss_coordinates(["Mnx1", "Olig2", "Sox10", "Gt(ROSA)26Sor"], species="mouse")
    assert tss["found"] == 4
    res = extract_promoters(["Mnx1", "Olig2", "Sox10"], species="mouse", upstream=100, downstream=100)
    assert res["n_found"] == 3
    assert res["n_missing"] == 0
    assert all(len(p["sequence"]) == 200 for p in res["promoters"])
    assert all(set(p["sequence"]) <= set("ACGTN") for p in res["promoters"])
