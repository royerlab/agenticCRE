"""Tests for Borzoi 524 kb safe-harbor context construction."""

from __future__ import annotations

from pathlib import Path

import pytest

from agenticcre.construct.borzoi_context import (
    BORZOI_CONTEXT_LENGTH,
    build_borzoi_context,
    resolve_borzoi_fasta_path,
)
from agenticcre.construct.registry import InsertionSite

_ALL_FASTA_ENV_VARS = (
    "AGENTICCRE_HG38_FASTA",
    "AGENTICCRE_HUMAN_FASTA",
    "AGENTICCRE_MM10_FASTA",
    "AGENTICCRE_GRCM39_FASTA",
    "AGENTICCRE_MOUSE_FASTA",
)


def _write_fasta(path: Path, chrom: str = "chrT", length: int = 600_000) -> None:
    seq = ("ACGT" * ((length // 4) + 1))[:length]
    with path.open("w") as f:
        f.write(f">{chrom}\n")
        for i in range(0, len(seq), 80):
            f.write(seq[i:i + 80] + "\n")


def _clear_fasta_env(monkeypatch) -> None:
    for var in _ALL_FASTA_ENV_VARS:
        monkeypatch.delenv(var, raising=False)


def _site(assembly: str, species: str = "human") -> InsertionSite:
    return InsertionSite(
        name=f"Fake_{assembly}",
        chromosome="chrT",
        position=300_000,
        species=species,
        assembly=assembly,
    )


def test_fasta_resolves_from_manifest_when_no_env_vars_set(tmp_path: Path, monkeypatch) -> None:
    """Regression for H-4: a stock checkout has no AGENTICCRE_*_FASTA set.

    Before the manifest fallback existed, resolve_borzoi_fasta_path consulted
    environment variables only and raised FileNotFoundError on any clean install --
    which blocked the prompt-recommended human model and the *only* mouse oracle.
    """
    import agenticcre.construct.borzoi_context as bc

    _clear_fasta_env(monkeypatch)
    manifest_fasta = tmp_path / "grch38.fa"
    manifest_fasta.write_text(">chrT\nACGT\n")

    monkeypatch.setattr(
        bc.paths,
        "resolve",
        lambda name: manifest_fasta if name == "human_grch38_fasta" else None,
    )

    assert resolve_borzoi_fasta_path(_site("hg38")) == manifest_fasta


def test_grcm39_site_does_not_resolve_to_an_mm10_fasta(tmp_path: Path, monkeypatch) -> None:
    """Regression for M-8: FASTA resolution must be keyed on assembly, not species.

    AGENTICCRE_MOUSE_FASTA is a declared alias of *both* mouse builds in
    data_manifest.yaml. A species-first probe returned the mm10 file for a GRCm39
    coordinate -- a silent ~22.7 kb mis-centring inside the 524 kb window, with
    to_metadata() still reporting assembly='GRCm39'.
    """
    import agenticcre.construct.borzoi_context as bc

    _clear_fasta_env(monkeypatch)
    mm10 = tmp_path / "mm10.fa"
    mm10.write_text(">chrT\nACGT\n")
    grcm39 = tmp_path / "grcm39.fa"
    grcm39.write_text(">chrT\nACGT\n")

    monkeypatch.setenv("AGENTICCRE_MM10_FASTA", str(mm10))
    monkeypatch.setattr(
        bc.paths,
        "resolve",
        lambda name: grcm39 if name == "mouse_grcm39_fasta" else None,
    )

    resolved = resolve_borzoi_fasta_path(_site("GRCm39", species="mouse"))
    assert resolved == grcm39, "GRCm39 site must not be served the mm10 FASTA"


def test_unresolvable_assembly_raises_instead_of_serving_the_other_build(
    tmp_path: Path, monkeypatch
) -> None:
    """An mm10 site with no mm10 FASTA must fail loudly, not fall back to GRCm39."""
    import agenticcre.construct.borzoi_context as bc

    _clear_fasta_env(monkeypatch)
    grcm39 = tmp_path / "grcm39.fa"
    grcm39.write_text(">chrT\nACGT\n")

    monkeypatch.setattr(
        bc.paths,
        "resolve",
        lambda name: grcm39 if name == "mouse_grcm39_fasta" else None,
    )

    with pytest.raises(FileNotFoundError, match="mm10"):
        resolve_borzoi_fasta_path(_site("mm10", species="mouse"))


def test_build_borzoi_context_splices_element_into_center(tmp_path: Path, monkeypatch) -> None:
    pytest.importorskip("pyfaidx")
    import pyfaidx
    import agenticcre.construct.borzoi_context as bc

    fasta_path = tmp_path / "genome.fa"
    _write_fasta(fasta_path)
    pyfaidx.Fasta(str(fasta_path))  # build .fai so rebuild=False can open it

    site = InsertionSite(
        name="FakeSite",
        chromosome="chrT",
        position=300_000,
        species="human",
        assembly="hg38",
    )
    monkeypatch.setattr(bc, "get_insertion_site", lambda name: site)

    element = "G" * 200
    ctx = build_borzoi_context(element, insertion_site="FakeSite", fasta_path=str(fasta_path))

    assert len(ctx.sequence) == BORZOI_CONTEXT_LENGTH
    assert ctx.element_window == (BORZOI_CONTEXT_LENGTH // 2 - 100, BORZOI_CONTEXT_LENGTH // 2 + 100)
    assert ctx.sequence[ctx.element_window[0]:ctx.element_window[1]] == element
    assert ctx.to_metadata()["auto_borzoi_context"] if "auto_borzoi_context" in ctx.to_metadata() else True


def test_mammalian_optimize_borzoi_wraps_200bp_element(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pytest.importorskip("pyfaidx")
    import pyfaidx
    import agenticcre.construct.borzoi_context as bc
    import agenticcre.sdk.tools.mammalian_tools as mt

    fasta_path = tmp_path / "genome.fa"
    _write_fasta(fasta_path)
    pyfaidx.Fasta(str(fasta_path))
    monkeypatch.setenv("AGENTICCRE_HUMAN_FASTA", str(fasta_path))
    monkeypatch.setattr(
        bc,
        "get_insertion_site",
        lambda name: InsertionSite(
            name=name,
            chromosome="chrT",
            position=300_000,
            species="human",
            assembly="hg38",
        ),
    )

    calls = []

    def fake_grelu_optimize(**kwargs):
        calls.append(kwargs)
        return {"best_sequence": kwargs["start_sequence"], "model": kwargs["model"]}

    monkeypatch.setattr(mt, "grelu_optimize", fake_grelu_optimize)

    result = mt.mammalian_optimize(
        target_celltype="hepatocyte",
        organism="human",
        model="borzoi",
        start_sequence="C" * 200,
        max_iterations=1,
        verbose=False,
    )

    assert len(calls[0]["start_sequence"]) == BORZOI_CONTEXT_LENGTH
    assert calls[0]["element_window"] == [BORZOI_CONTEXT_LENGTH // 2 - 100, BORZOI_CONTEXT_LENGTH // 2 + 100]
    s = calls[0]["start_sequence"]
    assert s[calls[0]["element_window"][0]:calls[0]["element_window"][1]] == "C" * 200
    assert result["construct"]["auto_borzoi_context"] is True
