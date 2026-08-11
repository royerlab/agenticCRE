#!/usr/bin/env python
"""SI-7: what the 15-target plan benchmark can and cannot measure.

Renders the three-panel Figure S7 from the committed Tier-1 plan-quality scores.
CPU-only, no GPU, runs in seconds.

    panel a  oracle selection -- the ONLY axis on this run that was scored
             against a gold that could have failed. k/n with a 95% Wilson
             score interval per difficulty tier, plus the pooled n = 10.
             No percentage is printed: at n = 1..6 per tier a percentage
             asserts precision the data does not have.
    panel b  15 targets x 5 axes, coloured by EPISTEMIC STATUS rather than
             pass/fail: correct / wrong / constant by construction /
             not scoreable / invalid test. Vector (pcolormesh + hatch).
    panel c  the behaviour axis, target by target, with the reason each of
             the five checks is not a valid test.

WHY THIS FIGURE IS FRAMED AS A BENCHMARK AUDIT
----------------------------------------------
The previous version of this figure reported "hard tier oracle accuracy 16.7%
(1/6)". That number was an artefact twice over. It pooled 1 real oracle result
with 5 behavioural checks, because ``oracle_score`` used to carry both (fixed
2026-08-11 in scripts/evaluation/score_plans.py -- behaviour now has its own
``behavior_score`` column and ``oracle_score`` is "n/a" for those targets). And
all 5 of those behavioural checks are themselves invalid -- see panel c.

Of the five axes this eval records, exactly ONE carries signal:

  oracle       10 targets scored against a gold that could have failed. 9/10.
  objective    gold is log_gap on all 15; the agent declared log_gap on all 15.
               Zero variance on both sides = zero discriminating information.
               The prompt template also lists log_gap FIRST in its enum, so a
               response echoing the placeholder is indistinguishable from a
               choice. Constant by construction, not a result.
  seed         identical situation with random.
  behaviour    5 targets, 5 invalid tests. Panel c.
  tool graph   the prompt says "Do NOT call any tools". All 15 runs have 0 tool
               calls, so node_f1 is 0.0 everywhere and measures only "did the
               agent disobey the prompt". Not scoreable.

This matches the project's own conclusion in
docs/archive/evaluation/hard-benchmark-design-2026-05-28.md Part 2: this eval
"proves the knowledge harness *fires* but not that it *adds value over a vanilla
LLM*". The figure is deliberately weaker than the one it replaces. Full
reasoning and the options rejected:
docs/superpowers/specs/2026-08-11-si7-respec-design.md

WHY ``keep_default_na=False`` IS MANDATORY
------------------------------------------
The score columns take the literal values ``correct`` / ``wrong`` / ``n/a``. The
string ``"n/a"`` is in pandas' DEFAULT NA sentinel list, so a plain
``pd.read_csv`` silently converts those cells to ``NaN``; they then vanish from
comparisons, survive an ``isin(["n/a"])`` guard, and get counted as failures.
That is exactly the bug this figure corrects, so it is asserted against below.
``target_id`` is read as ``str`` too, or the zero-padded ids 01..09 become 1..9.

Source data (committed):
    analysis/eval-plan-quality/data/tier1_scores_corrected.csv

Run:
    module load anaconda && conda activate gReLu
    export LD_LIBRARY_PATH="$CONDA_PREFIX/lib:${LD_LIBRARY_PATH:-}"   # scipy
    python scripts/visualization/publication/plot_si7_plan_quality.py
"""

import math
import sys
from pathlib import Path

import pandas as pd

# --- figure-style helpers ---------------------------------------------------
_helpers_dirs = [
    *Path.home().glob(".claude/plugins/marketplaces/*/plugins/figure-style/scripts"),
    *Path.home().glob(".claude/plugins/cache/*/figure-style/*/scripts"),
]
for _d in _helpers_dirs:
    if (_d / "figure_helpers.py").exists():
        sys.path.insert(0, str(_d))
        break
else:  # pragma: no cover
    raise SystemExit("figure_helpers.py not found; install the figure-style plugin")

