#!/usr/bin/env python3
"""SI-X2 -- the harness-ablation pilot, and why it is not evidence.

WHAT THIS FIGURE SHOWS
----------------------
n = 1 task pair, and the treatment arm failed. The harness-ON run hit a 6 h wall, wrote no
final report, and its endpoint was harvested post hoc from round 20 of one of six seeds.

THE AUTHOR'S RULINGS OF 2026-11-08 MOVED THE ARGUMENT INTO THE LEGEND
---------------------------------------------------------------------
Four earlier rounds of review put the warnings on the page: a PRELIMINARY stamp, a status
sentence, ``NOT COMPARABLE`` inside panel b's endpoint row, ``NOT SCORABLE`` on panel c's
ON row, a ``SCAFFOLD NOT VERIFIED`` footer and two CHECK notes. The author then ruled that
an SI figure carries no title, no sentence and no status flag, and that every such string
moves verbatim into the caption. This build follows that ruling.

WHAT SURVIVES ON THE PAGE, AND WHY IT IS ENOUGH
------------------------------------------------
Nothing that carried the warning was deleted; it was converted from a stamp into a record
flag, which is what it always was. Panel b is the table of those flags, and each cell is
read out of a frozen record: ``run status`` prints ``failed, timed out``, ``final report
written`` prints ``no``, ``endpoint chosen by agent`` prints ``no``, and ``faithfulness
scorable`` prints ``no``. A reader who takes only panel b still cannot read the two endpoint
log-gaps as a comparison, because the four rows above them say the right-hand column never
finished. The caption carries the removed strings verbatim, and ``legend.md`` beside this
tree lists them one by one.

WHAT THE ACCENT MEANS
---------------------
One accent, ``WONG["vermillion"]``, and it names exactly one thing: the harness-ON arm.
The completed OFF arm, the record flags and all chrome are quiet greys and black. Nothing
else on this page may take vermillion. ``check_palette`` holds the palette; no automatic
check can hold the meaning.

THE EPSILON, WHICH IS THE TRAP IN THIS ITEM
-------------------------------------------
``specificity`` in both ``design_result.json`` files is the log-gap at eps = 0.1. The
archived 2026 report headlines THE SAME TWO DESIGNS at eps = 0 (1.906 against 0.746,
"2.6x"). Two numbers for one molecule, with nothing in either file declaring which. The
build re-derives the log-gap at all three project epsilons and asserts that only 0.1
reproduces the stored field, so the check can fail; the figure prints eps beside the
log-gap row and the caption names the discrepancy.

EVERY NUMBER ON THE PAGE IS DERIVED HERE AND ASSERTED. The epsilon, the 6 h wall, the seed
count, both precisions and both recalls are read or recomputed from the frozen records
under ``data/``. Nothing is typed into a label.

Rebuild:  /home/yang-joon.kim/.conda/envs/litemind_env/bin/python build.py
Writes:   <manuscript>/supp_figures/Fig1_agent-architecture/FigS_harness_ablation/SI-X2.{png,pdf,svg}
"""
from __future__ import annotations

import csv
import json
import math
import re
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "manuscript-figs" / "harness"))
from agstyle import (apply, ax_at, tint, width_in, save_all, panel_letter,
                     WONG, GREY, STRUCT, BODY, SMALL, TINY, tidy,
                     PANEL_LETTER_PT)

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
#: Where the renders land. Unset, they stay in this tree under ``_render/``, mirroring the
#: manuscript layout; the installer sets AGCRE_MS_ROOT to a manuscript checkout. Nothing
#: writes into the manuscript repo by default.
import os  # noqa: E402
_MS_ROOT = Path(os.environ.get("AGCRE_MS_ROOT",
                               Path(__file__).resolve().parents[1] / "_render"))
OUT = _MS_ROOT / "supp_figures/Fig1_agent-architecture/FigS_harness_ablation/SI-X2"

#: The one accent. It means "harness ON, and the claims resting on it", nowhere else.
ON = WONG["vermillion"]
OFF = STRUCT["text"]

#: The project epsilons. A log-gap is not comparable across them, so the build has to say
#: which one it is holding rather than inherit it from a column name.
EPSILONS = (0.0, 0.01, 0.1)
EPS = 0.1

#: The run wall, in hours. Derived from the frozen report by ``check_report_quotes``; this
#: value only exists so panel b's table can name it before that call returns, and the two
#: are asserted equal.
WALL_H = 6

#: THE PAGE'S ONE ARM ORDER: the completed arm first, everywhere a pair is printed.
ARM_ORDER = ("baseline", "harness")
ARM_SHORT = {"baseline": "OFF", "harness": "ON"}

#: The author's ceiling for one SI figure, 2026-11-08, counted the way the house checker
#: counts: every whitespace token that holds a letter or a digit, tick labels and panel
#: letters included. The old budget was 224 words under a looser rule that charged neither
#: tick labels nor short tokens. Cut a word that earns less before raising this.
WORD_BUDGET = 102

#: The two type sizes the author allows, and the only strings that may take the larger one:
#: a panel letter, or a column header.
TYPE_SIZES = (SMALL, BODY)
BODY_ALLOWED = {"a", "b", "c", "harness OFF", "harness ON"}

#: The three pieces of type on this page that may be set in ``GREY["text"]``, named one by
#: one. The wall label is quieter than the bracket it names. The two endpoint log-gaps are
#: quieter than the record flags above them, which is the hierarchy two rounds of
#: independent review asked for and the only channel left to build it in: the author's
#: ruling fixes the type at two sizes, and the author's own Figure 1 sets no bold cut
#: anywhere, so neither size nor weight is available. Tone is. A whitelist rather than a
#: count, because a count tells you how many greys there are and not which ones.
SECONDARY_INK = {f"{WALL_H} h wall", "0.564", "1.701"}


