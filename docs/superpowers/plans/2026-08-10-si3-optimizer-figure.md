# SI-3 Optimizer-Choice Figure Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Render `analysis/mhb-optimizer-benchmark/figures/si3_optimizer_choice.{png,pdf}` — a 6-panel supplementary figure that justifies greedy ISM as the default optimizer without overclaiming that it dominates.

**Architecture:** One script, `make_si3_panel.py`, following the established `make_panel.py` idiom: figure-style helpers injected via `sys.path` glob, `apply_style()` before `import matplotlib.pyplot`, a module-level method→color map keyed by name, and `save_figure()` for dual PNG+PDF with the verification harness. `render()` orchestrates a 2×3 grid and delegates to six `_panel_*(ax, ...)` functions, each independently testable on a standalone Axes. `load_data()` reads only committed CSVs under `sequences/` — no absolute worktree paths.

**Tech Stack:** Python 3.10, pandas, matplotlib, the figure-style skill's `figure_helpers`, pytest.

## Global Constraints

- **Style:** call `apply_style()` at module scope **before** `import matplotlib.pyplot as plt`; every later import carries `# noqa: E402`. Colors from `get_palette(n, "qual")` only — never matplotlib defaults.
- **Save:** `save_figure(fig, str(out_png), dpi=300, halt_on_fail=...)`. Emits PNG + editable-text PDF and runs the harness. The final figure must pass with `halt_on_fail=True`.
- **Labels:** all axis labels and titles **lowercase** (exception: all-caps abbreviations). Titles 8 pt, everything else 6 pt — never override. No gridlines. No top/right spines. White background. Legends `frameon=False`.
- **Tick-width workaround (required, or the harness fails):** set both `plt.rcParams` and `ax.tick_params` — the harness reads rcParams, not the artist:
  ```python
  plt.rcParams.update({"xtick.major.width": 0.4, "ytick.major.width": 0.4,
                       "xtick.minor.width": 0.4, "ytick.minor.width": 0.4})
  ```
- **Regenerability:** the script must run from a clean checkout against committed CSVs only. Zero absolute paths, zero reads outside `analysis/mhb-optimizer-benchmark/`.
- **Scaffold rule:** legacy chr4:29,480,218 + EBFP. Absolute T is ~10× inflated versus the real reporter — quote rankings and ratios only; never present absolute T as scaffold-comparable.
- **Data rules from the spec:** Gumbel is drawn at its **best-of-sweep 0.097588**, with the default-HP **0.059961** as an open marker. Ledidi stays **n=1** on MHB/log_gap. **Stochastic hill climbing is excluded** — implemented but never benchmarked.
- **Committed input CSVs** (all in `analysis/mhb-optimizer-benchmark/sequences/`), with exact columns:
  | File | Columns |
  |---|---|
  | `final_scores.csv` | `method, final_log_gap, target_mean, background_mean, n_steps, wall_s, has_trajectory` |
  | `budget_scores.csv` | `method, budget_calls, log_gap, target_mean, background_mean, source, run` |
  | `budget_walltime.csv` | `method, budget_calls, log_gap, time_to_best_s, wall_total_s, n_rows, best_at_row, source, run` |
  | `ism_seed_distribution.csv` | `seed, type, final_log_gap, target_mean, background_mean` |
  | `gumbel_sweep_scores.csv` | `run, arm, best_hard_score, best_step, target_mean, background_mean, wall_total_s` |
  | `ledidi_loss_trajectory.csv` | `iteration, input_loss, output_loss, total_loss` |
  | `ledidi_cross_target.csv` | `condition, target_celltype, objective, ledidi_variant, ledidi_score, ledidi_start_score, ledidi_edits, ledidi_wall_s, ism_score, ism_start_score, ism_wall_s, source` |
  | `reproducibility_spread.csv` | `run, varies, log_gap, target_mean, background_mean, best_step, wall_total_s` |
  | `combined_trajectories.csv` | `method, step, log_gap, target_mean, background_mean, time_s` |
- **Spec:** `docs/superpowers/specs/2026-08-10-si3-optimizer-choice-figure-design.md`. Panel contracts are §4; the 7 caveats are §6.

## File Structure

| File | Responsibility |
|---|---|
| `analysis/mhb-optimizer-benchmark/make_si3_panel.py` (create) | `load_data()`, `render()`, six `_panel_*` functions, `main()` CLI |
| `tests/unit/test_si3_panel.py` (create) | One test per panel function asserting its specific logic, plus a full-render smoke test |
| `analysis/mhb-optimizer-benchmark/README.md` (modify) | Add an SI-3 section pointing at the new figure and its caption |
| `docs/manuscript/si-component-map-2026-08-03.md` (create on branch, then modify) | Currently untracked in the main worktree; promote it and update the SI-3 entry |
| `docs/manuscript/v1-plan-2026-08-03.md` (create on branch) | Same — promote so the spec's references resolve |

---

### Task 1: Scaffold — data loading, 2×3 grid, CLI

**Files:**
- Create: `analysis/mhb-optimizer-benchmark/make_si3_panel.py`
- Test: `tests/unit/test_si3_panel.py`

**Interfaces:**
- Consumes: nothing (first task)
- Produces: `load_data(seq_dir: Path) -> dict[str, pd.DataFrame]` keyed by CSV stem (`"final_scores"`, `"budget_scores"`, `"budget_walltime"`, `"ism_seed_distribution"`, `"gumbel_sweep_scores"`, `"ledidi_loss_trajectory"`, `"ledidi_cross_target"`, `"reproducibility_spread"`, `"combined_trajectories"`); `render(data: dict, out_png: Path, halt_on_fail: bool = True) -> None`; `_color(method: str) -> str`; module constants `_METHOD_ORDER`, `COLORS`, `GUMBEL_SWEEP_BEST_RUN`

- [ ] **Step 1: Write the failing test**

