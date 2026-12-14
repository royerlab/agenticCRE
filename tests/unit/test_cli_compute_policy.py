"""The CLI step that turns probed hardware into the optimizer lever.

The lever is ``AGENTICCRE_DEFAULT_OPTIMIZER``. It must be set before the agent's
prompt is built, because the prompt is the only thing that actually routes the
optimizer -- the tool list is not a deny gate. See
``docs/reference/optimizer-routing-map.md``.

Precedence is the whole content of this module: an explicit flag beats an
explicit environment variable, which beats the probe. Getting that order wrong
means a benchmark run silently uses a different optimizer than the one it
reports.
"""

import os

import pytest

from agenticcre.cli.compute_policy import apply_compute_policy
from agenticcre.sdk import compute
from agenticcre.sdk.compute import ComputeProfile
from agenticcre.sdk.prompts import DEFAULT_OPTIMIZER_ENV


def _laptop() -> ComputeProfile:
    return ComputeProfile(
        device="cpu", gpu_name=None, gpu_count=0, gpu_vram_gb=None,
        cpu_count=8, ram_gb=16.0, slurm_available=False, node_type="unknown",
        platform_system="Darwin", platform_machine="arm64", torch_version="2.4.0",
    )


def _gpu_node() -> ComputeProfile:
    return ComputeProfile(
        device="cuda", gpu_name="NVIDIA A40", gpu_count=1, gpu_vram_gb=48.0,
        cpu_count=32, ram_gb=256.0, slurm_available=True, node_type="compute",
        platform_system="Linux", platform_machine="x86_64", torch_version="2.6.0+cu124",
    )


@pytest.fixture(autouse=True)
def _clean_env():
    """Restore the lever afterwards, not just before.

    `apply_compute_policy` writes os.environ directly -- it has to, because MCP
    subprocesses inherit the environment. `monkeypatch.delenv(..., raising=
    False)` records nothing to undo when the key is already absent, so the
    value written during the test would survive teardown and leak the pinned
    optimizer into every later test module.
    """
    before = os.environ.get(DEFAULT_OPTIMIZER_ENV)
    os.environ.pop(DEFAULT_OPTIMIZER_ENV, None)
    try:
        yield
    finally:
        os.environ.pop(DEFAULT_OPTIMIZER_ENV, None)
        if before is not None:
            os.environ[DEFAULT_OPTIMIZER_ENV] = before


@pytest.fixture(autouse=True)
def _installed_runtime(monkeypatch):
    """Policy tests must not load the real optimizer on a developer's laptop."""
    monkeypatch.setattr(compute, "_ledidi_importable", lambda: True)
    monkeypatch.setattr(compute, "_module_discoverable", lambda name: True)


class TestPrecedence:
    def test_auto_on_a_laptop_pins_ledidi(self, monkeypatch):
        decision = apply_compute_policy("auto", profile=_laptop())
        assert decision.optimizer == "ledidi"
        import os
        assert os.environ[DEFAULT_OPTIMIZER_ENV] == "ledidi"
        assert decision.source == "probe"

    def test_auto_on_a_gpu_node_pins_ism(self):
        decision = apply_compute_policy("auto", profile=_gpu_node())
        assert decision.optimizer == "ism"
        assert decision.source == "probe"

    def test_an_explicit_flag_overrides_the_probe(self):
        """Needed for the benchmark: force one optimizer on hardware that
        would otherwise pick the other."""
        decision = apply_compute_policy("ism", profile=_laptop())
        assert decision.optimizer == "ism"
        assert decision.source == "flag"
        import os
        assert os.environ[DEFAULT_OPTIMIZER_ENV] == "ism"

    def test_a_preexisting_env_var_beats_the_probe(self, monkeypatch):
        """The env var is the documented lever; the probe must not clobber it."""
        monkeypatch.setenv(DEFAULT_OPTIMIZER_ENV, "ledidi")
        decision = apply_compute_policy("auto", profile=_gpu_node())
        assert decision.optimizer == "ledidi"
        assert decision.source == "environment"

    def test_an_explicit_flag_beats_a_preexisting_env_var(self, monkeypatch):
        monkeypatch.setenv(DEFAULT_OPTIMIZER_ENV, "ledidi")
        decision = apply_compute_policy("ism", profile=_gpu_node())
        assert decision.optimizer == "ism"
        assert decision.source == "flag"


