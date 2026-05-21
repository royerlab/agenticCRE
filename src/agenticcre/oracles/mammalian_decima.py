"""Loader for the human Decima oracle from HuggingFace/gReLU.

The default AgenticCRE ``gReLu`` conda environment intentionally pins gReLU for
zebrafish MVP stability. Loading ``Genentech/decima-model`` from the HF/gReLU
model zoo requires the separate ``gReLu-decima-hf`` environment; this adapter
fails fast with a clear remediation message when called from the wrong env.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Iterable, Optional, Sequence

EXPECTED_DECIMA_ENV = "gReLu-decima-hf"
DEFAULT_DECIMA_REPO_ID = "Genentech/decima-model"
DEFAULT_DECIMA_FILENAME = "rep0.ckpt"
# Backwards-compatible alias used by Phase 1/4 wrappers and docs.
DEFAULT_DECIMA_CHECKPOINT = DEFAULT_DECIMA_REPO_ID
SUPPORTED_ORGANISMS = frozenset({"human"})


class DecimaEnvUnavailable(RuntimeError):
    """Raised when the HF Decima oracle is requested from an unusable env."""


def _normalise_organism(organism: str) -> str:
    value = organism.strip().lower().replace(" ", "_")
    aliases = {"homo_sapiens": "human", "hsapiens": "human"}
    return aliases.get(value, value)


def _ensure_decima_env() -> None:
    current = os.environ.get("CONDA_DEFAULT_ENV", "<unset>")
    if current != EXPECTED_DECIMA_ENV:
        raise DecimaEnvUnavailable(
            "Activate 'gReLu-decima-hf' env before using the mammalian Decima "
            f"oracle; current env {current!r} is not supported. The default "
            "'gReLu' env pins gReLU<=1.0.10 and cannot reliably load HF zoo "
            "checkpoints such as 'Genentech/decima-model'."
        )


def _split_checkpoint(checkpoint: str, filename: Optional[str]) -> tuple[str, str]:
    """Return ``(repo_id, filename)`` from flexible checkpoint inputs.

    Supported forms:
    - ``checkpoint="Genentech/decima-model", filename="rep0.ckpt"``
    - ``checkpoint="Genentech/decima-model::rep1.ckpt"``
    """
    repo_id = checkpoint.strip()
    ckpt_filename = filename or DEFAULT_DECIMA_FILENAME
    if "::" in repo_id:
        repo_id, inline_filename = repo_id.split("::", 1)
        ckpt_filename = inline_filename.strip() or ckpt_filename
    if not repo_id:
        raise ValueError("checkpoint/repo_id must be non-empty")
    if not ckpt_filename:
        raise ValueError("checkpoint filename must be non-empty")
    return repo_id, ckpt_filename


def _import_grelu_resources() -> Any:
    try:
        from grelu import resources as grelu_resources  # type: ignore
    except Exception as exc:  # pragma: no cover - env-dependent
        raise DecimaEnvUnavailable(
            "Could not import grelu.resources in 'gReLu-decima-hf'. Recreate "
            "the env with scripts/envs/create_grelu_decima_hf.sh and ensure "
            "LD_LIBRARY_PATH starts with ${CONDA_PREFIX}/lib."
        ) from exc
    return grelu_resources


@dataclass
class MammalianDecimaLoader:
    """Lazy loader for ``Genentech/decima-model``.

    Parameters
    ----------
    organism:
        Currently only ``"human"`` is supported. Mouse Decima parity is out of
        scope for v1.
    checkpoint:
        HuggingFace/gReLU model-zoo repository identifier. May optionally use
        ``"repo::filename"`` form to select a replicate.
    filename:
        Checkpoint file within the HF repository. Defaults to ``"rep0.ckpt"``.
    device:
        Device passed through to the underlying gReLU loader.
    """

    organism: str = "human"
    checkpoint: str = DEFAULT_DECIMA_REPO_ID
    filename: Optional[str] = DEFAULT_DECIMA_FILENAME
    device: Any = 0
    _model: Optional[Any] = field(default=None, init=False, repr=False)
    _repo_id: str = field(default="", init=False, repr=False)
    _filename: str = field(default="", init=False, repr=False)

    def __post_init__(self) -> None:
        self.organism = _normalise_organism(self.organism)
        if self.organism not in SUPPORTED_ORGANISMS:
            raise ValueError(
                "Mammalian Decima v1 supports only organism='human'; "
                f"got {self.organism!r}. Use gReLU Borzoi for mouse designs."
            )
        self._repo_id, self._filename = _split_checkpoint(
            self.checkpoint,
            self.filename,
        )

    @property
    def repo_id(self) -> str:
        """HuggingFace repository ID used by ``grelu.resources.load_model``."""
        return self._repo_id

    @property
    def checkpoint_filename(self) -> str:
        """Checkpoint filename used by ``grelu.resources.load_model``."""
        return self._filename

    def load(self) -> Any:
        """Load and cache the HF/gReLU Decima model.

        The environment check happens before importing gReLU so callers get a
        deterministic remediation message even if the default env lacks the
        right model-zoo loader.
        """
        if self._model is not None:
            return self._model

        _ensure_decima_env()
        grelu_resources = _import_grelu_resources()

        load_model = getattr(grelu_resources, "load_model", None)
        if load_model is None:  # pragma: no cover - depends on gReLU version
            raise DecimaEnvUnavailable(
                "grelu.resources.load_model is unavailable. Recreate the "
                "'gReLu-decima-hf' env with an unpinned recent gReLU and "
                "huggingface_hub>=0.23."
            )

        try:
            self._model = load_model(
                repo_id=self.repo_id,
                filename=self.checkpoint_filename,
                device=self.device,
            )
        except TypeError:
            # Some gReLU builds may not expose all keyword arguments. Keep a
            # narrow fallback while preserving repo/filename selection.
            try:
                self._model = load_model(
                    repo_id=self.repo_id,
                    filename=self.checkpoint_filename,
                )
            except Exception as exc:  # pragma: no cover - env/network dependent
                raise self._load_error(exc) from exc
        except Exception as exc:  # pragma: no cover - env/network dependent
            raise self._load_error(exc) from exc

        if hasattr(self._model, "eval"):
            self._model.eval()
        return self._model

    def _load_error(self, exc: Exception) -> DecimaEnvUnavailable:
        return DecimaEnvUnavailable(
            "Failed to load mammalian Decima from HuggingFace via "
            "grelu.resources.load_model(repo_id={!r}, filename={!r}). Confirm "
            "you activated 'gReLu-decima-hf', installed an unpinned recent "
            "gReLU plus huggingface_hub>=0.23, and have outbound/HF access. "
            "Original error: {}".format(
                self.repo_id,
                self.checkpoint_filename,
                exc,
            )
        )

    def predict(
        self,
        sequences: str | Sequence[str],
        celltypes: Optional[Iterable[str | int]] = None,
        **kwargs: Any,
    ) -> Any:
        """Predict activity for one or more sequences using loaded Decima.

        gReLU model APIs differ slightly across releases. This method first
        tries to pass ``celltypes`` through; if the model API does not support
        that argument, it falls back to raw prediction and annotates the return
        with the requested celltypes rather than silently claiming filtering.
        """
        model = self.load()
        seqs = [sequences] if isinstance(sequences, str) else list(sequences)
        requested_celltypes = list(celltypes) if celltypes is not None else None

        if hasattr(model, "predict_on_seqs"):
            try:
                return model.predict_on_seqs(
                    seqs,
                    celltypes=requested_celltypes,
                    device=self.device,
                    **kwargs,
                )
            except TypeError:
                try:
                    raw = model.predict_on_seqs(seqs, device=self.device, **kwargs)
                except TypeError:
                    raw = model.predict_on_seqs(seqs, **kwargs)
                if requested_celltypes is not None:
                    return {
                        "predictions": raw,
                        "celltypes_requested": requested_celltypes,
                        "note": (
                            "Underlying Decima predict_on_seqs API did not "
                            "accept celltypes; returned unfiltered predictions."
                        ),
                    }
                return raw

        if hasattr(model, "predict"):
            try:
                return model.predict(seqs, celltypes=requested_celltypes, **kwargs)
            except TypeError:
                raw = model.predict(seqs, **kwargs)
                if requested_celltypes is not None:
                    return {
                        "predictions": raw,
                        "celltypes_requested": requested_celltypes,
                        "note": (
                            "Underlying Decima predict API did not accept "
                            "celltypes; returned unfiltered predictions."
                        ),
                    }
                return raw

        if callable(model):
            try:
                return model(seqs, celltypes=requested_celltypes, **kwargs)
            except TypeError:
                return model(seqs, **kwargs)

        raise AttributeError(
            "Loaded Decima model has no recognised prediction method "
            "(expected predict_on_seqs, predict, or callable model)."
        )


__all__ = [
    "DEFAULT_DECIMA_CHECKPOINT",
    "DEFAULT_DECIMA_FILENAME",
    "DEFAULT_DECIMA_REPO_ID",
    "EXPECTED_DECIMA_ENV",
    "DecimaEnvUnavailable",
    "MammalianDecimaLoader",
]
