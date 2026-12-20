"""
Ledidi Tool Wrappers for Claude Agent SDK Integration.

This module provides gradient-based sequence editing using Ledidi.
Ledidi is significantly faster than ISM (in silico mutagenesis) because
it uses gradients to make multiple edits simultaneously rather than
testing each mutation individually.

Key components:
1. Tool functions: ledidi_edit, ledidi_optimize
2. Tool schemas: LEDIDI_TOOL_SCHEMAS for Anthropic API
3. Tool dispatcher: handle_tool_call() for routing tool calls

How Ledidi works:
- Optimizes a continuous weight matrix W via gradient descent
- Uses Gumbel-Softmax reparameterization to sample discrete sequences
- Loss = output_loss (prediction vs target) + input_loss (edit count penalty)
- ~10x faster than greedy ISM since multiple edits happen per gradient step

Usage:
    from agenticcre.sdk.tools.ledidi_tools import (
        ledidi_edit,
        ledidi_optimize,
        LEDIDI_TOOL_SCHEMAS,
        handle_tool_call
    )

    # Direct function call
    result = ledidi_edit(
        sequence="ATCGATCG...",
        target_celltype="myotome",
        timepoint="16hpf"
    )

    # Via dispatcher (for API integration)
    result = handle_tool_call("ledidi_edit", {"sequence": "ATCGATCG..."})

References:
- Schreiber J, Lu Y, Noble W. "Ledidi: Designing genomic edits that induce
  functional activity" (2020). https://github.com/jmschrei/ledidi
"""

import json
import os
import sys
import warnings
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple, TYPE_CHECKING, Union
import numpy as np

if TYPE_CHECKING:
    # `torch` is imported lazily inside each function so the module stays
    # importable without a torch install. The forward-ref annotations
    # `'torch.Tensor'` on the helpers below still need the name to resolve for
    # flake8 (F821) and type checkers. Same pattern as coda_tools (PR #174).
    import torch

from agenticcre.data import paths
from agenticcre.construct.reporter_import import (
    CASSETTE_LEDIDI_SCORES,
    reporter_cassette_from_env,
    resolve_cassette_ledidi_objective,
)
from agenticcre.sdk.tools._opt_cap import clamp_opt_iterations, clamp_opt_inits
from agenticcre.sdk.tools._fs_names import _fs_token

# Path to local ledidi installation (env / configs/paths.yaml; may be None)
LEDIDI_PATH = paths.resolve("ledidi_repo")

# Lazy imports to avoid loading heavy dependencies at module import
_ledidi_available: Optional[bool] = None
_decima_model: Optional[Any] = None


# ---------------------------------------------------------------------------
# One-hot channel order
# ---------------------------------------------------------------------------
# The order comes from gReLU, which encodes every tensor this module optimizes.
# It is never restated as a literal here: a local copy is what allowed the
# decode to drift to A,T,C,G while the oracle read A,C,G,T, corrupting 155 of
# 200 positions on every round trip.
#
# gReLU is imported lazily (it pulls in torch), so `_BASES` and `_BASE_TO_INDEX`
# resolve through the module __getattr__ below rather than at import time.

def _base_order() -> Tuple[List[str], Dict[str, int]]:
    """gReLU's standard base order and its base-to-channel map."""
    from grelu.sequence.format import BASE_TO_INDEX_HASH, STANDARD_BASES

    bases = list(STANDARD_BASES)
    return bases, {b: int(BASE_TO_INDEX_HASH[b]) for b in bases}


def __getattr__(name: str) -> Any:
    """Resolve the gReLU-derived channel-order constants on first access."""
    if name == "_BASES":
        return _base_order()[0]
    if name == "_BASE_TO_INDEX":
        return _base_order()[1]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def _check_ledidi_available() -> bool:
    """Check if ledidi package is available (installed or local)."""
    global _ledidi_available
    if _ledidi_available is None:
        try:
            import ledidi
            _ledidi_available = True
        except ImportError:
            # Try adding local path
            if LEDIDI_PATH and LEDIDI_PATH not in sys.path:
                sys.path.insert(0, LEDIDI_PATH)
            try:
                import ledidi
                _ledidi_available = True
            except ImportError:
                _ledidi_available = False
    return _ledidi_available


# ---------------------------------------------------------------------------
# Guarded log arithmetic
# ---------------------------------------------------------------------------
# WHY THIS EXISTS. Both log_gap sites in this module took a raw log of
# ``mean + ratio_epsilon``: the differentiable one in ``_neg_specificity`` and
# the reporting one in ``_score``. Decima heads are unconstrained reals, so that
# argument can be zero or negative, and the wet-lab batch runs at ratio_epsilon 0,
# where there is no additive cushion left at all. Measured on this tree before
# the guard landed (torch 2.6.0, numpy 1.26.4):
#
#   _score, np.log:            T=+0.500 B= 0.000 -> +inf, RuntimeWarning
#                              T=+0.000 B=+0.500 -> -inf, RuntimeWarning
#                              T=-0.010 B=+0.500 ->  nan, RuntimeWarning
#   _neg_specificity, torch.log:
#                              T=+0.500 B= 0.000 -> -inf, NO warning
#                              T=-0.010 B=+0.500 ->  nan, NO warning
#
# The torch branch is the sharper hazard, and it was measured rather than
# assumed: with T=-0.01, B=0.5 the forward loss was nan, the squared error
# against y_bar was nan, and after ``backward()`` BOTH ``d/dT`` and ``d/dB``
# were nan, with zero warnings emitted across the whole forward and backward.
# That nan reaches Ledidi's weight matrix and destroys the run silently.
#
# WHAT IS REUSED. The floor value, the reason vocabulary and the "a floored
# term is not a measurement" contract are NOT reinvented here. They come from
# ``tools.zebrafish_decima_tools``, the guard the objective path already uses.
# That module imports cleanly from this one (measured: no circular import).
#
# WHY THE TORCH BRANCH STILL NEEDS ITS OWN WRAPPER, rather than calling
# ``_log_guarded`` directly. Two measured reasons, not a preference:
#   1. ``_log_guarded`` ends in ``np.log(argument)``. On a grad-carrying tensor
#      that raises ``RuntimeError: Can't call numpy() on Tensor that requires
#      grad``, so it cannot run on this branch at all.
#   2. ``_log_guarded`` is a SCALAR guard (``if np.isfinite(argument) and
#      float(argument) > 0``). ``_neg_specificity`` receives ``(batch, 1)``
#      tensors -- batch_size defaults to 2 in ``ledidi_edit`` and 16 in
#      ``ledidi_optimize`` -- so the guard has to be elementwise.
# ``_torch_log_guarded`` therefore imports the SAME floor constant and derives
# every reason string by calling ``_log_guarded`` itself on the offending
# value, so the two branches cannot drift apart on vocabulary.


def _torch_log_guarded(argument, role: str):
    """``torch.log(argument)``, elementwise-guarded and differentiable.

    Args:
        argument: Tensor the log is taken OF, epsilon already added. Passed
            pre-summed so the guard cannot change the dtype or the rounding of
            the caller's own ``mean + epsilon``.
        role: "target" or "background" -- names which side of a gap this is.

    Returns:
        (log tensor, reason). ``reason`` is None when every element was finite
        and strictly positive, and the tensor is then bit-for-bit
        ``torch.log(argument)``. Otherwise each bad element carries
        ``log(LOG_ARGUMENT_FLOOR)`` -- finite, never nan, never infinite -- and
        ``reason`` names the distinct defects, joined by "+" exactly as
        ``_log_gap_guarded`` joins them.

    The argument is sanitised BEFORE the log rather than after. The obvious
    ``torch.where(ok, torch.log(x), floor)`` still evaluates ``log(x)`` on the
    bad elements, and backward multiplies that branch's gradient by zero --
    which is nan for ``0 * nan``. Measured at ``x = 0.0``: the single-where
    form returned the right value with a nan gradient, the sanitise-first form
    returned the same value with a gradient of exactly 0.0.
    """
    import torch

    from agenticcre.tools.zebrafish_decima_tools import (
        LOG_ARGUMENT_FLOOR,
        _log_guarded,
    )

    ok = torch.isfinite(argument) & (argument > 0)
    if bool(ok.all()):
        return torch.log(argument), None

    safe = torch.where(ok, argument, torch.ones_like(argument))
    floor = torch.full_like(argument, float(np.log(LOG_ARGUMENT_FLOOR)))
    value = torch.where(ok, torch.log(safe), floor)

    # Name the defect with the numpy guard's OWN code, so a reason string can
    # never mean one thing on the torch branch and another on the numpy branch.
    bad = argument.detach().reshape(-1)[(~ok).reshape(-1)]
    reasons = sorted({_log_guarded(float(v), role)[1] for v in bad})
    return value, "+".join(reasons)


def _join_guard_reasons(target_reason, background_reason):
    """Join a target-side and a background-side reason, or None if both clean.

    Mirrors ``_log_gap_guarded``: when both sides are degenerate the reason
    names both, because "the background was zero" and "both means were zero"
    are different failures.
    """
    if target_reason and background_reason:
        return f"{target_reason}+{background_reason}"
    return target_reason or background_reason


def _warn_dropped_guard(reason: str, where: str) -> None:
    """Make a discarded guard reason audible on the legacy return signature.

    A caller that does not ask for the reason still gets a floored number. The
    whole defect being fixed here is a wrong number nobody is told about, so the
    legacy path warns instead of going quiet.
    """
    warnings.warn(
        f"{where}: log_gap argument was floored ({reason}); the returned score "
        f"is a substitute, not a measurement. Pass return_guard=True to read "
        f"the reason and carry it into the structured result.",
        RuntimeWarning,
        stacklevel=3,
    )


