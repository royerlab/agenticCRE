"""TSS selection must not depend on GTF line order (issue #452).

``_load_gene_annotations`` used to overwrite a gene's record on every transcript
line, so the stored TSS was whichever transcript the file happened to list last.
A 3'-terminal transcript emitted after the full-length one moved the TSS deep
into the gene body, and the promoter window went with it.

The field naming the rule that fired is ``tss_basis``. It must not be called
``tss_source``: the mammalian annotation path already ships the agent a
``tss_source`` field holding the TSS database ("NCBI"), and one key with two
meanings in payloads the same agent reads is a trap.

These tests build a small fixture GTF rather than reading the real GRCz11
annotation, so they run without the HPC reference.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional, Sequence

import pytest

from agenticcre.sdk.tools.promoter_tools import (
    _load_gene_annotations,
    extract_promoters,
    get_tss_coordinates,
)


def _attrs(gene_id: str, gene_name: str, transcript_id: Optional[str], tags: Sequence[str]) -> str:
    parts = [f'gene_id "{gene_id}"', f'gene_name "{gene_name}"']
    if transcript_id:
        parts.append(f'transcript_id "{transcript_id}"')
    parts.extend(f'tag "{tag}"' for tag in tags)
    return "; ".join(parts) + ";"


def _line(
    chrom: str,
    feature: str,
    start: int,
    end: int,
    strand: str,
    gene_id: str,
    gene_name: str,
    transcript_id: Optional[str] = None,
    tags: Sequence[str] = (),
) -> str:
    return "\t".join([
        chrom, "ensembl", feature, str(start), str(end), ".", strand, ".",
        _attrs(gene_id, gene_name, transcript_id, tags),
    ])


def _fixture_lines() -> List[str]:
    """A GTF where, for every gene, the LAST transcript line is the wrong TSS.

    Each gene is laid out so that the old rule -- keep whichever transcript came
    last -- returns a demonstrably wrong answer.
    """
    return [
        "#!genome-build FIXTURE",

        # Plus strand: full-length transcript first, 3'-terminal transcript last.
        # Old rule returns 4500 (inside the gene body); the TSS is 1000.
        _line("chr1", "gene", 1000, 5000, "+", "G_PLUS", "plusgene"),
        _line("chr1", "transcript", 1000, 5000, "+", "G_PLUS", "plusgene", "T_PLUS_FULL"),
        _line("chr1", "transcript", 4500, 5000, "+", "G_PLUS", "plusgene", "T_PLUS_SHORT"),

        # Minus strand mirror: TSS is max(end) = 14000, old rule returns 10500.
        _line("chr2", "gene", 10000, 14000, "-", "G_MINUS", "minusgene"),
        _line("chr2", "transcript", 10000, 14000, "-", "G_MINUS", "minusgene", "T_MINUS_FULL"),
        _line("chr2", "transcript", 10000, 10500, "-", "G_MINUS", "minusgene", "T_MINUS_SHORT"),

        # Ensembl_canonical outranks most-5': the tagged transcript starts at
        # 21000, 1000 bp inside the most 5' transcript.
        _line("chr3", "gene", 20000, 26000, "+", "G_TAG", "taggene"),
        _line("chr3", "transcript", 20000, 26000, "+", "G_TAG", "taggene", "T_TAG_LONG"),
        _line("chr3", "transcript", 21000, 26000, "+", "G_TAG", "taggene", "T_TAG_CANON",
              ["basic", "Ensembl_canonical"]),
        _line("chr3", "transcript", 25500, 26000, "+", "G_TAG", "taggene", "T_TAG_SHORT"),

        # MANE_Select on a minus-strand gene: tagged TSS 35000, most 5' is 36000.
        _line("chr4", "gene", 30000, 36000, "-", "G_MANE", "manegene"),
        _line("chr4", "transcript", 30000, 36000, "-", "G_MANE", "manegene", "T_MANE_LONG"),
        _line("chr4", "transcript", 30000, 35000, "-", "G_MANE", "manegene", "T_MANE_SEL",
              ["MANE_Select"]),

        # No transcript lines at all -> the gene feature is the only basis.
        _line("chr5", "gene", 40000, 44000, "+", "G_NOTX", "notxgene"),

        # Two distinct gene_ids share one gene_name, on different chromosomes.
        # 674 GRCz11 gene names do this. A transcript of one locus must never
        # set the other locus' TSS.
        _line("chr6", "gene", 50000, 56000, "+", "G_TWIN_A", "twingene"),
        _line("chr6", "transcript", 50000, 56000, "+", "G_TWIN_A", "twingene", "T_TWIN_A"),
        _line("chr7", "gene", 60000, 66000, "+", "G_TWIN_B", "twingene"),
        _line("chr7", "transcript", 65500, 66000, "+", "G_TWIN_B", "twingene", "T_TWIN_B"),
    ]


def _write_gtf(path: Path, lines: Sequence[str]) -> str:
    path.write_text("\n".join(lines) + "\n")
    return str(path)


EXPECTED: Dict[str, Dict[str, object]] = {
    "plusgene": {"tss": 1000, "tss_basis": "most_5prime", "strand": "+", "chrom": "chr1"},
    "minusgene": {"tss": 14000, "tss_basis": "most_5prime", "strand": "-", "chrom": "chr2"},
    "taggene": {"tss": 21000, "tss_basis": "canonical_tag", "strand": "+", "chrom": "chr3"},
    "manegene": {"tss": 35000, "tss_basis": "canonical_tag", "strand": "-", "chrom": "chr4"},
    "notxgene": {"tss": 40000, "tss_basis": "gene_record", "strand": "+", "chrom": "chr5"},
}


@pytest.mark.parametrize("gene", sorted(EXPECTED))
def test_tss_follows_the_stated_rule_not_file_order(tmp_path: Path, gene: str) -> None:
    gtf = _write_gtf(tmp_path / "fixture.gtf", _fixture_lines())
    annotations = _load_gene_annotations(gtf)

    assert gene in annotations
    record = annotations[gene]
    for field, want in EXPECTED[gene].items():
        assert record[field] == want, (
            f"{gene}.{field} = {record[field]!r}, expected {want!r}"
        )


def test_result_is_identical_when_transcript_lines_are_reordered(tmp_path: Path) -> None:
    """The real guard: reversing the file must not change a single TSS.

    Reversal also puts every transcript line before its gene feature, so this
    pins that the gene line's position does not matter either.
    """
    lines = _fixture_lines()
    forward = _load_gene_annotations(_write_gtf(tmp_path / "forward.gtf", lines))
    reversed_ = _load_gene_annotations(_write_gtf(tmp_path / "reversed.gtf", list(reversed(lines))))

    assert set(forward) == set(reversed_)
    for name in forward:
        assert forward[name] == reversed_[name], f"{name} changed when the GTF was reordered"


def test_colliding_gene_names_do_not_pool_their_transcripts(tmp_path: Path) -> None:
    """A transcript of one locus must not set the TSS of a same-named locus."""
    lines = _fixture_lines()
    forward = _load_gene_annotations(_write_gtf(tmp_path / "forward.gtf", lines))
    reversed_ = _load_gene_annotations(_write_gtf(tmp_path / "reversed.gtf", list(reversed(lines))))

    for loaded in (forward, reversed_):
        twin = loaded["twingene"]
        # Whichever of the two loci is chosen, the TSS must lie inside THAT
        # locus. Pooling gives twingene on chr6 a TSS of 65500 from chr7.
        if twin["chrom"] == "chr6":
            assert twin["tss"] == 50000
            assert twin["gene_id"] == "G_TWIN_A"
        else:
            assert twin["chrom"] == "chr7"
            assert twin["tss"] == 65500
            assert twin["gene_id"] == "G_TWIN_B"

    assert forward["twingene"] == reversed_["twingene"]


def test_get_tss_coordinates_reports_the_basis(tmp_path: Path) -> None:
    gtf = _write_gtf(tmp_path / "fixture.gtf", _fixture_lines())

    result = get_tss_coordinates(
        ["plusgene", "minusgene", "taggene", "notxgene"],
        species="zebrafish",
        gtf_path=gtf,
    )

    assert result["found"] == 4
    by_gene = {c["gene"]: c for c in result["tss_coords"]}
    assert by_gene["plusgene"]["tss"] == 1000
    assert by_gene["plusgene"]["tss_basis"] == "most_5prime"
    assert by_gene["minusgene"]["tss"] == 14000
    assert by_gene["taggene"]["tss_basis"] == "canonical_tag"
    assert by_gene["notxgene"]["tss_basis"] == "gene_record"
    # 'tss_source' belongs to the mammalian annotation path, where it names the
    # TSS database. This payload must not reuse the key for the selection rule.
    assert "tss_source" not in by_gene["plusgene"]


def test_extract_promoters_window_is_anchored_on_the_resolved_tss(tmp_path: Path) -> None:
    pytest.importorskip("pyfaidx")
    import pyfaidx

    fasta = tmp_path / "genome.fa"
    chunk = "ACGT" * 1500  # 6000 bp, enough for chr1's gene at 1000-5000
    with fasta.open("w") as handle:
        handle.write(">chr1\n")
        for i in range(0, len(chunk), 80):
            handle.write(chunk[i:i + 80] + "\n")
    pyfaidx.Fasta(str(fasta))

    gtf = _write_gtf(tmp_path / "fixture.gtf", _fixture_lines())

    result = extract_promoters(
        ["plusgene"],
        species="zebrafish",
        upstream=200,
        downstream=100,
        fasta_path=str(fasta),
        gtf_path=gtf,
    )

    assert result["n_found"] == 1
    promoter = result["promoters"][0]
    assert promoter["tss"] == 1000
    assert promoter["tss_basis"] == "most_5prime"
    assert "tss_source" not in promoter
    assert promoter["start"] == 800
    assert promoter["end"] == 1100
