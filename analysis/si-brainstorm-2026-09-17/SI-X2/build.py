#!/usr/bin/env python3
"""SI-X2 -- the harness-ablation pilot, and why it is not evidence.

WHAT THIS FIGURE ARGUES
-----------------------
n = 1 task pair, and THE TREATMENT ARM FAILED. The harness-ON run hit a 6 h wall, wrote no
final report, and its endpoint was harvested post hoc from round 20 of one of six seeds.
The figure's whole job is to stop a reader concluding that the harness won, because this
item carries the manuscript's central claim and will be read harder than its size deserves.

WHERE THE STATUS LIVES, AFTER ROUND 1 OF THE INDEPENDENT REVIEW
---------------------------------------------------------------
The review's finding was that the warnings were all present and none of them was the
dominant object: a rising orange curve plus two endpoint numbers side by side still read as
a harness win, while "PRELIMINARY" shared a sentence and the non-comparability sat in a
detached note. Three changes answer that, and each moves a warning INTO the mark it is
about rather than next to it.

* ``PRELIMINARY`` is its own line, and the status sentence under it says FAILED, NO FINAL
  REPORT and HARVESTED before any panel is reached.
* Panel b's endpoint pair carries ``NOT COMPARABLE`` in the row itself, with each number
  labelled by its provenance in bold, so the provenance outweighs the comparison.
* Panel c leads the ON row with ``NOT SCORABLE``, and the stored precision follows it as a
  subordinate diagnostic rather than as the row's headline.

WHAT THE ACCENT MEANS
---------------------
One accent, ``WONG["vermillion"]``, and it names exactly one thing: the harness-ON arm and
the claims resting on it. The completed OFF arm, the record flags, every status word and all
chrome are quiet greys and black. Nothing else on this page may take vermillion.
``check_palette`` holds the palette; no automatic check can hold the meaning.

THE EPSILON, WHICH IS THE TRAP IN THIS ITEM
-------------------------------------------
``specificity`` in both ``design_result.json`` files is the log-gap at eps = 0.1. The
archived 2026 report headlines THE SAME TWO DESIGNS at eps = 0 (1.906 against 0.746,
"2.6x"). Two numbers for one molecule, with nothing in either file declaring which. The
build re-derives the log-gap at all three project epsilons and asserts that only 0.1
reproduces the stored field, so the check can fail; the figure prints eps with every
log-gap and names the discrepancy in its footer.

EVERY NUMBER ON THE PAGE IS DERIVED HERE AND ASSERTED. The epsilon, the 6 h wall, the seed
count, the wall-clock ratio, both precisions and both recalls are read or recomputed from
the frozen records under ``data/``. Nothing is typed into a label.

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
                     WONG, GREY, STRUCT, BODY, SMALL, TINY, tidy, EMPH_CHAIN,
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
#: Black and one weight heavier: every STATUS word on the page. A status that took the
#: accent would give the reader two orange reading targets, and only one of them is a mark.
EMPH = dict(fontweight="bold", fontfamily=EMPH_CHAIN, color=STRUCT["text"])

#: The project epsilons. A log-gap is not comparable across them, so the build has to say
#: which one it is holding rather than inherit it from a column name.
EPSILONS = (0.0, 0.01, 0.1)
EPS = 0.1

#: The run wall, in hours. Derived from the frozen report by ``check_report_quotes``; this
#: value only exists so panel b's table can name it before that call returns, and the two
#: are asserted equal.
WALL_H = 6

#: THE PAGE'S ONE ARM ORDER: the completed arm first, everywhere a pair is printed.
#:
#: Round 2 of the review caught the footer printing the eps = 0 pair as "1.906 and 0.746",
#: unlabelled, while panel b's columns ran OFF then ON. A reader carrying the table's order
#: into the footer assigned both numbers to the wrong arm. The order is now a constant that
#: panel b's columns AND the footer pair are both generated from, so the two cannot diverge
#: again, and every printed pair carries its arm label as well.
ARM_ORDER = ("baseline", "harness")
ARM_SHORT = {"baseline": "OFF", "harness": "ON"}

#: Words a reader must read off the figure, outside the panel titles. Text stripped from a
#: panel reappears somewhere unmeasured, so it is measured here. Cut a word that earns less
#: before raising this. Round 1 of the review counted the page at roughly four hundred
#: visible tokens and called the head and footer a quarter of the height; this budget came
#: down from 260 with that, and raising it again would undo the cut.
#:
#: Round 3 added the panel-c key -- eight words for the one thing the squares could not say
#: about themselves -- and paid for it by shortening panel a's x label, both head lines and
#: panel c's OFF status. The budget comes down with the page rather than banking the slack,
#: because slack is where the next paragraph lands.
WORD_BUDGET = 224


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
    """6-7. Panel c's lead word is the scorer's OWN conclusion, not this figure's reading.

    The scorer wrote a caveat on the harness arm and none on the baseline. It names the
    missing final text, and it says in its own words that the stored precision is not
    comparable to a completed run. Asserting it here means ``NOT SCORABLE -- no final
    report`` on the ON row is quoting the record; if a rescored archive ever drops the
    caveat, the build stops instead of printing a verdict the record no longer makes.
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

    The head line named the target and the timepoint as typed strings, which left the
    page's first claim resting on a sentence nobody could fail. Both design files store the
    target and the timepoint; this reads them, requires the two arms to agree, and hands
    the header the strings it prints. If an archive ever pairs two different targets, the
    figure is not a pair and the build stops rather than calling it one.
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
    numbers ended up against the wrong arms with every individual assert passing. A tuple
    whose order has to be remembered at the call site is the bug; a dict cannot be unpacked
    the wrong way round.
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
        # The squares are one per DISTINCT TOOL, not one per invocation, and the panel says
        # "tools used" because of this line. The scorer stores a set; if it ever stores a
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