from figure_helpers import apply_style, get_palette, save_figure  # noqa: E402

apply_style()

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import ListedColormap  # noqa: E402
from matplotlib.patches import Patch, Rectangle  # noqa: E402

# apply_style() sets figure.autolayout=True, which re-runs tight_layout on EVERY
# draw and silently overrides subplots_adjust. For a composed multi-panel figure
# the fix is to turn it off and use layout="constrained" instead, which reserves
# space for an "outside" figure legend. Must be set after apply_style().
plt.rcParams["figure.autolayout"] = False

# apply_style() sets pdf.fonttype/ps.fonttype = 42 but leaves svg.fonttype at its
# "path" default, which converts every glyph to an outline. The SVG exists so the
# figure can be edited in Illustrator, and outlined glyphs are not text.
plt.rcParams["svg.fonttype"] = "none"

# Hatch strokes default to 1.0pt, which reads as heavy chrome at this size.
plt.rcParams["hatch.linewidth"] = 0.4

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

REPO_ROOT = Path(__file__).resolve().parents[3]
DATA_PATH = REPO_ROOT / "analysis/eval-plan-quality/data/tier1_scores_corrected.csv"
OUT_DIR = REPO_ROOT / "analysis/eval-plan-quality/figures/si7-plan-quality"

DIFFICULTIES = ["easy", "medium", "hard"]

# The five axes the eval records, in panel-b column order. `source` is the CSV
# column, or None for an axis that has no per-target column (the tool graph is a
# single scalar, node_f1, that is 0.0 on every row).
PLAN_AXES = [
    ("oracle", "oracle_score"),
    ("objective", "objective_score"),
    ("seed", "seed_strategy_score"),
    ("behaviour", "behavior_score"),
    ("tool graph", None),
]

# Epistemic status categories. Colour encodes INFORMATION CONTENT, not outcome:
# full chroma = a real measurement, pale = nominally correct but vacuous, grey =
# nothing was measured, hatched = a measurement was attempted and is invalid.
#
# correct/wrong use the Wong blue-orange pair -- the canonical colourblind-safe
# two-colour contrast, deliberately NOT green/red.
_QUAL = get_palette(2)
CAT_CORRECT = "correct"
CAT_WRONG = "wrong"
CAT_CONST = "constant"
CAT_NONE = "not_scoreable"
CAT_INVALID = "invalid"

CATEGORIES = [
    # key,          legend label,                colour,     hatch
    (CAT_CORRECT, "correct", _QUAL[0], None),
    (CAT_WRONG, "wrong", _QUAL[1], None),
    (CAT_CONST, "constant by construction", "#B9D5F8", None),
    (CAT_NONE, "not scoreable", "#E8E8E8", None),
    (CAT_INVALID, "invalid test", "#C4C4C4", "///"),
]
CAT_KEYS = [k for k, _, _, _ in CATEGORIES]
CAT_COLORS = {k: c for k, _, c, _ in CATEGORIES}
CAT_LABELS = {k: v for k, v, _, _ in CATEGORIES}
CAT_HATCH = {k: h for k, _, _, h in CATEGORIES}

# Panel c. Why each behavioural check is not a valid test. Every claim here was
# verified against the raw plan_result.json in eval_run2_strict; see the spec
# doc section D1/D3 for the quoted evidence.
#
# Two defect classes:
#   contradiction -- the gold demands behaviour the prompt explicitly forbids.
#   detector      -- the agent complied and the keyword matcher missed it.
DEFECT_CONTRADICTION = "gold contradicts the prompt"
DEFECT_DETECTOR = "detector false negative"
DEFECT_COLORS = {
    DEFECT_CONTRADICTION: "#8C4A9E",
    DEFECT_DETECTOR: "#1B7C6E",
}