```python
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


def test_load_data_reads_all_nine_committed_csvs():
    m = _load_module()
    seq = _MOD.parent / "sequences"
    data = m.load_data(seq)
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-si3-optimizer-figure && TEST_MODE=fast pytest tests/unit/test_si3_panel.py -v`
Expected: FAIL — `make_si3_panel.py` does not exist, so `spec_from_file_location` raises `FileNotFoundError`.

- [ ] **Step 3: Write minimal implementation**

```python
#!/usr/bin/env python3
"""Render SI-3: why greedy ISM is the default optimizer (MHB@16hpf, log_gap, seed42).

Six panels, three legs of the argument (spec §1):
  leg 1 -- at iso-compute ISM is not slower and wins on target brightness   -> b, c, d
  leg 2 -- ISM needs no per-target tuning                                   -> f
  leg 3 -- gradient methods fail architecturally on masked large contexts   -> e

  a) final log_gap per optimizer, each at its OWN default budget (not iso-compute)
  b) log_gap vs oracle calls -- the matched-compute ladder, crossover annotated
  c) wall-clock vs oracle calls -- cost parity; kills the "~55x slower" framing
  d) target vs background at matched 60k -- ISM buys brightness
  e) Ledidi loss divergence -- the failure is architectural, not budget-limited
  f) spread under start sequence / hyperparameters / nothing

All inputs are committed CSVs under sequences/. Legacy scaffold (chr4 + EBFP):
rankings and ratios are scaffold-independent, absolute T values are NOT.

Spec: docs/superpowers/specs/2026-08-10-si3-optimizer-choice-figure-design.md
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

# --- figure-style helpers (skill Step 1) ---
_helpers_dirs = [
    *Path.home().glob(".claude/plugins/marketplaces/*/plugins/figure-style/scripts"),
    *Path.home().glob(".claude/plugins/cache/*/figure-style/*/scripts"),
]
for _d in _helpers_dirs:
    if (_d / "figure_helpers.py").exists():
        sys.path.insert(0, str(_d))
        break
from figure_helpers import apply_style, get_palette, save_figure  # noqa: E402

apply_style()

import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

# thin ticks for a multi-panel figure (the harness reads rcParams, not the artist)
plt.rcParams.update({
    "xtick.major.width": 0.4, "ytick.major.width": 0.4,
    "xtick.minor.width": 0.4, "ytick.minor.width": 0.4,
})

# stable colorblind-safe color per method, keyed by NAME so a bar and its
# trajectory line always match regardless of plot order
_METHOD_ORDER = ["ISM", "FastSeqProp-STE", "SA", "FastSeqProp-Gumbel", "AdaLead", "Ledidi"]
COLORS = dict(zip(_METHOD_ORDER, get_palette(len(_METHOD_ORDER), "qual")))
_DEFAULT = "#777777"

_CSV_STEMS = [
    "final_scores", "budget_scores", "budget_walltime", "ism_seed_distribution",
    "gumbel_sweep_scores", "ledidi_loss_trajectory", "ledidi_cross_target",
    "reproducibility_spread", "combined_trajectories",
]

# The three E0 operating points, for the star markers in panel b (spec §4b)
_AS_BENCHMARKED = {"ISM": 60000, "SA": 8000, "AdaLead": 240}


def _color(method: str) -> str:
    return COLORS.get(method, _DEFAULT)


def load_data(seq_dir: Path) -> dict:
    """Read every committed CSV under sequences/, keyed by file stem."""
    data = {}
    for stem in _CSV_STEMS:
        path = Path(seq_dir) / f"{stem}.csv"
        if path.exists():
            data[stem] = pd.read_csv(path)
    return data


def render(data: dict, out_png: Path, halt_on_fail: bool = True) -> None:
    fig, axes = plt.subplots(2, 3, figsize=(13, 8), constrained_layout=True)
    (axA, axB, axC), (axD, axE, axF) = axes
    for ax in axes.flat:
        ax.tick_params(which="both", width=0.4, length=2.5)
    fig.suptitle(
        "mhb @ 16hpf · log_gap (ε=0.1) · seed42 · legacy scaffold (chr4 + ebfp cargo)",
        fontsize=8,
    )
    save_figure(fig, str(out_png), dpi=300, halt_on_fail=halt_on_fail)
    plt.close(fig)


def main(argv=None) -> int:
    here = Path(__file__).parent
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--seq-dir", default=str(here / "sequences"))
    ap.add_argument("--out-png", default=str(here / "figures" / "si3_optimizer_choice.png"))
    ap.add_argument("--no-halt", action="store_true",
                    help="do not abort on a figure-style harness violation")
    args = ap.parse_args(argv)
    data = load_data(Path(args.seq_dir))
    render(data, Path(args.out_png), halt_on_fail=not args.no_halt)
    print(f"wrote {args.out_png} (+ .pdf)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 4: Run test to verify it passes**

Run: `TEST_MODE=fast pytest tests/unit/test_si3_panel.py -v`
Expected: PASS (3 passed) — or skipped if `figure_helpers` is absent in this env.

- [ ] **Step 5: Commit**

```bash
git add analysis/mhb-optimizer-benchmark/make_si3_panel.py tests/unit/test_si3_panel.py
git commit -m "feat(si3): scaffold the 6-panel optimizer-choice figure generator"
```

---

### Task 2: Panel a — final log_gap per optimizer

**Files:**
- Modify: `analysis/mhb-optimizer-benchmark/make_si3_panel.py`
- Test: `tests/unit/test_si3_panel.py`

**Interfaces:**
- Consumes: `_color()`, `COLORS` from Task 1
- Produces: `_panel_a_final_bars(ax, final: pd.DataFrame, ism_seed_dist: pd.DataFrame, gumbel: pd.DataFrame) -> None`

- [ ] **Step 1: Write the failing test**

Append to `tests/unit/test_si3_panel.py`:

```python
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


