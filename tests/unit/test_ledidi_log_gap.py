"""Unit tests for Ledidi's specificity loss, incl. the new log_gap objective.

CPU-only, no model/GPU: tests the pure `_neg_specificity` helper on stub tensors.
Run: TEST_MODE=fast python -m pytest tests/unit/test_ledidi_log_gap.py -q
"""

import importlib.util
from pathlib import Path

import pytest

torch = pytest.importorskip("torch")

# Import the module under test by file path so this exercises THIS worktree's
# copy regardless of where the editable `agenticcre` install points.
_MOD = (
    Path(__file__).resolve().parents[2]
    / "src" / "agenticcre" / "sdk" / "tools" / "ledidi_tools.py"
)
_spec = importlib.util.spec_from_file_location("ledidi_tools_under_test", _MOD)
ledidi_tools = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ledidi_tools)


def test_neg_specificity_simple_matches_difference():
    T = torch.tensor([[0.2]])
    B = torch.tensor([[0.05]])
    out = ledidi_tools._neg_specificity(T, B, objective_mode="simple")
    assert torch.allclose(out, -(T - B))


def test_neg_specificity_log_gap_formula():
    T = torch.tensor([[0.2]])
    B = torch.tensor([[0.05]])
    eps = 0.1
    out = ledidi_tools._neg_specificity(T, B, objective_mode="log_gap", ratio_epsilon=eps)
    expected = -(torch.log(T + eps) - torch.log(B + eps))
    assert torch.allclose(out, expected)


def test_neg_specificity_log_gap_gradient_sign():
    # Minimizing the loss should push the target up and the background down.
    T = torch.tensor([[0.2]], requires_grad=True)
    B = torch.tensor([[0.05]], requires_grad=True)
    loss = ledidi_tools._neg_specificity(
        T, B, objective_mode="log_gap", ratio_epsilon=0.1
    ).sum()
    loss.backward()
    assert T.grad.item() < 0  # higher target -> lower loss
    assert B.grad.item() > 0  # higher background -> higher loss


def test_neg_specificity_default_is_simple():
    T = torch.tensor([[0.3]])
    B = torch.tensor([[0.1]])
    assert torch.allclose(ledidi_tools._neg_specificity(T, B), -(T - B))


def test_neg_specificity_unknown_mode_raises():
    T = torch.tensor([[0.2]])
    B = torch.tensor([[0.05]])
    with pytest.raises(ValueError):
        ledidi_tools._neg_specificity(T, B, objective_mode="bogus")
