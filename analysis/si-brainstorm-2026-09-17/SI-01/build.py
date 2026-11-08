#!/usr/bin/env python
"""SI-01 | Objective choice controls predicted specificity.  CPU only.

Run:
    /home/yang-joon.kim/.conda/envs/litemind_env/bin/python build.py

Renders to the manuscript SI directory, not beside this script:
    manuscript-agentic-reg-seq-design/supp_figures/Fig1_agent-architecture/FigS_objective/SI-01.{png,pdf,svg}

Every number on the page is re-derived here from one frozen table of 80 greedy-ISM
runs.  No model is loaded and nothing is typed in by hand.

Round 5, 2026-11-08.  The author's restyle
------------------------------------------
The author tightened Figure 1 by hand and ruled that the SI figures match it.  The rulings
this build applies: 8 pt for a panel letter and nothing else above 6 pt; no title, no
header block and no title over a panel; every sentence, footnote, caveat, definition, seed
and status flag off the page and into ``legend.md`` VERBATIM; left and bottom spines only;
one meaning per hue; the gap between panels wider than any white inside a panel.

* THE PAGE IS 142.2 mm TALL, down from 217.9, and carries 167 tokens, down from 469.  The
  figure title, the five-entry metadata block, the scaffold restriction, three panel
  titles, four contour glosses, three panel notes and the TO VERIFY block are gone.  Every
  one of them is in ``legend.md`` under its panel letter.  ``PROSE_BUDGET`` is zero now, so
  a sentence put back on this page fails the build.
* THE ROOM WENT TO THE PANELS.  Panel a's four axes are 1.28 x 1.19 in with 0.16 in between
  them, where round 4 had 0.83 x 0.78 in boxes with 0.71 in of white between them: the
  white INSIDE panel a was wider than the gap between panels, which is the hierarchy the
  wrong way round.  Panel b's left gutter, which three two-line axis labels needed, went to
  panel b and panel c, which gained 0.21 and 0.27 in of plotting width.
* THE MEDIAN VALUES AND STEP COUNTS ARE 6 pt AGAIN.  Round 4 set them at 8 pt to answer a
  complaint about small text; under the ruling 8 pt belongs to a panel letter, and the
  independent review of the first round-5 render read the page as carrying three sizes.
* THE STEP COUNTS USE ONE FORMAT.  "20/20 lower" where nothing tied and a triple where
  something did meant a reader could not tell, from "19/20 lower", whether the twentieth
  start had tied or had risen.  It had risen.  Three counts now, always.
* THE BOTTOM ROW'S JITTER IS ONE SIDED.  It ran +-0.42 of a count and drew marks above 24
  in a row that counts out of 24.  Same amplitude, downward only.
* THE TWO COLLAPSED RUNS ARE RINGED AND NOT NAMED.  "seed 108" and "seed 999" each carried
  a leader and a stroke sample; the ruling takes a seed off the figure, and ``check_rings``
  now asserts which run each ring marks, so the caption names it from a measurement.

Round 4.  What changed, and why
-------------------------------
Round 3 scored 82 with two majors.  Every change below answers something the reviewer SAW.

* THE ESSENTIAL QUALIFICATIONS WERE THE PALEST TEXT ON THE PAGE.  The five-line header
  paragraph, both panel notes, the epsilon footer and the TO VERIFY block were all 6 pt in
  ``STRUCT["muted"]``, so at print size the scaffold restriction read fainter than a tick
  label.  The header is now a two-column METADATA BLOCK: an 8 pt label a reader can skip
  by, then the value.  Every qualification is set in the body ink, and the scaffold
  restriction -- this figure's one blocker -- is 8 pt.  The only text left in muted is the
  chrome gloss under panel a, which is the least essential line on the page; round 3 had
  that exactly inverted.  agstyle carries three type sizes and this build defines none of
  its own, so "bigger" here means moving a line from 6 pt to 8 pt, not inventing 7 pt.
* THE EPSILON FOOTER REPEATED THE HEADER.  It is one metadata entry now, beside the oracle
  and the units, which is where a reader looks for a parameter.  That took two lines off
  the foot of the page and the whole statement is in one place.
* PANEL c DREW TWO SETTINGS THAT ARE THE SAME CURVE.  The reviewer could not tell
  coincidence from occlusion between the blue and the sky dots, and the reason is that the
  two log-gap settings agree: across all 25 heads their median ratios differ by at most
  0.08, and typically by 0.015, which is a third of a marker.  Drawing both asserted a
  difference the data does not carry.  Panel c now draws THREE settings with a fixed
  vertical offset each, markers one and a half times the area with a white ring so a stack
  reads as a stack, and it prints the measured bound on the setting it does not draw.  The
  four-colour key is unchanged in a and b.
* PANEL a's HEADER STACK WAS 0.66 in TALL FOR A 0.86 in BOX.  The equation has moved
  INSIDE its own axes, top left, on a white halo, so the stack above the box is a name and
  a gloss and nothing else.  That is 0.35 in of page returned to panel b, and the equation
  now sits against the geometry it describes.  A build-time check keeps it off the median
  cross.
* THE TWO HIGHLIGHTED PATHS WERE NAMED ONLY IN THE BOTTOM ROW.  Their seed numbers now sit
  at the right-hand end of the path in all three rows, so neither has to be followed
  through the crossings to be identified, and the leader of the bottom-row label is drawn
  in the path's own dash at nearly the path's weight instead of a hairline.
* THE MEDIAN LABELS USED TWO ROUNDING RULES.  ``4.30`` printed as ``4.3`` because the
  formatter stripped trailing zeros, so the top two rows mixed two and three significant
  figures.  Both log rows now print two decimals always.  The count row prints the count.
* "THE LEAK THAT SURVIVES IS ANATOMICALLY SPECIFIC" claimed more than the ratios show.
  Panel c's title is derived now: the heads above the half-of-target line under the default
  are read off the table, and the title says "neural heads" only while every one of them is
  in the frozen neural set.  If the data move, the claim retires instead of the build
  breaking.
* 2.05 AGAINST 2.06.  The reviewer found the page and the brief disagreeing.  The page was
  right: the median is 2.054936.  The brief, the caption and metadata.json are corrected.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[2] / "manuscript-figs" / "harness"),
)
from agstyle import (  # noqa: E402
    apply, ax_at, tint, width_in, save_all, panel_letter,
    WONG, GREY, STRUCT, BODY, SMALL, TINY, tidy,
)

ROOT = Path(__file__).resolve().parent
#: Where the renders land. Unset, they stay in this tree under ``_render/``, mirroring the
#: manuscript layout; the installer sets AGCRE_MS_ROOT to a manuscript checkout. Nothing
#: writes into the manuscript repo by default.
import os  # noqa: E402
_MS_ROOT = Path(os.environ.get("AGCRE_MS_ROOT",
                               Path(__file__).resolve().parents[1] / "_render"))
OUT = _MS_ROOT / "supp_figures/Fig1_agent-architecture/FigS_objective/SI-01"

EMPH = ["Avenir", "Nunito Sans", "Arial", "DejaVu Sans"]

# ---------------------------------------------------------------------------
# Vocabulary.  One name and one colour per objective, read everywhere below.
# ---------------------------------------------------------------------------

TARGET_CT = "midbrain hindbrain boundary"

#: Left to right by increasing pressure on background.  Warm = the objective does not
#: take a log ratio; cool = it does.  Blue is the accent and marks the project default;
#: nothing structural in any panel may take it.
ORDER = ["target_only", "simple", "log_gap_eps01", "log_gap_eps001"]
DEFAULT_OBJ = "log_gap_eps01"
COLOR = {
    "target_only": WONG["vermillion"],
    "simple": WONG["amber"],
    "log_gap_eps01": WONG["blue"],
    "log_gap_eps001": WONG["sky"],
}
SHORT = {
    "target_only": "target-only",
    "simple": "simple gap",
    "log_gap_eps01": "log-gap ε = 0.1",
    "log_gap_eps001": "log-gap ε = 0.01",
}
#: Two lines, for the four x positions of panel b.
TICK = {
    "target_only": "target-\nonly",
    "simple": "simple\ngap",
    "log_gap_eps01": "log-gap\nε = 0.1",
    "log_gap_eps001": "log-gap\nε = 0.01",
}
#: Round 4 set the two log-gap scores as stacked fractions.  Every glyph was 6 pt, which
#: the PDF confirms, but a stacked fraction packs two rows of type into the height of one
#: and the independent review read them as the smallest text on the page.  Inline, in
#: brackets, each equation is one 6 pt line and the bracket says what the log takes.
EQN = {
    "target_only": r"$S = T$",
    "simple": r"$S = T - B$",
    "log_gap_eps01": r"$S = \ln[(T + 0.1) / (B + 0.1)]$",
    "log_gap_eps001": r"$S = \ln[(T + 0.01) / (B + 0.01)]$",
}
#: Round 5, the author's restyle: the four contour glosses are GONE FROM THE PAGE and are
#: in ``legend.md`` verbatim.  Each was a sentence over a panel, which the ruling removes.
#:
#: The ε = 0.01 gloss carried a NUMBER that no other line on the page states: the two fans
#: coincide on exactly one ray, S = 0, and elsewhere differ by 0.09 |e^(-S) - 1|,
#: independent of T.  ``check_fan_separation`` still measures that bound on every build and
#: ``style_verification.json`` still records it, so the legend quotes a derived value and
#: not a remembered one.  A number that leaves the page may not leave the build.

#: Equal-score levels drawn in panel a, per objective.  Chosen so that five or six
#: contours cross the box; the VALUES are secondary and the SHAPE is the content.
LEVELS = {
    "target_only": [1.0, 2.5, 4.0, 5.5, 7.0],
    "simple": [-4.0, -2.0, 0.0, 2.0, 4.0, 6.0],
    "log_gap_eps01": [-1.2, -0.6, 0.0, 0.4, 0.8, 1.3, 2.0, 2.9],
    "log_gap_eps001": [-1.2, -0.6, 0.0, 0.4, 0.8, 1.3, 2.0, 2.9],
}

#: Direction of steepest increase, as an axes-fraction vector.  It is NOT the same in all
#: four axes and drawing it as if it were was the panel's second error: for target-only
#: the gradient is horizontal, because lowering background wins nothing.  Everywhere else
#: it points into the lower-right corner.  Each value is the unit gradient of that
#: objective at the middle of the box, checked in check_arrows().
ARROW_TO = {
    "target_only": (0.80, 0.50),
    "simple": (0.74, 0.26),
    "log_gap_eps01": (0.74, 0.26),
    "log_gap_eps001": (0.74, 0.26),
}
ARROW_FROM = (0.50, 0.50)

T_MAX, B_MAX = 7.7, 7.2       # panel a box, spanning the observed runs
RULE = 0.5                    # the 50%-of-target off-target rule
N_OFFTARGET = 24              # heads at 16 hpf other than the target
N_START = 20                  # random start sequences per setting

#: Panel b rows: (key, y label, log scale?).  B and T share one log scale so a reader can
#: read background against target directly; a linear axis put three of the four arms on
#: the zero line and showed no spread at all.
#: Round 5 shortens every one of these to a NAME plus its unit.  Each carried a clause --
#: "mean of 24 heads", "same scale as above", "that run's own T  (of 24)" -- and a clause
#: on an axis is a sentence in a panel.  All three are in ``legend.md`` verbatim.  The
#: threshold in the bottom row still moves with T, which is the one thing a reader must
#: not guess, so the label keeps "own $T$": two tokens, and the legend carries the rest.
B_ROWS = [
    ("pred_background", "off-target $B$", True),
    ("pred_target", "target $T$", True),
    ("leak_n", "heads over\nhalf of own $T$", False),
]
BY_LIM, BY_TICKS = (0.075, 8.6), [0.1, 0.3, 1, 3, 6]

#: The two collapsed runs, each drawn in its own NEUTRAL TONE and its own dash.
#:
#: Round 3 gave them one tone and two dashes, and the reviewer could not follow either
#: through the crossings in the two log rows at print size.  Round 4's first answer was a
#: seed number at each path's right-hand end in those rows, and it was measured and
#: abandoned: at the ε = 0.01 column seed 999's background lands 2.4 pt from the median
#: value label and the two targets land 3.1 pt apart, so the label would have been three
#: small numerals inside 12 pt of a panel whose standing complaint is small text.
#:
#: A second channel on the PATH costs no text at all.  ``check_path_tones`` measures the
#: CIE L* distance between the two tones on every build, because a tonal pair is only a
#: key while it survives a grey print.  Each seed label's leader repeats its own path's
#: tone and dash, so the key is doubled where there is room for it.
#: ROUND 5: the dash is longer and both paths are drawn at 0.95 pt, up from 0.7.  The
#: review of the first round-5 render still had to guess which ordinary path was which
#: highlighted one through the dense clusters, and a 2.6 pt dash crossing a cluster of
#: 5 pt marks shows about one period between marks.
HOT_STYLE = {
    108: {"dash": (0, ()), "tone": STRUCT["text"]},
    999: {"dash": (0, (3.4, 1.5)), "tone": STRUCT["muted"]},
}
HOT_LW, PLAIN_LW = 0.95, 0.50


def _lstar(hexcolor):
    """CIE L* of a colour, for a tonal-distance check that survives a grey print."""
    import matplotlib.colors as mcolors
    r, g, b = mcolors.to_rgb(hexcolor)
    lin = [(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4) for c in (r, g, b)]
    yy = 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
    return 116 * (yy ** (1 / 3)) - 16 if yy > 0.008856 else 903.3 * yy


def check_path_tones(floor=20.0):
    """The two highlighted paths must differ in tone, not only in dash pattern.

    A dash is the channel that a 0.7 pt line at print size gives up first.  The pair is
    the key for both named runs across all three rows, so if an edit ever sets the two
    tones to one value this fires rather than a reviewer.
    """
    ls = {s: _lstar(v["tone"]) for s, v in HOT_STYLE.items()}
    gap = max(ls.values()) - min(ls.values())
    assert gap > floor, ("the two highlighted paths are the same tone", ls)
    assert len({tuple(map(str, v["dash"])) for v in HOT_STYLE.values()}) == len(HOT_STYLE)
    return {s: round(v, 1) for s, v in ls.items()} | {"delta_Lstar": round(gap, 1)}

#: Panel c draws THREE of the four settings, with a fixed vertical offset each.
#:
#: Round 3 drew all four at one y per head, and the reviewer could not tell two coincident
#: dots from one occluding the other.  The cause is in the data rather than the drawing:
#: the two log-gap settings agree to within 0.08 in every head and to 0.015 typically, so
#: the sky dot was never carrying information the blue dot did not.  ``check_c_series``
#: measures that bound on every build and the page prints it, in the same idiom panel a
#: already uses for the two fans.  The offsets separate the three that remain and, at the
#: target row where all three are exactly 1.0, they teach the convention.
C_ORDER = ["target_only", "simple", DEFAULT_OBJ]
C_DROPPED = "log_gap_eps001"
#: ROUND 5 HALVES THE OFFSET, 0.26 to 0.17 of a row.  At 0.26 the three dots of one head
#: spanned 0.52 of the 1.0 row pitch and the connector sloped across the whole row, so the
#: within-row spread was the size of the between-row gap and the review read dots as
#: belonging to the neighbouring head.  The same hierarchy the page uses between panels:
#: the gap that separates groups stays wider than any spread inside one.  ``check_c_rows``
#: asserts it, and the x position already separates the three settings in every row but
#: the target head, which is why this offset can be small.
C_OFF = {"target_only": 0.17, "simple": 0.0, DEFAULT_OBJ: -0.17}


def check_c_rows(floor=1.6):
    """Panel c's between-row gap must stay wider than the spread inside a row.

    The row pitch is 1.0 by construction.  A head's three dots span the full range of
    ``C_OFF``, so the nearest dot of the next head is 1.0 minus that span away.  Round 4
    ran the two at 0.52 and 0.48, which is no hierarchy at all, and the independent review
    read dots as belonging to the head below them.
    """
    span = max(C_OFF.values()) - min(C_OFF.values())
    gap = 1.0 - span
    assert gap / span >= floor, ("panel c's rows do not separate", round(span, 3),
                                 round(gap, 3))
    return {"within_row_span": round(span, 3), "between_row_gap": round(gap, 3),
            "ratio": round(gap / span, 2)}

#: Heads at 16 hpf that are central nervous system or neurogenic-placode derivatives.
#: Panel c's title names "neural heads" only while every head above the half-of-target
#: line under the default setting is in this set; see ``derive``.  The set is frozen here
#: rather than matched on substrings, because "spinal cord neural tube" and "head
#: mesenchyme" both contain a word that would fool a substring rule.
NEURAL = {
    "telencephalon", "neural tube", "spinal cord neural tube", "floor plate",
    "optic vesicle", "brain", "neural crest", "trigeminal placode",
}

#: A paper-coloured halo, not a box.  A median value in panel b sits where twenty pale
#: connectors cross, and at 8 pt a grey line through a digit is the difference between
#: 0.44 and 0.14.  The halo is the thinnest thing that erases the line under the glyph
#: and nothing else; a filled label box would be a tone the size of the number.
HALO = [pe.withStroke(linewidth=1.8, foreground="white")]

#: The median VALUES get a paper-coloured BACKING instead of a stroke.
#:
#: A stroke follows the glyph outline, so a line crossing the number is erased only where
#: it runs under ink.  Round 4's first render printed the bottom row's 4.5 as "4:5": the
#: seed-108 path entered one side of the numeral and left the other at the height of the
#: decimal point, and the two surviving stubs read as punctuation.  A value that reads as
#: a different value is the worst failure a label can have.
#:
#: This is a rectangle of paper, not a tone: on white it is invisible, and it carries the
#: whole box rather than the glyph outline.  What it COSTS is that it can hide a data
#: point, so ``check_median_labels`` asserts that none of them does, and flips any that
#: would to the other side of its own median bar.
VAL_PAD = 0.10        # in em, both the boxstyle pad and what _label_box re-derives
VAL_BOX = dict(boxstyle=f"square,pad={VAL_PAD}", facecolor="white", edgecolor="none")
#: Wider, for the equation that now sits inside panel a's contour field.
HALO_EQN = [pe.withStroke(linewidth=2.2, foreground="white")]


def score_curve(obj, T, B):
    """Objective score at target activity *T* and background *B*."""
    if obj == "target_only":
        return np.asarray(T, dtype=float) * np.ones_like(np.asarray(B, dtype=float))
    if obj == "simple":
        return T - B
    if obj == "log_gap_eps01":
        return np.log(T + 0.1) - np.log(B + 0.1)
    if obj == "log_gap_eps001":
        return np.log(T + 0.01) - np.log(B + 0.01)
    raise KeyError(obj)


def iso_B(obj, T, S):
    """Background at which *obj* scores exactly *S*, for target activity *T*.

    ``None`` for target-only, whose contours are vertical lines at T = S and therefore
    are not a function of T.  Everything else is an exact inverse of :func:`score_curve`,
    and ``check_contours`` asserts the round trip on every build.
    """
    if obj == "target_only":
        return None
    if obj == "simple":
        return T - S
    e = 0.1 if obj == "log_gap_eps01" else 0.01
    return (T + e) * np.exp(-S) - e


def check_arrows(h=1e-4):
    """Each axis's arrow must point the way the score actually increases.

    Round 1 drew one arrow, on the target-only axis, pointing into the lower-right
    corner.  That told a reader that lowering background raises the score of an objective
    background is absent from.  The check compares the drawn direction with the numerical
    gradient at the middle of the box, in the same normalised axes units the arrow is
    placed in, and allows 12 degrees.
    """
    T0, B0 = T_MAX / 2, B_MAX / 2
    n = 0
    for obj in ORDER:
        gT = (score_curve(obj, T0 + h, B0) - score_curve(obj, T0 - h, B0)) / (2 * h)
        gB = (score_curve(obj, T0, B0 + h) - score_curve(obj, T0, B0 - h)) / (2 * h)
        g = np.array([float(gT) * T_MAX, float(gB) * B_MAX])   # into axes-fraction units
        drawn = np.array(ARROW_TO[obj]) - np.array(ARROW_FROM)
        cos = float(g @ drawn / (np.linalg.norm(g) * np.linalg.norm(drawn)))
        assert cos > np.cos(np.deg2rad(12)), (obj, np.rad2deg(np.arccos(cos)))
        n += 1
    return n


def check_arrow_clears_median(d, floor=0.055):
    """No arrow may run through the one data mark on its axis.

    The first version of this arrow was placed by eye at axes fraction (0.54, 0.72) and
    passed straight through the target-only median cross, which sits at (0.75, 0.73).
    """
    for obj in ORDER:
        p = np.array([float(d["median"]["pred_target"][obj]) / T_MAX,
                      float(d["median"]["pred_background"][obj]) / B_MAX])
        a, b = np.array(ARROW_FROM), np.array(ARROW_TO[obj])
        t = np.clip((p - a) @ (b - a) / ((b - a) @ (b - a)), 0.0, 1.0)
        gap = float(np.linalg.norm(p - (a + t * (b - a))))
        assert gap > floor, ("arrow runs over the median cross", obj, round(gap, 4))
    return len(ORDER)


def check_oracle_heads(frozen):
    """Derive the oracle's shape from its task table instead of quoting it.

    "304 heads, 10 timepoints ending 10 dpf" was the last number on this page carried from
    the project record rather than computed.  It matters more than most, because the OTHER
    zebrafish atlas in this SI set, DanioCell, is also described as ten timepoints and ends
    at 120 hpf = 5 dpf.  Two atlases with the same timepoint count and different clocks is
    exactly the confusion a figure should not leave to a reader's memory.

    The table is tracked in this repository, two levels above the SI tree.  There is no
    fallback if it is missing: a build that cannot check this must fail, not print the
    number it was hoping for.
    """
    src = ROOT.parents[2] / "data/decima_all_tasks.csv"
    assert src.exists(), ("oracle task table missing; cannot derive the head count", str(src))
    t = pd.read_csv(src)
    hours = {tp: (float(tp[:-3]) * 24 if tp.endswith("dpf") else float(tp[:-3]))
             for tp in t.timepoint.unique()}
    last = max(hours, key=hours.get)
    at_16 = sorted(t.loc[t.timepoint == "16hpf", "zebrafish_anatomy_ontology_class_fine"].unique())
    assert len(t) == t.timepoint.map(hours).notna().sum(), "a timepoint label did not parse"
    assert at_16 == sorted(frozen), set(at_16) ^ set(frozen)
    assert len(at_16) == N_OFFTARGET + 1, len(at_16)
    return {"heads": len(t), "timepoints": t.timepoint.nunique(),
            "last_timepoint": f"{last[:-3]} {last[-3:]}"}


def check_contours():
    """The contour inverse must return the level it was asked for.

    Panel a's whole content is the SHAPE of these lines.  A sign slip in ``iso_B`` would
    draw a confident, wrong geometry that no data assertion could catch, because no data
    passes through it.
    """
    T = np.linspace(0.05, T_MAX, 31)
    n = 0
    for obj in ORDER:
        for S in LEVELS[obj]:
            B = iso_B(obj, T, S)
            if B is None:
                continue
            assert np.allclose(score_curve(obj, T, B), S), (obj, S)
            n += 1
    return n


def check_fan_separation():
    """How far apart the ε = 0.1 and ε = 0.01 fans actually are, inside panel a's box.

    Round 2's page claimed they "coincide above B = 0.1".  The first version of this
    check asserted the opposite, that they never touch, and it fired: at S = 0 both
    contours are the line B = T for every ε, so the two fans share exactly one ray.
    Away from it the separation is 0.09 |e^(-S) - 1|, which does not depend on T at all,
    so "they differ below B = 0.1" was also wrong.

    What is true is a number, and the panel prints it: over the eight drawn levels the
    widest gap inside the box is about 0.21 in B, under 3% of the axis.  Asserting the
    numerical gap against that closed form is a round trip on the whole geometry.
    """
    T = np.linspace(0.0, T_MAX, 2000)
    worst = 0.0
    for S in LEVELS["log_gap_eps01"]:
        b1, b2 = iso_B("log_gap_eps01", T, S), iso_B("log_gap_eps001", T, S)
        gap = np.abs(b1 - b2)
        assert np.allclose(gap, 0.09 * abs(np.exp(-S) - 1)), ("fan gap is not analytic", S)
        if S == 0.0:
            assert np.allclose(b1, b2), "the S = 0 ray must be shared"
            continue
        assert (gap > 0).all(), ("the two fans touch away from S = 0", S)
        box = (b1 >= 0) & (b1 <= B_MAX) & (b2 >= 0) & (b2 <= B_MAX)
        if box.any():
            worst = max(worst, float(gap[box].max()))
    assert 0.0 < worst < 0.3 * B_MAX, worst
    return worst


# ---------------------------------------------------------------------------
# Data.  Loaded once, asserted once, and handed to the panels as a frame.
# ---------------------------------------------------------------------------


def load_and_check():
    """Read the frozen table and assert every invariant the figure rests on.

    Each assertion tests an INPUT, not a conclusion.  The ranking of the arms is
    derived and printed rather than asserted: an assertion that enforced it would
    break the build when the data moved, instead of retiring the claim.
    """
    src = ROOT / "data/sweep_predictions_percelltype.csv"
    df = pd.read_csv(src)
    checks = {}

    # 1-4.  Shape of the design: four arms, twenty matched start sequences, one round.
    assert len(df) == len(ORDER) * N_START, len(df)
    assert df.groupby("objective").size().to_dict() == dict.fromkeys(ORDER, N_START)
    seeds = set(df.seed)
    assert df.groupby("objective")["seed"].apply(set).eq(seeds).all(), "seeds not matched"
    assert set(df.n_rounds) == {100}, set(df.n_rounds)
    checks["n_runs"] = len(df)
    checks["n_start_sequences"] = len(seeds)

    # 5-7.  The 25 scored columns are exactly the DanioDecima heads at 16 hpf.
    ct_cols = [c for c in df.columns if c.startswith("ct_")]
    ct_names = [c[len("ct_"):] for c in ct_cols]
    frozen = [
        ln.strip() for ln in (ROOT / "data/decima_16hpf_heads.txt").read_text().splitlines()
        if ln.strip() and not ln.startswith("#")
    ]
    assert len(frozen) == N_OFFTARGET + 1, len(frozen)
    assert set(ct_names) == set(frozen), set(ct_names) ^ set(frozen)
    off = [c for c in ct_cols if c != f"ct_{TARGET_CT}"]
    assert len(off) == N_OFFTARGET, len(off)
    checks["heads_at_16hpf"] = len(frozen)
    checks["oracle"] = check_oracle_heads(frozen)

    # 8-12.  Every stored metric reproduces from the 25 per-head predictions.
    assert np.allclose(df.pred_target, df[f"ct_{TARGET_CT}"])
    assert np.allclose(df.pred_background, df[off].mean(axis=1))
    T, B = df.pred_target, df.pred_background
    assert np.allclose(df.pred_log_gap_01, np.log((T + 0.1) / (B + 0.1)))
    assert np.allclose(df.pred_log_gap_001, np.log((T + 0.01) / (B + 0.01)))
    leak = df[off].gt(df.pred_target * RULE, axis=0).sum(axis=1)
    assert np.allclose(df.pct_offtarget_above_50pct, leak / N_OFFTARGET * 100)
    df["leak_n"] = leak.astype(int)

    # 13.  The leak percentage is an exact multiple of 100/24.  Guards the denominator:
    #      if the head set ever changes, this fires instead of silently rescaling.
    assert np.allclose(df.pct_offtarget_above_50pct * N_OFFTARGET / 100, df.leak_n), \
        "leak denominator is not 24"

    # 14.  The collapse rule must fire on SOME runs and not on all of them.  A guard
    #      that matches nothing, or everything, has stopped guarding.
    collapsed = df.leak_n == N_OFFTARGET
    assert 0 < collapsed.sum() < len(df), collapsed.sum()
    checks["n_at_24_of_24"] = int(collapsed.sum())

    # 15-17.  Colour discipline: every objective colour is Okabe-Ito, and the four differ.
    assert set(COLOR) == set(ORDER) == set(SHORT) == set(EQN) == set(TICK)
    assert all(c in WONG.values() for c in COLOR.values()), COLOR
    assert len(set(COLOR.values())) == len(ORDER)

    # 18-19.  Panel c's three drawn settings are a subset of the four, keyed by one offset
    #         each, and the one it drops is the fourth.  If a setting were ever added to
    #         ORDER without a decision about panel c, this fires.
    assert set(C_ORDER) | {C_DROPPED} == set(ORDER), (C_ORDER, C_DROPPED)
    assert set(C_OFF) == set(C_ORDER) and len(set(C_OFF.values())) == len(C_ORDER)

    # 20.  Panel b's log axis cannot show a non-positive value, and T and B are the two
    #      quantities it draws.  A zero prediction would vanish rather than plot low.
    assert (df.pred_target > BY_LIM[0]).all() and (df.pred_background > BY_LIM[0]).all(), \
        "a run falls below panel b's log axis"
    assert df.pred_target.max() < BY_LIM[1] and df.pred_background.max() < BY_LIM[1]

    # 21.  Panel a's box must contain every run it marks a median for.
    assert df.pred_target.max() < T_MAX and df.pred_background.max() < B_MAX

    # 22.  Every name in the frozen neural set must be a head that exists.  A typo would
    #      silently weaken panel c's title test instead of failing it.
    assert NEURAL <= set(ct_names), NEURAL - set(ct_names)

    checks["source_sha256"] = hashlib.sha256(src.read_bytes()).hexdigest()
    checks["contour_levels_checked"] = check_contours()
    checks["arrow_directions_checked"] = check_arrows()
    checks["widest_fan_gap_in_B"] = round(check_fan_separation(), 4)
    checks["path_tones"] = check_path_tones()
    return df, ct_names, off, checks


def derive(df, ct_names):
    """Every sentence the figure prints, computed from the table."""
    d = {}
    for col, key in [("pred_log_gap_01", "e01"), ("pred_log_gap_001", "e001")]:
        g = df.groupby("objective")[col]
        d[f"median_{key}"] = g.median().reindex(ORDER)
        d[f"sd_{key}"] = g.std().reindex(ORDER)
    d["best_e01"] = d["median_e01"].idxmax()
    d["best_e001"] = d["median_e001"].idxmax()
    d["rank_stable"] = (list(d["median_e01"].rank(ascending=False))
                        == list(d["median_e001"].rank(ascending=False)))

    # The 20 start sequences are MATCHED across the four arms, so every comparison below
    # is paired.  This is the statistic that replaces the two pooled correlations: it uses
    # the whole sample, it does not regress a quantity on a function of itself, and it
    # cannot be produced by the four arms simply sitting in different places.
    d["pair"] = {q: df.pivot(index="seed", columns="objective", values=q)[ORDER]
                 for q in ("pred_background", "pred_target", "leak_n")}

    # Round 2 printed only the LOWER count.  "7/20 starts lower" sat above two medians
    # that both read 4.5, and a reader could not tell six unchanged starts from six
    # worsened ones.  Every step now carries all three outcomes and they sum to 20.
    d["steps"] = {}
    for q, w in d["pair"].items():
        tri = []
        for i in range(len(ORDER) - 1):
            a, b = w[ORDER[i]], w[ORDER[i + 1]]
            t = (int((a > b).sum()), int((a == b).sum()), int((a < b).sum()))
            assert sum(t) == N_START, (q, i, t)
            tri.append(t)
        d["steps"][q] = tri
    d["steps_lower"] = {q: [t[0] for t in v] for q, v in d["steps"].items()}
    d["median"] = {q: w.median() for q, w in d["pair"].items()}

    coll = df[df.leak_n == N_OFFTARGET]
    d["collapse_n"] = coll.groupby("objective").size().reindex(ORDER).fillna(0).astype(int)
    # target-only never separated target from background at all, so its 24/24 runs are
    # not a collapse of an otherwise working objective.  Ring only the other two.
    d["collapse_rows"] = coll[coll.objective != "target_only"][["objective", "seed"]]
    # The dash patterns are declared per seed at module scope, so the map has to cover
    # exactly the seeds that collapsed.  If a reload changed which runs collapse, an
    # unkeyed path would silently fall back to the bundle grey.
    assert set(d["collapse_rows"].seed) == set(HOT_STYLE), \
        (set(d["collapse_rows"].seed), set(HOT_STYLE))

    d["T_range"] = (float(df.pred_target.min()), float(df.pred_target.max()))

    # Panel c: median across the 20 runs of each arm, per head, as a fraction of target.
    # The ratio is taken WITHIN a run and the median is over runs; the axis label says so,
    # because "median head activity / target activity" reads as a median numerator over a
    # target value, which is a different statistic.
    frac = df[[f"ct_{n}" for n in ct_names]].div(df.pred_target, axis=0)
    frac.columns = ct_names
    frac["objective"] = df.objective.values
    med = frac.groupby("objective").median().reindex(ORDER)
    d["frac_med"] = med
    # 23.  The target head is 1.0 for every arm by construction.  If it is not, the
    #      normalisation is wrong and the whole panel means nothing.
    assert np.allclose(med[TARGET_CT], 1.0), med[TARGET_CT]
    d["c_order"] = [TARGET_CT] + [
        n for n in med.loc[DEFAULT_OBJ].sort_values(ascending=False).index if n != TARGET_CT
    ]

    # How far apart the two log-gap settings are in panel c's statistic.  This is the
    # measured reason panel c draws three series and not four, and the page prints it.
    diff = (med.loc[DEFAULT_OBJ] - med.loc[C_DROPPED]).abs().drop(TARGET_CT)
    d["c_eps_gap"] = float(diff.max())
    d["c_eps_gap_median"] = float(diff.median())
    d["c_eps_gap_head"] = str(diff.idxmax())

    # Panel c's title is DERIVED, not asserted.  The heads that clear the half-of-target
    # line under the default setting are read off the table; the title says "neural heads"
    # only while every one of them is in the frozen neural set.  Asserting that instead
    # would enforce the conclusion: if the data moved the build would break rather than
    # the claim retiring.  What IS asserted is that the filter can fire both ways.
    above = [n for n in d["c_order"][1:] if float(med.loc[DEFAULT_OBJ, n]) > RULE]
    assert 0 < len(above) < N_OFFTARGET, ("the half-of-target filter stopped guarding",
                                          len(above))
    d["c_above"] = above
    d["c_all_neural"] = set(above) <= NEURAL
    d["c_title"] = ("Residual predicted activity is concentrated in neural heads"
                    if d["c_all_neural"] else
                    f"Residual predicted activity is concentrated in {len(above)} of "
                    f"{N_OFFTARGET} heads")
    return d


#: What separates one count-symbol pair from the next inside a step label.  It has to be
#: wider than the space inside a pair and narrower than the gap to the next step's label,
#: or the nine labels of a row read as one run of numbers; ``check_step_labels`` asserts
#: the second half of that and the first is one space against four.
STEP_SEP = "    "


def step_text(lo, tie, hi):
    """The three outcomes of one step, in ONE format at every step.

    Round 4 printed "20/20 ↓" where nothing tied and "19 ↓  1 =  0 ↑" where something
    did.  The independent review read the first form and could not tell whether the run
    missing from "19/20 ↓" had tied or had gone up, and it had gone up: the top and middle
    rows each end (19, 0, 1).  A notation that changes with the result is a notation the
    reader has to learn twice, and the short form was short exactly where it was wrong.

    Three counts, always, zeros included.  The order is lower, tied, higher, and the
    legend says so; the arrows make the page carry its own key.
    """
    assert lo + tie + hi == N_START, ("a step does not account for every start", lo, tie, hi)
    return f"{lo} ↓{STEP_SEP}{tie} ={STEP_SEP}{hi} ↑"


# ---------------------------------------------------------------------------
# Text placed by absolute inches from the top-left, and wrapped by measurement.
# ---------------------------------------------------------------------------

W = width_in("full")          # 170 mm
#: Round 4 ran 8.58 in.  The header, the three panel titles, the two panel notes and the
#: TO VERIFY block are gone, and the page is as short as its content: panel c's 25 head
#: rows set the floor, at 3.05 mm a row for 2.1 mm of type.
H = 5.60
LINE = 0.135                  # inches between wrapped 6 pt lines
LINE_B = 0.165                # inches between wrapped 8 pt lines

#: Two budgets, both asserted in check_page(), both measured on the RENDERED page.
#:
#: PROSE is the running text, everything laid by para().  TOKENS is every token a reader
#: meets anywhere on the page, tick labels and numerals included.  Round 2 budgeted 380
#: "words" and passed at 363 while a reviewer counted about 650 visible words, because
#: the counter skipped tick labels and every token under two letters.  Round 3 fixed the
#: counter and came in at 191 / 492.  Round 4 moved text UP in size rather than in volume,
#: so both budgets come DOWN with the render: neither may be raised to make a build pass.
#:
#: ROUND 5 TAKES PROSE TO ZERO.  Every sentence on this page is in ``legend.md`` now, so
#: ``para()`` lays none and the budget is not a budget any more but an assertion that no
#: edit puts a sentence back.  TOKENS falls to what the panels themselves carry: head
#: names, tick labels, setting names, the derived medians and the step counts.
PROSE_BUDGET, TOKEN_BUDGET = 0, 200
_PROSE = []                   # filled by para(); read by check_page()


def ftext(fig, x_in, y_in, s, pt=SMALL, color=None, family=None, ha="left"):
    """One line of figure text, placed by inches from the TOP-left."""
    return fig.text(x_in / W, 1 - y_in / H, s, fontsize=pt, va="top", ha=ha,
                    color=color or STRUCT["muted"],
                    **({"fontfamily": family} if family else {}))


def _w(fig, s, pt):
    t = fig.text(0, 0, s, fontsize=pt)
    bb = t.get_window_extent(fig.canvas.get_renderer())
    t.remove()
    return bb.width / fig.dpi


def para(fig, x_in, y_in, s, max_w, pt=SMALL, color=None, family=None, line=None,
         prose=True):
    """Greedy-wrap *s* to *max_w* inches by measuring each candidate line.

    Measured rather than counted: the footer carries the figure's limits, and a limit
    that runs off the page is a limit a reader never sees.

    *prose* is False for a panel title, which is an argument the reader must meet and
    not running text the budget exists to suppress.  It is still counted in tokens.
    """
    if prose:
        _PROSE.append(s)
    step = line if line is not None else (LINE_B if pt >= BODY else LINE)
    words, cur, y = s.split(), "", y_in
    for word in words:
        trial = word if not cur else cur + " " + word
        if _w(fig, trial, pt) > max_w and cur:
            ftext(fig, x_in, y, cur, pt, color, family)
            cur, y = word, y + step
        else:
            cur = trial
    if cur:
        ftext(fig, x_in, y, cur, pt, color, family)
        y += step
    return y


def meta(fig, x_in, y_in, label, value, label_w, col_w):
    """One metadata entry: an 8 pt label a reader can skip by, then the 6 pt value.

    Round 3 ran all of this as one five-line grey paragraph, and the reviewer's first
    finding was that the qualifications a referee must read were the hardest text on the
    page to read.  The label is set in the body ink one size up, and the value is in the
    body ink too, so nothing here is the muted grey that panel chrome uses.

    The label sits 0.018 in higher than the value so that the two BASELINES agree: with
    ``va="top"`` an 8 pt line and a 6 pt line starting at the same y do not.
    """
    ftext(fig, x_in, y_in - 0.018, label, pt=BODY, color=STRUCT["text"], family=EMPH)
    return para(fig, x_in + label_w, y_in, value, col_w - label_w,
                pt=SMALL, color=STRUCT["text"])


# ---------------------------------------------------------------------------
# Panel a.  What each objective is willing to trade.
# ---------------------------------------------------------------------------


def draw_a(axes, d):
    """Equal-score contours in T-B space, one mini-axis per objective.

    T-B space is the honest place to compare these four.  A plot of score against T at
    fixed B cannot separate them: for every one of the four, moving B shifts the whole
    curve by an amount that does not depend on T, so the three fixed-B curves of ANY of
    them are parallel.  What differs is the shape of the set of (T, B) pairs that score
    the same, and that is what these axes draw.

    Each axis carries one mark of data: a cross at (median T, median B).  That point is a
    SUMMARY and need not be any observed run.  The 20 runs are in panel b, where they are
    legible; drawing them here as well would put the two log-ratio clouds inside a 1 mm
    box and encode nothing panel b does not.

    The EQUATION sits inside its own axes from round 4 on.  Above the box it needed a
    third line of header, 0.66 in of page for a 0.86 in box, and the reviewer counted the
    whole of panel a as a quarter of the content height.  Inside, on a halo, it is against
    the geometry it describes and the stack above the box is a name and a gloss.
    """
    T = np.linspace(0.0, T_MAX, 240)
    eqn_texts = []
    for ax, obj in zip(axes, ORDER):
        for S in LEVELS[obj]:
            if obj == "target_only":
                ax.plot([S, S], [0, B_MAX], color=GREY["rule"], linewidth=0.5, zorder=2)
                continue
            B = iso_B(obj, T, S)
            keep = (B >= 0) & (B <= B_MAX)
            ax.plot(T[keep], B[keep], color=GREY["rule"], linewidth=0.5, zorder=2)

        mT = float(d["median"]["pred_target"][obj])
        mB = float(d["median"]["pred_background"][obj])
        # clip_on=False and a high zorder: the ε = 0.01 median sits at B = 0.22, which is
        # 1.7 pt above the axis on a 7.2 unit scale, so a 5 pt marker straddles the spine
        # and half of it was drawn underneath.
        ax.plot([mT], [mB], marker="P", markersize=5.2, color=COLOR[obj],
                markeredgecolor="white", markeredgewidth=0.6, zorder=9, clip_on=False)

        # The gradient of THIS objective, not a decoration repeated four times.
        ax.annotate("", xy=ARROW_TO[obj], xytext=ARROW_FROM, xycoords="axes fraction",
                    textcoords="axes fraction", zorder=5,
                    arrowprops=dict(arrowstyle="-|>", linewidth=0.5,
                                    color=STRUCT["arrow"], mutation_scale=5))

        eqn_texts.append(ax.annotate(
            EQN[obj], xy=(0.055, 0.955), xycoords="axes fraction", ha="left", va="top",
            fontsize=SMALL, color=STRUCT["text"], zorder=8, path_effects=HALO_EQN))

        # The setting's own name, in the setting's own colour: the figure's colour key and
        # a direct label on the axes it names.  Round 4 appended "(default)" to the blue
        # one; the default is a fact about the project, so it reads in the legend.
        ax.set_title(SHORT[obj], color=COLOR[obj], fontsize=SMALL, pad=2.5)
        ax.set_xlim(0, T_MAX)
        ax.set_ylim(0, B_MAX)
        ax.set_xticks([0, 3, 6])
        ax.set_yticks([0, 3, 6])

    for ax in axes[1:]:
        ax.set_yticklabels([])
    axes[0].set_ylabel("off-target $B$", fontsize=SMALL, labelpad=1.5)
    # Round 3 labelled the first arrow "higher score".  The note under the row already
    # says what an arrow is, so the label was an encoding the page carried twice; it is
    # the kind of ink the token budget is for.
    return eqn_texts


def check_eqn_clears_cross(axes, eqn_texts, d, rend, pad=1.5):
    """The equation now sits inside the contour field; it may not sit on the data mark.

    One mark of data per axis, and a label that covers it would be the only thing in
    panel a a reader cannot recover from somewhere else on the page.
    """
    for ax, obj, t in zip(axes, ORDER, eqn_texts):
        b = matplotlib.text.Text.get_window_extent(t, rend)
        px, py = ax.transData.transform((float(d["median"]["pred_target"][obj]),
                                         float(d["median"]["pred_background"][obj])))
        assert not (b.x0 - pad < px < b.x1 + pad and b.y0 - pad < py < b.y1 + pad), \
            ("the equation covers the median cross", obj)
    return len(eqn_texts)


# ---------------------------------------------------------------------------
# Panel b.  What each step costs and what it buys, start sequence by start sequence.
# ---------------------------------------------------------------------------


def draw_b(axes, df, d):
    """Three rows on four shared x positions, one line per matched start sequence.

    The 20 start sequences are the same 20 in every arm, and the round-1 version threw
    that away: it pooled all 80 runs into a correlation against the objective score.  The
    score contains T, and the four arms sit in four separated clusters, so that
    correlation measured algebra and grouping.  Joining each start sequence across the
    four settings asks the question the design can actually answer -- does this start
    sequence end with less background under a stronger objective -- and the answer is
    three counts printed at the step they describe.

    Median values and step counts are set in the BODY INK, not in the setting's colour:
    in the sky blue they were unreadable in print, and the colour was an encoding already
    carried twice over, by the x position and by the coloured setting name under the
    bottom row.  The MARKS keep the colour, where tone does not weaken it.

    ROUND 5 TAKES BOTH BACK TO 6 pt.  Round 4 set them at 8 pt to answer a complaint about
    small text, and the author's ruling is that 8 pt is for a panel letter and a header.
    The independent review of the first round-5 render saw the same thing from the other
    side: these numbers printed as large as the panel letters, so the page carried three
    apparent sizes where the house style has two.

    ONE ROUNDING RULE PER QUANTITY, from round 4.  The two log rows print two decimals
    always: ``f"{m:.2f}".rstrip("0")`` turned a median of 4.2999 into "4.3" beside 5.76
    and 1.67, which is three figures beside two and reads as a different precision.  The
    bottom row is a count out of 24 and prints the count, halves included.
    """
    rng = np.random.default_rng(20261025)
    seeds = list(d["pair"]["leak_n"].index)
    xoff = dict(zip(seeds, rng.uniform(-0.13, 0.13, len(seeds))))
    # The bottom row is a COUNT OUT OF 24 and 19 of the 20 target-only runs sit at 24, so
    # the row needs a second jitter or it draws one mark where it has nineteen.  Round 4
    # spread it both ways, +-0.42, and the independent review read dots above the 24 line
    # as counts above the maximum, which is a value that cannot exist.  The jitter is one
    # sided now, the same amplitude downward, so no mark is ever drawn above its own
    # count.  The scale is three ticks, 0, 12 and 24, and the legend gives the amplitude.
    yoff = dict(zip(seeds, rng.uniform(-0.84, 0.0, len(seeds))))

    hot = set(HOT_STYLE)
    guard, step_labels = [], []
    med_labels, dot_pts = [], {}

    for ax, (q, ylab, logy) in zip(axes, B_ROWS):
        w = d["pair"][q]
        dot_pts[ax] = []
        for s in seeds:
            ys = [w.loc[s, o] + (yoff[s] if not logy else 0.0) for o in ORDER]
            xs = [i + xoff[s] for i in range(len(ORDER))]
            # GREY["band"] is a 17% step from paper, not the 10% step of GREY["faint"]:
            # agstyle's own note is that a laser print drops faint, and twenty individual
            # paths are the whole content of this row.
            ax.plot(xs, ys, color=HOT_STYLE[s]["tone"] if s in hot else GREY["band"],
                    linewidth=HOT_LW if s in hot else PLAIN_LW,
                    linestyle=HOT_STYLE[s]["dash"] if s in hot else "-",
                    alpha=1.0, zorder=3 if s in hot else 2)
            if ax is axes[-1]:
                # Every drawn mark on the row the seed labels live on, lines included:
                # a label that lands on a connector hides a digit exactly as one that
                # lands on a point does, and round 2 put "seed 999" on its own connector.
                for k in range(len(ORDER) - 1):
                    t = np.linspace(0, 1, 24)
                    guard += list(zip(xs[k] + t * (xs[k + 1] - xs[k]),
                                      ys[k] + t * (ys[k + 1] - ys[k])))
        for i, obj in enumerate(ORDER):
            v = w[obj].values
            px = [i + xoff[s] for s in seeds]
            py = v + ([yoff[s] for s in seeds] if not logy else 0.0)
            ax.scatter(px, py, s=5.0, color=COLOR[obj], linewidths=0, alpha=0.9, zorder=4)
            dot_pts[ax] += list(zip(px, py))
            if ax is axes[-1]:
                guard += list(zip(px, py))
            m = float(np.median(v))
            ax.plot([i - 0.30, i + 0.30], [m, m], color=COLOR[obj], linewidth=1.6,
                    solid_capstyle="butt", zorder=6)
            med_labels.append((ax, i, ax.annotate(
                f"{m:.2f}" if logy else f"{m:g}",
                xy=(i + 0.33, m), xytext=(0, 0), textcoords="offset points",
                ha="left", va="center", fontsize=SMALL, color=STRUCT["text"],
                zorder=7, annotation_clip=False, bbox=VAL_BOX)))

        if logy:
            ax.set_yscale("log")
            ax.set_ylim(*BY_LIM)
            ax.set_yticks(BY_TICKS)
            ax.set_yticklabels([f"{t:g}" for t in BY_TICKS])
            ax.minorticks_off()
        else:
            # No rule at 24.  Round 4 drew one the full width of the row to mark the
            # ceiling, and the third review read it as a gridline, which the author's
            # ruling removes.  The labelled tick at 24 carries the value, and with the
            # jitter one sided no mark is drawn above it, so the ceiling is visible in
            # the data.
            ax.set_ylim(0.0, 26.0)
            ax.set_yticks([0, 12, 24])
        ax.set_xlim(-0.52, 3.72)
        ax.set_xticks(range(len(ORDER)))
        ax.set_ylabel(ylab, fontsize=SMALL, labelpad=1.5, linespacing=1.25)

        # One label per STEP, centred on the step, instead of one sentence at the left
        # that a reader had to re-pair with the three gaps by counting arrows.
        for i, tri in enumerate(d["steps"][q]):
            step_labels.append(ax.annotate(
                step_text(*tri), xy=(i + 0.5, 1.03), xycoords=("data", "axes fraction"),
                ha="center", va="bottom", fontsize=SMALL, color=STRUCT["text"],
                annotation_clip=False))

    for ax in axes[:-1]:
        ax.set_xticklabels([])
    axes[-1].set_xticklabels([TICK[o] for o in ORDER], fontsize=SMALL, linespacing=1.2)
    for t, o in zip(axes[-1].get_xticklabels(), ORDER):
        t.set_color(COLOR[o])

    # The two runs that ended with EVERY off-target head above half of target.  Their
    # whole path is drawn dark across all three rows in its own dash pattern, and a ring
    # marks where each one ends.
    #
    # ROUND 5: the two names are GONE FROM THE PAGE.  "seed 108" and "seed 999" are a seed,
    # which the ruling takes off every figure, and each name carried a leader and a stroke
    # sample with it -- four pieces of chrome for two words.  The pairing of tone and dash
    # to seed goes to ``legend.md``, and ``rings`` carries the seed, the setting and the
    # drawn position out of here so the legend quotes measured coordinates.
    ax = axes[-1]
    rings = []
    for _, row in d["collapse_rows"].sort_values("seed").iterrows():
        i = ORDER.index(row.objective)
        x = i + xoff[row.seed]
        y = N_OFFTARGET + yoff[row.seed]
        ax.scatter([x], [y], s=34, facecolors="none", edgecolors=COLOR[row.objective],
                   linewidths=0.7, zorder=7)
        guard.append((x, y))
        rings.append((int(row.seed), row.objective, float(x), float(y)))
    return (rings, step_labels, med_labels,
            {k: np.array(v, dtype=float) for k, v in dot_pts.items()},
            np.array(guard, dtype=float), xoff, yoff)


def check_rings(rings, d, xoff, yoff):
    """Each ring sits on the end point of the run the legend names, and on no other.

    Round 4 checked that the two seed LABELS cleared the data.  With the labels gone the
    page keeps only the rings, so the thing worth asserting changed: a ring is now the
    only mark that says WHICH run collapsed, and ``legend.md`` names the two runs from
    this list.  A ring drawn at the wrong seed would put a wrong name in the legend and
    leave the page looking right, which is the failure the old check could not see.

    The row is ``leak_n`` = 24 by definition for a collapsed run, so the y the panel draws
    is 24 plus that seed's jitter.  Both offsets come from the same seeded generator the
    panel plots with, so this re-derives the position rather than reading it back.
    """
    want = {(int(r.seed), r.objective) for _, r in d["collapse_rows"].iterrows()}
    got = {(s, o) for s, o, _, _ in rings}
    assert got == want, ("the rings do not mark the collapsed runs", got, want)
    for s, o, x, y in rings:
        assert abs(x - (ORDER.index(o) + xoff[s])) < 1e-9, ("ring x", s, o, x)
        assert abs(y - (N_OFFTARGET + yoff[s])) < 1e-9, ("ring y", s, o, y)
        assert s in HOT_STYLE, ("a ringed run has no highlighted path", s)
    return len(rings)


def _label_box(t, rend):
    """The extent of what a median value PAINTS, backing included.

    ``Text.get_window_extent`` returns the glyph box and ignores the bbox patch, and the
    patch's own extent is stale until the next draw.  A check that measured the glyphs
    would have passed while the backing erased a run, and the negative control for this
    assert proved exactly that: inflating the pad sixteen-fold changed nothing.  The pad
    is in em, so it re-derives from the font size and the figure dpi.
    """
    b = matplotlib.text.Text.get_window_extent(t, rend)
    if t.get_bbox_patch() is None:
        return b
    g = VAL_PAD * t.get_fontsize() * t.figure.dpi / 72.0
    return matplotlib.transforms.Bbox.from_extents(b.x0 - g, b.y0 - g, b.x1 + g, b.y1 + g)


def _covers(ax, t, pts, rend, pad=0.5):
    """Does what *t* paints cover any of *pts*, given in data coordinates?"""
    if not len(pts):
        return False
    b = _label_box(t, rend)
    disp = ax.transData.transform(pts)
    return bool(((disp[:, 0] > b.x0 - pad) & (disp[:, 0] < b.x1 + pad)
                 & (disp[:, 1] > b.y0 - pad) & (disp[:, 1] < b.y1 + pad)).any())


#: Where a median value may sit, relative to its own median bar: (data x offset,
#: horizontal alignment).  Right of the bar first, then left.  Both keep the value on the
#: bar's own baseline, which is what says which bar it belongs to; an earlier version
#: offered vertical spots as well and the first label that took one landed in the row of
#: paired step counts above the panel.
MED_SPOTS = [(0.33, "left"), (-0.33, "right")]


def place_median_labels(med_labels, dot_pts, rend):
    """Keep each median value's paper backing off the plotted points.

    The backing erases a rectangle, which is what makes the value legible where a dark
    path crosses it, and is also the one way this label can destroy data.  Each value
    takes the first spot beside its own bar that covers no point and collides with no
    value already placed in its row.  ``check_median_labels`` asserts the outcome.
    """
    moved, placed = [], {}
    for ax, i, t in med_labels:
        row = placed.setdefault(ax, [])
        for k, (dx, ha) in enumerate(MED_SPOTS):
            t.xy = (i + dx, t.xy[1])
            t.set_ha(ha)
            b = _label_box(t, rend)
            if not _covers(ax, t, dot_pts[ax], rend) and not any(
                    b.overlaps(o) for o in row):
                if k:
                    moved.append(f"{t.get_text()} to the left of its bar")
                break
        row.append(_label_box(t, rend))
    return moved


def check_median_labels(med_labels, dot_pts, rend):
    """No median value hides a run, and no two of them in a row touch."""
    bad = [t.get_text() for ax, _, t in med_labels if _covers(ax, t, dot_pts[ax], rend)]
    assert not bad, ("a median value's backing covers a plotted run", bad)
    by_ax = {}
    for ax, _, t in med_labels:
        by_ax.setdefault(ax, []).append(_label_box(t, rend))
    for ax, boxes in by_ax.items():
        for a in range(len(boxes)):
            for b in range(a + 1, len(boxes)):
                assert not boxes[a].overlaps(boxes[b]), \
                    ("two median values overlap", ax.get_ylabel().splitlines()[0])
    return len(med_labels)


def check_step_labels(labels, rend, n_rows, n_steps=3):
    """The gap between two step labels must beat the gap inside one.

    Each label is three count-symbol pairs.  Round 4 asked only that two labels not touch,
    at 1 pt, and the third review of the restyle read the nine labels of a row as one run
    of numbers: the separation between "0 up" and the next "20 down" was the separation
    inside a label.  The rule is the one the page uses between panels, applied to type.
    """
    assert len(labels) == n_rows * n_steps, len(labels)
    probe = labels[0].figure.text(0, 0, STEP_SEP, fontsize=labels[0].get_fontsize())
    inner = probe.get_window_extent(rend).width
    probe.remove()
    boxes = [matplotlib.text.Text.get_window_extent(t, rend) for t in labels]
    worst = None
    for r in range(n_rows):
        row = boxes[r * n_steps:(r + 1) * n_steps]
        for i in range(len(row) - 1):
            gap = row[i + 1].x0 - row[i].x1
            worst = gap if worst is None else min(worst, gap)
            # 1.5, not "merely wider": the point is a margin a reader sees, and a count
            # that grows a digit narrows this gap.  Measured at 1.65 on this render.
            assert gap > 1.5 * inner, \
                ("two step labels sit closer than the groups inside one",
                 labels[r * n_steps + i].get_text(), round(gap, 1), round(inner, 1))
    return {"n": len(labels), "inner_pt": round(inner * 72 / labels[0].figure.dpi, 2),
            "min_between_pt": round(worst * 72 / labels[0].figure.dpi, 2)}


# ---------------------------------------------------------------------------
# Panel c.  Where the residual leak sits.
# ---------------------------------------------------------------------------


def draw_c(ax, d):
    """Median across the 20 starts of (head prediction / target prediction).

    All 80 runs are used for the three settings drawn.  The version this replaces drew
    five hand-picked exemplars per arm, which is why "deliberately selected" was a
    standing limitation of this figure.  It is not one any more.

    THREE SETTINGS, NOT FOUR, from round 4.  The reviewer could not tell a coincident blue
    and sky pair from one occluding the other below neural crest, and the measurement says
    they coincide: ``d["c_eps_gap"]`` is the largest difference between the two log-gap
    settings over all 24 off-target heads, and it is smaller than two marker widths.
    Drawing the fourth series asserted a separation that is not in the data.  The page
    prints the bound instead, which is the same thing panel a does for the two fans.

    Each setting takes a fixed vertical offset inside its row, so two dots at the same x
    read as two dots and not as one.  At the target head all three are exactly 1.0, and
    that row shows the convention with nothing else in it.
    """
    med, names = d["frac_med"], d["c_order"]
    n = len(names)
    y = {nm: n - 1 - i for i, nm in enumerate(names)}

    # The reference line carries its own value as text, set ALONG the line: every row of
    # this panel has a dot on both sides of 0.5, so a horizontal label lands on data.
    # It names WHOSE half, as panel b's bottom row does: these are ratios of predictions,
    # and "half of target" on its own invites reading it as half the biological level.
    ax.axvline(RULE, color=GREY["rule"], linewidth=0.4, linestyle=(0, (2.5, 2)), zorder=1)
    # The line's VALUE is already on the x axis, at the 0.5 tick, and its MEANING is in
    # the text under the panel.  A rotated label beside it was tried at both ends of the
    # column and neither end is free: the 0.5 line passes through a mark or a connector in
    # every band of rows but four, and the label is five rows tall.  So the line carries
    # its value on the axis, which is what a reference line is supposed to do, and nothing
    # is set sideways inside the data field.

    for nm in names:
        if nm == TARGET_CT:
            continue
        a, b = med.loc["target_only", nm], med.loc[DEFAULT_OBJ, nm]
        # 1.1 pt, up from 0.9: the review called the connectors delicate at print size,
        # and 24 of them run the width of the panel in the palest grey agstyle will put
        # on paper.  The tone is unchanged, because the connector must stay under the
        # three dots it joins.
        ax.plot([b, a], [y[nm] + C_OFF[DEFAULT_OBJ], y[nm] + C_OFF["target_only"]],
                color=GREY["band"], linewidth=1.1, zorder=2)
    # The white ring is what lets a stack of three read as three at the target head, where
    # all three sit at 1.00.  The offset that separates them halved in round 5, so the ring
    # carries more of that job: 0.45 pt, up from 0.35.
    for obj in C_ORDER:
        ax.scatter(med.loc[obj, names].values, [y[nm] + C_OFF[obj] for nm in names], s=11,
                   facecolors=COLOR[obj], edgecolors="white", linewidths=0.45,
                   zorder=5 if obj == DEFAULT_OBJ else 4)

    ax.set_yticks([y[nm] for nm in names])
    ax.set_yticklabels(names, fontsize=SMALL)
    # ROUND 5: the target head's name is in the body ink.  Round 4 set it in the blue of
    # ``log-gap ε = 0.1``, which gave that hue a second meaning on the same sheet; the
    # rule under the row already says the row is apart from the 24 off-targets.
    ax.axhline(y[TARGET_CT] - 0.62, color=GREY["rule"], linewidth=0.4, zorder=1)
    # ROUND 5: "1.00 by construction" is gone from the panel and is in ``legend.md``.  It
    # was a definition of the top row, the rule above that row already separates it from
    # the 24 off-targets, and the three dots on it are visibly stacked at 1.
    ax.set_ylim(-0.9, n - 0.2)
    ax.set_xlim(-0.04, 1.12)
    ax.set_xticks([0, 0.5, 1.0])
    ax.set_xticklabels(["0", "0.5", "1"])
    # Round 4 had no x label here and named the quantity in a sentence under the panel.
    # With that sentence in the legend the axis has to carry its own name, so it does:
    # three tokens, and the legend says what the median is taken over.
    ax.set_xlabel("median head ÷ target", fontsize=SMALL, labelpad=1.5)


# ---------------------------------------------------------------------------
# Page invariants, measured on the rendered page
# ---------------------------------------------------------------------------


def _count_words(s):
    """Words of prose in *s*: a token needs two letters.  ``T``, ``B`` and ``ε`` are
    variable names the page must print, not prose a reader can be spared."""
    return sum(1 for w in s.replace("\n", " ").split()
               if sum(c.isalpha() for c in w) >= 2)


def _count_tokens(s):
    """Everything a reader's eye lands on: any token carrying a letter or a digit."""
    return sum(1 for w in s.replace("\n", " ").split()
               if any(c.isalnum() for c in w))


