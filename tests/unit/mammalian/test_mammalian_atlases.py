"""Unit tests for mammalian Census atlas helpers."""

from __future__ import annotations

import pandas as pd
import pytest


def test_organism_translation_aliases() -> None:
    from agenticcre.data.mammalian_atlases import (
        normalise_mammalian_organism,
        to_census_api_organism,
        to_census_organism,
        to_grelu_organism,
    )

    assert normalise_mammalian_organism("Homo sapiens") == "human"
    assert normalise_mammalian_organism("mus_musculus") == "mouse"
    assert to_census_organism("human") == "homo_sapiens"
    assert to_census_organism("mouse") == "mus_musculus"
    assert to_census_api_organism("human") == "Homo sapiens"
    assert to_grelu_organism("homo_sapiens") == "human"


def test_organism_translation_rejects_zebrafish() -> None:
    from agenticcre.data.mammalian_atlases import normalise_mammalian_organism

    with pytest.raises(ValueError, match="human.*mouse"):
        normalise_mammalian_organism("zebrafish")


def test_resolve_celltype_uses_census_browse_and_normalises(monkeypatch: pytest.MonkeyPatch) -> None:
    from agenticcre.data import mammalian_atlases

    calls = []

    def fake_census_browse(**kwargs):
        calls.append(kwargs)
        return {
            "mode": "tissues_for_celltype",
            "organism": "human",
            "cell_type": "cardiomyocyte",
            "n_cells": 1000,
            "dominant_tissue": "heart",
            "dominant_fraction": 0.83,
            "top_tissues": [{"tissue": "heart", "n_cells": 830}],
            "guidance": "safe to proceed",
            "census_version": "2025-11-08",
        }

    monkeypatch.setattr(mammalian_atlases, "census_browse", fake_census_browse)

    result = mammalian_atlases.resolve_celltype(
        "cardiomyocyte", "homo_sapiens", census_version="2025-11-08"
    )

    assert result["resolved"] is True
    assert result["organism"] == "human"
    assert result["grelu_organism"] == "human"
    assert result["census_organism"] == "homo_sapiens"
    assert result["resolved_celltype"] == "cardiomyocyte"
    assert result["tissue"] == "heart"
    assert result["dominant_fraction"] == 0.83
    assert calls == [
        {
            "organism": "human",
            "tissue": None,
            "cell_type": "cardiomyocyte",
            "top_n": 10,
            "use_tissue_general": True,
            "census_version": "2025-11-08",
        }
    ]


def test_resolve_celltype_with_tissue_requires_joint_plausibility(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from agenticcre.data import mammalian_atlases

    monkeypatch.setattr(
        mammalian_atlases,
        "census_browse",
        lambda **kwargs: {
            "mode": "joint",
            "n_cells": 2,
            "biologically_plausible": False,
            "guidance": "rare combination",
        },
    )

    result = mammalian_atlases.resolve_celltype("hepatocyte", "human", tissue="lung")

    assert result["resolved"] is False
    assert result["resolved_celltype"] is None
    assert result["tissue"] == "lung"
    assert "rare" in result["guidance"]


def test_tissue_to_celltypes_returns_ranked_celltypes(monkeypatch: pytest.MonkeyPatch) -> None:
    from agenticcre.data import mammalian_atlases

    calls = []

    def fake_census_browse(**kwargs):
        calls.append(kwargs)
        return {
            "mode": "celltypes_in_tissue",
            "n_cells_in_tissue": 280,
            "n_distinct_celltypes": 3,
            "top_celltypes": [
                {"cell_type": "cardiomyocyte", "n_cells": 120},
                {"cell_type": "fibroblast", "n_cells": 90},
            ],
            "guidance": "ask which one",
            "census_version": "2025-11-08",
        }

    monkeypatch.setattr(mammalian_atlases, "census_browse", fake_census_browse)

    result = mammalian_atlases.tissue_to_celltypes(
        "heart", "mouse", contains="cardio", top_n=5
    )

    assert result["organism"] == "mouse"
    assert result["census_organism"] == "mus_musculus"
    assert result["celltypes"][0] == {"cell_type": "cardiomyocyte", "n_cells": 120}
    assert result["n_cells_in_tissue"] == 280
    assert calls[0]["organism"] == "mouse"
    assert calls[0]["tissue"] == "heart"
    assert calls[0]["contains"] == "cardio"
    assert calls[0]["top_n"] == 5


def test_list_tissues_uses_patchable_tissue_counts(monkeypatch: pytest.MonkeyPatch) -> None:
    from agenticcre.data import mammalian_atlases

    calls = []

    def fake_load_tissue_counts(organism, *, use_tissue_general, census_version):
        calls.append(
            {
                "organism": organism,
                "use_tissue_general": use_tissue_general,
                "census_version": census_version,
            }
        )
        return pd.Series({"heart": 1000, "brain": 900, "blood": 500})

    monkeypatch.setattr(mammalian_atlases, "_load_tissue_counts", fake_load_tissue_counts)

    result = mammalian_atlases.list_tissues(
        "human", contains="br", top_n=2, census_version="2025-11-08"
    )

    assert result["operation"] == "list_tissues"
    assert result["organism"] == "human"
    assert result["census_organism"] == "homo_sapiens"
    assert result["n_distinct_tissues"] == 3
    assert result["tissues"] == [{"tissue": "brain", "n_cells": 900}]
    assert calls == [
        {
            "organism": "human",
            "use_tissue_general": True,
            "census_version": "2025-11-08",
        }
    ]


def test_error_from_census_browse_is_normalised(monkeypatch: pytest.MonkeyPatch) -> None:
    from agenticcre.data import mammalian_atlases

    monkeypatch.setattr(
        mammalian_atlases,
        "census_browse",
        lambda **kwargs: {"error": "Invalid input", "details": "bad organism"},
    )

    result = mammalian_atlases.resolve_celltype("foo", "human")

    assert result["resolved"] is False
    assert result["operation"] == "resolve_celltype"
    assert result["error"] == "bad organism"