def _neg_specificity(target_mean, bg_mean, objective_mode="simple",
                     ratio_epsilon=0.1, return_guard=False):
    """Negative specificity to MINIMIZE (lower loss = more target-specific).

    ``target_mean`` / ``bg_mean`` are (differentiable) tensors: the mean predicted
    activity in the target cell type and across the background set.

    - ``"simple"``  -> ``-(T - B)``                        (legacy default)
    - ``"log_gap"`` -> ``-(log(T + eps) - log(B + eps))``  (matches the ISM/FastSeqProp
      benchmark objective so Ledidi can be compared head-to-head)

    Both logs are guarded (see ``_torch_log_guarded``). A well-conditioned call
    is bit-for-bit what it was before the guard.

    Args:
        return_guard: When True, return ``(loss, reason)`` instead of ``loss``.
            ``reason`` is None when nothing was floored. When False and the
            floor DID fire, a ``RuntimeWarning`` is raised rather than losing
            the reason.
    """
    if objective_mode == "log_gap":
        t_log, t_reason = _torch_log_guarded(target_mean + ratio_epsilon, "target")
        b_log, b_reason = _torch_log_guarded(bg_mean + ratio_epsilon, "background")
        value = -(t_log - b_log)
        reason = _join_guard_reasons(t_reason, b_reason)
    elif objective_mode == "simple":
        value, reason = -(target_mean - bg_mean), None
    else:
        raise ValueError(
            f"unknown objective_mode: {objective_mode!r} (use 'simple' or 'log_gap')"
        )

    if return_guard:
        return value, reason
    if reason is not None:
        _warn_dropped_guard(reason, "_neg_specificity")
    return value


def _get_decima_model():
    """Get the Decima model for use with Ledidi."""
    global _decima_model
    if _decima_model is None:
        from agenticcre.sdk.tools.decima_tools import get_tools_instance
        tools = get_tools_instance()
        tools._load_model()
        _decima_model = tools.model
    return _decima_model


def _sequence_to_onehot(sequence: str) -> "np.ndarray":
    """
    Convert DNA sequence to one-hot encoding in gReLU's channel order.

    Matches ``grelu.sequence.format.strings_to_one_hot`` channel for channel, so
    a tensor built here can be compared against one built there.

    Args:
        sequence: DNA sequence string (A, C, G, T; anything else is ambiguous)

    Returns:
        One-hot encoded array of shape (1, 4, len(sequence))
    """
    import numpy as np

    _, base_to_index = _base_order()
    seq_len = len(sequence)
    onehot = np.zeros((1, 4, seq_len), dtype=np.float32)

    for i, base in enumerate(sequence.upper()):
        if base in base_to_index:
            onehot[0, base_to_index[base], i] = 1.0
        else:
            # For ambiguous bases (N), use uniform distribution
            onehot[0, :, i] = 0.25

    return onehot


def _onehot_to_sequence(onehot: "np.ndarray") -> str:
    """
    Convert one-hot encoding back to DNA sequence, in gReLU's channel order.

    Inverse of both ``_sequence_to_onehot`` and gReLU's
    ``strings_to_one_hot``. The channel order is read from gReLU rather than
    restated, so decode cannot drift away from the order the oracle expects.

    Args:
        onehot: One-hot encoded array of shape (1, 4, seq_len) or (4, seq_len)

    Returns:
        DNA sequence string
    """
    import numpy as np

    bases, _ = _base_order()

    # Handle different input shapes
    if len(onehot.shape) == 3:
        onehot = onehot[0]  # Remove batch dimension

    # Get argmax at each position
    indices = np.argmax(onehot, axis=0)
    return ''.join(bases[i] for i in indices)


def _build_model_mask(
    window_size: int,
    tss_offset: int,
    element_length: int,
    cargo_length: int = 0,
    minimal_promoter_length: int = 0,
) -> "torch.Tensor":
    """Mask channel marking the whole insert, at the scaffold's own placement.

    READ OUT of ``assemble_scaffolded_window`` (via ``scaffold_layout``), which
    is what the scoring path uses, rather than recomputed here. Two earlier
    versions of this arithmetic disagreed with the scorer in turn: marking only
    the element left 717 positions of the EBFP cargo unmasked, and marking from
    ``tss_offset`` put the whole insert 129 bp downstream of where a
    promoter-anchored scaffold places it.

    Only lengths matter for a mask, so the promoter and cargo are supplied as
    lengths and stood in for by placeholder bases.

    Returns:
        (1, window_size) float tensor, 1.0 across the insert and 0.0 elsewhere.
    """
    import torch

    from agenticcre.tools.zebrafish_decima_tools import scaffold_layout

    _, _, mask = scaffold_layout(
        element_length,
        "C" * minimal_promoter_length,
        "G" * cargo_length,
        tss_offset,
        window_size,
    )
    return torch.as_tensor(mask, dtype=torch.float32).reshape(1, window_size)


def _build_position_lock(
    x: "torch.Tensor",
    lock_value: float = -1000.0,
    editable: Optional[Tuple[int, int]] = None,
) -> "torch.Tensor":
    """Additive logit weights that pin every position outside ``editable``.

    Ledidi samples ``softmax((log(X + eps) + W) / tau)`` over the base axis.
    Softmax is shift-invariant, so adding the same constant to all four bases at
    a position changes nothing: the previous ``initial_weights[:, :, :offset] =
    -1000`` was inert, measured at ``max|delta p| = 2.4e-07``. A lock has to
    penalize only the bases the position does NOT currently hold.

    Args:
        x: (batch, 4, length) one-hot tensor giving each position's original base.
        lock_value: Additive penalty for non-original bases. Large and finite;
            ``-inf`` produces NaN during backprop.
        editable: Half-open ``(start, end)`` span left free. ``None`` locks all.

    Returns:
        Additive weight tensor shaped like ``x``.
    """
    import torch

    # Penalize every base that is not the position's original base.
    weights = torch.where(
        x > 0.5, torch.zeros_like(x), torch.full_like(x, float(lock_value))
    )
    if editable is not None:
        start, end = editable
        weights[:, :, start:end] = 0.0
    return weights


#: The variable every auto-named trajectory CSV is written under. Unset,
#: the name is relative and lands wherever the MCP server was started.
TRAJECTORY_OUTPUT_DIR_ENV = "AGENTICCRE_SLURM_OUTPUT_DIR"


class _NoTrajectoryDestination(Exception):
    """No caller path and no configured output directory.

    Raised inside the history guard so the trajectory is skipped without
    failing the optimization, and without writing into an arbitrary
    working directory.
    """


def _auto_history_csv(
    stage: str, target_celltype, timepoint, only_when_configured: bool = False,
):
    """A trajectory path for a caller that named none.

    Both fields may be a list, so each goes through ``_fs_token``: a raw
    f-string put the Python repr, brackets and quotes and spaces, into the
    path. The token is a pure function of its argument, so the same request
    always yields the same stage and target part of the name.

    Creates the output directory when the environment names one.

    With ``only_when_configured``, returns None rather than a bare relative
    name when no output directory is set. A relative name is written into
    whichever directory the process happens to be in, which is what #832
    set out to stop.
    """
    out_dir = os.environ.get(TRAJECTORY_OUTPUT_DIR_ENV)
    if not out_dir and only_when_configured:
        return None
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = (
        f"optimization_history_{stage}_"
        f"{_fs_token(target_celltype, fallback='target')}_"
        f"{_fs_token(timepoint, fallback='allstages')}_{timestamp}.csv"
    )
    if not out_dir:
        return filename
    os.makedirs(out_dir, exist_ok=True)
    return os.path.join(out_dir, filename)


#: The series a Ledidi trajectory carries, beside the iteration index.
HISTORY_SERIES = ("input_loss", "output_loss", "total_loss")


def _history_frame(history):
    """``(DataFrame, incomplete)`` for a Ledidi history dict.

    Every series is measured against the length of ``total_loss`` rather
    than handed to pandas as it comes. A real run returns all three of the
    same length. A history that is missing one, or carries one of another
    length, used to reach pandas only when a caller named an output file;
    once the trajectory is written on every call it reaches pandas every
    time, and "All arrays must be of the same length" would fail an
    optimization whose design was already computed.

    ``incomplete`` names each series that did not match and was padded or
    cut, so a reader can tell a padded column from a measured one.
    """
    import pandas as pd

    length = len(history.get("total_loss") or [])
    incomplete = []
    columns = {"iteration": list(range(length))}
    for name in HISTORY_SERIES:
        series = list(history.get(name) or [])
        if len(series) != length:
            incomplete.append(name)
            series = (series + [None] * length)[:length]
        columns[name] = series
    return pd.DataFrame(columns), incomplete


def _score(
    target_mean: float,
    background_mean: float,
    objective_mode: str = "simple",
    ratio_epsilon: float = 0.1,
    return_guard: bool = False,
):
    """Specificity score under the ACTIVE objective, for reporting.

    Previously ``start_score`` and ``final_score`` were hardcoded to ``T - B``
    even when ``log_gap`` drove the optimization, so the returned
    ``improvement`` described a different quantity than the one being maximized.

    Deliberately matches ``ZebrafishDecimaTools._compute_objective`` — natural
    log, epsilon added inside each log — because that is what every other
    optimizer arm is scored with. Three functions named ``log_gap`` disagreed by
    up to 4.07x; this is not a fourth.

    The log_gap branch now runs through ``_log_gap_guarded``, the SAME helper
    the objective path uses, so a non-positive mean yields a finite floored
    score and a reason instead of ``nan`` / ``±inf``. For a finite, strictly
    positive pair the helper performs exactly the two-``np.log`` subtraction it
    replaced, so a well-conditioned score is unchanged bit for bit.

    Args:
        return_guard: When True, return ``(score, reason)`` instead of
            ``score``. ``reason`` is None when nothing was floored. When False
            and the floor DID fire, a ``RuntimeWarning`` is raised rather than
            losing the reason.
    """
    if objective_mode == "log_gap":
        # Imported in-branch: "simple" takes no log, and this module keeps its
        # heavy imports lazy so it stays importable without torch installed.
        from agenticcre.tools.zebrafish_decima_tools import _log_gap_guarded

        gap, reason = _log_gap_guarded(
            target_mean + ratio_epsilon,
            background_mean + ratio_epsilon,
        )
        value = float(gap)
    elif objective_mode == "simple":
        value, reason = float(target_mean - background_mean), None
    else:
        raise ValueError(
            f"unknown objective_mode: {objective_mode!r} (use 'simple' or 'log_gap')"
        )

    if return_guard:
        return value, reason
    if reason is not None:
        _warn_dropped_guard(reason, "_score")
    return value


def _count_edits(original: str, edited: str) -> int:
    """Count number of positions that differ between two sequences."""
    return sum(1 for a, b in zip(original, edited) if a != b)


