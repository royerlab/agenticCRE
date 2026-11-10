#!/usr/bin/env python3
"""Pack exact, safe, deterministic raw evidence from a finished access study.

The source study is read-only. No model, GPU, or network is used. The output
folder must not exist. Missing optional attempt artifacts are listed rather
than synthesized; missing or running attempts block packaging by default.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import stat
import tarfile
from typing import Any


ROOT_FILES = ("study.json", "study.sha256", "input_manifest.json",
              "launch_ready.json", "launch_review.json")
RUN_FILES = ("run_meta.json", "raw_messages.jsonl", "tool_calls.jsonl",
             "scientific_events.jsonl", "native_rpc.jsonl", "validation.json",
             "snapshot_index.jsonl", "snapshot_validation.json",
             "effective_config.json", "prompt.txt", "cli_stderr.txt", "public_api/science_api.py",
             "workspace/task.json", "workspace/context.json",
             "workspace/deliverable.json")
REQUIRED_RUN_FILES = ("run_meta.json", "raw_messages.jsonl", "validation.json",
                      "effective_config.json", "prompt.txt", "workspace/task.json",
                      "workspace/context.json", "public_api/science_api.py")
ANALYSIS_FILES = ("analysis/summary.json", "analysis/summary.md",
                  "analysis-resumed-v1/lifecycle.jsonl",
                  "analysis-resumed-v1/resume_plan.json",
                  "analysis-resumed-v1/resume_control_summary.json",
                  "analysis-resumed-v1/study_summary/summary.json",
                  "analysis-resumed-v1/study_summary/summary.md",
                  "control-resume-v1/resume_access_study.py",
                  "control-resume-v1/submit_resume.slurm",
                  "control-resume-v1/resume_review.json",
                  "control-resume-v1/resume_ready.json")
PREFLIGHT_FILES = ("scientific_parity_report.json",
                   "actual_genome_window_verification.json", "software_validation.json",
                   "runtime_readiness.json")
CODE_SUFFIXES = frozenset({".py", ".sh", ".R", ".js", ".ts", ".ipynb"})
SAFE_COMPONENT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
SECRET_PATTERNS = {
    "anthropic_api_key": re.compile(rb"sk-ant-[A-Za-z0-9_-]{12,}"),
    "openai_api_key": re.compile(rb"sk-(?:proj-|svcacct-)[A-Za-z0-9_-]{12,}"),
    "github_token": re.compile(rb"(?:ghp_|gho_|ghu_|ghs_|github_pat_)[A-Za-z0-9_]{16,}"),
    "gitlab_token": re.compile(rb"glpat-[A-Za-z0-9_-]{16,}"),
    "slack_token": re.compile(rb"xox[baprs]-[A-Za-z0-9-]{16,}"),
    "google_api_key": re.compile(rb"AIza[0-9A-Za-z_-]{30,}"),
    "aws_access_key": re.compile(rb"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
    "private_key_block": re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    "bearer_token": re.compile(rb"(?i)\bBearer\s+[A-Za-z0-9._~-]{20,}"),
    "json_secret_field": re.compile(
        rb'(?i)"(?:api_key|access_token|refresh_token|client_secret|password|secret_key)"\s*:\s*"[^"\r\n]{16,}"'),
    "credential_assignment": re.compile(
        rb"(?i)\b(?:ANTHROPIC_API_KEY|OPENAI_API_KEY|AWS_SECRET_ACCESS_KEY|"
        rb"GITHUB_TOKEN|ACCESS_TOKEN|REFRESH_TOKEN|CLIENT_SECRET)\b\s*(?:=|:)\s*"
        rb"[\"']?(?!<|\{|\$|None\b|null\b)[A-Za-z0-9_./+~-]{16,}"),
}
MAX_FILE_BYTES = 8 * 1024 * 1024
MAX_RAW_BYTES = 100 * 1024 * 1024
DEFAULT_MAX_ARCHIVE_BYTES = 25 * 1024 * 1024


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _safe_regular(path: Path, base: Path) -> bool:
    """Reject symlinks in any selected path component, including parent dirs."""
    relative = path.relative_to(base)
    cursor = base
    if base.is_symlink() or not base.is_dir():
        return False
    for component in relative.parts:
        cursor = cursor / component
        try:
            mode = cursor.lstat().st_mode
        except FileNotFoundError:
            return False
        if stat.S_ISLNK(mode):
            return False
    return stat.S_ISREG(mode)


def _scan_secret(data: bytes, archive_path: str) -> None:
    for label, pattern in SECRET_PATTERNS.items():
        if pattern.search(data):
            raise ValueError(f"Likely credential ({label}) in {archive_path}; archive not written")


def _read_text(path: Path, base: Path, archive_path: str) -> bytes:
    if not _safe_regular(path, base):
        raise ValueError(f"Selected file is missing, nonregular, or symlinked: {archive_path}")
    size = path.stat().st_size
    if size > MAX_FILE_BYTES:
        raise ValueError(f"Selected file exceeds {MAX_FILE_BYTES} bytes: {archive_path}")
    data = path.read_bytes()
    if len(data) != size:
        raise ValueError(f"Selected file changed during read: {archive_path}")
    try:
        data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"Selected evidence is not UTF-8 text: {archive_path}") from exc
    _scan_secret(data, archive_path)
    return data


def _validate_study(study_root: Path, *, allow_incomplete: bool) -> tuple[dict, list[str]]:
    study_path = study_root / "study.json"
    if not _safe_regular(study_path, study_root):
        raise ValueError("study.json missing or unsafe")
    study = json.loads(study_path.read_text())
    if not isinstance(study, dict) or not isinstance(study.get("cells"), list):
        raise ValueError("Invalid frozen study manifest")
    if Path(study.get("study_root", "")).resolve() != study_root.resolve():
        raise ValueError("Frozen study root does not match supplied path")
    ids = [cell.get("run_id") for cell in study["cells"]]
    if not ids or len(ids) != len(set(ids)) or any(not isinstance(x, str) or not SAFE_COMPONENT.fullmatch(x) for x in ids):
        raise ValueError("Invalid or duplicate planned run IDs")
    runs_root = study_root / "runs"
    if not runs_root.is_dir() or runs_root.is_symlink():
        raise ValueError("Planned runs directory is missing or unsafe")
    unexpected = sorted(path.name for path in runs_root.iterdir()
                        if (path.is_dir() or path.is_symlink()) and path.name not in ids)
    if unexpected:
        raise ValueError(f"Unexpected unplanned attempt directories: {unexpected}")
    incomplete = []
    for run_id in ids:
        run_dir = study_root / "runs" / run_id
        meta_path = run_dir / "run_meta.json"
        if not _safe_regular(meta_path, study_root):
            incomplete.append(run_id)
            continue
        meta = json.loads(meta_path.read_text())
        cost = meta.get("total_cost_usd")
        if (meta.get("run_id") != run_id or not meta.get("finished_at")
                or meta.get("cost_status") != "known"
                or type(cost) not in (float, int) or not math.isfinite(cost) or cost < 0):
            incomplete.append(run_id)
    if incomplete and not allow_incomplete:
        raise ValueError(f"Study has {len(incomplete)} missing/nonterminal/unknown-cost planned attempts; no archive written")
    return study, incomplete


def collect(study_root: Path, controller_reference: Path, preflight_dir: Path | None = None, *,
            allow_incomplete: bool = False) -> tuple[dict[str, bytes], dict]:
    study_root = study_root.resolve(strict=True)
    if not study_root.is_dir():
        raise ValueError("Study root is not a directory")
    study, incomplete = _validate_study(study_root, allow_incomplete=allow_incomplete)
    if controller_reference.is_symlink():
        raise ValueError("Controller reference symlink is forbidden")
    controller_reference = controller_reference.resolve(strict=True)
    preflight_dir = preflight_dir.resolve(strict=True) if preflight_dir else None
    files: dict[str, bytes] = {}
    missing: list[dict[str, str]] = []
    excluded: list[dict[str, str]] = []
    derived: list[str] = []

    def add(relative: str, *, base: Path = study_root, destination: str | None = None,
            required: bool = False) -> None:
        target = base / relative
        archive_path = destination or relative
        if not _safe_regular(target, base):
            if target.exists() or target.is_symlink():
                if required:
                    raise ValueError(f"Required evidence is symlinked or nonregular: {archive_path}")
                excluded.append({"path": archive_path, "reason": "symlink_or_nonregular"})
            else:
                missing.append({"path": archive_path, "reason": "absent"})
                if required:
                    raise ValueError(f"Required evidence missing: {archive_path}")
            return
        files[archive_path] = _read_text(target, base, archive_path)

    files["packaging/package_access_evidence.py"] = _read_text(
        Path(__file__).resolve(), Path(__file__).resolve().parent,
        "packaging/package_access_evidence.py")
    for name in ROOT_FILES:
        add(name, required=True)
    for relative, expected_hash in sorted(study.get("frozen_files", {}).items()):
        if relative not in ROOT_FILES:
            add(relative, required=True)
        if relative not in files or sha(files[relative]) != expected_hash:
            raise ValueError(f"Frozen file hash mismatch: {relative}")
    if files["study.sha256"].decode().split()[0] != sha(files["study.json"]):
        raise ValueError("study.sha256 does not match study.json")
    for relative in ANALYSIS_FILES:
        add(relative)
    add(controller_reference.name, base=controller_reference.parent,
        destination="preflight/controller_reference.json", required=True)
    if preflight_dir is None:
        missing.extend({"path": f"preflight/{name}", "reason": "preflight_dir_not_supplied"}
                       for name in PREFLIGHT_FILES)
    else:
        for name in PREFLIGHT_FILES:
            add(name, base=preflight_dir, destination=f"preflight/{name}",
                required=False)
    for log_dir_name in ("slurm", "control-resume-v1"):
        log_dir = study_root / log_dir_name
        if log_dir.is_dir() and not log_dir.is_symlink():
            for path in sorted(log_dir.iterdir()):
                if (re.fullmatch(r"(?:slurm-|study-)?[0-9]+\.(?:out|err)", path.name)
                        and not path.is_symlink() and path.is_file()):
                    add(f"{log_dir_name}/{path.name}")
    for cell in study["cells"]:
        run_id = cell["run_id"]
        run_dir = study_root / "runs" / run_id
        if not run_dir.is_dir() or run_dir.is_symlink():
            missing.append({"path": f"runs/{run_id}", "reason": "attempt_directory_absent"})
            continue
        for relative in RUN_FILES:
            add(f"runs/{run_id}/{relative}", required=relative in REQUIRED_RUN_FILES and run_id not in incomplete)
        snapshots = run_dir / "deliverable_snapshots"
        if snapshots.exists():
            if snapshots.is_symlink() or not snapshots.is_dir():
                raise ValueError(f"Unsafe snapshot directory: {run_id}")
            for directory in sorted(snapshots.iterdir()):
                if directory.is_symlink() or not directory.is_dir() or not re.fullmatch(r"[0-9]{4}", directory.name):
                    excluded.append({"path": f"runs/{run_id}/deliverable_snapshots/{directory.name}",
                                     "reason": "not_named_snapshot_directory"})
                    continue
                add(f"runs/{run_id}/deliverable_snapshots/{directory.name}/deliverable.json")
        for pattern in ("science-[0-9][0-9][0-9][0-9][0-9].log",
                        "optimizer_[0-9a-f][0-9a-f][0-9a-f][0-9a-f]*.csv"):
            for path in sorted(run_dir.glob(pattern)):
                if path.name.startswith("optimizer_") and not re.fullmatch(r"optimizer_[0-9a-f]{32}\.csv", path.name):
                    excluded.append({"path": f"runs/{run_id}/{path.name}", "reason": "not_named_optimizer_history"})
                    continue
                if path.is_symlink():
                    excluded.append({"path": f"runs/{run_id}/{path.name}", "reason": "symlink"})
                else:
                    add(f"runs/{run_id}/{path.name}")
        workspace = run_dir / "workspace"
        if workspace.is_dir() and not workspace.is_symlink():
            for directory, subdirs, filenames in os.walk(workspace, followlinks=False):
                depth = len(Path(directory).relative_to(workspace).parts)
                subdirs[:] = [name for name in sorted(subdirs)
                              if depth < 2 and not name.startswith(".") and name != "__pycache__"
                              and not (Path(directory) / name).is_symlink()]
                for name in sorted(filenames):
                    path = Path(directory) / name
                    rel = path.relative_to(workspace)
                    if path.suffix not in CODE_SUFFIXES or name.startswith(".") or any(
                            not SAFE_COMPONENT.fullmatch(part) for part in rel.parts):
                        continue
                    archive_path = f"runs/{run_id}/workspace/{rel.as_posix()}"
                    if path.is_symlink():
                        excluded.append({"path": archive_path, "reason": "symlink"})
                        continue
                    if path.stat().st_size > MAX_FILE_BYTES:
                        excluded.append({"path": archive_path, "reason": "code_file_too_large"})
                        continue
                    files[archive_path] = _read_text(path, study_root, archive_path)
        raw_path = f"runs/{run_id}/raw_messages.jsonl"
        final_path = f"runs/{run_id}/final_text.txt"
        if (run_dir / "final_text.txt").exists() or (run_dir / "final_text.txt").is_symlink():
            add(final_path)
        elif raw_path in files:
            terminal = []
            for line in files[raw_path].splitlines():
                row = json.loads(line)
                if row.get("type") == "ResultMessage":
                    terminal.append(row.get("message", {}))
            if len(terminal) == 1 and isinstance(terminal[0].get("result"), str) and terminal[0]["result"]:
                data = terminal[0]["result"].encode("utf-8")
                _scan_secret(data, final_path)
                files[final_path] = data
                derived.append(final_path)
            else:
                missing.append({"path": final_path, "reason": "no_terminal_result_text"})
    total = sum(len(data) for data in files.values())
    if total > MAX_RAW_BYTES:
        raise ValueError(f"Selected raw evidence exceeds {MAX_RAW_BYTES} bytes")
    manifest = {"schema_version": "tool-access-evidence-package-v1",
                "study_sha256": sha(files["study.json"]),
                "planned_sessions": len(study["cells"]),
                "incomplete_run_ids": incomplete,
                "files": [{"path": name, "bytes": len(files[name]), "sha256": sha(files[name]),
                           "derived": name in derived}
                          for name in sorted(files)],
                "missing": sorted(missing, key=lambda item: (item["path"], item["reason"])),
                "excluded": sorted(excluded, key=lambda item: (item["path"], item["reason"])),
                "excluded_by_policy": ["cli_config/**", "**/auth/**", "**/cache/**",
                                       "**/*.pkl", "arbitrary workspace files",
                                       "symlinks", "external model/data binaries"],
                "compression": "gzip mtime=0, tar USTAR sorted paths, uid/gid=0, mode=0644, mtime=0"}
    return files, manifest


def build_archive(files: dict[str, bytes], manifest: dict) -> bytes:
    package_manifest = json.dumps(manifest, sort_keys=True, indent=2).encode() + b"\n"
    all_files = {**files, "EVIDENCE_MANIFEST.json": package_manifest}
    stream = io.BytesIO()
    with gzip.GzipFile(fileobj=stream, mode="wb", filename="", mtime=0, compresslevel=9) as zipped:
        with tarfile.open(fileobj=zipped, mode="w", format=tarfile.USTAR_FORMAT) as archive:
            for name in sorted(all_files):
                data = all_files[name]
                info = tarfile.TarInfo(name)
                info.size = len(data)
                info.mtime = 0
                info.uid = info.gid = 0
                info.uname = info.gname = ""
                info.mode = 0o644
                archive.addfile(info, io.BytesIO(data))
    return stream.getvalue()


def package(study_root: Path, output_dir: Path, controller_reference: Path,
            preflight_dir: Path | None = None, *,
            allow_incomplete: bool = False,
            max_archive_bytes: int = DEFAULT_MAX_ARCHIVE_BYTES) -> dict:
    files, manifest = collect(study_root, controller_reference, preflight_dir,
                              allow_incomplete=allow_incomplete)
    archive = build_archive(files, manifest)
    if len(archive) > max_archive_bytes:
        raise ValueError(f"Archive is {len(archive)} bytes, over cap {max_archive_bytes}; no output written")
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=False)
    (output_dir / "access_evidence.tar.gz").write_bytes(archive)
    manifest_bytes = json.dumps(manifest, sort_keys=True, indent=2).encode() + b"\n"
    (output_dir / "evidence_manifest.json").write_bytes(manifest_bytes)
    (output_dir / "archive.sha256").write_text(f"{sha(archive)}  access_evidence.tar.gz\n")
    return {"output_dir": str(output_dir), "archive_sha256": sha(archive),
            "archive_bytes": len(archive), "selected_files": len(files),
            "missing_artifacts": len(manifest["missing"]),
            "incomplete_run_ids": manifest["incomplete_run_ids"]}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study-root", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--controller-reference", required=True, type=Path)
    parser.add_argument("--preflight-dir", type=Path)
    parser.add_argument("--allow-incomplete", action="store_true")
    parser.add_argument("--max-archive-mib", type=int, default=25)
    parser.add_argument("--plan", action="store_true", help="Scan and report without writing an archive")
    args = parser.parse_args(argv)
    if args.max_archive_mib < 1:
        parser.error("--max-archive-mib must be positive")
    if args.plan:
        files, manifest = collect(args.study_root, args.controller_reference, args.preflight_dir,
                                  allow_incomplete=args.allow_incomplete)
        result: dict[str, Any] = {"selected_files": len(files),
                                  "selected_raw_bytes": sum(map(len, files.values())),
                                  "missing_artifacts": len(manifest["missing"]),
                                  "incomplete_run_ids": manifest["incomplete_run_ids"]}
    else:
        result = package(args.study_root, args.output_dir, args.controller_reference, args.preflight_dir,
                         allow_incomplete=args.allow_incomplete,
                         max_archive_bytes=args.max_archive_mib * 1024 * 1024)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
