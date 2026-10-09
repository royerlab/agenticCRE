"""`ratio_epsilon` biases the per-stage gap ranking, and this file pins how.

Same-stage backgrounds (`test_multitarget_stage_background.py`) removed the
stage TREND from the four per-target gaps. A second, smaller bias survives, and
it comes from the epsilon rather than from the background rule:

    gap(T, B, eps) = log(T + eps) - log(B + eps)

equals `log(T / B)` only at `eps = 0`. For `eps > 0` the additive floor costs a
bin with a small `B` more of its gap than a bin with a large `B`, so the
soft-min can name the DIMMEST bin instead of the LEAST SPECIFIC one. The
DanioCell ` 10-12` bin carries 12 background heads against 95 in ` 36-46`, and
its background level is the lowest of the four, so it is the bin this bias
selects.

What these tests pin is the MECHANISM, not a number that drifts:

1. At `eps = 0`, uniform per-stage specificity gives four exactly equal gaps,
   whatever the background ladder underneath them.
2. For `eps > 0` the residual is strictly positive, monotone non-decreasing in
   `eps`, bounded above by `log(specificity)`, and always ordered so that the
   lowest-background bin holds the smallest gap.
3. At the recommended `eps` the soft-min names a genuinely less specific bin in
   preference to a merely dimmer one; at the package default it does not.
4. `eps = 0` is numerically SAFE, because the objective floors a degenerate
   log argument instead of taking the log. A non-empty background whose mean is
   zero used to give `+inf` -- which is not a large gap but an absent one, since
   `exp(-beta * inf)` is exactly 0.0 and the group left the soft-min without a
   trace -- and `nan` when the target mean was zero as well, which made the
   whole score `nan`. Both now come back FINITE, marked `gap_defined: False`,
   and carrying a reason that names the degenerate side.

The measured sweep behind the recommendation is in
`docs/reference/objective-harness.md` section 5 item 9.

No GPU and no checkpoint. Prediction vectors are built to reproduce the real
per-bin background MEANS and the real per-bin head COUNTS exactly, which is all
the objective reads, and the pure helpers run on an instance built with
`__new__`.
"""

import warnings

import numpy as np
import pytest

from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

# Recommended for the 12-task Vera batch. NOT the package default, which stays
# at 0.1 so single-stage runs and every stored figure keep their scale.
RECOMMENDED_EPSILON = 0.01
PACKAGE_DEFAULT_EPSILON = 0.1

FOUR_BINS = [" 10-12", " 14-21", " 24-34", " 36-46"]

# Background heads per bin on the rep0 DanioCell head table, for a request whose
# target occupies all four bins. Verified 2026-09-17 against
# data_out_daniocell_pretrained_decima-human_rep0_lr3e-05_seed42.h5ad:
# stage.group holds 13 / 74 / 91 / 96 heads at these bins, one of which is the
# target. All four are above MIN_GROUP_BACKGROUND_HEADS, so the thin-background
# flag is not entangled with anything measured here.
REAL_BG_HEADS = {" 10-12": 12, " 14-21": 73, " 24-34": 90, " 36-46": 95}

# Real background ladders, each the per-bin mean of the rep0 `preds` layer over
# the non-notochord heads at that bin.
#
# MEDIAN_LADDER is the median across all 28,201 gene columns: the typical real
# stage trend, 1.41x between the largest and smallest of the four.
MEDIAN_LADDER = {" 10-12": 0.5221, " 14-21": 0.6673,
                 " 24-34": 0.7185, " 36-46": 0.7374}

# CLEC3BA_* is one real gene column, `clec3ba`, picked because it shows the
# residual changing the ANSWER. Its true specificity is
# 3.32x / 3.43x / 3.43x / 2.06x, so ` 36-46` is the genuinely least specific
# bin, while ` 10-12` is the dimmest (B = 0.0266 against 0.3525). 1,123 of the
# 28,201 gene columns behave this way at the default epsilon; 175 of them, this
# one included, have every bin genuinely specific.
CLEC3BA_BG = {" 10-12": 0.0266, " 14-21": 0.1160,
              " 24-34": 0.2375, " 36-46": 0.3525}
