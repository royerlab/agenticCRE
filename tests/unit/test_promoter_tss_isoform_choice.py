"""TSS selection must not depend on GTF file order (defect D20).

``_load_gene_annotations`` used to overwrite the stored TSS on every transcript
row, so whichever isoform the GTF listed last won. The mechanism was file
order, not any one biotype: of the 4,879 GRCz11 genes this change repairs, the
old pick was an ordinary ``protein_coding`` transcript for 3,002 (62%),
``retained_intron`` for 1,183, ``processed_transcript`` for 604 and
``nonsense_mediated_decay`` for 90. Any 5'-truncated isoform listed after a
full-length one won, whatever its biotype.

Test map, and what each one is the only guard for:

* ``krt92`` / ``fabp2``            a truncated isoform listed last (biotype tier)
* ``wnt5b``                        the majority case: three ``protein_coding``
                                   isoforms, no unreliable biotype in the locus
* ``coro7``                        the most-5' term. Delete
                                   ``-tss if strand == '-' else tss`` from
                                   ``_tss_rank`` and this is the test that goes
                                   red; the four armA_Z2 expectations do not.
* canonical fixture                the ``Ensembl_canonical`` tier, by selection
                                   and not by a missing key
* GENCODE fixtures + real GTFs     ``gene_type`` / ``transcript_type``, the
                                   GENCODE spellings of the biotype attributes
"""

import gzip
from pathlib import Path

import pytest

from agenticcre.sdk.tools.promoter_tools import (
    _get_genome_paths,
    _load_gene_annotations,
    get_tss_coordinates,
)


def _staged_gtf(species):
    """The configured GTF for a species, or None when none is staged."""
    try:
        configured = _get_genome_paths(species).get("gtf")
    except ValueError:  # pragma: no cover - species list is static
        return None
    if configured and Path(configured).exists():
        return configured
    return None


def _attrs(gene_id, gene_name, gene_biotype, transcript_id=None,
           transcript_biotype=None, biotype_key="biotype"):
    """Build a GTF attribute column.

    ``biotype_key`` selects the spelling: Ensembl writes ``gene_biotype`` /
    ``transcript_biotype``, GENCODE writes ``gene_type`` / ``transcript_type``.
    The staged references use both -- GRCz11 is Ensembl, GENCODE v47 and vM31
    are GENCODE -- so the parser has to read either.
    """
    parts = [
        f'gene_id "{gene_id}"',
        f'gene_name "{gene_name}"',
        f'gene_{biotype_key} "{gene_biotype}"',
    ]
    if transcript_id:
        parts.insert(1, f'transcript_id "{transcript_id}"')
        parts.append(f'transcript_{biotype_key} "{transcript_biotype}"')
    return "; ".join(parts) + ";"


def _row(chrom, feature, start, end, strand, attributes):
    return "\t".join([
        chrom, "test", feature, str(start), str(end), ".", strand, ".",
        attributes,
    ])


def _write_gtf(tmp_path, rows, name="test.gtf"):
    path = tmp_path / name
    path.write_text("#!genome-build TESTv1\n" + "\n".join(rows) + "\n")
    return str(path)


# --------------------------------------------------------------------------
# Real GRCz11 layouts, transcribed from the staged Ensembl GTF.
# --------------------------------------------------------------------------

# krt92: the retained_intron row is listed LAST, as Ensembl lists it.
KRT92_ROWS = [
    _row("19", "gene", 5349656, 5352199, "-",
         _attrs("ENSDARG00000036834", "krt92", "protein_coding")),
    _row("19", "transcript", 5349656, 5352199, "-",
         _attrs("ENSDARG00000036834", "krt92", "protein_coding",
                "ENSDART00000105040", "protein_coding")),
    _row("19", "transcript", 5349915, 5351982, "-",
         _attrs("ENSDARG00000036834", "krt92", "protein_coding",
                "ENSDART00000027701", "protein_coding")),
    _row("19", "transcript", 5350225, 5351542, "-",
         _attrs("ENSDARG00000036834", "krt92", "protein_coding",
                "ENSDART00000151417", "retained_intron")),
]

