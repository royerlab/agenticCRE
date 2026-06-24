"""Unit tests for the generic optimizer-run score collector."""
import importlib.util
import json
from pathlib import Path

import pandas as pd
import pytest

_SPEC_PATH = (Path(__file__).resolve().parents[2]
              / "analysis" / "mhb-optimizer-benchmark" / "collect_scores.py")
_spec = importlib.util.spec_from_file_location("collect_scores", _SPEC_PATH)
cs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cs)


def _mk_traj(d: Path, vals):
    d.mkdir(parents=True, exist_ok=True)
    pd.DataFrame({
        "step": range(len(vals)),
        "specificity": vals,
        "target_mean": vals,
        "background_mean": [v / 2 for v in vals],
    }).to_csv(d / "trajectory.csv", index=False)


def test_best_from_trajectory_takes_max(tmp_path):
    _mk_traj(tmp_path / "runA", [0.1, 0.9, 0.5])
    r = cs.best_from_dir(tmp_path / "runA", "specificity")
    assert r["score"] == 0.9
    assert r["source"] == "trajectory.csv"
    assert r["n_rows"] == 3


def test_best_from_summary_uses_best_score(tmp_path):
    d = tmp_path / "runB"
    d.mkdir()
    (d / "summary.json").write_text(json.dumps(
        {"best_score": 0.42, "target_mean": 0.6, "background_mean": 0.2}))
    r = cs.best_from_dir(d, "specificity")
    assert r["score"] == 0.42
    assert r["source"] == "summary.json"


def test_collect_sorts_and_finds_all(tmp_path):
    _mk_traj(tmp_path / "lo", [0.2])
    _mk_traj(tmp_path / "hi", [0.8])
    df = cs.collect([str(tmp_path / "*")], "specificity")
    assert len(df) == 2
    top = df.sort_values("score", ascending=False).iloc[0]
    assert top["run"] == "hi"


def test_missing_result_returns_none(tmp_path):
    (tmp_path / "empty").mkdir()
    assert cs.best_from_dir(tmp_path / "empty", "specificity") is None


def test_score_col_fallback(tmp_path):
    # a trajectory that uses 'log_gap' instead of the requested 'specificity'
    d = tmp_path / "runC"
    d.mkdir()
    pd.DataFrame({"step": [0, 1], "log_gap": [0.3, 0.7]}).to_csv(d / "trajectory.csv", index=False)
    r = cs.best_from_dir(d, "specificity")
    assert r["score"] == 0.7
