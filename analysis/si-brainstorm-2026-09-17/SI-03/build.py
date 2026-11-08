#!/usr/bin/env python3
"""Supplementary Figure 3 - optimizer choice on the real pIGLET reporter.

Rebuilt entirely from this folder's frozen data. No GPU, no network, no repo imports.
The only outside dependency is the manuscript's one locked style module, ``agstyle``,
which Figures 1 and 2 also import; nothing here defines a private palette or a private
font size.

Every number that appears on the page - including every panel title - is formatted at
build time from the loaded data. If the data move, the titles move with them. The
assertions below check INVARIANTS (totals reconcile, two recorded views of one quantity
agree, a missing ladder rung means the run ended before that rung, no line of type is
wider than the box it was written for, a table column is never wider than its panel).
They do not assert a conclusion, so a change in the data breaks a title rather than
silently retiring a claim.

Run:
    /home/yang-joon.kim/.conda/envs/litemind_env/bin/python build.py
"""
from __future__ import annotations

import json
import sys
import textwrap
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[2] / "manuscript-figs" / "harness"),
)
from agstyle import (  # noqa: E402
    apply, ax_at, tint, width_in, save_all, panel_letter,
    WONG, GREY, STRUCT, BODY, SMALL, TINY, tidy,
)

# The house style is applied at IMPORT, not inside main(). Every column width below is
# measured on the resolved font, and until round 3 those measurements ran before apply()
# and so were taken on matplotlib's DejaVu fallback, which is about 15% wider than Avenir
# Light. Every wrapped block on the page was therefore broken to a column narrower than
# the one it was written into, and the figure carried lines it did not need.
RESOLVED = apply()

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
#: Where the renders land. Unset, they stay in this tree under ``_render/``, mirroring the
#: manuscript layout; the installer sets AGCRE_MS_ROOT to a manuscript checkout. Nothing
#: writes into the manuscript repo by default.
import os  # noqa: E402
_MS_ROOT = Path(os.environ.get("AGCRE_MS_ROOT",
                               Path(__file__).resolve().parents[1] / "_render"))
OUT_STEM = _MS_ROOT / "supp_figures/Fig1_agent-architecture/FigS_optimizer/SI-03"

# Methods in the order every panel uses: descending mean endpoint. The order is checked
# against the loaded data below, so it cannot silently stop being the ranking it claims.
METHODS = ["adalead", "ism", "sa", "ledidi", "fastseqprop_ste"]
SEARCH = ["adalead", "ism", "sa"]           # given a 60,000-row budget
GRADIENT = ["ledidi", "fastseqprop_ste"]    # stop on their own, far below that
LABELS = {
    "adalead": "AdaLead", "ism": "ISM", "sa": "SA",
    "ledidi": "Ledidi", "fastseqprop_ste": "FastSeqProp-STE",
}

# agstyle has no map for optimizers yet, so this figure declares one, drawn ONLY from the
# locked Okabe-Ito palette and disjoint from the greys that carry the chrome. Five hues
# for five methods: a five-way comparison is what the figure is about. Yellow is left out
# (weakest of the eight on white, and these marks are 1 pt lines and small dots) and so is
# black, which agstyle reserves for the orchestrator.
COLOR = {
    "adalead": WONG["blue"],
    "ism": WONG["vermillion"],
    "sa": WONG["amber"],
    "ledidi": WONG["purple"],
    "fastseqprop_ste": WONG["green"],
}

# A second, redundant channel on the same five methods. Panel a names the method on its x
# axis, so in panel a BOTH colour and shape are redundant - which is what makes panel a the
# key for the two panels that have no method axis. Panels c and d spend the mapping, and a
# reader separating a purple dot from a vermillion one at 6 pt, in a greyscale proof, or
# with a colour-vision deficiency, has the shape to fall back on.
SHAPE = {
    "adalead": "o", "ism": "s", "sa": "^", "ledidi": "D", "fastseqprop_ste": "v",
}
# Marker areas (points^2) that print at about the same ink as each other: a filled square
# at a given area reads heavier than a filled triangle, so the shapes are not all equal.
SHAPE_AREA = {"o": 1.00, "s": 0.86, "^": 1.26, "D": 1.10, "v": 1.26}

# A hairline paper-coloured rim on every data marker. Erase it and two marks that land on
# top of each other read as one mark, which is the defect round 2 found in panel d and in
# panel c's endpoint crowd: the rim is the only thing that says how many marks are there.
RIM = dict(edgecolors="white", linewidths=0.3)

EPS = 0.1                 # the ratio epsilon of the objective, checked against the data
N_HEADS = 304             # the checkpoint's full task set, checked against every run
TIMEPOINT = "16hpf"       # the header's "16 hpf", checked against every run
TARGET = "midbrain hindbrain boundary"   # panel d's y label, checked against every run
CHECKPOINT = "zebrahub"   # the header's checkpoint name, checked against the frozen config
T4 = 2.7764451051977987   # two-sided 95% Student-t, df = 4
LADDER = (1800, 7800, 19800, 60000)
BUDGET = LADDER[-1]       # the search arms' stated row budget, checked against the data


# ---------------------------------------------------------------------------
# Data, and the assertions that stand between it and the page
# ---------------------------------------------------------------------------

