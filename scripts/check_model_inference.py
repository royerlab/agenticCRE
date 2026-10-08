#!/usr/bin/env python3
"""Run a real, CPU model forward pass through an AgenticCRE gReLU wrapper.

The checkpoint must be supplied locally with a JSON provenance record.  This
script checks its digest, places it in a private Hugging Face cache bound to the
recorded immutable revision, then runs with Hugging Face offline mode enabled.
The reported result is a software inference smoke only; it does not establish
scientific correctness or checkpoint suitability for a biological question.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tempfile
import traceback
from typing import Any


_MODELS = {
    ("mpra-gosai", "human"): {
        "repo_id": "Genentech/human-mpra-gosai-2024-model",
        "filename": "model.ckpt",
    },
    ("catlas", "human"): {
        "repo_id": "Genentech/human-atac-catlas-model",
        "filename": "model.ckpt",
    },
    ("borzoi", "human"): {"repo_id": "Genentech/borzoi-model", "filename": "human_rep0.ckpt"},
    ("borzoi", "mouse"): {"repo_id": "Genentech/borzoi-model", "filename": "mouse_rep0.ckpt"},
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_inputs(
    model: str, organism: str, weights: Path, provenance_path: Path
) -> tuple[dict[str, Any], Path]:
    key = (model, organism)
    if key not in _MODELS:
        raise ValueError(f"Unsupported AgenticCRE gReLU model pair: {key!r}")
    weights = weights.expanduser().resolve(strict=True)
    if not weights.is_file():
        raise ValueError(f"Checkpoint is not a regular file: {weights}")
    try:
        provenance = json.loads(provenance_path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot read provenance JSON: {exc}") from exc
    if not isinstance(provenance, dict):
        raise ValueError("Provenance JSON must contain an object")

    required = ("repo_id", "filename", "revision", "source_url", "sha256")
    missing = [name for name in required if not provenance.get(name)]
    if missing:
        raise ValueError(f"Provenance is missing required fields: {', '.join(missing)}")
    expected_model = _MODELS[key]
    if provenance["repo_id"] != expected_model["repo_id"]:
        raise ValueError(
            f"Provenance repo_id {provenance['repo_id']!r} does not match the "
            f"AgenticCRE registry repo {expected_model['repo_id']!r}"
        )
    if provenance["filename"] != expected_model["filename"]:
        raise ValueError(
            f"Provenance filename {provenance['filename']!r} does not match "
            f"the AgenticCRE registry filename {expected_model['filename']!r}"
        )
    revision = str(provenance["revision"])
    if not re.fullmatch(r"[0-9a-fA-F]{40}", revision):
        raise ValueError("Provenance revision must be a full 40-character commit SHA")
    expected_sha = str(provenance["sha256"]).lower()
    if not re.fullmatch(r"[0-9a-f]{64}", expected_sha):
        raise ValueError("Provenance sha256 must be a 64-character lowercase hex digest")
    expected_url = (
        f"https://huggingface.co/{provenance['repo_id']}/resolve/"
        f"{revision}/{provenance['filename']}"
    )
    if provenance["source_url"] != expected_url:
        raise ValueError(f"Provenance source_url must exactly match pinned URL {expected_url!r}")
    actual_sha = sha256_file(weights)
    if actual_sha != expected_sha:
        raise ValueError(
            f"Checkpoint SHA-256 mismatch: expected {expected_sha}, got {actual_sha}"
        )
    provenance = dict(provenance)
    provenance.update({"model": model, "organism": organism})
    return provenance, weights


def validate_auxiliary_inputs(
    provenance: dict[str, Any], specifications: list[str]
) -> list[tuple[dict[str, Any], Path]]:
    """Validate each explicitly staged auxiliary weight against pinned provenance."""
    records = provenance.get("auxiliary_checkpoints", [])
    if not isinstance(records, list):
        raise ValueError("auxiliary_checkpoints provenance must be a list")
    expected: dict[str, dict[str, Any]] = {}
    repo_revisions = {str(provenance["repo_id"]): str(provenance["revision"])}
    primary_key = f"{provenance['repo_id']}/{provenance['filename']}"
    for record in records:
        if not isinstance(record, dict):
            raise ValueError("Each auxiliary checkpoint provenance entry must be an object")
        for field in ("repo_id", "filename", "revision", "source_url", "sha256"):
            if not record.get(field):
                raise ValueError(f"Auxiliary checkpoint provenance is missing {field}")
        repo_id = str(record["repo_id"])
        filename = str(record["filename"])
        repo_parts = repo_id.split("/")
        filename_path = PurePosixPath(filename)
        if (
            len(repo_parts) != 2
            or any(part in {"", ".", ".."} for part in repo_parts)
            or "\\" in repo_id
        ):
            raise ValueError(f"Auxiliary repo_id must be a normalized namespace/name: {repo_id!r}")
        if (
            not filename
            or filename_path.is_absolute()
            or filename_path.as_posix() != filename
            or any(part in {"", ".", ".."} for part in filename_path.parts)
            or "\\" in filename
        ):
            raise ValueError(f"Auxiliary filename must be a normalized relative POSIX path: {filename!r}")
        key = f"{repo_id}/{filename}"
        if key == primary_key:
            raise ValueError(f"Auxiliary checkpoint {key} collides with the primary model checkpoint")
        if key in expected:
            raise ValueError(f"Duplicate auxiliary checkpoint provenance for {key}")
        revision = str(record["revision"])
        if not re.fullmatch(r"[0-9a-fA-F]{40}", revision):
            raise ValueError(f"Auxiliary checkpoint {key} revision must be a full 40-character commit SHA")
        digest = str(record["sha256"]).lower()
        if not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError(f"Auxiliary checkpoint {key} sha256 must be a 64-character lowercase hex digest")
        expected_url = (
            f"https://huggingface.co/{record['repo_id']}/resolve/"
            f"{revision}/{record['filename']}"
        )
        if record["source_url"] != expected_url:
            raise ValueError(f"Auxiliary checkpoint {key} source_url must exactly match pinned URL {expected_url!r}")
        previous_revision = repo_revisions.get(str(record["repo_id"]))
        if previous_revision is not None and previous_revision != revision:
            raise ValueError(
                f"Conflicting pinned revisions for Hugging Face repo {record['repo_id']}: "
                f"{previous_revision} and {revision}; private cache has one main ref per repo"
            )
        repo_revisions[str(record["repo_id"])] = revision
        expected[key] = dict(record, revision=revision, sha256=digest)

    supplied: dict[str, Path] = {}
    for specification in specifications:
        if "=" not in specification:
            raise ValueError("--auxiliary-weight must be REPO_ID/FILENAME=PATH")
        identity, raw_path = specification.split("=", 1)
        if identity in supplied:
            raise ValueError(f"Duplicate --auxiliary-weight for {identity}")
        path = Path(raw_path).expanduser().resolve(strict=True)
        if not path.is_file():
            raise ValueError(f"Auxiliary checkpoint is not a regular file: {path}")
        supplied[identity] = path
    if set(supplied) != set(expected):
        missing = sorted(set(expected) - set(supplied))
        unexpected = sorted(set(supplied) - set(expected))
        raise ValueError(
            f"Auxiliary weight arguments do not match provenance; missing={missing}, unexpected={unexpected}"
        )
    validated = []
    for identity, record in expected.items():
        path = supplied[identity]
        actual_sha = sha256_file(path)
        if actual_sha != record["sha256"]:
            raise ValueError(
                f"Auxiliary checkpoint {identity} SHA-256 mismatch: "
                f"expected {record['sha256']}, got {actual_sha}"
            )
        validated.append((record, path))
    return validated


def bind_private_hf_cache(
    cache_root: Path, provenance: dict[str, Any], weights: Path
) -> Path:
    """Bind only this run's offline `main` ref to the supplied pinned checkpoint."""
    repo_dir = cache_root / "hub" / (
        "models--" + str(provenance["repo_id"]).replace("/", "--")
    )
    snapshot = repo_dir / "snapshots" / str(provenance["revision"])
    snapshot.mkdir(parents=True, exist_ok=True)
    cached_weights = snapshot / str(provenance["filename"])
    if cached_weights.exists() or cached_weights.is_symlink():
        if not cached_weights.is_file() or cached_weights.resolve() != weights.resolve():
            raise ValueError(f"Private HF cache path is already bound to another file: {cached_weights}")
    else:
        cached_weights.symlink_to(weights)
    refs = repo_dir / "refs"
    refs.mkdir(parents=True, exist_ok=True)
    (refs / "main").write_text(str(provenance["revision"]))
    return cached_weights


