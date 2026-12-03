"""SI figure: the simulated panel against the expert panel, in Figure 2's style.

The author asked on 2026-12-02 for the simulated evaluation, with its comparison to the
human reviewers, as an SI figure in the style of the new Figure 2 (issue #592).
results.tex l.93 at 30a774f cites it: ten language-model personas scored the same traces
on the same rubric and were more lenient than the experts on the items that need judgment.

Three panels. Each one must make a reader believe one sentence.

  a  Both panels scored the same 34 traces on the same 15 items; the simulated panel is ten
     personas on three model tiers. A strip of the author's own Figure 1 glyphs, as in
     Figure 2a. AgenticCRE itself is not drawn, so the robot has one meaning on this page.
  b  The simulated panel passes 93.5% of judged marks against the experts' 85.4%. Figure 2c
     with a second series: the same rows, order, labels and 40 to 100% scale. The experts'
     marks and intervals are Figure 2c's own (`panel_fig2_items`), so the two figures
     cannot disagree.
  c  The simulated panel is more lenient on 11 of 15 items, and the three largest gaps are
     conditional items. The paired difference per row with its 95% interval, and a small
     grey dot for the same difference under the brief rule. The two sides of the zero line
     carry their item counts, and the three largest gaps carry their values (review 1: a
     reader had to count the marks and cross into b to find the result).

Agreement statistics (Krippendorff's alpha, Gwet's AC1) and the not-applicable shares are
not drawn. They go to the source-data file this script writes.

Every drawn number comes from `fig2data.panel_comparison` or `panel_fig2_items`, and each
of those asserts its values against stats.json or the Methods.

    python panel_si_sim.py [outdir] [--accent blue]
"""
from __future__ import annotations

import collections
import csv
from pathlib import Path

from matplotlib.patches import Circle, PathPatch, Rectangle, RegularPolygon
from matplotlib.path import Path as MPath

import agstyle
import fig2data as d
import panel_fig2_bench as bench
import panel_fig2_items as fig2c
from fig2canvas import INK, MUTED, RULE, TOP_MM, WHISKER, canvas, text, text_extent_mm

HERE = Path(__file__).resolve().parent
#: The first draft's source data, which holds the statistics this figure does not draw.
DRAFT_B = (HERE.parent.parent / "si-brainstorm-2026-09-17" / "SI-SIMPANEL"
           / "FigS_simulated_eval_source_data.csv")

#: The simulated panel's colour, and the only accent in the figure. The experts keep
#: Figure 2c's ink. Amber is ORGANISM["human"] in Figure 2b; no organism is drawn here.
SIM = agstyle.WONG["amber"]
#: The brief-rule dot in panel c: a second reading of the same row, so it is quiet.
BRIEF = agstyle.GREY["text"]    # GREY["mid"] at 0.42 mm had too little weight (review 1)

# Rows shared by panels b and c. Wider than Figure 2c's 2.72 mm pitch, because each row of
# b carries two marks, one above the other.
PITCH = 3.1
DODGE = 0.54                    # each of a row's two marks sits this far from its centre
KEY_GAP = 0.5                   # extra white under the key row
OVERALL_GAP = 3.4               # the overall row is read first (review 1)
FAMILY_GAP = 1.6
DOT_R = 0.72
SQ = 0.68                       # half the side of a simulated square (0.62 read small, review 2)
SIM_LW = 0.85                   # amber is light on white, so its interval is a little heavier
KEY2 = 2.7                      # the open-mark key's row, under the axis title's row, mm
DIAMOND_R = 1.05
BRIEF_R = 0.5
LINK = agstyle.GREY["mid"]         # the hairline from a judged mark to its brief dot
FAMILY = fig2c.FAMILY
OPEN_KEY = fig2c.OPEN_KEY
GUIDE, GUIDE_LW = agstyle.GREY["faint"], 0.35