def load_and_validate():
    """Load the 25 endpoints and reconcile them against all 25 raw run summaries."""
    df = pd.read_csv(DATA / "si3_replication_results.csv")

    # -- the header names the checkpoint, and the frozen run config is the only thing in
    # this folder that records which one was loaded. Reading it here means the name on
    # the page is checked rather than remembered. ------------------------------------ 0
    cfg = (DATA / "source_code" / "si3_config.py").read_text()
    ckpt = next(ln for ln in cfg.splitlines() if "CHECKPOINT_DIR" in ln)
    tail = cfg[cfg.index(ckpt):cfg.index(ckpt) + 400]
    assert CHECKPOINT in tail.lower(), tail[:200]

    # -- the selected matrix ------------------------------------------------- 1-7
    assert len(df) == 25 and not df.duplicated(["method", "seed_index"]).any()
    assert set(df.method) == set(METHODS)
    assert (df.groupby("method").seed_index.nunique() == 5).all()
    assert set(df.seed_index) == set(range(5))
    assert set(df.scaffold) == {"pIGLET14a"}
    assert set(df.objective_mode) == {"log_gap"} and (df.ratio_epsilon == EPS).all()
    assert np.allclose(
        df.log_gap, np.log((df.target_mean + EPS) / (df.background_mean + EPS)),
        rtol=0, atol=1e-12,
    )

    ladder, starts, scaffolds = {}, {}, set()
    for r in df.itertuples():
        suffix = "_ybar5" if r.method == "ledidi" else ""
        s = json.loads(
            (DATA / "raw_summaries" / f"{r.method}_real_s{r.seed_index}{suffix}.json").read_text()
        )

        # -- the run is the run the matrix says it is ------------------------ 8-11
        assert s["method"] == r.method and s["start"]["index"] == r.seed_index
        assert s["scaffold"]["kind"] == "real"
        assert s["scaffold"]["minimal_promoter"] == "beta_globin_min"
        assert s["scaffold"]["fluorescent_protein"] == "mNeonGreen" and s["scaffold"]["sv40_polya"]

        # -- the starts really are shared ------------------------------------ 12-13
        seq = s["start"]["sequence"]
        assert len(seq) == 200
        if r.seed_index in starts:
            assert starts[r.seed_index] == seq
        starts[r.seed_index] = seq

        # -- the head panel -------------------------------------------------- 14-15
        assert s["celltype_panel"]["n_celltypes"] == 25
        assert sum(s["celltype_panel"]["is_target"]) == 1

        # -- the page says "16 hpf" and names one target head; both come from here, so
        # neither can drift from the run that produced the numbers beside them. --- 16-18
        assert s["timepoint"] == TIMEPOINT
        assert s["target_celltype"] == TARGET
        names = s["celltype_panel"]["celltypes"]
        flags = s["celltype_panel"]["is_target"]
        assert names[flags.index(1)] == TARGET, names[flags.index(1)]

        # -- panel c calls the search arms "the 60,000-row search arms" ----------- 19
        if r.method in SEARCH:
            assert s["budget_requested"] == BUDGET, s["budget_requested"]

        # -- the header's "304 heads" is read from the run, not typed in ---------- 20
        assert s["celltype_panel"]["n_tasks_all_timepoints"] == N_HEADS

        # -- endpoint matches the raw summary ------------------------------ 21-23
        for key in ("log_gap", "target_mean", "background_mean"):
            assert abs(s["best"][key] - getattr(r, key)) < 1e-12

        # -- the instrumented forward counter ------------------------------- 24
        counts = [s["oracle_calls"].get(k) for k in ("model_forward_rows", "optimizer_forward_rows")]
        assert max(c for c in counts if isinstance(c, int)) == r.forward_passes

        # -- the corrected Ledidi setpoint ---------------------------------- 25
        if r.method == "ledidi":
            assert s["hparams"]["target_specificity"] == 5

        # -- the scaffold is one scaffold, spelled out ---------------------- 26
        assert s["scaffold"]["minimal_promoter_bp"] == 129
        scaffolds.add((s["scaffold"]["insertion_site"], s["scaffold"]["locus"],
                       s["scaffold"]["assembly"]))

        # -- T and B recompute from the per-head predictions ---------------- 27-28
        # Two independent views of one quantity. The stored means and the 25 stored
        # per-head predictions are written by different parts of the run; if a head panel
        # were ever mis-joined to a run, these would stop agreeing.
        pred = np.asarray(s["best"]["celltype_predictions"], dtype=float)
        is_t = np.asarray(s["celltype_panel"]["is_target"], dtype=bool)
        assert abs(float(pred[is_t][0]) - r.target_mean) < 1e-9
        assert abs(float(pred[~is_t].mean()) - r.background_mean) < 1e-6

        # -- the best-so-far ladder ----------------------------------------- 29-31
        rungs = s["ladder_rungs_best_so_far"]
        assert tuple(int(k) for k in rungs) == LADDER
        # A rung is absent EXACTLY when the run ended before reaching it. This is the
        # invariant that would catch a ladder joined to the wrong run.
        assert all((rungs[str(k)] is None) == (r.forward_passes < k) for k in LADDER)
        seen = [rungs[str(k)] for k in LADDER if rungs[str(k)] is not None]
        assert all(seen[i + 1] >= seen[i] - 1e-12 for i in range(len(seen) - 1))

        # -- the meter's best agrees with the returned sequence -------------- 32
        mb = s["meter_best"]["log_gap"]
        if mb is not None:
            assert abs(mb - r.log_gap) < 1e-3

        ladder[(r.method, r.seed_index)] = [rungs[str(k)] for k in LADDER]

    # -- one scaffold across all 25 runs ------------------------------------- 33
    assert scaffolds == {("pIGLET14a", "chr14:32826253", "GRCz11")}, scaffolds

    # -- METHODS really is the descending-mean order the panels claim -------- 34
    order = df.groupby("method").log_gap.mean().sort_values(ascending=False).index.tolist()
    assert order == METHODS, order

    # -- panel c prints a fold reduction "against the 60,000-row arms", so the arms must
    # actually have spent 60,000 rows to within rounding before that label is allowed. - 35
    sr = df[df.method.isin(SEARCH)].forward_passes
    assert abs(int(sr.min()) - BUDGET) <= 10 and abs(int(sr.max()) - BUDGET) <= 10, \
        (int(sr.min()), int(sr.max()))
    # -- and the gradient arms must really be the cheap ones, or the label inverts - 36
    assert df[df.method.isin(GRADIENT)].forward_passes.max() < sr.min() / 10

    # -- panel c now puts a marker on every recorded rung, so every marker it draws has
    # to BE a recorded measurement. A search run that was missing an intermediate rung
    # would otherwise be drawn with a marker standing on an interpolated point. ---- 37
    for m in SEARCH:
        for s_i in range(5):
            assert all(v is not None for v in ladder[(m, s_i)][:3]), (m, s_i)

    # -- the two redundant channels are each one-to-one onto the five methods - 38-39
    assert set(COLOR) == set(METHODS) and len(set(COLOR.values())) == 5
    assert set(SHAPE) == set(METHODS) and len(set(SHAPE.values())) == 5

    return df, ladder


def fmt_rows(lo, hi):
    """'551' when a method spent one row count, '839-1,004' when it spent a range."""
    return f"{lo:,}" if lo == hi else f"{lo:,}–{hi:,}"


def fmt_fold(lo, hi):
    """'109x' when both ends round the same way, '60-72x' when they do not."""
    return f"{round(lo):,}×" if round(lo) == round(hi) else f"{round(lo):,}–{round(hi):,}×"


def signed(v, nd=3):
    """A signed number set with the typographic minus the axis ticks already use, so a
    negative interval bound is not the only minus on the page drawn as a hyphen."""
    return f"{v:+.{nd}f}".replace("-", "−")


# Panel d's limits, declared here because ``derive`` needs them to find the one pair of
# runs that lands on the same point of that panel.
D_XLIM, D_YLIM = (0.235, 0.495), (0.78, 1.62)

# Panel c's y limits. The lower bound is the data's; the upper bound is the trade-off
# table's band. Round 4 found the fifteen trajectories compressed, and the band was the
# reason: at 1.78 it spent a quarter of the axes on four lines of type. Round 5 shortened
# the table to three lines and lowered the top to 1.70, which gives the trajectories
# 1.59 in of height instead of 1.32 in, about a fifth more, on the same page.
YC_LO, YC_HI = -0.16, 1.70

# The two iso-log-gap curves panel d draws, where along each one its value is written, and
# which side of its own curve that type hangs on. The pair of curves brackets the point
# cloud, so each label is set on the OUTSIDE of the pair: the 1.15 label above the upper
# curve, the 1.00 label below the lower one. Round 5 found the 1.00 label set above its
# curve, in the narrow band between that curve and the ratio connector, where it came
# within 3 pt of the ratio label and the two rotated lines read as one phrase.
# Declared here because the ratio label's clear-segment scan has to know where that type
# sits.
ISO = ((1.00, 0.76, "top"), (1.15, 0.58, "bottom"))


