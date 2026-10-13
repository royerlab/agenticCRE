"""Per-(cell type, stage) target groups are scored against a SAME-STAGE background.

The defect this file pins: `_compute_multitarget_objective` pooled one
background mean across every requested stage. Expression level carries a strong
global stage trend, so the four per-stage gaps of the batch's 10-48 hpf request
differed by that trend instead of by specificity, and the soft-min — whose job
is to let the WORST target drive the score — reported the earliest bin as the
worst even when the cell type was equally specific in all four bins.

Measured on the real rep0 DanioCell head table (1047 heads, 153 stored labels)
with a prediction vector holding notochord at exactly 5x its same-stage
background in every bin:

    pooled background   -0.7551 / +0.7113 / +1.3850 / +2.0683  (spread 2.823)
    same-stage          +1.0986 / +1.4663 / +1.5339 / +1.5706  (spread 0.472)
    same-stage, eps 0   +1.6094 in all four bins               (spread 0.000)

The eps-0.1 residual is the epsilon, not the stage trend: log(5b+eps) - log(b+eps)
still depends on b. At ratio_epsilon=0 the four gaps are exactly log(5).

No GPU and no checkpoint: the task table is a fixture and the pure helpers run
on an instance built with __new__.
"""

import numpy as np
import pandas as pd
import pytest

from agenticcre.tools.zebrafish_decima_tools import (
    STAGE_KEY_SEP,
    ZebrafishDecimaTools,
    _normalize_stage,
    _strip_stage_sequence,
)

# Padded exactly as DanioCell stores them (atlas_tools.DANIOCELL_STAGE_GROUPS).
FOUR_BINS = [" 10-12", " 14-21", " 24-34", " 36-46"]
TARGET = "notochord"
# Six off-target labels per bin, which is above MIN_GROUP_BACKGROUND_HEADS, so
# the central tests are not entangled with the thin-background flag.
BG_LABELS = [
    "neural tube", "myotome", "epidermis", "hematopoietic vasculature",
    "pronephros", "periderm",
]
# A strong stage trend in the background level: 20x from the first bin to the
# last. The real trend is measured in `test_the_real_stage_trend_is_large`'s
# companion script, not here.
BASELINE = {"10-12": 0.1, "14-21": 0.5, "24-34": 1.0, "36-46": 2.0}
SPECIFICITY = 5.0


def _tools(task_df: pd.DataFrame) -> ZebrafishDecimaTools:
    d = ZebrafishDecimaTools.__new__(ZebrafishDecimaTools)
    d.task_df = task_df
    d._load_model = lambda: None
    return d


def _task_df(
    target_stages=tuple(FOUR_BINS),
    bg_per_stage=None,
) -> pd.DataFrame:
    """A (cell type, stage) head table shaped like the DanioCell axis.

    One head per (cell type, stage) pair, which is what the real table has.
    `bg_per_stage` maps a stage to how many off-target labels it carries, so a
    bin can be made thin (1) or empty (0).
    """
    rows = []
    for stage in FOUR_BINS:
        if stage in target_stages:
            rows.append((TARGET, stage))
        n_bg = len(BG_LABELS) if bg_per_stage is None else bg_per_stage[stage]
        for label in BG_LABELS[:n_bg]:
            rows.append((label, stage))
    # A later bin nobody asked for: it must not leak into any background.
    rows.append((TARGET, " 48-58"))
    rows.append(("neural tube", " 48-58"))
    return pd.DataFrame(rows, columns=["identity.super", "stage.group"])


def _uniform_specificity_predictions(df: pd.DataFrame) -> np.ndarray:
    """Every off-target head at its stage baseline, the target at 5x that.

    Uniform PERFECT specificity: the same multiplicative contrast in every bin.
    """
    stage = df["stage.group"].astype(str).str.strip()
    preds = np.zeros(len(df), dtype=float)
    for s, base in BASELINE.items():
        at = (stage == s).values
        preds[at] = base
        preds[at & (df["identity.super"] == TARGET).values] = SPECIFICITY * base
    late = (stage == "48-58").values
    preds[late] = 99.0  # would wreck any pooled mean that leaked it in
    return preds


