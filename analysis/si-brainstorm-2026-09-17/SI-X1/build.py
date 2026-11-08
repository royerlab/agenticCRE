"""SI-X1 — cross-locus ISM: same score, different sequence, route-dependent transfer.

Three claims, one per panel, each re-derived from the frozen records on every build:

  a  The endpoint objective score is nearly the same at all three loci, so a reader who
     looks only at endpoint scores would conclude the locus does not matter.
  b  Descriptive, not causal: three endpoints reached from ONE shared start share 54.5% of
     their positions PAIRWISE, 3.0 points above a retention-conditioned null. The panel
     says the sequences differ; it does not isolate locus from run history.
  c  The score carries the locus claim: a design re-scored at a locus it was not optimized
     at keeps a median 30% (MHB) or 66% (adaxial) of its own log gap. Route medians run
     6% to 88%, and three of the 96 off-diagonal scores fall below zero.

Honesty notes that are printed ON the figure, not only here:

  * Every log gap on this page is ln[(T + 0.1)/(B + 0.1)]. epsilon = 0.1 is recorded in all
    48 run records and asserted below. A log gap at a different epsilon is a different
    number and is not comparable to this page.
  * The reporter construct is PROVISIONALLY assigned. It is in no run record; it is
    inferred from the run date, and the page says so in those words rather than asserting
    the construct and qualifying it twenty lines later. No panel draws T or B.
  * The oracle CHECKPOINT is recorded nowhere in the 48 records. The atlas family is
    derivable, because the recorded stage string "16hpf" is in the Zebrahub Decima
    timepoint vocabulary and in no DanioCell stage group, and the two share no stage
    strings. The checkpoint file and its hash remain unverified and are flagged on the
    figure for the author to confirm.

Standing choices, kept because each earlier review asked for them:

  * Panel b says PAIRWISE wherever the pooled identity appears. Under the title "One
    start, three loci" the bare figure could be read as positions conserved across all
    three endpoints, which is not the plotted quantity.
  * The null is named a simple retention-conditioned null, its replacement draw is stated
    as uniform among the OTHER THREE bases, and "3.0 points above" carries no "only": the
    null's assumptions do not establish practical equivalence.
  * The construct is stated once, as provisional, inside the unverified block, never as
    fact in the provenance strip.
  * Each target name in a, b and c is set in the body ink. Grey is only separators and
    reference lines. A name that says which biology a group of marks belongs to is
    information, not chrome.
  * Each target's pooled median in panel c is DRAWN, as a dotted rule across that target's
    six routes, rather than recited in a title with no mark carrying it.

Round 6 restyles the page to the author's hand-tightened Figure 1 (ruling of 2026-11-08).
The data, the scales and the marks are untouched. What changed is the page:

  * No panel titles and no subtitles. The three sentence titles, the two key lines and
    the two in-panel paragraphs are in caption.md, verbatim.
  * No provenance strip and no unverified block on the page. Both are in caption.md, and
    the unverified block is also a flag for the author to answer.
  * Each panel keeps its letter, its axis labels, its tick labels, one short key drawn
    with the real mark, and the numbers a reader has to be able to state: the three
    per-locus means, the floor identity, the two named route medians and the two pooled
    medians.
  * The page is 170 x 108 mm, from 170 x 149.6 mm, because the text left it.

Round 5 changes, from the independent review of round 4, which read the lower margin as
crowded and could not count eight points in some columns:

  * Every point in panels b and c is placed by ``swarm``, which measures the distance to
    each point already placed and offsets the next one until it clears a printed marker
    diameter. The fixed ladder it replaces put two points with similar values at adjacent
    slots, and the pair printed as one mark; the page claims eight observations per group,
    so eight must be countable.
  * The footer loses 14 words and the page gains a measured gap under panel c's axis
    label. ``check_footer_gap`` asserts that gap, so a later edit that grows the footer
    fails the build rather than closing the gap by a hundredth of an inch at a time.
  * Panel c's twelve columns are clustered in pairs by the locus each route starts from,
    so the route labels no longer run as one unbroken line of type across 170 mm.
  * The two route medians named in panel c's title, the lowest and the highest, carry
    their values beside their own bars. The title's range is now readable off the marks.
  * Panel b's null states that the replacement base is drawn UNIFORMLY among the other
    three, which is the assumption the stated expectation needs; "1 of 3" named the
    allowed bases without stating the weight.

Round 4 kept: one-line in-panel blocks in panel b, a single-line rotated y label in
panel c with the denominator and the epsilon written on the 100% reference instead,
labelled pooled-median rules, and ``check_clearance`` measuring that no annotation box
contains a plotted point.

Run:  /home/yang-joon.kim/.conda/envs/litemind_env/bin/python build.py
"""
from __future__ import annotations

import json
from datetime import datetime
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.text as mtext

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "manuscript-figs" / "harness"))
from agstyle import (apply, ax_at, width_in, save_all, panel_letter,
                     WONG, GREY, STRUCT, BODY, SMALL, TINY, tidy)

P = Path(__file__).resolve().parent
#: Where the renders land. Unset, they stay in this tree under ``_render/``, mirroring the
#: manuscript layout; the installer sets AGCRE_MS_ROOT to a manuscript checkout. Nothing
#: writes into the manuscript repo by default.
import os  # noqa: E402
_MS_ROOT = Path(os.environ.get("AGCRE_MS_ROOT",
                               Path(__file__).resolve().parents[1] / "_render"))
OUT = _MS_ROOT / "supp_figures/Fig1_agent-architecture/FigS_cross_locus_ism/SI-X1"

EPS = 0.1                       # the ONE epsilon on this page; asserted against the records
LOCI = ["MHB_default", "pIGLET14a", "pIGLET24b"]
SHORT = {"MHB_default": "chr4", "pIGLET14a": "14a", "pIGLET24b": "24b"}
CELLS = ["MHB", "adaxial"]
CELL_LONG = {"MHB": "midbrain–hindbrain boundary", "adaxial": "adaxial cell"}
CARGO_DEFAULT_CHANGED = datetime(2026, 7, 3)

