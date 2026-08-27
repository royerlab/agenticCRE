"""Multi-target (K cell type) objective: soft-min, background, degraded mode.

Covers the batch-2 changes:

- ``resolve_targets`` reports coverage and never silently drops a target;
- background excludes EVERY target, not just the first;
- ``soft_min`` is exact for K=1 (so single-target runs are unchanged) and is
  dominated by the worst target for K>1;
- an absent target is DROPPED, never scored as 0.0;
- ``rank_pareto`` keeps the aggregate floor as the gate but flags dark targets.

No GPU: pure helpers are called on an uninitialised instance.
"""

import numpy as np
import pandas as pd
import pytest

from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools
from agenticcre.sdk.tools.pareto_tools import rank_pareto


# Task axis mirroring the real checkpoint's shape: every (celltype, timepoint)
# pair is exactly one head (measured: {1: 304} on Zebrahub).
TASKS = pd.DataFrame(
    {
        "zebrafish_anatomy_ontology_class_fine": [
            "notochord", "neural tube", "spinal cord neural tube",
            "heart", "myotome",
            "notochord",  # a later timepoint, must not leak into 16hpf
        ],
        "timepoint": ["16hpf"] * 5 + ["24hpf"],
    }
)


def _tools():
    d = ZebrafishDecimaTools.__new__(ZebrafishDecimaTools)
    d.task_df = TASKS
    d._load_model = lambda: None
    return d


# ---------------------------------------------------------------------------
# soft_min
# ---------------------------------------------------------------------------

def test_soft_min_is_exact_for_a_single_value():
    """This is what keeps K=1 runs numerically identical to the old path."""
    for v in (-3.25, 0.0, 0.75, 12.5):
        assert ZebrafishDecimaTools.soft_min(np.array([v]), beta=6.0) == pytest.approx(v)


def test_soft_min_is_bounded_by_the_true_min_and_below_the_mean():
    gaps = np.array([2.0, 0.2])
    sm = ZebrafishDecimaTools.soft_min(gaps, beta=6.0)
    assert sm <= gaps.min()
    assert sm < gaps.mean()


def test_soft_min_approaches_the_hard_min_as_beta_grows():
    gaps = np.array([3.0, 0.5, 1.2])
    loose = ZebrafishDecimaTools.soft_min(gaps, beta=1.0)
    tight = ZebrafishDecimaTools.soft_min(gaps, beta=200.0)
    assert abs(tight - gaps.min()) < abs(loose - gaps.min())
    assert tight == pytest.approx(gaps.min(), abs=1e-3)


def test_soft_min_does_not_overflow_on_large_negative_gaps():
    gaps = np.array([-800.0, -1.0])
    out = ZebrafishDecimaTools.soft_min(gaps, beta=50.0)
    assert np.isfinite(out)


def test_soft_min_rejects_non_positive_beta():
    with pytest.raises(ValueError, match="beta"):
        ZebrafishDecimaTools.soft_min(np.array([1.0, 2.0]), beta=0.0)


# ---------------------------------------------------------------------------
# resolve_targets — coverage reporting and background exclusion
# ---------------------------------------------------------------------------

def test_single_target_background_is_all_other_heads_at_that_timepoint():
    res = _tools().resolve_targets("notochord", "16hpf")
    assert res["target_indices"] == [0]
    # 5 heads at 16hpf, minus the 1 target; the 24hpf notochord head is excluded
    assert res["background_indices"] == [1, 2, 3, 4]


def test_background_excludes_every_target_not_just_the_first():
    """With the single-target rule the other K-1 targets would sit in the
    background and the objective would push them up and down at once."""
    res = _tools().resolve_targets(
        ["notochord", "neural tube", "spinal cord neural tube"], "16hpf"
    )
    assert res["target_indices"] == [0, 1, 2]
    assert res["background_indices"] == [3, 4]
    assert not set(res["target_indices"]) & set(res["background_indices"])


def test_unresolved_targets_are_reported_and_dropped_not_zeroed():
    res = _tools().resolve_targets(
        ["notochord", "pancreas", "neural tube", "telencephalon"], "16hpf"
    )
    assert res["resolved"] == ["notochord", "neural tube"]
    assert res["unresolved"] == ["pancreas", "telencephalon"]
    assert res["n_requested"] == 4
    assert res["n_resolved"] == 2
    # The absent names contribute no head at all — not a zero-valued one.
    assert res["target_indices"] == [0, 1]


def test_unresolved_targets_attach_the_available_vocabulary():
    res = _tools().resolve_targets(["pancreas"], "16hpf")
    assert res["n_resolved"] == 0
    assert "notochord" in res["available_celltypes"]
    assert "myotome" in res["available_celltypes"]


