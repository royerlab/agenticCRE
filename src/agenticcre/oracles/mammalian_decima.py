"""Loader + cross-env bridge for mammalian (human) Decima checkpoints.

The ``decima`` package is installed **only** in the isolated ``gReLu-decima-hf``
conda env (decima 0.7.2 / torch 2.13).  The AgenticCRE MCP servers run in
``gReLu``, where ``importlib.util.find_spec("decima")`` returns ``None``.  So a
prediction issued from ``gReLu`` is executed *out of process*:

    conda run -n gReLu-decima-hf python -m agenticcre.oracles._decima_worker

When the current interpreter can already import ``decima`` the same code path
runs in-process and the subprocess is skipped.

Model API (verified against decima 0.7.2)
-----------------------------------------
``LightningModel`` exposes ``forward``/``__call__``, ``load_safetensor``,
``load_from_checkpoint``, ``make_predict_loader``, ``predict_on_dataset``,
``predict_step`` and ``get_task_idxs``.  There is **no** ``predict_on_seqs`` and
**no** ``predict``.  ``rep0.safetensors`` is the default because
``load_from_checkpoint`` on ``rep0.ckpt`` raises ``UnpicklingError`` under
torch >= 2.6 (numpy globals blocked by ``weights_only=True``); ``.ckpt`` remains
selectable and is loaded with that guard relaxed.

Input geometry
--------------
Decima consumes ``(B, 5, 524288)`` -- 4 one-hot channels + 1 gene-mask channel,
anchored on a *named gene* -- and predicts that gene's pseudobulk expression
across 8,856 tracks.  A bare ~200 bp enhancer string is **not** a valid input;
it must be spliced into the anchor gene's genomic window.  See
:mod:`agenticcre.oracles._decima_worker`.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence

from agenticcre.oracles._decima_worker import (
    RESPONSE_BEGIN,
    RESPONSE_END,
    DecimaWorkerError,
)

EXPECTED_DECIMA_ENV = "gReLu-decima-hf"
DEFAULT_DECIMA_REPO_ID = "Genentech/decima-model"
#: ``.ckpt`` cannot be deserialised under torch >= 2.6 (see module docstring),
#: so the safetensors replicate is the default.  ``.ckpt`` stays selectable.
DEFAULT_DECIMA_FILENAME = "rep0.safetensors"
LEGACY_DECIMA_FILENAME = "rep0.ckpt"
# Backwards-compatible alias used by Phase 1/4 wrappers and docs.
DEFAULT_DECIMA_CHECKPOINT = DEFAULT_DECIMA_REPO_ID
SUPPORTED_ORGANISMS = frozenset({"human"})

DECIMA_DATA_REPO_ID = "Genentech/decima-data"
DECIMA_METADATA_FILENAME = "metadata.h5ad"
DECIMA_CONTEXT_SIZE = 524_288

#: Timeout for one out-of-process Decima call. A CPU forward pass on a
#: 524,288 bp input takes ~16 s, plus ~6 s model load and ~3 s metadata read.
DEFAULT_BRIDGE_TIMEOUT_S = 1800


class DecimaEnvUnavailable(RuntimeError):
    """Raised when the HF Decima oracle cannot be reached from this process."""


def _normalise_organism(organism: str) -> str:
    value = organism.strip().lower().replace(" ", "_")
    aliases = {"homo_sapiens": "human", "hsapiens": "human"}
    return aliases.get(value, value)


def decima_importable() -> bool:
    """True when ``decima`` can be imported by the *current* interpreter.

    ``sys.modules`` is consulted first so an already-imported (or test-injected)
    module counts; ``find_spec`` raises ``ValueError`` for modules whose
    ``__spec__`` is ``None``, which is exactly the hand-built case.
    """
    if "decima" in sys.modules:
        return True
    try:
        return importlib.util.find_spec("decima") is not None
    except (ImportError, ValueError):  # pragma: no cover - broken namespace pkg
        return False


def decima_env_name() -> str:
    """Conda env that owns the ``decima`` package."""
    try:
        from agenticcre.data import paths

        resolved = paths.resolve("decima_env_name")
    except Exception:  # pragma: no cover - paths module optional at import time
        resolved = None
    return resolved or os.environ.get("AGENTICCRE_DECIMA_ENV") or EXPECTED_DECIMA_ENV


def _ensure_decima_env() -> None:
    """Guard for the **in-process** path only.

    Raises when this interpreter cannot import ``decima``.  Callers that want
    the cross-env bridge must go through :meth:`MammalianDecimaLoader.predict`,
    which routes to a subprocess instead of raising.
    """
    if decima_importable():
        return
    current = os.environ.get("CONDA_DEFAULT_ENV", "<unset>")
    raise DecimaEnvUnavailable(
        f"The `decima` package is not importable in the current interpreter "
        f"(conda env {current!r}). In-process loading requires the "
        f"'{EXPECTED_DECIMA_ENV}' env. Prediction from other envs is still "
        "supported: MammalianDecimaLoader.predict() bridges to "
        f"'{decima_env_name()}' via `conda run`."
    )


def _split_checkpoint(checkpoint: str, filename: Optional[str]) -> tuple[str, str]:
    """Return ``(repo_id, filename)`` from flexible checkpoint inputs.

    Supported forms:
    - ``checkpoint="Genentech/decima-model", filename="rep0.safetensors"``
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


