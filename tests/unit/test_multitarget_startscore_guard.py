"""A multi-target run must never report a scalar start_score as comparable.

_START_SCORE_ALLOWLIST holds SCALAR (t, b) functions: log_gap(t,b), t-b, t. For
K>1 targets, start_target_mean is a mean ACROSS targets, so the scalar formula is
not the soft-min the optimizer actually scores with. If the multi-target case is
allowed into the allowlist branch it produces a start_score by the wrong formula
AND sets improvement_comparable=True -- the success-shaped wrong answer D06 exists
to remove.

The `_multitarget` term was present on integration/run4 (the composition verified
at 2212 passed / 0 failed) and was lost when the four stacked decima PRs merged
into cre-designbench. This test exists so it cannot be lost again silently: the
branch only fires when the optimizer reports no start_score, so nothing else in
the suite covers it.
"""

import ast
from pathlib import Path

import pytest

SRC = Path("src/agenticcre/sdk/tools/decima_tools.py")


@pytest.fixture(scope="module")
def guard_test():
    """The elif that routes an unreadable seed score to the linear fallback."""
    if not SRC.exists():
        pytest.skip(f"{SRC} not present")
    tree = ast.parse(SRC.read_text())
    for node in ast.walk(tree):
        if not isinstance(node, ast.If):
            continue
        src = ast.unparse(node.test)
        if "_START_SCORE_ALLOWLIST" in src and "temporal_pattern" in src:
            return src
    pytest.fail("could not find the start_score fallback guard in decima_tools.py")


def test_the_guard_routes_multitarget_to_the_fallback(guard_test):
    assert "_multitarget" in guard_test, (
        "the start_score fallback guard does not mention _multitarget, so a K>1 run "
        "whose objective_mode is in the allowlist will be scored by a SCALAR formula "
        "and reported as improvement_comparable=True. Guard is:\n  " + guard_test
    )


def test_the_allowlist_entries_really_are_scalar(guard_test):
    """The reason the guard is needed: every entry takes exactly (t, b)."""
    tree = ast.parse(SRC.read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(
            getattr(t, "id", None) == "_START_SCORE_ALLOWLIST" for t in node.targets
        ):
            assert isinstance(node.value, ast.Dict) and node.value.values, "allowlist is empty"
            for fn in node.value.values:
                assert isinstance(fn, ast.Lambda), "allowlist entries must stay simple lambdas"
                n = len(fn.args.args)
                assert n == 2, (
                    f"an allowlist entry takes {n} args, not 2. If these stopped being "
                    "scalar (t, b) functions, re-derive whether the _multitarget guard "
                    "is still the right fix rather than deleting this test."
                )
            return
    pytest.fail("_START_SCORE_ALLOWLIST assignment not found")
