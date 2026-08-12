"""Guard against fire-and-forget asynchronous ISM in headless runs.

``decima_optimize_seeds`` is non-blocking: it submits N parallel SLURM ISM jobs
and returns a ``run_id`` immediately; the caller is expected to then call
``decima_optimize_seeds_wait(run_id)`` to block until they finish. In a headless
``agenticcre design`` run there is NO background-task-completion notification and
NO wake mechanism — so if the agent submits seeds and ends its turn expecting to
be "notified when the ISM completes", the run terminates before results exist and
never assembles the report (observed on the MHB@16hpf campaign, job 34667013).

``detect_uncollected_ism`` scans the captured tool calls and returns the run_ids
that were submitted via ``decima_optimize_seeds`` but never passed to
``decima_optimize_seeds_wait``. The agent's turn loop uses it to inject a
``ISM_WAIT_SENTINEL`` directive (blocking the run from completing) instead of
silently ending. This module intentionally has NO SDK dependency so it is unit
testable in a plain-pip environment.
"""
from __future__ import annotations

import json
import re
from typing import Any, Dict, List

_RUN_ID_RE = re.compile(r'"run_id"\s*:\s*"([^"]+)"')


def _bare_tool_name(name: str) -> str:
    """Strip the ``mcp__<server>__`` prefix from an MCP tool name."""
    return (name or "").split("__")[-1]


def _extract_run_id(tool_output: Any) -> str | None:
    """Pull ``run_id`` out of a decima_optimize_seeds result.

    The SDK delivers tool results as a str (JSON), a dict, or a list of content
    blocks ``[{"type": "text", "text": "...JSON..."}]``. Handle all three.
    """
    if tool_output is None:
        return None
    if isinstance(tool_output, dict):
        if isinstance(tool_output.get("run_id"), str):
            return tool_output["run_id"]
        text = json.dumps(tool_output)
    elif isinstance(tool_output, list):
        text = " ".join(
            b.get("text", "") for b in tool_output if isinstance(b, dict)
        )
    else:
        text = str(tool_output)
    m = _RUN_ID_RE.search(text)
    return m.group(1) if m else None


def detect_uncollected_ism(tool_calls: List[Dict[str, Any]]) -> List[str]:
    """Return run_ids submitted via decima_optimize_seeds but never waited on.

    Args:
        tool_calls: list of ``{tool_name, tool_input, tool_output, ...}`` dicts
            (``AgenticCREAgent._result.tool_calls``). ``tool_output`` is present
            only after the tool's ToolResultBlock has been ingested.

    Returns:
        Sorted list of uncollected run_ids (empty if none / all collected).
    """
    submitted: set[str] = set()
    waited: set[str] = set()
    for call in tool_calls:
        name = _bare_tool_name(call.get("tool_name", ""))
        if name == "decima_optimize_seeds":
            rid = _extract_run_id(call.get("tool_output"))
            if rid:  # only successful submissions return a run_id
                submitted.add(rid)
        elif name == "decima_optimize_seeds_wait":
            rid = (call.get("tool_input") or {}).get("run_id")
            if isinstance(rid, str) and rid:
                waited.add(rid)
    return sorted(submitted - waited)


ISM_WAIT_SENTINEL = (
    "SYSTEM GUARD — uncollected ISM. You submitted ISM optimization run(s) "
    "{run_ids} via decima_optimize_seeds but have NOT collected their results. "
    "This is a headless batch run: there is NO background-task notification and "
    "NO mechanism to 'wake' you when the jobs finish. You MUST call "
    "decima_optimize_seeds_wait(run_id=...) for each run_id now — it blocks until "
    "the SLURM jobs complete — then incorporate the optimized sequences and finish "
    "assembling the report (comp-biologist audit, ranking, final_sequences.fasta, "
    "ranked_candidates.csv). Do NOT end your turn while ISM results are uncollected."
)
