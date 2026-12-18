"""One tool call writes one start and one close to tool_calls.jsonl.

Two writers append to that file. ``FileLoggingHooks.pre_tool_use`` and
``post_tool_use`` write from the SDK hook path, and
``AgenticCREAgent._direct_log`` writes from ``_process_message`` as the
fallback for the runs where hook IPC dies. Nothing told the fallback to
stand down when the hooks work, so a healthy run wrote every call about
four times: five live sessions on 2026-12-17 and 2026-12-18 held 460
records for 107 tool calls. Issue #745.

The gate is ``FileLoggingHooks.append_tool_record``. These tests drive
both writers in both orders, because the SDK decides which one reaches
the file first and the file must read the same either way.
"""

import json

import pytest

from agenticcre.agent import AgenticCREAgent
from agenticcre.cli.demo_data import parse_tool_calls_jsonl
from agenticcre.hooks import FileLoggingHooks

from claude_agent_sdk import (
    AssistantMessage,
    ToolResultBlock,
    ToolUseBlock,
    UserMessage,
)

TOOL = "mcp__optimization__decima_optimize"
OTHER = "mcp__prediction__decima_predict"


@pytest.fixture
def hooks(tmp_path):
    h = FileLoggingHooks(log_dir=str(tmp_path), session_id="dedup")
    h.start_session("dedup", "Test goal")
    return h


def _records(hooks):
    # The file is created by the first write, so a session that wrote
    # nothing has no file rather than an empty one.
    if not hooks.tool_calls_file.exists():
        return []
    text = hooks.tool_calls_file.read_text()
    return [json.loads(ln) for ln in text.splitlines() if ln.strip()]


def _agent_start(hooks, tool_use_id, tool_name=TOOL):
    """The record ``_process_message`` writes when a ToolUseBlock arrives."""
    return hooks.append_tool_record({
        "event": "tool_start",
        "timestamp": "2026-12-18T10:00:00",
        "tool_name": tool_name,
        "tool_use_id": tool_use_id,
        "agent_role": "biologist",
    })


def _agent_end(hooks, tool_use_id, is_error=False, tool_name=None):
    """The record ``_process_message`` writes when a ToolResultBlock arrives."""
    return hooks.append_tool_record({
        "event": "tool_end",
        "timestamp": "2026-12-18T10:00:01",
        "tool_name": tool_name,
        "tool_use_id": tool_use_id,
        "is_error": is_error,
    })


# =====================================================================
# The gate itself
# =====================================================================
@pytest.mark.asyncio
async def test_the_hook_start_and_the_agent_start_are_one_record(hooks):
    await hooks.pre_tool_use({"tool_name": TOOL}, "toolu_1", {})
    written = _agent_start(hooks, "toolu_1")

    assert written is False
    records = _records(hooks)
    assert len(records) == 1
    assert records[0]["event"] == "tool_start"
    assert records[0]["tool_name"] == TOOL


@pytest.mark.asyncio
async def test_the_agent_start_first_still_leaves_one_record(hooks):
    """The SDK picks the order. The file must not depend on it."""
    _agent_start(hooks, "toolu_1")
    await hooks.pre_tool_use({"tool_name": TOOL}, "toolu_1", {})

    records = _records(hooks)
    assert len(records) == 1
    assert records[0]["tool_name"] == TOOL


@pytest.mark.asyncio
async def test_the_hook_end_and_the_agent_end_are_one_record(hooks):
    await hooks.pre_tool_use({"tool_name": TOOL}, "toolu_1", {})
    await hooks.post_tool_use({"tool_name": TOOL, "tool_use_id": "toolu_1"}, None, {})
    written = _agent_end(hooks, "toolu_1")

    assert written is False
    records = _records(hooks)
    assert [r["event"] for r in records] == ["tool_start", "tool_end"]


@pytest.mark.asyncio
async def test_a_failure_closes_the_call_and_the_agent_end_is_dropped(hooks):
    """``tool_failure`` carries the error text, so it must survive."""
    await hooks.pre_tool_use({"tool_name": TOOL}, "toolu_1", {})
    await hooks.post_tool_use_failure(
        {"tool_name": TOOL, "tool_use_id": "toolu_1", "error": "MCP abort at 1800 s"},
        None,
        {},
    )
    _agent_end(hooks, "toolu_1", is_error=True)

    records = _records(hooks)
    assert [r["event"] for r in records] == ["tool_start", "tool_failure"]
    assert records[1]["error"] == "MCP abort at 1800 s"


