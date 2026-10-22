"""Synchronous delegation and observable completion for one-shot runs.

These checks establish software completion, not scientific task success. A
completed synchronous specialist can legitimately answer without another tool.
"""
from __future__ import annotations

from typing import Any

from agenticcre.tool_results import parse_tool_output, tool_call_outcome


DELEGATION_TOOLS = frozenset({"Task", "Agent"})
ORCHESTRATION_ONLY = frozenset({"ToolSearch", "AskUserQuestion", "record_step", "TaskOutput"})
HEADLESS_DELEGATION_INSTRUCTION = (
    "This is a headless run. Delegate with Task/Agent synchronously: omit "
    "run_in_background or set it to false. Background delegation is rejected "
    "because the session cannot wait for a later completion notification. "
    "Read the returned result before ending the run."
)


async def deny_background_delegation(input_data, tool_use_id, context):
    """Mandatory correctness hook; never grant permission to another tool."""
    if input_data.get("tool_name") not in DELEGATION_TOOLS:
        return {}
    args = input_data.get("tool_input")
    if isinstance(args, dict) and (
        "run_in_background" not in args or args["run_in_background"] is False
    ):
        return {}
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": HEADLESS_DELEGATION_INSTRUCTION,
        }
    }


def _background_acknowledgement(raw: Any) -> bool:
    if isinstance(raw, dict) and any(
        _background_acknowledgement(raw[key]) for key in ("content", "result", "output") if key in raw
    ):
        return True
    payload = parse_tool_output(raw)
    if payload and (
        payload.get("isAsync") is True
        or str(payload.get("status", "")).strip().lower()
        in {"async_launched", "running", "pending", "queued", "in_progress"}
    ):
        return True
    if isinstance(raw, str):
        return raw.lstrip().startswith("Async agent launched successfully.")
    if isinstance(raw, list):
        return any(_background_acknowledgement(
            block.get("text") if isinstance(block, dict) else getattr(block, "text", None)
        ) for block in raw)
    return False


def _has_delegation_result(raw: Any) -> bool:
    if isinstance(raw, str):
        return bool(raw.strip())
    if isinstance(raw, list):
        return any(_has_delegation_result(
            block.get("text") if isinstance(block, dict) else getattr(block, "text", None)
        ) for block in raw)
    if isinstance(raw, dict):
        for key in ("content", "result", "output"):
            if key in raw:
                return _has_delegation_result(raw[key])
        return any(key not in {"status", "agentId", "agent_id", "isAsync"}
                   and _has_delegation_result(value) for key, value in raw.items())
    return raw is not None and not isinstance(raw, bool)


def headless_completion(tool_calls: list[dict]) -> dict:
    """Inspect actual returns; dispatch or ToolSearch alone is not completion.

    Background delegation is unsupported in one-shot mode, even if a bypassed
    hook lets it start. Never infer completion from an acknowledgement, elapsed
    time, child chatter, or an unrelated scientific call.

    ``failed_delegations`` names every sub-agent that returned an error, and
    ``completed_delegations`` counts the ones that returned work. The caller
    decides on both: a delegation that died while another came back with work
    is the retry path, and that run stays recoverable.
    """
    unresolved = []
    failed = []
    completed_delegations = 0
    successful_work = 0
    for index, call in enumerate(tool_calls):
        name = call.get("tool_name", "")
        outcome = tool_call_outcome(call)
        if name in DELEGATION_TOOLS:
            args = call.get("tool_input")
            background = isinstance(args, dict) and "run_in_background" in args and args["run_in_background"] is not False
            if outcome == "pending" or outcome == "success" and (
                background or _background_acknowledgement(call.get("tool_output"))
            ):
                unresolved.append(str(call.get("tool_use_id") or f"delegation-{index}"))
            elif outcome == "success" and _has_delegation_result(call.get("tool_output")):
                successful_work += 1
                completed_delegations += 1
            elif outcome == "failure":
                # A sub-agent that returned an error produced nothing. Record
                # which one died; dropping it here made a dead delegation
                # indistinguishable from one that never happened.
                role = args.get("subagent_type") if isinstance(args, dict) else None
                failed.append(str(role or call.get("tool_use_id") or f"delegation-{index}"))
            continue
        bare_name = name.split("__")[-1]
        if bare_name not in ORCHESTRATION_ONLY and outcome == "success":
            successful_work += 1
    return {
        "unresolved_delegations": unresolved,
        "failed_delegations": failed,
        "completed_delegations": completed_delegations,
        "successful_work_calls": successful_work,
        "orchestration_only": bool(tool_calls) and not successful_work,
    }
