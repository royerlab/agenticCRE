#!/usr/bin/env python3
"""Figure 2's expected answers, written out as literals, and controls that must fail.

Every expected value here is typed in this file. None is read from the constant it checks,
so an edit to a panel's constant cannot change what the test expects. The data are read
from their real sources through ``fig2data``.

    python test_fig2.py [figdir]      # figdir: a render to check the drawn panel b against

Without a figdir, the drawn-output check reads ``../figures``.
"""
from __future__ import annotations

import collections
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import agstyle  # noqa: E402
import fig2data as d  # noqa: E402
import panel_fig2_items as c  # noqa: E402
import panel_fig2_strata as b  # noqa: E402

#: Graded prompts per stratum (methods.tex: 34 graded prompts over nine strata).
PER_STRATUM = {"P": 5, "C": 4, "L": 6, "T": 4, "X": 4, "Z": 3, "S": 3, "N": 2, "F": 3}
BLOCK_TOTALS = {"design tests": 26, "refusal tests": 8}
#: The pooled pass rates panel c prints, in per cent.
POOLED = {"all": 85.4, "BIO": 84.7, "DEC": 87.0, "VER": 80.0}
#: Scheme A, the author's choice on 2026-12-08.
STRATUM_INK = {"P": "#CC6677", "C": "#332288", "L": "#117733", "T": "#C2AE4E",
               "X": "#88CCEE", "Z": "#882255", "S": "#44AA99", "N": "#999933",
               "F": "#AA4499"}
FAMILY_INK = {"BIO": "#0072B2", "DEC": "#CC79A7", "VER": "#D55E00"}
#: Text in a family colour must reach this contrast on white.
MIN_TEXT_CONTRAST = 4.5
DOT_KEY_GREY = "#6E6E6E"


def stratum_counts(runs):
    return dict(collections.Counter(t["tier"] for t in runs))


def check_counts(counts, block_totals):
    assert counts == PER_STRATUM, f"graded prompts per stratum: {counts}"
    got = {head: sum(counts[s] for s in strata) for head, strata in b.BLOCKS}
    assert got == block_totals, f"block totals: {got}"


def check_rates(overall, family_rates, literals):
    got = {"all": round(100 * overall, 1),
           **{k: round(100 * v, 1) for k, v in family_rates.items()}}
    assert got == literals, f"pooled rates: {got}"


def check_palette(stratum_ink, family_ink):
    assert stratum_ink == STRATUM_INK, f"stratum colours: {stratum_ink}"
    assert len(set(stratum_ink.values())) == 9, "two strata share a colour"
    assert {k: v.upper() for k, v in family_ink.items()} == FAMILY_INK, family_ink
    shared = set(map(str.upper, stratum_ink.values())) & set(FAMILY_INK.values())
    assert not shared, f"a stratum and a rubric family share a colour: {shared}"
    for k in FAMILY_INK:
        _, text_c, _ = c.family_ink(k)
        assert c._contrast_on_white(text_c) >= MIN_TEXT_CONTRAST, f"{k}: text contrast"


def drawn_dots(pdf):
    """Count panel b's dots by fill colour, read back from its PDF."""
    import fitz
    page = fitz.open(pdf)[0]
    out = collections.Counter()
    for dr in page.get_drawings():
        r, fill = dr["rect"], dr.get("fill")
        if fill and 1.0 < r.width < 6.0 and abs(r.width - r.height) < 0.2:
            out["#%02X%02X%02X" % tuple(round(255 * v) for v in fill)] += 1
    return out


def check_drawn(dots, per_stratum, stratum_ink):
    want = collections.Counter({stratum_ink[s].upper(): n for s, n in per_stratum.items()})
    want[DOT_KEY_GREY] += 1                     # the key's own dot
    assert dots == want, f"drawn dots {dict(dots)} against {dict(want)}"


def main():
    figdir = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent / "figures"
    assert b.COLOUR == "strata" and c.COLOUR == "strata", (b.COLOUR, c.COLOUR)
    runs, prompts = d.load_runs(), b.load_prompts()
    b.check(runs, prompts)
    counts = stratum_counts(runs)
    check_counts(counts, BLOCK_TOTALS)
    assert b.N_GRADED == PER_STRATUM, "the panel's own count table drifted from the literal"
    items = d.human_items(d.load_stats())
    overall = c.pooled(items, d.ITEMS)
    _, family_rates = c.family_blocks(items)
    check_rates(overall, family_rates, POOLED)
    check_palette(b.STRATUM_INK, agstyle.FAMILY)
    dots = drawn_dots(figdir / "panel_fig2_strata.pdf")
    check_drawn(dots, PER_STRATUM, b.STRATUM_INK)
    print(f"checks: counts {PER_STRATUM}, rates {POOLED}, 9 stratum colours, "
          f"{sum(dots.values())} dots drawn")

    # Controls: each changes one input by one step, and each must fail.
    swapped = dict(b.STRATUM_INK, P=b.STRATUM_INK["C"], C=b.STRATUM_INK["P"])
    controls = [
        ("one stratum one prompt short", lambda: check_counts(dict(counts, P=4), BLOCK_TOTALS)),
        ("one prompt moved between strata",
         lambda: check_counts(dict(counts, S=2, N=3), BLOCK_TOTALS)),
        ("a pooled rate off by 0.1", lambda: check_rates(
            overall, family_rates, dict(POOLED, DEC=86.9))),
        ("two strata share a colour", lambda: check_palette(
            dict(b.STRATUM_INK, F=b.STRATUM_INK["P"]), agstyle.FAMILY)),
        ("a stratum takes a family colour", lambda: check_palette(
            dict(b.STRATUM_INK, X=FAMILY_INK["BIO"]), agstyle.FAMILY)),
        ("two strata swap colours in the drawing",
         lambda: check_drawn(dots, PER_STRATUM, swapped)),
        ("one dot missing from the drawing",
         lambda: check_drawn(dots - collections.Counter({STRATUM_INK["L"]: 1}),
                             PER_STRATUM, b.STRATUM_INK)),
    ]
    missed = []
    for name, fn in controls:
        try:
            fn()
        except AssertionError:
            continue
        missed.append(name)
    print(f"controls: {len(controls)} not caught: {len(missed)}"
          + (f" ({', '.join(missed)})" if missed else ""))
    if missed:
        sys.exit(1)


if __name__ == "__main__":
    main()
