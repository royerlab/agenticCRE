"""Figure 2 panel a: how CRE-DesignBench was run and graded.

The one sentence this panel must make a reader believe: every one of 34 frozen prompts ran
once through the agent with no human present, and five experts graded each resulting trace
on the same 15 rubric items.

Four stations, left to right, joined by arrows in Figure 1's grey: the prompts, the agent,
the trace it writes, and the expert panel. The glyphs follow Figure 1's line art: an
outlined speech bubble, the orchestrator's face, a report sheet and the user's bust. No role
colour appears here, because panel b's verdict colours share Figure 1's green and blue hue
families and a colour may carry one meaning per page.

Every count printed is asserted against the source files on each build.
"""
from __future__ import annotations

import collections
import csv
from pathlib import Path

import numpy as np
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, Polygon, Wedge

import agstyle
import fig2data as d
from fig2canvas import INK, MUTED, RULE, TOP_MM, canvas, text, text_extent_mm

W_MM, H_MM = 170.0, 12.6
LW = 0.6                        # glyph outline, pt
ARROW = agstyle.STRUCT["arrow"]
LINE = 2.55                     # 6 pt line pitch, mm


def counts():
    """Every number this panel prints, derived from the source files and asserted."""
    runs = d.load_runs()                                  # asserts 34 tasks, 30/3/1
    tiers = {t["tier"] for t in runs}
    species = collections.Counter(t["species"] for t in runs)
    with open(d.HUM_MARKS, newline="") as fh:
        marks = list(csv.DictReader(fh))
    experts = {m["reviewer"] for m in marks}
    items = {m["item"] for m in marks}
    traces = {m["run"] for m in marks}
    out = dict(prompts=len(runs), strata=len(tiers), species=len(species),
               experts=len(experts), items=len(items), marks=len(marks))
    assert out == dict(prompts=34, strata=9, species=3, experts=5, items=15, marks=2550), out
    assert traces == {t["id"] for t in runs}, "the experts graded a different task set"
    assert len(marks) == out["experts"] * out["items"] * out["prompts"], "marks are missing"
    assert items == set(d.ITEMS)
    return out


def bubble(ax, x, y, w=7.2, h=5.0):
    """An outlined speech bubble with three text lines, top-left at (x, y)."""
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.9",
                                fc="white", ec=INK, lw=LW))
    ax.add_patch(Polygon([(x + 1.6, y + h - 0.05), (x + 1.4, y + h + 1.5),
                          (x + 3.0, y + h - 0.05)], closed=False, fc="white", ec=INK, lw=LW))
    for i, frac in enumerate((0.72, 0.55, 0.64)):
        yy = y + 1.25 + i * 1.25
        ax.plot([x + 1.2, x + 1.2 + (w - 2.4) * frac / 0.72], [yy, yy], color=MUTED, lw=0.5)


def orchestrator(ax, cx, cy, r=3.0):
    """Figure 1's orchestrator face: a round head, two antennae, two eyes and a mouth."""
    ax.add_patch(Circle((cx, cy), r, fc="white", ec=INK, lw=LW))
    for s in (-1, 1):
        x0 = cx + s * 0.95
        ax.plot([x0, x0 + s * 0.35], [cy - r * 0.95, cy - r - 0.9], color=INK, lw=LW)
        ax.add_patch(Circle((x0 + s * 0.35, cy - r - 1.05), 0.28, fc=INK, ec="none"))
        ax.add_patch(Circle((cx + s * 0.95, cy - 0.2), 0.28, fc=INK, ec="none"))
    ax.plot([cx - 0.7, cx + 0.7], [cy + 1.0, cy + 1.0], color=INK, lw=LW)