def test_panel_a_draws_gumbel_at_sweep_best_not_default():
    """Spec §4a: the Gumbel bar must show 0.0976 (best-of-sweep), not 0.0600."""
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    m._panel_a_final_bars(ax, _fixture_final(), _fixture_seed_dist(), _fixture_gumbel())
    bar_heights = [p.get_height() for p in ax.patches]
    labels = [lbl.get_text() for lbl in ax.get_xticklabels()]
    gi = labels.index("FastSeqProp-Gumbel")
    assert bar_heights[gi] == pytest.approx(0.097588)
    assert 0.059961 not in bar_heights
    # the default-HP value survives as an open marker
    open_markers = [c for c in ax.collections if len(c.get_offsets())]
    ys = [float(y) for c in open_markers for (_, y) in c.get_offsets()]
    assert any(abs(y - 0.059961) < 1e-6 for y in ys)
    plt.close(fig)


def test_panel_a_ledidi_stays_n1_and_negative():
    """Spec §4a: Ledidi is NOT redrawn as best-of-3 — its other runs are a different target."""
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    m._panel_a_final_bars(ax, _fixture_final(), _fixture_seed_dist(), _fixture_gumbel())
    labels = [lbl.get_text() for lbl in ax.get_xticklabels()]
    li = labels.index("Ledidi")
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `TEST_MODE=fast pytest tests/unit/test_si3_panel.py -k panel_a -v`
Expected: FAIL with `AttributeError: module 'make_si3_panel_ut' has no attribute '_panel_a_final_bars'`

- [ ] **Step 3: Write minimal implementation**

Insert into `make_si3_panel.py` after `load_data()`:

```python
def _panel_a_final_bars(ax, final: pd.DataFrame, ism_seed_dist: pd.DataFrame,
                        gumbel: pd.DataFrame) -> None:
    """a. final log_gap per optimizer, each at its OWN default budget.

    Gumbel is drawn at its best-of-sweep value: the 6-config sweep REFUTED the
    "Gumbel was merely mis-tuned" hypothesis, so 0.0976 is its ceiling on that
    grid. The default-HP 0.0600 is kept as an open marker. Ledidi stays n=1.
    """
    df = final.copy()
    default_gumbel = float(df.loc[df["method"] == "FastSeqProp-Gumbel", "final_log_gap"].iloc[0])
    sweep_best = float(gumbel.loc[gumbel["arm"] == "Gumbel", "best_hard_score"].max())
    df.loc[df["method"] == "FastSeqProp-Gumbel", "final_log_gap"] = sweep_best
    df = df.sort_values("final_log_gap", ascending=False).reset_index(drop=True)

    methods = list(df["method"])
    bars = ax.bar(range(len(df)), df["final_log_gap"], color=[_color(m) for m in methods])
    ax.set_xticks(range(len(df)))
    ax.set_xticklabels(methods, rotation=30, ha="right")
    ax.set_xlabel("optimizer — not iso-compute, see panel b")
    ax.set_ylabel("final log_gap = log(t+ε) − log(b+ε), ε=0.1")
    ax.set_title("a. final log_gap at each method's own default budget")
    ax.axhline(0, color="k", lw=0.4)
    for rect, v in zip(bars, df["final_log_gap"]):
        ax.text(rect.get_x() + rect.get_width() / 2, v, f"{v:.2f}", ha="center",
                va="bottom" if v >= 0 else "top")

    gi = methods.index("FastSeqProp-Gumbel")
    ax.scatter([gi], [default_gumbel], s=18, facecolors="none", edgecolors="black",
               lw=0.6, zorder=6)
    ax.annotate("default hps: 0.06", (gi, default_gumbel), xytext=(6, -1),
                textcoords="offset points", ha="left", va="center")

    if len(ism_seed_dist) and "ISM" in methods:
        ix = methods.index("ISM")
        ys = ism_seed_dist["final_log_gap"].tolist()
        n = len(ys)
        xs = [ix + (i - (n - 1) / 2) * 0.05 for i in range(n)]
        ax.scatter(xs, ys, s=10, color="black", alpha=0.85, zorder=6)
        ax.plot([ix, ix], [min(ys), max(ys)], color="black", lw=0.8, zorder=5)
        ax.annotate(f"ism, n={n} varied starts: {min(ys):.2f}–{max(ys):.2f}",
                    (ix, max(ys)), ha="center", va="bottom", xytext=(0, 3),
                    textcoords="offset points")
```

And add the call inside `render()`, replacing the bare grid:

```python
    _panel_a_final_bars(axA, data["final_scores"], data["ism_seed_distribution"],
                        data["gumbel_sweep_scores"])
```

- [ ] **Step 4: Run test to verify it passes**

Run: `TEST_MODE=fast pytest tests/unit/test_si3_panel.py -k panel_a -v`
Expected: PASS (3 passed)

- [ ] **Step 5: Commit**

```bash
git add analysis/mhb-optimizer-benchmark/make_si3_panel.py tests/unit/test_si3_panel.py
git commit -m "feat(si3): panel a — final log_gap bars, Gumbel at best-of-sweep"
```

---

### Task 3: Panel b — the iso-compute budget ladder

**Files:**
- Modify: `analysis/mhb-optimizer-benchmark/make_si3_panel.py`
- Test: `tests/unit/test_si3_panel.py`

**Interfaces:**
- Consumes: `_color()`, `_AS_BENCHMARKED` from Task 1
- Produces: `_panel_b_budget_ladder(ax, budget: pd.DataFrame) -> None`

- [ ] **Step 1: Write the failing test**

