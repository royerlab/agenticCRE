"""Both log_gap sites in ledidi_tools are guarded, and the reason reaches the caller.

WHAT WAS WRONG. ``ledidi_tools.py`` took a raw log of ``mean + ratio_epsilon``
in two places: ``_neg_specificity`` (``torch.log``, on the differentiable path)
and ``_score`` (``np.log``, on the reporting path). Decima heads are
unconstrained reals, so that argument can be zero or negative, and the wet-lab
batch runs at ``ratio_epsilon 0``, where there is no additive cushion at all.
Measured on this tree before the guard landed, torch 2.6.0 / numpy 1.26.4:

    _score,           T=+0.500 B= 0.000 -> +inf  (RuntimeWarning)
    _score,           T=-0.010 B=+0.500 ->  nan  (RuntimeWarning)
    _neg_specificity, T=+0.500 B= 0.000 -> -inf  (NO warning)
    _neg_specificity, T=-0.010 B=+0.500 ->  nan  (NO warning)

and on the torch branch the nan survived ``backward()``: ``d/dT`` and ``d/dB``
were both nan with zero warnings emitted across the whole forward and backward.
``ledidi_edit`` and ``ledidi_optimize`` are both in the batch's
``OPTIMIZER_TOOLS`` in the design-batch runner used for the wet-lab batch, which
this repository does not track, so the batch can reach this.

WHY THE PATH IS INERT TODAY, AND WHY THAT IS NOT A REASON TO LEAVE IT. The
predictions ``ledidi_tools.py`` feeds in come from an exp-activated head
(``decima/lightning.py:101`` sets the activation to ``torch.exp``), so they are
strictly positive by construction. That is a property of the MODEL WIRING, not
of this code, and at ``ratio_epsilon 0`` nothing else stands between a changed
activation and a nan in Ledidi's weight matrix.

HOW TO RUN THIS AGAINST THE PRE-GUARD CODE, which is how the central tests were
shown to be non-vacuous:

    git show HEAD:src/agenticcre/sdk/tools/ledidi_tools.py > /tmp/baseline.py
    LEDIDI_TOOLS_PATH=/tmp/baseline.py pytest tests/unit/test_ledidi_log_guard.py

``test_the_unguarded_expression_really_is_broken`` re-derives the pre-guard
arithmetic inline, so even without that override this file proves it is testing
a real defect rather than an always-true property.
"""

from __future__ import annotations

import importlib.util
import os
import warnings
from pathlib import Path

import numpy as np
import pytest

torch = pytest.importorskip("torch")

# Import the module under test by file path, so this exercises THIS worktree's
# copy regardless of where the editable `agenticcre` install points, and so the
# same file can be pointed at a pre-guard baseline via LEDIDI_TOOLS_PATH.
_DEFAULT_MOD = (
    Path(__file__).resolve().parents[2]
    / "src" / "agenticcre" / "sdk" / "tools" / "ledidi_tools.py"
)
_MOD = Path(os.environ.get("LEDIDI_TOOLS_PATH", _DEFAULT_MOD))
_spec = importlib.util.spec_from_file_location("ledidi_tools_under_test", _MOD)
lt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lt)

# The floor and the reason vocabulary belong to the objective path's guard.
# Imported rather than restated so this file cannot pin a second mechanism.
from agenticcre.tools.zebrafish_decima_tools import (  # noqa: E402
    LOG_ARGUMENT_FLOOR,
    _log_guarded,
)

LOG_FLOOR = float(np.log(LOG_ARGUMENT_FLOOR))

# Every way a log_gap argument goes degenerate at ratio_epsilon 0, with the
# reason string the objective path's guard gives it.
#   (label, target_mean, background_mean, target_reason, background_reason)
DEGENERATE = [
    ("background_zero", 0.5, 0.0, None, "background_log_argument_zero"),
    ("target_zero", 0.0, 0.5, "target_log_argument_zero", None),
    ("target_negative", -0.01, 0.5, "target_log_argument_negative", None),
    ("background_negative", 0.5, -0.01, None, "background_log_argument_negative"),
    (
        "both_zero", 0.0, 0.0,
        "target_log_argument_zero", "background_log_argument_zero",
    ),
]


