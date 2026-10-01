"""Scoped JSON report I/O for agents without generic filesystem tools."""
from __future__ import annotations

import asyncio
import json
import os
import stat
import tempfile
import threading
from pathlib import Path
from typing import Any, Dict

from claude_agent_sdk import tool

REPORT_NAMES = (
    "biologist_report.json", "ml_prediction_report.json", "interpretation_report.json",
)
MAX_REPORT_BYTES = 10 * 1024 * 1024
_REPORT_WRITE_LOCK = threading.RLock()
REVISION_REPORTS = {"ml_prediction_report.json", "interpretation_report.json"}


def _report_path(report_name: str) -> Path:
    if report_name not in REPORT_NAMES:
        raise ValueError(f"report_name must be one of {REPORT_NAMES}; paths are not accepted")
    raw = os.environ.get("AGENTICCRE_SESSION_DIR")
    if not raw:
        raise ValueError("AGENTICCRE_SESSION_DIR is required; no working-directory fallback")
    root = Path(raw)
    if not root.is_absolute() or root.is_symlink() or not root.is_dir():
        raise ValueError("Session workspace must be an existing absolute directory, not a symlink")
    root = root.resolve(strict=True)
    path = root / report_name
    if path.is_symlink():
        raise ValueError("Report symlinks are not accepted")
    if path.exists() and not path.is_file():
        raise ValueError("Report must be a regular JSON file")
    return path


def _write_report(report_name: str, report: Dict[str, Any]) -> Dict[str, Any]:
    # Serialize concurrent to_thread handlers within this session's MCP server.
    with _REPORT_WRITE_LOCK:
        return _write_report_locked(report_name, report)


def _write_report_locked(report_name: str, report: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(report, dict):
        raise ValueError("report must be a JSON object")
    encoded = json.dumps(report, indent=2, allow_nan=False).encode("utf-8")
    if len(encoded) > MAX_REPORT_BYTES:
        raise ValueError("Report exceeds the 10 MiB limit")
    path = _report_path(report_name)
    snapshot = None
    previous = None
    if path.exists() and report_name in REVISION_REPORTS:
        prior_report = _read_report(report_name)["report"]
        if prior_report == report:
            return {"status": "unchanged", "report_name": report_name, "path": str(path)}
        previous = json.dumps(prior_report, indent=2, allow_nan=False).encode("utf-8")
        for round_num in (1, 2):
            candidate = path.with_name(f"{path.stem}.round_{round_num}.json")
            if candidate.is_symlink() or (candidate.exists() and not candidate.is_file()):
                raise ValueError("Report snapshots must be regular files, not symlinks")
            if not candidate.exists():
                snapshot = candidate
                break
        if snapshot is None:
            raise ValueError("At most two report revisions are supported in one session")
    fd, temporary = tempfile.mkstemp(prefix=".report-", suffix=".tmp", dir=path.parent)
    snapshot_created = False
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(encoded)
        # Atomic replacement never follows the destination link even if another
        # local process changes it after validation. Refuse visible links too.
        if path.is_symlink():
            raise ValueError("Report symlinks are not accepted")
        if snapshot is not None:
            # Exclusive creation cannot overwrite/follow an existing symlink.
            snapshot_fd = os.open(snapshot, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            snapshot_created = True
            with os.fdopen(snapshot_fd, "wb") as handle:
                handle.write(previous)
        os.replace(temporary, path)
    except BaseException:
        if snapshot_created:
            snapshot.unlink()
        raise
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return {"status": "written", "report_name": report_name, "path": str(path),
            "snapshot_name": snapshot.name if snapshot is not None else None}


def _read_report(report_name: str) -> Dict[str, Any]:
    path = _report_path(report_name)
    # O_NOFOLLOW closes the validation/open race on platforms that provide it.
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    with os.fdopen(fd, "rb") as handle:
        if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
            raise ValueError("Report must be a regular JSON file")
        encoded = handle.read(MAX_REPORT_BYTES + 1)
    if len(encoded) > MAX_REPORT_BYTES:
        raise ValueError("Report exceeds the 10 MiB limit")
    report = json.loads(encoded)
    if not isinstance(report, dict):
        raise ValueError("Stored report must be a JSON object")
    return {"report_name": report_name, "report": report, "path": str(path)}


def _content(payload: Dict[str, Any], error: bool = False) -> Dict[str, Any]:
    return {"content": [{"type": "text", "text": json.dumps(payload)}], "isError": error}


@tool(
    "write_session_report",
    "Save a complete canonical role report JSON object in this run's workspace. "
    "Replaces the same report atomically. Changed ML/interpretation reports preserve "
    "up to two revision snapshots automatically; identical retries are idempotent. "
    "No arbitrary paths, scripts, or shell execution.",
    {"type": "object", "properties": {
        "report_name": {"type": "string", "enum": list(REPORT_NAMES)},
        "report": {"type": "object"},
    }, "required": ["report_name", "report"], "additionalProperties": False},
)
async def write_session_report_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    try:
        if set(args) != {"report_name", "report"}:
            raise ValueError("Only report_name and report are accepted")
        result = await asyncio.to_thread(_write_report, args["report_name"], args["report"])
        return _content(result)
    except (ValueError, TypeError, OSError) as exc:
        return _content({"error": str(exc)}, error=True)


@tool(
    "read_session_report",
    "Read one canonical role report JSON object from this run's workspace. "
    "No arbitrary file paths or session directory overrides.",
    {"type": "object", "properties": {
        "report_name": {"type": "string", "enum": list(REPORT_NAMES)},
    }, "required": ["report_name"], "additionalProperties": False},
)
async def read_session_report_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    try:
        if set(args) != {"report_name"}:
            raise ValueError("Only report_name is accepted")
        result = await asyncio.to_thread(_read_report, args["report_name"])
        return _content(result)
    except (ValueError, TypeError, OSError) as exc:
        return _content({"error": str(exc)}, error=True)
