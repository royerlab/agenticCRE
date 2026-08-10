#!/usr/bin/env python
"""SI-7: agent plan-quality evaluation — composed publication figure.

Renders the two-panel Figure S7 from the committed Tier-1 plan-quality scores.
CPU-only, no GPU, runs in seconds.

    panel a  stacked composition by difficulty: for each of the 3 plan axes
             x 3 difficulty tiers, a stacked bar of correct / wrong /
             not evaluable, as COUNTS (n = 3/6/6 per tier -- percentages
             alone would overstate the precision of such small tiers).
    panel b  per-target grid: 15 targets (rows) x 3 plan axes (columns),
             one cell per decision, square cells, grouped by difficulty.

Source data (committed, do NOT regenerate):
    analysis/eval-plan-quality/data/tier1_scores_corrected.csv
    15 rows, one per eval target; columns target_id, difficulty,
    oracle_score, objective_score, seed_strategy_score, oracle_detected, ...

WHY ``keep_default_na=False`` IS MANDATORY
------------------------------------------
The three score columns take the literal values ``correct`` / ``wrong`` /
``n/a``. The string ``"n/a"`` is in pandas' DEFAULT NA sentinel list, so a
plain ``pd.read_csv`` silently converts those five cells to ``NaN`` -- they
then vanish from ``value_counts()``, and every downstream count is computed
over 10 rows while looking like it was computed over 15. That exact bug is
what this figure corrects, so the reader is asserted against below:
``objective_score`` must contain the *string* ``"n/a"`` exactly five times.
``target_id`` is read as ``str`` too, or the zero-padded ids 01..09 are
coerced to integers 1..9.

WHY THREE CATEGORIES, NOT TWO
-----------------------------
An ``n/a`` cell is neither a failure nor a success -- it is NOT EVALUABLE.
On targets 10/11/12/14/15 the agent committed to the wrong *oracle*, which
makes the objective and seed axes unreachable: there is no defensible gold
objective for a prediction the wrong model was never going to make. Folding
``n/a`` into "wrong" would invent 10 failures that were never observed;
folding it into "correct" would invent 10 successes. Both would also destroy
the actual finding, which is structural rather than statistical: hard-target
failure is a SINGLE oracle-selection failure that GATES the two downstream
axes, not three independent failures. Hence three categories, with the
counts (n) shown per cell, nothing folded and nothing hidden. The neutral
grey reads as absence rather than as a third outcome.

Note the direct consequence, visible in both panels: ``wrong`` appears ONLY
in the oracle column. Every non-correct objective/seed cell is grey. Whenever
the oracle was right, the objective and seed were right too.

WHY node_f1 AND chain_completeness ARE NOT PLOTTED
--------------------------------------------------
Every run was strict plan-only with 0 tool calls (``tools_used`` is ``[]`` in
all 15 rows, asserted below). ``node_f1`` compares the plan's tool-call graph
against a gold graph, so under a prompt that FORBIDS tool calls it measures
"did the agent disobey the prompt" -- all 15 values are 0.0 and it is
uninformative about plan quality. Plotting it would imply a failure that is
really an artefact of the eval mode.

PROVENANCE OF THE SCORES
------------------------
Values are the corrected 2026-08 rescoring (commit a5cf39f, "score the
declared oracle, and retire CODA from the human golds"):
  * targets 07 and 08 -- ``oracle_detected`` corrected coda -> grelu; both
    remain ``correct``.
  * target 09 -- ``oracle_score`` corrected correct -> wrong (the plan
    declares CODA, which is deprecated and no longer a valid gold). This is
    the one genuine miss in the medium tier, and it is why medium oracle
    accuracy is 83.3% and not 100%.
Do not re-derive these from scripts/evaluation/score_plans.py; the committed
CSV is the record.

Run:
    module load anaconda && conda activate gReLu
    export LD_LIBRARY_PATH="$CONDA_PREFIX/lib:${LD_LIBRARY_PATH:-}"   # scipy
    python scripts/visualization/publication/plot_si7_plan_quality.py
"""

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
from matplotlib.colors import ListedColormap  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

# apply_style() sets figure.autolayout=True, which re-runs tight_layout on
# EVERY draw and silently overrides subplots_adjust. For a composed multi-panel
# figure the fix is to turn it off and use layout="constrained" instead, which
# is aspect-aware (panel b has a fixed 3:15 box) and reserves space for an
# "outside" figure legend. Must be set after apply_style(), before the figure.
plt.rcParams["figure.autolayout"] = False