```python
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


def test_panel_b_is_log_x_and_has_three_methods():
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    m._panel_b_budget_ladder(ax, _fixture_budget())
    assert ax.get_xscale() == "log"
    labelled = {ln.get_label() for ln in ax.get_lines()}
    assert {"ISM", "SA", "AdaLead"} <= labelled
    plt.close(fig)


def test_panel_b_stars_only_the_e0_operating_points():
    """Spec §4b: stars mark ISM@60k, SA@8k, AdaLead@240 — the as-benchmarked points."""
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    m._panel_b_budget_ladder(ax, _fixture_budget())
    starred = [c for c in ax.collections if c.get_offsets() is not None]
    xs = sorted({round(float(x)) for c in starred for (x, _) in c.get_offsets()})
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
    assert "19,800" in blob or "1% " in blob   # the 20k-tier mismatch is disclosed
    plt.close(fig)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `TEST_MODE=fast pytest tests/unit/test_si3_panel.py -k panel_b -v`
Expected: FAIL with `AttributeError: ... has no attribute '_panel_b_budget_ladder'`

- [ ] **Step 3: Write minimal implementation**

```python
def _panel_b_budget_ladder(ax, budget: pd.DataFrame) -> None:
    """b. log_gap vs oracle calls. At matched budget the E0 ordering largely dissolves."""
    for method in ["ISM", "SA", "AdaLead"]:
        g = budget[budget["method"] == method].sort_values("budget_calls")
        if not len(g):
            continue
        ax.plot(g["budget_calls"], g["log_gap"], color=_color(method), lw=1.1,
                marker="o", markersize=3, markeredgecolor="white",
                markeredgewidth=0.4, label=method)
    for method, calls in _AS_BENCHMARKED.items():
        row = budget[(budget["method"] == method) & (budget["budget_calls"] == calls)]
        if len(row):
            ax.scatter(row["budget_calls"], row["log_gap"], marker="*", s=140,
                       color=_color(method), edgecolor="black", lw=0.4, zorder=6)
    ax.set_xscale("log")
    ax.axhline(0, color="k", lw=0.3)
    ax.set_xlabel("oracle calls (compute budget, log scale)")
    ax.set_ylabel("best log_gap = log(t+ε) − log(b+ε), ε=0.1")
    ax.set_title("b. crossover: sa/adalead beat ism below ~20k calls")
    ax.annotate("ism rungs are 1,800 / 7,800 / 19,800\n(budget quantises as steps × 200 × 3)",
                xy=(0.02, 0.98), xycoords="axes fraction", ha="left", va="top")
    ax.legend(frameon=False, loc="lower right")
```

Add to `render()`:

```python
    _panel_b_budget_ladder(axB, data["budget_scores"])
```

- [ ] **Step 4: Run test to verify it passes**

Run: `TEST_MODE=fast pytest tests/unit/test_si3_panel.py -k panel_b -v`
Expected: PASS (3 passed)

- [ ] **Step 5: Commit**

```bash
git add analysis/mhb-optimizer-benchmark/make_si3_panel.py tests/unit/test_si3_panel.py
git commit -m "feat(si3): panel b — matched-compute ladder with the crossover annotated"
```

---

### Task 4: Panel c — cost parity (the "~55× slower" correction)

**Files:**
- Modify: `analysis/mhb-optimizer-benchmark/make_si3_panel.py`
- Test: `tests/unit/test_si3_panel.py`

**Interfaces:**
- Consumes: `_color()` from Task 1
- Produces: `_panel_c_cost_parity(ax, walltime: pd.DataFrame) -> None`

- [ ] **Step 1: Write the failing test**

```python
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


def test_panel_c_is_log_log():
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    m._panel_c_cost_parity(ax, _fixture_walltime())
    assert ax.get_xscale() == "log"
    assert ax.get_yscale() == "log"
    plt.close(fig)


def test_panel_c_separates_time_to_best_from_run_total():
    """Spec §7: harmonize.py conflates these. ISM@60k is 10,049 s to best vs 18,273 s total."""
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    m._panel_c_cost_parity(ax, _fixture_walltime())
    ys = [float(y) for c in ax.collections for (_, y) in c.get_offsets()]
    ys += [float(y) for ln in ax.get_lines() for y in ln.get_ydata()]
    assert any(abs(y - 10048.65) < 1.0 for y in ys), "time-to-best must be drawn"
    assert any(abs(y - 18273.24) < 1.0 for y in ys), "run-total must be drawn"
    plt.close(fig)


def test_panel_c_title_states_cost_parity_not_55x():
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    m._panel_c_cost_parity(ax, _fixture_walltime())
    blob = (ax.get_title() + " " + " ".join(t.get_text() for t in ax.texts)).lower()
    assert "55" not in blob, "the 55x framing is a budget confound; do not repeat it"
    assert "confound" in blob or "parity" in blob or "tracks" in blob
    plt.close(fig)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `TEST_MODE=fast pytest tests/unit/test_si3_panel.py -k panel_c -v`
Expected: FAIL with `AttributeError: ... has no attribute '_panel_c_cost_parity'`

- [ ] **Step 3: Write minimal implementation**

```python
def _panel_c_cost_parity(ax, walltime: pd.DataFrame) -> None:
    """c. wall-clock vs oracle calls -- all three discrete methods collapse onto one trend.

    This is why "ISM is ~55x slower" is a budget confound: ISM was given ~120x more
    oracle calls, not charged more per call. ISM's time-to-best is drawn separately
    from its run-total, because harmonize.py conflates them (spec §7).
    """
    for method in ["ISM", "SA", "AdaLead"]:
        g = walltime[walltime["method"] == method].sort_values("budget_calls")
        if not len(g):
            continue
        ax.plot(g["budget_calls"], g["wall_total_s"], color=_color(method), lw=1.1,
                marker="o", markersize=3, markeredgecolor="white",
                markeredgewidth=0.4, label=method)
    ism = walltime[(walltime["method"] == "ISM") & (walltime["best_at_row"] < walltime["n_rows"])]
    if len(ism):
        ax.scatter(ism["budget_calls"], ism["time_to_best_s"], marker="v", s=28,
                   facecolors="none", edgecolors=_color("ISM"), lw=0.8, zorder=6,
                   label="ism, time to best")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("oracle calls (compute budget, log scale)")
    ax.set_ylabel("wall-clock time (s, log scale)")
    ax.set_title("c. cost tracks oracle calls — the apparent speed gap is a confound")
    ax.legend(frameon=False, loc="upper left")
```

Add to `render()`:

```python
    _panel_c_cost_parity(axC, data["budget_walltime"])
```