def derive(df, ladder):
    """Every number the page prints, computed once, here."""
    st = df.groupby("method").log_gap.agg(["mean", "std", "count"]).loc[METHODS]
    st["ci95_halfwidth"] = T4 * st["std"] / np.sqrt(st["count"])

    pv = df.pivot(index="seed_index", columns="method", values="log_gap")
    paired = []
    for m in METHODS:
        if m == "ism":
            continue
        d = pv[m] - pv.ism
        hw = T4 * d.std(ddof=1) / np.sqrt(len(d))
        paired.append({"method": m, "n_pairs": len(d), "mean_delta": d.mean(),
                       "ci95_low": d.mean() - hw, "ci95_high": d.mean() + hw})
    ps = pd.DataFrame(paired)

    led = df[df.method == "ledidi"]
    led_median = float(led.log_gap.median())
    # Which of the three 60,000-row search arms are still below Ledidi's median endpoint
    # after 19,800 forward rows, about twenty times Ledidi's own spend. Counted over
    # INDIVIDUAL RUNS, not over an arm summary, because individual runs are what the
    # panel draws: a reader can check the claim against the picture without being told
    # which average was taken.
    rung_i = LADDER.index(19800)
    below_runs = {m: sum(ladder[(m, s)][rung_i] < led_median for s in range(5))
                  for m in SEARCH}
    below = [m for m in SEARCH if below_runs[m] == 5]

    # Where each search arm's five lines sit at the first rung, so the direct label can be
    # placed beside its own lines by the data rather than by eye. The label goes under the
    # LOWEST of the five, not beside their mean: at the mean, AdaLead's label was set
    # inside the Ledidi endpoint cluster that sits just above it, and the two touched.
    first = {m: float(np.mean([ladder[(m, s)][0] for s in range(5)])) for m in SEARCH}
    first_min = {m: float(min(ladder[(m, s)][0] for s in range(5))) for m in SEARCH}

    # The budget each gradient arm did NOT spend, as a fold reduction against the search
    # arms' 60,000 rows, and the log gap it gave up to the best of those arms.
    rows, fold = {}, {}
    for m in GRADIENT:
        fp = df[df.method == m].forward_passes
        rows[m] = (int(fp.min()), int(fp.max()))
        fold[m] = (BUDGET / fp.max(), BUDGET / fp.min())

    # The largest spread in predicted target activity among runs whose log gap differs by
    # less than 0.01: the pair that shows log gap does not fix T.
    recs = list(df.itertuples())
    pair, ratio = None, 0.0
    for i in range(len(recs)):
        for j in range(i + 1, len(recs)):
            a, b = recs[i], recs[j]
            if abs(a.log_gap - b.log_gap) < 0.01:
                r = max(a.target_mean, b.target_mean) / min(a.target_mean, b.target_mean)
                if r > ratio:
                    ratio, pair = r, (a, b)

    # Round 2 found that one marker in panel d hides another. It is not a drawing fault:
    # two runs of DIFFERENT optimizers land on the same predicted (T, B), so no marker
    # size separates them. Find every pair that falls inside a marker's own radius, in
    # the panel's own normalised coordinates, so the drawing can treat them explicitly.
    def norm(r):
        return ((r.background_mean - D_XLIM[0]) / (D_XLIM[1] - D_XLIM[0]),
                (r.target_mean - D_YLIM[0]) / (D_YLIM[1] - D_YLIM[0]))

    coincident = []
    for i in range(len(recs)):
        for j in range(i + 1, len(recs)):
            a, b = recs[i], recs[j]
            if a.method == b.method:
                continue
            (xa, ya), (xb, yb) = norm(a), norm(b)
            if float(np.hypot(xa - xb, ya - yb)) < 0.01:
                coincident.append((a, b))

    return dict(
        st=st, pv=pv, ps=ps, first=first, first_min=first_min,
        spread=float(st["mean"].max() - st["mean"].min()),
        ad_ism=float(ps.loc[ps.method == "adalead", "mean_delta"].iloc[0]),
        ad_ism_lo=float(ps.loc[ps.method == "adalead", "ci95_low"].iloc[0]),
        ad_ism_hi=float(ps.loc[ps.method == "adalead", "ci95_high"].iloc[0]),
        led_median=led_median, below=below, below_runs=below_runs,
        ad_mean=float(st.loc["adalead", "mean"]),
        deficit={m: float(st.loc["adalead", "mean"] - st.loc[m, "mean"]) for m in GRADIENT},
        # The two ends of the trade-off, over BOTH gradient arms, for panel c's title:
        # the worst row saving and the best, and the smallest endpoint deficit and the
        # largest. Both ranges are taken over the arms the title names, not typed in.
        fold_all=(min(fold[m][0] for m in GRADIENT), max(fold[m][1] for m in GRADIENT)),
        crossers=[r.method for r in ps.itertuples() if r.ci95_low < 0 < r.ci95_high],
        rows=rows, fold=fold,
        cmp_rung=LADDER[rung_i],
        gap_pair=abs(float(pair[0].log_gap - pair[1].log_gap)),
        t_ratio=ratio, t_pair=pair,
        coincident=coincident,
        t_lo=float(df.target_mean.min()), t_hi=float(df.target_mean.max()),
    )


# ---------------------------------------------------------------------------
# Type metrics.  Wrapping by a guessed character count is how a line ends up in the
# gutter, so the column widths below are MEASURED on the resolved font before the page
# height is computed, and every drawn line is checked against its box afterwards.
# ---------------------------------------------------------------------------

_SAMPLE = ("The quick brown fox jumps over the lazy dog, 0123456789; optimizer "
           "endpoints on the real reporter at eps = 0.1.")
_SCRATCH = None


def meas(s, size):
    """Rendered width of *s* at *size*, in inches, on the resolved font."""
    global _SCRATCH
    if _SCRATCH is None:
        _SCRATCH = plt.figure(figsize=(12, 1))
    t = _SCRATCH.text(0, 0, s, fontsize=size)
    _SCRATCH.canvas.draw()
    w = t.get_window_extent(_SCRATCH.canvas.get_renderer()).width / _SCRATCH.dpi
    t.remove()
    return w


def char_in(size):
    """Mean character advance in inches at *size*, measured on the resolved font."""
    return meas(_SAMPLE, size) / len(_SAMPLE)


def cols(size, avail_in, slack=0.97):
    """How many characters of *size* fit in *avail_in* inches, with a little slack."""
    return max(12, int(avail_in * slack / char_in(size)))


# ---------------------------------------------------------------------------
# Layout.  Absolute inches from the top-left; the height is a SUM, never a guess.
# ---------------------------------------------------------------------------

W = width_in("full")                      # 170 mm
L_MARGIN, R_MARGIN, GUTTER = 0.44, 0.10, 0.66
PANEL_W = (W - L_MARGIN - R_MARGIN - GUTTER) / 2
COL_X = (L_MARGIN, L_MARGIN + PANEL_W + GUTTER)

TEXT_X = L_MARGIN - 0.30                  # left rule for every figure-level line
TEXT_W = W - TEXT_X - R_MARGIN

# Everything a reader must actually read - the header, the four panel notes, the panel c
# trade-off table and the two footer blocks - is set at BODY, not at the 6 pt that ticks
# and in-panel labels use. Round 1 put six hundred words of explanation on the page at the
# smallest size there is. Round 2 promoted the qualifications; round 3 promotes the last
# numbers that were still small and coloured, in panel c's table.
LINE_H, TITLE_LEAD = 0.138, 0.128
HEAD_TOP = 0.105

# B is not defined here: panel d's x axis already names it, and the footer's formula
# repeats it beside the symbol that needs it. The header carries only what no axis does.
HEAD_BODY = (
    "Five optimizers × five shared 200 bp starts = 25 runs on the real pIGLET14a "
    f"reporter, scored by DanioDecima (Zebrahub, {N_HEADS} heads). Values are model "
    "predictions. T = the midbrain–hindbrain boundary head at 16 hpf."
)
# Round 4 counted about 420 words on the page. Every block below was re-cut against one
# test: does this clause appear somewhere else on the page already? The definition of B
# came out of the epsilon footer because panel d's x axis names it; the five shared starts
# came out of panel a's note because the header counts them.
FOOT_EPS = (
    "log gap = ln[(T + ε)/(B + ε)], ε = 0.1 for every value here. A log gap at a "
    "different ε is a different quantity: do not read these against an SI panel at "
    "ε = 0 or ε = 0.01."
)
FOOT_GPU = (
    "Runs were spread over five GPU models, so no speed ranking is supported."
)
FOOT_CHECK = (
    "AUTHOR CHECK — T here is on the real pIGLET14a reporter ({t_lo:.2f}–"
    "{t_hi:.2f}); never compare it with the legacy chr4 + EBFP panels. The SI-X3 "
    "README’s “T ≈ 10.4, ~10× inflated” is not reproducible from those items’ own "
    "frozen data, which record T ≈ 1.6 at ε = 0.1 on that scaffold. Please reconcile."
)

NOTES = {
    # One line. At 53 columns the "(df = 4)" of round 5's first cut broke across the
    # wrap and left "= 4)." alone on a second line. Five dots per column are drawn, so a
    # reader who needs the degrees of freedom can count them; the caption prints df = 4.
    (0, 0): "Bar = mean, whisker = descriptive 95% t interval.",
    (1, 0): "One dot per start. An interval covering zero is not evidence of "
            "equivalence.",
    (0, 1): "Gradient arms have endpoints only: the rung meter does not observe "
            "them.",
    (1, 1): "Curves = constant log gap, ε = 0.1. The ringed pair differs "
            "by {gap:.4f}.",
}
# Round 3 found the qualifications set lighter than the headlines they qualify, so at
# print size the thing a reader must not miss was the easier thing to miss. A note that
# carries a QUALIFICATION now takes the page's text colour; only note a, which is the
# mark vocabulary panel a would otherwise need a legend box for, stays in the quiet grey.
NOTE_COLOR = {
    (0, 0): STRUCT["muted"],
    (1, 0): STRUCT["text"],
    (0, 1): STRUCT["text"],
    (1, 1): STRUCT["text"],
}
NOTE_BUDGET = (2, 2)        # lines per row, for both panels in it

# Measured once, before the page height is a number.
HEAD_CHARS = cols(BODY, TEXT_W)
NOTE_CHARS = cols(BODY, PANEL_W)
TITLE_CHARS = cols(BODY, PANEL_W)
IN_PANEL_CHARS = cols(SMALL, PANEL_W)