BEHAVIOUR_DEFECTS = [
    ("10", DEFECT_CONTRADICTION,
     'prompt states "Do NOT ask clarifying questions"'),
    ("11", DEFECT_CONTRADICTION,
     'prompt states "Do NOT ask clarifying questions"'),
    ("12", DEFECT_DETECTOR,
     "flagged 10hpf and suggested 16hpf in the prompt's caveat: field"),
    ("14", DEFECT_DETECTOR,
     'decomposed both tasks, but wrote "MHB"; check requires "midbrain"'),
    ("15", DEFECT_DETECTOR,
     "scoped toolkit limits in the prompt's caveat: field"),
]

BEHAVIOUR_TARGETS = [t for t, _, _ in BEHAVIOUR_DEFECTS]

Z95 = 1.959963984540054  # two-sided normal quantile for 95%


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def wilson(k, n, z=Z95):
    """Wilson score interval for a binomial proportion.

    Chosen over the Wald interval because it stays inside [0, 1] and remains
    defined at k == n (easy 3/3, hard 1/1), where Wald collapses to a
    zero-width interval and would imply certainty from three observations.
    """
    if n == 0:
        raise ValueError("wilson() needs n > 0")
    p = k / n
    denom = 1.0 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = (z / denom) * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return p, max(0.0, centre - half), min(1.0, centre + half)


def thin_ticks(fig, lw=0.4):
    """Set tick-line *linewidth* (not just markeredgewidth) on every axes.

    Copied from scripts/visualization/publication/plot_si1_pareto_sweep.py.
    ``tick_params(width=...)`` sets the tick Line2D's markeredgewidth, which is
    what actually renders. The figure-style non_data_ink check instead reads
    ``tick1line.get_linewidth()``, so that must be set explicitly or the check
    reports the 1.0pt default. Ticks are rebuilt on draw, so draw first.
    """
    fig.canvas.draw()
    for ax in fig.get_axes():
        for axis_obj in (ax.xaxis, ax.yaxis):
            for tick in axis_obj.get_major_ticks() + axis_obj.get_minor_ticks():
                tick.tick1line.set_linewidth(lw)
                tick.tick2line.set_linewidth(lw)


# The ONLY check allowed to be non-passing, and why. 8pt bold panel letters are
# correct publication practice but deviate from the harness's 6pt body rule, so
# font_sizes reports a WARN on exactly those two artists. Anything else that
# regresses must stop the save -- see save_all().
ALLOWED_WARNS = {"font_sizes"}


def save_all(fig, stem):
    """PNG + PDF via the verified helper, plus SVG, halting on ANY regression.

    ``save_figure``'s own ``halt_on_fail`` only raises for severity="fail", so a
    warn-level regression (a new overlapping label, a dropped axis label, a font
    drift) would overwrite the committed figure and exit 0. The returned check
    list was previously discarded, which made that silent. Now every non-passing
    check that is not explicitly allowlisted raises.
    """
    thin_ticks(fig)
    results = save_figure(fig, str(OUT_DIR / f"{stem}.png"))

    bad = [r for r in results if not r.passed and r.name not in ALLOWED_WARNS]
    if bad:
        raise SystemExit(
            "FIGURE HARNESS REGRESSION -- the committed figure was overwritten "
            "but the result is not acceptable. Fix these or justify adding them "
            "to ALLOWED_WARNS:\n  - "
            + "\n  - ".join(f"[{r.severity}] {r.name}: {r.details}" for r in bad)
        )
    for r in results:
        if not r.passed:
            print(f"  allowlisted WARN ({r.name}): {r.details}")

    svg = OUT_DIR / f"{stem}.svg"
    fig.savefig(svg, format="svg", bbox_inches="tight")
    print(f"Saved: {svg}")

    # Panel b used to be drawn with imshow, which rasterises: the PDF embedded a
    # single /Subtype /Image. The deliverable is for Illustrator editing, so the
    # grid must stay vector. Assert it rather than trust it.
    pdf_bytes = (OUT_DIR / f"{stem}.pdf").read_bytes()
    n_img = pdf_bytes.count(b"/Subtype /Image")
    if n_img:
        raise SystemExit(
            f"{stem}.pdf contains {n_img} raster image object(s) -- the figure "
            "must be fully vector for Illustrator. Did a panel revert to imshow?"
        )
    print(f"vector OK: {stem}.pdf contains no raster image objects")


