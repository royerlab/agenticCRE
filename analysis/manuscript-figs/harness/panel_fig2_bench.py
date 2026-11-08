"""Figure 2 panel a: how CRE-DesignBench was run and graded.

The one sentence this panel must make a reader believe: every one of 34 frozen prompts ran
once through the agent with no human present, and five experts graded each resulting trace
on the same 15 rubric items.

Four stations, left to right: the prompts, the agent, the trace it writes, and the expert
panel. The glyphs and arrows are the author's own, lifted from the hand-assembled Figure 1
by `extract_fig1_glyphs.py` into `assets/fig1_glyphs/` (the author's request of
2026-11-08): Figure 1a's speech bubble without its "?", the orchestrator's face, the report
sheet from Figure 1b, five copies of Figure 1a's user, and Figure 1a's open-chevron arrow.
The two rasters are placed at their native pixels. The sheet is pink in Figure 1, the
Comp Biologist's colour, and is drawn here in the bubble's ink: a trace belongs to the whole
agent, and panel b's verdict colours share Figure 1's role hue families, so no role colour
appears on this page.

Every count printed is asserted against the source files on each build.
"""
from __future__ import annotations

import collections
import csv
import json
from pathlib import Path

import numpy as np
from matplotlib.patches import PathPatch
from matplotlib.path import Path as MPath
from PIL import Image

import agstyle
import fig2data as d
from fig2canvas import INK, MUTED, RULE, TOP_MM, canvas, text, text_extent_mm

W_MM, H_MM = 170.0, 12.8
LINE = 2.55                     # 6 pt line pitch, mm
GLYPHS = Path(__file__).resolve().parent.parent / "assets" / "fig1_glyphs"
G = json.loads((GLYPHS / "glyphs.json").read_text())
#: The ink of Figure 1's bubble outline, used for the recoloured sheet.
BUBBLE_INK = tuple(G["vectors"]["bubble"]["paths"][0]["stroke"])
#: Placement scale of each glyph against Figure 1. Strokes keep the author's width.
BUBBLE_SCALE = 1.5              # Figure 1's bubble is 3.8 mm; a prompt bubble needs to read alone
USER_SCALE = 0.8                # five side by side (the face is transparent, so no overlap); at 0.66 the strokes read thin (review 5)
USER_GAP = 0.9                  # mm between two users, so their bases do not join into one desk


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


