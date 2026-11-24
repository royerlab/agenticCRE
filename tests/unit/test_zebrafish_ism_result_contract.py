"""The zebrafish Decima ISM result contract must describe what it optimized.

Ported from `c8e832b5` and `7c8965cd` on `origin/cre-designbench` (issue #531).
The damage those commits recorded, re-read from the run4-triage digests:

  * armA_L6 idx=89 hand-parsed the trajectory CSV, found no column matching the
    objective it was told about ("log_gap"), fell back to `sort -t, -k2 -g`
    (field 2 is `position`), and mis-scored 4 of 6 seeds -- msc read 0.345
    where the objective column held 0.990.
  * armA_P4 idx=90 read the first data row as "seed forward inference" under
    its own printed label `--- round0 (forward inference of seed) ---`. That
    row is round 1, already a one-base mutant, so seed-to-design improvement
    was measured from an optimised baseline.
  * armA_S5 idx=62 called max_iterations=0 and got
    `{"error": "local variable 'best_mutation' referenced before assignment"}`.

Nine of the ten affected runs reached the optimizer through
decima_optimize_seeds plus decima_optimize_seeds_wait, and in four of those the
wait payload never arrived (MCP idle-timeout abort at 1800 s), so the agent read
the trajectory CSV from disk. The CSV is the path that ran, which is why the
CSV-shaped checks below are the load-bearing ones.

No GPU and no gReLU checkpoint: the model load, the genomic window, the
predictor and grelu's `mutate` are all stubbed.
"""

import importlib.util
import math
import sys
import types
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("torch")

from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

TSS_OFFSET = 8
SEED = "ACGT"
DECLINING_SEED = "GGGG"
EPS = 0.1

_REPO = Path(__file__).resolve().parents[2]
_BENCH = _REPO / "analysis" / "mhb-optimizer-benchmark"


def _load_analysis_script(*parts, name):
    """Load a benchmark script the same way its own unit test does."""
    path = _BENCH.joinpath(*parts)
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(autouse=True)
def _stub_grelu_mutate(monkeypatch):
    """`optimize_sequence` does `from grelu.sequence.mutate import mutate` at
    call time. Inject a pure-Python stub so the test needs neither gReLU nor a
    GPU, and so the mutation applied is exactly the one the record claims."""

    def _mutate(seq, allele, pos):
        return seq[:pos] + allele + seq[pos + len(allele):]

    mod_mutate = types.ModuleType("grelu.sequence.mutate")
    mod_mutate.mutate = _mutate
    mod_sequence = types.ModuleType("grelu.sequence")
    mod_sequence.mutate = mod_mutate
    mod_grelu = types.ModuleType("grelu")
    mod_grelu.sequence = mod_sequence
    for name, mod in (
        ("grelu", mod_grelu),
        ("grelu.sequence", mod_sequence),
        ("grelu.sequence.mutate", mod_mutate),
    ):
        monkeypatch.setitem(sys.modules, name, mod)


def _task_df():
    """3 heads: one target, one off-target at the target stage, one off-target
    at a later stage."""
    return pd.DataFrame(
        [
            {"zebrafish_anatomy_ontology_class_fine": "notochord", "timepoint": "16hpf"},
            {"zebrafish_anatomy_ontology_class_fine": "somite", "timepoint": "16hpf"},
            {"zebrafish_anatomy_ontology_class_fine": "somite", "timepoint": "24hpf"},
        ]
    )


def _multitarget_task_df():
    """Two targets and one off-target, all at the same stage."""
    return pd.DataFrame(
        [
            {"zebrafish_anatomy_ontology_class_fine": "notochord", "timepoint": "16hpf"},
            {"zebrafish_anatomy_ontology_class_fine": "somite", "timepoint": "16hpf"},
            {"zebrafish_anatomy_ontology_class_fine": "periderm", "timepoint": "16hpf"},
        ]
    )


