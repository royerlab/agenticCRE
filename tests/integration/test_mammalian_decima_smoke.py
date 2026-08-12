"""Optional full smoke test for the mammalian Decima oracle.

Two tiers:

* ``test_mammalian_decima_loader_real_hf_smoke`` -- in-process load, requires the
  ``gReLu-decima-hf`` env.
* ``test_mammalian_decima_bridge_from_any_env`` -- the one that matters: a real
  per-celltype prediction issued from **any** env (normally ``gReLu``) through
  the ``conda run`` bridge. This is the regression guard for the four bugs that
  shipped green: the env gate, ``.ckpt`` deserialisation, the non-existent
  ``predict_on_seqs`` API, and the missing gene-anchored context builder.

Both are ``TEST_MODE=full`` only -- a CPU forward pass on a 524,288 bp input
takes ~16 s and the model is 188 M params.
"""

from __future__ import annotations

import os

import pytest

pytestmark = pytest.mark.skipif(
    os.environ.get("TEST_MODE") != "full", reason="requires TEST_MODE=full"
)


@pytest.mark.skipif(
    os.environ.get("CONDA_DEFAULT_ENV") != "gReLu-decima-hf",
    reason="requires gReLu-decima-hf env",
)
def test_mammalian_decima_loader_real_hf_smoke() -> None:
    from agenticcre.oracles import MammalianDecimaLoader

    loader = MammalianDecimaLoader(device="cpu")
    model = loader.load()

    assert model is not None
    assert loader.repo_id == "Genentech/decima-model"
    # .safetensors, not .ckpt: load_from_checkpoint raises UnpicklingError on
    # rep0.ckpt under torch >= 2.6.
    assert loader.checkpoint_filename == "rep0.safetensors"
    assert not hasattr(model, "predict_on_seqs")


@pytest.mark.slow
def test_mammalian_decima_bridge_from_any_env() -> None:
    """Real prediction with a real checkpoint, whatever env the caller is in.

    Anchors on ALB (albumin, the canonical hepatocyte marker) and asserts the
    model puts ``hepatocyte`` at the top of its 201-cell-type vector -- a result
    that cannot be produced by a stub, a constant, or a mis-shaped input.
    """
    from agenticcre.sdk.tools.mammalian_tools import mammalian_predict

    result = mammalian_predict(
        "ACGT" * 50,
        organism="human",
        model="decima",
        celltypes=["hepatocyte"],
        anchor_gene="ALB",
        insert_offset_bp=-10_000,
        device="cpu",
    )

    predictions = result["predictions"]
    summary = predictions["summary"]

    assert summary["n_tracks"] == 8856
    assert summary["n_celltypes"] == 201
    assert len(summary["celltype_predictions"]) == 201
    # A degenerate/mis-shaped input would give a flat vector.
    assert summary["celltype_vector_stats"]["std"] > 0.01

    ranked = sorted(
        zip(summary["celltype_labels"], summary["celltype_predictions"]),
        key=lambda kv: kv[1],
        reverse=True,
    )
    assert ranked[0][0] == "hepatocyte", (
        "ALB-anchored prediction should rank hepatocyte first; got "
        f"{ranked[:3]}"
    )
    assert summary["target"]["n_tracks"] == 8
    assert summary["gap"] > 1.0

    context = predictions["context"]
    assert context["anchor_gene"] == "ALB"
    assert context["chrom"] == "chr4"
    assert context["bases_changed"] > 0