def _pooled_gaps(preds, groups, bg_indices, eps):
    """The pre-fix arithmetic, written out: one background for every group."""
    b = float(preds[np.asarray(bg_indices)].mean())
    return {
        k: float(np.log(float(preds[idx].mean()) + eps) - np.log(b + eps))
        for k, idx in groups.items()
    }


# ---------------------------------------------------------------------------
# The central test: uniform per-stage specificity must give equal gaps
# ---------------------------------------------------------------------------

def test_uniform_per_stage_specificity_gives_four_equal_gaps():
    """Fails against the pooled-background code, which returns a 2.8 spread.

    Four bins, the same 5x contrast in each, so the four per-target gaps are
    the same number. At ratio_epsilon=0 that number is exactly log(5).
    """
    df = _task_df()
    d = _tools(df)
    res = d.resolve_targets(TARGET, FOUR_BINS)
    preds = _uniform_specificity_predictions(df)

    score, _t, _b, per = d._compute_multitarget_objective(
        preds,
        res["target_groups"],
        np.array(res["background_indices"]),
        objective_mode="log_gap",
        ratio_epsilon=0.0,
        background_groups=res["background_groups"],
    )

    assert len(per) == 4
    gaps = [v["gap"] for v in per.values()]
    assert gaps == pytest.approx([np.log(SPECIFICITY)] * 4)
    assert max(gaps) - min(gaps) == pytest.approx(0.0, abs=1e-12)
    # The soft-min sits log(K)/beta below a flat set of K gaps; what matters is
    # that no single bin is singled out as the worst.
    assert score < min(gaps)


def test_the_pooled_background_is_what_skewed_the_gaps():
    """The defect, stated as a measurement rather than as prose.

    Same vector, same groups: pooling the background ranks the bins by the
    stage trend and calls the earliest bin the worst target.
    """
    df = _task_df()
    d = _tools(df)
    res = d.resolve_targets(TARGET, FOUR_BINS)
    preds = _uniform_specificity_predictions(df)

    pooled = _pooled_gaps(preds, res["target_groups"],
                          res["background_indices"], 0.0)
    ordered = [pooled[f"{TARGET}{STAGE_KEY_SEP}{s.strip()}"] for s in FOUR_BINS]
    assert ordered == sorted(ordered), "pooled gaps follow the stage trend"
    assert max(ordered) - min(ordered) > 1.0
    assert min(pooled, key=pooled.get) == f"{TARGET}{STAGE_KEY_SEP}10-12"


def test_the_epsilon_not_the_stage_trend_is_the_residual_spread():
    """At the default epsilon the gaps are close, not identical, and the
    remaining spread shrinks by more than 5x against the pooled version."""
    df = _task_df()
    d = _tools(df)
    res = d.resolve_targets(TARGET, FOUR_BINS)
    preds = _uniform_specificity_predictions(df)

    _s, _t, _b, per = d._compute_multitarget_objective(
        preds, res["target_groups"], np.array(res["background_indices"]),
        objective_mode="log_gap", ratio_epsilon=0.1,
        background_groups=res["background_groups"],
    )
    fixed = [v["gap"] for v in per.values()]
    pooled = list(_pooled_gaps(preds, res["target_groups"],
                               res["background_indices"], 0.1).values())
    fixed_spread = max(fixed) - min(fixed)
    pooled_spread = max(pooled) - min(pooled)
    assert fixed_spread > 0.0
    assert fixed_spread < pooled_spread / 5.0
    assert min(fixed) > 0.0, "every bin reads as specific, none as anti-specific"