# Zebrahub Decima stage vocabulary and the DanioCell stage groups, copied from
# agenticCRE/src/agenticcre/data/stage_vocabularies.py. They are copied rather than
# imported so this builder stays standalone over the frozen records; the assert below
# is what makes the copy safe to trust.
ZEBRAHUB_TIMEPOINTS = ["10hpf", "12hpf", "14hpf", "16hpf", "19hpf", "24hpf",
                       "2dpf", "3dpf", "5dpf", "10dpf"]
DANIOCELL_STAGE_GROUPS = ["  3-4", "  5-6", "  7-9", " 10-12", " 14-21", " 24-34",
                          " 36-46", " 48-58", " 60-70", " 72-82", " 84-94", " 96-106",
                          "108-118", "120"]
ZEBRAHUB_HEADS = 304

# ---------------------------------------------------------------------------
# 1. Load and check the frozen records.  Every assert here is an INVARIANT: if it
#    fires the data changed under the figure, and the figure is wrong, not the check.
# ---------------------------------------------------------------------------

s = pd.read_csv(P / "data/cross_locus_summary.csv")
t = pd.read_csv(P / "data/cross_locus_transfer_matrix.csv")
q = pd.read_csv(P / "data/endpoint_sequences.csv")

assert len(s) == len(q) == 48 and len(t) == 144
assert q.best_sequence.str.len().eq(200).all() and q.start_sequence.str.len().eq(200).all()
assert set(s.locus) == set(q.locus) == set(t.optimized_at) == set(t.evaluated_at) == set(LOCI)
assert set(s.celltype_label) == set(q.celltype) == set(t.celltype) == set(CELLS)
assert not s.duplicated(["celltype_label", "locus", "condition_name"]).any()
assert not t.duplicated(["celltype", "condition", "optimized_at", "evaluated_at"]).any()
assert np.allclose(s.log_gap, np.log((s.target_mean + EPS) / (s.background_mean + EPS)))
assert np.allclose(t.log_gap, np.log((t.target_mean + EPS) / (t.background_mean + EPS)))
assert np.allclose(q.target_mean, s.target_mean) and np.allclose(q.background_mean, s.background_mean)
assert q.epsilon.eq(EPS).all()
assert s.objective_mode.eq("log_gap").all()

# 5 random + 3 endogenous starts in every target x locus block, and 8 designs per
# transfer cell.  The denominator is constant across every mark on this page.
kind = np.where(q.condition.str.startswith("random"), "random", "endogenous")
q = q.assign(kind=kind)
blocks = q.groupby(["celltype", "locus"]).kind.value_counts().unstack()
assert (blocks["random"] == 5).all() and (blocks["endogenous"] == 3).all()
assert t.groupby(["celltype", "optimized_at", "evaluated_at"]).size().eq(8).all()
assert t.is_native.sum() == 48 and (t.is_native == (t.optimized_at == t.evaluated_at)).all()

# The native rows of the transfer table and the endpoint table are two independent views
# of the same 48 numbers.  Reconciling them is the cheapest bug detector available here.
nat = t[t.is_native].set_index(["celltype", "condition", "optimized_at"]).log_gap
chk = s.set_index(["celltype_label", "condition_name", "locus"]).log_gap
assert max(abs(nat.loc[k] - v) for k, v in chk.items()) < 1e-6

# ---------------------------------------------------------------------------
# 2. Provenance the figure has to state: epsilon, scaffold, checkpoint.
# ---------------------------------------------------------------------------

raw = [json.loads(f.read_text()) for f in sorted((P / "data/raw_metadata").glob("*.json"))]
assert len(raw) == 48

eps_rec = [r.get("ratio_epsilon", r.get("log_gap_epsilon")) for r in raw]
assert all(e == EPS for e in eps_rec), "a run used a different epsilon; the page is no longer one scale"

stages = {r["timepoint"] for r in raw}
assert stages == {"16hpf"}, f"more than one stage recorded: {stages}"
stage = stages.pop()
# The two zebrafish checkpoints share no stage string, so the recorded stage identifies
# the atlas family even though no record names a checkpoint file.
assert not (set(ZEBRAHUB_TIMEPOINTS) & set(DANIOCELL_STAGE_GROUPS))
assert stage in ZEBRAHUB_TIMEPOINTS and stage not in DANIOCELL_STAGE_GROUPS

# The checkpoint itself is absent.  Assert the ABSENCE, so that if a re-freeze ever adds
# a checkpoint field the build fails and tells us to print it instead of the caveat.
CKPT_KEYS = ("checkpoint", "ckpt", "model_path", "weights", "model_hash", "model_version")
found_ckpt = sorted({k for r in raw for k in r if any(c in k.lower() for c in CKPT_KEYS)})
assert not found_ckpt, f"a checkpoint IS recorded now ({found_ckpt}); name it on the figure"
CHECKPOINT_VERIFIED = False

# The reporter cargo is absent too, and the figure says "provisionally assigned" rather
# than naming the construct as fact. Assert the absence that forces that wording.
CARGO_KEYS = ("cargo", "reporter", "construct", "plasmid", "backbone", "promoter")
found_cargo = sorted({k for r in raw for k in r if any(c in k.lower() for c in CARGO_KEYS)})
assert not found_cargo, f"a cargo IS recorded now ({found_cargo}); name it on the figure"

stamps = [datetime.fromisoformat(r["timestamp"]) for r in raw if r.get("timestamp")]
assert len(stamps) == 32, f"expected 32 timestamped records, got {len(stamps)}"
assert max(stamps) < CARGO_DEFAULT_CHANGED, "a run post-dates the construct default change"
run_days = sorted({d.date().isoformat() for d in stamps})
assert len(run_days) == 1
RUN_DAY = run_days[0]