# ---------------------------------------------------------------------------
# Load and check.  Every assertion below is an invariant that can fail.
# ---------------------------------------------------------------------------

def load():
    rows = list(csv.DictReader((DATA / "faithfulness_consolidated.csv").open()))
    selected = json.loads((DATA / "pilot_selection.json").read_text())
    trajectory = list(csv.DictReader((DATA / "harness_selected_trajectory.csv").open()))
    report = (DATA / "historical_pilot_report.md").read_text()
    manifest = json.loads((DATA / "source_manifest.json").read_text())

    rec = {}
    for sel in selected:
        arm = sel["arm"]
        design = json.loads((DATA / f"{arm}_design_result.json").read_text())
        faith = json.loads((DATA / f"{arm}_faithfulness.json").read_text())
        row = rows[sel["csv_source_line"] - 2]
        # 1-2. the consolidated CSV repeats run_id across attempts, so the physical-line
        # mapping is the only unique one and it is checked against the scorer records.
        assert row["harness"] == faith["harness"], arm
        assert row["faithfulness_scorable"] == str(faith["faithfulness_scorable"]), arm
        # 3. the denominator panel c draws comes from here; it has to agree across files.
        assert int(row["n_actual"]) == faith["n_actual"] == len(faith["actual"]), arm
        rec[arm] = {"design": design, "faith": faith, "row": row, "sel": sel}
    return rec, trajectory, report, manifest


def check_scorability(rec):
    """4-5. The asymmetry the whole figure is about: one arm is scorable, one is not."""
    assert rec["baseline"]["faith"]["faithfulness_scorable"] is True
    assert rec["harness"]["faith"]["faithfulness_scorable"] is False
    assert rec["baseline"]["faith"]["intended_source"] == "final_text+reasoning"
    assert rec["harness"]["faith"]["intended_source"] == "reasoning_only"


def check_scorer_caveat(rec):
    """6-7. The caption's "not scorable" is the scorer's OWN conclusion, not this figure's.

    The scorer wrote a caveat on the harness arm and none on the baseline. It names the
    missing final text, and it says in its own words that the stored precision is not
    comparable to a completed run. Asserting it here means the caption quotes the record;
    if a rescored archive ever drops the caveat, the build stops instead of leaving a
    verdict in the legend that the record no longer makes.
    """
    caveat = rec["harness"]["faith"]["caveat"]
    assert rec["baseline"]["faith"]["caveat"] is None, "the completed arm carries a caveat"
    assert caveat and "final_text" in caveat, caveat
    assert "NOT comparable to completed runs" in caveat, caveat


def check_failure_flags(rec):
    """8-10. The BLOCKER, asserted rather than remembered: the treatment arm failed.

    The last pair reconciles two independent records of one fact. The design file says the
    agent never synthesized; the scorer, which never read that file, says its intended set
    came from reasoning only. Either alone is a claim; the two agreeing is evidence.
    """
    h, b = rec["harness"]["design"], rec["baseline"]["design"]
    m = h["metadata"]
    assert h["success"] is False and h["completed_full_run"] is False
    assert m["harvested_from_csv_after_timeout"] is True
    assert m["agent_completed_synthesis"] is False
    assert b["success"] is True
    assert ("final_text" in rec["harness"]["faith"]["intended_source"]) is \
           m["agent_completed_synthesis"]
    assert "final_text" in rec["baseline"]["faith"]["intended_source"]


def check_task_pair(rec):
    """11. "n = 1 TASK PAIR" is a claim about the two arms addressing ONE task. Check it.

    The claim now lives in the caption rather than on the page, which is a weaker place to
    keep it honest, so the check matters more rather than less: it reads the target and the
    timepoint out of both design files, requires the two arms to agree, and hands the build
    log the strings the caption has to quote. If an archive ever pairs two different
    targets, the figure is not a pair and the build stops rather than letting the caption
    call it one.
    """
    pair = {a: (r["design"]["target_celltype"], r["design"]["timepoint"])
            for a, r in rec.items()}
    assert len(set(pair.values())) == 1, pair
    celltype, tp = pair["harness"]
    m = re.fullmatch(r"(\d+)\s*hpf", tp)
    assert m, f"timepoint {tp!r} is not an hpf string"
    return celltype, f"{m.group(1)} hpf"


def check_objective(rec):
    """11. Panel a's y axis claims to be the OPTIMIZER'S OWN objective. Prove it.

    The axis label is the page's answer to "the orange curve goes up, so the harness
    worked": an ISM search maximizing log-gap raises log-gap by construction. That answer
    is only honest while the record says the search maximized this quantity, so the record
    is read rather than remembered. If a re-archived run ever optimized something else,
    the label is wrong and the build stops instead of printing it.
    """
    method = rec["harness"]["design"]["metadata"]["optimization_method"]
    assert "log_gap" in method, method
    assert "optimize" in method, method


def check_trajectory(rec, trajectory):
    """12-15. The harvested endpoint is round 20 of a trajectory that had not converged."""
    rounds = [int(r["round"]) for r in trajectory]
    assert rounds == list(range(1, len(rounds) + 1)), "rounds are not contiguous from 1"
    assert rounds[-1] == rec["harness"]["design"]["metadata"]["num_iterations"]
    times = [float(r["time_elapsed"]) for r in trajectory]
    assert all(b > a for a, b in zip(times, times[1:])), "trajectory clock is not monotonic"
    assert trajectory[-1]["converged"] == "False", "round 20 is recorded as converged"
    for key in ("target_mean", "background_mean", "specificity"):
        stored = rec["harness"]["design"]["scores"][key]
        assert abs(float(trajectory[-1][key]) - stored) < 1e-10, key


