"""Parse a Claude Agent SDK sub-agent transcript into observation_log records.

Background
----------
PR-A's hook-propagation spike confirmed that sub-agents spawned via the
``Task`` tool fire the *parent's* ``PreToolUse`` / ``PostToolUse`` hooks
without an ``agent_id`` field — so the parent's
``_pending_reasoning_blocks`` accumulator (which tracks text/thinking
blocks emitted in the *parent's* SDK message stream) never sees the
sub-agent's text/thinking blocks. Result: every sub-agent tool call in
``observation_log.jsonl`` has an empty ``reasoning`` field.

The SDK *does* persist each sub-agent's full conversation to a transcript
file. ``SubagentStopHookInput.agent_transcript_path`` carries the path
when the sub-agent finishes. This module reads that file and reconstructs
per-tool-call reasoning so we can produce a per-role
``{role}_observation_log.jsonl`` and back-fill the parent's
``observation_log.jsonl`` reasoning fields.

The transcript format is JSONL where each line is a message object. We
walk it accumulating text/thinking blocks until we see a ToolUseBlock,
then attribute the accumulated reasoning to that tool call. Subsequent
ToolResultBlock fills in the result. Mirrors the live-capture logic in
``agent.py`` (M2 commit).
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from agenticcre.sdk.prompts import TOOL_RISK_CLASSIFICATION


def _strip_mcp_prefix(tool_name: str) -> str:
    """Convert mcp__server__tool to bare tool name; pass through built-ins."""
    if tool_name.startswith("mcp__"):
        parts = tool_name.split("__", 2)
        if len(parts) == 3:
            return parts[2]
    return tool_name


def _summarize(value: Any, max_len: int) -> str:
    """One-line truncated summary; mirrors agent.py:_summarize_args/_result."""
    if value is None:
        return ""
    try:
        s = json.dumps(value, default=str, sort_keys=True)
    except (TypeError, ValueError):
        s = str(value)
    return s if len(s) <= max_len else s[: max_len - 3] + "..."


def _extract_text_from_blocks(blocks: List[Any]) -> str:
    """Concatenate text + thinking blocks; ignore everything else."""
    parts: List[str] = []
    for block in blocks:
        if not isinstance(block, dict):
            continue
        btype = block.get("type")
        if btype == "text":
            text = block.get("text", "")
            if text:
                parts.append(text)
        elif btype == "thinking":
            text = block.get("thinking", "")
            if text:
                parts.append(text)
    return "\n\n".join(parts)


def parse_subagent_transcript(
    transcript_path: Path,
    *,
    role: str,
    agent_id: str,
    started_at: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Parse a sub-agent transcript file into observation_log records.

    Args:
        transcript_path: Path to the sub-agent's transcript JSONL file
            (provided by ``SubagentStopHookInput.agent_transcript_path``).
        role: Sub-agent role name (e.g. ``"biologist"`` — matches
            ``agent_type`` minus ``-agent`` suffix).
        agent_id: Stable sub-agent identifier from
            ``SubagentStartHookInput.agent_id``.
        started_at: ISO timestamp when the sub-agent started. Used as
            the fallback timestamp for the first record if individual
            messages don't carry timestamps.

    Returns:
        List of records matching the ``observation_log.jsonl`` schema:
        ``{step, timestamp, tool, args_summary, result_summary,
        reasoning, risk_tier, success, duration_s, artifacts,
        agent_role, agent_id}``. Records are ordered by message
        sequence in the transcript. Empty list if the file is missing
        or unparseable (best-effort: never raise).

        Two extra fields beyond the main observation_log schema:
        ``agent_role`` (e.g. ``"biologist"``) and ``agent_id`` (the
        SDK-assigned UUID). These let downstream tooling filter
        per-role logs without losing provenance.
    """
    if not transcript_path.exists() or not transcript_path.is_file():
        return []

    try:
        text = transcript_path.read_text()
    except Exception:
        return []

    # State for the walk:
    #   pending_reasoning: text accumulated since the last tool call.
    #   pending_obs: tool_use_id -> partial record awaiting tool result.
    pending_reasoning: List[str] = []
    pending_obs: Dict[str, Dict[str, Any]] = {}
    records: List[Dict[str, Any]] = []
    step_counter = 0

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue

        msg_type = msg.get("type")
        msg_role = msg.get("role")
        content = msg.get("content")

        # Some transcript dialects nest content under a different key —
        # accept either {"content": [...]} or {"message": {"content": ...}}.
        if content is None and isinstance(msg.get("message"), dict):
            content = msg["message"].get("content")

        # Assistant message: text/thinking blocks contribute to reasoning;
        # tool_use blocks open a new pending observation record.
        is_assistant = msg_type == "assistant" or msg_role == "assistant"
        is_user = msg_type == "user" or msg_role == "user"

        if is_assistant and isinstance(content, list):
            text_chunk = _extract_text_from_blocks(content)
            if text_chunk:
                pending_reasoning.append(text_chunk)
            for block in content:
                if not isinstance(block, dict):
                    continue
                if block.get("type") == "tool_use":
                    step_counter += 1
                    tool_use_id = block.get("id", f"step-{step_counter}")
                    tool_name = block.get("name", "unknown")
                    bare_name = _strip_mcp_prefix(tool_name)
                    risk_tier = TOOL_RISK_CLASSIFICATION.get(bare_name, "MEDIUM")
                    record: Dict[str, Any] = {
                        "step": step_counter,
                        "timestamp": (
                            msg.get("timestamp") or started_at
                            or datetime.now().isoformat()
                        ),
                        "tool": bare_name,
                        "args_summary": _summarize(block.get("input"), 500),
                        "result_summary": "",  # filled in on tool_result
                        "reasoning": "\n\n".join(pending_reasoning),
                        "risk_tier": risk_tier,
                        "success": True,  # default; flipped on error
                        "duration_s": None,  # transcripts don't carry per-call timing
                        "artifacts": [],
                        "agent_role": role,
                        "agent_id": agent_id,
                    }
                    pending_obs[tool_use_id] = record
                    pending_reasoning = []  # consume — attach to this tool call

        elif is_user and isinstance(content, list):
            # Tool results live inside a user message immediately after the
            # tool_use block they correspond to.
            for block in content:
                if not isinstance(block, dict):
                    continue
                if block.get("type") == "tool_result":
                    tool_use_id = block.get("tool_use_id")
                    result_content = block.get("content")
                    is_error = bool(block.get("is_error", False))
                    record = pending_obs.pop(tool_use_id, None)
                    if record is None:
                        # Tool result without a matching tool_use — skip gracefully.
                        continue
                    record["result_summary"] = _summarize(result_content, 1000)
                    record["success"] = not is_error
                    records.append(record)

    # Any unfinished records (no tool_result emitted before transcript end)
    # still count — flush them with success=False for visibility.
    for record in pending_obs.values():
        record["success"] = False
        records.append(record)

    return records


