"""A sub-agent prompt may only tell the agent to call a tool the agent holds.

Issue #737. The `ai-ml-scientist` prompt carried a mandatory clarification
gate: on low Census coverage, a stage skew or a single low-count match the
agent "MUST call `AskUserQuestion` next". The `biologist` prompt named the
tool too. Neither agent held `AskUserQuestion`, and neither held `ToolSearch`,
which the same gate told them to load it with.

A tool name an agent does not hold is absent with no error and no log line,
so the only path left is the one the prompt forbids: write the question as
prose. The headless sentinel of PR #206 fires on the tool call, so a prose
question walks past it with an uncommitted target.

This test reads each agent definition that `get_all_agents()` returns, scans
its prompt for call-shaped mentions of the built-in tools listed below, and
requires the agent to hold every tool it is told to call.
"""

import re

import pytest

from agenticcre.sdk import prompts as P
from agenticcre.sdk_agents import get_all_agents


# The built-in (non-MCP) tools these prompts name. Written as a literal here
# on purpose: the test must not read its own expectation from the source it
# checks, or an edit to the source would move the expectation with it.
BUILTIN_TOOLS = ["AskUserQuestion", "ToolSearch", "Task"]

# What counts as "the prompt instructs the agent to call it". Each entry is a
# literal verb that takes a tool as its object, in the forms the prompts use.
CALL_VERBS = [
    "call", "calls", "called", "calling",
    "use", "uses", "using",
    "load", "loads", "loading",
    "fire", "fires", "firing",
    "retry", "retries", "retrying",
    "invoke", "invokes", "invoking",
    "via",
]

# A clause that cancels the instruction. The prompts forbid some calls on
# purpose, and a prohibition is safe in a kit that lacks the tool.
NEGATIONS = ["do not", "don't", "never", "no longer", "cannot", "without",
             "hold no", "holds no", "not in", "instead of"]

# A prompt that still carries this token reached an agent unrendered.
CLARIFY_TOKEN = "<<CLARIFY_ROUTE>>"


def _call_shaped_mentions(prompt: str, tool: str) -> list[str]:
    """Return every call-shaped mention of ``tool`` in ``prompt``."""
    verbs = "|".join(CALL_VERBS)
    # The verb is matched without regard to case. The tool name is matched
    # with it: these names are CamelCase identifiers, and "Task" lowercased
    # is an ordinary English word that these prompts use often.
    pattern = re.compile(
        # "call `Tool`", "use the Tool tool", "load Tool", "via `Tool`"
        rf"(?i:{verbs})\s+(?:(?i:the)\s+)?`*{tool}`*\b"
        # or a call expression: "Tool(query=...)"
        rf"|`*{tool}`*\s*\("
    )
    hits = []
    for m in pattern.finditer(prompt):
        before = prompt[max(0, m.start() - 40):m.start()].lower()
        if any(neg in before for neg in NEGATIONS):
            continue
        start = max(0, m.start() - 70)
        hits.append(" ".join(prompt[start:m.end() + 40].split()))
    return hits


@pytest.fixture
def restore_organism_context():
    """Undo the in-place grounding-block swap this module performs."""
    saved = {org: P.ORGANISM_CONTEXT[org]["context"] for org in ("human", "mouse")}
    yield
    for org, text in saved.items():
        P.ORGANISM_CONTEXT[org]["context"] = text


@pytest.mark.parametrize("organism", ["zebrafish", "human", "mouse"])
@pytest.mark.parametrize("interactive", [True, False])
def test_subagent_is_never_told_to_call_a_tool_it_does_not_hold(
    organism, interactive, restore_organism_context, monkeypatch
):
    monkeypatch.delenv("AGENTICCRE_CELLTYPE_RESOLUTION", raising=False)
    P.apply_celltype_resolution_mode(interactive=interactive)

    failures = []
    for name, agent in get_all_agents(organism=organism).items():
        held = set(agent.tools or [])
        for tool in BUILTIN_TOOLS:
            if tool in held:
                continue
            for hit in _call_shaped_mentions(agent.prompt or "", tool):
                failures.append(f"{name} (organism={organism}): {tool!r} -> ...{hit}...")

    assert not failures, (
        "A prompt tells a sub-agent to call a built-in tool that is not in its "
        "tools list:\n  " + "\n  ".join(failures)
    )


@pytest.mark.parametrize("organism", ["zebrafish", "human", "mouse"])
def test_no_unrendered_clarify_token_reaches_a_subagent(organism):
    for name, agent in get_all_agents(organism=organism).items():
        assert CLARIFY_TOKEN not in (agent.prompt or ""), (
            f"{name} ({organism}) carries an unrendered {CLARIFY_TOKEN}"
        )


def test_the_orchestrator_still_asks_and_the_subagents_hand_back():
    """The two routes must differ, and each must match its own kit."""
    orchestrator = P.get_orchestrator_prompt(organism="human")
    assert "AskUserQuestion" in orchestrator
    assert 'ToolSearch(query="select:AskUserQuestion", max_results=1)' in orchestrator
    assert CLARIFY_TOKEN not in orchestrator

    biologist = get_all_agents(organism="human")["biologist-agent"].prompt
    assert "hand the ambiguity back to the orchestrator" in biologist


def test_the_orchestrator_prompt_receives_the_hand_back():
    """A hand-back needs a reader. Both orchestrator builders carry one."""
    from agenticcre.sdk_agents import get_orchestrator_prompt_for_sdk

    for prompt in (
        P.get_orchestrator_prompt(organism="human"),
        get_orchestrator_prompt_for_sdk(organism="human"),
    ):
        assert "A sub-agent hands back an ambiguous label" in prompt
        assert "Read those four items before you accept the report." in prompt


def test_the_census_gate_keeps_its_conditions_and_its_labels():
    """Only the uncallable instruction goes. The biology stays."""
    biologist = get_all_agents(organism="human")["biologist-agent"].prompt
    for literal in [
        "coverage_summary.matched_fraction < 0.05",
        "n_distinct_celltypes_matched == 1",
        "n_cells < 5000",
        '"cardiac muscle cell"',
        '"type B pancreatic cell"',
        "predominant_stage_overall",
    ]:
        assert literal in biologist, f"missing from the gate: {literal!r}"