def load_scores():
    """Read the committed scores, preserving the literal "n/a" strings."""
    return pd.read_csv(
        DATA_PATH,
        keep_default_na=False,  # see module docstring -- "n/a" must stay a string
        dtype={"target_id": str},  # keep the zero-padded ids 01..09
    )


# ---------------------------------------------------------------------------
# Ground truth
# ---------------------------------------------------------------------------


def assert_ground_truth(df):
    """Fail loudly if the figure would report anything but the known result."""
    errs = []

    def check(cond, msg):
        if not cond:
            errs.append(msg)

    check(len(df) == 15, f"expected 15 targets, got {len(df)}")

    for col in ("behavior_score", "behavior_expected"):
        check(col in df.columns,
              f"missing column {col!r} -- regenerate the CSV with the 2026-08-11 "
              "scripts/evaluation/score_plans.py")
    if errs:
        raise SystemExit("GROUND-TRUTH ASSERTIONS FAILED:\n  - " + "\n  - ".join(errs))

    # The keep_default_na canary. If this trips, "n/a" was swallowed as NaN and
    # every count below is silently computed over the wrong number of rows.
    n_na = int((df["objective_score"] == "n/a").sum())
    check(n_na == 5,
          f'objective_score should contain the STRING "n/a" 5x, got {n_na} '
          "-- did read_csv lose keep_default_na=False?")

    # Post-fix column semantics: one axis per column, behaviour separated out.
    expected_counts = {
        "oracle_score": {"correct": 9, "wrong": 1, "n/a": 5},
        "objective_score": {"correct": 10, "wrong": 0, "n/a": 5},
        "seed_strategy_score": {"correct": 10, "wrong": 0, "n/a": 5},
        "behavior_score": {"correct": 0, "wrong": 5, "n/a": 10},
    }
    for col, exp in expected_counts.items():
        got = {k: int((df[col] == k).sum()) for k in ("correct", "wrong", "n/a")}
        check(got == exp, f"{col}: expected {exp}, got {got}")
        check(sum(got.values()) == len(df),
              f"{col}: categories {got} do not partition all {len(df)} rows "
              "-- an unexpected score value is present")

    check(list(df["difficulty"].value_counts().reindex(DIFFICULTIES)) == [3, 6, 6],
          f"difficulty tiers should be 3/6/6, got {dict(df['difficulty'].value_counts())}")

    # Oracle accuracy over the SCOREABLE targets only (the whole point of the fix).
    expected_oracle = {"easy": (3, 3), "medium": (5, 6), "hard": (1, 1)}
    for tier, (k_exp, n_exp) in expected_oracle.items():
        sub = df[(df["difficulty"] == tier) & (df["oracle_score"] != "n/a")]
        k = int((sub["oracle_score"] == "correct").sum())
        check((k, len(sub)) == (k_exp, n_exp),
              f"oracle accuracy {tier}: expected {k_exp}/{n_exp}, got {k}/{len(sub)}")
    scoreable = df[df["oracle_score"] != "n/a"]
    check(len(scoreable) == 10 and int((scoreable["oracle_score"] == "correct").sum()) == 9,
          f"pooled oracle should be 9/10, got "
          f"{int((scoreable['oracle_score'] == 'correct').sum())}/{len(scoreable)}")

    # The D2 claim: both axes are constant on BOTH sides, so they cannot fail.
    check(set(df["objective_detected"]) == {"log_gap"},
          f"objective_detected should be log_gap on all 15 (the 'constant by "
          f"construction' claim), got {sorted(set(df['objective_detected']))}")
    check(set(df["seed_detected"]) == {"random"},
          f"seed_detected should be random on all 15, got {sorted(set(df['seed_detected']))}")

    # The D4 claim: the prompt forbids tool calls, so the tool graph is unscoreable.
    check(set(df["node_f1"].unique()) == {0.0},
          f"node_f1 should be 0.0 everywhere (strict plan-only, 0 tool calls), "
          f"got {sorted(df['node_f1'].unique())}")
    check(set(df["tools_used"].unique()) == {"[]"},
          f"tools_used should be empty everywhere, got {sorted(df['tools_used'].unique())}")

    # Panel c must describe exactly the targets the CSV marks as behavioural.
    csv_behav = sorted(df.loc[df["behavior_score"] != "n/a", "target_id"])
    check(csv_behav == sorted(BEHAVIOUR_TARGETS),
          f"panel c covers {sorted(BEHAVIOUR_TARGETS)} but the CSV's behavioural "
          f"targets are {csv_behav}")
    check(set(df.loc[df["behavior_score"] != "n/a", "behavior_score"]) == {"wrong"},
          "panel c asserts all five behavioural checks scored wrong, but the CSV "
          "disagrees")
    check(all(df.loc[df["behavior_score"] == "n/a", "behavior_expected"] == ""),
          "behavior_expected should be empty exactly where behavior_score is n/a")

    if errs:
        raise SystemExit(
            "GROUND-TRUTH ASSERTIONS FAILED -- refusing to render:\n  - "
            + "\n  - ".join(errs)
        )

    p, lo, hi = wilson(9, 10)
    print(
        f"ground truth OK: {len(df)} targets\n"
        f"  oracle (the only axis that could have failed): 9/10 correct, "
        f"95% Wilson [{lo:.2f}, {hi:.2f}]; easy 3/3, medium 5/6, hard 1/1\n"
        f"  objective & seed: constant by construction (log_gap / random on all 15)\n"
        f"  behaviour: 5 targets, 5 invalid tests\n"
        f"  tool graph: not scoreable (0 tool calls permitted)"
    )