# apply_style() sets pdf.fonttype/ps.fonttype = 42 but leaves svg.fonttype at
# its "path" default, which converts every glyph to an outline. The SVG is here
# specifically so the figure can be edited in Illustrator, and outlined glyphs
# are not text. "none" keeps <text> elements that reference the font family by
# name. (The si1 SVGs in this repo predate this and contain 0 <text> elements.)
plt.rcParams["svg.fonttype"] = "none"

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

REPO_ROOT = Path(__file__).resolve().parents[3]
DATA_PATH = REPO_ROOT / "analysis/eval-plan-quality/data/tier1_scores_corrected.csv"
OUT_DIR = REPO_ROOT / "analysis/eval-plan-quality/figures/si7-plan-quality"

# The three scored plan axes, in the order they appear left-to-right in BOTH
# panels. Display names are shared so the panels cross-reference cleanly.
PLAN_AXES = [
    ("oracle_score", "oracle"),
    ("objective_score", "objective"),
    ("seed_strategy_score", "seed strategy"),
]

DIFFICULTIES = ["easy", "medium", "hard"]

# Three categories, one colour map, identical across both panels.
#
# correct/wrong use the Wong blue-orange pair from the qualitative palette --
# the canonical colourblind-safe two-colour contrast. Deliberately NOT
# green/red, which is the worst possible choice for this comparison.
#
# "not evaluable" is a light neutral grey: it must read as ABSENCE of a
# measurement, not as a third outcome, so it carries the lowest chroma and the
# highest luminance of the three. Pure white was considered (the skill's
# white = no-data rule) but a white segment is invisible against a white
# figure background in the stacked bars of panel a, and the same map has to
# serve both panels.
_QUAL = get_palette(2)
CATEGORIES = [
    ("correct", "correct", _QUAL[0]),          # #036DEA blue
    ("wrong", "wrong", _QUAL[1]),              # #E6550D orange
    ("n/a", "not evaluable", "#DCDCDC"),       # neutral grey = absence
]
CAT_KEYS = [k for k, _, _ in CATEGORIES]
CAT_COLORS = {k: c for k, _, c in CATEGORIES}
CAT_LABELS = {k: lab for k, lab, _ in CATEGORIES}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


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


def save_all(fig, stem):
    """PNG + PDF via the verified helper, plus SVG for Illustrator."""
    thin_ticks(fig)
    save_figure(fig, str(OUT_DIR / f"{stem}.png"))
    svg = OUT_DIR / f"{stem}.svg"
    fig.savefig(svg, format="svg", bbox_inches="tight")
    print(f"Saved: {svg}")


def fmt_pct(x):
    """Whole percentages without a trailing .0; everything else to 1 dp."""
    return f"{x:.0f}%" if abs(x - round(x)) < 1e-9 else f"{x:.1f}%"


def load_scores():
    """Read the committed scores, preserving the literal "n/a" strings."""
    df = pd.read_csv(
        DATA_PATH,
        keep_default_na=False,  # see module docstring -- "n/a" must stay a string
        dtype={"target_id": str},  # keep the zero-padded ids 01..09
    )
    return df