CLEC3BA_T = {" 10-12": 0.0883, " 14-21": 0.3983,
             " 24-34": 0.8148, " 36-46": 0.7248}
CLEC3BA_LEAST_SPECIFIC_BIN = " 36-46"
CLEC3BA_DIMMEST_BIN = " 10-12"

# A steep synthetic ladder, to show the conclusions do not depend on the real
# trend being mild.
STEEP_LADDER = {" 10-12": 0.01, " 14-21": 0.1, " 24-34": 1.0, " 36-46": 10.0}

EPSILON_GRID = [0.0, 0.001, 0.003, 0.01, 0.03, 0.1, 0.3, 1.0]
TARGET = "notochord"


def _tools() -> ZebrafishDecimaTools:
    return ZebrafishDecimaTools.__new__(ZebrafishDecimaTools)


def _key(stage: str) -> str:
    """The group key `resolve_targets` builds, with the stage stripped."""
    return f"{TARGET} @ {stage.strip()}"


def _panel(bg_level, target_level, bg_heads=None):
    """Prediction vector, target groups and background groups for four bins.

    Every background head at a bin carries that bin's level, so the bin's
    background MEAN is exactly `bg_level[stage]`, which is the only thing the
    objective reads off the background. Head counts default to the real ones.
    """
    bg_heads = REAL_BG_HEADS if bg_heads is None else bg_heads
    values, target_groups, background_groups = [], {}, {}
    for stage in FOUR_BINS:
        k = _key(stage)
        target_groups[k] = [len(values)]
        values.append(target_level[stage])
        start = len(values)
        values.extend([bg_level[stage]] * bg_heads[stage])
        background_groups[k] = list(range(start, len(values)))
    pooled = sorted(i for v in background_groups.values() for i in v)
    return (np.array(values, dtype=float), target_groups,
            background_groups, np.array(pooled))


def _gaps(bg_level, target_level, eps, bg_heads=None):
    """{group key: gap} straight out of the production objective."""
    preds, groups, bg_groups, pooled = _panel(bg_level, target_level, bg_heads)
    _s, _t, _b, per = _tools()._compute_multitarget_objective(
        preds, groups, pooled, objective_mode="log_gap",
        ratio_epsilon=eps, background_groups=bg_groups,
    )
    return {k: v["gap"] for k, v in per.items()}


def _uniform(bg_level, specificity):
    """Target levels giving the same multiplicative contrast in every bin."""
    return {s: b * specificity for s, b in bg_level.items()}


def _worst(gaps):
    """The bin the soft-min is dominated by: the smallest gap."""
    return min(gaps, key=gaps.get)


def _spread(gaps):
    return max(gaps.values()) - min(gaps.values())


LADDERS = {"median_real": MEDIAN_LADDER, "clec3ba_real": CLEC3BA_BG,
           "steep_synthetic": STEEP_LADDER}


# ---------------------------------------------------------------------------
# 1. eps = 0 is the unbiased case
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("ladder_name", sorted(LADDERS))
@pytest.mark.parametrize("specificity", [2.0, 5.0, 30.0])
def test_zero_epsilon_gives_identical_gaps_under_uniform_specificity(
    ladder_name, specificity,
):
    """The gap becomes log(T/B) exactly, so equal contrast gives equal gaps.

    This is the property that makes the soft-min mean what it says: with no
    bin genuinely worse than another, no bin is singled out.
    """
    bg = LADDERS[ladder_name]
    gaps = _gaps(bg, _uniform(bg, specificity), 0.0)

    assert len(gaps) == 4
    assert list(gaps.values()) == pytest.approx(
        [np.log(specificity)] * 4, abs=1e-12
    )
    assert _spread(gaps) == pytest.approx(0.0, abs=1e-12)


