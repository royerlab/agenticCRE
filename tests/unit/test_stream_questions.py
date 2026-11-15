"""Interactive question delivery through the SDK permission callback."""

import asyncio
import io
from unittest.mock import patch

import pytest

from claude_agent_sdk import PermissionResultAllow, PermissionResultDeny
from rich.prompt import Prompt

from agenticcre.agent import AgenticCREAgent, _find_claude_cli
from agenticcre.cli.stream import StreamingUI
from agenticcre.cli.theme import make_console


def _ui():
    output = io.StringIO()
    console = make_console(file=output, force_terminal=False, width=120)
    ui = StreamingUI(console=console, interactive=True)
    agent = AgenticCREAgent(interactive=True, can_use_tool=ui._can_use_tool,
                            enable_sdk_hooks=False, verbose=False)
    ui._agent = agent
    options = agent._build_options("Design a notochord enhancer")
    ui._allowed_tools = options.allowed_tools
    return ui, agent, options, output


def _question_payload():
    return {
        "questions": [
            {
                "header": "Organism",
                "question": "Which organism?",
                "options": [{"label": "Zebrafish"}, {"label": "Human"}],
                "multiSelect": False,
            },
            {
                "header": "Specificity",
                "question": "How strict?",
                "options": [{"label": "Strict"}, {"label": "Balanced"}],
                "multiSelect": False,
            },
        ]
    }


def _ask(ui, payload):
    return asyncio.run(ui._can_use_tool("AskUserQuestion", payload, None))


def test_callback_returns_actual_batched_answers_to_sdk(monkeypatch):
    ui, agent, options, output = _ui()
    answers = iter(["1", "Balanced"])
    monkeypatch.setattr(Prompt, "ask", lambda *args, **kwargs: next(answers))
    payload = _question_payload()

    response = _ask(ui, payload)

    assert isinstance(response, PermissionResultAllow)
    assert response.updated_input["questions"] == payload["questions"]
    assert response.updated_input["answers"] == {
        "Which organism?": "Zebrafish", "How strict?": "Balanced",
    }
    assert ui._clarifications == response.updated_input["answers"]
    assert ui._user_answers == [
        {"question": "Which organism?", "answer": "Zebrafish"},
        {"question": "How strict?", "answer": "Balanced"},
    ]
    assert "Which organism?" in output.getvalue()
    assert "Balanced" in output.getvalue()
    assert options.can_use_tool == ui._can_use_tool
    assert options.permission_mode == "default"
    assert "AskUserQuestion" in options.tools
    assert "AskUserQuestion" not in options.allowed_tools