- [ ] **Step 4: Run test to verify it passes**

Run: `TEST_MODE=fast pytest tests/unit/test_si3_panel.py -k panel_c -v`
Expected: PASS (3 passed)

- [ ] **Step 5: Commit**

```bash
git add analysis/mhb-optimizer-benchmark/make_si3_panel.py tests/unit/test_si3_panel.py
git commit -m "feat(si3): panel c — cost parity, replacing the ~55x-slower framing"
```

---

### Task 5: Panel d — target vs background at matched 60k

**Files:**
- Modify: `analysis/mhb-optimizer-benchmark/make_si3_panel.py`
- Test: `tests/unit/test_si3_panel.py`

**Interfaces:**
- Consumes: `_color()` from Task 1; `_fixture_budget()` from Task 3's test
- Produces: `_panel_d_target_vs_background(ax, budget: pd.DataFrame) -> None`

- [ ] **Step 1: Write the failing test**

```python
def test_panel_d_uses_only_the_60k_tier():
    """Spec §4d: three points at matched 60k, not the E0 defaults."""
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    m._panel_d_target_vs_background(ax, _fixture_budget())
    pts = [(float(x), float(y)) for c in ax.collections for (x, y) in c.get_offsets()]
    assert len(pts) == 3
    ts = sorted(y for _, y in pts)
    assert ts == pytest.approx([0.9459, 1.0392, 1.2900], abs=1e-3)
    plt.close(fig)


def test_panel_d_has_identity_reference_line():
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    m._panel_d_target_vs_background(ax, _fixture_budget())
    diag = [ln for ln in ax.get_lines() if ln.get_linestyle() in (":", "dotted")]
    assert diag, "above-diagonal = specific needs a y=x reference"
    plt.close(fig)


def test_panel_d_title_names_brightness_not_absolute_t():
    """Scaffold rule: never present absolute T as scaffold-comparable."""
    m = _load_module()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    m._panel_d_target_vs_background(ax, _fixture_budget())
    assert "60k" in ax.get_title().lower()
    plt.close(fig)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `TEST_MODE=fast pytest tests/unit/test_si3_panel.py -k panel_d -v`
Expected: FAIL with `AttributeError: ... has no attribute '_panel_d_target_vs_background'`

- [ ] **Step 3: Write minimal implementation**

```python
def _panel_d_target_vs_background(ax, budget: pd.DataFrame) -> None:
    """d. target vs background at matched 60k -- ISM buys brightness at equal specificity.

    At near-equal log_gap ISM reaches 24-36% higher target activity. For a
    fluorescent reporter read on a lightsheet, brightness is the readout.
    """
    at60 = budget[budget["budget_calls"] == 60000]
    for _, row in at60.iterrows():
        ax.scatter(row["background_mean"], row["target_mean"], s=45,
                   color=_color(row["method"]), label=row["method"], zorder=5)
        ax.annotate(f"{row['method']}\nlog_gap {row['log_gap']:.2f}",
                    (row["background_mean"], row["target_mean"]), xytext=(5, -2),
                    textcoords="offset points", ha="left", va="top")
    lim = max(at60["target_mean"].max(), at60["background_mean"].max()) * 1.25 + 1e-6
    ax.plot([0, lim], [0, lim], ls=":", color="k", lw=0.6)
    ax.set_xlim(0, lim)
    ax.set_ylim(0, lim)
    ax.set_xlabel("background mean activity (b)")
    ax.set_ylabel("target mean activity (t)")
    ax.set_title("d. at matched 60k calls, ism reaches the highest target activity")
```

Add to `render()`:

```python
    _panel_d_target_vs_background(axD, data["budget_scores"])
```

- [ ] **Step 4: Run test to verify it passes**

Run: `TEST_MODE=fast pytest tests/unit/test_si3_panel.py -k panel_d -v`
Expected: PASS (3 passed)

- [ ] **Step 5: Commit**

```bash
git add analysis/mhb-optimizer-benchmark/make_si3_panel.py tests/unit/test_si3_panel.py
git commit -m "feat(si3): panel d — target vs background at matched 60k budget"
```

---

### Task 6: Panel e — Ledidi's architectural failure

**Files:**
- Modify: `analysis/mhb-optimizer-benchmark/make_si3_panel.py`
- Test: `tests/unit/test_si3_panel.py`

**Interfaces:**
- Consumes: `_color()` from Task 1
- Produces: `_panel_e_ledidi_mechanism(ax, traj: pd.DataFrame, cross: pd.DataFrame) -> None`

- [ ] **Step 1: Write the failing test**

```python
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
    """Spec §4e: identical results at 200/300/315 iters prove it plateaued."""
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `TEST_MODE=fast pytest tests/unit/test_si3_panel.py -k panel_e -v`
Expected: FAIL with `AttributeError: ... has no attribute '_panel_e_ledidi_mechanism'`

- [ ] **Step 3: Write minimal implementation**

```python
def _panel_e_ledidi_mechanism(ax, traj: pd.DataFrame, cross: pd.DataFrame) -> None:
    """e. why gradient editing fails: the edit penalty is counted over all 524 kb.

    input_loss climbs while output_loss collapses, so total_loss rises off its own
    minimum -- the optimizer is pulled by the wrong term. Restricting the penalty
    to the 200 bp element made it marginally WORSE, and identical scores at 200 /
    300 / 315 iterations show it had already plateaued. Not budget-starved.
    """
    led = _color("Ledidi")
    ax.plot(traj["iteration"], traj["input_loss"], color=led, lw=1.1,
            label="input loss (edit distance over 524 kb)")
    ax.set_xlabel("ledidi iteration")
    ax.set_ylabel("input loss (edits over the full 524 kb context)")

    ax2 = ax.twinx()
    ax2.plot(traj["iteration"], traj["output_loss"], color="k", lw=1.1, ls="--",
             label="output loss (the objective)")
    ax2.set_ylabel("output loss (the objective)")
    ax2.spines["top"].set_visible(False)

    ax.set_title("e. ledidi's edit penalty dominates the objective")
    ax.annotate(
        "input loss 15,173 → 39,184 while output loss → 0.013:\n"
        "the 524 kb edit penalty wins. element-only penalty was worse\n"
        "(0.0101 vs 0.0104); identical at 200/300/315 iters → plateaued,\n"
        "not budget-limited.",
        xy=(0.03, 0.55), xycoords="axes fraction", ha="left", va="top")

    lines = ax.get_lines() + ax2.get_lines()
    ax.legend(lines, [ln.get_label() for ln in lines], frameon=False, loc="lower right")

    rows = []
    for _, r in cross.iterrows():
        rows.append(f"{r['condition']}: ledidi {r['ledidi_score']:.4f} vs ism {r['ism_score']:.4f}")
    ax.annotate("n=2 targets, 2 objectives —\n" + "\n".join(rows),
                xy=(0.03, 0.22), xycoords="axes fraction", ha="left", va="top")
```

