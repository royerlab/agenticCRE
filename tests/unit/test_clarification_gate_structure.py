"""The start-of-run gate reads one topic per question, from the header first.

Issue #753. A live interactive run on 2026-12-18 answered all four questions and
still called no scientific tool: the gate never cleared, and the same deny reason
printed 154 times. The four questions below are the ones that run asked, quoted
from that run.
"""

import asyncio
import io

import pytest

from claude_agent_sdk import PermissionResultAllow
from rich.prompt import Prompt

from agenticcre.agent import AgenticCREAgent
from agenticcre.cli.stream import (STARTUP_TOPIC_MARKERS, STARTUP_TOPICS_REQUIRED,
                                   StreamingUI)
from agenticcre.cli.theme import make_console
from agenticcre.sdk.prompts import CLARIFICATION_QUESTIONS

GOAL = "Design a 500 bp synthetic enhancer for zebrafish notochord"

#: the four questions of the run of 2026-12-18, headers and text as asked
MEASURED_BATCH = [
    {"header": "Organism",
     "question": "Which organism should this enhancer be designed for?",
     "options": [{"label": "zebrafish"}, {"label": "human"}, {"label": "mouse"}]},
    {"header": "Timepoint",
     "question": ("Which developmental timepoint should the notochord enhancer be "
                  "active at? (Notochord is present across many stages; the configured "
                  "checkpoint has 10 timepoints 10hpf-10dpf and the presence of "
                  "notochord heads varies by stage.)"),
     "options": [{"label": "16hpf (default)"}, {"label": "24hpf"}, {"label": "19hpf"}]},
    {"header": "Experiment",
     "question": ("Which downstream experiment will this be used in? This sets the "
                  "objective function and specificity criterion."),
     "options": [{"label": "transgenic reporter (Tol2 / pIGLET)"}, {"label": "MPRA"}]},
    {"header": "Specificity",
     "question": "How strict should the off-target tolerance be?",
     "options": [{"label": "strict (< 25%)"}, {"label": "balanced (< 50%)"}]},
]

SCIENTIFIC_CALL = {"tool_name": "mcp__prediction__decima_filter_tasks", "tool_input": {}}


def _ui():
    console = make_console(file=io.StringIO(), force_terminal=False, width=120)
    ui = StreamingUI(console=console, interactive=True)
    agent = AgenticCREAgent(interactive=True, can_use_tool=ui._can_use_tool,
                            enable_sdk_hooks=False, verbose=False)
    ui._agent = agent
    options = agent._build_options(GOAL)
    ui._allowed_tools = options.allowed_tools
    return ui, agent, options.hooks["PreToolUse"][0].hooks[0]


def _ask(ui, payload, reply="1"):
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(Prompt, "ask", lambda *args, **kwargs: reply)
        return asyncio.run(ui._can_use_tool("AskUserQuestion", payload, None))


def _denied(hook, call=SCIENTIFIC_CALL):
    decision = asyncio.run(hook(call, "tool-id", None))
    return decision != {}


def _reason(hook, call=SCIENTIFIC_CALL):
    decision = asyncio.run(hook(call, "tool-id", None))
    return decision["hookSpecificOutput"]["permissionDecisionReason"]


def test_the_measured_batch_clears_the_gate():
    """This exact batch left the gate shut and the run called no tool."""
    ui, agent, hook = _ui()
    assert _denied(hook) is True

    response = _ask(ui, {"questions": MEASURED_BATCH})

    assert isinstance(response, PermissionResultAllow)
    assert agent._result.metadata["user_clarification_complete"] is True
    assert _denied(hook) is False


def test_the_measured_batch_yields_the_four_topics():
    assert StreamingUI._startup_topics(MEASURED_BATCH) == STARTUP_TOPICS_REQUIRED


def test_one_question_claims_one_topic():
    """The experiment question names specificity too; it must not claim both."""
    experiment = [MEASURED_BATCH[2]]

    assert StreamingUI._startup_topics(experiment) == {"experiment"}


def test_a_timepoint_header_alone_claims_the_target_topic():
    """The old rule wanted a target word in the same string and found none."""
    assert StreamingUI._startup_topics([MEASURED_BATCH[1]]) == {"target_timepoint"}


def test_a_header_that_names_nothing_falls_back_to_the_question():
    batch = [dict(item) for item in MEASURED_BATCH]
    batch[1] = dict(batch[1], header="Step 2")

    assert StreamingUI._startup_topics(batch) == STARTUP_TOPICS_REQUIRED


def test_three_questions_never_clear_the_gate():
    ui, agent, hook = _ui()

    _ask(ui, {"questions": MEASURED_BATCH[:3]})

    assert "user_clarification_complete" not in agent._result.metadata
    assert _denied(hook) is True