def test_available_vocabulary_is_omitted_when_everything_resolved():
    res = _tools().resolve_targets(["notochord"], "16hpf")
    assert "available_celltypes" not in res


def test_duplicate_target_names_are_collapsed():
    res = _tools().resolve_targets(["notochord", "notochord"], "16hpf")
    assert res["resolved"] == ["notochord"]
    assert res["target_indices"] == [0]


def test_target_order_is_preserved():
    res = _tools().resolve_targets(["myotome", "notochord"], "16hpf")
    assert list(res["target_groups"]) == ["myotome", "notochord"]


def test_empty_target_list_raises():
    with pytest.raises(ValueError, match="at least one"):
        _tools().resolve_targets([], "16hpf")


def test_timepoint_is_respected_so_other_timepoints_never_leak():
    res = _tools().resolve_targets("notochord", "24hpf")
    assert res["target_indices"] == [5]
    assert res["background_indices"] == []


def test_filter_celltypes_still_accepts_a_bare_string():
    tgt, bg = _tools().filter_celltypes("notochord", "16hpf")
    assert len(tgt) == 1 and len(bg) == 4


def test_filter_celltypes_accepts_a_list():
    tgt, bg = _tools().filter_celltypes(["notochord", "neural tube"], "16hpf")
    assert len(tgt) == 2 and len(bg) == 3


# ---------------------------------------------------------------------------
# _compute_multitarget_objective
# ---------------------------------------------------------------------------

def _preds(noto, ntube, sc, heart, myo, noto24=0.0):
    return np.array([noto, ntube, sc, heart, myo, noto24])


def test_multitarget_log_gap_equals_single_target_for_k1():
    """K=1 must be numerically identical through the multi-target path."""
    d = _tools()
    p = _preds(2.0, 0.1, 0.1, 0.1, 0.1)
    res = d.resolve_targets("notochord", "16hpf")

    multi, t, b, per = d._compute_multitarget_objective(
        p, res["target_groups"], np.array(res["background_indices"]),
        objective_mode="log_gap",
    )
    single, t1, b1 = d._compute_objective(
        p, np.array(res["target_indices"]), np.array(res["background_indices"]),
        objective_mode="log_gap",
    )
    assert multi == pytest.approx(single)
    assert t == pytest.approx(t1)
    assert b == pytest.approx(b1)


def test_a_dark_target_drags_the_soft_min_below_the_mean_of_gaps():
    """The whole point: one strong target must not carry the score."""
    d = _tools()
    p = _preds(3.0, 0.05, 0.05, 0.05, 0.05)  # notochord bright, neural tube dark
    res = d.resolve_targets(["notochord", "neural tube"], "16hpf")

    score, _, _, per = d._compute_multitarget_objective(
        p, res["target_groups"], np.array(res["background_indices"]),
        objective_mode="log_gap",
    )
    gaps = [v["gap"] for v in per.values()]
    assert score <= min(gaps)
    assert score < sum(gaps) / len(gaps)
    # And the weak target is visible per-target, not just in the aggregate.
    assert per["neural tube"]["target_mean"] == pytest.approx(0.05)


def test_balanced_targets_score_higher_than_lopsided_ones_at_equal_mean():
    """Soft-min must prefer 1.0/1.0 over 1.9/0.1 — a mean cannot tell them apart."""
    d = _tools()
    res = d.resolve_targets(["notochord", "neural tube"], "16hpf")
    bg = np.array(res["background_indices"])

    balanced, _, _, _ = d._compute_multitarget_objective(
        _preds(1.0, 1.0, 0.05, 0.05, 0.05), res["target_groups"], bg,
        objective_mode="simple",
    )
    lopsided, _, _, _ = d._compute_multitarget_objective(
        _preds(1.9, 0.1, 0.05, 0.05, 0.05), res["target_groups"], bg,
        objective_mode="simple",
    )
    assert balanced > lopsided


def test_per_target_gaps_share_one_background():
    d = _tools()
    p = _preds(2.0, 1.0, 0.05, 0.05, 0.05)
    res = d.resolve_targets(["notochord", "neural tube"], "16hpf")
    _s, _t, b, per = d._compute_multitarget_objective(
        p, res["target_groups"], np.array(res["background_indices"]),
        objective_mode="simple",
    )
    assert per["notochord"]["gap"] == pytest.approx(2.0 - b)
    assert per["neural tube"]["gap"] == pytest.approx(1.0 - b)


def test_multitarget_refuses_objectives_that_are_not_per_target_separable():
    d = _tools()
    res = d.resolve_targets(["notochord", "neural tube"], "16hpf")
    for mode in ("min_gap", "bent_min_gap", "two_phase", "similarity_weighted"):
        with pytest.raises(ValueError, match="does not support multiple"):
            d._compute_multitarget_objective(
                _preds(1.0, 1.0, 0.1, 0.1, 0.1), res["target_groups"],
                np.array(res["background_indices"]), objective_mode=mode,
            )


