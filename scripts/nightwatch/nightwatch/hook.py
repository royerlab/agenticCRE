"""The hook entry point. Reads one hook payload on stdin, appends to the spine.

Register it once for every Claude Code session (see `nightwatch install`). It
captures the one signal the registry cannot give you: a question asked by a
SUBAGENT, and the text of the question itself.

Contract, and why it is shaped this way:
  PreToolUse  with tool_name == AskUserQuestion -> append {"event":"ask", ...}
  PostToolUse with tool_name == AskUserQuestion -> append {"event":"answered"}
A tool_use_id seen only as "ask" is an open question. The hook fires at ASK
time, which is the whole point: the transcript only gains the tool_use block
when the question is ANSWERED, so no transcript scan can ever see a pending one.

This process must fail open. A hook that raises, blocks, or writes to stdout
degrades every Claude session on the machine, so every path here is wrapped and
the exit code is always 0.
"""

from __future__ import annotations

import json
import os
import socket
import sys
import time
from pathlib import Path

SPINE = Path(os.environ.get(
    "NIGHTWATCH_SPINE",
    Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude")) / "nightwatch"))

MAX_BYTES = 4 * 1024 * 1024      # cap the spine; it is a live signal, not an archive


def _append(path: Path, record: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.stat().st_size > MAX_BYTES:
        path.replace(path.with_suffix(".jsonl.1"))
    # One short line, opened in append mode. Concurrent writes from several
    # sessions are safe: POSIX guarantees an atomic append for a single write
    # under PIPE_BUF, and these records are far below it.
    with path.open("a") as fh:
        fh.write(json.dumps(record, separators=(",", ":")) + "\n")


def _question_and_options(tool_input: dict) -> tuple[str, list[str]]:
    qs = (tool_input or {}).get("questions") or []
    if not qs:
        return "", []
    first = qs[0] if isinstance(qs[0], dict) else {}
    q = str(first.get("question") or "")
    opts = [str(o.get("label")) for o in (first.get("options") or [])
            if isinstance(o, dict) and o.get("label")]
    return q, opts


def main() -> int:
    try:
        raw = sys.stdin.read()
        payload = json.loads(raw) if raw.strip() else {}
    except Exception:
        return 0
    try:
        event = payload.get("hook_event_name") or ""
        tool = payload.get("tool_name") or ""
        if tool != "AskUserQuestion":
            return 0
        rec = {
            "ts": time.time(),
            "host": socket.gethostname(),
            "session_id": payload.get("session_id") or "",
            "tool_use_id": payload.get("tool_use_id") or "",
            "agent_id": payload.get("agent_id"),
            "agent_type": payload.get("agent_type"),
            "cwd": payload.get("cwd") or "",
        }
        if event == "PreToolUse":
            q, opts = _question_and_options(payload.get("tool_input") or {})
            rec.update({"event": "ask", "question": q[:600], "options": opts[:6]})
        else:
            rec["event"] = "answered"
        _append(SPINE / "asks.jsonl", rec)
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