def _predict(element_sequence=None, cargo_seq="", **kwargs):
    """Target activity rises with G content; the other heads stay flat at 1.0.

    Deterministic, so every expected number below is computable by hand."""
    if element_sequence is None:
        element_sequence = kwargs.pop("sequence", "")
    target = 1.0 + float(str(element_sequence).count("G"))
    return np.array([target, 1.0, 1.0], dtype=float)


def _designer(monkeypatch, seed=SEED, task_df=None):
    d = ZebrafishDecimaTools.__new__(ZebrafishDecimaTools)
    d.tss_offset = TSS_OFFSET
    d.window_size = 2 * TSS_OFFSET + len(seed)
    d.minimal_promoter_seq = ""
    d.task_df = _task_df() if task_df is None else task_df
    d.model = object()
    d.full_sequence = "N" * (2 * TSS_OFFSET + len(seed))
    monkeypatch.setattr(d, "_load_model", lambda: None)
    monkeypatch.setattr(d, "predict_activity", _predict)
    return d


def _run(monkeypatch, seed=SEED, task_df=None, **kwargs):
    """Drive the library optimizer directly."""
    d = _designer(monkeypatch, seed=seed, task_df=task_df)
    opts = dict(
        start_sequence=seed,
        target_celltype="notochord",
        timepoint="16hpf",
        objective_mode="log_gap",
        max_iterations=2,
        verbose=False,
    )
    opts.update(kwargs)
    return d, d.optimize_sequence(**opts)


def _seed_target(seed=SEED):
    return 1.0 + float(seed.count("G"))


def _seed_log_gap(seed=SEED):
    return float(np.log(_seed_target(seed) + EPS) - np.log(1.0 + EPS))


def _bend(x):
    """The cascade's bending function, with the default bending_factor 1.0."""
    return x - 1.0 * (math.exp(-x) - 1.0)


# ---------------------------------------------------------------------------
# 1. Every trajectory row must name the objective it holds.
# ---------------------------------------------------------------------------

def test_trajectory_row_names_the_objective_it_carries(monkeypatch, tmp_path):
    csv_path = tmp_path / "ism.csv"
    _, res = _run(monkeypatch, output_csv=str(csv_path))
    hist = res["history"]

    assert "objective_mode" in hist.columns
    assert set(hist["objective_mode"]) == {"log_gap"}

    # A column named after the objective, so a consumer told "the objective is
    # log_gap" does not fall back to a positional guess (armA_L6 idx=89).
    assert "log_gap" in hist.columns
    np.testing.assert_allclose(
        hist["log_gap"].to_numpy(dtype=float),
        hist["specificity"].to_numpy(dtype=float),
    )

    on_disk = pd.read_csv(csv_path)
    assert "objective_mode" in on_disk.columns
    assert "log_gap" in on_disk.columns


def test_objective_column_is_named_for_the_mode_actually_used(monkeypatch):
    """`specificity` is a fixed legacy name; the objective column tracks the
    mode."""
    _, res = _run(monkeypatch, objective_mode="simple")
    hist = res["history"]
    assert set(hist["objective_mode"]) == {"simple"}
    assert "simple" in hist.columns
    assert "log_gap" not in hist.columns
    assert res["objective_mode"] == "simple"


def test_the_requested_mode_string_is_kept_beside_the_one_that_ran(monkeypatch):
    """The label names the formula that RAN. `objective_mode_requested` keeps
    the caller's string, which is the join key when the two differ: a caller
    asking for the alias `hybrid_ratio` is scored, and labelled, as
    `hybrid_weighted_ratio`.
    """
    _, res = _run(monkeypatch, objective_mode="simple")
    assert res["objective_mode"] == "simple"
    assert res["objective_mode_requested"] == "simple"


def test_a_multitarget_row_does_not_claim_a_bare_gap(monkeypatch):
    """The multi-target score is a soft-min over per-target gaps, so a column
    named `log_gap` would be a new mislabel. The column says softmin."""
    _, res = _run(
        monkeypatch,
        target_celltype=["notochord", "somite"],
        task_df=_multitarget_task_df(),
        max_iterations=1,
    )
    hist = res["history"]
    assert res["multitarget"] is True
    assert set(hist["objective_mode"]) == {"log_gap"}
    assert "softmin_log_gap" in hist.columns
    assert "log_gap" not in hist.columns