FABP2_ROWS = [
    _row("1", "gene", 25848231, 25851575, "+",
         _attrs("ENSDARG00000006427", "fabp2", "protein_coding")),
    _row("1", "transcript", 25848231, 25851575, "+",
         _attrs("ENSDARG00000006427", "fabp2", "protein_coding",
                "ENSDART00000027973", "protein_coding")),
    _row("1", "transcript", 25848615, 25849235, "+",
         _attrs("ENSDARG00000006427", "fabp2", "protein_coding",
                "ENSDART00000136984", "retained_intron")),
]

# wnt5b (chr4, plus strand): three protein_coding isoforms and no unreliable
# biotype anywhere in the locus. This is the majority mechanism -- 62% of the
# genes repaired look like this, so a biotype-only fix would leave them broken.
WNT5B_ROWS = [
    _row("4", "gene", 8532580, 8663117, "+",
         _attrs("ENSDARG00000102464", "wnt5b", "protein_coding")),
    _row("4", "transcript", 8532580, 8663117, "+",
         _attrs("ENSDARG00000102464", "wnt5b", "protein_coding",
                "ENSDART00000162065", "protein_coding")),
    _row("4", "transcript", 8569199, 8663117, "+",
         _attrs("ENSDARG00000102464", "wnt5b", "protein_coding",
                "ENSDART00000165181", "protein_coding")),
    _row("4", "transcript", 8638622, 8662899, "+",
         _attrs("ENSDARG00000102464", "wnt5b", "protein_coding",
                "ENSDART00000186829", "protein_coding")),
]

# coro7 (chr3, minus strand): all four isoforms are protein_coding, and the
# most 5' one is NOT the longest. The gene's first CDS base is 12,381,272, so
# a longest-span tie-break puts the TSS 458,559 bp inside the coding sequence.
CORO7_ROWS = [
    _row("3", "gene", 11867701, 12381272, "-",
         _attrs("ENSDARG00000063104", "coro7", "protein_coding")),
    _row("3", "transcript", 11867701, 11878490, "-",
         _attrs("ENSDARG00000063104", "coro7", "protein_coding",
                "ENSDART00000129961", "protein_coding")),
    _row("3", "transcript", 11867703, 11922713, "-",
         _attrs("ENSDARG00000063104", "coro7", "protein_coding",
                "ENSDART00000150575", "protein_coding")),
    _row("3", "transcript", 12360706, 12381272, "-",
         _attrs("ENSDARG00000063104", "coro7", "protein_coding",
                "ENSDART00000157475", "protein_coding")),
    _row("3", "transcript", 12360707, 12381271, "-",
         _attrs("ENSDARG00000063104", "coro7", "protein_coding",
                "ENSDART00000171068", "protein_coding")),
]


def test_minus_strand_truncated_isoform_does_not_win(tmp_path):
    """krt92: the outermost 5' end is 5352199, not the 5351542 last-row value."""
    ann = _load_gene_annotations(_write_gtf(tmp_path, KRT92_ROWS))["krt92"]
    assert ann["tss"] == 5352199, (
        f"TSS {ann['tss']} is {5352199 - ann['tss']} bp inside the krt92 gene "
        "body; the last-listed isoform won on file order"
    )


def test_plus_strand_truncated_isoform_does_not_win(tmp_path):
    """fabp2: the outermost 5' end is 25848231, not the 25848615 last-row value."""
    ann = _load_gene_annotations(_write_gtf(tmp_path, FABP2_ROWS))["fabp2"]
    assert ann["tss"] == 25848231, (
        f"TSS {ann['tss']} is {ann['tss'] - 25848231} bp inside the fabp2 gene "
        "body; the last-listed isoform won on file order"
    )


def test_all_isoforms_protein_coding_still_ignores_file_order(tmp_path):
    """wnt5b: no unreliable biotype in the locus, and file order still broke it.

    The old rule took the last row, ENSDART00000186829, whose start is
    8,638,622 -- 106,042 bp into the gene. Nothing about biotype distinguishes
    it, which is why the biotype tier alone cannot fix the majority of cases.
    """
    ann = _load_gene_annotations(_write_gtf(tmp_path, WNT5B_ROWS))["wnt5b"]
    assert ann["tss"] == 8532580, (
        f"TSS {ann['tss']} is {ann['tss'] - 8532580} bp into wnt5b; all three "
        "isoforms are protein_coding, so only the most-5' rule separates them"
    )
    assert ann["transcript_id"] == "ENSDART00000162065"


