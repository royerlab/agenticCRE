"""Compute capability probe and the optimizer policy derived from it.

The policy exists because the expensive step of a design run is sequence
optimization, and the two available optimizers differ by roughly two orders of
magnitude in cost. Choosing wrongly either wastes a GPU or hands a laptop a job
it cannot finish.

The case these tests exist to pin down is the HPC login node: it has no local
CUDA device, but SLURM offloads the optimizer to one. A policy that reads only
``torch.cuda.is_available()`` routes that node to the CPU optimizer and is
wrong.
"""

import pytest

from agenticcre.sdk.compute import (
    ComputeProfile,
    recommend_optimizer,
)


def _profile(**overrides) -> ComputeProfile:
    """A CPU-only laptop, unless a test overrides a field."""
    base = dict(
        device="cpu",
        gpu_name=None,
        gpu_count=0,
        gpu_vram_gb=None,
        cpu_count=8,
        ram_gb=16.0,
        slurm_available=False,
        node_type="unknown",
        platform_system="Darwin",
        platform_machine="arm64",
        torch_version="2.4.0",
    )
    base.update(overrides)
    return ComputeProfile(**base)


class TestPolicy:
    def test_local_gpu_gets_ism(self):
        rec = recommend_optimizer(
            _profile(device="cuda", gpu_name="NVIDIA A40", gpu_count=1, gpu_vram_gb=48.0)
        )
        assert rec.optimizer == "ism"

    def test_laptop_without_gpu_gets_ledidi(self):
        rec = recommend_optimizer(_profile())
        assert rec.optimizer == "ledidi"

    def test_login_node_offloads_to_a_gpu_so_it_gets_ism(self):
        """The case a naive `torch.cuda.is_available()` check gets wrong.

        A login node reports no CUDA device, but every optimizer call is
        submitted to a GPU partition. Routing it to Ledidi would pick the CPU
        optimizer for a run that executes on an A40.
        """
        rec = recommend_optimizer(
            _profile(
                device="cpu",
                slurm_available=True,
                node_type="login",
                platform_system="Linux",
                platform_machine="x86_64",
                cpu_count=128,
                ram_gb=1007.0,
            )
        )
        assert rec.optimizer == "ism"
        assert "slurm" in rec.reason.lower()

    def test_compute_node_without_slurm_and_without_gpu_gets_ledidi(self):
        """A workstation, or a SLURM job that was allocated no GPU."""
        rec = recommend_optimizer(
            _profile(platform_system="Linux", platform_machine="x86_64", node_type="compute")
        )
        assert rec.optimizer == "ledidi"

    def test_every_recommendation_names_the_other_option(self):
        """The gate presents alternatives to the user, so they must be populated."""
        for profile in (_profile(), _profile(device="cuda", gpu_count=1)):
            rec = recommend_optimizer(profile)
            assert rec.alternatives, "a recommendation with no alternative cannot be overridden"
            assert rec.optimizer not in rec.alternatives

    def test_reason_is_specific_enough_to_act_on(self):
        rec = recommend_optimizer(_profile())
        assert rec.reason.strip()
        # A reason that does not name the deciding fact is not auditable.
        assert "gpu" in rec.reason.lower()

    def test_the_policy_result_is_a_valid_lever_value(self):
        """`optimizer` is fed straight into the prompt lever, which raises on junk."""
        from agenticcre.sdk.prompts import resolve_default_optimizer

        for profile in (_profile(), _profile(device="cuda", gpu_count=1)):
            rec = recommend_optimizer(profile)
            assert resolve_default_optimizer(rec.optimizer) == rec.optimizer

    def test_cpu_estimate_is_measured_and_flagged_as_extrapolated(self):
        """Ledidi's per-iteration CPU cost was measured on 2026-09-11, so a
        number is legitimate here -- but the 50-iteration budget it is scaled
        by is extrapolated, and the recommendation must say so."""
        rec = recommend_optimizer(_profile())
        assert rec.estimated_minutes is not None and rec.estimated_minutes > 0
        assert rec.estimate_is_extrapolated is True
        assert "extrapolated" in rec.reason.lower()

    def test_cpu_recommendation_carries_a_feasible_iteration_budget(self):
        """The shipped max_iter=500 is ~14 h on 8 threads."""
        rec = recommend_optimizer(_profile())
        assert rec.max_iter is not None and rec.max_iter < 500
        # early_stopping_iter ships at 100 and can never fire below that.
        assert rec.early_stopping_iter is not None
        assert rec.early_stopping_iter < rec.max_iter

    def test_gpu_ism_estimate_is_present_and_positive(self):
        rec = recommend_optimizer(_profile(device="cuda", gpu_count=1))
        assert rec.optimizer == "ism"
        assert rec.estimated_minutes is not None and rec.estimated_minutes > 0
        assert rec.estimate_is_extrapolated is False

    def test_ledidi_on_a_gpu_has_no_estimate(self):
        """The 0.8 min figure that circulates came from pre-fix runs that
        changed zero bases. It timed a no-op, so it is not Ledidi's cost."""
        from agenticcre.sdk.compute import estimate_minutes

        gpu = _profile(device="cuda", gpu_count=1)
        assert estimate_minutes("ledidi", gpu) is None

    def test_cpu_estimate_scales_with_the_iteration_budget(self):
        from agenticcre.sdk.compute import estimate_minutes

        cpu = _profile()
        assert estimate_minutes("ledidi", cpu, 100) == pytest.approx(
            2 * estimate_minutes("ledidi", cpu, 50), rel=0.01
        )

    def test_ism_on_a_cpu_has_no_estimate(self):
        """60,000 unbatched 524 kb forwards; never timed, never advisable."""
        from agenticcre.sdk.compute import estimate_minutes

        assert estimate_minutes("ism", _profile()) is None


class TestProbe:
    def test_probe_returns_a_profile_on_this_machine(self):
        from agenticcre.sdk.compute import probe_compute

        p = probe_compute()
        assert p.device in ("cuda", "cpu")
        assert p.cpu_count >= 1
        assert p.platform_system

    def test_profile_is_immutable(self):
        """The profile is recorded in benchmark output; it must not drift mid-run."""
        p = _profile()
        with pytest.raises(Exception):
            p.device = "cuda"  # type: ignore[misc]

    def test_profile_round_trips_through_a_dict(self):
        """Benchmark records serialize the profile beside every wall-clock number."""
        from agenticcre.sdk.compute import probe_compute

        d = probe_compute().to_dict()
        assert d["device"] in ("cuda", "cpu")
        assert "platform_machine" in d, "a Mac must be identifiable in benchmark output"
        import json

        json.dumps(d)  # must be serializable as-is
