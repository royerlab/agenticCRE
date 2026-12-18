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
    assert hooks.tool_record_drops == {"duplicate": 0, "unidentified": 1, "merge_declined": 0}


def test_a_record_with_no_id_and_no_tool_name_that_reports_an_error_is_written(hooks):
    """The gate must not be able to drop a failure.

    ``scripts/check_design_acceptance.py`` fails a session when any record
    holds ``is_error`` True, and it does not ask for an id. The hook's own
    close writes ``is_error: False`` as a constant, so this record can be
    the only failure signal in the file. In two real sessions all 42
    records of this shape reported no error; the rule is for the one that
    does.
    """
    written = _agent_end(hooks, None, is_error=True)

    assert written is True
    records = _records(hooks)
    assert len(records) == 1
    assert records[0]["is_error"] is True
    assert hooks.tool_record_drops == {"duplicate": 0, "unidentified": 0, "merge_declined": 0}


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

    assert hooks.tool_record_drops == {"duplicate": 2, "unidentified": 2, "merge_declined": 0}

    hooks.end_session()
    metadata = json.loads((hooks.session_dir / "metadata.json").read_text())
    assert metadata["tool_record_drops"] == {"duplicate": 2, "unidentified": 2, "merge_declined": 0}


def test_a_session_that_refused_nothing_reports_zero(hooks):
    """Zero is written, not omitted, so a reader can tell it was counted."""
    hooks.end_session()
    metadata = json.loads((hooks.session_dir / "metadata.json").read_text())
    assert metadata["tool_record_drops"] == {"duplicate": 0, "unidentified": 0, "merge_declined": 0}


# =====================================================================
# A refused duplicate still gives the file the fields only it carries
# =====================================================================
def _agent_start_as(hooks, tool_use_id, role, agent_id, tool_name=TOOL):
    return hooks.append_tool_record({
        "event": "tool_start",
        "timestamp": "2026-12-18T10:00:00",
        "tool_name": tool_name,
        "tool_use_id": tool_use_id,
        "agent_role": role,
        "agent_id": agent_id,
    })


@pytest.mark.asyncio
async def test_the_agent_role_survives_when_the_hook_writes_first(hooks):
    """The hook record names no role. The agent record is the only one that does.

    For a sub-agent call the hook reaches the file about 0.3 ms before the
    agent. Refusing the second record outright took ``agent_role`` and
    ``agent_id`` off every sub-agent call: a replay of a real 55-record
    session kept 0 of its 9 attributed starts. The fields of a refused
    duplicate go into the line already written.
    """
    await hooks.pre_tool_use({"tool_name": TOOL}, "toolu_1", {})
    written = _agent_start_as(hooks, "toolu_1", "ai-ml-scientist", "toolu_parent")

    assert written is False
    records = _records(hooks)
    assert len(records) == 1
    assert records[0]["agent_role"] == "ai-ml-scientist"
    assert records[0]["agent_id"] == "toolu_parent"
    assert records[0]["tool_name"] == TOOL
    assert hooks.tool_record_drops["duplicate"] == 1


@pytest.mark.asyncio
async def test_a_merge_reaches_a_record_that_is_not_the_last_line(hooks):
    """Parallel tool calls put other lines between a record and its duplicate."""
    await hooks.pre_tool_use({"tool_name": TOOL}, "toolu_1", {})
    await hooks.pre_tool_use({"tool_name": OTHER}, "toolu_2", {})
    _agent_start_as(hooks, "toolu_1", "ai-ml-scientist", "parent_a", tool_name=TOOL)
    _agent_start_as(hooks, "toolu_2", "comp-biologist", "parent_b", tool_name=OTHER)

    records = _records(hooks)
    assert [r["tool_use_id"] for r in records] == ["toolu_1", "toolu_2"]
    assert [r["tool_name"] for r in records] == [TOOL, OTHER]
    assert [r["agent_role"] for r in records] == ["ai-ml-scientist", "comp-biologist"]
    assert [r["agent_id"] for r in records] == ["parent_a", "parent_b"]


