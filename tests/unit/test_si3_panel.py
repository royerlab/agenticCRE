"""Unit tests for the SI-3 optimizer-choice figure generator (pure functions, CPU)."""

import importlib.util
from pathlib import Path

import pytest

pd = pytest.importorskip("pandas")

_MOD = (
    Path(__file__).resolve().parents[2]
    / "analysis" / "mhb-optimizer-benchmark" / "make_si3_panel.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location("make_si3_panel_ut", _MOD)
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except ModuleNotFoundError as e:
        if "figure_helpers" in str(e):
            pytest.skip("figure-style skill (figure_helpers) not installed in this env")
        raise
    return mod


# --------------------------------------------------------------------------- fixtures

def _fixture_final():
    return pd.DataFrame([
        {"method": "ISM", "final_log_gap": 0.9894, "target_mean": 1.2900,
         "background_mean": 0.4168, "n_steps": 100, "wall_s": 18273.2, "has_trajectory": True},
        {"method": "FastSeqProp-STE", "final_log_gap": 0.5352, "target_mean": 0.7022,
         "background_mean": 0.3697, "n_steps": 51, "wall_s": 329.9, "has_trajectory": True},
        {"method": "SA", "final_log_gap": 0.3771, "target_mean": 0.2702,
         "background_mean": 0.1539, "n_steps": 1001, "wall_s": 2331.3, "has_trajectory": True},
        {"method": "FastSeqProp-Gumbel", "final_log_gap": 0.059961, "target_mean": 0.1347,
         "background_mean": 0.1210, "n_steps": 51, "wall_s": 405.7, "has_trajectory": True},
        {"method": "AdaLead", "final_log_gap": 0.0414, "target_mean": 0.0393,
         "background_mean": 0.0337, "n_steps": 30, "wall_s": 70.6, "has_trajectory": True},
        {"method": "Ledidi", "final_log_gap": -0.017431, "target_mean": 0.04517,
         "background_mean": 0.04772, "n_steps": 155, "wall_s": 384.6, "has_trajectory": False},
    ])


def _fixture_gumbel():
    return pd.DataFrame([
        {"run": "ste_regression", "arm": "STE (regression control)", "best_hard_score": 0.535186,
         "best_step": 260, "target_mean": 0.7022, "background_mean": 0.3697, "wall_total_s": 300.0},
        {"run": "g_control", "arm": "Gumbel", "best_hard_score": 0.097588,
         "best_step": 420, "target_mean": 0.2258, "background_mean": 0.1955, "wall_total_s": 400.0},
        {"run": "g_lr05", "arm": "Gumbel", "best_hard_score": 0.042995,
         "best_step": 60, "target_mean": 0.1793, "background_mean": 0.1675, "wall_total_s": 400.0},
    ])


def _fixture_seed_dist():
    return pd.DataFrame({
        "seed": ["mbd3b", "sox19a", "seed=0", "seed=42"],
        "type": ["endogenous", "endogenous", "random", "random"],
        "final_log_gap": [1.1007, 1.1519, 1.1785, 1.1740],
        "target_mean": [1.3695, 1.7137, 1.6476, 1.6691],
        "background_mean": [0.3888, 0.4732, 0.4378, 0.4469],
    })


def _fixture_budget():
    return pd.DataFrame([
        {"method": "ISM", "budget_calls": 1800, "log_gap": 0.020342, "target_mean": 0.0377,
         "background_mean": 0.0349, "source": "ladder", "run": "ism_b2k"},
        {"method": "ISM", "budget_calls": 19800, "log_gap": 0.719689, "target_mean": 0.8574,
         "background_mean": 0.3662, "source": "ladder", "run": "ism_b20k"},
        {"method": "ISM", "budget_calls": 60000, "log_gap": 0.989370, "target_mean": 1.2900,
         "background_mean": 0.4168, "source": "benchmark_reused", "run": "ism"},
        {"method": "SA", "budget_calls": 20000, "log_gap": 0.793558, "target_mean": 0.5535,
         "background_mean": 0.1955, "source": "ladder", "run": "sa_b20k"},
        {"method": "SA", "budget_calls": 60000, "log_gap": 0.957383, "target_mean": 0.9459,
         "background_mean": 0.3015, "source": "ladder", "run": "sa_b60k"},
        {"method": "AdaLead", "budget_calls": 240, "log_gap": 0.041406, "target_mean": 0.0393,
         "background_mean": 0.0337, "source": "benchmark_reused", "run": "adalead"},
        {"method": "AdaLead", "budget_calls": 20000, "log_gap": 0.775772, "target_mean": 0.6059,
         "background_mean": 0.2249, "source": "ladder", "run": "ada_b20k"},
        {"method": "AdaLead", "budget_calls": 60000, "log_gap": 0.887686, "target_mean": 1.0392,
         "background_mean": 0.3689, "source": "ladder", "run": "ada_b60k"},
    ])


def _fixture_walltime():
    return pd.DataFrame([
        {"method": "ISM", "budget_calls": 1800, "log_gap": 0.020342, "time_to_best_s": 498.98,
         "wall_total_s": 498.98, "n_rows": 3, "best_at_row": 3, "source": "ladder", "run": "ism_b2k"},
        {"method": "ISM", "budget_calls": 19800, "log_gap": 0.719689, "time_to_best_s": 5444.48,
         "wall_total_s": 5444.48, "n_rows": 33, "best_at_row": 33, "source": "ladder", "run": "ism_b20k"},
        {"method": "ISM", "budget_calls": 60000, "log_gap": 0.989370, "time_to_best_s": 10048.65,
         "wall_total_s": 18273.24, "n_rows": 100, "best_at_row": 55,
         "source": "benchmark_reused", "run": "ism"},
        {"method": "SA", "budget_calls": 20000, "log_gap": 0.793558, "time_to_best_s": 3907.61,
         "wall_total_s": 5208.40, "n_rows": 2501, "best_at_row": 1876, "source": "ladder", "run": "sa_b20k"},
        {"method": "SA", "budget_calls": 60000, "log_gap": 0.957383, "time_to_best_s": 13735.38,
         "wall_total_s": 15314.07, "n_rows": 7501, "best_at_row": 6728, "source": "ladder", "run": "sa_b60k"},
        {"method": "AdaLead", "budget_calls": 20000, "log_gap": 0.775772, "time_to_best_s": 4899.30,
         "wall_total_s": 5098.15, "n_rows": 2500, "best_at_row": 2405, "source": "ladder", "run": "ada_b20k"},
        {"method": "AdaLead", "budget_calls": 60000, "log_gap": 0.887686, "time_to_best_s": 14801.90,
         "wall_total_s": 15197.45, "n_rows": 7500, "best_at_row": 7311, "source": "ladder", "run": "ada_b60k"},
    ])


def _fixture_ledidi_traj():
    return pd.DataFrame({
        "iteration": [0, 100, 200, 314],
        "input_loss": [15173.0, 34940.0, 39910.0, 39184.0],
        "output_loss": [0.991113, 0.009126, 0.000084, 0.012625],
        "total_loss": [1.142843, 0.358500, 0.399200, 0.404465],
    })


def _fixture_ledidi_cross():
    return pd.DataFrame([
        {"condition": "myotome / simple", "target_celltype": "myotome", "objective": "simple",
         "ledidi_variant": "full-context edit penalty (l=1e-5)", "ledidi_score": 0.010437,
         "ledidi_start_score": 0.009381, "ledidi_edits": 141, "ledidi_wall_s": 173.85,
         "ism_score": 0.042779, "ism_start_score": 0.009978, "ism_wall_s": 10128.21,
         "source": "ledidi_vs_ism_20260211_001546"},
        {"condition": "myotome / simple (element-only penalty)", "target_celltype": "myotome",
         "objective": "simple", "ledidi_variant": "element-only edit penalty (l=0.1)",
         "ledidi_score": 0.010087, "ledidi_start_score": float("nan"), "ledidi_edits": 89,
         "ledidi_wall_s": 240.63, "ism_score": 0.042779, "ism_start_score": float("nan"),
         "ism_wall_s": 10128.21, "source": "ledidi_fixed_20260212_100755"},
        {"condition": "MHB / log_gap", "target_celltype": "midbrain hindbrain boundary",
         "objective": "log_gap (eps=0.1)",
         "ledidi_variant": "full-context edit penalty (l=1e-5), EBFP cargo",
         "ledidi_score": -0.017431, "ledidi_start_score": float("nan"), "ledidi_edits": 155,
         "ledidi_wall_s": 384.56, "ism_score": 0.989370, "ism_start_score": float("nan"),
         "ism_wall_s": 18273.24, "source": "E0 final_scores.csv"},
    ])


def _fixture_repro():
    return pd.DataFrame([
        {"run": "E0 (committed)", "varies": "nothing (reference)", "log_gap": 0.535186,
         "target_mean": 0.702192, "background_mean": 0.369732, "best_step": 260,
         "wall_total_s": 329.924227},
        {"run": "re-run (validate_fsp_ste)", "varies": "nothing -- identical config, seed 42",
         "log_gap": 0.531841, "target_mean": 0.585671, "background_mean": 0.302847,
         "best_step": 390, "wall_total_s": 292.990134},
    ])


# --------------------------------------------------------------------------- scaffold

def test_load_data_reads_all_nine_committed_csvs():
    m = _load_module()
    data = m.load_data(_MOD.parent / "sequences")
    expected = {
        "final_scores", "budget_scores", "budget_walltime", "ism_seed_distribution",
        "gumbel_sweep_scores", "ledidi_loss_trajectory", "ledidi_cross_target",
        "reproducibility_spread", "combined_trajectories",
    }
    assert expected <= set(data)
    assert len(data["final_scores"]) == 6
    assert len(data["budget_scores"]) == 13
    assert len(data["budget_walltime"]) == 13
    assert len(data["ism_seed_distribution"]) == 8
    assert len(data["gumbel_sweep_scores"]) == 7
    assert len(data["ledidi_loss_trajectory"]) == 315
    assert len(data["ledidi_cross_target"]) == 3
    assert len(data["reproducibility_spread"]) == 2


def test_no_absolute_paths_in_source():
    """The generator must run from a clean checkout — spec §7."""
    src = _MOD.read_text()
    assert "/hpc/" not in src
    assert "agenticCRE-" not in src


def test_color_map_is_stable_by_method_name():
    m = _load_module()
    assert m._color("ISM") == m._color("ISM")
    assert m._color("ISM") != m._color("SA")
    assert m._color("not-a-method") == "#777777"


# --------------------------------------------------------------------------- panel a

def test_panel_a_draws_gumbel_at_sweep_best_not_default():
    """Spec §4a: the Gumbel bar must show 0.0976 (best-of-sweep), not 0.0600."""
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    m._panel_a_final_bars(ax, _fixture_final(), _fixture_seed_dist(), _fixture_gumbel())
    bar_heights = [p.get_height() for p in ax.patches]
    labels = [lbl.get_text() for lbl in ax.get_xticklabels()]
    gi = labels.index("fsp-gumbel")
    assert bar_heights[gi] == pytest.approx(0.097588)
    assert not any(abs(h - 0.059961) < 1e-9 for h in bar_heights)
    ys = [float(y) for c in ax.collections for (_, y) in c.get_offsets()]
    assert any(abs(y - 0.059961) < 1e-6 for y in ys)
    plt.close(fig)


def test_panel_a_ledidi_stays_n1_and_negative():
    """Spec §4a: Ledidi is NOT redrawn as best-of-3 — its other runs are a different target."""
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    m._panel_a_final_bars(ax, _fixture_final(), _fixture_seed_dist(), _fixture_gumbel())
    labels = [lbl.get_text() for lbl in ax.get_xticklabels()]
    li = labels.index("ledidi")
    assert [p.get_height() for p in ax.patches][li] == pytest.approx(-0.017431)
    plt.close(fig)


def test_panel_a_flags_not_iso_compute():
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    m._panel_a_final_bars(ax, _fixture_final(), _fixture_seed_dist(), _fixture_gumbel())
    text = (ax.get_xlabel() + ax.get_title() + " ".join(t.get_text() for t in ax.texts)).lower()
    assert "not iso-compute" in text
    plt.close(fig)


# --------------------------------------------------------------------------- panel b

def test_panel_b_is_log_x_and_has_three_methods():
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    m._panel_b_budget_ladder(ax, _fixture_budget())
    assert ax.get_xscale() == "log"
    labelled = {ln.get_label() for ln in ax.get_lines()}
    assert {"ism", "sa", "adalead"} <= labelled
    plt.close(fig)


def test_panel_b_stars_only_the_e0_operating_points():
    """Spec §4b: stars mark ISM@60k, SA@8k, AdaLead@240 — the as-benchmarked points."""
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    m._panel_b_budget_ladder(ax, _fixture_budget())
    xs = sorted({round(float(x)) for c in ax.collections for (x, _) in c.get_offsets()})
    assert 60000 in xs and 240 in xs
    assert 19800 not in xs   # a ladder rung is not an E0 operating point
    plt.close(fig)


def test_panel_b_annotates_the_crossover():
    """The crossover is a finding, not a footnote — spec §4b."""
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    m._panel_b_budget_ladder(ax, _fixture_budget())
    blob = (ax.get_title() + " " + " ".join(t.get_text() for t in ax.texts)).lower()
    assert "crossover" in blob
    assert "19,800" in blob or "1% " in blob
    plt.close(fig)


# --------------------------------------------------------------------------- panel c

def test_panel_c_is_log_log():
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    m._panel_c_cost_parity(ax, _fixture_walltime())
    assert ax.get_xscale() == "log"
    assert ax.get_yscale() == "log"
    plt.close(fig)


def test_panel_c_marks_time_to_best_for_all_three_methods():
    """All three methods get a time-to-best marker, not just ISM."""
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    m._panel_c_cost_parity(ax, _fixture_walltime())
    marked = [float(y) for c in ax.collections for (_, y) in c.get_offsets()]
    for expected in (10048.65, 13735.38, 14801.90):
        assert any(abs(y - expected) < 1.0 for y in marked), f"missing time-to-best {expected}"
    plt.close(fig)


def test_panel_c_separates_time_to_best_from_run_total():
    """Spec §7: harmonize.py conflates these. ISM@60k is 10,049 s to best vs 18,273 s total."""
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    m._panel_c_cost_parity(ax, _fixture_walltime())
    line_ys = [float(y) for ln in ax.get_lines() for y in ln.get_ydata()]
    assert any(abs(y - 18273.24) < 1.0 for y in line_ys), "run-total must be on the line"
    marker_ys = [float(y) for c in ax.collections for (_, y) in c.get_offsets()]
    assert any(abs(y - 10048.65) < 1.0 for y in marker_ys), "time-to-best must be a marker"
    plt.close(fig)


def test_panel_c_ism_is_fastest_to_best_at_60k():
    """The headline of the panel: ISM's time-to-best at 60k beats both competitors."""
    w = _fixture_walltime()
    at60 = w[w.budget_calls == 60000].set_index("method")
    assert at60.loc["ISM", "time_to_best_s"] < at60.loc["SA", "time_to_best_s"]
    assert at60.loc["ISM", "time_to_best_s"] < at60.loc["AdaLead", "time_to_best_s"]


def test_panel_c_does_not_repeat_the_55x_framing():
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    m._panel_c_cost_parity(ax, _fixture_walltime())
    blob = (ax.get_title() + " " + " ".join(t.get_text() for t in ax.texts)).lower()
    assert "55" not in blob, "the 55x framing is a budget confound; do not repeat it"
    assert "confound" in blob or "parity" in blob or "tracks" in blob
    plt.close(fig)


# --------------------------------------------------------------------------- panel d

def test_panel_d_uses_only_the_60k_tier():
    """Spec §4d: three points at matched 60k, not the E0 defaults."""
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    m._panel_d_target_vs_background(ax, _fixture_budget())
    pts = [(float(x), float(y)) for c in ax.collections for (x, y) in c.get_offsets()]
    assert len(pts) == 3
    assert sorted(y for _, y in pts) == pytest.approx([0.9459, 1.0392, 1.2900], abs=1e-3)
    plt.close(fig)


def test_panel_d_has_identity_reference_line():
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    m._panel_d_target_vs_background(ax, _fixture_budget())
    assert [ln for ln in ax.get_lines() if ln.get_linestyle() in (":", "dotted")]
    plt.close(fig)


def test_panel_d_title_names_the_matched_budget():
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    m._panel_d_target_vs_background(ax, _fixture_budget())
    assert "60k" in ax.get_title().lower()
    plt.close(fig)


# --------------------------------------------------------------------------- panel e

def test_panel_e_plots_both_loss_terms_on_twin_axes():
    """The divergence IS the mechanism: input_loss rises while output_loss collapses."""
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    m._panel_e_ledidi_mechanism(ax, _fixture_ledidi_traj(), _fixture_ledidi_cross())
    twins = [a for a in ax.figure.axes if a is not ax]
    assert twins, "output_loss needs its own y-axis (different units)"
    left = [float(y) for ln in ax.get_lines() for y in ln.get_ydata()]
    right = [float(y) for a in twins for ln in a.get_lines() for y in ln.get_ydata()]
    assert max(left) > 30000, "input_loss must be on the left axis"
    assert max(right) < 2.0, "output_loss must be on the right axis"
    plt.close(fig)


def test_panel_e_states_the_failure_is_not_budget_limited():
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    m._panel_e_ledidi_mechanism(ax, _fixture_ledidi_traj(), _fixture_ledidi_cross())
    blob = (ax.get_title() + " " + " ".join(t.get_text() for t in ax.texts)).lower()
    assert "524" in blob, "the full-context penalty is the mechanism"
    assert "plateau" in blob or "not budget" in blob
    plt.close(fig)


def test_panel_e_reports_two_independent_targets():
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    m._panel_e_ledidi_mechanism(ax, _fixture_ledidi_traj(), _fixture_ledidi_cross())
    blob = " ".join(t.get_text() for t in ax.texts).lower()
    assert "myotome" in blob and ("mhb" in blob or "midbrain" in blob)
    plt.close(fig)


# --------------------------------------------------------------------------- panel f

def test_panel_f_has_three_strips_labelled_by_what_varies():
    """Spec §4f: label by the source of variation, never a shared variance axis."""
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    m._panel_f_robustness(ax, _fixture_seed_dist(), _fixture_gumbel(), _fixture_repro())
    ticks = [t.get_text().lower() for t in ax.get_xticklabels()]
    assert len(ticks) == 3
    joined = " ".join(ticks)
    assert "start" in joined
    assert "hyperparameter" in joined or "hps" in joined
    assert "nothing" in joined
    plt.close(fig)


def test_panel_f_ism_strip_stays_above_gumbel_best():
    """The scientific point: ISM's worst varied start beats Gumbel's tuned best."""
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    m._panel_f_robustness(ax, _fixture_seed_dist(), _fixture_gumbel(), _fixture_repro())
    pts = [(float(x), float(y)) for c in ax.collections for (x, y) in c.get_offsets()]
    ism_ys = [y for x, y in pts if round(x) == 0]
    gum_ys = [y for x, y in pts if round(x) == 1]
    assert min(ism_ys) > max(gum_ys)
    plt.close(fig)


def test_panel_f_excludes_the_ste_regression_control_from_the_gumbel_strip():
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    m._panel_f_robustness(ax, _fixture_seed_dist(), _fixture_gumbel(), _fixture_repro())
    pts = [(float(x), float(y)) for c in ax.collections for (x, y) in c.get_offsets()]
    gum_ys = [y for x, y in pts if round(x) == 1]
    assert all(y < 0.2 for y in gum_ys), "0.535 is the STE control, not a Gumbel config"
    plt.close(fig)


# --------------------------------------------------------------------------- full render

def test_full_render_produces_png_and_pdf(tmp_path):
    m = _load_module()
    data = m.load_data(_MOD.parent / "sequences")
    png = tmp_path / "si3.png"
    m.render(data, png, halt_on_fail=False)
    assert png.exists() and png.stat().st_size > 0
    assert png.with_suffix(".pdf").exists()
    assert png.with_suffix(".pdf").stat().st_size > 0


def test_caption_carries_all_seven_caveats():
    """Spec §6: every caveat travels with the figure."""
    m = _load_module()
    cap = m.CAPTION.lower()
    for token in ["legacy scaffold", "not iso-compute", "19,800", "offspring",
                  "per-cell-type", "n=1", "varied starts"]:
        assert token in cap, f"caption is missing: {token}"
