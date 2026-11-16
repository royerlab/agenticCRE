"""Normalize SDK/MCP output envelopes and retain operational failure state."""
from __future__ import annotations

import json
from typing import Any, Optional


def parse_tool_output(raw: Any) -> Optional[dict]:
    """Read a JSON object from dict, JSON text, or MCP content blocks."""
    if isinstance(raw, dict):
        if isinstance(raw.get("content"), list):
            return parse_tool_output(raw["content"])
        return raw
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
        except (ValueError, TypeError):
            return None
        return parse_tool_output(parsed) if isinstance(parsed, dict) else None
    if isinstance(raw, list):
        for block in raw:
            text = block.get("text") if isinstance(block, dict) else getattr(block, "text", None)
            parsed = parse_tool_output(text)
            if parsed is not None:
                return parsed
    return None


def tool_call_error(call: dict) -> Optional[str]:
    """Return an error message, including for SDK errors with plain text."""
    raw = call.get("tool_output")
    payload = parse_tool_output(raw)
    explicit_error = call.get("is_error") is True or call.get("success") is False
    envelope = raw
    if isinstance(envelope, str):
        try:
            envelope = json.loads(envelope)
        except ValueError:
            envelope = None
    if isinstance(envelope, dict):
        explicit_error = explicit_error or envelope.get("isError") is True
    if payload:
        error = payload.get("error")
        if isinstance(error, str) and error.strip():
            return error
        if payload.get("success") is False:
            return str(payload.get("message") or "Tool reported success=false")
        if str(payload.get("status", "")).lower() in ("error", "failed", "cancelled"):
            return str(payload.get("message") or payload["status"])
    if explicit_error:
        return str(raw) if raw else "Tool execution failed"
    return None


def tool_call_outcome(call: dict) -> str:
    if tool_call_error(call) is not None:
        return "failure"
    return "success" if call.get("tool_output") is not None else "pending"