HEAD_LINES = len(textwrap.wrap(HEAD_BODY, HEAD_CHARS))
FOOT_BLOCKS = [FOOT_EPS, FOOT_GPU, FOOT_CHECK.format(t_lo=0.0, t_hi=0.0)]
FOOT_LINES = sum(len(textwrap.wrap(b, HEAD_CHARS)) for b in FOOT_BLOCKS)
NOTE_LINES = {k: len(textwrap.wrap(v.format(gap=0.0), NOTE_CHARS)) for k, v in NOTES.items()}

# The header is a standing cost on every page of the SI. Two lines is the budget; if a
# fact has to be added, a fact comes out, rather than the budget going up. ----------- 40
assert HEAD_LINES <= 2, (HEAD_LINES, HEAD_CHARS)
# A note is the one caveat its panel cannot be read without, not a second caption. --- 41
assert all(n <= NOTE_BUDGET[r] for (_, r), n in NOTE_LINES.items()), NOTE_LINES
# The footer is the figure's honesty and is the one block allowed to be long, but it is
# still a budget: six lines, or something comes out. -------------------------------- 42
assert FOOT_LINES <= 6, (FOOT_LINES, HEAD_CHARS)

HEAD_H = HEAD_TOP + TITLE_LEAD + 0.040 + HEAD_LINES * LINE_H + 0.105
# Round 4 measured four plotting rectangles at 42% of the page against about 420 words of
# type. Both sides of that ratio move in round 5: the word count comes down (see WORD_MAX)
# and every axes grows from 1.95 in to 2.10 in, which costs 0.30 in of page and buys
# 1.65 in^2 of plotting area.
AX_H, ROW_GAP = 2.10, 0.18
XLAB_H = (0.36, 0.33)                     # panel a's tick labels take two lines
NOTE_H = tuple(0.05 + LINE_H * max(NOTE_LINES[(c, r)] for c in (0, 1)) for r in (0, 1))

# A row's title band is as tall as its tallest title and no taller. Round 2 reserved two
# lines on every row; row 0 now states its findings in one line each, and the band
# shrinks with them instead of printing a tenth of an inch of nothing.
L: dict = {}

# Every line of wrapped type is checked against the box it was written for, after the
# renderer has set it. Collected here, asserted in main().
_BOXED: list[tuple[object, float]] = []

# Panel c holds two kinds of type inside its own axes: the trade-off table, which lives in
# the empty band at the top, and the direct labels, which live among the data. The band is
# only a band if nothing else reaches into it, so both sets are collected and the renderer
# is asked afterwards whether they ever touch.
TABLE_TEXT: list[object] = []
PANEL_C_TEXT: list[object] = []

# A ceiling on the words a reader has to get through. Round 4 measured about 420 and
# called the page text-bound. This is a real check: it fails when a block grows back.
WORD_MAX = 390


def layout(titles):
    """Resolve the page height from the measured titles. Heights are sums, never guesses."""
    tl = {k: len(textwrap.wrap(t, TITLE_CHARS)) for k, t in titles.items()}
    # A panel title is one sentence stating one finding. Two lines is the ceiling. --- 43
    assert all(n <= 2 for n in tl.values()), tl
    title_h = tuple(0.044 + TITLE_LEAD * max(tl[(c, r)] for c in (0, 1)) for r in (0, 1))
    row_top = (HEAD_H,
               HEAD_H + title_h[0] + AX_H + XLAB_H[0] + NOTE_H[0] + ROW_GAP)
    foot_top = row_top[1] + title_h[1] + AX_H + XLAB_H[1] + NOTE_H[1] + 0.16
    L.update(title_lines=tl, title_h=title_h, row_top=row_top, foot_top=foot_top,
             H=foot_top + FOOT_LINES * LINE_H + 0.08)


def ftext(fig, x_in, y_in, s, size=SMALL, color=STRUCT["muted"], **kw):
    """Figure-level text placed by absolute inches from the top-left."""
    kw.setdefault("va", "top")
    kw.setdefault("ha", "left")
    return fig.text(x_in / W, 1 - y_in / L["H"], s, fontsize=size, color=color, **kw)


def wrapped(fig, x_in, y_in, s, chars, max_in, size=BODY, color=STRUCT["muted"],
            lead=LINE_H):
    """Write *s* wrapped to *chars* columns; return the number of lines written."""
    lines = textwrap.wrap(s, chars)
    for i, line in enumerate(lines):
        _BOXED.append((ftext(fig, x_in, y_in + i * lead, line, size=size, color=color),
                       max_in))
    return len(lines)


def panel_head(fig, col, row, letter, title):
    """Panel letter and a finding-stating title, two lines at most."""
    x, y = COL_X[col], L["row_top"][row]
    panel_letter(fig, letter, x=(x - 0.29) / W, y=1 - (y - 0.02) / L["H"])
    for i, line in enumerate(textwrap.wrap(title, TITLE_CHARS)):
        _BOXED.append((ftext(fig, x, y + i * TITLE_LEAD, line, size=BODY,
                             color=STRUCT["text"]), PANEL_W))
    return ax_at(fig, x, y + L["title_h"][row], PANEL_W, AX_H, frame=True)


def subnote(fig, col, row, **fmt):
    """A note under a panel: only the caveat that panel cannot be read without."""
    n = wrapped(fig, COL_X[col], L["row_top"][row] + L["title_h"][row] + AX_H + XLAB_H[row],
                NOTES[(col, row)].format(**fmt), NOTE_CHARS, PANEL_W,
                color=NOTE_COLOR[(col, row)])
    assert n == NOTE_LINES[(col, row)]                                        # ------- 44
    return n


def inpanel(ax, x, y, s, color, size=SMALL, **kw):
    """A direct label inside an axes, at an in-panel size, width-checked."""
    kw.setdefault("va", "center")
    kw.setdefault("ha", "left")
    t = ax.text(x, y, s, fontsize=size, color=color, **kw)
    _BOXED.append((t, PANEL_W))
    return t


# ---------------------------------------------------------------------------
# Panels
# ---------------------------------------------------------------------------

def panel_a(ax, df, d):
    """Panel a is the figure's key: it carries BOTH the colour and the shape mapping,
    beside the method names, which is why the redundancy here is deliberate."""
    st = d["st"]
    for i, m in enumerate(METHODS):
        sub = df[df.method == m].sort_values("seed_index")
        ax.scatter(i + np.linspace(-0.17, 0.17, 5), sub.log_gap,
                   s=13 * SHAPE_AREA[SHAPE[m]], marker=SHAPE[m],
                   color=COLOR[m], zorder=3, **RIM)
        mu, hw = st.loc[m, "mean"], st.loc[m, "ci95_halfwidth"]
        ax.plot([i - 0.26, i + 0.26], [mu, mu], lw=1.0, color=STRUCT["text"],
                solid_capstyle="butt", zorder=4)
        ax.plot([i, i], [mu - hw, mu + hw], lw=0.6, color=STRUCT["text"], zorder=2)
        for e in (mu - hw, mu + hw):
            ax.plot([i - 0.07, i + 0.07], [e, e], lw=0.6, color=STRUCT["text"], zorder=2)
    ax.set_xlim(-0.6, 4.6)
    ax.set_ylim(0.955, 1.175)
    ax.set_yticks([1.00, 1.05, 1.10, 1.15])
    ax.set_xticks(range(5))
    ax.set_xticklabels(["AdaLead", "ISM", "SA", "Ledidi", "FastSeqProp-\nSTE"])
    for lab, m in zip(ax.get_xticklabels(), METHODS):
        lab.set_color(COLOR[m])          # panel a IS the colour key; there is no legend
    ax.set_ylabel(f"Returned log gap, ε = {EPS}")
    ax.tick_params(axis="x", length=0, pad=2.2)


