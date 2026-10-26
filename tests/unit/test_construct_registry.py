"""
Unit tests for the construct registry module.

Tests cover:
- FP sequence loading and validation
- Insertion site coordinate lookups
- Construct assembly (FP only, FP+UTR)
- Error handling for unknown names
- Registry listing functions
- EBFP backward compatibility with hardcoded constant
"""

import pytest
from pathlib import Path

from agenticcre.construct import (
    build_construct,
    get_fp,
    get_fp_sequence,
    get_insertion_site,
    list_fps,
    list_insertion_sites,
    reset_registry,
    ConstructRegistry,
    FluorescentProtein,
    InsertionSite,
    Construct,
)


# The EBFP sequence as hardcoded in _archive/scripts-2026-05/reproduce/reproduce_adaxial_cell.py
# and src/agenticcre/tools/zebrafish_decima_tools.py
HARDCODED_EBFP = (
    "ATGGCTAGCAAGGGCGAGGAGCTGTTCACCGGGGTGGTGCCCATCCTGGTCGAGCTGGACGGCGAC"
    "GTAAACGGCCACAAGTTCAGCGTGTCCGGCGAGGGCGAGGGCGATGCCACCTACGGCAAGCTGACC"
    "CTGAAGTTCATCTGCACCACCGGCAAGCTGCCCGTGCCCTGGCCCACACTAGTGACCACCCTGTCCC"
    "ACGGCGTGCAGTGCTTCAGCCGCTACCCCGACCACATGAAGCAGCACGACTTCTTCAAGTCCGCCAT"
    "GCCCGAAGGCTACGTCCAGGAGCGCACCATCTTCTTCAAGGACGACGGCAACTACAAGACCCGCGCC"
    "GAGGTGAAGTTCGAGGGCGACACCCTGGTGAACCGCATCGAGCTGAAGGGCATCGACTTCAAGGAG"
    "GACGGCAACATCCTGGGGCACAAGCTCGAGTACAACTTCAACAGCCACAACGTCTATATCATGGCCG"
    "ACAAGCAGAAGAACGGCATCAAGGCCAACTTCAAGATCCGCCACAATATTGAGGACGGCAGCGTGCA"
    "GCTCGCCGACCACTACCAGCAGAACACCCCCATCGGCGACGGCCCCGTGCTGCTGCCCGACAACCAC"
    "TACCTGAGCACCCAGTCCGCCCTGAGCAAAGACCCCAACGAGAAGCGCGATCACATGGTCCTGCTGG"
    "AGTTCGTGACCGCCGCCGGCATCACTCACGGCATGGACGAGCTGTACAAG"
)


@pytest.fixture(autouse=True)
def reset_global_registry():
    """Reset the global registry before each test."""
    reset_registry()
    yield
    reset_registry()


class TestFluorescentProteinLookup:
    """Test fluorescent protein sequence retrieval."""

    def test_get_ebfp_sequence(self):
        """EBFP from registry should match the hardcoded constant."""
        seq = get_fp_sequence("EBFP")
        assert seq == HARDCODED_EBFP

    def test_ebfp_length(self):
        """EBFP should be 717bp."""
        seq = get_fp_sequence("EBFP")
        assert len(seq) == 717

    def test_get_egfp_sequence(self):
        """eGFP should be retrievable and non-empty."""
        seq = get_fp_sequence("eGFP")
        assert len(seq) > 0
        assert seq.startswith("ATG")  # starts with start codon

    def test_get_fp_object(self):
        """get_fp() should return a FluorescentProtein with metadata."""
        fp = get_fp("EBFP")
        assert isinstance(fp, FluorescentProtein)
        assert fp.name == "EBFP"
        assert fp.full_name == "Enhanced Blue Fluorescent Protein"
        assert fp.excitation_nm == 383
        assert fp.emission_nm == 448
        assert fp.length == 717

    def test_unknown_fp_raises(self):
        """Unknown FP name should raise KeyError with helpful message."""
        with pytest.raises(KeyError, match="Unknown fluorescent protein.*'XYZFP'"):
            get_fp_sequence("XYZFP")

    def test_all_fps_are_dna(self):
        """All FP sequences should contain only valid DNA characters."""
        valid_bases = set("ATCG")
        for name in list_fps():
            seq = get_fp_sequence(name)
            invalid = set(seq.upper()) - valid_bases
            assert not invalid, f"{name} contains invalid characters: {invalid}"


