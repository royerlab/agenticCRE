"""Unit tests for the optimizer-benchmark harmonizer (pure functions, CPU)."""

import importlib.util
from pathlib import Path

import pytest

pd = pytest.importorskip("pandas")

_MOD = (
    Path(__file__).resolve().parents[2]
    / "analysis" / "mhb-optimizer-benchmark" / "harmonize.py"
)
_spec = importlib.util.spec_from_file_location("harmonize_ut", _MOD)
hz = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hz)


def test_tidy_trajectory_ism_columns():
    raw = pd.DataFrame({
        "round": [1, 2], "specificity": [0.1, 0.3],
        "target_mean": [0.2, 0.25], "background_mean": [0.1, 0.05],
        "time_elapsed": [10.0, 20.0], "sequence": ["A", "C"],
    })
    tidy = hz.tidy_trajectory(raw, "ISM", "ism")
    assert list(tidy.columns) == ["method", "step", "log_gap", "target_mean", "background_mean", "time_s"]
    assert tidy["log_gap"].tolist() == [0.1, 0.3]
    assert tidy["step"].tolist() == [1, 2]
    assert (tidy["method"] == "ISM").all()


def test_tidy_trajectory_fsp_uses_hard_score_and_step():
    raw = pd.DataFrame({
        "step": [0, 10], "loss": [9.0, 1.0], "hard_score": [0.0, 0.5],
        "target_mean": [0.1, 0.4], "background_mean": [0.1, 0.05], "time_elapsed": [5.0, 60.0],
    })
    tidy = hz.tidy_trajectory(raw, "FastSeqProp-STE", "fsp")
    assert tidy["log_gap"].tolist() == [0.0, 0.5]   # hard_score, not loss
    assert tidy["step"].tolist() == [0, 10]


def test_final_row_picks_max_log_gap():
    tidy = pd.DataFrame({
        "method": ["SA"] * 3, "step": [1, 2, 3],
        "log_gap": [0.2, 0.9, 0.4],        # non-monotonic (annealing)
        "target_mean": [0.2, 0.5, 0.3], "background_mean": [0.1, 0.05, 0.08],
        "time_s": [1.0, 2.0, 3.0],
    })
    f = hz.final_row(tidy)
    assert f["final_log_gap"] == 0.9          # the best, not the last
    assert f["target_mean"] == 0.5
    assert f["n_steps"] == 3
    assert f["wall_s"] == 3.0
    assert f["has_trajectory"] is True


def test_endpoint_final_from_summary():
    summary = {"best_score": 1.23, "target_mean": 0.6, "background_mean": 0.07,
               "num_edits": 41, "elapsed_s": 180.0}
    f = hz._endpoint_final(summary, "Ledidi")
    assert f["method"] == "Ledidi"
    assert f["final_log_gap"] == 1.23
    assert f["has_trajectory"] is False
    assert f["wall_s"] == 180.0


def test_make_panel_render_smoke(tmp_path):
    pytest.importorskip("matplotlib")
    _mp_path = (
        Path(__file__).resolve().parents[2]
        / "analysis" / "mhb-optimizer-benchmark" / "make_panel.py"
    )
    spec = importlib.util.spec_from_file_location("make_panel_ut", _mp_path)
    mp = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mp)
    except ModuleNotFoundError as e:
        # make_panel.py imports the figure-style skill's figure_helpers at module
        # load (sys.path-injected from a Claude plugin dir); absent in CI/plain-pip.
        if "figure_helpers" in str(e):
            pytest.skip("figure-style skill (figure_helpers) not installed in this env")
        raise

    combined = pd.DataFrame({
        "method": ["ISM", "ISM", "FastSeqProp-STE", "FastSeqProp-STE"],
        "step": [1, 2, 0, 10],
        "log_gap": [0.1, 0.6, 0.0, 0.4],
        "target_mean": [0.2, 0.5, 0.1, 0.4],
        "background_mean": [0.1, 0.05, 0.1, 0.06],
        "time_s": [10.0, 20.0, 5.0, 60.0],
    })
    final = pd.DataFrame([
        {"method": "ISM", "final_log_gap": 0.6, "target_mean": 0.5, "background_mean": 0.05,
         "n_steps": 2, "wall_s": 20.0, "has_trajectory": True},
        {"method": "FastSeqProp-STE", "final_log_gap": 0.4, "target_mean": 0.4, "background_mean": 0.06,
         "n_steps": 2, "wall_s": 60.0, "has_trajectory": True},
        {"method": "Ledidi", "final_log_gap": 0.3, "target_mean": 0.3, "background_mean": 0.08,
         "n_steps": None, "wall_s": 180.0, "has_trajectory": False},
    ])
    png = tmp_path / "fig.png"
    pdf = tmp_path / "fig.pdf"
    mp.render(combined, final, png, pdf, halt_on_fail=False)  # tiny fixture: don't halt on style WARN/FAIL
    assert png.exists() and png.stat().st_size > 0
    assert pdf.exists() and pdf.stat().st_size > 0
