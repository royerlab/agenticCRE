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
        {"fasta": None, "gtf": None, "assembly": "mm10"},
    )

    paths = _get_genome_paths("mouse")
    assert paths["fasta"] is None
    assert paths["gtf"] is None
    assert paths["assembly"] == "mm10"


@pytest.mark.parametrize(
    "species, assembly, artifact",
    [
        ("human", "GRCh38", "human_grch38_fasta"),
        ("mouse", "mm10", "mouse_mm10_fasta"),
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
    # Mouse defaults to mm10 -- Borzoi's training build, the Rosa26 site, and
    # Borzoi's own track annotations. NCBI's GRCm39 intervals are handled by
    # passing assembly= explicitly, which is REQUIRED for mouse.
    if species == "mouse":
        assert "grcm39" not in paths["fasta"].lower()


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
    """Output must name the build; a caller should never have to deduce it.

    Live evidence for why: a run described its extracted bases as "Real mm10
    sequence" when they were GRCm39-derived, because nothing in the payload said
    otherwise and the surrounding context implied mm10.
    """
    from agenticcre import paths as manifest_paths
    from agenticcre.sdk.tools.promoter_tools import extract_genomic_sequences

    # BOTH builds, because the loop below asks for both. Guarding only on the
    # default would leave this raising FileNotFoundError wherever a single build
    # is staged -- requesting an unstaged assembly is fail-closed by design, so a
    # test must check availability itself rather than discover it via the raise.
    if not (manifest_paths.resolve("mouse_mm10_fasta")
            and manifest_paths.resolve("mouse_grcm39_fasta")):
        pytest.skip("both mouse builds required")

    regions = [{"chrom": "chr1", "start": 135682711, "end": 135684242}]
    for want in ("mm10", "GRCm39"):
        res = extract_genomic_sequences(regions, species="mouse", assembly=want)
        assert res["assembly"] == want, "output must state the build it actually read"

    # Single-build species stay ergonomic: nothing to disambiguate, so omitting
    # assembly= is fine and the payload still names the build.
    human = _get_genome_paths("human")
    if human.get("fasta"):
        res = extract_genomic_sequences(
            [{"chrom": "chr19", "start": 55627143, "end": 55627343}], species="human"
        )
        assert res["assembly"] == human["assembly"]


def test_mouse_default_differs_from_ncbi_and_that_is_guarded() -> None:
    """Mouse deliberately runs two builds, so the mismatch must be MADE SAFE.

    The default is mm10 (Borzoi's training build, the Rosa26 site, Borzoi track
    annotations). NCBI's mouse annotation is GRCm39 and cannot be otherwise, so
    mammalian_known_cres hands back intervals on a DIFFERENT build from the
    default. That is tolerable only because extract_genomic_sequences refuses to
    guess: with two builds staged, assembly= is required.

    Human has one staged build, so omitting assembly= there is unambiguous and
    must keep working -- a guard that fired everywhere would just be friction.
    """
    from agenticcre.annotations.gene_coords import ASSEMBLY_BY_SPECIES
    from agenticcre.sdk.tools.promoter_tools import extract_genomic_sequences

    mouse = _get_genome_paths("mouse")
    if not mouse.get("fasta"):
        pytest.skip("mouse reference not available on this filesystem")

    assert mouse["assembly"].lower() == "mm10"
    assert ASSEMBLY_BY_SPECIES["mouse"] == "GRCm39"

    regions = [{"chrom": "chr1", "start": 135682711, "end": 135684242}]
    with pytest.raises(ValueError, match="assembly= is required"):
        extract_genomic_sequences(regions, species="mouse")

    human = _get_genome_paths("human")
    if human.get("fasta"):
        res = extract_genomic_sequences(
            [{"chrom": "chr19", "start": 55627143, "end": 55627343}], species="human"
        )
        assert res["n_found"] == 1
        assert res["assembly"] == human["assembly"]