@pytest.mark.parametrize("ladder_name", sorted(LADDERS))
def test_zero_epsilon_ranks_bins_by_specificity_alone(ladder_name):
    """Ordering the gaps orders the bins by T/B, whatever the levels are."""
    bg = LADDERS[ladder_name]
    # Deliberately anti-correlated: the dimmest bin is the most specific.
    contrast = dict(zip(FOUR_BINS, [6.0, 4.0, 3.0, 2.0]))
    target = {s: bg[s] * contrast[s] for s in FOUR_BINS}

    gaps = _gaps(bg, target, 0.0)
    by_gap = sorted(FOUR_BINS, key=lambda s: gaps[_key(s)])
    by_specificity = sorted(FOUR_BINS, key=lambda s: contrast[s])
    assert by_gap == by_specificity
    assert _worst(gaps) == _key(" 36-46")


# ---------------------------------------------------------------------------
# 2. the residual for eps > 0: positive, monotone, bounded, directed
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("ladder_name", sorted(LADDERS))
def test_residual_spread_is_strictly_positive_for_positive_epsilon(ladder_name):
    """Uniform specificity no longer gives equal gaps once eps > 0."""
    bg = LADDERS[ladder_name]
    target = _uniform(bg, 5.0)
    for eps in [e for e in EPSILON_GRID if e > 0]:
        assert _spread(_gaps(bg, target, eps)) > 0.0, f"eps={eps}"


@pytest.mark.parametrize("ladder_name", sorted(LADDERS))
def test_relative_bias_is_monotone_nondecreasing_in_epsilon(ladder_name):
    """More epsilon never means less bias. This is the knob's direction.

    Measured as `max(gap) / min(gap)`, which is 1.0 exactly at eps=0 under
    uniform specificity and rises without ever falling back. Its ceiling is the
    ratio of the largest background mean to the smallest, which the gaps
    approach as eps swamps them.
    """
    bg = LADDERS[ladder_name]
    target = _uniform(bg, 5.0)
    grid = EPSILON_GRID + [10.0, 1000.0]
    ratios = []
    for eps in grid:
        gaps = _gaps(bg, target, eps)
        ratios.append(max(gaps.values()) / min(gaps.values()))
    for lo, hi, e_lo, e_hi in zip(ratios, ratios[1:], grid, grid[1:]):
        assert hi >= lo - 1e-12, f"bias fell between eps={e_lo} and {e_hi}"
    assert ratios[0] == pytest.approx(1.0, abs=1e-12)
    assert ratios[-1] > ratios[0]
    ceiling = max(bg.values()) / min(bg.values())
    assert all(r <= ceiling + 1e-9 for r in ratios)


@pytest.mark.parametrize("ladder_name", sorted(LADDERS))
def test_every_gap_shrinks_as_epsilon_grows(ladder_name):
    """d/deps of `log(T+eps) - log(B+eps)` is `1/(T+eps) - 1/(B+eps)`, negative
    whenever T exceeds B. So epsilon is a cost paid by every bin, and the
    dimmest bin pays the most."""
    bg = LADDERS[ladder_name]
    target = _uniform(bg, 5.0)
    grid = EPSILON_GRID + [10.0]
    per_bin = {s: [_gaps(bg, target, eps)[_key(s)] for eps in grid]
               for s in FOUR_BINS}
    for stage, series in per_bin.items():
        for lo_eps, hi_eps, lo, hi in zip(grid, grid[1:], series, series[1:]):
            assert hi < lo, f"{stage} between eps={lo_eps} and {hi_eps}"


