"""What this machine can do, and which optimizer that implies.

``environment.py`` answers *where should this run* -- login node or compute
node, SLURM or direct. This module answers a different question: *what hardware
is actually here*, and *which sequence optimizer fits it*. The two are kept
apart because the answers disagree on the case that matters most. An HPC login
node has no local CUDA device and still runs every optimizer call on an A40,
because the execution router submits the call to a GPU partition.

The choice matters because the two optimizers differ sharply in cost per call.
On a GPU, ``decima_optimize`` (greedy ISM) takes about 16 minutes. ISM spends
``element_length x 3`` unbatched forward passes of a 524 kb model per iteration
-- 60,000 of them at the default 100 iterations -- which is why it needs a GPU.
The old companion figure of 0.8 minutes for ``ledidi_optimize`` timed runs that
made no edits; see ``_LEDIDI_GPU_MINUTES`` below for what has and has not been
measured since.

Ledidi's CPU wall-clock has never been measured. This module reports ``None``
for that estimate rather than inventing one.
"""

from __future__ import annotations

import os
import platform
from dataclasses import asdict, dataclass
from typing import Any, Dict, Optional, Tuple

from agenticcre.sdk.environment import (
    detect_node_type,
    has_gpu_available,
    is_slurm_available,
)

# Greedy ISM on an A40, 100 iterations, 200 bp element, from the Run4 pilot
# per-call timings. Real runs that produced real designs.
_ISM_GPU_MINUTES = 16.0

# Ledidi on a GPU is still NOT QUOTED. The 0.8 min figure that circulates (and
# that an earlier version of this file quoted) comes from probes taken BEFORE
# the edit-penalty fix, when every Ledidi call returned the input sequence
# unchanged. It times a no-op, so it is not a speed anchor for a run that
# actually edits.
#
# Post-fix GPU runs now exist (issue #517, job 38361302, NVIDIA L40S, 160 bp
# element, max_iter=200, batch_size=2): a run that EDITS takes 238.7 s (n=3,
# spread 0.1 s), and a run that refuses takes 119.5 s because it early-stops at
# 100 iterations. Those are two different events and a single mean over them
# would describe neither.
#
# The constant stays None anyway. _ISM_GPU_MINUTES above was taken on an A40 at
# a different element length, so the pair is not a like-for-like comparison, and
# this module's docstring no longer claims one. Quote a Ledidi figure only
# beside an ISM run on the same hardware.
_LEDIDI_GPU_MINUTES: Optional[float] = None

# Ledidi on a CPU, measured 2026-09-11 on the real DanioDecima checkpoint:
# 200 bp element at pIGLET14a, batch_size=2, 8 threads uncontended.
_LEDIDI_CPU_SECONDS_PER_ITER = 102.3

# The CPU iteration budget. 500 (the shipped default) is about 14 hours at the
# rate above. 50 is EXTRAPOLATED, not measured: the only real-oracle CPU runs
# are 5 and 15 iterations, and both were still climbing steeply (+0.00015 then
# +0.05642 from the same start), so no convergence point has been observed.
CPU_LEDIDI_MAX_ITER = 50

# early_stopping_iter ships at 100. At any CPU-feasible budget it can never
# fire, so every run pays the full iteration count even after it stops
# improving. Scale it to the budget instead.
CPU_LEDIDI_EARLY_STOPPING_ITER = CPU_LEDIDI_MAX_ITER // 3


@dataclass(frozen=True)
class ComputeProfile:
    """Hardware facts about the machine this process is running on.

    Recorded verbatim beside every benchmark wall-clock number, so a result can
    always be attributed to the machine that produced it.
    """

    device: str                      # "cuda" or "cpu"
    gpu_name: Optional[str]
    gpu_count: int
    gpu_vram_gb: Optional[float]
    cpu_count: int
    ram_gb: Optional[float]
    slurm_available: bool
    node_type: str                   # "login", "compute" or "unknown"
    platform_system: str             # "Linux", "Darwin", ...
    platform_machine: str            # "x86_64", "arm64", ...
    torch_version: Optional[str]

    def to_dict(self) -> Dict[str, Any]:
        """A JSON-serializable record of this profile."""
        return asdict(self)

    def can_reach_a_gpu(self) -> bool:
        """True if an optimizer call will execute on a GPU.

        Either this machine has one, or SLURM will submit the call to a node
        that does. The second case is the login node, and it is the reason this
        method exists instead of a bare ``device == "cuda"`` check.
        """
        return self.device == "cuda" or self.slurm_available


@dataclass(frozen=True)
class OptimizerRecommendation:
    """Which optimizer suits the probed hardware, and why.

    ``estimated_minutes`` is ``None`` whenever no measurement backs it. That is
    not a gap to fill in later with a plausible figure: quoting a runtime that
    was never observed is how the 0.8-minute Ledidi number -- taken from runs
    that produced zero edits -- ended up presented as the cost of a design.
    """

    optimizer: str                   # "ism" or "ledidi" -- a valid lever value
    reason: str
    estimated_minutes: Optional[float]
    alternatives: Tuple[str, ...]
    #: Iteration budget suited to this hardware, when it differs from the
    #: tool's own default. ``None`` means "use the tool default".
    max_iter: Optional[int] = None
    #: Scaled to ``max_iter``; the shipped 100 can never fire on a CPU budget.
    early_stopping_iter: Optional[int] = None
    #: True when ``estimated_minutes`` is derived rather than observed.
    estimate_is_extrapolated: bool = False