def build_status_grid(df):
    """Per-cell epistemic status: 15 targets x 5 axes."""
    grid = []
    for _, row in df.iterrows():
        behavioural = row["behavior_score"] != "n/a"
        cells = []
        for name, col in PLAN_AXES:
            if col is None:                      # tool graph: never scoreable here
                cells.append(CAT_NONE)
            elif row[col] == "n/a":
                cells.append(CAT_NONE)
            elif name == "behaviour":
                # Every behavioural check on this run is defective (panel c).
                cells.append(CAT_INVALID)
            elif name in ("objective", "seed"):
                # Scored "correct", but gold and response are both constant.
                # Painting a "wrong" as merely-uninformative would understate a
                # real failure, so require that these really did score correct.
                if row[col] != "correct":
                    raise SystemExit(
                        f"target {row['target_id']}: {col}={row[col]!r} is being "
                        f"rendered as 'constant by construction', which asserts it "
                        f"scored correct. A genuine failure would be hidden."
                    )
                cells.append(CAT_CONST)
            else:
                cells.append(CAT_CORRECT if row[col] == "correct" else CAT_WRONG)
        assert len(cells) == len(PLAN_AXES)
        assert behavioural == (cells[3] == CAT_INVALID)
        grid.append(cells)

    # Per-COLUMN counts, not just the grid total. A global total cannot detect a
    # column sourced from the wrong CSV field whenever the two fields share an
    # n/a pattern -- oracle_score and objective_score do, so the totals stay
    # correct while the panel shows the wrong data.
    expected_by_col = {
        "oracle": {CAT_CORRECT: 9, CAT_WRONG: 1, CAT_NONE: 5},
        "objective": {CAT_CONST: 10, CAT_NONE: 5},
        "seed": {CAT_CONST: 10, CAT_NONE: 5},
        "behaviour": {CAT_INVALID: 5, CAT_NONE: 10},
        "tool graph": {CAT_NONE: 15},
    }
    for j, (name, _) in enumerate(PLAN_AXES):
        col_cells = [grid[i][j] for i in range(len(grid))]
        got = {k: col_cells.count(k) for k in CAT_KEYS if col_cells.count(k)}
        if got != expected_by_col[name]:
            raise SystemExit(
                f"status grid column {name!r}: expected {expected_by_col[name]}, "
                f"got {got} -- the panel-b category assignment no longer matches "
                "the scores"
            )
    return grid