def test_a_missed_topic_is_named_in_the_denial():
    ui, agent, hook = _ui()
    batch = [dict(item) for item in MEASURED_BATCH]
    batch[3] = {"header": "Budget", "question": "How many runs may I spend?",
                "options": [{"label": "one"}, {"label": "two"}]}

    _ask(ui, {"questions": batch})

    assert agent._result.metadata["clarification_topics_seen"] == [
        "experiment", "organism", "target_timepoint"]
    reason = _reason(hook)
    assert "Specificity" in reason
    assert "Organism" in reason


def test_the_denial_before_any_question_asks_for_the_batch():
    _, _, hook = _ui()

    assert "four start-of-run clarification questions" in _reason(hook)


def test_askuserquestion_is_never_denied_by_this_gate():
    _, _, hook = _ui()

    assert _denied(hook, {"tool_name": "AskUserQuestion", "tool_input": {}}) is False


#: the header the orchestrator prompt tells the model to write, per topic
PINNED_HEADERS = {
    "organism": "Organism",
    "target_timepoint": "Target timepoint",
    "experiment": "Experiment",
    "specificity": "Specificity",
}


#: every marker the gate reads, stated here so adding one fails a test
EXPECTED_MARKERS = {
    "organism": ("organism", "species"),
    "target_timepoint": ("target timepoint", "timepoint", "time point",
                         "celltype", "cell type", "stage"),
    "experiment": ("experiment", "assay", "readout"),
    "specificity": ("specificity", "tolerance"),
}


def test_the_markers_are_the_ones_stated_here():
    """A bare "target" was added once and every test stayed green (#754 review)."""
    assert STARTUP_TOPIC_MARKERS == EXPECTED_MARKERS


def test_the_prompt_pins_the_header_of_every_topic():
    for topic, header in PINNED_HEADERS.items():
        assert f"`{header}`" in CLARIFICATION_QUESTIONS, topic
        assert header.casefold() in STARTUP_TOPIC_MARKERS[topic], topic


@pytest.mark.parametrize("header,question", [
    ("Target gene", "Which gene should the enhancer be anchored to?"),
    ("Insertion site", "Which safe-harbor target site should I use?"),
])
def test_a_question_about_a_target_does_not_claim_the_timepoint(header, question):
    """A batch that never asked the timepoint must not open the gate."""
    batch = [dict(item) for item in MEASURED_BATCH]
    batch[1] = {"header": header, "question": question,
                "options": [{"label": "a"}, {"label": "b"}]}

    topics = StreamingUI._startup_topics(batch)

    assert "target_timepoint" not in topics
    assert topics != STARTUP_TOPICS_REQUIRED


def test_the_imposter_batch_leaves_every_tool_denied():
    ui, agent, hook = _ui()
    batch = [dict(item) for item in MEASURED_BATCH]
    batch[1] = {"header": "Target gene", "question": "Which gene?",
                "options": [{"label": "shha"}, {"label": "tbxta"}]}

    _ask(ui, {"questions": batch})

    assert "user_clarification_complete" not in agent._result.metadata
    assert _denied(hook) is True


@pytest.mark.parametrize("order", [(0, 1, 2, 3), (3, 0, 1, 2), (3, 2, 1, 0)])
def test_the_gate_does_not_depend_on_the_order_of_the_batch(order):
    """The prompt calls question 4 "the off-target tolerance", which holds "target"."""
    batch = [
        {"header": "Organism", "question": "Which organism?", "options": [{"label": "a"}]},
        {"header": "Target timepoint", "question": "Which celltype and when?",
         "options": [{"label": "a"}]},
        {"header": "Experiment", "question": "Which downstream experiment?",
         "options": [{"label": "a"}]},
        {"header": "Off-target tolerance", "question": "How strict?",
         "options": [{"label": "a"}]},
    ]

    assert StreamingUI._startup_topics([batch[i] for i in order]) == STARTUP_TOPICS_REQUIRED


def test_the_dry_run_fixture_headers_clear_the_gate():
    """scripts/validation/cassette_agent_dry_run.py prescribes these headers."""
    batch = [{"header": header, "question": "?", "options": [{"label": "a"}]}
             for header in ("Organism", "Target timepoint", "Experiment", "Specificity")]

    assert StreamingUI._startup_topics(batch) == STARTUP_TOPICS_REQUIRED


def test_the_denial_names_the_pinned_header_not_the_internal_key():
    ui, agent, hook = _ui()
    batch = [dict(item) for item in MEASURED_BATCH]
    batch[1] = {"header": "Budget", "question": "How many runs may I spend?",
                "options": [{"label": "one"}, {"label": "two"}]}

    _ask(ui, {"questions": batch})
    reason = _reason(hook)

    assert "Target timepoint" in reason
    assert "target_timepoint" not in reason


def test_a_batch_of_the_pinned_headers_clears_the_gate():
    batch = [{"header": header, "question": "?", "options": [{"label": "a"}]}
             for header in PINNED_HEADERS.values()]

    assert StreamingUI._startup_topics(batch) == STARTUP_TOPICS_REQUIRED


def test_the_required_topics_are_the_four_the_design_names():
    assert STARTUP_TOPICS_REQUIRED == {
        "organism", "target_timepoint", "experiment", "specificity"}
