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
        named one optimizer and described the other.

        The profile is INJECTED, not probed. Probed, this test asserted an
        override that only exists on hardware where the probe recommends
        something other than the pin. On a CI runner -- no GPU, no SLURM --
        recommend_optimizer returns "ledidi", which equals the pin, so no
        override is rendered and the assertion below failed. That is one of the
        ten failures that took main red at 9c11580; it has nothing to do with
        gReLU, despite arriving in the same CI log."""
        monkeypatch.setenv(DEFAULT_OPTIMIZER_ENV, "ledidi")
        block = get_compute_environment_block(interactive=True, profile=_gpu_machine())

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
        """The quoted number must track the pinned name, and where no
        measurement exists the block must say so instead of printing one."""
        from agenticcre.sdk.compute import estimate_minutes, probe_compute

        profile = probe_compute()

        for optimizer in ("ism", "ledidi"):
            monkeypatch.setenv(DEFAULT_OPTIMIZER_ENV, optimizer)
            block = get_compute_environment_block(interactive=True)
            pinned_line = next(
                ln for ln in block.splitlines() if "pinned for this run" in ln
            )
            expected = estimate_minutes(optimizer, profile)
            if expected is None:
                assert "unmeasured" in pinned_line.lower(), pinned_line
            else:
                assert f"{expected:.1f}" in pinned_line, (optimizer, pinned_line)

    def test_ledidi_on_a_gpu_never_quotes_the_retracted_number(self, monkeypatch):
        """0.8 min came from pre-fix runs that changed zero bases. A machine
        that can reach a GPU must not be told Ledidi costs it.

        Injected rather than probed, for the same reason as _laptop(): gated on
        real hardware this skipped on every CI runner, so the retracted 0.8 min
        could have come back without any automated check noticing."""
        monkeypatch.setenv(DEFAULT_OPTIMIZER_ENV, "ledidi")
        pinned_line = next(
            ln for ln in get_compute_environment_block(
                interactive=True, profile=_gpu_machine()
            ).splitlines()
            if "pinned for this run" in ln
        )
        assert "0.8" not in pinned_line, pinned_line
        assert "unmeasured" in pinned_line.lower(), pinned_line


def _gpu_machine():
    """A GPU compute node, where the probe recommends ISM.

    Mirrors _laptop(). Pinning Ledidi against this profile is what makes the
    probe and the pin disagree, which is the only condition under which the
    block renders an override paragraph at all.
    """
    from agenticcre.sdk.compute import ComputeProfile

    return ComputeProfile(
        device="cuda", gpu_name="NVIDIA RTX A6000", gpu_count=1, gpu_vram_gb=48.0,
        cpu_count=64, ram_gb=512.0, slurm_available=True, node_type="compute",
        platform_system="Linux", platform_machine="x86_64", torch_version="2.4.0",
    )


def _laptop():
    """A Mac with no GPU and no SLURM.

    Injected rather than probed so these run on a GPU machine too. Gating them
    on real hardware skipped them on every dev box and CI runner that can
    reach a GPU -- leaving the desktop path untested exactly where it matters.
    """
    from agenticcre.sdk.compute import ComputeProfile

    return ComputeProfile(
        device="cpu", gpu_name=None, gpu_count=0, gpu_vram_gb=None,
        cpu_count=8, ram_gb=16.0, slurm_available=False, node_type="unknown",
        platform_system="Darwin", platform_machine="arm64", torch_version="2.4.0",
    )


class TestIterationBudget:
    """A CPU run at the tool defaults is ~14 h and cannot early-stop."""

    def test_a_cpu_pinned_ledidi_run_is_given_a_feasible_budget(self, monkeypatch):
        monkeypatch.setenv(DEFAULT_OPTIMIZER_ENV, "ledidi")
        block = get_compute_environment_block(interactive=True, profile=_laptop())
        assert "gradient steps" in block, "max_iter must be framed as convergence, not overhead"
        assert "14 h" in block, "the cost of the default budget must be stated"
        assert "convergence" in block.lower()
        # "max_iter=50" is a substring of "max_iter=500", so assert on the
        # prescriptive phrasing instead of the bare number.
        assert "Use `max_iter=" not in block, "must not prescribe a sufficient step count"

    def test_it_forbids_buying_speed_with_the_objective(self, monkeypatch):
        """l is an objective parameter, and batch_size>2 raises on 524 kb."""
        monkeypatch.setenv(DEFAULT_OPTIMIZER_ENV, "ledidi")
        block = get_compute_environment_block(interactive=True, profile=_laptop())
        assert "`l` is an objective parameter" in block
        assert "batch_size" in block

    def test_no_budget_is_quoted_for_an_optimizer_that_was_overridden(self, monkeypatch):
        """The budget belongs to the recommended optimizer. If the user pinned
        the other one, quoting it would attach the wrong iteration count."""
        monkeypatch.setenv(DEFAULT_OPTIMIZER_ENV, "ism")
        block = get_compute_environment_block(interactive=True, profile=_laptop())
        assert "gradient steps" not in block

    def test_a_laptop_is_never_told_ism_has_a_runtime(self, monkeypatch):
        """60,000 unbatched 524 kb forwards on a CPU was never timed. If a user
        overrides to ISM on a laptop, the block must not invent a duration."""
        monkeypatch.setenv(DEFAULT_OPTIMIZER_ENV, "ism")
        block = get_compute_environment_block(interactive=True, profile=_laptop())
        pinned_line = next(
            ln for ln in block.splitlines() if "pinned for this run" in ln
        )
        assert "unmeasured" in pinned_line.lower(), pinned_line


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
