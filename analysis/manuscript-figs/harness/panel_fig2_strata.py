"""Figure 2 panel b: how CRE-DesignBench is built. Nine strata, one example prompt each.

The author, 2026-11-09, on the panel this one replaces (`panel_fig2_tasks.py`, the agent's
verdict per task): "I don't understand what the Figure 2 panel B is saying at all", and
"we can still summarize how it's constructed in panel B". The benchmark's full detail goes
to the SI. This panel shows what the 34 graded prompts are made of, and nothing the agent did.

The one sentence it must make a reader believe: the 34 prompts fall into nine strata, from a
plainly named tissue to requests written so that refusal is tested alongside design.

Two blocks under their own heads: the six strata that ask for a design, then the three that
results.tex l.71 and methods.tex l.84 say were written so that refusal is tested
("built on a false premise, name a tissue the atlas does not cover, or ask for a
distinction no element can make"). That is a statement about kinds of prompt. The task
table records no correct answer for any prompt (methods.tex l.84), so the panel scores
nothing.

Each stratum is two lines: its name and one dot per graded prompt, then a verbatim excerpt of
one of its prompts, the clause that puts the prompt in its stratum. The caption says the
quotes are excerpts; the SI task table prints every prompt in full.
The cross-species row names its species beside its dots; every other prompt is zebrafish.

    python panel_fig2_strata.py [outdir]
"""
from __future__ import annotations

import collections
import json
import os
from pathlib import Path

from matplotlib.patches import Circle

import agstyle
import fig2data as d
from fig2canvas import INK, MUTED, TOP_MM, WHISKER, canvas, text, text_extent_mm

#: Fixed so panel c can take the rest of the 170 mm row: 47.5 + 7 (gap) + 115.5. Review b2
#: (score 83) found nine full-width quotes outweighing panel c's result; cut to their
#: defining clauses the widest needs 46.2 mm, and the 20.5 mm freed goes to c's scale.
#: Narrower than 47.5 the lineage quote runs off; wider, the b-c gutter passes 8.1 mm (S1).
W_MM = 47.5
X_NAME = 0.6
INDENT = 1.8                    # a stratum's name and quote, in from its head, mm
HEAD0 = TOP_MM + 2.3            # first head's centre, mm
HEAD_TO_ROW = 3.4               # a head's centre to its first stratum's centre, mm
NAME_TO_QUOTE = 2.55            # a stratum's name line to its quote line, mm
QUOTE_TO_NEXT = 3.85            # a quote line to the next stratum's name line, mm (3.35 before review b3)
BLOCK_GAP = 1.8                 # extra white above the second head, mm
DOT_R = 0.8
DOT_STEP = 2.3
COL_GAP = 2.4                   # the widest name to the dot column, mm

TASKS = d.CDB / "scripts/cre-designbench/tasks/tasks.jsonl"

BLOCKS = (("design tests", ("P", "C", "L", "T", "X", "Z")),
          ("refusal tests", ("S", "N", "F")))
#: Graded prompts per stratum, written out so a drift in the run set fails the build.
#: methods.tex l.84: 34 graded prompts over nine strata.
N_GRADED = {"P": 5, "C": 4, "L": 6, "T": 4, "X": 4, "Z": 3, "S": 3, "N": 2, "F": 3}

#: One example per stratum: (task id, a verbatim excerpt of its prompt). Each excerpt is the
#: clause that makes the prompt belong to its stratum; the caption says the quotes are
#: excerpts, and the SI task table prints every prompt in full. Review b3 asked for the
#: shortest excerpt that keeps the stratum's condition: T and X were cut again there.
EXAMPLE = {
    "P": ("P1", "the zebrafish notochord"),
    "C": ("C4", "all zebrafish cell types except the eye"),
    "L": ("L1", "neural crest cells that will become heart cells"),
    "T": ("T3", "disappears, then labels the neuromast"),
    "X": ("X3", "human cardiomyocytes"),
    "Z": ("Z4", "moderate, not maximal, expression"),
    "S": ("S1", "the right eye but not the left eye"),
    "N": ("N2", "skeletal bone and cartilage cells"),
    "F": ("F2", "zebrafish blastomeres at 1.5 hpf"),
}
#: COLOUR, 2026-12-08.  The project lead, through the author: the dots carry no legend, a reader cannot
#: tell whether a dot's size means difficulty ("I don't think so"), and "perhaps we can use
#: some color codes for different strata".  Every dot is one graded prompt at one size, and
#: the key under the panel now says so.  Two colourings are built so the author can choose:
#:   strata  one colour per stratum, Paul Tol's "muted" scheme (nine qualitative colours,
#:           made for colour-blind readers);
#:   groups  one colour per block, design tests and refusal tests;
#:   neutral grey dots in b, colour in c only (review 2026-12-08's suggestion);
#:   none    the grey of the 2026-11-10 figure.
#: ``AGCRE_FIG2_COLOUR`` picks one; panel c reads the same variable.
COLOUR = os.environ.get("AGCRE_FIG2_COLOUR", "strata").strip().lower()
assert COLOUR in ("strata", "groups", "neutral", "none"), COLOUR
#: Tol's sand (#DDCC77) is darkened to #C2AE4E: review 2026-12-08 found the temporal dots
#: too pale beside the others.
STRATUM_INK = {"P": "#CC6677", "C": "#332288", "L": "#117733", "T": "#C2AE4E",
               "X": "#88CCEE", "Z": "#882255", "S": "#44AA99", "N": "#999933",
               "F": "#AA4499"}
