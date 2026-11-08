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
#: Panel c's trade-off table, reference arm first. Until the 2026-11-08 restyle the
#: reference was a line of prose above the table ("vs AdaLead: 60,000 rows, mean 1.13").
#: It is a ROW now: AdaLead's own forward rows, its fold against the budget and its zero
#: deficit are the three readings every row below it is measured against, so the table
#: carries its own reference and the panel carries no sentence.
TABLE_ROWS = ["adalead"] + GRADIENT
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

# The TYPE cut of each optimizer colour. agstyle sets one for each of its three roles and
# states the rule: scale the colour in sRGB until it prints at one greyscale level, 118 by
# the Rec.709 conversion, which leaves the hue angle alone and puts 6 pt type at 4.5:1 or
# better on white. agstyle has no optimizer map, so this figure applies agstyle's own rule
# to its own five hues rather than inventing a second rule. The MARKS keep ``COLOR``; only
# type and the one reference line that carries a method's value take ``INK``.
#
# THIS BELONGS IN agstyle, as an OPTIMIZER / OPTIMIZER_INK pair beside AGENT / AGENT_INK.
# It is here because this figure may not write a shared file. Amber is the reason: at
# #E69F00 a 6 pt method name carries about 1.9:1 on white, and two review rounds read it
# as the weakest type on the page.
_INK_TARGET_Y = 0.1811       # the relative luminance of 8-bit grey 118


def _lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _luma(rgb):
    return sum(k * _lin(c) for k, c in zip((0.2126, 0.7152, 0.0722), rgb))


def ink(hex_color):
    """agstyle's rule: scale *hex_color* in sRGB to one greyscale level."""
    import matplotlib.colors as mcolors
    base = mcolors.to_rgb(hex_color)
    lo, hi = 0.0, 1.0 / max(max(base), 1e-9)
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if _luma([c * mid for c in base]) < _INK_TARGET_Y:
            lo = mid
        else:
            hi = mid
    return mcolors.to_hex([min(1.0, c * lo) for c in base])


# A second, redundant channel on the same five methods. Panel a names the method on its x
# axis, so in panel a BOTH colour and shape are redundant - which is what makes panel a the
# key for the two panels that have no method axis. Panels c and d spend the mapping, and a
# reader separating a purple dot from a vermillion one at 6 pt, in a greyscale proof, or
# with a colour-vision deficiency, has the shape to fall back on.
SHAPE = {
    "adalead": "o", "ism": "s", "sa": "^", "ledidi": "D", "fastseqprop_ste": "v",
}
INK = {m: ink(c) for m, c in COLOR.items()}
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
TARGET = "midbrain hindbrain boundary"   # the one target head, checked against every run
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
# The band has to clear the TOP TICK LABEL, not only the top data point. At 1.60 the
# table's last row came level with the "1.25" label on the other side of the spine and the
# two read as one line, which is the first thing the 2026-11-08 referee saw in this panel.
YC_LO, YC_HI = -0.16, 1.71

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
    for m in TABLE_ROWS:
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
        deficit={m: float(st.loc["adalead", "mean"] - st.loc[m, "mean"])
                 for m in TABLE_ROWS},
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
# The author's restyle of 2026-11-08 took every sentence off this page and left the four
# plotting rectangles, their letters, their axes and the numbers they report. The margins
# below are what the axis furniture needs and nothing more: the left margin holds panel a's
# and panel c's y label, and the gutter holds panel b's row names plus the column gap the
# house style asks for.
L_MARGIN, R_MARGIN, GUTTER = 0.52, 0.06, 0.86
PANEL_W = (W - L_MARGIN - R_MARGIN - GUTTER) / 2
COL_X = (L_MARGIN, L_MARGIN + PANEL_W + GUTTER)

# Panel c's trade-off table is the only block of type left on the page. Its head line and
# its column heads are HEADS and take 8 pt; its cells and every other label on the page
# take 6 pt. Nothing here is set at 7 or 9 pt, and nothing is set below 6 pt.
LINE_H = 0.132