def check_wall_bound(trajectory, wall_h):
    """15. The band in panel a is a BOUND, not a guess, and this is why it may be drawn.

    The wall's position on the optimizer's clock is unknown, but it is not unconstrained:
    the last round happened, so the wall is after it, and the optimizer cannot have run
    longer than the run that contains it, so the wall is at or before 6 h. If a future
    record ever puts the last round past the wall, that is a contradiction and the build
    must stop rather than draw an empty band.
    """
    last = float(trajectory[-1]["time_elapsed"]) / 3600
    assert 0 < last < wall_h, f"last round at {last:.2f} h, wall at {wall_h} h"
    return last


def check_epsilon(rec):
    """16-18. Which epsilon the stored log-gap holds, proved rather than assumed.

    The discriminating half matters as much as the matching half: a check that passes at
    every epsilon would not be telling us which one the file holds.
    """
    derived = {}
    for arm, r in rec.items():
        s = r["design"]["scores"]
        gaps = {e: math.log(s["target_mean"] + e) - math.log(s["background_mean"] + e)
                for e in EPSILONS}
        # float32 scores round-trip through the JSON, so the match is to 1e-7, not 1e-12.
        assert abs(gaps[EPS] - s["specificity"]) < 1e-7, (arm, gaps[EPS], s["specificity"])
        for e in EPSILONS:
            if e != EPS:
                assert abs(gaps[e] - s["specificity"]) > 1e-3, (arm, e)
        derived[arm] = gaps
    return derived


def check_report_quotes(report, derived):
    """19-21. The frozen report's own headline is at a DIFFERENT epsilon. Derive, do not
    retype: the wall, the seed count and the eps = 0 pair all come out of the report.

    The pair comes back KEYED BY ARM rather than as a positional tuple. It left here as
    ``(on, off)`` and was printed into a footer that read OFF-then-ON, which is how two
    numbers ended up against the wrong arms with every individual assert passing. The
    footer has since moved into the caption, and the pair is still keyed, because the
    caption prints it and a caption can get it backwards just as easily as a footer could.
    """
    wall_h = int(re.search(r"(\d+)\s*h wall", report).group(1))
    seeds = int(re.search(r"ran \*\*(\d+) uncapped seeds\*\*", report).group(1))
    m = re.search(r"log_gap\*\* = ln T . ln B \| \*\*([\d.]+)\*\* \| ([\d.]+) \|", report)
    quoted = {"harness": float(m.group(1)), "baseline": float(m.group(2))}
    for arm, q in quoted.items():
        assert abs(derived[arm][0.0] - q) < 5e-4, (arm, derived[arm][0.0], q)
    return wall_h, seeds, quoted


def check_arm_order(rec):
    """22. The completed arm is the one printed first, and that is checkable.

    Every pair on this page runs OFF then ON because OFF is the arm that finished. If an
    archive ever makes the FIRST column the failed one, the reading the page is built on
    ("the left column completed, the right one did not") inverts silently, so it stops here.
    """
    assert rec[ARM_ORDER[0]]["design"]["success"] is True, "the first column did not complete"
    assert rec[ARM_ORDER[-1]]["design"]["success"] is False, "the last column completed"


def check_faithfulness_arithmetic(rec):
    """22-25. Both arms store precision 1.0. Re-derive both, and the coverage they sit in,
    so the figure can draw the denominators instead of asserting they differ."""
    out = {}
    for arm, r in rec.items():
        f = r["faith"]
        n_act, n_int = f["n_actual"], f["n_intended_strict"]
        n_match = len(f["match_strict"])
        # The squares are one per DISTINCT TOOL, not one per invocation, and the key says
        # "tool used" because of this line. The scorer stores a set; if it ever stores a
        # call log instead, the word on the panel becomes wrong and the build stops.
        assert len(set(f["actual"])) == len(f["actual"]), (arm, "actual is not a tool set")
        assert n_match + f["n_silent"] == n_act, (arm, "coverage does not sum")
        assert len(f["silent_use"]) == f["n_silent"], arm
        assert len(f["overclaim_strict"]) == f["n_overclaim_strict"] == 0, arm
        assert set(f["match_strict"]) <= set(f["actual"]), arm
        prec = n_match / n_int if n_int else float("nan")
        rec_ = n_match / n_act
        assert abs(prec - f["precision_strict"]) < 5e-5, (arm, prec)
        assert abs(rec_ - f["recall_strict"]) < 5e-5, (arm, rec_)
        out[arm] = {"n_actual": n_act, "n_intended": n_int, "n_match": n_match,
                    "precision": prec, "recall": rec_}
    # The point of panel c in one line: equal precision, different denominators.
    assert out["baseline"]["precision"] == out["harness"]["precision"] == 1.0
    assert out["baseline"]["n_actual"] != out["harness"]["n_actual"]
    return out


def check_provenance(rec, manifest):
    """26. The plotted trajectory is the seed the record says was harvested."""
    seed_file = rec["harness"]["design"]["metadata"]["best_seed_source"]
    frozen = next(m for m in manifest if m["frozen"] == "data/harness_selected_trajectory.csv")
    assert frozen["source"].endswith(seed_file), (frozen["source"], seed_file)


def check_palette(fig):
    """27. One accent, one meaning. Every colour on the page is WONG, GREY, STRUCT or white.

    Vermillion names the harness-ON arm. If a later edit spends it on something else this
    does not fire -- no automatic check can read intent -- but it does stop a colour that
    belongs to no declared map from reaching the page.
    """
    import matplotlib.colors as mcolors
    allowed = {mcolors.to_hex(c).lower()
               for c in list(WONG.values()) + list(GREY.values()) + list(STRUCT.values())
               + ["white", "none", "#000000"]}
    allowed |= {mcolors.to_hex(tint(ON, a)).lower() for a in (0.75, 0.85)}
    used = set()
    for ax in fig.axes:
        for art in list(ax.lines) + list(ax.patches) + list(ax.collections) + list(ax.texts):
            for getter in ("get_color", "get_facecolor", "get_edgecolor"):
                if not hasattr(art, getter):
                    continue
                v = getattr(art, getter)()
                try:
                    seq = [v] if isinstance(v, str) or not hasattr(v[0], "__len__") else v
                except (TypeError, IndexError):
                    continue
                for c in seq:
                    try:
                        h = mcolors.to_hex(c).lower()
                    except ValueError:
                        continue
                    used.add(h)
    stray = {c for c in used if c not in allowed}
    assert not stray, f"colours outside the declared maps: {sorted(stray)}"


