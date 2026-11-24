"""Issue #503 — tool-call records must carry their own outcome.

``AgenticCREAgent`` appends a record to ``DesignResult.tool_calls`` for every
``ToolUseBlock`` it sees, then binds the payload back when the matching
``ToolResultBlock`` arrives. The record carried no ``success`` and no
``error`` field. The bench consumer
(``scripts/cre-designbench/bench_schema.py``) computes

    ok = bool(tc.get("success", True)) and not tc.get("error")

so every call defaulted to ok, and ``_detect_retries`` used the same
assume-success default, so ``retries[]`` never held a ``kind="error"`` entry.
Measured on the 2026-11-07 dry run: 472 trace calls, 0 with ok=false, while
34 of the same records carried ``is_error: true``.

The corpus-backed check is skipped when the read-only run3 corpus is not
mounted, so CI stays green without it.
"""
import importlib.util
import json
import os
from pathlib import Path

import pytest

from agenticcre.agent import AgenticCREAgent

from claude_agent_sdk import (
    AssistantMessage,
    ToolResultBlock,
    ToolUseBlock,
    UserMessage,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
BENCH_SCHEMA = REPO_ROOT / "scripts" / "cre-designbench" / "bench_schema.py"

# Read-only run3 corpus. Never written to by these tests.
#
# Set AGENTICCRE_RUN3_CORPUS to point at it. The fallback is DERIVED from this
# worktree's own location — the sibling worktree beside it — so no account
# name is written into this repository, which is going public (#461).
# Everything that depends on the corpus skips when it is not there, and CI
# has no such path, so the corpus-backed checks never run off this lab's
# filesystem. See the synthetic checks below for the portable coverage.
_SIBLING_CORPUS = (
    REPO_ROOT.parent
    / "agenticCRE-cre-designbench"
    / "results"
    / "cre-designbench"
    / "run3"
)
CORPUS = Path(os.environ.get("AGENTICCRE_RUN3_CORPUS", _SIBLING_CORPUS))
# C1's tool_calls.jsonl holds the single is_error=true event of that session:
# a 1800 s MCP idle-timeout abort of mcp__optimization__decima_optimize.
C1_TOOL_CALLS = (
    CORPUS / "C1" / "rep0" / "session_20260802_013150_f34f4fe8" / "tool_calls.jsonl"
)
C1_ABORTED_ID = "toolu_014gKGwXHWFia2Vc8TcWbYFV"

requires_corpus = pytest.mark.skipif(
    not C1_TOOL_CALLS.exists(), reason="run3 corpus not mounted on this host"
)


def _load_bench_schema():
    spec = importlib.util.spec_from_file_location("bench_schema", BENCH_SCHEMA)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _agent():
    """A real agent. No log_dir, so ``_direct_log`` and ``write_observation``
    never touch the filesystem."""
    return AgenticCREAgent(verbose=False)


def _issue(agent, tool_use_id, tool_name="mcp__optimization__decima_optimize"):
    """Drive one tool_use through the real append site."""
    agent._process_message(
        AssistantMessage(
            content=[ToolUseBlock(id=tool_use_id, name=tool_name, input={})],
            model="test",
        )
    )


def _deliver(agent, tool_use_id, content, is_error, *, via_fallback=False):
    """Drive one tool result through the real result handler.

    ``via_fallback`` uses ``UserMessage.tool_use_result`` — the legacy
    dict-shaped delivery, which is the second delivery a tool_use_id receives.
    """
    if via_fallback:
        msg = UserMessage(
            content=[],
            tool_use_result={
                "tool_use_id": tool_use_id,
                "content": content,
                "is_error": is_error,
            },
        )
    else:
        msg = UserMessage(
            content=[
                ToolResultBlock(
                    tool_use_id=tool_use_id, content=content, is_error=is_error
                )
            ]
        )
    agent._process_message(msg)


def _bench_ok(tc):
    """The exact expression bench_schema.build_trace uses for a call's ok."""
    return bool(tc.get("success", True)) and not tc.get("error")


# =====================================================================
# Check 1 — telemetry end to end, through bench_schema.build_trace
# =====================================================================
@requires_corpus
def test_c1_abort_reaches_the_bench_trace_as_a_failure():
    """Replay C1's real tool_calls.jsonl and build the bench trace from it.

    Asserts on BOTH sides of the outcome, which is what makes the check
    mutation-proof: the aborted call must read ok=false with error text and a
    kind="error" retry, AND every call that did return must read ok=true.
    Deleting ``call["success"] = not is_error`` leaves ``success`` at its
    initial None, so ``bool(None)`` turns the healthy calls ok=false and this
    test goes red on that mutation alone.
    """
    events = [
        json.loads(ln) for ln in C1_TOOL_CALLS.read_text().splitlines() if ln.strip()
    ]
    starts, ends, err_text = [], [], {}
    seen = set()
    for ev in events:
        tid = ev.get("tool_use_id")
        if ev.get("event") == "tool_start" and tid not in seen:
            seen.add(tid)
            starts.append(ev)
        elif ev.get("event") == "tool_end":
            ends.append(ev)
        elif ev.get("event") == "tool_failure" and ev.get("error"):
            err_text[tid] = ev["error"]

    assert C1_ABORTED_ID in err_text, "corpus changed: C1 no longer holds the abort"
    assert any(
        ev.get("tool_use_id") == C1_ABORTED_ID and ev.get("is_error") is True
        for ev in ends
    ), "corpus changed: C1's abort no longer carries is_error=true"

    agent = _agent()
    for ev in starts:
        _issue(agent, ev["tool_use_id"], ev.get("tool_name") or "Bash")
    for ev in ends:
        tid = ev["tool_use_id"]
        is_error = bool(ev.get("is_error"))
        _deliver(
            agent,
            tid,
            err_text.get(tid) if is_error else '{"ok": true}',
            is_error,
        )

    bench = _load_bench_schema()
    trace = bench.build_trace(
        run_id="armA_C1_rep00",
        item={"id": "C1", "prompt": "replay", "organism": "zebrafish", "tier": 1},
        rep=0,
        arm="armA",
        meta={"status": "ok"},
        result=agent._result,
        final_text="",
        repo_root=REPO_ROOT,
    )

    by_index = {c["index"]: c for c in trace["tool_calls"]}
    aborted = [
        c
        for i, c in by_index.items()
        if agent._result.tool_calls[i]["tool_use_id"] == C1_ABORTED_ID
    ]
    assert len(aborted) == 1
    call = aborted[0]

    assert call["ok"] is False, "the 1800s abort must not reach the trace as ok"
    assert call["error"], "the abort text must reach the trace"
    assert "1800s" in call["error"]
    assert call["timestamp"], "the call must carry when it was issued"
    assert call["duration_ms"] is not None, "the call must carry how long it took"

    assert any(r.get("kind") == "error" for r in trace["retries"]), (
        "a failed call must be classified kind='error' in retries[]"
    )

    # The other side of the mutation guard: calls that returned stay ok.
    healthy = [c for i, c in by_index.items() if c is not call]
    assert healthy, "replay produced no healthy calls to compare against"
    assert all(c["ok"] is True for c in healthy), (
        "a call that returned normally must still read ok=true"
    )


# =====================================================================
# Check 2 — a second delivery must not bury a recorded failure
# =====================================================================
def test_repeat_delivery_does_not_clobber_a_recorded_failure():
    """A tool_use_id can receive a second delivery whose is_error is None.
    ``not None`` is True, so an unguarded outcome write on that second bind
    flips a recorded failure back to success. The outcome fields must sit
    inside the same ``overwrite or "tool_output" not in call`` guard that
    already protects the payload.
    """
    agent = _agent()
    abort = (
        'MCP server "optimization" tool "decima_optimize" sent no response or '
        "progress for 1800s; aborting."
    )
    _issue(agent, "toolu_dup")
    _deliver(agent, "toolu_dup", abort, True)
    _deliver(agent, "toolu_dup", abort, None, via_fallback=True)

    call = agent._result.tool_calls[0]
    assert _bench_ok(call) is False, (
        "a second delivery with is_error=None must not make the call read ok"
    )
    assert call["success"] is False
    assert call["error"] and "1800s" in call["error"]


def test_single_delivery_records_the_outcome_both_ways():
    """The plain cases: one error result, one clean result."""
    agent = _agent()
    _issue(agent, "toolu_bad")
    _deliver(agent, "toolu_bad", "Traceback (most recent call last): TypeError", True)
    _issue(agent, "toolu_good", tool_name="mcp__prediction__list_celltypes")
    _deliver(agent, "toolu_good", '{"celltypes": ["MHB"]}', False)

    bad, good = agent._result.tool_calls
    assert bad["success"] is False and bad["error"]
    assert _bench_ok(bad) is False
    assert good["success"] is True and good["error"] is None
    assert _bench_ok(good) is True
    for call in (bad, good):
        assert call["timestamp"]
        assert call["duration_ms"] is not None


def test_call_that_never_returns_is_not_graded_as_clean():
    """``success`` starts as None, not True, so a call that never receives a
    result stays visibly unfinished instead of reading as a success."""
    agent = _agent()
    _issue(agent, "toolu_orphan")
    call = agent._result.tool_calls[0]
    assert call["success"] is None
    assert _bench_ok(call) is False


def test_is_error_is_still_recorded_alongside_the_outcome():
    """``is_error`` already fed ``structured_error`` in the trace builder.
    The outcome fields are added beside it, not in place of it."""
    agent = _agent()
    _issue(agent, "toolu_flag")
    _deliver(agent, "toolu_flag", "boom", True)
    assert agent._result.tool_calls[0]["is_error"] is True
