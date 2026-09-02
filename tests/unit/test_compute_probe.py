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

    def test_no_cpu_runtime_estimate_is_invented(self):
        """CPU Ledidi wall-clock has never been measured; do not print a number."""
        rec = recommend_optimizer(_profile())
        assert rec.estimated_minutes is None

    def test_gpu_estimate_is_present_and_positive(self):
        rec = recommend_optimizer(_profile(device="cuda", gpu_count=1))
        assert rec.estimated_minutes is not None and rec.estimated_minutes > 0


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
