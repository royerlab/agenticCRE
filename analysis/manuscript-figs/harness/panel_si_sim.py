"""SI figure: the ten simulated graders, drawn in Figure 2 panel c's style.

The author asked on 2026-11-08 that the SI figure for the simulated evaluation use the
same style as Figure 2c ("use the similar style for the SI figure for the simulated
evaluation by the 10 agents"). results.tex l.89 cites it ("Supp. Fig. SX"): ten language-
model personas scored the same traces on the same rubric and were more lenient than the
experts where judgement is required.

Two panels on one shared set of rows, in Figure 2c's order (the rubric's three families,
items sorted by the EXPERTS' pass rate), so each row lines up with the same row of 2c:

  a  simulated grading. Figure 2c drawn for the ten personas: an overall diamond, a
     diamond per family, one dot per item, open dots for the six conditional items, the
     same 40 to 100% scale. 93.5% overall against the experts' 85.4%.
  b  simulated minus experts. The paired difference per row with its 95% interval, on a
     scale in percentage points with a zero line. More lenient on 11 of 15 items; the
     three largest gaps (BIO-5, DEC-1, BIO-6, +34 to +37) are all conditional items.

Every number comes from `fig2data.panel_comparison`, which asserts it against methods.tex
or stats.json. The difference depends on how not-applicable-by-agent is scored (methods.tex
l.98); this figure uses the judged rule of Figure 2c, and the caption names it.

    python panel_si_sim.py [outdir]
"""
from __future__ import annotations

from pathlib import Path

from matplotlib.patches import Circle, RegularPolygon

import agstyle
import fig2data as d
from fig2canvas import INK, MUTED, RULE, TOP_MM, WHISKER, canvas, text, text_extent_mm

# Row geometry: Figure 2c's, so the two figures can be read against each other.
PITCH = 2.72
FAMILY_GAP = 1.6
OVERALL_GAP = 3.6
DOT_R = 0.78
DIAMOND_R = 1.05
FAMILY = (("BIO", "biology"), ("DEC", "decisions"), ("VER", "verification"))
OPEN_KEY = "applies only to some runs"
#: Row guides at the item rows, in both panels (review r1: a dot in b sits more than 100 mm
#: from its label). The lightest house grey, under every mark.
GUIDE, GUIDE_LW = agstyle.GREY["faint"], 0.35

# Panel a: Figure 2c's columns and scale.
W_A = 95.0
X_LABEL, X_HEAD = 29.6, 0.6
A0, A1, A_LO, A_HI = 32.0, 91.6, 0.4, 1.0
A_TICKS = (0.4, 0.6, 0.8, 1.0)

# Panel b: the difference, in percentage points. 170 - 95 - 7 (gap) = 68 mm.
W_B = 68.0
B0, B1, B_LO, B_HI = 1.5, 66.5, -0.3, 0.55
B_TICKS = (-0.2, 0.0, 0.2, 0.4)
VALUE_PAD = 1.2                 # from a head's interval end to its printed difference, mm


def ax_a(v):
    return A0 + (v - A_LO) / (A_HI - A_LO) * (A1 - A0)


def ax_b(v):
    return B0 + (v - B_LO) / (B_HI - B_LO) * (B1 - B0)


def rows(D):
    """The shared layout: [(key, kind, label, y)], the axis y, and the page height.

    kind is "all", "family" or "item". Items sit under their family in Figure 2c's
    order: descending EXPERT pass rate, as `panel_fig2_items.family_blocks` sorts them.
    """
    out = []
    y = TOP_MM + 1.9
    out.append(("all", "all", "overall", y))
    y += PITCH + OVERALL_GAP
    for i, (fam, name) in enumerate(FAMILY):
        if i:
            y += FAMILY_GAP
        out.append((fam, "family", name, y))
        y += PITCH
        for c in sorted((c for c in d.ITEMS if c.startswith(fam + "-")),
                        key=lambda c: -D[c]["hum"]):
            out.append((c, "item", None, y))
            y += PITCH
    axis_y = y - PITCH + 2.4
    return out, axis_y, axis_y + 2.1 + 2.6 + 2.8


def check(D, layout):
    items = [k for k, kind, _, _ in layout if kind == "item"]
    assert sorted(items) == sorted(d.ITEMS) and len(items) == 15
    for k, kind, _, _ in layout:
        lo, hi = D[k]["sim_ci"]
        assert A_LO <= lo <= D[k]["sim"] <= hi <= A_HI, f"{k}: simulated rate off scale a"
        lo, hi = D[k]["diff_ci"]
        assert B_LO <= lo <= D[k]["diff"] <= hi <= B_HI, f"{k}: difference off scale b"
    # Figure 2c's printed rates, so the two figures cannot drift apart in silence.
    assert [round(100 * D[g]["hum"], 1) for g in ("all", "BIO", "DEC", "VER")] == \
        [85.4, 84.7, 87.0, 80.0]


def diamond(ax, x_of, v, ci, y):
    ax.plot([x_of(ci[0]), x_of(ci[1])], [y, y], color=INK, lw=0.9, solid_capstyle="butt",
            zorder=4)
    ax.add_patch(RegularPolygon((x_of(v), y), 4, radius=DIAMOND_R, orientation=0,
                                fc=INK, ec="white", lw=0.3, zorder=5))


def dot(ax, x_of, v, ci, y, hollow):
    ax.plot([x_of(ci[0]), x_of(ci[1])], [y, y], color=WHISKER, lw=0.7,
            solid_capstyle="butt", zorder=2)
    if hollow:
        ax.add_patch(Circle((x_of(v), y), DOT_R - 0.12, fc="white", ec=INK, lw=0.8, zorder=3))
    else:
        ax.add_patch(Circle((x_of(v), y), DOT_R, fc=INK, ec="white", lw=0.3, zorder=3))


