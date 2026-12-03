"""
gReLU Tool Wrappers for Human + Mouse Sequence Predictions.

Wraps the Genentech gReLU library (https://genentech.github.io/gReLU/) for use in
agenticCRE. Supports three HuggingFace-hosted models in this MVP:

- Borzoi (`Genentech/borzoi-model`) — human (7,611 tracks) + mouse (2,608 tracks),
  524kb context window, RNA-seq + ATAC + CAGE + ChIP + DNase at 32bp resolution.
- Human MPRA-Gosai-2024 (`Genentech/human-mpra-gosai-2024-model`) — K562/HepG2/
  SKNSH MPRA log2FC, 200bp element. Replaces the earlier CODA/Malinois integration.
- Human ATAC-CATlas (`Genentech/human-atac-catlas-model`) — 204 human cell types,
  binary chromatin accessibility.

A checkpoint that is not one of those three is registered through
`agenticcre.tools.custom_models`, either in `configs/custom_models.yaml` or by
calling `register_custom_model`. `GReLUTools` resolves the built-in registry
below first, then the custom one, so the built-in entries never change.

See `docs/reference/grelu-doc.md` for the full reference and
`docs/reference/custom-models.md` for registration.

Env prep (HPC):
    module load anaconda
    conda activate gReLu
    # Required — R's libstdc++ in the default LD_LIBRARY_PATH masks the conda env's:
    export LD_LIBRARY_PATH="${CONDA_PREFIX}/lib:/usr/lib/jvm/jre/lib/amd64/server:/usr/lib/jvm/jre/amd64"

Decima is **not wired** here (PyPI `decima` pins gReLU <=1.0.10 which breaks the HF
zoo). For Decima-human use a separate conda env; Decima-zebrafish remains the
existing `zebrafish_decima_tools.py` path.
"""

from __future__ import annotations

import csv
from contextlib import contextmanager
import os
import time
import warnings
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np


@contextmanager
def _grelu_checkpoint_safe_globals(torch_module):
    """Allow the NumPy metadata serialized by public gReLU Lightning checkpoints.

    PyTorch 2.6 defaults to weights-only checkpoint loading. Older gReLU
    checkpoints store NumPy arrays in their metadata, so allow only NumPy's
    reconstruction and dtype classes while the checkpoint is loaded. Any other
    global remains subject to PyTorch's default rejection. Torch versions that
    predate the safe-global API retain their existing loader behavior.
    """
    serialization = torch_module.serialization
    safe_globals = getattr(serialization, "safe_globals", None)
    get_safe_globals = getattr(serialization, "get_safe_globals", None)
    if not callable(safe_globals) or not callable(get_safe_globals):
        yield
        return

    import numpy as np

    # NumPy 1.26 also exposes an internal `_core` compatibility shim, but it
    # lacks `multiarray`; NumPy 2.x moved the implementation there.
    numpy_core = getattr(np, "_core", None)
    if numpy_core is None or not hasattr(numpy_core, "multiarray"):
        numpy_core = np.core
    reconstruct = numpy_core.multiarray._reconstruct
    reconstruct_names = {
        "numpy.core.multiarray._reconstruct",
        f"{reconstruct.__module__}.{reconstruct.__name__}",
    }
    # Named aliases were added to the public API in Torch 2.6. On 2.5 and
    # earlier, safe_globals expects callable/class entries only; the callable's
    # own module name is correct for NumPy 1.x checkpoints. Keep the canonical
    # legacy alias for Torch 2.6+ so NumPy 2 can read older NumPy 1 metadata.
    torch_version = getattr(torch_module, "__version__", "0")
    try:
        version_parts = tuple(
            int(part) for part in torch_version.split("+", 1)[0].split(".")[:2]
        )
    except (AttributeError, TypeError, ValueError):
        version_parts = (0, 0)
    reconstruct_entries = (
        [(reconstruct, name) for name in sorted(reconstruct_names)]
        if version_parts >= (2, 6)
        else [reconstruct]
    )
    allowed = [*reconstruct_entries, np.ndarray, np.dtype, type(np.dtype(np.float32))]
    # `safe_globals.__exit__` removes entries it receives, including ones a
    # caller had already registered. Add only the entries this context owns so
    # nested or process-wide caller allowlists remain intact after loading.
    caller_globals = get_safe_globals()
    scoped_globals = [entry for entry in allowed if entry not in caller_globals]
    with safe_globals(scoped_globals):
        yield


def resolve_grelu_device(device: Optional[Union[str, int]] = None) -> Union[str, int]:
    """Resolve on the execution host; gReLU accepts CPU or a CUDA index.

    Explicit CPU never probes or initializes CUDA. Normalize aliases so caches
    cannot reuse a model loaded on a different device.
    """
    if device is None or device == "auto":
        import torch
        return 0 if torch.cuda.is_available() else "cpu"
    if isinstance(device, str):
        device = device.lower().strip()
        if device == "cpu":
            return "cpu"
        if device == "cuda":
            return 0
        if device.startswith("cuda:") and device[5:].isdigit():
            return int(device[5:])
    if isinstance(device, int) and not isinstance(device, bool) and device >= 0:
        return device
    raise ValueError("device must be 'auto', 'cpu', 'cuda', 'cuda:N', or a non-negative GPU index")


