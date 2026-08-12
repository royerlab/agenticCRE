"""Tests for the public known-CRE dispatcher."""

from __future__ import annotations

import pandas as pd
import pytest


def test_fetch_known_cres_combines_requested_sources(monkeypatch: pytest.MonkeyPatch) -> None:
    from agenticcre import annotations
    from agenticcre.annotations import encode_screen, ncbi_rfe

    encode_df = pd.DataFrame(
        [
            {
                "source": "encode_screen",
                "cre_id": "EH38E1",
                "chrom": "chr1",
                "start": 10,
                "end": 20,
                "biotype": "PLS",
                "evidence": "DHS",
            }
        ]
    )
    ncbi_df = pd.DataFrame(
        [
            {
                "source": "ncbi_rfe",
                "cre_id": "RFE1",
                "chrom": "chr1",
                "start": 30,
                "end": 40,
                "biotype": "enhancer",
                "evidence": "RefSeq",
            }
        ]
    )

    monkeypatch.setattr(encode_screen, "fetch_encode_screen_cres", lambda **kwargs: encode_df)
    monkeypatch.setattr(ncbi_rfe, "fetch_ncbi_rfe_cres", lambda **kwargs: ncbi_df)

    df = annotations.fetch_known_cres("SOX2", "homo_sapiens")

    assert list(df["source"]) == ["encode_screen", "ncbi_rfe"]
    assert list(df.columns) == annotations.KNOWN_CRE_ANNOTATED_COLUMNS


def test_fetch_known_cres_rejects_non_mammalian_species() -> None:
    from agenticcre.annotations import fetch_known_cres

    with pytest.raises(ValueError, match="species"):
        fetch_known_cres("sox2", "zebrafish", sources=[])