def assert_ground_truth(df):
    """Fail loudly if the figure would report anything but the known result."""
    errs = []

    def check(cond, msg):
        if not cond:
            errs.append(msg)

    check(len(df) == 15, f"expected 15 targets, got {len(df)}")

    # The keep_default_na canary. If this trips, "n/a" was swallowed as NaN and
    # every count below is silently computed over 10 rows instead of 15.
    n_na = int((df["objective_score"] == "n/a").sum())
    check(
        n_na == 5,
        f'objective_score should contain the STRING "n/a" 5x, got {n_na} '
        "-- did read_csv lose keep_default_na=False?",
    )

    expected_counts = {
        "oracle_score": {"correct": 9, "wrong": 6, "n/a": 0},
        "objective_score": {"correct": 10, "wrong": 0, "n/a": 5},
        "seed_strategy_score": {"correct": 10, "wrong": 0, "n/a": 5},
    }
    for col, exp in expected_counts.items():
        got = {k: int((df[col] == k).sum()) for k in CAT_KEYS}
        check(got == exp, f"{col}: expected {exp}, got {got}")
        check(
            sum(got.values()) == len(df),
            f"{col}: categories {got} do not partition all {len(df)} rows "
            "-- an unexpected score value is present",
        )

    check(
        list(df["difficulty"].value_counts().reindex(DIFFICULTIES)) == [3, 6, 6],
        f"difficulty tiers should be 3/6/6, got "
        f"{dict(df['difficulty'].value_counts())}",
    )

    # Per-difficulty oracle accuracy over ALL targets in the tier (no n/a here).
    expected_oracle = {"easy": (3, 3, 100.0), "medium": (5, 6, 83.3), "hard": (1, 6, 16.7)}
    for tier, (k_exp, n_exp, pct_exp) in expected_oracle.items():
        sub = df[df["difficulty"] == tier]
        k = int((sub["oracle_score"] == "correct").sum())
        n = len(sub)
        pct = 100.0 * k / n
        check(
            (k, n) == (k_exp, n_exp) and abs(pct - pct_exp) < 0.1,
            f"oracle accuracy {tier}: expected {k_exp}/{n_exp} = {pct_exp}%, "
            f"got {k}/{n} = {pct:.1f}%",
        )

    # Justification for excluding node_f1 / chain_completeness from the figure.
    check(
        set(df["node_f1"].unique()) == {0.0},
        f"node_f1 should be 0.0 everywhere (strict plan-only, 0 tool calls), "
        f"got {sorted(df['node_f1'].unique())}",
    )
    check(
        set(df["tools_used"].unique()) == {"[]"},
        f"tools_used should be empty everywhere (strict plan-only), "
        f"got {sorted(df['tools_used'].unique())}",
    )

    if errs:
        raise SystemExit(
            "GROUND-TRUTH ASSERTIONS FAILED -- refusing to render:\n  - "
            + "\n  - ".join(errs)
        )
    print(f"ground truth OK: {len(df)} targets, "
          f"oracle 9 correct / 6 wrong, objective & seed 10 correct / 5 not evaluable, "
          f"oracle accuracy easy 100% (3/3), medium 83.3% (5/6), hard 16.7% (1/6)")


def difficulty_blocks(df):
    """Contiguous row-index blocks per difficulty, in file order."""
    blocks = []
    for tier in DIFFICULTIES:
        idx = [i for i, d in enumerate(df["difficulty"]) if d == tier]
        if idx != list(range(idx[0], idx[-1] + 1)):
            raise SystemExit(f"difficulty '{tier}' rows are not contiguous: {idx}")
        blocks.append((tier, idx[0], idx[-1]))
    return blocks


# ---------------------------------------------------------------------------
# Panel a — stacked composition by difficulty
# ---------------------------------------------------------------------------


def panel_a(df, axes):
    """One sub-axes per plan axis; three stacked bars (easy/medium/hard) each.

    Counts, not percentages: the tiers are n = 3/6/6 and a percentage of 3 is
    a misleading precision. Bar height therefore IS the tier size.
    """
    xs = range(len(DIFFICULTIES))

    for ax, (col, name) in zip(axes, PLAN_AXES):
        bottoms = [0.0] * len(DIFFICULTIES)
        for key in CAT_KEYS:
            counts = [
                int(((df["difficulty"] == t) & (df[col] == key)).sum())
                for t in DIFFICULTIES
            ]
            ax.bar(
                xs,
                counts,
                bottom=bottoms,
                width=0.55,
                color=CAT_COLORS[key],
                linewidth=0.0,
                label=CAT_LABELS[key],
                zorder=2,
            )
            bottoms = [b + c for b, c in zip(bottoms, counts)]

        # Annotate accuracy CONDITIONAL ON BEING EVALUABLE (correct / (correct
        # + wrong)), with the evaluable denominator spelled out. For the
        # objective and seed axes that denominator is the guard against
        # over-reading a 100%: "1/1" next to a five-sixths grey bar cannot be
        # mistaken for "6/6".
        for x, tier in zip(xs, DIFFICULTIES):
            sub = df[df["difficulty"] == tier]
            k = int((sub[col] == "correct").sum())
            m = int((sub[col] != "n/a").sum())
            total = len(sub)
            txt = f"{fmt_pct(100.0 * k / m)}\n{k}/{m}" if m else "n/a"
            ax.text(x, total + 0.22, txt, ha="center", va="bottom", fontsize=6,
                    linespacing=1.15)

        ax.set_title(name)
        ax.set_xticks(list(xs))
        ax.set_xticklabels(DIFFICULTIES)
        # Explicit ticks, never a Locator: a Locator recomputes between the
        # verification draw and the save draw and leaves a stale tick artist
        # rendering on top of the new one.
        ax.set_yticks([0, 2, 4, 6])
        # Just enough headroom for the two-line annotation over a 6-count bar.
        ax.set_ylim(0, 7.15)
        ax.set_xlim(-0.6, len(DIFFICULTIES) - 0.4)
        ax.tick_params(which="both", width=0.4, length=1.5)

    axes[0].set_ylabel("targets (count)")
    # sharex means one label satisfies all three sub-axes; three copies of the
    # same word would be redundant ink.
    axes[1].set_xlabel("target difficulty")


