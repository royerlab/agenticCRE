"""StreamingUI must get through its message loop without blocking itself.

These tests drive the real code: ``StreamingUI.run_agent`` with one agent message,
and ``StreamingUI._poll_viewers_background`` with one round of new ISM data. Only
the Claude client and the ISM viewer are fakes.

A blocked event loop cannot cancel itself, so ``asyncio.wait_for`` would hang
with it. Each coroutine runs in a daemon thread instead, and the test fails if
that thread is still alive after the timeout.

Regression test for #504: ``run_agent`` held ``self._lock`` (a non-reentrant
``threading.Lock``) while calling ``self._render()``, which acquires the same lock.
Every interactive ``agenticcre design`` and ``agenticcre stream`` run froze on the
first agent message.
"""
import asyncio
import inspect
import io
import threading

import pytest

claude_agent_sdk = pytest.importorskip("claude_agent_sdk")
from claude_agent_sdk import AssistantMessage, ResultMessage, TextBlock, ToolUseBlock  # noqa: E402

from agenticcre.agent import AgenticCREAgent  # noqa: E402
import agenticcre.cli.stream as stream  # noqa: E402
from agenticcre.cli.ism_viewer import ISMViewer  # noqa: E402
from agenticcre.cli.theme import make_console  # noqa: E402

TIMEOUT_S = 20
TOOL = "mcp__prediction__list_celltypes"


def _run_in_thread(make_coro, timeout=TIMEOUT_S):
    box = {}

    def target():
        try:
            box["result"] = asyncio.run(make_coro())
        except BaseException as exc:  # reported by the assertion below
            box["error"] = exc

    t = threading.Thread(target=target, daemon=True)
    t.start()
    t.join(timeout)
    return t.is_alive(), box


class _FakeClient:
    """Stands in for ClaudeSDKClient: one tool call, then the end of the turn."""

    def __init__(self, options=None, **kwargs):
        self.queries = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def query(self, prompt, *args, **kwargs):
        self.queries.append(prompt)

    async def receive_response(self):
        yield AssistantMessage(
            content=[ToolUseBlock(id="toolu_test_1", name=TOOL, input={"model": "decima"})],
            model="fake-model",
        )
        yield ResultMessage(
            subtype="success", duration_ms=1, duration_api_ms=1, is_error=False,
            num_turns=1, session_id="test-session", total_cost_usd=0.0, result="done",
        )


def _ui():
    # The themed console the CLI uses. A plain rich Console lacks the agcre.*
    # styles and raises MissingStyle before the loop is reached, which would
    # fail this test for a reason unrelated to the loop.
    console = make_console(file=io.StringIO(), force_terminal=False, width=100)
    return stream.StreamingUI(console=console, show_reasoning=True, interactive=False)


def test_run_agent_gets_through_one_message(monkeypatch):
    monkeypatch.setattr(claude_agent_sdk, "ClaudeSDKClient", _FakeClient)
    monkeypatch.setattr(AgenticCREAgent, "_build_options", lambda self, goal="": claude_agent_sdk.ClaudeAgentOptions())
    ui = _ui()

    alive, box = _run_in_thread(
        lambda: ui.run_agent(prompt="Design a notochord enhancer.", repl=False)
    )

    assert not alive, (
        f"StreamingUI.run_agent did not return within {TIMEOUT_S} s after one agent "
        "message: the turn loop is blocked (see #504)"
    )
    assert "error" not in box, f"run_agent raised: {box.get('error')!r}"
    names = [e.tool_name for e in ui._tool_events]
    assert names == [TOOL], f"the loop did not record the tool call it was sent: {names}"