@pytest.mark.asyncio
async def test_a_merge_leaves_the_records_after_it_intact(hooks):
    """Growing one line moves every line after it. They must all still parse."""
    await hooks.pre_tool_use({"tool_name": TOOL}, "toolu_1", {})
    await hooks.post_tool_use({"tool_name": TOOL, "tool_use_id": "toolu_1"}, None, {})
    await hooks.pre_tool_use({"tool_name": OTHER}, "toolu_2", {})
    _agent_start_as(hooks, "toolu_1", "ai-ml-scientist", "parent_a")
    # A later merge must find its line at the moved position.
    _agent_start_as(hooks, "toolu_2", "comp-biologist", "parent_b", tool_name=OTHER)
    await hooks.post_tool_use({"tool_name": OTHER, "tool_use_id": "toolu_2"}, None, {})

    records = _records(hooks)
    assert [(r["event"], r["tool_use_id"]) for r in records] == [
        ("tool_start", "toolu_1"),
        ("tool_end", "toolu_1"),
        ("tool_start", "toolu_2"),
        ("tool_end", "toolu_2"),
    ]
    assert records[0]["agent_role"] == "ai-ml-scientist"
    assert records[2]["agent_role"] == "comp-biologist"
    assert "agent_role" not in records[1]


def test_a_merge_never_replaces_a_value_already_written(hooks):
    """The first record wins every field it holds. A duplicate only adds."""
    _agent_start_as(hooks, "toolu_1", "biologist", "parent_a")
    _agent_start_as(hooks, "toolu_1", "orchestrator", "parent_z", tool_name=OTHER)

    records = _records(hooks)
    assert len(records) == 1
    assert records[0]["agent_role"] == "biologist"
    assert records[0]["agent_id"] == "parent_a"
    assert records[0]["tool_name"] == TOOL


@pytest.mark.asyncio
async def test_a_duplicate_with_nothing_new_does_not_touch_the_file(hooks):
    """The common order in the other direction: the agent first, the hook second."""
    _agent_start_as(hooks, "toolu_1", "biologist", "parent_a")
    before = hooks.tool_calls_file.read_bytes()
    await hooks.pre_tool_use({"tool_name": TOOL}, "toolu_1", {})

    assert hooks.tool_calls_file.read_bytes() == before


@pytest.mark.asyncio
async def test_a_file_another_writer_changed_is_left_alone(hooks):
    """The gate remembers where it wrote each line. Something else can move them.

    When the bytes at the remembered position are no longer the record the
    gate wrote, it must not write there. Losing the extra fields is the
    lesser harm; a merged line written over another record corrupts the log.
    """
    await hooks.pre_tool_use({"tool_name": TOOL}, "toolu_1", {})
    original = hooks.tool_calls_file.read_text()
    foreign = json.dumps({"event": "tool_start", "tool_name": OTHER,
                          "tool_use_id": "toolu_foreign"}) + "\n"
    hooks.tool_calls_file.write_text(foreign + original)

    _agent_start_as(hooks, "toolu_1", "ai-ml-scientist", "parent_a")

    assert hooks.tool_calls_file.read_text() == foreign + original


@pytest.mark.asyncio
async def test_a_different_record_at_the_remembered_position_is_left_alone(hooks):
    """The bytes there can be a whole, valid record that the gate did not write.

    The test above moves the line, so the bytes at the old position do not
    parse and the merge stops there. Here the line is replaced by another
    call's record of the same length, which parses. Only the comparison of
    event and call id stops the merge. Without it the role of ``toolu_1``
    would be written onto ``toolu_9``.
    """
    await hooks.pre_tool_use({"tool_name": TOOL}, "toolu_1", {})
    swapped = hooks.tool_calls_file.read_text().replace("toolu_1", "toolu_9")
    hooks.tool_calls_file.write_text(swapped)

    _agent_start_as(hooks, "toolu_1", "ai-ml-scientist", "parent_a")

    assert hooks.tool_calls_file.read_text() == swapped
    assert "agent_role" not in _records(hooks)[0]


@pytest.mark.asyncio
async def test_a_shorter_record_at_the_remembered_position_is_left_alone(hooks):
    """Same event and same call id, but not the bytes the gate wrote.

    A shorter line there means the remembered length runs into the next
    line. The read then holds more than one record and does not parse, so
    the merge stops.
    """
    await hooks.pre_tool_use({"tool_name": TOOL}, "toolu_1", {})
    await hooks.pre_tool_use({"tool_name": OTHER}, "toolu_2", {})
    lines = hooks.tool_calls_file.read_text().splitlines(keepends=True)
    shorter = json.dumps({"event": "tool_start", "tool_use_id": "toolu_1"}) + "\n"
    assert len(shorter) < len(lines[0])
    changed = shorter + lines[1]
    hooks.tool_calls_file.write_text(changed)

    _agent_start_as(hooks, "toolu_1", "ai-ml-scientist", "parent_a")

    assert hooks.tool_calls_file.read_text() == changed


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
    # The hook wrote the start first, and it names no role. The agent's
    # refused duplicate must still have put its role fields on that line.
    assert "agent_role" in records[0]
    assert "agent_id" in records[0]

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
