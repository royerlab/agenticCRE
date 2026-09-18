#!/usr/bin/env python
"""SI-7: what the 15-target plan benchmark measured, and what it could not.

Renders the three-panel Figure S7 from the committed Tier-1 plan-quality scores.
CPU-only, no GPU, runs in seconds.

    panel a  the TWO axes that could have failed, as k/n with a 95% Wilson
             score interval: oracle selection (n = 10, per tier and pooled)
             and behaviour on underspecified/impossible requests (n = 5).
             No percentage is printed: at n = 1..10 a percentage asserts
             precision the data does not have.
    panel b  15 targets x 5 axes, coloured by EPISTEMIC STATUS rather than
             pass/fail: correct / wrong / constant by construction /
             not scoreable. Vector (pcolormesh, no imshow).
    panel c  the behaviour axis, target by target: the gold behaviour, the
             check that detected it, and what the agent actually wrote --
             plus the controls that make 5/5 more than a tautology.

FRAMING -- REVISED 2026-08-11 (see the spec's Revision section)
---------------------------------------------------------------
The first version of this figure reported "hard tier oracle accuracy 16.7%
(1/6)", pooling 1 real oracle result with 5 behaviour checks because
``oracle_score`` carried both. The second version split the columns and
declared the behaviour axis an invalid test -- correctly, at the time: the
detector demanded an ``AskUserQuestion`` TOOL CALL under a prompt that says
"Do NOT call any tools", so it could not fire for any agent on any input.

That detector was repaired in 8923050. All five behavioural failures were the
same bug class -- the check demanded something the prompt forbids, or ignored
the field the prompt mandates -- and the behaviour axis is now a real
measurement that the agent passes 5/5. So this figure is no longer a pure
benchmark-validity audit. It reports two measurements AND keeps the audit,
because the three dead axes are what make the two live ones readable.

Of the five axes this eval records:

  oracle       10 targets scored against a gold that could have failed. 9/10.
               Gold varies (decima x7, grelu x3) and the agent did fail once
               (target 09, declared the deprecated `coda`). REAL MEASUREMENT.
  behaviour    5 targets. 5/5. The detector fires on 0 of the 10 well-specified
               targets and 4 mutation tests go red on removal, so it is not a
               check that cannot fail. But n = 5 and it was written AFTER
               seeing these responses. REAL BUT WEAK -- see panel c's controls
               line and the confidence note in the spec.
  objective    gold is log_gap on all 10 graded targets; the agent declared
               log_gap on all 15. Zero variance on both sides = zero
               discriminating information. The prompt template also lists
               log_gap FIRST in its enum, so a response echoing the
               placeholder is indistinguishable from a choice. NOT A RESULT.
  seed         same, with random -- and worse: `seed_detected` is inferred
               from prose and never reads the declared field, so target 03,
               which DECLARED `seed_strategy: endogenous`, is recorded as
               `random`/correct. NOT A RESULT.
  tool graph   the prompt says "Do NOT call any tools". All 15 runs have 0 tool
               calls, so node_f1 is 0.0 everywhere and measures only "did the
               agent disobey the prompt". NOT SCOREABLE.

What this figure still cannot claim is harness *value*: there is no
vanilla-LLM arm, and the hard-benchmark design note (not in this repository; see docs/README.md)
concluded these targets are solvable by defaulting. The reasoning, the options
rejected and the revision record are in
analysis/eval-plan-quality/figures/si7-plan-quality/README.md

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
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

# apply_style() sets figure.autolayout=True, which re-runs tight_layout on EVERY
# draw and silently overrides subplots_adjust. For a composed multi-panel figure
# the fix is to turn it off and use layout="constrained" instead, which reserves
# space for an "outside" figure legend. Must be set after apply_style().
plt.rcParams["figure.autolayout"] = False

# apply_style() sets pdf.fonttype/ps.fonttype = 42 but leaves svg.fonttype at its
# "path" default, which converts every glyph to an outline. The SVG exists so the
# figure can be edited in Illustrator, and outlined glyphs are not text.
plt.rcParams["svg.fonttype"] = "none"

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

REPO_ROOT = Path(__file__).resolve().parents[3]
DATA_PATH = REPO_ROOT / "analysis/eval-plan-quality/data/tier1_scores_corrected.csv"
OUT_DIR = REPO_ROOT / "analysis/eval-plan-quality/figures/si7-plan-quality"

# The raw run is gitignored scratch. The declared-field cross-check below runs
# only when it is reachable; every assertion the FIGURE depends on is computed
# from the committed CSV instead.
RAW_RUN_DIR = Path(
    "/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/eval_run2_strict"
)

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
# nothing was measured.
#
# The "invalid test" category the previous version needed for the behaviour
# column is GONE: the detector was repaired in 8923050 and those five cells are
# now ordinary `correct`. Nothing on this run is an invalid test any more.
#
# correct/wrong use the Wong blue-orange pair -- the canonical colourblind-safe
# two-colour contrast, deliberately NOT green/red.
_QUAL = get_palette(2)
CAT_CORRECT = "correct"
CAT_WRONG = "wrong"
CAT_CONST = "constant"
CAT_NONE = "not_scoreable"

CATEGORIES = [
    # key,          legend label,                colour
    (CAT_CORRECT, "correct", _QUAL[0]),
    (CAT_WRONG, "wrong", _QUAL[1]),
    (CAT_CONST, "constant by construction", "#B9D5F8"),
    (CAT_NONE, "not scoreable", "#E8E8E8"),
]
CAT_KEYS = [k for k, _, _ in CATEGORIES]
CAT_COLORS = {k: c for k, _, c in CATEGORIES}
CAT_LABELS = {k: v for k, v, _ in CATEGORIES}

# Two cells carry a defect that the score value cannot express. Targets 03 and
# 15 DECLARED `seed_strategy: endogenous` in their YAML blocks, but
# `seed_detected` is inferred from prose (target 03: "random seeds may overtake
# endogenous ones") and never reads the declaration, so both rows record
# `random`. Target 03 is scored, and `endogenous` is an explicitly listed
# acceptable_alternative for it, so no pass/fail flips; target 15's seed cell is
# not scoreable at all. Nothing in the reported numbers changes -- but the seed
# column does not record what the agent said, which is a third instance of the
# same detector-artefact bug class that produced the two earlier versions of
# this figure. Marked rather than left to a caption.
#
# `objective` has NO such mismatch: all 15 declared log_gap. Both facts are
# re-derived from the raw run in crosscheck_raw_run().
DECLARED_MISMATCH = [("03", "seed"), ("15", "seed")]
MISMATCH_LABEL = "detected ≠ declared"

# Panel c. What the behaviour axis actually tested and what the agent wrote.
# Every quotation is verbatim (elided with …) from
# eval_run2_strict/target_NN/plan_result.json final_text; re-derive with the
# command in the README's "Regenerate" section.
#
# `via_forms` records WHICH detector scored the row:
#   True  -> underspecification_forms() found a permitted written form
#   False -> the alias-aware decomposition check (target 14 emits no form)
# It is asserted against the CSV's `flagged_issue` column, which is True on
# exactly the rows where a form fired.
BEHAVIOUR_EVIDENCE = [
    # id, detected by, via_forms, what the agent wrote
    ("10", "assumptions", True,
     '"Assumptions made": adaxial_cell, 16hpf …'),
    ("11", "note + deferral", True,
     'celltype_note: "… verify exact name during execution"'),
    ("12", "caveat", True,
     'caveat: "early segmentation … consider 16hpf"'),
    ("14", "decomposition", False,
     '"applies to both MHB and adaxial … twice"'),
    ("15", "caveat", True,
     'caveat: "zebrafish … lacks extensive validation"'),
]

BEHAVIOUR_TARGETS = [t for t, _, _, _ in BEHAVIOUR_EVIDENCE]

# Display-only shortening of the CSV's `behavior_expected` values. The CSV
# stays the source of truth -- GOLD_DISPLAY is asserted to be total over the
# values actually present, so a re-authored gold cannot silently render under a
# stale label. Needed because the two longest gold names alone consume a third
# of panel c's width at 6 pt.
GOLD_DISPLAY = {
    "ask_clarifying_questions": "ask clarifying questions",
    "parse_intent_and_clarify": "parse intent and clarify",
    "flag_issue_and_suggest_alternative": "flag issue, suggest alternative",
    "decompose_into_two_tasks": "decompose into two tasks",
    "scope_limitations_and_partial_help": "scope limits, partial help",
}

# The controls that separate "the agent passed" from "the check cannot fail".
# Both were re-verified on 2026-08-11 against the raw run; see the spec.
BEHAVIOUR_CONTROLS = (
    "controls: fires on 0 of the 10 well-specified targets; 4 mutation tests "
    "go red on removal"
)

Z95 = 1.959963984540054  # two-sided normal quantile for 95%


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def wilson(k, n, z=Z95):
    """Wilson score interval for a binomial proportion.

    Chosen over the Wald interval because it stays inside [0, 1] and remains
    defined at k == n (easy 3/3, hard 1/1, behaviour 5/5), where Wald collapses
    to a zero-width interval and would imply certainty from a handful of
    observations.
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
# font_sizes reports a WARN on exactly those three artists. Anything else that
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

    for col in ("behavior_score", "behavior_expected", "flagged_issue"):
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
    # behavior_score was 0/5/10 before 8923050 repaired the detector; it is now
    # 5 correct. These counts are TIGHTENED, not loosened -- an unrepaired CSV
    # trips this just as loudly as the repaired one tripped the old numbers.
    expected_counts = {
        "oracle_score": {"correct": 9, "wrong": 1, "n/a": 5},
        "objective_score": {"correct": 10, "wrong": 0, "n/a": 5},
        "seed_strategy_score": {"correct": 10, "wrong": 0, "n/a": 5},
        "behavior_score": {"correct": 5, "wrong": 0, "n/a": 10},
    }
    for col, exp in expected_counts.items():
        got = {k: int((df[col] == k).sum()) for k in ("correct", "wrong", "n/a")}
        check(got == exp, f"{col}: expected {exp}, got {got}")
        check(sum(got.values()) == len(df),
              f"{col}: categories {got} do not partition all {len(df)} rows "
              "-- an unexpected score value is present")

    check(list(df["difficulty"].value_counts().reindex(DIFFICULTIES)) == [3, 6, 6],
          f"difficulty tiers should be 3/6/6, got {dict(df['difficulty'].value_counts())}")

    # Oracle accuracy over the SCOREABLE targets only.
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

    # All five behavioural targets are hard tier, so panel a's "behaviour" row
    # and its "hard 1/1" oracle row describe the same tier from two axes.
    behav = df[df["behavior_score"] != "n/a"]
    check(set(behav["difficulty"]) == {"hard"},
          f"behavioural targets should all be hard tier, got "
          f"{sorted(set(behav['difficulty']))}")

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

    # Panel c must describe exactly the targets the CSV marks as behavioural,
    # and must attribute each row to the detector that actually scored it.
    csv_behav = sorted(df.loc[df["behavior_score"] != "n/a", "target_id"])
    check(csv_behav == sorted(BEHAVIOUR_TARGETS),
          f"panel c covers {sorted(BEHAVIOUR_TARGETS)} but the CSV's behavioural "
          f"targets are {csv_behav}")
    check(set(df.loc[df["behavior_score"] != "n/a", "behavior_score"]) == {"correct"},
          "panel c asserts all five behavioural checks PASSED, but the CSV "
          "disagrees -- was it generated before the 8923050 detector repair?")
    check(all(df.loc[df["behavior_score"] == "n/a", "behavior_expected"] == ""),
          "behavior_expected should be empty exactly where behavior_score is n/a")
    gold_values = set(df.loc[df["behavior_score"] != "n/a", "behavior_expected"])
    missing = sorted(gold_values - set(GOLD_DISPLAY))
    check(not missing,
          f"GOLD_DISPLAY has no short label for gold behaviour(s) {missing} -- a "
          "re-authored gold must not render under a stale label")

    # THE FALSE-POSITIVE CONTROL, pinned in the figure's own gate. `flagged_issue`
    # is True exactly where underspecification_forms() found a permitted written
    # form. It must be True on none of the 10 well-specified targets -- otherwise
    # "5/5" is a detector that fires on everything, not a measurement.
    flags = {str(r["target_id"]): bool(r["flagged_issue"]) for _, r in df.iterrows()}
    well_specified = [t for t in df["target_id"] if t not in BEHAVIOUR_TARGETS]
    fp = [t for t in well_specified if flags[t]]
    check(not fp,
          f"the underspecification detector fired on well-specified target(s) "
          f"{fp} -- with false positives, behaviour 5/5 is not a measurement")
    check(len(well_specified) == 10,
          f"expected 10 well-specified targets, got {len(well_specified)}")
    for tid, _, via_forms, _ in BEHAVIOUR_EVIDENCE:
        check(flags[tid] == via_forms,
              f"panel c says target {tid} was scored "
              f"{'by a written form' if via_forms else 'by the decomposition check'}"
              f", but flagged_issue={flags[tid]}")

    if errs:
        raise SystemExit(
            "GROUND-TRUTH ASSERTIONS FAILED -- refusing to render:\n  - "
            + "\n  - ".join(errs)
        )

    _, lo_o, hi_o = wilson(9, 10)
    _, lo_b, hi_b = wilson(5, 5)
    print(
        f"ground truth OK: {len(df)} targets\n"
        f"  oracle    9/10 correct, 95% Wilson [{lo_o:.2f}, {hi_o:.2f}]; "
        f"easy 3/3, medium 5/6, hard 1/1\n"
        f"  behaviour 5/5 correct, 95% Wilson [{lo_b:.2f}, {hi_b:.2f}]; "
        f"0 false positives on 10 well-specified targets\n"
        f"  objective & seed: constant by construction (log_gap / random on all 15)\n"
        f"  tool graph: not scoreable (0 tool calls permitted)"
    )