def _element_input_loss(element_start: int, element_length: int, window_size: int):
    """Ledidi ``input_loss`` that charges edits in the element window only.

    Ledidi calls ``input_loss(X_hat[..., m], X[..., m])`` and then divides by
    ``batch * 2``, so returning the summed absolute difference over the element
    span gives the mean number of edited bases per sampled sequence.

    Restricting the span here rather than inside the oracle wrapper is what
    keeps ``l`` linear. When the penalty was added to the wrapper's output,
    Ledidi squared it together with the specificity residual, multiplying it by
    ``2 * |residual|`` -- about 10x at the default setpoint of 5.0.
    """
    import torch

    def input_loss(x_hat: "torch.Tensor", x_ref: "torch.Tensor") -> "torch.Tensor":
        if x_hat.shape[-1] != window_size:
            raise ValueError(
                f"element edit penalty expects the full {window_size} bp window, "
                f"got {x_hat.shape[-1]}; an input_mask would misalign the slice"
            )
        span = slice(element_start, element_start + element_length)
        return (x_hat[:, :, span] - x_ref[:, :, span]).abs().sum()

    return input_loss


class LedidiError(RuntimeError):
    """A Ledidi run did not produce a usable design."""


# Measured per-substitution effect, by objective_mode. Source: DanioDecima at
# pIGLET14a, 24 random single substitutions in a 200 bp cartilage element at
# 5dpf. The same measurement is quoted in ledidi_edit's docstring under `l`.
# A mode absent from this table gets the message without the scale sentence,
# because a number invented for it would read exactly like a measured one.
MEASURED_SUBSTITUTION_EFFECT = {
    "simple": 1.6e-05,
    "log_gap": 1.6e-04,
}

DEFAULT_EDIT_PENALTY = 0.001


def _zero_edit_message(iterations, l, objective_mode):
    """The error an agent reads when Ledidi returns the input unchanged.

    It has to carry a NUMBER, not a direction. The previous wording said l
    must be "well below the specificity one base substitution can buy", which
    states the criterion against a quantity the caller cannot see. An agent
    read that correctly, identified `l`, and moved it from 10 to 3 -- still
    about 187,000x the mean effect of one substitution -- then spent another
    640 s to be told the same thing. Issue #804.

    The anchor is the ratio to the default, because that needs no theory. The
    per-substitution scale explains WHY the penalty is hopeless and is the
    wrong thing to aim at: the default of 0.001 is itself 62x that scale and
    works, since a reachable gain of about 1.1 over 150 edits is 0.0073 per
    edit, roughly 460x what one random substitution moves.

    max_iter is named as NOT a remedy. The old text offered it, and it cannot
    help when the unchanged sequence is the objective's true optimum.
    """
    parts = [
        f"Ledidi made no edits in {iterations} iterations: the returned "
        f"sequence is byte-identical to the input. The edit penalty "
        f"l={l} is charged per edited base in the units of "
        f"{objective_mode!r}"
    ]
    if l > 0:
        parts.append(
            f", and it is {l / DEFAULT_EDIT_PENALTY:,.0f}x the default of "
            f"{DEFAULT_EDIT_PENALTY}"
        )
    parts.append(". ")

    effect = MEASURED_SUBSTITUTION_EFFECT.get(objective_mode)
    if effect is not None:
        parts.append(
            f"For scale, one random substitution moves {objective_mode!r} by "
            f"about {effect:g} (measured: DanioDecima at pIGLET14a, 24 "
            f"substitutions in a 200 bp element), so at l={l} no edit can pay "
            f"for itself and the unchanged sequence is the objective's true "
            f"optimum. "
        )
    parts.append(
        f"Set l={DEFAULT_EDIT_PENALTY}, or 0.0 for no compactness pressure. "
        f"Raising max_iter will not help. Pass allow_zero_edits=True only if "
        f"a no-op is an acceptable answer."
    )
    return "".join(parts)


class LedidiZeroEditError(LedidiError):
    """Ledidi returned the input sequence byte for byte.

    Raised instead of returned. A returned ``{"error": ...}`` dict is what let
    eight zero-edit calls across two runs be recorded as ``success=True`` /
    ``is_error=False``, so a total optimizer failure read as a clean run.
    """


# =============================================================================
# TOOL FUNCTIONS
# =============================================================================

def _resolve_scaffold(cargo_seq, minimal_promoter_seq, verbose=False):
    """Fill in the default reporter scaffold when the caller named neither part.

    Returns ``(cargo_seq, minimal_promoter_seq, source)``. ``source`` is
    ``'default_scaffold'`` when the registry default was applied and
    ``'caller'`` when it was not.

    ``decima_optimize`` applies this same rule at ``decima_tools.py``: the
    realistic scaffold is used unless the caller names a cargo, in which case
    the minimal promoter is dropped too, because half a scaffold is a third
    construct that nothing was measured on.

    ``ledidi_edit`` defaulted both arguments to a bare element, which is the
    regime where the edit penalty exceeds the whole objective. That is issue
    #517's zero-edit result, measured on two GPU scheduler jobs.
    """
    if cargo_seq is not None or minimal_promoter_seq is not None:
        return cargo_seq, minimal_promoter_seq, "caller"

    from agenticcre.construct import build_scaffold
    scaffold = build_scaffold()
    if verbose:
        print(
            f"Using realistic scaffold: {scaffold.minimal_promoter.full_name} "
            f"+ {scaffold.fp.name} + SV40 polyA "
            f"(minP {len(scaffold.minimal_promoter_seq)}bp, "
            f"cargo {len(scaffold.transcript_body)}bp)"
        )
    return (
        scaffold.transcript_body,
        scaffold.minimal_promoter_seq,
        "default_scaffold",
    )