class TestInsertionSites:
    """Test insertion site coordinate lookups."""

    def test_mhb_default(self):
        """MHB_default should return chr4:29480218."""
        site = get_insertion_site("MHB_default")
        assert isinstance(site, InsertionSite)
        assert site.chromosome == "4"
        assert site.position == 29480218
        assert site.tss_location == ("4", 29480218)

    def test_piglet14a(self):
        """pIGLET14a should return chr14:32826253."""
        site = get_insertion_site("pIGLET14a")
        assert site.chromosome == "14"
        assert site.position == 32826253
        assert site.tss_location == ("14", 32826253)

    def test_piglet24b(self):
        """pIGLET24b should return chr24:26386749."""
        site = get_insertion_site("pIGLET24b")
        assert site.chromosome == "24"
        assert site.position == 26386749

    def test_mammalian_safe_harbors(self):
        """Mammalian safe-harbor sites should expose species/assembly metadata."""
        human = get_insertion_site("AAVS1_human")
        assert human.species == "human"
        assert human.assembly == "hg38"
        mouse_mm10 = get_insertion_site("Rosa26_mouse")
        assert mouse_mm10.species == "mouse"
        assert mouse_mm10.assembly == "mm10"
        mouse_grcm39 = get_insertion_site("Rosa26_mouse_GRCm39")
        assert mouse_grcm39.species == "mouse"
        assert mouse_grcm39.assembly == "GRCm39"
        # Sequence-anchored to the Zambrowicz mm10 point, not the GENCODE M31
        # transcript TSS (113053325) this used to pin -- that proxy sat 336 bp
        # from the canonical site. test_both_rosa26_entries_describe_the_same_locus
        # checks the real invariant; this literal is just the pin.
        assert mouse_grcm39.position == 113052989

    def test_unknown_site_raises(self):
        """Unknown insertion site should raise KeyError."""
        with pytest.raises(KeyError, match="Unknown insertion site"):
            get_insertion_site("nonexistent_site")


class TestBuildConstruct:
    """Test construct assembly."""

    def test_default_construct(self):
        """Default construct should use mNeonGreen at pIGLET14a (updated 2026-07-03)."""
        construct = build_construct()
        assert isinstance(construct, Construct)
        assert construct.fp.name == "mNeonGreen"
        assert construct.insertion_site.name == "pIGLET14a"
        assert construct.utr is None  # build_construct()'s own default is include_utr=False
        assert construct.cargo_sequence == get_fp_sequence("mNeonGreen")
        assert construct.tss_location == ("14", 32826253)

    def test_construct_with_utr(self):
        """Construct with UTR should concatenate FP + SV40 polyA."""
        construct = build_construct(fp_name="EBFP", include_utr=True)
        cargo = construct.cargo_sequence
        # Should be longer than EBFP alone
        assert len(cargo) > len(HARDCODED_EBFP)
        # Should start with EBFP
        assert cargo.startswith(HARDCODED_EBFP)
        # UTR portion should be 135bp (SV40 polyA from lab reference)
        utr_len = len(cargo) - len(HARDCODED_EBFP)
        assert utr_len == 135

    def test_construct_without_utr(self):
        """Construct without UTR should have cargo == FP sequence only."""
        construct = build_construct(fp_name="eGFP", include_utr=False)
        assert construct.cargo_sequence == get_fp_sequence("eGFP")

    def test_construct_with_piglet_site(self):
        """Construct at pIGLET site should have correct coordinates."""
        construct = build_construct(
            fp_name="mCherry",
            insertion_site="pIGLET14a",
        )
        assert construct.tss_location == ("14", 32826253)
        assert construct.fp.name == "mCherry"

    def test_construct_immutable(self):
        """Construct dataclass should be frozen."""
        construct = build_construct()
        with pytest.raises(AttributeError):
            construct.fp = None


