"""The plan-approval gate reads structure, never the option wording.

Every label set below was written by the model in a live interactive run and
is quoted from issue #734. Two of the five opened the old gate. The gate now
reads the pinned header and the position of the chosen option, so all five
behave the same way.
"""

import asyncio
import io
import json

import pytest

from claude_agent_sdk import PermissionResultAllow, PermissionResultDeny
from rich.prompt import Prompt

from agenticcre.agent import AgenticCREAgent
from agenticcre.cli.stream import StreamingUI
from agenticcre.cli.theme import make_console
from agenticcre.sdk.prompts import DESIGN_PLAN_CONFIRMATION

GOAL = "Design a 500 bp synthetic enhancer for zebrafish notochord"
OPTIMIZER_CALL = {"tool_name": "mcp__optimization__decima_optimize", "tool_input": {}}

#: label sets measured in three live runs (issue #734)
MEASURED_LABELS = {
    "run1": ["Proceed", "Modify", "Decline"],
    "run2": ["Proceed with this plan (Recommended)", "Modify a parameter", "Decline"],
    "run3a": ["Proceed as shown (Recommended)", "Modify parameters", "Decline / stop"],
    "run3b": ["Yes, I approve the design plan", "No, do not execute"],
    "run3c": ["Proceed", "Modify", "Decline"],
}


def _armed_ui():
    """Build a UI and an agent that stand at the step before optimization."""
    console = make_console(file=io.StringIO(), force_terminal=False, width=120)
    ui = StreamingUI(console=console, interactive=True)
    agent = AgenticCREAgent(interactive=True, can_use_tool=ui._can_use_tool,
                            enable_sdk_hooks=False, verbose=False)
    ui._agent = agent
    options = agent._build_options(GOAL)
    ui._allowed_tools = options.allowed_tools
    agent._result.metadata["user_clarification_complete"] = True
    hook = options.hooks["PreToolUse"][0].hooks[0]
    return ui, agent, hook


def _plan_payload(labels, header="Design plan",
                  question="Here is the design plan. How do you want to continue?"):
    return {"questions": [{
        "header": header,
        "question": question,
        "options": [{"label": label} for label in labels],
    }]}


def _ask(ui, payload, reply):
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(Prompt, "ask", lambda *args, **kwargs: reply)
        return asyncio.run(ui._can_use_tool("AskUserQuestion", payload, None))


def _optimizer_denied(hook):
    decision = asyncio.run(hook(OPTIMIZER_CALL, "tool-id", None))
    return decision != {}


@pytest.mark.parametrize("run", sorted(MEASURED_LABELS))
def test_measured_label_sets_proceed_on_the_first_option(run):
    ui, agent, hook = _armed_ui()

    response = _ask(ui, _plan_payload(MEASURED_LABELS[run]), "1")

    assert isinstance(response, PermissionResultAllow)
    assert agent._result.metadata["user_approved_plan"] is True
    assert agent._result.metadata.get("user_declined_plan") is None
    assert _optimizer_denied(hook) is False
    agent._finalize_task_outcome(GOAL)
    assert agent._result.status == "incomplete"


@pytest.mark.parametrize("run", sorted(MEASURED_LABELS))
def test_measured_label_sets_decline_on_the_last_option(run):
    ui, agent, hook = _armed_ui()
    labels = MEASURED_LABELS[run]

    response = _ask(ui, _plan_payload(labels), str(len(labels)))

    assert isinstance(response, PermissionResultDeny)
    assert response.interrupt is True
    assert agent._result.metadata["user_declined_plan"] is True
    assert "user_approved_plan" not in agent._result.metadata
    assert _optimizer_denied(hook) is True
    agent._finalize_task_outcome(GOAL)
    assert agent._result.status == "declined"
    assert agent._result.success is False


@pytest.mark.parametrize("run", ["run1", "run2", "run3a"])
def test_middle_option_modifies_and_leaves_the_gate_shut(run):
    ui, agent, hook = _armed_ui()

    response = _ask(ui, _plan_payload(MEASURED_LABELS[run]), "2")

    assert isinstance(response, PermissionResultAllow)
    assert "user_approved_plan" not in agent._result.metadata
    assert agent._result.metadata.get("user_declined_plan") is None
    assert _optimizer_denied(hook) is True
    assert agent._result.metadata["plan_gate_log"][-1]["decision"] == "modify"


def test_two_option_form_declines_on_the_second_option():
    ui, agent, hook = _armed_ui()

    response = _ask(ui, _plan_payload(["Yes, I approve the design plan",
                                       "No, do not execute"]), "2")

    assert isinstance(response, PermissionResultDeny)
    assert agent._result.metadata["user_declined_plan"] is True
    assert agent._result.metadata["plan_gate_log"][-1]["decision"] == "decline"


def test_label_text_answer_resolves_to_the_same_position():
    ui, agent, _ = _armed_ui()

    _ask(ui, _plan_payload(MEASURED_LABELS["run3a"]), "proceed as shown (recommended)")

    record = agent._result.metadata["plan_gate_log"][-1]
    assert record["decision"] == "proceed"
    assert record["signal"] == "header"
    assert record["labels"] == MEASURED_LABELS["run3a"]


def test_unclassified_question_keeps_the_gate_shut_and_is_logged():
    ui, agent, hook = _armed_ui()
    payload = {"questions": [{
        "header": "Candidates",
        "question": "Which candidate do you want?",
        "options": [{"label": "cand_01"}, {"label": "cand_02"}, {"label": "cand_03"}],
    }]}

    response = _ask(ui, payload, "1")

    assert isinstance(response, PermissionResultAllow)
    assert "user_approved_plan" not in agent._result.metadata
    assert agent._result.metadata.get("user_declined_plan") is None
    assert _optimizer_denied(hook) is True
    assert agent._result.metadata["plan_gate_log"] == [{
        "decision": "unclassified",
        "header": "Candidates",
        "question": "Which candidate do you want?",
        "labels": ["cand_01", "cand_02", "cand_03"],
    }]
    agent._finalize_task_outcome(GOAL)
    assert agent._result.status == "incomplete"