def _probe_gpu() -> Tuple[Optional[str], int, Optional[float]]:
    """GPU name, count and VRAM in GB. All ``None``/0 when there is no GPU."""
    try:
        import torch

        if not (torch.cuda.is_available() and torch.cuda.device_count() > 0):
            return None, 0, None
        count = torch.cuda.device_count()
        props = torch.cuda.get_device_properties(0)
        return props.name, count, round(props.total_memory / (1024 ** 3), 1)
    except Exception:
        # A probe must never be the thing that fails a run.
        return None, 0, None


def _probe_ram_gb() -> Optional[float]:
    """Total system RAM in GB, or ``None`` where the platform does not say."""
    try:
        pages = os.sysconf("SC_PHYS_PAGES")
        page_size = os.sysconf("SC_PAGE_SIZE")
        return round(pages * page_size / (1024 ** 3), 1)
    except (ValueError, OSError, AttributeError):
        return None


def _probe_torch_version() -> Optional[str]:
    try:
        import torch

        return str(torch.__version__)
    except Exception:
        return None


def probe_compute() -> ComputeProfile:
    """Measure this machine. Never raises."""
    gpu_name, gpu_count, gpu_vram_gb = _probe_gpu()
    device = "cuda" if has_gpu_available() else "cpu"

    return ComputeProfile(
        device=device,
        gpu_name=gpu_name,
        gpu_count=gpu_count,
        gpu_vram_gb=gpu_vram_gb,
        cpu_count=os.cpu_count() or 1,
        ram_gb=_probe_ram_gb(),
        slurm_available=is_slurm_available(),
        node_type=detect_node_type().value,
        platform_system=platform.system(),
        platform_machine=platform.machine(),
        torch_version=_probe_torch_version(),
    )


def estimate_minutes(
    optimizer: str,
    profile: ComputeProfile,
    max_iter: Optional[int] = None,
) -> Optional[float]:
    """Wall-clock for one optimization, or ``None`` where nothing was measured.

    Three cases, and only two of them have a number:

    - ISM with a GPU reachable: measured on an A40 at 100 iterations.
    - Ledidi on a CPU: measured per-iteration, scaled by ``max_iter``.
    - Ledidi with a GPU: **unknown**. The figure people quote predates the
      edit-penalty fix and timed runs that changed zero bases.

    Returning ``None`` is the honest answer in the third case. Do not fill it
    in by scaling the CPU rate by a guessed speed-up.
    """
    if optimizer == "ism":
        return _ISM_GPU_MINUTES if profile.can_reach_a_gpu() else None

    if optimizer == "ledidi":
        if profile.can_reach_a_gpu():
            return _LEDIDI_GPU_MINUTES  # None until a post-fix GPU run exists
        iters = max_iter if max_iter is not None else CPU_LEDIDI_MAX_ITER
        return round(iters * _LEDIDI_CPU_SECONDS_PER_ITER / 60.0, 1)

    return None


def recommend_optimizer(profile: ComputeProfile) -> OptimizerRecommendation:
    """Pick the optimizer that fits the probed hardware.

    The returned ``optimizer`` is a valid value for the
    ``AGENTICCRE_DEFAULT_OPTIMIZER`` lever, so it can be fed straight into
    ``prompts.resolve_default_optimizer``.
    """
    if profile.device == "cuda":
        where = f"a local GPU ({profile.gpu_name})" if profile.gpu_name else "a local GPU"
        return OptimizerRecommendation(
            optimizer="ism",
            reason=(
                f"This machine has {where}, so greedy ISM is affordable "
                f"at roughly {_ISM_GPU_MINUTES:.0f} minutes per optimization."
            ),
            estimated_minutes=_ISM_GPU_MINUTES,
            alternatives=("ledidi",),
        )

    if profile.slurm_available:
        return OptimizerRecommendation(
            optimizer="ism",
            reason=(
                "This machine has no local GPU, but SLURM is available and the "
                "execution router submits optimizer calls to a GPU partition, "
                f"so greedy ISM runs on a GPU at roughly {_ISM_GPU_MINUTES:.0f} "
                "minutes per optimization."
            ),
            estimated_minutes=_ISM_GPU_MINUTES,
            alternatives=("ledidi",),
        )

    cpu_minutes = estimate_minutes("ledidi", profile, CPU_LEDIDI_MAX_ITER)
    return OptimizerRecommendation(
        optimizer="ledidi",
        reason=(
            "No GPU is reachable from this machine and SLURM is not available. "
            "Greedy ISM needs 60,000 forward passes of a 524 kb model per run, "
            "which is not viable on a CPU. Ledidi is a gradient method, "
            f"measured at {_LEDIDI_CPU_SECONDS_PER_ITER:.0f} s per iteration on "
            f"8 CPU threads, so {CPU_LEDIDI_MAX_ITER} iterations is about "
            f"{cpu_minutes:.0f} minutes. That budget is extrapolated: the only "
            "real CPU runs are 5 and 15 iterations and both were still "
            "improving, so no convergence point has been observed."
        ),
        estimated_minutes=cpu_minutes,
        alternatives=("ism",),
        max_iter=CPU_LEDIDI_MAX_ITER,
        early_stopping_iter=CPU_LEDIDI_EARLY_STOPPING_ITER,
        estimate_is_extrapolated=True,
    )