Add to `render()`:

```python
    _panel_e_ledidi_mechanism(axE, data["ledidi_loss_trajectory"], data["ledidi_cross_target"])
```

- [ ] **Step 4: Run test to verify it passes**

Run: `TEST_MODE=fast pytest tests/unit/test_si3_panel.py -k panel_e -v`
Expected: PASS (3 passed)

- [ ] **Step 5: Commit**

```bash
git add analysis/mhb-optimizer-benchmark/make_si3_panel.py tests/unit/test_si3_panel.py
git commit -m "feat(si3): panel e — Ledidi loss divergence and the n=2 cross-target failure"
```

---

### Task 7: Panel f — spread under start, hyperparameters, and nothing

**Files:**
- Modify: `analysis/mhb-optimizer-benchmark/make_si3_panel.py`
- Test: `tests/unit/test_si3_panel.py`

**Interfaces:**
- Consumes: `_color()` from Task 1; `_fixture_seed_dist()`, `_fixture_gumbel()` from Task 2's test
- Produces: `_panel_f_robustness(ax, ism_seed_dist: pd.DataFrame, gumbel: pd.DataFrame, repro: pd.DataFrame) -> None`

**Critical:** these are three *different kinds* of variation. Do not collapse them onto a shared variance metric — label each strip by what varies.

- [ ] **Step 1: Write the failing test**

```python
def _fixture_repro():
    return pd.DataFrame([
        {"run": "E0 (committed)", "varies": "nothing (reference)", "log_gap": 0.535186,
         "target_mean": 0.702192, "background_mean": 0.369732, "best_step": 260,
         "wall_total_s": 329.924227},
        {"run": "re-run (validate_fsp_ste)", "varies": "nothing -- identical config, seed 42",
         "log_gap": 0.531841, "target_mean": 0.585671, "background_mean": 0.302847,
         "best_step": 390, "wall_total_s": 292.990134},
    ])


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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `TEST_MODE=fast pytest tests/unit/test_si3_panel.py -k panel_f -v`
Expected: FAIL with `AttributeError: ... has no attribute '_panel_f_robustness'`

- [ ] **Step 3: Write minimal implementation**

```python
def _panel_f_robustness(ax, ism_seed_dist: pd.DataFrame, gumbel: pd.DataFrame,
                        repro: pd.DataFrame) -> None:
    """f. spread under what you cannot control per-target.

    Three DIFFERENT kinds of variation, deliberately not reduced to a shared
    variance metric: ISM over varied starts, Gumbel over hyperparameters, and
    FastSeqProp-STE over nothing at all (same config, same seed).
    """
    strips = [
        ("ism\nstart sequence varies", "ISM",
         ism_seed_dist["final_log_gap"].tolist()),
        ("gumbel\nhyperparameters vary", "FastSeqProp-Gumbel",
         gumbel.loc[gumbel["arm"] == "Gumbel", "best_hard_score"].tolist()),
        ("fastseqprop-ste\nnothing varies", "FastSeqProp-STE",
         repro["log_gap"].tolist()),
    ]
    for i, (label, method, ys) in enumerate(strips):
        n = len(ys)
        xs = [i + (j - (n - 1) / 2) * 0.06 for j in range(n)]
        ax.scatter(xs, ys, s=14, color=_color(method), zorder=5)
        ax.plot([i, i], [min(ys), max(ys)], color=_color(method), lw=0.8, zorder=4)
        ax.annotate(f"n={n}", (i, max(ys)), xytext=(0, 4), textcoords="offset points",
                    ha="center", va="bottom")
    ax.set_xticks(range(len(strips)))
    ax.set_xticklabels([s[0] for s in strips])
    ax.set_xlim(-0.5, len(strips) - 0.5)
    ax.set_ylabel("log_gap = log(t+ε) − log(b+ε), ε=0.1")
    ax.set_title("f. ism's spread under varied starts clears every tuned alternative")
```

Add to `render()`:

```python
    _panel_f_robustness(axF, data["ism_seed_distribution"], data["gumbel_sweep_scores"],
                        data["reproducibility_spread"])
