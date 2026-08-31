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

See `docs/reference/grelu-doc.md` for the full reference.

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
import os
import time
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np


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

# Aggregation functions, kept as an explicit table so an unknown name fails
# loudly instead of falling through to a default.  The keys are the names
# gReLU's ``Specificity`` accepts for ``on_aggfunc`` / ``off_aggfunc``; the
# values are the numpy equivalents used to pool the reported trajectory.
_AGGFUNCS: Dict[str, Any] = {
    "sum": np.sum,
    "mean": np.mean,
    "max": np.max,
    "min": np.min,
}

# Two disclosure keys carry a boolean or a list and nothing that says what to
# do about it. Both mark a payload that LOOKS complete, so each ships a note
# that explains itself where it is read -- the same shape as
# ``annotations.PARTIAL_COVERAGE_PREFIX`` and ``mammalian_known_cres``'s
# ``tss_note``. Neither the MCP tool description nor any skill or prompt tells
# an agent to read ``truncated`` or ``unresolved_celltypes``, and Run3 shows
# both being missed: armA_X6 step 16 read a 200-row payload of 330 matches as
# the complete set of skeletal-muscle tracks and concluded "no RNA tracks",
# and the whole point of returning partial scores is that the caller must not
# report them as the panel it asked for.
TRUNCATION_NOTE = (
    "TRUNCATED LIST. `tracks` holds returned_count of filtered_count matching "
    "tracks -- the rest were cut by max_rows and are NOT in this payload. Do "
    "not conclude that a track type is absent from this model from these rows: "
    "raise max_rows, or narrow `contains` / `assay`, before making any claim "
    "about what the model does or does not cover."
)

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


