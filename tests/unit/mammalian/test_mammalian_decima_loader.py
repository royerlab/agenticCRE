"""Unit tests for the mammalian Decima oracle, asserted against the REAL API.

Why this file was rewritten
---------------------------
The previous version of these tests built a ``FakeModel`` exposing
``predict_on_seqs`` -- a method the ``decima`` library has **never** had. The
suite was green while four independent breakages shipped:

  (a) an env gate that always raised outside ``gReLu-decima-hf``;
  (b) ``load_from_checkpoint`` failing on ``rep0.ckpt`` under torch >= 2.6;
  (c) prediction probing ``predict_on_seqs`` / ``predict``, neither of which
      exists on ``LightningModel``;
  (d) a bare ~200 bp string passed where a ``(1, 5, 524288)`` gene-anchored
      tensor is required.

The fakes here are therefore **booby-trapped**: :class:`RecordingModel` raises
``AssertionError`` if anything touches ``predict_on_seqs`` or ``predict``, and
:class:`TorchStrictLightningModel` reproduces the real torch >= 2.6 unpickling
failure. A contract test additionally asserts the absent methods directly on the
installed library whenever it is importable.
"""

from __future__ import annotations

import json
import sys
import types
from typing import Any, Dict, List, Optional

import pytest

CONTEXT_SIZE = 524_288
N_TASKS = 12


# ---------------------------------------------------------------------------
# fixtures / doubles
# ---------------------------------------------------------------------------


def _task_table() -> Dict[str, List[Any]]:
    """A miniature stand-in for the real 8,856 x 12 track table.

    Mirrors the genuine columns and the genuinely *mixed* vocabulary: CL
    canonical, atlas native, and informal labels coexist.
    """
    cell_types = [
        "hepatocyte",
        "hepatocyte",
        "hepatocyte",
        "CD8-positive, alpha-beta T cell",
        "CD8-positive, alpha-beta T cell",
        "Amygdala excitatory",
        "Keratinocyte 1",
        "Keratinocyte cycling",
        "type II pneumocyte",
        "alveolar macrophage",
        "enterocyte",
        "Plasmablast",
    ]
    return {
        "name": [f"agg_{i}" for i in range(N_TASKS)],
        "cell_type": cell_types,
        "tissue": ["liver"] * 3 + ["blood"] * 2 + ["brain", "skin", "skin"]
        + ["lung"] * 2 + ["intestine", "blood"],
        "dataset": ["scimilarity"] * N_TASKS,
    }


class RecordingModel:
    """Stands in for ``decima.model.lightning.LightningModel``.

    ``predict_on_seqs`` and ``predict`` are present **only as traps**. decima
    0.7.2 has neither; any production code that probes for them is broken, and
    calling one here fails the test loudly instead of silently passing.
    """

    def __init__(self) -> None:
        self.data_params = {"tasks": _task_table()}
        self.calls: List[Any] = []
        self.device: Optional[str] = None
        self.eval_called = False

    def predict_on_seqs(self, *args: Any, **kwargs: Any) -> Any:
        raise AssertionError(
            "predict_on_seqs() does not exist on decima 0.7.2 LightningModel. "
            "Production code must not probe for it."
        )

    def predict(self, *args: Any, **kwargs: Any) -> Any:
        raise AssertionError(
            "predict() does not exist on decima 0.7.2 LightningModel. "
            "Production code must not probe for it."
        )

    def eval(self) -> "RecordingModel":
        self.eval_called = True
        return self

    def to(self, device: str) -> "RecordingModel":
        self.device = device
        return self

    def __call__(self, x: Any) -> Any:
        import torch

        self.calls.append(x)
        # Real Decima emits (B, n_tasks, 1). Give each track a distinct value so
        # downstream aggregation cannot pass by accident on a constant vector.
        batch = x.shape[0]
        base = torch.arange(N_TASKS, dtype=torch.float32).reshape(1, N_TASKS, 1)
        return base.repeat(batch, 1, 1)


class FakeGeneMetadata:
    def __init__(
        self,
        chrom: str = "chr4",
        start: int = 73_233_274,
        strand: str = "+",
        gene_start: int = 73_397_114,
        gene_end: int = 73_421_482,
        pearson: float = 0.6221,
    ) -> None:
        self.pearson = pearson
        self.chrom = chrom
        self.start = start
        self.end = start + CONTEXT_SIZE
        self.strand = strand
        self.gene_start = gene_start
        self.gene_end = gene_end
        self.gene_mask_start = (
            gene_start - start if strand == "+" else self.end - gene_end
        )
        self.gene_mask_end = self.gene_mask_start + (gene_end - gene_start)