def _expected_reason(target_reason, background_reason):
    if target_reason and background_reason:
        return f"{target_reason}+{background_reason}"
    return target_reason or background_reason


def _expected_gap(target_mean, background_mean, target_reason, background_reason):
    """log(T) - log(B), with a floored side contributing log(LOG_ARGUMENT_FLOOR)."""
    t_log = LOG_FLOOR if target_reason else float(np.log(target_mean))
    b_log = LOG_FLOOR if background_reason else float(np.log(background_mean))
    return t_log - b_log


# ---------------------------------------------------------------------------
# Central tests: a non-positive mean at ratio_epsilon 0 is floored and reported
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "label,target,background,t_reason,b_reason", DEGENERATE,
    ids=[d[0] for d in DEGENERATE],
)
def test_numpy_branch_floors_and_reports(label, target, background, t_reason, b_reason):
    """_score must return a finite floored number plus a reason, never nan/inf."""
    with warnings.catch_warnings():
        warnings.simplefilter("error")  # a surviving RuntimeWarning fails here
        value, reason = lt._score(
            target, background,
            objective_mode="log_gap", ratio_epsilon=0.0, return_guard=True,
        )

    assert np.isfinite(value), (
        f"{label}: _score returned {value!r}; a non-positive mean must be "
        f"floored, not turned into nan or +/-inf"
    )
    assert reason == _expected_reason(t_reason, b_reason)
    assert value == pytest.approx(
        _expected_gap(target, background, t_reason, b_reason)
    )


@pytest.mark.parametrize(
    "label,target,background,t_reason,b_reason", DEGENERATE,
    ids=[d[0] for d in DEGENERATE],
)
def test_torch_branch_floors_and_reports(label, target, background, t_reason, b_reason):
    """_neg_specificity must do the same, on the branch that emits no warning."""
    T = torch.tensor([[target]], dtype=torch.float32)
    B = torch.tensor([[background]], dtype=torch.float32)

    loss, reason = lt._neg_specificity(
        T, B, objective_mode="log_gap", ratio_epsilon=0.0, return_guard=True,
    )

    assert bool(torch.isfinite(loss).all()), (
        f"{label}: _neg_specificity returned {loss.item()!r}; torch.log emits no "
        f"warning at all, so an unfloored nan here reaches the weights silently"
    )
    assert reason == _expected_reason(t_reason, b_reason)
    # _neg_specificity negates the gap (it is a loss to minimise).
    assert loss.item() == pytest.approx(
        -_expected_gap(target, background, t_reason, b_reason), rel=1e-5,
    )


@pytest.mark.parametrize(
    "label,target,background", [(d[0], d[1], d[2]) for d in DEGENERATE],
    ids=[d[0] for d in DEGENERATE],
)
def test_torch_branch_nan_never_reaches_backward(label, target, background):
    """The floored term must yield a finite gradient, not a nan one.

    This is the failure the guard exists to stop: a nan gradient poisons every
    weight it touches and nothing is printed.
    """
    T = torch.tensor([[target]], dtype=torch.float32, requires_grad=True)
    B = torch.tensor([[background]], dtype=torch.float32, requires_grad=True)

    loss, _ = lt._neg_specificity(
        T, B, objective_mode="log_gap", ratio_epsilon=0.0, return_guard=True,
    )
    # Same shape as the real objective: Ledidi minimises (output - y_bar)^2.
    (loss - torch.tensor([[-5.0]])).pow(2).mean().backward()

    assert torch.isfinite(T.grad).all(), f"{label}: d/dT was {T.grad}"
    assert torch.isfinite(B.grad).all(), f"{label}: d/dB was {B.grad}"


