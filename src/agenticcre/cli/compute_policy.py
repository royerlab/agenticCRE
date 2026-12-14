"""Turn probed hardware into the optimizer lever, before the prompt is built.

The lever is ``AGENTICCRE_DEFAULT_OPTIMIZER``. It has to be set before the
agent's prompt is constructed, because the prompt is the only thing that
actually routes the optimizer. The tool list does not gate anything: agents run
under ``bypassPermissions`` with ``disallowed_tools`` unset and have been
observed calling off-allowlist tools. See
``docs/reference/optimizer-routing-map.md``.

Precedence, highest first:

1. An explicit ``--optimizer`` flag. The benchmark needs this to force one
   optimizer onto hardware that would otherwise pick the other.
2. An ``AGENTICCRE_DEFAULT_OPTIMIZER`` already in the environment. This is the
   documented lever and the probe must not clobber it.
3. The probe.

An unrecognised value raises rather than falling back. A typo that quietly runs
the 16-minute optimizer instead of the 0.8-minute one is the exact failure the
lever exists to prevent.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Dict, Optional

from agenticcre.sdk.compute import (
    ComputeProfile,
    OptimizerAvailability,
    OptimizerRecommendation,
    check_optimizer_available,
    probe_compute,
    recommend_optimizer,
)
from agenticcre.sdk.prompts import DEFAULT_OPTIMIZER_ENV, resolve_default_optimizer

#: Accepted ``--optimizer`` values. "auto" defers to the probe.
OPTIMIZER_CHOICES = ("auto", "ism", "ledidi")


@dataclass(frozen=True)
class ComputeDecision:
    """What was pinned, why, and on what hardware."""

    optimizer: str          # "ism" or "ledidi"
    source: str             # "flag", "environment" or "probe"
    reason: str
    profile: ComputeProfile
    recommendation: OptimizerRecommendation
    availability: OptimizerAvailability

    def to_dict(self) -> Dict[str, Any]:
        return {
            "optimizer": self.optimizer,
            "optimizer_available": self.availability.available,
            "optimizer_missing": list(self.availability.missing),
            "install_command": self.availability.install_command,
            "source": self.source,
            "reason": self.reason,
            "profile": self.profile.to_dict(),
            "recommended": self.recommendation.optimizer,
            "estimated_minutes": self.recommendation.estimated_minutes,
        }

    def summary_line(self) -> str:
        """One line for the console, naming the deciding fact."""
        est = self.recommendation.estimated_minutes
        budget = f", ~{est:.0f} min/optimization" if est is not None else ""
        return f"Optimizer: {self.optimizer} (from {self.source}{budget})"

    def preflight_warning(self) -> Optional[str]:
        """Warn only about a failed import of the optimizer this run will use.

        Worded here rather than taken from ``availability.detail``, which goes
        to the model: this copy names the extra and ends with the command, and
        the command must be the last line so it can be copied unchanged.

        Plain text, no Rich markup. Rich would read ``[ledidi]`` in the command
        as a style tag. The caller escapes it.
        """
        if self.availability.available is not False:
            return None
        missing = ", ".join(self.availability.missing) or "the runtime"
        return (
            f"Warning — the {self.optimizer} optimizer runtime is incomplete in this "
            f"environment (missing: {missing}).\n"
            "The run would reach the optimization step and fail there, after the "
            "language-model spend is already paid.\n"
            "Install it first (the ledidi extra pulls gReLU 1.1.0, which supplies both "
            "halves; gReLU is a large dependency, which is why the dev extra omits it):\n"
            f"{self.availability.install_command}"
        )


def apply_compute_policy(
    optimizer_flag: str = "auto",
    profile: Optional[ComputeProfile] = None,
) -> ComputeDecision:
    """Probe the machine, pin the optimizer lever, and report what was decided.

    Args:
        optimizer_flag: the ``--optimizer`` value; "auto" defers to the probe.
        profile: an already-measured profile. Tests pass one; callers do not.

    Returns:
        The decision, including the profile, for the run log.

    Raises:
        ValueError: the flag or the environment variable is unrecognised.
    """
    if profile is None:
        profile = probe_compute()
    recommendation = recommend_optimizer(profile)

    flag = (optimizer_flag or "auto").strip().lower()
    if flag not in OPTIMIZER_CHOICES:
        raise ValueError(
            f"--optimizer={optimizer_flag!r} is not recognised; "
            f"use one of {', '.join(OPTIMIZER_CHOICES)}"
        )

    preexisting = os.environ.get(DEFAULT_OPTIMIZER_ENV, "").strip()

    if flag != "auto":
        optimizer = resolve_default_optimizer(flag)
        source = "flag"
        reason = f"--optimizer={flag} was given explicitly, overriding the probe."
    elif preexisting:
        # Raises on a typo rather than silently reverting to ISM.
        optimizer = resolve_default_optimizer(preexisting)
        source = "environment"
        reason = (
            f"{DEFAULT_OPTIMIZER_ENV}={preexisting!r} was already set, "
            "so the probe was not used."
        )
    else:
        optimizer = recommendation.optimizer
        source = "probe"
        reason = recommendation.reason

    # Set it explicitly even for ISM, so the run records which optimizer was in
    # force rather than relying on the lever's default.
    os.environ[DEFAULT_OPTIMIZER_ENV] = optimizer

    return ComputeDecision(
        optimizer=optimizer,
        source=source,
        reason=reason,
        profile=profile,
        recommendation=recommendation,
        availability=check_optimizer_available(optimizer),
    )