@pytest.mark.parametrize("width", [80, 120])
@pytest.mark.parametrize("repl", [False, True])
def test_full_replies_survive_live_display(monkeypatch, width, repl):
    """Every reply should be readable in scrollback before the next prompt."""
    first = "FIRST [literal] " + "word " * 85 + "END"
    error = "Service unavailable [retry]"

    class Chat(_FakeClient):
        async def query(self, prompt, **kwargs):
            assert ui._goal == prompt
            assert ui._live.is_started
            assert not ui._done
            assert not ui._agent_text
            assert not ui._reasoning_text
            assert not ui._tool_events
            assert ui._turn_error is None
            await super().query(prompt, **kwargs)

        async def receive_response(self):
            turn = len(self.queries)
            if turn == 1:
                yield AssistantMessage(content=[
                    claude_agent_sdk.ThinkingBlock(thinking="previous turn", signature="test"),
                ], model="fake")
                yield AssistantMessage(content=[TextBlock(text=first)], model="fake")
            elif turn == 2:
                yield AssistantMessage(
                    content=[TextBlock(text="SECOND"), TextBlock(text="PART TWO")], model="fake"
                )
                yield AssistantMessage(
                    content=[TextBlock(text="private subagent output")], model="fake",
                    parent_tool_use_id="nested",
                )
            yield ResultMessage(
                subtype="error" if turn == 3 else "success", is_error=turn == 3,
                duration_ms=1, duration_api_ms=1, num_turns=1, session_id="test",
                result={1: first, 2: None, 3: error}[turn],
            )

    client = Chat()
    monkeypatch.setattr(claude_agent_sdk, "ClaudeSDKClient", lambda **kwargs: client)
    monkeypatch.setattr(AgenticCREAgent, "_build_options", lambda *args: claude_agent_sdk.ClaudeAgentOptions())
    console = make_console(file=io.StringIO(), force_terminal=False, width=width)
    ui = stream.StreamingUI(console=console, interactive=repl)
    monkeypatch.setattr("sys.stdin", io.StringIO("more\nagain\nquit\n"))
    result = asyncio.run(ui.run_agent(prompt="hello", repl=repl))

    output = console.file.getvalue()
    assert " ".join(output.split()).count(first) == 1
    assert "\nFIRST [literal]" in output
    assert "private subagent output" not in output
    assert "waiting for reasoning" not in output
    assert "Cost:" not in output  # No cost reported by this SDK response.
    assert "():" not in output
    if repl:
        assert client.queries == ["hello", "more", "again"]
        assert output.index("END") < output.index("Enter a follow-up") < output.index("SECOND")
        assert output.index("SECOND") < output.index("PART TWO") < output.index(error)
        assert output.count(error) == 1
        assert result.status == "failed"
    else:
        assert client.queries == ["hello"]
        assert result.status == "completed"


@pytest.mark.parametrize("details,expected", [
    ({"errors": ["No service", "Please retry"]}, "No service\nPlease retry"),
    ({"api_error_status": 429}, "API request failed (HTTP 429)"),
])
def test_no_result_error_is_visible_once(monkeypatch, details, expected):
    class Failure(_FakeClient):
        async def receive_response(self):
            yield ResultMessage(
                subtype="success" if "api_error_status" in details else "error_during_execution",
                is_error=True, duration_ms=1, duration_api_ms=1, num_turns=1,
                session_id="test", result=None, **details,
            )

    monkeypatch.setattr(claude_agent_sdk, "ClaudeSDKClient", Failure)
    monkeypatch.setattr(AgenticCREAgent, "_build_options", lambda *args: claude_agent_sdk.ClaudeAgentOptions())
    ui = _ui()
    result = asyncio.run(ui.run_agent(prompt="hello", repl=False))
    assert result.status == "failed"
    assert result.error_message == expected
    assert ui.console.file.getvalue().count(expected) == 1
    assert "done" not in ui.console.file.getvalue().lower()


