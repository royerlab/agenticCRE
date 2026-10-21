#!/usr/bin/env python3
"""Freeze source, exact task prompts, and launch settings for a harness pilot.

This stages files only; it never launches or retries an agent run. External model
weights and biological datasets remain shared dependencies, listed through the
copied paths configuration rather than duplicated into the study.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

RUNTIME_PATHS = ("src", "configs", "scripts", "data", "pyproject.toml", "uv.lock", "requirements.txt", "tests/unit/test_harness_comparison_*.py")
NEW_EVAL_SUFFIXES = {".py", ".json", ".jsonl", ".md", ".slurm", ".sh", ".yaml", ".yml"}
CONSTRUCTS_CONFIG = "configs/constructs.yaml"
EXTRA_RUNTIME_ASSETS = {"data/similarities/celltype_similarity_cosine.csv": "data/similarities/celltype_similarity_cosine.csv"}
DEFAULT_CLI_PATH = Path("/hpc/mydata/yang-joon.kim/.local/share/claude/versions/2.1.291")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def git(repo: Path, *args: str) -> bytes:
    return subprocess.check_output(["git", "-C", str(repo), *args])


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def validate_runtime_assets(repo: Path) -> set[str]:
    import yaml

    config_path = repo / CONSTRUCTS_CONFIG
    if not config_path.is_file():
        raise ValueError(f"Required runtime configuration missing: {CONSTRUCTS_CONFIG}")
    config = yaml.safe_load(config_path.read_text()) or {}
    assets = set()
    for section, value in config.items():
        if not isinstance(value, dict) or not isinstance(value.get("fasta_file"), str):
            continue
        candidate = Path(value["fasta_file"])
        if candidate.is_absolute() or ".." in candidate.parts:
            raise ValueError(f"Runtime FASTA must be a safe repository-relative path: {value['fasta_file']}")
        relative = candidate.as_posix()
        source = repo / candidate
        if not source.is_file() or source.is_symlink():
            raise ValueError(f"Required runtime FASTA missing or unsafe ({section}): {relative}")
        assets.add(relative)
    if not assets:
        raise ValueError(f"No repository-local fasta_file entries found in {CONSTRUCTS_CONFIG}")
    return assets


def selected_task_bytes(path: Path, task_ids: list[str]) -> bytes:
    records: dict[str, bytes] = {}
    for line in path.read_bytes().splitlines(keepends=True):
        if not line.strip() or line.lstrip().startswith(b"#"):
            continue
        task = json.loads(line)
        task_id = task["id"]
        if task_id in records:
            raise ValueError(f"Duplicate task id: {task_id}")
        records[task_id] = line
    missing = set(task_ids) - records.keys()
    if missing:
        raise ValueError(f"Unknown task ids: {sorted(missing)}")
    if len(set(task_ids)) != len(task_ids):
        raise ValueError("Repeated task ids are not allowed")
    # Preserve each selected source record verbatim, including its newline.
    return b"".join(records[task_id] for task_id in task_ids)


def verify(study_root: Path) -> dict:
    study_root = study_root.resolve()
    study = json.loads((study_root / "study.json").read_text())
    manifest_path = study_root / "snapshot_manifest.json"
    if sha256(manifest_path) != study["snapshot_manifest_sha256"]:
        raise ValueError("Snapshot manifest checksum changed")
    snapshot = Path(study["snapshot_root"])
    if snapshot.resolve() != study_root / "snapshot":
        raise ValueError("Snapshot must be the study's own snapshot directory")
    manifest = json.loads(manifest_path.read_text())
    expected = set(manifest["files"])
    actual = {str(path.relative_to(snapshot)) for path in snapshot.rglob("*") if path.is_file()}
    if actual != expected:
        raise ValueError(f"Snapshot inventory changed: added={sorted(actual-expected)}, missing={sorted(expected-actual)}")
    for relative, record in manifest["files"].items():
        path = snapshot / relative
        if path.is_symlink() or sha256(path) != record["sha256"]:
            raise ValueError(f"Snapshot checksum changed: {relative}")
    for relative, record in study.get("runtime_asset_sources", {}).items():
        source = Path(record["source_path"])
        if not source.is_file() or sha256(source) != record["sha256"]:
            raise ValueError(f"Runtime asset source changed or disappeared: {relative}")
    if sha256(study_root / "source_revision.patch") != study["source_patch_sha256"]:
        raise ValueError("Source revision patch checksum changed")
    cli = study["cli_executable"]
    cli_path = Path(cli["path"])
    if not cli_path.is_file() or cli_path.is_symlink() or sha256(cli_path) != cli["sha256"]:
        raise ValueError("Pinned Claude CLI executable is missing or changed")
    if cli_path.stat().st_size != cli["size_bytes"]:
        raise ValueError("Pinned Claude CLI executable size changed")
    version = subprocess.check_output([str(cli_path), "--version"], text=True).strip()
    if version != cli["version"]:
        raise ValueError("Pinned Claude CLI version changed")
    return study


def external_path_metadata(config_path: Path) -> dict:
    """Record external path identity and stat metadata, without reading large data."""
    import yaml

    config = yaml.safe_load(config_path.read_text()) or {}
    if not isinstance(config, dict):
        raise ValueError("Paths configuration must contain a mapping")
    metadata = {}
    for key, value in config.items():
        if not isinstance(value, str):
            continue
        path = Path(value).expanduser()
        item = {"path": str(path), "exists": path.exists()}
        try:
            stat = path.stat()
        except OSError as error:
            item["stat_error"] = type(error).__name__
        else:
            item.update({"kind": "directory" if path.is_dir() else "file", "size_bytes": stat.st_size, "mtime_ns": stat.st_mtime_ns})
            if key == "decima_checkpoint" and path.is_dir():
                item["checkpoint_files"] = [
                    {"path": str(checkpoint), "size_bytes": checkpoint.stat().st_size, "mtime_ns": checkpoint.stat().st_mtime_ns}
                    for pattern in ("*.ckpt", "checkpoints/*.ckpt") for checkpoint in sorted(path.glob(pattern))
                ]
        metadata[str(key)] = item
    return metadata


def prepare(args: argparse.Namespace) -> Path:
    repo = args.repo_root.resolve()
    local_paths = args.local_paths.resolve()
    if not local_paths.is_file():
        raise ValueError(f"Local paths configuration is missing: {local_paths}")
    assets = validate_runtime_assets(repo)
    runtime_asset_sources = {}
    original_repo = repo.parents[1] if repo.parent.name == ".worktrees" else repo
    for relative, source_relative in EXTRA_RUNTIME_ASSETS.items():
        source = original_repo / source_relative
        if not source.is_file() or source.is_symlink():
            raise ValueError(f"Required shared scientific runtime asset missing or unsafe: {source}")
        assets.add(relative)
        runtime_asset_sources[relative] = {"source_path": str(source.resolve()), "sha256": sha256(source), "size_bytes": source.stat().st_size}
    cli_path = Path(getattr(args, "cli_path", DEFAULT_CLI_PATH)).expanduser().resolve(strict=True)
    if not cli_path.is_file():
        raise ValueError(f"Pinned Claude CLI is not a file: {cli_path}")
    cli_version = subprocess.check_output([str(cli_path), "--version"], text=True).strip()
    cli_metadata = {"path": str(cli_path), "sha256": sha256(cli_path),
                    "size_bytes": cli_path.stat().st_size, "version": cli_version}
    external_paths = external_path_metadata(local_paths)
    task_source = repo / "scripts/cre-designbench/tasks/tasks.jsonl"
    frozen_tasks = selected_task_bytes(task_source, args.tasks)
    for required in ("run_task.py", "submit_task.slurm", "prepare_study.py",
                     "score_run.py", "criteria.json", "evaluation.schema.json", "README.md"):
        if not (repo / "scripts/harness-comparison" / required).is_file():
            raise ValueError(f"Evaluation implementation incomplete: {required}")
    name = args.study_name or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    if Path(name).name != name or name in {".", ".."}:
        raise ValueError("--study-name must be a single directory name")
    study_root = args.output_root.resolve() / name
    study_root.mkdir(parents=True, exist_ok=False)
    snapshot = study_root / "snapshot"
    snapshot.mkdir()
    tracked = {p.decode() for p in git(repo, "ls-files", "-z", "--", *RUNTIME_PATHS).split(b"\0") if p}
    files = {relative for relative in tracked if (repo / relative).is_file()} | assets
    for path in (repo / "scripts/harness-comparison").rglob("*"):
        if path.is_file() and path.suffix in NEW_EVAL_SUFFIXES and "__pycache__" not in path.parts:
            files.add(str(path.relative_to(repo)))
    for path in (repo / "tests/unit").glob("test_harness_comparison_*.py"):
        if path.is_file():
            files.add(str(path.relative_to(repo)))
    for relative in sorted(files):
        source = repo / relative
        if relative in EXTRA_RUNTIME_ASSETS:
            source = (repo.parents[1] if repo.parent.name == ".worktrees" else repo) / EXTRA_RUNTIME_ASSETS[relative]
        if source.is_symlink():
            raise ValueError(f"Refusing a source symlink in the snapshot: {relative}")
        destination = snapshot / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
    shutil.copy2(local_paths, snapshot / "configs/paths.yaml")
    (snapshot / "tasks.jsonl").write_bytes(frozen_tasks)
    source_patch = study_root / "source_revision.patch"
    source_patch.write_bytes(git(repo, "diff", "--binary", "HEAD", "--", *RUNTIME_PATHS))
    manifest = {"algorithm": "sha256", "files": {}}
    for path in sorted(snapshot.rglob("*")):
        if path.is_file():
            manifest["files"][str(path.relative_to(snapshot))] = {
                "sha256": sha256(path), "size_bytes": path.stat().st_size,
            }
    manifest_path = study_root / "snapshot_manifest.json"
    write_json(manifest_path, manifest)
    study = {
        "schema_version": "harness-comparison-study-v1",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "study_root": str(study_root),
        "snapshot_root": str(snapshot),
        "source_repo": str(repo),
        "base_commit": git(repo, "rev-parse", "HEAD").decode().strip(),
        "source_patch_sha256": sha256(source_patch),
        "runtime_asset_sources": runtime_asset_sources,
        "source_untracked_files": sorted(files - tracked),
        "snapshot_manifest_sha256": sha256(manifest_path),
        "task_source": str(task_source),
        "task_source_sha256": sha256(task_source),
        "frozen_tasks_sha256": sha256(snapshot / "tasks.jsonl"),
        "cli_executable": cli_metadata,
        "local_paths_source": str(local_paths),
        "external_paths_metadata": external_paths,
        "external_dependencies": "Shared model weights, data, conda environment, and Claude CLI are not copied into the source snapshot; see paths configuration and per-run runtime metadata.",
        "tasks": args.tasks,
        "arms": args.arms,
        "replicates": args.replicates,
        "attempt": 1,
        "model": "claude-opus-4-8",
        "effort": "xhigh",
        "max_turns": 60,
        "max_budget_usd": 35,
        "timeout_seconds": 21000,
        "resources": {"partition": "gpu", "gres": "gpu:a100:1", "cpus": 8, "memory": "96G", "walltime": "06:00:00", "exclude": "gpu-i-1", "requeue": False},
        "execution": {"mode": "direct", "max_opt_iters": 20, "max_opt_inits": 2, "CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT": 14400000, "mcp_timeout_ms": 14400000, "MAX_MCP_OUTPUT_TOKENS": 100000, "max_mcp_output_tokens": 100000, "mcp_max_result_size_chars": 200000},
        "automatic_retries": False,
    }
    write_json(study_root / "study.json", study)
    (study_root / "slurm").mkdir()
    for path in snapshot.rglob("*"):
        if path.is_file():
            path.chmod(0o444)
    for path in sorted((p for p in snapshot.rglob("*") if p.is_dir()), reverse=True):
        path.chmod(0o555)
    snapshot.chmod(0o555)
    for path in (study_root / "study.json", manifest_path, source_patch):
        path.chmod(0o444)
    verify(study_root)
    return study_root


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", type=Path, help="Verify an already frozen study, without writing files")
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--local-paths", type=Path)
    parser.add_argument("--cli-path", type=Path, default=DEFAULT_CLI_PATH, help="Pinned Claude CLI executable")
    parser.add_argument("--output-root", type=Path, default=Path("/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE-off-harness-logs"))
    parser.add_argument("--study-name")
    parser.add_argument("--tasks", nargs="+", default=["P1", "L3", "Z3"])
    parser.add_argument("--arms", nargs="+", choices=("on", "off"), default=["on", "off"])
    parser.add_argument("--replicates", nargs="+", type=int, default=[0])
    args = parser.parse_args()
    if args.verify:
        study = verify(args.verify)
        print(f"Verified {study['snapshot_root']}")
    else:
        if args.local_paths is None:
            parser.error("--local-paths is required when preparing a study")
        if len(set(args.arms)) != len(args.arms) or not args.arms:
            parser.error("--arms must contain unique arm names")
        if len(set(args.replicates)) != len(args.replicates) or any(rep < 0 for rep in args.replicates):
            parser.error("--replicates must contain unique nonnegative integers")
        print(prepare(args))


if __name__ == "__main__":
    main()
