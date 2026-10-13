"""Celltype-aware ``decima_predict`` reports a target-vs-background summary.

Mocks ``get_tools_instance`` so no GPU and no model are required.

WHAT CHANGED UNDER THIS FIXTURE, 2026-09-18. The stage string used to be the
literal ``"16hpf"``. That is a ZEBRAHUB label, and the batch drives the
DANIOCELL checkpoint, whose stage vocabulary holds hpf RANGES (`' 14-21'`) and
no ``<n>hpf`` string at all. ``resolve_stage`` now refuses a stage outside the
configured checkpoint's vocabulary, so the old fixture raised
``StageVocabularyError`` before reaching the behaviour it was written to check.
The refusal is the behaviour this batch needs — the pre-refusal call came back
as a green zero-target/zero-background result — so the FIXTURE is what was
stale. It now takes its stage from the configured checkpoint's own vocabulary,
and the refusal itself is pinned by
``test_decima_predict_celltype_guard.py::test_a_stage_from_the_other_checkpoint_is_refused``.
"""

from unittest.mock import patch

import numpy as np
import pytest

from agenticcre.sdk.tools import decima_tools

# DanioCell spells the region with a hyphen. The label never reaches a real
# task table here (``filter_celltypes`` is mocked), but a fixture that names a
# label no checkpoint carries is a trap for the next reader.
CELLTYPE = "midbrain-hindbrain boundary"

# Global aggregate keys, which the celltype summary must ADD to rather than
# replace: a caller that asked for a target still gets the whole-panel numbers.
AGGREGATE_KEYS = ("shape", "num_tasks", "mean", "max", "min", "std")


@pytest.fixture
def daniocell(monkeypatch):
    """Pin the CONFIGURED checkpoint to DanioCell and hand back its vocabulary.

    ``_detect_checkpoint`` is the seam the runtime documents for exactly this
    (``decima_tools.py:226-236``): replacing it needs no checkpoint file. The
    test then reads the stage it passes OUT of that vocabulary, so it pins
    "the configured checkpoint's own stage", not a literal that is right on one
    checkpoint and refused on the other.
    """
    monkeypatch.setattr(
        decima_tools,
        "_detect_checkpoint",
        lambda: {"checkpoint": "daniocell", "reason": "pinned by test", "path": None},
    )
    info = decima_tools.checkpoint_stage_vocabulary()
    assert info["checkpoint"] == "daniocell"
    assert info["default"] in info["vocabulary"], (
        "the pin is broken: the default stage is not in the vocabulary it came from"
    )
    return info


def _designer(gd, target_value, background_value):
    """Wire the mocked tools: 2 target heads, 2 background heads, 4 tasks."""
    designer = gd.return_value
    designer.predict_activity.return_value = np.array(
        [target_value, target_value, background_value, background_value]
    )
    designer.filter_celltypes.return_value = (
        type("T", (), {"index": type("I", (), {"values": np.array([0, 1])})()})(),
        type("B", (), {"index": type("I", (), {"values": np.array([2, 3])})()})(),
    )
    return designer


def _predict(stage, target_value=7.0, background_value=1.0):
    with patch.object(decima_tools, "get_tools_instance") as gd:
        designer = _designer(gd, target_value, background_value)
        out = decima_tools.decima_predict(
            "A" * 200, target_celltype=CELLTYPE, timepoint=stage,
        )
    return out, designer


def test_decima_predict_reports_celltype_specific_when_requested(daniocell):
    """The celltype summary carries the filtered means and their counts."""
    out, _ = _predict(daniocell["default"])

    assert out["target_mean"] == 7.0
    assert out["background_mean"] == 1.0
    assert out["target_count"] == 2
    assert out["background_count"] == 2
    assert out["log_gap"] > 0


def test_the_summary_is_added_to_the_whole_panel_numbers_not_instead_of_them(
    daniocell,
):
    """Asking for a target must not cost a caller the global aggregates."""
    out, _ = _predict(daniocell["default"])

    for key in AGGREGATE_KEYS:
        assert key in out, f"celltype request dropped the aggregate key {key!r}"
    # Over [7, 7, 1, 1]: the aggregate is the whole panel, not the target.
    assert out["mean"] == pytest.approx(4.0)
    assert out["num_tasks"] == 4