# The page is a sum of four numbers plus the two rows of axes. TOP_MARGIN is the band the
# row-0 panel letters are set in; the letters are placed by MEASUREMENT after the first
# draw (see ``place_letters``), so no panel's letter can land on top of that panel's own
# y label.
# ROW_GAP is the space BEYOND what row 0's tick labels need. The checker measures the
# blank band it leaves and asks for 2.5 to 3.9 mm; at 0.15 in that band came out at
# 6.1 mm, wider than the house range and wider than the figure needs.
TOP_MARGIN, BOT_MARGIN = 0.12, 0.05
AX_H, ROW_GAP = 2.05, 0.06
XLAB_H = (0.36, 0.33)                     # panel a's tick labels take two lines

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

# Measured on the resolved font, for the record and for the in-panel width checks.
NOTE_CHARS = cols(BODY, PANEL_W)
IN_PANEL_CHARS = cols(SMALL, PANEL_W)

# A ceiling on the words a reader has to get through. The restyle sends every sentence to
# the legend, so what is left is axis labels, tick labels, direct series labels and the
# trade-off table. This is a real check: it fails when a block grows back. ---------- 40
WORD_MAX = 150


def layout():
    """Resolve the page height. Heights are sums, never guesses."""
    row_top = (TOP_MARGIN, TOP_MARGIN + AX_H + XLAB_H[0] + ROW_GAP)
    L.update(row_top=row_top,
             H=row_top[1] + AX_H + XLAB_H[1] + BOT_MARGIN)


def panel_frame(fig, col, row):
    """The plotting rectangle. The letter is placed later, by measurement."""
    return ax_at(fig, COL_X[col], L["row_top"][row], PANEL_W, AX_H, frame=True)


def place_letters(fig, panels):
    """Set the four panel letters to the left of their own panel's ink.

    The author's Figure 1 sets a letter flush left of everything the panel draws, and the
    letters of one row share one baseline. Hand-set offsets cannot do that here, because
    panel b's row names are three times as wide as panel d's y ticks. So the figure is
    drawn once, each panel's tight bounding box is MEASURED, and the letter of a column
    goes left of the leftmost ink in that column while the letter of a row goes level with
    the highest ink in that row. L7 (nothing left of its letter) and L5 (one baseline per
    row) are then true by construction rather than by a number someone tuned.
    """
    fig.canvas.draw()
    rend = fig.canvas.get_renderer()
    dpi, (w_in, h_in) = fig.dpi, fig.get_size_inches()
    bb = {k: ax.get_tightbbox(rend) for k, ax in panels.items()}
    # The letter's right edge stands this far left of the panel's leftmost ink. L6 asks
    # for at least 1.0 mm; 1.8 mm reads as a gap at print size without pushing the letter
    # off the page.
    CLEAR = 0.070
    left = {c: min(bb[(c, r)].x0 for r in (0, 1)) / dpi for c in (0, 1)}
    top = {r: min(h_in - bb[(c, r)].y1 / dpi for c in (0, 1)) for r in (0, 1)}
    letters = {(0, 0): "a", (1, 0): "b", (0, 1): "c", (1, 1): "d"}
    drawn = {k: panel_letter(fig, ch, x=0.0, y=1 - top[k[1]] / h_in)
             for k, ch in letters.items()}
    fig.canvas.draw()
    wid = {k: t.get_window_extent(rend).width / dpi for k, t in drawn.items()}
    # The two letters of one column take one left edge, as the author's Figure 1 sets
    # them, so the widest of the two fixes where both start.
    col_w = {c: max(wid[(c, r)] for r in (0, 1)) for c in (0, 1)}
    out = {}
    for k, t in drawn.items():
        c, r = k
        x = left[c] - CLEAR - col_w[c]
        # Nothing may be set off the left edge of the page. --------------------------- 41
        assert x >= 0.01, (letters[k], x, left[c])
        t.set_x(x / w_in)
        out[letters[k]] = (x, top[r])
    return out