def test_multitarget_rejects_an_empty_target_group():
    with pytest.raises(ValueError, match="nothing to optimize"):
        _tools()._compute_multitarget_objective(
            _preds(1.0, 1.0, 0.1, 0.1, 0.1), {}, np.array([3, 4]),
        )


# ---------------------------------------------------------------------------
# rank_pareto: aggregate gate, per-target visibility
# ---------------------------------------------------------------------------

def test_aggregate_floor_remains_the_blocking_gate():
    out = rank_pareto([
        {"seq_id": "a", "target_mean": 0.525, "background_mean": 0.05,
         "per_target_T": {"x": 0.95, "y": 0.10}},
    ])
    row = out["ranked"][0]
    # Aggregate 0.525 > 0.5, so it is NOT blocked — the documented choice.
    assert row["below_floor"] is False
    assert out["n_above_floor"] == 1


def test_a_dark_target_is_flagged_even_though_the_gate_passes():
    out = rank_pareto([
        {"seq_id": "a", "target_mean": 0.525, "background_mean": 0.05,
         "per_target_T": {"bright": 0.95, "dark": 0.10}},
    ])
    row = out["ranked"][0]
    assert row["has_dark_target"] is True
    assert row["dark_targets"] == ["dark"]
    assert row["min_target_mean"] == pytest.approx(0.10)


def test_balanced_multitarget_design_is_not_flagged():
    out = rank_pareto([
        {"seq_id": "a", "target_mean": 1.0, "background_mean": 0.05,
         "per_target_T": {"x": 1.05, "y": 0.95}},
    ])
    assert out["ranked"][0]["has_dark_target"] is False
    assert out["ranked"][0]["dark_targets"] == []


def test_single_target_rows_are_unchanged_by_the_new_fields():
    out = rank_pareto([
        {"seq_id": "a", "target_mean": 1.2, "background_mean": 0.1},
    ])
    row = out["ranked"][0]
    assert "has_dark_target" not in row
    assert "dark_targets" not in row
    assert row["below_floor"] is False


# ---------------------------------------------------------------------------
# seeds path: filesystem-safe naming for multi-target runs
# ---------------------------------------------------------------------------

def test_target_slug_is_filesystem_safe_for_a_single_name():
    from agenticcre.mcp.optimization_server import _target_slug
    assert _target_slug("midbrain hindbrain boundary") == "midbrain_hindbrain_boundary"


def test_target_slug_joins_multiple_targets_without_brackets_or_quotes():
    """str(list) in a filename would embed [, ], ' and spaces."""
    from agenticcre.mcp.optimization_server import _target_slug
    slug = _target_slug(["neural tube", "spinal cord neural tube"])
    assert slug == "neural_tube+spinal_cord_neural_tube"
    for bad in "[]' ,":
        assert bad not in slug


def test_target_slug_is_bounded_and_never_empty():
    from agenticcre.mcp.optimization_server import _target_slug
    assert len(_target_slug(["x" * 200, "y" * 200])) <= 60
    assert _target_slug(["///"]) == "target"


# ---------------------------------------------------------------------------
# near-miss suggestions and orthographic auto-substitution
# ---------------------------------------------------------------------------

# The real 16hpf vocabulary (measured 2026-08-27), so the synonym traps below
# are the ones the agent will actually meet.
MENU_16HPF = [
    'adaxial cell', 'brain', 'common myeloid progenitor', 'ectodermal cell',
    'floor plate', 'hatching gland cell', 'head mesenchyme', 'heart',
    'hematopoietic system', 'lateral mesoderm', 'lens placode',
    'midbrain hindbrain boundary', 'myotome', 'neural crest', 'neural tube',
    'notochord', 'optic vesicle', 'otic placode', 'paraxial mesoderm',
    'periderm', 'pronephros', 'somite', 'spinal cord neural tube',
    'telencephalon', 'trigeminal placode',
]


def _menu_tools():
    d = ZebrafishDecimaTools.__new__(ZebrafishDecimaTools)
    d.task_df = pd.DataFrame({
        "zebrafish_anatomy_ontology_class_fine": MENU_16HPF,
        "timepoint": ["16hpf"] * len(MENU_16HPF),
    })
    d._load_model = lambda: None
    return d


def test_typo_is_auto_substituted():
    res = _menu_tools().resolve_targets(["notocord"], "16hpf")
    assert res["n_resolved"] == 1
    sub = res["targets_substituted"][0]
    assert sub["requested"] == "notocord"
    assert sub["substituted"] == "notochord"
    assert sub["match_type"] == "orthographic"
    assert res["unresolved"] == []


