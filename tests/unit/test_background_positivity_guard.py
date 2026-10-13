"""A log or a ratio on an objective path must not answer with inf, nan or silence.

Three defects are pinned here. All three were live in a green suite, because
every one of them surfaces as a numpy RuntimeWarning (printed once per process,
swallowed by pytest) or, on the torch path, as nothing at all.

1. FASTSEQPROP HARD EVAL. `optimize_sequence_gradient` scores its hard sequence
   with log(T + eps) - log(B + eps). Decima heads are unconstrained reals, so a
   mean can be negative; at the path's own default eps the log argument then
   goes non-positive and np.log manufactures a nan. Measured on this tree
   before the guard: 29 of 40 seeds of the mock in tests/unit/test_fastseqprop.py
   reach it, the trajectory CSV stores NaN in `loss` and `hard_score`, and
   because `nan > best` is False the call returns best_score = -inf with the
   UNOPTIMIZED start sequence and target_mean / background_mean of 0.0 --
   placeholder zeros presented as measurements.

2. EPSILON 0. The PI is choosing ratio_epsilon between 0.1 and 0.01 and may ask
   about 0. At 0 the epsilon stops protecting the log, and a group whose
   background mean is exactly 0 produced gap = +inf. exp(-beta * inf) is
   exactly 0.0, so in `soft_min` that group left the score WITHOUT A TRACE --
   the bin stopped being penalisable at all. With the target mean 0 as well the
   gap was nan and so was the whole aggregate.

3. THE DENOMINATOR'S SIZE. The four DanioCell bins of the 10-48 hpf request
   carry 12 / 73 / 90 / 95 background heads. MIN_GROUP_BACKGROUND_HEADS is 5,
   so 12 clears the floor, raises no caveat, and is still free to be the group
   the soft-min follows -- the whole design's score set by the thinnest
   denominator in the panel with nothing in the output saying so.

WHAT IS PINNED IS THE MECHANISM. No test here asserts a gap value, a floor
value or a head count as a literal: the head counts come from the fixture, the
guarded gap is only required to be finite and flagged, and the bit-for-bit
tests compare against the unguarded expression recomputed in the test rather
than against a number written down.

No GPU and no checkpoint: the head table is a fixture and the scoring helpers
run on an instance built with __new__.
"""

import warnings

import numpy as np
import pandas as pd
import pytest
import torch
from unittest.mock import MagicMock, patch

from tests.grelu_stub import ensure_grelu

ensure_grelu()

from agenticcre.tools.zebrafish_decima_tools import (  # noqa: E402
    DEFAULT_RATIO_EPSILON,
    DEFAULT_RATIO_EPSILON_GRADIENT,
    LOG_ARGUMENT_FLOOR,
    ZebrafishDecimaTools,
    _log_gap_guarded,
    _log_guarded,
    _ratio_guarded,
)

# Padded exactly as DanioCell stores them.
FOUR_BINS = [" 10-12", " 14-21", " 24-34", " 36-46"]
TARGET = "notochord"

# The real rep0 DanioCell background sizes for the four-bin 10-48 hpf request.
# They are the fixture's input, and every assertion below reads them back off
# the fixture rather than repeating them, so a change to the panel changes one
# dict and no assertion.
REAL_BACKGROUND_HEADS = {" 10-12": 12, " 14-21": 73, " 24-34": 90, " 36-46": 95}


def _tools(task_df: pd.DataFrame) -> ZebrafishDecimaTools:
    d = ZebrafishDecimaTools.__new__(ZebrafishDecimaTools)
    d.task_df = task_df
    d._load_model = lambda: None
    return d


def _panel(background_heads=None) -> pd.DataFrame:
    """One target head per bin plus `background_heads[bin]` off-target heads."""
    heads = REAL_BACKGROUND_HEADS if background_heads is None else background_heads
    rows = []
    for stage in FOUR_BINS:
        rows.append((TARGET, stage))
        for i in range(heads[stage]):
            rows.append((f"offtarget_{i:03d}", stage))
    return pd.DataFrame(rows, columns=["identity.super", "stage.group"])