def test_decline_is_terminal_and_guard_denies_scientific_work(monkeypatch):
    ui, agent, options, _ = _ui()
    monkeypatch.setattr(Prompt, "ask", lambda *args, **kwargs: "3")
    response = _ask(ui, {
        "questions": [{
            "question": "Approve this design plan?",
            "options": [{"label": "Proceed"}, {"label": "Modify"}, {"label": "Decline"}],
        }],
    })

    assert isinstance(response, PermissionResultDeny)
    assert response.interrupt is True
    assert agent._result.metadata["user_declined_plan"] is True
    hook = options.hooks["PreToolUse"][0].hooks[0]
    denied = asyncio.run(hook(
        {"tool_name": "mcp__optimization__decima_optimize", "tool_input": {}},
        "tool-id", None,
    ))
    assert denied["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_eof_is_cancellation_not_plan_decline(monkeypatch):
    ui, agent, options, _ = _ui()

    def eof(*args, **kwargs):
        raise EOFError

    monkeypatch.setattr(Prompt, "ask", eof)
    response = _ask(ui, _question_payload())

    assert isinstance(response, PermissionResultDeny)
    assert response.interrupt is True
    assert agent._result.metadata["user_cancelled"] is True
    assert "user_declined_plan" not in agent._result.metadata


def test_startup_gate_blocks_science_until_four_answers(monkeypatch):
    ui, agent, options, _ = _ui()
    hook = options.hooks["PreToolUse"][0].hooks[0]
    call = {"tool_name": "Task", "tool_input": {"subagent_type": "biologist-agent"}}
    denied = asyncio.run(hook(call, "tool-id", None))
    assert denied["hookSpecificOutput"]["permissionDecision"] == "deny"
    agent._result.metadata["user_clarification_complete"] = True
    assert asyncio.run(hook(call, "tool-id", None)) == {}
    ml_call = {"tool_name": "Task", "tool_input": {"subagent_type": "ai-ml-scientist-agent"}}
    denied = asyncio.run(hook(ml_call, "tool-id", None))
    assert denied["hookSpecificOutput"]["permissionDecision"] == "deny"
    mammalian_call = {"tool_name": "mcp__mammalian__mammalian_optimize", "tool_input": {}}
    denied = asyncio.run(hook(mammalian_call, "tool-id", None))
    assert denied["hookSpecificOutput"]["permissionDecision"] == "deny"
    agent._result.metadata["user_approved_plan"] = True
    assert asyncio.run(hook(ml_call, "tool-id", None)) == {}
    assert asyncio.run(hook(mammalian_call, "tool-id", None)) == {}


def test_incidental_path_cli_does_not_override_sdk_bundle(monkeypatch):
    monkeypatch.delenv("AGENTICCRE_CLAUDE_BIN", raising=False)
    with patch("shutil.which", side_effect=AssertionError("PATH must not be searched")):
        assert _find_claude_cli() is None


def test_invalid_explicit_cli_override_fails_fast(monkeypatch):
    monkeypatch.setenv("AGENTICCRE_CLAUDE_BIN", "/nonexistent/claude")
    try:
        _find_claude_cli()
    except FileNotFoundError as exc:
        assert "AGENTICCRE_CLAUDE_BIN" in str(exc)
    else:
        raise AssertionError("Invalid explicit override was ignored")


def test_four_answers_unlock_startup_gate(monkeypatch):
    ui, agent, options, _ = _ui()
    monkeypatch.setattr(Prompt, "ask", lambda *args, **kwargs: "Zebrafish")
    payload = {"questions": [
        {"header": "Organism", "question": "Which organism?", "options": [{"label": "Zebrafish"}]},
        {"header": "Target", "question": "Which cell type and timepoint?", "options": [{"label": "Zebrafish"}]},
        {"header": "Experiment", "question": "Which downstream experiment?", "options": [{"label": "Zebrafish"}]},
        {"header": "Specificity", "question": "What specificity tolerance?", "options": [{"label": "Zebrafish"}]},
    ]}
    response = _ask(ui, payload)
    assert isinstance(response, PermissionResultAllow)
    assert agent._result.metadata["user_clarification_complete"] is True
    assert len(ui._user_answers) == 4


def test_partial_answers_survive_cancellation(monkeypatch):
    ui, agent, options, _ = _ui()
    calls = iter(["Human", EOFError()])

    def answer(*args, **kwargs):
        value = next(calls)
        if isinstance(value, Exception):
            raise value
        return value

    monkeypatch.setattr(Prompt, "ask", answer)
    response = _ask(ui, _question_payload())
    assert isinstance(response, PermissionResultDeny)
    assert agent._result.metadata["user_cancelled"] is True
    assert ui._user_answers == [{"question": "Which organism?", "answer": "Human"}]
    assert ui._clarifications == {"Which organism?": "Human"}


@pytest.mark.parametrize("force_color", [False, True])
def test_no_ui_rejects_interactive_combination_and_missing_goal(monkeypatch, force_color):
    from click import unstyle
    from typer.testing import CliRunner
    from agenticcre.cli.main import app

    if force_color:
        monkeypatch.setenv("FORCE_COLOR", "1")
    else:
        monkeypatch.delenv("FORCE_COLOR", raising=False)
    runner = CliRunner()
    mixed = runner.invoke(app, ["design", "goal", "--no-ui", "--interactive"], color=force_color)
    missing = runner.invoke(app, ["design", "--no-ui"], color=force_color)
    assert mixed.exit_code != 0
    assert "--no-ui is batch mode" in unstyle(mixed.output)
    assert missing.exit_code != 0
    assert "--no-ui requires a goal" in unstyle(missing.output)


def test_unrelated_questions_cannot_unlock_science(monkeypatch):
    ui, agent, options, _ = _ui()
    monkeypatch.setattr(Prompt, "ask", lambda *args, **kwargs: "Yes")
    payload = {"questions": [
        {"question": f"Preference {index}?", "options": [{"label": "Yes"}]}
        for index in range(4)
    ]}
    response = _ask(ui, payload)
    assert isinstance(response, PermissionResultAllow)
    assert "user_clarification_complete" not in agent._result.metadata


def test_two_option_plan_decline_is_terminal(monkeypatch):
    ui, agent, options, _ = _ui()
    monkeypatch.setattr(Prompt, "ask", lambda *args, **kwargs: "Decline")
    response = _ask(ui, {
        "questions": [{
            "question": "Approve the design plan?",
            "options": [{"label": "Proceed"}, {"label": "Decline"}],
        }],
    })
    assert isinstance(response, PermissionResultDeny)
    assert response.interrupt is True
    assert agent._result.metadata["user_declined_plan"] is True


def test_noninteractive_stream_has_no_approval_gate(monkeypatch):
    import agenticcre.agent as agent_module
    from claude_agent_sdk import AssistantMessage, ToolUseBlock

    ui = StreamingUI(interactive=False)
    question = AssistantMessage(
        content=[ToolUseBlock(id="ask", name="AskUserQuestion", input={})],
        model="test",
    )
    assert ui._should_handle_question(question)
    agent = agent_module.AgenticCREAgent(
        interactive=False, confirm_design_plan=False, clarify_at_start=False,
        verbose=False,
    )
    options = agent._build_options("batch goal")
    assert options.can_use_tool is None
    assert "Confirmation gate is **disabled**" in options.system_prompt
    assert "clarification gate is **disabled**" in options.system_prompt