def page_tokens(fig):
    """Tokens on the rendered page, over EVERY visible text artist.

    Round 2 counted neither tick labels nor any token under two letters, reported 363,
    and a reviewer counting the same page by eye reached about 650.  The 25 head names,
    the four setting names, every axis numeral, every median value and T, B, S and ε all
    fell through the old filter, and they are most of what this page asks a reader to
    read.  Mathtext is counted as one token per artist: ``$S = \\ln\\frac{T+0.1}{B+0.1}$``
    is one expression, not seven words.
    """
    n = 0
    for t in fig.findobj(matplotlib.text.Text):
        s = t.get_text().strip()
        if not s or not t.get_visible():
            continue
        n += 1 if s.startswith("$") else _count_tokens(s)
    return n


def check_page(fig, texts, y_end, geom):
    """Width, type floor, margins, both budgets, panel a's aspect, and page height."""
    assert abs(W * 25.4 - 170.0) < 0.05, W
    sizes = [t.get_fontsize() for t in texts]
    assert min(sizes) >= 6.0, ("type below the 6 pt floor", sorted(set(sizes))[:3])

    rend = fig.canvas.get_renderer()
    over = [t.get_text()[:44] for t in texts
            if (b := t.get_window_extent(rend)).width > 0
            and (b.x1 > fig.bbox.x1 + 0.5 or b.x0 < -0.5)]
    assert not over, ("text runs off the page", over)

    # Panel a's claim is that the simple gap's contours are diagonals of slope 1.  They
    # are drawn at slope 1 only if the axes box has the aspect of the data box; at round
    # 2's 1.18 x 0.95 they printed at 50.5 degrees and the panel asserted nothing.
    assert abs(geom["a_w"] / geom["a_h"] - T_MAX / B_MAX) < 0.005, geom

    # Both budgets are real constraints, not formalities.  When one fires, cut a sentence
    # that earns less -- never raise the budget.
    prose = sum(_count_words(s) for s in _PROSE)
    assert prose <= PROSE_BUDGET, ("running prose over budget", prose, PROSE_BUDGET)
    tokens = page_tokens(fig)
    assert tokens <= TOKEN_BUDGET, ("on-page tokens over budget", tokens, TOKEN_BUDGET)
    assert 0.06 < H - y_end < 0.30, ("page height does not fit the content", y_end, H)
    return prose, tokens, min(sizes)


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------