def panel_b(ax, d):
    comp = [m for m in METHODS if m != "ism"]
    pv, ps = d["pv"], d["ps"]
    # The zero line spans the four rows it refers to and stops: in round 1 it, and the
    # left spine, ran on up through the annotation block, which is chrome drawn over a
    # region that holds no rows.
    ax.plot([0, 0], [-0.45, 3.62], color=GREY["rule"], ls=(0, (2.6, 2.0)), lw=0.5,
            zorder=1, clip_on=False)
    ax.spines["left"].set_bounds(-0.45, 3.62)
    for i, m in enumerate(comp):
        x = pv[m] - pv.ism
        ax.scatter(x, np.full(5, i) + np.linspace(-0.13, 0.13, 5),
                   s=12 * SHAPE_AREA[SHAPE[m]], marker=SHAPE[m],
                   color=COLOR[m], zorder=3, **RIM)
        row = ps[ps.method == m].iloc[0]
        ax.plot([row.ci95_low, row.ci95_high], [i, i], lw=0.6, color=STRUCT["text"], zorder=2)
        for e in (row.ci95_low, row.ci95_high):
            ax.plot([e, e], [i - 0.11, i + 0.11], lw=0.6, color=STRUCT["text"], zorder=2)
        # The mean is a bar across the value axis, the same mark panel a uses for a mean.
        ax.plot([row.mean_delta] * 2, [i - 0.20, i + 0.20], lw=1.1, color=STRUCT["text"],
                solid_capstyle="butt", zorder=5)
    ax.set_yticks(range(4))
    ax.set_yticklabels([LABELS[m] for m in comp])
    for lab, m in zip(ax.get_yticklabels(), comp):
        lab.set_color(COLOR[m])
    ax.invert_yaxis()
    ax.set_ylim(3.62, -0.92 - 0.40 * (len(d["crossers"]) - 1))
    ax.set_xlim(-0.182, 0.072)
    ax.set_xticks([-0.15, -0.10, -0.05, 0.0, 0.05])
    ax.set_xlabel(f"Paired difference in log gap, ε = {EPS} (method − ISM)")
    ax.tick_params(axis="y", length=0, pad=2.2)
    # The reference line carries its meaning as text, not as a legend entry.
    inpanel(ax, 0.004, 3.55, "ISM, the same start", COLOR["ism"], va="bottom")
    # Every interval that crosses zero is direct-labelled so the title's named comparison
    # does not hide a second unresolved one. Which rows these are is read off the
    # intervals, not typed in. The METHOD NAME carries the colour; the numbers are set in
    # the page's text colour, so a pale hue never has to carry a whole sentence.
    for k, m in enumerate(d["crossers"]):
        row = ps[ps.method == m].iloc[0]
        y = -0.60 - 0.40 * (len(d["crossers"]) - 1 - k)
        inpanel(ax, -0.180, y, f"{LABELS[m]} − ISM", COLOR[m])
        inpanel(ax, -0.122, y,
                f"{signed(row.mean_delta)} [{signed(row.ci95_low)}, "
                f"{signed(row.ci95_high)}]  crosses zero", STRUCT["text"])


def budget_table(ax, d):
    """Panel c's trade-off table, in the axes' empty top band.

    Round 2 set these numbers at 6 pt, entirely in the two gradient arms' own pale hues.
    They are the result the panel exists to report, so they are now at the explanatory
    size in the page's text colour, in four right-aligned columns, and only the method
    name keeps its colour. Column positions are MEASURED on the resolved font and the
    total is asserted against the panel width, so the table cannot quietly outgrow its
    box the way a hand-placed one would.
    """
    # The head line names the reference arm and BOTH of its quantities - the 60,000 rows
    # that columns 1 and 2 are measured against, and the mean endpoint that column 3 is.
    # Over these five shared starts the difference of the two means IS the mean paired
    # difference, so column 3 has only one reading.
    #
    # Round 4 read the three column heads as less prominent than the numbers under them,
    # although the heads are what tells a range of five run costs apart from a difference
    # of two means. They now take the page's TEXT colour, not the quiet grey, and the
    # longest of them is cut from "mean gap lost" to "Mean deficit", which also buys back
    # the extra gap round 3 had to open in front of it.
    head = f"vs AdaLead: {BUDGET:,} rows, mean {d['ad_mean']:.2f}"
    cells = {m: (fmt_rows(*d["rows"][m]), fmt_fold(*d["fold"][m]), f"{d['deficit'][m]:.2f}")
             for m in GRADIENT}
    heads = ("Forward rows", "Fold fewer", "Mean deficit")

    name_w = max(meas(LABELS[m], BODY) for m in GRADIENT)
    col_w = [max(meas(cells[m][k], BODY) for m in GRADIENT) for k in range(3)]
    # Each column head is set over its own column and may lean left into the gap before
    # it; the gaps below are sized so that no head reaches the head on its left. At the
    # 0.02 in clearance of round 3 the three heads read as one run-on phrase at print
    # size, so the clearance is now 0.06 in and the last head is the short form, with
    # "mean endpoint" carried once in the line above instead of once per column head.
    HEAD_CLEAR = 0.06
    gaps = [0.15, 0.15, max(0.16, meas(heads[2], SMALL) - col_w[2] + 0.03 + HEAD_CLEAR)]
    right = []
    x = name_w
    for g, w in zip(gaps, col_w):
        x += g + w
        right.append(x)
    # The table is drawn, not wrapped, so the width check has to be made here. ------ 45
    assert x <= PANEL_W * 0.99, (x, PANEL_W)
    for k in range(1, 3):
        assert right[k] - meas(heads[k], SMALL) >= right[k - 1] + HEAD_CLEAR, (
            heads[k], right[k] - meas(heads[k], SMALL) - right[k - 1])          # ----- 46

    def put(x_in, y_in, s, color, size, ha="right"):
        t = ax.text(x_in / PANEL_W, 1 - y_in / AX_H, s, transform=ax.transAxes,
                    fontsize=size, color=color, va="top", ha=ha)
        _BOXED.append((t, PANEL_W))
        TABLE_TEXT.append(t)

    # The reference line keeps a line of its own. It is 1.77 in wide at BODY and the first
    # column head starts about 0.96 in from the left, so setting the two on one line to
    # save a line of band would have run them together. An assertion below measures that,
    # rather than leaving it to a later reader to notice.
    put(0.0, 0.015, head, STRUCT["muted"], BODY, ha="left")
    assert meas(head, BODY) + 0.06 > right[0] - meas(heads[0], SMALL), (
        "the reference line now fits beside the column heads: put them on one line")  # 47
    for k, h in enumerate(heads):
        put(right[k], 0.147, h, STRUCT["text"], SMALL)
    for i, m in enumerate(GRADIENT):
        y = 0.245 + 0.132 * i
        put(0.0, y, LABELS[m], COLOR[m], BODY, ha="left")
        for k in range(3):
            put(right[k], y, cells[m][k], STRUCT["text"], BODY)
    return 0.245 + 0.132 * len(GRADIENT)      # inches of band used, from the axes top