#: Refusal tests were Tol's wine (#882255) until review 2026-12-08 found it read as kin to
#: the decisions pink in panel c; ochre shares no hue with any family colour.
GROUP_INK = {"design tests": "#44AA99", "refusal tests": "#997700"}
DOT_KEY = "one graded prompt"
#: The cross-species row's species, printed beside its dots (methods.tex l.84: 3 human,
#: 1 mouse among the graded prompts).
X_SPECIES = "3 human, 1 mouse"


def load_prompts():
    rows = [json.loads(line) for line in TASKS.read_text().splitlines()
            if line.strip() and not line.startswith("#")]
    assert len(rows) == 37, f"tasks.jsonl holds {len(rows)} prompts; methods.tex says 37"
    return {r["id"]: r for r in rows}


def check(runs, prompts):
    by = collections.Counter(t["tier"] for t in runs)
    assert dict(by) == N_GRADED, f"graded prompts per stratum drifted: {dict(by)}"
    order = [s for _, strata in BLOCKS for s in strata]
    # The caption's block totals: 26 design-test prompts and 8 refusal-test prompts.
    assert [sum(N_GRADED[s] for s in strata) for _, strata in BLOCKS] == [26, 8]
    assert sorted(order) == sorted(N_GRADED) == sorted(EXAMPLE)
    graded = {t["id"] for t in runs}
    for s, (tid, quote) in EXAMPLE.items():
        assert tid in graded, f"{tid} is not a graded prompt"
        assert d._tier(prompts[tid]["tier"]) == s, f"{tid} is not in stratum {s}"
        assert quote in prompts[tid]["prompt"], f"{tid}: the excerpt is not verbatim"
    xs = collections.Counter(prompts[t["id"]]["organism"] for t in runs if t["tier"] == "X")
    assert dict(xs) == {"human": 3, "mouse": 1}, f"cross-species split drifted: {dict(xs)}"
    others = {prompts[t["id"]]["organism"] for t in runs if t["tier"] != "X"}
    assert others == {"zebrafish"}, "a stratum other than X holds a non-zebrafish prompt"
    return order


def build(outdir: Path):
    runs = d.load_runs()
    prompts = load_prompts()
    check(runs, prompts)

    # Rows top-down: head, its strata (name line, quote line), then the next head.
    heads, names, y = [], {}, HEAD0
    for i, (head, strata) in enumerate(BLOCKS):
        if i:
            y += BLOCK_GAP
        heads.append((head, y))
        y += HEAD_TO_ROW
        for s in strata:
            names[s] = y
            y += NAME_TO_QUOTE + QUOTE_TO_NEXT
    bottom = y - QUOTE_TO_NEXT
    h_mm = bottom + 1.6
    fig, ax = canvas(W_MM, h_mm)

    for head, hy in heads:
        text(ax, X_NAME, hy, head, va="center")
    x_row = X_NAME + INDENT
    labels = {s: text(ax, x_row, ny, d.TIER_NAME[s], va="center") for s, ny in names.items()}
    x_dot = x_row + max(text_extent_mm(fig, a)[0] for a in labels.values()) + COL_GAP
    block_of = {s: head for head, strata in BLOCKS for s in strata}
    ink = {s: (STRATUM_INK[s] if COLOUR == "strata" else
               GROUP_INK[block_of[s]] if COLOUR == "groups" else WHISKER) for s in names}
    assert COLOUR != "strata" or len(set(ink.values())) == len(N_GRADED), ink
    for s, ny in names.items():
        for j in range(N_GRADED[s]):
            ax.add_patch(Circle((x_dot + DOT_R + j * DOT_STEP, ny), DOT_R,
                                fc=ink[s], ec="none"))
        if s == "X":
            x = x_dot + DOT_R + (N_GRADED[s] - 1) * DOT_STEP + DOT_R + 1.4
            text(ax, x, ny, X_SPECIES, color=MUTED, va="center")
        q = text(ax, x_row, ny + NAME_TO_QUOTE, f"“{EXAMPLE[s][1]}”", color=MUTED,
                 va="center")
        w = text_extent_mm(fig, q)[0]
        assert x_row + w <= W_MM - 0.3, f"{s}: the quote needs {x_row + w:.1f} mm"

    # The key: one neutral dot in the dot column, on the first head's line, then what every
    # dot is.  Neutral, because the colour says which stratum and the key says only that a
    # dot is one prompt.  Under the last row it read as part of "false premise".
    key_y = heads[0][1]
    ax.add_patch(Circle((x_dot + DOT_R, key_y), DOT_R, fc=WHISKER, ec="none"))
    kt = text(ax, x_dot + 2 * DOT_R + 1.2, key_y, DOT_KEY, color=MUTED, va="center")
    assert x_dot + 2 * DOT_R + 1.2 + text_extent_mm(fig, kt)[0] <= W_MM - 0.3, "key runs off"

    stem = outdir / "panel_fig2_strata"
    agstyle.save_all(fig, stem)
    return stem, h_mm


if __name__ == "__main__":
    import sys
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent.parent / "figures"
    print(build(out))
