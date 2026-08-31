"""Tests for arbitrary coordinate sequence extraction."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from agenticcre.sdk.tools.promoter_tools import extract_genomic_sequences, handle_promoter_tool_call


def _write_fasta(path: Path) -> None:
    seq = ("ACGT" * 1000)
    with path.open("w") as f:
        f.write(">chr1\n")
        for i in range(0, len(seq), 80):
            f.write(seq[i:i + 80] + "\n")


def test_extract_genomic_sequences_string_region(tmp_path: Path) -> None:
    pytest.importorskip("pyfaidx")
    import pyfaidx

    fasta = tmp_path / "genome.fa"
    _write_fasta(fasta)
    pyfaidx.Fasta(str(fasta))

    result = extract_genomic_sequences(
        ["chr1:1-12", "chr1:2-5(-)"],
        species="mouse",
        fasta_path=str(fasta),
    )

    assert result["n_found"] == 2
    assert result["n_failed"] == 0
    assert result["sequences"][0]["sequence"] == "ACGTACGTACGT"
    # chr1:2-5 is CGTA; reverse-complement is TACG
    assert result["sequences"][1]["sequence"] == "TACG"


def test_extract_genomic_sequences_dispatcher(tmp_path: Path) -> None:
    pytest.importorskip("pyfaidx")
    import pyfaidx

    fasta = tmp_path / "genome.fa"
    _write_fasta(fasta)
    pyfaidx.Fasta(str(fasta))

    result = handle_promoter_tool_call(
        "extract_genomic_sequences",
        {"regions": [{"chrom": "chr1", "start": 1, "end": 4}], "fasta_path": str(fasta)},
    )
    assert result["sequences"][0]["sequence"] == "ACGT"


@pytest.mark.asyncio
async def test_extract_genomic_sequences_mcp_wraps_result() -> None:
    from agenticcre.mcp.discovery_server import extract_genomic_sequences_mcp

    mock_result = {"sequences": [{"sequence": "ACGT"}], "n_found": 1}
    with patch(
        "agenticcre.mcp.discovery_server._get_promoter",
    ) as mock_get:
        mock_mod = mock_get.return_value
        mock_mod.extract_genomic_sequences.return_value = mock_result
        result = await extract_genomic_sequences_mcp.handler({"regions": ["chr1:1-4"]})

    parsed = json.loads(result["content"][0]["text"])
    assert parsed == mock_result


def test_mouse_reference_extracts_literature_interval_if_available() -> None:
    # The user-provided GRCm39 CellRanger reference should support real sequence
    # extraction for coordinate-anchored mouse candidates.
    # GRCm39 coordinate (inside the GRCm39 Rosa26 gene body). assembly= is
    # required for mouse because two builds can be staged and the same interval
    # on each is ~25% identical -- passing it selects the matching FASTA.
    #
    # The FileNotFoundError branch is not decoration. An unstaged build RAISES
    # rather than returning {"error": ...}, so the skip below never sees it, and
    # on CI -- where no mouse genome is staged -- that turned this graceful skip
    # into a hard failure. Fail-closed is right for callers and wrong as an
    # availability probe, so the probe is handled separately.
    try:
        result = extract_genomic_sequences(
            ["chr6:113043843-113044042"],
            species="mouse",
            assembly="GRCm39",
        )
    except FileNotFoundError as exc:
        pytest.skip(f"GRCm39 reference not staged on this machine: {exc}")
    if "error" in result:
        pytest.skip(result["error"])
    assert result["n_found"] == 1
    assert result["sequences"][0]["length"] == 200
    assert set(result["sequences"][0]["sequence"]) <= set("ACGTN")
