"""Figure 2 panel c: the human panel's pass rate on each rubric item.

The one sentence this panel must make a reader believe (results.tex l.79 to 83 at bf4f163):
five experts passed 85.4% of judged items, 89.2% on the nine items that apply to every run
and 75.6% on the six that apply only when the run did a particular thing, and the lowest
items are all conditional.

The default build (GROUPING = "family", approved by the author on 2026-11-08) groups the rows
into the rubric's three families. The overall row heads the panel, set apart; each heading
carries a diamond at its group's pooled rate with a 95% interval, and its rate; a dot is one
item, and an open dot is one of the six conditional items. The paragraph below describes the
earlier "gating" build, which `--grouping gating` still draws.

Two blocks of rows, one per kind of item, each sorted by pass rate. A dot is an item's pass
rate, yes / (yes + no) over all five experts; its grey line is the 95% percentile bootstrap
interval resampling the 34 traces (stats.json). A dark rule through each block marks that
block's pooled rate, printed at its head, and a dashed rule through both marks the pooled
rate over all 15 items, which results.tex leads with. Review round 1 found the overall rate
missing and the block rules drawn like the intervals; round 2 found the overall rate still
easy to miss, so it now heads the panel as a row of its own; round 3 found the rates far
from their labels, so each prints in its head and the rules carry no number. Rates print as percentages,
the form results.tex uses (85.4%, 89.2%, 75.6%). Agreement among the experts (Gwet's AC1) is not
drawn: the author ruled on 2026-11-08 that it goes to the SI and the caption.

Labels are the rubric's own short wording (`fig2data.load_rubric_short`), first letter
lowered to match the figure's lowercase labels. The author asked on 2026-10-22 for the
questions, abbreviated.
"""
from __future__ import annotations

import os
from pathlib import Path

from matplotlib.patches import Circle, RegularPolygon

import agstyle
import fig2data as d
from fig2canvas import INK, MUTED, RULE, TOP_MM, WHISKER, canvas, text, text_extent_mm

#: 170 - 47.5 (panel b) - 7 (gap). 95 mm until 2026-11-09, when panel b's quotes were cut
#: to their defining clauses and b narrowed from 68 mm; the extra 20.5 mm all goes to the scale.
W_MM = 115.5
X_LABEL = 29.6                  # right edge of the item labels, mm
X0, X1 = 32.0, 112.1            # the plotted span, mm (91.6 at 95 mm)
LO, HI = 0.4, 1.0               # the scale it carries
PITCH = 2.72                    # row pitch, mm
HEAD_GAP = 3.1                  # white above a block's head, mm ("gating")
FAMILY_GAP = 1.6                # white above a family's head, mm ("family"; review c1)
OVERALL_GAP = 3.6               # extra white under the overall row, mm ("family"; reviews c1, c2)
X_HEAD = 0.6                    # left edge of a family head's name, mm ("family")
DOT_R = 0.78                    # mm
TICKS = (0.4, 0.6, 0.8, 1.0)

GROUPS = (("free", "applies to every run"), ("gated", "applies only sometimes"))

#: How the rows are grouped.
#:   "family"  the rubric's own three families, each head carrying its pass rate, with the six
#:             conditional items drawn as open dots. The author found the gating split hard to
#:             read (2026-11-08) and asked for the rubric grouped, as on 2026-10-22. It shows
#:             results.tex's argument directly: the families pass alike (84.7, 87.0, 80.0%)
#:             and the low items are all open.
#:   "gating"  items that apply to every run against those that apply only sometimes, each
#:             block with its pooled rule (the build of b954739 to d778370).
GROUPING = "family"
FAMILY = (("BIO", "biology"), ("DEC", "decisions"), ("VER", "verification"))
#: Each family's judged marks, (yes, yes + no), from stats.json on 2026-11-08. Literals, so a
#: change in the data fails the build instead of moving a printed rate in silence.
FAMILY_COUNTS = {"BIO": (731, 863), "DEC": (835, 960), "VER": (132, 165)}
OPEN_KEY = "applies only to some runs"
#: The summary mark on each head row: a diamond at the group's pooled rate with its 95%
#: interval, the forest plot's convention for a pooled estimate (the author's choice of
#: 2026-11-08: "group the rubrics and show the results"). Half-diagonal, mm.
DIAMOND_R = 1.05


def xmm(v):
    return X0 + (v - LO) / (HI - LO) * (X1 - X0)


def pooled(items, names):
    yes = sum(items[k]["yes"] for k in names)
    n = sum(items[k]["n"] for k in names)
    return yes / n


def check(items, always, gated):
    assert len(items) == 15 and len(always) == 9 and len(gated) == 6
    every, some, alls = pooled(items, always), pooled(items, gated), pooled(items, d.ITEMS)
    # results.tex l.79, 81, 83 at bf4f163: 85.4%, 89.2%, 75.6%.
    assert abs(alls - 0.854) < 5e-4, alls
    assert abs(every - 0.892) < 5e-4, every
    assert abs(some - 0.756) < 5e-4, some
    for k, v in items.items():
        lo, hi = v["ci"]
        assert LO <= lo <= v["judged"] <= hi <= HI, f"{k} falls outside the drawn scale"
    return every, some