# ---------------------------------------------------------------------------
# Panel b — per-target decision grid
# ---------------------------------------------------------------------------


def panel_b(df, ax):
    """15 targets x 3 plan axes, one square cell per decision."""
    codes = [[CAT_KEYS.index(row[col]) for col, _ in PLAN_AXES]
             for _, row in df.iterrows()]

    cmap = ListedColormap([CAT_COLORS[k] for k in CAT_KEYS])
    # aspect="equal" -> the 3:15 box ratio is set by the data, not chosen.
    ax.imshow(codes, cmap=cmap, vmin=-0.5, vmax=len(CAT_KEYS) - 0.5,
              aspect="equal", interpolation="nearest", zorder=2)

    n_row, n_col = len(codes), len(PLAN_AXES)

    # Thin white cell separators so 15 same-coloured rows remain countable.
    # These are Line2D, not gridlines, so the no_gridlines check is unaffected.
    for r in range(1, n_row):
        ax.axhline(r - 0.5, color="white", linewidth=0.4, zorder=3)
    for c in range(1, n_col):
        ax.axvline(c - 0.5, color="white", linewidth=0.4, zorder=3)

    ax.set_yticks(range(n_row))
    ax.set_yticklabels(df["target_id"].tolist())
    ax.set_xticks(range(n_col))
    # rotation=90, not 45. Columns are one cell wide (~0.19 in), and a 45-deg
    # label projects cos(45)*len onto x, so "oracle"/"objective"/"seed strategy"
    # collide with each other (figure-style text_overlap WARN). Vertical labels
    # are one font-height wide and cannot collide.
    ax.set_xticklabels([name for _, name in PLAN_AXES], rotation=90,
                       ha="center", va="top")
    ax.set_xlabel("plan axis")
    ax.set_ylabel("eval target")
    # A categorical matrix needs no frame (cells bound themselves) and no tick
    # marks (labels are adjacent to their own row/column): both are non-data ink.
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.tick_params(which="both", length=0, width=0.4, pad=1.5)

    # Difficulty groups: bracket + label on the RIGHT, where there is figure
    # margin, so they never compete with the target-id row labels on the left.
    for tier, r0, r1 in difficulty_blocks(df):
        ax.plot([n_col - 0.36, n_col - 0.36], [r0 - 0.42, r1 + 0.42],
                color="0.35", linewidth=0.6, clip_on=False, zorder=4,
                solid_capstyle="butt")
        ax.text(n_col - 0.05, (r0 + r1) / 2.0, tier, rotation=90, fontsize=6,
                ha="center", va="center", color="0.25", clip_on=False)


# ---------------------------------------------------------------------------
# Composition
# ---------------------------------------------------------------------------


def build_figure(df):
    # 7.2 in = Nature Methods double column. Height is driven by panel b:
    # 15 square cells need a tall, narrow box (3:15), so the panels sit
    # side by side rather than stacked.
    fig = plt.figure(figsize=(7.2, 3.9), layout="constrained")
    gs = fig.add_gridspec(1, 2, width_ratios=[4.6, 1.0])

    gs_a = gs[0, 0].subgridspec(1, 3, wspace=0.16)
    ax_a0 = fig.add_subplot(gs_a[0, 0])
    axes_a = [ax_a0]
    for i in (1, 2):
        ax = fig.add_subplot(gs_a[0, i], sharex=ax_a0, sharey=ax_a0)
        ax.tick_params(labelleft=False)
        axes_a.append(ax)
    ax_b = fig.add_subplot(gs[0, 1])

    panel_a(df, axes_a)
    panel_b(df, ax_b)

    # One legend for both panels, outside the data area. "outside lower center"
    # makes the constrained-layout engine reserve the strip, so it can never
    # land on data.
    handles = [Patch(facecolor=CAT_COLORS[k], label=CAT_LABELS[k]) for k in CAT_KEYS]
    fig.legend(handles=handles, loc="outside lower center", ncol=len(CAT_KEYS),
               frameon=False, handlelength=1.1, handleheight=0.9,
               columnspacing=1.6, handletextpad=0.5)

    # Panel letters. 8pt bold is correct publication practice but deviates from
    # the 6pt body rule, so the figure-style font_sizes check reports a WARN on
    # exactly these two artists. That WARN is expected and accepted.
    for ax, letter, dx in ((axes_a[0], "a", -26), (ax_b, "b", -20)):
        ax.annotate(letter, xy=(0, 1), xycoords="axes fraction",
                    xytext=(dx, 11), textcoords="offset points",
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