def _ensure_cuda_alloc_conf() -> None:
    """Default the CUDA allocator to expandable_segments to cut fragmentation.

    Large-context Borzoi (524 kb) ISM allocates and frees big activation
    tensors every iteration; expandable_segments lets those regions be reused
    instead of fragmenting, which helps the run fit on <141 GB GPUs.  An
    operator-set PYTORCH_CUDA_ALLOC_CONF is respected (setdefault).
    """
    os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")


# Set as early as possible — before any torch CUDA context is created.
_ensure_cuda_alloc_conf()

# Cap on grelu.design.evolve's batch_size for insertion-site (Borzoi 524 kb)
# models.  Their per-iteration batched forward pass on the 524 kb context
# otherwise allocates tens of GiB of VRAM (observed 32-64 GiB) and OOM-kills on
# all but a 141 GB h200.  Override via AGENTICCRE_BORZOI_EVOLVE_BATCH.
BORZOI_EVOLVE_BATCH_SIZE = max(1, int(os.environ.get("AGENTICCRE_BORZOI_EVOLVE_BATCH", "4")))

# How `aggregate_length` may collapse the length axis. Kept as a table so an
# unknown name fails loudly and so the rejection message is derived from the
# accepted set instead of restated. The three names match the `aggregate_length`
# enum the MCP prediction and mammalian servers publish.
_LENGTH_AGGFUNCS: Dict[str, Any] = {
    "sum": np.sum,
    "mean": np.mean,
    "max": np.max,
}

# How `on_aggfunc` / `off_aggfunc` collapse the target and off-target track
# sets. The four names are exactly what gReLU's `grelu.utils.get_aggfunc`
# accepts, so this table is neither wider nor narrower than the library it
# feeds. The values pool the reported trajectory on numpy.
_TASK_AGGFUNCS: Dict[str, Any] = {
    "sum": np.sum,
    "mean": np.mean,
    "max": np.max,
    "min": np.min,
}

# `truncated` carries a boolean and nothing that says what to do about it. It
# marks a payload that looks complete, so it ships a note that explains itself
# where it is read, the same shape as `mammalian_known_cres`'s `tss_note`.
# Neither the MCP tool description nor any skill tells an agent to read
# `truncated`, and a run has already missed it: a 200-row payload of 330
# matches was read as the complete set of skeletal-muscle tracks, and the run
# concluded "no RNA tracks" from it.
TRUNCATION_NOTE = (
    "TRUNCATED LIST. `tracks` holds returned_count of filtered_count matching "
    "tracks; the rest were cut by max_rows and are NOT in this payload. Do "
    "not conclude that a track type is absent from this model from these rows: "
    "raise max_rows, or narrow `contains` / `assay`, before making any claim "
    "about what the model does or does not cover."
)

# `unresolved_celltypes` carries a list of strings and nothing that says what
# the caller must not conclude from a panel that lost a label. The whole point
# of returning partial scores is that they do not describe the panel that was
# asked for, so the result says that where it is read.
PARTIAL_PANEL_NOTE = (
    "PARTIAL PANEL. `filtered` covers ONLY the celltype queries that matched a "
    "track. The queries in unresolved_celltypes matched nothing and were never "
    "scored, so this result does not describe the panel you asked for: do not "
    "report specificity, off-target activity or 'checked N cell types' over it. "
    "Find each missing label's real name with list_celltypes(contains=...) and "
    "re-run, or state in the report which cell types went unscored."
)


# Model registry: (model_short_name, organism) -> config
# seq_len is filled in at load time from model.data_params when None.
MODEL_REGISTRY: Dict[Tuple[str, str], Dict[str, Any]] = {
    ("borzoi", "human"): {
        "repo_id": "Genentech/borzoi-model",
        "filename": "human_rep0.ckpt",
        "genome": "hg38",
        "seq_len": 524288,
        "description": "Borzoi human (hg38) - 7,611 tracks: RNA-seq, ATAC, CAGE, ChIP, DNase",
        "needs_insertion_site": True,
    },
    ("borzoi", "mouse"): {
        "repo_id": "Genentech/borzoi-model",
        "filename": "mouse_rep0.ckpt",
        "genome": "mm10",
        "seq_len": 524288,
        "description": "Borzoi mouse (mm10) - 2,608 tracks: RNA-seq, ATAC, CAGE, ChIP, DNase",
        "needs_insertion_site": True,
    },
    ("catlas", "human"): {
        "repo_id": "Genentech/human-atac-catlas-model",
        "filename": "model.ckpt",
        "genome": "hg38",
        "seq_len": None,
        "description": "Human ATAC-CATlas - 204 cell types, binary accessibility",
        "needs_insertion_site": False,
    },
    ("mpra-gosai", "human"): {
        "repo_id": "Genentech/human-mpra-gosai-2024-model",
        "filename": "model.ckpt",
        "genome": "hg38",
        "seq_len": None,
        "description": "Human MPRA (Gosai 2024) - K562, HepG2, SKNSH log2FC",
        "needs_insertion_site": False,
    },
}


