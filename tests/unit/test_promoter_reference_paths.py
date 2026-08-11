"""Tests for species reference path resolution in promoter tools."""

from __future__ import annotations

from pathlib import Path

import pytest

from agenticcre.sdk.tools import promoter_tools
from agenticcre.sdk.tools.promoter_tools import _get_genome_paths, extract_promoters, get_tss_coordinates


def test_no_lab_path_is_hardcoded_in_source() -> None:
    """The PR #200 invariant: no personal/absolute lab path baked into the module.

    This previously asserted that mouse fasta/gtf resolve to None with env unset.
    That was a *proxy* for the invariant, and it became wrong once the module
    gained a data-manifest fallback: the manifest is the sanctioned single place
    lab paths live (data_manifest.yaml documents legacy_default as "the lab/HPC
    path, kept as last-resort fallback so HPC keeps working"), it is data rather
    than code, and env vars still take precedence over it.

    Asserting "is None" also actively blocked a real capability -- a live mouse
    agent run got "mouse reference genome not configured" while the GRCm39 FASTA
    sat resolvable one layer down. So this now asserts the invariant directly.
    """
    source = Path(promoter_tools.__file__).read_text()
    assert "/hpc" not in source, "a lab-specific absolute path is hardcoded in the module"


def test_reference_resolves_to_none_when_manifest_cannot_find_it(monkeypatch) -> None:
    """Off the lab filesystem, resolution must still yield None rather than a stale path.

    agenticcre.paths.resolve only returns paths that EXIST, so on a machine
    without the HPC reference the manifest fallback contributes nothing. This
    pins that behaviour instead of trusting it.
    """
    for var in (
        "AGENTICCRE_MOUSE_FASTA", "AGENTICCRE_GRCM39_FASTA", "AGENTICCRE_MM10_FASTA",
        "AGENTICCRE_MOUSE_GTF", "AGENTICCRE_GRCM39_GTF", "AGENTICCRE_MM10_GTF",
    ):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setitem(
        promoter_tools.DEFAULT_GENOME_PATHS,
        "mouse",
        {"fasta": None, "gtf": None, "assembly": "GRCm39"},
    )

    paths = _get_genome_paths("mouse")
    assert paths["fasta"] is None
    assert paths["gtf"] is None
    assert paths["assembly"] == "GRCm39"


@pytest.mark.parametrize(
    "species, assembly, artifact",
    [
        ("human", "GRCh38", "human_grch38_fasta"),
        ("mouse", "GRCm39", "mouse_grcm39_fasta"),
    ],
)
def test_mammalian_references_resolve_from_the_manifest(species, assembly, artifact) -> None:
    """If the manifest can resolve the genome, promoter_tools must surface it.

    Regression guard for the seam a live mouse run hit: zebrafish resolved through
    a path helper while human/mouse read raw environment variables only, so
    extract_promoters reported "not configured" for mammals on a stock checkout.

    The precondition is checked against the manifest DIRECTLY rather than against
    the value under test. Guarding on ``_get_genome_paths(...)["fasta"]`` instead
    would make the test vacuously pass the moment the wiring broke -- which is
    precisely the regression it exists to catch.
    """
    from agenticcre import paths as manifest_paths

    resolved = manifest_paths.resolve(artifact)
    if not resolved:
        pytest.skip(f"{artifact} not available on this filesystem")

    paths = _get_genome_paths(species)
    assert paths["fasta"], (
        f"manifest resolves {artifact} to {resolved} but promoter_tools reported "
        "the genome as not configured"
    )
    assert Path(paths["fasta"]).exists()
    assert paths["assembly"] == assembly
    # Mouse ANNOTATION space is GRCm39, matching NCBI (the source of every
    # known-CRE coordinate the agent receives). Design/flank space is separately
    # mm10 via borzoi_context.py, which is fine because the element is an insert
    # -- but an mm10 file surfacing HERE would mean reading NCBI's GRCm39
    # intervals out of an mm10 FASTA, which returns ~25%-identical DNA.
    if species == "mouse":
        assert "mm10" not in paths["fasta"].lower()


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
    if (
        not paths.get("fasta")
        or not paths.get("gtf")
        or not Path(paths["fasta"]).exists()
        or not Path(paths["gtf"]).exists()
    ):
        return

    tss = get_tss_coordinates(["Mnx1", "Olig2", "Sox10", "Gt(ROSA)26Sor"], species="mouse")
    assert tss["found"] == 4
    res = extract_promoters(["Mnx1", "Olig2", "Sox10"], species="mouse", upstream=100, downstream=100)
    assert res["n_found"] == 3
    assert res["n_missing"] == 0
    assert all(len(p["sequence"]) == 200 for p in res["promoters"])
    assert all(set(p["sequence"]) <= set("ACGTN") for p in res["promoters"])