class TestListFunctions:
    """Test registry listing functions."""

    def test_list_fps_count(self):
        """Should list all 11 fluorescent proteins."""
        fps = list_fps()
        assert len(fps) == 11

    def test_list_fps_contains_expected(self):
        """Should contain all expected FPs."""
        fps = list_fps()
        expected = {
            "EBFP", "GFP", "eGFP", "sfGFP", "mStayGold",
            "mNeonGreen", "mCherry", "mKate2", "mScarlet3",
            "tdTomato", "iRFP670",
        }
        assert set(fps) == expected

    def test_list_insertion_sites(self):
        """Should list zebrafish and mammalian insertion sites."""
        sites = list_insertion_sites()
        expected = {
            "MHB_default",
            "pIGLET14a",
            "pIGLET24b",
            "AAVS1_human",
            "Rosa26_mouse",
            "Rosa26_mouse_GRCm39",
        }
        assert set(sites) == expected


class TestConstructRegistry:
    """Test ConstructRegistry class directly."""

    def test_explicit_config_path(self):
        """Registry should work with explicit config path."""
        config_path = (
            Path(__file__).resolve().parent.parent.parent
            / "configs" / "constructs.yaml"
        )
        registry = ConstructRegistry(config_path=config_path)
        fp = registry.get_fp("EBFP")
        assert fp.sequence == HARDCODED_EBFP

    def test_get_utr(self):
        """Should retrieve SV40 polyA UTR."""
        registry = ConstructRegistry()
        utr = registry.get_utr("SV40_polyA")
        assert utr.name == "SV40_polyA"
        assert len(utr.sequence) == 135
        assert utr.sequence.startswith("AACTTGTTTATTGCAGC")

    def test_default_fp_name(self):
        """Default FP should be mNeonGreen per config (updated 2026-07-03)."""
        registry = ConstructRegistry()
        assert registry.get_default_fp_name() == "mNeonGreen"

    def test_default_insertion_site_name(self):
        """Default insertion site should be pIGLET14a per config (updated 2026-07-03)."""
        registry = ConstructRegistry()
        assert registry.get_default_insertion_site_name() == "pIGLET14a"


def test_both_rosa26_entries_describe_the_same_locus():
    """The mm10 and GRCm39 Rosa26 sites must be the SAME place, base for base.

    They are two coordinate systems for one locus, so the flanking sequence
    pulled from each build at its own coordinate must be identical. Nothing
    structurally enforces that -- the two numbers are independent literals in
    configs/constructs.yaml -- and they did drift: the GRCm39 entry was a GENCODE
    transcript-TSS proxy sitting 336 bp from the canonical Zambrowicz et al. 1997
    point. That is invisible inside a 524 kb Borzoi window and wrong for a
    cloning cut-site.

    Compares real sequence rather than arithmetic on the coordinates: an
    inter-build offset is not constant along a chromosome, so "the difference is
    23,039" is not a check, it is an assumption.
    """
    import pytest
    from agenticcre import paths
    from agenticcre.construct.registry import get_insertion_site

    pytest.importorskip("pyfaidx")
    from pyfaidx import Fasta

    mm10_path = paths.resolve("mouse_mm10_fasta")
    g39_path = paths.resolve("mouse_grcm39_fasta")
    if not mm10_path or not g39_path:
        pytest.skip("both mouse builds required")

    mm10_site = get_insertion_site("Rosa26_mouse")
    g39_site = get_insertion_site("Rosa26_mouse_GRCm39")
    assert mm10_site.assembly == "mm10"
    assert g39_site.assembly == "GRCm39"

    def window(path, chrom, centre, half):
        fa = Fasta(str(path), rebuild=False)
        key = chrom if chrom in fa else f"chr{chrom}"
        if key not in fa:
            key = chrom.replace("chr", "")
        return str(fa[key][centre - half - 1 : centre + half]).upper()

    for half in (100, 5_000):
        a = window(mm10_path, f"chr{mm10_site.chromosome}", mm10_site.position, half)
        b = window(g39_path, f"chr{g39_site.chromosome}", g39_site.position, half)
        assert len(a) == len(b)
        identity = sum(x == y for x, y in zip(a, b)) / len(a)
        assert identity == 1.0, (
            f"Rosa26 mm10 and GRCm39 entries disagree at ±{half} bp "
            f"(identity {identity:.3%}); they are supposed to be one locus. "
            "A partial-but-high identity means a small offset; ~25% means the "
            "windows are frame-shifted past each other entirely."
        )


