"""Input checks shared by public ranking helpers."""

import math
from numbers import Real
from typing import Any, Mapping


_FINISHED = {"completed", "complete", "success", "succeeded", "done", "designed"}


def finite_real(value: Any, name: str, *, nonnegative: bool = False, positive: bool = False) -> Real:
    """Require a finite JSON-style real number without coercing strings or booleans."""
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(f"{name} must be a finite number")
    try:
        number = float(value)
    except (OverflowError, TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a finite number") from exc
    if not math.isfinite(number):
        raise ValueError(f"{name} must be a finite number")
    if nonnegative and value < 0:
        raise ValueError(f"{name} must be nonnegative")
    if positive and value <= 0:
        raise ValueError(f"{name} must be positive")
    return value


def candidate_score(candidate: Mapping[str, Any], metric: str, index: int) -> Real:
    """Validate a completed candidate and its required ranking metric."""
    label = f"candidate[{index}]"
    if not isinstance(candidate, Mapping):
        raise ValueError(f"{label} must be an object")
    for flag in ("success", "is_error", "isError"):
        if flag in candidate and not isinstance(candidate[flag], bool):
            raise ValueError(f"{label}.{flag} must be a boolean")
    if candidate.get("success") is False or candidate.get("is_error") is True or candidate.get("isError") is True:
        raise ValueError(f"{label} is marked unsuccessful")
    if candidate.get("error") not in (None, ""):
        raise ValueError(f"{label} has error: {candidate['error']}")
    if "status" in candidate:
        status = candidate["status"]
        if not isinstance(status, str) or status.strip().lower() not in _FINISHED:
            raise ValueError(f"{label} is not completed (status={status!r})")
    if metric not in candidate:
        raise ValueError(f"{label} is missing {metric}")
    for field in ("start_score", "final_score", "improvement", "target_mean", "background_mean"):
        if field in candidate:
            finite_real(candidate[field], f"{label}.{field}")
    return candidate[metric]
