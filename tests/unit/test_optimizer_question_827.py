"""The interactive optimizer question, and the one value that deletes it.

``get_compute_environment_block`` returns on any truthy ``cassette_optimizer``
before it reaches its ``if interactive:`` branch. ``cli/main.py`` used to pass the
string ``"ism"`` there to mean "there is no cassette", which is truthy. Nothing
failed, because ``agent.py`` rewrites the value to ``None`` two call frames away
before the builder sees it.

So the question survived on a guard in a third file, and the twenty-odd cases in
``test_compute_gate.py`` could not have caught its removal: every one of them lets
``cassette_optimizer`` default to ``None``, which is not the value the CLI passed.

Each expected value below is written as a literal. Reading the marker out of the
module under test would make these pass whatever that module said.

Issue #827.
"""

import pytest

from agenticcre.cli.main import _cassette_optimizer_arg
from agenticcre.sdk.prompts import get_compute_environment_block

# The heading of the interactive branch, as a literal. If the prompt is reworded,
# this test must be edited deliberately rather than follow the change silently.
QUESTION_MARK = "Confirm the compute plan before spending it"
CASSETTE_MARK = "The imported reporter uses"


class TestTheCliSaysWhatItMeans:
    """``None`` is the value the builder reads, not a tidier spelling."""

    def test_no_cassette_gives_none(self):
        assert _cassette_optimizer_arg("ism", None) is None

    def test_no_cassette_gives_none_whatever_the_optimizer_name(self):
        assert _cassette_optimizer_arg("ledidi", None) is None
        assert _cassette_optimizer_arg(None, None) is None

    def test_a_cassette_passes_its_optimizer_through(self):
        cassette = {"sequence": "ACGT"}
        assert _cassette_optimizer_arg("ledidi", cassette) == "ledidi"
        assert _cassette_optimizer_arg("ism", cassette) == "ism"

    def test_the_literal_is_gone_from_the_call_sites(self):
        """A regression here is a one-word edit, so name the word."""
        from pathlib import Path

        import agenticcre.cli.main as cli_main

        source = Path(cli_main.__file__).read_text()
        assert 'else "ism"' not in source
        assert source.count("_cassette_optimizer_arg(optimizer, reporter_cassette)") == 2


class TestTheTrapIsReal:
    """Record what a truthy value does, so the next reader does not have to run it."""

    def test_a_truthy_cassette_optimizer_deletes_the_question(self):
        block = get_compute_environment_block(interactive=True, cassette_optimizer="ism")
        assert QUESTION_MARK not in block
        assert CASSETTE_MARK in block

    def test_none_keeps_the_question(self):
        block = get_compute_environment_block(interactive=True, cassette_optimizer=None)
        assert QUESTION_MARK in block

    def test_headless_has_no_question_either_way(self):
        """The control. Without it, a pass above could mean the marker never appears."""
        block = get_compute_environment_block(interactive=False, cassette_optimizer=None)
        assert QUESTION_MARK not in block


class TestTheQuestionReachesTheBuiltPrompt:
    """The end-to-end invariant: an interactive run with no cassette is offered the choice."""

    def test_the_cli_value_keeps_the_question_in_the_orchestrator_prompt(self):
        from agenticcre.sdk_agents import get_orchestrator_prompt_for_sdk

        passed = _cassette_optimizer_arg("ism", None)
        prompt = get_orchestrator_prompt_for_sdk(
            "zebrafish", confirm_design_plan=True, cassette_optimizer=passed,
        )
        assert QUESTION_MARK in prompt

    def test_the_old_cli_value_would_have_removed_it(self):
        """Shows the test above can fail. Without this, it proves nothing."""
        from agenticcre.sdk_agents import get_orchestrator_prompt_for_sdk

        prompt = get_orchestrator_prompt_for_sdk(
            "zebrafish", confirm_design_plan=True, cassette_optimizer="ism",
        )
        assert QUESTION_MARK not in prompt


class TestTheAgentGuardHolds:
    """``agent.py`` discards an optimizer name given without a cassette.

    This is the guard that kept the question alive while ``cli/main.py`` passed
    ``"ism"``. The CLI no longer depends on it, but ``AgenticCREAgent`` is also a
    public entry point, and an SDK caller can still pass a name with no cassette.
    Removing the guard breaks nothing in ``test_compute_gate.py`` or the two
    reporter-cassette suites, measured: 61 passed with it deleted. This test is
    what fails instead.
    """

    def test_a_name_without_a_cassette_does_not_delete_the_question(self):
        from agenticcre.agent import AgenticCREAgent

        agent = AgenticCREAgent(
            organism="zebrafish",
            confirm_design_plan=True,
            reporter_cassette=None,
            cassette_optimizer="ism",
        )
        system_prompt = agent._build_options("design a 200-bp enhancer").system_prompt
        if not isinstance(system_prompt, str):
            system_prompt = str(system_prompt)
        assert QUESTION_MARK in system_prompt


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