#: Per source, the config fields that identify the weights: ``(required,
#: optional)``. Only a model-zoo entry has a ``repo_id``, so reading that key
#: for every source crashed on a custom model and reading it with ``.get``
#: would record ``None`` as the origin of exactly the models whose origin is
#: least obvious. A local checkpoint is identified by its path and a factory by
#: its dotted path, and that is what the record names.
#:
#: The required fields are indexed directly. ``custom_models._normalise_entry``
#: refuses an entry that lacks them and ``load_model_from_config`` could not
#: open one either, so a missing required field is a broken registration rather
#: than a provenance gap to paper over.
_SOURCE_IDENTITY_FIELDS: Dict[str, Tuple[Tuple[str, ...], Tuple[str, ...]]] = {
    "huggingface": (("repo_id", "filename"), ()),
    "checkpoint": (("path",), ()),
    "factory": (("factory",), ("tasks_csv",)),
}


def list_registered_models(include_custom: bool = True) -> List[Dict[str, Any]]:
    """Return the model registry as a list of dicts for introspection.

    Custom checkpoints registered through
    `agenticcre.tools.custom_models` are included by default. Pass
    ``include_custom=False`` for the four built-in entries alone.
    """
    if include_custom:
        from agenticcre.tools.custom_models import list_all_models

        return list_all_models()
    return [
        {"model": m, "organism": o, **cfg}
        for (m, o), cfg in MODEL_REGISTRY.items()
    ]