def main():
    font = apply()
    df, ct_names, off, checks = load_and_check()
    d = derive(df, ct_names)
    checks["arrow_clearances_checked"] = check_arrow_clears_median(d)
    checks["panel_c_row_separation"] = check_c_rows()

    fig = plt.figure(figsize=(W, H))
    X = 0.50

    # --- panel a ------------------------------------------------------------------
    # ROUND 5, THE AUTHOR'S RESTYLE.  Everything that stood above this panel is gone: the
    # figure title, the five-entry metadata block, the scaffold rule and the panel's own
    # sentence.  That is 1.75 in of page, and it is all in ``legend.md`` verbatim.
    #
    # The room goes to the four mini-axes.  Round 4 drew them 0.83 x 0.78 in with 0.71 in
    # of white between them, so the white INSIDE panel a was wider than the gap between
    # panels and a reader could not see where the panel ended.  They are 1.28 x 1.20 in
    # now with 0.17 in between, which is the hierarchy the right way round and is also
    # what the author asked for on this figure in October: plot areas near square, placed
    # without being made to line up with the column below.  The aspect is not free -- a
    # slope-1 contour prints at 45 degrees only at the aspect of the data box -- so square
    # here means 1.069 : 1 and ``check_page`` still asserts it.
    a_top = 0.17
    panel_letter(fig, "a", X / W, 1 - a_top / H)
    a_x0, a_xend, a_gap = 0.92, 6.51, 0.16
    a_w = (a_xend - a_x0 - (len(ORDER) - 1) * a_gap) / len(ORDER)
    a_h = a_w * B_MAX / T_MAX                 # slope-1 contours must print at 45 degrees
    a_y = a_top + 0.19                        # the name only; the equation is inside
    a_x = [a_x0 + i * (a_w + a_gap) for i in range(len(ORDER))]
    axes_a = [ax_at(fig, x, a_y, a_w, a_h, frame=True) for x in a_x]
    eqn_texts = draw_a(axes_a, d)
    ftext(fig, (a_x[0] + a_x[-1] + a_w) / 2, a_y + a_h + 0.15,
          "target activity $T$", pt=SMALL, color=STRUCT["text"], ha="center")
    a_end = a_y + a_h + 0.27

    # --- panels b and c -----------------------------------------------------------
    # The row gap is the house 2.5 to 3.9 mm, measured from the bottom of panel a's axis
    # label to the top of panel b's step counts.
    row = a_end + 0.10
    # The first round-5 render put panel b's axes at 1.30 in while panel a's began at
    # 0.86, and the review measured the cost: b's left gutter held 0.4 in of nothing while
    # panel c's 75 dots were squeezed into a 1.04 in column.  Round 4 needed that gutter
    # for three two-line axis labels; the labels are one line of a name now, so the gutter
    # goes back to the two panels that plot.  Panel b gains 0.21 in and panel c 0.27 in,
    # and panel b's axes start where panel a's do.
    b_x, b_w, b_h, b_gap = 0.92, 2.95, 0.90, 0.15
    c_letter_x, c_names_x, c_x, c_w = 4.05, 4.16, 5.30, 1.21

    panel_letter(fig, "b", X / W, 1 - row / H)
    # Panel c's letter stands left of the HEAD NAMES, not left of its axes.  The names are
    # panel c's leftmost ink and they run past the axes' own left edge, so a letter placed
    # off the axes sat inside the name block: a reader walking in from panel b met a head
    # name before the letter, and the checker measured the gap between the two panels as
    # zero because there was none.
    letter_c = panel_letter(fig, "c", c_letter_x / W, 1 - row / H)

    r2 = row + 0.30

    # Panel c's key, on its own line directly above its rows.  The figure's colour key is
    # panel b's four x labels, which sit at the bottom left of the sheet while panel c is
    # at the top right; the independent review had to go back for it.  Set as the names
    # themselves in their own colours, which is the same idiom as those x labels and
    # needs no swatch, no box and no second vocabulary.  The dropped setting is named
    # under the panel, with its measured bound.
    kx = c_names_x
    for obj in C_ORDER:
        ftext(fig, kx, r2 - 0.155, SHORT[obj], pt=SMALL, color=COLOR[obj])
        kx += _w(fig, SHORT[obj], SMALL) + 0.13
    assert kx - 0.13 <= c_x + c_w + 0.02, ("panel c's key overruns the panel", kx)

    axes_b = [ax_at(fig, b_x, r2 + i * (b_h + b_gap), b_w, b_h, frame=True)
              for i in range(len(B_ROWS))]
    for ax in axes_b[:-1]:
        tidy(ax, keep=("left",))
    (rings, step_labels, med_labels,
     dot_pts, guard_pts, xoff, yoff) = draw_b(axes_b, df, d)
    b_end = r2 + len(B_ROWS) * b_h + (len(B_ROWS) - 1) * b_gap

    c_h = b_end - r2
    ax_c = ax_at(fig, c_x, r2, c_w, c_h, frame=True)
    tidy(ax_c, keep=("bottom",))
    ax_c.tick_params(left=False, labelleft=True, pad=1.5)
    draw_c(ax_c, d)

    # The page ends at panel b's two-line x tick labels.  Round 4 ran two notes and a
    # TO VERIFY block under here, 0.9 in of page; both notes and all three TO VERIFY
    # items are in ``legend.md``, and the third of them is in SUMMARY.md as well.
    y = b_end + 0.22

    fig.canvas.draw()
    rend = fig.canvas.get_renderer()
    checks["median_labels_moved"] = place_median_labels(med_labels, dot_pts, rend)
    if checks["median_labels_moved"]:
        fig.canvas.draw()
        rend = fig.canvas.get_renderer()

    # --- invariants, measured on the rendered page --------------------------------
    texts = [t for t in fig.findobj(matplotlib.text.Text)
             if t.get_text().strip() and t.get_visible()]
    prose, tokens, min_pt = check_page(fig, texts, y, dict(a_w=a_w, a_h=a_h))

    checks["equation_clearances_checked"] = check_eqn_clears_cross(
        axes_a, eqn_texts, d, rend)
    n_rings = check_rings(rings, d, xoff, yoff)
    assert len(guard_pts) > len(ORDER) * N_START, len(guard_pts)
    step_label_geom = check_step_labels(step_labels, rend, len(B_ROWS))
    n_med_labels = check_median_labels(med_labels, dot_pts, rend)

    # Every arm must have drawn all 20 of its start sequences in every row of b.  An
    # assertion on the FRAME would not have caught a plotting bug that dropped points.
    for ax, (q, _, _) in zip(axes_b, B_ROWS):
        drawn = sum(len(c.get_offsets()) for c in ax.collections)
        assert drawn == len(ORDER) * N_START + n_rings * (ax is axes_b[-1]), (q, drawn)

    # Panel c must draw one dot per head per drawn setting, and no more.  Dropping the
    # fourth series is a DECISION, so the count that follows from it is checked.
    c_drawn = sum(len(c.get_offsets()) for c in ax_c.collections)
    assert c_drawn == len(C_ORDER) * (N_OFFTARGET + 1), c_drawn

    # Panel c's name column must clear panel b.  It grew into b once already, when
    # "(target)" was part of a tick label instead of a mark inside the panel.
    # Round 4 asked only that the two panels not touch, and the checker then measured the
    # column gap at 0.0 mm because panel b's median values reach past its axes.  The gap
    # is measured between the two panels' INK now, and it has a house range rather than a
    # floor: under 4.2 mm the two panels read as one, over 8.1 mm the sheet falls apart.
    b_right = max(t.get_window_extent(rend).x1 for _, _, t in med_labels)
    b_right = max(b_right, max(ax.get_window_extent(rend).x1 for ax in axes_b))
    c_left = min([t.get_window_extent(rend).x0 for t in ax_c.get_yticklabels()]
                 + [letter_c.get_window_extent(rend).x0])
    col_gap_mm = (c_left - b_right) / fig.dpi * 25.4
    assert 4.2 <= col_gap_mm <= 8.1, ("the b-to-c column gap is outside the house range",
                                      round(col_gap_mm, 2))
    checks["column_gap_b_to_c_mm"] = round(col_gap_mm, 2)

    # The letter is panel c's leftmost ink, head names included.  The widest name is the
    # thing that moves when the data move, so this is measured and not assumed: the first
    # round-5 render placed the letter from an eyeballed name width and the longest name
    # ran 0.9 mm past it.
    lc = letter_c.get_window_extent(rend)
    names_left = min(t.get_window_extent(rend).x0 for t in ax_c.get_yticklabels())
    assert lc.x1 < names_left, ("a head name stands left of panel c's letter",
                                round((names_left - lc.x1) / fig.dpi * 25.4, 2))
    checks["panel_c_letter_to_names_mm"] = round(
        (names_left - lc.x1) / fig.dpi * 25.4, 2)

    # Panel b is the evidence and round 2 gave it a tenth of the sheet.  The floor is a
    # measurement of that complaint, not a target: if a future edit steals panel b's room
    # for another paragraph, this fires instead of the reviewer.
    b_frac = (b_w * (b_end - r2)) / (W * H)
    assert b_frac > 0.15, ("panel b has lost its share of the page", round(b_frac, 4))

    out = save_all(fig, OUT)
    pd.concat([d["median_e01"].rename("median_log_gap_eps0.1"),
               d["median_e001"].rename("median_log_gap_eps0.01"),
               d["sd_e01"].rename("sd_log_gap_eps0.1"),
               d["collapse_n"].rename("runs_at_24of24_of_20"),
               df.groupby("objective")[["pred_target", "pred_background", "leak_n"]]
                 .median().reindex(ORDER)], axis=1).to_csv(ROOT / "data/summary_rederived.csv")
    d["frac_med"].T.loc[d["c_order"]].to_csv(ROOT / "data/panel_c_median_fraction.csv")

    report = dict(checks, figure="SI-01", width_mm=round(W * 25.4, 2),
                  height_mm=round(H * 25.4, 2), font=font, min_font_pt=min_pt,
                  n_text_artists=len(texts), on_page_tokens=tokens, prose_words=prose,
                  token_budget=TOKEN_BUDGET, prose_budget=PROSE_BUDGET,
                  panel_b_page_fraction=round(b_frac, 4),
                  panel_a_axes_in=[round(a_w, 4), round(a_h, 4)],
                  panel_b_axes_in=[round(b_w, 4), round(b_end - r2, 4)],
                  step_labels_checked=step_label_geom,
                  median_labels_checked=n_med_labels,
                  highlighted_path_tones=checks["path_tones"],
                  footer_bottom_in=round(y, 3),
                  panel_c_settings_drawn=C_ORDER,
                  panel_c_setting_not_drawn=C_DROPPED,
                  panel_c_max_eps_gap=round(d["c_eps_gap"], 4),
                  panel_c_median_eps_gap=round(d["c_eps_gap_median"], 4),
                  panel_c_max_eps_gap_head=d["c_eps_gap_head"],
                  panel_c_heads_above_half=d["c_above"],
                  panel_c_all_above_are_neural=bool(d["c_all_neural"]),
                  panel_c_title=d["c_title"],
                  paired_steps_lower_tied_higher={k: v for k, v in d["steps"].items()},
                  rank_stable_across_epsilon=bool(d["rank_stable"]),
                  median_log_gap_eps0_1=d["median_e01"].round(4).to_dict(),
                  median_log_gap_eps0_01=d["median_e001"].round(4).to_dict(),
                  sd_log_gap_eps0_1=d["sd_e01"].round(4).to_dict(),
                  median_background=d["median"]["pred_background"].round(4).to_dict(),
                  median_target=d["median"]["pred_target"].round(4).to_dict(),
                  median_leaking_heads=d["median"]["leak_n"].to_dict(),
                  collapsed_runs=d["collapse_n"].to_dict(),
                  outputs={k: str(v) for k, v in out.items()})
    (ROOT / "style_verification.json").write_text(json.dumps(report, indent=2) + "\n")
    plt.close(fig)

    print(f"font {font}   page {W*25.4:.1f} x {H*25.4:.1f} mm   min type {min_pt:.1f} pt   "
          f"texts {len(texts)}   prose {prose}/{PROSE_BUDGET}   tokens {tokens}/{TOKEN_BUDGET}   "
          f"footer ends {y:.2f} in   panel b {b_frac*100:.1f}% of page")
    print("median B :", d["median"]["pred_background"].round(4).to_dict())
    print("median T :", d["median"]["pred_target"].round(4).to_dict())
    print("median leaking heads:", d["median"]["leak_n"].to_dict())
    print("paired steps (lower, tied, higher):", d["steps"])
    print("median log-gap, eval ε=0.1 :", d["median_e01"].round(3).to_dict())
    print("median log-gap, eval ε=0.01:", d["median_e001"].round(3).to_dict())
    print("ranking stable across evaluation ε:", d["rank_stable"],
          " best:", d["best_e01"], "/", d["best_e001"])
    print("runs at 24/24:", d["collapse_n"].to_dict())
    print("contour levels round-tripped:", checks["contour_levels_checked"],
          " widest fan gap in B:", checks["widest_fan_gap_in_B"])
    print(f"panel c: drew {C_ORDER}; dropped {C_DROPPED}, max gap "
          f"{d['c_eps_gap']:.4f} at {d['c_eps_gap_head']}, median gap "
          f"{d['c_eps_gap_median']:.4f}")
    print("panel c heads above half of target under the default:", d["c_above"],
          " all neural:", d["c_all_neural"])
    print("wrote:", ", ".join(str(v) for v in out.values()))


if __name__ == "__main__":
    main()