def test_selecting_on_the_objective_column_beats_the_positional_fallback(monkeypatch):
    """The armA_L6 failure, reproduced as an assertion: field 2 is `position`,
    not the score, so a positional sort picks the wrong row."""
    _, res = _run(monkeypatch, max_iterations=3)
    hist = res["history"]

    by_objective = hist.loc[hist["log_gap"].idxmax()]
    by_field_two = hist.loc[hist[hist.columns[1]].idxmax()]

    assert hist.columns[1] == "position"
    assert by_objective["log_gap"] >= by_field_two["log_gap"]
    assert by_objective["round"] == hist["round"].max()


# ---------------------------------------------------------------------------
# 2. Round 0 must be the unmutated seed, scored by the cascade.
# ---------------------------------------------------------------------------

def test_row_zero_is_the_unmutated_seed_not_a_one_base_mutant(monkeypatch, tmp_path):
    csv_path = tmp_path / "ism.csv"
    _, res = _run(monkeypatch, output_csv=str(csv_path))
    hist = res["history"]
    first = hist.iloc[0]

    assert int(first["round"]) == 0
    assert first["sequence"] == SEED
    assert int(first["position"]) == -1
    assert first["base"] == ""

    # The seed's own forward inference, not round 1's.
    assert float(first["target_mean"]) == pytest.approx(_seed_target())
    assert float(first["background_mean"]) == pytest.approx(1.0)
    assert float(first["specificity"]) == pytest.approx(_seed_log_gap())

    assert res["start_score"] == pytest.approx(_seed_log_gap())
    assert res["start_target_mean"] == pytest.approx(_seed_target())
    assert res["start_background_mean"] == pytest.approx(1.0)

    on_disk = pd.read_csv(csv_path, keep_default_na=False)
    assert int(on_disk.iloc[0]["round"]) == 0
    assert on_disk.iloc[0]["sequence"] == SEED


def test_round_zero_does_not_inflate_num_iterations(monkeypatch):
    """decima_optimize derives convergence from num_iterations < max_iterations,
    so the seed row must not be counted as an optimization round."""
    _, res = _run(monkeypatch, max_iterations=2)
    assert res["num_iterations"] == 2
    assert res["history"]["round"].tolist() == [0, 1, 2]


def test_round_zero_is_not_eligible_to_be_the_trajectory_peak(monkeypatch):
    """`best_sequence` is the best MUTATED sequence. On a declining trajectory
    the seed holds the maximum, and returning it would report the input as the
    design."""
    _, res = _run(monkeypatch, seed=DECLINING_SEED, max_iterations=1)
    hist = res["history"]
    seed_score = float(hist.iloc[0]["specificity"])
    round1_score = float(hist.iloc[1]["specificity"])
    assert round1_score < seed_score, "fixture must decline"

    assert res["best_round"] == 1
    assert res["best_score"] == pytest.approx(round1_score)
    assert res["best_sequence"] != DECLINING_SEED


def test_round_one_is_measurably_better_than_the_seed(monkeypatch):
    """Guards the reason round 0 matters: improvement measured from round 1
    understates the real seed-to-design delta."""
    _, res = _run(monkeypatch, max_iterations=1)
    hist = res["history"]
    seed_score = float(hist.iloc[0]["specificity"])
    round1_score = float(hist.iloc[1]["specificity"])
    assert round1_score > seed_score
    assert res["best_score"] - res["start_score"] == pytest.approx(
        round1_score - seed_score
    )