def test_mouse_fasta_and_gtf_come_from_the_same_build() -> None:
    """A GRCm39 GTF beside an mm10 FASTA silently mis-locates every TSS.

    The two are resolved independently, so nothing structurally prevents them
    diverging. It matters a lot: Tnnt2's TSS is chr1:135,849,450 on mm10 and
    chr1:135,777,188 on GRCm39 -- 72 kb apart. A live mouse run quoted a GRCm39
    promoter coordinate next to mm10 RefSeq elements in the same report, which
    is fine for the spliced sequence but wrong for anyone pasting the coordinate
    into a browser.
    """
    paths = _get_genome_paths("mouse")
    if not paths.get("fasta") or not paths.get("gtf"):
        pytest.skip("mouse reference not available on this filesystem")

    assembly = paths["assembly"].lower()
    other = "grcm39" if assembly == "mm10" else "mm10"
    for key in ("fasta", "gtf"):
        assert other not in str(paths[key]).lower(), (
            f"{key} resolves to a {other} file while the declared assembly is "
            f"{paths['assembly']}; TSS coordinates would be off by tens of kb"
        )


def test_assembly_selects_the_build_in_both_directions() -> None:
    """assembly= must SELECT the FASTA, not merely assert against the default.

    The failure is symmetric and only one half was ever guarded. Mouse annotation
    space is GRCm39 (NCBI), but the Rosa26 site and Borzoi's track annotations are
    mm10 -- so a caller holding an mm10 coordinate, which is the build actually in
    play for design, was silently served GRCm39 bases at ~25% identity. That is
    the run3 failure facing the other way.

    Ground truth on chr1:135,682,711-135,684,242: the two builds are 24.7%
    identical at the same coordinates, and the intended element sits +72,262 bp
    away on mm10 at 100%.
    """
    from agenticcre.sdk.tools.promoter_tools import extract_genomic_sequences
    from agenticcre import paths as manifest_paths
    from pyfaidx import Fasta

    g39 = manifest_paths.resolve("mouse_grcm39_fasta")
    mm10 = manifest_paths.resolve("mouse_mm10_fasta")
    if not g39 or not mm10:
        pytest.skip("both mouse builds required")

    regions = [{"chrom": "chr1", "start": 135682711, "end": 135684242}]
    truth = {}
    for name, path in (("GRCm39", g39), ("mm10", mm10)):
        fa = Fasta(str(path), rebuild=False)
        key = "chr1" if "chr1" in fa else "1"
        truth[name] = str(fa[key][135682710:135684242]).upper()

    def identity(a, b):
        return sum(x == y for x, y in zip(a, b)) / min(len(a), len(b))

    # The fixture is only meaningful if the builds actually differ here.
    assert identity(truth["GRCm39"], truth["mm10"]) < 0.5

    for want in ("GRCm39", "mm10"):
        res = extract_genomic_sequences(regions, species="mouse", assembly=want)
        seq = res["sequences"][0]["sequence"].upper()
        assert res["assembly"] == want
        assert identity(seq, truth[want]) == 1.0, (
            f"assembly={want} returned bases matching the OTHER build"
        )


def test_unknown_or_unstaged_assembly_refuses_rather_than_substituting() -> None:
    """An unhonourable request must raise, never fall back to the default build."""
    from agenticcre.sdk.tools.promoter_tools import extract_genomic_sequences

    paths = _get_genome_paths("mouse")
    if not paths.get("fasta"):
        pytest.skip("mouse reference not available on this filesystem")

    regions = [{"chrom": "chr1", "start": 135682711, "end": 135684242}]
    with pytest.raises(ValueError, match="Unknown assembly"):
        extract_genomic_sequences(regions, species="mouse", assembly="hg38")


def test_extraction_always_states_the_assembly_it_used() -> None:
    """Output must name the build; a caller should never have to deduce it."""
    from agenticcre.sdk.tools.promoter_tools import extract_genomic_sequences

    paths = _get_genome_paths("mouse")
    if not paths.get("fasta"):
        pytest.skip("mouse reference not available on this filesystem")

    res = extract_genomic_sequences(
        [{"chrom": "chr1", "start": 135682711, "end": 135684242}], species="mouse"
    )
    assert res["assembly"] == paths["assembly"]
    # Omitting assembly= is allowed but must say so, not pass silently.
    assert res.get("assembly_warning")


def test_annotation_space_matches_the_ncbi_build() -> None:
    """Promoter/TSS extraction must sit on the same build NCBI hands us.

    mammalian_known_cres returns NCBI coordinates and cannot do otherwise --
    NCBI's mouse annotation IS GRCm39 (NC_000067.7). If promoter extraction
    drifts to another build, every known-CRE interval the agent looks up becomes
    unreadable by the tool it would naturally feed them to.
    """
    from agenticcre.annotations.gene_coords import ASSEMBLY_BY_SPECIES

    for species in ("human", "mouse"):
        paths = _get_genome_paths(species)
        if not paths.get("fasta"):
            continue
        ncbi = ASSEMBLY_BY_SPECIES[species]
        local = paths["assembly"]
        # hg38 and GRCh38 are the same build under two names.
        equivalent = {("hg38", "GRCh38"), ("GRCh38", "hg38")}
        assert local == ncbi or (local, ncbi) in equivalent, (
            f"{species} annotation space is {local} but NCBI returns {ncbi}; "
            "known-CRE coordinates would be on a different build from the FASTA"
        )