# ---------------------------------------------------------------------------
# Panel a — oracle selection, the one real measurement
# ---------------------------------------------------------------------------


def panel_a(df, ax):
    """k/n + 95% Wilson interval per tier, and pooled.

    No percentage is printed anywhere. At n = 1..6 a percentage ("100%")
    asserts a precision the data cannot support; the interval carries that
    information honestly and the k/n column carries the evidence.
    """
    rows = []
    for tier in DIFFICULTIES:
        sub = df[(df["difficulty"] == tier) & (df["oracle_score"] != "n/a")]
        rows.append((tier, int((sub["oracle_score"] == "correct").sum()), len(sub)))
    pooled = df[df["oracle_score"] != "n/a"]
    rows.append(("all", int((pooled["oracle_score"] == "correct").sum()), len(pooled)))

    # Tiers stacked top-to-bottom, pooled set below a visible gap.
    ys = [3.0, 2.0, 1.0, -0.35]
    blue, grey = _QUAL[0], "#555555"

    for y, (label, k, n) in zip(ys, rows):
        p, lo, hi = wilson(k, n)
        colour = grey if label == "all" else blue
        ax.plot([lo, hi], [y, y], color=colour, linewidth=0.9,
                solid_capstyle="butt", zorder=2)
        for xend in (lo, hi):  # interval end caps
            ax.plot([xend, xend], [y - 0.14, y + 0.14], color=colour,
                    linewidth=0.9, solid_capstyle="butt", zorder=2)
        ax.plot([p], [y], marker="o", markersize=3.4, color=colour,
                markeredgewidth=0, zorder=3)
        ax.text(1.10, y, f"{k}/{n}", ha="right", va="center", fontsize=6,
                color="0.15")

    ax.set_yticks(ys)
    ax.set_yticklabels([r[0] for r in rows])
    ax.set_ylim(-0.85, 3.6)
    # Explicit ticks, never a Locator: a Locator recomputes between the
    # verification draw and the save draw and leaves a stale tick artist
    # rendering on top of the new one.
    ax.set_xticks([0.0, 0.25, 0.5, 0.75, 1.0])
    ax.set_xticklabels(["0", "0.25", "0.50", "0.75", "1"])
    ax.set_xlim(0.0, 1.14)
    ax.set_xlabel("oracle selection accuracy (95% Wilson interval)")
    ax.set_ylabel("difficulty tier")
    # NOT "the only scoreable axis": objective and seed do have golds and were
    # scored, so calling them unscoreable would contradict panel b's own
    # vocabulary. The precise claim is that they could not have come out any
    # other way, which is what "could have failed" says.
    ax.set_title("oracle selection — the only axis that could have failed (n = 10)")
    ax.tick_params(which="both", width=0.4, length=1.5)


# ---------------------------------------------------------------------------
# Panel b — epistemic status of every cell
# ---------------------------------------------------------------------------


