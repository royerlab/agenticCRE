"""The turn-completion invariant must be present in every delegating prompt.

Why this file exists. A scheduler job ended after
about one minute with ONE tool call. The orchestrator called the ``Agent``
tool once, the CLI launched the sub-agent in the background (the CLI build
in use treated an omitted
``run_in_background`` as background), and the tool result told the orchestrator
to "continue other work or respond to the user in the meantime". The
orchestrator ended its turn with the text "Biologist agent launched. Waiting
for it to complete before delegating to the ML scientist", the transport
closed, the sub-agent died, and ``agent.py:2315`` stamped the run
``status='completed', success=True``.

A previous fix FORBADE backgrounding a sub-agent. The behaviour rerouted: the
agent backgrounded a sleep-poll loop instead and stalled the same way. A ban
names one route; the invariant covers every route. So these tests assert the
MECHANISM of the rule, not one phrase:

- the prompt states that unfinished work is not resumed automatically and
  must be finished or explicitly failed before closing the current turn;
- it states the positive obligation to consume the result in the SAME turn;
- it names the stop-words the failing run actually emitted;
- the invariant survives when every tool-named line is stripped out, which is
  what distinguishes an invariant from a list of banned calls;
- the three reroutes (backgrounding, sleep-polling, ending on a promise) are
  stated TOGETHER as one failure, in one paragraph, not as three bans;
- the delegation mechanism (``run_in_background=false``) is named, together
  with the override of the tool's own "you will be notified" result text.

Each detector below is paired with a control that shows it can fail.
"""

from __future__ import annotations

import re

import pytest

from agenticcre.sdk import prompts as P
from agenticcre import sdk_agents as SA


# ---------------------------------------------------------------------------
# The prompts under test
# ---------------------------------------------------------------------------
#
# The orchestrator is the only role whose workflow delegates by design, but
# `allowed_tools` is not a deny gate: under bypassPermissions a role agent can
# call the Agent tool, background a Bash command, or hand-roll a poll loop. The
# invariant therefore has to reach every prompt that can start work it must
# finish.

def _orchestrator_sdk() -> str:
    return SA.get_orchestrator_prompt_for_sdk(organism="zebrafish")


def _orchestrator_legacy() -> str:
    return P.get_orchestrator_prompt(organism="zebrafish")


def _biologist() -> str:
    return SA.get_biologist_agent(organism="zebrafish").prompt


def _ml_scientist() -> str:
    return SA.get_ai_ml_scientist_agent(organism="zebrafish").prompt


def _comp_biologist() -> str:
    return SA.get_comp_biologist_agent(organism="zebrafish").prompt


DELEGATING_PROMPTS = {
    "orchestrator_sdk": _orchestrator_sdk,
    "orchestrator_legacy": _orchestrator_legacy,
    "biologist": _biologist,
    "ai_ml_scientist": _ml_scientist,
    "comp_biologist": _comp_biologist,
}


# ---------------------------------------------------------------------------
# Component detectors
# ---------------------------------------------------------------------------

RE_NO_REINVOKE = re.compile(r"\b(not|never)\b[^.\n]{0,40}\bre-?invoked\b", re.I)
RE_NO_NOTIFICATION = re.compile(
    r"\bno\b[^.\n]{0,40}\bnotification\b|\bnotification\b[^.\n]{0,40}\bnever\b", re.I
)
RE_FINISH_BEFORE_TURN_END = re.compile(
    r"\bfinish\b[^.]{0,140}\bbefore\b[^.]{0,50}\bturn\b", re.I
)
RE_SAME_TURN = re.compile(r"\bsame turn\b", re.I)
RE_CONSUME = re.compile(r"\b(consume[sd]?|finish(es|ed)?|collect(s|ed)?|result)\b", re.I)
# A clause that reaches mechanisms the prompt never lists by name. Without one,
# the text is an enumeration and the next invented waiting mechanism escapes it.
RE_UNIVERSAL = re.compile(
    r"\b(every|any)\b[^.\n]{0,60}\b(tool|mechanism|route|work|job|task|delegation)\b", re.I
)