@pytest.mark.asyncio
async def test_a_failure_still_lands_after_the_agent_closed_the_call(hooks):
    """The reverse order keeps the error text rather than dropping it.

    A bare ``tool_end`` says only that the call ended. Suppressing the
    failure behind it would delete the one record that says why.
    """
    await hooks.pre_tool_use({"tool_name": TOOL}, "toolu_1", {})
    _agent_end(hooks, "toolu_1", is_error=True)
    await hooks.post_tool_use_failure(
        {"tool_name": TOOL, "tool_use_id": "toolu_1", "error": "MCP abort at 1800 s"},
        None,
        {},
    )

    records = _records(hooks)
    assert [r["event"] for r in records] == ["tool_start", "tool_end", "tool_failure"]
    assert records[2]["error"] == "MCP abort at 1800 s"


def test_a_record_with_no_id_and_no_tool_name_is_not_written(hooks):
    """The pile issue #745 counted: 25 of 129 records in one session.

    They came from the top-level ``ToolResultBlock`` branch, where the
    block carried no id. A row with neither an id nor a name cannot be
    paired with a call and cannot be labelled, so it tells a reader
    nothing.
    """
    written = _agent_end(hooks, None)

    assert written is False
    assert _records(hooks) == []
    assert hooks.tool_record_drops == {"duplicate": 0, "unidentified": 1}


def test_a_record_with_no_id_but_a_tool_name_is_written(hooks):
    """It cannot be paired, but it still names what ran."""
    assert _agent_end(hooks, None, tool_name=TOOL) is True
    assert len(_records(hooks)) == 1


@pytest.mark.asyncio
async def test_two_calls_of_the_same_tool_stay_two_calls(hooks):
    """The guard keys on the call id, not on the tool name."""
    await hooks.pre_tool_use({"tool_name": TOOL}, "toolu_1", {})
    await hooks.post_tool_use({"tool_name": TOOL, "tool_use_id": "toolu_1"}, None, {})
    await hooks.pre_tool_use({"tool_name": TOOL}, "toolu_2", {})
    await hooks.post_tool_use({"tool_name": TOOL, "tool_use_id": "toolu_2"}, None, {})

    records = _records(hooks)
    assert len(records) == 4
    assert {r["tool_use_id"] for r in records} == {"toolu_1", "toolu_2"}


@pytest.mark.asyncio
async def test_a_second_session_starts_an_empty_guard(hooks, tmp_path):
    """A new session writes a new file, so the old keys must not block it."""
    await hooks.pre_tool_use({"tool_name": TOOL}, "toolu_1", {})
    first = hooks.tool_calls_file

    hooks.start_session("dedup2", "Second goal")
    await hooks.pre_tool_use({"tool_name": TOOL}, "toolu_1", {})

    assert hooks.tool_calls_file != first
    assert len(_records(hooks)) == 1


def test_no_log_dir_writes_nothing():
    h = FileLoggingHooks(log_dir=None, session_id="none")
    assert h.append_tool_record({"event": "tool_start", "tool_use_id": "x"}) is False


@pytest.mark.asyncio
async def test_an_error_end_lands_after_a_clean_end(hooks):
    """An earlier success record must never hide a failure.

    ``post_tool_use`` writes ``is_error: False`` as a constant. The agent
    path reads ``is_error`` from the result block. When the two disagree
    the record that reports the error has to reach the file, and the
    reader has to report the call as failed.
    """
    await hooks.pre_tool_use({"tool_name": TOOL}, "toolu_1", {})
    await hooks.post_tool_use({"tool_name": TOOL, "tool_use_id": "toolu_1"}, None, {})
    written = _agent_end(hooks, "toolu_1", is_error=True, tool_name=TOOL)

    assert written is True
    records = _records(hooks)
    assert [r["is_error"] for r in records[1:]] == [False, True]

    calls = parse_tool_calls_jsonl(hooks.tool_calls_file)
    assert len(calls) == 1
    assert calls[0].success is False


@pytest.mark.asyncio
async def test_a_clean_end_after_an_error_end_is_dropped(hooks):
    """The reverse order adds nothing, so the second record is refused."""
    await hooks.pre_tool_use({"tool_name": TOOL}, "toolu_1", {})
    _agent_end(hooks, "toolu_1", is_error=True, tool_name=TOOL)
    await hooks.post_tool_use({"tool_name": TOOL, "tool_use_id": "toolu_1"}, None, {})

    records = _records(hooks)
    assert [r["event"] for r in records] == ["tool_start", "tool_end"]
    assert records[1]["is_error"] is True

    calls = parse_tool_calls_jsonl(hooks.tool_calls_file)
    assert calls[0].success is False


