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
from agstyle import (apply, ax_at, tint, width_in, save_all, panel_letter,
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
H = 5.89
fig = plt.figure(figsize=(W, H))
assert abs(fig.get_size_inches()[0] - 170 / 25.4) < 1e-9

X0, COL1, X1, COL2 = 0.60, 2.25, 3.42, 3.11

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


def wrap(text, box, size):
    """Greedily break *text* into lines that each render within *box* inches."""
    r = fig.canvas.get_renderer()
    probe = fig.text(0, 0, "", fontsize=size)

    def width(sub):
        probe.set_text(sub)
        return probe.get_window_extent(renderer=r).width / fig.dpi

    lines, cur = [], ""
    for word in text.split(" "):
        trial = f"{cur} {word}".strip()
        if cur and width(trial) > box:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    if cur:
        lines.append(cur)
    probe.remove()
    return lines


def put_block(x_in, y_in, paragraphs, box, size=SMALL, lead=0.128, gap=0.048, color=INK):
    """Lay a wrapped text block from the top down.

    Returns the inch depth it used and the artists it placed, so the caller can measure
    the block against what sits above it rather than trusting the arithmetic.
    """
    y, drawn = y_in, []
    for para in paragraphs:
        for line in wrap(para, box, size):
            drawn.append(put(x_in, y, line, size=size, box=box, color=color))
            y += lead
        y += gap
    return y - y_in - gap, drawn


def band_text(ax, x, y_top, units_per_in, box, paragraphs, lead_in=0.115, gap_in=0.05,
              max_lines=None):
    """Lay a wrapped text block inside an axes, in that axes' own y units.

    The wrap is measured against the rendered font rather than counted by hand, so a
    string that grows cannot silently run off the panel. Returns the block's lower edge
    in data units, which the caller asserts against whatever sits below it.
    """
    y = y_top
    for para in paragraphs:
        lines = wrap(para, box, SMALL)
        assert max_lines is None or len(lines) <= max_lines, (
            f"{len(lines)} lines where {max_lines} is the budget; shorten the sentence, "
            f"do not raise the budget: {para[:70]!r}")
        for line in lines:
            annotate(ax, x, y, line, ha="left", va="top")
            y -= lead_in * units_per_in
        y -= gap_in * units_per_in
    return y + gap_in * units_per_in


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


def check_footer_gap(axis_label, footer_first, floor_in=0.15):
    """The footer must sit a measured distance below panel c's own axis label.

    Round 4's footer began 0.02 in under that label, and the two read as one block of
    small type. Measuring the gap is what keeps a later edit from closing it again by a
    hundredth of an inch at a time.
    """
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    gap = (axis_label.get_window_extent(renderer=r).y0
           - footer_first.get_window_extent(renderer=r).y1) / fig.dpi
    assert gap >= floor_in, (
        f"only {gap:.3f} in between panel c's axis label and the footer, floor {floor_in} in; "
        f"cut footer words or raise the panel, do not lower the floor")
    return gap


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
#: labels, which name the marks rather than explain them.  Round 2 carried 318 prose words
#: and read as a methods sheet; round 3 cut to 266 and the review still found the text
#: competing with the observations in panel b.  Round 4 moved the signed-rank test, the
#: null's retention input, the run-date argument and the record join into caption.md.  The
#: ceiling sits just above what that achieves, so a later edit that adds a sentence fails
#: the build and has to cut one.  Raising it is the thing this check exists to prevent.
#: Round 5 cut 14 more words out of the footer and 4 out of the panel keys, and spent 2 of
#: them labelling the two route medians the title names.
PROSE_BUDGET = 226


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


# Title width budgets, derived from the column geometry rather than guessed. Panel a's
# title has to stop clear of panel b's letter; a guessed budget let it run underneath.
PAD, GUT = 0.17, 0.12
A_X, B_X, C_X = 0.14, 0.14 + X1 - X0, 0.14
A_BOX = B_X - GUT - (A_X + PAD)
B_BOX = W - 0.16 - (B_X + PAD)
C_BOX = W - 0.16 - (C_X + PAD)


def title(x, y, letter, text, subs=(), box=2.6):
    panel_letter(fig, letter, x=x / W, y=1 - y / H)
    put(x + 0.17, y, text, size=BODY, color=INK, box=box)
    for k, line in enumerate(subs):
        put(x + 0.17, y + 0.185 + 0.128 * k, line, box=box)


# --- panel a -----------------------------------------------------------------
spread = {ct: float(s[s.celltype_label == ct].groupby("locus").log_gap.mean().max()
                    - s[s.celltype_label == ct].groupby("locus").log_gap.mean().min())
          for ct in CELLS}
# The title is a claim about the MEANS. Single starts swing much further, and saying so
# in the subtitle keeps the title from over-reading its own panel.
swing = s.groupby(["celltype_label", "condition_name"]).log_gap.agg(lambda v: v.max() - v.min())
SWING = float(swing.max())
title(A_X, 0.12, "a", "Locus barely changes the mean endpoint score",
      ("blue: one start; black: mean of the 8",
       f"per-locus means differ by ≤{max(spread.values()):.2f} log units; "
       f"one start by up to {SWING:.2f}"),
      box=A_BOX)

for k, ct in enumerate(CELLS):
    top = 0.80 + k * 1.00
    put(X0, top - 0.145, CELL_LONG[ct])
    ax = ax_at(fig, X0, top, COL1, 0.73, frame=True)
    d = s[s.celltype_label == ct]
    # The eight starts bundle tightly around the mean in the adaxial panel, so the
    # trajectory blue is only a third of the way to white and the mean markers are small:
    # at 170 mm the black line has to read as the summary without burying the bundle.
    for _, g in d.groupby("condition_name"):
        v = g.set_index("locus").loc[LOCI].log_gap
        ax.plot(range(3), v, "-o", color=tint(ACC, 0.34), lw=0.75, ms=1.9, zorder=2)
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
    ax.set_ylabel(f"log gap  (ε = {EPS})", fontsize=SMALL, labelpad=2)
    if k == 1:
        ax.set_xlabel("locus the element was optimized at", fontsize=SMALL, labelpad=2)

# --- panel b -----------------------------------------------------------------
EXP_MEAN = float(ident.expected.mean())
# The signed-rank test is in caption.md. It qualifies the excess rather than carrying the
# panel's claim, and on the page it put a second line of statistics above a panel whose
# result is already a descriptive one.
title(B_X, 0.12, "b", "One start, three loci, three different sequences",
      (f"mean pairwise identity {ident.identity.mean():.1f}%, {EXCESS:.1f} points above a "
       f"simple retention-conditioned null",),
      box=B_BOX)

B_H, B_YLIM = 1.87, (22.0, 70.0)
ax = ax_at(fig, X1, 0.67, COL2, B_H, frame=True)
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
B_UNITS_PER_IN = B_YPI                   # ylim span over the panel's drawn height
# One line each, asserted. The null's two assumptions stay, because they are what a
# reader has to accept to read the grey bars; the retention fraction they condition on,
# the 1/3 weight written as a formula and the signed-rank test are in caption.md.
# "uniform among the other 3" is the weight the stated expectation needs. "1 of 3 other
# bases" named the allowed bases and left the weight unsaid.
b_bottom = band_text(
    ax, -0.55, 38.5, B_UNITS_PER_IN, COL2 - 0.08,
    ["black: group mean; grey dash: that group's null (runs change positions "
     "independently; each replacement uniform among the other 3 bases)"],
    max_lines=2)
ctl_lab = annotate(ax, -0.55, CTL_MEAN + 1.5,
                   f"endpoints that share no start: {CTL_MEAN:.1f}% (n = {CTL_N})",
                   ha="left", va="bottom")
# The two in-panel blocks must not run into each other. Checking the arithmetic beats
# checking by eye, because the wrap depends on the resolved font.
CTL_TOP = CTL_MEAN + 1.5 + 0.115 * B_UNITS_PER_IN
assert b_bottom > CTL_TOP + 0.5, (
    f"the null key reaches {b_bottom:.1f}% and the floor label reaches {CTL_TOP:.1f}%")
ax.set_ylim(*B_YLIM)
# Range frame: the spine spans the values the panel carries, from the measured floor to
# the top tick. Drawing it down to ylim adds a centimetre of rule under the lowest mark.
ax.spines["left"].set_bounds(float(np.floor(CTL_MEAN)), 70)
ax.set_xlim(-0.6, 5.6)
ax.set_yticks([30, 40, 50, 60, 70])
ax.set_xticks(range(6))
ax.set_xticklabels([p for _, p in groups], fontsize=SMALL)
ax.set_ylabel("pairwise identity of two 200-bp endpoints (%)", fontsize=SMALL, labelpad=2)
for k, ct in enumerate(CELLS):
    ax.text(1 + 3 * k, 69.4, CELL_LONG[ct], ha="center", va="top", fontsize=SMALL,
            color=INK)
# The separator divides the two targets' DATA, so it spans the same range as the
# range-frame spine rather than running down through the annotation band.
ax.plot([2.5, 2.5], [float(np.floor(CTL_MEAN)), 70], color=GREY["faint"], lw=0.6,
        zorder=0)

# --- panel c -----------------------------------------------------------------
(wc, wa, wb), wv = WORST[0], WORST[1]
(bc, ba, bb), bv = BEST[0], BEST[1]
title(C_X, 2.93, "c",
      f"Score transfer depends on the route: medians run {ROUTE_LO:.0f}% to {ROUTE_HI:.0f}%",
      ("each point: one of the 8 designs; black bar: route median; dotted: pooled median",),
      box=C_BOX)

# The gap from panel c's subtitle to its frame is smaller than the gap from panels a and
# b down to panel c's letter, so the three blocks group by spacing alone.
C_TOP, C_H = 3.33, 1.38
C_YLIM = (-19.0, 136.0)
C_W = X1 + COL2 - X0
ax = ax_at(fig, X0, C_TOP, C_W, C_H, frame=True)
cols = [(ct, a, b) for ct in CELLS for a, b in ROUTES]
# The two routes that leave the same locus sit as a pair, with a wider gap to the next
# pair. The locus a route starts from is then carried by position, and the twelve labels
# stop reading as one unbroken line of type across 170 mm.
CX = [j + 0.38 * (j // 2) for j in range(12)]
C_XLIM = (CX[0] - 0.6, CX[-1] + 0.6)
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
# The 100% rule carries the denominator, because the quantity is a RATIO and the rotated
# axis label is the worst place on the page to read one. Horizontal text in clear space,
# at the mark it defines, is the same fact a reader can actually take in at 170 mm.
ax.axhline(100, color=GREY["rule"], lw=0.6, ls=(0, (3, 2)), zorder=1)
annotate(ax, -0.55, 102, f"100% = the same design at its own locus (ε = {EPS})",
         ha="left", va="bottom")
ax.axhline(0, color=GREY["rule"], lw=0.6, zorder=1)
# The negative observations are the reason 6% is a route median and not a floor, and the
# reference line is where a reader meets them, so the count labels that line.
annotate(ax, -0.55, -8, f"zero = element matches its own background; {N_NEG} of 96 below",
         ha="left", va="top")

# The title names a range, so the two route medians that define it carry their numbers
# beside their own bars. Without them a reader has to match 6% and 88% back to twelve
# small arrows. Both labels go to the LEFT of their bar, into the column gap, where the
# neighbouring route's points sit far below; check_clearance measures that.
for (lct, la, lb), lv in (WORST, BEST):
    j = cols.index((lct, la, lb))
    annotate(ax, CX[j] - 0.44, lv, f"{lv:.0f}%", ha="right", va="center", color=SUMM)
# Each target's pooled median is a MARK, and the mark now carries its own number beside
# it. The rule is finer and sparser than a route median bar: at reduction the two nearly
# coincide on four routes, and a reader has to be able to tell which is which.
# Each label sits at the end of its own rule, on the side where that target's points
# leave room: above for the midbrain-hindbrain boundary, whose first route sits at 70%,
# below for adaxial cell, whose first route sits at 78%. check_clearance measures it.
# Each label sits at the LEFT end of its own rule, on the side where that target's points
# leave room: above for the midbrain-hindbrain boundary, whose first route sits at 70%,
# below for adaxial cell, whose first route sits at 78%. check_clearance measures it.
POOL_DY = {"MHB": (3.0, "bottom"), "adaxial": (-3.0, "top")}
for k, ct in enumerate(CELLS):
    x0, x1 = CX[6 * k] - 0.45, CX[6 * k + 5] + 0.45
    ax.plot([x0, x1], [pooled_med[ct]] * 2, color=SUMM, lw=0.55,
            ls=(0, (0.9, 3.0)), zorder=2)
    ax.text(0.5 * (x0 + x1), 132, CELL_LONG[ct], ha="center", va="top", fontsize=SMALL,
            color=INK)
    dy, va = POOL_DY[ct]
    annotate(ax, x0, pooled_med[ct] + dy, f"{pooled_med[ct]:.0f}% pooled",
             ha="left", va=va)
ax.set_ylim(*C_YLIM)
# The target-name header sits at 132 so that nothing is written over a mark. The spine
# must not follow it up there: it spans the observations plus the 100% reference.
C_LO = float(min(0.0, np.floor(off.retained.min() / 5) * 5))
C_HI = float(max(100.0, np.ceil(off.retained.max() / 5) * 5))
ax.spines["left"].set_bounds(C_LO, C_HI)
ax.set_xlim(*C_XLIM)
ax.set_yticks([0, 20, 40, 60, 80, 100])
ax.set_xticks(CX)
ax.set_xticklabels([f"{SHORT[a]}→{SHORT[b]}" for _, a, b in cols], fontsize=SMALL)
ax.set_ylabel("log gap kept at the new locus (%)", fontsize=SMALL, labelpad=2)
ax.set_xlabel("optimized at → evaluated at", fontsize=SMALL, labelpad=2)
ax.plot([0.5 * (CX[5] + CX[6])] * 2, [C_LO, C_HI], color=GREY["faint"], lw=0.6, zorder=0)

# --- provenance and the unverified flag --------------------------------------
# What stays here is the locus key, the objective with its epsilon, and the oracle. The
# atlas derivation, the reporter-comparability argument and the registry sourcing are in
# caption.md. The construct is NOT stated here: it is unverified, so it is stated once,
# qualified, in the block below. Round 2 asserted it as fact here and withdrew it there.
PROV = 5.15
BOX = W - 2 * 0.14
lines = [
    f"chr4 = MHB_default,   14a = pIGLET14a,   24b = pIGLET24b.   48 optimizations: "
    f"2 targets × 3 loci × 8 starts (5 random, 3 endogenous), each endpoint re-scored "
    f"at all three loci.",
    f"log gap = ln[(T + {EPS}) / (B + {EPS})], ε = {EPS} in all 48 runs. "
    f"Oracle: zebrafish Decima, Zebrahub task set, stage “{stage}”.",
]
depth, prov_art = put_block(0.14, PROV, lines, BOX)

# Three missing facts and one request. The argument from the run date to the construct,
# and the sequence join that proves which 16 records lack a locus, are in caption.md: they
# are the REASONING, and what a reader needs here is what is not established and who is
# being asked to establish it.
flag = (f"Decima checkpoint and reporter cargo are in no run record. Legacy chr4/EBFP-at-TSS "
        f"is assigned from the {RUN_DAY} run date; {len(no_locus)} of 48 loci come from the "
        f"summary CSV. AUTHOR: confirm cargo and checkpoint.")
FLAG_Y = PROV + depth + 0.13
put(0.14, FLAG_Y, "UNVERIFIED", color=FLAG, fontweight="bold")
flag_depth, _ = put_block(0.90, FLAG_Y, [flag], BOX - 0.76)

# Derive the page depth as a sum rather than trusting the figure height by eye.
BOTTOM = FLAG_Y + flag_depth + 0.05
assert BOTTOM <= H + 5e-3, f"content runs {BOTTOM - H:.2f} in past the page; set H >= {BOTTOM:.2f}"
assert H - BOTTOM < 0.18, f"{H - BOTTOM:.2f} in of empty page below the content; set H = {BOTTOM:.2f}"
check_fits()
check_clearance()
check_ylabel_fits()
check_type_floor()
FOOTER_GAP = check_footer_gap(ax.xaxis.label, prov_art[0])
PROSE_WORDS, CHROME_WORDS = count_words()
assert PROSE_WORDS <= PROSE_BUDGET, (
    f"{PROSE_WORDS} words of prose on the page, budget {PROSE_BUDGET}; "
    f"cut a sentence, do not raise the budget")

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
                      "total": PROSE_WORDS + CHROME_WORDS, "prose_budget": PROSE_BUDGET},
    "footer_gap_in": round(FOOTER_GAP, 4),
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