class TestFailLoud:
    def test_an_unrecognised_flag_raises(self):
        """A typo must not quietly run the expensive optimizer."""
        with pytest.raises(ValueError) as exc:
            apply_compute_policy("addalead", profile=_laptop())
        assert "addalead" in str(exc.value)

    def test_an_unrecognised_env_var_raises(self, monkeypatch):
        monkeypatch.setenv(DEFAULT_OPTIMIZER_ENV, "nonsense")
        with pytest.raises(ValueError):
            apply_compute_policy("auto", profile=_laptop())


class TestPreflight:
    def test_auto_on_a_laptop_warns_before_spending(self, monkeypatch):
        """The default laptop install can lack the very optimizer the probe picks."""
        monkeypatch.setattr(compute, "_ledidi_importable", lambda: False)
        monkeypatch.setattr(compute, "_module_discoverable", lambda name: name != "grelu")
        decision = apply_compute_policy("auto", profile=_laptop())
        warning = decision.preflight_warning()
        assert warning is not None
        assert "ledidi optimizer runtime" in warning
        assert "(missing: ledidi, grelu)" in warning
        assert "optimization step" in warning and "language-model spend" in warning
        assert "ledidi extra" in warning and "gReLU" in warning
        assert decision.availability.install_command == warning.splitlines()[-1]
        assert "--optimizer ism" not in warning

    def test_auto_on_a_laptop_with_ledidi_is_quiet(self):
        """A usable laptop install needs no warning."""
        decision = apply_compute_policy("auto", profile=_laptop())
        assert decision.preflight_warning() is None

    def test_explicit_ledidi_warns_even_on_a_gpu_node(self, monkeypatch):
        """The probe recommends ISM here, but it is Ledidi that will be called."""
        monkeypatch.setattr(compute, "_ledidi_importable", lambda: False)
        decision = apply_compute_policy("ledidi", profile=_gpu_node())
        assert decision.recommendation.optimizer == "ism"
        assert decision.availability.optimizer == "ledidi"
        assert "(missing: ledidi)" in decision.preflight_warning()

    def test_ism_is_unprobed_and_quiet(self):
        """An unprobed runtime is no evidence of a missing package."""
        decision = apply_compute_policy("ism", profile=_gpu_node())
        assert decision.availability.available is None
        assert decision.preflight_warning() is None


class TestRecord:
    def test_the_decision_carries_the_profile_and_a_reason(self):
        decision = apply_compute_policy("auto", profile=_laptop())
        assert decision.profile.platform_machine == "arm64"
        assert decision.reason.strip()

    def test_the_decision_is_json_serializable(self, monkeypatch):
        """The run log must preserve the pin's import result and install command."""
        import json

        monkeypatch.setattr(compute, "_ledidi_importable", lambda: False)
        decision = apply_compute_policy("auto", profile=_laptop())
        record = json.loads(json.dumps(decision.to_dict()))
        assert record["optimizer_available"] is False
        assert record["install_command"] == decision.availability.install_command

    def test_the_pinned_value_is_what_the_prompt_lever_resolves(self):
        """The end-to-end contract: whatever we pin must survive the lever."""
        from agenticcre.sdk.prompts import resolve_default_optimizer

        for flag, profile in (("auto", _laptop()), ("auto", _gpu_node()), ("ism", _laptop())):
            decision = apply_compute_policy(flag, profile=profile)
            assert resolve_default_optimizer() == decision.optimizer


class TestPromptIsActuallyRouted:
    """The lever is invisible unless the built prompt changes. A pilot once ran
    ISM on every task while every log printed 'default optimizer: ledidi'."""

    def test_pinning_ledidi_removes_the_ism_route_from_the_built_prompt(self):
        apply_compute_policy("ledidi", profile=_laptop())
        from agenticcre.sdk.prompts import get_reasoning_patterns

        patterns = get_reasoning_patterns()
        assert "→ `decima_optimize` (generates random 200bp start)" not in patterns
        assert "ledidi_optimize" in patterns

    def test_pinning_ism_keeps_the_ism_route(self):
        apply_compute_policy("ism", profile=_gpu_node())
        from agenticcre.sdk.prompts import get_reasoning_patterns

        assert "→ `decima_optimize` (generates random 200bp start)" in get_reasoning_patterns()
