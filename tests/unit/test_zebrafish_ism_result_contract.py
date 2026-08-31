"""D12: the zebrafish Decima ISM result contract must describe what it optimized.

Run3 damage these tests pin down, all re-read from the run4-triage digests:

  * armA_L6 idx=89 hand-parsed the trajectory CSV, found no column matching the
    objective it was told about ("log_gap"), fell back to `sort -t, -k2 -g`
    (field 2 is `position`), and mis-scored 4 of 6 seeds -- msc read 0.345 where
    the objective column held 0.990, random seedA read 0.001 where it held 0.942.
  * armA_P4 idx=90 read the first data row as "seed forward inference" under its
    own printed label `--- round0 (forward inference of seed) ---`. That row is
    round 1, already a one-base mutant, so seed-to-design improvement was
    measured from an optimised baseline.
  * armA_S5 idx=62 called max_iterations=0 and got
    `{"error": "local variable 'best_mutation' referenced before assignment"}`.
    idx=61 records the plan that call was the fallback for: "fall back to using
    start_score (seed log_gap) as the honest forward-inference metric".
  * armA_T4's early-vs-late design principle and armA_L3's neural-branch
    objective were plans the tool had no parameter to express: the background
    panel was hardcoded to the target timepoint, and armA_L6 then reported a
    31-head same-timepoint mean as "aggregate over all non-target tasks".

Nine of the ten affected runs reached the optimizer through
decima_optimize_seeds + decima_optimize_seeds_wait, and in four of those the
wait payload never arrived (MCP idle-timeout abort at 1800 s), so the agent read
the trajectory CSV from disk. The CSV is the path that ran, which is why the
CSV-shaped checks below are the load-bearing ones and the payload checks are
additions rather than replacements.

No GPU and no gReLU checkpoint: the model load, the genomic window, the
predictor and grelu's `mutate` are all stubbed.
"""

import asyncio
import importlib.util
import json
import math
import sys
import types
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("torch")

from agenticcre.sdk.tools import decima_tools
from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

TSS_OFFSET = 8
SEED = "ACGT"
DECLINING_SEED = "GGGG"
EPS = 0.1

_REPO = Path(__file__).resolve().parents[2]