# Panel b: Figure 2c's columns, with a second column of rates.
W_B = 95.0
X_HEAD, X_NUM_E, X_LABEL = 0.6, 19.2, 29.6
B0, B1, B_LO, B_HI = 32.0, 91.6, 0.4, 1.0
B_TICKS = (0.4, 0.6, 0.8, 1.0)

# Panel c: the difference, in percentage points. 170 - 95 - 7 (gap) = 68 mm.
W_C = 68.0
#: The scale runs past the largest interval (+50) so that a number fits beside it.
C0, C1, C_LO, C_HI = 1.5, 66.5, -0.3, 0.62
C_TICKS = (-0.2, 0.0, 0.2, 0.4)
VALUE_PAD = 1.2

# Panel a: the strip.
W_A, H_A = 170.0, 12.8
ROBOT_SCALE = 0.48              # at 0.36 the faces did not read at 170 mm
ROBOT_GAP, TIER_GAP = 0.45, 1.7
MARK_TEXT = 0.9                 # white between a station's mark and its text, mm
#: The model tiers in the order of the personas' seniority bands, with the count each must
#: have. Literals: `panel_v2.wf.js` lines 19 to 28 set R1 and R2 on Haiku, R3 to R6 on
#: Sonnet and R7 to R10 on Opus.
TIERS = (("haiku", "Haiku", 2), ("sonnet", "Sonnet", 4), ("opus", "Opus", 4))


def x_b(v):
    return B0 + (v - B_LO) / (B_HI - B_LO) * (B1 - B0)


def x_c(v):
    return C0 + (v - C_LO) / (C_HI - C_LO) * (C1 - C0)


# ----------------------------------------------------------------------------- data

def counts():
    """Every number panel a prints, derived from the two mark files and asserted."""
    n = bench.counts()                       # 34 prompts, 5 experts, 15 items, 2,550 marks
    with open(d.SIM_MARKS, newline="") as fh:
        sim = list(csv.DictReader(fh))
    personas = collections.Counter((m["persona"], m["model"]) for m in sim)
    tiers = collections.Counter(model for _, model in personas)
    runs = {m["run"] for m in sim}
    n.update(personas=len(personas), sim_marks=len(sim), tiers=dict(tiers))
    assert n["personas"] == 10 and n["sim_marks"] == 5100, n
    assert n["tiers"] == {key: k for key, _, k in TIERS}, n["tiers"]
    assert set(personas.values()) == {n["prompts"] * n["items"]}, "a persona missed a cell"
    assert runs == {t["id"] for t in d.load_runs()}, "the personas graded a different task set"
    assert {m["item"] for m in sim} == set(d.ITEMS)
    return n


def experts():
    """{row: (rate, (lo, hi))} for the experts, and Figure 2c's row order.

    These are the values Figure 2c draws: the per-item rate and interval that stats.json
    stores, and `panel_fig2_items.summaries` for the overall row and the family heads.
    """
    items = d.human_items(d.load_stats())
    blocks, _ = fig2c.family_blocks(items)
    E = {k: (v["judged"], tuple(v["ci"])) for k, v in items.items()}
    E.update(fig2c.summaries(items, blocks))
    return E, blocks


def rows(blocks):
    """The shared layout: [(key, kind, label, y)], the key row's y, the axis y, the height."""
    out = []
    y_key = TOP_MM + 1.9
    y = y_key + PITCH + KEY_GAP
    out.append(("all", "all", "overall", y))
    y += PITCH + OVERALL_GAP
    for i, (fam, name) in enumerate(FAMILY):
        if i:
            y += FAMILY_GAP
        out.append((fam, "family", name, y))
        y += PITCH
        for c in blocks[fam]:
            out.append((c, "item", None, y))
            y += PITCH
    axis_y = y - PITCH + 2.7
    return out, y_key, axis_y, axis_y + 2.1 + 2.6 + 2.8 + KEY2