def all_type(fig):
    """Every piece of type on the page, as (text, size, kind) triples.

    ``kind`` is ``label`` for a free string, ``axis`` for an axis label and ``tick`` for a
    tick label. The author's ruling lets an axis label stay on an SI figure while a free
    sentence may not, so the two have to be separable before they are counted.
    """
    out = []
    for t in fig.texts:
        out.append((t.get_text(), t.get_fontsize(), "label"))
    for ax in fig.axes:
        for t in ax.texts:
            out.append((t.get_text(), t.get_fontsize(), "label"))
        for t in (ax.xaxis.label, ax.yaxis.label):
            out.append((t.get_text(), t.get_fontsize(), "axis"))
        for l in ax.get_xticklabels() + ax.get_yticklabels():
            out.append((l.get_text(), l.get_fontsize(), "tick"))
    return [(s.strip(), size, kind) for s, size, kind in out if s.strip()]


def check_type_floor(fig):
    """28. Nothing a reader must read falls below SMALL; nothing at all below TINY."""
    sizes = [size for _, size, _ in all_type(fig)]
    assert min(sizes) >= TINY, f"type below {TINY} pt: {min(sizes)}"
    assert sum(1 for s in sizes if s < SMALL) == 0, "only a unit or scale bar may sit at TINY"


def check_type_scale(fig):
    """29-30. The author's ruling of 2026-11-08, as two assertions rather than a habit.

    Two sizes on the page and no others: 8 pt for a panel letter or a column header, 6 pt
    for everything else. The second half is the one that rots, because the easy way to make
    a word matter is to set it a point larger, and a page that has lost the rule does not
    look wrong until it is beside the figure it has to match. The whitelist names every
    string allowed at 8 pt, so a new one has to be added here on purpose.
    """
    typed = all_type(fig)
    stray = sorted({size for _, size, _ in typed if size not in TYPE_SIZES})
    assert not stray, f"type sizes outside {TYPE_SIZES}: {stray}"
    big = {s for s, size, _ in typed if size == BODY}
    assert big == BODY_ALLOWED, f"{BODY} pt is set on {sorted(big)}"


def check_ink(fig):
    """31-32. No required text is set in a light grey, and the quiet type is the quiet type.

    An independent review read this page's labels and caveats as pale 6 pt in a light face.
    They are 6 pt because the house style has one scale; the fix was tone, and this check
    holds it. ``STRUCT["faint"]`` and ``GREY["rule"]`` are chrome values -- a hairline, a
    band edge -- and type may not take them.
    """
    banned = {STRUCT["faint"].lower(), GREY["rule"].lower(), GREY["mid"].lower()}
    import matplotlib.colors as mcolors
    pale = []
    for t in list(fig.texts) + [t for ax in fig.axes for t in ax.texts]:
        if t.get_text().strip() and mcolors.to_hex(t.get_color()).lower() in banned:
            pale.append(t.get_text()[:30])
    assert not pale, f"required text set in a chrome grey: {pale}"
    secondary = {t.get_text() for t in [t for ax in fig.axes for t in ax.texts]
                 if mcolors.to_hex(t.get_color()).lower() == GREY["text"].lower()}
    assert secondary == SECONDARY_INK, f"quiet type is {sorted(secondary)}"


def check_no_prose(fig):
    """33. THE RULING THAT IS EASIEST TO UNDO, held as a check rather than as a memory.

    The author ruled that an SI figure carries no title, no sentence and no status flag,
    and that each such string moves verbatim into the caption. Four earlier rounds of
    review had put six of them on this page, each for a reason that is still good, so the
    pressure to put one back is real and it will come with an argument.

    A free label of five tokens or more is prose; so is any line carrying a status word.
    An AXIS LABEL is exempt from the token limit and not from the flag list, because the
    ruling keeps axis labels on the page and panel a's y label has to name the quantity as
    the optimizer's own objective in order to be honest. Both tests run over the page as
    drawn, not over the source, so a sentence assembled from an f-string is caught too.
    """
    flags = ("PRELIMINARY", "NOT COMPARABLE", "NOT SCORABLE", "SCAFFOLD NOT VERIFIED",
             "FAILED", "CHECK:", "UNVERIFIED", "TO VERIFY", "AUTHOR CHECK", "synthetic",
             "placeholder")
    for s, _, kind in all_type(fig):
        hit = [f for f in flags if f in s]
        assert not hit, f"status flag {hit} on the figure: {s[:40]!r}"
        if kind != "label":
            continue
        n = sum(1 for tok in s.split() if any(c.isalnum() for c in tok))
        assert n < 5, f"a line of {n} tokens is a sentence: {s[:50]!r}"