def test_plural_typo_is_auto_substituted():
    res = _menu_tools().resolve_targets(["somites", "neural tubes"], "16hpf")
    got = {s["requested"]: s["substituted"] for s in res["targets_substituted"]}
    assert got == {"somites": "somite", "neural tubes": "neural tube"}


def test_hyphenation_variant_is_auto_substituted():
    res = _menu_tools().resolve_targets(["midbrain-hindbrain boundary"], "16hpf")
    assert res["targets_substituted"][0]["substituted"] == "midbrain hindbrain boundary"


def test_cardiomyocyte_is_NOT_auto_substituted_to_myotome():
    """The load-bearing safety test.

    'cardiomyocyte' scores highest against 'myotome' (0.50) — heart against
    skeletal muscle. A similarity-threshold low enough to catch synonyms would
    silently swap the tissue. It must be left for biological judgement.
    """
    res = _menu_tools().resolve_targets(["cardiomyocyte"], "16hpf")
    assert res["n_resolved"] == 0
    assert "targets_substituted" not in res
    assert res["unresolved"] == ["cardiomyocyte"]

    judged = res["needs_biological_judgement"]
    assert judged[0]["requested"] == "cardiomyocyte"
    # myotome may be SUGGESTED, but never applied.
    assert "myotome" in [c["candidate"] for c in judged[0]["candidates"]]


@pytest.mark.parametrize("name", ["cardiomyocyte", "pancreas", "cardiac muscle cell"])
def test_synonyms_and_absent_tissues_are_never_auto_substituted(name):
    res = _menu_tools().resolve_targets([name], "16hpf")
    assert "targets_substituted" not in res
    assert res["n_resolved"] == 0


def test_needs_judgement_carries_the_full_vocabulary_for_the_agent():
    res = _menu_tools().resolve_targets(["cardiomyocyte"], "16hpf")
    # The biologically correct answer ('heart') must be reachable even though
    # string similarity does not rank it.
    assert "heart" in res["available_celltypes"]


def test_auto_substitute_can_be_disabled():
    res = _menu_tools().resolve_targets(
        ["notocord"], "16hpf", auto_substitute=False
    )
    assert res["n_resolved"] == 0
    assert "targets_substituted" not in res


def test_substitution_does_not_duplicate_an_already_requested_target():
    """Asking for 'notochord' and 'notocord' must not add notochord twice."""
    res = _menu_tools().resolve_targets(["notochord", "notocord"], "16hpf")
    assert res["resolved"] == ["notochord"]
    assert len(res["target_indices"]) == 1


def test_mixed_request_reports_each_category_separately():
    res = _menu_tools().resolve_targets(
        ["neural tube", "notocord", "cardiomyocyte", "zzzqqq"], "16hpf"
    )
    assert set(res["resolved"]) == {"neural tube", "notochord"}
    assert [s["requested"] for s in res["targets_substituted"]] == ["notocord"]
    assert "cardiomyocyte" in res["unresolved"]
    assert "zzzqqq" in res["unresolved"]
    # A name with no similar-looking candidate at all needs no judgement call.
    judged = [j["requested"] for j in res["needs_biological_judgement"]]
    assert "cardiomyocyte" in judged
    assert "zzzqqq" not in judged


def test_substituted_targets_are_counted_but_flagged():
    res = _menu_tools().resolve_targets(["notocord", "neural tube"], "16hpf")
    assert res["n_resolved"] == 2
    assert res["n_targets_substituted"] == 1
    # The substitution is visible, so a report cannot call it an exact match.
    assert res["targets_substituted"][0]["requested"] == "notocord"


def test_near_misses_are_reported_for_every_unresolved_name():
    res = _menu_tools().resolve_targets(["cardiomyocyte"], "16hpf")
    assert "cardiomyocyte" in res["near_misses"]
    scores = [c["score"] for c in res["near_misses"]["cardiomyocyte"]]
    assert scores == sorted(scores, reverse=True)


def test_auto_substitution_requires_a_margin_over_the_runner_up():
    """An ambiguous top-2 must not be guessed."""
    d = ZebrafishDecimaTools.__new__(ZebrafishDecimaTools)
    tied = [{"candidate": "a", "score": 0.90}, {"candidate": "b", "score": 0.88}]
    assert d._auto_substitution(tied) is None
    clear = [{"candidate": "a", "score": 0.95}, {"candidate": "b", "score": 0.60}]
    assert d._auto_substitution(clear)["substituted"] == "a"


def test_auto_substitution_requires_a_high_absolute_score():
    d = ZebrafishDecimaTools.__new__(ZebrafishDecimaTools)
    weak = [{"candidate": "myotome", "score": 0.50}]
    assert d._auto_substitution(weak) is None