def family_blocks(items):
    """{family: [codes by pass rate]}, {family: pooled rate}, with the counts asserted."""
    blocks, rate = {}, {}
    for fam, _ in FAMILY:
        ks = [k for k in d.ITEMS if k.startswith(fam + "-")]
        yes, n = sum(items[k]["yes"] for k in ks), sum(items[k]["n"] for k in ks)
        assert (yes, n) == FAMILY_COUNTS[fam], f"{fam}: {yes}/{n} != {FAMILY_COUNTS[fam]}"
        blocks[fam] = sorted(ks, key=lambda k: -items[k]["judged"])
        rate[fam] = yes / n
    assert sum(len(v) for v in blocks.values()) == 15
    return blocks, rate


def summaries(items, blocks):
    """{row: (rate, (lo, hi))} for the overall row and each family head.

    The overall interval is the one stats.json stores. A family's comes from
    `fig2data.pooled_ci`, stats.py's method; a family of one item takes that item's stored
    interval, so one quantity never prints two intervals. The bootstrap's noise against
    stats.json is measured on the overall interval and held under 0.005.
    """
    stats = d.load_stats()["performance"]["overall"]
    rate, ci = d.pooled_ci(d.ITEMS)
    assert abs(rate - stats["judged"]) < 1e-9
    assert all(abs(a - b) < 0.005 for a, b in zip(ci, stats["judged_ci"])), (ci, stats)
    out = {"all": (stats["judged"], tuple(stats["judged_ci"]))}
    for fam, codes in blocks.items():
        if len(codes) == 1:
            out[fam] = (items[codes[0]]["judged"], items[codes[0]]["ci"])
        else:
            out[fam] = d.pooled_ci(codes)
    return out


#: COLOUR, 2026-12-08.  The project lead, through the author: "there's no color - for the rubric, we can
#: also add some 'color' based on category".  Each family's head, pooled diamond, item dots
#: and their intervals take the family's colour, ``agstyle.FAMILY`` (Okabe-Ito blue, purple
#: and vermillion, the house palette for the three families since the October figure).  The
#: overall row stays in ink, because it pools all three.  ``AGCRE_FIG2_COLOUR=none`` keeps
#: the grey figure; panel b reads the same variable.
COLOUR = os.environ.get("AGCRE_FIG2_COLOUR", "strata").strip().lower()
assert COLOUR in ("strata", "groups", "neutral", "none"), COLOUR
#: Text in a family colour is darkened until it reaches this contrast on white (WCAG 2), so
#: 6 pt Light stays legible.  Review 2026-12-08 found the pink "decisions" head too faint at
#: a fixed quarter shade.
TEXT_CONTRAST = 4.5
#: How far an item's interval is tinted from its family colour toward white.
CI_TINT = 0.2


def _contrast_on_white(rgb):
    def lin(v):
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    lum = 0.2126 * lin(rgb[0]) + 0.7152 * lin(rgb[1]) + 0.0722 * lin(rgb[2])
    return 1.05 / (lum + 0.05)


def family_ink(key):
    """(mark colour, text colour, interval colour) for a family, or ink for the rest."""
    if COLOUR == "none" or key not in agstyle.FAMILY:
        return INK, INK, WHISKER
    import matplotlib.colors as mcolors
    c = agstyle.FAMILY[key]
    dark, k = mcolors.to_rgb(c), 0
    while _contrast_on_white(dark) < TEXT_CONTRAST:
        dark, k = tuple(v * 0.95 for v in dark), k + 1
        assert k < 60, key
    return c, dark, agstyle.tint(c, CI_TINT)


def summary_mark(ax, rate, ci, y, color=INK):
    """A filled diamond at the pooled rate, on a dark interval line."""
    ax.plot([xmm(ci[0]), xmm(ci[1])], [y, y], color=color, lw=0.9, solid_capstyle="butt",
            zorder=4)
    ax.add_patch(RegularPolygon((xmm(rate), y), 4, radius=DIAMOND_R, orientation=0,
                                fc=color, ec="white", lw=0.3, zorder=5))