def _predictions(df: pd.DataFrame, background_level, target_multiple=5.0):
    """Off-target heads at their bin's level, the target at a multiple of it.

    `background_level` maps a STRIPPED bin to the value every off-target head
    in it takes. A level of exactly 0.0 is the degenerate case.
    """
    stage = df["stage.group"].astype(str).str.strip()
    is_target = (df["identity.super"] == TARGET).values
    preds = np.zeros(len(df), dtype=float)
    for raw_bin, level in background_level.items():
        at = (stage == raw_bin.strip()).values
        preds[at] = level
        preds[at & is_target] = target_multiple * level
    return preds


@pytest.fixture
def four_bin_panel():
    df = _panel()
    tools = _tools(df)
    resolution = tools.resolve_targets(TARGET, FOUR_BINS)
    return tools, df, resolution


# ---------------------------------------------------------------------------
# The guard helpers: a bad argument never reaches the log
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("bad", [0.0, -0.5, float("nan"), float("inf"), float("-inf")])
def test_a_degenerate_log_argument_never_reaches_np_log(bad):
    """No RuntimeWarning, no nan, no infinity, and a reason for the caller.

    `simplefilter("error")` is the whole test: numpy's own warning is what made
    every one of these defects survive a green suite, so the assertion is that
    numpy is never given the chance to warn.
    """
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        value, reason = _log_guarded(bad, "background")
    assert reason is not None, f"{bad!r} must be reported, not accepted"
    assert "background" in reason
    assert np.isfinite(value), "a guarded log must return a finite substitute"


def test_a_usable_log_argument_is_untouched_bit_for_bit():
    """The guard is the identity on a well-posed argument.

    Bit equality against `np.log` recomputed here, not against a literal.
    """
    for argument in (1e-9, 0.01, 0.1, 1.0, 2.5, 1e6):
        value, reason = _log_guarded(argument, "target")
        assert reason is None
        assert value == np.log(argument)


def test_a_log_gap_names_which_side_was_degenerate():
    _, only_background = _log_gap_guarded(1.0, 0.0)
    _, only_target = _log_gap_guarded(0.0, 1.0)
    _, both = _log_gap_guarded(0.0, 0.0)
    assert only_background is not None and "background" in only_background
    assert "target" not in only_background
    assert only_target is not None and "target" in only_target
    assert both is not None and "target" in both and "background" in both


def test_a_degenerate_ratio_denominator_is_reported_not_divided():
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        value, reason = _ratio_guarded(3.0, 0.0)
    assert reason is not None
    assert np.isfinite(value)
    unguarded, no_reason = _ratio_guarded(3.0, 1.5)
    assert no_reason is None
    assert unguarded == 3.0 / 1.5


# ---------------------------------------------------------------------------
# Defect 2: epsilon 0 with a degenerate background
# ---------------------------------------------------------------------------

def test_a_zero_mean_background_at_epsilon_zero_is_reported_not_infinite(
    four_bin_panel,
):
    """The central epsilon-0 test. FAILS against the pre-guard code.

    Pre-guard, the ' 10-12' gap was +inf: `np.isfinite` fails, and there was no
    field naming the group, so the assertions below cannot pass.
    """
    tools, df, resolution = four_bin_panel
    thin_bin = FOUR_BINS[0]
    levels = {" 10-12": 0.0, " 14-21": 0.5, " 24-34": 1.0, " 36-46": 2.0}
    preds = _predictions(df, levels)
    # The degenerate bin still has a bright target, so the group is not empty
    # of signal -- only its denominator is unusable.
    preds[(df["stage.group"].astype(str).str.strip() == thin_bin.strip()).values
          & (df["identity.super"] == TARGET).values] = 3.0

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        score, _t, _b, per_target = tools._compute_multitarget_objective(
            preds,
            resolution["target_groups"],
            resolution["background_indices"],
            objective_mode="log_gap",
            ratio_epsilon=0.0,
            background_groups=resolution["background_groups"],
        )

    degenerate_key = [k for k in per_target if k.endswith(thin_bin.strip())]
    assert len(degenerate_key) == 1
    entry = per_target[degenerate_key[0]]

    assert np.isfinite(entry["gap"]), "an infinite gap vanishes from the soft-min"
    assert entry["gap_defined"] is False, "a substituted gap must say so"
    assert "background_degenerate" in entry, (
        "a group whose background mean is 0 must be reported in a structured "
        "field, not left as an infinity the soft-min silently drops"
    )
    assert entry["background_degenerate"]["background_mean"] == 0.0
    assert entry["background_degenerate"]["ratio_epsilon"] == 0.0
    assert entry["background_degenerate"]["n_background"] == entry["n_background"]
    assert np.isfinite(score)

    # It did not drop out: a finite gap carries a non-zero soft-min weight,
    # where +inf carried exactly 0.0.
    gaps = np.array([v["gap"] for v in per_target.values()])
    weights = np.exp(-4.0 * gaps - np.max(-4.0 * gaps))
    assert (weights > 0).all(), "every group must still be inside the aggregate"