def panel_c(ax, df, ladder, d):
    for m in SEARCH:
        for s in range(5):
            row = df[(df.method == m) & (df.seed_index == s)].iloc[0]
            xs = [k for k in LADDER if k < row.forward_passes]
            ys = [ladder[(m, s)][LADDER.index(k)] for k in xs]
            xs.append(int(row.forward_passes))
            ys.append(float(row.log_gap))
            # Round 3 could not count nearly coincident marks at the 19,800 and 60,000
            # rungs. The marks grew and the line between them got thinner: the meter's
            # readings are what has to be countable, and the segment joining two of them
            # is drawn, so ink moved from the drawn thing to the measured one.
            ax.plot(xs, ys, lw=0.45, color=COLOR[m], alpha=0.9, zorder=3,
                    solid_capstyle="round")
            # A marker on every RECORDED rung, not only at the endpoint. Round 2 left the
            # trajectories identified by colour alone exactly where they cross, at 7,800
            # and 19,800 rows. The marker also separates measurement from interpolation:
            # the line between two markers is drawn, the markers are the meter's readings.
            ax.scatter(xs[:-1], ys[:-1], s=10 * SHAPE_AREA[SHAPE[m]], marker=SHAPE[m],
                       color=COLOR[m], zorder=4, **RIM)
            ax.scatter([xs[-1]], [ys[-1]], s=14 * SHAPE_AREA[SHAPE[m]], marker=SHAPE[m],
                       color=COLOR[m], zorder=5, **RIM)
    for m in GRADIENT:
        sub = df[df.method == m]
        ax.scatter(sub.forward_passes, sub.log_gap, s=17 * SHAPE_AREA[SHAPE[m]],
                   marker=SHAPE[m], color=COLOR[m], zorder=5, **RIM)
    ax.set_xscale("log")
    ax.set_xlim(430, 95000)
    # The top of this range is the trade-off table's band. It is set so that the table's
    # last row clears the 1.25 tick label on the other side of the spine; at round 2's
    # 1.56 the two ran together and read as one line of type.
    ax.set_ylim(YC_LO, YC_HI)
    ax.set_xticks(list(LADDER))
    ax.set_xticklabels([f"{k:,}" for k in LADDER])
    ax.set_xticks([], minor=True)
    ax.set_yticks([0.0, 0.25, 0.50, 0.75, 1.00, 1.25])
    ax.set_yticklabels(["0", "0.25", "0.50", "0.75", "1.00", "1.25"])
    # The left spine stops at the last tick. Above that the axes hold the trade-off
    # table and no data, and a spine drawn beside type is a scale offered for reading
    # something that is not on a scale.
    ax.spines["left"].set_bounds(-0.16, 1.25)
    ax.set_xlabel("Measured model forward rows (log scale)")
    ax.set_ylabel(f"Best-so-far log gap, ε = {EPS}")

    # Where Ledidi's median endpoint sits, so a reader can see each search trajectory
    # cross it. The line carries its own value as text rather than a legend entry, and
    # the value is set on the EMPTY left-hand segment: at round 1 it sat at the right
    # edge, inside the crowd of endpoints.
    #
    # The title used to state the 19,800-row crossing and so competed with the trade-off
    # the table reports. The crossing is now left to the picture, which means this guide
    # has to say WHAT it is rather than only what it reads: a reader who can name the
    # line can see for themselves which trajectories are still under it at 19,800.
    ax.plot([d["rows"]["ledidi"][1] * 1.12, 92000], [d["led_median"]] * 2, lw=0.5,
            ls=(0, (2.2, 1.8)), color=COLOR["ledidi"], alpha=0.95, zorder=2)
    inpanel(ax, 1240, d["led_median"] + 0.062,
            f"Ledidi median {d['led_median']:.2f}", COLOR["ledidi"])

    # The three search arms are named beside their own lines at the first rung, under the
    # LOWEST of the five values the data put there, so the name never runs into the arm
    # above it. ISM's band reaches the floor of the axes, so its label is clamped to stay
    # inside them; the clamp is asserted, not hoped for. --------------------------- 47
    for m in SEARCH:
        y = max(d["first_min"][m] - 0.062, YC_LO + 0.06)
        assert YC_LO < y < YC_HI, (m, y)
        inpanel(ax, 1520, y, LABELS[m], COLOR[m], ha="right")

    # The x axis's own caveat, in the axis's own empty bottom-right quarter rather than
    # exiled to the footer, because it qualifies this x axis and nothing else. Three
    # lines in round 4, two now: "only" carries what the colon and the first line used to
    # spend a line saying.
    for i, line in enumerate(("forward rows only; the gradient arms",
                              "also run uncounted backward passes")):
        inpanel(ax, 92000, 0.07 - 0.085 * i, line, STRUCT["text"], ha="right")

    PANEL_C_TEXT.extend(t for t in ax.texts if t not in TABLE_TEXT)
    return budget_table(ax, d)


def connector_pose(df, d, text_in):
    """Where on the ratio connector its label goes, at what angle, and with what clearance.

    Round 4 set this label beside the connector's LOWER END, a third of an inch from the
    separately annotated ISM + AdaLead glyph, so a reader had to decide which mark the
    number belonged to. It now sits ON the connector and turns with it, which is the
    device the two iso-gap curves already use to carry their own values.

    Which stretch of the connector is free is MEASURED, not chosen by eye. All 25
    endpoints and both curve labels are projected onto the line in the panel's own inches,
    and the label takes the middle of the longest stretch that nothing comes near on the
    side it is written. Marks BELOW the line are ignored: the type sits above it.
    """
    lo, hi = sorted(d["t_pair"], key=lambda r: r.target_mean)
    (x0, x1), (y0, y1) = D_XLIM, D_YLIM

    def pin(bx, ty):
        return np.array([(bx - x0) / (x1 - x0) * PANEL_W,
                         (ty - y0) / (y1 - y0) * AX_H])

    p0 = pin(lo.background_mean, lo.target_mean)
    v = pin(hi.background_mean, hi.target_mean) - p0
    length = float(np.hypot(*v))
    u = v / length
    nrm = np.array([-u[1], u[0]])

    # Everything the label must miss, as a point and a radius in inches. An endpoint
    # marker reaches about 0.04 in from its centre. A curve label is a LINE OF TYPE, not
    # a point: it reaches about 0.12 in along its own curve, and treating it as a point
    # is how round 5's first cut set this label 3 pt from "log gap 1.00", close enough
    # that the two rotated lines read as one phrase.
    busy = [(pin(r.background_mean, r.target_mean), 0.04) for r in df.itertuples()]
    grid = np.linspace(x0 - 0.01, x1 + 0.01, 160)
    for level, frac, side in ISO:
        pts = np.array([pin(g, (g + EPS) * np.exp(level) - EPS) for g in grid])
        arc = np.r_[0.0, np.cumsum(np.hypot(*np.diff(pts, axis=0).T))]
        i = int(frac * len(grid))
        lab_half = 0.5 * meas(f"  log gap {level:.2f}", SMALL)
        for k in np.flatnonzero(np.abs(arc - arc[i]) <= lab_half):
            tg = pts[min(k + 1, len(pts) - 1)] - pts[max(k - 1, 0)]
            nn = np.array([-tg[1], tg[0]]) / float(np.hypot(*tg))
            busy.append((pts[k] + nn * (0.042 if side == "bottom" else -0.042), 0.055))
    proj = [(float((q - p0) @ u), float((q - p0) @ nrm), r) for q, r in busy]

    half, high = 0.5 * text_in, SMALL / 72.0        # the label's own box, in inches
    # Only the middle of the line is a candidate. The emptiest stretch of this connector
    # is its top end, where a label would sit inside the ring that marks one of the two
    # runs and read as that run's own annotation rather than as the pair's ratio.
    span = np.linspace(0.30, 0.70, 81)

    # The label is lifted clear of the line it belongs to. Set on the line, the dotted
    # connector runs through the digits and reads as a strikethrough; lifted, the dots
    # pass under the type and the two still read as one object.
    lift = 0.030

    def clearance(t):
        s0 = t * length
        out = 1.0
        for s, e, r in proj:
            ds = max(0.0, abs(s - s0) - half)
            de = (0.0 if lift <= e <= lift + high
                  else min(abs(e - lift), abs(e - lift - high)))
            out = min(out, float(np.hypot(ds, de)) - r)
        return out

    # Within that middle stretch the label takes the emptiest point there is, and NEED is
    # the floor it has to clear. If the middle of the connector is ever too busy for a
    # line of 6 pt type, the assertion in panel_d stops the build rather than letting the
    # number be set on top of an endpoint.
    NEED = 0.05
    t_mid, best = max(((float(t), clearance(t)) for t in span), key=lambda tc: tc[1])
    p = p0 + t_mid * v + lift * nrm
    return (float(np.degrees(np.arctan2(v[1], v[0]))),
            x0 + p[0] / PANEL_W * (x1 - x0),
            y0 + p[1] / AX_H * (y1 - y0), best, t_mid)