@pytest.mark.parametrize("width", [80, 120])
def test_questions_never_preview_tool_payload_or_linger_as_running(width):
    console = make_console(file=io.StringIO(), force_terminal=True, width=width)
    ui = stream.StreamingUI(console=console, interactive=True)
    ui._process_ui_message(AssistantMessage(model="fake", content=[
        claude_agent_sdk.ThinkingBlock(thinking="  ", signature="test"),
        ToolUseBlock(id="ask", name="AskUserQuestion", input={"questions": [
            {"question": "First?"}, {"question": "Second?"},
        ]}),
    ]))
    assert ui._resolve_layout_mode() == "adaptive"
    ui.console.print(ui._render())
    output = ui.console.file.getvalue()
    assert "Reasoning" not in output
    assert "AskUserQuestion" not in output
    assert "Second?" not in output
    assert not ui._pending_tools


def test_tool_result_in_user_message_ends_running_status():
    ui = _ui()
    ui._process_ui_message(AssistantMessage(model="fake", content=[
        ToolUseBlock(id="work", name="Search", input={}),
    ]))
    ui._process_ui_message(claude_agent_sdk.UserMessage(content=[
        claude_agent_sdk.ToolResultBlock(tool_use_id="work", content="ok"),
    ]))
    assert ui._tool_events[0].status == "success"
    assert not ui._pending_tools
    assert not ui._dashboard_snapshot().status


@pytest.mark.parametrize("show_reasoning,content,visible", [
    (True, "", False), (False, "hidden", False), (True, "visible", True),
])
def test_dashboard_hides_empty_or_disabled_panels(show_reasoning, content, visible):
    ui = _ui()
    ui.layout = "dashboard"
    ui.show_reasoning = show_reasoning
    ui._reasoning_text = [content]
    assert ui._render()["reasoning"].visible is visible


@pytest.mark.parametrize("model, expected", [
    (None, inspect.signature(AgenticCREAgent.__init__).parameters["model"].default),
    ("custom-model", "custom-model"),
])
def test_run_agent_resolves_and_displays_model(monkeypatch, model, expected):
    monkeypatch.setattr(claude_agent_sdk, "ClaudeSDKClient", _FakeClient)
    monkeypatch.setattr(AgenticCREAgent, "_build_options", lambda self, goal="": claude_agent_sdk.ClaudeAgentOptions())
    ui = _ui()

    alive, box = _run_in_thread(
        lambda: ui.run_agent(prompt="Test goal", model=model, repl=False)
    )

    assert not alive
    assert "error" not in box, f"run_agent raised: {box.get('error')!r}"
    assert ui._agent.model == expected
    assert f"Model: {expected}" in ui.console.file.getvalue().splitlines()
    # The startup line scrolls away once the Live dashboard fills a tall
    # terminal, so the footer has to name the model for the rest of the run.
    assert ui._dashboard_snapshot().model == expected


class _OneRoundViewer(ISMViewer):
    """A real ISMViewer, so the real render path runs. Only polling is faked:
    the first poll reports one new round and later polls report none."""

    polls = 0

    def poll_once(self):
        self.polls += 1
        return [1] if self.polls == 1 else []


class _FakeLive:
    def __init__(self, ui):
        self.ui = ui
        self.updates = 0

    def update(self, renderable):
        self.updates += 1
        self.ui._done = True  # stop the poller after its first render


def test_viewer_poller_renders_new_rounds(monkeypatch, tmp_path):
    monkeypatch.setattr(stream, "_VIEWER_POLL_INTERVAL", 0.01)
    ui = _ui()
    ui._ism_viewers = {"seed0": _OneRoundViewer(csv_path=str(tmp_path / "ism.csv"),
                                                console=ui.console, label="seed0")}
    ui._done = False
    live = _FakeLive(ui)

    alive, box = _run_in_thread(lambda: ui._poll_viewers_background(live), timeout=10)

    assert not alive, (
        "StreamingUI._poll_viewers_background blocked when an ISM viewer reported new "
        "rounds: the poller renders while holding the lock (see #504)"
    )
    assert "error" not in box, f"the poller raised: {box.get('error')!r}"
    assert live.updates == 1