def test_epsilon_zero_with_a_zero_target_and_zero_background_is_not_nan(
    four_bin_panel,
):
    """The nan half of the epsilon-0 defect: log(0) - log(0).

    Pre-guard the group's gap and the whole aggregate were nan.
    """
    tools, df, resolution = four_bin_panel
    levels = {" 10-12": 0.0, " 14-21": 0.5, " 24-34": 1.0, " 36-46": 2.0}
    preds = _predictions(df, levels)  # target of a 0.0 bin is 5 * 0.0 == 0.0

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        score, _t, _b, per_target = tools._compute_multitarget_objective(
            preds,
            resolution["target_groups"],
            resolution["background_indices"],
            objective_mode="log_gap",
            ratio_epsilon=0.0,
            background_groups=resolution["background_groups"],
        )

    assert np.isfinite(score), "the aggregate must not be nan"
    assert all(np.isfinite(v["gap"]) for v in per_target.values())
    reported = [k for k, v in per_target.items() if not v["gap_defined"]]
    assert len(reported) == 1
    reason = per_target[reported[0]]["background_degenerate"]["reason"]
    assert "target" in reason and "background" in reason, (
        "both means were unusable; reporting only one of them loses which "
        "failure happened"
    )


def test_epsilon_zero_leaves_a_well_posed_panel_exactly_log_of_the_ratio(
    four_bin_panel,
):
    """The reason epsilon 0 is worth making safe, and a bit-for-bit check.

    At epsilon 0 a uniform multiple gives the same gap in every bin, with no
    residual from the epsilon. Compared against `np.log` recomputed here.
    """
    tools, df, resolution = four_bin_panel
    levels = {" 10-12": 0.1, " 14-21": 0.5, " 24-34": 1.0, " 36-46": 2.0}
    multiple = 5.0
    preds = _predictions(df, levels, target_multiple=multiple)

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        _score, _t, _b, per_target = tools._compute_multitarget_objective(
            preds,
            resolution["target_groups"],
            resolution["background_indices"],
            objective_mode="log_gap",
            ratio_epsilon=0.0,
            background_groups=resolution["background_groups"],
        )

    for entry in per_target.values():
        assert entry["gap_defined"] is True
        assert entry["gap"] == pytest.approx(float(np.log(multiple)), abs=1e-12)


def test_a_negative_background_mean_is_reported_at_the_package_default_epsilon(
    four_bin_panel,
):
    """Not only epsilon 0: a negative mean breaks the log at ANY epsilon.

    Decima heads are unconstrained, so this is the shape that reaches the
    default-epsilon batch.
    """
    tools, df, resolution = four_bin_panel
    levels = {" 10-12": -0.5, " 14-21": 0.5, " 24-34": 1.0, " 36-46": 2.0}
    preds = _predictions(df, levels)

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        score, _t, _b, per_target = tools._compute_multitarget_objective(
            preds,
            resolution["target_groups"],
            resolution["background_indices"],
            objective_mode="log_gap",
            ratio_epsilon=DEFAULT_RATIO_EPSILON,
            background_groups=resolution["background_groups"],
        )

    assert np.isfinite(score)
    reported = [k for k, v in per_target.items() if not v["gap_defined"]]
    assert len(reported) == 1
    assert "negative" in per_target[reported[0]]["background_degenerate"]["reason"]