def test_round_zero_is_scored_by_the_cascade_for_a_non_log_gap_mode(monkeypatch):
    """bent_mean_gap is one of the modes a separate round-0 formula would have
    had to reproduce. The expected value is the cascade's own formula,
    score = alpha*g(T) - g(B) with g(x) = x - factor*(exp(-x)-1), computed by
    hand here, so a second divergent definition of the same objective name
    would fail rather than agree with itself."""
    _, res = _run(monkeypatch, objective_mode="bent_mean_gap", max_iterations=1)
    hist = res["history"]
    first = hist.iloc[0]

    expected = _bend(_seed_target()) - _bend(1.0)
    assert float(first["specificity"]) == pytest.approx(expected, abs=1e-12)
    assert math.isfinite(float(first["specificity"]))
    assert res["start_score"] == pytest.approx(expected, abs=1e-12)
    assert set(hist["objective_mode"]) == {"bent_mean_gap"}
    assert "bent_mean_gap" in hist.columns
    # Not the linear gap and not log_gap: proves the round-0 row went through
    # the requested objective, not a stand-in.
    assert float(first["specificity"]) != pytest.approx(_seed_target() - 1.0)


def test_round_zero_is_clamped_exactly_as_a_candidate_is(monkeypatch):
    """The clamp lives inside the shared scorer, so the seed and the in-loop
    rounds see the same predictions."""
    _, res = _run(
        monkeypatch, seed="GGGG", objective_mode="simple", max_iterations=1,
        pred_clip_max=1.5,
    )
    first = res["history"].iloc[0]
    assert float(first["target_mean"]) == pytest.approx(1.5)
    assert float(first["specificity"]) == pytest.approx(0.5)


def test_round_zero_survives_the_ism_viewer_reader(monkeypatch, tmp_path):
    """An unscored round-0 row would be dropped by the bare
    `except (ValueError, KeyError): continue` in ism_viewer, with nothing
    logged, so round 0 is scored for every mode and never written NaN."""
    from agenticcre.cli.ism_viewer import ISMViewer

    csv_path = tmp_path / "bent.csv"
    _, res = _run(
        monkeypatch, objective_mode="bent_mean_gap", max_iterations=2,
        output_csv=str(csv_path),
    )

    viewer = ISMViewer(csv_path=str(csv_path))
    rounds = viewer.poll_once()

    assert [r.round_num for r in rounds] == [0, 1, 2]
    assert math.isfinite(rounds[0].specificity)
    assert rounds[0].specificity == pytest.approx(res["start_score"], abs=1e-12)
    assert rounds[0].sequence == SEED
    # ism_viewer marks the run done on any Convergence_Status other than
    # 'continuing', so the seed row must not look converged.
    assert rounds[0].convergence_status == "continuing"


def test_start_score_comparability_is_declared(monkeypatch):
    """two_phase changes objective at phase_switch_round, so a start scored in
    phase 1 and a best scored in phase 2 are two formulas. The shared scorer
    makes them one code path, which must not be read as one formula.

    Tested on the pure predicate rather than end-to-end: two_phase,
    hybrid_weighted_ratio and similarity_weighted all load
    data/similarities/celltype_similarity_cosine.csv at setup, and that file is
    not in the repo, so no unit test can run those three modes.
    """
    from agenticcre.tools.zebrafish_decima_tools import _start_score_is_comparable

    # Every round stayed in phase 1: start and best are both the simple gap.
    assert _start_score_is_comparable("two_phase", False, 50, 50) is True
    # One round crossed the switch: the last round scored a ratio.
    assert _start_score_is_comparable("two_phase", False, 51, 50) is False
    # Every other mode keeps one formula for the whole run.
    assert _start_score_is_comparable("bent_mean_gap", False, 100, 50) is True
    assert _start_score_is_comparable("log_gap", False, 0, 50) is True

    _, res = _run(monkeypatch, max_iterations=1)
    assert res["start_score_comparable"] is True
    assert res["start_score_objective"] == "log_gap"


# ---------------------------------------------------------------------------
# 3. max_iterations=0 must return the seed, not UnboundLocalError.
# ---------------------------------------------------------------------------