def test_question_before_the_plan_step_is_not_logged_as_a_miss():
    ui, agent, _ = _armed_ui()
    del agent._result.metadata["user_clarification_complete"]
    payload = {"questions": [{
        "header": "Organism",
        "question": "Which organism?",
        "options": [{"label": "Zebrafish"}, {"label": "Human"}],
    }]}

    _ask(ui, payload, "1")

    assert "plan_gate_log" not in agent._result.metadata


def test_plan_gate_log_reaches_the_session_directory(tmp_path):
    ui, agent, _ = _armed_ui()
    agent._hooks.session_dir = tmp_path

    _ask(ui, _plan_payload(MEASURED_LABELS["run2"]), "1")

    lines = (tmp_path / "plan_gate.jsonl").read_text().splitlines()
    assert [json.loads(line)["decision"] for line in lines] == ["proceed"]
    assert json.loads(lines[0])["labels"] == MEASURED_LABELS["run2"]


def test_answer_outside_the_option_list_reprompts():
    ui, agent, _ = _armed_ui()
    replies = iter(["sure, go ahead", "1"])
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(Prompt, "ask", lambda *args, **kwargs: next(replies))
        response = asyncio.run(ui._can_use_tool(
            "AskUserQuestion", _plan_payload(MEASURED_LABELS["run1"]), None))

    assert isinstance(response, PermissionResultAllow)
    assert agent._result.metadata["user_approved_plan"] is True
    assert "Choose one of the 3 options" in ui.console.file.getvalue()


def test_prompt_pins_the_header_the_gate_reads():
    from agenticcre.cli.stream import PLAN_QUESTION_MARKER

    assert PLAN_QUESTION_MARKER == "design plan"
    assert "Set the `header` of that\n   question to `Design plan`" in DESIGN_PLAN_CONFIRMATION
    assert PLAN_QUESTION_MARKER in DESIGN_PLAN_CONFIRMATION.casefold()


@pytest.mark.parametrize("run", ["run2", "run3a", "run3b"])
def test_header_is_what_rescues_the_reworded_label_sets(run):
    """Without the pinned marker these three label sets stay unclassified."""
    ui, agent, hook = _armed_ui()
    payload = _plan_payload(MEASURED_LABELS[run], header="Next step",
                            question="How do you want to continue?")

    response = _ask(ui, payload, "1")

    assert isinstance(response, PermissionResultAllow)
    assert "user_approved_plan" not in agent._result.metadata
    assert _optimizer_denied(hook) is True
    assert agent._result.metadata["plan_gate_log"][-1]["decision"] == "unclassified"


def test_question_text_marker_alone_never_approves():
    """A question that only names the plan in its text cannot open the gate."""
    ui, agent, hook = _armed_ui()
    payload = {"questions": [{
        "header": "Parameters",
        "question": "Which parameter of the design plan should I change?",
        "options": [{"label": "Length"}, {"label": "Objective"}, {"label": "Optimizer"}],
    }]}

    response = _ask(ui, payload, "1")

    assert isinstance(response, PermissionResultAllow)
    assert "user_approved_plan" not in agent._result.metadata
    assert _optimizer_denied(hook) is True
    record = agent._result.metadata["plan_gate_log"][-1]
    assert record["decision"] == "text-only"
    assert record["signal"] == "question"
    assert record["labels"] == ["Length", "Objective", "Optimizer"]


def test_question_text_marker_alone_never_declines():
    """The same question's last option cannot stop the run either."""
    ui, agent, _ = _armed_ui()
    payload = {"questions": [{
        "header": "Parameters",
        "question": "Which parameter of the design plan should I change?",
        "options": [{"label": "Length"}, {"label": "Objective"}, {"label": "Optimizer"}],
    }]}

    response = _ask(ui, payload, "3")

    assert isinstance(response, PermissionResultAllow)
    assert "user_declined_plan" not in agent._result.metadata


def test_duplicate_labels_fire_no_signal():
    """Position cannot be read from a label that sits in two positions."""
    ui, agent, hook = _armed_ui()

    response = _ask(ui, _plan_payload(["Decline", "Modify", "Decline"]), "3")

    assert isinstance(response, PermissionResultAllow)
    assert "user_approved_plan" not in agent._result.metadata
    assert "user_declined_plan" not in agent._result.metadata
    assert _optimizer_denied(hook) is True
    assert agent._result.metadata["plan_gate_log"][-1]["decision"] == "unclassified"


def test_free_text_answer_to_a_plan_mention_is_kept():
    """A text-only match keeps the free-text prompt and stays in the record."""
    ui, agent, _ = _armed_ui()
    payload = {"questions": [{
        "header": "Parameters",
        "question": "What should I change in the design plan?",
        "options": [{"label": "Length"}, {"label": "Objective"}],
    }]}
    replies = iter(["make it 700 bp"])
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(Prompt, "ask", lambda *args, **kwargs: next(replies))
        asyncio.run(ui._can_use_tool("AskUserQuestion", payload, None))

    assert ui._clarifications["What should I change in the design plan?"] == "make it 700 bp"


def test_approving_signals_are_the_two_the_model_cannot_reword():
    from agenticcre.cli.stream import PLAN_APPROVAL_SIGNALS

    assert PLAN_APPROVAL_SIGNALS == ("header", "labels")
