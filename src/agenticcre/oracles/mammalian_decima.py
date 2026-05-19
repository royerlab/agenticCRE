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
DEFAULT_DECIMA_CHECKPOINT = "Genentech/decima-model"
SUPPORTED_ORGANISMS = frozenset({"human"})


class DecimaEnvUnavailable(RuntimeError):
    """Raised when the HF Decima oracle is requested from the wrong env."""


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


@dataclass
class MammalianDecimaLoader:
    """Lazy loader for ``Genentech/decima-model``.

    Parameters
    ----------
    organism:
        Currently only ``"human"`` is supported. Mouse Decima parity is out of
        scope for v1.
    checkpoint:
        HuggingFace/gReLU model-zoo identifier.
    device:
        Device passed through to the underlying gReLU loader when supported.
    """

    organism: str = "human"
    checkpoint: str = DEFAULT_DECIMA_CHECKPOINT
    device: Any = 0
    _model: Optional[Any] = field(default=None, init=False, repr=False)

    def __post_init__(self) -> None:
        self.organism = _normalise_organism(self.organism)
        if self.organism not in SUPPORTED_ORGANISMS:
            raise ValueError(
                "Mammalian Decima v1 supports only organism='human'; "
                f"got {self.organism!r}. Use gReLU Borzoi for mouse designs."
            )

    def load(self) -> Any:
        """Load and cache the HF/gReLU Decima model.

        The environment check happens before importing gReLU so callers get a
        deterministic remediation message even if the default env lacks the
        right model-zoo loader.
        """
        if self._model is not None:
            return self._model

        _ensure_decima_env()

        try:
            from grelu import resources as grelu_resources  # type: ignore
        except Exception as exc:  # pragma: no cover - env-dependent
            raise DecimaEnvUnavailable(
                "Could not import grelu.resources in 'gReLu-decima-hf'. Recreate "
                "the env with scripts/envs/create_grelu_decima_hf.sh."
            ) from exc

        load_model = getattr(grelu_resources, "load_model", None)
        if load_model is None:  # pragma: no cover - depends on gReLU version
            raise DecimaEnvUnavailable(
                "grelu.resources.load_model is unavailable. Recreate the "
                "'gReLu-decima-hf' env with an unpinned recent gReLU and "
                "huggingface_hub>=0.23."
            )

        try:
            self._model = load_model(self.checkpoint, device=self.device)
        except TypeError:  # Older gReLU loaders may not accept device.
            self._model = load_model(self.checkpoint)
        return self._model

    def predict(
        self,
        sequences: str | Sequence[str],
        celltypes: Optional[Iterable[str | int]] = None,
        **kwargs: Any,
    ) -> Any:
        """Predict activity for one or more sequences using loaded Decima.

        This is a thin compatibility shim over the underlying gReLU model. The
        exact return structure is intentionally left as the model-native object
        until Phase 5 pins the HF Decima API with an integration smoke test.
        """
        model = self.load()
        seqs = [sequences] if isinstance(sequences, str) else list(sequences)

        if hasattr(model, "predict_on_seqs"):
            return model.predict_on_seqs(seqs, celltypes=celltypes, **kwargs)
        if hasattr(model, "predict"):
            return model.predict(seqs, celltypes=celltypes, **kwargs)
        if callable(model):
            return model(seqs, celltypes=celltypes, **kwargs)

        raise AttributeError(
            "Loaded Decima model has no recognised prediction method "
            "(expected predict_on_seqs, predict, or callable model)."
        )