```

- [ ] **Step 4: Run test to verify it passes**

Run: `TEST_MODE=fast pytest tests/unit/test_si3_panel.py -k panel_f -v`
Expected: PASS (3 passed)

- [ ] **Step 5: Commit**

```bash
git add analysis/mhb-optimizer-benchmark/make_si3_panel.py tests/unit/test_si3_panel.py
git commit -m "feat(si3): panel f — spread by source of variation, not a shared metric"
```

---

### Task 8: Full render, harness gate, and the caption

**Files:**
- Modify: `analysis/mhb-optimizer-benchmark/make_si3_panel.py`
- Modify: `analysis/mhb-optimizer-benchmark/README.md`
- Test: `tests/unit/test_si3_panel.py`

**Interfaces:**
- Consumes: all six `_panel_*` functions and `load_data()`
- Produces: `figures/si3_optimizer_choice.png` + `.pdf`; a `CAPTION` module constant

- [ ] **Step 1: Write the failing test**

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `TEST_MODE=fast pytest tests/unit/test_si3_panel.py -k "full_render or caption" -v`
Expected: FAIL — `AttributeError: ... has no attribute 'CAPTION'`

- [ ] **Step 3: Write minimal implementation**

Add the module constant near the top of `make_si3_panel.py`, after `_AS_BENCHMARKED`:

```python
CAPTION = """SI-3. Greedy ISM as the default optimizer. Six optimizers compared on a matched
configuration (midbrain-hindbrain boundary @ 16 hpf; log_gap = log(T+e) - log(B+e), e = 0.1;
background = mean of all other 16 hpf cell types; identical 200 bp seed42 start; DanioDecima).
(a) Final log_gap at each method's default budget -- NOT iso-compute. Gumbel is shown at its
best-of-6-config sweep value (0.098), with its default-hyperparameter value (0.060) as an open
marker; the sweep refuted the hypothesis that Gumbel was merely mis-tuned. The ISM overlay is
n=8 VARIED STARTS -- a seed distribution, not a matched error bar; all 8 were still improving at
round 100, so the range is a lower bound. Ledidi is n=1 on this target and objective.
(b) At matched oracle budget the ordering largely dissolves: ISM 0.989 / SA 0.957 / AdaLead 0.888
at 60k, and at <=20k SA and AdaLead EXCEED ISM -- greedy ISM is sample-inefficient early. ISM's
rungs are 1,800 / 7,800 / 19,800 because its budget quantises as steps x 200 x 3, so the 20k
comparison carries a 1% budget mismatch. AdaLead's 60k point excludes offspring, so its true call
count likely exceeds 60k and that point is slightly flattered.
(c) Wall-clock tracks oracle calls across all three discrete methods, so the apparent speed gap in
(a) is a budget confound rather than a per-call cost; ISM's time-to-best is shown separately from
its run total. (d) At matched 60k, ISM reaches 24-36% higher target activity at comparable
specificity. (e) Ledidi's edit penalty is computed over the full 524 kb context and dominates the
objective; restricting it to the 200 bp element did not help, and identical scores at 200 / 300 /
315 iterations show the failure is architectural rather than budget-limited.
(f) Spread under start sequence (ISM), hyperparameters (Gumbel), and re-running an identical
config at a fixed seed (FastSeqProp-STE).
All runs use the LEGACY SCAFFOLD (chr4:29,480,218, EBFP cargo), under which absolute target
activity is ~10x higher than the pIGLET14a / beta-globin minP / mNeonGreen reporter used for
wet-lab candidates; optimizer rankings and ratios are scaffold-independent, but absolute T values
here are not comparable to real-scaffold figures. n=1 seed per method except where noted. Scores
are aggregate log_gap only: no per-cell-type profile exists for any non-ISM method.
ISM is agent-callable on all five oracles (4 MCP tools); Ledidi on the Decima family only; SA,
stochastic hill climbing, AdaLead and FastSeqProp are single-oracle research implementations with
no agent-facing interface."""
```

Then add a `--print-caption` flag in `main()`, before `load_data`:

```python
    ap.add_argument("--print-caption", action="store_true", help="print the caption and exit")
```

and immediately after parsing:

```python
    if args.print_caption:
        print(CAPTION)
        return 0
```

- [ ] **Step 4: Run tests, then render for real with the harness gate armed**

Run: `TEST_MODE=fast pytest tests/unit/test_si3_panel.py -v`
Expected: PASS (all tests)

Run: `module load anaconda && conda activate gReLu && python analysis/mhb-optimizer-benchmark/make_si3_panel.py`
Expected: `wrote .../figures/si3_optimizer_choice.png (+ .pdf)` with the harness reporting all checks PASS.

If the harness reports FAIL on `text_data_overlap`, move the offending `annotate` to `xycoords="axes fraction"` with a corner anchor and re-run — do not lower `halt_on_fail`. Inspect the PNG before continuing.

- [ ] **Step 5: Update the README and commit**

Append to `analysis/mhb-optimizer-benchmark/README.md`:

```markdown
## SI-3 — why greedy ISM is the default optimizer

`figures/si3_optimizer_choice.{png,pdf}`, generated by `make_si3_panel.py` from committed CSVs in
`sequences/` (see `sequences/README.md` for provenance and caveats).

Six panels, three legs: at iso-compute ISM is not slower and wins on target brightness (b, c, d);
it needs no per-target tuning (f); and gradient editing fails architecturally on masked
large-context oracles (e). Panel (a) is the E0 head-to-head and is explicitly **not** iso-compute.

The honest claim is *not* "ISM dominates" — at <=8k oracle calls it is the worst of the three
discrete methods. Get the caption with `python make_si3_panel.py --print-caption`.

Design: `docs/superpowers/specs/2026-08-10-si3-optimizer-choice-figure-design.md`
```

```bash
git add analysis/mhb-optimizer-benchmark/make_si3_panel.py \
        analysis/mhb-optimizer-benchmark/README.md \
        analysis/mhb-optimizer-benchmark/figures/si3_optimizer_choice.png \
        analysis/mhb-optimizer-benchmark/figures/si3_optimizer_choice.pdf \
        tests/unit/test_si3_panel.py
git diff --cached --name-only   # verify all five paths are staged before committing
git commit -m "feat(si3): render the optimizer-choice figure with the full caveat caption"
```

---

### Task 9: Promote the untracked manuscript docs and update the SI-3 entry

**Files:**
- Create on branch: `docs/manuscript/si-component-map-2026-08-03.md`, `docs/manuscript/v1-plan-2026-08-03.md`
- Modify: `docs/manuscript/si-component-map-2026-08-03.md` (the SI-3 entry)

Both files are currently **untracked in the main worktree**, so the spec's references do not resolve from this branch. They are the same single-copy exposure that `agent_test/` had.

- [ ] **Step 1: Verify they are still untracked and copy them onto the branch**

```bash
MAIN=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE
git -C "$MAIN" status --porcelain docs/manuscript/   # expect two ?? lines
cp "$MAIN/docs/manuscript/si-component-map-2026-08-03.md" docs/manuscript/
cp "$MAIN/docs/manuscript/v1-plan-2026-08-03.md" docs/manuscript/
```

- [ ] **Step 2: Commit them unmodified first, so the update diff is readable**

```bash
git add docs/manuscript/si-component-map-2026-08-03.md docs/manuscript/v1-plan-2026-08-03.md
git diff --cached --name-only
git commit -m "docs(manuscript): track the SI component map and v1 plan (were untracked)"
```

- [ ] **Step 3: Update the SI-3 entry**

In `docs/manuscript/si-component-map-2026-08-03.md`, find the `### SI-3 — Optimizer benchmark at matched compute · assembly_only ✓` heading and replace the status line and claim with:

