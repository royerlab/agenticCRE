"""What this machine can do, and which optimizer that implies.

``environment.py`` answers *where should this run* -- login node or compute
node, SLURM or direct. This module answers a different question: *what hardware
is actually here*, and *which sequence optimizer fits it*. The two are kept
apart because the answers disagree on the case that matters most. An HPC login
node has no local CUDA device and still runs every optimizer call on an A40,
because the execution router submits the call to a GPU partition.

The choice matters because the two optimizers differ by about two orders of
magnitude in cost per call. On a GPU, ``decima_optimize`` (greedy ISM) takes
about 16 minutes and ``ledidi_optimize`` about 0.8 minutes. ISM spends
``element_length x 3`` unbatched forward passes of a 524 kb model per iteration
-- 60,000 of them at the default 100 iterations -- which is why it needs a GPU.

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

# Measured on an A40, 100 iterations, 200 bp element. Sources: the Run4 pilot
# per-call timings and the Ledidi probe on gpu-f-1. Both are GPU numbers; there
# is no CPU equivalent, and none is guessed here.
_ISM_GPU_MINUTES = 16.0
_LEDIDI_GPU_MINUTES = 0.8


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
    """Which optimizer suits the probed hardware, and why."""

    optimizer: str                   # "ism" or "ledidi" -- a valid lever value
    reason: str
    estimated_minutes: Optional[float]
    alternatives: Tuple[str, ...]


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


def estimate_minutes(optimizer: str, profile: ComputeProfile) -> Optional[float]:
    """Measured wall-clock for one optimization, or ``None`` if never measured.

    Both figures are GPU measurements. Neither optimizer has been timed on a
    CPU, so a CPU profile returns ``None`` rather than a guess -- including for
    Ledidi, which is the CPU default. Reporting an invented number beside a
    real one is worse than reporting nothing.
    """
    if not profile.can_reach_a_gpu():
        return None
    if optimizer == "ism":
        return _ISM_GPU_MINUTES
    if optimizer == "ledidi":
        return _LEDIDI_GPU_MINUTES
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

    return OptimizerRecommendation(
        optimizer="ledidi",
        reason=(
            "No GPU is reachable from this machine and SLURM is not available. "
            "Greedy ISM needs 60,000 forward passes of a 524 kb model per run, "
            "which is not viable on a CPU. Ledidi is a gradient method and "
            f"costs about {_LEDIDI_GPU_MINUTES:.1f} minutes per run on a GPU; "
            "its CPU wall-clock has not been measured."
        ),
        estimated_minutes=None,
        alternatives=("ism",),
    )
