"""Figure 2 panel c: the human panel's pass rate on each rubric item.

The one sentence this panel must make a reader believe (results.tex l.79 to 83 at bf4f163):
five experts passed 85.4% of judged items, 89.2% on the nine items that apply to every run
and 75.6% on the six that apply only when the run did a particular thing, and the lowest
items are all conditional.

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

from pathlib import Path

from matplotlib.patches import Circle

import agstyle
import fig2data as d
from fig2canvas import INK, MUTED, RULE, TOP_MM, WHISKER, canvas, text, text_extent_mm

W_MM = 95.0                     # 170 - 68 (panel b) - 7 (gap)
X_LABEL = 29.6                  # right edge of the item labels, mm
X0, X1 = 32.0, 91.6             # the plotted span, mm
LO, HI = 0.4, 1.0               # the scale it carries
PITCH = 2.72                    # row pitch, mm
HEAD_GAP = 3.1                  # white above a block's head, mm
DOT_R = 0.78                    # mm
TICKS = (0.4, 0.6, 0.8, 1.0)

GROUPS = (("free", "applies to every run"), ("gated", "applies only sometimes"))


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


def build(outdir: Path):
    items = d.human_items(d.load_stats())
    always, gated = d.gating_split()
    every, some = check(items, always, gated)
    overall = pooled(items, d.ITEMS)
    short = d.load_rubric_short()
    blocks = {"free": sorted(always, key=lambda k: -items[k]["judged"]),
              "gated": sorted(gated, key=lambda k: -items[k]["judged"])}
    rate = {"free": every, "gated": some}

    # Lay out top-down, then size the page as the sum.
    y = TOP_MM + 1.9
    all_y = y                               # the overall rate's label row
    y += PITCH + 0.6
    rows = []
    for key, head in GROUPS:
        y += HEAD_GAP if rows else 0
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
    text(ax, X_LABEL, all_y, f"all 15 items  {overall:.1%}", ha="right", va="center")
    ax.plot([xmm(overall)] * 2, [rows[0][3][0][1] - 1.2, rows[-1][3][-1][1] + 1.2], color=RULE,
            lw=0.5,
            ls=(0, (2.2, 1.4)), zorder=1)

    for key, head, head_y, ys in rows:
        r = rate[key]
        text(ax, X_LABEL, head_y, f"{head}  {r:.1%}", ha="right", va="center")
        y_top, y_bot = ys[0][1] - 1.2, ys[-1][1] + 1.2
        ax.plot([xmm(r), xmm(r)], [y_top, y_bot], color=INK, lw=0.6, zorder=2)
        for k, yy in ys:
            v = items[k]
            lab = short[k][0].lower() + short[k][1:]
            t = text(ax, X_LABEL, yy, lab, color=MUTED, ha="right", va="center")
            assert X_LABEL - text_extent_mm(fig, t)[0] > 0.3, f"{k}: label runs off the page"
            lo, hi = v["ci"]
            ax.plot([xmm(lo), xmm(hi)], [yy, yy], color=WHISKER, lw=0.7, solid_capstyle="butt",
                    zorder=2)
            ax.add_patch(Circle((xmm(v["judged"]), yy), DOT_R, fc=INK, ec="white", lw=0.3,
                                zorder=3))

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
    import sys
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent.parent / "figures"
    print(build(out))