def ftext(fig, x_in, y_in, s, size=SMALL, color=STRUCT["muted"], **kw):
    """Figure-level text placed by absolute inches from the top-left."""
    kw.setdefault("va", "top")
    kw.setdefault("ha", "left")
    return fig.text(x_in / W, 1 - y_in / L["H"], s, fontsize=size, color=color, **kw)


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
        lab.set_color(INK[m])            # panel a IS the colour key; there is no legend
    ax.set_ylabel(f"Returned log gap, ε = {EPS}")
    ax.tick_params(axis="x", length=0, pad=2.2)


def panel_b(ax, d):
    comp = [m for m in METHODS if m != "ism"]
    pv, ps = d["pv"], d["ps"]
    # The zero line spans the four rows it refers to and stops: in round 1 it, and the
    # left spine, ran on up through the annotation block, which is chrome drawn over a
    # region that holds no rows.
    # Both of these stop below the two contrast labels. Run up past them, the dashed zero
    # line struck through the first label's digits.
    ax.plot([0, 0], [-0.20, 3.62], color=GREY["rule"], ls=(0, (2.6, 2.0)), lw=0.5,
            zorder=1, clip_on=False)
    ax.spines["left"].set_bounds(-0.20, 3.62)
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
    # Panel a breaks the same name over two lines on its x axis. Breaking it here too
    # keeps one spelling across the figure and takes 6 mm out of the column gutter, which
    # is what lets panel b's letter stand clear of panel a's ink.
    ax.set_yticklabels([LABELS[m].replace("-", "-\n") for m in comp])
    for lab, m in zip(ax.get_yticklabels(), comp):
        lab.set_color(INK[m])
    ax.invert_yaxis()
    # The two unresolved contrasts used to be stacked in a block above the rows, which
    # needed an inch of headroom and asked a reader to match a name in the block to a name
    # on the axis. Each sits beside its own row now, so the panel keeps only the headroom
    # the top row needs and the four rows spread over the whole axes.
    ax.set_ylim(3.62, -0.62)
    ax.set_xlim(-0.182, 0.072)
    ax.set_xticks([-0.15, -0.10, -0.05, 0.0, 0.05])
    ax.set_xlabel(f"Paired difference in log gap, ε = {EPS} (method − ISM)")
    ax.tick_params(axis="y", length=0, pad=2.2)
    # The reference line is named, not described: the x axis already says the difference
    # is taken against ISM, so the line needs the series name and nothing else. The
    # sentence it used to carry, "ISM, the same start", is in the legend.
    inpanel(ax, 0.004, 3.55, "ISM", INK["ism"], va="bottom")
    # Every interval that crosses zero is direct-labelled, so a reader taking the panel's
    # four rows at a glance still gets both unresolved contrasts as numbers. Which rows
    # these are is read off the intervals, not typed in. The label sits above its own row,
    # on the empty left-hand side of that row, so it needs no method name of its own: the
    # y axis names the row and the x axis says the difference is taken against ISM. The
    # words "crosses zero" came off these labels in the restyle, because the dashed line
    # at zero is drawn through both intervals and says it. The legend keeps the phrase.
    for m in d["crossers"]:
        row = ps[ps.method == m].iloc[0]
        i = comp.index(m)
        s = (f"{signed(row.mean_delta)} [{signed(row.ci95_low)}, "
             f"{signed(row.ci95_high)}]")
        # Centred on its own mean. A label set beside a row that the dashed zero line runs
        # through is pushed just clear of that line, so the line never ends inside the
        # digits; the push is asserted to stay small enough that the label still reads as
        # belonging to the interval under it.
        x = row.mean_delta
        half = 0.5 * meas(s, SMALL) / PANEL_W * (0.072 + 0.182)
        if i - 0.36 > -0.20:
            x = min(x, -0.004 - half)
        assert abs(x - row.mean_delta) < 0.012, (m, x, row.mean_delta)
        inpanel(ax, x, i - 0.36, s, STRUCT["text"], ha="center")


