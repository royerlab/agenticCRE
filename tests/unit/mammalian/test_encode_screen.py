"""Unit tests for ENCODE SCREEN annotation lookup."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from agenticcre.annotations.gene_coords import GeneWindow

FIXTURES = Path(__file__).parents[2] / "fixtures" / "mammalian"


def _window() -> GeneWindow:
    return GeneWindow(
        gene_symbol="SOX2",
        species="human",
        gene_id="6657",
        chrom="chr3",
        tss=181711924,
        start=181611924,
        end=181811924,
        strand="+",
        accession="NC_000003.12",
        assembly="GRCh38",
    )


class FakeResponse:
    def __init__(self, payload: Any, status_error: Exception | None = None):
        self.payload = payload
        self.status_error = status_error

    def raise_for_status(self) -> None:
        if self.status_error is not None:
            raise self.status_error

    def json(self) -> Any:
        return self.payload


def _fixture_json() -> Any:
    with (FIXTURES / "encode_screen_sox2.json").open() as f:
        return json.load(f)


def test_fetch_encode_screen_cres_posts_window_and_normalises(monkeypatch: pytest.MonkeyPatch) -> None:
    from agenticcre.annotations import encode_screen

    calls: list[dict[str, Any]] = []

    def fake_post(url: str, json: dict[str, Any], timeout: int):  # noqa: A002 - requests API
        calls.append({"url": url, "json": json, "timeout": timeout})
        return FakeResponse(_fixture_json())

    monkeypatch.setattr(encode_screen, "resolve_gene_window", lambda *args, **kwargs: _window())
    monkeypatch.setattr("requests.post", fake_post)

    df = encode_screen.fetch_encode_screen_cres(
        "SOX2", "human", window_kb=100, use_cache=False, timeout=7
    )

    assert len(df) == 2
    assert list(df.columns) == encode_screen.KNOWN_CRE_COLUMNS
    assert set(df["source"]) == {"encode_screen"}
    assert df.loc[0, "cre_id"] == "EH38E1234567"
    assert df.loc[1, "biotype"] == "dELS"
    assert "h3k27ac=strong" in df.loc[1, "evidence"]
    assert calls[0]["url"] == encode_screen.SCREEN_PRIMARY_URL
    assert calls[0]["json"]["region"] == "chr3:181611924-181811924"
    assert calls[0]["json"]["start"] == 181611923
    assert calls[0]["json"]["end"] == 181811924
    assert calls[0]["json"]["genome"] == "hg38"
    assert calls[0]["timeout"] == 7


def test_fetch_encode_screen_cres_falls_back_on_primary_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from agenticcre.annotations import encode_screen

    responses = [FakeResponse({}, RuntimeError("primary down")), FakeResponse(_fixture_json())]
    urls: list[str] = []

    def fake_post(url: str, json: dict[str, Any], timeout: int):  # noqa: A002
        urls.append(url)
        return responses.pop(0)

    monkeypatch.setattr(encode_screen, "resolve_gene_window", lambda *args, **kwargs: _window())
    monkeypatch.setattr("requests.post", fake_post)

    df = encode_screen.fetch_encode_screen_cres("SOX2", "human", use_cache=False)

    assert len(df) == 2
    assert urls == [encode_screen.SCREEN_PRIMARY_URL, encode_screen.SCREEN_FALLBACK_URL]


def test_fetch_encode_screen_cres_uses_tmpdir_cache(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    from agenticcre.annotations import encode_screen

    call_count = 0

    def fake_post(url: str, json: dict[str, Any], timeout: int):  # noqa: A002
        nonlocal call_count
        call_count += 1
        return FakeResponse(_fixture_json())

    monkeypatch.setattr(encode_screen, "resolve_gene_window", lambda *args, **kwargs: _window())
    monkeypatch.setattr(encode_screen, "_cache_dir", lambda: tmp_path)
    monkeypatch.setattr("requests.post", fake_post)

    first = encode_screen.fetch_encode_screen_cres("SOX2", "human", use_cache=True)
    second = encode_screen.fetch_encode_screen_cres("SOX2", "human", use_cache=True)

    assert len(first) == len(second) == 2
    assert call_count == 1
    assert list(tmp_path.glob("screen_*.json"))


def test_screen_payload_never_mixes_two_builds():
    """assembly and genome in one payload must describe the SAME build.

    This used to hardcode genome="mm10" for mouse while window.assembly was
    GRCm39, so a single request declared two builds and carried GRCm39
    coordinates. SCREEN would have answered about a locus ~72 kb away and
    returned real cCREs, not an error. Latent only because SCREEN has been
    unreachable; this pins it regardless.
    """
    from agenticcre.annotations.encode_screen import (
        SCREEN_ASSEMBLY_BY_SPECIES,
        _build_payload,
    )
    from agenticcre.annotations.gene_coords import GeneWindow

    equivalent = {("GRCh38", "hg38"), ("hg38", "GRCh38")}
    for species, screen_build in SCREEN_ASSEMBLY_BY_SPECIES.items():
        window = GeneWindow(
            gene_symbol="X", species=species, gene_id="1", chrom="chr1",
            tss=1000, start=1, end=2000, strand="+",
            accession="NC_TEST", assembly=screen_build,
        )
        payload = _build_payload(window)
        a, g = payload["assembly"], payload["genome"]
        assert a == g or (a, g) in equivalent, (
            f"{species}: payload declares assembly={a!r} but genome={g!r}"
        )

    # And the mouse build SCREEN is asked for must be the one it actually serves.
    assert SCREEN_ASSEMBLY_BY_SPECIES["mouse"] == "mm10"


def test_screen_payload_follows_the_window_not_a_hardcoded_species_map():
    """Derived from window.assembly, so it cannot drift from the coordinates."""
    from agenticcre.annotations.encode_screen import _build_payload
    from agenticcre.annotations.gene_coords import GeneWindow

    window = GeneWindow(
        gene_symbol="X", species="mouse", gene_id="1", chrom="chr1",
        tss=1000, start=1, end=2000, strand="+",
        accession="NC_000067.7", assembly="GRCm39",
    )
    # A GRCm39 window must NOT silently claim mm10.
    assert _build_payload(window)["genome"] == "grcm39"


# --- The per-row build each client EMITS (issue #457) ------------------------
#
# Pinning the column's existence, or a hand-built frame, is not enough: a
# hardcoded ``"assembly": "GRCm39"`` inside ``_normalise_row`` would label every
# mm10 SCREEN row GRCm39 -- the original defect one layer down -- and leave the
# rest of the suite green. These tests drive the real client, so the row's label
# has to come from the window the client actually resolved.
def _mouse_window_echoing_the_request(asked: list[str | None]):
    """A resolver stub that answers on the build it was ASKED for.

    Mirrors ``resolve_gene_window``: an explicit ``assembly`` wins, and no
    assembly means NCBI's current build for that species. Tnnt2's mm10 TSS,
    NCBI's own coordinate.
    """
    from agenticcre.annotations.gene_coords import ASSEMBLY_BY_SPECIES

    def fake_resolve(gene_symbol, species, window_kb=100, assembly=None):
        asked.append(assembly)
        build = assembly or ASSEMBLY_BY_SPECIES[species]
        tss = 135_836_315 if build.strip().lower() in {"mm10", "grcm38"} else 135_763_933
        return GeneWindow(
            gene_symbol=gene_symbol,
            species=species,
            gene_id="21956",
            chrom="chr1",
            tss=tss,
            start=tss - window_kb * 1000,
            end=tss + window_kb * 1000,
            strand="+",
            accession="NC_000067.6" if build == "mm10" else "NC_000067.7",
            assembly=build,
        )

    return fake_resolve


def test_mouse_screen_rows_are_labelled_mm10(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every mouse SCREEN row must carry mm10, the build SCREEN serves.

    encode_screen.py resolves the mouse window on mm10
    (``SCREEN_ASSEMBLY_BY_SPECIES``), so a row that says anything else is
    mislabelled and sends the caller to the wrong FASTA.
    """
    from agenticcre.annotations import encode_screen

    asked: list[str | None] = []
    row = {
        "accession": "EM10E0000001",
        "chrom": "chr1",
        "start": 135_826_165,
        "end": 135_826_265,
        "group": "dELS",
        "h3k27ac": "strong",
    }

    monkeypatch.setattr(
        encode_screen, "resolve_gene_window", _mouse_window_echoing_the_request(asked)
    )
    monkeypatch.setattr(
        "requests.post", lambda url, json, timeout: FakeResponse([row])  # noqa: A002
    )

    df = encode_screen.fetch_encode_screen_cres("Tnnt2", "mouse", use_cache=False)

    assert asked == ["mm10"], "SCREEN client must ask for the build SCREEN serves"
    assert list(df["assembly"]) == ["mm10"]


def test_human_screen_rows_are_labelled_grch38(monkeypatch: pytest.MonkeyPatch) -> None:
    """Human has one build, and the row must still name it rather than nothing."""
    from agenticcre.annotations import encode_screen

    row = {"accession": "EH38E1234567", "chrom": "chr3", "start": 181_711_000, "end": 181_711_200}

    monkeypatch.setattr(encode_screen, "resolve_gene_window", lambda *a, **k: _window())
    monkeypatch.setattr(
        "requests.post", lambda url, json, timeout: FakeResponse([row])  # noqa: A002
    )

    df = encode_screen.fetch_encode_screen_cres("SOX2", "human", use_cache=False)

    assert list(df["assembly"]) == ["GRCh38"]