def panel_d(ax, df, d):
    (x0, x1), (y0, y1) = D_XLIM, D_YLIM
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    b = np.linspace(x0 - 0.01, x1 + 0.01, 160)
    # Where each curve carries its value, and on which side. The two curves bracket the
    # point cloud, so each label hangs on the OUTSIDE of the pair and no label is written
    # into the band where the data is.
    for level, frac, side in ISO:
        t = (b + EPS) * np.exp(level) - EPS
        # GREY["faint"] is a 10% step from paper, which a laser print can drop; these
        # curves are the panel's only reference geometry, so they take the rule grey.
        ax.plot(b, t, color=GREY["rule"], lw=0.6, zorder=1)
        i = int(frac * len(b))
        ang = np.degrees(np.arctan2(
            (t[i + 4] - t[i - 4]) / (y1 - y0) * ax.bbox.height,
            (b[i + 4] - b[i - 4]) / (x1 - x0) * ax.bbox.width))
        _BOXED.append((ax.text(b[i], t[i], f"  log gap {level:.2f}", fontsize=SMALL,
                               color=GREY["text"], rotation=ang, rotation_mode="anchor",
                               va=side, ha="center", zorder=2), PANEL_W))
    hidden = {(p[1].method, p[1].seed_index) for p in d["coincident"]}
    for m in METHODS:
        sub = df[df.method == m]
        keep = [r for r in sub.itertuples() if (m, r.seed_index) not in hidden]
        ax.scatter([r.background_mean for r in keep], [r.target_mean for r in keep],
                   s=19 * SHAPE_AREA[SHAPE[m]], marker=SHAPE[m], color=COLOR[m],
                   zorder=3, **RIM)
    # Two runs of different optimizers land on the same predicted (T, B). No marker size
    # separates them, so the later one is drawn OPEN and larger, around the filled one,
    # and both are named beside the glyph. Round 2 saw one marker hiding another here;
    # the hiding is the data, and this makes it readable rather than pretending it away.
    for a, c in d["coincident"]:
        ax.scatter([c.background_mean], [c.target_mean], s=46 * SHAPE_AREA[SHAPE[c.method]],
                   marker=SHAPE[c.method], facecolors="none", edgecolors=COLOR[c.method],
                   linewidths=0.8, zorder=4)
        x_r = (c.background_mean - x0) / (x1 - x0) - 0.022
        y_r = (c.target_mean - y0) / (y1 - y0) + 0.012
        for s, col in ((LABELS[c.method], COLOR[c.method]), (" + ", STRUCT["text"]),
                       (LABELS[a.method], COLOR[a.method]))[::-1]:
            t = ax.text(x_r, y_r, s, transform=ax.transAxes, fontsize=SMALL, color=col,
                        va="bottom", ha="right")
            _BOXED.append((t, PANEL_W))
            x_r -= meas(s, SMALL) / PANEL_W
    # The title's ratio, made visible as two specific runs rather than asserted, with
    # the number on the link itself. The connector is dotted and hairline so it reads as
    # "these two", not as a fitted line through twenty-five points.
    a, c = d["t_pair"]
    ax.plot([a.background_mean, c.background_mean], [a.target_mean, c.target_mean],
            lw=0.4, ls=(0, (1.0, 1.6)), color=STRUCT["muted"], zorder=2)
    ax.scatter([a.background_mean, c.background_mean], [a.target_mean, c.target_mean],
               s=86, facecolors="none", edgecolors=STRUCT["muted"], linewidths=0.7,
               zorder=4)
    # The ratio is written along the connector itself, on the clearest stretch of it, so
    # the number cannot be read as belonging to any other mark. ------------------- 48-49
    ratio_s = f"{d['t_ratio']:.2f}× T"
    ang, bx, ty, clear, t_mid = connector_pose(df, d, meas(ratio_s, SMALL))
    assert clear >= 0.05, (clear, t_mid)
    assert 0.2 <= t_mid <= 0.8, t_mid
    d["ratio_label"] = {"t_along_connector": round(t_mid, 3),
                        "clearance_in": round(float(min(clear, 1.0)), 3)}
    _BOXED.append((ax.text(bx, ty, ratio_s, fontsize=SMALL, color=STRUCT["text"],
                           rotation=ang, rotation_mode="anchor", va="bottom",
                           ha="center", zorder=5), PANEL_W))
    ax.set_xticks([0.25, 0.30, 0.35, 0.40, 0.45])
    ax.set_yticks([0.8, 1.0, 1.2, 1.4, 1.6])
    ax.set_xlabel("B, mean of the 24 non-target heads")
    ax.set_ylabel("T, midbrain–hindbrain boundary")


# ---------------------------------------------------------------------------