```markdown
### SI-3 — Why greedy ISM is the default optimizer · rendered ✓
Claim: greedy ISM as default — justified on three legs (iso-compute quality, tuning-free
robustness, oracle portability), NOT on "ISM dominates".
Figure: `analysis/mhb-optimizer-benchmark/figures/si3_optimizer_choice.{png,pdf}`
Generator: `analysis/mhb-optimizer-benchmark/make_si3_panel.py` (runs from committed CSVs only)
Design: `docs/superpowers/specs/2026-08-10-si3-optimizer-choice-figure-design.md`
Caveats: `analysis/mhb-optimizer-benchmark/sequences/README.md`
R6 satisfied: bars (a) ship together with the budget ladder (b).
Scaffold: LEGACY (chr4 + EBFP) — rankings/ratios only, never absolute T.
```

Also update the §0 tiering table row for SI-3 from `assembly_only` to `rendered ✓`.

- [ ] **Step 4: Verify the referenced paths all exist**

```bash
for p in analysis/mhb-optimizer-benchmark/figures/si3_optimizer_choice.png \
         analysis/mhb-optimizer-benchmark/figures/si3_optimizer_choice.pdf \
         analysis/mhb-optimizer-benchmark/make_si3_panel.py \
         analysis/mhb-optimizer-benchmark/sequences/README.md \
         docs/superpowers/specs/2026-08-10-si3-optimizer-choice-figure-design.md; do
  test -f "$p" && echo "OK   $p" || echo "MISSING $p"
done
```
Expected: five `OK` lines.

- [ ] **Step 5: Commit**

```bash
git add docs/manuscript/si-component-map-2026-08-03.md
git diff --cached --name-only
git commit -m "docs(manuscript): SI-3 is rendered — 6-panel three-leg figure"
```

---

### Task 10: Close out spec §7's remaining fixes to the superseded E0 figure

**Files:**
- Modify: `analysis/mhb-optimizer-benchmark/make_panel.py:5` and its docstring

Spec §7 lists five number-integrity items. Four are already handled: the score/wall-clock
operating-point split lives in panel (c) (Task 4), the round-55 FASTA caveat is in
`sequences/README.md`, and the new generator reads only committed CSVs (Task 1's test). Two
cosmetic items remain against the old `unified_optimizer_mhb` figure, which SI-3 supersedes for
the manuscript but which stays in the repo as provenance E0.

- [ ] **Step 1: Reconcile the harness check-count and record the supersession**

In `analysis/mhb-optimizer-benchmark/make_panel.py`, replace line 5:

```python
Styled via the figure-style skill (apply_style + get_palette + save_figure → PNG+PDF
with the 18-check verification harness). 2x2 panels:
```

with:

```python
Styled via the figure-style skill (apply_style + get_palette + save_figure → PNG+PDF
with the figure-style verification harness). 2x2 panels:

SUPERSEDED for the manuscript by make_si3_panel.py (SI-3), which ships the budget
ladder alongside these bars as rule R6 requires. This figure is retained as
provenance E0. Its panel C pairs best-over-trajectory scores with run-total
wall-clock — two different operating points; use SI-3 panel (c) for any cost claim.
```

Rationale for not fixing the legend collisions: they sit in panels B and C of a figure no longer
destined for the manuscript, and panel B's x-axis is explicitly labelled non-comparable. Editing
them would churn a committed figure for no manuscript benefit.

- [ ] **Step 2: Verify nothing else claims a specific check count**

Run: `grep -rn "18-check\|17/17" analysis/mhb-optimizer-benchmark/`
Expected: the READMEs' historical "17/17" run records may remain (they record what a past run
reported); no source file should assert a fixed count.

- [ ] **Step 3: Confirm the old figure still renders**

Run: `python analysis/mhb-optimizer-benchmark/make_panel.py --combined analysis/mhb-optimizer-benchmark/sequences/combined_trajectories.csv --final analysis/mhb-optimizer-benchmark/sequences/final_scores.csv --ism-seeddist analysis/mhb-optimizer-benchmark/sequences/ism_seed_distribution.csv --out-png /tmp/e0_check.png`
Expected: `wrote /tmp/e0_check.png (+ .pdf)`. This also proves E0 is now regenerable from
committed CSVs, which it was not before the rescue.

- [ ] **Step 4: Commit**

```bash
git add analysis/mhb-optimizer-benchmark/make_panel.py
git diff --cached --name-only
git commit -m "docs(si3): mark the E0 figure superseded and drop the fixed check-count claim"
```

---

## Done-when (spec §9)

- [ ] `make_si3_panel.py` renders PNG + PDF from committed CSVs only, no absolute paths (Task 1 test enforces)
- [ ] figure-style harness passes with `halt_on_fail=True`; PDF text editable (Task 8)
- [ ] Every figure number traces to a CSV under `sequences/` (Tasks 2–7 read nothing else)
- [ ] A unit test asserts the rescued CSVs reproduce the six committed E0 scores (Task 1 row-count test + `tests/unit/test_optimizer_benchmark_harmonize.py`)
- [ ] All 7 caveats appear in the caption (Task 8 test enforces)
- [ ] SI-3 entry updated and both manuscript docs tracked (Task 9)