@pytest.mark.parametrize("ladder_name", sorted(LADDERS))
def test_the_absolute_spread_peaks_and_falls_and_that_is_not_a_reprieve(
    ladder_name,
):
    """A large epsilon collapses every gap toward zero, so the spread narrows.

    Reading the narrowing as less bias would be the mistake: once epsilon
    swamps the background levels the smallest gap has lost nearly all of the
    log(5) it started at, while the relative bias is larger than at eps=0.1.
    Absolute spread is therefore the wrong measure of this residual, which is
    why the monotone test above uses a ratio. Where the peak sits depends on the
    background levels, so the far point is taken relative to them rather than
    at a fixed number.
    """
    bg = LADDERS[ladder_name]
    target = _uniform(bg, 5.0)

    def summary(eps):
        gaps = _gaps(bg, target, eps)
        return (max(gaps.values()) - min(gaps.values()),
                min(gaps.values()),
                max(gaps.values()) / min(gaps.values()))

    spread_0, min_0, ratio_0 = summary(0.0)
    spread_mid, _min_mid, ratio_mid = summary(0.1)
    spread_hi, min_hi, ratio_hi = summary(1000.0 * max(bg.values()))

    assert spread_0 == pytest.approx(0.0, abs=1e-12)
    assert spread_mid > spread_0
    assert spread_hi < spread_mid
    assert ratio_hi > ratio_mid > ratio_0
    assert min_hi < min_0 / 4.0


@pytest.mark.parametrize("ladder_name", sorted(LADDERS))
@pytest.mark.parametrize("specificity", [2.0, 5.0, 30.0])
def test_residual_spread_is_bounded_by_log_specificity(
    ladder_name, specificity,
):
    """The bias cannot exceed the whole gap it is distorting.

    `gap(B, eps)` runs from 0 as B -> 0 up to log(specificity) as B -> inf, so
    the spread over any set of bins is strictly inside that interval. The bound
    is what makes a large epsilon a ranking problem rather than a sign problem:
    every gap stays positive when the specificity is.
    """
    bg = LADDERS[ladder_name]
    target = _uniform(bg, specificity)
    limit = np.log(specificity)
    for eps in EPSILON_GRID:
        gaps = _gaps(bg, target, eps)
        assert _spread(gaps) < limit, f"eps={eps}"
        assert min(gaps.values()) > 0.0, f"eps={eps}"
        assert max(gaps.values()) <= limit + 1e-12, f"eps={eps}"


@pytest.mark.parametrize("ladder_name", sorted(LADDERS))
def test_the_bias_always_penalises_the_lowest_background_bin(ladder_name):
    """Direction of the residual, which is why the thin early bin is the victim.

    Under uniform specificity the gaps come out ordered exactly like the
    background means, so the soft-min is dominated by the dimmest bin no matter
    how specific it is.
    """
    bg = LADDERS[ladder_name]
    target = _uniform(bg, 5.0)
    dimmest = min(FOUR_BINS, key=lambda s: bg[s])
    for eps in [e for e in EPSILON_GRID if e > 0]:
        gaps = _gaps(bg, target, eps)
        assert _worst(gaps) == _key(dimmest), f"eps={eps}"
        by_gap = sorted(FOUR_BINS, key=lambda s: gaps[_key(s)])
        by_level = sorted(FOUR_BINS, key=lambda s: bg[s])
        assert by_gap == by_level, f"eps={eps}"


def test_head_counts_do_not_change_the_residual():
    """The bias is in the epsilon, not in the 12-against-95 head imbalance.

    Scoring the same per-bin background MEANS with equal head counts gives the
    same four gaps. The thin bin matters because its LEVEL is lowest, which is
    a separate fact from its count, and `MIN_GROUP_BACKGROUND_HEADS` is what
    covers the count.
    """
    target = _uniform(CLEC3BA_BG, 5.0)
    real = _gaps(CLEC3BA_BG, target, PACKAGE_DEFAULT_EPSILON)
    equal = _gaps(CLEC3BA_BG, target, PACKAGE_DEFAULT_EPSILON,
                  bg_heads={s: 20 for s in FOUR_BINS})
    assert list(real.values()) == pytest.approx(list(equal.values()))