def _child_report(spec_path: Path) -> int:
    """Load and exercise the installed production AgenticCRE wrapper."""
    import faulthandler

    faulthandler.enable()
    faulthandler.dump_traceback_later(60, repeat=True)
    try:
        spec = json.loads(spec_path.read_text())
        import numpy as np
        import torch

        torch.set_num_threads(int(spec["threads"]))
        torch.use_deterministic_algorithms(True)

        from agenticcre.tools.grelu_tools import GReLUTools

        tool = GReLUTools(
            model=spec["model"], organism=spec["organism"], device="cpu"
        )
        tool._load_model()
        seq_len = int(tool.config["seq_len"])
        seq_a = spec.get("sequence_a") or ("ACGT" * ((seq_len + 3) // 4))[:seq_len]
        seq_b = spec.get("sequence_b") or ("TGCA" * ((seq_len + 3) // 4))[:seq_len]
        seq_a = tool._validate_sequence(seq_a)
        seq_b = tool._validate_sequence(seq_b)
        if len(seq_a) != len(seq_b):
            raise ValueError("Both smoke sequences must have the same length")

        def forward(sequence: str):
            raw = tool._model.predict_on_seqs([sequence], device="cpu")
            values = np.asarray(raw)
            if values.ndim < 2 or values.shape[0] != 1:
                raise ValueError(f"Expected predictions with batch axis 1, got {values.shape}")
            if not np.isfinite(values).all():
                raise ValueError("Model output contains NaN or infinity")
            if values.shape[1] != len(tool._tasks_df):
                raise ValueError(
                    f"Output task axis {values.shape[1]} does not match model metadata "
                    f"({len(tool._tasks_df)} tasks)"
                )
            return values

        pred_a1 = forward(seq_a)
        pred_a2 = forward(seq_a)
        pred_b = forward(seq_b)
        if pred_a1.shape != pred_a2.shape or pred_a1.shape != pred_b.shape:
            raise ValueError(
                f"Output shapes differ across smoke inputs: {pred_a1.shape}, "
                f"{pred_a2.shape}, {pred_b.shape}"
            )
        if not np.allclose(pred_a1, pred_a2, rtol=0, atol=1e-6):
            raise ValueError("Repeated CPU predictions were not deterministic within atol=1e-6")
        sensitivity = float(np.max(np.abs(pred_a1 - pred_b)))
        if not np.isfinite(sensitivity) or sensitivity <= 0:
            raise ValueError("Predictions did not respond to the changed input sequence")

        # Also exercise AgenticCRE's public prediction/aggregation wrapper.
        wrapped = tool.predict_activity(seq_a)
        if not isinstance(wrapped.get("summary"), dict) or not wrapped["summary"]:
            raise ValueError("AgenticCRE prediction summary is missing or empty")
        if wrapped["total_tracks"] != len(tool._tasks_df) or not all(
            np.isfinite(float(value)) for value in wrapped["summary"].values()
        ):
            raise ValueError("AgenticCRE prediction summary is empty or non-finite")

        import agenticcre

        package_file = Path(agenticcre.__file__).resolve()
        prefix = Path(sys.prefix).resolve()
        if prefix == Path(sys.base_prefix).resolve():
            raise RuntimeError("Inference must run from an isolated virtual environment")
        try:
            package_file.relative_to(prefix)
        except ValueError as exc:
            raise RuntimeError(
                f"AgenticCRE was not imported from this environment prefix: {package_file}"
            ) from exc

        def version(package: str) -> str | None:
            try:
                return importlib.metadata.version(package)
            except importlib.metadata.PackageNotFoundError:
                return None

        result = {
            "status": "passed",
            "scope": "pretrained_inference",
            "scientific_correctness": "not_assessed",
            "runtime": {
                "python": platform.python_version(),
                "executable": sys.executable,
                "prefix": sys.prefix,
                "base_prefix": sys.base_prefix,
                "isolated_mode": bool(sys.flags.isolated),
            },
            "package_origins": {
                "agenticcre": str(package_file),
                "distribution_root": str(importlib.metadata.distribution("agenticcre").locate_file("")),
            },
            "input_sha256": {
                "sequence_a": hashlib.sha256(seq_a.encode("ascii")).hexdigest(),
                "sequence_b": hashlib.sha256(seq_b.encode("ascii")).hexdigest(),
            },
            "device": "cpu",
            "sequence_length": len(seq_a),
            "output_shape": list(pred_a1.shape),
            "tracks": int(wrapped["total_tracks"]),
            "repeat_max_abs_delta": float(np.max(np.abs(pred_a1 - pred_a2))),
            "input_sensitivity_max_abs_delta": sensitivity,
            "wrapper_summary": wrapped["summary"],
            "versions": {
                name: version(name)
                for name in ("agenticcre", "grelu", "torch", "numpy", "transformers", "tokenizers")
            },
        }
        faulthandler.cancel_dump_traceback_later()
        print(json.dumps(result, sort_keys=True))
        return 0
    except Exception as exc:
        print(
            json.dumps(
                {
                    "status": "failed",
                    "scope": "pretrained_inference",
                    "scientific_correctness": "not_assessed",
                    "error": f"{type(exc).__name__}: {exc}",
                    "traceback": traceback.format_exc(),
                },
                sort_keys=True,
            )
        )
        return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=["mpra-gosai", "catlas", "borzoi"], required=True)
    parser.add_argument("--organism", choices=["human", "mouse"], default="human")
    parser.add_argument("--weights", type=Path, required=True, help="Local pretrained checkpoint")
    parser.add_argument("--provenance", type=Path, required=True, help="JSON with repo_id, filename, revision, source_url, sha256")
    parser.add_argument("--auxiliary-weight", action="append", default=[], metavar="REPO_ID/FILENAME=PATH", help="Pinned auxiliary model weight; repeat for each provenance entry")
    parser.add_argument("--cache-dir", type=Path, required=True, help="New private HF cache under this validation run")
    parser.add_argument("--report", type=Path, help="Optional JSON report destination")
    parser.add_argument("--sequence-a", help="Optional first DNA sequence; defaults to deterministic generated DNA")
    parser.add_argument("--sequence-b", help="Optional changed DNA sequence; defaults to deterministic generated DNA")
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--_child-spec", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args._child_spec:
        return _child_report(args._child_spec)
    if args.threads < 1 or args.threads > 8:
        parser.error("--threads must be between 1 and 8")
    if (args.sequence_a is None) != (args.sequence_b is None):
        parser.error("provide both --sequence-a and --sequence-b, or neither")

    report: dict[str, Any] = {
        "status": "failed",
        "scope": "pretrained_inference",
        "scientific_correctness": "not_assessed",
        "model": args.model,
        "organism": args.organism,
    }
    try:
        provenance, weights = validate_inputs(
            args.model, args.organism, args.weights, args.provenance
        )
        auxiliary_weights = validate_auxiliary_inputs(provenance, args.auxiliary_weight)
        private_cache = args.cache_dir.expanduser().resolve()
        if private_cache.exists() and any(private_cache.iterdir()):
            raise ValueError(f"Cache directory must be new and empty: {private_cache}")
        private_cache.mkdir(parents=True, exist_ok=True)
        cached_weights = bind_private_hf_cache(private_cache, provenance, weights)
        auxiliary_bindings = [
            {
                "provenance": record,
                "local_path": str(local_path),
                "cache_path": str(bind_private_hf_cache(private_cache, record, local_path)),
            }
            for record, local_path in auxiliary_weights
        ]
        tmp_dir = private_cache / "tmp"
        pycache_dir = private_cache / "pycache"
        xdg_cache_dir = private_cache / "xdg-cache"
        for directory in (tmp_dir, pycache_dir, xdg_cache_dir):
            directory.mkdir(parents=True, exist_ok=True)
        report.update(
            {
                "checkpoint": {**provenance, "local_path": str(weights)},
                "auxiliary_checkpoints": auxiliary_bindings,
                "cache_binding": {
                    "path": str(cached_weights),
                    "revision": provenance["revision"],
                    "main_ref_is_private": True,
                    "offline": True,
                },
            }
        )
        with tempfile.TemporaryDirectory(prefix="child-", dir=private_cache) as temp_dir:
            spec_path = Path(temp_dir) / "child-spec.json"
            spec_path.write_text(
                json.dumps(
                    {
                        "model": args.model,
                        "organism": args.organism,
                        "threads": args.threads,
                        "sequence_a": args.sequence_a,
                        "sequence_b": args.sequence_b,
                    }
                )
            )
            env = os.environ.copy()
            for name in ("PYTHONPATH", "LD_LIBRARY_PATH", "CONDA_PREFIX", "PYTHONHOME"):
                env.pop(name, None)
            env.update(
                {
                    "HF_HUB_CACHE": str(private_cache / "hub"),
                    "HF_HOME": str(private_cache / "home"),
                    "HF_HUB_OFFLINE": "1",
                    "TRANSFORMERS_OFFLINE": "1",
                    "OMP_NUM_THREADS": str(args.threads),
                    "OPENBLAS_NUM_THREADS": str(args.threads),
                    "MKL_NUM_THREADS": str(args.threads),
                    "PYTHONUNBUFFERED": "1",
                    "TMPDIR": str(tmp_dir),
                    "XDG_CACHE_HOME": str(xdg_cache_dir),
                }
            )
            child = subprocess.run(
                [sys.executable, "-I", "-X", f"pycache_prefix={pycache_dir}",
                 str(Path(__file__).resolve()), "--model", args.model,
                 "--organism", args.organism, "--weights", str(weights), "--provenance",
                 str(args.provenance), "--cache-dir", str(private_cache), "--threads",
                 str(args.threads), "--_child-spec", str(spec_path)],
                cwd=temp_dir,
                env=env,
                capture_output=True,
                text=True,
                timeout=1200,
                check=False,
            )
        child_result = None
        for line in reversed(child.stdout.splitlines()):
            try:
                child_result = json.loads(line)
                break
            except json.JSONDecodeError:
                continue
        if child_result is None:
            raise RuntimeError(
                "Inference child did not emit a JSON result. "
                f"exit={child.returncode}; stdout={child.stdout[-3000:]!r}; "
                f"stderr={child.stderr[-5000:]!r}"
            )
        report.update(child_result)
        report["checkpoint"] = {**provenance, "local_path": str(weights)}
        report["auxiliary_checkpoints"] = auxiliary_bindings
        report["cache_binding"] = {
            "path": str(cached_weights),
            "revision": provenance["revision"],
            "main_ref_is_private": True,
            "offline": True,
        }
        if child.returncode != 0:
            report["status"] = "failed"
            report["child_exit_code"] = child.returncode
            report["child_stderr"] = child.stderr[-5000:]
    except Exception as exc:
        report["error"] = f"{type(exc).__name__}: {exc}"
        report["traceback"] = traceback.format_exc()

    rendered = json.dumps(report, indent=2, sort_keys=True)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(rendered + "\n")
    print(rendered)
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