# 16 of 48 records carry no locus field at all.  Which 16 is not an assumption: every
# endpoint sequence is unique across the 48, so the raw records join to the summary CSV
# through the sequence itself.  That join says the locus-free 16 are exactly the chr4
# runs, and that the 32 that do carry a locus agree with the CSV.  The figure states the
# split, so derive it rather than repeating what the audit note remembers.
seq_locus = dict(zip(q.best_sequence, q.locus))
assert len(seq_locus) == 48, "endpoint sequences are not unique; the join below is unsound"
no_locus = [r for r in raw if not r.get("insertion_site")]
has_locus = [r for r in raw if r.get("insertion_site")]
assert all(r["insertion_site"] == seq_locus[r["best_sequence"]] for r in has_locus)
assert {seq_locus[r["best_sequence"]] for r in no_locus} == {"MHB_default"}
n_locus_in_record = len(has_locus)
assert n_locus_in_record == 32 and len(no_locus) == 16

# ---------------------------------------------------------------------------
# 3. Derive panel b: observed PAIRWISE identity against a retention-conditioned null.
# ---------------------------------------------------------------------------

def identity(a: str, b: str) -> float:
    """Fraction of the 200 positions at which two elements carry the same base."""
    return sum(x == y for x, y in zip(a, b)) / 200.0


rows = []
for (ct, cond), g in q.groupby(["celltype", "condition"]):
    assert len(g) == 3 and g.start_sequence.nunique() == 1
    seq = g.set_index("locus").best_sequence
    start = g.start_sequence.iloc[0]
    keep = {l: identity(seq[l], start) for l in LOCI}      # retained from the shared start
    for a, b in combinations(LOCI, 2):
        # Null: each run independently changes its own (1 - keep) share of positions and
        # draws the replacement uniformly from the OTHER THREE bases.  Two runs then agree
        # where both kept the start, plus by chance where both changed it.
        exp = keep[a] * keep[b] + (1 - keep[a]) * (1 - keep[b]) / 3
        rows.append(dict(celltype=ct, condition=cond, pair=f"{SHORT[a]} vs {SHORT[b]}",
                         identity=100 * identity(seq[a], seq[b]), expected=100 * exp,
                         kind="random" if cond.startswith("random") else "endogenous"))
ident = pd.DataFrame(rows)
assert len(ident) == 48 and ident.groupby(["celltype", "pair"]).size().eq(8).all()

q["to_start"] = [100 * identity(r.best_sequence, r.start_sequence) for r in q.itertuples()]
KEEP_MEAN = float(q.to_start.mean())
KEEP_LO, KEEP_HI = float(q.to_start.min()), float(q.to_start.max())

# Control: two endpoints that share NO start, at the same locus.  A filter that cannot
# fire proves nothing, so assert this floor lands where random 200-mers land and below
# the observed identities it is being used to interpret.
ctl = [100 * identity(a, b)
       for (_, _), g in q.groupby(["celltype", "locus"])
       for a, b in combinations(g.best_sequence.tolist(), 2)]
CTL_MEAN, CTL_N = float(np.mean(ctl)), len(ctl)
assert CTL_N == 168
assert 20.0 < CTL_MEAN < 30.0, f"unrelated-start control at {CTL_MEAN:.1f}%, not near 25%"
assert CTL_MEAN < ident.identity.min()

# One start contributes three dependent pairs, so the test runs on the 16 starts.
per_start = ident.groupby(["celltype", "condition"])[["identity", "expected"]].mean()
assert len(per_start) == 16
W_STAT, W_P = stats.wilcoxon(per_start.identity, per_start.expected)
EXCESS = float((per_start.identity - per_start.expected).mean())
N_POS = int((per_start.identity > per_start.expected).sum())

# The null is computed PER PAIR, so the panel draws it per group rather than pooling it
# into one line a reader would carry between columns.
grp_obs = ident.groupby(["celltype", "pair"]).identity.mean()
grp_exp = ident.groupby(["celltype", "pair"]).expected.mean()

# ---------------------------------------------------------------------------
# 4. Derive panel c: fraction of its own native log gap a design keeps elsewhere.
# ---------------------------------------------------------------------------

t = t.assign(native_lg=[nat.loc[(r.celltype, r.condition, r.optimized_at)]
                        for r in t.itertuples()])
assert t.native_lg.min() > 0.4, "a native log gap near zero would make the ratio unstable"
t["retained"] = 100 * t.log_gap / t.native_lg
assert np.allclose(t.loc[t.is_native, "retained"], 100)
off = t[~t.is_native].copy()
assert len(off) == 96
ROUTES = [(a, b) for a in LOCI for b in LOCI if a != b]
route_med = off.groupby(["celltype", "optimized_at", "evaluated_at"]).retained.median()
assert len(route_med) == 12
WORST = route_med.idxmin(), float(route_med.min())
BEST = route_med.idxmax(), float(route_med.max())
ROUTE_LO, ROUTE_HI = float(route_med.min()), float(route_med.max())

# The pooled median gets a MARK in panel c, so the number in its label is the number the
# rule is drawn at.  48 transfers per target = 6 routes x 8 designs; assert the
# denominator the label prints rather than writing 48 into a string by hand.
pooled_med = off.groupby("celltype").retained.median()
pooled_n = off.groupby("celltype").size()
assert pooled_n.eq(48).all(), f"a target no longer has 48 transfers: {pooled_n.to_dict()}"

# The round-1 title read 6% as a lower limit while the panel showed points below zero.
# Count the negatives at build time and state them, so the claim cannot drift from them.
N_NEG = int((off.retained < 0).sum())
RET_MIN = float(off.retained.min())
assert RET_MIN < 0, "no design goes negative any more; the subtitle's negative count is stale"

# ---------------------------------------------------------------------------
# 5. Draw.
# ---------------------------------------------------------------------------

style = apply()
ACC = WONG["blue"]            # the one accent: an observation
SUMM = WONG["black"]          # the summary of a group of observations
FLAG = WONG["vermillion"]     # status only, never data: marks what is unverified
INK = STRUCT["text"]          # anything a reader must read, target names included