class FakeResult:
    """Stands in for ``decima.core.result.DecimaResult``.

    ``prepare_one_hot`` returns real torch tensors and genuinely applies the
    variant, so the caller's span arithmetic and no-op detection are exercised
    rather than stubbed away.
    """

    def __init__(
        self,
        gene_meta: Optional[FakeGeneMetadata] = None,
        genes: Optional[List[str]] = None,
        apply_variants: bool = True,
    ) -> None:
        self._meta = gene_meta or FakeGeneMetadata()
        self.genes = genes or ["ALB", "SOX2", "GATA1"]
        self.apply_variants = apply_variants
        self.prepare_calls: List[Any] = []

    def get_gene_metadata(self, gene: str) -> FakeGeneMetadata:
        if gene not in self.genes:
            raise KeyError(f"Gene {gene} not found in dataset")
        return self._meta

    def prepare_one_hot(self, gene, variants=None, padding=0, genome="hg38"):
        import torch

        self.prepare_calls.append({"gene": gene, "variants": variants})
        one_hot = torch.zeros(4, CONTEXT_SIZE)
        one_hot[0, :] = 1.0  # reference window is all 'A'
        if variants and self.apply_variants:
            for variant in variants:
                offset = int(variant["pos"]) - self._meta.start - 1
                alt = variant["alt"]
                for i, base in enumerate(alt):
                    channel = "ACGT".index(base) if base in "ACGT" else 0
                    one_hot[:, offset + i] = 0.0
                    one_hot[channel, offset + i] = 1.0
        mask = torch.zeros(1, CONTEXT_SIZE)
        mask[0, self._meta.gene_mask_start : self._meta.gene_mask_end] = 1.0
        return one_hot, mask


def _install_fake_grelu(monkeypatch: pytest.MonkeyPatch, ref_base: str = "A") -> None:
    """Fake ``grelu.sequence.format.intervals_to_strings`` (no genome needed)."""

    def intervals_to_strings(intervals, genome):
        length = int(intervals["end"]) - int(intervals["start"])
        return ref_base * length

    module = types.ModuleType("grelu.sequence.format")
    module.intervals_to_strings = intervals_to_strings
    pkg = types.ModuleType("grelu.sequence")
    pkg.format = module
    root = types.ModuleType("grelu")
    root.sequence = pkg
    monkeypatch.setitem(sys.modules, "grelu", root)
    monkeypatch.setitem(sys.modules, "grelu.sequence", pkg)
    monkeypatch.setitem(sys.modules, "grelu.sequence.format", module)


def _install_fake_decima(monkeypatch: pytest.MonkeyPatch, lightning_model: Any) -> None:
    decima = types.ModuleType("decima")
    model_pkg = types.ModuleType("decima.model")
    lightning = types.ModuleType("decima.model.lightning")
    lightning.LightningModel = lightning_model
    model_pkg.lightning = lightning
    decima.model = model_pkg
    decima.__version__ = "0.7.2"
    monkeypatch.setitem(sys.modules, "decima", decima)
    monkeypatch.setitem(sys.modules, "decima.model", model_pkg)
    monkeypatch.setitem(sys.modules, "decima.model.lightning", lightning)


def _install_fake_hf(monkeypatch: pytest.MonkeyPatch, hf_hub_download: Any) -> None:
    fake_hf = types.ModuleType("huggingface_hub")
    fake_hf.hf_hub_download = hf_hub_download
    monkeypatch.setitem(sys.modules, "huggingface_hub", fake_hf)


# ---------------------------------------------------------------------------
# contract: what the real library actually exposes
# ---------------------------------------------------------------------------


def test_real_decima_lightningmodel_has_no_predict_on_seqs() -> None:
    """The regression that let bug (c) ship: asserted against the installed lib."""
    pytest.importorskip("decima", reason="decima only installed in gReLu-decima-hf")
    from decima.model.lightning import LightningModel

    assert not hasattr(LightningModel, "predict_on_seqs")
    assert not hasattr(LightningModel, "predict")
    # What it *does* have, and what production code must therefore use:
    assert hasattr(LightningModel, "forward")
    assert hasattr(LightningModel, "load_safetensor")
    assert hasattr(LightningModel, "predict_on_dataset")


# ---------------------------------------------------------------------------
# bug (b): checkpoint deserialisation
# ---------------------------------------------------------------------------


def test_default_checkpoint_is_safetensors_not_ckpt() -> None:
    """``rep0.ckpt`` cannot be deserialised under torch >= 2.6, so it is not default."""
    from agenticcre.oracles.mammalian_decima import (
        DEFAULT_DECIMA_FILENAME,
        MammalianDecimaLoader,
    )

    assert DEFAULT_DECIMA_FILENAME == "rep0.safetensors"
    assert MammalianDecimaLoader().checkpoint_filename == "rep0.safetensors"


def test_load_model_uses_load_safetensor_for_safetensors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from agenticcre.oracles import _decima_worker

    model = RecordingModel()
    calls: Dict[str, Any] = {}

    class FakeLightningModel:
        @staticmethod
        def load_safetensor(path, device="cpu"):
            calls["safetensor"] = (path, device)
            return model

        @staticmethod
        def load_from_checkpoint(path):
            raise AssertionError(
                "load_from_checkpoint must not be used for a .safetensors file"
            )

    _install_fake_decima(monkeypatch, FakeLightningModel)

    loaded = _decima_worker._load_model("/cache/rep0.safetensors", "cpu")

    assert loaded is model
    assert calls["safetensor"] == ("/cache/rep0.safetensors", "cpu")
    assert model.eval_called is True
    assert model.device == "cpu"


