"""Specificity objectives for CREsted in-silico evolution (ISE).

Pure NumPy. No crested/Keras import. Each objective matches the CREsted
EnhancerOptimizer contract:

    optimize_func(mutated_predictions, original_prediction, target, **kwargs) -> int

returning the row index (into mutated_predictions) of the winning mutant for one
ISE round. original_prediction is unused: selecting the mutant with the max
absolute gap each round is equivalent to greedy hill-climbing on the gap, because
every candidate is a single-mutation neighbour of the same current sequence.

T = mean over target column(s); B = mean over off-target columns. When
off_target_idx is None, off-targets default to every class except the target(s).
"""
from __future__ import annotations

from typing import Any, Sequence, Union

import numpy as np

Target = Union[int, Sequence[int], "np.ndarray"]


def _resolve_indices(n_classes, target, off_target_idx):
    if np.isscalar(target):
        tgt = [int(target)]
    else:
        tgt = [int(t) for t in np.asarray(target).ravel().tolist()]
    tgt_set = set(tgt)
    if off_target_idx is None:
        off = [j for j in range(n_classes) if j not in tgt_set]
    else:
        # The target column(s) are ALWAYS excluded from the off-target set,
        # even when an explicit off list is supplied, so the gap never counts a
        # target class on both sides (design spec section 3).
        off = [int(o) for o in off_target_idx if int(o) not in tgt_set]
    if not off:
        raise ValueError("off-target set is empty; cannot compute a specificity gap")
    return tgt, off


def _gap_components(mutated_predictions, target, off_target_idx):
    preds = np.asarray(mutated_predictions, dtype=float)
    if preds.ndim != 2:
        raise ValueError(
            f"mutated_predictions must be 2D (n_mutants, n_classes); got shape {preds.shape}"
        )
    tgt, off = _resolve_indices(preds.shape[1], target, off_target_idx)
    target_mean = preds[:, tgt].mean(axis=1)
    off_mean = preds[:, off].mean(axis=1)
    return target_mean, off_mean


def simple_gap(mutated_predictions, original_prediction=None, target=0, off_target_idx=None, **_):
    """Pick the mutant maximizing mean(target) - mean(off)."""
    target_mean, off_mean = _gap_components(mutated_predictions, target, off_target_idx)
    return int(np.argmax(target_mean - off_mean))


def log_gap(mutated_predictions, original_prediction=None, target=0, off_target_idx=None, eps=1e-6, **_):
    """Pick the mutant maximizing log(mean(target)+eps) - log(mean(off)+eps)."""
    target_mean, off_mean = _gap_components(mutated_predictions, target, off_target_idx)
    score = np.log(np.clip(target_mean, 0.0, None) + eps) - np.log(np.clip(off_mean, 0.0, None) + eps)
    return int(np.argmax(score))


OPTIMIZERS = {"simple_gap": simple_gap, "log_gap": log_gap}

__all__ = ["simple_gap", "log_gap", "OPTIMIZERS"]