def test_simple_mode_uses_the_same_stage_background_too():
    """`simple` is additive, so additive-uniform specificity is the flat case."""
    df = _task_df()
    d = _tools(df)
    res = d.resolve_targets(TARGET, FOUR_BINS)
    stage = df["stage.group"].astype(str).str.strip()
    preds = np.zeros(len(df), dtype=float)
    for s, base in BASELINE.items():
        at = (stage == s).values
        preds[at] = base
        preds[at & (df["identity.super"] == TARGET).values] = base + 1.5

    _s, _t, _b, per = d._compute_multitarget_objective(
        preds, res["target_groups"], np.array(res["background_indices"]),
        objective_mode="simple", background_groups=res["background_groups"],
    )
    assert [v["gap"] for v in per.values()] == pytest.approx([1.5] * 4)


def test_each_group_reports_the_background_it_was_measured_against():
    df = _task_df()
    d = _tools(df)
    res = d.resolve_targets(TARGET, FOUR_BINS)
    preds = _uniform_specificity_predictions(df)

    _s, _t, pooled_b, per = d._compute_multitarget_objective(
        preds, res["target_groups"], np.array(res["background_indices"]),
        objective_mode="log_gap", background_groups=res["background_groups"],
    )
    for stage in FOUR_BINS:
        s = stage.strip()
        entry = per[f"{TARGET}{STAGE_KEY_SEP}{s}"]
        assert entry["background_mean"] == pytest.approx(BASELINE[s])
        assert entry["n_background"] == len(BG_LABELS)
        assert "background_thin" not in entry
    # The pooled mean is still reported, for continuity with the single-target
    # path, and it is not any group's background.
    assert pooled_b == pytest.approx(np.mean([BASELINE[s.strip()] for s in FOUR_BINS]))


# ---------------------------------------------------------------------------
# resolve_targets: the per-stage background sets themselves
# ---------------------------------------------------------------------------

def test_background_groups_key_every_target_group_and_partition_the_pool():
    df = _task_df()
    res = _tools(df).resolve_targets(TARGET, FOUR_BINS)
    bgg = res["background_groups"]
    assert list(bgg) == list(res["target_groups"])
    union = [i for v in bgg.values() for i in v]
    assert sorted(union) == res["background_indices"], "a partition, not a subset"
    assert len(set(union)) == len(union), "no head in two stage backgrounds"
    assert res["background_sizes"] == {
        f"{TARGET}{STAGE_KEY_SEP}{s.strip()}": len(BG_LABELS) for s in FOUR_BINS
    }


def test_a_padded_and_an_unpadded_stage_list_give_the_same_backgrounds():
    df = _task_df()
    padded = _tools(df).resolve_targets(TARGET, FOUR_BINS)
    plain = _tools(df).resolve_targets(TARGET, [s.strip() for s in FOUR_BINS])
    assert padded["background_groups"] == plain["background_groups"]


def test_one_stage_keeps_the_whole_background_for_its_single_group():
    df = _task_df()
    res = _tools(df).resolve_targets(TARGET, " 24-34")
    assert list(res["target_groups"]) == [TARGET]
    assert res["background_groups"] == {TARGET: res["background_indices"]}


def test_a_later_bin_never_enters_a_requested_stage_background():
    df = _task_df()
    res = _tools(df).resolve_targets(TARGET, FOUR_BINS)
    stages = df.loc[res["background_indices"], "stage.group"].str.strip().unique()
    assert sorted(stages) == ["10-12", "14-21", "24-34", "36-46"]


# ---------------------------------------------------------------------------
# single-target equivalence: bit for bit, not approximately
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("mode", ["log_gap", "simple", "target_only"])
def test_single_stage_is_bit_for_bit_the_single_target_path(mode):
    df = _task_df()
    d = _tools(df)
    res = d.resolve_targets(TARGET, " 24-34")
    preds = np.random.default_rng(7).random(len(df)) * 3.0

    single, t1, b1 = d._compute_objective(
        preds, np.array(res["target_indices"]),
        np.array(res["background_indices"]), objective_mode=mode,
    )
    with_groups, t2, b2, _per = d._compute_multitarget_objective(
        preds, res["target_groups"], np.array(res["background_indices"]),
        objective_mode=mode, background_groups=res["background_groups"],
    )
    without, t3, b3, _p3 = d._compute_multitarget_objective(
        preds, res["target_groups"], np.array(res["background_indices"]),
        objective_mode=mode,
    )
    assert with_groups == float(single) == without
    assert t2 == float(t1) == t3
    assert b2 == float(b1) == b3