def test_zero_iterations_returns_the_seed_instead_of_unboundlocalerror(monkeypatch):
    """armA_S5 idx=62 ran with verbose=True, so the first unbound read is
    best_mutation at the post-loop "Final score" print, NOT current_element in
    the result dict. A verbose=False test alone cannot go red on that
    symptom."""
    _, res = _run(monkeypatch, max_iterations=0, verbose=True)
    assert res["num_iterations"] == 0
    assert res["best_sequence"] == SEED
    assert res["best_score"] == pytest.approx(_seed_log_gap())
    assert res["history"]["round"].tolist() == [0]


def test_zero_iterations_is_also_safe_with_verbose_off(monkeypatch):
    """The same call with verbose=False raises on current_element instead."""
    _, res = _run(monkeypatch, max_iterations=0, verbose=False)
    assert res["num_iterations"] == 0
    assert res["best_sequence"] == SEED


# ---------------------------------------------------------------------------
# 4. Every consumer of the trajectory, not half of them.
#
# A producer contract is one contract. These five scripts read the same
# trajectory.csv and take an idxmax or a row count over it.
# ---------------------------------------------------------------------------

def test_harmonizer_counts_mutation_rounds_and_never_reports_the_seed(
    monkeypatch, tmp_path
):
    """On a REAL CSV written by the patched producer.

    The seed GGGG makes every mutation worse, so round 0 holds the maximum and
    an unguarded idxmax over log_gap reports the seed as the method's final
    score. n_steps would also gain a step for the ISM arm alone while SA,
    stochastic HC and AdaLead keep starting at round 1.
    """
    hz = _load_analysis_script("harmonize.py", name="harmonize_d12")
    csv_path = tmp_path / "trajectory.csv"
    _, res = _run(
        monkeypatch, seed=DECLINING_SEED, max_iterations=1,
        output_csv=str(csv_path),
    )

    raw = pd.read_csv(csv_path)
    # The producer contract this consumer has to survive.
    assert int(raw["round"].min()) == 0
    seed_score = float(raw.loc[raw["round"] == 0, "specificity"].iloc[0])
    round1_score = float(raw.loc[raw["round"] == 1, "specificity"].iloc[0])
    assert round1_score < seed_score, "fixture must decline"

    tidy = hz.tidy_trajectory(raw, "ISM", "ism")
    assert len(tidy) == res["num_iterations"] == 1
    assert 0 not in set(tidy["step"].tolist())

    final = hz.final_row(tidy)
    assert final["n_steps"] == res["num_iterations"]
    assert final["final_log_gap"] == pytest.approx(round1_score)
    assert final["final_log_gap"] != pytest.approx(seed_score)


def test_harmonizer_leaves_a_round_one_producer_untouched():
    """SA, stochastic HC and AdaLead still start at round 1: the seed filter
    must be a no-op for them, not an off-by-one in the other direction."""
    hz = _load_analysis_script("harmonize.py", name="harmonize_d12_b")
    raw = pd.DataFrame({
        "round": [1, 2], "specificity": [0.1, 0.3],
        "target_mean": [0.2, 0.25], "background_mean": [0.1, 0.05],
        "time_elapsed": [10.0, 20.0], "sequence": ["A", "C"],
    })
    tidy = hz.tidy_trajectory(raw, "SA", "sa")
    assert tidy["step"].tolist() == [1, 2]
    assert hz.final_row(tidy)["n_steps"] == 2


def test_harmonizer_keeps_step_zero_for_a_producer_that_owns_it():
    """FastSeqProp's own step column legitimately starts at 0 and that row is
    not a seed row, so the filter is keyed on the column name, not the value."""
    hz = _load_analysis_script("harmonize.py", name="harmonize_d12_c")
    raw = pd.DataFrame({
        "step": [0, 10], "hard_score": [0.0, 0.5],
        "target_mean": [0.1, 0.4], "background_mean": [0.1, 0.05],
        "time_elapsed": [5.0, 60.0],
    })
    tidy = hz.tidy_trajectory(raw, "FastSeqProp-STE", "fsp")
    assert tidy["step"].tolist() == [0, 10]


