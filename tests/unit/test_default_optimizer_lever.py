"""The optimizer default must be settable, and must fail loud on a typo.

A Phase D pilot ran ISM even though the campaign had chosen Ledidi, because
REASONING_PATTERNS routes de novo design to `decima_optimize` and the only thing
that looked like a lever -- prompts.py's `{optimizer}` placeholder -- is display
text inside an AskUserQuestion table with no caller.

Cost is why it matters. Measured per-call optimizer duration in that pilot:
decima_optimize ~33 min, decima_optimize_seeds_wait ~93 min, mammalian_optimize
~216 min, consuming 39-92% of each cell's wall and timing one out entirely.

Note for anyone strengthening these tests: asserting on the string
"ledidi_optimize" does NOT work. The tool inventory lists every optimization
tool, Ledidi included, whether or not the directive is active. Assert on the
directive heading, which only the override emits.
"""

import os

import pytest

from agenticcre.sdk import prompts

HEADING = "DEFAULT OPTIMIZER: Ledidi"


@pytest.fixture(autouse=True)
def _clean_env():
    saved = os.environ.pop(prompts.DEFAULT_OPTIMIZER_ENV, None)
    yield
    os.environ.pop(prompts.DEFAULT_OPTIMIZER_ENV, None)
    if saved is not None:
        os.environ[prompts.DEFAULT_OPTIMIZER_ENV] = saved


def test_ism_is_the_default_when_nothing_is_set():
    assert prompts.resolve_default_optimizer() == "ism"
    assert prompts.get_default_optimizer_directive() == ""


@pytest.mark.parametrize("value", ["ledidi", "LEDIDI", " ledidi ", "ledidi_optimize"])
def test_ledidi_is_recognised(value):
    os.environ[prompts.DEFAULT_OPTIMIZER_ENV] = value
    assert prompts.resolve_default_optimizer() == "ledidi"
    assert HEADING in prompts.get_default_optimizer_directive()


@pytest.mark.parametrize("value", ["ism", "decima_optimize", "default"])
def test_ism_spellings_are_recognised(value):
    os.environ[prompts.DEFAULT_OPTIMIZER_ENV] = value
    assert prompts.resolve_default_optimizer() == "ism"


def test_an_unrecognised_value_raises_instead_of_falling_back():
    """A typo that silently ran the 216-minute optimizer is the failure mode."""
    os.environ[prompts.DEFAULT_OPTIMIZER_ENV] = "lediddi"
    with pytest.raises(ValueError, match="not recognised"):
        prompts.resolve_default_optimizer()


def test_the_directive_reaches_the_assembled_prompt():
    os.environ[prompts.DEFAULT_OPTIMIZER_ENV] = "ledidi"
    on = prompts.get_orchestrator_prompt(organism="zebrafish")
    assert HEADING in on, "the directive never reached the orchestrator prompt"

    os.environ.pop(prompts.DEFAULT_OPTIMIZER_ENV)
    off = prompts.get_orchestrator_prompt(organism="zebrafish")
    assert HEADING not in off, "the directive leaked in with no env var set"


def test_the_directive_follows_the_routing_it_overrides():
    """Order matters: a later block overrides an earlier one for the reader."""
    os.environ[prompts.DEFAULT_OPTIMIZER_ENV] = "ledidi"
    p = prompts.get_orchestrator_prompt(organism="zebrafish")
    routing = p.find("De novo design (no sequence)")
    override = p.find(HEADING)
    assert routing != -1 and override != -1
    assert override > routing, "the override must come AFTER the routing rule it overrides"


def test_the_directive_states_the_quality_cost():
    """Ledidi is the weakest measured arm; the prompt must not imply otherwise."""
    d = prompts.get_default_optimizer_directive("ledidi")
    assert "0.993" in d and "1.118" in d, "the measured quality trade must be stated"
    assert "60-110x" in d, "the compute advantage, which is the reason, must be stated"