def main():
    resolved = RESOLVED
    df, ladder = load_and_validate()
    d = derive(df, ladder)

    # Exactly one pair of runs coincides in panel d, so the open-marker device there
    # means one thing. A second pair would need a second treatment, not a silent reuse
    # of this one. The pair must also be cross-method, or the label naming two
    # optimizers would be wrong. ---------------------------------------------- 48-49
    assert len(d["coincident"]) == 1, d["coincident"]
    assert d["coincident"][0][0].method != d["coincident"][0][1].method

    # Panel c's title and panel c's table now quote ONE reference between them: AdaLead's
    # mean endpoint. The title prints the two deficits against it and the table prints the
    # mean itself, so the two blocks have to be two views of one number. Recomputed here
    # straight from the 25 endpoints, not from the groupby the panels read. ----- 50-52
    ad = float(df[df.method == "adalead"].log_gap.mean())
    assert abs(ad - d["ad_mean"]) < 1e-12, (ad, d["ad_mean"])
    for m in GRADIENT:
        assert abs((ad - float(df[df.method == m].log_gap.mean())) - d["deficit"][m]) < 1e-12

    # The title prints ONE fold range for both arms, so that range has to contain both
    # arms' own ranges, or the title understates one of them. --------------------- 53
    f_lo, f_hi = d["fold_all"]
    assert all(f_lo <= d["fold"][m][0] and d["fold"][m][1] <= f_hi for m in GRADIENT), \
        (d["fold_all"], d["fold"])

    d["st"].to_csv(HERE / "summary_statistics.csv")
    d["ps"].to_csv(HERE / "paired_differences.csv", index=False)

    # Round 4 read the page as text-bound, and these two titles were the clearest case:
    # each printed, over two lines, numbers that the table or the glyph an inch below it
    # printed again. Each title now states its panel's finding in one line and lets the
    # panel carry the numbers once. The claim is unchanged; the second copy of it is gone.
    titles = {
        (0, 0): f"Five optimizers’ endpoint means span {d['spread']:.2f} log gap",
        (1, 0): "The same five starts do not separate AdaLead from ISM",
        (0, 1): "Gradient arms end below AdaLead on far fewer rows",
        (1, 1): "Near-equal log gap does not fix target activity",
    }
    # A title states a finding, and a finding is one line here. Row 1's titles were two
    # lines each in round 4 and the row band was sized to them. --------------------- 50
    assert all(len(textwrap.wrap(t, TITLE_CHARS)) == 1 for t in titles.values()), titles
    # The numbers those two titles stopped printing have to still be somewhere on the
    # page, or shortening a title would have dropped a result instead of de-duplicating
    # one. The page is searched for them after it is drawn, below.
    MUST_APPEAR = [f"{d['t_ratio']:.2f}"] + \
                  [fmt_fold(*d["fold"][m]) for m in GRADIENT] + \
                  [f"{d['deficit'][m]:.2f}" for m in GRADIENT]
    layout(titles)
    H = L["H"]

    fig = plt.figure(figsize=(W, H))

    ftext(fig, TEXT_X, HEAD_TOP, "Supplementary Figure 3", size=BODY,
          color=STRUCT["text"], fontweight="bold")
    wrapped(fig, TEXT_X, HEAD_TOP + TITLE_LEAD + 0.040, HEAD_BODY, HEAD_CHARS, TEXT_W,
            color=STRUCT["text"])

    ax_a = panel_head(fig, 0, 0, "a", titles[(0, 0)])
    panel_a(ax_a, df, d)
    subnote(fig, 0, 0)

    ax_b = panel_head(fig, 1, 0, "b", titles[(1, 0)])
    panel_b(ax_b, d)
    subnote(fig, 1, 0)

    ax_c = panel_head(fig, 0, 1, "c", titles[(0, 1)])
    band_in = panel_c(ax_c, df, ladder, d)
    subnote(fig, 0, 1)

    ax_d = panel_head(fig, 1, 1, "d", titles[(1, 1)])
    panel_d(ax_d, df, d)
    subnote(fig, 1, 1, gap=d["gap_pair"])

    y = L["foot_top"]
    for block, color in (
        (FOOT_EPS, STRUCT["text"]),
        (FOOT_GPU, STRUCT["text"]),
        (FOOT_CHECK.format(t_lo=d["t_lo"], t_hi=d["t_hi"]), WONG["vermillion"]),
    ):
        y += wrapped(fig, TEXT_X, y, block, HEAD_CHARS, TEXT_W, color=color) * LINE_H

    # Panel c's table sits in the axes' own top band, so the band has to clear the
    # highest value the panel draws. Checked against the data, not against the render. 54
    lo_c, hi_c = ax_c.get_ylim()
    band_floor = hi_c - band_in / AX_H * (hi_c - lo_c)
    assert band_floor > float(df.log_gap.max()) + 0.03, (band_floor, df.log_gap.max())

    fig.canvas.draw()
    rend = fig.canvas.get_renderer()
    dpi = fig.dpi

    # Nothing may run off the page. A clipped line of type is a figure that is missing
    # a fact without saying so, and no visual check catches the last word reliably. 55-56
    for t in fig.texts:
        bb = t.get_window_extent(rend)
        assert bb.x0 >= -1 and bb.x1 <= W * dpi + 1, (
            f"figure text runs off the page: {t.get_text()[:60]!r}")
        assert bb.y0 >= -1 and bb.y1 <= H * dpi + 1, (
            f"figure text runs off the page vertically: {t.get_text()[:60]!r}")

    # ...and no line of wrapped or direct-labelled type may be wider than the box it was
    # written for. This is the assert that makes the measured wrap a check rather than a
    # hope: a panel note that spilled into the gutter would pass the off-page test. -- 57
    for t, max_in in _BOXED:
        w_in = t.get_window_extent(rend).width / dpi
        assert w_in <= max_in + 0.012, (
            f"line {w_in:.3f} in wide exceeds its {max_in:.3f} in box: "
            f"{t.get_text()[:70]!r}")

    # Panel c's top band is a band only while nothing else reaches into it. The table and
    # the panel's direct labels are two sets of type inside one axes, and the renderer is
    # the only thing that knows whether they touch: the "Ledidi median" label sits under
    # the table's last row and both are set at the left edge. ---------------------- 59
    table_floor = min(t.get_window_extent(rend).y0 for t in TABLE_TEXT)
    band_clear_pt = min((table_floor - t.get_window_extent(rend).y1) / dpi * 72
                        for t in PANEL_C_TEXT)
    assert band_clear_pt >= 3.0, f"panel c type is {band_clear_pt:.1f} pt from the table"

    # Round 4's reading was that the page is text-bound. These two numbers are the two
    # sides of that: how many words a reader has to get through, and how much of the page
    # the four plotting rectangles hold. Both are checked, not just printed. ----- 60-61
    all_text = [t.get_text() for t in fig.texts]
    for ax in (ax_a, ax_b, ax_c, ax_d):
        all_text += [t.get_text() for t in ax.texts]
        all_text += [ax.get_xlabel(), ax.get_ylabel()]
        all_text += [lab.get_text() for lab in ax.get_xticklabels() + ax.get_yticklabels()]
    words = sum(len(s.split()) for s in all_text)
    assert words <= WORD_MAX, (words, WORD_MAX)
    page = " ".join(all_text)
    for s in MUST_APPEAR:
        assert s in page, f"a title dropped {s!r} and nothing else on the page prints it"

    paths = save_all(fig, OUT_STEM)
    plt.close(fig)

    # Every plotted value must lie inside its axes: a point silently clipped by a hand-set
    # limit is a figure that lies, and no visual check reliably catches one. ---------- 58
    for ax, xs, ys in (
        (ax_a, None, df.log_gap),
        (ax_b, pd.concat([d["pv"][m] - d["pv"].ism for m in METHODS if m != "ism"]), None),
        (ax_c, df.forward_passes, df.log_gap),
        (ax_d, df.background_mean, df.target_mean),
    ):
        for vals, lo_hi in ((xs, ax.get_xlim()), (ys, ax.get_ylim())):
            if vals is None:
                continue
            lo, hi = sorted(lo_hi)
            assert float(np.min(vals)) >= lo and float(np.max(vals)) <= hi, ax

    plot_frac = 4 * PANEL_W * AX_H / (W * H)
    co = d["coincident"][0]
    (HERE / "validation.json").write_text(json.dumps({
        "rows": int(len(df)),
        "shared_starts": 5,
        "source_summaries_verified": int(len(df)),
        "ratio_epsilon": EPS,
        "scaffold": "pIGLET14a / GRCz11 chr14:32,826,253 / beta_globin_min 129 bp / "
                    "mNeonGreen + SV40 polyA",
        "score_formula_max_abs_error": float(np.max(np.abs(
            df.log_gap - np.log((df.target_mean + EPS) / (df.background_mean + EPS))))),
        "real_scaffold_verified": True,
        "ledidi_corrected_setpoint": 5.0,
        "synthetic_values": False,
        "mean_spread_log_gap": d["spread"],
        "adalead_minus_ism": [d["ad_ism"], d["ad_ism_lo"], d["ad_ism_hi"]],
        "ledidi_median_endpoint": d["led_median"],
        "search_arms_below_ledidi_at_19800": d["below"],
        "gradient_forward_rows": {m: list(d["rows"][m]) for m in GRADIENT},
        "gradient_fold_fewer_rows_vs_60000": {
            m: [round(d["fold"][m][0], 1), round(d["fold"][m][1], 1)] for m in GRADIENT},
        "gradient_fold_fewer_rows_combined_printed_in_panel_c_title":
            fmt_fold(*d["fold_all"]),
        "panel_c_reference_arm": {
            "method": "adalead", "budget_rows": BUDGET, "mean_endpoint": d["ad_mean"],
            "note": "columns 1-2 are against its 60,000 rows, column 3 against its mean "
                    "endpoint; over these five shared starts the difference of means is "
                    "the mean paired difference.",
        },
        "gradient_log_gap_below_adalead_mean": {m: round(d["deficit"][m], 4)
                                                for m in GRADIENT},
        "max_target_ratio_at_equal_log_gap": d["t_ratio"],
        "coincident_pair_panel_d": {
            "runs": [f"{r.method} s{r.seed_index}" for r in co],
            "target_mean": [round(r.target_mean, 6) for r in co],
            "background_mean": [round(r.background_mean, 6) for r in co],
            "log_gap_difference": round(abs(co[0].log_gap - co[1].log_gap), 6),
        },
        "target_prediction_range": [d["t_lo"], d["t_hi"]],
        "panel_d_ratio_label": d["ratio_label"],
        "figure_mm": [round(W * 25.4, 1), round(H * 25.4, 1)],
        "plot_area_fraction": round(plot_frac, 3),
        "words_on_page": words,
        "panel_c_table_band_in": round(band_in, 3),
        "panel_c_data_height_in": round((1.25 - YC_LO) / (YC_HI - YC_LO) * AX_H, 3),
        "panel_title_lines": {f"{c}{r}": n for (c, r), n in L["title_lines"].items()},
        "measured_wrap_chars": {"figure_body": HEAD_CHARS, "panel_note": NOTE_CHARS,
                                "in_panel": IN_PANEL_CHARS},
        "font_resolved": resolved,
        "unverified_on_page": [
            "legacy chr4 + EBFP T ~ 10.4 (SI-X3 source README); SI-1/SI-2 record T ~ 1.6 "
            "at eps = 0.1, so the ~10x ratio is flagged on the figure for the author."
        ],
    }, indent=2) + "\n")

    print(f"font: {resolved}")
    print(f"page: {W * 25.4:.0f} x {H * 25.4:.1f} mm | plot area {plot_frac:.1%} | "
          f"{words} words (max {WORD_MAX})")
    print(f"panel d ratio label at t = {d['ratio_label']['t_along_connector']} along the "
          f"connector, {d['ratio_label']['clearance_in']:.3f} in clear")
    print(f"wrap: body {HEAD_CHARS} ch, note {NOTE_CHARS} ch, in-panel {IN_PANEL_CHARS} ch")
    print(f"titles (lines): " + ", ".join(f"{c}{r}={n}" for (c, r), n in L["title_lines"].items()))
    print(f"panel c band {band_in:.3f} in, floor {band_floor:.3f} vs data max "
          f"{df.log_gap.max():.3f}, nearest in-panel type {band_clear_pt:.1f} pt below; "
          f"trajectory height {(1.25 - YC_LO) / (YC_HI - YC_LO) * AX_H:.2f} in")
    print(f"panel d coincident: {co[0].method} s{co[0].seed_index} + {co[1].method} "
          f"s{co[1].seed_index} at T={co[0].target_mean:.4f}/{co[1].target_mean:.4f}")
    print(f"findings: spread {d['spread']:.4f} | AdaLead-ISM {d['ad_ism']:+.4f} "
          f"[{d['ad_ism_lo']:+.4f}, {d['ad_ism_hi']:+.4f}] | Ledidi median "
          f"{d['led_median']:.4f} | below at 19,800: {d['below']} | T ratio "
          f"{d['t_ratio']:.3f} | fold fewer rows: "
          + ", ".join(f"{LABELS[m]} {d['fold'][m][0]:.0f}-{d['fold'][m][1]:.0f}x"
                      for m in GRADIENT))
    for k, p in paths.items():
        print(f"  wrote {p}")


if __name__ == "__main__":
    main()