def ledidi_edit(
    sequence: str,
    target_celltype: str,
    timepoint: str = "16hpf",
    target_activity: Optional[float] = None,
    max_edits: Optional[int] = None,
    max_iter: int = 500,
    learning_rate: float = 1.0,
    tau: float = 1.0,
    l: float = 0.001,  # Per-edit penalty, in the units of objective_mode. See below.
    batch_size: int = 2,  # Small batch due to large 524kb genomic context
    early_stopping_iter: int = 100,
    eps: float = 0.01,  # Higher eps=0.01 reduces base flip difficulty (4.6 vs 9.2 logits)
    objective_mode: str = "simple",  # "simple" (T-B) or "log_gap" (log(T+e)-log(B+e))
    ratio_epsilon: float = 0.1,  # epsilon used by the log_gap objective
    target_specificity: float = 5.0,  # setpoint Ledidi drives toward; see y_bar below
    # None for BOTH cargo_seq and minimal_promoter_seq selects the registry
    # default scaffold: beta-globin minimal promoter + mNeonGreen + SV40 polyA,
    # the same one decima_optimize builds. Naming either one turns the default
    # off, so cargo_seq='' with minimal_promoter_seq='' gives a bare element.
    cargo_seq: Optional[str] = None,
    insertion_site: Optional[str] = None,  # registry site name; None = registry default
    minimal_promoter_seq: Optional[str] = None,  # None = whatever the instance carries
    allow_zero_edits: bool = False,  # opt out of the zero-edit guard; see below
    verbose: bool = True,
    output_csv: Optional[str] = None,
    _reporter_cassette: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Edit a DNA sequence using gradient-based optimization (Ledidi).

    Ledidi uses the Gumbel-Softmax trick to make discrete sequence editing
    differentiable. This enables gradient descent to find optimal edits
    much faster than exhaustive search methods like ISM.

    Args:
        sequence: Starting DNA sequence to edit
        target_celltype: Target cell type to optimize for (e.g., 'myotome')
        timepoint: Developmental timepoint (e.g., '16hpf')
        target_activity: Target activity level. If None, maximizes target - background.
        max_edits: Maximum number of edits allowed. If None, no limit.
        max_iter: Maximum gradient descent iterations (default: 500)
        learning_rate: AdamW learning rate on the logit weight matrix
            (default: 1.0). AdamW normalises by the gradient's own scale, so
            this is close to a per-step logit budget; about 4.6 logits separate
            a held base from the alternatives at eps=0.01.
        tau: Gumbel-Softmax temperature. Higher = sharper/more discrete (default: 1.0)
        l: Edit penalty, charged per edited base in the element region, in the
            units of ``objective_mode``. Passed to Ledidi as its linear
            ``input_loss`` weight, so an edit is worth making when it buys more
            than ``l`` of specificity.

            MEASURED SCALE, DanioDecima at pIGLET14a, 24 random single
            substitutions in a 200 bp element (cartilage element, 5dpf):
            one substitution moves ``simple`` by 1.6e-05 on average
            (max 4.3e-05) and ``log_gap`` by 1.6e-04 (max 4.1e-04).
            The old default of 0.1 therefore charged between 250x and 6000x
            what a single edit can buy, so the zero-edit sequence was the
            objective's true optimum and Ledidi correctly returned it.
            0.001 taxes a 150-edit design by 0.15 against a reachable gain of
            about 1.1. Set 0.0 for no compactness pressure at all.
        eps: Epsilon for one-hot log transformation (default: 0.01). Higher values make
            base flipping easier by reducing the initial logit bias.
        batch_size: Number of sequences to sample per iteration (default: 2).
            Larger values raise "integer out of range" on the 524 kb context.
        early_stopping_iter: Stop if no improvement for this many iterations (default: 100)
        minimal_promoter_seq: Minimal promoter placed between the element and the
            +1. Non-empty selects promoter-anchored placement, matching
            ``assemble_scaffolded_window``; '' selects the legacy element-at-TSS
            layout. ``None`` keeps whatever the resolved tools instance carries.
            Set on the instance, so the start and final scores below are taken in
            the same construct the optimization ran in.
        allow_zero_edits: Return a no-op instead of raising when Ledidi makes no
            edits. Default False. Leave it False unless a caller genuinely
            treats "no change" as an answer.
        verbose: Print progress during optimization
        output_csv: Optional path to save optimization history

    Raises:
        LedidiZeroEditError: Ledidi returned the input sequence unchanged and
            ``allow_zero_edits`` is False.

    Returns:
        Dict with:
            - edited_sequence: The optimized DNA sequence
            - original_sequence: The input sequence
            - num_edits: Number of positions changed
            - edit_positions: List of {position, original, edited} dicts
            - start_score: Initial specificity score
            - final_score: Final specificity score
            - improvement: Score improvement
            - target_activity: Final mean activity in target cells
            - background_activity: Final mean activity in background cells
            - iterations: Gradient steps actually run, early stopping included
            - max_iter: The iteration budget that was in force, after the
              AGENTICCRE_MAX_OPT_ITERS ceiling
            - max_iter_requested: The budget the caller asked for. Differs from
              max_iter exactly when the ceiling clipped the request.
            - edit_penalty_l: The per-edit penalty the run was charged
            - history: Per-iteration optimization history (if output_csv provided)

    Example:
        >>> result = ledidi_edit(
        ...     sequence="ATCG" * 50,
        ...     target_celltype="myotome",
        ...     timepoint="16hpf",
        ...     max_iter=200
        ... )
        >>> print(f"Made {result['num_edits']} edits")
        >>> print(f"Score improved: {result['improvement']:.4f}")
    """
    # AGENTICCRE_MAX_OPT_ITERS applies here too. On the CPU profile that picks
    # Ledidi an iteration costs ~100 s, so the shipped max_iter=500 is an
    # overnight run; the ceiling is the only thing that bounds it. Unset env =
    # passthrough. The result below reports both the request and what ran.
    max_iter_requested = max_iter
    max_iter = clamp_opt_iterations(max_iter)

    import torch
    import numpy as np

    cassette = reporter_cassette_from_env(_reporter_cassette)
    if cassette is not None:
        if (cargo_seq is not None or minimal_promoter_seq is not None
                or insertion_site not in (None, cassette.insertion_site)):
            raise ValueError("The imported reporter fixes the promoter, cargo and insertion site.")
        if cassette.validate_element(sequence) != cassette.element:
            raise ValueError("Ledidi must start from the editable interval of the imported reporter.")
        sequence = cassette.element
        insertion_site = cassette.insertion_site

    # Check if ledidi is available
    if not _check_ledidi_available():
        return {
            "error": (
                "Ledidi package not found. Install the runtime into the environment "
                "that runs AgenticCRE. Use the extra 'agenticcre[ledidi]' for an installed "
                "wheel or -e '.[ledidi]' from a source checkout. "
                "Or point LEDIDI_REPO_DIR (or configs/paths.yaml) at a "
                "clone of https://github.com/jmschrei/ledidi. "
                f"Local path searched: {LEDIDI_PATH or 'unset'}."
            ),
            "fallback_suggestion": "Use decima_optimize (ISM-based) instead"
        }

    from ledidi import ledidi, Ledidi

    # Get Decima model and task info
    # Resolve the locus explicitly. Callers that score the result with their own
    # ZebrafishDecimaTools must pin the same site here, or the sequence is
    # optimized at one locus and scored at another: get_tools_instance() with no
    # argument resolves to the registry default (pIGLET14a, chr14) since 0826546
    # / PR #218, while the benchmark harness scores at the legacy chr4 MHB locus.
    from agenticcre.sdk.tools import decima_tools as _decima_tools
    tools = _decima_tools._get_scoring_instance(insertion_site, cassette)
    tools._load_model()

    # Resolve the scaffold, then SET IT ON THE INSTANCE. get_tools_instance()
    # resets minimal_promoter_seq to '' on entry so state cannot leak between
    # tools, which means a caller running on the real reporter has to pass it in.
    # Setting it here makes the two predict_activity calls below score the same
    # construct the optimization edits.
    # The scaffold. A bare element is not a weaker reporter construct, it is a
    # different one, and it is the reason this function returned the input
    # unchanged at its own default. On a bare element the whole objective spans
    # about 4e-04, so the per-edit penalty costs more than any edit can buy and
    # zero edits is the optimum Ledidi correctly returns. On the reporter the
    # objective reaches T ~ 4.0 and the same penalty is three orders of
    # magnitude smaller than the gain.
    #
    # The default is build_scaffold(), the same realistic scaffold
    # decima_optimize uses: beta-globin minimal promoter + mNeonGreen + SV40
    # polyA at pIGLET14a, from configs/constructs.yaml. It is NOT the EBFP
    # cargo, which build_scaffold(legacy=True) reproduces and which carries no
    # minimal promoter. T and B are not comparable across those two scaffolds.
    #
    # An explicit cargo_seq or minimal_promoter_seq turns the default off, so
    # cargo_seq='' with minimal_promoter_seq='' still selects the bare element.
    if cassette is None:
        cargo_seq, minimal_promoter_seq, scaffold_source = _resolve_scaffold(
            cargo_seq, minimal_promoter_seq, verbose=verbose,
        )
        if minimal_promoter_seq is not None:
            tools.minimal_promoter_seq = minimal_promoter_seq
        mp_seq = tools.minimal_promoter_seq or ""
        upstream = sequence
    else:
        cargo_seq, mp_seq = cassette.transcript_body, cassette.promoter_seq
        scaffold_source = "imported_reporter"
        upstream = cassette.prediction_args(sequence)["element_sequence"]

    if not sequence:
        raise ValueError("element_length must be >= 1, got 0")

    def predict(element):
        if cassette is not None:
            return tools.predict_activity(**cassette.prediction_args(element))
        return tools.predict_activity(element, cargo_seq=cargo_seq)

    # Filter tasks for target and background
    target_tasks, background_tasks = tools.filter_celltypes(
        target_celltype=target_celltype,
        timepoint=timepoint
    )

    if len(target_tasks) == 0:
        return {
            "error": f"No tasks found for {target_celltype} at {timepoint}",
            "edited_sequence": sequence,
            "num_edits": 0,
        }

    target_indices = target_tasks.index.values
    background_indices = background_tasks.index.values

    # Determine device
    device = 'cuda' if torch.cuda.is_available() else 'cpu'

    # Convert sequence to one-hot encoding
    X = _sequence_to_onehot(sequence)
    original_element_onehot = torch.tensor(X, dtype=torch.float32, device=device)

    from grelu.sequence.format import strings_to_one_hot
    from agenticcre.tools.zebrafish_decima_tools import assemble_scaffolded_window
    full_seq_with_element, model_mask = assemble_scaffolded_window(
        tools._get_full_sequence(), upstream, mp_seq, cargo_seq,
        tools.tss_offset, tools.window_size,
    )
    insert_start = int(np.flatnonzero(model_mask)[0])
    element_start = insert_start + (len(cassette.fixed_prefix) if cassette is not None else 0)
    X_full = strings_to_one_hot(full_seq_with_element, add_batch_axis=True).float().to(device)

    # Get initial predictions. Scored in the same element+cargo construct, and
    # under the same objective, as the final score below.
    with torch.no_grad():
        initial_pred = predict(sequence)
        start_target = float(initial_pred[target_indices].mean())
        start_background = float(initial_pred[background_indices].mean())
        start_score, start_guard = _score(
            start_target, start_background, objective_mode, ratio_epsilon,
            return_guard=True,
        )

    if verbose:
        print(f"Initial score: {start_score:.4f} (target: {start_target:.4f}, bg: {start_background:.4f})")
        if start_guard is not None:
            print(f"[GUARD] start_score was FLOORED: {start_guard}. "
                  f"It is a substitute, not a measurement.")

    # The oracle always receives a full genomic window. For an imported
    # cassette only the editable interval is supplied by Ledidi.
    #
    # The edit penalty is kept OUT of this wrapper. It is Ledidi's own linear
    # input_loss, narrowed to the element region by _element_input_loss, so that
    # `l` is not multiplied by the squared output loss's 2 * |residual| factor.
    class FullSequenceWrapper(torch.nn.Module):
        """
        Wrapper that takes full-length sequences (with mask channel appended)
        and returns one negative-specificity value per sequence.
        """
        def __init__(self, tools_instance, target_idx, bg_idx, original_element_onehot,
                     objective_mode="simple", ratio_epsilon=0.1, cargo_length=0,
                     minimal_promoter_length=0, element_start=None):
            super().__init__()
            self.objective_mode = objective_mode
            self.ratio_epsilon = ratio_epsilon
            self.tools = tools_instance
            self.tss_offset = tools_instance.tss_offset
            self.window_size = tools_instance.window_size
            self.element_length = original_element_onehot.shape[-1]
            self.cargo_length = cargo_length
            self.minimal_promoter_length = minimal_promoter_length
            # Where the element begins. NOT tss_offset in general: a
            # promoter-anchored scaffold puts it at
            # tss_offset - len(element + minP). Recorded for introspection;
            # the caller passes the same value to _element_input_loss, which
            # is what the edit penalty actually reads.
            self.element_start = (
                self.tss_offset if element_start is None else int(element_start)
            )

            # Mask the whole insert, matching the span assemble_scaffolded_window
            # marks on the scoring path.
            self.register_buffer('model_mask', torch.as_tensor(model_mask, dtype=torch.float32).unsqueeze(0))
            if cassette is not None:
                # Ledidi receives only the editable bases. Frozen slices retain
                # their exact encoding, including ambiguous genomic bases.
                self.register_buffer('fixed_left', X_full[:, :, :self.element_start])
                self.register_buffer('fixed_right', X_full[:, :, self.element_start + self.element_length:])

            self.register_buffer('target_idx', torch.tensor(target_idx, dtype=torch.long))
            self.register_buffer('bg_idx', torch.tensor(bg_idx, dtype=torch.long))

            # The element as it started, in (1, 4, element_length). Only its
            # length is read now that the edit penalty lives in
            # _element_input_loss, which compares against ledidi's own copy of
            # the starting window. Kept so a debugger can see what was pinned.
            self.register_buffer('original_element', original_element_onehot)

            # Store model reference. The oracle stays in eval() throughout:
            # train() activates dropout and makes BatchNorm use batch statistics
            # while mutating its running buffers, which requires_grad=False does
            # not prevent. The gradient would then be taken through a different
            # function than the one used for scoring. Measured cost of the old
            # train() call in the published run: the same sequence scored
            # T=0.0578 in train mode against T=0.0452 in eval, a 27.9% overstatement.
            self._model = tools_instance.model
            self._model.eval()

            # Every distinct reason the log floor fired on the differentiable
            # path, and how many forward passes it fired on. Read out by
            # ledidi_edit after the optimization and carried into the result:
            # the torch branch prints nothing on its own, so without this the
            # floor is as silent as the nan it replaced.
            self.guard_reasons = set()
            self.guarded_forward_passes = 0

        def forward(self, x):
            """
            Args:
                x: (batch, 4, length), where length is the editable interval
                    for an imported cassette, otherwise the full window.
            Returns:
                (batch, 1) - negative specificity, one value per sequence.
            """
            batch_size = x.shape[0]

            if cassette is not None:
                x = torch.cat((self.fixed_left.expand(batch_size, -1, -1), x,
                               self.fixed_right.expand(batch_size, -1, -1)), dim=2)

            # Append mask channel to sequence
            mask_expanded = self.model_mask.unsqueeze(0).expand(batch_size, -1, -1)
            model_input = torch.cat([x, mask_expanded], dim=1)  # (batch, 5, window_size)

            # Run through model, then collapse everything after the task axis.
            #
            # Decima returns (batch, n_tasks, 1): a trailing length axis of 1.
            # Leaving it on made every downstream tensor 3-D, and the edit
            # penalty that used to be added here was 2-D, so the two broadcast
            # into (batch, batch, 1) -- one entry per (sequence, other
            # sequence's penalty) pair. torch then warned on every single call:
            #   "Using a target size (torch.Size([2, 1])) that is different to
            #    the input size (torch.Size([2, 2, 1]))".
            # The old unit-test stub returned (batch, n_tasks), which is why no
            # test saw it. Collapse the axis instead of squeezing so an oracle
            # with a real length axis averages over it rather than crashing.
            pred = self._model(model_input)
            if pred.dim() > 2:
                pred = pred.flatten(start_dim=2).mean(dim=2)  # (batch, n_tasks)

            # Calculate specificity (negative because we minimize)
            target_mean = pred[:, self.target_idx].mean(dim=1, keepdim=True)
            bg_mean = pred[:, self.bg_idx].mean(dim=1, keepdim=True)
            neg_specificity, guard_reason = _neg_specificity(
                target_mean, bg_mean, self.objective_mode, self.ratio_epsilon,
                return_guard=True,
            )
            if guard_reason is not None:
                self.guard_reasons.add(guard_reason)
                self.guarded_forward_passes += 1

            return neg_specificity  # (batch, 1)

    wrapped_model = FullSequenceWrapper(
        tools,
        target_indices,
        background_indices,
        original_element_onehot,
        objective_mode=objective_mode,
        ratio_epsilon=ratio_epsilon,
        cargo_length=len(cargo_seq),
        minimal_promoter_length=len(mp_seq),
        element_start=element_start,
    ).to(device)

    # Pin every position outside the element window to its original base.
    # A per-position constant applied to all four bases cancels in Ledidi's
    # softmax, so the previous all-base -1000 was inert and left the whole
    # 524 kb window editable. _build_position_lock penalizes only the bases a
    # position does not currently hold. -1000 rather than -inf avoids NaN in
    # backprop.
    element_window = (element_start, element_start + len(sequence))
    if cassette is None:
        optimizer_input = X_full
        optimizer_start = element_start
        initial_weights = _build_position_lock(X_full, lock_value=-1000.0, editable=element_window)
    else:
        optimizer_input = original_element_onehot
        optimizer_start = 0
        initial_weights = None

    if verbose:
        print(f"[DEBUG] Full sequence input shape: {X_full.shape}")
        print(f"[DEBUG] Editable region: {element_window[0]} to {element_window[1]}")
        print(f"[DEBUG] Minimal promoter: {len(mp_seq)} bp "
              f"({'promoter-anchored' if mp_seq else 'legacy element-at-TSS'} placement)")
        print(f"[DEBUG] Element length: {len(sequence)} bp (edit penalty computed only here)")
        print(f"[DEBUG] Cargo length: {len(cargo_seq)} bp (inserted, masked, locked)")
        print(f"[DEBUG] Edit lambda: {l} per edit, linear, element region only "
              f"(not the full {tools.window_size} bp window)")
        if cassette is not None:
            print("[DEBUG] Only the imported editable interval is passed to Ledidi")
        else:
            print("[DEBUG] Position lock: per-base -1000 outside the element window")

    # Ledidi minimises (model_output - y_bar)^2, and this wrapper's "output" IS
    # the loss: -specificity + l * edit_penalty. So y_bar is literally the
    # specificity Ledidi aims at, and the objective is a SETPOINT, not a maximum.
    #
    # This was hardcoded to -1.0 ("a reasonable target (~1.0 specificity)"), which
    # capped the arm: the gradient vanishes exactly at log_gap 1.0 and any
    # overshoot is pushed back down. Five MHB runs landed at 0.9737-1.0028 with
    # output_loss driven to 4e-6 -- the objective satisfied, not exhausted -- and
    # the same ceiling showed up independently on notochord. The arm was measuring
    # "can Ledidi hit 1.0", not "how specific can Ledidi get".
    #
    # Setting the default beyond anything reachable on this oracle (the best
    # measured arm is ~1.13) makes the squared error monotone decreasing in
    # specificity across the whole reachable range, i.e. maximisation.
    #
    # The old comment claimed -10 "may have vanishing gradients". That is
    # backwards for a squared error: d/dx (x - y)^2 = 2(x - y), so a LARGER
    # residual gives a LARGER gradient, and it is y_bar = -1 that zeroes the
    # gradient once specificity reaches 1. Kept configurable so the value can be
    # swept rather than argued about.
    y_bar = torch.tensor([[-float(target_specificity)]], dtype=torch.float32).to(device)

    # Run Ledidi optimization on full sequence with input_mask
    history = None
    try:
        # Debug: verify the wrapped model works with gradients
        if verbose:
            print("[DEBUG] Testing gradient flow...")
            test_x = optimizer_input.clone().requires_grad_(True)
            test_out = wrapped_model(test_x)
            test_loss = (test_out - y_bar).pow(2).mean()
            test_loss.backward()
            if test_x.grad is not None:
                grad_in_region = test_x.grad[:, :, optimizer_start:optimizer_start + len(sequence)]
                print(f"[DEBUG] Gradient test PASSED - element region grad norm: {grad_in_region.norm().item():.6f}")
            else:
                print("[DEBUG] Gradient test FAILED - no gradient computed")

        result = ledidi(
            wrapped_model,
            optimizer_input,
            y_bar,
            device=device,
            # Always on: the history is the only record of how many iterations
            # actually ran, which the docstring has always promised to return.
            return_history=True,
            # Ledidi class parameters via **kwargs
            tau=tau,
            # The edit penalty is Ledidi's, applied linearly alongside the
            # squared output loss, and restricted to the element by the custom
            # input_loss below. It used to be added inside the wrapper output,
            # where the squaring multiplied it by 2 * |residual|.
            l=l,
            input_loss=_element_input_loss(
                optimizer_start, len(sequence), optimizer_input.shape[-1]
            ),
            batch_size=batch_size,
            max_iter=max_iter,
            early_stopping_iter=early_stopping_iter,
            lr=learning_rate,
            eps=eps,  # Higher eps reduces base flip difficulty
            verbose=verbose,
            initial_weights=initial_weights,
        )

        # ledidi returns [X_bar, history] whenever return_history is set.
        if isinstance(result, (list, tuple)) and len(result) == 2:
            X_edited, history = result
        else:
            X_edited = result
            history = None

    except Exception as e:
        import traceback
        return {
            "error": f"Ledidi optimization failed: {str(e)}",
            "traceback": traceback.format_exc(),
            "edited_sequence": sequence,
            "num_edits": 0,
        }

    # Convert back to sequence - extract element region from full sequence
    if hasattr(X_edited, 'detach'):
        X_edited_np = X_edited.detach().cpu().numpy()
    elif hasattr(X_edited, 'cpu'):
        X_edited_np = X_edited.cpu().numpy()
    else:
        X_edited_np = X_edited
    if len(X_edited_np.shape) == 3:
        X_edited_np = X_edited_np[0]  # Take first from batch

    # An imported interval is the whole optimizer tensor. Other runs extract
    # the element from its offset in the genomic window.
    if cassette is not None and X_edited_np.shape != (4, len(sequence)):
        raise LedidiError("Ledidi returned a sequence outside the imported editable interval.")
    element_onehot = X_edited_np[:, optimizer_start:optimizer_start + len(sequence)]
    edited_sequence = _onehot_to_sequence(element_onehot)

    # Count and identify edits
    num_edits = _count_edits(sequence, edited_sequence)
    edit_positions = []
    for i, (orig, new) in enumerate(zip(sequence, edited_sequence)):
        if orig != new:
            edit_positions.append({
                "position": i,
                "original": orig,
                "edited": new
            })

    # Enforce max_edits constraint if specified
    if max_edits is not None and num_edits > max_edits:
        # Keep only the first max_edits (ideally would rank by impact)
        edited_list = list(edited_sequence)
        kept_positions = set(ep["position"] for ep in edit_positions[:max_edits])
        for i, orig in enumerate(sequence):
            if i not in kept_positions:
                edited_list[i] = orig
        edited_sequence = ''.join(edited_list)
        num_edits = max_edits
        edit_positions = edit_positions[:max_edits]

    # How many gradient steps actually ran, early stopping included. The
    # docstring has always promised this key; it was never returned, so the
    # benchmark harness read res.get("iterations", -1) and recorded -1 for
    # every Ledidi arm.
    iterations = len(history.get("total_loss", [])) if history else 0

    # A run that returns the input sequence is a failed run, and it must not be
    # able to look like a successful one. Raising rather than returning an
    # {"error": ...} dict is deliberate: the dict form was recorded by the
    # harness as success=True / is_error=False, which is how eight zero-edit
    # calls across two runs passed an audit that counted is_error.
    if num_edits == 0 and not allow_zero_edits:
        raise LedidiZeroEditError(_zero_edit_message(iterations, l, objective_mode))

    # Get final predictions
    with torch.no_grad():
        final_pred = predict(edited_sequence)
        final_target = float(final_pred[target_indices].mean())
        final_background = float(final_pred[background_indices].mean())
        final_score, final_guard = _score(
            final_target, final_background, objective_mode, ratio_epsilon,
            return_guard=True,
        )

    # Everything the log floor caught, from both branches: the two reported
    # scores (numpy) and the optimization's own forward passes (torch).
    score_guard = _join_guard_reasons(start_guard, final_guard)
    forward_guard_reasons = sorted(wrapped_model.guard_reasons)
    floor_fired_reasons = sorted(
        set(forward_guard_reasons)
        | {r for r in (start_guard, final_guard) if r}
    )

    if verbose:
        print(f"Final score: {final_score:.4f} (target: {final_target:.4f}, bg: {final_background:.4f})")
        print(f"Made {num_edits} edits, improvement: {final_score - start_score:.4f}")
        if final_guard is not None:
            print(f"[GUARD] final_score was FLOORED: {final_guard}. "
                  f"It is a substitute, not a measurement.")
        if forward_guard_reasons:
            print(f"[GUARD] the log floor fired on "
                  f"{wrapped_model.guarded_forward_passes} forward pass(es) "
                  f"during optimization: {', '.join(forward_guard_reasons)}. "
                  f"Those gradients were zero for the floored term.")

    # A trajectory with no name was computed and then thrown away. The
    # history is always collected and only the write was conditional, so a
    # caller who did not know this parameter existed lost the record of how
    # the design was reached (issue #832). A 10-hour laptop run on
    # 2026-12-20 produced three designs through this function and one
    # trajectory, because the agent named a file on one call out of three.
    #
    # The auto-named path never enters ``output_csv``. That field means
    # "the file the caller asked for", and three readers depend on that
    # meaning: ``cli/stream.py:576`` opens an ISM viewer for it, the
    # returned ``history`` used to appear only when a caller asked for a
    # file, and ``ledidi_optimize`` derives its per-restart names from it.
    # Auto-naming into it would claim the single ISM viewer slot with an
    # already-finished file and put 50 rows of losses into every tool
    # response the model reads. The written path is reported separately.
    history_records = None
    history_incomplete = []
    history_error = None
    trajectory_csv = None
    if history:
        try:
            # Inside the guard, because it creates a directory: a read-only
            # or full destination must not fail an optimization whose design
            # is already computed.
            # Auto-named only when an output directory is configured.
            # A bare relative name here would drop a trajectory into
            # whatever directory the MCP server happens to be started in,
            # which is the pollution #832 names: the point is to file the
            # record WITH the run, not to scatter files. AgenticCREAgent
            # sets the variable for every run that has a log directory, so
            # a real design run always takes the first branch.
            target_csv = output_csv or _auto_history_csv(
                "ledidi_edit", target_celltype, timepoint,
                only_when_configured=True)
            if not target_csv:
                raise _NoTrajectoryDestination()
            history_df, history_incomplete = _history_frame(history)
            history_df.to_csv(target_csv, index=False)
            trajectory_csv = target_csv
            if output_csv:
                # Inline rows only for a caller that asked for the file.
                # This is what the function returned before the default.
                history_records = history_df.to_dict('records')
            if verbose:
                print(f"Saved optimization history to: {target_csv}")
                if history_incomplete:
                    print(f"WARNING: these history series did not match the "
                          f"iteration count and were padded: "
                          f"{', '.join(history_incomplete)}")
        except _NoTrajectoryDestination:
            # Not an error: nothing asked for a file and nothing said
            # where files go. The pre-#832 behaviour exactly.
            pass
        except Exception as exc:  # noqa: BLE001 - a side channel never fails a run
            # The design is computed by this point. Losing the trajectory
            # costs a record; raising here would cost the design.
            history_error = f"{type(exc).__name__}: {exc}"
            trajectory_csv = None
            if verbose:
                print(f"WARNING: could not write the optimization history: "
                      f"{history_error}")

    # Report the construct that was actually optimized, so a caller can check it
    # against the construct IT scores instead of taking the placement on trust.
    # The hash covers the whole window, so a locus mismatch shows up here too.
    import hashlib
    placement = {
        "element_start": int(element_start),
        "element_bp": len(sequence),
        "minimal_promoter_bp": len(mp_seq),
        "cargo_bp": len(cargo_seq),
        # Which scaffold ran. A reader comparing two results must not have to
        # infer this from cargo_bp, and T/B are not comparable across scaffolds.
        "scaffold_source": scaffold_source,
        "bare_element": not cargo_seq and not mp_seq,
        "tss_offset": int(tools.tss_offset),
        "window_size": int(tools.window_size),
        "locus": f"chr{tools.chrom}:{tools.tss_start}",
        "promoter_anchored": bool(mp_seq),
        "start_construct_sha256": hashlib.sha256(
            full_seq_with_element.encode()
        ).hexdigest(),
    }

    return {
        "edited_sequence": edited_sequence,
        **({"checkpoint_provenance": tools.checkpoint_provenance} if cassette is not None else {}),
        "original_sequence": sequence,
        "num_edits": num_edits,
        "edit_positions": edit_positions,
        "placement": placement,
        "start_score": start_score,
        "final_score": final_score,
        "improvement": final_score - start_score,
        # --- log-floor reporting -------------------------------------------
        # A floored score that nobody is told about is the same silent wrong
        # number as the nan it replaced, in a new place. `score_guard` is None
        # on a clean run; otherwise it names which side of which score was
        # degenerate, in tools.zebrafish_decima_tools' vocabulary.
        "score_guard": score_guard,
        "start_score_guard": start_guard,
        "final_score_guard": final_guard,
        # The torch branch fires inside the optimization loop, where nothing is
        # printed and no warning is emitted, so the count is the only trace.
        "floor_fired_forward_passes": int(wrapped_model.guarded_forward_passes),
        "floor_fired_reasons": floor_fired_reasons,
        # False means start_score, final_score and improvement are substitutes
        # and must not be compared against an unfloored run.
        "scores_are_measurements": score_guard is None,
        # ---------------------------------------------------------------------
        "target_activity": final_target,
        "background_activity": final_background,
        "target_celltype": target_celltype,
        "timepoint": timepoint,
        "max_iter": max_iter,
        "max_iter_requested": max_iter_requested,
        "iterations": iterations,
        "edit_penalty_l": float(l),
        # Recorded so a result always states the setpoint it aimed at. A run that
        # stops near this value has hit its target rather than its ceiling.
        "target_specificity": float(target_specificity),
        "objective_mode": objective_mode,
        **({"ratio_epsilon": ratio_epsilon} if objective_mode == "log_gap" else {}),
        "history": history_records,
        # What the caller asked for. None when the caller asked for nothing,
        # which is what every existing reader of this field expects.
        "output_csv": output_csv,
        # Where the trajectory was actually written, named or auto-named.
        # None means no trajectory reached disk, and history_error says why.
        "trajectory_csv": trajectory_csv,
        # Empty list and None on a healthy run. A non-empty list means a
        # column in the trajectory is padded, not measured.
        "history_incomplete": history_incomplete,
        "history_error": history_error,
    }


def ledidi_optimize(
    target_celltype: str,
    start_sequence: Optional[str] = None,
    timepoint: str = "16hpf",
    element_length: Optional[int] = None,
    max_iter: int = 500,
    learning_rate: float = 1.0,
    tau: float = 1.0,
    # MUST match ledidi_edit's default. See its docstring for the measurement
    # behind this number.
    l: float = 0.001,
    # MUST match ledidi_edit's default of 2. This wrapper shipped 16, which
    # overrode a limit that exists because the genomic context is 524 kb, and
    # every random-start call died with "RuntimeError: integer out of range"
    # while ledidi_edit at the default succeeded on the same target. Measured
    # on one GPU node: bs=16 raises, bs=2 returns best_score=-0.00099.
    batch_size: int = 2,
    n_restarts: int = 1,
    # Base seed for the random starts of restarts 1..n-1. None keeps the
    # historical base of 42, but each restart now gets base + restart, so the
    # starts differ. Restart 0 always uses the caller's start_sequence.
    seed: Optional[int] = None,
    # The scaffold. This wrapper used to take no scaffold arguments at all, so
    # every call ran the bare-element path whatever the caller wanted, and the
    # bare path cannot pay the edit penalty. These three forward to ledidi_edit
    # and carry its defaults, so ledidi_optimize and ledidi_edit now score the
    # same construct when called the same way.
    cargo_seq: Optional[str] = None,
    insertion_site: Optional[str] = None,
    minimal_promoter_seq: Optional[str] = None,
    allow_zero_edits: bool = False,
    verbose: bool = True,
    output_csv: Optional[str] = None,
    _reporter_cassette: Optional[str] = None,
    *,
    objective_mode: Optional[str] = None,
    ratio_epsilon: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Optimize a DNA sequence for cell-type specificity using Ledidi.

    This is a higher-level wrapper around ledidi_edit that:
    - Generates random starting sequence if not provided
    - Supports multiple restarts to escape local minima
    - Returns the best result across restarts

    Args:
        target_celltype: Target cell type to optimize for (e.g., 'myotome')
        start_sequence: Starting DNA sequence. If None, generates random sequence.
        timepoint: Developmental timepoint (e.g., '16hpf')
        element_length: Length of random sequence (default 200), or the length
            of the editable interval when a reporter cassette is imported.
        objective_mode: Imported reporter score used during gradient updates
            and final scoring. Defaults to simple (target minus background).
            log_gap uses the canonical Decima epsilon of 0.1.
        ratio_epsilon: Optional confirmation of the fixed log_gap epsilon.
        max_iter: Maximum gradient descent iterations per restart
        learning_rate: Gradient descent learning rate
        tau: Gumbel-Softmax temperature (default: 1.0)
        l: Edit penalty weight (lambda) (default: 0.001)
        batch_size: Number of sequences to sample per iteration
        n_restarts: Number of random restarts (default: 1)
        verbose: Print progress
        output_csv: Optional path to save optimization history

    Returns:
        Dict with:
            - best_sequence: Best optimized sequence across restarts
            - best_score: Best specificity score achieved
            - start_score: Initial score (of best restart)
            - improvement: Score improvement
            - num_edits: Number of edits from starting sequence
            - iterations: Gradient steps run by the winning restart
            - max_iter / n_restarts: The budget that was in force, after the
              AGENTICCRE_MAX_OPT_ITERS and AGENTICCRE_MAX_OPT_INITS ceilings
            - max_iter_requested / n_restarts_requested: What the caller asked
              for. Differs from the pair above exactly when a ceiling clipped it.
            - target_mean: Final target cell type activity
            - background_mean: Final background activity
            - all_results: Results from all restarts (if n_restarts > 1)

    Raises:
        LedidiError: No restart produced a usable design. Raised rather than
            returned, so the caller and the tool-call log both see a failure.

    Example:
        >>> result = ledidi_optimize(
        ...     target_celltype="myotome",
        ...     timepoint="16hpf",
        ...     max_iter=300,
        ...     n_restarts=3
        ... )
        >>> print(f"Best score: {result['best_score']:.4f}")
    """
    from agenticcre.sdk.tools.decima_tools import LOG_GAP_EPSILON, generate_random_sequence

    cassette = reporter_cassette_from_env(_reporter_cassette)
    objective = resolve_cassette_ledidi_objective(
        objective_mode, enabled=cassette is not None, ratio_epsilon=ratio_epsilon,
    )
    if cassette is not None:
        if n_restarts != 1 or seed is not None:
            raise ValueError("The imported reporter requires one Ledidi start from its editable interval.")
        if element_length is not None and element_length != len(cassette.element):
            raise ValueError("element_length must match the imported editable interval.")
        if start_sequence is None:
            start_sequence = cassette.element
    elif start_sequence is None:
        start_sequence = generate_random_sequence(200 if element_length is None else element_length)
        if verbose:
            print(f"Generated random starting sequence: {len(start_sequence)} bp")

    # The two env ceilings, applied HERE and not at the top of the function:
    # the imported-reporter check above must see the start count the CALLER
    # passed, or AGENTICCRE_MAX_OPT_INITS=1 would quietly turn a rejected
    # n_restarts=4 cassette call into an accepted one-start call. Total cost is
    # n_restarts x max_iter, so both ceilings bind. Unset env = passthrough.
    max_iter_requested = max_iter
    max_iter = clamp_opt_iterations(max_iter)
    n_restarts_requested = n_restarts
    n_restarts = clamp_opt_inits(n_restarts)
    if n_restarts <= 0:
        raise ValueError(
            f"n_restarts resolved to {n_restarts}; at least one Ledidi start is "
            f"required (requested {n_restarts_requested}, "
            f"AGENTICCRE_MAX_OPT_INITS={os.environ.get('AGENTICCRE_MAX_OPT_INITS')!r})"
        )

    import hashlib

    all_results = []
    failures: List[str] = []
    restart_starts: List[Dict[str, Any]] = []
    best_result = None
    best_score = float('-inf')
    # Restarts whose score came back floored. Held apart from the comparison
    # below rather than dropped: a floored gap is inflated when the background
    # was degenerate and crushed when the target was, so ranking it against an
    # unfloored score would let the defect pick the winner.
    guarded_results = []

    for restart in range(n_restarts):
        if verbose and n_restarts > 1:
            print(f"\n--- Restart {restart + 1}/{n_restarts} ---")

        # A different random initialization for each restart, which is what the
        # comment here has always claimed and what the code did not do.
        # generate_random_sequence's `seed` defaults to 42 and was never passed,
        # so every restart after the first began from the SAME molecule:
        # measured, four consecutive calls at length 160 return one md5,
        # 82a6ef1cf8f847934dd755cdb8efb656. n_restarts=8 explored one basin
        # eight times and differed only by Gumbel and batch noise.
        #
        # This matters more since the zero-edit guard landed. ledidi_optimize
        # raises only when EVERY restart fails, so restarts are the mechanism
        # that is supposed to rescue a marginal configuration; identical starts
        # make their outcomes correlated and the rescue largely illusory.
        #
        # Behaviour changes only for n_restarts > 1. Restart 0 still uses the
        # caller's start_sequence untouched, and nothing committed calls this
        # function with more than one restart.
        if restart > 0:
            restart_seed = (42 if seed is None else int(seed)) + restart
            current_sequence = generate_random_sequence(
                len(start_sequence), seed=restart_seed
            )
        else:
            restart_seed = None
            current_sequence = start_sequence
        # Identify the start by content, not by nickname: distinct restart
        # labels have stood for one molecule before.
        restart_starts.append({
            "restart": restart,
            "seed": restart_seed,
            "start_md5": hashlib.md5(current_sequence.encode()).hexdigest(),
        })

        # Generate unique output path for this restart
        restart_csv = None
        if output_csv:
            base, ext = os.path.splitext(output_csv)
            restart_csv = f"{base}_restart{restart}{ext}"

        try:
            result = ledidi_edit(
                sequence=current_sequence,
                target_celltype=target_celltype,
                timepoint=timepoint,
                max_iter=max_iter,
                learning_rate=learning_rate,
                tau=tau,
                l=l,
                batch_size=batch_size,
                cargo_seq=cargo_seq,
                insertion_site=insertion_site,
                minimal_promoter_seq=minimal_promoter_seq,
                allow_zero_edits=allow_zero_edits,
                objective_mode=objective or "simple",
                ratio_epsilon=LOG_GAP_EPSILON,
                verbose=verbose,
                output_csv=restart_csv,
                _reporter_cassette=_reporter_cassette,
            )
        except LedidiError as exc:
            # One restart making no edits is survivable when others do. Record
            # it and carry on; the check after the loop decides the verdict.
            failures.append(f"restart {restart}: {exc}")
            all_results.append({"error": str(exc), "restart": restart})
            continue

        all_results.append(result)

        if "error" in result:
            failures.append(f"restart {restart}: {result['error']}")
            continue
        if result.get("score_guard") is not None:
            guarded_results.append(result)
            continue
        if result["final_score"] > best_score:
            best_score = result["final_score"]
            best_result = result

    # Selection fell back to a floored restart because nothing came back clean.
    selection_guard = None
    if best_result is None and guarded_results:
        best_result = guarded_results[0]
        selection_guard = "no_unfloored_restart"

    if best_result is None:
        # RAISE, do not return. Returning {"error": "All restarts failed"} is
        # what let a total optimizer failure be recorded as success=True /
        # is_error=False for a whole pilot.
        detail = "; ".join(failures) if failures else "no restart produced a score"
        raise LedidiError(
            f"All {n_restarts} Ledidi restart(s) failed for {target_celltype} "
            f"at {timepoint}: {detail}"
        )

    # Every reason any restart recorded, not only the winner's: a run where one
    # restart in eight went degenerate is worth knowing about even when the
    # winner is clean.
    floor_fired_reasons = sorted({
        reason
        for r in all_results
        for reason in (r.get("floor_fired_reasons") or [])
    })
    floor_fired_restarts = sum(
        1 for r in all_results if r.get("floor_fired_reasons")
    )

    # Auto-generate output_csv if not provided, AFTER the loop, which is
    # where this function has always generated it. Generating it earlier
    # would make restart_csv truthy for every restart and send a bare
    # relative name to each ledidi_edit call, scattering trajectories into
    # the working directory. The stage token stays "ledidi", so the name is
    # the one test_result_scoring_context.py and test_stage_list_surface.py
    # pin against the list-repr defect _fs_token fixed.
    #
    # This value is a PREFIX, not a file: the loop writes
    # <base>_restart<N>.csv and nothing writes <base> itself, whether the
    # caller named it or not. That predates #832. restart_csvs below names
    # the files that do exist.
    if output_csv is None:
        output_csv = _auto_history_csv("ledidi", target_celltype, timepoint)

    # Every trajectory this call actually wrote, one per restart, read back
    # from the ledidi_edit results that produced them.
    restart_csvs = [
        r.get("trajectory_csv") for r in all_results if r.get("trajectory_csv")
    ]

    output = {
        "best_sequence": best_result["edited_sequence"],
        "best_score": best_result["final_score"],
        "start_score": best_result["start_score"],
        "improvement": best_result["improvement"],
        # --- log-floor reporting -------------------------------------------
        # None on a clean winner. Otherwise best_score / start_score /
        # improvement are substitutes, and selection_guard says whether the
        # winner was picked by comparison or by fallback.
        "score_guard": best_result.get("score_guard"),
        "selection_guard": selection_guard,
        "scores_are_measurements": (
            best_result.get("score_guard") is None and selection_guard is None
        ),
        "floor_fired_reasons": floor_fired_reasons,
        "floor_fired_restarts": floor_fired_restarts,
        # ---------------------------------------------------------------------
        "num_edits": best_result["num_edits"],
        "iterations": best_result.get("iterations"),
        "edit_positions": best_result["edit_positions"],
        "target_mean": best_result["target_activity"],
        "background_mean": best_result["background_activity"],
        "target_celltype": target_celltype,
        "timepoint": timepoint,
        "max_iter": max_iter,
        "max_iter_requested": max_iter_requested,
        "n_restarts": n_restarts,
        "n_restarts_requested": n_restarts_requested,
        # Which molecule each restart actually began from, by content hash.
        # Until this was fixed every restart after the first shared one md5, so
        # a run reporting n_restarts=8 was one basin explored eight times, and
        # nothing in the return said so.
        "restart_starts": restart_starts,
        # Which of the nine objectives produced `best_score`. Until this line
        # it was set only on the cassette path, so a bare-element run shipped
        # `best_score` beside `target_mean` and `background_mean` with nothing
        # saying how the three relate. A reader checked 3.2559 against the
        # log-gap formula, got 0.633, and reported the score as unreconcilable;
        # the run was `simple`, where the score is T - B and reconciles to the
        # last bit. The modes are not on one scale, so a threshold or an axis
        # written against `best_score` without this field is written against an
        # unknown unit.
        "objective_mode": best_result["objective_mode"],
        **({"ratio_epsilon": best_result["ratio_epsilon"]}
           if best_result["objective_mode"] == "log_gap" else {}),
        "all_results": all_results if n_restarts > 1 else None,
        # What the caller asked for, unchanged. None means the caller asked
        # for nothing, not that no trajectory exists: see restart_csvs.
        "output_csv": output_csv,
        # Every trajectory this call actually wrote, one per restart.
        "restart_csvs": restart_csvs,
    }
    if cassette is not None:
        optimized = cassette.with_element(output["best_sequence"])
        output.update(
            scaffold="imported_reporter", reporter_cassette=cassette.metadata,
            checkpoint_provenance=best_result["checkpoint_provenance"],
            placement=best_result["placement"],
            optimized_cassette_sequence=optimized,
            optimized_cassette_sha256=hashlib.sha256(optimized.encode("ascii")).hexdigest(),
        )
    return output


def ledidi_compare_to_ism(
    sequence: str,
    target_celltype: str,
    timepoint: str = "16hpf",
    max_iter_ledidi: int = 200,
    max_iterations_ism: int = 50,
    verbose: bool = True,
) -> Dict[str, Any]:
    """
    Compare Ledidi gradient-based editing to ISM greedy optimization.

    This runs both methods on the same starting sequence and compares:
    - Final scores achieved
    - Number of mutations made
    - Time taken

    Args:
        sequence: Starting DNA sequence
        target_celltype: Target cell type
        timepoint: Developmental timepoint
        max_iter_ledidi: Max iterations for Ledidi (default: 200)
        max_iterations_ism: Iterations for ISM/decima_optimize (default: 50)
        verbose: Print progress

    Returns:
        Dict with comparison results for both methods
    """
    import time
    from agenticcre.sdk.tools.decima_tools import decima_optimize

    results = {}

    # Run Ledidi
    if verbose:
        print("=== Running Ledidi (gradient-based) ===")
    start_time = time.time()
    try:
        ledidi_result = ledidi_edit(
            sequence=sequence,
            target_celltype=target_celltype,
            timepoint=timepoint,
            max_iter=max_iter_ledidi,
            verbose=verbose,
        )
    except LedidiError as exc:
        # This function's whole job is to report how the two methods did, so a
        # Ledidi failure belongs in the table rather than propagating.
        ledidi_result = {"error": str(exc), "num_edits": 0}
    ledidi_time = time.time() - start_time

    results["ledidi"] = {
        "final_score": ledidi_result.get("final_score"),
        "num_edits": ledidi_result.get("num_edits"),
        "improvement": ledidi_result.get("improvement"),
        "time_seconds": ledidi_time,
        "error": ledidi_result.get("error"),
    }

    # Run ISM
    if verbose:
        print("\n=== Running ISM (greedy) ===")
    start_time = time.time()
    ism_result = decima_optimize(
        target_celltype=target_celltype,
        start_sequence=sequence,
        timepoint=timepoint,
        max_iterations=max_iterations_ism,
        verbose=verbose,
    )
    ism_time = time.time() - start_time

    # Count ISM edits
    ism_edits = _count_edits(sequence, ism_result.get("best_sequence", sequence))

    results["ism"] = {
        "final_score": ism_result.get("best_score"),
        "num_edits": ism_edits,
        "improvement": ism_result.get("improvement"),
        "time_seconds": ism_time,
        "error": ism_result.get("error"),
    }

    # Summary comparison
    if verbose:
        ledidi_score = results['ledidi']['final_score']
        ism_score = results['ism']['final_score']
        print("\n=== Comparison Summary ===")
        if ledidi_score is not None:
            print(f"Ledidi: score={ledidi_score:.4f}, "
                  f"edits={results['ledidi']['num_edits']}, "
                  f"time={ledidi_time:.1f}s")
        else:
            print(f"Ledidi: FAILED - {results['ledidi']['error']}")
        if ism_score is not None:
            print(f"ISM:    score={ism_score:.4f}, "
                  f"edits={results['ism']['num_edits']}, "
                  f"time={ism_time:.1f}s")
        else:
            print(f"ISM:    FAILED - {results['ism']['error']}")

    results["comparison"] = {
        "ledidi_faster": ledidi_time < ism_time,
        "speedup": ism_time / ledidi_time if ledidi_time > 0 else float('inf'),
        "ledidi_better_score": (results["ledidi"]["final_score"] or 0) > (results["ism"]["final_score"] or 0),
        "ledidi_fewer_edits": (results["ledidi"]["num_edits"] or 0) < (results["ism"]["num_edits"] or 0),
    }

    return results


# =============================================================================
# TOOL SCHEMAS FOR ANTHROPIC API
# =============================================================================

LEDIDI_TOOL_SCHEMAS = [
    {
        "name": "ledidi_edit",
        "description": (
            "Edit a DNA sequence using gradient-based optimization (Ledidi). "
            "Ledidi uses the Gumbel-Softmax trick to make discrete sequence editing "
            "differentiable, enabling faster optimization than ISM. It finds minimal "
            "edits needed to achieve desired cell-type specificity. "
            "Use this when you want to REFINE an existing sequence with targeted edits."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "sequence": {
                    "type": "string",
                    "description": "Starting DNA sequence to edit. Must contain only A, T, C, G characters."
                },
                "target_celltype": {
                    "type": "string",
                    "description": "Target cell type to optimize for (e.g., 'myotome', 'neural_crest')"
                },
                "timepoint": {
                    "type": "string",
                    "description": "Developmental timepoint (e.g., '16hpf', '24hpf')",
                    "default": "16hpf"
                },
                "max_edits": {
                    "type": "integer",
                    "description": "Maximum number of edits allowed. If not set, no limit."
                },
                "max_iter": {
                    "type": "integer",
                    "description": "Maximum gradient descent iterations (default: 500)",
                    "default": 500
                },
                "learning_rate": {
                    "type": "number",
                    "description": "AdamW learning rate on the logit weight matrix (default: 1.0)",
                    "default": 1.0
                },
                "tau": {
                    "type": "number",
                    "description": "Gumbel-Softmax temperature. Higher = sharper/more discrete (default: 1.0)",
                    "default": 1.0
                },
                "l": {
                    "type": "number",
                    "description": "Per-edit penalty in the units of the specificity objective, charged on element-region edits only (default: 0.001). One base substitution buys about 1.6e-05, so values near 0.1 forbid every edit.",
                    "default": 0.001
                },
                "batch_size": {
                    "type": "integer",
                    "description": "Number of sequences to sample per iteration (default: 2). Larger values raise 'integer out of range' on the 524 kb context.",
                    "default": 2
                },
                "output_csv": {
                    "type": "string",
                    "description": "Path to save optimization history CSV"
                }
            },
            "required": ["sequence", "target_celltype"]
        }
    },
    {
        "name": "ledidi_optimize",
        "description": (
            "Optimize a DNA sequence for cell-type specificity using Ledidi gradient descent. "
            "This is a higher-level function that can generate random starting sequences "
            "and run multiple restarts. Faster than ISM (decima_optimize) for making many edits. "
            "Use this for DE NOVO sequence design when you don't have a starting sequence."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "target_celltype": {
                    "type": "string",
                    "description": "Target cell type to optimize for (e.g., 'myotome')"
                },
                "start_sequence": {
                    "type": "string",
                    "description": "Starting DNA sequence. If not provided, generates random sequence."
                },
                "timepoint": {
                    "type": "string",
                    "description": "Developmental timepoint",
                    "default": "16hpf"
                },
                "element_length": {
                    "type": "integer",
                    "description": "Editable interval length for an imported reporter. Random starts default to 200 bp."
                },
                "objective_mode": {
                    "type": "string",
                    "enum": list(CASSETTE_LEDIDI_SCORES),
                    "description": "Imported reporters use the approved Ledidi objective. log_gap uses epsilon 0.1."
                },
                "ratio_epsilon": {
                    "type": "number", "enum": [0.1],
                    "description": "Optional confirmation of the fixed epsilon for an imported reporter's log_gap."
                },
                "max_iter": {
                    "type": "integer",
                    "description": "Maximum gradient descent iterations per restart",
                    "default": 500
                },
                "l": {
                    "type": "number",
                    "description": "Per-edit penalty in the units of the specificity objective (default: 0.001). Values near 0.1 forbid every edit.",
                    "default": 0.001
                },
                "n_restarts": {
                    "type": "integer",
                    "description": "Number of random restarts to escape local minima",
                    "default": 1
                },
                "output_csv": {
                    "type": "string",
                    "description": "Path to save optimization history"
                }
            },
            "required": ["target_celltype"]
        }
    },
    {
        "name": "ledidi_compare_to_ism",
        "description": (
            "Compare Ledidi gradient-based editing to ISM greedy optimization. "
            "Runs both methods on the same starting sequence and compares scores, "
            "edit counts, and timing. Useful for understanding which method works "
            "better for a specific sequence/target combination."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "sequence": {
                    "type": "string",
                    "description": "Starting DNA sequence to optimize"
                },
                "target_celltype": {
                    "type": "string",
                    "description": "Target cell type"
                },
                "timepoint": {
                    "type": "string",
                    "description": "Developmental timepoint",
                    "default": "16hpf"
                },
                "max_iter_ledidi": {
                    "type": "integer",
                    "description": "Max iterations for Ledidi",
                    "default": 200
                },
                "max_iterations_ism": {
                    "type": "integer",
                    "description": "Iterations for ISM/decima_optimize",
                    "default": 50
                }
            },
            "required": ["sequence", "target_celltype"]
        }
    }
]


