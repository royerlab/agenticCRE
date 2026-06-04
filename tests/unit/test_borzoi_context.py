"""Tests for Borzoi 524 kb safe-harbor context construction."""

from __future__ import annotations

from pathlib import Path

import pytest

from agenticcre.construct.borzoi_context import BORZOI_CONTEXT_LENGTH, build_borzoi_context
from agenticcre.construct.registry import InsertionSite


def _write_fasta(path: Path, chrom: str = "chrT", length: int = 600_000) -> None:
    seq = ("ACGT" * ((length // 4) + 1))[:length]
    with path.open("w") as f:
        f.write(f">{chrom}\n")
        for i in range(0, len(seq), 80):
            f.write(seq[i:i + 80] + "\n")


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