W = width_in("full")                       # 170 mm exactly
H = 4.285
fig = plt.figure(figsize=(W, H))
assert abs(fig.get_size_inches()[0] - 170 / 25.4) < 1e-9

#: Axes of panel a (two stacked sub-plots) and of panel b, in inches from the left.
X0, COL1, X1, COL2 = 0.60, 2.25, 3.42, 3.11
#: Panel letters. a and b share one baseline; c opens the second row. Each letter stands
#: left of every mark of its own panel, and B_X sets the column gap between a and b.
A_X, B_X, C_X = 0.14, 3.07, 0.14
LET_ROW1, LET_ROW2 = 0.10, 2.455

_FITS = []


def put(x_in, y_in, text, size=SMALL, color=INK, box=None, **kw):
    """Place figure text by inches from the top-left, and remember its width budget.

    *box* is the width in inches the string must fit.  Nothing is trusted by eye: the
    budget is checked against the rendered extent after the draw, so a string that grows
    past its column fails the build instead of running off the page.
    """
    a = fig.text(x_in / W, 1 - y_in / H, text, fontsize=size, va="top", ha="left",
                 color=color, **kw)
    if box is not None:
        _FITS.append((a, x_in, box, text))
    return a


def text_width_in(text, size=SMALL):
    """Width in inches of *text* as this figure's resolved font renders it."""
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    probe = fig.text(0, 0, text, fontsize=size)
    w = probe.get_window_extent(renderer=r).width / fig.dpi
    probe.remove()
    return w


def key_row(ax, x_start, y, entries, x_per_in, sample_in=0.13, gap_in=0.04,
            space_in=0.15):
    """Draw a one-line key along *y*, in the axes' own data units.

    Each entry draws the REAL mark it names, at the size the panel draws it, and the
    label follows it. Measured taste: a key draws the mark, carries no frame, and sits in
    the panel that first uses the vocabulary. The width of every label is measured from
    the rendered font, so a longer word moves the next entry instead of landing on it.
    Returns the right edge in data units, which the caller asserts against the panel.
    """
    x = x_start
    for draw, label in entries:
        draw(ax, x, x + sample_in * x_per_in, y)
        x += (sample_in + gap_in) * x_per_in
        annotate(ax, x, y, label, ha="left", va="center")
        x += (text_width_in(label) + space_in) * x_per_in
    return x - space_in * x_per_in


def check_fits():
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    over = []
    for a, x_in, box, text in _FITS:
        w = a.get_window_extent(renderer=r).width / fig.dpi
        if w > box + 1e-3:
            over.append(f"{w:.2f}in > {box:.2f}in: {text[:62]!r}")
    assert not over, "text does not fit its column:\n  " + "\n  ".join(over)


#: Every plotted observation, by axes, and every annotation that was placed in a gap
#: between observations. ``check_clearance`` is what makes "placed in a gap" a measurement
#: rather than something read off a proof at one zoom level.
_POINTS: dict = {}
_CLEAR: list = []


def mark(ax, xs, ys):
    """Record plotted points so an annotation placed near them can be checked."""
    _POINTS.setdefault(id(ax), []).extend(zip(np.asarray(xs, float), np.asarray(ys, float)))


#: Printed centre-to-centre distance, in inches, below which two markers read as one mark.
#: ``scatter`` draws a circle whose diameter in points is sqrt(s), so s = 9 is 3 pt; the
#: 1.22 factor leaves a visible sliver of paper between two touching marks at 170 mm.
MARKER_PT = 9
MARKER_CLEAR_IN = 1.22 * np.sqrt(MARKER_PT) / 72.0


def swarm(x_centre, ys, half, x_per_in, y_per_in, d_in=MARKER_CLEAR_IN):
    """Place one column of points so that no two print as a single mark.

    Points are laid down in order of increasing y, each at the smallest horizontal offset
    whose PRINTED distance to every point already placed is at least *d_in*. The fixed
    ladder this replaces ignores y, so two observations with similar values take adjacent
    slots and overlap; a panel that says eight observations has to show eight.

    *x_per_in* and *y_per_in* are the axes' data units per inch, which is what turns a
    distance in data units into the distance a reader actually sees. *half* is the widest
    offset the column may use. Failing to place a point raises, because silently stacking
    it back on top of another is the defect this function exists to remove.
    """
    ys = np.asarray(ys, float)
    out, placed = np.zeros(len(ys)), []
    for i in np.argsort(ys, kind="stable"):
        y = ys[i]
        cand = [0.0]
        for xo, yo in placed:
            dy = abs(y - yo) / y_per_in
            if dy < d_in:                       # only a near neighbour in y constrains x
                cand += [xo + np.sqrt(d_in ** 2 - dy ** 2) * x_per_in,
                         xo - np.sqrt(d_in ** 2 - dy ** 2) * x_per_in]
        for c in sorted(cand, key=abs):
            if abs(c) > half + 1e-9:
                continue
            if all(((c - xo) / x_per_in) ** 2 + ((y - yo) / y_per_in) ** 2
                   >= d_in ** 2 - 1e-9 for xo, yo in placed):
                out[i], _ = c, placed.append((c, y))
                break
        else:
            raise AssertionError(
                f"{len(ys)} points will not clear {d_in:.3f} in within ±{half} of the "
                f"column; widen the swarm or draw a smaller marker")
    return x_centre + out


def annotate(ax, x, y, text, pad_pt=1.5, color=INK, **kw):
    """Write inside an axes and register the box for the clearance check."""
    a = ax.text(x, y, text, fontsize=SMALL, color=color, **kw)
    _CLEAR.append((ax, a, pad_pt))
    return a