def _load_harmonize():
    """Load the benchmark harmonizer the same way its own unit test does."""
    path = _REPO / "analysis" / "mhb-optimizer-benchmark" / "harmonize.py"
    spec = importlib.util.spec_from_file_location("harmonize_d12", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _load_collect_scores():
    path = _REPO / "analysis" / "mhb-optimizer-benchmark" / "collect_scores.py"
    spec = importlib.util.spec_from_file_location("collect_scores_d12", path)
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
    """3 heads: one target, one off-target at the target timepoint, one
    off-target at a later timepoint. The third head is what makes the
    difference between "the target timepoint" and "all non-target tasks"
    measurable."""
    return pd.DataFrame(
        [
            {"zebrafish_anatomy_ontology_class_fine": "notochord", "timepoint": "16hpf"},
            {"zebrafish_anatomy_ontology_class_fine": "somite", "timepoint": "16hpf"},
            {"zebrafish_anatomy_ontology_class_fine": "somite", "timepoint": "24hpf"},
        ]
    )


def _predict(element_sequence=None, cargo_seq="", **kwargs):
    """Target activity rises with G content; both off-targets stay flat at 1.0.

    Deterministic, so every expected number below is computable by hand.
    Accepts the positional call decima_optimize makes at decima_tools.py:836
    and the keyword call the ISM loop makes."""
    if element_sequence is None:
        element_sequence = kwargs.pop("sequence", "")
    target = 1.0 + float(str(element_sequence).count("G"))
    return np.array([target, 1.0, 1.0], dtype=float)


def _designer(monkeypatch, seed=SEED):
    d = ZebrafishDecimaTools.__new__(ZebrafishDecimaTools)
    d.tss_offset = TSS_OFFSET
    d.window_size = 2 * TSS_OFFSET + len(seed)
    d.minimal_promoter_seq = ""
    d.task_df = _task_df()
    d.model = object()
    d.full_sequence = "N" * (2 * TSS_OFFSET + len(seed))
    monkeypatch.setattr(d, "_load_model", lambda: None)
    monkeypatch.setattr(d, "predict_activity", _predict)
    return d


def _run(monkeypatch, seed=SEED, **kwargs):
    """Drive the library optimizer directly."""
    d = _designer(monkeypatch, seed=seed)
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


def _wrapper_run(monkeypatch, **kwargs):
    """Drive decima_optimize, the MCP-facing wrapper, over the same stub.

    cargo_seq="" keeps the construct registry out of the test: an explicit
    cargo disables the realistic-scaffold branch at decima_tools.py:817.
    """
    d = _designer(monkeypatch, seed=kwargs.get("start_sequence", SEED))
    monkeypatch.setattr(decima_tools, "get_tools_instance", lambda *a, **k: d)
    opts = dict(
        target_celltype="notochord",
        start_sequence=SEED,
        timepoint="16hpf",
        cargo_seq="",
        max_iterations=1,
        objective_mode="log_gap",
        verbose=False,
    )
    opts.update(kwargs)
    return d, decima_tools.decima_optimize(**opts)


def _seed_target(seed=SEED):
    return 1.0 + float(seed.count("G"))


def _seed_log_gap(seed=SEED):
    return float(np.log(_seed_target(seed) + EPS) - np.log(1.0 + EPS))


def _bend(x):
    """The cascade's bending function, zebrafish_decima_tools.py:684."""
    return x - 1.0 * (math.exp(-x) - 1.0)


# ---------------------------------------------------------------------------
# 1. Every trajectory row must name the objective it holds.  (sub-claim 1)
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
    """'specificity' is a fixed legacy name; the objective column tracks the
    mode. 'simple' is one of the three modes the result-dict elif chain at
    :1096-1139 never labelled at all."""
    _, res = _run(monkeypatch, objective_mode="simple")
    hist = res["history"]
    assert set(hist["objective_mode"]) == {"simple"}
    assert "simple" in hist.columns
    assert "log_gap" not in hist.columns
    assert res["objective_mode"] == "simple"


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
# 2. Round 0 must be the unmutated seed, scored by the cascade. (sub-claim 2)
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
    """decima_tools derives convergence from num_iterations < max_iterations,
    so the seed row must not be counted as an optimization round."""
    _, res = _run(monkeypatch, max_iterations=2)
    assert res["num_iterations"] == 2
    assert res["history"]["round"].tolist() == [0, 1, 2]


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
    """A4. bent_mean_gap is one of the seven modes the submitted patch left as
    float('nan'). pandas writes NaN as an empty field and ism_viewer.py:263
    raises on float(''), so an unscored round-0 row is a row that disappears.

    The expected value is the cascade's own formula at :928-931,
    score = alpha*g(T) - g(B) with g(x) = x - factor*(exp(-x)-1), computed by
    hand here so a second divergent definition of the same objective name would
    fail rather than agree with itself.
    """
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


def test_round_zero_survives_the_ism_viewer_reader(monkeypatch, tmp_path):
    """Verification 2c. Unpatched there is no round-0 row; with the NaN version
    float(row['Specificity']) raises and the row is dropped at the bare
    `except (ValueError, KeyError): continue` at ism_viewer.py:318, so the count
    stays N and nothing is logged."""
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


# ---------------------------------------------------------------------------
# 3. max_iterations=0 must return the seed, not UnboundLocalError. (sub-claim 4)
# ---------------------------------------------------------------------------

def test_zero_iterations_returns_the_seed_instead_of_unboundlocalerror(monkeypatch):
    """Verification 2b, at the production symptom. armA_S5 idx=62 ran with
    verbose=True, so the first unbound read is best_mutation at the post-loop
    "Final score" print, NOT current_element in the result dict. A verbose=False
    test alone cannot go red on that symptom."""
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
# 4. The background panel must be expressible, and reported honestly.
#    (sub-claim 3 / amendment A3)
# ---------------------------------------------------------------------------

def test_background_defaults_to_the_target_timepoint_only(monkeypatch):
    """DISCLOSURE: this test passes on unpatched code too. It is the regression
    guard that the default panel stays same-timepoint, and it is NOT part of
    the red proof."""
    d = _designer(monkeypatch)
    target, background = d.filter_celltypes("notochord", "16hpf")
    assert list(target.index) == [0]
    assert list(background.index) == [1]  # NOT "all non-target tasks"


def test_background_timepoints_widens_the_panel_across_development(monkeypatch):
    d = _designer(monkeypatch)
    _, background = d.filter_celltypes(
        "notochord", "16hpf", background_timepoints=["16hpf", "24hpf"]
    )
    assert list(background.index) == [1, 2]


def test_background_celltypes_curates_the_off_target_panel(monkeypatch):
    d = _designer(monkeypatch)
    _, background = d.filter_celltypes(
        "notochord",
        "16hpf",
        background_timepoints=["16hpf", "24hpf"],
        background_celltypes=["somite"],
    )
    assert list(background.index) == [1, 2]


def test_curated_background_that_resolves_to_nothing_fails_loud(monkeypatch):
    d = _designer(monkeypatch)
    with pytest.raises(ValueError, match="background panel is empty"):
        d.filter_celltypes("notochord", "16hpf", background_celltypes=["no_such_label"])


def test_result_reports_the_background_panel_it_actually_scored(monkeypatch):
    _, res = _run(
        monkeypatch, max_iterations=1, background_timepoints=["16hpf", "24hpf"]
    )
    assert res["background_timepoints"] == ["16hpf", "24hpf"]
    assert res["background_n_tasks"] == 2

    _, res_default = _run(monkeypatch, max_iterations=1)
    assert res_default["background_timepoints"] == ["16hpf"]
    assert res_default["background_n_tasks"] == 1


def test_background_params_are_refused_by_the_temporal_objective(monkeypatch):
    """Silently ignoring them would be the same mislabel in a new place."""
    d = _designer(monkeypatch)
    with pytest.raises(ValueError, match="not read by the temporal objective"):
        d.optimize_sequence(
            start_sequence=SEED,
            target_celltype="notochord",
            temporal_pattern="increasing",
            timepoints=["16hpf", "24hpf"],
            background_timepoints=["16hpf", "24hpf"],
            max_iterations=1,
            verbose=False,
        )


# ---------------------------------------------------------------------------
# 5. The contract has to survive the MCP boundary. (amendments A1, A2, A3)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("mode", ["log_gap", "bent_mean_gap"])
def test_wrapper_start_score_is_the_optimizers_own_seed_score(
    monkeypatch, tmp_path, mode
):
    """Verification 2a. The wrapper computed its own start_score and then
    republished it next to a best_score from the library's cascade.

    Both modes are here on purpose. For log_gap, D06's parity allowlist already
    reproduces the cascade formula at the tool layer, so the two numbers agree
    and only the missing round-0 row makes this red. bent_mean_gap is off that
    allowlist: the wrapper falls back to the linear gap (1.0) while the cascade
    scores the seed at 1.2325, so this case stays red until A1 makes the library
    the authority. Reverting A1 alone must turn this test red.
    """
    _, out = _wrapper_run(
        monkeypatch, objective_mode=mode, output_csv=str(tmp_path / "w.csv")
    )

    assert out["start_score"] == pytest.approx(
        out["history"][0]["specificity"], abs=1e-9
    )
    assert out["improvement"] == pytest.approx(
        out["best_score"] - out["start_score"], abs=1e-9
    )
    # The linear gap is a different number for both modes, so neither case can
    # pass while the wrapper is still publishing T-B.
    assert out["start_score"] != pytest.approx(
        out["start_target_mean"] - out["start_background_mean"], abs=1e-6
    )
    assert out["start_score_objective"] == mode
    assert out["improvement_comparable"] is True


def test_wrapper_keeps_the_seed_means_it_used_to_publish_as_start_score(
    monkeypatch, tmp_path
):
    """A1 says keep the means, so no information is lost when start_score stops
    being the raw difference."""
    _, out = _wrapper_run(monkeypatch, output_csv=str(tmp_path / "w.csv"))
    assert out["start_target_mean"] == pytest.approx(_seed_target())
    assert out["start_background_mean"] == pytest.approx(1.0)


def test_wrapper_payload_carries_the_objective_and_the_panel(monkeypatch, tmp_path):
    """Verification 2e, wrapper half. The output dict at decima_tools.py:582-593
    is an explicit key list with no splat, so all seven contract fields were
    dropped before the agent saw them."""
    _, out = _wrapper_run(monkeypatch, output_csv=str(tmp_path / "w.csv"))
    for key in (
        "objective_mode", "start_score", "start_target_mean",
        "start_background_mean", "background_timepoints",
        "background_celltypes", "background_n_tasks",
    ):
        assert key in out, f"{key} never reaches the agent"
    assert out["objective_mode"] == "log_gap"
    assert out["background_n_tasks"] == 1
    assert out["background_timepoints"] == ["16hpf"]
    assert out["background_celltypes"] is None


def test_wrapper_widens_the_panel_when_the_agent_asks(monkeypatch, tmp_path):
    """Verification 2f. armA_T4's early-vs-late principle and armA_L3's
    neural-branch objective were plans the agent could not express; a
    library-only parameter would not have repaired either. A TypeError on
    unpatched code counts as red."""
    _, wide = _wrapper_run(
        monkeypatch,
        output_csv=str(tmp_path / "wide.csv"),
        background_timepoints=["16hpf", "24hpf"],
    )
    _, narrow = _wrapper_run(monkeypatch, output_csv=str(tmp_path / "narrow.csv"))

    assert wide["background_n_tasks"] > narrow["background_n_tasks"]
    assert wide["background_timepoints"] == ["16hpf", "24hpf"]

    _, curated = _wrapper_run(
        monkeypatch,
        output_csv=str(tmp_path / "curated.csv"),
        background_timepoints=["16hpf", "24hpf"],
        background_celltypes=["somite"],
    )
    assert curated["background_celltypes"] == ["somite"]
    assert curated["background_n_tasks"] == 2


def test_wrapper_marks_a_shared_formula_comparable_for_an_off_allowlist_mode(
    monkeypatch, tmp_path
):
    """The improvement_comparable flip.

    D06 could only reproduce three of the cascade's formulas at the tool layer,
    so every other mode reported a linear start_score and declared the
    improvement unreadable. A4 makes the library score round 0 with the SAME
    local scorer that scores the in-loop rounds, so for bent_mean_gap start and
    best are now one formula and the subtraction is readable. The authority
    moved from the tool-layer table to the library.
    """
    _, out = _wrapper_run(
        monkeypatch, objective_mode="bent_mean_gap",
        output_csv=str(tmp_path / "bent.csv"),
    )
    expected = _bend(_seed_target()) - _bend(1.0)
    assert out["start_score"] == pytest.approx(expected, abs=1e-12)
    assert out["start_score_objective"] == "bent_mean_gap"
    assert out["improvement_comparable"] is True
    assert out["improvement"] == pytest.approx(
        out["best_score"] - out["start_score"], abs=1e-9
    )


def test_two_phase_start_score_is_not_declared_comparable_across_the_switch():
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


def test_seeds_wait_forwards_the_contract_fields(monkeypatch, tmp_path):
    """Verification 2e, seeds half. 9 of the 10 affected runs came through
    decima_optimize_seeds + _seeds_wait. The wait handler splats the raw
    decima_optimize dict at optimization_server.py:344, so it inherits the
    seven fields once the wrapper forwards them -- and base_args has to carry
    the panel parameters or the seeds route still cannot express one."""
    from agenticcre.mcp import optimization_server as opt

    d = _designer(monkeypatch)
    monkeypatch.setattr(decima_tools, "get_tools_instance", lambda *a, **k: d)

    async def _exec(tool_name, args):
        assert tool_name == "decima_optimize"
        return decima_tools.decima_optimize(verbose=False, **args)

    monkeypatch.setattr(opt, "execute_with_slurm", _exec)
    for registry in (opt._pending_seed_tasks, opt._pending_seed_meta,
                     opt._completed_seed_results):
        registry.clear()

    async def _drive():
        submitted = await opt.decima_optimize_seeds_mcp.handler({
            "target_celltype": "notochord",
            "timepoint": "16hpf",
            "cargo_seq": "",
            "background_timepoints": ["16hpf", "24hpf"],
            "seeds": [{
                "max_iterations": 1,
                "start_sequence": SEED,
                "output_csv": str(tmp_path / "seed0.csv"),
            }],
        })
        run_id = json.loads(submitted["content"][0]["text"])["run_id"]
        waited = await opt.decima_optimize_seeds_wait_mcp.handler({"run_id": run_id})
        return json.loads(waited["content"][0]["text"])

    payload = asyncio.run(_drive())
    entry = payload["seeds"][0]
    assert "error" not in entry, entry.get("error")
    assert entry["objective_mode"] == "log_gap"
    assert entry["start_score"] == pytest.approx(_seed_log_gap(), abs=1e-9)
    assert entry["background_n_tasks"] == 2, (
        "base_args dropped background_timepoints, so the seeds route still "
        "cannot express an off-target panel"
    )
    assert entry["background_timepoints"] == ["16hpf", "24hpf"]

    for registry in (opt._pending_seed_tasks, opt._pending_seed_meta,
                     opt._completed_seed_results):
        registry.clear()


def test_mcp_schema_exposes_the_panel_parameters(monkeypatch):
    """A3: do not land parameters with no consumer. The agent reaches this
    optimizer through the MCP schema, so the schema is where a capability
    becomes expressible."""
    from agenticcre.mcp import optimization_server as opt

    for tool in (opt.decima_optimize_mcp, opt.decima_optimize_seeds_mcp,
                 opt.optimize_sequence_mcp):
        props = tool.input_schema["properties"]
        assert "background_timepoints" in props, tool.name
        assert "background_celltypes" in props, tool.name


# ---------------------------------------------------------------------------
# 6. The two unchecked row-count consumers. (amendment A5)
# ---------------------------------------------------------------------------

def test_harmonizer_counts_mutation_rounds_and_never_reports_the_seed(
    monkeypatch, tmp_path
):
    """Verification 2d, on a REAL CSV written by the patched producer.

    The seed GGGG makes every mutation worse, so round 0 holds the maximum and
    an unguarded idxmax over log_gap reports the seed as the method's final
    score. n_steps would also gain a step for the ISM arm alone while SA,
    stochastic HC and AdaLead keep starting at round 1.
    """
    hz = _load_harmonize()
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
    hz = _load_harmonize()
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
    hz = _load_harmonize()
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
    cs = _load_collect_scores()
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


# ---------------------------------------------------------------------------
# 7. The two consumers A5 did not reach. (principal's correction)
#
# A5 guarded harmonize.py and collect_scores.py. Two more scripts in the same
# directory take an idxmax over the same producer's trajectory.csv, so the seed
# row could be reported as a run's best there too. The producer contract is one
# contract; a guard on half its consumers is not a fix.
# ---------------------------------------------------------------------------

def _load_analysis_script(*parts, name):
    path = _REPO.joinpath("analysis", "mhb-optimizer-benchmark", *parts)
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_collect_budget_never_picks_the_seed_row(monkeypatch, tmp_path):
    """Red without the guard: DECLINING_SEED puts the maximum on round 0, so
    best_row returns the seed's score as the budget rung's log_gap."""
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
    """Same producer, third consumer. n_rows must count mutation rounds, and
    best_at_row must stay the 1-indexed step number rather than gain one from
    the prepended seed row. wall_total_s still spans the whole file."""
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
    assert out["wall_total_s"] == pytest.approx(
        float(raw["time_elapsed"].max())
    )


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