def test_soft_min_refuses_a_non_finite_gap():
    """The invariant behind the guard: an infinity EATS the aggregate.

    A +inf contributes an exactly-zero weight, so the group disappears; a nan
    makes every weight nan. Neither may pass silently.
    """
    for bad in (np.inf, -np.inf, np.nan):
        with pytest.raises(ValueError, match="non-finite"):
            ZebrafishDecimaTools.soft_min(np.array([1.0, bad]), beta=4.0)
    assert np.isfinite(ZebrafishDecimaTools.soft_min(np.array([1.0, 2.0]), beta=4.0))


# ---------------------------------------------------------------------------
# Defect 3: the denominator's size travels with the score
# ---------------------------------------------------------------------------

def test_every_group_reports_its_background_head_count(four_bin_panel):
    tools, df, resolution = four_bin_panel
    levels = {" 10-12": 0.1, " 14-21": 0.5, " 24-34": 1.0, " 36-46": 2.0}
    preds = _predictions(df, levels)
    _s, _t, _b, per_target = tools._compute_multitarget_objective(
        preds,
        resolution["target_groups"],
        resolution["background_indices"],
        objective_mode="log_gap",
        ratio_epsilon=DEFAULT_RATIO_EPSILON,
        background_groups=resolution["background_groups"],
    )
    for key, entry in per_target.items():
        assert "n_background" in entry
        assert entry["n_background"] == len(resolution["background_groups"][key])


def test_the_thinnest_denominator_can_set_the_score_and_is_named_with_its_size(
    four_bin_panel,
):
    """The central head-count test. FAILS against the pre-guard code.

    `background_report` did not exist, so nothing tied the score to the size of
    the denominator that produced it. The fixture reproduces the hazard exactly:
    the thinnest bin is ABOVE MIN_GROUP_BACKGROUND_HEADS, so the thin-background
    caveat is empty, and it is still the group the soft-min follows.
    """
    tools, df, resolution = four_bin_panel
    # The thin bin is the least specific, so the soft-min follows it.
    levels = {" 10-12": 1.0, " 14-21": 0.5, " 24-34": 1.0, " 36-46": 2.0}
    preds = _predictions(df, levels)
    thin_bin = min(REAL_BACKGROUND_HEADS, key=lambda k: REAL_BACKGROUND_HEADS[k])
    is_thin = (df["stage.group"].astype(str).str.strip() == thin_bin.strip()).values
    preds[is_thin & (df["identity.super"] == TARGET).values] = 1.2  # barely above B

    _s, _t, _b, per_target = tools._compute_multitarget_objective(
        preds,
        resolution["target_groups"],
        resolution["background_indices"],
        objective_mode="log_gap",
        ratio_epsilon=DEFAULT_RATIO_EPSILON,
        background_groups=resolution["background_groups"],
    )
    report = ZebrafishDecimaTools.background_report(per_target)

    # The hazard: no caveat fires, because the floor is below the thin count.
    assert min(REAL_BACKGROUND_HEADS.values()) > ZebrafishDecimaTools.MIN_GROUP_BACKGROUND_HEADS
    assert report["thin_groups"] == []
    assert "background_thin" not in resolution

    # What the guard adds: the score names its own denominator.
    assert report["score_set_by"]["group"].endswith(thin_bin.strip())
    assert report["score_set_by"]["n_background"] == REAL_BACKGROUND_HEADS[thin_bin]
    assert report["score_set_by_thinnest_background"] is True
    assert report["min_heads"] == min(REAL_BACKGROUND_HEADS.values())
    assert report["max_heads"] == max(REAL_BACKGROUND_HEADS.values())
    assert report["head_imbalance_ratio"] > 1.0
    assert report["heads_per_group"] == {
        key: len(idx) for key, idx in resolution["background_groups"].items()
    }


def test_background_report_reports_head_counts_without_any_gaps():
    """The peak re-score can fail; the denominator sizes are still known."""
    report = ZebrafishDecimaTools.background_report(
        {"a @ 10-12": {"n_background": 12}, "a @ 36-46": {"n_background": 95}}
    )
    assert report["heads_per_group"] == {"a @ 10-12": 12, "a @ 36-46": 95}
    assert report["min_heads"] == 12
    assert "score_set_by" not in report, "a gap nobody measured must not be guessed"