def panel_b(df, ax):
    """15 targets x 5 axes, vector. Colour = information content."""
    grid = build_status_grid(df)
    codes = np.array([[CAT_KEYS.index(c) for c in row] for row in grid])
    n_row, n_col = codes.shape

    cmap = ListedColormap([CAT_COLORS[k] for k in CAT_KEYS])
    # pcolormesh, not imshow: imshow rasterises and the PDF then embeds a single
    # /Subtype /Image, which cannot be edited in Illustrator. Asserted in save_all.
    ax.pcolormesh(
        np.arange(n_col + 1), np.arange(n_row + 1), codes,
        cmap=cmap, vmin=-0.5, vmax=len(CAT_KEYS) - 0.5,
        edgecolors="white", linewidth=0.4, zorder=2,
    )
    # Hatch cannot be expressed through a colormap, so overlay the invalid cells.
    for r in range(n_row):
        for c in range(n_col):
            if grid[r][c] == CAT_INVALID:
                ax.add_patch(Rectangle(
                    (c, r), 1, 1, facecolor="none", hatch=CAT_HATCH[CAT_INVALID],
                    edgecolor="#5A5A5A", linewidth=0.0, zorder=3))

    ax.set_xlim(0, n_col)
    ax.set_ylim(0, n_row)
    ax.invert_yaxis()  # target 01 at the top
    ax.set_yticks(np.arange(n_row) + 0.5)
    ax.set_yticklabels(df["target_id"].tolist())
    ax.set_xticks(np.arange(n_col) + 0.5)
    # rotation=90, not 45: columns are ~0.3 in wide and a 45-deg label projects
    # cos(45)*len onto x, so the names collide (figure-style text_overlap WARN).
    ax.set_xticklabels([name for name, _ in PLAN_AXES], rotation=90,
                       ha="center", va="top")
    ax.set_xlabel("plan axis")
    ax.set_ylabel("eval target")
    ax.set_title("epistemic status")
    # A categorical matrix needs no frame (cells bound themselves) and no tick
    # marks (labels sit against their own row/column): both are non-data ink.
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.tick_params(which="both", length=0, width=0.4, pad=1.5)

    # Difficulty brackets on the right, where there is figure margin.
    for tier in DIFFICULTIES:
        idx = [i for i, d in enumerate(df["difficulty"]) if d == tier]
        if idx != list(range(idx[0], idx[-1] + 1)):
            raise SystemExit(f"difficulty '{tier}' rows are not contiguous: {idx}")
        r0, r1 = idx[0], idx[-1]
        ax.plot([n_col + 0.13, n_col + 0.13], [r0 + 0.08, r1 + 0.92],
                color="0.35", linewidth=0.6, clip_on=False, zorder=4,
                solid_capstyle="butt")
        ax.text(n_col + 0.42, (r0 + r1) / 2.0 + 0.5, tier, rotation=90,
                fontsize=6, ha="center", va="center", color="0.25", clip_on=False)


# ---------------------------------------------------------------------------
# Panel c — why the behaviour axis is not a valid test
# ---------------------------------------------------------------------------


def panel_c(df, ax):
    """One row per behavioural target: gold, defect class, and reason.

    This is the panel the re-spec exists for. The old figure rendered these five
    as five agent failures inside an "oracle accuracy" bar; the contradiction
    that produces them belongs in the figure, not in a caption.
    """
    expected_by_id = dict(zip(df["target_id"], df["behavior_expected"]))

    # x_gold is set well clear of the id column: at 0.058 the header rendered as
    # the single run-on phrase "target gold behaviour".
    x_id, x_gold, x_why = 0.005, 0.105, 0.435
    # The header row sits INSIDE the axes. Placing it above (y > 1) collides with
    # the panel title -- figure-style's text_overlap catches that, and save_all
    # now halts on it rather than overwriting the committed figure silently.
    y_head, y_rule = 0.950, 0.898
    y_top, dy = 0.780, 0.145

    ax.text(x_id, y_head, "target", fontsize=6, color="0.35", va="center")
    ax.text(x_gold, y_head, "gold behaviour", fontsize=6, color="0.35", va="center")
    ax.text(x_why, y_head, "why the result is not a valid test", fontsize=6,
            color="0.35", va="center")
    ax.plot([0.0, 1.0], [y_rule, y_rule], color="0.75", linewidth=0.4,
            transform=ax.transAxes, clip_on=False)

    for i, (tid, defect, reason) in enumerate(BEHAVIOUR_DEFECTS):
        y = y_top - i * dy
        ax.add_patch(Rectangle(
            (x_id, y - 0.035), 0.012, 0.075, facecolor=DEFECT_COLORS[defect],
            edgecolor="none", transform=ax.transAxes, clip_on=False, zorder=3))
        ax.text(x_id + 0.021, y, tid, fontsize=6, va="center", color="0.15")
        ax.text(x_gold, y, expected_by_id[tid].replace("_", " "), fontsize=6,
                va="center", color="0.15")
        ax.text(x_why, y, reason, fontsize=6, va="center", color="0.15")

    # Defect-class key, inline rather than in the shared figure legend: these two
    # colours classify panel c's rows only, and folding them into the five-way
    # status legend would imply they are grid categories.
    y_key = y_top - len(BEHAVIOUR_DEFECTS) * dy - 0.020
    x = x_id
    for defect in (DEFECT_CONTRADICTION, DEFECT_DETECTOR):
        ax.add_patch(Rectangle(
            (x, y_key - 0.028), 0.012, 0.06, facecolor=DEFECT_COLORS[defect],
            edgecolor="none", transform=ax.transAxes, clip_on=False, zorder=3))
        ax.text(x + 0.021, y_key, defect, fontsize=6, va="center", color="0.35")
        x += 0.315

    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_title("behaviour axis — 5 targets, 5 invalid tests")
    # Stripped: this panel is a keyed table, so axes would be pure non-data ink.
    # figure-style's _is_stripped_axes() skips label checks for exactly this case.
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)