class GReLUTools:
    """gReLU-backed prediction + optimization for a single (model, organism) pair."""

    def __init__(
        self,
        model: str = "mpra-gosai",
        organism: str = "human",
        device: Optional[Union[str, int]] = None,
    ):
        # The built-in registry above is consulted first and is never
        # overridden, so the four built-in pairs resolve as they always have.
        # A pair it does not hold is looked up among the custom registrations.
        from agenticcre.tools.custom_models import resolve_model_config

        self.model_name = model
        self.organism = organism
        self.config = resolve_model_config(model, organism)
        self.device = resolve_grelu_device(device)

        self._model = None
        self._tasks_df = None
        self._torch = None

    def weights_provenance(self) -> Dict[str, Any]:
        """Name where this model's weights came from.

        Every source reports ``source`` and ``registry_key``, plus the fields
        that identify the weights for that source: ``repo_id`` and ``filename``
        for the gReLU model zoo, ``path`` for a local checkpoint, ``factory``
        (and ``tasks_csv`` when one is declared) for a factory. A key that does
        not apply to the source is absent rather than ``None``: a null
        ``repo_id`` reads as "origin unknown", which is false and harder to
        notice than a missing key.

        ``registry_key`` is not redundant with ``factory`` or ``path``. Two
        registered models may share one factory and differ only in their task
        tables, so the dotted path alone does not say which model ran.
        """
        source = self.config.get("source", "huggingface")
        record: Dict[str, Any] = {
            "source": source,
            "registry_key": f"{self.model_name}/{self.organism}",
        }
        required, optional = _SOURCE_IDENTITY_FIELDS.get(source, ((), ()))
        for key in required:
            record[key] = self.config[key]
        for key in optional:
            if self.config.get(key) is not None:
                record[key] = self.config[key]
        return record

    def _source_phrase(self) -> str:
        """Render :meth:`weights_provenance` for a log line or an error message."""
        return ", ".join(
            f"{key}={value}" for key, value in self.weights_provenance().items()
        )

    def _load_model(self):
        if self._model is not None:
            return

        import torch
        import pandas as pd
        from agenticcre.tools.custom_models import load_model_from_config

        self._torch = torch

        label = f"{self.model_name}/{self.organism}"
        print(f"Loading gReLU model {label} ({self._source_phrase()}, device={self.device})...")
        with _grelu_checkpoint_safe_globals(self._torch):
            self._model = load_model_from_config(
                self.config, device=self.device, label=label,
            )
        self._model.eval()

        tasks = self._model.data_params.get("tasks")
        if tasks is None:
            raise ValueError(
                f"{label}: the loaded checkpoint carries no data_params['tasks'], "
                f"so its tracks have no names. Attach a task table to the "
                f"checkpoint, or declare 'tasks' in the custom-model config."
            )
        self._tasks_df = pd.DataFrame(tasks)

        if self.config.get("seq_len") is None:
            train_params = self._model.data_params.get("train") or {}
            if "seq_len" in train_params:
                self.config["seq_len"] = int(train_params["seq_len"])

        print(
            f"  Loaded. seq_len={self.config['seq_len']}, "
            f"tasks={len(self._tasks_df)}, columns={list(self._tasks_df.columns)}"
        )

    def list_celltypes(
        self,
        contains: Optional[str] = None,
        assay: Optional[str] = None,
        max_rows: int = 200,
    ) -> Dict[str, Any]:
        """Query the tasks DataFrame. `contains` substring-matches any string column.

        ``filtered_count`` counts the matches and ``returned_count`` counts the
        rows in ``tracks``; ``truncated`` says whether they differ. A run read a
        200-row payload of 330 matches as the complete set and concluded "no RNA
        skeletal-muscle tracks" from it, so a truncated payload also carries
        ``truncation_note``.
        """
        self._load_model()
        df = self._tasks_df

        if contains is not None:
            df = df[self._match_task_text(df, contains)]

        if assay is not None and "assay" in df.columns:
            df = df[
                df["assay"].astype(str).str.contains(assay, case=False, na=False, regex=False)
            ]

        tracks = df.head(max_rows)
        truncated = bool(len(df) > len(tracks))
        out: Dict[str, Any] = {
            "model": self.model_name,
            "organism": self.organism,
            "description": self.config["description"],
            "total_tracks": int(len(self._tasks_df)),
            "columns": list(self._tasks_df.columns),
            "filtered_count": int(len(df)),
            "returned_count": int(len(tracks)),
            "max_rows": int(max_rows),
            "truncated": truncated,
            "tracks": tracks.reset_index().rename(
                columns={"index": "track_idx"}
            ).to_dict(orient="records"),
        }
        # A bare `truncated: true` was missed once already. Say what it means
        # for a conclusion, in the payload, and only when it is true.
        if truncated:
            out["truncation_note"] = TRUNCATION_NOTE
        return out

    @staticmethod
    def _match_task_text(df, query: str, *, exact_first: bool = False) -> np.ndarray:
        """Match label text literally; punctuation is part of the label."""
        columns = df.select_dtypes(include=["object", "string", "category"]).columns
        mask = np.zeros(len(df), dtype=bool)
        if exact_first:
            for col in columns:
                mask |= df[col].astype(str).str.casefold().eq(query.casefold()).to_numpy()
            if mask.any():
                return mask
        for col in columns:
            mask |= df[col].astype(str).str.contains(
                query, case=False, na=False, regex=False
            ).to_numpy()
        return mask

    def _resolve_celltypes_partial(
        self, names_or_idx: List[Union[str, int]]
    ) -> Tuple[List[int], List[str]]:
        """Resolve as many queries as possible; report the rest.

        Returns ``(indices, unresolved)``. Labels match exact first, then as a
        literal substring. An out-of-range integer index and an empty query
        still raise, because both are caller errors rather than a vocabulary
        miss.

        A run asked for six labels, ran an 8.06 s forward pass, and returned
        only ``"No track matches celltype query 'T cell'"``. The five index
        sets that had resolved were discarded with it.
        """
        if not names_or_idx:
            return [], []
        self._load_model()
        df = self._tasks_df
        indices: List[int] = []
        unresolved: List[str] = []

        for item in names_or_idx:
            if isinstance(item, (int, np.integer)):
                idx = int(item)
                if idx < 0 or idx >= len(df):
                    raise ValueError(
                        f"Track index {idx} out of range (0..{len(df) - 1})"
                    )
                indices.append(idx)
                continue

            query = str(item).strip()
            if not query:
                raise ValueError("Celltype query must not be empty or whitespace.")
            mask = self._match_task_text(df, query, exact_first=True)
            found = df.index[mask].tolist()
            if not found:
                unresolved.append(str(item))
                continue
            indices.extend(found)

        return sorted(set(int(i) for i in indices)), unresolved

    def _resolve_celltypes(
        self, names_or_idx: List[Union[str, int]]
    ) -> List[int]:
        """Resolve indices or literal labels (exact first, substring fallback).

        Raises on the first unresolvable query. ``optimize_sequence`` uses this
        strict form on both its target and its off-target list, so an objective
        is never built over a panel that is missing a label the caller asked
        for. Callers that would rather keep the queries that did resolve use
        ``_resolve_celltypes_partial`` and read ``unresolved``.
        """
        indices, unresolved = self._resolve_celltypes_partial(names_or_idx)
        if unresolved:
            raise ValueError(
                f"No track matches celltype query {unresolved[0]!r} "
                f"(checked columns: {list(self._tasks_df.columns)})"
            )
        return indices

    def _pool_length_axis(
        self, preds: Any, aggregate_length: str = "sum"
    ) -> np.ndarray:
        """Collapse the length axis of a prediction block to ``(N, Tasks)``.

        The task axis is resolved against ``len(self._tasks_df)`` instead of
        assumed, and a block that matches no axis raises here. The invariant
        ``len(pooled) == len(self._tasks_df)`` was previously unenforced, so a
        block whose task count did not match the model's was pooled and
        returned as a plausible score: a 204-track CATlas call logged
        ``total_tracks: 1``, ``std: 0.0`` and no error, after which every
        explicit track index raised the bare
        ``"index 66 is out of bounds for axis 0 with size 1"``.

        A shape check alone cannot separate a correct block from an incorrect
        one of the same shape, so ``predict_activity`` also reports the
        checkpoint and the module file that served the numbers.

        Axis tie-break: a 3-D block whose axes 1 and 2 both equal the task
        count is read as ``(N, Tasks, Length)``, gReLU's documented order.
        """
        if aggregate_length not in _LENGTH_AGGFUNCS:
            raise ValueError(
                f"aggregate_length must be one of {sorted(_LENGTH_AGGFUNCS)}; "
                f"got {aggregate_length!r}"
            )
        aggfunc = _LENGTH_AGGFUNCS[aggregate_length]
        arr = np.asarray(preds)
        n_tasks = int(len(self._tasks_df))

        if arr.ndim == 2 and arr.shape[1] == n_tasks:
            return arr  # head with no length axis: already (N, Tasks)
        if arr.ndim == 3:
            if arr.shape[1] == n_tasks:
                return aggfunc(arr, axis=2)  # (N, Tasks, Length)
            if arr.shape[2] == n_tasks:
                return aggfunc(arr, axis=1)  # (N, Length, Tasks)
        raise ValueError(
            f"Cannot locate the task axis of a {self.model_name}/{self.organism} "
            f"prediction with shape {arr.shape}: no axis has length {n_tasks}, "
            f"the model's task count. Refusing to guess the axis order, because "
            f"a wrong guess returns a plausible score for the wrong quantity. "
            f"Check that the loaded checkpoint is the one you meant "
            f"({self._source_phrase()}) and that the serving module is "
            f"{os.path.abspath(__file__)}."
        )

    def _validate_sequence(self, sequence: str) -> str:
        """Validate sequence. Strict length check for context-dependent models."""
        seq = sequence.upper().strip()
        invalid = set(seq) - set("ACGTN")
        if invalid:
            raise ValueError(f"Invalid characters in sequence: {invalid}")

        if self.config.get("needs_insertion_site"):
            expected = self.config["seq_len"]
            if len(seq) != expected:
                raise ValueError(
                    f"Model {self.model_name}/{self.organism} expects sequences of "
                    f"length {expected} (524kb context). Got {len(seq)}bp. "
                    f"Wrap your designed element in genomic flanks via the construct "
                    f"registry (AAVS1 for human, Rosa26 for mouse) before calling this tool."
                )
        return seq

    def predict_activity(
        self,
        sequence: str,
        celltypes: Optional[List[Union[str, int]]] = None,
        aggregate_length: str = "sum",
    ) -> Dict[str, Any]:
        """Predict per-track activity for one sequence.

        ``total_tracks`` always equals the model's task count: the task axis is
        resolved, not assumed, and a block that matches no axis raises (see
        ``_pool_length_axis``). ``provenance`` names the checkpoint and the
        module file that produced the numbers, because a shape check alone
        cannot tell a correct block from an incorrect one of the same shape.
        Its shape follows the model's source: see :meth:`weights_provenance`.

        Celltype queries that match no track are listed in
        ``unresolved_celltypes`` and the queries that did resolve are still
        scored; a call where nothing resolves raises. This changes what the
        caller sees: one unmatched label used to discard the whole forward
        pass, and a caller that ignores ``unresolved_celltypes`` can now report
        over a panel missing cell types it believes it checked.
        ``optimize_sequence`` stays strict and raises on any unresolved label.
        """
        self._load_model()
        seq = self._validate_sequence(sequence)

        preds = self._model.predict_on_seqs([seq], device=self.device)
        pooled = self._pool_length_axis(preds, aggregate_length)[0]

        result: Dict[str, Any] = {
            "model": self.model_name,
            "organism": self.organism,
            "total_tracks": int(len(pooled)),
            "aggregate_length": aggregate_length,
            "provenance": {
                **self.weights_provenance(),
                "model_task_count": int(len(self._tasks_df)),
                "module_file": os.path.abspath(__file__),
            },
            "summary": {
                "mean": float(np.mean(pooled)),
                "max": float(np.max(pooled)),
                "min": float(np.min(pooled)),
                "std": float(np.std(pooled)),
            },
        }

        if celltypes:
            indices, unresolved = self._resolve_celltypes_partial(celltypes)
            if not indices:
                raise ValueError(
                    f"No track matches any celltype query in {list(celltypes)!r} "
                    f"(checked columns: {list(self._tasks_df.columns)})"
                )
            filtered = {}
            for idx in indices:
                row = self._tasks_df.iloc[idx]
                label_parts = []
                for col in ("sample", "name", "description", "assay"):
                    if col in row.index:
                        label_parts.append(str(row[col]))
                label = " | ".join(p for p in label_parts if p and p != "nan")
                key = f"[{idx}] {label}" if label else f"track_{idx}"
                filtered[key] = float(pooled[idx])
            result["filtered"] = filtered
            result["filtered_indices"] = indices
            if unresolved:
                result["unresolved_celltypes"] = unresolved
                # The scores that came back are real; the panel is not the one
                # the caller asked for. Say so next to the data.
                result["celltype_coverage_note"] = PARTIAL_PANEL_NOTE

        return result

    def optimize_sequence(
        self,
        target_celltypes: List[Union[str, int]],
        off_target_celltypes: Optional[List[Union[str, int]]] = None,
        start_sequence: Optional[str] = None,
        element_length: int = 200,
        element_window: Optional[Tuple[int, int]] = None,
        max_iterations: int = 100,
        objective: str = "difference",
        seed: Optional[int] = None,
        output_csv: Optional[str] = None,
        batch_size: int = 64,
        num_workers: int = 2,
        verbose: bool = True,
        on_aggfunc: str = "mean",
        off_aggfunc: str = "max",
    ) -> Dict[str, Any]:
        """Run ISM-based directed evolution on the element window.

        Uses `grelu.design.evolve(method="ism")` under the hood with a
        `Specificity` prediction transform. Post-processes the returned
        DataFrame into a CSV matching `agenticcre/cli/ism_viewer.py` schema.

        ``on_aggfunc`` / ``off_aggfunc`` collapse the target and off-target
        track sets and decide what ISM optimises. They were hardcoded "mean" /
        "max" and named nowhere in the result, so a reported
        ``best_score -1831.4776 = 2550.80 - 4382.28`` could not be reproduced
        from its own payload. They are caller-settable now and echoed in the
        result and in every trajectory CSV row, so two runs of this tool that
        optimise different objectives can be told apart.

        The defaults do not move. ``mean`` on the target is a soft AND over
        the target set: a target set such as ["V Cardiomyocyte",
        "A Cardiomyocyte"] on the unstranded 204-cell-type CATlas model means
        "both chambers must rise". ``on_aggfunc="max"`` turns that into
        "either chamber suffices", which fits a +/- strand pair of one
        experiment and not two distinct cell types. Choose per call.

        Both target and off-target labels resolve strictly: a label that
        matches no track raises, so an objective is never built over a panel
        that silently lost a cell type.
        """
        for _name, _value in (("on_aggfunc", on_aggfunc), ("off_aggfunc", off_aggfunc)):
            if _value not in _TASK_AGGFUNCS:
                raise ValueError(
                    f"{_name} must be one of {sorted(_TASK_AGGFUNCS)}; got {_value!r}"
                )
        # All SDK/MCP routes, including mammalian and generic dispatchers,
        # converge here. Enforce cost ceilings before loading a model.
        from agenticcre.sdk.tools._opt_cap import clamp_opt_iterations

        objective_requested = objective
        objective_warning = None
        if objective == "log_gap":
            objective = "difference"
            objective_warning = (
                "gReLU objective='log_gap' is a deprecated alias for 'difference': "
                "T - B on native model outputs, without taking logarithms. "
                "Scores are unchanged. Use objective='difference'. "
                "Zebrafish Decima log_gap remains a distinct logarithmic objective."
            )
            warnings.warn(objective_warning, DeprecationWarning, stacklevel=2)
        if objective not in {"difference", "fold_change"}:
            raise ValueError(
                f"objective must be 'difference' or 'fold_change' "
                f"('log_gap' is a deprecated alias for difference); got {objective!r}"
            )
        objective_formula = "T - B" if objective == "difference" else "T / B"
        requested_max_iterations = max_iterations
        max_iterations = clamp_opt_iterations(max_iterations)
        if max_iterations < 0:
            raise ValueError("max_iterations and AGENTICCRE_MAX_OPT_ITERS must be non-negative")
        self._load_model()
        import torch
        import grelu.design
        from grelu.transforms.prediction_transforms import Specificity

        if seed is not None:
            torch.manual_seed(seed)
            np.random.seed(seed)

        target_idx = self._resolve_celltypes(target_celltypes)
        if not target_idx:
            raise ValueError("At least one target celltype must resolve to a track index.")

        if off_target_celltypes:
            off_target_source = "explicit"
            off_idx = self._resolve_celltypes(off_target_celltypes)
            off_idx = [i for i in off_idx if i not in set(target_idx)]
        else:
            # Implicit "every other track" background. Recorded because it can
            # be degenerate: a CATlas run against all 202 non-target tracks on
            # three seeds finished with T=0.9999895, B=0.9999983 and
            # best_score -8.8e-06, which reads as a completed optimization. An
            # explicit 8-track panel on the same target reached T=0.994 and a
            # panel maximum of 0.023.
            off_target_source = "all_other_tracks"
            off_idx = [i for i in range(len(self._tasks_df)) if i not in set(target_idx)]

        if not off_idx:
            raise ValueError(
                "No off-target tracks available (all tracks are targets?). "
                "Specify off_target_celltypes explicitly."
            )

        if start_sequence is None:
            start_sequence = "".join(
                np.random.choice(
                    list("ACGT"),
                    size=self.config["seq_len"] or element_length,
                )
            )
        start_sequence = self._validate_sequence(start_sequence)

        if element_window is None:
            total_len = len(start_sequence)
            center = total_len // 2
            element_window = (
                max(0, center - element_length // 2),
                min(total_len, center + element_length // 2),
            )
        positions = list(range(element_window[0], element_window[1]))

        if objective == "difference":
            compare_func = "subtract"
        else:
            compare_func = "divide"

        spec_transform = Specificity(
            on_tasks=target_idx,
            off_tasks=off_idx,
            on_aggfunc=on_aggfunc,
            off_aggfunc=off_aggfunc,
            compare_func=compare_func,
            length_aggfunc="sum",
            model=self._model,
        )
        # gReLU resolves the aggfunc names to callables inside two Aggregate
        # transforms and keeps no record of the names. Carry them on the
        # transform so the objective a run optimised is readable from the
        # object itself.
        spec_transform.on_aggfunc = on_aggfunc
        spec_transform.off_aggfunc = off_aggfunc

        # Insertion-site (Borzoi 524 kb) models must run a small evolve batch:
        # the per-iteration batched forward pass on the full-length context
        # otherwise allocates tens of GiB of VRAM and OOM-kills on <141 GB GPUs.
        evolve_batch_size = (
            min(int(batch_size), BORZOI_EVOLVE_BATCH_SIZE)
            if self.config.get("needs_insertion_site")
            else int(batch_size)
        )
        # Announce the clamp whatever `verbose` says, and echo it in the
        # result. A driver requested batch_size=8 with verbose=False; the run
        # log's 150-batch DataLoaders over 600 candidates put the effective
        # batch at 4, so the clamp fired and the only line that named it was
        # suppressed. The run's report then claimed an OOM that no log shows.
        if evolve_batch_size != int(batch_size):
            print(
                f"  batch_size clamped {int(batch_size)} -> {evolve_batch_size} "
                f"for insertion-site model {self.model_name}/{self.organism} "
                f"(cap AGENTICCRE_BORZOI_EVOLVE_BATCH={BORZOI_EVOLVE_BATCH_SIZE})"
            )

        if verbose:
            print(
                f"Running grelu.design.evolve: model={self.model_name}/{self.organism}, "
                f"max_iter={max_iterations}, positions={element_window}, "
                f"target_tracks={len(target_idx)}, off_tracks={len(off_idx)}, "
                f"batch_size={evolve_batch_size}"
            )

        start_time = time.time()
        # evolve attaches the objective to this cached model, but some gReLU
        # versions only reset it on success. Restore prior state on every exit,
        # including OOM/cancellation, so later predictions retain their task axis.
        previous_transform = getattr(self._model, "transform", None)
        try:
            evolve_df = grelu.design.evolve(
                seqs=[start_sequence],
                model=self._model,
                method="ism",
                prediction_transform=spec_transform,
                max_iter=max_iterations,
                positions=positions,
                devices=self.device,
                num_workers=num_workers,
                batch_size=evolve_batch_size,
                for_each=True,
                return_seqs="all",
                # Do not ask gReLU to return predictions for every candidate mutant.
                # For Borzoi, this can materialize thousands of 524 kb predictions
                # during a post-evolve gather and OOM the job.  We only need the
                # best sequence per iteration for the AgenticCRE trajectory CSV, so
                # we re-predict that small list below.
                return_preds=False,
                verbose=verbose,
            )
        finally:
            self._model.reset_transform()
            if previous_transform is not None:
                self._model.add_transform(previous_transform)
        elapsed = time.time() - start_time

        best_seqs_per_iter = self._extract_best_per_iter(evolve_df, start_sequence)

        # Release the VRAM the evolve loop cached before re-predicting.  The
        # 2026-06-02 re-verify OOM'd here on a 40 GB GPU with ~37 GiB still
        # held by the allocator after evolve, even though evolve itself fit.
        self._free_cuda()

        # predict_on_seqs retains far more per-sequence activation than evolve's
        # inference path: a single 524 kb Borzoi forward needs ~9 GiB, so a
        # batch of 4 (~37 GiB) OOMs a 40 GB GPU during the attention einsum
        # (observed 2026-06-02).  Re-predict one sequence at a time for
        # insertion-site models; the best-per-iter list is small.
        eval_batch_size = 1 if self.config.get("needs_insertion_site") else int(batch_size)
        pred_batch = self._predict_on_seqs_chunked(best_seqs_per_iter, batch_size=eval_batch_size)
        # Same resolved task axis as predict_activity: this path assumed the
        # axis order too, and unguarded it fails the same way.
        pooled = self._pool_length_axis(pred_batch, "sum")  # (N_iters, Tasks)
        tm_vals = _TASK_AGGFUNCS[on_aggfunc](pooled[:, target_idx], axis=1)
        bm_vals = _TASK_AGGFUNCS[off_aggfunc](pooled[:, off_idx], axis=1)

        if output_csv is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_csv = (
                f"optimization_history_grelu_{self.model_name}_"
                f"{self.organism[:4]}_{timestamp}.csv"
            )
        self._write_trajectory_csv(
            output_csv,
            evolve_df,
            best_seqs_per_iter,
            tm_vals,
            bm_vals,
            compare_func,
            start_time,
            objective=objective,
            objective_requested=objective_requested,
            on_aggfunc=on_aggfunc,
            off_aggfunc=off_aggfunc,
        )
        if verbose:
            print(f"  Wrote trajectory: {output_csv}")

        best_row = evolve_df.loc[evolve_df["prediction_score"].idxmax()]
        best_idx = int(best_row["iter"]) if "iter" in evolve_df.columns else 0
        best_sequence = best_seqs_per_iter[min(best_idx, len(best_seqs_per_iter) - 1)]
        best_score = float(best_row["prediction_score"])

        # gReLU records seed evaluation as iter=0, including the final
        # non-improving round before early stopping.
        num_iterations = (
            int(evolve_df["iter"].max())
            if "iter" in evolve_df.columns
            else max(0, len(best_seqs_per_iter) - 1)
        )
        return {
            "best_sequence": best_sequence,
            "best_score": best_score,
            "best_iteration": best_idx,
            "target_celltypes": target_celltypes,
            "off_target_celltypes": off_target_celltypes,
            "target_indices": target_idx,
            "off_target_indices": off_idx,
            "target_mean_final": float(tm_vals[-1]),
            "background_mean_final": float(bm_vals[-1]),
            # The two keys above are aggregates, not necessarily means; these
            # name the functions that produced them.
            "on_aggfunc": on_aggfunc,
            "off_aggfunc": off_aggfunc,
            "off_target_source": off_target_source,
            "batch_size_requested": int(batch_size),
            "batch_size_effective": int(evolve_batch_size),
            "num_iterations": num_iterations,
            "max_iterations": int(max_iterations),
            "requested_max_iterations": int(requested_max_iterations),
            "objective": objective,
            "objective_requested": objective_requested,
            "objective_formula": objective_formula,
            "objective_warning": objective_warning,
            "prediction_scale": "native_model_output",
            "output_csv": output_csv,
            "time_elapsed": float(elapsed),
            "model": self.model_name,
            "organism": self.organism,
        }

    def _free_cuda(self) -> None:
        """Release CUDA memory held after heavy forward passes.

        No-op when CUDA is unavailable.  gReLU's evolve uses a PyTorch Lightning
        Trainer internally, which leaves reference *cycles* (trainer<->model<->
        callbacks) holding tens of GiB of live activations.  Plain refcounting
        and ``empty_cache()`` cannot reclaim those — a ``gc.collect()`` first is
        required to break the cycles so the memory returns to the allocator and
        can then be released.  This is what lets the Borzoi 524 kb re-prediction
        fit on <141 GB GPUs after the evolve loop.
        """
        import gc
        gc.collect()
        try:
            import torch
            if self.device != "cpu" and torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception:
            pass

    def _predict_on_seqs_chunked(self, seqs: List[str], batch_size: int = 8):
        """Predict sequences in small chunks to avoid Borzoi gather OOMs."""
        chunks = []
        batch_size = max(1, int(batch_size))
        for start in range(0, len(seqs), batch_size):
            chunk = seqs[start:start + batch_size]
            chunks.append(np.asarray(self._model.predict_on_seqs(chunk, device=self.device)))
            self._free_cuda()
        if not chunks:
            raise ValueError("No sequences to predict")
        return np.concatenate(chunks, axis=0) if len(chunks) > 1 else chunks[0]

    @staticmethod
    def _extract_best_per_iter(evolve_df, start_sequence: str) -> List[str]:
        """Keep the best-scoring sequence per iter; ensure iter=0 exists."""
        iter_to_seq: Dict[int, str] = {}
        if "iter" not in evolve_df.columns:
            for i, row in evolve_df.iterrows():
                iter_to_seq[int(i)] = row.get("seq", start_sequence)
            return [iter_to_seq[k] for k in sorted(iter_to_seq)]

        for it, group in evolve_df.groupby("iter"):
            top = group.loc[group["prediction_score"].idxmax()]
            iter_to_seq[int(it)] = str(top["seq"])

        if 0 not in iter_to_seq:
            iter_to_seq[0] = start_sequence
        return [iter_to_seq[k] for k in sorted(iter_to_seq)]

    def _write_trajectory_csv(
        self,
        output_csv: str,
        evolve_df,
        best_seqs_per_iter: List[str],
        tm_vals: np.ndarray,
        bm_vals: np.ndarray,
        compare_func: str,
        start_time: float,
        objective: str = "difference",
        objective_requested: Optional[str] = None,
        on_aggfunc: str = "mean",
        off_aggfunc: str = "max",
    ) -> None:
        """Write a CSV compatible with agenticcre/cli/ism_viewer.py _COLUMN_MAP.

        ``target_mean`` / ``background_mean`` keep their names because
        ``ism_viewer._COLUMN_MAP`` reads them, but their values are whatever
        ``on_aggfunc`` / ``off_aggfunc`` produced. Both names are written as
        extra columns on every row, so a CSV states the objective that made it
        instead of leaving two files with identical headers meaning different
        things. The viewer ignores unknown columns.
        """
        import pandas as pd

        per_iter: Dict[int, Dict[str, Any]] = {}
        if "iter" in evolve_df.columns:
            for it, group in evolve_df.groupby("iter"):
                top = group.loc[group["prediction_score"].idxmax()]
                per_iter[int(it)] = {
                    "specificity": float(top["prediction_score"]),
                    "position": (
                        int(top["position"])
                        if "position" in top.index and pd.notna(top.get("position"))
                        else -1
                    ),
                    "base": (
                        str(top["allele"])
                        if "allele" in top.index and pd.notna(top.get("allele"))
                        else "-"
                    ),
                }

        with open(output_csv, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(
                [
                    "round",
                    "position",
                    "base",
                    "specificity",
                    "target_mean",
                    "background_mean",
                    "sequence",
                    "time_elapsed",
                    "converged",
                    "objective",
                    "objective_requested",
                    "objective_formula",
                    "prediction_scale",
                    "on_aggfunc",
                    "off_aggfunc",
                ]
            )
            n_iters = len(best_seqs_per_iter)
            final_iter = n_iters - 1
            for i, seq in enumerate(best_seqs_per_iter):
                info = per_iter.get(i, {})
                if "specificity" in info:
                    spec_val = info["specificity"]
                elif compare_func == "subtract":
                    spec_val = float(tm_vals[i] - bm_vals[i])
                else:
                    # Match Specificity's native-scale division exactly; adding
                    # an epsilon here would silently change the scored objective.
                    with np.errstate(divide="ignore", invalid="ignore"):
                        spec_val = float(np.divide(tm_vals[i], bm_vals[i]))
                writer.writerow(
                    [
                        i,
                        info.get("position", -1),
                        info.get("base", "-"),
                        spec_val,
                        float(tm_vals[i]),
                        float(bm_vals[i]),
                        seq,
                        f"{time.time() - start_time:.1f}",
                        "True" if i == final_iter else "False",
                        objective,
                        objective_requested or objective,
                        "T - B" if compare_func == "subtract" else "T / B",
                        "native_model_output",
                        on_aggfunc,
                        off_aggfunc,
                    ]
                )