def check(D, E, layout):
    keys = [k for k, _, _, _ in layout]
    assert sorted(k for k in keys if k in d.ITEMS) == sorted(d.ITEMS)
    for k in keys:
        v, (rate, ci) = D[k], E[k]
        # Two derivations of one expert rate: stats.json, and the raw marks.
        assert abs(rate - v["hum"]) < 1e-9, f"{k}: stats.json and the marks disagree"
        # Two bootstraps of one interval: Figure 2c's, and the paired one drawn in c.
        assert all(abs(a - b) < 0.012 for a, b in zip(ci, v["hum_ci"])), (k, ci, v["hum_ci"])
        for name, x, (lo, hi) in (("experts", rate, ci), ("simulated", v["sim"], v["sim_ci"])):
            assert B_LO <= lo <= x <= hi <= B_HI, f"{k}: {name} rate off scale b"
        lo, hi = v["diff_ci"]
        assert C_LO <= lo <= v["diff"] <= hi <= C_HI, f"{k}: difference off scale c"
        assert C_LO < v["brief_diff"] < C_HI, f"{k}: brief difference off scale c"
    heads = ("all", "BIO", "DEC", "VER")
    # The rates Figure 2c prints, and the three sets this figure adds. Literals.
    assert [round(100 * E[g][0], 1) for g in heads] == [85.4, 84.7, 87.0, 80.0]
    assert [round(100 * D[g]["sim"], 1) for g in heads] == [93.5, 97.4, 93.7, 75.4]
    assert [round(100 * D[g]["diff"], 1) for g in heads] == [8.1, 12.7, 6.7, -4.6]
    assert [round(100 * D[g]["brief_diff"], 1) for g in heads] == [10.5, 15.9, 7.6, -4.1]


# ---------------------------------------------------------------------------- marks

def whisker(ax, x_of, ci, y, color, lw):
    ax.plot([x_of(ci[0]), x_of(ci[1])], [y, y], color=color, lw=lw, solid_capstyle="butt",
            zorder=2)


def diamond(ax, x, y, color):
    ax.add_patch(RegularPolygon((x, y), 4, radius=DIAMOND_R, orientation=0, fc=color,
                                ec="white", lw=0.3, zorder=5))


def circle(ax, x, y, hollow=False):
    if hollow:
        ax.add_patch(Circle((x, y), DOT_R - 0.08, fc="white", ec=INK, lw=0.9, zorder=3))
    else:
        ax.add_patch(Circle((x, y), DOT_R, fc=INK, ec="white", lw=0.3, zorder=3))


def square(ax, x, y, hollow=False):
    if hollow:
        s = SQ - 0.08
        ax.add_patch(Rectangle((x - s, y - s), 2 * s, 2 * s, fc="white", ec=SIM, lw=0.9,
                               zorder=3))
    else:
        ax.add_patch(Rectangle((x - SQ, y - SQ), 2 * SQ, 2 * SQ, fc=SIM, ec="white", lw=0.3,
                               zorder=3))


def scale(fig, ax, x_of, lo, hi, ticks, fmt, axis_y, title, w_mm):
    ax.plot([x_of(lo), x_of(hi)], [axis_y, axis_y], color=INK, lw=0.4)
    for t in ticks:
        ax.plot([x_of(t)] * 2, [axis_y, axis_y + 0.9], color=INK, lw=0.4)
        lab = text(ax, x_of(t), axis_y + 3.3, fmt(t), ha="center")
        half = text_extent_mm(fig, lab)[0] / 2
        assert half + 0.3 <= x_of(t) <= w_mm - half - 0.3, f"tick {fmt(t)} runs off"
    if title:
        text(ax, (x_of(lo) + x_of(hi)) / 2, axis_y + 6.2, title, color=MUTED, ha="center")


def points(v, places=1):
    """A difference in percentage points, signed, with a true minus; zero unsigned."""
    if abs(v) < 0.5 * 10 ** -(places + 2):
        return "0"
    return f"{100 * v:+.{places}f}".replace("-", "−")


