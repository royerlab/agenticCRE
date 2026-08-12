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


def _points(ax):
    """Every scatter point on an Axes as (x, y)."""
    return [(float(x), float(y)) for c in ax.collections for (x, y) in c.get_offsets()]


# --------------------------------------------------------------------------- fixtures

def _fixture_final():
    return pd.DataFrame([
        {"method": "ISM", "final_log_gap": 0.9894, "target_mean": 1.2900,
         "background_mean": 0.4168, "n_steps": 100, "wall_s": 18273.2, "has_trajectory": True},
        {"method": "FastSeqProp-STE", "final_log_gap": 0.535186, "target_mean": 0.7022,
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


def _fixture_repro():
    return pd.DataFrame([
        {"run": "E0 (committed)", "varies": "nothing (reference)", "log_gap": 0.535186,
         "target_mean": 0.702192, "background_mean": 0.369732, "best_step": 260,
         "wall_total_s": 329.924227},
        {"run": "re-run (validate_fsp_ste)", "varies": "nothing -- identical config, seed 42",
         "log_gap": 0.531841, "target_mean": 0.585671, "background_mean": 0.302847,
         "best_step": 390, "wall_total_s": 292.990134},
    ])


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
        {"method": "AdaLead", "budget_calls": 60000, "log_gap": 0.887686, "target_mean": 1.0392,
         "background_mean": 0.3689, "source": "ladder", "run": "ada_b60k"},
    ])


def _fixture_combined():
    rows = []
    for step, lg in [(1, 0.01), (50, 0.60), (100, 0.9894)]:
        rows.append({"method": "ISM", "step": step, "log_gap": lg, "target_mean": 1.0,
                     "background_mean": 0.4, "time_s": step * 180.0})
    for step, lg in [(1, 0.01), (500, 0.20), (1001, 0.3771)]:
        rows.append({"method": "SA", "step": step, "log_gap": lg, "target_mean": 0.3,
                     "background_mean": 0.15, "time_s": step * 2.3})
    for step, lg in [(1, 0.00), (15, 0.02), (30, 0.0414)]:
        rows.append({"method": "AdaLead", "step": step, "log_gap": lg, "target_mean": 0.04,
                     "background_mean": 0.03, "time_s": step * 2.4})
    for step, lg in [(0, 0.0), (250, 0.40), (499, 0.535186)]:
        rows.append({"method": "FastSeqProp-STE", "step": step, "log_gap": lg,
                     "target_mean": 0.7, "background_mean": 0.37, "time_s": step * 0.66})
    return pd.DataFrame(rows)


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
    # 7 arms since 2026-08-12: SA is split into its two honest configurations
    # (1 proposal = annealing; best-of-32 = batched greedy hill climbing).
    assert len(data["final_scores"]) == 7
    assert {"SA (1 proposal)", "SA (best-of-32)"} <= set(data["final_scores"]["method"])
    assert len(data["budget_scores"]) == 13
    assert len(data["ism_seed_distribution"]) == 8
    assert len(data["gumbel_sweep_scores"]) == 7
    assert len(data["reproducibility_spread"]) == 2
    assert len(data["combined_trajectories"]) == 1233


def test_no_absolute_paths_in_source():
    """The generator must run from a clean checkout."""
    src = _MOD.read_text()
    assert "/hpc/" not in src
    assert "agenticCRE-" not in src


def test_color_map_is_stable_by_method_name():
    m = _load_module()
    assert m._color("ISM") == m._color("ISM")
    assert m._color("ISM") != m._color("SA")
    assert m._color("not-a-method") == "#777777"


def test_calls_per_step_reproduces_the_e0_budgets_exactly():
    """The panel-c axis conversion must be exact, not approximate."""
    m = _load_module()
    assert 100 * m._CALLS_PER_STEP["ISM"] == 60000
    assert 30 * m._CALLS_PER_STEP["AdaLead"] == 240
    assert abs(1001 * m._CALLS_PER_STEP["SA"] - 8000) <= 8


# --------------------------------------------------------------------------- panel a

def test_panel_a_uses_points_not_bars():
    """A bar implies a summary over a distribution; 5 of 6 methods are n=1."""
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    m._panel_a_final_points(ax, _fixture_final(), _fixture_seed_dist(),
                            _fixture_gumbel(), _fixture_repro())
    assert not ax.patches, "no bars — points only"
    assert _points(ax), "points must be drawn"
    plt.close(fig)


def test_panel_a_draws_no_spread_for_the_n1_methods():
    """THE guard against fabricated statistics: SA / AdaLead / Ledidi get exactly one point."""
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    final = _fixture_final()
    m._panel_a_final_points(ax, final, _fixture_seed_dist(), _fixture_gumbel(), _fixture_repro())
    order = list(final.sort_values("final_log_gap", ascending=False)["method"])
    pts = _points(ax)
    for n1 in ("SA", "AdaLead", "Ledidi"):
        xi = order.index(n1)
        at = [p for p in pts if abs(p[0] - xi) < 0.45]
        assert len(at) == 1, f"{n1} is n=1 but got {len(at)} points — fabricated spread"
    plt.close(fig)


def test_panel_a_withholds_the_train_mode_fastseqprop_replicates():
    """The FSP replicates were all measured in train() mode.

    The filled markers for those two arms are eval-mode reruns, so drawing the old
    values as a spread would present a defect as run-to-run variance -- for STE it
    drew a 0.53-0.98 range that is train-vs-eval, not noise.
    """
    m = _load_module()
    for method in ("FastSeqProp-STE", "FastSeqProp-Gumbel"):
        vals, label = m._extra_measurements(
            method, _fixture_seed_dist(), _fixture_gumbel(), _fixture_repro(), matched=0.9769)
        assert vals == [], f"{method} still draws withheld train-mode replicates"
        assert label == ""


def test_panel_a_still_shows_the_ism_seed_distribution():
    """ISM never ran in train mode, so its 8 varied starts remain valid."""
    m = _load_module()
    vals, label = m._extra_measurements(
        "ISM", _fixture_seed_dist(), _fixture_gumbel(), _fixture_repro(), matched=0.9894)
    assert len(vals) == len(_fixture_seed_dist())
    assert "varied starts" in label


def _unused_test_panel_a_shows_the_real_ism_and_gumbel_measurements():
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    final = _fixture_final()
    m._panel_a_final_points(ax, final, _fixture_seed_dist(), _fixture_gumbel(), _fixture_repro())
    order = list(final.sort_values("final_log_gap", ascending=False)["method"])
    pts = _points(ax)
    ism = [p for p in pts if abs(p[0] - order.index("ISM")) < 0.45]
    assert len(ism) == 1 + 4, "1 matched run + 4 fixture varied starts"
    gum = [p for p in pts if abs(p[0] - order.index("FastSeqProp-Gumbel")) < 0.45]
    assert len(gum) == 1 + 2, "1 default-HP run + 2 fixture sweep configs"
    plt.close(fig)


def _unused_test_panel_a_ste_extra_excludes_the_matched_run_itself():
    """reproducibility_spread contains the matched run; only the re-run is 'extra'."""
    m = _load_module()
    extra, what = m._extra_measurements("FastSeqProp-STE", _fixture_seed_dist(),
                                        _fixture_gumbel(), _fixture_repro(), 0.535186)
    assert extra == pytest.approx([0.531841])
    assert "re-run" in what


def test_panel_a_flags_not_iso_compute():
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    m._panel_a_final_points(ax, _fixture_final(), _fixture_seed_dist(),
                            _fixture_gumbel(), _fixture_repro())
    blob = (ax.get_xlabel() + ax.get_title() + " ".join(t.get_text() for t in ax.texts)).lower()
    assert "budgets not matched" in blob
    assert "n=1" in blob, "the single-run methods must be labelled as such"
    plt.close(fig)


# --------------------------------------------------------------------------- panel b

def test_panel_b_is_log_x_with_three_methods():
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    m._panel_b_budget_ladder(ax, _fixture_budget())
    assert ax.get_xscale() == "log"
    assert {"ism", "sa", "adalead"} <= {ln.get_label() for ln in ax.get_lines()}
    plt.close(fig)


def test_panel_b_has_no_star_markers_and_no_annotation_block():
    """Requested: drop the stars and the text legend."""
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    m._panel_b_budget_ladder(ax, _fixture_budget())
    assert not ax.texts, "no annotation block"
    for ln in ax.get_lines():
        assert ln.get_marker() in ("o", "None", "", None), f"unexpected marker {ln.get_marker()!r}"
    plt.close(fig)


def test_panel_b_names_the_budget_unit():
    """The axis must say what a 'budget' is: oracle calls, i.e. forward passes."""
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    m._panel_b_budget_ladder(ax, _fixture_budget())
    xl = ax.get_xlabel().lower()
    assert "oracle calls" in xl and "forward pass" in xl
    plt.close(fig)


# --------------------------------------------------------------------------- panel c

def test_panel_c_x_axis_is_cumulative_oracle_calls():
    """ISM's 100 rounds must land at 60,000 calls, not at 100."""
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    m._panel_c_convergence(ax, _fixture_combined())
    ism = [ln for ln in ax.get_lines() if ln.get_label() == "ism"][0]
    assert max(ism.get_xdata()) == pytest.approx(60000)
    sa = [ln for ln in ax.get_lines() if ln.get_label() == "sa"][0]
    assert max(sa.get_xdata()) == pytest.approx(8008)
    assert ax.get_xscale() == "log"
    plt.close(fig)


def test_panel_c_omits_gradient_methods():
    """A gradient step is not a forward-pass equivalent — FSP must not be on this axis."""
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    m._panel_c_convergence(ax, _fixture_combined())
    labels = {ln.get_label() for ln in ax.get_lines()}
    assert not any("fsp" in lb for lb in labels), f"gradient method plotted: {labels}"
    blob = " ".join(t.get_text() for t in ax.texts).lower()
    assert "gradient" in blob, "the omission must be stated in-panel"
    plt.close(fig)


# --------------------------------------------------------------------------- panel d

def test_panel_d_uses_only_the_60k_tier():
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    m._panel_d_target_vs_background(ax, _fixture_budget())
    pts = _points(ax)
    assert len(pts) == 3
    assert sorted(y for _, y in pts) == pytest.approx([0.9459, 1.0392, 1.2900], abs=1e-3)
    plt.close(fig)


def test_panel_d_makes_the_brightness_point_explicit():
    """Its whole reason to exist beside panel b: equal log_gap != equal target activity."""
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    m._panel_d_target_vs_background(ax, _fixture_budget())
    blob = (ax.get_title() + " " + " ".join(t.get_text() for t in ax.texts)).lower()
    assert "brightness" in blob or "target activity" in blob
    assert [ln for ln in ax.get_lines() if ln.get_linestyle() in (":", "dotted")]
    plt.close(fig)


# --------------------------------------------------------------------------- full render

def test_full_render_produces_png_pdf_and_svg(tmp_path):
    m = _load_module()
    data = m.load_data(_MOD.parent / "sequences")
    png = tmp_path / "si3.png"
    m.render(data, png, halt_on_fail=False)
    for suffix in (".png", ".pdf", ".svg"):
        f = png.with_suffix(suffix)
        assert f.exists() and f.stat().st_size > 0, f"missing or empty {suffix}"


def test_caption_carries_the_caveats_and_the_cut_panel_content():
    m = _load_module()
    cap = m.CAPTION.lower()
    # NOTE ON WHAT THIS TEST CAN AND CANNOT CATCH.
    # It asserts TOKENS, not claims. A token assertion does not fail when the prose
    # around it becomes wrong -- only when the prose is deleted. The previous version
    # asserted "524 kb", which named Ledidi's edit-penalty diagnosis; that diagnosis
    # was later retracted as void, and this test went on passing against the sentence
    # saying so, because the token survived inside the retraction. Its remaining
    # effect was to stop anyone deleting the retraction once it looked like old news.
    # That is useful, but it is NOT protection against the explanation being wrong.
    #
    # Each token below names what it protects, so a failure can be read correctly:
    # "prose regressed" (restore it) versus "prose moved on" (update this list).
    for token in [
        "legacy scaffold",     # the T values are not comparable across scaffolds
        "budgets not matched",  # panel (a) is not iso-compute
        "19,800",              # ISM's budget quantises in units of 600 calls
        "offspring",           # AdaLead's 60k point excludes them, so it is flattered
        "per-cell-type",       # no per-cell-type profile exists for the non-ISM arms
        "n=1",                 # every arm is a single measurement
        "varied start",        # ISM's spread is a seed distribution, not an error bar
        "permutation artifacts",          # Ledidi's REAL mechanism (decode order)
        "a,t,c,g",                        # the decode order that caused it
        "1.1929",                         # AdaLead cannot exploit ISM basins
        "oracle calls",                   # the budget unit is defined
        "train() mode",                   # why the FastSeqProp arms were rerun
        "must not be called annealing",   # the SA naming split
    ]:
        assert token in cap, f"caption is missing: {token}"