@pytest.mark.parametrize(
    "label,target,background,t_reason,b_reason", DEGENERATE,
    ids=[d[0] for d in DEGENERATE],
)
def test_floored_side_gets_exactly_zero_gradient(
    label, target, background, t_reason, b_reason,
):
    """A floored term is a constant, so it pushes the optimizer nowhere.

    That is deliberate and it is why the reason has to be reported: the guard
    keeps the run alive, it does not repair the measurement. A well-conditioned
    side in the same call keeps its real gradient.
    """
    T = torch.tensor([[target]], dtype=torch.float32, requires_grad=True)
    B = torch.tensor([[background]], dtype=torch.float32, requires_grad=True)

    loss, _ = lt._neg_specificity(
        T, B, objective_mode="log_gap", ratio_epsilon=0.0, return_guard=True,
    )
    loss.sum().backward()

    if t_reason:
        assert T.grad.item() == 0.0, f"{label}: floored target grad {T.grad.item()}"
    else:
        assert T.grad.item() != 0.0, f"{label}: clean target lost its gradient"
    if b_reason:
        assert B.grad.item() == 0.0, f"{label}: floored background grad {B.grad.item()}"
    else:
        assert B.grad.item() != 0.0, f"{label}: clean background lost its gradient"


def test_batched_tensor_is_guarded_elementwise():
    """_neg_specificity sees (batch, 1), not a scalar.

    batch_size defaults to 2 in ledidi_edit and 16 in ledidi_optimize, so a
    scalar-only guard would either crash or judge the whole batch by one row.
    """
    T = torch.tensor([[0.5], [-0.01], [0.2]], dtype=torch.float32)
    B = torch.tensor([[0.5], [0.5], [0.5]], dtype=torch.float32)

    loss, reason = lt._neg_specificity(
        T, B, objective_mode="log_gap", ratio_epsilon=0.0, return_guard=True,
    )

    assert bool(torch.isfinite(loss).all())
    assert reason == "target_log_argument_negative"
    # The clean rows keep the exact unguarded value; only row 1 is floored.
    for row in (0, 2):
        assert loss[row].item() == pytest.approx(
            -(float(np.log(T[row].item())) - float(np.log(B[row].item()))), rel=1e-5,
        )
    assert loss[1].item() == pytest.approx(-(LOG_FLOOR - float(np.log(0.5))), rel=1e-5)


# ---------------------------------------------------------------------------
# A well-conditioned call must be untouched -- demonstrated, not asserted
# ---------------------------------------------------------------------------

WELL_CONDITIONED = [
    (0.5, 0.05),
    (0.2, 0.05),
    (4.1e-4, 0.020379),   # worst group measured on the batch's tasks: pax2a,
                          # "optic cup @ 14-21", gap -3.9041 at ratio_epsilon 0
    (3.14159, 1.0),
    (1e-6, 1e-3),
]


@pytest.mark.parametrize("target,background", WELL_CONDITIONED)
@pytest.mark.parametrize("epsilon", [0.0, 0.01, 0.1])
def test_well_conditioned_numpy_score_is_bit_for_bit_unchanged(
    target, background, epsilon,
):
    """Identical BITS to the expression the guard replaced, not merely close."""
    guarded, reason = lt._score(
        target, background,
        objective_mode="log_gap", ratio_epsilon=epsilon, return_guard=True,
    )
    unguarded = float(
        np.log(target + epsilon) - np.log(background + epsilon)
    )

    assert reason is None
    assert guarded.hex() == unguarded.hex(), (
        f"guarded {guarded!r} ({guarded.hex()}) != "
        f"unguarded {unguarded!r} ({unguarded.hex()})"
    )


@pytest.mark.parametrize("target,background", WELL_CONDITIONED)
@pytest.mark.parametrize("epsilon", [0.0, 0.01, 0.1])
def test_well_conditioned_torch_loss_is_bit_for_bit_unchanged(
    target, background, epsilon,
):
    """Same on the differentiable branch, via torch.equal (exact, not allclose)."""
    T = torch.tensor([[target]], dtype=torch.float64)
    B = torch.tensor([[background]], dtype=torch.float64)

    guarded, reason = lt._neg_specificity(
        T, B, objective_mode="log_gap", ratio_epsilon=epsilon, return_guard=True,
    )
    unguarded = -(torch.log(T + epsilon) - torch.log(B + epsilon))

    assert reason is None
    assert torch.equal(guarded, unguarded), (
        f"guarded {guarded.tolist()} != unguarded {unguarded.tolist()}"
    )