# -------------------------------------------------------------------------- panel a

def arrow_left(ax, x0, x1, y):
    """Figure 1's arrow mirrored: the shaft from x1 back to its open chevron, tip at x0."""
    G = bench.G
    shaft = G["vectors"]["arrowshaft"]["paths"][0]
    head = G["vectors"]["arrowhead"]
    hw, hh = head["size_mm"]
    ax.plot([x0 + 0.05, x1], [y, y], color=shaft["stroke"], lw=shaft["width_pt"],
            solid_capstyle="butt", zorder=2)
    for part in head["paths"]:
        verts, codes = [], []
        for it in part["items"]:
            assert it[0] in ("l", "c"), f"arrowhead holds a path operator {it[0]!r}"
            pts = [(x0 + hw - px, y - hh / 2 + py) for px, py in it[1:]]
            if not verts or verts[-1] != pts[0]:
                verts.append(pts[0]); codes.append(MPath.MOVETO)
            if it[0] == "l":
                verts.append(pts[1]); codes.append(MPath.LINETO)
            else:
                verts += pts[1:]; codes += [MPath.CURVE4] * 3
        stroke = part["stroke"] if "s" in part["type"] else None
        fill = part["fill"] if "f" in part["type"] else None
        ax.add_patch(PathPatch(MPath(verts, codes), fc=fill or "none", ec=stroke or "none",
                               lw=part["width_pt"] or 0, capstyle="butt", joinstyle="miter",
                               zorder=2))


def build_a(outdir, n):
    """The strip: the traces in the centre, one arrow out to each panel that graded them."""
    fig, ax = canvas(W_A, H_A)
    mid = TOP_MM + 4.4
    y0 = mid - 0.6                           # the first text line's baseline, mm
    line = bench.LINE
    lines = [[f"{n['experts']} experts", f"{n['marks']:,} marks"],
             [f"{n['prompts']} traces", f"{n['items']} rubric items"],
             [f"{n['personas']} simulated reviewers", f"{n['sim_marks']:,} marks"]]
    probe = [[text(ax, 0, 0, s) for s in st] for st in lines]
    tw = [max(text_extent_mm(fig, t)[0] for t in st) for st in probe]
    for st in probe:
        for t in st:
            t.remove()

    _, uw, uh = bench.raster_ink("user")
    uw, uh = uw * bench.USER_SCALE, uh * bench.USER_SCALE
    users_w = n["experts"] * uw + (n["experts"] - 1) * bench.USER_GAP
    sw, sh = bench.G["vectors"]["sheet"]["size_mm"]
    _, rw, rh = bench.raster_ink("orchestrator")
    rw, rh = rw * ROBOT_SCALE, rh * ROBOT_SCALE
    robots_w = (n["personas"] * rw + (n["personas"] - len(TIERS)) * ROBOT_GAP
                + (len(TIERS) - 1) * TIER_GAP)
    widths = [users_w + bench.GLYPH_TEXT + tw[0],
              sw + bench.GLYPH_TEXT + tw[1],
              robots_w + bench.GLYPH_TEXT + tw[2]]
    margin = 0.6
    gap = (W_A - 2 * margin - sum(widths)) / 2
    assert gap - 2 * bench.ARROW_PAD >= bench.ARROW_MIN, f"no room for the arrows: {gap:.1f} mm"
    assert max(uh, sh) <= H_A - TOP_MM, "a glyph is taller than the panel"

    def station_text(x, st):
        for j, s in enumerate(st):
            text(ax, x, y0 + j * line, s, color=INK if j == 0 else MUTED)

    # The experts: Figure 1a's user, five times, as in Figure 2a.
    x = margin
    for k in range(n["experts"]):
        bench.raster(ax, "user", x + k * (uw + bench.USER_GAP), mid - uh / 2, bench.USER_SCALE)
    x += users_w + bench.GLYPH_TEXT
    station_text(x, lines[0])
    x += tw[0]
    arrow_left(ax, x + bench.ARROW_PAD, x + gap - bench.ARROW_PAD, mid)
    x += gap

    # The traces: Figure 1b's report sheet in the bubble's ink, as in Figure 2a.
    bench.vector(ax, "sheet", x, mid - sh / 2, recolour=bench.BUBBLE_INK)
    station_text(x + sw + bench.GLYPH_TEXT, lines[1])
    x += widths[1]
    bench.arrow(ax, x + bench.ARROW_PAD, x + gap - bench.ARROW_PAD, mid)
    x += gap

    # The simulated reviewers: ten robots in their three model tiers, each tier named.
    top = y0 + line - 1.5 - 0.6 - rh         # 0.6 mm of white above the tier names' caps
    assert top >= TOP_MM + 0.3, "the robots run into the letter strip"
    for key, name, k in TIERS:
        assert n["tiers"][key] == k
        w = k * rw + (k - 1) * ROBOT_GAP
        for j in range(k):
            bench.raster(ax, "orchestrator", x + j * (rw + ROBOT_GAP), top, ROBOT_SCALE)
        t = text(ax, x + w / 2, y0 + line, name, color=MUTED, ha="center")
        assert text_extent_mm(fig, t)[0] <= w + TIER_GAP - 0.6, f"{name} runs into its neighbour"
        x += w + TIER_GAP
    x += bench.GLYPH_TEXT - TIER_GAP
    station_text(x, lines[2])
    assert abs(x + tw[2] - (W_A - margin)) < 0.05, "the strip does not fill its width"

    stem = outdir / "panel_si_sim_panels"
    agstyle.save_all(fig, stem)
    return stem


