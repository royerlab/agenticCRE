"""Loader for the CREsted DeepZebraFish chromatin-accessibility model.

OPTIONAL / PHASE 2 / ISOLATED. CREsted (Keras 3) lives in its own ``crested``
conda env, separate from the default AgenticCRE ``gReLu`` env. Keras is imported
lazily inside :func:`_import_crested` so importing this module never pulls Keras
into the default env. CREsted predicts chromatin ACCESSIBILITY (scATAC peak
regression), not gene expression -- see docs/design/crested-oracle-integration.md.

Native CREsted recipe::

    import os; os.environ["KERAS_BACKEND"] = "torch"
    import crested
    model_path, classes = crested.get_model("DeepZebraFish")
    model = crested.utils.load_model(model_path)
    preds = crested.tl.predict(input=["ACGT..."], model=model)   # (N, C)
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Optional, Sequence, Union

EXPECTED_CRESTED_ENV = "crested"
DEFAULT_CRESTED_MODEL = "DeepZebraFish"
DEFAULT_KERAS_BACKEND = "torch"
# DeepZebraFish is the validated zebrafish checkpoint; others in the zoo
# (DeepHumanBrain, DeepFlyBrain, ...) can be added once exercised.
SUPPORTED_MODELS = frozenset({"DeepZebraFish"})


class CREstedEnvUnavailable(RuntimeError):
    """Raised when the CREsted oracle is requested from an unusable env."""


def _ensure_crested_env() -> None:
    current = os.environ.get("CONDA_DEFAULT_ENV", "<unset>")
    if current != EXPECTED_CRESTED_ENV:
        raise CREstedEnvUnavailable(
            f"Activate the '{EXPECTED_CRESTED_ENV}' env before using the CREsted "
            f"oracle; current env {current!r} is not supported. The default "
            "'gReLu' env does not install Keras 3 / crested. Build the env with "
            "scripts/envs/create_crested.sh."
        )


def _import_crested(backend: str) -> Any:
    """Lazy import of the crested package (sets the Keras backend first)."""
    os.environ.setdefault("KERAS_BACKEND", backend)
    try:
        import crested  # type: ignore
    except Exception as exc:  # pragma: no cover - env-dependent
        raise CREstedEnvUnavailable(
            "Could not import `crested` in the 'crested' env. Recreate it with "
            "scripts/envs/create_crested.sh."
        ) from exc
    return crested


def _infer_seq_len(model: Any) -> Optional[int]:
    shape = getattr(model, "input_shape", None)
    # Keras input_shape is typically (None, L, 4) or [(None, L, 4)].
    if isinstance(shape, (list, tuple)) and shape and isinstance(shape[0], (list, tuple)):
        shape = shape[0]
    if isinstance(shape, (list, tuple)) and len(shape) >= 2 and isinstance(shape[1], int):
        return shape[1]
    return None


@dataclass
class CREstedLoader:
    """Lazy loader for a CREsted model-zoo checkpoint (default DeepZebraFish).

    Parameters
    ----------
    model_name:
        Name passed to ``crested.get_model`` (case-insensitive in CREsted).
    device:
        Reserved for future device placement; Keras+torch uses the visible GPU.
    backend:
        Keras backend set before importing crested. Defaults to ``"torch"``.
    cache_dir:
        Reserved; CREsted manages its own model cache.
    """

    model_name: str = DEFAULT_CRESTED_MODEL
    device: Any = "cuda"
    backend: str = DEFAULT_KERAS_BACKEND
    cache_dir: Optional[str] = None
    _model: Optional[Any] = field(default=None, init=False, repr=False)
    _classes: Optional[list[str]] = field(default=None, init=False, repr=False)
    _seq_len: Optional[int] = field(default=None, init=False, repr=False)
    _model_path: Optional[str] = field(default=None, init=False, repr=False)

    def load(self) -> Any:
        """Fetch + load the Keras model; cache model, class names, seq length."""
        if self._model is not None:
            return self._model
        _ensure_crested_env()
        crested = _import_crested(self.backend)
        self._model_path, classes = crested.get_model(self.model_name)
        self._classes = list(classes)
        self._model = crested.utils.load_model(self._model_path)
        self._seq_len = _infer_seq_len(self._model)
        return self._model

    @property
    def classes(self) -> list:
        if self._classes is None:
            self.load()
        return self._classes or []

    @property
    def seq_len(self) -> Optional[int]:
        if self._model is None:
            self.load()
        return self._seq_len

    @property
    def model(self) -> Any:
        return self.load()

    def class_index(self, celltype: Union[str, int]) -> int:
        """Resolve a celltype label or integer index to a class column index."""
        classes = self.classes
        if isinstance(celltype, int):
            if 0 <= celltype < len(classes):
                return celltype
            raise ValueError(f"class index {celltype} out of range [0, {len(classes)})")
        try:
            return classes.index(celltype)
        except ValueError as exc:
            raise ValueError(
                f"celltype {celltype!r} not in model classes (n={len(classes)}). "
                "Call crested_list_celltypes(contains=...) to find valid labels."
            ) from exc

    def predict(
        self,
        sequences: Union[str, Sequence[str]],
        celltypes: Optional[Sequence[Union[str, int]]] = None,
        batch_size: int = 128,
    ) -> Any:
        """Predict accessibility for one or more sequences -> ndarray (N, C').

        When ``celltypes`` is given, columns are selected (and reordered) to the
        requested classes; otherwise all C classes are returned.
        """
        model = self.load()
        crested = _import_crested(self.backend)
        seqs = [sequences] if isinstance(sequences, str) else list(sequences)
        preds = crested.tl.predict(input=seqs, model=model, batch_size=batch_size)
        if celltypes is None:
            return preds
        idx = [self.class_index(ct) for ct in celltypes]
        return preds[:, idx]

    def design(
        self,
        target_celltype: Union[str, int],
        n_sequences: int = 1,
        n_mutations: int = 10,
        objective: str = "target",
        off_target_celltypes: Optional[Sequence[Union[str, int]]] = None,
        **kwargs: Any,
    ) -> Any:
        """In-silico-evolution design for a target class.

        Thin pass-through to crested.tl.design.in_silico_evolution (the canonical
        entry point; crested.tl.enhancer_design_in_silico_evolution is the
        deprecated alias). Verified against crested 1.8.1.

        objective selects the per-round mutant-selection rule:

        - "target" (default): CREsted's built-in optimizer (maximizes the target
          logit only -- not specificity; preserves prior behavior).
        - "simple_gap" / "log_gap": specificity objectives from
          agenticcre.oracles.crested_objectives, plugged in via CREsted's
          EnhancerOptimizer hook. off_target_celltypes (labels or indices)
          restricts the off-target set; default is all other classes.

        Sequence length is the model's native window (self.seq_len). Extra kwargs
        are forwarded to in_silico_evolution / its get_best.
        """
        model = self.load()
        _import_crested(self.backend)
        from crested.tl.design import in_silico_evolution

        target = self.class_index(target_celltype)
        extra = dict(kwargs)
        if objective != "target":
            from agenticcre.oracles.crested_objectives import OPTIMIZERS

            if objective not in OPTIMIZERS:
                raise ValueError(
                    f"unknown objective {objective!r}; valid: "
                    f"{['target'] + sorted(OPTIMIZERS)}"
                )
            from crested.tl.design import EnhancerOptimizer

            off_idx = (
                [self.class_index(c) for c in off_target_celltypes]
                if off_target_celltypes is not None
                else None
            )
            extra["enhancer_optimizer"] = EnhancerOptimizer(OPTIMIZERS[objective])
            extra["off_target_idx"] = off_idx
        return in_silico_evolution(
            n_mutations=n_mutations,
            target=target,
            model=model,
            n_sequences=n_sequences,
            **extra,
        )

    def contribution_scores(
        self,
        sequences: Union[str, Sequence[str]],
        celltypes: Optional[Sequence[Union[str, int]]] = None,
        **kwargs: Any,
    ) -> Any:
        """Pass-through to ``crested.tl.contribution_scores`` for interpretability."""
        model = self.load()
        crested = _import_crested(self.backend)
        seqs = [sequences] if isinstance(sequences, str) else list(sequences)
        target_idx = (
            [self.class_index(ct) for ct in celltypes] if celltypes is not None else None
        )
        return crested.tl.contribution_scores(
            input=seqs, model=model, target_idx=target_idx, **kwargs
        )


__all__ = [
    "EXPECTED_CRESTED_ENV",
    "DEFAULT_CRESTED_MODEL",
    "DEFAULT_KERAS_BACKEND",
    "SUPPORTED_MODELS",
    "CREstedEnvUnavailable",
    "CREstedLoader",
]