def test_well_conditioned_gradient_is_unchanged():
    """The guard must not perturb the gradient a clean call produces."""
    def grad_of(fn):
        T = torch.tensor([[0.2]], dtype=torch.float64, requires_grad=True)
        B = torch.tensor([[0.05]], dtype=torch.float64, requires_grad=True)
        fn(T, B).sum().backward()
        return T.grad.item(), B.grad.item()

    guarded = grad_of(lambda T, B: lt._neg_specificity(
        T, B, objective_mode="log_gap", ratio_epsilon=0.0,
    ))
    unguarded = grad_of(lambda T, B: -(torch.log(T) - torch.log(B)))
    assert guarded == unguarded


def test_simple_mode_is_untouched_and_never_guards():
    """"simple" takes no log, so it can never floor and never reports a reason."""
    T = torch.tensor([[0.3]])
    B = torch.tensor([[0.1]])
    loss, reason = lt._neg_specificity(T, B, return_guard=True)
    assert reason is None
    assert torch.equal(loss, -(T - B))

    value, reason = lt._score(-1.0, 2.0, objective_mode="simple", return_guard=True)
    assert reason is None
    assert value == pytest.approx(-3.0)


def test_unknown_mode_still_raises_on_both_branches():
    with pytest.raises(ValueError, match="unknown objective_mode"):
        lt._neg_specificity(torch.tensor([[0.2]]), torch.tensor([[0.1]]), "nope")
    with pytest.raises(ValueError, match="unknown objective_mode"):
        lt._score(0.2, 0.1, objective_mode="nope")


# ---------------------------------------------------------------------------
# One mechanism, not two
# ---------------------------------------------------------------------------

def test_guard_reuses_the_objective_paths_floor():
    """The floor is imported from the objective path, not redefined here.

    A second floor constant in a second file is how two functions named
    log_gap end up disagreeing.
    """
    source = _MOD.read_text()
    assert "LOG_ARGUMENT_FLOOR" in source, (
        "ledidi_tools does not reference tools.zebrafish_decima_tools' floor"
    )
    assert "from agenticcre.tools.zebrafish_decima_tools import" in source

    # The floored numpy score lands exactly on that shared constant.
    value, _ = lt._score(
        0.0, 1.0, objective_mode="log_gap", ratio_epsilon=0.0, return_guard=True,
    )
    assert value == pytest.approx(LOG_FLOOR - float(np.log(1.0)))


@pytest.mark.parametrize(
    "label,target,background,t_reason,b_reason", DEGENERATE,
    ids=[d[0] for d in DEGENERATE],
)
def test_both_branches_give_the_same_reason_string(
    label, target, background, t_reason, b_reason,
):
    """A reason must not mean one thing in torch and another in numpy."""
    _, numpy_reason = lt._score(
        target, background,
        objective_mode="log_gap", ratio_epsilon=0.0, return_guard=True,
    )
    _, torch_reason = lt._neg_specificity(
        torch.tensor([[target]], dtype=torch.float32),
        torch.tensor([[background]], dtype=torch.float32),
        objective_mode="log_gap", ratio_epsilon=0.0, return_guard=True,
    )
    assert numpy_reason == torch_reason == _expected_reason(t_reason, b_reason)


def test_reason_vocabulary_comes_from_the_objective_path():
    """Every reason this module emits is one _log_guarded itself produces."""
    emitted = set()
    for _, target, background, _, _ in DEGENERATE:
        _, reason = lt._score(
            target, background,
            objective_mode="log_gap", ratio_epsilon=0.0, return_guard=True,
        )
        emitted.update(reason.split("+"))

    from_objective_path = {
        _log_guarded(value, role)[1]
        for value in (0.0, -0.01, float("nan"), float("inf"))
        for role in ("target", "background")
    }
    assert emitted <= from_objective_path, emitted - from_objective_path