def test_background_report_counts_degenerate_groups(four_bin_panel):
    tools, df, resolution = four_bin_panel
    levels = {" 10-12": 0.0, " 14-21": 0.5, " 24-34": 1.0, " 36-46": 2.0}
    preds = _predictions(df, levels)
    _s, _t, _b, per_target = tools._compute_multitarget_objective(
        preds,
        resolution["target_groups"],
        resolution["background_indices"],
        objective_mode="log_gap",
        ratio_epsilon=0.0,
        background_groups=resolution["background_groups"],
    )
    report = ZebrafishDecimaTools.background_report(per_target)
    assert report["n_degenerate_groups"] == 1
    assert report["degenerate_groups"][0]["group"].endswith("10-12")
    assert report["degenerate_groups"][0]["n_background"] == REAL_BACKGROUND_HEADS[" 10-12"]


# ---------------------------------------------------------------------------
# Single-target and single-stage behaviour is preserved bit-for-bit
# ---------------------------------------------------------------------------

def test_single_target_log_gap_is_bit_for_bit_the_unguarded_expression():
    """Computed both ways, not asserted from memory."""
    tools = ZebrafishDecimaTools.__new__(ZebrafishDecimaTools)
    rng = np.random.RandomState(7)
    for _ in range(50):
        predictions = rng.uniform(0.05, 6.0, size=24)
        t_idx = np.array([0, 1, 2])
        b_idx = np.arange(3, 24)
        for eps in (0.0, 0.01, 0.1, 1.0):
            guarded, t_mean, b_mean = tools._compute_objective(
                predictions, t_idx, b_idx, "log_gap", ratio_epsilon=eps
            )
            unguarded = (
                np.log(predictions[t_idx].mean() + eps)
                - np.log(predictions[b_idx].mean() + eps)
            )
            assert guarded == unguarded
            assert t_mean == predictions[t_idx].mean()
            assert b_mean == predictions[b_idx].mean()


def test_single_stage_multitarget_gaps_are_bit_for_bit_the_unguarded_ones():
    """One stage keeps the pooled background, which is the K=1 arithmetic."""
    df = _panel({" 10-12": 4, " 14-21": 4, " 24-34": 4, " 36-46": 4})
    tools = _tools(df)
    resolution = tools.resolve_targets(TARGET, FOUR_BINS[1])
    rng = np.random.RandomState(11)
    predictions = np.zeros(len(df))
    at_stage = (df["stage.group"].astype(str).str.strip()
                == FOUR_BINS[1].strip()).values
    predictions[at_stage] = rng.uniform(0.05, 4.0, size=int(at_stage.sum()))

    for eps in (0.0, 0.01, 0.1):
        score, _t, _b, per_target = tools._compute_multitarget_objective(
            predictions,
            resolution["target_groups"],
            resolution["background_indices"],
            objective_mode="log_gap",
            ratio_epsilon=eps,
            background_groups=resolution["background_groups"],
        )
        assert len(per_target) == 1
        key = next(iter(per_target))
        t_mean = float(predictions[resolution["target_groups"][key]].mean())
        b_mean = float(predictions[resolution["background_indices"]].mean())
        unguarded = float(np.log(t_mean + eps) - np.log(b_mean + eps))
        assert per_target[key]["gap"] == unguarded
        assert score == unguarded, "soft_min of one gap is that gap"
        assert per_target[key]["gap_defined"] is True


def test_simple_and_target_only_modes_are_untouched(four_bin_panel):
    tools, df, resolution = four_bin_panel
    levels = {" 10-12": 0.1, " 14-21": 0.5, " 24-34": 1.0, " 36-46": 2.0}
    preds = _predictions(df, levels)
    for mode in ("simple", "target_only"):
        _s, _t, _b, per_target = tools._compute_multitarget_objective(
            preds,
            resolution["target_groups"],
            resolution["background_indices"],
            objective_mode=mode,
            background_groups=resolution["background_groups"],
        )
        for key, entry in per_target.items():
            t_mean = float(preds[resolution["target_groups"][key]].mean())
            b_mean = float(preds[resolution["background_groups"][key]].mean())
            expected = t_mean if mode == "target_only" else t_mean - b_mean
            assert entry["gap"] == expected
            assert entry["gap_defined"] is True


# ---------------------------------------------------------------------------
# Defect 1: FastSeqProp
# ---------------------------------------------------------------------------