# ---------------------------------------------------------------------------
# 3. the choice: does the soft-min find the genuinely worse bin?
# ---------------------------------------------------------------------------

def test_real_clec3ba_column_is_ranked_correctly_at_zero_epsilon():
    """Ground truth for the case below, from the gap that is exactly log(T/B)."""
    gaps = _gaps(CLEC3BA_BG, CLEC3BA_T, 0.0)
    assert _worst(gaps) == _key(CLEC3BA_LEAST_SPECIFIC_BIN)
    ratios = {s: CLEC3BA_T[s] / CLEC3BA_BG[s] for s in FOUR_BINS}
    assert min(ratios, key=ratios.get) == CLEC3BA_LEAST_SPECIFIC_BIN
    # The dimmest bin is not the least specific one, which is what makes this
    # column able to tell the two failure modes apart.
    assert CLEC3BA_DIMMEST_BIN != CLEC3BA_LEAST_SPECIFIC_BIN
    assert min(CLEC3BA_BG, key=CLEC3BA_BG.get) == CLEC3BA_DIMMEST_BIN


def test_recommended_epsilon_names_the_genuinely_less_specific_bin():
    """The test the recommendation rests on.

    Real `clec3ba` T and real same-stage B. ` 36-46` is 2.06x specific and
    ` 10-12` is 3.32x, so ` 36-46` is the worst target and ` 10-12` is not.
    """
    gaps = _gaps(CLEC3BA_BG, CLEC3BA_T, RECOMMENDED_EPSILON)
    assert _worst(gaps) == _key(CLEC3BA_LEAST_SPECIFIC_BIN)


def test_package_default_epsilon_names_the_merely_dimmer_bin():
    """The defect the recommendation exists to avoid, on real numbers.

    At eps=0.1 the soft-min is dominated by ` 10-12`, the second MOST specific
    of the four bins, because it is the dimmest. Change the package default and
    this test is what will tell you the batch recommendation needs re-deriving.
    """
    gaps = _gaps(CLEC3BA_BG, CLEC3BA_T, PACKAGE_DEFAULT_EPSILON)
    assert _worst(gaps) == _key(CLEC3BA_DIMMEST_BIN)
    assert _worst(gaps) != _key(CLEC3BA_LEAST_SPECIFIC_BIN)


def test_the_flip_happens_once_as_epsilon_rises():
    """Between the recommended value and the default, not somewhere before it.

    The correct answer holds from eps=0 up to a crossover and the wrong one
    after, so a value below the crossover is a safe choice rather than a lucky
    one.
    """
    correct = [
        _worst(_gaps(CLEC3BA_BG, CLEC3BA_T, eps))
        == _key(CLEC3BA_LEAST_SPECIFIC_BIN)
        for eps in EPSILON_GRID
    ]
    assert correct[0] is True
    assert correct[-1] is False
    # One crossover: True... then False..., never back again.
    assert correct == sorted(correct, reverse=True), dict(
        zip(EPSILON_GRID, correct)
    )
    crossover = correct.index(False)
    assert EPSILON_GRID[crossover - 1] >= RECOMMENDED_EPSILON


def test_nonzero_epsilon_is_what_makes_brightness_count():
    """Why the recommendation is not simply eps=0.

    A bright window and a dim one at the same contrast score identically at
    eps=0, so the objective cannot prefer the design a microscope will see.
    The preference grows with eps, which is the other side of the trade the
    recommended value sits in the middle of.
    """
    bright = {s: 1.0 for s in FOUR_BINS}
    dim = {s: 0.01 for s in FOUR_BINS}

    def gap_of(bg):
        return min(_gaps(bg, _uniform(bg, 5.0), EPS).values())

    EPS = 0.0
    assert gap_of(bright) == pytest.approx(gap_of(dim), abs=1e-12)

    previous = 1.0
    for EPS in [0.001, 0.01, 0.1]:
        ratio = gap_of(bright) / gap_of(dim)
        assert ratio > previous, f"eps={EPS}"
        previous = ratio


