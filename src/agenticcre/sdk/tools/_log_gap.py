"""One log_gap definition for the Decima tool layer.

This repo already carried the natural-log form, epsilon 0.1, in three places:
the optimizer's objective cascade (``zebrafish_decima_tools.py:1386`` and its
``_compute_objective`` at ``:1702``), the Pareto ranker
(``pareto_tools.py:80``) and the interpretation report
(``sdk/result.py:1183``). ``decima_predict`` published a fourth number under
the same key name -- ``log2(T/B)`` with epsilon 1e-8 -- so a predict result
could not be compared against an optimizer ``best_score``.

This module exists so the tool layer calls ONE copy instead of adding a fifth
inline expression. It does not remove the three existing sites; unifying those
is the shared-scorer work tracked separately (D12).

Not reusable from ``ledidi_tools.py:92``: that expression is a torch tensor and
is NEGATED, because Ledidi minimises a loss.
"""

from typing import Union

import numpy as np

# The optimizer's ratio_epsilon default (zebrafish_decima_tools.py:798, :1687).
LOG_GAP_EPSILON = 0.1

Number = Union[float, int, "np.floating"]


def log_gap(
    target_mean: Number,
    background_mean: Number,
    epsilon: float = LOG_GAP_EPSILON,
) -> float:
    """ln(T + eps) - ln(B + eps): the optimizer's log_gap objective.

    Args:
        target_mean: Mean predicted activity over the target heads.
        background_mean: Mean predicted activity over the background heads.
        epsilon: Stability offset. Defaults to the optimizer's 0.1; pass the
            caller's own ``ratio_epsilon`` if it differs from the default.

    Returns:
        The log-space gap as a plain float.
    """
    return float(
        np.log(float(target_mean) + epsilon)
        - np.log(float(background_mean) + epsilon)
    )