# -------------------------------------------------------------------------- panel b

def build_b(outdir, D, E, layout, y_key, axis_y, h_mm, gated, short):
    fig, ax = canvas(W_B, h_mm)
    top = bottom = None
    for k, kind, label, y in layout:
        v, (rate, ci) = D[k], E[k]
        ye, ys = y - DODGE, y + DODGE
        if kind == "item":
            lab = short[k][0].lower() + short[k][1:]
            t = text(ax, X_LABEL, y, lab, color=MUTED, ha="right", va="center")
            assert X_LABEL - text_extent_mm(fig, t)[0] > 0.3, f"{k}: label runs off"
            ax.plot([X_LABEL + 0.8, B1], [y, y], color=GUIDE, lw=GUIDE_LW, zorder=0)
            whisker(ax, x_b, ci, ye, WHISKER, 0.7)
            circle(ax, x_b(rate), ye, k in gated)
            whisker(ax, x_b, v["sim_ci"], ys, SIM, SIM_LW)
            square(ax, x_b(v["sim"]), ys, k in gated)
            bottom = y
        else:
            name = text(ax, X_HEAD, y, label, va="center")
            num = text(ax, X_NUM_E, y, f"{rate:.1%}", ha="right", va="center")
            text(ax, X_LABEL, y, f"{v['sim']:.1%}", ha="right", va="center")
            nw = text_extent_mm(fig, num)[0]
            assert X_HEAD + text_extent_mm(fig, name)[0] + 1.0 < X_NUM_E - nw, f"{label}: collides"
            assert X_NUM_E + 1.0 < X_LABEL - nw, "the two columns of rates collide"
            whisker(ax, x_b, ci, ye, INK, 0.9)
            diamond(ax, x_b(rate), ye, INK)
            whisker(ax, x_b, v["sim_ci"], ys, SIM, 1.0)
            diamond(ax, x_b(v["sim"]), ys, SIM)
            if kind == "all":
                top = y + DODGE + DIAMOND_R
                col = nw
    # Each panel's pooled rate, carried down through the items, as in Figure 2c.
    for x, color in ((x_b(E["all"][0]), RULE), (x_b(D["all"]["sim"]), SIM)):
        ax.plot([x, x], [top, bottom + 1.3], color=color, lw=0.5, ls=(0, (2.2, 1.4)), zorder=1)

    # The key row. Each column of rates is headed by its panel's mark, and the two marks are
    # named once, above the overall row's diamonds.
    circle(ax, X_NUM_E - col / 2, y_key)
    square(ax, X_LABEL - col / 2, y_key)
    t = text(ax, B1, y_key, "simulated", ha="right", va="center")
    x = B1 - text_extent_mm(fig, t)[0] - MARK_TEXT - SQ
    square(ax, x, y_key)
    t = text(ax, x - SQ - 2.4, y_key, "experts", ha="right", va="center")
    x = x - SQ - 2.4 - text_extent_mm(fig, t)[0] - MARK_TEXT - DOT_R
    circle(ax, x, y_key)
    assert x - DOT_R > X_LABEL + 6, "the key runs into the columns of rates"

    # The key for the open marks, under the item labels as in Figure 2c, one row lower so
    # that it is level with the same key under c.
    ky = axis_y + 6.2 + KEY2
    kt = text(ax, X_LABEL, ky, OPEN_KEY, color=MUTED, ha="right", va="baseline")
    kw, kh = text_extent_mm(fig, kt)
    x = X_LABEL - kw - MARK_TEXT - SQ
    square(ax, x, ky - kh * 0.32, hollow=True)
    x -= SQ + 0.7 + DOT_R
    circle(ax, x, ky - kh * 0.32, hollow=True)
    assert x - DOT_R > 0.3, "the open-mark key runs off the panel"
    scale(fig, ax, x_b, B_LO, B_HI, B_TICKS, lambda t: f"{t:.0%}", axis_y, "pass rate", W_B)
    stem = outdir / "panel_si_sim_rates"
    agstyle.save_all(fig, stem)
    return stem