def test_most_5_prime_rule_is_load_bearing(tmp_path):
    """coro7: the most-5' term, not the span tie-break, must decide.

    This is the test that pins ``-tss if strand == '-' else tss`` in
    ``_tss_rank``. Remove that element and the four armA_Z2 expectations all
    still hold while the GRCz11 CDS-overlap census rises from 6 genes to 490 --
    coro7 among them, at 458,559 bp inside its own coding sequence. Do not
    replace the term with another deterministic tie-break.
    """
    ann = _load_gene_annotations(_write_gtf(tmp_path, CORO7_ROWS))["coro7"]
    assert ann["tss"] == 12381272, (
        f"TSS {ann['tss']} is {12381272 - ann['tss']} bp inside coro7's own "
        "coding sequence; the longest isoform is not the most 5' one here"
    )
    assert ann["transcript_id"] == "ENSDART00000157475"


def test_gtf_row_order_does_not_change_the_tss(tmp_path):
    """Reordering the same rows must not move the TSS."""
    forward = _load_gene_annotations(
        _write_gtf(tmp_path, KRT92_ROWS, "fwd.gtf"))["krt92"]
    reverse = _load_gene_annotations(
        _write_gtf(tmp_path, list(reversed(KRT92_ROWS)), "rev.gtf"))["krt92"]
    assert forward["tss"] == reverse["tss"]
    assert forward["transcript_id"] == reverse["transcript_id"]


def test_chosen_isoform_is_named_in_the_annotation(tmp_path):
    """A reviewer must be able to see which isoform the TSS came from."""
    ann = _load_gene_annotations(_write_gtf(tmp_path, KRT92_ROWS))["krt92"]
    assert ann["transcript_id"] == "ENSDART00000105040"
    assert ann["transcript_biotype"] == "protein_coding"
    assert ann["tss_feature"] == "transcript"


def test_gene_row_is_used_when_every_isoform_is_truncated(tmp_path):
    """With only a retained_intron isoform, fall back to the locus boundary."""
    rows = [KRT92_ROWS[0], KRT92_ROWS[3]]
    ann = _load_gene_annotations(_write_gtf(tmp_path, rows))["krt92"]
    assert ann["tss"] == 5352199
    assert ann["tss_feature"] == "gene"


def test_ensembl_canonical_tag_wins_when_present(tmp_path):
    """The canonical tier must win by selection, not by accident.

    The canonical row is listed FIRST and is neither the longest nor the most
    5', so neither last-row-wins nor the most-5' rule can produce T_CANON.
    Delete the ``'Ensembl_canonical' in attribute_column`` branch and this test
    goes red.
    """
    rows = [
        _row("5", "gene", 1000, 9000, "+",
             _attrs("G1", "testgene", "protein_coding")),
        _row("5", "transcript", 5000, 9000, "+",
             _attrs("G1", "testgene", "protein_coding", "T_CANON",
                    "protein_coding") + ' tag "Ensembl_canonical";'),
        _row("5", "transcript", 1000, 9000, "+",
             _attrs("G1", "testgene", "protein_coding", "T_LONG",
                    "protein_coding")),
    ]
    ann = _load_gene_annotations(_write_gtf(tmp_path, rows))["testgene"]
    assert ann["transcript_id"] == "T_CANON"
    assert ann["tss"] == 5000


