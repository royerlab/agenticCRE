"""Acceptance checks for pinned-checkpoint validation in the inference smoke."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from scripts.check_model_inference import (
    bind_private_hf_cache,
    validate_inputs,
)


MODEL = "mpra-gosai"
ORGANISM = "human"
REVISION = "0123456789abcdef0123456789abcdef01234567"


def _checkpoint(tmp_path: Path, payload: bytes = b"pretrained-checkpoint-bytes") -> Path:
    path = tmp_path / "model.ckpt"
    path.write_bytes(payload)
    return path


def _provenance(tmp_path: Path, checkpoint: Path) -> Path:
    record = {
        "repo_id": "Genentech/human-mpra-gosai-2024-model",
        "filename": "model.ckpt",
        "revision": REVISION,
        "source_url": f"https://huggingface.co/Genentech/human-mpra-gosai-2024-model/resolve/{REVISION}/model.ckpt",
        "sha256": hashlib.sha256(checkpoint.read_bytes()).hexdigest(),
    }
    path = tmp_path / "provenance.json"
    path.write_text(json.dumps(record))
    return path


def test_accepts_local_checkpoint_only_when_hash_and_revision_are_pinned(tmp_path):
    checkpoint = _checkpoint(tmp_path)
    provenance_path = _provenance(tmp_path, checkpoint)

    provenance, resolved = validate_inputs(
        MODEL, ORGANISM, checkpoint, provenance_path
    )

    assert resolved == checkpoint.resolve()
    assert provenance["revision"] == REVISION
    assert provenance["sha256"] == hashlib.sha256(checkpoint.read_bytes()).hexdigest()


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"sha256": "0" * 64}, "SHA-256 mismatch"),
        ({"revision": "main"}, "full 40-character commit SHA"),
        ({"repo_id": "someone/other-model"}, "does not match"),
        ({"filename": "weights.bin"}, "does not match"),
        ({"source_url": "https://example.test/model.ckpt"}, "exactly match pinned URL"),
    ],
)
def test_rejects_unpinned_or_inconsistent_provenance(tmp_path, change, message):
    checkpoint = _checkpoint(tmp_path)
    path = _provenance(tmp_path, checkpoint)
    record = json.loads(path.read_text())
    record.update(change)
    path.write_text(json.dumps(record))

    with pytest.raises(ValueError, match=message):
        validate_inputs(MODEL, ORGANISM, checkpoint, path)


def test_rejects_model_pair_without_registered_checkpoint(tmp_path):
    checkpoint = _checkpoint(tmp_path)
    path = _provenance(tmp_path, checkpoint)

    with pytest.raises(ValueError, match="Unsupported AgenticCRE gReLU model pair"):
        validate_inputs("catlas", "mouse", checkpoint, path)


def test_private_cache_main_ref_points_only_to_verified_local_checkpoint(tmp_path):
    checkpoint = _checkpoint(tmp_path)
    provenance_path = _provenance(tmp_path, checkpoint)
    provenance, resolved = validate_inputs(MODEL, ORGANISM, checkpoint, provenance_path)
    cache_path = bind_private_hf_cache(tmp_path / "cache", provenance, resolved)
    repo_cache = tmp_path / "cache" / "hub" / "models--Genentech--human-mpra-gosai-2024-model"

    assert cache_path.is_symlink()
    assert cache_path.resolve() == checkpoint.resolve()
    assert (repo_cache / "refs" / "main").read_text() == REVISION
    assert cache_path.parent.name == REVISION


def test_huggingface_offline_lookup_returns_the_pinned_checkpoint(tmp_path):
    pytest.importorskip("huggingface_hub")
    checkpoint = _checkpoint(tmp_path)
    provenance_path = _provenance(tmp_path, checkpoint)
    provenance, resolved = validate_inputs(MODEL, ORGANISM, checkpoint, provenance_path)
    bind_private_hf_cache(tmp_path / "cache", provenance, resolved)
    env = os.environ.copy()
    env.update(
        {
            "HF_HUB_CACHE": str(tmp_path / "cache" / "hub"),
            "HF_HOME": str(tmp_path / "cache" / "home"),
            "HF_HUB_OFFLINE": "1",
        }
    )
    code = (
        "import sys; from huggingface_hub import hf_hub_download; "
        "print(hf_hub_download(repo_id=sys.argv[1], filename=sys.argv[2], "
        "local_files_only=True))"
    )
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            code,
            provenance["repo_id"],
            provenance["filename"],
        ],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )

    assert Path(result.stdout.strip()).resolve() == checkpoint.resolve()


def test_private_cache_refuses_to_rebind_existing_snapshot(tmp_path):
    checkpoint = _checkpoint(tmp_path)
    other_dir = tmp_path / "other"
    other_dir.mkdir()
    other = _checkpoint(other_dir, b"different")
    provenance_path = _provenance(tmp_path, checkpoint)
    provenance, resolved = validate_inputs(MODEL, ORGANISM, checkpoint, provenance_path)
    cache_path = bind_private_hf_cache(tmp_path / "cache", provenance, resolved)
    cache_path.unlink()
    cache_path.symlink_to(other)

    with pytest.raises(ValueError, match="already bound to another file"):
        bind_private_hf_cache(tmp_path / "cache", provenance, resolved)