def test_aavs1_human_position_is_grch38_inside_ppp1r12c_intron_1():
    """AAVS1_human must carry a GRCh38 coordinate, not the GRCh37 one.

    The entry shipped chr19:55,627,143 under an ``hg38`` label with a 2010
    citation. 55,627,143 is the GRCh37 position; on GRCh38 it lands 511 kb away
    in a zinc-finger cluster and no gene overlaps it at all. Nothing caught that,
    because a wrong-but-valid coordinate still returns 524,288 bp of sequence --
    ``build_borzoi_context`` only checks the window against chromosome bounds, so
    every human Borzoi prediction scored the wrong locus and labelled it AAVS1.

    Two assertions, because neither is enough alone. Intron 1 of PPP1R12C is
    4,427 bp wide, so the interval check catches a wrong locus but accepts a
    drift of kilobases inside the intron. That is the same blind spot
    ``test_both_rosa26_entries_describe_the_same_locus`` above was written for,
    where its docstring records a GRCm39 entry sitting 336 bp off its canonical
    point. The second assertion pins the position against the AAVS1-T2
    protospacer, the sequence feature that defines where this site is targeted,
    to 100 bp. That fails on a kilobase of drift and survives a refinement of
    the insertion point relative to the protospacer.

    Every coordinate in this test is 1-based inclusive, the GTF and Ensembl
    convention.

    Both fixtures were measured against
    ``/hpc/reference/sequencing_alignment/alignment_references/``
    ``GRCH38.gencode.v47.primary_assembly_Cellranger_20250321``. They are
    literals here so the test does not need the genome on disk.
    """
    from agenticcre.construct.registry import get_insertion_site

    # genes/genes.gtf.gz, ENST00000263433.8 (PPP1R12C, MANE Select, minus
    # strand -- so exon 1 carries the HIGHER coordinates).
    EXON_1 = (55_117_223, 55_117_637)
    EXON_2 = (55_112_665, 55_112_795)
    # fasta/genome.fa: the AAVS1-T2 sgRNA protospacer GGGGCCACTAGGGACAGGAT has
    # exactly one chr19 match, on the minus strand, spanning these two bases.
    PROTOSPACER = (55_115_752, 55_115_771)
    ANCHOR_TOLERANCE_BP = 100
    GRCH37_POSITION = 55_627_143

    intron_1_start = EXON_2[1] + 1  # 55,112,796
    intron_1_end = EXON_1[0] - 1  # 55,117,222
    assert intron_1_start < intron_1_end, "fixture is inverted"

    site = get_insertion_site("AAVS1_human")
    assert site.species == "human"
    assert site.assembly == "hg38"
    assert site.chromosome == "19"

    assert site.position != GRCH37_POSITION, (
        f"AAVS1_human still carries the GRCh37 coordinate {GRCH37_POSITION:,} "
        "under an hg38 label."
    )
    assert intron_1_start <= site.position <= intron_1_end, (
        f"AAVS1_human position {site.position:,} is outside PPP1R12C intron 1 "
        f"({intron_1_start:,}-{intron_1_end:,}) on GRCh38. The AAVS1 site is "
        "defined by being in that intron; a coordinate outside it is a "
        "different locus."
    )

    offset = site.position - PROTOSPACER[0]
    assert abs(offset) <= ANCHOR_TOLERANCE_BP, (
        f"AAVS1_human position {site.position:,} sits {offset:+,} bp from the "
        f"AAVS1-T2 protospacer start {PROTOSPACER[0]:,}, outside the "
        f"{ANCHOR_TOLERANCE_BP} bp tolerance. The intron-1 check above spans "
        f"{intron_1_end - intron_1_start + 1:,} bp and passes this position; "
        "the site is the cut point, not an arbitrary base in the intron."
    )