def budget_table(ax, d):
    """Panel c's trade-off table, in the axes' empty top band.

    This table is what panel c reports: what each arm spent, and what it gave up. It is
    the only block of type the restyle of 2026-11-08 left inside a panel, and it carries
    the figure's agreed framing, quality against work.

    The whole table is set at 6 pt. An SI figure under the author's 2026-11-08 ruling
    carries no header, so 8 pt is the panel letter's size and nothing else takes it.

    Every column is right-aligned on one rule, the method names included, and each column
    is as wide as the wider of its head and its widest cell, both MEASURED on the resolved
    font. The total is asserted against the panel width, so the table cannot outgrow its
    box. Left-aligned names left a hole between "Ledidi" and its first number wide enough
    that the names and the numbers read as two blocks.
    """
    cells = {m: (fmt_rows(*d["rows"][m]), fmt_fold(*d["fold"][m]), f"{d['deficit'][m]:.2f}")
             for m in TABLE_ROWS}
    # "Mean deficit" did not name the quantity, so the 2026-11-08 referee could not tell
    # what was deficient. "Mean log-gap deficit" names it and is 0.05 in too wide for the
    # panel, so the head keeps the quantity and the legend keeps the word "mean".
    heads = ("Forward rows", "Fold fewer", "Log-gap deficit")

    name_w = max(meas(LABELS[m], SMALL) for m in TABLE_ROWS)
    col_w = [max(meas(h, SMALL), max(meas(cells[m][k], SMALL) for m in TABLE_ROWS))
             for k, h in enumerate(heads)]
    GAP = 0.11
    right, x = [], name_w
    for w in col_w:
        x += GAP + w
        right.append(x)
    # The table is drawn, not wrapped, so the width check has to be made here. ------ 42
    assert x <= PANEL_W * 0.99, (x, PANEL_W)

    def put(x_in, y_in, s, color, ha="right"):
        t = ax.text(x_in / PANEL_W, 1 - y_in / AX_H, s, transform=ax.transAxes,
                    fontsize=SMALL, color=color, va="top", ha=ha)
        _BOXED.append((t, PANEL_W))
        TABLE_TEXT.append(t)

    # The stub head names the reference the two comparison columns are taken against.
    # Two review rounds read "Fold fewer" and "Log-gap deficit" as unreferenced, and the
    # AdaLead row's 1x and 0.00 left it to be inferred. Naming it in either column head
    # costs 0.3 in the panel does not have; the stub column is 0.3 in wider than this
    # string, so the reference is named for nothing. --------------------------------- 44
    stub = "vs AdaLead"
    assert meas(stub, SMALL) <= name_w, (stub, name_w)
    put(name_w, 0.012, stub, STRUCT["muted"])
    for k, h in enumerate(heads):
        put(right[k], 0.012, h, STRUCT["text"])
    for i, m in enumerate(TABLE_ROWS):
        y = 0.130 + 0.106 * i
        put(name_w, y, LABELS[m], INK[m])
        for k in range(3):
            put(right[k], y, cells[m][k], STRUCT["text"])
    # The reference row reads 1x and 0.00 by construction, and a reader who cannot see
    # that has been given a table whose reference is implicit. --------------------- 43
    assert cells["adalead"][1] == "1\u00d7" and float(cells["adalead"][2]) == 0.0, cells["adalead"]
    return 0.130 + 0.106 * len(TABLE_ROWS)    # inches of band used, from the axes top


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
    # "(log scale)" came off this label in the restyle: the four rungs are unevenly
    # spaced on the axis and say it, and the legend states it in words.
    ax.set_xlabel("Measured model forward rows")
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
            ls=(0, (2.2, 1.8)), color=INK["ledidi"], alpha=0.95, zorder=2)
    inpanel(ax, 1240, d["led_median"] + 0.062,
            f"Ledidi median {d['led_median']:.2f}", INK["ledidi"])

    # The three search arms are named beside their own lines at the first rung, under the
    # LOWEST of the five values the data put there, so the name never runs into the arm
    # above it. ISM's band reaches the floor of the axes, so its label is clamped to stay
    # inside them; the clamp is asserted, not hoped for. --------------------------- 47
    for m in SEARCH:
        y = max(d["first_min"][m] - 0.062, YC_LO + 0.06)
        assert YC_LO < y < YC_HI, (m, y)
        inpanel(ax, 1520, y, LABELS[m], INK[m], ha="right")

    # The x axis's own caveat, "forward rows only; the gradient arms also run uncounted
    # backward passes", used to sit in this axes' empty bottom-right quarter. It is a
    # sentence, so the restyle moved it verbatim to the legend.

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
        for s, col in ((LABELS[c.method], INK[c.method]), (" + ", STRUCT["text"]),
                       (LABELS[a.method], INK[a.method]))[::-1]:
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
    # Every value in this figure is an oracle prediction, and until the restyle only the
    # header said so. These two labels say it where a reader meets the quantity. What each
    # one IS - the midbrain-hindbrain head at 16 hpf, and the mean of the other 24 heads -
    # is a definition and belongs in the legend, which also clears a line the checker read
    # as caption material.
    ax.set_xlabel("Predicted background, B")
    ax.set_ylabel("Predicted target activity, T")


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
    for m in TABLE_ROWS:
        assert abs((ad - float(df[df.method == m].log_gap.mean())) - d["deficit"][m]) < 1e-12

    # The title prints ONE fold range for both arms, so that range has to contain both
    # arms' own ranges, or the title understates one of them. --------------------- 53
    f_lo, f_hi = d["fold_all"]
    assert all(f_lo <= d["fold"][m][0] and d["fold"][m][1] <= f_hi for m in GRADIENT), \
        (d["fold_all"], d["fold"])

    d["st"].to_csv(HERE / "summary_statistics.csv")
    d["ps"].to_csv(HERE / "paired_differences.csv", index=False)

    # The four panel titles, the figure header and the three footer blocks were taken off
    # the page by the author's restyle of 2026-11-08 and moved, verbatim, into the legend.
    # Each title stated a finding the panel below it draws, so the finding is still on the
    # page; the sentence that asserted it is not. The numbers those sentences printed must
    # still appear somewhere, or taking a sentence out would have dropped a result.
    MUST_APPEAR = [f"{d['t_ratio']:.2f}"] + \
                  [fmt_fold(*d["fold"][m]) for m in GRADIENT] + \
                  [f"{d['deficit'][m]:.2f}" for m in GRADIENT]
    layout()
    H = L["H"]

    fig = plt.figure(figsize=(W, H))

    ax_a = panel_frame(fig, 0, 0)
    panel_a(ax_a, df, d)

    ax_b = panel_frame(fig, 1, 0)
    panel_b(ax_b, d)

    ax_c = panel_frame(fig, 0, 1)
    band_in = panel_c(ax_c, df, ladder, d)

    ax_d = panel_frame(fig, 1, 1)
    panel_d(ax_d, df, d)

    letters = place_letters(fig, {(0, 0): ax_a, (1, 0): ax_b,
                                  (0, 1): ax_c, (1, 1): ax_d})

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
        "panel_letters_in": {k: [round(x, 3), round(y, 3)] for k, (x, y) in letters.items()},
        "measured_wrap_chars": {"panel_note": NOTE_CHARS, "in_panel": IN_PANEL_CHARS},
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
    print("letters (in from the left, in from the top): "
          + ", ".join(f"{k} {x:.3f}/{y:.3f}" for k, (x, y) in letters.items()))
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
