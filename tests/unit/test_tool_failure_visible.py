"""A failed tool call must put its reason on the screen.

Measured twice in live interactive runs on main ``e04bfeab`` on 2026-12-18.

A plan-gate denial of an ``Agent`` call left no trace in a 14.3 MB terminal
capture: ``PreToolUse`` 0 times, ``hook error`` 0, ``Obtain design`` 0, against
``notochord`` 4912 and ``Design Plan`` 3. An aborted ``ledidi_optimize`` left
none either. Both reasons existed in the SDK transcript.

The expected strings here are literals. A test that read them from the module
could not fail when the module changed (issue #760).
"""
from __future__ import annotations

from typing import Any, List

import pytest

from agenticcre.cli.stream import StreamingUI, tool_result_text

# The CLI's own words, from the run that found this.
DENIAL = "PreToolUse:Agent hook error: Obtain design-plan approval before optimization."
ABORT = (
    'MCP server "optimization" tool "ledidi_optimize" sent no response or '
    "progress for 2381s; aborting."
)


class _Block:
    """A content block the SDK delivers as an object, not a dict."""

    def __init__(self, text: str) -> None:
        self.type = "text"
        self.text = text


def test_a_string_result_is_read() -> None:
    assert tool_result_text(DENIAL) == DENIAL


def test_a_list_of_dict_blocks_is_read() -> None:
    """The shape that dropped the denial. A str-only read returns ``""`` here."""
    content = [{"type": "text", "text": DENIAL}]
    assert tool_result_text(content) == DENIAL


def test_a_list_of_object_blocks_is_read() -> None:
    assert tool_result_text([_Block(DENIAL)]) == DENIAL


def test_several_blocks_join_on_newlines() -> None:
    assert tool_result_text([{"text": "first"}, _Block("second")]) == "first\nsecond"


def test_a_dict_result_with_text_is_read() -> None:
    assert tool_result_text({"type": "text", "text": ABORT}) == ABORT


def test_a_dict_result_without_text_is_not_lost() -> None:
    """A tool that returns data must not vanish; its JSON is the summary."""
    out = tool_result_text({"status": "ok", "score": 1.5})
    assert "score" in out and "1.5" in out


def test_a_block_with_no_text_contributes_nothing() -> None:
    assert tool_result_text([{"type": "image"}, {"text": DENIAL}]) == DENIAL


def test_an_unknown_shape_is_empty_not_a_repr() -> None:
    assert tool_result_text(None) == ""
    assert tool_result_text(17) == ""


class _Console:
    """Captures what the UI prints."""

    def __init__(self) -> None:
        self.lines: List[str] = []

    def print(self, *args: Any, **kwargs: Any) -> None:
        self.lines.append("" if not args else str(args[0]))


def _ui() -> StreamingUI:
    ui = StreamingUI.__new__(StreamingUI)
    ui.console = _Console()
    ui._tool_failures = []
    return ui


def test_nothing_is_printed_when_no_tool_failed() -> None:
    ui = _ui()
    ui._print_tool_failures()
    assert ui.console.lines == []


def test_the_denial_reason_reaches_the_console_whole() -> None:
    """Not cut to 40 characters, which is what the live table shows."""
    ui = _ui()
    ui._tool_failures = [("Agent", DENIAL)]
    ui._print_tool_failures()

    printed = "\n".join(ui.console.lines)
    assert DENIAL in printed
    assert "Obtain design-plan approval before optimization." in printed


def test_the_abort_reason_reaches_the_console() -> None:
    ui = _ui()
    ui._tool_failures = [("ledidi_optimize", ABORT)]
    ui._print_tool_failures()

    assert ABORT in "\n".join(ui.console.lines)


def test_a_repeated_reason_is_counted_not_repeated() -> None:
    """One run printed the same denial 154 times."""
    ui = _ui()
    ui._tool_failures = [("decima_filter_tasks", DENIAL)] * 154
    ui._print_tool_failures()

    body = [line for line in ui.console.lines if line.strip()]
    assert len(body) == 1
    assert "(x154)" in body[0]


def test_two_different_reasons_both_print() -> None:
    ui = _ui()
    ui._tool_failures = [("Agent", DENIAL), ("ledidi_optimize", ABORT)]
    ui._print_tool_failures()

    printed = "\n".join(ui.console.lines)
    assert DENIAL in printed
    assert ABORT in printed


def test_the_tool_name_is_named_with_its_reason() -> None:
    ui = _ui()
    ui._tool_failures = [("Agent", DENIAL)]
    ui._print_tool_failures()

    assert any(line.startswith("Agent: ") for line in ui.console.lines)


def _ui_for_messages() -> StreamingUI:
    """A UI with the state ``_process_ui_message`` touches, and nothing more."""
    import threading

    ui = _ui()
    ui._lock = threading.Lock()
    ui._reasoning_text = []
    ui._agent_text = ""
    ui._tool_events = []
    ui._pending_tools = {}
    ui._turn_error = None
    ui._cost_usd = None
    ui._num_turns = 0
    ui._done = False
    ui.interactive = True
    ui.show_reasoning = False
    return ui


@pytest.mark.parametrize("shape", [
    DENIAL,
    [{"type": "text", "text": DENIAL}],
])
def test_a_denied_call_is_recorded_through_the_real_message_path(shape: Any) -> None:
    """Drive ``_process_ui_message`` itself, with the SDK's own classes.

    The list shape is the one that dropped the denial. Before the fix this
    test recorded nothing for it and the reason never reached the screen.
    """
    from claude_agent_sdk import ToolResultBlock, ToolUseBlock, UserMessage

    ui = _ui_for_messages()
    call = ToolUseBlock(
        id="toolu_01", name="Agent", input={"subagent_type": "ai-ml-scientist-agent"}
    )
    ui._process_ui_message(UserMessage(content=[call]))
    ui._process_ui_message(
        UserMessage(
            content=[ToolResultBlock(tool_use_id="toolu_01", content=shape, is_error=True)]
        )
    )

    assert ui._tool_failures == [("Agent", DENIAL)]
    assert ui._tool_events[0].status == "failure"

    ui._print_tool_failures()
    assert DENIAL in "\n".join(ui.console.lines)


def test_a_successful_call_is_not_recorded_as_a_failure() -> None:
    """The guard must be ``is_error``, not "there was some text"."""
    from claude_agent_sdk import ToolResultBlock, ToolUseBlock, UserMessage

    ui = _ui_for_messages()
    call = ToolUseBlock(id="toolu_02", name="decima_predict", input={})
    ui._process_ui_message(UserMessage(content=[call]))
    ui._process_ui_message(
        UserMessage(
            content=[
                ToolResultBlock(
                    tool_use_id="toolu_02",
                    content=[{"type": "text", "text": '{"score": 1.5}'}],
                    is_error=False,
                )
            ]
        )
    )

    assert ui._tool_failures == []
    assert ui._tool_events[0].status == "success"
    assert ui._tool_events[0].result_summary == '{"score": 1.5}'


def test_the_turn_loop_calls_the_printer() -> None:
    """A source check, because no unit test drives ``run_agent``.

    ``run_agent`` opens a ``ClaudeSDKClient`` and a rich ``Live``, so the unit
    suite cannot run it. Without this, deleting the one call site would leave
    every other test in this file green while nothing reached the screen,
    which is the defect itself. Replace this the day ``run_agent`` is
    testable.
    """
    import inspect

    source = inspect.getsource(StreamingUI.run_agent)
    assert "self._print_tool_failures()" in source