# -------------------------------------------------------------------------- panel c

def build_c(outdir, D, layout, y_key, axis_y, h_mm, gated):
    fig, ax = canvas(W_C, h_mm)
    top = bottom = None
    largest = sorted(d.ITEMS, key=lambda c: -D[c]["diff"])[:3]

    def value(k, y):
        """Print a row's difference beside its interval, clear of the brief dot."""
        v = D[k]
        x = x_c(v["diff_ci"][1]) + VALUE_PAD
        t = text(ax, x, y, points(v["diff"]), ha="left", va="center")
        assert x + text_extent_mm(fig, t)[0] < W_C - 0.3, f"{k}: difference runs off"
        assert x_c(v["brief_diff"]) + BRIEF_R < x - 0.2, f"{k}: brief dot under its number"

    for k, kind, label, y in layout:
        v = D[k]
        yj, yb = y - DODGE, y + DODGE
        # A hairline ties a row's brief dot to its judged mark (reviews 1 and 3: a dot far
        # from its mark, as on BIO-4, read as an outlier of the next row).
        ax.plot([x_c(v["diff"]), x_c(v["brief_diff"])], [yj, yb], color=LINK, lw=0.45,
                solid_capstyle="round", zorder=1)
        ax.add_patch(Circle((x_c(v["brief_diff"]), yb), BRIEF_R, fc=BRIEF, ec="none", zorder=3))
        if kind == "item":
            ax.plot([C0, C1], [y, y], color=GUIDE, lw=GUIDE_LW, zorder=0)
            whisker(ax, x_c, v["diff_ci"], yj, WHISKER, 0.7)
            circle(ax, x_c(v["diff"]), yj, k in gated)
            if k in largest:
                value(k, yj)
            bottom = y
        else:
            value(k, yj)                     # a head prints its difference
            whisker(ax, x_c, v["diff_ci"], yj, INK, 0.9)
            diamond(ax, x_c(v["diff"]), yj, INK)
            if top is None:
                top = y - DODGE - DIAMOND_R - 0.4
    ax.plot([x_c(0)] * 2, [top, bottom + 1.3], color=RULE, lw=0.5, zorder=1)

    # The head of the zero line names its two sides and counts the items on each.
    n_more = sum(D[c]["diff"] > 0 for c in d.ITEMS)
    n_less = sum(D[c]["diff"] < 0 for c in d.ITEMS)
    assert n_more + n_less == len(d.ITEMS), "an item's difference is exactly zero"
    t = text(ax, x_c(0) - 1.2, y_key, f"stricter on {n_less} items", ha="right", va="center")
    assert x_c(0) - 1.2 - text_extent_mm(fig, t)[0] > 0.3, "the left count runs off"
    text(ax, x_c(0) + 1.2, y_key, f"more lenient on {n_more} items", va="center")

    # Under the scale: the two rules, named once, and the unit.
    ky = axis_y + 6.2
    kt = text(ax, C1, ky, "percentage points", color=MUTED, ha="right")
    unit_x = C1 - text_extent_mm(fig, kt)[0]
    my = ky - text_extent_mm(fig, kt)[1] * 0.32
    x = C0 + DOT_R
    circle(ax, x, my)
    t = text(ax, x + DOT_R + MARK_TEXT, ky, "judged rule", color=MUTED)
    x += DOT_R + MARK_TEXT + text_extent_mm(fig, t)[0] + 2.4 + BRIEF_R
    ax.add_patch(Circle((x, my), BRIEF_R, fc=BRIEF, ec="none", zorder=3))
    t = text(ax, x + BRIEF_R + MARK_TEXT, ky, "brief rule", color=MUTED)
    assert x + BRIEF_R + MARK_TEXT + text_extent_mm(fig, t)[0] < unit_x - 2.0, "key meets unit"

    # The open mark's key again, here: the three largest gaps are open marks, and the key
    # under b is 100 mm from them (review 2).
    circle(ax, C0 + DOT_R, my + KEY2, hollow=True)
    text(ax, C0 + 2 * DOT_R + MARK_TEXT, ky + KEY2, OPEN_KEY, color=MUTED)

    scale(fig, ax, x_c, C_LO, C_HI, C_TICKS, lambda t: points(t, 0), axis_y, None, W_C)
    stem = outdir / "panel_si_sim_gap"
    agstyle.save_all(fig, stem)
    return stem