def _gradient_tools(predictions: np.ndarray, n_tasks: int):
    """A ZebrafishDecimaTools whose model returns `predictions` verbatim."""
    tasks = [{'cell_type': TARGET, 'timepoint': '16hpf'}] * 2
    tasks += [{'cell_type': f'other_{i}', 'timepoint': '16hpf'}
              for i in range(n_tasks - 2)]
    task_df = pd.DataFrame(tasks)
    with patch(
        'agenticcre.tools.zebrafish_decima_tools.ZebrafishDecimaTools._load_model'
    ):
        tools = ZebrafishDecimaTools(
            checkpoint_dir='/fake', genome='GRCz11',
            tss_location=('4', 29480218), device='cpu',
        )
    tools.model = MagicMock()
    tools.task_df = task_df
    tools.data_params = {'tasks': task_df.to_dict('records')}
    tools.device = torch.device('cpu')
    tools.full_sequence = 'A' * 524288
    tools.model.train = MagicMock()
    tools.model.eval = MagicMock()
    tools.model.parameters = MagicMock(return_value=iter([]))
    tools.model.forward = (
        lambda x: torch.tensor(predictions, dtype=torch.float32).reshape(1, n_tasks)
    )
    tools.predict_activity = MagicMock(return_value=predictions)
    return tools


def test_a_negative_prediction_mean_puts_no_nan_in_the_fastseqprop_trajectory():
    """The central FastSeqProp test. FAILS against the pre-guard code.

    Pre-guard this raised RuntimeWarning("invalid value encountered in log")
    under `simplefilter("error", RuntimeWarning)`, and with warnings merely
    printed it stored NaN in `hard_score` and in the trajectory CSV.
    """
    n = 7
    tools = _gradient_tools(np.full(n, -0.30), n)
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        with patch.object(tools, '_get_full_sequence', return_value='A' * 524288):
            result = tools.optimize_sequence_gradient(
                start_sequence='ATCG' * 50, target_celltype=TARGET,
                timepoint='16hpf', max_iterations=20, eval_every=10,
                verbose=False,
            )

    history = result['history']
    assert not history['hard_score'].isna().any(), "no nan may be stored"
    assert not history['loss'].isna().any(), "the torch loss must stay finite too"
    assert 'score_guard' in history.columns, (
        "a substituted score is unreadable without the reason beside it"
    )
    assert (history['score_guard'].astype(str) != '').all()
    assert 'negative' in history['score_guard'].iloc[0]


def test_a_guarded_fastseqprop_eval_never_becomes_the_best():
    """Preserves the pre-guard outcome, for a stated reason.

    `nan > best` was False, so a degenerate eval was never accepted. A finite
    substitute would win that comparison, so the guard flag gates it instead.
    """
    n = 7
    tools = _gradient_tools(np.full(n, -0.30), n)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        with patch.object(tools, '_get_full_sequence', return_value='A' * 524288):
            result = tools.optimize_sequence_gradient(
                start_sequence='ATCG' * 50, target_celltype=TARGET,
                timepoint='16hpf', max_iterations=20, eval_every=10,
                verbose=False,
            )
    assert result['best_sequence'] == 'ATCG' * 50, (
        "nothing measured beat the input, so the input is what comes back"
    )
    assert not np.isnan(result['best_score'])


def test_a_run_that_accepted_nothing_reports_measured_means_not_zeros():
    """0.0 was a placeholder reported as a measurement.

    The predictions are -0.30, so target_mean 0.0 in the result would be a
    number the model never produced.
    """
    n = 7
    level = -0.30
    tools = _gradient_tools(np.full(n, level), n)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        with patch.object(tools, '_get_full_sequence', return_value='A' * 524288):
            result = tools.optimize_sequence_gradient(
                start_sequence='ATCG' * 50, target_celltype=TARGET,
                timepoint='16hpf', max_iterations=20, eval_every=10,
                verbose=False,
            )
    assert result['target_mean'] == pytest.approx(level)
    assert result['background_mean'] == pytest.approx(level)