def build(outdir: Path, grouping: str = GROUPING):
    items = d.human_items(d.load_stats())
    always, gated = d.gating_split()
    every, some = check(items, always, gated)
    overall = pooled(items, d.ITEMS)
    short = d.load_rubric_short()
    if grouping == "family":
        groups = FAMILY
        blocks, rate = family_blocks(items)
        hollow = set(gated)
        summ = summaries(items, blocks)
    else:
        groups = GROUPS
        blocks = {"free": sorted(always, key=lambda k: -items[k]["judged"]),
                  "gated": sorted(gated, key=lambda k: -items[k]["judged"])}
        rate = {"free": every, "gated": some}
        hollow = set()
        summ = {}

    # Lay out top-down, then size the page as the sum.
    y = TOP_MM + 1.9
    all_y = y                               # the overall rate's label row
    y += PITCH + (OVERALL_GAP if grouping == "family" else 0.6)
    rows = []
    for key, head in groups:
        y += (FAMILY_GAP if grouping == "family" else HEAD_GAP) if rows else 0
        head_y = y
        y += PITCH
        ys = []
        for k in blocks[key]:
            ys.append((k, y))
            y += PITCH
        rows.append((key, head, head_y, ys))
    axis_y = y - PITCH + 2.4
    h_mm = axis_y + 2.1 + 2.6 + 2.8
    fig, ax = canvas(W_MM, h_mm)

    # The overall rate heads the panel as a row of its own, set like the two block heads, so
    # a reader meets the result results.tex leads with before the items (review round 2).
    # Its rule is dashed and grey; the block rules are solid and dark.
    # Each rate prints in its own head, beside the words it belongs to (review 3); the rule
    # it labels runs through the rows under that head.
    if grouping == "family":
        # Heads set as a small table: the name flush left, the rate flush right on the
        # item labels' edge, so a head never reads as one more item (review c1).
        text(ax, X_HEAD, all_y, "overall", va="center")
        text(ax, X_LABEL, all_y, f"{overall:.1%}", ha="right", va="center")
    else:
        text(ax, X_LABEL, all_y, f"all 15 items  {overall:.1%}", ha="right", va="center")
    if "all" in summ:
        summary_mark(ax, *summ["all"], all_y)
    top_rule = all_y + DIAMOND_R if summ else rows[0][3][0][1] - 1.2
    ax.plot([xmm(overall)] * 2, [top_rule, rows[-1][3][-1][1] + 1.2], color=RULE,
            lw=0.5,
            ls=(0, (2.2, 1.4)), zorder=1)

    for key, head, head_y, ys in rows:
        r = rate[key]
        mark_c, text_c, ci_c = family_ink(key)
        if grouping == "family":
            text(ax, X_HEAD, head_y, head, va="center", color=text_c)
            text(ax, X_LABEL, head_y, f"{r:.1%}", ha="right", va="center", color=text_c)
        else:
            text(ax, X_LABEL, head_y, f"{head}  {r:.1%}", ha="right", va="center")
        if key in summ:
            assert abs(summ[key][0] - r) < 1e-9, f"{key}: two rates for one group"
            summary_mark(ax, *summ[key], head_y, color=mark_c)
        y_top, y_bot = ys[0][1] - 1.2, ys[-1][1] + 1.2
        if grouping == "gating":
            ax.plot([xmm(r), xmm(r)], [y_top, y_bot], color=INK, lw=0.6, zorder=2)
        for k, yy in ys:
            v = items[k]
            lab = short[k][0].lower() + short[k][1:]
            t = text(ax, X_LABEL, yy, lab, color=MUTED, ha="right", va="center")
            assert X_LABEL - text_extent_mm(fig, t)[0] > 0.3, f"{k}: label runs off the page"
            lo, hi = v["ci"]
            ax.plot([xmm(lo), xmm(hi)], [yy, yy], color=ci_c, lw=0.7, solid_capstyle="butt",
                    zorder=2)
            if k in hollow:
                ax.add_patch(Circle((xmm(v["judged"]), yy), DOT_R - 0.12, fc="white",
                                    ec=mark_c, lw=0.8, zorder=3))
            else:
                ax.add_patch(Circle((xmm(v["judged"]), yy), DOT_R, fc=mark_c, ec="white",
                                    lw=0.3, zorder=3))

    if hollow:
        # The key for the open dot: under the item labels, on the axis title's row, clear of
        # the summary marks and of the "40%" tick label (on the tick row the two read as one
        # line, checker X1).
        ky = axis_y + 6.2
        kt = text(ax, X_LABEL, ky, OPEN_KEY, color=MUTED, ha="right", va="baseline")
        kw, kh = text_extent_mm(fig, kt)
        assert X_LABEL < X0 - 1.0, "the key would run into the scale"
        ax.add_patch(Circle((X_LABEL - kw - 1.2 - DOT_R, ky - kh * 0.32), DOT_R - 0.12,
                            fc="white", ec=INK, lw=0.8, zorder=3))

    # The scale: one hairline with ticks, no left spine.
    ax.plot([X0, X1], [axis_y, axis_y], color=INK, lw=0.4)
    for t in TICKS:
        ax.plot([xmm(t), xmm(t)], [axis_y, axis_y + 0.9], color=INK, lw=0.4)
        lab = text(ax, xmm(t), axis_y + 3.3, f"{t:.0%}", ha="center")
        half = text_extent_mm(fig, lab)[0] / 2
        assert xmm(t) + half <= W_MM - 0.3, f"tick label {t:.0%} runs off the panel"
    text(ax, (X0 + X1) / 2, axis_y + 6.2, "pass rate", color=MUTED, ha="center")

    stem = outdir / "panel_fig2_items"
    agstyle.save_all(fig, stem)
    return stem, h_mm


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("outdir", nargs="?", default=str(Path(__file__).parent.parent / "figures"))
    ap.add_argument("--grouping", choices=("family", "gating"), default=GROUPING)
    a = ap.parse_args()
    print(build(Path(a.outdir), a.grouping))