def vector(ax, name, x, y, scale=1.0, recolour=None, zorder=2):
    """Draw a lifted vector glyph with its top-left at (x, y) mm. Returns its (w, h) in mm."""
    g = G["vectors"][name]
    for part in g["paths"]:
        verts, codes = [], []
        for it in part["items"]:
            op, pts = it[0], [(x + px * scale, y + py * scale) for px, py in it[1:]]
            if op == "l":
                if not verts or verts[-1] != pts[0]:
                    verts.append(pts[0]); codes.append(MPath.MOVETO)
                verts.append(pts[1]); codes.append(MPath.LINETO)
            elif op == "c":
                if not verts or verts[-1] != pts[0]:
                    verts.append(pts[0]); codes.append(MPath.MOVETO)
                verts += pts[1:]; codes += [MPath.CURVE4] * 3
            elif op == "re":
                (x0, y0), (x1, y1) = pts
                verts += [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
                codes += [MPath.MOVETO] + [MPath.LINETO] * 3 + [MPath.CLOSEPOLY]
        stroke = part["stroke"] if "s" in part["type"] else None
        fill = part["fill"] if "f" in part["type"] else None
        if recolour and stroke and tuple(stroke) != (1.0, 1.0, 1.0):
            stroke = recolour
        ax.add_patch(PathPatch(MPath(verts, codes), fc=fill or "none",
                               ec=stroke or "none", lw=part["width_pt"] or 0,
                               capstyle="butt", joinstyle="miter", zorder=zorder))
    w, h = g["size_mm"]
    return w * scale, h * scale


def raster_ink(name):
    """A lifted raster cropped to its visible pixels, and that crop's size in mm.

    Figure 1 places each raster with a transparent margin; spacing must measure the ink,
    or the white beside an arrow grows by the margin (checker S2). The crop drops only
    fully transparent pixels and keeps every visible one at its native size.
    """
    im = Image.open(GLYPHS / f"{name}.png").convert("RGBA")
    box = im.getchannel("A").getbbox()
    px_mm = G["rasters"][name]["size_mm"][0] / G["rasters"][name]["pixels"][0]
    crop = im.crop(box)
    return np.asarray(crop), crop.width * px_mm, crop.height * px_mm


def raster(ax, name, x, y, scale=1.0, zorder=2):
    """Place a lifted raster's ink, native pixels, top-left at (x, y) mm. Returns (w, h)."""
    img, w, h = raster_ink(name)
    w, h = w * scale, h * scale
    ax.imshow(img, extent=(x, x + w, y + h, y), interpolation="none", zorder=zorder)
    return w, h


def arrow(ax, x0, x1, y):
    """Figure 1's arrow: its shaft stroke, ending in its open chevron, tip at x1."""
    shaft = G["vectors"]["arrowshaft"]["paths"][0]
    hw, hh = G["vectors"]["arrowhead"]["size_mm"]
    ax.plot([x0, x1 - 0.05], [y, y], color=shaft["stroke"], lw=shaft["width_pt"],
            solid_capstyle="butt", zorder=2)
    vector(ax, "arrowhead", x1 - hw, y - hh / 2)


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


def glyph_sizes(n):
    """Each station's glyph width and height, mm."""
    bw, bh = (v * BUBBLE_SCALE for v in G["vectors"]["bubble"]["size_mm"])
    _, ow, oh = raster_ink("orchestrator")
    sw, sh = G["vectors"]["sheet"]["size_mm"]
    _, uw, uh = raster_ink("user")
    uw, uh = uw * USER_SCALE, uh * USER_SCALE
    return [(bw + BACK_DX, bh + BACK_DY), (ow, oh), (sw, sh),
            (n["experts"] * uw + (n["experts"] - 1) * USER_GAP, uh)]


#: The second bubble, behind the first, says "many prompts": its offset, mm.
BACK_DX, BACK_DY = 1.6, 1.3
GLYPH_TEXT = 1.8                # white between a glyph and its text, mm
#: White between a station's last ink and an arrow, and an arrow's least length, mm.
ARROW_PAD, ARROW_MIN = 2.2, 5.0


def build(outdir: Path):
    n = counts()
    fig, ax = canvas(W_MM, H_MM)
    mid = TOP_MM + 4.4                       # the glyphs' vertical centre, mm
    y0 = mid - 0.6                           # the first text line's baseline, mm

    # Measure each station's text, then share the free width equally among the three gaps,
    # so the white beside every arrow is the same and smaller than the gap between panels.
    lines = station_lines(n)
    probe = [[text(ax, 0, 0, s) for s in st] for st in lines]
    tw = [max(text_extent_mm(fig, t)[0] for t in st) for st in probe]
    for st in probe:
        for t in st:
            t.remove()
    sizes = glyph_sizes(n)
    assert max(h for _, h in sizes) <= H_MM - TOP_MM, "a glyph is taller than the panel"
    widths = [gw + GLYPH_TEXT + w for (gw, _), w in zip(sizes, tw)]
    margin = 0.6
    gap = (W_MM - 2 * margin - sum(widths)) / 3
    assert gap - 2 * ARROW_PAD >= ARROW_MIN, f"no room for the arrows: gap {gap:.1f} mm"

    x = margin
    for i, (st, (gw, gh), w) in enumerate(zip(lines, sizes, widths)):
        top = mid - gh / 2
        if i == 0:
            vector(ax, "bubble", x + BACK_DX, top, BUBBLE_SCALE, zorder=2)
            vector(ax, "bubble", x, top + BACK_DY, BUBBLE_SCALE, zorder=3)
        elif i == 1:
            raster(ax, "orchestrator", x, top)
        elif i == 2:
            vector(ax, "sheet", x, top, recolour=BUBBLE_INK)
        else:
            uw = raster_ink("user")[1] * USER_SCALE
            for k in range(n["experts"]):
                raster(ax, "user", x + k * (uw + USER_GAP), top, USER_SCALE)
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