def check_fit(fig):
    """34. Measure the type instead of eyeing it.

    An earlier round of this build shipped panel a's title straight through panel b's
    letter, and put two notes on top of panel a's x axis label. Neither is visible in the
    source and both are obvious in the render, which is the class of defect a measurement
    catches for free. Every piece of type on the page is measured after the draw: nothing
    may run off the page, and no two pieces may occupy the same ink.
    """
    fig.canvas.draw()
    dpi = fig.get_dpi()
    boxes = [(t.get_text(), t.get_window_extent()) for t in fig.texts if t.get_text()]
    for ax in fig.axes:
        for t in list(ax.texts) + [ax.xaxis.label, ax.yaxis.label]:
            if t.get_text():
                boxes.append((t.get_text(), t.get_window_extent()))
    # A label that runs off the page is silently cropped by the PNG and silently kept by
    # the PDF, so neither render announces it.
    for s, bb in boxes:
        assert bb.x1 / dpi <= W - PAD_R / 2 + 0.01, \
            f"{s[:34]!r} ends at {bb.x1/dpi:.2f} in, page ends {W - PAD_R/2:.2f}"
        assert bb.x0 / dpi >= -0.01, f"{s[:34]!r} starts at {bb.x0/dpi:.2f} in"
    pad = -1.0                             # a 1 px bite is kerning, not a collision
    for i, (s1, b1) in enumerate(boxes):
        for s2, b2 in boxes[i + 1:]:
            if (b1.x0 < b2.x1 + pad and b2.x0 < b1.x1 + pad
                    and b1.y0 < b2.y1 + pad and b2.y0 < b1.y1 + pad):
                raise AssertionError(f"type collides: {s1[:34]!r} / {s2[:34]!r}")


def check_words(fig):
    """35. Someone has to count the page, and the count has to use the author's rule.

    The house checker charges every whitespace token that holds a letter or a digit, tick
    labels and panel letters included, and the author's ceiling of 102 words is stated in
    those units. This build used to count only tokens of two letters or more, which left
    the axis ticks and every number uncharged and put the page at 222 against a budget of
    224 while the checker read 291. An uncounted channel is where prose goes to hide, so
    the two counts are now the same count.
    """
    n = sum(1 for s, _, _ in all_type(fig)
            for tok in s.split() if any(c.isalnum() for c in tok))
    assert n <= WORD_BUDGET, f"{n} words on the figure, budget {WORD_BUDGET}"
    return n


# ---------------------------------------------------------------------------
# Layout.  Absolute inches from the top-left; the height is a sum, never a guess.
#
# The page lost its header block, its two CHECK notes and its four-line footer to the
# caption, and with them 54 mm of height. Nothing was padded to take that space back: the
# author's ruling is that an SI figure may be short.
# ---------------------------------------------------------------------------

W = width_in("full")                       # 170 mm, Nature Methods two-column
PAD_L, PAD_R = 0.08, 0.08
TOP = 0.055
LETTER_BAND = 0.150                        # the panel letter's band, no title under it
PLOT_H = 1.42                              # panel a's plot box, and panel b's table
XLAB_H = 0.255                             # tick labels and the x axis label under a
ROW1 = LETTER_BAND + PLOT_H + XLAB_H
#: The gap between the two rows of panels. The house range is 2.5 to 3.9 mm, and it has to
#: stay wider than the widest white inside any panel, which here is the 1.9 mm between
#: panel c's two rows of squares. Measured on the render, not assumed: the checker reads
#: the blank band above panel c's letter.
ROW_GAP = 0.100
ROW2 = LETTER_BAND + 0.560
BOT = 0.055
H = TOP + ROW1 + ROW_GAP + ROW2 + BOT

#: Panel a's plot box, and the column gap to panel b's letter. The house range for a column
#: gap is 4.2 to 8.1 mm. Panel a gives up the width panel b needs, because panel b's own
#: gutters have to stay narrower than the boundary between the two panels, and a table
#: whose columns stand further apart than that boundary stops reading as one panel.
A_X, A_W = 0.48, 3.16
COL_GAP = 0.275
BL_X = A_X + A_W + 0.025 + COL_GAP         # panel b's letter, clear of panel a's last tick
B_X = BL_X + 0.150                         # panel b's table
B_W = W - PAD_R - B_X

ROW1_TOP = TOP                             # top of the panel-a and panel-b letter band
PLOT_TOP = ROW1_TOP + LETTER_BAND
C_TOP = ROW1_TOP + ROW1 + ROW_GAP          # top of the panel-c letter band
C_CONTENT_TOP = C_TOP + LETTER_BAND


def ftext(fig, x_in, y_in, s, size=SMALL, color=STRUCT["text"], **kw):
    """Place text by absolute inches from the TOP-left, so the layout reads like the page."""
    kw.setdefault("va", "top")
    return fig.text(x_in / W, 1 - y_in / H, s, fontsize=size, color=color, **kw)


# ---------------------------------------------------------------------------
# Panels
# ---------------------------------------------------------------------------