@pytest.mark.asyncio
async def test_the_drop_counts_reach_the_session_metadata(hooks):
    """A refused record is counted where a reader of the session sees it.

    A gate that refuses records with no trace looks the same as clean
    data. The count in metadata.json is what tells the two apart.
    """
    await hooks.pre_tool_use({"tool_name": TOOL}, "toolu_1", {})
    _agent_start(hooks, "toolu_1")          # duplicate
    await hooks.post_tool_use({"tool_name": TOOL, "tool_use_id": "toolu_1"}, None, {})
    _agent_end(hooks, "toolu_1")            # duplicate
    _agent_end(hooks, None)                 # unidentified
    _agent_end(hooks, None)                 # unidentified

    assert hooks.tool_record_drops == {"duplicate": 2, "unidentified": 2}

    hooks.end_session()
    metadata = json.loads((hooks.session_dir / "metadata.json").read_text())
    assert metadata["tool_record_drops"] == {"duplicate": 2, "unidentified": 2}


def test_a_session_that_refused_nothing_reports_zero(hooks):
    """Zero is written, not omitted, so a reader can tell it was counted."""
    hooks.end_session()
    metadata = json.loads((hooks.session_dir / "metadata.json").read_text())
    assert metadata["tool_record_drops"] == {"duplicate": 0, "unidentified": 0}


# =====================================================================
# Through the real agent, with both writers live
# =====================================================================
def _issue(agent, tool_use_id, tool_name=TOOL):
    agent._process_message(
        AssistantMessage(
            content=[ToolUseBlock(id=tool_use_id, name=tool_name, input={})],
            model="test",
        )
    )


def _deliver(agent, tool_use_id, content="ok", is_error=False):
    agent._process_message(
        UserMessage(
            content=[
                ToolResultBlock(
                    tool_use_id=tool_use_id, content=content, is_error=is_error
                )
            ]
        )
    )


@pytest.mark.asyncio
async def test_one_call_through_both_writers_reads_as_one_call(tmp_path):
    """The end-to-end count, and the number issue #745 reported.

    Drive the hook path and the agent path for the same call, the way a
    live run does, then read the file back with the demo parser.
    """
    agent = AgenticCREAgent(verbose=False, log_dir=str(tmp_path))
    hooks = agent._hooks
    hooks.start_session("live", "Design an MHB enhancer")

    await hooks.pre_tool_use({"tool_name": TOOL}, "toolu_1", {})
    _issue(agent, "toolu_1")
    await hooks.post_tool_use({"tool_name": TOOL, "tool_use_id": "toolu_1"}, None, {})
    _deliver(agent, "toolu_1")

    records = _records(hooks)
    assert [r["event"] for r in records] == ["tool_start", "tool_end"]

    calls = parse_tool_calls_jsonl(hooks.tool_calls_file)
    assert len(calls) == 1
    assert calls[0].tool_name == TOOL
    assert calls[0].success is True


@pytest.mark.asyncio
async def test_the_fallback_alone_still_records_the_call(tmp_path):
    """Hook IPC dies in some runs. That is why ``_direct_log`` exists.

    With no hook call at all the agent path must still write the start
    and the close, or a run whose IPC failed logs nothing.
    """
    agent = AgenticCREAgent(verbose=False, log_dir=str(tmp_path))
    hooks = agent._hooks
    hooks.start_session("ipc-dead", "Design an MHB enhancer")

    _issue(agent, "toolu_1", tool_name=OTHER)
    _deliver(agent, "toolu_1")

    records = _records(hooks)
    assert [r["event"] for r in records] == ["tool_start", "tool_end"]
    assert records[0]["tool_name"] == OTHER

    calls = parse_tool_calls_jsonl(hooks.tool_calls_file)
    assert len(calls) == 1
    assert calls[0].tool_name == OTHER


@pytest.mark.asyncio
async def test_the_agent_close_names_its_tool(tmp_path):
    """A close written by the agent path used to carry no tool name.

    When that record is the one that reaches the file, a reader holding
    only it had a row it could not label.
    """
    agent = AgenticCREAgent(verbose=False, log_dir=str(tmp_path))
    hooks = agent._hooks
    hooks.start_session("named", "Design an MHB enhancer")

    _issue(agent, "toolu_1")
    _deliver(agent, "toolu_1")

    records = _records(hooks)
    assert records[1]["event"] == "tool_end"
    assert records[1]["tool_name"] == TOOL
