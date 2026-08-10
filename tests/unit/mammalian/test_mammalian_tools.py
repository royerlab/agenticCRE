"""Unit tests for mammalian SDK tool wrappers."""

from __future__ import annotations

import pandas as pd
import pytest


def test_mammalian_predict_dispatches_to_grelu(monkeypatch: pytest.MonkeyPatch) -> None:
    import agenticcre.sdk.tools.mammalian_tools as mt

    calls = []

    def fake_grelu_predict(**kwargs):
        calls.append(kwargs)
        return {"model": kwargs["model"], "organism": kwargs["organism"], "summary": {"mean": 1.0}}

    monkeypatch.setattr(mt, "grelu_predict", fake_grelu_predict)

    result = mt.mammalian_predict(
        "A" * 200,
        organism="homo_sapiens",
        model="grelu-mpra-gosai",
        celltypes=["K562"],
        aggregate_length="mean",
    )

    assert result["model"] == "mpra-gosai"
    assert result["organism"] == "human"
    assert calls == [
        {
            "sequence": "A" * 200,
            "organism": "human",
            "model": "mpra-gosai",
            "celltypes": ["K562"],
            "aggregate_length": "mean",
        }
    ]


def test_mammalian_predict_decima_requires_anchor_gene() -> None:
    """Decima scores a *gene's* expression, so a bare element is not enough.

    Passing a ~200 bp string with no anchor gene was bug (d): there was no way
    for a caller to say which locus the element belongs in.
    """
    import agenticcre.sdk.tools.mammalian_tools as mt

    with pytest.raises(ValueError, match="requires anchor_gene"):
        mt.mammalian_predict("A" * 200, organism="human", model="decima")


