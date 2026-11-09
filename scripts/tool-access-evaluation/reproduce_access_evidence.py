#!/usr/bin/env python3
"""Reproduce committed access-study reports offline using only the standard library.

The evidence manifest and archive.sha256 are trusted repository inputs. No
agent code, API, scientific operation, or external model/data resource is run.
Only the hash-checked frozen runner's task normalizer and scorer are imported.
The original study manifest is copied byte-for-byte, never relocated in place.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import importlib.util
import io
import json
from pathlib import Path, PurePosixPath
import re
import sys
import tarfile


MAX_ARCHIVE = 25 * 1024 * 1024
MAX_FILE = 8 * 1024 * 1024
MAX_TOTAL = 100 * 1024 * 1024
MAX_MANIFEST = 2 * 1024 * 1024
MAX_MEMBERS = 10000
HASH = re.compile(r"[0-9a-f]{64}")
COMPONENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")
HERE = Path(__file__).resolve().parent


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def bounded_read(path: Path, limit: int) -> bytes:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Missing or nonregular input: {path}")
    with path.open("rb") as handle:
        data = handle.read(limit + 1)
    if len(data) > limit:
        raise ValueError(f"Input exceeds byte limit: {path}")
    return data


def safe_name(name: str) -> bool:
    return (isinstance(name, str) and bool(name) and
            not PurePosixPath(name).is_absolute() and
            all(COMPONENT.fullmatch(part) and part not in {".", ".."}
                for part in name.split("/")))


def verify_archive(evidence_dir: Path) -> tuple[dict[str, bytes], dict, str]:
    manifest_bytes = bounded_read(evidence_dir / "evidence_manifest.json", MAX_MANIFEST)
    manifest = json.loads(manifest_bytes)
    if (not isinstance(manifest, dict) or
            manifest.get("schema_version") != "tool-access-evidence-package-v1" or
            manifest.get("incomplete_run_ids") != []):
        raise ValueError("Expected complete access-study evidence manifest")
    records = manifest.get("files")
    if not isinstance(records, list) or not 1 <= len(records) < MAX_MEMBERS:
        raise ValueError("Invalid evidence file inventory")
    whitelist = {}
    for row in records:
        if not isinstance(row, dict):
            raise ValueError("Invalid evidence file record")
        name, size, digest = row.get("path"), row.get("bytes"), row.get("sha256")
        if (not safe_name(name) or name == "EVIDENCE_MANIFEST.json" or name in whitelist
                or type(size) is not int or not 0 <= size <= MAX_FILE
                or not isinstance(digest, str) or not HASH.fullmatch(digest)):
            raise ValueError(f"Invalid or duplicate evidence file record: {name}")
        whitelist[name] = row
    if sum(row["bytes"] for row in records) > MAX_TOTAL:
        raise ValueError("Evidence inventory exceeds total byte limit")
    checksum = bounded_read(evidence_dir / "archive.sha256", 1024).decode().split()
    if len(checksum) != 2 or not HASH.fullmatch(checksum[0]) or checksum[1] != "access_evidence.tar.gz":
        raise ValueError("Invalid archive checksum record")
    packed = bounded_read(evidence_dir / "access_evidence.tar.gz", MAX_ARCHIVE)
    if sha(packed) != checksum[0]:
        raise ValueError("Archive SHA256 mismatch")
    files = {}
    total = 0
    # Bound decompression itself, including headers that tarfile may consume
    # before yielding a member (for example malicious extended headers).
    tar_limit = MAX_TOTAL + MAX_MANIFEST + MAX_MEMBERS * 1024
    with gzip.GzipFile(fileobj=io.BytesIO(packed), mode="rb") as zipped:
        unpacked = zipped.read(tar_limit + 1)
    if len(unpacked) > tar_limit:
        raise ValueError("Decompressed archive exceeds total byte limit")
    with tarfile.open(fileobj=io.BytesIO(unpacked), mode="r:") as archive:
        for member in archive:
            name = member.name
            if (not safe_name(name) or name in files or not member.isfile()
                    or member.pax_headers or name not in set(whitelist) | {"EVIDENCE_MANIFEST.json"}):
                raise ValueError(f"Unsafe, duplicate, or unlisted archive member: {name}")
            limit = MAX_MANIFEST if name == "EVIDENCE_MANIFEST.json" else whitelist[name]["bytes"]
            if not 0 <= member.size <= limit:
                raise ValueError(f"Archive member exceeds declared size: {name}")
            total += member.size
            if total > MAX_TOTAL + MAX_MANIFEST:
                raise ValueError("Archive exceeds total byte limit")
            handle = archive.extractfile(member)
            if handle is None:
                raise ValueError(f"Unreadable archive member: {name}")
            with handle:
                data = handle.read(limit + 1)
            if len(data) != member.size:
                raise ValueError(f"Archive member size mismatch: {name}")
            files[name] = data
    if set(files) != set(whitelist) | {"EVIDENCE_MANIFEST.json"}:
        raise ValueError("Archive inventory differs from evidence manifest")
    if files.pop("EVIDENCE_MANIFEST.json") != manifest_bytes:
        raise ValueError("Internal and external evidence manifests differ")
    for name, data in files.items():
        if len(data) != whitelist[name]["bytes"] or sha(data) != whitelist[name]["sha256"]:
            raise ValueError(f"Evidence file SHA256/size mismatch: {name}")
    return files, manifest, checksum[0]


def normalize_summary(value):
    """Exclude only the two documented location fields, retaining all evidence."""
    if isinstance(value, dict):
        return {key: normalize_summary(item) for key, item in value.items()
                if key not in {"run_dir", "runs_root"}}
    if isinstance(value, list):
        return [normalize_summary(item) for item in value]
    return value


def load_local(name: str):
    spec = importlib.util.spec_from_file_location(f"reproduce_{name}", HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_json(path: Path, value) -> None:
    with path.open("x") as handle:
        json.dump(value, handle, indent=2, allow_nan=False)
        handle.write("\n")


def reproduce(evidence_dir: Path, expected_summary: Path, expected_sensitivity: Path,
              output_dir: Path) -> dict:
    if output_dir.exists() or output_dir.is_symlink():
        raise ValueError("Output directory must not exist")
    files, evidence, archive_sha = verify_archive(evidence_dir)
    expected_summary_bytes = bounded_read(expected_summary, MAX_FILE)
    expected_sensitivity_bytes = bounded_read(expected_sensitivity, MAX_FILE)
    summary_reference = json.loads(expected_summary_bytes)
    sensitivity_reference = json.loads(expected_sensitivity_bytes)
    required = {"study.json", "study.sha256", "input_manifest.json",
                "code/run_access_study.py", "code/validate_deliverable.py"}
    if not required.issubset(files):
        raise ValueError("Archive is missing required study files")
    study_bytes = files["study.json"]
    study_sha = sha(study_bytes)
    manifest = json.loads(study_bytes)
    study_checksum = files["study.sha256"].decode().split()
    if (not study_checksum or study_sha != evidence.get("study_sha256") or
            study_checksum[0] != study_sha or
            summary_reference.get("manifest_sha256") != study_sha or
            sensitivity_reference.get("study_manifest_sha256") != study_sha):
        raise ValueError("Study hash does not match checksum and expected reports")
    for name, digest in manifest.get("frozen_files", {}).items():
        if name not in files or sha(files[name]) != digest:
            raise ValueError(f"Frozen study file hash mismatch: {name}")
    if evidence.get("planned_sessions") != 24 or len(manifest.get("cells", [])) != 24:
        raise ValueError("Expected complete 24-session study")
    if sensitivity_reference.get("counts", {}).get("unavailable") != 0:
        raise ValueError("Expected final sensitivity report with all sessions available")
    # Create no outputs until every member and frozen hash has been checked.
    output_dir.mkdir(parents=True, exist_ok=False)
    study = output_dir / "study"
    study.mkdir()
    for name, data in sorted(files.items()):
        destination = study.joinpath(*PurePosixPath(name).parts)
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as handle:
            handle.write(data)
    # Avoid import bytecode writes in the verified evidence tree.
    previous_bytecode = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        summarizer = load_local("summarize_access_study")
        sensitivity = load_local("report_workflow_sensitivity")
        summary = summarizer.write_summary(study / "study.json", study / "runs", output_dir / "summary")
        # This reruns the frozen original scorer and compares every original check
        # before applying the separately labeled fixed shape sensitivity.
        secondary = sensitivity.build_report(study)
    finally:
        sys.dont_write_bytecode = previous_bytecode
    write_json(output_dir / "workflow_sensitivity.json", secondary)
    if secondary.get("counts", {}).get("unavailable") != 0:
        raise ValueError("Some original validations could not be replayed")
    write_json(output_dir / "frozen_original_validations.json", {
        "study_sha256": study_sha,
        "cells": [{"run_id": row["run_id"], "status": row["primary_status"],
                   "checks": row["original_checks"]} for row in secondary["cells"]]})
    result = {"schema_version": "tool-access-evidence-reproduction-v1",
              "study_sha256": study_sha, "archive_sha256": archive_sha,
              "evidence_manifest_sha256": sha(bounded_read(evidence_dir / "evidence_manifest.json", MAX_MANIFEST)),
              "expected_summary_sha256": sha(expected_summary_bytes),
              "expected_sensitivity_sha256": sha(expected_sensitivity_bytes),
              "reproducer_sha256": sha(Path(__file__).read_bytes()),
              "summarizer_sha256": sha((HERE / "summarize_access_study.py").read_bytes()),
              "study_bytes_preserved": (study / "study.json").read_bytes() == study_bytes,
              "frozen_original_validations_reproduced": len(secondary["cells"]),
              "summary_match_excluding_only_run_dir_and_runs_root":
                  normalize_summary(summary) == normalize_summary(summary_reference),
              "full_sensitivity_match": secondary == sensitivity_reference,
              "api_calls": 0, "scientific_calls": 0}
    result["status"] = "pass" if all(result[key] for key in (
        "study_bytes_preserved", "summary_match_excluding_only_run_dir_and_runs_root",
        "full_sensitivity_match")) else "fail"
    write_json(output_dir / "reproduction.json", result)
    if result["status"] != "pass":
        raise ValueError(f"Reproduced reports differ; inspect {output_dir / 'reproduction.json'}")
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-dir", type=Path, required=True)
    parser.add_argument("--expected-summary", type=Path, required=True)
    parser.add_argument("--expected-sensitivity", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    result = reproduce(args.evidence_dir, args.expected_summary, args.expected_sensitivity, args.output_dir)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