# The three routes to the same failure. `promise` is the shape that has no tool
# name at all: the agent simply says it will come back to the work.
RE_BACKGROUND = re.compile(r"\bbackground(ing|ed|s)?\b", re.I)
RE_POLL = re.compile(r"\b(sleep|poll(ing)?)\b", re.I)
RE_PROMISE = re.compile(r"\bpromise\b|\blater\b", re.I)

RE_RUN_IN_BACKGROUND_FALSE = re.compile(r"run_in_background\s*[=:]\s*`?false`?", re.I)
# Within one sentence (no "." in between), so a line wrap does not hide it.
RE_DEFAULT_IS_BACKGROUND = re.compile(
    r"\b(default|omit(s|ted)?|unless you)\b[^.]{0,160}\bbackground\b", re.I | re.S
)
RE_OVERRIDE_TOOL_TEXT = re.compile(
    r"\bnotified\b", re.I
)
RE_OVERRIDE_VERB = re.compile(
    r"\boverrides?\b|\bdoes not apply\b|\bis wrong\b|\bno notification\b", re.I
)

# The literal endings the pilot emitted, plus the near neighbours a reworded
# stall produces. The prompt has to name them, otherwise the rule is
# aspirational and no reader can check their own closing sentence against it.
STOP_WORDS = (
    "waiting",
    "pausing",
    "i'll continue when",
    "once it completes",
    "launched",
)

# Verbatim final text of the observed stalled run.
PILOT_FINAL_TEXT = (
    "Biologist agent launched. Waiting for it to complete before delegating "
    "to the ML scientist (Step 3 depends on the biologist report)."
)

# A turn ending that reports finished work. The stop-word scanner must leave
# this one alone, otherwise it flags every ending and measures nothing.
GOOD_FINAL_TEXT = (
    "Read biologist_report.json (14 candidates), ml_prediction_report.json "
    "(4 starts x 1 objective) and interpretation_report.json "
    "(has_blocking_issues=False). Wrote master_report.md. Run complete."
)

TOOL_TOKENS = (
    "task",
    "agent",
    "run_in_background",
    "decima_optimize",
    "sbatch",
    "bash",
    "squeue",
    "sleep",
    "srun",
    "_wait",
)


def _sentences_with(text: str, pattern: re.Pattern) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+|\n", text) if pattern.search(s)]


def _strip_tool_lines(text: str) -> str:
    """Drop every line that names a tool, an argument or a shell command.

    What remains is the tool-agnostic part of the text. A list of banned calls
    disappears under this filter; an invariant survives it.
    """
    kept = []
    for line in text.splitlines():
        low = line.lower()
        if any(tok in low for tok in TOOL_TOKENS):
            continue
        kept.append(line)
    return "\n".join(kept)


def _paragraphs(text: str) -> list[str]:
    return [p for p in re.split(r"\n\s*\n", text) if p.strip()]


def _scan_stop_words(final_text: str, declared: tuple[str, ...]) -> list[str]:
    low = final_text.lower()
    return [w for w in declared if w in low]


# ---------------------------------------------------------------------------
# Central test: every delegating prompt carries the invariant
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name", sorted(DELEGATING_PROMPTS))
def test_prompt_states_no_reinvocation(name):
    text = DELEGATING_PROMPTS[name]()
    assert RE_NO_REINVOKE.search(text), (
        f"{name}: prompt never says unfinished work is not re-invoked automatically"
    )
    assert RE_NO_NOTIFICATION.search(text), (
        f"{name}: prompt never says there is no completion notification"
    )
    assert RE_FINISH_BEFORE_TURN_END.search(text), (
        f"{name}: prompt never requires finishing work before closing the turn"
    )


@pytest.mark.parametrize("name", sorted(DELEGATING_PROMPTS))
def test_prompt_states_same_turn_consumption(name):
    text = DELEGATING_PROMPTS[name]()
    hits = _sentences_with(text, RE_SAME_TURN)
    assert hits, f"{name}: prompt never uses the words 'same turn'"
    assert any(RE_CONSUME.search(s) for s in hits), (
        f"{name}: 'same turn' appears but never with the obligation to consume "
        f"the result; sentences were {hits!r}"
    )