def check_clearance():
    """No registered annotation's rendered box may contain a plotted observation.

    An annotation written over a point hides data, and it is the failure that a text
    position chosen by eye produces first when the data move under it.
    """
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    bad = []
    for ax, a, pad in _CLEAR:
        bb = a.get_window_extent(renderer=r).expanded(1.0, 1.0)
        pad_px = pad * fig.dpi / 72.0
        pts = _POINTS.get(id(ax), [])
        hit = [(x, y) for x, y in pts
               if bb.x0 - pad_px <= ax.transData.transform((x, y))[0] <= bb.x1 + pad_px
               and bb.y0 - pad_px <= ax.transData.transform((x, y))[1] <= bb.y1 + pad_px]
        if hit:
            bad.append(f"{a.get_text()[:48]!r} covers {len(hit)} point(s), e.g. "
                       f"({hit[0][0]:.2f}, {hit[0][1]:.2f})")
    assert not bad, "an annotation is written over data:\n  " + "\n  ".join(bad)


def check_ylabel_fits():
    """A rotated y label must fit inside the height of the panel it labels.

    Round 3's two-line label was taller than panel c's frame and overhung it at both
    ends, which is how a label stops reading as a label.
    """
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    over = []
    for ax in fig.axes:
        lab = ax.yaxis.label
        if not lab.get_text().strip():
            continue
        h = lab.get_window_extent(renderer=r).height
        frame = ax.get_window_extent(renderer=r).height
        if h > frame + 1e-6:
            over.append(f"{lab.get_text()[:40]!r} is {h / fig.dpi:.2f} in tall in a "
                        f"{frame / fig.dpi:.2f} in panel")
    assert not over, "a y label does not fit its panel:\n  " + "\n  ".join(over)


def page_bottom():
    """Inches from the top of the page to the lowest rendered mark.

    Round 5 derived the page depth by adding up the footer it had just laid out. There is
    no footer now, so the depth is measured from what the figure actually drew.
    """
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    low = min(o.get_window_extent(renderer=r).y0
              for o in fig.findobj(mtext.Text)
              if o.get_text().strip() and o.get_visible())
    return H - low / fig.dpi


def check_type_floor():
    """No rendered string anywhere on the page below the 6 pt floor.

    Round 1 set the provenance strip and the unverified flag at 5 pt, and the review read
    the 5 pt tier as the least legible thing on a 170 mm proof.  The 5 pt tier is gone, so
    this sweeps every Text object the figure actually carries rather than trusting that.
    """
    small = sorted({round(o.get_fontsize(), 2)
                    for o in fig.findobj(mtext.Text)
                    if o.get_text().strip() and o.get_visible()
                    and o.get_fontsize() < SMALL - 1e-6})
    assert not small, f"type below the {SMALL} pt floor: {small} pt"


#: Word budget for the page's PROSE: every rendered string except tick labels and axis
#: labels, which name the marks rather than explain them.  Rounds 2 to 5 ran this budget
#: down from 318 words to 225 and the page still read as a methods sheet.  Round 6 applied
#: the author's ruling of 2026-11-08: a sentence, a footnote, a caveat, a definition, a
#: sample size and a status flag belong in the legend, and the page keeps the letters, the
#: axis furniture, one key per panel and the numbers a reader must be able to state.  What
#: survives is 34 words, so the budget is set at what the page draws.  Adding a sentence
#: fails the build, which is what this check is for.
PROSE_BUDGET = 34

#: Every rendered word, prose and axis furniture together.  The house ceiling is the
#: maximum of the seven exemplar main figures (check_main_figure.py X2), and this page has
#: three plotted panels with 21 categorical tick labels, so it spends most of the ceiling
#: on naming the marks rather than on explaining them.
TOTAL_WORD_BUDGET = 102


def count_words():
    """Words in every visible rendered string, split prose from axis furniture.

    A token counts when it carries a letter or a digit, so the arithmetic in "ε = 0.1"
    costs one word rather than three. Counting "=" as a word would push the budget onto
    the punctuation of a formula instead of onto the sentences, which is the opposite of
    what the budget is for.
    """
    fig.canvas.draw()
    furniture = set()
    for a in fig.axes:
        furniture |= {id(o) for o in (list(a.get_xticklabels()) + list(a.get_yticklabels())
                                      + [a.xaxis.label, a.yaxis.label, a.title])}
    prose = chrome = 0
    for o in fig.findobj(mtext.Text):
        txt = o.get_text().strip()
        if not txt or not o.get_visible():
            continue
        n = sum(1 for w in txt.split() if any(c.isalnum() for c in w))
        if id(o) in furniture:
            chrome += n
        else:
            prose += n
    return prose, chrome


# --- panel a -----------------------------------------------------------------
spread = {ct: float(s[s.celltype_label == ct].groupby("locus").log_gap.mean().max()
                    - s[s.celltype_label == ct].groupby("locus").log_gap.mean().min())
          for ct in CELLS}
# The per-locus spread and the largest single-start swing were the panel's subtitle. They
# are numbers about the means the panel prints, so they moved to caption.md with the rest
# of the sentences; the three means themselves stay on the page.
swing = s.groupby(["celltype_label", "condition_name"]).log_gap.agg(lambda v: v.max() - v.min())
SWING = float(swing.max())
panel_letter(fig, "a", x=A_X / W, y=1 - LET_ROW1 / H)