def list_registered_models() -> List[Dict[str, Any]]:
    """Return the full model registry as a list of dicts for introspection."""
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
        device: Union[str, int] = 0,
    ):
        key = (model, organism)
        if key not in MODEL_REGISTRY:
            raise ValueError(
                f"Unsupported (model={model!r}, organism={organism!r}). "
                f"Supported combinations: {list(MODEL_REGISTRY.keys())}"
            )
        self.model_name = model
        self.organism = organism
        self.config = dict(MODEL_REGISTRY[key])
        self.device = device

        self._model = None
        self._tasks_df = None
        self._torch = None

    def _load_model(self):
        if self._model is not None:
            return

        import torch
        import pandas as pd
        import grelu.resources

        self._torch = torch

        print(
            f"Loading gReLU model {self.config['repo_id']} "
            f"(filename={self.config['filename']}, device={self.device})..."
        )
        self._model = grelu.resources.load_model(
            repo_id=self.config["repo_id"],
            filename=self.config["filename"],
            device=self.device,
        )
        self._model.eval()

        self._tasks_df = pd.DataFrame(self._model.data_params["tasks"])

        if self.config["seq_len"] is None:
            self.config["seq_len"] = int(
                self._model.data_params["train"]["seq_len"]
            )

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
        """Query the tasks DataFrame.

        ``contains`` and ``assay`` match as literal substrings, case-insensitively
        (``regex=False``), which is what this docstring has always promised.
        Before this the pandas default made them regexes; no Run3 query carried
        a metacharacter, so the divergence was latent rather than observed.

        ``filtered_count`` counts the matches and ``returned_count`` counts the
        rows in ``tracks``; ``truncated`` says whether they differ.  Run3 armA_X6
        step 16 read a 200-row payload of 330 matches as the complete set and
        concluded "no RNA skeletal-muscle tracks" from it — its own assay counts
        (4 ATAC + 64 CAGE + 75 ChIP + 57 DNase) sum to exactly the 200-row cap.
        """
        self._load_model()
        df = self._tasks_df

        if contains is not None:
            mask = np.zeros(len(df), dtype=bool)
            for col in df.columns:
                if df[col].dtype == object:
                    mask |= (
                        df[col].astype(str).str.contains(
                            contains, case=False, na=False, regex=False
                        )
                    ).to_numpy()
            df = df[mask]

        if assay is not None and "assay" in df.columns:
            df = df[
                df["assay"].astype(str).str.contains(
                    assay, case=False, na=False, regex=False
                )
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
        # A bare ``truncated: true`` was missed once already; say what it means
        # for a conclusion, in the payload, only when it is true.
        if truncated:
            out["truncation_note"] = TRUNCATION_NOTE
        return out

    def _resolve_celltypes_partial(
        self, names_or_idx: List[Union[str, int]]
    ) -> Tuple[List[int], List[str]]:
        """Resolve as many queries as possible; report the rest.

        Returns ``(indices, unresolved)``.  An out-of-range integer index still
        raises — that is a caller error, not a vocabulary miss.  String queries
        match as literal substrings (``regex=False``).

        Run3 armA_X6 (second session) step 12 asked for six labels, ran an
        8.06 s forward pass, and returned only
        ``"No track matches celltype query 'T cell'"`` — the five index sets
        that had resolved were discarded with it.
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

            mask = np.zeros(len(df), dtype=bool)
            for col in df.columns:
                if df[col].dtype == object:
                    mask |= (
                        df[col].astype(str).str.contains(
                            str(item), case=False, na=False, regex=False
                        )
                    ).to_numpy()
            found = df.index[mask].tolist()
            if not found:
                unresolved.append(str(item))
                continue
            indices.extend(found)

        return sorted(set(int(i) for i in indices)), unresolved

    def _resolve_celltypes(
        self, names_or_idx: List[Union[str, int]]
    ) -> List[int]:
        """Resolve a mixed list of integer indices and string substring queries
        to a sorted, deduplicated list of track indices.

        Raises on the first unresolvable query.  ``optimize_sequence`` uses this
        strict form on both its target and its off-target list, so an objective
        is never built over a panel that is missing a label the caller asked
        for.  Callers that would rather keep the queries that did resolve use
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

        The task axis is *resolved* against ``len(self._tasks_df)`` rather than
        assumed, and a block that matches no axis raises here.  The invariant
        ``len(pooled) == len(self._tasks_df)`` was previously unenforced, so a
        block whose task count did not match the model's was pooled and returned
        as a plausible score: Run3 armA_X3 steps 119/121 logged
        ``total_tracks: 1``, ``std: 0.0``, ``success: true`` for a 204-track
        CATlas model, and every explicit track index then failed with the bare
        ``"index 66 is out of bounds for axis 0 with size 1"`` (armA_X4 steps
        73/74 — step 74 passed the string "Hepatocyte", which resolved to index
        66 against the 204-row tasks_df in the same call).

        Why that block was wrong is NOT established, and this guard does not
        claim to explain it.  The real CATlas checkpoint returns ``(1, 204, 1)``
        at 200 bp (measured on CPU 2026-08-31) and its 204 values sum to
        20.0729, while the logged scalar was 0.3188 — not the sum, the mean or
        the max of the correct vector.  The divergence between the two tools
        inside one session, on one shared ``GReLUTools`` instance, is tracked as
        a separate module/environment-resolution defect.  Because a shape check
        alone cannot separate a right block from a wrong one of the right shape,
        ``predict_activity`` also reports the serving checkpoint and module.

        Axis tie-break: a 3-D block whose axes 1 and 2 both equal the task count
        is read as ``(N, Tasks, Length)``, gReLU's documented order.
        """
        if aggregate_length not in _AGGFUNCS:
            # Derived from the table, never restated: _AGGFUNCS carries "min"
            # too, and a hand-written list drifts into claiming a value is
            # rejected when it is accepted.
            raise ValueError(
                f"aggregate_length must be one of {sorted(_AGGFUNCS)}; "
                f"got {aggregate_length!r}"
            )
        aggfunc = _AGGFUNCS[aggregate_length]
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
            f"(repo_id={self.config['repo_id']}, "
            f"filename={self.config['filename']}) and that the serving module is "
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
        ``_pool_length_axis``).  ``provenance`` names the checkpoint and the
        module file that produced the numbers, because a shape check alone
        cannot tell a correct block from an incorrect one of the same shape.

        Celltype queries that match no track are listed in
        ``unresolved_celltypes`` and the queries that did resolve are still
        scored; a call where *nothing* resolves raises.  This is a change in
        what the caller sees: one unmatched label used to discard the whole
        forward pass, and a caller that ignores ``unresolved_celltypes`` can now
        report over a panel missing cell types it believes it checked.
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
                "repo_id": self.config["repo_id"],
                "filename": self.config["filename"],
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
                # The scores that came back are real; the PANEL is not the one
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
        objective: str = "log_gap",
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

        ``on_aggfunc`` / ``off_aggfunc`` collapse the target and off-target track
        sets and decide what ISM actually optimises.  They were hardcoded
        ``"mean"`` / ``"max"`` and named nowhere in the result, so Run3 armA_X1's
        ``best_score -1831.4776 = 2550.80 - 4382.28`` could not be reproduced
        from its own payload.  They are now caller-settable and echoed in both
        the result and the trajectory CSV, so two runs of this tool that
        optimise different objectives can be told apart.  The number armA_X1
        reported as its headline (-0.5412) came from that run's own driver
        arithmetic over ``grelu_predict``'s per-track dict, not from this
        transform, and is unaffected by either argument.

        The defaults do not move.  ``mean`` on the target is a soft AND over the
        target set: with the CATlas 204 unstranded cell types and the 3-task
        MPRA model there are no strand pairs at all, and a target set such as
        armA_X3's ``["V Cardiomyocyte", "A Cardiomyocyte"]`` means "both
        chambers must rise".  Passing ``on_aggfunc="max"`` turns that into
        "either chamber suffices" — reasonable for a stranded +/- pair of one
        experiment, wrong for two distinct cell types.  Choose per call.

        Both target and off-target labels resolve strictly: any label that
        matches no track raises, so an objective is never built over a panel
        that silently lost a cell type.
        """
        for _name, _value in (("on_aggfunc", on_aggfunc), ("off_aggfunc", off_aggfunc)):
            if _value not in _AGGFUNCS:
                raise ValueError(
                    f"{_name} must be one of {sorted(_AGGFUNCS)}; got {_value!r}"
                )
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
            # Implicit "every other track" background.  Recorded because it can
            # be degenerate: Run3 armA_X3 optimised CATlas against all 202
            # non-target tracks on three seeds and finished with T=0.9999895,
            # B=0.9999983, best_score -8.8e-06 and no error, which reads as a
            # completed optimization.  An explicit 8-track panel on the same
            # target reached T=0.994 / panelmax=0.023.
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

        if objective == "log_gap":
            compare_func = "subtract"
        elif objective == "fold_change":
            compare_func = "divide"
        else:
            raise ValueError(
                f"objective must be 'log_gap' or 'fold_change'; got {objective!r}"
            )

        spec_transform = Specificity(
            on_tasks=target_idx,
            off_tasks=off_idx,
            on_aggfunc=on_aggfunc,
            off_aggfunc=off_aggfunc,
            compare_func=compare_func,
            length_aggfunc="sum",
            model=self._model,
        )
        # gReLU resolves the aggfunc names to callables and keeps no record of
        # the names.  Carry them on the transform so the objective a run
        # optimised is readable from the object itself.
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
        # Announce the clamp regardless of `verbose`, and echo it in the result.
        # Run3 armA_X1's pre-edit driver requested batch_size=8 with
        # verbose=False; ism_run.log's 150-batch DataLoaders over 600 candidates
        # (200 positions x 3 alternate bases) put the effective batch at 4, the
        # same count as the later batch_size=4 runs, so the clamp fired and the
        # only line that named it was suppressed.  No OOM appears in any log of
        # that run; this print discloses the clamp, nothing more.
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
        # Same resolved task axis as predict_activity — this path assumed the
        # axis order too, and unguarded it fails the same way.
        pooled = self._pool_length_axis(pred_batch, "sum")  # (N_iters, Tasks)
        tm_vals = _AGGFUNCS[on_aggfunc](pooled[:, target_idx], axis=1)
        bm_vals = _AGGFUNCS[off_aggfunc](pooled[:, off_idx], axis=1)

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
            on_aggfunc,
            off_aggfunc,
        )
        if verbose:
            print(f"  Wrote trajectory: {output_csv}")

        best_row = evolve_df.loc[evolve_df["prediction_score"].idxmax()]
        best_idx = int(best_row["iter"]) if "iter" in evolve_df.columns else 0
        best_sequence = best_seqs_per_iter[min(best_idx, len(best_seqs_per_iter) - 1)]
        best_score = float(best_row["prediction_score"])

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
            "num_iterations": int(max_iterations),
            "objective": objective,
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
            if torch.cuda.is_available():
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
        on_aggfunc: str = "mean",
        off_aggfunc: str = "max",
    ) -> None:
        """Write a CSV compatible with agenticcre/cli/ism_viewer.py _COLUMN_MAP.

        ``target_mean`` / ``background_mean`` keep their names because
        ``ism_viewer._COLUMN_MAP`` reads them, but their values are whatever
        ``on_aggfunc`` / ``off_aggfunc`` produced.  Both names are written as
        extra columns on every row, so a CSV states the objective that made it
        instead of leaving two files with identical headers meaning different
        things.  The viewer ignores unknown columns.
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
                    spec_val = float(
                        np.log(tm_vals[i] + 1e-6) - np.log(bm_vals[i] + 1e-6)
                    )
                else:
                    spec_val = float(tm_vals[i] / (bm_vals[i] + 1e-6))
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
                        on_aggfunc,
                        off_aggfunc,
                    ]
                )