def panel_a(fig, rec, trajectory, wall_h):
    """One unfinished optimization, drawn round by round.

    THE OFF ARM IS NOT ON THIS AXIS, and that is the panel's largest decision. An early
    round drew the OFF endpoint as a horizontal reference, and the independent review read
    the whole panel as a harness victory: an orange curve climbing well clear of a grey
    benchmark says "ON beat OFF" in one glance, and the refutation needs four sentences.
    The two endpoints are not comparable anyway -- different clocks, unmatched computation,
    and one of them chosen by an agent while the other was harvested -- so the comparison
    moves to panel b, where the rows above the numbers say the right-hand arm never
    finished. What is left here is one unfinished optimization, which is what the record
    supports.

    THE WALL IS NOT DRAWN AS A LINE EITHER. The 6 h limit is measured on the RUN's clock;
    this x axis is the ISM optimizer's own clock, and nothing in the record says where the
    second starts inside the first. The band is the interval the wall provably falls in:
    not before the last recorded round, which happened, and not after 6 h, because the
    optimizer cannot have run longer than the run. ``check_wall_bound`` holds both ends,
    and the caption says that the origin of this clock is unrecorded.

    THE ANNOTATIONS ARE DOWN TO THREE LABELS. "harness ON" names the series, "round 20"
    names the harvested observation, and "6 h wall" names the bracket. Everything the old
    annotations also said -- no final report, post-timeout harvest, one of six seeds, the
    unknown clock origin -- is in the caption, verbatim.
    """
    ax = ax_at(fig, A_X, PLOT_TOP, A_W, PLOT_H, frame=True)
    hours = [float(r["time_elapsed"]) / 3600 for r in trajectory]
    gap = [float(r["specificity"]) for r in trajectory]
    top = max(gap) * 1.46

    ax.axvspan(hours[-1], wall_h, color=STRUCT["card"], lw=0, zorder=0)
    y_br, cap = top * 0.90, top * 0.022
    ax.plot([hours[-1], wall_h], [y_br, y_br], color=GREY["mid"], lw=0.5, zorder=2)
    for x in (hours[-1], wall_h):
        ax.plot([x, x], [y_br - cap, y_br + cap], color=GREY["mid"], lw=0.5, zorder=2)
    ax.text(wall_h, y_br + cap * 1.6, f"{wall_h} h wall",
            ha="right", va="bottom", fontsize=SMALL, color=GREY["text"])

    ax.plot(hours, gap, color=ON, lw=0.9, zorder=3)
    ax.scatter(hours, gap, s=7, color=ON, zorder=4, linewidths=0)
    ax.scatter([hours[-1]], [gap[-1]], s=42, facecolor=tint(ON, 0.75), edgecolor=ON,
               linewidths=0.9, zorder=5)
    ax.text(0.10, top * 0.985, "harness ON", fontsize=SMALL, color=ON, va="top")
    ax.annotate(f"round {trajectory[-1]['round']}",
                xy=(hours[-1], gap[-1]), xytext=(hours[-1] - 0.45, gap[-1] - 0.33),
                ha="right", va="center", fontsize=SMALL, color=ON,
                arrowprops=dict(arrowstyle="-", color=ON, lw=0.6, shrinkA=3, shrinkB=5))

    ax.set_xlim(0, wall_h)
    ax.set_ylim(0, top)
    ax.set_xticks(range(0, wall_h + 1))
    ax.set_yticks([0, 0.5, 1.0, 1.5])
    ax.set_xlabel("recorded ISM trajectory time (h)", labelpad=2)
    # THE AXIS LABEL NAMES THE QUANTITY AS THE OPTIMIZER'S OWN OBJECTIVE, which is the
    # cheapest answer to the reading this panel exists to stop. An ISM search that
    # maximizes log-gap produces a rising log-gap by construction, so the rise is not
    # evidence about the harness, and a reader who knows what the axis IS cannot take it
    # as evidence. The alternative was a sentence under the panel; this is three words.
    ax.set_ylabel(f"ISM objective: log-gap, ε = {EPS}", labelpad=2)
    tidy(ax)