def test_mammalian_predict_decima_passes_context_to_loader(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The decima branch must forward the anchoring context, not a bare string.

    Runs from the default ``gReLu`` env: the loader bridges to
    ``gReLu-decima-hf`` rather than raising ``DecimaEnvUnavailable``.
    """
    import agenticcre.sdk.tools.mammalian_tools as mt

    captured = {}

    class FakeLoader:
        def __init__(self, **kwargs):
            captured["init"] = kwargs
            self.checkpoint_filename = "rep0.safetensors"

        def predict(self, sequence, **kwargs):
            captured["predict"] = {"sequence": sequence, **kwargs}
            return {"ok": True, "summary": {"n_tracks": 8856}}

    monkeypatch.setattr(mt, "MammalianDecimaLoader", FakeLoader)

    result = mt.mammalian_predict(
        "A" * 200,
        organism="human",
        model="decima",
        celltypes=["hepatocyte"],
        anchor_gene="ALB",
        insert_offset_bp=-5_000,
        device="cuda",
    )

    assert captured["init"]["organism"] == "human"
    assert captured["init"]["device"] == "cuda"
    assert captured["predict"]["sequence"] == "A" * 200
    assert captured["predict"]["anchor_gene"] == "ALB"
    assert captured["predict"]["insert_offset_bp"] == -5_000
    assert captured["predict"]["celltypes"] == ["hepatocyte"]

    assert result["model"] == "decima"
    assert result["anchor_gene"] == "ALB"
    assert result["insert_offset_bp"] == -5_000
    assert result["predictions"]["summary"]["n_tracks"] == 8856


def test_mammalian_predict_rejects_zebrafish() -> None:
    import agenticcre.sdk.tools.mammalian_tools as mt

    with pytest.raises(ValueError, match="human.*mouse"):
        mt.mammalian_predict("A" * 200, organism="zebrafish", model="mpra-gosai")


def test_mammalian_predict_rejects_mouse_human_only_model() -> None:
    import agenticcre.sdk.tools.mammalian_tools as mt

    with pytest.raises(ValueError, match="supports only organism='human'"):
        mt.mammalian_predict("A" * 200, organism="mouse", model="catlas")


def test_mammalian_optimize_dispatches_to_grelu(monkeypatch: pytest.MonkeyPatch) -> None:
    import agenticcre.sdk.tools.mammalian_tools as mt

    calls = []

    def fake_grelu_optimize(**kwargs):
        calls.append(kwargs)
        return {
            "best_sequence": "A" * 200,
            "best_score": 1.2,
            "model": kwargs["model"],
            "organism": kwargs["organism"],
        }

    monkeypatch.setattr(mt, "grelu_optimize", fake_grelu_optimize)

    result = mt.mammalian_optimize(
        target_celltype="HepG2",
        organism="human",
        model="mpra_gosai",
        off_target_celltypes=["K562"],
        start_sequence="A" * 200,
        max_iterations=3,
        seed=42,
        verbose=False,
    )

    assert result["best_score"] == 1.2
    assert calls[0]["target_celltype"] == "HepG2"
    assert calls[0]["organism"] == "human"
    assert calls[0]["model"] == "mpra-gosai"
    assert calls[0]["off_target_celltypes"] == ["K562"]
    assert calls[0]["max_iterations"] == 3
    assert calls[0]["seed"] == 42
    assert calls[0]["verbose"] is False


def test_mammalian_optimize_borzoi_adds_construct_metadata(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import agenticcre.sdk.tools.mammalian_tools as mt

    monkeypatch.setattr(
        mt,
        "grelu_optimize",
        lambda **kwargs: {"best_sequence": "A" * 524288, "model": kwargs["model"]},
    )

    result = mt.mammalian_optimize(
        target_celltype="cardiomyocyte",
        organism="mouse",
        model="borzoi",
        start_sequence="A" * 524288,
        max_iterations=1,
        verbose=False,
    )

    assert result["model"] == "borzoi"
    assert result["construct"]["insertion_site"] == "Rosa26_mouse"
    assert result["construct"]["insertion_site_species"] == "mouse"
    assert result["construct"]["assembly"] == "mm10"
    assert "524kb" in result["construct"]["borzoi_context_note"]


def test_mammalian_optimize_rejects_decima() -> None:
    import agenticcre.sdk.tools.mammalian_tools as mt

    with pytest.raises(NotImplementedError, match="Decima optimization"):
        mt.mammalian_optimize("cardiomyocyte", organism="human", model="decima")


def test_mammalian_known_cres_returns_serialisable_records(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import agenticcre.sdk.tools.mammalian_tools as mt

    def fake_fetch_known_cres(**kwargs):
        assert kwargs == {
            "gene_symbol": "SOX2",
            "species": "human",
            "sources": ["encode_screen"],
            "window_kb": 50,
        }
        return pd.DataFrame(
            [
                {
                    "source": "encode_screen",
                    "cre_id": "EH38E1",
                    "chrom": "chr3",
                    "start": 10,
                    "end": 20,
                    "biotype": "PLS",
                    "evidence": None,
                }
            ]
        )

    monkeypatch.setattr(mt, "fetch_known_cres", fake_fetch_known_cres)

    result = mt.mammalian_known_cres(
        "SOX2", species="homo_sapiens", sources=["encode_screen"], window_kb=50
    )

    assert result["count"] == 1
    assert result["records"] == [
        {
            "source": "encode_screen",
            "cre_id": "EH38E1",
            "chrom": "chr3",
            "start": 10,
            "end": 20,
            "biotype": "PLS",
            "evidence": None,
        }
    ]


def test_mammalian_list_celltypes_grelu_dispatch(monkeypatch: pytest.MonkeyPatch) -> None:
    import agenticcre.sdk.tools.mammalian_tools as mt

    calls = []

    def fake_grelu_list_celltypes(**kwargs):
        calls.append(kwargs)
        return {"model": kwargs["model"], "organism": kwargs["organism"], "tracks": []}

    monkeypatch.setattr(mt, "grelu_list_celltypes", fake_grelu_list_celltypes)

    result = mt.mammalian_list_celltypes(
        organism="human",
        model="grelu-borzoi",
        contains="cardio",
        assay="RNA",
        max_rows=12,
    )

    assert result == {"model": "borzoi", "organism": "human", "tracks": []}
    assert calls == [
        {
            "organism": "human",
            "model": "borzoi",
            "contains": "cardio",
            "assay": "RNA",
            "max_rows": 12,
        }
    ]


def test_mammalian_list_celltypes_census_dispatch(monkeypatch: pytest.MonkeyPatch) -> None:
    import agenticcre.sdk.tools.mammalian_tools as mt

    calls = []

    def fake_census_browse(**kwargs):
        calls.append(kwargs)
        return {
            "mode": "atlas_wide",
            "top_celltypes": [{"cell_type": "cardiomyocyte", "n_cells": 100}],
            "census_version": "2025-11-08",
        }

    monkeypatch.setattr(mt, "census_browse", fake_census_browse)

    result = mt.mammalian_list_celltypes(
        organism="human", model="census", contains="cardio", max_rows=5
    )

    assert result["source"] == "census"
    assert result["model"] == "census"
    assert result["organism"] == "human"
    assert result["top_celltypes"] == [{"cell_type": "cardiomyocyte", "n_cells": 100}]
    assert calls == [
        {
            "organism": "human",
            "tissue": None,
            "cell_type": None,
            "contains": "cardio",
            "top_n": 5,
            "use_tissue_general": True,
            "census_version": None,
        }
    ]


def test_mammalian_list_celltypes_tissue_uses_atlas_helper(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import agenticcre.sdk.tools.mammalian_tools as mt

    calls = []

    def fake_tissue_to_celltypes(**kwargs):
        calls.append(kwargs)
        return {
            "operation": "tissue_to_celltypes",
            "organism": "mouse",
            "celltypes": [{"cell_type": "cardiomyocyte", "n_cells": 100}],
        }

    monkeypatch.setattr(mt, "tissue_to_celltypes", fake_tissue_to_celltypes)

    result = mt.mammalian_list_celltypes(
        organism="mus_musculus", model="atlas", tissue="heart", max_rows=7
    )

    assert result["source"] == "census"
    assert result["model"] == "census"
    assert result["celltypes"] == [{"cell_type": "cardiomyocyte", "n_cells": 100}]
    assert calls == [
        {
            "tissue": "heart",
            "organism": "mouse",
            "contains": None,
            "top_n": 7,
            "use_tissue_general": True,
            "census_version": None,
        }
    ]


def test_handle_tool_call_success_and_error(monkeypatch: pytest.MonkeyPatch) -> None:
    import agenticcre.sdk.tools.mammalian_tools as mt

    monkeypatch.setattr(
        mt,
        "TOOL_FUNCTIONS",
        {"mammalian_known_cres": lambda **kwargs: {"ok": kwargs["gene_symbol"]}},
    )

    assert mt.handle_tool_call("mammalian_known_cres", {"gene_symbol": "SOX2"}) == {
        "ok": "SOX2"
    }
    error = mt.handle_tool_call("missing", {})
    assert "Unknown mammalian tool" in error["error"]


def test_tool_schemas_register_four_tools() -> None:
    import agenticcre.sdk.tools.mammalian_tools as mt

    names = {schema["name"] for schema in mt.MAMMALIAN_TOOL_SCHEMAS}
    assert names == {
        "mammalian_predict",
        "mammalian_optimize",
        "mammalian_known_cres",
        "mammalian_list_celltypes",
    }


def test_mouse_default_site_matches_borzoi_training_assembly():
    """The default mouse site must be on the build Borzoi-mouse was trained on.

    Borzoi is the only mouse oracle, so a mismatch here has nowhere to fall back
    to. gReLU's registry declares "genome": "mm10" for ("borzoi", "mouse") but
    NOTHING in the codebase reads that field, so the pairing was previously
    unenforced -- a GRCm39 default sat silently against an mm10-trained head.
    """
    from agenticcre.sdk.tools.mammalian_tools import _DEFAULT_INSERTION_SITE
    from agenticcre.construct.registry import get_insertion_site
    from agenticcre.tools.grelu_tools import MODEL_REGISTRY

    site = get_insertion_site(_DEFAULT_INSERTION_SITE["mouse"])
    declared = MODEL_REGISTRY[("borzoi", "mouse")]["genome"]
    assert site.assembly.lower() == declared.lower(), (
        f"default mouse site is {site.assembly} but Borzoi-mouse is trained on "
        f"{declared}; flanks would come from the wrong build"
    )