# ---------------------------------------------------------------------- source data

def source_data(path, D, E, layout, gated, short):
    """Write the drawn values, with the statistics the figure leaves out.

    Agreement (Krippendorff's alpha, Gwet's AC1) and the not-applicable shares come from
    the first draft's source data, which pools each panel and has no row per reviewer.
    That file's judged rates are checked against this build's, row by row.
    """
    extra = {}
    with open(DRAFT_B, newline="") as fh:
        for r in csv.DictReader(fh):
            extra[(r["panel"], r["item"])] = r
    cols = ["row", "kind", "label", "conditional",
            "experts_judged", "experts_lo", "experts_hi", "experts_judged_n",
            "simulated_judged", "simulated_lo", "simulated_hi", "simulated_judged_n",
            "diff_judged", "diff_judged_lo", "diff_judged_hi",
            "experts_brief", "simulated_brief", "diff_brief", "diff_brief_lo", "diff_brief_hi",
            "experts_alpha", "simulated_alpha", "experts_ac1", "simulated_ac1",
            "experts_na_agent_share", "simulated_na_agent_share",
            "experts_na_item_share", "simulated_na_item_share"]
    f = lambda x: "" if x in (None, "") else f"{float(x):.6f}"
    n_checked = 0
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(cols)
        for k, kind, label, _ in layout:
            v, (rate, ci) = D[k], E[k]
            item = "pooled" if k == "all" else k
            h, s = extra.get(("human", item)), extra.get(("simulated", item))
            if h and s:
                assert abs(float(h["judged"]) - rate) < 5e-6, f"{k}: the first draft disagrees"
                assert abs(float(s["judged"]) - v["sim"]) < 5e-6, f"{k}: the first draft disagrees"
                n_checked += 1
            g = lambda r, c: f(r[c]) if r and r[c] not in ("", "nan") else ""
            w.writerow([k, kind, label or short[k], int(k in gated),
                        f(rate), f(ci[0]), f(ci[1]), v["hum_n"],
                        f(v["sim"]), f(v["sim_ci"][0]), f(v["sim_ci"][1]), v["sim_n"],
                        f(v["diff"]), f(v["diff_ci"][0]), f(v["diff_ci"][1]),
                        f(v["hum_brief"]), f(v["sim_brief"]), f(v["brief_diff"]),
                        f(v["brief_diff_ci"][0]), f(v["brief_diff_ci"][1]),
                        g(h, "alpha"), g(s, "alpha"), g(h, "ac1"), g(s, "ac1"),
                        g(h, "naA_inscope"), g(s, "naA_inscope"), g(h, "naI"), g(s, "naI")])
    assert n_checked == 16, f"the first draft matched {n_checked} of 16 rows"
    return path