def check_type_floor(fig):
    """28. Nothing a reader must read falls below SMALL; nothing at all below TINY."""
    sizes = [t.get_fontsize() for t in fig.texts]
    for ax in fig.axes:
        sizes += [t.get_fontsize() for t in ax.texts]
        sizes += [l.get_fontsize() for l in ax.get_xticklabels() + ax.get_yticklabels()]
    assert min(sizes) >= TINY, f"type below {TINY} pt: {min(sizes)}"
    assert sum(1 for s in sizes if s < SMALL) == 0, "only a unit or scale bar may sit at TINY"


#: The only three pieces of type on this page that may be set in ``GREY["text"]``, named
#: one by one. Each is deliberately quieter than the mark or the words beside it: the wall
#: label is quieter than the bracket it names, and the two endpoint numbers are quieter
#: than the provenance line under them, which is the hierarchy the review asked for. A
#: whitelist rather than a count, because a count tells you how many greys there are and
#: not which ones, and the next grey is the one that matters.
SECONDARY_INK = {"6 h wall in here", "0.564", "1.701"}


def check_ink(fig):
    """29-30. No required text is set in a light grey, and the quiet type is the quiet type.

    Round 1 of the review read the table labels, the caveats and the footer as pale 6 pt in
    a light face. They are 6 pt because the house style has one scale and this page has
    three panels; so the fix is tone, and this check holds it. ``STRUCT["faint"]`` and
    ``GREY["rule"]`` are chrome values -- a hairline, a band edge -- and type may not take
    them.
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


def check_emphasis(fig):
    """31. The status words are a real cut heavier than the body, not a bold that is a lie.

    Avenir ships here as Light and Roman and nothing above it, so ``fontweight="bold"`` on
    ``EMPH_CHAIN`` resolves to Roman: one cut, which is all the licensed family can give.
    That is enough to carry a status word at the same size and it is NOT enough to carry
    PRELIMINARY, which is why that line is set at the panel-letter size instead. If Avenir
    Roman is ever missing, every status word on this page silently becomes body text and
    the figure stops saying FAILED louder than it says 1.701 -- so the build stops instead.
    """
    from matplotlib.font_manager import FontProperties, findfont
    body = findfont(FontProperties(family=mpl_family(), weight="normal"))
    emph = findfont(FontProperties(family=EMPH_CHAIN, weight="bold"))
    assert emph != body, f"emphasis resolves to the body face {emph}"
    return Path(body).name, Path(emph).name


def mpl_family():
    import matplotlib as mpl
    return mpl.rcParams["font.family"]


def check_fit(fig, titles):
    """30-31. Measure the type instead of eyeing it.

    Round 1 of this rebuild shipped panel a's title straight through panel b's letter, and
    put two notes on top of panel a's x axis label. Neither is visible in the source and
    both are obvious in the render, which is the class of defect a measurement catches for
    free. Every piece of type on the page is measured after the draw: a title must end
    inside the box it belongs to, and no two pieces may occupy the same ink.
    """
    fig.canvas.draw()
    dpi = fig.get_dpi()
    for t, right_in in titles:
        bb = t.get_window_extent()
        assert bb.x1 / dpi <= right_in + 0.01, \
            f"title {t.get_text()[:30]!r} ends at {bb.x1/dpi:.2f} in, box ends {right_in:.2f}"

    boxes = [(t.get_text(), t.get_window_extent(), id(t.axes)) for t in fig.texts]
    for ax in fig.axes:
        for t in list(ax.texts) + [ax.xaxis.label, ax.yaxis.label]:
            if t.get_text():
                boxes.append((t.get_text(), t.get_window_extent(), id(ax)))
    # A label that runs off the page is silently cropped by the PNG and silently kept by
    # the PDF, so neither render announces it. Panel c's declared-tool names did exactly
    # that, and the title check above could not see them.
    for s, bb, _ in boxes:
        assert bb.x1 / dpi <= W - PAD_R / 2 + 0.01, \
            f"{s[:34]!r} ends at {bb.x1/dpi:.2f} in, page ends {W - PAD_R/2:.2f}"
        assert bb.x0 / dpi >= -0.01, f"{s[:34]!r} starts at {bb.x0/dpi:.2f} in"
    pad = -1.0                             # a 1 px bite is kerning, not a collision
    for i, (s1, b1, ax1) in enumerate(boxes):
        for s2, b2, ax2 in boxes[i + 1:]:
            if (b1.x0 < b2.x1 + pad and b2.x0 < b1.x1 + pad
                    and b1.y0 < b2.y1 + pad and b2.y0 < b1.y1 + pad):
                raise AssertionError(f"type collides: {s1[:34]!r} / {s2[:34]!r}")


def check_notes_fit_panel_a(notes, right_in):
    """32. The two CHECK notes belong to panel a, so they stay inside panel a's width.

    They ran the full width of the page in round 1, which put the seed caveat next to panel
    b and let a reader attach it to the wrong panel. A note that has to be short is a note
    that has to be rewritten, not one that may spill.
    """
    dpi = notes[0].figure.get_dpi()
    for t in notes:
        x1 = t.get_window_extent().x1 / dpi
        assert x1 <= right_in + 0.01, \
            f"note {t.get_text()[:30]!r} ends at {x1:.2f} in, panel a ends {right_in:.2f}"


def check_words(fig):
    """33. Someone has to count the caption, and someone has to count the panel. Text
    stripped from a panel lands somewhere; this is where it gets measured.

    A word is a token carrying two or more letters, so a formula and a fraction are not
    charged as prose. ``ln(T + eps)`` is one idea a reader already knows how to read, and
    counting it as six words would buy its deletion at the price of the honesty it carries.

    THE AXIS LABELS ARE CHARGED TOO. They were outside this count until the review asked
    for the page's prose to be measured, and an uncounted channel is where prose goes to
    hide: panel a's y label grew by three words in this round and the count did not move.
    Tick labels are not charged, because on this page they are numbers.
    """
    words = []
    labels = [l for ax in fig.axes for l in (ax.xaxis.label, ax.yaxis.label)]
    for t in list(fig.texts) + [t for ax in fig.axes for t in ax.texts] + labels:
        words += [w for w in t.get_text().split()
                  if sum(c.isalpha() for c in w) >= 2]
    n = len(words)
    assert n <= WORD_BUDGET, f"{n} words on the figure, budget {WORD_BUDGET}"
    return n


# ---------------------------------------------------------------------------
# Layout.  Absolute inches from the top-left; the height is a sum, never a guess.
# ---------------------------------------------------------------------------

W = width_in("full")                       # 170 mm, Nature Methods two-column
PAD_L, PAD_R = 0.08, 0.08
HEAD = 0.64                                # PRELIMINARY, the status line, two context lines
GAP1 = 0.10
TITLE_H = 0.26                             # a panel letter and its title
PLOT_H = 1.42                              # panel a's plot box, panel b's table
XLAB_H = 0.34                              # tick labels and the x axis label under a
ROW1 = TITLE_H + PLOT_H + XLAB_H
ROW1_FOOT = 0.30                           # the two CHECK notes under panel a
C_TITLE_H = TITLE_H + 0.06                 # panel c's letter, its title, and the key line
ROW2 = 0.58                                # two rows of tool squares
ROW2_FOOT = 0.10
FOOT = 0.62
H = HEAD + GAP1 + ROW1 + ROW1_FOOT + C_TITLE_H + ROW2 + ROW2_FOOT + FOOT

A_X, A_W = 0.52, 2.46                      # panel a axes
B_X, B_W = 3.42, W - PAD_R - 3.42          # panel b table
ROW1_TOP = HEAD + GAP1                     # top of the panel-a letter band
C_TOP = ROW1_TOP + ROW1 + ROW1_FOOT        # top of the panel-c letter band


def ftext(fig, x_in, y_in, s, size=SMALL, color=STRUCT["text"], **kw):
    """Place text by absolute inches from the TOP-left, so the layout reads like the page.

    The default ink is the body colour, not a muted grey: on this page every line of type
    outside a panel is a caveat, and a caveat a reader skips is a caveat that is not there.
    """
    kw.setdefault("va", "top")
    return fig.text(x_in / W, 1 - y_in / H, s, fontsize=size, color=color, **kw)


# ---------------------------------------------------------------------------
# Panels
# ---------------------------------------------------------------------------

def panel_a(fig, rec, trajectory, wall_h, seeds):
    """Still improving at the last recorded round.

    THE OFF ARM IS NOT ON THIS AXIS, and that is the panel's largest decision. An early
    round drew the OFF endpoint as a horizontal reference, and the independent review read
    the whole panel as a harness victory: an orange curve climbing well clear of a grey
    benchmark says "ON beat OFF" in one glance, and the refutation needs four sentences.
    The two endpoints are not comparable anyway -- different clocks, unmatched computation,
    and one of them chosen by an agent while the other was harvested -- so the comparison
    moves to panel b, where the row itself says why it is not a comparison. What is left
    here is one unfinished optimization, which is what the record supports.

    THE WALL IS NOT DRAWN AS A LINE EITHER. The 6 h limit is measured on the RUN's clock;
    this x axis is the ISM optimizer's own clock, and nothing in the record says where the
    second starts inside the first. The band is the interval the wall provably falls in:
    not before the last recorded round, which happened, and not after 6 h, because the
    optimizer cannot have run longer than the run. ``check_wall_bound`` holds both ends.

    THE BAND IS NOW THE LIGHTEST FILL IN THE STYLE, with a bracket and a horizontal label
    above it. A full-height 10% grey carrying a rotated sentence was the largest tone in
    the panel and the review was right that it read as an object rather than as an
    uncertainty. The bracket carries the interval if the fill drops on an uncoated press,
    which is the failure mode the fill was heavy to avoid.
    """
    ax = ax_at(fig, A_X, ROW1_TOP + TITLE_H, A_W, PLOT_H, frame=True)
    hours = [float(r["time_elapsed"]) / 3600 for r in trajectory]
    gap = [float(r["specificity"]) for r in trajectory]
    top = max(gap) * 1.46

    ax.axvspan(hours[-1], wall_h, color=STRUCT["card"], lw=0, zorder=0)
    y_br, cap = top * 0.90, top * 0.022
    ax.plot([hours[-1], wall_h], [y_br, y_br], color=GREY["mid"], lw=0.5, zorder=2)
    for x in (hours[-1], wall_h):
        ax.plot([x, x], [y_br - cap, y_br + cap], color=GREY["mid"], lw=0.5, zorder=2)
    # Right-aligned on the wall end of the bracket, so the label stays inside the frame
    # instead of overhanging the axis it belongs to.
    ax.text(wall_h, y_br + cap * 1.6, f"{wall_h} h wall in here",
            ha="right", va="bottom", fontsize=SMALL, color=GREY["text"])

    ax.plot(hours, gap, color=ON, lw=0.9, zorder=3)
    ax.scatter(hours, gap, s=7, color=ON, zorder=4, linewidths=0)
    ax.scatter([hours[-1]], [gap[-1]], s=42, facecolor=tint(ON, 0.75), edgecolor=ON,
               linewidths=0.9, zorder=5)
    ax.text(0.10, top * 0.985, "harness ON, no final report",
            fontsize=SMALL, color=ON, va="top")
    # The connector's job is to say WHICH observation was harvested; the words say what the
    # harvest was. "post-timeout" is the first thing read, because a reader who takes only
    # the top line of this annotation must still come away with the right fact.
    ax.annotate(f"post-timeout harvest\n"
                f"round {trajectory[-1]['round']}, 1 of {seeds} seeds",
                xy=(hours[-1], gap[-1]), xytext=(3.40, top * 0.70),
                ha="right", va="bottom", fontsize=SMALL, color=ON, linespacing=1.35,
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
    """A recorded sequence is not a completed run.

    THE WARNING NOW SITS ABOVE THE NUMBERS, WHICH IS THE ONE THING WEIGHT COULD NOT FIX.
    Round 1 found the pair under a neutral row label with "not comparable" in a detached
    note, so the warning moved into the row and was set heavier. Round 2 read the result in
    normal order anyway and reached 0.564 and 1.701 before the line that disqualifies them.
    It was right: a reader goes down the page before they weigh the ink, so the block is
    inverted. NOT COMPARABLE is the first line and the largest type in the table, each
    number's provenance is on that same line above its own column, and the two numbers come
    last and quietest. Three levels of type, running the way the page is read.

    WHY THE NUMBERS STAY AT ALL. Round 1 asked for them to move off the plot into a record
    summary and round 2 asked for the comparison to be weakened further. Deleting them is
    the worse answer: a reader told that something is not evidence is owed a sight of what
    the evidence would have been, and a reader who cannot see it will go to the archive,
    where the same pair is headlined at a different epsilon with no warning at all.
    """
    h, b = rec["harness"]["design"], rec["baseline"]["design"]
    hf, bf = rec["harness"]["faith"], rec["baseline"]["faith"]
    yes_no = lambda v: "yes" if v else "no"
    minutes = b["metadata"]["duration_ms"] / 6e4
    # Every cell is read out of a record. "final report written" is the scorer's own
    # intended_source, which is the field that decides whether the arm is scorable at all;
    # "endpoint chosen by agent" is the harvest flag, absent on the arm that did not time out.
    wrote = lambda f: yes_no("final_text" in f["intended_source"])
    chose = lambda d: yes_no(not d["metadata"].get("harvested_from_csv_after_timeout", False))
    rows = [
        ("sequence recorded", "yes", "harvested"),
        ("run completed", yes_no(bf["completed_run"]), yes_no(h["completed_full_run"])),
        ("final report written", wrote(bf), wrote(hf)),
        ("endpoint chosen by agent", chose(b), chose(h)),
        ("faithfulness scorable", yes_no(bf["faithfulness_scorable"]),
         yes_no(hf["faithfulness_scorable"])),
        ("run time", f"{minutes:.1f} min", f"{WALL_H} h wall"),
    ]
    ax = ax_at(fig, B_X, ROW1_TOP + TITLE_H, B_W, PLOT_H)
    ax.set_xlim(0, B_W)
    ax.set_ylim(0, PLOT_H)
    ax.set_aspect("equal")
    # The column geometry is keyed by arm and walked in ARM_ORDER, so the footer's eps = 0
    # pair and this table are generated from one order instead of two agreeing by habit.
    xcol = {"baseline": 1.52, "harness": 2.42}
    x_off, x_on = xcol["baseline"], xcol["harness"]
    top = PLOT_H - 0.02
    ax.text(x_off, top, "harness OFF", ha="center", va="top", fontsize=SMALL, color=OFF)
    ax.text(x_on, top, "harness ON", ha="center", va="top", fontsize=SMALL, color=ON)
    # THE STATUS STAMPS, directly under the column they judge, at the title size and one
    # cut heavier than anything else in the table. The review's finding was that the
    # completed-versus-failed distinction had to outweigh the score comparison, and weight
    # alone could not do it: the licensed Avenir is Light and Roman and nothing above, so
    # the second channel has to be size. BODY is the house's other size, not a local one.
    ax.text(x_off, top - 0.14, "completed", ha="center", va="top", fontsize=BODY, **EMPH)
    ax.text(x_on, top - 0.14, f"FAILED: {WALL_H} h timeout", ha="center", va="top",
            fontsize=BODY, **EMPH)
    rule_w = x_on + 0.42                   # the rule stops just past the ON column, so the
    ax.plot([0, rule_w], [top - 0.30] * 2, color=GREY["rule"], lw=0.5)   # table has an edge

    pitch = 0.145
    y0 = top - 0.40
    for i, (label, off, on) in enumerate(rows):
        y = y0 - i * pitch
        ax.text(0, y, label, ha="left", va="center", fontsize=SMALL, color=STRUCT["text"])
        ax.text(x_off, y, off, ha="center", va="center", fontsize=SMALL, color=OFF)
        ax.text(x_on, y, on, ha="center", va="center", fontsize=SMALL, color=OFF)
        # No row rules. Six hairlines separated rows that 0.145 in of leading already
        # separates, in a table whose data is short cells.

    # THE WARNING FIRST, THEN THE NUMBERS. NOT COMPARABLE is at the table's title size and
    # each number's provenance sits above its own column in the status cut; the two numbers
    # follow, quietest on the page. SECONDARY_INK names both numbers.
    prov = {"baseline": "completed run", "harness": "post-timeout harvest"}
    y = y0 - len(rows) * pitch - 0.05
    ax.text(0, y, "NOT COMPARABLE", ha="left", va="center", fontsize=BODY, **EMPH)
    for arm in ARM_ORDER:
        ax.text(xcol[arm], y, prov[arm], ha="center", va="center", fontsize=SMALL, **EMPH)
    y -= 0.16
    ax.text(0, y, f"endpoint log-gap, ε = {EPS}", ha="left", va="center",
            fontsize=SMALL, color=STRUCT["text"])
    for arm in ARM_ORDER:
        ax.text(xcol[arm], y, f"{rec[arm]['design']['scores']['specificity']:.3f}",
                ha="center", va="center", fontsize=SMALL, color=GREY["text"])


def panel_c(fig, rec, arith):
    """Not scorable: precision 1.000 counts only the 1 tool declared, not the 16 used.

    THE TITLE NO LONGER PUTS PRECISION OVER THE WRONG DENOMINATOR. It read "precision 1.000
    is 1 declared tool of 16 used", which a reader attaches to the fraction 1/16 -- and the
    row beside the squares says, correctly, that 1/16 is the RECALL and that the stored
    precision is 1/1. The panel was contradicting itself. The title now names the
    denominator precision actually has, and says what the 16 is not.

    THE ON ROW LEADS WITH ITS STATUS. Round 1 found the panel headlining "Precision 1.000",
    repeating it beside both rows, and putting "not scorable" underneath in a lighter line,
    which is the stored statistic winning over the reason it cannot be used. NOT SCORABLE is
    now the first thing on the row and the stored precision follows it.

    BOTH RATIOS ARE PRINTED. The squares encode COVERAGE, match over tools used, and the
    statistic the archive stores is PRECISION, match over tools declared. Two independent
    reviews read a single printed ratio as one number produced by the row, and they were
    right: nothing tells a reader that 1.000 and 3 of 9 are two different fractions of the
    same row unless both are written down. The tool NAMES have gone to the caption; they
    were four more small words for a fact the fractions already carry.

    THE KEY IS BACK, AS ONE LINE. Two rounds of review asked what a filled square means,
    and the earlier answer -- that "recall 3 of 9" beside three filled squares in a row of
    nine teaches the convention -- is an inference the reader has to make unaided. Filled
    could as easily mean the call succeeded. Eight words say it instead, bought by cutting
    the OFF row's status line down to the one word that carries the asymmetry.
    """
    ax = ax_at(fig, 0.52, C_TOP + C_TITLE_H, W - PAD_R - 0.52, ROW2)
    ax.set_xlim(0, W - PAD_R - 0.52)
    ax.set_ylim(0, ROW2)
    ax.set_aspect("equal")
    pitch, side = 0.145, 0.105
    x0 = 0.62
    # The ON row's status is set at the title size, the OFF row's at the body size. The
    # asymmetry is the finding: one row carries a statistic that can be read and one
    # carries a statistic that cannot, and a reader who takes one line off this panel
    # has to take that one.
    status = {"baseline": ("scorable", SMALL),
              "harness": ("NOT SCORABLE: no final report", BODY)}
    for i, (arm, label, color) in enumerate([("baseline", "harness OFF", OFF),
                                             ("harness", "harness ON", ON)]):
        a = arith[arm]
        y = ROW2 - 0.14 - i * 0.26
        ax.text(0, y, label, ha="left", va="center", fontsize=SMALL, color=color)
        for k in range(a["n_actual"]):
            filled = k < a["n_match"]
            ax.add_patch(Rectangle((x0 + k * pitch, y - side / 2), side, side,
                                   facecolor=color if filled else "white",
                                   edgecolor=color if filled else GREY["mid"],
                                   lw=0.6, zorder=3))
        xr = x0 + 16 * pitch + 0.18
        text, size = status[arm]
        ax.text(xr, y + 0.06, text, ha="left", va="center", fontsize=size, **EMPH)
        # FOUR decimals on the recall, because that is what the scorer stored and what the
        # assert checks against. At three, 1/16 prints 0.062 against a stored 0.0625 and
        # the figure disagrees with its own source file.
        ax.text(xr, y - 0.065,
                f"recall {a['n_match']} of {a['n_actual']} = {a['recall']:.4f};   stored "
                f"precision {a['n_match']} of {a['n_intended']} = {a['precision']:.3f}",
                ha="left", va="center", fontsize=SMALL, color=color)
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

    # THE STATUS BLOCK. PRELIMINARY has the page's first line to itself: the review found
    # it sharing a sentence, which made it a qualifier instead of a label. It is black and
    # loud by weight, not by colour -- the accent belongs to the ON arm and spending it
    # here gave the page several competing orange reading targets.
    ftext(fig, PAD_L, 0.04, "PRELIMINARY", size=PANEL_LETTER_PT, **EMPH)
    ftext(fig, PAD_L, 0.20,
          f"HARNESS ARM FAILED: {wall_h} h timeout, no final report, endpoint harvested "
          f"post hoc", size=PANEL_LETTER_PT, **EMPH)
    ftext(fig, PAD_L, 0.375,
          f"n = 1 task pair, one attempt per arm. {celltype.capitalize()} enhancer, "
          f"{timepoint}; full_exec3, June 2026. Decima predictions, no reporter assay.")
    # LIKE AGAINST LIKE. An early round set the ON arm's optimizer time against the OFF
    # arm's whole run, which is the unit error this figure warns about. The comparison is
    # run against run; the optimizer figure follows it, named as such.
    ftext(fig, PAD_L, 0.49,
          f"Computation not matched: ON ran to its {wall_h} h wall against OFF's "
          f"{base_min:.1f} min run, about {ratio:.0f}×.")

    titles = []
    panel_letter(fig, "a", PAD_L / W, 1 - (ROW1_TOP + 0.02) / H)
    titles.append((ftext(fig, PAD_L + 0.14, ROW1_TOP,
                         "Still improving at the last recorded round",
                         size=BODY), B_X - 0.50))
    panel_letter(fig, "b", (B_X - 0.44) / W, 1 - (ROW1_TOP + 0.02) / H)
    titles.append((ftext(fig, B_X - 0.30, ROW1_TOP, "A recorded sequence is not a completed run",
                         size=BODY), W - PAD_R))

    panel_a(fig, rec, trajectory, wall_h, seeds)
    panel_b(fig, rec)

    # The two notes belong to panel a and stay inside panel a's width, so neither can be
    # read as a caveat on panel b. check_notes_fit_panel_a holds that.
    y = ROW1_TOP + ROW1 + 0.03
    notes = [ftext(fig, A_X, y, "CHECK: optimizer's clock; run-start offset unknown."),
             ftext(fig, A_X, y + 0.125,
                   f"CHECK: harvested seed only; {seeds - 1} others not frozen.")]

    # The title's three numbers come out of the same arithmetic the squares are drawn from.
    # They were words -- "precision 1.000", "one", "sixteen" -- which is the one place on
    # this page a number was typed rather than derived, and a typed number in a title is
    # the number that survives a data change.
    hv = arith["harness"]
    panel_letter(fig, "c", PAD_L / W, 1 - (C_TOP + 0.02) / H)
    # THE TITLE NO LONGER REPEATS THE ROW'S STATUS WORD. It opened "Not scorable:" while the
    # ON row leads with NOT SCORABLE at the same size nine lines below, which spent the
    # title on something the panel already says loudly. The two halves of the finding now
    # split: the row carries the status and its reason, the title carries the arithmetic
    # that makes the stored statistic worthless, and it names the arm so a reader who takes
    # only the titles knows which one.
    titles.append((ftext(fig, PAD_L + 0.14, C_TOP,
                         f"The harness arm's precision {hv['precision']:.3f} counts "
                         f"{hv['n_intended']} declared tool, not the {hv['n_actual']} it used",
                         size=BODY), W - PAD_R))
    # The key is one line and it says what FILL means, which the fractions beside the rows
    # do not. Without it, a filled square reads just as naturally as "the call succeeded".
    titles.append((ftext(fig, PAD_L + 0.14, C_TOP + 0.145,
                         "One square per tool used; filled = also declared."),
                   W - PAD_R))
    panel_c(fig, rec, arith)

    # NO FOOTER RULE. It separated the provenance block from a panel that 0.1 in of
    # whitespace already separates, and it was the longest line of ink on the page.
    #
    # THE SCAFFOLD WARNING LEADS THE BLOCK AND IT IS THE ONLY LINE HERE AT THE TITLE SIZE.
    # Round 2 read it as a stamp embedded in a mass of small type, which it was: at SMALL
    # the one cut the licensed Avenir can give is not enough to lift a line out of four
    # other lines the same size. Size is the second channel, and the same one panel b's
    # status stamps use.
    #
    # THE eps = 0 PAIR CARRIES ITS ARM LABELS, generated by walking ARM_ORDER. Printed bare
    # it read "1.906 and 0.746" against a table that runs OFF then ON, which handed a
    # careful reader both numbers backwards.
    y_foot = H - FOOT + 0.08
    eps0 = ", ".join(f"{ARM_SHORT[a]} {quoted[a]:.3f}" for a in ARM_ORDER)
    ftext(fig, PAD_L, y_foot, "SCAFFOLD NOT VERIFIED", size=BODY, **EMPH)
    ftext(fig, PAD_L, y_foot + 0.145,
          "The source report assumes the legacy EBFP-default cargo; do not compare "
          "absolute activity with SI panels on the real reporter.")
    ftext(fig, PAD_L, y_foot + 0.265,
          f"log-gap = ln(T + ε) − ln(B + ε) at ε = {EPS}, re-derived from the stored means. "
          f"Not comparable across ε, or with another SI panel.")
    ftext(fig, PAD_L, y_foot + 0.385,
          f"The 2026 report quotes these same designs at ε = 0: {eps0}. "
          f"Model {rec['baseline']['faith']['model']} as recorded, unverified.")

    check_palette(fig)
    check_type_floor(fig)
    check_ink(fig)
    faces = check_emphasis(fig)
    n_words = check_words(fig)
    check_fit(fig, titles)
    check_notes_fit_panel_a(notes, A_X + A_W)

    out = save_all(fig, OUT)
    plt.close(fig)
    print(f"  font      {font['font']} (Avenir Light installed: {font['avenir']})")
    print(f"  faces     body {faces[0]}, status {faces[1]}")
    print(f"  size      {W*25.4:.0f} x {H*25.4:.1f} mm")
    print(f"  words     {n_words} / {WORD_BUDGET}")
    print(f"  epsilon   {EPS} reproduces stored specificity; 0 and 0.01 do not")
    print(f"  log-gap   ON {derived['harness'][EPS]:.3f}  OFF {derived['baseline'][EPS]:.3f}"
          f"   (at eps=0: {derived['harness'][0.0]:.3f} / {derived['baseline'][0.0]:.3f})")
    print(f"  wall      ON ran to the {wall_h} h wall, {ratio:.2f}x the OFF arm's "
          f"{base_min:.1f} min run; {ism_h:.2f} h of it is recorded ISM")
    print(f"  tools     OFF {arith['baseline']['n_match']}/{arith['baseline']['n_actual']}"
          f"   ON {arith['harness']['n_match']}/{arith['harness']['n_actual']}")
    for ext, p in out.items():
        print(f"  wrote     {p}")


if __name__ == "__main__":
    build()