def write_role_observation_log(
    session_dir: Path,
    role: str,
    records: List[Dict[str, Any]],
) -> Optional[Path]:
    """Write per-role observation_log.jsonl to ``session_dir``.

    Returns the path written, or ``None`` if there's nothing to write.
    """
    if not records:
        return None
    out_path = session_dir / f"{role}_observation_log.jsonl"
    with out_path.open("w") as f:
        for rec in records:
            f.write(json.dumps(rec, default=str) + "\n")
    return out_path


def backfill_main_observation_log(
    main_log_path: Path,
    subagent_records_by_id: Dict[str, List[Dict[str, Any]]],
) -> int:
    """Back-fill empty ``reasoning`` fields in the main observation_log
    using sub-agent transcript-derived reasoning.

    Strategy: for each empty-reasoning entry in the main log that
    matches a tool name + args from a sub-agent's records, copy the
    reasoning. We match on ``tool`` + ``args_summary`` (heuristic but
    works because the same call appears in both logs with the same
    summarized args).

    Args:
        main_log_path: Path to ``observation_log.jsonl``.
        subagent_records_by_id: Mapping of agent_id -> records list
            (from ``parse_subagent_transcript``).

    Returns:
        Number of records back-filled. 0 if the main log doesn't exist
        or no matches were found.
    """
    if not main_log_path.exists():
        return 0

    # Flatten all sub-agent records into a (tool, args_summary) -> reasoning map.
    # If multiple sub-agents emit the same (tool, args), the last one wins —
    # acceptable since we mostly care about *some* reasoning being present.
    reasoning_map: Dict[tuple[str, str], str] = {}
    for records in subagent_records_by_id.values():
        for r in records:
            key = (r.get("tool", ""), r.get("args_summary", ""))
            if r.get("reasoning"):
                reasoning_map[key] = r["reasoning"]
    if not reasoning_map:
        return 0

    # Walk the main log; rewrite in place.
    lines = main_log_path.read_text().splitlines()
    n_filled = 0
    new_lines: List[str] = []
    for raw in lines:
        if not raw.strip():
            new_lines.append(raw)
            continue
        try:
            rec = json.loads(raw)
        except json.JSONDecodeError:
            new_lines.append(raw)
            continue
        if not (rec.get("reasoning") or "").strip():
            key = (rec.get("tool", ""), rec.get("args_summary", ""))
            if key in reasoning_map:
                rec["reasoning"] = reasoning_map[key]
                n_filled += 1
        new_lines.append(json.dumps(rec, default=str))

    main_log_path.write_text("\n".join(new_lines) + "\n")
    return n_filled
