"""Render ordinary chat and tool activity with no external client or credentials."""
import io
from types import SimpleNamespace

import pytest
from rich.cells import cell_len

from agenticcre.cli.stream import StreamingUI
from agenticcre.cli.theme import make_console


@pytest.fixture(autouse=True)
def _interactive_terminal(monkeypatch):
    # Rich treats TERM=dumb as an 80-column noninteractive console, even
    # when force_terminal=True and the caller specified a different width.
    monkeypatch.setenv("TERM", "xterm-256color")


def _chat(width, layout="auto"):
    console = make_console(file=io.StringIO(), width=width, force_terminal=True, color_system=None)
    assert console.width == width
    ui = StreamingUI(console=console, layout=layout)
    ui._agent = SimpleNamespace(model="chat-example")
    return ui


def _screen(ui):
    with ui.console.capture() as capture:
        ui.console.print(ui._render())
    output = capture.get()
    assert all(cell_len(line) <= ui.console.width for line in output.splitlines())
    return output


@pytest.mark.parametrize("width", [42, 80, 120])
def test_prompt_and_adaptive_reply_preserve_literal_text(width):
    ui = _chat(width)
    ui._agent_text = "A [literal] reply with **stars**."
    assert ui._resolve_layout_mode() == "adaptive"
    screen = _screen(ui)
    assert screen.splitlines()[0] == ui._agent_text
    assert "● live" in screen and "Model: chat-example" in screen
    assert "Cost:" not in screen and "Turns:" not in screen
    assert "❯ Goal" in ui._prompt_label().plain
    assert "Enter to quit" in ui._prompt_label(follow_up=True).plain


@pytest.mark.parametrize("width", [42, 80, 120])
def test_tool_rows_and_calm_focus(width):
    ui = _chat(width)
    ui._tool_events = [
        SimpleNamespace(bare_name="Search", status="success", risk_tier="MEDIUM",
                        elapsed_str="1.1s", result_summary="First line\nsecond line"),
        SimpleNamespace(bare_name="Check_" + "long_" * 20, status="running", risk_tier="HIGH",
                        elapsed_str="2.3s", result_summary=None),
    ]
    assert ui._resolve_layout_mode() == ("dashboard" if width == 120 else "adaptive")
    ui.layout = "adaptive"
    screen = _screen(ui)
    assert "Search" in screen and "MEDIUM" in screen
    assert "Check_" in screen and "HIGH" in screen and "2.3s" in screen
    assert len(screen.splitlines()) == 4  # Two rows, a rule and the model line.
    assert ("First line second line" in screen) == (width >= 60)

    ui.layout = "calm"
    screen = _screen(ui)
    assert "Search" not in screen and "Check_" in screen and "HIGH" in screen
    ui._tool_events.reverse()  # The newer call finished before the older one.
    assert "HIGH" in _screen(ui)
    ui._agent_text = "Here is the answer."
    screen = _screen(ui)
    assert "Here is the answer." in screen and "Check_" not in screen
    assert "● live" in screen


def test_footer_distinguishes_zero_cost_from_unknown_cost():
    ui = _chat(80)
    ui._done = True
    ui._num_turns = 2
    assert "Cost:" not in ui._turn_footer().plain
    ui._cost_usd = 0.0
    assert "Turns: 2  Cost: $0.0000" in ui._turn_footer().plain