@pytest.mark.parametrize("name", sorted(DELEGATING_PROMPTS))
def test_prompt_names_the_stop_words(name):
    text = DELEGATING_PROMPTS[name]().lower()
    missing = [w for w in STOP_WORDS if w not in text]
    assert not missing, f"{name}: prompt does not name these stall endings: {missing}"


@pytest.mark.parametrize("name", sorted(DELEGATING_PROMPTS))
def test_prompt_quotes_the_observed_failure(name):
    """The rule has to carry the sentence the failing run actually emitted."""
    text = re.sub(r"\s+", " ", DELEGATING_PROMPTS[name]()).lower()
    assert "biologist agent launched. waiting for it to complete" in text, (
        f"{name}: prompt does not quote the pilot's stall ending, so a reader "
        f"cannot match their own closing sentence against a real example"
    )


# ---------------------------------------------------------------------------
# Mechanism: an invariant, not a list of banned calls
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name", sorted(DELEGATING_PROMPTS))
def test_invariant_survives_stripping_every_tool_named_line(name):
    """Strip every line naming a tool. The rule must still be stated.

    This is the test a reworded ban list fails. "Do NOT call the Agent tool in
    the background" and "do NOT sleep-poll" both vanish here; the obligation
    to finish work before closing the current turn survives. The invariant
    must apply to both headless execution and interactive follow-ups.
    """
    agnostic = _strip_tool_lines(DELEGATING_PROMPTS[name]())
    assert RE_NO_REINVOKE.search(agnostic), (
        f"{name}: the no-re-invocation statement is only carried by "
        f"tool-specific lines"
    )
    assert RE_FINISH_BEFORE_TURN_END.search(agnostic), (
        f"{name}: the finish-before-turn-end obligation is only carried by tool-specific lines"
    )
    assert RE_SAME_TURN.search(agnostic), (
        f"{name}: the same-turn obligation is only carried by tool-specific lines"
    )


@pytest.mark.parametrize("name", sorted(DELEGATING_PROMPTS))
def test_invariant_reaches_mechanisms_it_does_not_list(name):
    text = DELEGATING_PROMPTS[name]()
    assert RE_UNIVERSAL.search(text), (
        f"{name}: the rule is enumerated over named tools only; nothing in it "
        f"covers a waiting mechanism the agent invents"
    )


@pytest.mark.parametrize("name", sorted(DELEGATING_PROMPTS))
def test_three_reroutes_are_one_failure_in_one_paragraph(name):
    """Backgrounding, sleep-polling and ending on a promise, stated together.

    Three separate bans in three places invite the agent to satisfy each one and
    invent a fourth route. One paragraph that names all three as the same
    failure does not.
    """
    paras = _paragraphs(DELEGATING_PROMPTS[name]())
    joint = [
        p for p in paras
        if RE_BACKGROUND.search(p) and RE_POLL.search(p) and RE_PROMISE.search(p)
    ]
    assert joint, (
        f"{name}: no single paragraph names backgrounding, sleep-polling and "
        f"ending on a promise together"
    )


# ---------------------------------------------------------------------------
# Mechanism: the delegation argument, and the override of the tool's own text
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name", sorted(DELEGATING_PROMPTS))
def test_prompt_names_the_synchronous_delegation_argument(name):
    text = DELEGATING_PROMPTS[name]()
    assert RE_RUN_IN_BACKGROUND_FALSE.search(text), (
        f"{name}: prompt never names run_in_background=false, the only in-turn "
        f"form of the delegation tool"
    )
    assert RE_DEFAULT_IS_BACKGROUND.search(text), (
        f"{name}: prompt never says the delegation tool backgrounds by default, "
        f"so passing the argument looks optional"
    )


@pytest.mark.parametrize("name", sorted(DELEGATING_PROMPTS))
def test_prompt_overrides_the_tool_result_text(name):
    """The agent was obeying the tool, not ignoring the prompt.

    The async launch result says "you will be notified automatically when it
    completes ... continue other work or respond to the user in the meantime".
    A prompt that stays silent about it loses to a live, in-context
    instruction.
    """
    text = DELEGATING_PROMPTS[name]()
    assert RE_OVERRIDE_TOOL_TEXT.search(text), (
        f"{name}: prompt never mentions the tool's 'you will be notified' claim"
    )
    assert RE_OVERRIDE_VERB.search(text), (
        f"{name}: prompt mentions the notification claim but never overrides it"
    )