def test_collect_scores_counts_mutation_rounds_and_never_picks_the_seed(
    monkeypatch, tmp_path
):
    cs = _load_analysis_script("collect_scores.py", name="collect_scores_d12")
    run_dir = tmp_path / "run_a"
    run_dir.mkdir()
    _, res = _run(
        monkeypatch, seed=DECLINING_SEED, max_iterations=1,
        output_csv=str(run_dir / "trajectory.csv"),
    )

    raw = pd.read_csv(run_dir / "trajectory.csv")
    seed_score = float(raw.loc[raw["round"] == 0, "specificity"].iloc[0])
    round1_score = float(raw.loc[raw["round"] == 1, "specificity"].iloc[0])
    assert int(raw["round"].min()) == 0
    assert round1_score < seed_score

    best = cs.best_from_dir(run_dir, "specificity")
    assert best["n_rows"] == res["num_iterations"] == 1
    assert best["score"] == pytest.approx(round1_score)


def test_collect_budget_never_picks_the_seed_row(monkeypatch, tmp_path):
    """DECLINING_SEED puts the maximum on round 0, so an unguarded best_row
    returns the seed's score as the budget rung's log_gap."""
    cb = _load_analysis_script("budget_sweep", "collect_budget.py",
                               name="collect_budget_d12")
    csv_path = tmp_path / "trajectory.csv"
    _run(monkeypatch, seed=DECLINING_SEED, max_iterations=1,
         output_csv=str(csv_path))

    raw = pd.read_csv(csv_path)
    seed_score = float(raw.loc[raw["round"] == 0, "specificity"].iloc[0])
    round1_score = float(raw.loc[raw["round"] == 1, "specificity"].iloc[0])
    assert int(raw["round"].min()) == 0
    assert round1_score < seed_score, "fixture must decline"

    lg, _t, _b = cb.best_row(csv_path)
    assert lg == pytest.approx(round1_score)
    assert lg != pytest.approx(seed_score)


def test_collect_budget_leaves_a_round_one_producer_untouched(tmp_path):
    """SA / stochastic HC / AdaLead start at round 1: the guard is a no-op."""
    cb = _load_analysis_script("budget_sweep", "collect_budget.py",
                               name="collect_budget_d12_b")
    csv_path = tmp_path / "trajectory.csv"
    pd.DataFrame({
        "round": [1, 2], "specificity": [0.1, 0.3],
        "target_mean": [0.2, 0.25], "background_mean": [0.1, 0.05],
    }).to_csv(csv_path, index=False)
    assert cb.best_row(csv_path)[0] == pytest.approx(0.3)


def test_rescue_source_data_never_picks_the_seed_row(monkeypatch, tmp_path):
    """n_rows must count mutation rounds, and best_at_row must stay the
    1-indexed step number rather than gain one from the prepended seed row.
    wall_total_s still spans the whole file."""
    rs = _load_analysis_script("rescue_source_data.py", name="rescue_d12")
    csv_path = tmp_path / "trajectory.csv"
    _, res = _run(monkeypatch, seed=DECLINING_SEED, max_iterations=1,
                  output_csv=str(csv_path))

    raw = pd.read_csv(csv_path)
    seed_score = float(raw.loc[raw["round"] == 0, "specificity"].iloc[0])
    round1_score = float(raw.loc[raw["round"] == 1, "specificity"].iloc[0])
    assert round1_score < seed_score, "fixture must decline"

    out = rs._best_row(csv_path, "specificity")
    assert out["log_gap"] == pytest.approx(round1_score)
    assert out["n_rows"] == res["num_iterations"] == 1
    assert out["best_at_row"] == 1
    assert out["wall_total_s"] == pytest.approx(float(raw["time_elapsed"].max()))


def test_rescue_source_data_keeps_a_step_column_producer_intact(tmp_path):
    """FastSeqProp writes `step`, not `round`, and its step 0 is a real step."""
    rs = _load_analysis_script("rescue_source_data.py", name="rescue_d12_b")
    csv_path = tmp_path / "trajectory.csv"
    pd.DataFrame({
        "step": [0, 10], "hard_score": [0.9, 0.5],
        "target_mean": [0.4, 0.2], "background_mean": [0.1, 0.1],
        "time_elapsed": [5.0, 60.0],
    }).to_csv(csv_path, index=False)
    out = rs._best_row(csv_path, "hard_score")
    assert out["log_gap"] == pytest.approx(0.9)
    assert out["n_rows"] == 2
    assert out["best_at_row"] == 1