# ---------------------------------------------------------------------------
# 4. a degenerate background is FLOORED, not turned into an infinity
# ---------------------------------------------------------------------------
# RE-POINTED 2026-09-18. The two tests below asserted the PRE-guard behaviour:
# +inf for a zero background, nan when the target was zero too. That behaviour
# is what the guard removed, and removing it is what makes ratio_epsilon 0
# usable for this batch. They now pin the floor: finite, still inside the
# soft-min, and flagged. See `_log_gap_guarded` in
# `agenticcre/tools/zebrafish_decima_tools.py:243`.

def _zero_background_panel(target_level):
    """Two groups; the second has five background heads, all reading zero.

    Five is at `MIN_GROUP_BACKGROUND_HEADS`, so the group is not flagged thin
    and not refused as empty. Neither guard covers a background that is present
    and reads zero.
    """
    values = [5.0, target_level] + [1.0] * 5 + [0.0] * 5
    groups = {"a @ 10-12": [0], "b @ 14-21": [1]}
    bg_groups = {"a @ 10-12": [2, 3, 4, 5, 6],
                 "b @ 14-21": [7, 8, 9, 10, 11]}
    return np.array(values, dtype=float), groups, bg_groups, np.arange(2, 12)


def test_a_zero_background_at_zero_epsilon_is_floored_and_flagged():
    """`log(T) - log(0)` was `+inf`; the guard substitutes a FINITE floor.

    Three properties replace the infinity, and all three are needed: the gap is
    finite, it is marked as not a measurement, and the reason names the side
    that was degenerate. No `np.errstate` here either -- the guard means numpy
    never sees the bad argument, so the RuntimeWarning that used to be the only
    signal is not emitted at all.
    """
    preds, groups, bg_groups, pooled = _zero_background_panel(0.5)
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        score, _t, _b, per = _tools()._compute_multitarget_objective(
            preds, groups, pooled, objective_mode="log_gap",
            ratio_epsilon=0.0, background_groups=bg_groups,
        )

    degenerate = per["b @ 14-21"]
    assert np.isfinite(degenerate["gap"])
    assert degenerate["gap_defined"] is False
    assert degenerate["background_degenerate"]["reason"] == (
        "background_log_argument_zero"
    )
    assert degenerate["background_degenerate"]["gap_substituted"] == (
        degenerate["gap"]
    )
    # A well-posed group is untouched: the guard replaces a degenerate term
    # only, and this one is exactly log(5 + 0) - log(1 + 0).
    assert per["a @ 10-12"]["gap_defined"] is True
    assert per["a @ 10-12"]["gap"] == pytest.approx(np.log(5.0))
    assert np.isfinite(score)


def test_a_floored_gap_still_carries_weight_in_the_soft_min():
    """Finite is the point: an infinity contributed EXACTLY zero weight.

    `soft_min` weights a group by `exp(-beta * gap)`. At `+inf` that is 0.0
    exactly, so the group vanished from the aggregate and no mutation could
    make its gap worse. The floored value carries a strictly positive weight,
    so the group is still in the arithmetic. And a non-finite gap can no longer
    reach the aggregate silently at all: `soft_min` refuses it instead of
    returning the remaining groups' answer.
    """
    preds, groups, bg_groups, pooled = _zero_background_panel(0.5)
    _s, _t, _b, per = _tools()._compute_multitarget_objective(
        preds, groups, pooled, objective_mode="log_gap",
        ratio_epsilon=0.0, background_groups=bg_groups,
    )
    floored = per["b @ 14-21"]["gap"]
    beta = 4.0

    assert float(np.exp(-beta * np.inf)) == 0.0        # what it used to be
    assert float(np.exp(-beta * floored)) > 0.0        # what it is now

    measured = per["a @ 10-12"]["gap"]
    with pytest.raises(ValueError):
        ZebrafishDecimaTools.soft_min(np.array([measured, np.inf]), beta=beta)


