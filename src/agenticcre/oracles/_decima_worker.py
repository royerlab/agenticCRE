"""Out-of-process worker that runs the real Decima forward pass.

The mammalian Decima oracle is only importable inside the isolated
``gReLu-decima-hf`` conda env (``decima`` 0.7.2 + torch 2.13).  The MCP servers
and the rest of AgenticCRE run in ``gReLu``, where ``importlib.util.find_spec
("decima")`` returns ``None``.  This module is the bridge: it is invoked as

    conda run -n gReLu-decima-hf python -m agenticcre.oracles._decima_worker

with a JSON request on stdin and a sentinel-framed JSON response on stdout.

**Nothing at module import time may touch ``decima``, ``torch`` or ``grelu``** --
this file is imported by :mod:`agenticcre.oracles.mammalian_decima` inside the
``gReLu`` env purely to reuse :func:`run_request` on the in-process path.  All
heavy imports are function-local.

Decima semantics (differs from the zebrafish reporter oracle)
------------------------------------------------------------
Decima consumes a ``(B, 5, 524288)`` tensor -- 4 one-hot channels plus a gene
mask channel -- anchored on a *named gene*, and predicts that gene's per-track
pseudobulk expression across 8,856 cell-type/tissue/study tracks.  So a
mammalian "element design" run measures how splicing a candidate enhancer into
the locus changes expression of a chosen endogenous anchor gene.  The 5th
channel marks the *gene body*, not the insert.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

# Framing markers.  torch/lightning/genomepy all scribble on stdout, so the
# response is delimited rather than assumed to be the only thing there.
RESPONSE_BEGIN = "<<<AGENTICCRE_DECIMA_JSON_BEGIN>>>"
RESPONSE_END = "<<<AGENTICCRE_DECIMA_JSON_END>>>"

DECIMA_CONTEXT_SIZE = 524_288
#: Column of ``model.data_params['tasks']`` used to group the 8,856 tracks.
DEFAULT_CELLTYPE_COLUMN = "cell_type"


class DecimaWorkerError(RuntimeError):
    """Raised for user-correctable problems (bad gene, bad celltype, bad offset)."""


# --------------------------------------------------------------------------
# metadata / model loading
# --------------------------------------------------------------------------


def _load_result(metadata_h5ad: str) -> Any:
    """Build a :class:`DecimaResult` without materialising the 3.27 GB h5ad.

    ``DecimaResult.load()`` reads ``X`` plus five ``(8856, 18457)`` float32
    layers.  Only ``.var`` (gene anchoring table) and ``.obs`` (track table) are
    needed for prediction, so read backed and copy those two frames (~2.7 s).
    """
    import anndata

    backed = anndata.read_h5ad(metadata_h5ad, backed="r")
    slim = anndata.AnnData(X=None, var=backed.var.copy(), obs=backed.obs.copy())
    from decima.core.result import DecimaResult

    return DecimaResult(slim)


def _load_model(checkpoint_path: str, device: str) -> Any:
    """Load a Decima ``LightningModel`` from ``.safetensors`` (preferred) or ``.ckpt``.

    ``load_from_checkpoint`` fails on ``rep0.ckpt`` under torch >= 2.6 because the
    checkpoint pickles ``numpy.core.multiarray._reconstruct`` and ``torch.load``
    now defaults to ``weights_only=True``.  The sibling ``rep0.safetensors``
    carries the same weights *and* the task table in its metadata header, so it
    is the default.  ``.ckpt`` stays selectable and is loaded with the
    ``weights_only=False`` escape hatch.
    """
    from decima.model.lightning import LightningModel

    lowered = checkpoint_path.lower()
    if lowered.endswith((".safetensor", ".safetensors")):
        model = LightningModel.load_safetensor(checkpoint_path, device=device)
    else:
        model = _load_checkpoint_weights_only_false(LightningModel, checkpoint_path)
    model.eval()
    if hasattr(model, "to"):
        model.to(device)
    return model


def _load_checkpoint_weights_only_false(lightning_cls: Any, path: str) -> Any:
    """``load_from_checkpoint`` with torch's ``weights_only`` guard relaxed.

    torch >= 2.6 flipped ``torch.load(weights_only=)`` to ``True``; Decima's
    ``.ckpt`` files contain numpy objects and therefore raise
    ``_pickle.UnpicklingError: Unsupported global: numpy.core.multiarray.
    _reconstruct``.  Prefer ``safe_globals`` (keeps the allowlist semantics);
    fall back to patching the default only if that context manager is absent.
    """
    import torch

    numpy_globals: List[Any] = []
    try:
        import numpy as _np

        numpy_globals = [_np.core.multiarray._reconstruct, _np.ndarray, _np.dtype]
    except Exception:  # pragma: no cover - numpy layout dependent
        numpy_globals = []

    safe_globals = getattr(torch.serialization, "safe_globals", None)
    if safe_globals is not None and numpy_globals:
        try:
            with safe_globals(numpy_globals):
                return lightning_cls.load_from_checkpoint(path)
        except Exception:
            pass  # fall through to the explicit weights_only=False path

    original_load = torch.load

    def _patched_load(*args: Any, **kwargs: Any) -> Any:
        kwargs["weights_only"] = False
        return original_load(*args, **kwargs)

    torch.load = _patched_load  # type: ignore[assignment]
    try:
        return lightning_cls.load_from_checkpoint(path)
    finally:
        torch.load = original_load  # type: ignore[assignment]


def _task_frame(model: Any) -> Any:
    """The 8,856 x 12 track table, read straight out of the checkpoint header."""
    import pandas as pd

    tasks = getattr(model, "data_params", {}).get("tasks")
    if tasks is None:
        raise DecimaWorkerError(
            "Loaded Decima model exposes no data_params['tasks'] table; cannot "
            "map predictions back to cell types."
        )
    frame = pd.DataFrame(tasks)
    for column in frame.select_dtypes(include="object").columns:
        frame[column] = frame[column].astype(str).str.strip()
    return frame


# --------------------------------------------------------------------------
# celltype resolution
# --------------------------------------------------------------------------


def resolve_celltypes(
    task_df: Any,
    celltypes: Optional[Sequence[Any]],
    column: str = DEFAULT_CELLTYPE_COLUMN,
) -> Tuple[List[int], List[str]]:
    """Map requested cell-type labels (or integer indices) to track indices.

    Decima's 201 ``cell_type`` values are a *mixed* vocabulary -- some CL
    canonical (``CD8-positive, alpha-beta T cell``), some atlas native
    (``Amygdala excitatory``, ``Keratinocyte 1``), some informal (``type II
    pneumocyte``).  They are **not** the CELLxGENE Census CL vocabulary, so the
    Census canonicalisation table does not transfer.  Matching is therefore
    exact -> case-insensitive -> substring, and an unmatched label is a hard
    error listing real candidates rather than a silent empty selection.
    """
    if not celltypes:
        return [], []
    if column not in task_df.columns:
        raise DecimaWorkerError(
            f"Track table has no {column!r} column; available: {list(task_df.columns)}"
        )

    labels = task_df[column].astype(str)
    lowered = labels.str.lower()
    indices: List[int] = []
    matched: List[str] = []

    for requested in celltypes:
        if isinstance(requested, int) or (
            isinstance(requested, str) and requested.isdigit()
        ):
            position = int(requested)
            if not 0 <= position < len(task_df):
                raise DecimaWorkerError(
                    f"Track index {position} out of range (0..{len(task_df) - 1})."
                )
            indices.append(position)
            matched.append(str(labels.iloc[position]))
            continue

        text = str(requested).strip()
        hits = task_df.index[labels == text].tolist()
        if not hits:
            hits = task_df.index[lowered == text.lower()].tolist()
        if not hits:
            hits = task_df.index[lowered.str.contains(text.lower(), regex=False)].tolist()
        if not hits:
            candidates = sorted(
                {
                    label
                    for label in labels.unique()
                    if any(word and word in label.lower() for word in text.lower().split())
                }
            )[:10]
            raise DecimaWorkerError(
                f"Cell type {text!r} does not match any of Decima's "
                f"{labels.nunique()} {column} labels. Decima uses a mixed "
                "atlas vocabulary, not the Census CL vocabulary. "
                f"Near candidates: {candidates or 'none'}. "
                "Call list_celltypes to browse the full vocabulary."
            )
        indices.extend(int(i) for i in hits)
        matched.extend(str(labels.iloc[int(i)]) for i in hits)

    ordered = sorted(set(indices))
    return ordered, matched


# --------------------------------------------------------------------------
# gene-anchored context construction
# --------------------------------------------------------------------------


def _anchor_tss(gene_meta: Any) -> int:
    """Transcription start site in genomic coordinates.

    ``+`` strand anchors on ``gene_start`` (``gene_mask_start = gene_start -
    start``); ``-`` strand anchors on ``gene_end`` (``end - gene_end ==
    gene_mask_start``, verified on STRADA).
    """
    return int(gene_meta.gene_start if gene_meta.strand == "+" else gene_meta.gene_end)


def element_genomic_span(
    gene_meta: Any, insert_offset_bp: int, element_length: int
) -> Tuple[int, int]:
    """Genomic ``(start_1based, end_1based_inclusive)`` for a spliced element.

    ``insert_offset_bp`` is signed and expressed in *transcription* orientation
    (negative = upstream of the TSS), matching how a biologist describes an
    enhancer position.  On the ``-`` strand that maps to the opposite genomic
    direction, so the element is mirrored.
    """
    tss = _anchor_tss(gene_meta)
    if gene_meta.strand == "+":
        start = tss + int(insert_offset_bp)
    else:
        start = tss - int(insert_offset_bp) - int(element_length) + 1
    return start, start + int(element_length) - 1


def build_one_hot(
    result: Any,
    gene: str,
    genome_fasta: str,
    element: Optional[str] = None,
    insert_offset_bp: int = -10_000,
) -> Tuple[Any, Any, Dict[str, Any]]:
    """Return ``(one_hot (4, 524288), mask (1, 524288), provenance)``.

    ``element=None`` yields the untouched reference window.  Otherwise the
    element is spliced in as an equal-length substitution via a single
    ``{chrom, pos, ref, alt}`` variant, which keeps the window at exactly
    524,288 bp and leaves the gene mask untouched.
    """
    gene_meta = result.get_gene_metadata(gene)
    provenance: Dict[str, Any] = {
        "anchor_gene": gene,
        "chrom": str(gene_meta.chrom),
        "window_start": int(gene_meta.start),
        "window_end": int(gene_meta.end),
        "strand": str(gene_meta.strand),
        "tss": _anchor_tss(gene_meta),
        "gene_mask_start": int(gene_meta.gene_mask_start),
        "gene_mask_end": int(gene_meta.gene_mask_end),
    }

    # Held-out correlation for this gene. Decima models some genes badly, and a
    # low-pearson anchor produces a confidently wrong cell-type ranking (e.g.
    # SFTPC = 0.128 vs ALB = 0.622; dataset q25 = 0.528). Surface it rather than
    # letting the caller read the ranking at face value.
    pearson = getattr(gene_meta, "pearson", None)
    if pearson is not None:
        try:
            pearson_value = float(pearson)
        except (TypeError, ValueError):
            pearson_value = float("nan")
        if pearson_value == pearson_value:  # not NaN
            provenance["anchor_gene_pearson"] = pearson_value
            provenance["anchor_gene_low_confidence"] = pearson_value < 0.5277
            if pearson_value < 0.5277:
                provenance["anchor_gene_warning"] = (
                    f"{gene} has held-out pearson {pearson_value:.3f}, below the "
                    "dataset 25th percentile (0.528). Decima predicts this gene "
                    "poorly, so the cell-type ranking may be unreliable. Prefer a "
                    "better-modelled marker gene for the target cell type."
                )

    if element is None:
        one_hot, mask = result.prepare_one_hot(gene, variants=None, genome=genome_fasta)
        provenance.update({"edited": False, "bases_changed": 0})
        return one_hot, mask, provenance

    element = element.strip().upper()
    if not element:
        raise DecimaWorkerError("element sequence is empty")
    invalid = set(element) - set("ACGTN")
    if invalid:
        raise DecimaWorkerError(f"element contains non-DNA characters: {sorted(invalid)}")

    start, end = element_genomic_span(gene_meta, insert_offset_bp, len(element))
    # SeqBuilder.inject only warns and silently skips an out-of-window variant,
    # which would return a prediction identical to reference with no error.
    if start < int(gene_meta.start) + 1 or end > int(gene_meta.end):
        raise DecimaWorkerError(
            f"Element span {gene_meta.chrom}:{start}-{end} falls outside the "
            f"524,288 bp window for {gene} "
            f"({gene_meta.chrom}:{int(gene_meta.start) + 1}-{int(gene_meta.end)}). "
            f"insert_offset_bp={insert_offset_bp} with element_length="
            f"{len(element)} is unreachable; Decima would silently ignore it. "
            "Choose an offset inside the window."
        )

    from grelu.sequence.format import intervals_to_strings

    ref_span = intervals_to_strings(
        {"chrom": str(gene_meta.chrom), "start": start - 1, "end": end},
        genome=genome_fasta,
    )
    if isinstance(ref_span, list):
        ref_span = ref_span[0]
    ref_span = str(ref_span).upper()
    if len(ref_span) != len(element):
        raise DecimaWorkerError(
            f"Reference span length {len(ref_span)} != element length {len(element)}"
        )

    variant = {
        "chrom": str(gene_meta.chrom),
        "pos": int(start),
        "ref": ref_span,
        "alt": element,
    }
    one_hot, mask = result.prepare_one_hot(
        gene, variants=[variant], genome=genome_fasta
    )
    reference_one_hot, _ = result.prepare_one_hot(
        gene, variants=None, genome=genome_fasta
    )

    import torch

    bases_changed = int(
        (one_hot.argmax(0) != reference_one_hot.argmax(0)).sum().item()
    )
    expected_mismatch = sum(1 for a, b in zip(ref_span, element) if a != b)
    if expected_mismatch > 0 and bases_changed == 0:
        # Exactly the silent-no-op failure mode the guard above is meant to stop.
        raise DecimaWorkerError(
            f"Splice produced an identical window ({bases_changed} bases changed) "
            f"even though ref and alt differ at {expected_mismatch} positions. "
            "The variant was silently dropped -- refusing to return a "
            "reference prediction mislabelled as an edit."
        )
    del torch

    provenance.update(
        {
            "edited": True,
            "element_length": len(element),
            "insert_offset_bp": int(insert_offset_bp),
            "element_chrom_start": int(start),
            "element_chrom_end": int(end),
            "bases_changed": bases_changed,
            "expected_mismatch": expected_mismatch,
            "distance_to_tss_bp": int(insert_offset_bp),
        }
    )
    return one_hot, mask, provenance


def forward(model: Any, one_hot: Any, mask: Any, device: str) -> Any:
    """Stack seq + gene mask into ``(1, 5, 524288)`` and run the model.

    Returns a 1-D ``(8856,)`` numpy array of per-track predictions.
    """
    import torch

    x = torch.vstack([one_hot, mask]).unsqueeze(0).float().to(device)
    with torch.no_grad():
        y = model(x)
    y = y.detach().cpu()

    # Decima returns (B, n_tasks, 1); this helper feeds exactly one sequence, so
    # the result must reduce to (n_tasks,). Squeeze explicitly and reject
    # anything unexpected -- a `while y.ndim > 1` loop silently spins forever on
    # a batched (B>1, n_tasks) tensor, because squeeze(0) is a no-op there.
    if y.ndim == 3:
        if y.shape[-1] != 1:
            raise DecimaWorkerError(
                f"Unexpected Decima output shape {tuple(y.shape)}; expected "
                "(B, n_tasks, 1)."
            )
        y = y.squeeze(-1)
    if y.ndim == 2:
        if y.shape[0] != 1:
            raise DecimaWorkerError(
                f"Unexpected Decima batch dimension {y.shape[0]}; forward() "
                "evaluates exactly one sequence."
            )
        y = y.squeeze(0)
    if y.ndim != 1:
        raise DecimaWorkerError(
            f"Could not reduce Decima output to a per-track vector; got shape "
            f"{tuple(y.shape)}."
        )
    return y.numpy()


# --------------------------------------------------------------------------
# summarisation
# --------------------------------------------------------------------------


def summarise(
    predictions: Any,
    task_df: Any,
    target_indices: Sequence[int],
    celltype_column: str = DEFAULT_CELLTYPE_COLUMN,
) -> Dict[str, Any]:
    """Aggregate the 8,856 track vector into a per-cell-type vector plus T/B stats."""
    import numpy as np

    values = np.asarray(predictions, dtype=float).ravel()
    grouped = (
        task_df.assign(_pred=values)
        .groupby(celltype_column, sort=True)["_pred"]
        .mean()
    )
    celltype_labels = [str(label) for label in grouped.index.tolist()]
    celltype_values = [float(v) for v in grouped.to_numpy()]

    summary: Dict[str, Any] = {
        "n_tracks": int(values.size),
        "n_celltypes": len(celltype_labels),
        "celltype_labels": celltype_labels,
        "celltype_predictions": celltype_values,
        "all_tracks": {
            "mean": float(values.mean()),
            "std": float(values.std()),
            "min": float(values.min()),
            "max": float(values.max()),
        },
        "celltype_vector_stats": {
            "mean": float(np.mean(celltype_values)),
            "std": float(np.std(celltype_values)),
            "min": float(np.min(celltype_values)),
            "max": float(np.max(celltype_values)),
        },
    }

    if len(target_indices):
        target_mask = np.zeros(values.size, dtype=bool)
        target_mask[list(target_indices)] = True
        target = values[target_mask]
        background = values[~target_mask]
        summary["target"] = {
            "n_tracks": int(target.size),
            "mean": float(target.mean()),
            "std": float(target.std()),
            "min": float(target.min()),
            "max": float(target.max()),
            "track_indices": [int(i) for i in target_indices],
        }
        summary["background"] = {
            "n_tracks": int(background.size),
            "mean": float(background.mean()) if background.size else None,
            "std": float(background.std()) if background.size else None,
            "min": float(background.min()) if background.size else None,
            "max": float(background.max()) if background.size else None,
        }
        summary["comparison_available"] = bool(background.size)
        summary["comparison_unavailable_reason"] = (
            None if background.size else "All tracks selected; no background tracks remain."
        )
        summary["gap"] = float(target.mean() - background.mean()) if background.size else None
    return summary


# --------------------------------------------------------------------------
# request handling
# --------------------------------------------------------------------------


def run_request(request: Dict[str, Any]) -> Dict[str, Any]:
    """Execute one worker request.  Runs in whichever env can import ``decima``."""
    op = request.get("op", "predict")
    if op == "probe":
        import decima  # noqa: F401
        import torch

        return {
            "ok": True,
            "op": "probe",
            "decima_version": getattr(decima, "__version__", "unknown"),
            "torch_version": torch.__version__,
            "cuda_available": bool(torch.cuda.is_available()),
        }

    if op not in {"predict", "list_celltypes"}:
        raise DecimaWorkerError(f"Unknown op {op!r}")

    checkpoint_path = request["checkpoint_path"]
    device = request.get("device", "cpu")
    model = _load_model(checkpoint_path, device)
    task_df = _task_frame(model)
    celltype_column = request.get("celltype_column", DEFAULT_CELLTYPE_COLUMN)

    if op == "list_celltypes":
        labels = sorted(task_df[celltype_column].astype(str).unique().tolist())
        counts = task_df[celltype_column].astype(str).value_counts().to_dict()
        return {
            "ok": True,
            "op": "list_celltypes",
            "celltype_column": celltype_column,
            "n_tracks": int(len(task_df)),
            "n_celltypes": len(labels),
            "celltypes": labels,
            "track_counts": {str(k): int(v) for k, v in counts.items()},
            "columns": list(task_df.columns),
        }

    metadata_h5ad = request["metadata_h5ad"]
    genome_fasta = request["genome_fasta"]
    gene = request["anchor_gene"]

    result = _load_result(metadata_h5ad)
    if gene not in set(result.genes):
        import difflib

        near = difflib.get_close_matches(gene, list(result.genes), n=8, cutoff=0.6)
        raise DecimaWorkerError(
            f"Anchor gene {gene!r} is not among Decima's {len(result.genes)} "
            f"modelled genes (the model covers a curated subset, not all of "
            f"Ensembl). Closest available: {near or 'none'}."
        )

    target_indices, matched_labels = resolve_celltypes(
        task_df, request.get("celltypes"), celltype_column
    )

    one_hot, mask, provenance = build_one_hot(
        result,
        gene,
        genome_fasta,
        element=request.get("sequence"),
        insert_offset_bp=int(request.get("insert_offset_bp", -10_000)),
    )
    predictions = forward(model, one_hot, mask, device)

    response: Dict[str, Any] = {
        "ok": True,
        "op": "predict",
        "device": device,
        "checkpoint_path": checkpoint_path,
        "context": provenance,
        "celltypes_requested": [str(c) for c in (request.get("celltypes") or [])],
        "celltypes_matched": matched_labels,
        "summary": summarise(predictions, task_df, target_indices, celltype_column),
    }

    if request.get("include_reference_delta") and request.get("sequence") is not None:
        ref_one_hot, ref_mask, _ = build_one_hot(
            result, gene, genome_fasta, element=None
        )
        ref_predictions = forward(model, ref_one_hot, ref_mask, device)
        response["reference_summary"] = summarise(
            ref_predictions, task_df, target_indices, celltype_column
        )
        import numpy as np

        delta = np.asarray(predictions) - np.asarray(ref_predictions)
        response["delta"] = {
            "max_abs": float(np.abs(delta).max()),
            "mean": float(delta.mean()),
        }
        if target_indices:
            response["delta"]["target_mean"] = float(delta[list(target_indices)].mean())

    if request.get("return_tracks"):
        response["track_predictions"] = [float(v) for v in predictions]
        response["track_names"] = [str(n) for n in task_df["name"].tolist()]

    return response


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Decima out-of-process worker")
    parser.add_argument("--request-file", default=None)
    parser.add_argument("--response-file", default=None)
    args = parser.parse_args(argv)

    raw = (
        open(args.request_file, "r", encoding="utf-8").read()
        if args.request_file
        else sys.stdin.read()
    )
    try:
        request = json.loads(raw)
    except Exception as exc:
        payload: Dict[str, Any] = {
            "ok": False,
            "error": f"invalid JSON request: {exc}",
            "error_type": "ValueError",
        }
    else:
        # torch/lightning/genomepy print progress bars and banners on stdout;
        # keep the response channel clean by pushing all of that to stderr.
        noise = io.StringIO()
        try:
            with contextlib.redirect_stdout(noise):
                payload = run_request(request)
        except Exception as exc:
            import traceback

            payload = {
                "ok": False,
                "error": str(exc),
                "error_type": type(exc).__name__,
                "traceback": traceback.format_exc(),
            }
        captured = noise.getvalue()
        if captured:
            sys.stderr.write(captured)

    serialised = json.dumps(payload)
    if args.response_file:
        with open(args.response_file, "w", encoding="utf-8") as handle:
            handle.write(serialised)
    sys.stdout.write(f"\n{RESPONSE_BEGIN}\n{serialised}\n{RESPONSE_END}\n")
    sys.stdout.flush()
    return 0 if payload.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