def test_a_well_posed_fastseqprop_eval_is_not_guarded_and_is_bit_for_bit():
    """The guard must not be a blanket suppressor.

    Positive predictions leave `score_guard` empty and the hard score equal to
    the unguarded expression recomputed here.
    """
    n = 7
    preds = np.array([2.0, 2.4, 0.4, 0.5, 0.3, 0.6, 0.2])
    tools = _gradient_tools(preds, n)
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        with patch.object(tools, '_get_full_sequence', return_value='A' * 524288):
            result = tools.optimize_sequence_gradient(
                start_sequence='ATCG' * 50, target_celltype=TARGET,
                timepoint='16hpf', max_iterations=10, eval_every=10,
                verbose=False,
            )
    eps = DEFAULT_RATIO_EPSILON_GRADIENT
    expected = (
        np.log(preds[[0, 1]].mean() + eps) - np.log(preds[2:].mean() + eps)
    )
    assert (result['history']['score_guard'].astype(str) == '').all()
    assert result['history']['hard_score'].iloc[0] == expected
    assert result['best_score'] == expected


def test_the_differentiable_log_gap_loss_stays_finite_on_negative_means():
    """torch.log warns about NOTHING, so this was the quietest site.

    A nan loss reaches the sequence logits through backward(); the clamp keeps
    the log in its domain and is the identity above the floor.
    """
    n = 7
    tools = _gradient_tools(np.full(n, -0.30), n)
    preds = torch.full((n,), -0.30, dtype=torch.float32, requires_grad=True)
    loss = tools._compute_gradient_objective(
        preds, np.array([0, 1]), np.arange(2, n), "log_gap",
        ratio_epsilon=DEFAULT_RATIO_EPSILON_GRADIENT,
    )
    assert torch.isfinite(loss), "a nan loss writes nan into the logits"

    good = torch.tensor([2.0, 2.4, 0.4, 0.5, 0.3, 0.6, 0.2], requires_grad=True)
    guarded = tools._compute_gradient_objective(
        good, np.array([0, 1]), np.arange(2, n), "log_gap",
        ratio_epsilon=DEFAULT_RATIO_EPSILON_GRADIENT,
    )
    eps = DEFAULT_RATIO_EPSILON_GRADIENT
    unguarded = -(
        torch.log(good[[0, 1]].mean() + eps) - torch.log(good[2:].mean() + eps)
    )
    assert float(guarded) == float(unguarded)


def test_a_non_finite_prediction_mean_raises_instead_of_training_on_nan():
    """No floor repairs a nan from the model, so the gradient path refuses it."""
    n = 7
    tools = _gradient_tools(np.full(n, 1.0), n)
    preds = torch.full((n,), float('nan'))
    with pytest.raises(ValueError, match="non-finite"):
        tools._compute_gradient_objective(
            preds, np.array([0, 1]), np.arange(2, n), "log_gap",
            ratio_epsilon=DEFAULT_RATIO_EPSILON_GRADIENT,
        )


# ---------------------------------------------------------------------------
# The two batch parameters the PI has not settled
# ---------------------------------------------------------------------------

def test_the_epsilon_default_is_one_named_constant():
    """Applying the PI's epsilon answer must be a one-line edit.

    Pins the wiring, not the value: whatever DEFAULT_RATIO_EPSILON says is what
    every optimizer's signature default says.
    """
    import inspect

    for method in (
        ZebrafishDecimaTools.optimize_sequence,
        ZebrafishDecimaTools._compute_objective,
        ZebrafishDecimaTools._compute_multitarget_objective,
        ZebrafishDecimaTools.optimize_sequence_sa,
        ZebrafishDecimaTools.optimize_sequence_stochastic,
        ZebrafishDecimaTools.optimize_sequence_adalead,
    ):
        default = inspect.signature(method).parameters['ratio_epsilon'].default
        assert default == DEFAULT_RATIO_EPSILON, method.__name__
    gradient_default = inspect.signature(
        ZebrafishDecimaTools.optimize_sequence_gradient
    ).parameters['ratio_epsilon'].default
    assert gradient_default == DEFAULT_RATIO_EPSILON_GRADIENT, (
        "FastSeqProp's epsilon differs from the rest; the split is recorded "
        "under its own name rather than silently unified"
    )


def test_the_floor_is_positive_and_finite():
    assert 0.0 < LOG_ARGUMENT_FLOOR < 1.0
    assert np.isfinite(np.log(LOG_ARGUMENT_FLOOR))


