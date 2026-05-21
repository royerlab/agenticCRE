"""Loader for mammalian Decima checkpoints from HuggingFace.

The default AgenticCRE ``gReLu`` conda environment remains optimized for the
zebrafish MVP. Mammalian Decima is isolated in ``gReLu-decima-hf`` and loaded
using the native Decima model-card recipe:

    from decima.model.lightning import LightningModel
    from huggingface_hub import hf_hub_download

    ckpt_path = hf_hub_download("Genentech/decima-model", filename="rep0.ckpt")
    model = LightningModel.load_from_checkpoint(ckpt_path)
    model.eval()

For safetensor files, Decima exposes ``LightningModel.load_safetensor(path)``.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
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
            "'gReLu' env does not install the native `decima` package needed "
            "to load HuggingFace checkpoints such as 'Genentech/decima-model'."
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


def _normalise_device(device: Any) -> str:
    """Return a PyTorch/Lightning-friendly device string."""
    if isinstance(device, int):
        return f"cuda:{device}" if device >= 0 else "cpu"
    text = str(device)
    if text.isdigit():
        return f"cuda:{text}"
    return text


def _is_safetensor(filename: str) -> bool:
    suffix = Path(filename).suffix.lower()
    return suffix in {".safetensor", ".safetensors"}


def _import_decima_lightning() -> Any:
    try:
        from decima.model.lightning import LightningModel  # type: ignore
    except Exception as exc:  # pragma: no cover - env-dependent
        raise DecimaEnvUnavailable(
            "Could not import `decima.model.lightning.LightningModel` in "
            "'gReLu-decima-hf'. Recreate the env with "
            "scripts/envs/create_grelu_decima_hf.sh."
        ) from exc
    return LightningModel


def _import_hf_hub_download() -> Any:
    try:
        from huggingface_hub import hf_hub_download  # type: ignore
    except Exception as exc:  # pragma: no cover - env-dependent
        raise DecimaEnvUnavailable(
            "Could not import huggingface_hub.hf_hub_download in "
            "'gReLu-decima-hf'. Recreate the env with "
            "scripts/envs/create_grelu_decima_hf.sh."
        ) from exc
    return hf_hub_download


@dataclass
class MammalianDecimaLoader:
    """Lazy loader for ``Genentech/decima-model``.

    Parameters
    ----------
    organism:
        Currently only ``"human"`` is supported by the default
        ``Genentech/decima-model`` path. Mouse Decima checkpoints in the broader
        gReLU model zoo can be added by passing explicit repo/filename once the
        checkpoint API is validated.
    checkpoint:
        HuggingFace repository identifier. May optionally use
        ``"repo::filename"`` form to select a replicate/file.
    filename:
        Checkpoint file within the HF repository. Defaults to ``"rep0.ckpt"``.
    device:
        Device used after loading via ``model.to(device)`` when available.
    revision, cache_dir, token, local_files_only:
        Passed through to ``huggingface_hub.hf_hub_download``.
    """

    organism: str = "human"
    checkpoint: str = DEFAULT_DECIMA_REPO_ID
    filename: Optional[str] = DEFAULT_DECIMA_FILENAME
    device: Any = "cpu"
    revision: Optional[str] = None
    cache_dir: Optional[str] = None
    token: Optional[str] = None
    local_files_only: bool = False
    _model: Optional[Any] = field(default=None, init=False, repr=False)
    _repo_id: str = field(default="", init=False, repr=False)
    _filename: str = field(default="", init=False, repr=False)
    _checkpoint_path: Optional[str] = field(default=None, init=False, repr=False)

    def __post_init__(self) -> None:
        self.organism = _normalise_organism(self.organism)
        if self.organism not in SUPPORTED_ORGANISMS:
            raise ValueError(
                "Mammalian Decima default loader currently supports only "
                "organism='human' for Genentech/decima-model; "
                f"got {self.organism!r}. Use gReLU Borzoi for mouse until the "
                "mouse Decima checkpoint path is validated."
            )
        self._repo_id, self._filename = _split_checkpoint(
            self.checkpoint,
            self.filename,
        )

    @property
    def repo_id(self) -> str:
        """HuggingFace repository ID passed to ``hf_hub_download``."""
        return self._repo_id

    @property
    def checkpoint_filename(self) -> str:
        """Checkpoint filename passed to ``hf_hub_download``."""
        return self._filename

    @property
    def checkpoint_path(self) -> Optional[str]:
        """Local path returned by ``hf_hub_download`` after ``load()``."""
        return self._checkpoint_path

    def _download_checkpoint(self) -> str:
        hf_hub_download = _import_hf_hub_download()
        try:
            return hf_hub_download(
                repo_id=self.repo_id,
                filename=self.checkpoint_filename,
                revision=self.revision,
                cache_dir=self.cache_dir,
                token=self.token,
                local_files_only=self.local_files_only,
            )
        except Exception as exc:  # pragma: no cover - network/cache dependent
            raise self._load_error(exc, stage="download") from exc

    def load(self) -> Any:
        """Download, load, cache, and ``eval()`` the Decima Lightning model."""
        if self._model is not None:
            return self._model

        _ensure_decima_env()
        LightningModel = _import_decima_lightning()
        self._checkpoint_path = self._download_checkpoint()

        try:
            if _is_safetensor(self.checkpoint_filename):
                self._model = LightningModel.load_safetensor(self._checkpoint_path)
            else:
                self._model = LightningModel.load_from_checkpoint(self._checkpoint_path)
        except Exception as exc:  # pragma: no cover - checkpoint/API dependent
            raise self._load_error(exc, stage="load") from exc

        if hasattr(self._model, "to"):
            try:
                self._model.to(_normalise_device(self.device))
            except Exception as exc:  # pragma: no cover - device dependent
                raise self._load_error(exc, stage="move-to-device") from exc
        if hasattr(self._model, "eval"):
            self._model.eval()
        return self._model

    def _load_error(self, exc: Exception, *, stage: str) -> DecimaEnvUnavailable:
        return DecimaEnvUnavailable(
            "Failed to {} mammalian Decima from HuggingFace using native "
            "Decima loader (repo_id={!r}, filename={!r}). Confirm you activated "
            "'gReLu-decima-hf', installed the `decima` package plus "
            "huggingface_hub>=0.23, and have outbound/HF access or a populated "
            "HF cache. Original error: {}".format(
                stage,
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

        The native Decima model API may differ across releases. This method
        tries common prediction entry points and falls back gracefully when the
        prediction method does not accept ``celltypes=``.
        """
        model = self.load()
        seqs = [sequences] if isinstance(sequences, str) else list(sequences)
        requested_celltypes = list(celltypes) if celltypes is not None else None

        for method_name in ("predict_on_seqs", "predict"):
            if not hasattr(model, method_name):
                continue
            method = getattr(model, method_name)
            try:
                return method(seqs, celltypes=requested_celltypes, **kwargs)
            except TypeError:
                raw = method(seqs, **kwargs)
                if requested_celltypes is not None:
                    return {
                        "predictions": raw,
                        "celltypes_requested": requested_celltypes,
                        "note": (
                            f"Underlying Decima {method_name} API did not "
                            "accept celltypes; returned unfiltered predictions."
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