#: Two stacked sub-plots, one per target. The step is the sub-plot height plus the room
#: the target name needs: the white between them has to stay NARROWER than the gap
#: between the two rows of panels, or a reader cannot see where panel a ends.
A_TOP, A_H, A_STEP = 0.40, 0.73, 0.95
a_axes = []
for k, ct in enumerate(CELLS):
    top = A_TOP + k * A_STEP
    put(X0, top - 0.145, CELL_LONG[ct], box=COL1)
    ax = ax_at(fig, X0, top, COL1, A_H, frame=True)
    d = s[s.celltype_label == ct]
    # One observation is one blue, at one strength, in all three panels. Round 5 drew
    # these trajectories a third of the way to white so that the eight starts would not
    # bury the black mean; the independent review read the paler blue as a second, weaker
    # category of observation. The line stays thin and the mean stays heavier, so the
    # summary still reads without the tint doing that work.
    for _, g in d.groupby("condition_name"):
        v = g.set_index("locus").loc[LOCI].log_gap
        ax.plot(range(3), v, "-o", color=ACC, alpha=0.85, lw=0.75, ms=1.9, zorder=2)
        mark(ax, range(3), v)
    m = d.groupby("locus").log_gap.mean().loc[LOCI]
    ax.plot(range(3), m, "-o", color=SUMM, lw=1.15, ms=2.6, zorder=3)
    lo, hi = d.log_gap.min(), d.log_gap.max()
    rng = hi - lo
    # The three mean values go in one row above the data, aligned over their own ticks.
    # Attached labels landed inside the trajectory bundle in round 1; a reserved row is
    # the same information in clear space, and the spacing is identical for all three.
    for j, v in enumerate(m):
        annotate(ax, j, hi + 0.21 * rng, f"{v:.2f}", ha="center", va="bottom",
                 color=SUMM, zorder=5)
    ax.set_ylim(lo - 0.10 * rng, hi + 0.40 * rng)
    ax.set_xlim(-0.32, 2.32)
    ax.set_xticks(range(3))
    ax.set_xticklabels([SHORT[l] for l in LOCI] if k == 1 else ["", "", ""])
    if k == 1:
        ax.set_xlabel("optimized at", fontsize=SMALL, labelpad=2)
    a_axes.append(ax)

# One rotated label for both sub-plots: both plot the same quantity and only the range
# differs, so two copies of the word would be two copies of the same fact. Its x comes
# from the rendered tick labels rather than from a guess, so it cannot land on them, and
# the assert keeps it right of panel a's letter. epsilon left the label with the other
# definitions; it is in caption.md, and all 48 runs record the one value.
fig.canvas.draw()
_r = fig.canvas.get_renderer()
A_TICK_X = min(t.get_window_extent(renderer=_r).x0 for a in a_axes
               for t in a.get_yticklabels() if t.get_text().strip()) / fig.dpi
A_LAB_X = A_TICK_X - 0.04
assert A_LAB_X > A_X + 0.02, "the shared y label would stand left of panel a's letter"
fig.text(A_LAB_X / W, 1 - (A_TOP + 0.5 * (A_STEP + A_H)) / H, "log gap",
         rotation=90, ha="right", va="center", fontsize=SMALL, color=INK)

# --- panel b -----------------------------------------------------------------
EXP_MEAN = float(ident.expected.mean())
# The pooled identity, the excess over the null, the null's two assumptions and the
# signed-rank test were a title, a subtitle and a two-line block inside the panel. All
# four are statements about the marks rather than names for them, so all four are in
# caption.md. The panel keeps the marks, one key and the measured floor.
panel_letter(fig, "b", x=B_X / W, y=1 - LET_ROW1 / H)

# Panel b's frame opens at the same height as panel a's first sub-plot and closes level
# with panel a's last, so the two panels of the row read as one band.
B_H, B_YLIM = 1.79, (22.0, 70.0)
ax = ax_at(fig, X1, A_TOP, COL2, B_H, frame=True)
groups = [(ct, p) for ct in CELLS for p in [f"{SHORT[a]} vs {SHORT[b]}"
                                            for a, b in combinations(LOCI, 2)]]
# Data units per inch, which is what decides whether two marks touch on paper. The limits
# are fixed here rather than after plotting, because the swarm has to know them.
B_YPI = (B_YLIM[1] - B_YLIM[0]) / B_H
B_XPI = 6.2 / COL2
for j, (ct, pair) in enumerate(groups):
    d = ident[(ident.celltype == ct) & (ident.pair == pair)]
    assert len(d) == 8
    # The null bar first, so the observed mean reads on top of it.
    ax.plot([j - 0.33, j + 0.33], [grp_exp.loc[(ct, pair)]] * 2, color=GREY["mid"],
            lw=1.1, ls=(0, (2.6, 1.8)), zorder=2)
    xs = swarm(j, d.identity.to_numpy(), 0.33, B_XPI, B_YPI)
    ax.scatter(xs, d.identity, s=MARKER_PT, color=ACC, alpha=0.85, lw=0, zorder=3)
    mark(ax, xs, d.identity)
    ax.plot([j - 0.26, j + 0.26], [d.identity.mean()] * 2, color=SUMM, lw=1.3, zorder=4)
# One pooled reference: the floor for 200 bp of DNA, measured on these very endpoints.
# The axis starts at 22% rather than 0 because that floor sits near 25%.
ax.axhline(CTL_MEAN, color=GREY["rule"], lw=0.6, ls=(0, (3, 2)), zorder=1)
# No mark falls in the 26-43% band, so the band carries the annotation instead of sitting
# empty.  Assert it, because an annotation written over data is the failure this prevents.
marks = np.concatenate([ident.identity.to_numpy(), grp_exp.to_numpy(), grp_obs.to_numpy()])
assert not ((marks > 26.0) & (marks < 43.0)).any(), "the annotation band now holds data"
# The key draws the two summary marks at the weight the panel draws them, on one line in
# the empty band the assert above guards. The words the key used to carry are in
# caption.md: what the null assumes, what it conditions on and how far the observation
# sits above it.
B_KEY_Y = 39.5
assert 26.0 < B_KEY_Y < 43.0, "the key no longer sits in the band that holds no mark"
b_key_right = key_row(
    ax, -0.52, B_KEY_Y,
    [(lambda a, x0, x1, y: a.plot([x0, x1], [y, y], color=SUMM, lw=1.3, zorder=4), "mean"),
     (lambda a, x0, x1, y: a.plot([x0, x1], [y, y], color=GREY["mid"], lw=1.1,
                                  ls=(0, (2.6, 1.8)), zorder=2), "null")],
    B_XPI)