# ---------------------------------------------------------------------------
# The reason has to reach the caller
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "call",
    [
        pytest.param(
            lambda: lt._score(0.5, 0.0, objective_mode="log_gap", ratio_epsilon=0.0),
            id="_score",
        ),
        pytest.param(
            lambda: lt._neg_specificity(
                torch.tensor([[0.5]]), torch.tensor([[0.0]]),
                objective_mode="log_gap", ratio_epsilon=0.0,
            ),
            id="_neg_specificity",
        ),
    ],
)
def test_legacy_signature_warns_rather_than_going_quiet(call):
    """A caller that does not ask for the reason still gets told.

    Dropping the reason would rebuild the original defect: a wrong number
    nobody is told about, now floored instead of nan.
    """
    with pytest.warns(RuntimeWarning, match="floored"):
        call()


def test_a_clean_call_warns_about_nothing():
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        lt._score(0.5, 0.05, objective_mode="log_gap", ratio_epsilon=0.0)
        lt._neg_specificity(
            torch.tensor([[0.5]]), torch.tensor([[0.05]]),
            objective_mode="log_gap", ratio_epsilon=0.0,
        )


def _fake_edit_result(final_score, score_guard=None, seq="ACGT"):
    """The subset of ledidi_edit's result dict that ledidi_optimize reads."""
    return {
        "edited_sequence": seq,
        "final_score": final_score,
        "start_score": 0.0,
        "improvement": final_score,
        "num_edits": 1,
        "edit_positions": [],
        "target_activity": 1.0,
        "background_activity": 0.1,
        "score_guard": score_guard,
        "floor_fired_reasons": [score_guard] if score_guard else [],
        "scores_are_measurements": score_guard is None,
        # `ledidi_optimize_sequence` always returns this, and `ledidi_optimize`
        # now reads it on every path rather than only on the cassette path. A
        # stub that omits a key the real function always sets is a stub that
        # models the wrong function. "simple" is the faithful value here:
        # `resolve_cassette_ledidi_objective` returns None without an imported
        # reporter, and the loop then passes `objective or "simple"`.
        "objective_mode": "simple",
    }


def test_optimize_does_not_let_a_floored_restart_win(monkeypatch):
    """A floored gap is inflated when the background was degenerate.

    Ranking it against a real score would let the defect pick the winner, so
    the floored restart is held out of the comparison.
    """
    results = iter([
        _fake_edit_result(99.0, "background_log_argument_zero", seq="FLOORED"),
        _fake_edit_result(1.5, None, seq="CLEAN"),
    ])
    monkeypatch.setattr(lt, "ledidi_edit", lambda **kw: next(results))

    out = lt.ledidi_optimize(
        target_celltype="notochord", start_sequence="ACGT" * 50,
        n_restarts=2, verbose=False,
    )

    assert out["best_sequence"] == "CLEAN"
    assert out["best_score"] == pytest.approx(1.5)
    assert out["score_guard"] is None
    assert out["selection_guard"] is None
    assert out["scores_are_measurements"] is True
    # The losing restart's defect is still reported.
    assert out["floor_fired_reasons"] == ["background_log_argument_zero"]
    assert out["floor_fired_restarts"] == 1


def test_optimize_flags_a_fallback_when_every_restart_was_floored(monkeypatch):
    """Nothing clean came back, so say so rather than returning a bare number."""
    results = iter([
        _fake_edit_result(99.0, "background_log_argument_zero", seq="A"),
        _fake_edit_result(50.0, "target_log_argument_negative", seq="B"),
    ])
    monkeypatch.setattr(lt, "ledidi_edit", lambda **kw: next(results))

    out = lt.ledidi_optimize(
        target_celltype="notochord", start_sequence="ACGT" * 50,
        n_restarts=2, verbose=False,
    )

    assert out["selection_guard"] == "no_unfloored_restart"
    assert out["scores_are_measurements"] is False
    assert out["score_guard"] == "background_log_argument_zero"
    assert out["floor_fired_restarts"] == 2


