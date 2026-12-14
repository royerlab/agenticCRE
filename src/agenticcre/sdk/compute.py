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

import importlib.util
import os
import platform
import shlex
import sys
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import agenticcre
from agenticcre.sdk.environment import (
    detect_node_type,
    has_gpu_available,
    is_slurm_available,
)

# Greedy ISM on an A40, 100 iterations, 200 bp element, from the per-call
# timings of an earlier pilot. Real runs that produced real designs.
_ISM_GPU_MINUTES = 16.0

# Ledidi on a GPU is still NOT QUOTED. The 0.8 min figure that circulates (and
# that an earlier version of this file quoted) comes from probes taken BEFORE
# the edit-penalty fix, when every Ledidi call returned the input sequence
# unchanged. It times a no-op, so it is not a speed anchor for a run that
# actually edits.
#
# Post-fix GPU runs now exist (issue #517, NVIDIA L40S, 160 bp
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

_GRELU_CONSTRAINTS = Path("requirements/validation/grelu-bootstrap.txt")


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
class OptimizerAvailability:
    """What this Python environment could import before a design run.

    A successful import says nothing about model weights or whether an oracle
    call will succeed. A failed import is enough to predict a failure at the
    optimization step. Only that case carries an install command. When no
    probe ran, ``available`` stays ``None`` so the run log makes no claim either way.
    """

    optimizer: str
    available: Optional[bool]
    detail: str
    install_command: Optional[str]
    #: The distributions the probe could not find, in the order it looked for
    #: them. Kept as data rather than only as prose so the caller can word its
    #: own message and the run log records exactly what was absent.
    missing: Tuple[str, ...] = ()

    def to_dict(self) -> Dict[str, Any]:
        """A JSON-serializable record of the import check."""
        return asdict(self)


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
    availability: Optional[OptimizerAvailability] = None


def _ledidi_importable() -> bool:
    """Use the tool's own import check, including its local-clone fallback.

    The tool already memoizes the result and knows where to look for a clone
    configured through LEDIDI_REPO_DIR or configs/paths.yaml. If even the
    tool module fails to import, this process cannot run Ledidi either.
    """
    try:
        from agenticcre.sdk.tools import ledidi_tools

        return ledidi_tools._check_ledidi_available()
    except Exception:
        return False


def _module_discoverable(name: str) -> bool:
    """Is ``name`` installed? Answered without importing it.

    A partially installed or shadowed module can raise rather than return
    ``None`` from the lookup. Read that as absent: this runs on the path to a
    warning, and must never be the thing that ends the run.
    """
    try:
        return importlib.util.find_spec(name) is not None
    except Exception:
        return False


def _missing_ledidi_runtime() -> Tuple[str, ...]:
    """Which halves of the Ledidi runtime are absent, in the order probed.

    The optimizer needs two packages, not one. ``ledidi_tools`` imports
    ``ledidi`` for the optimizer itself and ``grelu.sequence.format`` for the
    base order and the one-hot encoding, on the same call path. Probing only
    the first would let a bare ``pip install ledidi`` -- or a LEDIDI_REPO_DIR
    clone, which is what docs/reference/DATA.md documents -- pass this check
    and still fail at the optimization step, after the spend. That is the
    failure #629 reports, one package further along.

    gReLU is checked by spec lookup, not import: importing it pulls in torch,
    and this runs on every `agenticcre design` start.
    """
    missing = []
    if not _ledidi_importable():
        missing.append("ledidi")
    if not _module_discoverable("grelu"):
        missing.append("grelu")
    return tuple(missing)


def _grelu_checkout() -> Optional[Path]:
    """Locate the source checkout only if it contains the validation pins."""
    root = Path(agenticcre.__file__).resolve().parents[2]
    return root if (root / _GRELU_CONSTRAINTS).is_file() else None


def optimizer_install_command(optimizer: str) -> Optional[str]:
    """Give the install command for a missing optimizer in this environment.

    A checkout has validation constraints that keep the resolver on the tested
    torch version. A wheel does not ship those files. A uv environment can
    also lack the pip module, in which case target this interpreter explicitly.
    """
    if optimizer != "ledidi":
        return None

    if _module_discoverable("pip"):
        installer = "python -m pip install"
    else:
        installer = f"uv pip install --python {shlex.quote(sys.executable)}"

    root = _grelu_checkout()
    if root is None:
        return f"{installer} 'agenticcre[ledidi]'"
    cwd = Path.cwd()
    constraints = root / _GRELU_CONSTRAINTS
    if constraints.is_relative_to(cwd):
        constraints = constraints.relative_to(cwd)
    # Outside the checkout root, -e . would install a different project.
    editable = shlex.quote(f"{'.' if root == cwd else root}[ledidi]")
    return f"{installer} -c {shlex.quote(str(constraints))} -e {editable}"


def check_optimizer_available(optimizer: str) -> OptimizerAvailability:
    """Report import failures we can detect before spending on the language model.

    The probe runs in the current interpreter. It loads no checkpoint and makes
    no prediction about the environment on a remote SLURM node.
    """
    if optimizer == "ledidi":
        missing = _missing_ledidi_runtime()
        if not missing:
            return OptimizerAvailability(
                optimizer=optimizer,
                available=True,
                detail="The ledidi optimizer runtime (ledidi + gReLU) is importable here.",
                install_command=None,
            )
        return OptimizerAvailability(
            optimizer=optimizer,
            available=False,
            # One sentence, because `recommend_optimizer` appends this to the
            # `reason` the agent is shown. The packaging advice and the command
            # belong to the CLI, which prints them locally.
            detail=(
                f"The {optimizer} optimizer runtime is not importable in this "
                f"environment (missing: {', '.join(missing)}), so this run would fail "
                "at the optimization step after the language-model spend is paid."
            ),
            install_command=optimizer_install_command(optimizer),
            missing=missing,
        )
    if optimizer == "ism":
        # ISM lives in this repo. Its oracle runtime is separate from #629,
        # and claiming it is present without checking would repeat the mistake.
        return OptimizerAvailability(optimizer, None, "ISM's runtime was not probed here.", None)
    return OptimizerAvailability(optimizer, None, "unknown optimizer", None)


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
    """Pick the optimizer that fits the hardware and report its import status.

    The returned ``optimizer`` is a valid value for the
    ``AGENTICCRE_DEFAULT_OPTIMIZER`` lever, so it can be fed straight into
    ``prompts.resolve_default_optimizer``. A missing Ledidi install does not
    make ISM affordable on a CPU. Keep the hardware choice and record the
    import result beside it, so the caller can say so before the first
    language-model call.

    ``reason`` names the gap but NOT the install command. This string is
    rendered verbatim into the agent's COMPUTE ENVIRONMENT prompt block
    (``prompts.get_compute_environment_block``), and the command carries an
    absolute interpreter path on a ``uv`` venv -- a local filesystem path that
    has no business travelling to the model API. The command lives on
    ``availability.install_command``, which the CLI prints locally.
    """
    recommendation = _hardware_recommendation(profile)
    availability = check_optimizer_available(recommendation.optimizer)
    reason = recommendation.reason
    if availability.available is False:
        reason += " " + availability.detail
    return replace(recommendation, reason=reason, availability=availability)


def _hardware_recommendation(profile: ComputeProfile) -> OptimizerRecommendation:
    """Choose by hardware cost alone, before checking the local installation."""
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