# =============================================================================
# TOOL DISPATCHER
# =============================================================================

LEDIDI_TOOL_FUNCTIONS = {
    "ledidi_edit": ledidi_edit,
    "ledidi_optimize": ledidi_optimize,
    "ledidi_compare_to_ism": ledidi_compare_to_ism,
}


def handle_tool_call(tool_name: str, tool_input: Dict[str, Any]) -> Dict[str, Any]:
    """
    Dispatch a tool call to the appropriate function.

    Args:
        tool_name: Name of the tool to call
        tool_input: Dictionary of tool input parameters

    Returns:
        Tool result as a dictionary

    Raises:
        ValueError: If tool_name is not recognized
    """
    if tool_name not in LEDIDI_TOOL_FUNCTIONS:
        raise ValueError(
            f"Unknown tool: {tool_name}. "
            f"Available tools: {list(LEDIDI_TOOL_FUNCTIONS.keys())}"
        )

    try:
        return LEDIDI_TOOL_FUNCTIONS[tool_name](**tool_input)
    except Exception as e:
        return {
            "error": str(e),
            "tool_name": tool_name,
            "tool_input": tool_input,
        }


def get_tool_schemas() -> List[Dict[str, Any]]:
    """Get all Ledidi tool schemas for Anthropic API."""
    return LEDIDI_TOOL_SCHEMAS


def get_available_tool_names() -> List[str]:
    """Get list of available tool names."""
    return list(LEDIDI_TOOL_FUNCTIONS.keys())