# ---------------------------------------------------------------------------
# guards: the pooled question cannot be answered by accident
# ---------------------------------------------------------------------------

def test_per_stage_groups_without_background_groups_raise():
    df = _task_df()
    d = _tools(df)
    res = d.resolve_targets(TARGET, FOUR_BINS)
    with pytest.raises(ValueError, match="background_groups is required"):
        d._compute_multitarget_objective(
            _uniform_specificity_predictions(df), res["target_groups"],
            np.array(res["background_indices"]), objective_mode="log_gap",
        )


def test_background_groups_missing_a_key_raises():
    df = _task_df()
    d = _tools(df)
    res = d.resolve_targets(TARGET, FOUR_BINS)
    bgg = dict(res["background_groups"])
    dropped = bgg.pop(f"{TARGET}{STAGE_KEY_SEP}14-21")
    assert dropped
    with pytest.raises(ValueError, match="does not key"):
        d._compute_multitarget_objective(
            _uniform_specificity_predictions(df), res["target_groups"],
            np.array(res["background_indices"]), objective_mode="log_gap",
            background_groups=bgg,
        )


# ---------------------------------------------------------------------------
# degenerate stages: thin, empty, and a cell type absent from one bin
# ---------------------------------------------------------------------------

def test_a_one_head_background_is_flagged_and_still_finite():
    thin = {" 10-12": 1, " 14-21": 6, " 24-34": 6, " 36-46": 6}
    df = _task_df(bg_per_stage=thin)
    d = _tools(df)
    res = d.resolve_targets(TARGET, FOUR_BINS)

    assert res["background_sizes"][f"{TARGET}{STAGE_KEY_SEP}10-12"] == 1
    assert res["background_thin"] == [
        {"group": f"{TARGET}{STAGE_KEY_SEP}10-12", "stage": "10-12",
         "n_background": 1}
    ]
    assert "background_empty" not in res

    _s, _t, _b, per = d._compute_multitarget_objective(
        _uniform_specificity_predictions(df), res["target_groups"],
        np.array(res["background_indices"]), objective_mode="log_gap",
        ratio_epsilon=0.0, background_groups=res["background_groups"],
    )
    entry = per[f"{TARGET}{STAGE_KEY_SEP}10-12"]
    assert entry["background_thin"] is True
    assert entry["n_background"] == 1
    assert np.isfinite(entry["gap"])
    # One head is still the right contrast, just a noisy one.
    assert entry["gap"] == pytest.approx(np.log(SPECIFICITY))
    assert all(
        "background_thin" not in per[f"{TARGET}{STAGE_KEY_SEP}{s.strip()}"]
        for s in FOUR_BINS[1:]
    )


def test_a_stage_with_no_background_head_is_reported_and_refused():
    empty = {" 10-12": 0, " 14-21": 6, " 24-34": 6, " 36-46": 6}
    df = _task_df(bg_per_stage=empty)
    d = _tools(df)
    res = d.resolve_targets(TARGET, FOUR_BINS)

    assert res["background_sizes"][f"{TARGET}{STAGE_KEY_SEP}10-12"] == 0
    assert res["background_empty"] == [
        {"group": f"{TARGET}{STAGE_KEY_SEP}10-12", "stage": "10-12",
         "n_background": 0}
    ]
    preds = _uniform_specificity_predictions(df)
    with pytest.raises(ValueError, match="ZERO background heads"):
        d._compute_multitarget_objective(
            preds, res["target_groups"], np.array(res["background_indices"]),
            objective_mode="log_gap",
            background_groups=res["background_groups"],
        )
    # An infinity is what the old code would have produced there.
    with np.errstate(divide="ignore"):
        would_have_been = float(
            np.log(preds[res["target_groups"][f"{TARGET}{STAGE_KEY_SEP}10-12"]].mean())
            - np.log(0.0)
        )
    assert not np.isfinite(would_have_been)


