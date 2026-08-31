#!/usr/bin/env python3
"""Check the pre-registered rules in collect.py against known synthetic inputs.

The rules decide the sweep's conclusion, so an implementation bug in them is
indistinguishable from a scientific result. Each test below feeds a pattern whose
correct answer is known by construction, and every test is paired with a
mutation that must flip the answer -- a rule that returns the same verdict on a
rising and a flat ladder is not measuring anything.

Run on a login node, no GPU:
    python analysis/multitarget-beta-sweep/test_collect_rules.py
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import collect  # noqa: E402

LEVELS = ["easy", "moderate", "hard"]
LADDER = collect.BETA_LADDER


def _summary(level, beta, start, *, min_T, max_T, max_B=0.3, flat=0,
             score=1.0, per_target=None):
    targets = {"easy": ["neural tube", "spinal cord neural tube"],
               "moderate": ["notochord", "myotome"],
               "hard": ["notochord", "heart"],
               "k3": ["notochord", "myotome", "heart"]}[level]
    if per_target is None:
        per_target = {targets[0]: max_T, targets[1]: min_T}
        for extra in targets[2:]:
            per_target[extra] = (min_T + max_T) / 2
    return {
        "level": level, "beta_label": beta, "start_index": start,
        "hard_min": beta == "hard", "rounds_run": 20,
        "min_T": min_T, "max_T": max_T, "balance": min_T / max_T,
        "max_B": max_B, "mean_B": 0.1,
        "start_min_T": 0.05, "start_max_T": 0.2, "start_balance": 0.25,
        "start_max_B": 0.25,
        "softmin_best_score": score, "peak_round": 20,
        "n_flat_rounds": flat, "trailing_flat_rounds": flat,
        "n_improving_rounds": 20 - flat, "score_total_delta": 1.0,
        "oracle_calls_design": 12000, "oracle_calls_expected": 12000,
        "wall_s": 3600.0, "s_per_round": 180.0, "weak_target": targets[1],
        "gpu": "NVIDIA H200", "peak_gpu_gb": 33.0,
        "shipped_vs_rescore_max_abs_diff": 0.0,
        "slurm_job_id": "1", "per_target_T": per_target,
    }


def _write(tmp: Path, summaries: list[dict]) -> Path:
    runs = tmp / "runs"
    for s in summaries:
        d = runs / f"{s['level']}_beta{s['beta_label']}_s{s['start_index']}"
        d.mkdir(parents=True, exist_ok=True)
        (d / "summary.json").write_text(json.dumps(s))
    return runs


def _tidy(tmp: Path, summaries: list[dict]):
    runs = _write(tmp, summaries)
    df, missing = collect.load(runs, HERE / "arms.tsv")
    return collect.tidy(df), missing


def _grid_summaries(profile, *, max_B_profile=None, flat_profile=None):
    """One summary per (level, beta) on start 0, min_T from `profile[beta]`."""
    out = []
    for level in LEVELS:
        for b in LADDER:
            out.append(_summary(
                level, b, 0,
                min_T=profile[b], max_T=1.0,
                max_B=(max_B_profile or {}).get(b, 0.3),
                flat=(flat_profile or {}).get(b, 0),
                score=2.0 - LADDER.index(b) * 0.1,
            ))
    return out


def test_plateau_picks_the_smallest_beta_on_the_shelf():
    """min_T rises to beta=4 then flattens -> beta*=4, not 6, 10 or hard."""
    profile = {"1": 0.40, "2": 0.60, "4": 0.80, "6": 0.81, "10": 0.80,
               "20": 0.79, "hard": 0.78}
    with tempfile.TemporaryDirectory() as td:
        t, _ = _tidy(Path(td), _grid_summaries(profile))
        res = collect.plateau(t)
    assert res["beta_star"] == "4", res
    for level in LEVELS:
        assert res["per_level"][level]["beta_star"] == "4", res["per_level"][level]


def test_plateau_picks_beta1_when_nothing_moves():
    """The mutation: a flat ladder must pick the CHEAPEST beta, not the same
    answer as the rising ladder."""
    profile = {b: 0.50 for b in LADDER}
    with tempfile.TemporaryDirectory() as td:
        t, _ = _tidy(Path(td), _grid_summaries(profile))
        res = collect.plateau(t)
    assert res["beta_star"] == "1", res


def test_plateau_does_not_stop_at_a_local_dip():
    """Condition 2 of PLAN 4.1: a later arm that beats b by more than tau
    disqualifies b."""
    profile = {"1": 0.95, "2": 0.30, "4": 0.30, "6": 0.30, "10": 0.30,
               "20": 0.30, "hard": 1.00}
    with tempfile.TemporaryDirectory() as td:
        t, _ = _tidy(Path(td), _grid_summaries(profile))
        res = collect.plateau(t)
    # beta=1 is 0.95 while hard is 1.00; tau = 0.05, so 1.00 > 0.95 + 0.05 is
    # False -> beta=1 is still admissible. Shift hard up and it must not be.
    assert res["beta_star"] == "1", res
    profile["hard"] = 1.30
    with tempfile.TemporaryDirectory() as td:
        t, _ = _tidy(Path(td), _grid_summaries(profile))
        res2 = collect.plateau(t)
    assert res2["beta_star"] == "hard", res2


def test_plateau_takes_the_hardest_level():
    """beta* is the max over levels: an easy level that plateaus early must not
    lower the recommendation."""
    per_level = {
        "easy": {"1": 0.80, "2": 0.80, "4": 0.80, "6": 0.80, "10": 0.80,
                 "20": 0.80, "hard": 0.80},
        "moderate": {"1": 0.40, "2": 0.60, "4": 0.80, "6": 0.81, "10": 0.80,
                     "20": 0.79, "hard": 0.78},
        "hard": {"1": 0.10, "2": 0.20, "4": 0.40, "6": 0.60, "10": 0.80,
                 "20": 0.81, "hard": 0.80},
    }
    summaries = []
    for level in LEVELS:
        for b in LADDER:
            summaries.append(_summary(level, b, 0, min_T=per_level[level][b],
                                      max_T=1.0))
    with tempfile.TemporaryDirectory() as td:
        t, _ = _tidy(Path(td), summaries)
        res = collect.plateau(t)
    assert res["per_level"]["easy"]["beta_star"] == "1"
    assert res["per_level"]["hard"]["beta_star"] == "10"
    assert res["beta_star"] == "10", res


def test_mechanism_gate_needs_the_weak_target_to_rise():
    """G1 is on the weak target's own T. An aggregate that moves while the weak
    target does not must NOT admit the rescue claim."""
    # Case A: weak target rises 0.10 -> 0.30, balance rises. Admitted.
    rise = [
        _summary("hard", "1", 0, min_T=0.10, max_T=1.0,
                 per_target={"notochord": 1.0, "heart": 0.10}),
        _summary("hard", "6", 0, min_T=0.30, max_T=1.0,
                 per_target={"notochord": 1.0, "heart": 0.30}),
    ]
    with tempfile.TemporaryDirectory() as td:
        t, _ = _tidy(Path(td), rise)
        g = collect.mechanism_gate(t)
    assert g["G1"] and g["G2"] and g["admitted"], g
    assert g["weak_target_at_beta1"] == "heart", g

    # Case B (the mutation): the STRONG target rises, the weak one does not.
    # min_T unchanged, so the soft-min score would still move.
    no_rescue = [
        _summary("hard", "1", 0, min_T=0.10, max_T=1.0,
                 per_target={"notochord": 1.0, "heart": 0.10}),
        _summary("hard", "6", 0, min_T=0.11, max_T=2.0,
                 per_target={"notochord": 2.0, "heart": 0.11}),
    ]
    with tempfile.TemporaryDirectory() as td:
        t, _ = _tidy(Path(td), no_rescue)
        g2 = collect.mechanism_gate(t)
    assert not g2["G1"], g2          # rise 0.01 < 0.05
    assert not g2["G2"], g2          # balance fell
    assert not g2["admitted"], g2


def test_cost_gate_and_its_mutation():
    flat_B = {b: 0.30 for b in LADDER}
    rising_B = {"1": 0.20, "2": 0.22, "4": 0.30, "6": 0.35, "10": 0.50,
                "20": 0.55, "hard": 0.60}
    profile = {b: 0.5 for b in LADDER}
    with tempfile.TemporaryDirectory() as td:
        t, _ = _tidy(Path(td), _grid_summaries(profile, max_B_profile=rising_B))
        assert collect.cost_gate(t)["admitted"]
    with tempfile.TemporaryDirectory() as td:
        t, _ = _tidy(Path(td), _grid_summaries(profile, max_B_profile=flat_B))
        assert not collect.cost_gate(t)["admitted"]


def test_stall_gate_and_its_mutation():
    profile = {b: 0.5 for b in LADDER}
    stalling = {b: 0 for b in LADDER}
    stalling["hard"] = 7
    with tempfile.TemporaryDirectory() as td:
        t, _ = _tidy(Path(td), _grid_summaries(profile, flat_profile=stalling))
        assert collect.stall_gate(t)["admitted"]
    with tempfile.TemporaryDirectory() as td:
        t, _ = _tidy(Path(td), _grid_summaries(profile, flat_profile={}))
        assert not collect.stall_gate(t)["admitted"]


def test_inconclusiveness_flips_on_the_across_start_spread():
    """A beta range smaller than 2x the across-start SD is unresolvable."""
    # Large beta effect (range 0.7), small across-start SD (~0.01) -> resolvable.
    big = {"1": 0.10, "2": 0.25, "4": 0.45, "6": 0.60, "10": 0.75, "20": 0.80,
           "hard": 0.80}
    reps = []
    for b in collect.REPLICATION_BETAS:
        for s, jitter in ((1, 0.01), (2, -0.01)):
            reps.append(_summary("hard", b, s, min_T=big[b] + jitter, max_T=1.0))
    with tempfile.TemporaryDirectory() as td:
        t, _ = _tidy(Path(td), _grid_summaries(big) + reps)
        p = collect.plateau(t)
        inc = collect.inconclusiveness(t, p)
    assert inc["resolvable"] is True, inc

    # The mutation: tiny beta effect (range 0.02), large across-start SD (0.14).
    small = {b: 0.50 + 0.02 * (collect.BETA_LADDER.index(b) == 6) for b in LADDER}
    reps2 = []
    for b in collect.REPLICATION_BETAS:
        for s, jitter in ((1, 0.20), (2, -0.20)):
            reps2.append(_summary("hard", b, s, min_T=0.50 + jitter, max_T=1.0))
    with tempfile.TemporaryDirectory() as td:
        t, _ = _tidy(Path(td), _grid_summaries(small) + reps2)
        p = collect.plateau(t)
        inc2 = collect.inconclusiveness(t, p)
    assert inc2["resolvable"] is False, inc2
    assert inc2["n_starts_for_80pct_power"] > 2, inc2


def test_missing_arms_are_reported_not_skipped():
    profile = {b: 0.5 for b in LADDER}
    partial = _grid_summaries(profile)[:5]
    with tempfile.TemporaryDirectory() as td:
        t, missing = _tidy(Path(td), partial)
    assert len(t) == 5
    assert len(missing) == 31 - 5, len(missing)
    assert all("no summary.json" in m["reason"] for m in missing)


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    failed = 0
    for fn in fns:
        try:
            fn()
            print(f"PASS {fn.__name__}")
        except AssertionError as e:
            failed += 1
            print(f"FAIL {fn.__name__}: {e}")
    print(f"\n{len(fns) - failed}/{len(fns)} passed")
    raise SystemExit(1 if failed else 0)