class TorchStrictLightningModel:
    """Reproduces the real torch >= 2.6 failure on ``rep0.ckpt``.

    ``torch.load`` defaults to ``weights_only=True``, and Decima's ``.ckpt``
    pickles ``numpy.core.multiarray._reconstruct``, so loading raises unless the
    caller relaxes the guard.
    """

    returned: Any = None

    @classmethod
    def load_from_checkpoint(cls, path):
        import torch

        # Mimic lightning: it calls torch.load internally.
        torch.load(path)
        return cls.returned

    @staticmethod
    def load_safetensor(path, device="cpu"):
        raise AssertionError("a .ckpt path must not go through load_safetensor")


def test_ckpt_load_relaxes_weights_only_guard(monkeypatch: pytest.MonkeyPatch) -> None:
    """Bug (b): plain ``load_from_checkpoint`` raises ``UnpicklingError``."""
    import pickle

    import torch

    from agenticcre.oracles import _decima_worker

    model = RecordingModel()
    TorchStrictLightningModel.returned = model
    seen: List[Any] = []

    def fake_torch_load(path, *args, **kwargs):
        seen.append(kwargs.get("weights_only"))
        if kwargs.get("weights_only", True):
            raise pickle.UnpicklingError(
                "Weights only load failed. WeightsUnpickler error: Unsupported "
                "global: GLOBAL numpy.core.multiarray._reconstruct was not an "
                "allowed global by default."
            )
        return {"state_dict": {}}

    monkeypatch.setattr(torch, "load", fake_torch_load)
    monkeypatch.setattr(torch.serialization, "safe_globals", None, raising=False)
    _install_fake_decima(monkeypatch, TorchStrictLightningModel)

    loaded = _decima_worker._load_model("/cache/rep0.ckpt", "cpu")

    assert loaded is model
    assert False in seen, (
        "torch.load was never called with weights_only=False; rep0.ckpt would "
        "raise UnpicklingError under torch >= 2.6"
    )


# ---------------------------------------------------------------------------
# bug (d): gene-anchored 5-channel input construction
# ---------------------------------------------------------------------------


def test_forward_feeds_five_channel_524288_tensor() -> None:
    """Decima consumes (B, 5, 524288): 4 one-hot channels + 1 gene mask."""
    import torch

    from agenticcre.oracles._decima_worker import forward

    model = RecordingModel()
    # Distinguishable per-channel content, deliberately. All-zero fixtures make
    # the one-hot block and the mask row indistinguishable, so shape-only
    # assertions pass even if the channels are swapped, the mask is zeroed, the
    # one-hot is duplicated in the mask slot, or the assembled tensor is thrown
    # away and replaced with torch.zeros(1, 5, CONTEXT_SIZE) -- all four of those
    # mutations survived green before this fixture carried real content.
    one_hot = torch.arange(1, 5, dtype=torch.float32).unsqueeze(1).expand(4, CONTEXT_SIZE).contiguous()
    mask = torch.full((1, CONTEXT_SIZE), 9.0)

    predictions = forward(model, one_hot, mask, "cpu")

    assert len(model.calls) == 1
    fed = model.calls[0]
    assert tuple(fed.shape) == (1, 5, CONTEXT_SIZE)
    # Channels 0-3 are the one-hot, channel 4 is the gene mask, in that order.
    assert torch.equal(fed[0, :4], one_hot), "one-hot block is not channels 0-3"
    assert torch.equal(fed[0, 4], mask[0]), "gene mask is not channel 4"
    # (B, n_tasks, 1) must be squeezed to a flat per-track vector.
    assert predictions.shape == (N_TASKS,)


def test_forward_rejects_batched_output_instead_of_hanging() -> None:
    """A ``while ndim > 1: squeeze`` reduction spins forever on (B>1, n_tasks).

    ``squeeze(0)`` is a no-op when dim 0 is not 1, so the loop never terminates.
    The reduction must be explicit and reject the shape instead.
    """
    import torch

    from agenticcre.oracles._decima_worker import DecimaWorkerError, forward

    class BatchedModel(RecordingModel):
        def __call__(self, x: Any) -> Any:
            return torch.zeros(3, N_TASKS, 1)

    with pytest.raises(DecimaWorkerError, match="batch dimension"):
        forward(
            BatchedModel(),
            torch.zeros(4, CONTEXT_SIZE),
            torch.zeros(1, CONTEXT_SIZE),
            "cpu",
        )


def test_element_genomic_span_plus_strand() -> None:
    from agenticcre.oracles._decima_worker import element_genomic_span

    meta = FakeGeneMetadata(strand="+", gene_start=73_397_114)
    start, end = element_genomic_span(meta, -10_000, 200)

    assert start == 73_397_114 - 10_000
    assert end == start + 199