def build(outdir: Path, accent: str = "amber"):
    """Build the three panels and the source data. `accent` names a WONG colour.

    The author approved amber on 2026-12-02. Reviews 2 and 3 found amber weak in print;
    `--accent blue` draws the same figure in the harness accent, for comparison only.
    """
    global SIM
    SIM = agstyle.WONG[accent]
    D = d.panel_comparison()
    E, blocks = experts()
    layout, y_key, axis_y, h_mm = rows(blocks)
    check(D, E, layout)
    gated = set(d.gating_split()[1])
    short = d.load_rubric_short()
    n = counts()
    a = build_a(outdir, n)
    b = build_b(outdir, D, E, layout, y_key, axis_y, h_mm, gated, short)
    c = build_c(outdir, D, layout, y_key, axis_y, h_mm, gated)
    csv_path = source_data(outdir / "FigureSI_simulated_source_data.csv", D, E, layout,
                           gated, short)
    return dict(stems=(a, b, c), h_mm=h_mm, D=D, E=E, layout=layout, gated=gated, n=n,
                csv=csv_path)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("outdir", nargs="?", default=str(HERE.parent / "figures"))
    ap.add_argument("--accent", choices=("amber", "blue"), default="amber")
    a = ap.parse_args()
    Path(a.outdir).mkdir(parents=True, exist_ok=True)
    r = build(Path(a.outdir), a.accent)
    D, E, gated = r["D"], r["E"], r["gated"]
    print(*r["stems"], f"{r['h_mm']:.1f} mm", r["csv"])
    for g, _, _, _ in r["layout"]:
        v = D[g]
        print(f"  {g:6s} experts {E[g][0]:.3f} [{E[g][1][0]:.3f}, {E[g][1][1]:.3f}]"
              f"  sim {v['sim']:.3f} [{v['sim_ci'][0]:.3f}, {v['sim_ci'][1]:.3f}]"
              f"  diff {v['diff']:+.3f} [{v['diff_ci'][0]:+.3f}, {v['diff_ci'][1]:+.3f}]"
              f"  brief {v['brief_diff']:+.3f}  n {v['hum_n']}/{v['sim_n']}"
              f"{'  conditional' if g in gated else ''}")
    # Findings, printed and not asserted: the caption states them, and they may move.
    lenient = [c for c in d.ITEMS if D[c]["diff"] > 0]
    top3 = sorted(d.ITEMS, key=lambda c: -D[c]["diff"])[:3]
    clear = [c for c in d.ITEMS if D[c]["diff_ci"][0] > 0 or D[c]["diff_ci"][1] < 0]
    print(f"  more lenient on {len(lenient)} of 15 items; largest gaps {top3}, "
          f"conditional: {[c in gated for c in top3]}")
    print(f"  interval excludes zero on {len(clear)} items: {clear}")
    print(f"  simulated overall without contaminated marks: {D['_clean_sim_overall']:.4f}")