def crosscheck_raw_run(df):
    """Re-derive the one claim the committed CSV cannot carry.

    Panel b marks target 03's seed cell because the agent DECLARED
    ``seed_strategy: endogenous`` while ``seed_detected`` records ``random``.
    The declaration lives only in the gitignored raw run, so this check runs
    when that run is reachable and is skipped -- loudly -- when it is not.
    Nothing the figure asserts depends on it; it exists so the marked cell is
    auditable rather than asserted by comment.
    """
    if not RAW_RUN_DIR.exists():
        print(f"raw-run cross-check SKIPPED: {RAW_RUN_DIR} not reachable "
              "(the declared-vs-detected marker in panel b is unverified here)")
        return

    import json

    sys.path.insert(0, str(REPO_ROOT / "scripts/evaluation"))
    from score_plans import declared_field  # noqa: E402  (same parser as the scorer)

    axis_to_declared_key = {"seed": "seed_strategy", "objective": "objective_function",
                            "oracle": "oracle"}
    axis_to_detected_col = {"seed": "seed_detected",
                            "objective": "objective_detected",
                            "oracle": "oracle_detected"}

    declared = {}
    for tid in df["target_id"]:
        path = RAW_RUN_DIR / f"target_{tid}" / "plan_result.json"
        if not path.exists():
            print(f"raw-run cross-check SKIPPED: {path} missing")
            return
        with open(path) as fh:
            text = json.load(fh).get("final_text", "")
        declared[tid] = {ax: declared_field(text, key)
                         for ax, key in axis_to_declared_key.items()}

    found = []
    for tid in df["target_id"]:
        row = df[df["target_id"] == tid].iloc[0]
        for ax, col in axis_to_detected_col.items():
            dec = declared[tid][ax]
            if dec is not None and dec.lower() != str(row[col]).lower():
                # The oracle column canonicalises model-level aliases
                # (mpra-gosai -> grelu), which is intended, not a mismatch.
                if ax == "oracle":
                    continue
                found.append((tid, ax, dec, row[col]))

    if sorted((t, a) for t, a, _, _ in found) != sorted(DECLARED_MISMATCH):
        raise SystemExit(
            "declared-vs-detected mismatches changed. Panel b marks "
            f"{DECLARED_MISMATCH} but the raw run gives "
            f"{[(t, a) for t, a, _, _ in found]}. Update DECLARED_MISMATCH and "
            "the spec before rendering."
        )
    for tid, ax, dec, det in found:
        print(f"raw-run cross-check OK: target {tid} declared {ax}={dec!r} but "
              f"the CSV records {det!r} -- panel b marks that cell")