def test_a_zero_target_and_zero_background_floor_to_a_gap_of_exactly_zero():
    """`inf - inf` was nan, and the soft-min propagated it into the score.

    Both sides are now floored to the same value, so the gap is 0.0: no
    measured specificity, which is the honest reading of two zero means. The
    group then DOMINATES the soft-min -- it is the worst gap of the panel --
    where the nan poisoned every group's weight instead. The reason names both
    sides, because "the background was zero" and "both means were zero" are
    different failures and only the second one says the sequence is dead in
    the target.
    """
    preds, groups, bg_groups, pooled = _zero_background_panel(0.0)
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        score, _t, _b, per = _tools()._compute_multitarget_objective(
            preds, groups, pooled, objective_mode="log_gap",
            ratio_epsilon=0.0, background_groups=bg_groups,
        )

    degenerate = per["b @ 14-21"]
    assert degenerate["gap"] == 0.0
    assert degenerate["gap_defined"] is False
    reason = degenerate["background_degenerate"]["reason"]
    assert reason == "target_log_argument_zero+background_log_argument_zero"
    assert reason.count("_log_argument_zero") == 2

    assert np.isfinite(score)
    # It sets the score rather than vanishing from it: the soft-min sits at or
    # just below the smallest gap, and the measured group's gap is log(5).
    assert _worst({k: v["gap"] for k, v in per.items()}) == "b @ 14-21"
    assert score < per["a @ 10-12"]["gap"]
    assert score == pytest.approx(0.0, abs=1e-2)


@pytest.mark.parametrize("eps", [RECOMMENDED_EPSILON, PACKAGE_DEFAULT_EPSILON])
@pytest.mark.parametrize("target_level", [0.0, 0.5])
def test_a_positive_epsilon_keeps_a_zero_background_finite(eps, target_level):
    """A positive epsilon keeps the same case finite WITHOUT the floor firing.

    Both routes end in a finite gap, and they are not the same answer: here the
    log argument is `0 + eps`, so every gap is measured and `gap_defined` is
    True, while at eps=0 the zero-background gap is a flagged substitute. That
    is the distinction, not "0 is unsafe".
    """
    preds, groups, bg_groups, pooled = _zero_background_panel(target_level)
    score, _t, _b, per = _tools()._compute_multitarget_objective(
        preds, groups, pooled, objective_mode="log_gap",
        ratio_epsilon=eps, background_groups=bg_groups,
    )
    assert np.isfinite(score)
    assert all(np.isfinite(v["gap"]) for v in per.values())
    assert all(v["gap_defined"] is True for v in per.values())
    assert not any("background_degenerate" in v for v in per.values())


def test_an_empty_background_still_raises_at_every_epsilon():
    """The guard that does exist, which is a different case from a zero mean."""
    preds, groups, bg_groups, pooled = _zero_background_panel(0.5)
    bg_groups["b @ 14-21"] = []
    for eps in [0.0, RECOMMENDED_EPSILON, PACKAGE_DEFAULT_EPSILON]:
        with pytest.raises(ValueError, match="ZERO background heads"):
            _tools()._compute_multitarget_objective(
                preds, groups, pooled, objective_mode="log_gap",
                ratio_epsilon=eps, background_groups=bg_groups,
            )


def test_target_only_ignores_epsilon_and_the_background_entirely():
    """No epsilon bias to correct in the mode that never divides."""
    preds, groups, bg_groups, pooled = _zero_background_panel(0.5)
    first = None
    for eps in EPSILON_GRID:
        _s, _t, _b, per = _tools()._compute_multitarget_objective(
            preds, groups, pooled, objective_mode="target_only",
            ratio_epsilon=eps, background_groups=bg_groups,
        )
        gaps = [v["gap"] for v in per.values()]
        if first is None:
            first = gaps
        assert gaps == pytest.approx(first)
    assert first == pytest.approx([5.0, 0.5])