def panel_b(fig, rec):
    """The record flags, one row each, read out of the frozen files.

    THIS TABLE NOW CARRIES THE WHOLE WARNING, because the stamps that used to carry it are
    in the caption. That is a smaller change than it looks: every stamp was a restatement
    of a row that was already here. ``PRELIMINARY`` restated n = 1, which the caption
    states; ``FAILED: 6 h timeout`` restated ``run status`` and ``run time``; ``NOT
    COMPARABLE`` restated the four rows between ``run status`` and the log-gaps. The rows
    are the record and the stamps were the reading, so the rows stay and the reading moves.

    THE ORDER IS LOAD-BEARING, and it is the one thing weight used to buy. A reader goes
    down the page, so every row that disqualifies the comparison is placed above the two
    numbers rather than below them: by the time the log-gaps are reached, the column they
    belong to has already printed ``failed, timed out``, ``no``, ``no`` and ``harvested``.

    ``endpoint source`` SITS DIRECTLY ABOVE THE LOG-GAPS, and it is the referee's finding
    rather than a taste. Round 1 of the independent review called the aligned pair the
    page's blocker: two numbers in equivalent cells under equally prominent headings invite
    a comparison whatever else the table says. It asked for each number's provenance to be
    named in the cells beside it. The row above them now does exactly that, in the cells, as
    data: ``agent`` against ``harvested``. The other half of its fix -- setting the
    completion flags heavier than the scores -- is not available, because the author's
    ruling of 2026-11-08 allows 8 pt for a letter or a header and 6 pt for everything else.

    ``sequence recorded`` READS yes/yes, not yes/harvested. The same review was right that
    one row cannot answer "is there a sequence" in one column and "how was the endpoint
    obtained" in the other. Both arms recorded a sequence, which is the archived
    ``compare_2a2b.py`` bug in one line: it set ``completed_design = bool(seq)`` and so
    called this timed-out run complete. The row under it says the run did not complete.

    WHY THE NUMBERS STAY AT ALL. One round of review asked for them to move off the page
    into a record summary. Deleting them is the worse answer: a reader told that something
    is not evidence is owed a sight of what the evidence would have been, and a reader who
    cannot see it will go to the archive, where the same pair is headlined at a different
    epsilon with no warning at all.
    """
    h, b = rec["harness"]["design"], rec["baseline"]["design"]
    hf, bf = rec["harness"]["faith"], rec["baseline"]["faith"]
    yes_no = lambda v: "yes" if v else "no"
    minutes = b["metadata"]["duration_ms"] / 6e4
    # Every cell is read out of a record. "final report written" is the scorer's own
    # intended_source, which is the field that decides whether the arm is scorable at all;
    # "endpoint source" is the harvest flag, absent on the arm that did not time out;
    # "run status" is the pair of them, and it is a cell value rather than a stamp.
    wrote = lambda f: yes_no("final_text" in f["intended_source"])
    source = lambda d: ("harvested"
                        if d["metadata"].get("harvested_from_csv_after_timeout", False)
                        else "agent")

    def status(design, faith):
        """The cell that replaced the stamp, read from two records that never saw each other.

        The design file stores ``success`` and the scorer stores ``completed_run``. Both
        have to say the run finished before the cell says so, and the reason the ON cell
        gives -- timed out -- is the design file's own harvest flag rather than a word.
        """
        if design["success"] and faith["completed_run"]:
            return "completed"
        timed_out = design["metadata"].get("harvested_from_csv_after_timeout", False)
        return "failed, timed out" if timed_out else "failed"

    # The fourth field is the row's tone. Only the log-gaps are quiet: see SECONDARY_INK.
    rows = [
        ("sequence recorded", yes_no(b["designed_sequence"]), yes_no(h["designed_sequence"]),
         OFF),
        ("run status", status(b, bf), status(h, hf), OFF),
        ("run time", f"{minutes:.1f} min", f"{WALL_H} h wall", OFF),
        ("final report written", wrote(bf), wrote(hf), OFF),
        ("faithfulness scorable", yes_no(bf["faithfulness_scorable"]),
         yes_no(hf["faithfulness_scorable"]), OFF),
        ("endpoint source", source(b), source(h), OFF),
        (f"log-gap (ε = {EPS})",
         f"{rec['baseline']['design']['scores']['specificity']:.3f}",
         f"{rec['harness']['design']['scores']['specificity']:.3f}", GREY["text"]),
    ]
    # The table gets the whole of row 1, tick labels and axis label included, because panel
    # a spends that band on its x axis and panel b has no axis to spend it on. Round 2 of
    # the review read the blank left under a shorter table as detaching panel c from the
    # upper row, and it was right: a table that stops early leaves a band of paper that
    # belongs to nothing.
    box_h = PLOT_H + XLAB_H
    ax = ax_at(fig, B_X, PLOT_TOP, B_W, box_h)
    ax.set_xlim(0, B_W)
    ax.set_ylim(0, box_h)
    ax.set_aspect("equal")
    # The column geometry is keyed by arm and walked in ARM_ORDER, so a future pair printed
    # anywhere else on the page is generated from one order instead of two agreeing by
    # habit. The two centres sit close together on purpose: a table whose columns stand
    # further apart than the boundary between the panels stops reading as one panel.
    xcol = {"baseline": 1.19, "harness": 1.93}
    top = box_h - 0.02
    for arm, label in (("baseline", "harness OFF"), ("harness", "harness ON")):
        ax.text(xcol[arm], top, label, ha="center", va="top", fontsize=BODY,
                color=OFF if arm == "baseline" else ON)
    ax.plot([0, xcol["harness"] + 0.32], [top - 0.19] * 2, color=GREY["rule"], lw=0.4)

    # The pitch fills the box the panel was given. At 0.135 in the table stopped a third of
    # the way up from the bottom of its row and left a blank band under it, which round 1 of
    # the review read as the page's largest piece of dead space. The leading is still well
    # under the gap between the two rows of panels, which is what keeps the table one object.
    pitch = 0.195
    y0 = top - 0.32
    for i, (label, off, on, tone) in enumerate(rows):
        y = y0 - i * pitch
        ax.text(0, y, label, ha="left", va="center", fontsize=SMALL, color=STRUCT["text"])
        ax.text(xcol["baseline"], y, off, ha="center", va="center", fontsize=SMALL, color=tone)
        ax.text(xcol["harness"], y, on, ha="center", va="center", fontsize=SMALL, color=tone)
        # No row rules. Six hairlines separated rows that the leading already separates,
        # in a table whose data is short cells.