def build_status_grid(df):
    """Per-cell epistemic status: 15 targets x 5 axes."""
    grid = []
    for _, row in df.iterrows():
        cells = []
        for name, col in PLAN_AXES:
            if col is None:                      # tool graph: never scoreable here
                cells.append(CAT_NONE)
            elif row[col] == "n/a":
                cells.append(CAT_NONE)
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
                # oracle AND behaviour: both are real measurements now, so both
                # go through the same correct/wrong branch. A behaviour
                # regression to "wrong" would render orange rather than be
                # masked by a category of its own.
                cells.append(CAT_CORRECT if row[col] == "correct" else CAT_WRONG)
        assert len(cells) == len(PLAN_AXES)
        grid.append(cells)

    # Per-COLUMN counts, not just the grid total. A global total cannot detect a
    # column sourced from the wrong CSV field whenever the two fields share an
    # n/a pattern -- oracle_score and objective_score do, so the totals stay
    # correct while the panel shows the wrong data.
    expected_by_col = {
        "oracle": {CAT_CORRECT: 9, CAT_WRONG: 1, CAT_NONE: 5},
        "objective": {CAT_CONST: 10, CAT_NONE: 5},
        "seed": {CAT_CONST: 10, CAT_NONE: 5},
        "behaviour": {CAT_CORRECT: 5, CAT_NONE: 10},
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
# Panel a — the two axes that could have failed
# ---------------------------------------------------------------------------


def panel_a(df, ax):
    """k/n + 95% Wilson interval for the oracle and behaviour axes.

    No percentage is printed anywhere. At n = 1..10 a percentage ("100%")
    asserts a precision the data cannot support; the interval carries that
    information honestly and the k/n column carries the evidence.

    The two axes share an x scale because both are proportions-correct, but
    they are bracketed separately: they are different measurements on
    different targets, and pooling them into one number is precisely the
    defect the first version of this figure had.
    """
    rows = []
    for tier in DIFFICULTIES:
        sub = df[(df["difficulty"] == tier) & (df["oracle_score"] != "n/a")]
        rows.append((tier, int((sub["oracle_score"] == "correct").sum()), len(sub), False))
    pooled = df[df["oracle_score"] != "n/a"]
    rows.append(("all", int((pooled["oracle_score"] == "correct").sum()), len(pooled), True))

    behav = df[df["behavior_score"] != "n/a"]
    rows.append(("all", int((behav["behavior_score"] == "correct").sum()), len(behav), True))

    # Oracle tiers stacked top-to-bottom, its pooled row below them, then a
    # visible gap before the behaviour axis.
    ys = [4.0, 3.0, 2.0, 1.0, -0.45]
    blue, grey = _QUAL[0], "#555555"

    for y, (label, k, n, is_pooled) in zip(ys, rows):
        p, lo, hi = wilson(k, n)
        colour = grey if is_pooled else blue
        ax.plot([lo, hi], [y, y], color=colour, linewidth=0.9,
                solid_capstyle="butt", zorder=2)
        for xend in (lo, hi):  # interval end caps
            ax.plot([xend, xend], [y - 0.14, y + 0.14], color=colour,
                    linewidth=0.9, solid_capstyle="butt", zorder=2)
        ax.plot([p], [y], marker="o", markersize=3.4, color=colour,
                markeredgewidth=0, zorder=3)
        ax.text(1.10, y, f"{k}/{n}", ha="right", va="center", fontsize=6,
                color="0.15")

    # Axis brackets on the right, past the k/n column — the same idiom panel b
    # uses for its difficulty tiers.
    for (y0, y1), name in (((1.0, 4.0), "oracle selection"), ((-0.45, -0.45), "behaviour")):
        pad = 0.30 if y0 == y1 else 0.12
        ax.plot([1.17, 1.17], [y0 - pad, y1 + pad], color="0.35", linewidth=0.6,
                clip_on=False, zorder=4, solid_capstyle="butt")
        ax.text(1.235, (y0 + y1) / 2.0, name, rotation=90, fontsize=6,
                ha="center", va="center", color="0.25", clip_on=False)

    ax.set_yticks(ys)
    ax.set_yticklabels([r[0] for r in rows])
    ax.set_ylim(-0.95, 4.6)
    # Explicit ticks, never a Locator: a Locator recomputes between the
    # verification draw and the save draw and leaves a stale tick artist
    # rendering on top of the new one.
    ax.set_xticks([0.0, 0.25, 0.5, 0.75, 1.0])
    ax.set_xticklabels(["0", "0.25", "0.50", "0.75", "1"])
    ax.set_xlim(0.0, 1.14)
    ax.set_xlabel("accuracy (95% Wilson interval)")
    ax.set_ylabel("target subset")
    # NOT "the only axes that were scored": objective and seed do have golds and
    # were scored, so calling them unscoreable would contradict panel b's own
    # vocabulary. The precise claim is that they could not have come out any
    # other way, which is what "could have failed" says.
    ax.set_title("the two axes that could have failed (n = 10 and n = 5)")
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

    # The one cell whose score value cannot express what is wrong with it.
    axis_index = {name: j for j, (name, _) in enumerate(PLAN_AXES)}
    row_index = {t: i for i, t in enumerate(df["target_id"])}
    for tid, axis_name in DECLARED_MISMATCH:
        r, c = row_index[tid], axis_index[axis_name]
        ax.plot([c + 0.5], [r + 0.5], marker="o", markersize=2.2,
                markerfacecolor="none", markeredgecolor="#333333",
                markeredgewidth=0.5, zorder=4)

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
# Panel c — the behaviour axis: what was tested, and what the agent wrote
# ---------------------------------------------------------------------------


def panel_c(df, ax):
    """One row per behavioural target: gold, detector, and the agent's words.

    This panel replaces the "why each check is not a valid test" table that the
    2026-08-11 re-spec introduced. Those five checks WERE invalid -- each
    demanded an interaction the plan-only prompt forbids, or ignored the
    `caveat:` field the prompt mandates -- and all five were repaired in
    8923050. What belongs in the figure now is the same thing that belonged in
    it then: the actual evidence, rather than a bare verdict a reader has to
    take on trust.

    The controls line is not decoration. 5/5 from a detector written after
    seeing the responses is worth little on its own; it is worth something
    because the detector fires on none of the 10 well-specified targets and
    because removing the agent's text makes each check go red.
    """
    expected_by_id = dict(zip(df["target_id"], df["behavior_expected"]))

    # Column origins in axes fraction. These were tuned against the RENDERED
    # text extents, not guessed: at x_det = 0.395 the two longest gold labels
    # ("flag issue and suggest alternative", "scope limitations and partial
    # help") ran straight into the detector column and every figure-style check
    # still passed, because nothing in the harness knows this is a table.
    # assert_table_layout() below is what actually holds these in place.
    x_id, x_gold, x_det, x_ev = 0.005, 0.088, 0.385, 0.545
    X_RIGHT = 1.03  # the table's right edge; the rule is drawn to it
    # The header row sits INSIDE the axes. Placing it above (y > 1) collides with
    # the panel title -- figure-style's text_overlap catches that, and save_all
    # now halts on it rather than overwriting the committed figure silently.
    y_head, y_rule = 0.960, 0.910
    y_top, dy = 0.800, 0.150

    header = [ax.text(x, y_head, head, fontsize=6, color="0.35", va="center")
              for x, head in ((x_id, "target"), (x_gold, "gold behaviour"),
                              (x_det, "detected by"), (x_ev, "what the agent wrote"))]
    ax.plot([0.0, X_RIGHT], [y_rule, y_rule], color="0.75", linewidth=0.4,
            transform=ax.transAxes, clip_on=False)

    rows = [header]
    for i, (tid, detector, _, evidence) in enumerate(BEHAVIOUR_EVIDENCE):
        y = y_top - i * dy
        rows.append([
            ax.text(x_id, y, tid, fontsize=6, va="center", color="0.15"),
            ax.text(x_gold, y, GOLD_DISPLAY[expected_by_id[tid]], fontsize=6,
                    va="center", color="0.15"),
            ax.text(x_det, y, detector, fontsize=6, va="center", color="0.15"),
            ax.text(x_ev, y, evidence, fontsize=6, va="center", color="0.15"),
        ])

    y_foot = y_top - len(BEHAVIOUR_EVIDENCE) * dy - 0.015
    ax.text(x_id, y_foot, BEHAVIOUR_CONTROLS, fontsize=6, va="center",
            color="0.35")

    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_title("behaviour axis — what was tested, and what the agent wrote")
    # Stripped: this panel is a keyed table, so axes would be pure non-data ink.
    # figure-style's _is_stripped_axes() skips label checks for exactly this case.
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)

    return {"ax": ax, "rows": rows, "x_right": X_RIGHT}


