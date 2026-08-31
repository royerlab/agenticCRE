"""Ledidi's objective must not be a setpoint inside the reachable range.

Ledidi minimises (output - y_bar)^2, and this wrapper's output is -specificity.
So y_bar IS the specificity being aimed at. Hardcoding it to -1.0 made the arm
measure "can Ledidi reach 1.0" rather than "how specific can Ledidi get": the
gradient vanishes exactly at 1.0 and overshoot is pushed back down. Five MHB
runs landed at 0.9737-1.0028 with the output loss driven to 4e-6, the objective
satisfied rather than exhausted.

Run4 defaults its optimizer to Ledidi, so a regression here caps every design in
the benchmark at the setpoint and looks like a uniform quality drop with no
cause visible in any trace. These checks are static: no GPU, no model load.
"""

import inspect
import re
from pathlib import Path

import pytest

SRC = Path("src/agenticcre/sdk/tools/ledidi_tools.py")

# The best specificity measured on this oracle across all seven optimizer arms is
# ~1.13 (real-reporter scaffold, n=5). A setpoint must sit clear of that, or the
# objective stops being a maximisation before the arm is exhausted.
BEST_MEASURED_SPECIFICITY = 1.13


@pytest.fixture(scope="module")
def source():
    if not SRC.exists():
        pytest.skip(f"{SRC} not present")
    return SRC.read_text()


def test_the_setpoint_is_a_parameter_not_a_literal(source):
    assert "target_specificity" in source, (
        "y_bar must be driven by a named parameter so it can be swept rather than argued about"
    )
    y_bar_lines = [ln for ln in source.splitlines() if re.match(r"\s*y_bar\s*=", ln)]
    assert y_bar_lines, "no y_bar assignment found"
    for ln in y_bar_lines:
        assert "target_specificity" in ln, (
            f"y_bar is assigned from something other than target_specificity: {ln.strip()!r}. "
            "A hardcoded value here is the defect this test exists to catch."
        )
        assert not re.search(r"\[\[\s*-?1\.0\s*\]\]", ln), (
            f"y_bar reverted to the hardcoded -1.0 setpoint: {ln.strip()!r}"
        )


def test_the_default_setpoint_is_beyond_the_reachable_range(source):
    """Below the best measured specificity, the objective is a target, not a maximum."""
    from agenticcre.sdk.tools import ledidi_tools

    default = inspect.signature(ledidi_tools.ledidi_edit).parameters["target_specificity"].default
    assert isinstance(default, (int, float)), f"target_specificity default is {default!r}"
    assert default > BEST_MEASURED_SPECIFICITY, (
        f"default setpoint {default} sits at or below the best measured specificity "
        f"{BEST_MEASURED_SPECIFICITY}, so the gradient vanishes before the arm is exhausted "
        "and every Run4 design is capped there"
    )


def test_the_result_records_the_setpoint_it_aimed_at(source):
    """A run that stops near its setpoint hit its target, not its ceiling. Say which."""
    assert '"target_specificity"' in source, (
        "the result dict must record target_specificity, or a reader cannot tell a "
        "converged run from a capped one"
    )
