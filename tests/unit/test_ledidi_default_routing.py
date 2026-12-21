"""The default-optimizer lever must reach the prompt the live agent actually uses.

An earlier pilot logged many optimizer calls and ZERO Ledidi calls while every
run log printed "default optimizer: ledidi". Two causes, both covered here:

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


def _fresh(monkeypatch, optimizer, clarify_at_start=True, confirm_design_plan=True):
    """Rebuild the prompts with a given optimizer pinned.

    ``agenticcre design`` passes ``clarify_at_start=False`` AND
    ``confirm_design_plan=False`` (cli/main.py). In that configuration the
    documented-defaults block is the ONLY objective guidance the orchestrator
    receives, so it is the live path for every command-line run.
    """
    if optimizer is None:
        monkeypatch.delenv("AGENTICCRE_DEFAULT_OPTIMIZER", raising=False)
    else:
        monkeypatch.setenv("AGENTICCRE_DEFAULT_OPTIMIZER", optimizer)
    for name in [k for k in list(sys.modules) if k.startswith("agenticcre")]:
        del sys.modules[name]
    sdk_agents = importlib.import_module("agenticcre.sdk_agents")
    return (
        sdk_agents.get_orchestrator_prompt_for_sdk(
            "zebrafish",
            confirm_design_plan=confirm_design_plan,
            clarify_at_start=clarify_at_start,
        ),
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


# --- #863: the objective a no-cassette session is told to use -----------------
#
# Every expectation below is a literal. None is read from sdk_agents.

ISM_TABLE_DEFAULT = (
    "- objective = log_gap for zebrafish Decima; difference for mammalian "
    "gReLU (per the table in REGULATORY_DESIGN_KNOWLEDGE)"
)
LEDIDI_TABLE_SCOPE = (
    "The ISM experiment-to-objective table applies only to ISM designs."
)

# What ``agenticcre design`` passes (cli/main.py). Both gates are off, so the
# documented-defaults block is the only objective guidance that reaches a run.
_AS_THE_CLI_RUNS_IT = {"clarify_at_start": False, "confirm_design_plan": False}


def test_an_ism_session_is_still_told_to_use_the_table_default(monkeypatch):
    """The control. Nothing about the ISM route changes.

    If this and the Ledidi test below both passed before the fix, the fix would
    be testing nothing.
    """
    orch, _ = _fresh(monkeypatch, None, **_AS_THE_CLI_RUNS_IT)
    assert ISM_TABLE_DEFAULT in orch
    assert LEDIDI_TABLE_SCOPE not in orch


def test_a_ledidi_session_is_not_told_to_use_the_ism_table_objective(monkeypatch):
    """A no-cassette Ledidi session must not be told to use log_gap (#863).

    ``resolve_cassette_ledidi_objective`` refuses every non-None objective_mode
    on ``ledidi_optimize`` when no reporter is imported, so a prompt that
    prescribes log_gap instructs the agent into a call that cannot succeed.
    The refused call then retries without the argument and the optimizer runs
    ``simple`` instead (#768).
    """
    orch, _ = _fresh(monkeypatch, "ledidi", **_AS_THE_CLI_RUNS_IT)
    assert ISM_TABLE_DEFAULT not in orch, (
        "the orchestrator still prescribes the ISM table objective to a Ledidi "
        "session; the runtime refuses it"
    )
    assert LEDIDI_TABLE_SCOPE in orch, (
        "the sentence that scopes the ISM table to ISM designs never reaches a "
        "session without an imported reporter"
    )


def test_a_ledidi_session_is_told_which_objective_ledidi_runs(monkeypatch):
    """Naming no objective would leave the agent to guess. Name Ledidi's own."""
    orch, _ = _fresh(monkeypatch, "ledidi", **_AS_THE_CLI_RUNS_IT)
    assert "- objective = simple" in orch