def test_edit_result_contract_names_the_reporting_keys():
    """ledidi_edit must build the keys ledidi_optimize and the batch read.

    Running ledidi_edit needs a GPU and a 524 kb Decima forward pass, so the
    contract is pinned against the source instead. Named keys, so a rename
    fails here rather than silently emptying the report.
    """
    source = _MOD.read_text()
    for key in (
        '"score_guard"',
        '"start_score_guard"',
        '"final_score_guard"',
        '"floor_fired_forward_passes"',
        '"floor_fired_reasons"',
        '"scores_are_measurements"',
    ):
        assert key in source, f"ledidi_edit no longer reports {key}"
    # The torch branch fires inside the optimization loop; the wrapper has to
    # accumulate the reasons or there is no trace of them at all.
    assert "self.guard_reasons.add(guard_reason)" in source
    assert "self.guarded_forward_passes += 1" in source
    # ...and it only has a reason to accumulate if it asked for one.
    assert "return_guard=True" in source


def test_every_log_in_this_module_goes_through_the_guard():
    """No raw np.log / torch.log survives outside the guard helpers.

    A guard on one of two sites is worse than none, because the other looks
    protected. This is a source scan so a log added tomorrow fails here.
    """
    import ast

    tree = ast.parse(_MOD.read_text())
    # The two helpers that ARE the guard, plus the test-only re-derivation.
    exempt = {"_torch_log_guarded"}

    offenders = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if node.name in exempt:
            continue
        for inner in ast.walk(node):
            if not isinstance(inner, ast.Call):
                continue
            func = inner.func
            if (
                isinstance(func, ast.Attribute)
                and func.attr == "log"
                and isinstance(func.value, ast.Name)
                and func.value.id in ("np", "numpy", "torch")
            ):
                offenders.append(f"{node.name}:{inner.lineno} {func.value.id}.log")

    assert offenders == [], (
        "raw log calls outside the guard helpers: " + ", ".join(offenders)
    )


# ---------------------------------------------------------------------------
# Proof the tests above are not vacuous
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "label,target,background", [(d[0], d[1], d[2]) for d in DEGENERATE],
    ids=[d[0] for d in DEGENERATE],
)
def test_the_unguarded_expression_really_is_broken(label, target, background):
    """Re-derive the pre-guard arithmetic and show it fails the central assertion.

    Without this, "the guard returns a finite number" could be true of code
    that never had a problem. Every case here is one the guard now catches.
    """
    epsilon = 0.0
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        numpy_value = float(
            np.log(target + epsilon) - np.log(background + epsilon)
        )
        torch_value = -(
            torch.log(torch.tensor([[target + epsilon]]))
            - torch.log(torch.tensor([[background + epsilon]]))
        )

    assert not np.isfinite(numpy_value), (
        f"{label}: the unguarded np.log expression returned a finite "
        f"{numpy_value}, so this case does not exercise the guard"
    )
    assert not bool(torch.isfinite(torch_value).all()), (
        f"{label}: the unguarded torch.log expression returned a finite "
        f"{torch_value.item()}, so this case does not exercise the guard"
    )


def test_the_unguarded_torch_expression_is_silent():
    """torch.log warns about nothing, which is what makes this branch worse.

    numpy at least prints a RuntimeWarning. The torch branch's nan reaches the
    weights through backward() with nothing printed anywhere.
    """
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        T = torch.tensor([[-0.01]], requires_grad=True)
        B = torch.tensor([[0.5]], requires_grad=True)
        loss = -(torch.log(T) - torch.log(B))
        (loss - torch.tensor([[-5.0]])).pow(2).mean().backward()

    assert bool(torch.isnan(T.grad).all()), "expected the unguarded nan gradient"
    assert [str(w.message) for w in caught] == [], (
        "torch emitted a warning; the 'silent' claim in this module's docstring "
        "would need revising"
    )