def test_log_gap_is_the_natural_log_definition_the_optimizer_uses(daniocell):
    """``log_gap`` must be ln(T + eps) - ln(B + eps), NOT log2(T / B).

    Until 2026-09-24 this field held ``np.log2(max(T, 1e-8) / max(B, 1e-8))``
    while carrying the name ``log_gap``. Four of the twelve cells in the
    2026-09-18 Vera batch read their per-target gap from the predictor and the
    other eight read it from the optimizer, so those four published gaps
    inflated by 1 / ln(2) = 1.442695 and could not be compared with the rest.

    This pins the DEFINITION, which is the thing that was wrong. The earlier
    version of this test pinned scale invariance instead, a property that holds
    for a bare ratio and that an additive epsilon deliberately breaks, so it
    failed on the fix rather than on the defect.
    """
    import numpy as np
    from agenticcre.sdk.tools.decima_tools import default_ratio_epsilon

    eps = default_ratio_epsilon()
    stage = daniocell["default"]

    out, _ = _predict(stage, target_value=7.0, background_value=1.0)
    expected = float(np.log(7.0 + eps) - np.log(1.0 + eps))
    assert out["log_gap"] == pytest.approx(expected)
    # `main` publishes this definition under the id `ln_additive_eps`
    # (sdk/tools/decima_tools.LOG_GAP_DEFINITION_ID). The branch that wrote
    # this test had spelled the formula out in the id. The FORMULA is
    # identical; only the label differs, and main's is the one already in
    # published results, so the id is read from the module rather than
    # re-spelled here.
    from agenticcre.sdk.tools.decima_tools import LOG_GAP_DEFINITION_ID

    assert out["log_gap_definition_id"] == LOG_GAP_DEFINITION_ID
    assert LOG_GAP_DEFINITION_ID == "ln_additive_eps"
    assert out["log_gap_epsilon"] == pytest.approx(eps)

    # The regression guard: the old form and the new one must not coincide here.
    assert out["log_gap"] != pytest.approx(float(np.log2(7.0 / 1.0)))

    # Equal means give a zero gap at any epsilon.
    same, _ = _predict(stage, target_value=3.0, background_value=3.0)
    assert same["log_gap"] == pytest.approx(0.0)

    # Scale invariance survives only at eps = 0, where the gap is ln(T / B).
    if eps == 0:
        small, _ = _predict(stage, target_value=7.0, background_value=1.0)
        large, _ = _predict(stage, target_value=70.0, background_value=10.0)
        assert large["log_gap"] == pytest.approx(small["log_gap"])


def test_the_stage_reaches_filter_celltypes_as_it_was_written(daniocell):
    """The caller's spelling survives: padding is irrelevant to matching, and
    rewriting it would change what ``result['timepoint']`` reports."""
    stage = daniocell["default"]
    assert stage != stage.strip(), (
        "this checkpoint's default lost its padding; pick another padded label"
    )
    out, designer = _predict(stage)

    assert designer.filter_celltypes.call_args.kwargs["timepoint"] == stage
    assert out["timepoint"] == stage
    assert out["target_celltype"] == CELLTYPE


def test_omitting_the_stage_takes_the_configured_checkpoints_default(daniocell):
    """The signature default is a sentinel, so an omitted stage resolves HERE.

    The batch depends on this: a hardcoded ``"16hpf"`` default matched zero
    DanioCell heads and returned a green zero-of-zero.
    """
    with patch.object(decima_tools, "get_tools_instance") as gd:
        designer = _designer(gd, 7.0, 1.0)
        out = decima_tools.decima_predict("A" * 200, target_celltype=CELLTYPE)

    assert designer.filter_celltypes.call_args.kwargs["timepoint"] == (
        daniocell["default"]
    )
    assert out["timepoint"] == daniocell["default"]
