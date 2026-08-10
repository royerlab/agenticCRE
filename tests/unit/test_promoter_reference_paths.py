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
    # Mouse is mm10 throughout, matching Borzoi's training build and the default
    # Rosa26 insertion site. A GRCm39 file surfacing here would put promoter
    # coordinates on a different build from the flanks they get spliced into.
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