@pytest.mark.parametrize("name", sorted(DELEGATING_PROMPTS))
def test_prompt_gives_a_fallback_when_the_call_still_returns_async(name):
    """``run_in_background`` can be absent from the schema (CLI gate S8()).

    When it is, the argument-level fix cannot fire, so the prompt has to say
    what to do with an asynchronous launch it did not ask for.
    """
    text = re.sub(r"\s+", " ", DELEGATING_PROMPTS[name]()).lower()
    assert "async_launched" in text or "asynchronous launch" in text, (
        f"{name}: prompt never describes the asynchronous-launch result, so the "
        f"agent cannot recognise the case where the argument did not take"
    )


# ---------------------------------------------------------------------------
# The stop-word list is usable: it catches the real ending and spares a good one
# ---------------------------------------------------------------------------

def test_stop_words_catch_the_pilot_ending():
    hits = _scan_stop_words(PILOT_FINAL_TEXT, STOP_WORDS)
    assert len(hits) >= 2, f"declared stop-words missed the real stall: {hits}"


def test_stop_words_spare_a_finished_turn():
    hits = _scan_stop_words(GOOD_FINAL_TEXT, STOP_WORDS)
    assert hits == [], f"stop-words flag a finished turn as a stall: {hits}"


# ---------------------------------------------------------------------------
# The invariant must not live inside a section another lever can delete
# ---------------------------------------------------------------------------

def test_invariant_survives_the_ledidi_optimizer_lever(monkeypatch):
    """``apply_optimizer_to_ml_prompt`` replaces the ai-ml-scientist's Step 2.

    The existing ISM fire-and-forget rule sits inside that span and disappears
    under a Ledidi run. The general invariant must not.
    """
    monkeypatch.setenv(P.DEFAULT_OPTIMIZER_ENV, "ledidi")
    text = SA.get_ai_ml_scientist_agent(organism="zebrafish").prompt
    # Control: the lever really fired, so the survival below means something.
    # The Step 2 span, and with it the ISM fire-and-forget mandate, is gone.
    assert "Ledidi design runs" in text
    assert "never fire-and-forget ISM" not in text

    assert RE_NO_REINVOKE.search(text)
    assert RE_FINISH_BEFORE_TURN_END.search(text)
    assert RE_SAME_TURN.search(text)
    assert RE_RUN_IN_BACKGROUND_FALSE.search(text)


# ---------------------------------------------------------------------------
# Regression: the headless rules already in place are not weakened
# ---------------------------------------------------------------------------

HEADLESS_RULES_ONCE = (
    # commit-never-defer (PR #210)
    "COMMIT, and record your reasoning",
    # the prose-bypass line (the sentinel fires on the tool call, not on prose)
    "a question asked as prose is not answered at all",
    # The sub-agent holds no question tool, so an ambiguous label goes back
    # to the orchestrator (issue #737). It used to be told to load
    # AskUserQuestion with ToolSearch, which it also does not hold.
    "hand that one choice back to the orchestrator ONCE",
)


@pytest.mark.parametrize("rule", HEADLESS_RULES_ONCE)
def test_ml_scientist_keeps_each_headless_rule_exactly_once(rule):
    text = re.sub(r"\s+", " ", _ml_scientist()).lower()
    needle = re.sub(r"\s+", " ", rule).lower()
    assert text.count(needle) == 1, (
        f"headless rule {rule!r} appears {text.count(needle)} times in the "
        f"ai-ml-scientist prompt; it must appear exactly once"
    )


def test_ml_scientist_keeps_the_ism_wait_mandate():
    """The ISM instance of the invariant stays where it is, under ISM routing."""
    text = re.sub(r"\s+", " ", _ml_scientist())
    assert "decima_optimize_seeds_wait(run_id)" in text
    assert "never fire-and-forget ISM" in text
