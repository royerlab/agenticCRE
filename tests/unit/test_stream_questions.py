"""Tests for StreamingUI AskUserQuestion normalization and batch behavior."""

import asyncio
import io

from claude_agent_sdk import AssistantMessage, ToolUseBlock
from rich.prompt import Prompt

from agenticcre.agent import HEADLESS_ASKUSER_SENTINEL
from agenticcre.cli.stream import StreamingUI
from agenticcre.cli.theme import make_console


def _message(tool_input):
    block = ToolUseBlock(id="q1", name="AskUserQuestion", input=tool_input)
    return AssistantMessage(content=[block], model="claude-sonnet-4-5")


def _ui(interactive=True):
    output = io.StringIO()
    console = make_console(file=output, force_terminal=False, width=120)
    return StreamingUI(console=console, interactive=interactive), output


def test_handle_question_renders_canonical_batched_payload(monkeypatch):
    ui, output = _ui()
    answers = iter(["Zebrafish", "Strict"])
    monkeypatch.setattr(Prompt, "ask", lambda *args, **kwargs: next(answers))
    msg = _message(
        {
            "questions": [
                {
                    "header": "Organism",
                    "question": "Which organism?",
                    "options": [
                        {"label": "Zebrafish", "description": "Use DanioDecima"},
                        {"label": "Human", "description": "Use a mammalian oracle"},
                    ],
                    "multiSelect": False,
                },
                {
                    "header": "Specificity",
                    "question": "How strict should off-target control be?",
                    "options": [
                        {
                            "label": "Strict",
                            "description": "Minimize off-target activity",
                        },
                        {
                            "label": "Balanced",
                            "description": "Balance activity and specificity",
                        },
                    ],
                    "multiSelect": False,
                },
            ],
        }
    )

    answer = ui._handle_question(msg)
    rendered = output.getvalue()

    assert "Which organism?" in rendered
    assert "Zebrafish" in rendered
    assert "How strict should off-target control be?" in rendered
    assert "Balanced" in rendered
    assert "Which organism?: Zebrafish" in answer
    assert "How strict should off-target control be?: Strict" in answer


def test_handle_question_preserves_legacy_singular_payload(monkeypatch):
    ui, output = _ui()
    monkeypatch.setattr(Prompt, "ask", lambda *args, **kwargs: "Proceed")
    msg = _message(
        {
            "question": "Launch the reviewed plan?",
            "options": [{"label": "Proceed"}, {"label": "Modify"}],
        }
    )

    answer = ui._handle_question(msg)

    assert answer == "Proceed"
    assert "Launch the reviewed plan?" in output.getvalue()
    assert "Modify" in output.getvalue()


def test_handle_question_uses_sentinel_in_batch_mode(monkeypatch):
    ui, _ = _ui(interactive=False)

    def fail_if_prompted(*args, **kwargs):
        raise AssertionError("batch mode must not prompt on stdin")

    monkeypatch.setattr(Prompt, "ask", fail_if_prompted)
    answer = ui._handle_question(_message({"questions": []}))

    assert answer == HEADLESS_ASKUSER_SENTINEL


def test_batch_mode_without_goal_exits_without_prompt(monkeypatch):
    ui, output = _ui(interactive=False)

    def fail_if_prompted(*args, **kwargs):
        raise AssertionError("batch mode must not prompt on stdin")

    monkeypatch.setattr(Prompt, "ask", fail_if_prompted)
    result = asyncio.run(ui.run_agent(prompt=None))

    assert result is None
    assert "Batch mode requires a prompt" in output.getvalue()