def test_gencode_biotype_spelling_is_read(tmp_path):
    """GENCODE writes gene_type / transcript_type, never gene_biotype.

    Both staged mammalian references are GENCODE (v47 human, vM31 mouse) and
    carry zero occurrences of ``transcript_biotype``. A parser that reads only
    the Ensembl spelling puts every isoform in one tier and leaves the biotype
    provenance empty for all 77,307 human and 56,832 mouse genes.

    The canonical tag is stripped here on purpose: GENCODE tags every gene
    canonical today, which masks the biotype tier entirely. GRCz11 already has
    no canonical tag, so a GENCODE-shaped reference without one is the case the
    tier ordering exists for.
    """
    rows = [
        _row("chr7", "gene", 1000, 9000, "+",
             _attrs("G1", "testgene", "protein_coding", biotype_key="type")),
        _row("chr7", "transcript", 1000, 9000, "+",
             _attrs("G1", "testgene", "protein_coding", "T_PC",
                    "protein_coding", biotype_key="type")),
        _row("chr7", "transcript", 500, 4000, "+",
             _attrs("G1", "testgene", "protein_coding", "T_RI",
                    "retained_intron", biotype_key="type")),
        _row("chr7", "transcript", 600, 3000, "+",
             _attrs("G1", "testgene", "protein_coding", "T_ND",
                    "protein_coding_CDS_not_defined", biotype_key="type")),
    ]
    ann = _load_gene_annotations(_write_gtf(tmp_path, rows))["testgene"]
    assert ann["transcript_id"] == "T_PC", (
        f"chose {ann['transcript_id']!r} ({ann['transcript_biotype']!r}); a "
        "retained_intron or CDS-not-defined isoform supplied the TSS because "
        "the GENCODE transcript_type spelling was not read"
    )
    assert ann["tss"] == 1000
    assert ann["transcript_biotype"] == "protein_coding"


def test_gzipped_gtf_still_parses(tmp_path):
    """The gzip branch must go through the same selection."""
    path = tmp_path / "test.gtf.gz"
    with gzip.open(path, "wt") as handle:
        handle.write("\n".join(KRT92_ROWS) + "\n")
    ann = _load_gene_annotations(str(path))["krt92"]
    assert ann["tss"] == 5352199


@pytest.mark.skipif(
    _staged_gtf("zebrafish") is None, reason="GRCz11 reference GTF not configured"
)
def test_real_grcz11_gtf_gives_outermost_tss():
    """The four armA_Z2 seed genes, read from the real Ensembl GRCz11 GTF."""
    annotations = _load_gene_annotations(_staged_gtf("zebrafish"))
    expected = {
        "krt92": 5352199,      # was 5351542, 657 bp inside the CDS
        "fabp2": 25848231,     # was 25848615, 384 bp inside the gene body
        "tm4sf4": 38137908,    # was 38137457, 451 bp off -- armA_Z2 Design B
        "st3gal7": 40726865,   # single isoform, correct before and after
        "wnt5b": 8532580,      # was 8638622, 106,042 bp; all protein_coding
        "coro7": 12381272,     # longest-span tie-break lands 458,559 bp inside
    }
    for gene, tss in expected.items():
        got = annotations[gene]
        assert got["tss"] == tss, f"{gene}: got {got['tss']}, want {tss}"
        assert got["transcript_biotype"] != "retained_intron"


@pytest.mark.parametrize(
    "species,gene",
    [("human", "GAPDH"), ("mouse", "Gapdh")],
)
def test_mammalian_path_reports_the_isoform_biotype(species, gene):
    """The GENCODE path must fill in the biotype provenance, not leave it blank.

    Red before the ``transcript_type`` alias: GENCODE v47 and vM31 have zero
    occurrences of ``transcript_biotype``, so the field came back empty for
    every gene on both references -- on exactly the path where a truncated
    isoform can still be chosen (36 human and 155 mouse genes keep a
    retained_intron TSS today, plus 298 human and 93 mouse NMD and 210 mouse
    processed_transcript).

    Observed TSS at the time of writing: human GAPDH chr12:6,534,517
    (ENST00000229239), mouse Gapdh chr6:125,143,430 (ENSMUST00000117757). The
    values are not asserted -- a GENCODE bump may move them -- the provenance
    field being populated is what this test guards.
    """
    if _staged_gtf(species) is None:
        pytest.skip(f"{species} reference GTF not configured")
    result = get_tss_coordinates([gene], species=species)
    assert result["found"] == 1, result
    coord = result["tss_coords"][0]
    assert coord["transcript_biotype"] == "protein_coding", (
        f"{species} {gene}: transcript_biotype is {coord['transcript_biotype']!r}; "
        "GENCODE spells it transcript_type"
    )
    assert coord["transcript_id"]
    assert coord["tss_feature"] == "transcript"