def sheet(ax, x, y, w=5.6, h=7.2):
    """Figure 1's report sheet: an outlined page with ruled lines."""
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="square,pad=0",
                                fc="white", ec=INK, lw=LW))
    for i, frac in enumerate((0.8, 0.6, 0.8, 0.7, 0.5)):
        yy = y + 1.3 + i * 1.15
        ax.plot([x + 0.9, x + 0.9 + (w - 1.8) * frac], [yy, yy], color=MUTED, lw=0.5)


def bust(ax, cx, base_y, s=1.0):
    """Figure 1's user: a round head over rounded shoulders, outlined."""
    head_r = 1.05 * s
    ax.add_patch(Wedge((cx, base_y), 2.0 * s, 180, 360, fc="white", ec=INK, lw=LW))
    ax.add_patch(Circle((cx, base_y - 2.0 * s - head_r + 0.25 * s), head_r,
                        fc="white", ec=INK, lw=LW))


def arrow(ax, x0, x1, y):
    ax.add_patch(FancyArrowPatch((x0, y), (x1, y), arrowstyle="-|>,head_length=1.6,head_width=0.9",
                                 mutation_scale=1.0, color=ARROW, lw=0.6,
                                 shrinkA=0, shrinkB=0))


def station_lines(n):
    """The two lines beside each station: what it is, then one muted line of detail.

    Review round 1 moved the rest to the caption: frozen prompts, one session per prompt,
    the designs in the trace, and the 2,550 marks. Round 2 moved the
    trace's contents (plan, tool calls, verdict) there too.
    """
    return [
        [f"{n['prompts']} prompts", f"{n['strata']} strata, {n['species']} species"],
        ["AgenticCRE", "once each, unattended"],
        ["trace"],                          # its contents: the caption (review round 2)
        [f"{n['experts']} experts", f"{n['items']} rubric items"],
    ]


#: Each station's glyph width, mm, and the white between a glyph and its text.
GLYPH_W = (7.2, 6.0, 5.6, 12.9)
GLYPH_TEXT = 1.8
#: White between a station's last ink and an arrow, and an arrow's length, mm.
ARROW_PAD, ARROW_MIN = 2.2, 5.0


def build(outdir: Path):
    n = counts()
    fig, ax = canvas(W_MM, H_MM)
    mid = TOP_MM + 4.6                       # the glyphs' vertical centre, mm
    y0 = mid - 0.8                           # the first text line's baseline, mm

    # Measure each station's text, then share the free width equally among the three gaps,
    # so the white beside every arrow is the same and smaller than the gap between panels.
    lines = station_lines(n)
    probe = [[text(ax, 0, 0, s) for s in st] for st in lines]
    tw = [max(text_extent_mm(fig, t)[0] for t in st) for st in probe]
    for st in probe:
        for t in st:
            t.remove()
    widths = [g + GLYPH_TEXT + w for g, w in zip(GLYPH_W, tw)]
    margin = 0.6
    gap = (W_MM - 2 * margin - sum(widths)) / 3
    assert gap - 2 * ARROW_PAD >= ARROW_MIN, f"no room for the arrows: gap {gap:.1f} mm"

    x = margin
    for i, (st, gw, w) in enumerate(zip(lines, GLYPH_W, widths)):
        if i == 0:
            bubble(ax, x, mid - 3.6)
        elif i == 1:
            orchestrator(ax, x + gw / 2, mid + 0.6)
        elif i == 2:
            sheet(ax, x, mid - 3.6)
        else:
            for k in range(n["experts"]):
                bust(ax, x + 1.65 + k * 2.4, mid + 3.6, s=0.82)
        for j, s in enumerate(st):
            text(ax, x + gw + GLYPH_TEXT, y0 + j * LINE, s, color=INK if j == 0 else MUTED)
        x += w
        if i < 3:
            arrow(ax, x + ARROW_PAD, x + gap - ARROW_PAD, mid)
            x += gap

    stem = outdir / "panel_fig2_bench"
    agstyle.save_all(fig, stem)
    return stem


if __name__ == "__main__":
    import sys
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent.parent / "figures"
    print(build(out))