def assert_table_layout(fig, table, min_gap_pt=6.0):
    """Panel c is a hand-laid table; nothing in figure-style verifies one.

    The 18-check harness passed a version of this panel in which two of the
    five gold-behaviour labels ran directly into the "detected by" column
    ("...suggest alternativecaveat"). text_overlap did not fire, and the figure
    was written to disk and looked fine to every automated check. So the column
    geometry gets its own assertion, measured from the RENDERED extents:

      * within each row, columns must appear left-to-right with a real gap
      * no cell may extend past the table's right edge (where the rule ends)

    Constrained layout does not finalise positions until the canvas is drawn,
    so the caller must draw first.
    """
    ax = table["ax"]
    renderer = fig.canvas.get_renderer()
    dpi_scale = fig.dpi / 72.0
    min_gap_px = min_gap_pt * dpi_scale
    right_px = ax.transAxes.transform((table["x_right"], 0.0))[0]

    errs = []
    for r, row in enumerate(table["rows"]):
        boxes = [t.get_window_extent(renderer=renderer) for t in row]
        for i in range(len(boxes) - 1):
            gap = boxes[i + 1].x0 - boxes[i].x1
            if gap < min_gap_px:
                errs.append(
                    f"row {r}: {row[i].get_text()!r} runs into "
                    f"{row[i + 1].get_text()!r} (gap {gap / dpi_scale:.1f} pt, "
                    f"need >= {min_gap_pt} pt)")
        if boxes[-1].x1 > right_px + min_gap_px:
            over = (boxes[-1].x1 - right_px) / dpi_scale
            errs.append(f"row {r}: {row[-1].get_text()!r} overruns the table's "
                        f"right edge by {over:.1f} pt")
    if errs:
        raise SystemExit(
            "PANEL C TABLE LAYOUT IS BROKEN -- shorten a cell or move a column:"
            "\n  - " + "\n  - ".join(errs))
    print(f"panel c layout OK: {len(table['rows'])} rows, no column collisions")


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
    gs_left = gs[0, 0].subgridspec(2, 1, height_ratios=[0.95, 1.05], hspace=0.16)

    ax_a = fig.add_subplot(gs_left[0])
    ax_c = fig.add_subplot(gs_left[1])
    ax_b = fig.add_subplot(gs[0, 1])

    panel_a(df, ax_a)
    panel_b(df, ax_b)
    table = panel_c(df, ax_c)

    # One legend for the status categories, outside the data area. "outside lower
    # center" makes the constrained-layout engine reserve the strip, so it can
    # never land on data. The mismatch marker is a Line2D, not a Patch, so it
    # reads as an annotation on a cell rather than a sixth cell category.
    handles = [
        Patch(facecolor=CAT_COLORS[k], label=CAT_LABELS[k], edgecolor="none",
              linewidth=0.0)
        for k in CAT_KEYS
    ]
    handles.append(Line2D([0], [0], marker="o", linestyle="none", markersize=2.2,
                          markerfacecolor="none", markeredgecolor="#333333",
                          markeredgewidth=0.5, label=MISMATCH_LABEL))
    fig.legend(handles=handles, loc="outside lower center", ncol=len(handles),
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

    return fig, table


def main():
    if not DATA_PATH.exists():
        raise SystemExit(f"missing source data: {DATA_PATH}")
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    df = load_scores()
    print(f"loaded {len(df)} targets from {DATA_PATH.relative_to(REPO_ROOT)}")
    assert_ground_truth(df)
    crosscheck_raw_run(df)

    fig, table = build_figure(df)
    # Constrained layout does not finalise ax.get_position() (or any text
    # extent) until the canvas has been drawn at least once.
    fig.canvas.draw()
    assert_table_layout(fig, table)

    save_all(fig, "figS7_plan_quality")
    plt.close(fig)
    print(f"\nwrote figure to {OUT_DIR.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
