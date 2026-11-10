"""Offline evidence reproduction rejects tampering and unsafe archive members."""
import gzip
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tarfile

import pytest


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts/tool-access-evaluation"
SPEC = importlib.util.spec_from_file_location("access_reproduction", SCRIPTS / "reproduce_access_evidence.py")
reproducer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(reproducer)


def make_package(tmp_path, *, name="study.json", kind="regular", duplicate=False,
                 internal_mismatch=False, wrong_file_hash=False):
    data = b'{"frozen": true}\n'
    manifest = {"schema_version": "tool-access-evidence-package-v1", "incomplete_run_ids": [],
                "files": [{"path": name, "bytes": len(data),
                           "sha256": "0" * 64 if wrong_file_hash else hashlib.sha256(data).hexdigest()}]}
    raw_manifest = json.dumps(manifest).encode()
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w", format=tarfile.USTAR_FORMAT) as archive:
        for _ in range(2 if duplicate else 1):
            member = tarfile.TarInfo(name)
            if kind == "symlink":
                member.type = tarfile.SYMTYPE
                member.linkname = "../outside"
                archive.addfile(member)
            else:
                member.size = len(data)
                archive.addfile(member, io.BytesIO(data))
        member = tarfile.TarInfo("EVIDENCE_MANIFEST.json")
        embedded = b"{}" if internal_mismatch else raw_manifest
        member.size = len(embedded)
        archive.addfile(member, io.BytesIO(embedded))
    packed = gzip.compress(stream.getvalue(), mtime=0)
    (tmp_path / "access_evidence.tar.gz").write_bytes(packed)
    (tmp_path / "evidence_manifest.json").write_bytes(raw_manifest)
    (tmp_path / "archive.sha256").write_text(hashlib.sha256(packed).hexdigest() + "  access_evidence.tar.gz\n")
    return data


def test_exact_bytes_and_manifest_are_verified_without_extraction(tmp_path):
    expected = make_package(tmp_path)
    files, manifest, digest = reproducer.verify_archive(tmp_path)
    assert files == {"study.json": expected}
    assert manifest["files"][0]["sha256"] == hashlib.sha256(expected).hexdigest()
    assert digest == hashlib.sha256((tmp_path / "access_evidence.tar.gz").read_bytes()).hexdigest()
    assert not (tmp_path / "study.json").exists()


@pytest.mark.parametrize("options,match", [
    ({"name": "../outside"}, "Invalid or duplicate"),
    ({"name": "/absolute"}, "Invalid or duplicate"),
    ({"name": "runs//ambiguous"}, "Invalid or duplicate"),
    ({"kind": "symlink"}, "Unsafe"),
    ({"duplicate": True}, "duplicate"),
    ({"internal_mismatch": True}, "manifests differ"),
    ({"wrong_file_hash": True}, "SHA256/size mismatch"),
])
def test_unsafe_or_tampered_members_rejected(tmp_path, options, match):
    make_package(tmp_path, **options)
    with pytest.raises(ValueError, match=match):
        reproducer.verify_archive(tmp_path)


def test_archive_checksum_tamper_rejected(tmp_path):
    make_package(tmp_path)
    (tmp_path / "archive.sha256").write_text("0" * 64 + "  access_evidence.tar.gz\n")
    with pytest.raises(ValueError, match="Archive SHA256 mismatch"):
        reproducer.verify_archive(tmp_path)


def test_decompression_is_bounded_before_tar_headers(tmp_path, monkeypatch):
    make_package(tmp_path)
    monkeypatch.setattr(reproducer, "MAX_MANIFEST", 1024)
    monkeypatch.setattr(reproducer, "MAX_MEMBERS", 2)
    # Inventory stays small enough to reach the decompression limit.
    monkeypatch.setattr(reproducer, "MAX_TOTAL", 128)
    with pytest.raises(ValueError, match="Decompressed archive"):
        reproducer.verify_archive(tmp_path)


def test_existing_output_refused_before_reading_inputs(tmp_path):
    with pytest.raises(ValueError, match="must not exist"):
        reproducer.reproduce(tmp_path / "absent", tmp_path / "absent",
                             tmp_path / "absent", tmp_path)


def test_summary_normalization_ignores_only_documented_paths():
    first = {"runs_root": "/old", "cells": [{"run_dir": "/old/a", "cost": 1}], "other_path": "/old"}
    moved = {"runs_root": "/new", "cells": [{"run_dir": "/new/a", "cost": 1}], "other_path": "/old"}
    assert reproducer.normalize_summary(first) == reproducer.normalize_summary(moved)
    moved["cells"][0]["cost"] = 2
    assert reproducer.normalize_summary(first) != reproducer.normalize_summary(moved)