assert b_key_right < 2.4, f"panel b's key reaches x = {b_key_right:.2f} and crosses the target split"
# The floor is a measured number a reader has to be able to state, so it stays on the
# page, at the line it measures. What it is the floor OF is in caption.md.
annotate(ax, -0.52, CTL_MEAN + 0.9, f"{CTL_MEAN:.1f}%", ha="left", va="bottom")
ax.set_ylim(*B_YLIM)
# The spine runs the whole axis. Round 5 stopped it at the 25.1% line as a range frame,
# and the independent review of round 6 read the stopped spine as a hard lower bound on
# identity. It is not one: 25.1% is the MEAN of the 168 unrelated-start pairs, whose own
# spread runs down to 18.5%, and 19 of those 168 sit below the 22% axis floor. A spine
# that stops at a mean asserts a limit the data deny, so it stops at the axis instead.
ax.set_xlim(-0.6, 5.6)
ax.set_yticks([30, 40, 50, 60, 70])
ax.set_xticks(range(6))
ax.set_xticklabels([p for _, p in groups], fontsize=SMALL)
ax.set_ylabel("pairwise identity (%)", fontsize=SMALL, labelpad=2)
# The target name sits above the frame, as it does in panels a and c: one convention for
# the one thing that names which biology a block of marks belongs to.
for k, ct in enumerate(CELLS):
    ax.text(1 + 3 * k, 1.03, CELL_LONG[ct], transform=ax.get_xaxis_transform(),
            ha="center", va="bottom", fontsize=SMALL, color=INK)
# The separator divides the two targets' DATA, so it stops at the marks rather than
# running the whole height of the frame.
ax.plot([2.5, 2.5], [float(np.floor(CTL_MEAN)), 70], color=GREY["band"], lw=0.6,
        zorder=0)

# --- panel c -----------------------------------------------------------------
(wc, wa, wb), wv = WORST[0], WORST[1]
(bc, ba, bb), bv = BEST[0], BEST[1]
panel_letter(fig, "c", x=C_X / W, y=1 - LET_ROW2 / H)