def test_element_genomic_span_minus_strand_mirrors() -> None:
    """On the ``-`` strand, upstream-of-TSS is the higher genomic coordinate."""
    from agenticcre.oracles._decima_worker import element_genomic_span

    meta = FakeGeneMetadata(
        chrom="chr17", start=63_381_538, strand="-", gene_start=63_682_336,
        gene_end=63_741_986,
    )
    start, end = element_genomic_span(meta, -10_000, 200)

    assert end == 63_741_986 + 10_000
    assert start == end - 199


def test_build_one_hot_splices_element_and_reports_bases_changed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _install_fake_grelu(monkeypatch, ref_base="A")
    from agenticcre.oracles._decima_worker import build_one_hot

    result = FakeResult()
    element = "G" * 200

    one_hot, mask, provenance = build_one_hot(
        result, "ALB", "/genome.fa", element=element, insert_offset_bp=-10_000
    )

    assert tuple(one_hot.shape) == (4, CONTEXT_SIZE)
    assert tuple(mask.shape) == (1, CONTEXT_SIZE)
    assert provenance["edited"] is True
    assert provenance["bases_changed"] == 200
    assert provenance["element_chrom_start"] == 73_397_114 - 10_000
    variant = result.prepare_calls[0]["variants"][0]
    assert variant["ref"] == "A" * 200
    assert variant["alt"] == element
    assert len(variant["ref"]) == len(variant["alt"]), "must stay length-preserving"