def _import_decima_lightning() -> Any:
    try:
        from decima.model.lightning import LightningModel  # type: ignore
    except Exception as exc:  # pragma: no cover - env-dependent
        raise DecimaEnvUnavailable(
            "Could not import `decima.model.lightning.LightningModel` in "
            f"'{EXPECTED_DECIMA_ENV}'. Recreate the env with "
            "scripts/envs/create_grelu_decima_hf.sh."
        ) from exc
    return LightningModel


def _import_hf_hub_download() -> Any:
    try:
        from huggingface_hub import hf_hub_download  # type: ignore
    except Exception as exc:  # pragma: no cover - env-dependent
        raise DecimaEnvUnavailable(
            "Could not import huggingface_hub.hf_hub_download in "
            f"'{EXPECTED_DECIMA_ENV}'. Recreate the env with "
            "scripts/envs/create_grelu_decima_hf.sh."
        ) from exc
    return hf_hub_download


def resolve_metadata_h5ad(local_files_only: bool = True) -> str:
    """Locate ``metadata.h5ad`` (the gene-anchoring table).

    Order: ``AGENTICCRE_DECIMA_METADATA_H5AD`` / ``configs/paths.yaml`` ->
    HuggingFace cache (``Genentech/decima-data``, ``repo_type="dataset"``).
    Never a hardcoded absolute lab path.
    """
    try:
        from agenticcre.data import paths

        configured = paths.resolve("decima_metadata_h5ad")
    except Exception:  # pragma: no cover
        configured = os.environ.get("AGENTICCRE_DECIMA_METADATA_H5AD")
    if configured and Path(configured).is_file():
        return str(configured)

    hf_hub_download = _import_hf_hub_download()
    try:
        return str(
            hf_hub_download(
                repo_id=DECIMA_DATA_REPO_ID,
                filename=DECIMA_METADATA_FILENAME,
                repo_type="dataset",
                local_files_only=local_files_only,
            )
        )
    except Exception as exc:
        raise DecimaEnvUnavailable(
            "Could not locate Decima's metadata.h5ad (per-gene 524,288 bp window "
            "and gene-mask offsets). Set AGENTICCRE_DECIMA_METADATA_H5AD, add "
            "`decima_metadata_h5ad` to configs/paths.yaml, or pre-populate the HF "
            f"cache for {DECIMA_DATA_REPO_ID!r} (repo_type='dataset', ~3.3 GB). "
            f"Original error: {exc}"
        ) from exc


def _validate_hg38_fasta(path: str) -> str:
    """Reject missing overrides and detectable assembly mismatches.

    A FASTA filename does not establish its assembly. When a samtools/pyfaidx
    index is available, check the primary chromosome 1 length against GRCh38.
    Without an index we trust the explicitly configured hg38 resource (or the
    manifest's pinned GRCh38 source); do not scan/reindex a 3 GB genome here.
    """
    fasta = Path(path).expanduser()
    if not fasta.is_file():
        raise DecimaEnvUnavailable(f"Configured hg38 FASTA does not exist: {fasta}")
    index = Path(str(fasta) + ".fai")
    if index.is_file():
        lengths = {}
        try:
            for line in index.read_text().splitlines():
                fields = line.split("\t")
                lengths[fields[0]] = int(fields[1])
        except (IndexError, ValueError) as exc:
            raise DecimaEnvUnavailable(f"Invalid FASTA index: {index}") from exc
        # Decima's metadata uses UCSC chromosome names, including chr1.
        if lengths.get("chr1") != 248_956_422:
            raise DecimaEnvUnavailable(
                f"Decima requires hg38/GRCh38 with UCSC chromosome names; "
                f"{index} has chr1 length {lengths.get('chr1')!r}, expected 248956422."
            )
    return str(fasta)


