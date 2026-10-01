"""Guard against fire-and-forget asynchronous ISM in headless runs.

``decima_optimize_seeds`` is non-blocking: it submits N parallel SLURM ISM jobs
and returns a ``run_id`` immediately; the caller is expected to then call
``decima_optimize_seeds_wait(run_id)`` to block until they finish. In a headless
``agenticcre design`` run there is NO background-task-completion notification and
NO wake mechanism — so if the agent submits seeds and ends its turn expecting to
be "notified when the ISM completes", the run terminates before results exist and
never assembles the report (observed on the MHB@16hpf campaign, job 34667013).

``detect_uncollected_ism`` scans the captured tool calls and returns the run_ids
that were submitted via ``decima_optimize_seeds`` without a validated terminal collection from
``decima_optimize_seeds_wait``. The agent's turn loop uses it to inject a
``ISM_WAIT_SENTINEL`` directive (blocking the run from completing) instead of
silently ending. This module intentionally has NO SDK dependency so it is unit
testable in a plain-pip environment.
"""
from __future__ import annotations

from typing import Any, Dict, List

from agenticcre.tool_results import parse_tool_output, tool_call_error


def _bare_tool_name(name: str) -> str:
    """Strip the ``mcp__<server>__`` prefix from an MCP tool name."""
    return (name or "").split("__")[-1]


def _extract_run_id(tool_output: Any) -> str | None:
    """Pull ``run_id`` out of a decima_optimize_seeds result.

    The SDK delivers tool results as a str (JSON), a dict, or a list of content
    blocks ``[{"type": "text", "text": "...JSON..."}]``. Handle all three.
    """
    payload = parse_tool_output(tool_output)
    rid = payload.get("run_id") if payload else None
    return rid if isinstance(rid, str) and rid else None


def _is_terminal_collection(call: Dict[str, Any], run_id: str) -> bool:
    """A call attempt or error is not evidence that the seeds were collected."""
    if tool_call_error(call):
        return False
    payload = parse_tool_output(call.get("tool_output"))
    if not payload or payload.get("run_id") != run_id:
        return False
    nonterminal = {"pending", "running", "submitted", "queued", "in_progress"}
    if str(payload.get("status", "")).lower() in nonterminal:
        return False
    seeds = payload.get("seeds")
    count = payload.get("n_seeds")
    if not isinstance(seeds, list) or not seeds or type(count) is not int or count != len(seeds):
        return False
    # Failed seeds are terminal too. Requiring each arm to have an outcome
    # rejects empty/malformed responses without retrying an all-failed run.
    return all(
        isinstance(seed, dict) and str(seed.get("status", "")).lower() not in nonterminal and (
            tool_call_error({"tool_output": seed}) is not None
            or isinstance(seed.get("best_sequence"), str) and bool(seed["best_sequence"])
        ) for seed in seeds
    )


def detect_uncollected_ism(tool_calls: List[Dict[str, Any]]) -> List[str]:
    """Return submitted run_ids without a validated terminal collection.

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
            if rid and not tool_call_error(call):
                submitted.add(rid)
        elif name == "decima_optimize_seeds_wait":
            rid = (call.get("tool_input") or {}).get("run_id")
            if isinstance(rid, str) and rid and _is_terminal_collection(call, rid):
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
