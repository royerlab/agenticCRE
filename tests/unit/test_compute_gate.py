"""The prompt block that tells the agent what hardware it has, and what to ask.

Two failure modes this pins down, both previously observed in this repo:

1. A lever that is set but never reaches the prompt. A pilot ran ISM on all 37
   tasks while every log printed "default optimizer: ledidi".
2. A headless agent that asks its clarifying question as *prose* instead of
   calling `AskUserQuestion`. The sentinel keys on the tool call, so prose
   bypasses it entirely and the run stalls with nothing committed. The headless
   block must forbid the prose path explicitly, not just the tool path.
"""

import pytest

from agenticcre.sdk.prompts import (
    DEFAULT_OPTIMIZER_ENV,
    get_compute_environment_block,
)


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    monkeypatch.delenv(DEFAULT_OPTIMIZER_ENV, raising=False)


class TestFactsArePresent:
    def test_the_block_names_the_pinned_optimizer(self, monkeypatch):
        monkeypatch.setenv(DEFAULT_OPTIMIZER_ENV, "ledidi")
        block = get_compute_environment_block(interactive=True)
        assert "ledidi" in block.lower()

    def test_the_block_reports_the_hardware(self):
        block = get_compute_environment_block(interactive=True)
        lowered = block.lower()
        assert "cpu" in lowered or "gpu" in lowered
        assert "slurm" in lowered

    def test_the_pinned_optimizer_matches_the_lever(self, monkeypatch):
        """The block must not describe a different optimizer than the one the
        routing substitutions actually applied."""
        from agenticcre.sdk.prompts import get_reasoning_patterns

        monkeypatch.setenv(DEFAULT_OPTIMIZER_ENV, "ledidi")
        block = get_compute_environment_block(interactive=True)
        patterns = get_reasoning_patterns()
        assert "ledidi_optimize" in patterns
        assert "ledidi" in block.lower()

    def test_an_override_is_declared_rather_than_papered_over(self, monkeypatch):
        """Regression: pinning Ledidi on a GPU-reachable machine (where the
        probe recommends ISM) rendered "pinned: ledidi, costing about 16
        minutes" and then a Why paragraph explaining greedy ISM. The block
        named one optimizer and described the other."""
        monkeypatch.setenv(DEFAULT_OPTIMIZER_ENV, "ledidi")
        block = get_compute_environment_block(interactive=True)

        pinned_line = next(
            ln for ln in block.splitlines() if "pinned for this run" in ln
        )
        why_line = next(ln for ln in block.splitlines() if ln.startswith("- Why:"))

        # The budget on the pinned line must not be ISM's 16 minutes while the
        # pinned optimizer is Ledidi.
        assert "16" not in pinned_line, pinned_line
        # And the override must be stated, not silently absorbed.
        assert "overrid" in why_line.lower(), why_line

    def test_the_budget_belongs_to_the_pinned_optimizer(self, monkeypatch):
        """On a GPU-reachable machine, ISM is ~16 min and Ledidi ~0.8 min. The
        quoted number must track the pinned name."""
        from agenticcre.sdk.compute import estimate_minutes, probe_compute

        profile = probe_compute()
        if not profile.can_reach_a_gpu():
            pytest.skip("no GPU reachable; both estimates are None here")

        for optimizer in ("ism", "ledidi"):
            monkeypatch.setenv(DEFAULT_OPTIMIZER_ENV, optimizer)
            block = get_compute_environment_block(interactive=True)
            pinned_line = next(
                ln for ln in block.splitlines() if "pinned for this run" in ln
            )
            expected = estimate_minutes(optimizer, profile)
            assert f"{expected:.1f}" in pinned_line, (optimizer, pinned_line)


class TestInteractiveGate:
    def test_it_mandates_toolsearch_before_askuserquestion(self):
        """AskUserQuestion is a deferred tool: without an explicit ToolSearch
        the call resolves to "tool not found" even when permitted."""
        block = get_compute_environment_block(interactive=True)
        assert "ToolSearch" in block
        assert "AskUserQuestion" in block
        assert block.index("ToolSearch") < block.index("AskUserQuestion")

    def test_it_asks_about_the_compute_budget(self):
        block = get_compute_environment_block(interactive=True)
        assert "optimizer" in block.lower()


class TestHeadlessGate:
    def test_it_forbids_calling_askuserquestion(self):
        block = get_compute_environment_block(interactive=False)
        lowered = block.lower()
        assert "do not call" in lowered or "never call" in lowered

    def test_it_forbids_the_prose_path_too(self):
        """The known bypass: the sentinel fires on the TOOL CALL, so an agent
        that writes 'which optimizer should I use?' as prose slips past it."""
        block = get_compute_environment_block(interactive=False)
        assert "prose" in block.lower()

    def test_it_tells_the_agent_to_commit(self):
        block = get_compute_environment_block(interactive=False)
        assert "commit" in block.lower()

    def test_the_two_modes_differ(self):
        assert get_compute_environment_block(True) != get_compute_environment_block(False)


class TestItReachesTheBuiltPrompt:
    """A block nothing includes is the exact shape of the last failure."""

    def test_interactive_prompt_contains_the_block(self):
        from agenticcre.sdk_agents import get_orchestrator_prompt_for_sdk

        prompt = get_orchestrator_prompt_for_sdk("zebrafish", confirm_design_plan=True)
        assert "COMPUTE ENVIRONMENT" in prompt

    def test_headless_prompt_contains_the_headless_block(self):
        from agenticcre.sdk_agents import get_orchestrator_prompt_for_sdk

        prompt = get_orchestrator_prompt_for_sdk("zebrafish", confirm_design_plan=False)
        assert "COMPUTE ENVIRONMENT" in prompt
        assert "prose" in prompt.lower()