C_TOP, C_H = 2.585, 1.38
# The lower limit was -19 to hold a sentence under the zero line. The sentence is in
# caption.md, so the limit comes back to where the marks and the key need it. The tick
# set, the scale and every plotted value are unchanged.
C_YLIM = (-12.0, 124.0)
C_W = X1 + COL2 - X0
ax = ax_at(fig, X0, C_TOP, C_W, C_H, frame=True)
cols = [(ct, a, b) for ct in CELLS for a, b in ROUTES]
# The two routes that leave the same locus sit as a pair, with a wider gap to the next
# pair. The locus a route starts from is then carried by position, and the twelve labels
# stop reading as one unbroken line of type across 170 mm.
CX = [j + 0.45 * (j // 2) for j in range(12)]
C_XLIM = (CX[0] - 0.45, CX[-1] + 0.45)
C_YPI = (C_YLIM[1] - C_YLIM[0]) / C_H
C_XPI = (C_XLIM[1] - C_XLIM[0]) / C_W
for j, (ct, a, b) in enumerate(cols):
    d = off[(off.celltype == ct) & (off.optimized_at == a) & (off.evaluated_at == b)]
    assert len(d) == 8
    xs = swarm(CX[j], d.retained.to_numpy(), 0.36, C_XPI, C_YPI)
    ax.scatter(xs, d.retained, s=MARKER_PT, color=ACC, alpha=0.85, lw=0, zorder=3)
    mark(ax, xs, d.retained)
    ax.plot([CX[j] - 0.32, CX[j] + 0.32], [d.retained.median()] * 2, color=SUMM,
            lw=1.3, zorder=4)
# The 100% rule and the zero rule stay; the sentences that defined them do not. What 100%
# is a ratio of, and how many observations fall below zero, are in caption.md. The y axis
# carries both numbers as ticks, so the reference a reader needs is drawn and labelled.
ax.axhline(100, color=GREY["rule"], lw=0.6, ls=(0, (3, 2)), zorder=1)
ax.axhline(0, color=GREY["rule"], lw=0.6, zorder=1)

# The weakest and the strongest route carry their own numbers beside their own bars. The
# title that named the range is gone, so these two marks are now the only place the range
# is stated. Both labels go to the LEFT of their bar, into the column gap, where the
# neighbouring route's points sit far below; check_clearance measures that.
for (lct, la, lb), lv in (WORST, BEST):
    j = cols.index((lct, la, lb))
    annotate(ax, CX[j] - 0.44, lv, f"{lv:.0f}%", ha="right", va="center", color=SUMM)
# Each target's pooled median is a MARK, and the mark now carries its own number beside
# it. The rule is finer and sparser than a route median bar: at reduction the two nearly
# coincide on four routes, and a reader has to be able to tell which is which.
# Both labels sit under the left end of their own rule, at the same inset. Round 5 put
# one above and one below, to clear the first route of each target; the independent review
# read the two sides as a difference that meant something. Under is the side that is free
# for both, and check_clearance measures that it stays free.
POOL_INSET, POOL_DY = 0.10, -3.0
for k, ct in enumerate(CELLS):
    x0, x1 = CX[6 * k] - 0.45, CX[6 * k + 5] + 0.45
    ax.plot([x0, x1], [pooled_med[ct]] * 2, color=SUMM, lw=0.55,
            ls=(0, (0.9, 3.0)), zorder=2)
    ax.text(0.5 * (x0 + x1), 1.03, CELL_LONG[ct], transform=ax.get_xaxis_transform(),
            ha="center", va="bottom", fontsize=SMALL, color=INK)
    annotate(ax, x0 + POOL_INSET, pooled_med[ct] + POOL_DY, f"{pooled_med[ct]:.0f}%",
             ha="left", va="top")
# The key names the two summary marks that the "pooled" and the route labels used to
# carry in words. Both samples are drawn at the weight the panel draws them, on one line
# in the band between the highest mark and the target names.
C_KEY_Y = 117.0
c_key_right = key_row(
    ax, CX[0] - 0.40, C_KEY_Y,
    [(lambda a, x0, x1, y: a.plot([x0, x1], [y, y], color=SUMM, lw=1.3, zorder=4),
      "route median"),
     (lambda a, x0, x1, y: a.plot([x0, x1], [y, y], color=SUMM, lw=0.55,
                                  ls=(0, (0.9, 3.0)), zorder=2), "pooled median")],
    C_XPI)
assert c_key_right < CX[5], f"panel c's key reaches x = {c_key_right:.2f} and crosses the target split"
ax.set_ylim(*C_YLIM)
# The spine runs the whole axis, as panel b's does. Round 5 bounded it to the rounded
# extremes of the plotted ratios; the independent review read the open lower-left corner
# that leaves as a defect, and two spine conventions on one page are one too many. The
# bounds survive as the extent of the target separator, which divides DATA.
C_LO = float(min(0.0, np.floor(off.retained.min() / 5) * 5))
C_HI = float(max(100.0, np.ceil(off.retained.max() / 5) * 5))
ax.set_xlim(*C_XLIM)
ax.set_yticks([0, 20, 40, 60, 80, 100])
ax.set_xticks(CX)
ax.set_xticklabels([f"{SHORT[a]}→{SHORT[b]}" for _, a, b in cols], fontsize=SMALL)
ax.set_ylabel("log gap kept (%)", fontsize=SMALL, labelpad=2)
ax.set_xlabel("optimized at → evaluated at", fontsize=SMALL, labelpad=2)
ax.plot([0.5 * (CX[5] + CX[6])] * 2, [C_LO, C_HI], color=GREY["band"], lw=0.6, zorder=0)

# --- the page is finished: measure it ----------------------------------------
# The provenance strip and the unverified block used to close the page. Both are in
# caption.md now, and the unverified block is also a flag for the author to answer: no
# run record names the Decima checkpoint or the reporter cargo, the construct is assigned
# from the run date, and 16 of the 48 loci are read from the summary CSV. Nothing on the
# page asserts any of the three, and nothing on the page withdraws them either, so the
# build still asserts the absences that made them caveats.
BOTTOM = page_bottom()
assert BOTTOM <= H + 5e-3, f"content runs {BOTTOM - H:.2f} in past the page; set H >= {BOTTOM:.2f}"
assert H - BOTTOM < 0.10, f"{H - BOTTOM:.2f} in of empty page below the content; set H = {BOTTOM + 0.07:.2f}"
check_fits()
check_clearance()
check_ylabel_fits()
check_type_floor()
PROSE_WORDS, CHROME_WORDS = count_words()
assert PROSE_WORDS <= PROSE_BUDGET, (
    f"{PROSE_WORDS} words of prose on the page, budget {PROSE_BUDGET}; "
    f"cut a sentence, do not raise the budget")
assert PROSE_WORDS + CHROME_WORDS <= TOTAL_WORD_BUDGET, (
    f"{PROSE_WORDS + CHROME_WORDS} words on the page, house ceiling "
    f"{TOTAL_WORD_BUDGET}; shorten a label, do not raise the ceiling")

paths = save_all(fig, OUT)
plt.close(fig)

# ---------------------------------------------------------------------------
# 6. Record what the build derived.
# ---------------------------------------------------------------------------

ident.to_csv(P / "data/sequence_identity_derived.csv", index=False)
report = {
    "figure_size_in": [round(W, 4), round(H, 4)],
    "figure_size_mm": [round(W * 25.4, 1), round(H * 25.4, 1)],
    "font_resolved": style,
    "words_on_page": {"prose": PROSE_WORDS, "axis_furniture": CHROME_WORDS,
                      "total": PROSE_WORDS + CHROME_WORDS, "prose_budget": PROSE_BUDGET,
                      "total_budget": TOTAL_WORD_BUDGET},
    "bottom_margin_in": round(H - BOTTOM, 4),
    "marker_clearance_in": round(float(MARKER_CLEAR_IN), 4),
    "epsilon": EPS,
    "stage": stage,
    "checkpoint_verified": CHECKPOINT_VERIFIED,
    "cargo_recorded": False,
    "atlas_family_derived_from_stage": "Zebrahub Decima",
    "run_day": RUN_DAY,
    "records_with_locus": n_locus_in_record,
    "records_without_locus_all_chr4": True,
    "records_with_timestamp": len(stamps),
    "native_log_gap_mean": {ct: s[s.celltype_label == ct].groupby("locus").log_gap.mean()
                            .loc[LOCI].round(4).to_dict() for ct in CELLS},
    "native_log_gap_spread": {k: round(v, 4) for k, v in spread.items()},
    "identity_observed_pairwise_mean": round(float(ident.identity.mean()), 4),
    "identity_expected_mean": round(EXP_MEAN, 4),
    "identity_excess_points": round(EXCESS, 4),
    "identity_per_group": {f"{ct} {pair}": {"observed": round(float(grp_obs.loc[(ct, pair)]), 2),
                                            "null": round(float(grp_exp.loc[(ct, pair)]), 2)}
                           for ct, pair in groups},
    "native_log_gap_max_single_start_swing": round(SWING, 4),
    "identity_wilcoxon": {"n_starts": len(per_start), "W": float(W_STAT),
                          "p": float(W_P), "n_positive": N_POS},
    "endpoint_to_start_identity_mean": round(KEEP_MEAN, 4),
    "endpoint_to_start_identity_range": [round(KEEP_LO, 4), round(KEEP_HI, 4)],
    "unrelated_start_control": {"mean": round(CTL_MEAN, 4), "n": CTL_N},
    "retained_median_percent": pooled_med.round(2).to_dict(),
    "retained_transfers_per_target": pooled_n.to_dict(),
    "retained_route_median_range": [round(ROUTE_LO, 2), round(ROUTE_HI, 2)],
    "retained_worst_route": {"celltype": wc, "optimized_at": wa, "evaluated_at": wb,
                             "median_percent": round(wv, 2)},
    "retained_best_route": {"celltype": bc, "optimized_at": ba, "evaluated_at": bb,
                            "median_percent": round(bv, 2)},
    "retained_negative_count": N_NEG,
    "retained_minimum_percent": round(RET_MIN, 2),
    "outputs": {k: str(v) for k, v in paths.items()},
}
(P / "verification.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(report, indent=2))