def scale(fig, ax, x_of, lo, hi, ticks, fmt, axis_y, title, w_mm):
    ax.plot([x_of(lo), x_of(hi)], [axis_y, axis_y], color=INK, lw=0.4)
    for t in ticks:
        ax.plot([x_of(t)] * 2, [axis_y, axis_y + 0.9], color=INK, lw=0.4)
        lab = text(ax, x_of(t), axis_y + 3.3, fmt(t), ha="center")
        half = text_extent_mm(fig, lab)[0] / 2
        assert half + 0.3 <= x_of(t) <= w_mm - half - 0.3, f"tick {fmt(t)} runs off"
    text(ax, (x_of(lo) + x_of(hi)) / 2, axis_y + 6.2, title, color=MUTED, ha="center")


def points(v, places=1):
    """A difference in percentage points, signed, with a true minus; zero unsigned."""
    if abs(v) < 0.5 * 10 ** -(places + 2):
        return "0"
    return f"{100 * v:+.{places}f}".replace("-", "−")


def build_a(outdir, D, layout, axis_y, h_mm, gated, short):
    fig, ax = canvas(W_A, h_mm)
    top, bottom = None, None
    for k, kind, label, y in layout:
        v = D[k]
        if kind == "item":
            lab = short[k][0].lower() + short[k][1:]
            t = text(ax, X_LABEL, y, lab, color=MUTED, ha="right", va="center")
            assert X_LABEL - text_extent_mm(fig, t)[0] > 0.3, f"{k}: label runs off"
            ax.plot([X_LABEL + 0.8, A1], [y, y], color=GUIDE, lw=GUIDE_LW, zorder=0)
            dot(ax, ax_a, v["sim"], v["sim_ci"], y, k in gated)
            bottom = y
        else:
            text(ax, X_HEAD, y, label, va="center")
            text(ax, X_LABEL, y, f"{v['sim']:.1%}", ha="right", va="center")
            diamond(ax, ax_a, v["sim"], v["sim_ci"], y)
            if kind == "all":
                top = y + DIAMOND_R
    ax.plot([ax_a(D["all"]["sim"])] * 2, [top, bottom + 1.2], color=RULE, lw=0.5,
            ls=(0, (2.2, 1.4)), zorder=1)

    ky = axis_y + 6.2
    kt = text(ax, X_LABEL, ky, OPEN_KEY, color=MUTED, ha="right", va="baseline")
    kw, kh = text_extent_mm(fig, kt)
    ax.add_patch(Circle((X_LABEL - kw - 1.2 - DOT_R, ky - kh * 0.32), DOT_R - 0.12,
                        fc="white", ec=INK, lw=0.8, zorder=3))
    scale(fig, ax, ax_a, A_LO, A_HI, A_TICKS, lambda t: f"{t:.0%}", axis_y, "pass rate", W_A)
    stem = outdir / "panel_si_sim_rates"
    agstyle.save_all(fig, stem)
    return stem


def build_b(outdir, D, layout, axis_y, h_mm, gated):
    fig, ax = canvas(W_B, h_mm)
    top = bottom = None
    for k, kind, label, y in layout:
        v = D[k]
        if kind == "item":
            ax.plot([B0, B1], [y, y], color=GUIDE, lw=GUIDE_LW, zorder=0)
            dot(ax, ax_b, v["diff"], v["diff_ci"], y, k in gated)
            bottom = y
        else:
            # A head prints its difference beside its own interval: a column at b's right
            # edge sat 30 mm from the marks it named.
            x = ax_b(v["diff_ci"][1]) + VALUE_PAD
            t = text(ax, x, y, points(v["diff"]), ha="left", va="center")
            assert x + text_extent_mm(fig, t)[0] < W_B - 0.3, f"{k}: difference runs off"
            diamond(ax, ax_b, v["diff"], v["diff_ci"], y)
            if top is None:
                top = y - DIAMOND_R - 0.4
    ax.plot([ax_b(0)] * 2, [top, bottom + 1.2], color=RULE, lw=0.5, zorder=1)
    scale(fig, ax, ax_b, B_LO, B_HI, B_TICKS, lambda t: points(t, 0), axis_y,
          "simulated − experts, percentage points", W_B)
    stem = outdir / "panel_si_sim_gap"
    agstyle.save_all(fig, stem)
    return stem


def build(outdir: Path):
    D = d.panel_comparison()
    layout, axis_y, h_mm = rows(D)
    check(D, layout)
    gated = set(d.gating_split()[1])
    short = d.load_rubric_short()
    a = build_a(outdir, D, layout, axis_y, h_mm, gated, short)
    b = build_b(outdir, D, layout, axis_y, h_mm, gated)
    return a, b, h_mm, D


if __name__ == "__main__":
    import sys
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent.parent / "figures"
    a, b, h, D = build(out)
    print(a, b, f"{h:.1f} mm")
    for g in ["all", "BIO", "DEC", "VER"] + d.ITEMS:
        v = D[g]
        print(f"  {g:6s} sim {v['sim']:.3f} [{v['sim_ci'][0]:.3f}, {v['sim_ci'][1]:.3f}]"
              f"  diff {v['diff']:+.3f} [{v['diff_ci'][0]:+.3f}, {v['diff_ci'][1]:+.3f}]"
              f"  brief {v['brief_diff']:+.3f}  n {v['hum_n']}/{v['sim_n']}")
    print(f"  simulated overall without contaminated marks: {D['_clean_sim_overall']:.4f}")