def resolve_hg38_fasta() -> str:
    """Locate an hg38 FASTA for sequence extraction.

    genomepy's ``hg38`` install is *not* assumed -- on this cluster only GRCz11
    and danRer11 are present, and Decima's default ``genome="hg38"`` would
    trigger a UCSC download.  gReLU's ``intervals_to_strings`` accepts a local
    FASTA path, so a configured path wins; ``"hg38"`` is the last resort.
    """
    try:
        from agenticcre.data import paths

        configured = paths.resolve("hg38_fasta")
    except Exception:  # pragma: no cover
        configured = os.environ.get("AGENTICCRE_HG38_FASTA")
    if configured:
        return _validate_hg38_fasta(configured)
    genomepy_hg38 = Path.home() / ".local" / "share" / "genomes" / "hg38" / "hg38.fa"
    if genomepy_hg38.is_file():
        return _validate_hg38_fasta(str(genomepy_hg38))
    return "hg38"


@dataclass
class MammalianDecimaLoader:
    """Loader + cross-env bridge for ``Genentech/decima-model``.

    Parameters
    ----------
    organism:
        Only ``"human"`` is supported. ``decima.constants.SUPPORTED_GENOMES``
        is ``{"hg38"}`` and all four replicates are the same 8,856-task human
        model, so mouse must continue to route to gReLU Borzoi.
    checkpoint:
        HuggingFace repository identifier. May use ``"repo::filename"`` form.
    filename:
        Checkpoint file within the HF repository. Defaults to
        ``"rep0.safetensors"``.
    device:
        Device string passed through to the worker (``"cpu"``, ``"cuda"``,
        ``"cuda:0"``, or an int).
    """

    organism: str = "human"
    checkpoint: str = DEFAULT_DECIMA_REPO_ID
    filename: Optional[str] = DEFAULT_DECIMA_FILENAME
    device: Any = "cpu"
    revision: Optional[str] = None
    cache_dir: Optional[str] = None
    token: Optional[str] = None
    local_files_only: bool = False
    env_name: Optional[str] = None
    timeout_s: int = DEFAULT_BRIDGE_TIMEOUT_S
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

    # -- introspection ----------------------------------------------------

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

    @property
    def worker_env(self) -> str:
        """Conda env used for the out-of-process bridge."""
        return self.env_name or decima_env_name()

    # -- checkpoint download ---------------------------------------------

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

    def resolve_checkpoint_path(self) -> str:
        """Local checkpoint path, downloading through the HF cache if needed."""
        if self._checkpoint_path is None:
            self._checkpoint_path = self._download_checkpoint()
        return self._checkpoint_path

    # -- in-process load --------------------------------------------------

    def load(self) -> Any:
        """Load the Decima ``LightningModel`` **in this interpreter**.

        Requires ``decima`` to be importable here; raises
        :class:`DecimaEnvUnavailable` otherwise.  Use :meth:`predict` for the
        env-agnostic path.
        """
        if self._model is not None:
            return self._model

        _ensure_decima_env()
        _import_decima_lightning()
        checkpoint_path = self.resolve_checkpoint_path()
        device = _normalise_device(self.device)

        from agenticcre.oracles import _decima_worker

        try:
            self._model = _decima_worker._load_model(checkpoint_path, device)
        except Exception as exc:  # pragma: no cover - checkpoint/API dependent
            raise self._load_error(exc, stage="load") from exc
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

    # -- cross-env bridge -------------------------------------------------

    def _worker_env(self) -> Dict[str, str]:
        """Environment for the subprocess: repo on PYTHONPATH, conda libs first.

        ``CONDA_PREFIX`` / ``CONDA_DEFAULT_ENV`` are deliberately **left intact**:
        stripping them makes ``conda run -n`` fall back to whatever ``python``
        is first on ``PATH`` (i.e. the *calling* env), which silently produced
        ``ModuleNotFoundError: No module named 'decima'`` inside a subprocess
        that was supposed to be in the decima env.
        """
        env = dict(os.environ)
        repo_src = str(Path(__file__).resolve().parents[2])
        existing = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = f"{repo_src}:{existing}" if existing else repo_src

        # The documented gReLu-env gotcha: without the env's own lib/ first,
        # importing sqlite3 via genomepy dies with a CXXABI_1.3.15 error that
        # looks like a real code bug.
        prefix = _conda_env_prefix(self.worker_env)
        if prefix:
            lib = str(Path(prefix) / "lib")
            ld = env.get("LD_LIBRARY_PATH", "")
            env["LD_LIBRARY_PATH"] = f"{lib}:{ld}" if ld else lib
        return env

    def run_worker(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """Execute ``request`` in-process when possible, else via ``conda run``."""
        if decima_importable():
            from agenticcre.oracles import _decima_worker

            try:
                return _decima_worker.run_request(request)
            except DecimaWorkerError:
                raise
            except Exception as exc:
                raise self._load_error(exc, stage="predict") from exc

        conda = os.environ.get("CONDA_EXE") or shutil.which("conda")
        if not conda:
            raise DecimaEnvUnavailable(
                "`decima` is not importable here and no `conda` executable was "
                "found to bridge into "
                f"'{self.worker_env}'. Run `module load anaconda` first, or "
                "execute inside the decima env."
            )

        # Name the interpreter by absolute path when the prefix is known, so the
        # subprocess cannot resolve `python` off the caller's PATH even if conda's
        # activation is partial. `conda run -n` still performs the activation.
        prefix = _conda_env_prefix(self.worker_env)
        python_exe = str(Path(prefix) / "bin" / "python") if prefix else "python"
        cmd = [
            conda,
            "run",
            "--no-capture-output",
            "-n",
            self.worker_env,
            python_exe,
            "-m",
            "agenticcre.oracles._decima_worker",
        ]
        try:
            completed = subprocess.run(
                cmd,
                input=json.dumps(request),
                capture_output=True,
                text=True,
                env=self._worker_env(),
                timeout=self.timeout_s,
            )
        except subprocess.TimeoutExpired as exc:
            raise DecimaEnvUnavailable(
                f"Decima worker timed out after {self.timeout_s}s in env "
                f"'{self.worker_env}'. A CPU forward pass on a 524,288 bp input "
                "takes ~16 s; raise timeout_s or route to a GPU."
            ) from exc

        payload = _extract_response(completed.stdout)
        if payload is None:
            raise DecimaEnvUnavailable(
                "Decima worker returned no framed JSON response "
                f"(exit={completed.returncode}, env='{self.worker_env}').\n"
                f"stdout tail: {completed.stdout[-2000:]!r}\n"
                f"stderr tail: {completed.stderr[-2000:]!r}"
            )
        if not payload.get("ok"):
            error_type = payload.get("error_type", "RuntimeError")
            message = payload.get("error", "unknown worker error")
            if error_type == "DecimaWorkerError":
                raise DecimaWorkerError(message)
            raise DecimaEnvUnavailable(
                f"Decima worker failed in env '{self.worker_env}': {message}\n"
                f"{payload.get('traceback', '')}"
            )
        return payload

    # -- prediction -------------------------------------------------------

    def predict(
        self,
        sequences: str | Sequence[str] | None,
        celltypes: Optional[Iterable[str | int]] = None,
        *,
        anchor_gene: str = "SOX2",
        insert_offset_bp: int = -10_000,
        genome_fasta: Optional[str] = None,
        metadata_h5ad: Optional[str] = None,
        device: Optional[Any] = None,
        include_reference_delta: bool = False,
        return_tracks: bool = False,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """Predict ``anchor_gene`` expression with ``sequences`` spliced into its locus.

        Decima does not score a bare enhancer.  Each candidate element is
        substituted into the anchor gene's 524,288 bp window at
        ``insert_offset_bp`` from the TSS (negative = upstream, transcription
        orientation), and the model returns the anchor gene's pseudobulk
        expression across 8,856 tracks.  Pass ``sequences=None`` for the
        unedited reference window.

        Returns one result dict per sequence, or a single dict when a single
        sequence (or ``None``) is given.
        """
        if kwargs:
            raise TypeError(
                f"predict() got unexpected keyword arguments: {sorted(kwargs)}"
            )

        if sequences is None:
            seqs: List[Optional[str]] = [None]
            single = True
        elif isinstance(sequences, str):
            seqs = [sequences]
            single = True
        else:
            seqs = list(sequences)
            single = False

        requested_celltypes = list(celltypes) if celltypes is not None else None
        resolved_device = _normalise_device(
            self.device if device is None else device
        )
        genome = genome_fasta or resolve_hg38_fasta()
        metadata = metadata_h5ad or self._resolve_metadata()
        checkpoint_path = self.resolve_checkpoint_path()

        results: List[Dict[str, Any]] = []
        for sequence in seqs:
            request = {
                "op": "predict",
                "checkpoint_path": checkpoint_path,
                "metadata_h5ad": metadata,
                "genome_fasta": genome,
                "device": resolved_device,
                "anchor_gene": anchor_gene,
                "sequence": sequence,
                "insert_offset_bp": int(insert_offset_bp),
                "celltypes": requested_celltypes,
                "include_reference_delta": bool(include_reference_delta),
                "return_tracks": bool(return_tracks),
            }
            results.append(self.run_worker(request))

        if single:
            return results[0]
        return {"ok": True, "n_sequences": len(results), "results": results}

    def list_celltypes(self) -> Dict[str, Any]:
        """Decima's real cell-type vocabulary, straight from the checkpoint header.

        No ``metadata.h5ad`` download needed: ``load_safetensor`` populates
        ``model.data_params["tasks"]`` from the safetensors metadata header, and
        that table is row-identical to the h5ad ``obs``.
        """
        return self.run_worker(
            {
                "op": "list_celltypes",
                "checkpoint_path": self.resolve_checkpoint_path(),
                "device": _normalise_device(self.device),
            }
        )

    def probe(self) -> Dict[str, Any]:
        """Report the decima/torch versions actually reachable from here."""
        return self.run_worker({"op": "probe"})

    def _resolve_metadata(self) -> str:
        """metadata.h5ad path, resolved in whichever env owns huggingface_hub."""
        try:
            return resolve_metadata_h5ad()
        except DecimaEnvUnavailable:
            if decima_importable():
                raise
        # huggingface_hub missing here -> let the worker resolve it. Nothing to
        # pass through; the worker requires an explicit path, so surface the
        # standard HF cache location computed without importing the library.
        cache = Path(
            os.environ.get("HF_HUB_CACHE")
            or os.environ.get("HUGGINGFACE_HUB_CACHE")
            or (Path.home() / ".cache" / "huggingface" / "hub")
        )
        pattern = "datasets--Genentech--decima-data/snapshots/*/metadata.h5ad"
        matches = sorted(cache.glob(pattern))
        if matches:
            return str(matches[0])
        raise DecimaEnvUnavailable(
            "Could not resolve Decima metadata.h5ad from this env. Set "
            "AGENTICCRE_DECIMA_METADATA_H5AD or add `decima_metadata_h5ad` to "
            "configs/paths.yaml."
        )


@lru_cache(maxsize=8)
def _conda_env_prefix(env_name: str) -> Optional[str]:
    """Resolve ``env_name`` to a conda prefix.

    ``conda env list --json`` is authoritative -- envs on this cluster live
    under several ``envs_dirs`` roots (``/hpc/mydata/...``, ``~/.conda/envs``,
    ...), so guessing from ``CONDA_PREFIX``'s parent alone finds the wrong one
    or nothing.
    """
    if os.path.isdir(env_name):
        return env_name

    exe = os.environ.get("CONDA_EXE") or shutil.which("conda")
    if exe:
        try:
            completed = subprocess.run(
                [exe, "env", "list", "--json"],
                capture_output=True,
                text=True,
                timeout=120,
            )
            for prefix in json.loads(completed.stdout).get("envs", []):
                if os.path.basename(prefix) == env_name:
                    return str(prefix)
        except Exception:  # pragma: no cover - conda CLI dependent
            pass

    roots: List[Path] = []
    current_prefix = os.environ.get("CONDA_PREFIX")
    if current_prefix:
        roots.append(Path(current_prefix).parent)
    for base in os.environ.get("CONDA_ENVS_PATH", "").split(os.pathsep):
        if base:
            roots.append(Path(base))
    if exe:
        roots.append(Path(exe).resolve().parents[1] / "envs")
    for root in roots:
        candidate = root / env_name
        if candidate.is_dir():
            return str(candidate)
    return None


def _extract_response(stdout: str) -> Optional[Dict[str, Any]]:
    """Pull the sentinel-framed JSON payload out of noisy worker stdout."""
    if RESPONSE_BEGIN not in stdout or RESPONSE_END not in stdout:
        return None
    body = stdout.rsplit(RESPONSE_BEGIN, 1)[1].split(RESPONSE_END, 1)[0]
    try:
        parsed = json.loads(body.strip())
    except Exception:
        return None
    return parsed if isinstance(parsed, dict) else None


__all__ = [
    "DECIMA_CONTEXT_SIZE",
    "DEFAULT_DECIMA_CHECKPOINT",
    "DEFAULT_DECIMA_FILENAME",
    "DEFAULT_DECIMA_REPO_ID",
    "EXPECTED_DECIMA_ENV",
    "LEGACY_DECIMA_FILENAME",
    "DecimaEnvUnavailable",
    "DecimaWorkerError",
    "MammalianDecimaLoader",
    "decima_env_name",
    "decima_importable",
    "resolve_hg38_fasta",
    "resolve_metadata_h5ad",
]