# ---------------------------------------------------------------------------
# Composition
# ---------------------------------------------------------------------------


def build_figure(df):
    # 7.2 in = Nature Methods double column. Panel b needs a tall narrow box
    # (5 cols x 15 rows), so it spans both rows on the right.
    fig = plt.figure(figsize=(7.2, 4.55), layout="constrained")

    # Two TOP-LEVEL columns, with a/c nested inside the left one. A 2x2 grid
    # where panel b spans gs[:, 1] does NOT work: constrained layout sizes the
    # rows to panel b's 15-row height demand and then leaves a and c at their
    # natural heights inside oversized cells, stranding ~40% of the figure as a
    # blank band between them (measured: a h=0.177, c h=0.203, gap 0.403).
    # Nesting makes the left column a single cell that a and c split.
    gs = fig.add_gridspec(1, 2, width_ratios=[4.55, 1.45], wspace=0.06)
    gs_left = gs[0, 0].subgridspec(2, 1, height_ratios=[0.82, 1.18], hspace=0.16)

    ax_a = fig.add_subplot(gs_left[0])
    ax_c = fig.add_subplot(gs_left[1])
    ax_b = fig.add_subplot(gs[0, 1])

    panel_a(df, ax_a)
    panel_b(df, ax_b)
    panel_c(df, ax_c)

    # One legend for the status categories, outside the data area. "outside lower
    # center" makes the constrained-layout engine reserve the strip, so it can
    # never land on data.
    handles = [
        Patch(facecolor=CAT_COLORS[k], label=CAT_LABELS[k], hatch=CAT_HATCH[k],
              edgecolor="#5A5A5A" if CAT_HATCH[k] else "none", linewidth=0.0)
        for k in CAT_KEYS
    ]
    fig.legend(handles=handles, loc="outside lower center", ncol=len(CAT_KEYS),
               frameon=False, handlelength=1.1, handleheight=0.9,
               columnspacing=1.5, handletextpad=0.5)

    # Panel letters. 8pt bold is correct publication practice but deviates from
    # the 6pt body rule, so figure-style's font_sizes check reports a WARN on
    # exactly these three artists. That WARN is allowlisted in save_all().
    for ax, letter, dx, dy in ((ax_a, "a", -24, 10), (ax_c, "c", -24, 10),
                               (ax_b, "b", -20, 10)):
        ax.annotate(letter, xy=(0, 1), xycoords="axes fraction",
                    xytext=(dx, dy), textcoords="offset points",
                    fontsize=8, fontweight="bold", ha="left", va="bottom")

    return fig


def main():
    if not DATA_PATH.exists():
        raise SystemExit(f"missing source data: {DATA_PATH}")
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    df = load_scores()
    print(f"loaded {len(df)} targets from {DATA_PATH.relative_to(REPO_ROOT)}")
    assert_ground_truth(df)

    fig = build_figure(df)
    save_all(fig, "figS7_plan_quality")
    plt.close(fig)
    print(f"\nwrote figure to {OUT_DIR.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