def test_target_only_needs_no_background_and_is_not_refused():
    """`target_only` never reads the background, so an empty bin is not a
    defect for it and must not raise."""
    empty = {" 10-12": 0, " 14-21": 6, " 24-34": 6, " 36-46": 6}
    df = _task_df(bg_per_stage=empty)
    d = _tools(df)
    res = d.resolve_targets(TARGET, FOUR_BINS)
    _s, _t, _b, per = d._compute_multitarget_objective(
        _uniform_specificity_predictions(df), res["target_groups"],
        np.array(res["background_indices"]), objective_mode="target_only",
        background_groups=res["background_groups"],
    )
    entry = per[f"{TARGET}{STAGE_KEY_SEP}10-12"]
    assert entry["gap"] == pytest.approx(SPECIFICITY * BASELINE["10-12"])
    assert entry["n_background"] == 0


def test_a_celltype_absent_from_one_bin_gives_three_scorable_groups():
    df = _task_df(target_stages=(" 14-21", " 24-34", " 36-46"))
    d = _tools(df)
    res = d.resolve_targets(TARGET, FOUR_BINS)

    assert res["stages_missing"] == [{"celltype": TARGET, "stages": ["10-12"]}]
    assert list(res["target_groups"]) == [
        f"{TARGET}{STAGE_KEY_SEP}{s.strip()}" for s in FOUR_BINS[1:]
    ]
    assert list(res["background_groups"]) == list(res["target_groups"])
    assert res["n_resolved"] == 3 and res["n_groups_requested"] == 4
    # The unrequested bin's heads are background for nobody.
    assert f"{TARGET}{STAGE_KEY_SEP}10-12" not in res["background_groups"]

    _s, _t, _b, per = d._compute_multitarget_objective(
        _uniform_specificity_predictions(df), res["target_groups"],
        np.array(res["background_indices"]), objective_mode="log_gap",
        ratio_epsilon=0.0, background_groups=res["background_groups"],
    )
    assert [v["gap"] for v in per.values()] == pytest.approx(
        [np.log(SPECIFICITY)] * 3
    )


# ---------------------------------------------------------------------------
# coverage counts, and the two stage-list meanings
# ---------------------------------------------------------------------------

def test_the_group_count_and_the_celltype_count_are_separate_fields():
    """n_resolved counts GROUPS and can exceed n_requested; the cell-type
    count cannot, and n_groups_requested is the denominator for the groups."""
    df = _task_df()
    res = _tools(df).resolve_targets(TARGET, FOUR_BINS)
    assert res["n_requested"] == 1
    assert res["n_resolved"] == 4 > res["n_requested"]
    assert res["n_target_groups"] == res["n_resolved"]
    assert res["n_groups_requested"] == 4
    assert res["n_celltypes_resolved"] == 1 <= res["n_requested"]


def test_two_celltypes_over_two_stages_count_on_both_axes():
    df = _task_df()
    res = _tools(df).resolve_targets([TARGET, "myotome"], [" 24-34", " 36-46"])
    assert res["n_requested"] == 2
    assert res["n_groups_requested"] == 4
    assert res["n_resolved"] == 4
    assert res["n_celltypes_resolved"] == 2
    assert sorted(res["background_sizes"].values()) == [5, 5, 5, 5]


def test_a_trajectory_keeps_a_repeated_stage_and_a_match_set_does_not():
    """Stage MATCHING is a set question, a temporal trajectory is an ordered
    one: de-duplicating a trajectory shortens the pattern silently."""
    trajectory = [" 10-12", " 14-21", " 14-21", " 24-34"]
    assert _strip_stage_sequence(trajectory) == [
        "10-12", "14-21", "14-21", "24-34"
    ]
    assert _normalize_stage(trajectory) == ["10-12", "14-21", "24-34"]
    assert _strip_stage_sequence([" 24-34"]) == ["24-34"]
    with pytest.raises(ValueError, match="at least two stage strings"):
        _strip_stage_sequence([None, "  "])