def panel_c(fig, rec, arith):
    """One square per distinct tool the arm used, filled where the tool was also declared.

    THE PANEL'S FINDING IS A PAIR OF DENOMINATORS. Both arms store precision 1.000, over 3
    declared tools and over 1. The squares draw what the stored number leaves out: 9 tools
    used against 16. Recall is the match count over the tools used, which the squares
    carry; precision is the match count over the tools declared, which they cannot, so both
    are printed AS FRACTIONS and not only as values. Round 1 of the independent review read
    two rows both ending "precision 1.000" and said the page was emphasizing an equality
    while leaving the denominators to be inferred from the squares. It was right, and the
    fraction is the one place the denominator can be read directly.

    THE WORD "stored" IS THE PANEL'S OTHER ANSWER TO THAT REVIEW. It asked how panel b can
    print ``faithfulness scorable: no`` for the ON arm while this panel prints the arm a
    precision to three decimals. Both are true, and the resolution is ownership: 1.000 is
    what the archive stores, not what this figure measures. The scorer's own caveat says so,
    and ``check_scorer_caveat`` asserts it.

    THE STATUS WORDS HAVE GONE TO THE CAPTION. The ON row used to lead with ``NOT
    SCORABLE: no final report``, which is the scorer's verdict. It is not lost to the reader
    either: panel b prints ``faithfulness scorable`` as a row, with ``no`` under the ON
    column, which is where the verdict comes from.

    THE KEY IS A PAIR OF SQUARES ON A LINE OF ITS OWN. Two rounds of review asked what a
    filled square means, and the sentence that answered them -- "one square per tool used;
    filled = also declared" -- is prose inside a panel. Two drawn squares and three words
    say it instead. Round 1 of this rebuild then found the key sitting at the end of the
    metric rows, where it read as a third data row, so it moved under the squares it
    defines and left the rows carrying only numbers.
    """
    ax = ax_at(fig, 0.22, C_CONTENT_TOP, W - PAD_R - 0.22, ROW2 - LETTER_BAND)
    ax.set_xlim(0, W - PAD_R - 0.22)
    ax.set_ylim(0, ROW2 - LETTER_BAND)
    ax.set_aspect("equal")
    # THE NUMBERS SIT BETWEEN THE LABEL AND THE SQUARES, which round 2 of the review asked
    # for and which costs nothing. With the numbers in a column to the RIGHT of the arrays,
    # the OFF row's nine squares stopped 36 mm short of their own recall value and the row
    # fell into two halves. Reading label, numbers, marks puts every row's statistics beside
    # its own label, and the ragged edge moves to the right of the page where it is only
    # the difference between 9 tools and 16.
    pitch, side = 0.185, 0.125
    x_rec, x_prec, x0 = 0.59, 1.43, 2.58
    row_pitch = 0.200
    y_top = (ROW2 - LETTER_BAND) - 0.085
    for i, (arm, label, color) in enumerate([("baseline", "harness OFF", OFF),
                                             ("harness", "harness ON", ON)]):
        a = arith[arm]
        y = y_top - i * row_pitch
        ax.text(0, y, label, ha="left", va="center", fontsize=SMALL, color=color)
        for k in range(a["n_actual"]):
            filled = k < a["n_match"]
            ax.add_patch(Rectangle((x0 + k * pitch, y - side / 2), side, side,
                                   facecolor=color if filled else "white",
                                   edgecolor=color if filled else GREY["mid"],
                                   lw=0.6, zorder=3))
        # FOUR decimals on the recall, because that is what the scorer stored and what the
        # assert checks against. At three, 1/16 prints 0.062 against a stored 0.0625 and
        # the figure disagrees with its own source file.
        ax.text(x_rec, y, f"recall {a['n_match']}/{a['n_actual']} = {a['recall']:.4f}",
                ha="left", va="center", fontsize=SMALL, color=color)
        ax.text(x_prec, y, f"stored precision {a['n_match']}/{a['n_intended']} "
                           f"= {a['precision']:.3f}",
                ha="left", va="center", fontsize=SMALL, color=color)

    # The key sits under the squares it defines, aligned with them.
    #
    # "declared" CARRIES BOTH ARM COLOURS. The last round of review found the key drawing a
    # declared tool as one dark square while the ON row draws its declared tool in orange,
    # which asks the reader to decide whether the key covers that row at all. Two filled
    # squares under one label say that fill is the encoding and that the colour is the arm.
    y_key = y_top - 2 * row_pitch
    gap, pad = 0.040, 0.055
    x = x0
    for colours, word in (((OFF, ON), "declared"), ((None,), "not declared")):
        for c in colours:
            ax.add_patch(Rectangle((x, y_key - side / 2), side, side,
                                   facecolor=c or "white",
                                   edgecolor=c or GREY["mid"], lw=0.6, zorder=3))
            x += side + gap
        x += pad - gap
        t = ax.text(x, y_key, word, ha="left", va="center", fontsize=SMALL,
                    color=STRUCT["text"])
        x = ax.transData.inverted().transform(
            (t.get_window_extent(ax.figure.canvas.get_renderer()).x1, 0))[0] + 0.125
    return ax


# ---------------------------------------------------------------------------

def build():
    font = apply()
    rec, trajectory, report, manifest = load()
    check_scorability(rec)
    check_scorer_caveat(rec)
    check_failure_flags(rec)
    celltype, timepoint = check_task_pair(rec)
    check_objective(rec)
    check_trajectory(rec, trajectory)
    derived = check_epsilon(rec)
    wall_h, seeds, quoted = check_report_quotes(report, derived)
    assert wall_h == WALL_H, f"report says {wall_h} h wall, panel b names {WALL_H} h"
    ism_h = check_wall_bound(trajectory, wall_h)
    arith = check_faithfulness_arithmetic(rec)
    check_provenance(rec, manifest)
    check_arm_order(rec)

    base_min = rec["baseline"]["design"]["metadata"]["duration_ms"] / 6e4
    ratio = wall_h * 60 / base_min

    fig = plt.figure(figsize=(W, H))

    # NO HEADER BLOCK, NO PANEL TITLES, NO FOOTER. The page carries letters, axis labels,
    # tick labels, direct series labels, a key and the record's own numbers. Every sentence
    # that used to sit here is in the caption, verbatim; ``legend.md`` lists them.
    panel_letter(fig, "a", PAD_L / W, 1 - (ROW1_TOP + 0.01) / H)
    panel_letter(fig, "b", BL_X / W, 1 - (ROW1_TOP + 0.01) / H)
    panel_letter(fig, "c", PAD_L / W, 1 - (C_TOP + 0.01) / H)

    panel_a(fig, rec, trajectory, wall_h)
    panel_b(fig, rec)
    panel_c(fig, rec, arith)

    check_palette(fig)
    check_type_floor(fig)
    check_type_scale(fig)
    check_ink(fig)
    check_no_prose(fig)
    n_words = check_words(fig)
    check_fit(fig)

    out = save_all(fig, OUT)
    plt.close(fig)
    eps0 = ", ".join(f"{ARM_SHORT[a]} {quoted[a]:.3f}" for a in ARM_ORDER)
    print(f"  font      {font['font']} (Avenir Light installed: {font['avenir']})")
    print(f"  size      {W*25.4:.0f} x {H*25.4:.1f} mm")
    print(f"  words     {n_words} / {WORD_BUDGET}")
    print(f"  task      {celltype} enhancer, {timepoint}; one pair, {seeds} seeds recorded")
    print(f"  epsilon   {EPS} reproduces stored specificity; 0 and 0.01 do not")
    print(f"  log-gap   ON {derived['harness'][EPS]:.3f}  OFF {derived['baseline'][EPS]:.3f}"
          f"   (report at eps=0: {eps0})")
    print(f"  wall      ON ran to the {wall_h} h wall, {ratio:.2f}x the OFF arm's "
          f"{base_min:.1f} min run; {ism_h:.2f} h of it is recorded ISM")
    print(f"  tools     OFF {arith['baseline']['n_match']}/{arith['baseline']['n_actual']}"
          f"   ON {arith['harness']['n_match']}/{arith['harness']['n_actual']}")
    for ext, p in out.items():
        print(f"  wrote     {p}")


if __name__ == "__main__":
    build()