def test_time_to_best_is_not_the_seed_row_timestamp(monkeypatch, tmp_path):
    """The fifth consumer, which `7c8965cd` did not reach.

    derive_si3_specificity._time_to_best takes the max over the score column
    and reports the first row that reaches it. The seed row carries
    time_elapsed 0.0, so on a declining trajectory the SI-3 table would report
    a time-to-best of zero seconds for the ISM arm.
    """
    ds = _load_analysis_script("derive_si3_specificity.py", name="derive_si3_d12")
    csv_path = tmp_path / "trajectory.csv"
    _run(monkeypatch, seed=DECLINING_SEED, max_iterations=1,
         output_csv=str(csv_path))

    raw = pd.read_csv(csv_path)
    assert float(raw.loc[raw["round"] == 0, "time_elapsed"].iloc[0]) == 0.0
    assert (
        float(raw.loc[raw["round"] == 1, "specificity"].iloc[0])
        < float(raw.loc[raw["round"] == 0, "specificity"].iloc[0])
    ), "fixture must decline"

    assert ds._time_to_best(csv_path, "specificity") == pytest.approx(
        float(raw.loc[raw["round"] == 1, "time_elapsed"].iloc[0])
    )


def test_time_to_best_leaves_a_round_one_producer_untouched(tmp_path):
    ds = _load_analysis_script("derive_si3_specificity.py",
                               name="derive_si3_d12_b")
    csv_path = tmp_path / "trajectory.csv"
    pd.DataFrame({
        "round": [1, 2], "specificity": [0.1, 0.3],
        "time_elapsed": [10.0, 20.0],
    }).to_csv(csv_path, index=False)
    assert ds._time_to_best(csv_path, "specificity") == pytest.approx(20.0)


def _load_run_ism_script(filename, name):
    path = _REPO / "scripts" / "run-ISM" / filename
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_fastseqprop_comparison_does_not_rank_the_seed_as_ism_best(
    monkeypatch, tmp_path
):
    """The sixth consumer. plot_summary_bars takes an idxmax over the
    normalized `score` column, so the seed row would be reported as the ISM
    arm's best on a declining trajectory."""
    pytest.importorskip("matplotlib")
    pf = _load_run_ism_script("plot_fastseqprop_vs_ism.py", "plot_fsp_vs_ism_d12")
    csv_path = tmp_path / "trajectory.csv"
    _run(monkeypatch, seed=DECLINING_SEED, max_iterations=1,
         output_csv=str(csv_path))

    raw = pd.read_csv(csv_path)
    seed_score = float(raw.loc[raw["round"] == 0, "specificity"].iloc[0])
    round1_score = float(raw.loc[raw["round"] == 1, "specificity"].iloc[0])
    assert round1_score < seed_score, "fixture must decline"

    norm = pf.normalize_ism(raw)
    assert norm["iteration"].tolist() == [1]
    best = norm.loc[norm["score"].idxmax()]
    assert float(best["score"]) == pytest.approx(round1_score)


def test_fastseqprop_comparison_keeps_its_own_step_zero(tmp_path):
    """normalize_fsp reads `step`, and FastSeqProp's step 0 is a real step."""
    pytest.importorskip("matplotlib")
    pf = _load_run_ism_script("plot_fastseqprop_vs_ism.py", "plot_fsp_vs_ism_d12_b")
    raw = pd.DataFrame({
        "step": [0, 10], "hard_score": [0.9, 0.5],
        "target_mean": [0.4, 0.2], "background_mean": [0.1, 0.1],
        "time_elapsed": [5.0, 60.0],
    })
    assert pf.normalize_fsp(raw)["iteration"].tolist() == [0, 10]