def test_build_one_hot_flags_poorly_modelled_anchor_gene(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A low-pearson anchor gives a confidently wrong ranking -- say so.

    Real example: SFTPC (pearson 0.128) ranks keratinocytes above type II
    pneumocytes, while ALB (0.622) puts hepatocyte first.
    """
    _install_fake_grelu(monkeypatch)
    from agenticcre.oracles._decima_worker import build_one_hot

    good = FakeResult(FakeGeneMetadata(pearson=0.6221))
    _, _, provenance = build_one_hot(good, "ALB", "/genome.fa")
    assert provenance["anchor_gene_pearson"] == pytest.approx(0.6221)
    assert provenance["anchor_gene_low_confidence"] is False
    assert "anchor_gene_warning" not in provenance

    poor = FakeResult(FakeGeneMetadata(pearson=0.1283))
    _, _, provenance = build_one_hot(poor, "ALB", "/genome.fa")
    assert provenance["anchor_gene_low_confidence"] is True
    assert "0.128" in provenance["anchor_gene_warning"]


def test_build_one_hot_rejects_out_of_window_offset(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``SeqBuilder.inject`` only *warns* out of window -- we must refuse first."""
    _install_fake_grelu(monkeypatch)
    from agenticcre.oracles._decima_worker import DecimaWorkerError, build_one_hot

    result = FakeResult()

    with pytest.raises(DecimaWorkerError, match="outside the 524,288 bp window"):
        build_one_hot(
            result, "ALB", "/genome.fa", element="G" * 200, insert_offset_bp=-500_000
        )


def test_build_one_hot_detects_silently_dropped_variant(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A dropped splice must raise, not return a mislabelled reference prediction."""
    _install_fake_grelu(monkeypatch)
    from agenticcre.oracles._decima_worker import DecimaWorkerError, build_one_hot

    result = FakeResult(apply_variants=False)  # simulate the silent no-op

    with pytest.raises(DecimaWorkerError, match="identical window"):
        build_one_hot(
            result, "ALB", "/genome.fa", element="G" * 200, insert_offset_bp=-10_000
        )


# ---------------------------------------------------------------------------
# celltype resolution against Decima's own (non-Census) vocabulary
# ---------------------------------------------------------------------------


def test_resolve_celltypes_exact_match() -> None:
    import pandas as pd

    from agenticcre.oracles._decima_worker import resolve_celltypes

    task_df = pd.DataFrame(_task_table())
    indices, matched = resolve_celltypes(task_df, ["hepatocyte"])

    assert indices == [0, 1, 2]
    assert matched == ["hepatocyte"] * 3


def test_resolve_celltypes_rejects_census_label_with_candidates() -> None:
    """Census canonicalisation does not transfer: no 'cardiac muscle cell' here."""
    import pandas as pd

    from agenticcre.oracles._decima_worker import DecimaWorkerError, resolve_celltypes

    task_df = pd.DataFrame(_task_table())

    with pytest.raises(DecimaWorkerError, match="does not match any of Decima"):
        resolve_celltypes(task_df, ["cardiac muscle cell"])


def test_resolve_celltypes_substring_fallback() -> None:
    import pandas as pd

    from agenticcre.oracles._decima_worker import resolve_celltypes

    task_df = pd.DataFrame(_task_table())
    indices, matched = resolve_celltypes(task_df, ["keratinocyte"])

    assert indices == [6, 7]
    assert matched == ["Keratinocyte 1", "Keratinocyte cycling"]


def test_summarise_reports_target_and_background() -> None:
    import numpy as np
    import pandas as pd

    from agenticcre.oracles._decima_worker import summarise

    task_df = pd.DataFrame(_task_table())
    predictions = np.arange(N_TASKS, dtype=float)

    summary = summarise(predictions, task_df, [0, 1, 2])

    assert summary["n_tracks"] == N_TASKS
    assert summary["n_celltypes"] == task_df["cell_type"].nunique()

    # Value-level, not length-only. A length check alone is satisfied by a
    # constant 0.0 vector -- literally the stub this suite exists to catch --
    # and equally by values reversed relative to their labels, by max() instead
    # of mean(), or by a task frame whose rows have been desynced from the
    # predictions. All four survived green while this only asserted length.
    expected = (
        pd.DataFrame({"cell_type": task_df["cell_type"], "p": predictions})
        .groupby("cell_type")["p"]
        .mean()
    )
    got = dict(zip(summary["celltype_labels"], summary["celltype_predictions"]))
    assert set(got) == set(expected.index)
    for label, value in expected.items():
        assert got[label] == pytest.approx(value), (
            f"per-celltype value for {label!r} is {got[label]}, expected {value}"
        )
    # Guard against a degenerate constant vector even if the mapping were right.
    assert len(set(summary["celltype_predictions"])) > 1
    assert summary["target"]["n_tracks"] == 3
    assert summary["target"]["mean"] == pytest.approx(1.0)
    assert summary["background"]["n_tracks"] == N_TASKS - 3
    assert summary["gap"] == pytest.approx(
        summary["target"]["mean"] - summary["background"]["mean"]
    )


# ---------------------------------------------------------------------------
# bug (c): end-to-end in-process prediction never touches predict_on_seqs
# ---------------------------------------------------------------------------


@pytest.fixture()
def in_process_decima(monkeypatch: pytest.MonkeyPatch) -> RecordingModel:
    """Make ``decima`` importable and stub only the two external loaders.

    Everything else -- task table, celltype resolution, splice arithmetic,
    tensor assembly, forward, aggregation -- runs the real implementation.
    """
    from agenticcre.oracles import _decima_worker

    model = RecordingModel()
    _install_fake_decima(monkeypatch, object())
    _install_fake_grelu(monkeypatch)
    _install_fake_hf(monkeypatch, lambda **kwargs: "/cache/rep0.safetensors")
    monkeypatch.setattr(_decima_worker, "_load_model", lambda path, device: model)
    monkeypatch.setattr(_decima_worker, "_load_result", lambda path: FakeResult())
    return model


def test_predict_runs_in_process_without_probing_predict_on_seqs(
    monkeypatch: pytest.MonkeyPatch, in_process_decima: RecordingModel
) -> None:
    """The whole point: a real forward pass, never ``predict_on_seqs``/``predict``.

    ``RecordingModel`` raises ``AssertionError`` from both, so any reintroduced
    probe fails here instead of silently falling through.
    """
    from agenticcre.oracles import MammalianDecimaLoader

    loader = MammalianDecimaLoader(device="cpu")
    result = loader.predict(
        "G" * 200,
        celltypes=["hepatocyte"],
        anchor_gene="ALB",
        insert_offset_bp=-10_000,
        metadata_h5ad="/cache/metadata.h5ad",
        genome_fasta="/genome.fa",
    )

    assert result["ok"] is True
    assert len(in_process_decima.calls) == 1
    assert tuple(in_process_decima.calls[0].shape) == (1, 5, CONTEXT_SIZE)

    summary = result["summary"]
    assert summary["n_tracks"] == N_TASKS
    assert len(summary["celltype_predictions"]) == summary["n_celltypes"]
    assert summary["target"]["n_tracks"] == 3
    assert result["celltypes_matched"] == ["hepatocyte"] * 3
    assert result["context"]["anchor_gene"] == "ALB"
    assert result["context"]["bases_changed"] == 200


def test_predict_rejects_unknown_anchor_gene(
    in_process_decima: RecordingModel,
) -> None:
    """Decima models ~18.4k genes, not all of Ensembl (MYOD1/INS are absent)."""
    from agenticcre.oracles import DecimaWorkerError, MammalianDecimaLoader

    with pytest.raises(DecimaWorkerError, match="not among Decima"):
        MammalianDecimaLoader(device="cpu").predict(
            "G" * 200,
            anchor_gene="MYOD1",
            metadata_h5ad="/cache/metadata.h5ad",
            genome_fasta="/genome.fa",
        )


def test_predict_reference_window_when_sequence_is_none(
    in_process_decima: RecordingModel,
) -> None:
    from agenticcre.oracles import MammalianDecimaLoader

    result = MammalianDecimaLoader(device="cpu").predict(
        None,
        anchor_gene="ALB",
        metadata_h5ad="/cache/metadata.h5ad",
        genome_fasta="/genome.fa",
    )

    assert result["context"]["edited"] is False
    assert tuple(in_process_decima.calls[0].shape) == (1, 5, CONTEXT_SIZE)


# ---------------------------------------------------------------------------
# bug (a): cross-env bridge
# ---------------------------------------------------------------------------


def test_predict_bridges_to_decima_env_via_subprocess(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """From an env without ``decima``, prediction must shell into the decima env."""
    import subprocess

    from agenticcre.oracles import mammalian_decima
    from agenticcre.oracles.mammalian_decima import MammalianDecimaLoader

    monkeypatch.delitem(sys.modules, "decima", raising=False)
    monkeypatch.setattr(mammalian_decima, "decima_importable", lambda: False)
    monkeypatch.setattr(
        mammalian_decima, "_conda_env_prefix", lambda name: f"/envs/{name}"
    )
    monkeypatch.setenv("CONDA_EXE", "/opt/conda/bin/conda")
    # Set the two conda variables the worker env must carry, instead of reading
    # whatever the caller happens to have. A developer shell inside `conda
    # activate gReLu` has them; CI runs a plain Python setup and does not, so
    # asserting against the ambient values passed locally and failed on CI. Setting
    # them here keeps the assertion below unconditional and machine-independent —
    # `if var in os.environ` would restore the vacuity the comment there warns about.
    monkeypatch.setenv("CONDA_PREFIX", "/opt/conda/envs/gReLu")
    monkeypatch.setenv("CONDA_DEFAULT_ENV", "gReLu")
    _install_fake_hf(monkeypatch, lambda **kwargs: "/cache/rep0.safetensors")

    captured: Dict[str, Any] = {}
    payload = {"ok": True, "op": "predict", "summary": {"n_tracks": 8856}}

    def fake_run(cmd, **kwargs):
        captured["cmd"] = cmd
        captured["env"] = kwargs["env"]
        captured["input"] = json.loads(kwargs["input"])
        stdout = (
            "Lightning banner noise\n"
            f"{mammalian_decima.RESPONSE_BEGIN}\n"
            f"{json.dumps(payload)}\n"
            f"{mammalian_decima.RESPONSE_END}\n"
        )
        return subprocess.CompletedProcess(cmd, 0, stdout=stdout, stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)

    result = MammalianDecimaLoader(device="cpu").predict(
        "G" * 200,
        celltypes=["hepatocyte"],
        anchor_gene="ALB",
        metadata_h5ad="/cache/metadata.h5ad",
        genome_fasta="/genome.fa",
    )

    assert result == payload
    cmd = captured["cmd"]
    assert cmd[0] == "/opt/conda/bin/conda"
    assert cmd[1:5] == ["run", "--no-capture-output", "-n", "gReLu-decima-hf"]
    # Absolute interpreter path: `conda run -n` otherwise resolves `python` off
    # the caller's PATH and lands back in the calling env.
    assert cmd[5] == "/envs/gReLu-decima-hf/bin/python"
    assert cmd[6:] == ["-m", "agenticcre.oracles._decima_worker"]

    # The worker must be able to import agenticcre: the first PYTHONPATH entry
    # has to be the src root that actually contains the package.
    import os

    first_entry = captured["env"]["PYTHONPATH"].split(":")[0]
    assert first_entry.endswith("/src")
    assert os.path.isdir(os.path.join(first_entry, "agenticcre"))
    # Stripping these makes `conda run -n` pick the wrong interpreter.
    #
    # This assertion used to read:
    #     assert "CONDA_PREFIX" not in env or env["CONDA_PREFIX"]
    # which passes when the key is ABSENT (the broken state) and when it is
    # present-and-truthy (the fixed state). It could only fail on
    # present-but-empty, which no code path produces -- so it guarded nothing.
    # An adversarial mutation that stripped both variables from the worker env
    # left the whole suite green.
    for var in ("CONDA_PREFIX", "CONDA_DEFAULT_ENV"):
        assert var in captured["env"], (
            f"{var} was not propagated to the worker env; `conda run -n` would "
            "resolve the wrong interpreter"
        )
        assert captured["env"][var] == os.environ[var]

    request = captured["input"]
    assert request["op"] == "predict"
    assert request["anchor_gene"] == "ALB"
    assert request["sequence"] == "G" * 200
    assert request["checkpoint_path"] == "/cache/rep0.safetensors"
    assert request["celltypes"] == ["hepatocyte"]


def test_bridge_surfaces_worker_error(monkeypatch: pytest.MonkeyPatch) -> None:
    import subprocess

    from agenticcre.oracles import DecimaWorkerError
    from agenticcre.oracles import mammalian_decima
    from agenticcre.oracles.mammalian_decima import MammalianDecimaLoader

    monkeypatch.setattr(mammalian_decima, "decima_importable", lambda: False)
    monkeypatch.setattr(mammalian_decima, "_conda_env_prefix", lambda name: "/envs/x")
    monkeypatch.setenv("CONDA_EXE", "/opt/conda/bin/conda")
    _install_fake_hf(monkeypatch, lambda **kwargs: "/cache/rep0.safetensors")

    payload = {
        "ok": False,
        "error": "Cell type 'cardiomyocyte' does not match any of Decima's labels",
        "error_type": "DecimaWorkerError",
    }

    def fake_run(cmd, **kwargs):
        stdout = (
            f"{mammalian_decima.RESPONSE_BEGIN}\n{json.dumps(payload)}\n"
            f"{mammalian_decima.RESPONSE_END}\n"
        )
        return subprocess.CompletedProcess(cmd, 1, stdout=stdout, stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)

    with pytest.raises(DecimaWorkerError, match="cardiomyocyte"):
        MammalianDecimaLoader().predict(
            "G" * 200,
            celltypes=["cardiomyocyte"],
            anchor_gene="ALB",
            metadata_h5ad="/m.h5ad",
            genome_fasta="/g.fa",
        )


def test_bridge_reports_unframed_output(monkeypatch: pytest.MonkeyPatch) -> None:
    """A crashed worker must not be mistaken for a successful empty result."""
    import subprocess

    from agenticcre.oracles import DecimaEnvUnavailable
    from agenticcre.oracles import mammalian_decima
    from agenticcre.oracles.mammalian_decima import MammalianDecimaLoader

    monkeypatch.setattr(mammalian_decima, "decima_importable", lambda: False)
    monkeypatch.setattr(mammalian_decima, "_conda_env_prefix", lambda name: "/envs/x")
    monkeypatch.setenv("CONDA_EXE", "/opt/conda/bin/conda")
    _install_fake_hf(monkeypatch, lambda **kwargs: "/cache/rep0.safetensors")

    monkeypatch.setattr(
        subprocess,
        "run",
        lambda cmd, **kwargs: subprocess.CompletedProcess(
            cmd, 127, stdout="", stderr="ModuleNotFoundError: No module named 'decima'"
        ),
    )

    with pytest.raises(DecimaEnvUnavailable, match="no framed JSON response"):
        MammalianDecimaLoader().predict(
            "G" * 200,
            anchor_gene="ALB",
            metadata_h5ad="/m.h5ad",
            genome_fasta="/g.fa",
        )


def test_extract_response_ignores_surrounding_noise() -> None:
    from agenticcre.oracles.mammalian_decima import (
        RESPONSE_BEGIN,
        RESPONSE_END,
        _extract_response,
    )

    stdout = (
        "Seed set to 0\nGPU available: False\n"
        f"{RESPONSE_BEGIN}\n{{\"ok\": true, \"v\": 1}}\n{RESPONSE_END}\n"
        "conda run epilogue\n"
    )

    assert _extract_response(stdout) == {"ok": True, "v": 1}
    assert _extract_response("no markers here") is None


# ---------------------------------------------------------------------------
# loader plumbing
# ---------------------------------------------------------------------------


def test_loader_supports_inline_repo_filename() -> None:
    from agenticcre.oracles.mammalian_decima import MammalianDecimaLoader

    loader = MammalianDecimaLoader(checkpoint="Genentech/decima-model::rep2.safetensors")

    assert loader.repo_id == "Genentech/decima-model"
    assert loader.checkpoint_filename == "rep2.safetensors"


def test_loader_keeps_ckpt_selectable() -> None:
    from agenticcre.oracles.mammalian_decima import MammalianDecimaLoader

    assert MammalianDecimaLoader(filename="rep0.ckpt").checkpoint_filename == "rep0.ckpt"


def test_loader_passes_hf_download_options(monkeypatch: pytest.MonkeyPatch) -> None:
    from agenticcre.oracles.mammalian_decima import MammalianDecimaLoader

    calls: List[Dict[str, Any]] = []

    def fake_hf_hub_download(**kwargs):
        calls.append(kwargs)
        return "/cache/rep1.safetensors"

    _install_fake_hf(monkeypatch, fake_hf_hub_download)

    path = MammalianDecimaLoader(
        filename="rep1.safetensors",
        revision="main",
        cache_dir="/cache/hf",
        token="token123",
        local_files_only=True,
    ).resolve_checkpoint_path()

    assert path == "/cache/rep1.safetensors"
    assert calls[0]["filename"] == "rep1.safetensors"
    assert calls[0]["revision"] == "main"
    assert calls[0]["cache_dir"] == "/cache/hf"
    assert calls[0]["token"] == "token123"
    assert calls[0]["local_files_only"] is True


def test_device_is_plumbed_through_to_the_worker(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Bug: device was hardcoded to 'cpu' rather than passed along."""
    import subprocess

    from agenticcre.oracles import mammalian_decima
    from agenticcre.oracles.mammalian_decima import MammalianDecimaLoader

    monkeypatch.setattr(mammalian_decima, "decima_importable", lambda: False)
    monkeypatch.setattr(mammalian_decima, "_conda_env_prefix", lambda name: "/envs/x")
    monkeypatch.setenv("CONDA_EXE", "/opt/conda/bin/conda")
    _install_fake_hf(monkeypatch, lambda **kwargs: "/cache/rep0.safetensors")

    seen: Dict[str, Any] = {}

    def fake_run(cmd, **kwargs):
        seen.update(json.loads(kwargs["input"]))
        stdout = (
            f"{mammalian_decima.RESPONSE_BEGIN}\n"
            '{"ok": true}\n'
            f"{mammalian_decima.RESPONSE_END}\n"
        )
        return subprocess.CompletedProcess(cmd, 0, stdout=stdout, stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)

    MammalianDecimaLoader(device=0).predict(
        "G" * 200, anchor_gene="ALB", metadata_h5ad="/m.h5ad", genome_fasta="/g.fa"
    )
    assert seen["device"] == "cuda:0"

    MammalianDecimaLoader(device="cpu").predict(
        "G" * 200,
        anchor_gene="ALB",
        device="cuda:1",
        metadata_h5ad="/m.h5ad",
        genome_fasta="/g.fa",
    )
    assert seen["device"] == "cuda:1"


def test_load_fails_fast_when_decima_not_importable_here(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``load()`` is the in-process path; it cannot work without the package."""
    from agenticcre.oracles import DecimaEnvUnavailable, MammalianDecimaLoader
    from agenticcre.oracles import mammalian_decima

    monkeypatch.setattr(mammalian_decima, "decima_importable", lambda: False)
    monkeypatch.setenv("CONDA_DEFAULT_ENV", "gReLu")

    with pytest.raises(DecimaEnvUnavailable, match="gReLu-decima-hf"):
        MammalianDecimaLoader().load()


def test_loader_rejects_mouse() -> None:
    from agenticcre.oracles import MammalianDecimaLoader

    with pytest.raises(ValueError, match="mouse Decima"):
        MammalianDecimaLoader(organism="mouse")


def test_predict_rejects_unknown_kwargs() -> None:
    """Silently swallowing **kwargs is how a wrong-API call goes unnoticed."""
    from agenticcre.oracles import MammalianDecimaLoader

    with pytest.raises(TypeError, match="unexpected keyword"):
        MammalianDecimaLoader().predict("G" * 200, anchor_gene="ALB", bogus=1)


@pytest.mark.parametrize("reference_delta", [False, True])
def test_all_heads_prediction_is_strict_json_without_background(
    in_process_decima: RecordingModel, reference_delta: bool
) -> None:
    from agenticcre.oracles import MammalianDecimaLoader
    result = MammalianDecimaLoader(device="cpu").predict(
        "G" * 200, celltypes=list(dict.fromkeys(_task_table()["cell_type"])),
        anchor_gene="ALB", metadata_h5ad="/cache/metadata.h5ad", genome_fasta="/genome.fa",
        include_reference_delta=reference_delta, return_tracks=True,
    )
    json.dumps(result, allow_nan=False)
    summary = result["summary"]
    assert len(result["track_predictions"]) == N_TASKS
    assert summary["target"]["n_tracks"] == N_TASKS
    assert summary["background"] == {"n_tracks": 0, "mean": None, "std": None, "min": None, "max": None}
    assert summary["gap"] is None
    assert summary["comparison_available"] is False
    assert "no background" in summary["comparison_unavailable_reason"]
    if reference_delta:
        assert result["reference_summary"]["comparison_available"] is False


def test_summarise_single_head_has_no_background():
    import numpy as np
    import pandas as pd
    from agenticcre.oracles._decima_worker import summarise
    result = summarise(np.array([1.]), pd.DataFrame({"cell_type": ["a"]}), [0])
    assert result["target"]["mean"] == 1
    assert result["gap"] is None
    json.dumps(result, allow_nan=False)


def test_public_predict_uses_fetched_hg38_without_lab_configuration(
    in_process_decima, monkeypatch, tmp_path
):
    from agenticcre import paths as manifest_paths
    from agenticcre.data import paths as data_paths
    from agenticcre.oracles import MammalianDecimaLoader, _decima_worker
    monkeypatch.setenv("AGENTICCRE_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("AGENTICCRE_HG38_FASTA", raising=False)
    monkeypatch.setattr(data_paths, "_local_config", lambda: {})
    monkeypatch.setattr(data_paths, "_shared_config", lambda: {})
    fasta = manifest_paths.cache_path("human_grch38_fasta")
    fasta.parent.mkdir(parents=True)
    fasta.write_text(">chr1\nACGT\n")
    original = _decima_worker.build_one_hot
    seen = []
    def recording_build(result, gene, genome_fasta, **kwargs):
        seen.append(genome_fasta)
        return original(result, gene, genome_fasta, **kwargs)
    monkeypatch.setattr(_decima_worker, "build_one_hot", recording_build)
    result = MammalianDecimaLoader(device="cpu").predict(
        "G" * 200, celltypes=["hepatocyte"], anchor_gene="ALB",
        metadata_h5ad="/cache/metadata.h5ad")
    assert result["ok"] is True
    assert seen == [str(fasta)]
