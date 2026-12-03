"""The default-optimizer lever must reach the prompt the live agent actually uses.

The Phase D pilot logged 616 optimizer calls and ZERO Ledidi calls while every
cell log printed "default optimizer: ledidi". Two causes, both covered here:

1. ``agent.py`` calls ``sdk_agents.get_orchestrator_prompt_for_sdk``, but the
   lever had been wired into ``prompts.get_orchestrator_prompt`` -- a function
   nothing in the run called. The directive was dead code.
2. The ai-ml-scientist role prompt carries a MANDATORY instruction to run the
   objective sweep via ONE ``decima_optimize_seeds`` call plus a blocking
   ``_wait``. That mandate produced 206 + 193 of the 616 calls. An appended
   override cannot cancel an explicit mandate, so the block is REPLACED.

Do NOT assert on the presence of the string "ledidi_optimize" alone: the tool
inventory lists it in every prompt regardless of which optimizer is pinned, so
such an assertion passes when the lever is completely broken.
"""
import importlib
import sys

import pytest


@pytest.fixture(autouse=True)
def _restore_agenticcre_modules():
    """Put sys.modules back after `_fresh` purges it.

    `_fresh` deletes every ``agenticcre`` entry from ``sys.modules`` so the
    prompt modules re-read the environment at import. Without this fixture the
    purge is permanent for the rest of the session: test modules imported
    earlier keep references to the old module objects while later imports
    build new ones, so a class patched on one is not the class used by the
    other.

    Running this file alone hides the damage. In the full suite it cost 10
    failures across four unrelated modules -- every one of them alphabetically
    after this file -- and they looked like real regressions in
    observation logging, path resolution and the optimizer mock probes.
    """
    saved = {k: v for k, v in sys.modules.items() if k.startswith("agenticcre")}
    try:
        yield
    finally:
        for name in [k for k in list(sys.modules) if k.startswith("agenticcre")]:
            del sys.modules[name]
        sys.modules.update(saved)


def _fresh(monkeypatch, optimizer):
    """Rebuild the prompts with a given optimizer pinned."""
    if optimizer is None:
        monkeypatch.delenv("AGENTICCRE_DEFAULT_OPTIMIZER", raising=False)
    else:
        monkeypatch.setenv("AGENTICCRE_DEFAULT_OPTIMIZER", optimizer)
    for name in [k for k in list(sys.modules) if k.startswith("agenticcre")]:
        del sys.modules[name]
    sdk_agents = importlib.import_module("agenticcre.sdk_agents")
    return (
        sdk_agents.get_orchestrator_prompt_for_sdk("zebrafish"),
        sdk_agents.get_ai_ml_scientist_agent("zebrafish").prompt,
    )


ISM_ROUTE = "**De novo design (no sequence)** → `decima_optimize`"
LEDIDI_ROUTE = "**De novo design (no sequence)** → `ledidi_optimize`"
ISM_MANDATE = "OBJECTIVE SWEEP via ONE ``decima_optimize_seeds`` call"
LEDIDI_STEP2 = "Step 2 — Ledidi design runs"
DIRECTIVE_HEADING = "DEFAULT OPTIMIZER: Ledidi"


def test_ism_is_the_default_when_the_env_is_unset(monkeypatch):
    orch, ml = _fresh(monkeypatch, None)
    assert ISM_ROUTE in orch
    assert LEDIDI_ROUTE not in orch
    assert DIRECTIVE_HEADING not in orch
    assert ISM_MANDATE in ml


def test_ledidi_replaces_the_de_novo_route_in_the_live_orchestrator_prompt(monkeypatch):
    orch, _ = _fresh(monkeypatch, "ledidi")
    assert LEDIDI_ROUTE in orch
    assert ISM_ROUTE not in orch, "the ISM route must be gone, not merely contradicted"


def test_ledidi_directive_reaches_the_builder_agent_py_calls(monkeypatch):
    orch, _ = _fresh(monkeypatch, "ledidi")
    assert DIRECTIVE_HEADING in orch


def test_ledidi_removes_the_mandatory_ism_sweep_from_the_ml_scientist(monkeypatch):
    _, ml = _fresh(monkeypatch, "ledidi")
    assert ISM_MANDATE not in ml, (
        "the MANDATORY decima_optimize_seeds sweep is still in force; an appended "
        "override does not cancel it"
    )
    assert LEDIDI_STEP2 in ml
    assert "decima_optimize_seeds_wait(run_id)" not in ml


def test_ledidi_step2_does_not_promise_an_objective_sweep(monkeypatch):
    """A Ledidi cassette uses the selected objective for a single run per start."""
    _, ml = _fresh(monkeypatch, "ledidi")
    i = ml.find(LEDIDI_STEP2)
    step2 = ml[i:ml.index("### Step 3", i)]
    assert "session's selected `objective_mode`" in step2
    assert "For other Ledidi runs, omit `objective_mode`" in step2
    assert "ledidi_specificity" in step2


def test_routing_substitution_fails_loud_when_its_anchor_drifts(monkeypatch):
    """A silent no-op here would reinstate ISM with no visible signal."""
    monkeypatch.setenv("AGENTICCRE_DEFAULT_OPTIMIZER", "ledidi")
    for name in [k for k in list(sys.modules) if k.startswith("agenticcre")]:
        del sys.modules[name]
    prompts = importlib.import_module("agenticcre.sdk.prompts")
    monkeypatch.setattr(prompts, "REASONING_PATTERNS", "## Patterns\nno routing lines here\n")
    with pytest.raises(RuntimeError, match="anchor drifted"):
        prompts.get_reasoning_patterns()


def test_ml_prompt_substitution_fails_loud_when_its_span_is_missing(monkeypatch):
    monkeypatch.setenv("AGENTICCRE_DEFAULT_OPTIMIZER", "ledidi")
    for name in [k for k in list(sys.modules) if k.startswith("agenticcre")]:
        del sys.modules[name]
    prompts = importlib.import_module("agenticcre.sdk.prompts")
    with pytest.raises(RuntimeError, match="Step 2..Step 3|does not contain"):
        prompts.apply_optimizer_to_ml_prompt("a prompt with no step markers")