# ---------------------------------------------------------------------------
# End to end: what the agent is actually shown
# ---------------------------------------------------------------------------

ELEMENT_LEN = 8


def _ism_tools(monkeypatch, background_heads, predictions_for):
    """A ZebrafishDecimaTools that can run the real ISM loop off a fixture.

    tss_offset 0 makes the "full" sequence the element, so the loop's own
    mutate/slice arithmetic is untouched; only the oracle is faked.
    """
    df = _panel(background_heads)
    d = ZebrafishDecimaTools.__new__(ZebrafishDecimaTools)
    d.tss_offset = 0
    d.minimal_promoter_seq = ""
    d.task_df = df
    monkeypatch.setattr(d, "_load_model", lambda: None, raising=False)
    monkeypatch.setattr(
        d, "_place_sequence", lambda seq, *a, **kw: seq, raising=False
    )
    preds = predictions_for(df)
    monkeypatch.setattr(
        d, "predict_activity",
        lambda *a, **kw: preds,
        raising=False,
    )
    return d, df, preds


def test_the_result_shows_the_head_count_of_the_group_that_set_the_score(
    monkeypatch,
):
    """C, end to end. The thin bin sets the score and says how thin it is."""
    levels = {" 10-12": 1.0, " 14-21": 0.5, " 24-34": 1.0, " 36-46": 2.0}

    def predictions_for(df):
        p = _predictions(df, levels)
        thin = (df["stage.group"].astype(str).str.strip() == "10-12").values
        p[thin & (df["identity.super"] == TARGET).values] = 1.2
        return p

    d, _df, _p = _ism_tools(monkeypatch, REAL_BACKGROUND_HEADS, predictions_for)
    result = ZebrafishDecimaTools.optimize_sequence(
        d,
        start_sequence="A" * ELEMENT_LEN,
        target_celltype=TARGET,
        timepoint=FOUR_BINS,
        objective_mode="log_gap",
        max_iterations=2,
        verbose=False,
    )

    assert result["multitarget"] is True
    report = result["background_report"]
    assert report["score_set_by"]["group"].endswith("10-12")
    assert report["score_set_by"]["n_background"] == REAL_BACKGROUND_HEADS[" 10-12"]
    assert report["score_set_by_thinnest_background"] is True
    assert report["thin_groups"] == [], (
        "the hazard: 12 heads clears MIN_GROUP_BACKGROUND_HEADS, so the thin "
        "caveat stays empty while that bin sets the score"
    )
    assert result["per_target_background_heads"] == report["heads_per_group"]
    assert set(result["per_target_gap"]) == set(result["per_target_T"])
    assert result["score_uses_degenerate_background"] is False


def test_a_degenerate_bin_is_reported_at_the_top_level_of_the_result(monkeypatch):
    """B, end to end, at epsilon 0: reported, in the result, not just inside
    per_target, and flagged both at the peak and for the run."""
    levels = {" 10-12": 0.0, " 14-21": 0.5, " 24-34": 1.0, " 36-46": 2.0}

    def predictions_for(df):
        p = _predictions(df, levels)
        thin = (df["stage.group"].astype(str).str.strip() == "10-12").values
        p[thin & (df["identity.super"] == TARGET).values] = 3.0
        return p

    d, _df, _p = _ism_tools(monkeypatch, REAL_BACKGROUND_HEADS, predictions_for)
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        result = ZebrafishDecimaTools.optimize_sequence(
            d,
            start_sequence="A" * ELEMENT_LEN,
            target_celltype=TARGET,
            timepoint=FOUR_BINS,
            objective_mode="log_gap",
            ratio_epsilon=0.0,
            max_iterations=2,
            verbose=False,
        )

    assert result["score_uses_degenerate_background"] is True
    assert "background_degenerate" in result, (
        "a bin whose gap was not measurable must be visible without walking "
        "into per_target"
    )
    assert result["background_degenerate"][0]["group"].endswith("10-12")
    assert result["background_degenerate"][0]["n_background"] == (
        REAL_BACKGROUND_HEADS[" 10-12"]
    )
    assert "background_degenerate_during_run" in result
    assert np.isfinite(result["best_score"])
