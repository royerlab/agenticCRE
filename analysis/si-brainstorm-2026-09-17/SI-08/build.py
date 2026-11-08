#!/usr/bin/env python3
"""Rebuild SI-8 from frozen data only. No model calls, no repository imports.

What this figure is
-------------------
60 plan-only runs: 2 models x 3 prompt targets x 10 repeats, recorded May 2026. The
runner set ``allowed_tools = ["Read"]`` and ``max_turns = 5``, and the prompt said "Do NOT
call any tools". All 60 runs record zero tool calls. Every value drawn here was parsed out
of a YAML block in the model's reply. Nothing was executed.

Panels
------
a  Every parsed field in every run: 2 models x 3 targets x 10 repeats x 6 fields.
b  The departure count under four counting units, including one the metric excludes.
c  The prompt's own menu per field, with every value observed and its count.

Round-2 changes, against the independent review of round 1
----------------------------------------------------------
1. The headline claimed the five menu fields "agree" and the open field "does not". Four
   departures and 47/60 contradict an absolute claim. It now prints both counts.
2. ``weight="bold"`` resolved to AvenirLight.ttf on this machine: there is no bold face in
   the body chain, so every emphasis in round 1 rendered at the body weight. Emphasis now
   sets ``fontfamily=EMPH_CHAIN`` (Avenir-Roman, one cut heavier), and ``check_fonts``
   asserts the two faces are different files.
3. The type floor is now SMALL (6 pt) for every text artist, not TINY (5 pt).
4. The accent meant five things. It now means one: departs from its within-target mode.
   Panel c and the open-field annotations are neutral.
5. Prose cut from about 630 words to a budget asserted on every build.
6. Panel b markers at x = 0 were clipped into semicircles by the axes boundary.
7. Panel c printed "..." where the prompt itself printed the token ``etc``. The token is
   now drawn as the chip it is, so the menu a reader inspects is the whole menu.
8. The target-01 note omitted that the rubric lists MHB_default as an acceptable
   alternative. That list is now parsed from the rubric YAML and asserted.

Round-3 changes, against the independent review of round 2
----------------------------------------------------------
1. Panel c's mode notes were pale 6 pt text hung on the right margin, half a page from the
   chips they described. Each note is now set directly under its own chip, in near-black,
   and names the targets that chip is the mode for. ``MHB_default x19`` carries "modal in
   01" under it, so the count cannot be read as 19 departures.
2. The counts in panel c pool 2 models x 3 targets x 10 repeats. The subtitle now says so;
   before, "x runs of 60" left the pooling to be inferred.
3. The footer was four paragraphs and about 165 words. It is now three statements: plan
   text against measurement, consistency against correctness, and what is unverified. The
   archived 27/30 correction, the rebuild command and the per-item epsilon list moved to
   caption.md, which is where a reader who wants that detail is already looking.
4. "menu-constrained" overclaimed: two of the five menus end in a literal ``etc``, so the
   answer space was not demonstrably closed. The page now says "listed-option", and the
   factual claim it can support -- no run returned a value the prompt had not named --
   stays in panel c. "listed-option" replaces "scored" everywhere on the page, so the five
   fields have ONE name.
5. Panel b's comparison pair now carries the weight: the two run-level rows are set one
   cut heavier, and "published metric" and "adds n_seeds" print in near-black beside the
   grey denominator instead of trailing it in grey.
6. The matrix cell height dropped from 0.122 to 0.112 in and the panel c chip outlines
   lightened, to pay for the under-chip notes and the taller panel b rows.
7. A panel-a assert now checks that the title and the timepoint note cannot collide, and a
   panel-c assert that no two under-chip notes overlap.

Round-4 changes, against the independent review of round 3
----------------------------------------------------------
1. The two headline fractions, 296/300 and 47/60, were never drawn against each other: the
   review could see sparse departures but not their RELATIVE frequency. Panel a now ends in
   two proportion strips in the page's own grey/vermillion, one per decision group, on a
   common length. The listed-option sliver against the n_seeds fifth is the comparison.
2. Panel c's unchosen chips were pale text in a pale outline, which made the never-chosen
   options weaker than the prose above them although they are the menu-order evidence.
   Every chip label is now near-black and the open outlines are GREY["mid"]. The chosen and
   unchosen distinction is carried by the FILL alone, which is the stronger channel.
3. Panel b dropped its first two rows. The decision-level row repeated what panel a's cells
   and the new strips already carry, and the "cells not unanimous" row was a third counting
   unit nobody needed; ``blocks_split`` is still derived and asserted. The panel is now the
   two run-level rows it existed for.
4. The timepoint qualification moved out of the title row, where it competed with a much
   darker title, to its own line under the target headings, in near-black.
5. Prose cut again: panel c's two subtitle lines became one, the footer's three statements
   lost their repeats of "nothing was measured", and the budget dropped from 450 words.

Run with the licensed-font environment:
    /home/yang-joon.kim/.conda/envs/litemind_env/bin/python build.py
"""
from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties, findfont
from matplotlib.lines import Line2D
from matplotlib.patches import FancyBboxPatch, Rectangle

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[2] / "manuscript-figs" / "harness"),
)
from agstyle import (  # noqa: E402
    apply, ax_at, tint, width_in, save_all, panel_letter,
    WONG, GREY, STRUCT, BODY, SMALL, tidy, EMPH_CHAIN,
)

HERE = Path(__file__).resolve().parent
#: Where the renders land. Unset, they stay in this tree under ``_render/``, mirroring the
#: manuscript layout; the installer sets AGCRE_MS_ROOT to a manuscript checkout. Nothing
#: writes into the manuscript repo by default.
import os  # noqa: E402
_MS_ROOT = Path(os.environ.get("AGCRE_MS_ROOT",
                               Path(__file__).resolve().parents[1] / "_render"))
OUT = _MS_ROOT / "supp_figures/Fig2_evaluation/FigS_reproducibility/SI-08"

SCORED = ["oracle", "objective_function", "seed_strategy", "insertion_site", "optimizer"]
OPEN_FIELD = "n_seeds"
ALL_FIELDS = SCORED + [OPEN_FIELD]
FIELD_LABEL = {
    "oracle": "oracle",
    "objective_function": "objective function",
    "seed_strategy": "seed strategy",
    "insertion_site": "insertion site",
    "optimizer": "optimizer",
    "n_seeds": "n_seeds",
}
MODELS = ["sonnet", "opus"]
MODEL_ID = {"sonnet": "claude-sonnet-4-5", "opus": "claude-opus-4-7"}
MODEL_NAME = {"sonnet": "Claude Sonnet 4.5", "opus": "Claude Opus 4.7"}
TARGETS = ["01", "06", "10"]
TARGET_FILE = {"01": "01_mhb_16hpf", "06": "06_neuron_24hpf", "10": "10_vague_muscle"}

ACCENT = WONG["vermillion"]        # the figure's ONE accent: departs from its mode
MATCH = GREY["faint"]              # a decision equal to its within-target mode
INK = STRUCT["text"]               # anything a reader must read
MUTED = GREY["text"]               # secondary labels; still prints at 43% grey
QUIET = STRUCT["muted"]            # chrome labels only
#: An offered-but-unchosen chip: outline only, no fill.  Round 2 lightened this to a tint
#: of GREY["rule"] so it would not compete with the departures; round 3 found the result
#: too faint to read at print size, and the unchosen options are the evidence for the
#: menu-order claim.  The outline is now the mid neutral, and what separates a chosen chip
#: from an unchosen one is the FILL, not the weight of the type or the line.  It stays a
#: neutral rather than STRUCT["edge"], which is a blue-grey, so the page keeps one hue.
CHIP_EDGE = GREY["mid"]

#: Words of prose the page may carry, excluding data values, axis ticks and repeat
#: indices.  Round 1 carried about 630 and was called unreadable at 170 mm; round 2 sat
#: at exactly 500, round 3 at 450, and the reviewer still counted the page too dense.
#: Raising this number is not a way to pass the build; cut a phrase that earns less.
WORD_BUDGET = 410


# ---------------------------------------------------------------------------
# Data.  Every number the figure prints is derived here and asserted here.
# ---------------------------------------------------------------------------

def parse_prompt_menu() -> dict:
    """Pull the YAML template the strict prompt printed, out of the frozen runner.

    The template is the reason this figure needs a panel c: it hands the model a list of
    named options for five fields and an open ``<integer>`` for the sixth.
    """
    src = (HERE / "provenance/strict_prompt_runner.snapshot.py").read_text()
    menu = {}
    for field, body in re.findall(r'"(\w+): <([^>]*)>\\n"', src):
        menu[field] = [tok.strip() for tok in body.split("|")]
    assert set(menu) == set(ALL_FIELDS), f"prompt template fields changed: {sorted(menu)}"
    for f in SCORED:
        assert len(menu[f]) >= 2, f"{f} is no longer a closed menu in the prompt"
    assert menu[OPEN_FIELD] == ["integer"], (
        f"{OPEN_FIELD} is no longer open-ended in the prompt: {menu[OPEN_FIELD]}"
    )
    # Two of the five menus end in a literal "etc".  Panel c draws that token rather than
    # eliding it, so this count is a claim the panel makes and not a rendering detail.
    open_ended = [f for f in SCORED if "etc" in menu[f]]
    assert open_ended == ["objective_function", "insertion_site"], (
        f"the menus that end in 'etc' changed: {open_ended}"
    )
    assert all(menu[f][-1] == "etc" for f in open_ended), "'etc' is no longer the last token"
    return menu


def parse_targets() -> dict:
    """Cell type and timepoint, verbatim from the three target definitions.

    The panel-a note claims the timepoints are the prompts’ own words. Typing them here
    would make that claim unverifiable from the figure, so they are read out of the target
    YAML and each one is asserted to appear in that target’s prompt string.
    """
    out = {}
    for tid in TARGETS:
        txt = (HERE / f"provenance/{TARGET_FILE[tid]}.yaml").read_text()
        blk = re.search(r"^target:\n((?:[ \t]+.*\n|\n)*)", txt, re.M).group(1)

        def field(key, blk=blk):
            m = re.search(rf'^\s*{key}:\s*(?:"([^"]*)"|null)\s*$', blk, re.M)
            assert m, f"target {tid} has no {key} field"
            return m.group(1)

        prompt, cell, time = field("prompt"), field("celltype"), field("timepoint")
        if time is not None:
            assert time in prompt, (
                f"target {tid} timepoint {time!r} is not in its own prompt; the panel-a "
                "note calling these the prompts’ words would be false"
            )
        out[tid] = {"prompt": prompt, "celltype": cell, "timepoint": time}

    assert out["01"]["timepoint"] == "16hpf" and out["06"]["timepoint"] == "24hpf"
    # Target 10 names neither, which is the whole point of that prompt.
    assert out["10"]["celltype"] is None and out["10"]["timepoint"] is None
    assert "muscle" in out["10"]["prompt"].lower(), \
        "target 10 no longer asks for muscle; its block label is now wrong"
    return out


def target_label(tid, t):
    if t["celltype"] and t["timepoint"]:
        return f"{tid}  {t['celltype']}, {t['timepoint']}"
    return f"{tid}  muscle, no cell type or timepoint"


def parse_rubric() -> dict:
    """Preferred and acceptable insertion sites, from the three rubric YAML files.

    Parsed rather than typed, because the footer's "consistency is not correctness" note
    turns on which list ``MHB_default`` is in.
    """
    out = {}
    for tid in TARGETS:
        txt = (HERE / f"provenance/{TARGET_FILE[tid]}.yaml").read_text()
        exp = re.search(r"^expected:\n((?:[ \t]+.*\n|\n)*)", txt, re.M)
        alt = re.search(r"^acceptable_alternatives:\n((?:[ \t]+.*\n|\n)*)", txt, re.M)
        pref = re.search(r'^\s*insertion_site:\s*"([^"]+)"', exp.group(1), re.M) if exp else None
        lst = re.search(r"^\s*insertion_site:\s*\[([^\]]*)\]", alt.group(1), re.M) if alt else None
        out[tid] = {
            "preferred": pref.group(1) if pref else None,
            "acceptable": [t.strip().strip('"') for t in lst.group(1).split(",")] if lst else [],
        }
    return out


def derive() -> dict:
    rows = list(csv.DictReader((HERE / "data/all_decisions_summary.csv").open()))
    assert len(rows) == 60 and all(int(r["n_tool_calls"]) == 0 for r in rows)
    assert len({(r["model"], r["target_id"], r["run_idx"]) for r in rows}) == 60

    menu = parse_prompt_menu()
    targets = parse_targets()
    result = {"menu": menu, "targets": targets,
              "target_label": {t: target_label(t, targets[t]) for t in TARGETS}}
    per_model = {}

    for model in MODELS:
        doc = json.loads((HERE / f"data/reproducibility_summary.{model}.json").read_text())
        assert doc["model"] == MODEL_ID[model]
        assert doc["n_repeats"] == 10
        assert set(doc["all_results"]) == set(TARGETS)

        modes, depart, scored_counts = {}, {}, {}
        runs_scored_clean = runs_all_clean = 0
        for tid in TARGETS:
            # Which five fields the published metric scores is a claim the page makes in
            # panel b and the caption repeats. It is read off the frozen summary, not
            # typed: the summary holds a mode_count for exactly these five, and holding
            # none for n_seeds is what "the metric excludes n_seeds" means.
            assert set(doc["summary"][tid]) == set(SCORED), (
                f"the published metric's field set changed for {model}/{tid}: "
                f"{sorted(doc['summary'][tid])}"
            )
            assert OPEN_FIELD not in doc["summary"][tid], (
                f"{OPEN_FIELD} is now scored by the published metric; panel b's two "
                "run-level rows no longer differ in the way the panel says"
            )
            runs = doc["all_results"][tid]["runs"]
            assert len(runs) == 10 and {r["run_idx"] for r in runs} == set(range(10))
            assert all(r["status"] == "success" and r["yaml_parsed"] for r in runs)
            ref = {int(x["run_idx"]): x for x in rows
                   if x["model"] == model and x["target_id"] == tid}
            assert len(ref) == 10
            for r in runs:
                # Two independent records of the same 300 decisions must agree.
                assert all(ref[r["run_idx"]][a] == r["decisions"][a] for a in SCORED)
                assert isinstance(r["decisions"][OPEN_FIELD], int)

            for f in ALL_FIELDS:
                dist = Counter(str(r["decisions"][f]) for r in runs).most_common()
                assert len(dist) == 1 or dist[0][1] > dist[1][1], (
                    f"tied mode for {model}/{tid}/{f}: {dist}"
                )
                modes[(tid, f)] = dist[0][0]
                if f in SCORED:
                    scored_counts[(tid, f)] = dist[0][1]
                    assert dist[0][1] == doc["summary"][tid][f]["mode_count"]
            for r in runs:
                flags = {f: str(r["decisions"][f]) != modes[(tid, f)] for f in ALL_FIELDS}
                depart[(tid, r["run_idx"])] = flags
                runs_scored_clean += not any(flags[f] for f in SCORED)
                runs_all_clean += not any(flags.values())

        d_scored = sum(v[f] for v in depart.values() for f in SCORED)
        d_open = sum(v[OPEN_FIELD] for v in depart.values())
        n_blocks_split = sum(scored_counts[k] < 10 for k in scored_counts)
        # Independent derivation of the same quantity, from the mode counts.
        assert d_scored == sum(10 - c for c in scored_counts.values())
        per_model[model] = {
            "modes": modes, "depart": depart,
            "scored_decisions_matching": 150 - d_scored,
            "scored_decisions_departing": d_scored,
            "blocks_split": n_blocks_split,
            "runs_scored_clean": runs_scored_clean,
            "runs_scored_departing": 30 - runs_scored_clean,
            "runs_all_clean": runs_all_clean,
            "runs_all_departing": 30 - runs_all_clean,
            "n_seeds_departing_runs": d_open,
            "n_seeds_matching_runs": 30 - d_open,
        }

    s, o = per_model["sonnet"], per_model["opus"]
    # The published numbers, re-derived.  The archived 27/30 Sonnet figure is wrong.
    assert [s["scored_decisions_matching"], 15 - s["blocks_split"], s["runs_scored_clean"]] \
        == [146, 12, 26], "Sonnet scored totals moved"
    assert [o["scored_decisions_matching"], 15 - o["blocks_split"], o["runs_scored_clean"]] \
        == [150, 15, 30], "Opus scored totals moved"
    # The number the published metric's field selection hides.
    assert [s["runs_all_clean"], o["runs_all_clean"]] == [19, 25], "six-field totals moved"
    assert s["n_seeds_departing_runs"] + o["n_seeds_departing_runs"] == 13

    # The two headline fractions, pooled over both models, as the top line prints them.
    result["headline"] = {
        "scored_matching": s["scored_decisions_matching"] + o["scored_decisions_matching"],
        "scored_total": 300,
        "open_matching": s["n_seeds_matching_runs"] + o["n_seeds_matching_runs"],
        "open_total": 60,
    }
    assert result["headline"]["scored_matching"] == 296
    assert result["headline"]["open_matching"] == 47

    # Both models land on the same 15 modal answers, so "the mode" is one object here.
    assert all(s["modes"][k] == o["modes"][k] for k in s["modes"] if k[1] in SCORED), \
        "the two models no longer share all 15 scored modal answers"

    # Menu order against the modal answer.  This assert IS the panel c claim.
    first = [k for k in s["modes"] if k[1] in SCORED and s["modes"][k] == menu[k[1]][0]]
    other = [k for k in s["modes"] if k[1] in SCORED and s["modes"][k] != menu[k[1]][0]]
    assert len(first) == 14 and other == [("01", "insertion_site")], (
        f"menu-order coincidence changed: {len(first)} first-option modes, other={other}"
    )
    result["modal_is_first_option"] = len(first)
    result["modal_not_first_option"] = other

    # Every value observed, over all 60 runs, per field.
    observed = {f: Counter() for f in ALL_FIELDS}
    for model in MODELS:
        doc = json.loads((HERE / f"data/reproducibility_summary.{model}.json").read_text())
        for tid in TARGETS:
            for r in doc["all_results"][tid]["runs"]:
                for f in ALL_FIELDS:
                    observed[f][str(r["decisions"][f])] += 1
    for f in ALL_FIELDS:
        assert sum(observed[f].values()) == 60, f"{f} value counts do not sum to 60"
        if f in SCORED:
            allowed = set(menu[f]) - {"etc"}
            assert set(observed[f]) <= allowed, (
                f"{f} took a value the prompt never offered: {set(observed[f]) - allowed}"
            )
    result["observed"] = {f: observed[f].most_common() for f in ALL_FIELDS}

    # The rubric's own expectation, for the "consistency is not correctness" note.
    rubric = parse_rubric()
    mode01 = s["modes"][("01", "insertion_site")]
    assert rubric["01"]["preferred"] == "pIGLET14a" and mode01 == "MHB_default", \
        "the target-01 rubric/mode disagreement this figure annotates has changed"
    assert mode01 in rubric["01"]["acceptable"], (
        f"{mode01} is no longer an acceptable alternative in the target-01 rubric; "
        "the footer sentence is now wrong"
    )
    assert rubric["10"]["preferred"] is None, \
        "target 10 now carries an expected plan; the scope note is stale"
    result["rubric_insertion_site"] = rubric

    # The four scored departures, named, so the panel-a note is derived and not typed.
    sonnet_doc = json.loads((HERE / "data/reproducibility_summary.sonnet.json").read_text())
    named = []
    for tid in TARGETS:
        for ridx in range(10):
            for f in SCORED:
                if s["depart"][(tid, ridx)][f]:
                    v = sonnet_doc["all_results"][tid]["runs"][ridx]["decisions"][f]
                    named.append((tid, ridx, f, v))
    assert len(named) == 4 and o["scored_decisions_departing"] == 0
    result["named_scored_departures"] = named
    result["per_model"] = {
        m: {k: v for k, v in per_model[m].items() if k not in ("modes", "depart")}
        for m in MODELS
    }
    result["_live"] = per_model
    result["scope"] = {
        "runs": 60, "models": 2, "targets": 3, "repeats": 10,
        "recorded_tool_calls": 0,
        "allowed_tools": ["Read"], "max_turns": 5,
        "executed": "nothing: no oracle call, no optimizer step, no sequence, no assay",
        "fields_parsed_from": "the YAML block in the model's reply text",
        "definition": "a departure is a value unequal to the mode of its own "
                      "model x target x field cell; descriptive, not accuracy",
    }
    return result


# ---------------------------------------------------------------------------
# Drawing
# ---------------------------------------------------------------------------

W = width_in("full")          # 170 mm
H = 7.80                      # 198.1 mm
MARGIN = 0.11                 # left and right page margin, inches
TEXT_W = W - 2 * MARGIN
LEAD = 0.114                  # baseline-to-baseline for a 6 pt running line

# Panel a.  The cell is 0.112 in rather than round 2's 0.122: the matrix repeats a grey
# square 360 times and the review called that weight a competitor to the 17 departures.
A_TITLE = 0.90
A_HEAD = 1.05
#: The timepoint qualification has its own line under the target headings. On the title
#: baseline it sat beside a title one cut heavier and three sizes larger, and the round-3
#: review missed it there.
A_NOTE = A_HEAD + 0.125
A_LAB_R, A_X0, A_BLOCK_W, A_GAP = 1.30, 1.38, 1.58, 0.20
A_CELL_H, A_SPLIT = 0.112, 0.046
A_BLOCK_H = 5 * A_CELL_H + A_SPLIT + A_CELL_H   # 0.718
A_ROW_TOP = {"sonnet": 1.33, "opus": 1.33 + A_BLOCK_H + 0.27}   # 2.318
A_BOT = A_ROW_TOP["opus"] + A_BLOCK_H           # 2.876
# The two proportion strips that close panel a: one per decision group, drawn at the same
# length so the vermillion share is the comparison a reader makes.
A_STRIP_TOP = A_BOT + 0.42
A_STRIP_W, A_STRIP_H, A_STRIP_PITCH = 2.30, 0.092, 0.152

# Panel b.  Two rows, not four: the decision-level row repeated panel a and the new
# strips, and the "cells not unanimous" row was a third counting unit.
B_TITLE = 4.09
# The Opus markers at exactly 0% are drawn unclipped and so hang about 0.03 in to the
# left of the axes, into the label gutter. The gutter is 0.14 in, not 0.08.
B_LAB_R, B_X0, B_W = 2.36, 2.50, 1.82
B_TOP, B_ROW_H = 4.31, 0.230
B_COL = {"sonnet": B_X0 + B_W + 0.20, "opus": B_X0 + B_W + 1.10}

# Panel c.  A row is C_ROW_H tall, plus C_NOTE_H when it carries under-chip mode notes.
C_TITLE = 5.07
C_X0, C_TOP, C_ROW_H, C_NOTE_H = 1.38, 5.39, 0.175, 0.105
C_NOTE_DY = 0.247             # note baseline, measured from that row's top
C_CHIP_DROP, C_CHIP_H = 0.150, 0.118   # chip box bottom below the row top, and its height
C_SUB_LEAD = 0.125            # subtitle baseline-to-baseline
C_ANNOTATED = 3               # rows with more than one value chosen; asserted in derive()
C_BOT = C_TOP + 6 * C_ROW_H + C_ANNOTATED * C_NOTE_H
FOOT_TOP = C_BOT + 0.22


def fp(size, emph=False):
    return dict(size=size, **({"fontfamily": EMPH_CHAIN} if emph else {}))


def text_w(fig, s, size, emph=False):
    """Width of *s* in inches, measured, so a chip is never sized by eye."""
    t = fig.text(0, 0, s, **fp(size, emph))
    fig.canvas.draw()
    w = t.get_window_extent(fig.canvas.get_renderer()).width / fig.dpi
    t.remove()
    return w


def wrap(fig, s, max_w, size, emph=False):
    """Greedy wrap of *s* to *max_w* inches, measured rather than counted.

    Every running line of this figure goes through here, so no line can reach the page
    edge whatever the derived numbers turn out to be.
    """
    out, line = [], ""
    for word in s.split():
        trial = f"{line} {word}".strip()
        if line and text_w(fig, trial, size, emph) > max_w:
            out.append(line)
            line = word
        else:
            line = trial
    if line:
        out.append(line)
    return out


def ytop(fig, y_in):
    """Figure-fraction y for an inch offset measured from the top."""
    return 1 - y_in / H


def xf(x_in):
    return x_in / W


def ftext(fig, x_in, y_in, s, size=SMALL, color=INK, ha="left", va="baseline",
          emph=False, **kw):
    return fig.text(xf(x_in), ytop(fig, y_in), s, color=color, ha=ha, va=va,
                    **fp(size, emph), **kw)


def para(fig, x_in, y_in, s, size=SMALL, color=INK, max_w=None, lead=LEAD,
         emph=False, **kw):
    """Draw *s* wrapped. Returns the baseline y of the line after the last one."""
    max_w = max_w if max_w is not None else (W - MARGIN - x_in)
    for i, line in enumerate(wrap(fig, s, max_w, size, emph)):
        ftext(fig, x_in, y_in + i * lead, line, size=size, color=color, emph=emph, **kw)
        n = i + 1
    return y_in + n * lead


def rule(fig, y_in, color=GREY["rule"]):
    """A hairline across the text column.

    Drawn as a figure-level line, not an axhline inside a 0.001-inch axes: that axes is
    0.3 px tall at 300 dpi and clipped the 0.4 pt line away, so neither rule rendered in
    rounds 0 or 1 and the separation they were placed to make was never on the page.
    """
    fig.add_artist(Line2D([xf(MARGIN), xf(W - MARGIN)], [ytop(fig, y_in)] * 2,
                          transform=fig.transFigure, color=color, lw=0.4,
                          solid_capstyle="butt"))


def draw_header(fig, R):
    h = R["headline"]
    # "listed-option", not "menu-constrained": two of the five menus end in a literal
    # "etc", so these runs show that every answer WAS a named option, not that no other
    # answer was available.
    y = para(fig, MARGIN, 0.20,
             f"{h['scored_matching']} of {h['scored_total']} listed-option decisions "
             f"match their mode; the one open integer field matches in "
             f"{h['open_matching']} of {h['open_total']} runs",
             size=9, emph=True, lead=0.16)
    y = para(fig, MARGIN, y + 0.07,
             "60 plan-only runs: 2 models × 3 prompts × 10 repeats, May 2026. "
             "0 tool calls in all 60: every value below was parsed from YAML in the "
             "reply. Nothing was executed.", size=7, lead=0.135)
    rule(fig, y - 0.02)


def draw_panel_a(fig, R):
    live = R["_live"]
    d_scored = live["sonnet"]["scored_decisions_departing"] + \
        live["opus"]["scored_decisions_departing"]
    d_open = live["sonnet"]["n_seeds_departing_runs"] + live["opus"]["n_seeds_departing_runs"]

    panel_letter(fig, "a", x=xf(MARGIN), y=ytop(fig, A_TITLE - 0.075))
    title = ftext(fig, 0.30, A_TITLE,
                  f"All {d_scored} listed-option departures are Sonnet; n_seeds departs in "
                  f"{d_open} of 60", size=7.5, emph=True)

    heads = []
    for ti, tid in enumerate(TARGETS):
        x0 = A_X0 + ti * (A_BLOCK_W + A_GAP)
        heads.append(ftext(fig, x0, A_HEAD, R["target_label"][tid], size=SMALL, color=INK))

    # The hpf qualification sits under the headings it qualifies, in the same ink, and
    # quotes the two timepoints as the target definitions spell them.
    tps = ", ".join(f"“{R['targets'][t]['timepoint']}”" for t in ("01", "06"))
    note = ftext(fig, A_X0, A_NOTE,
                 f"{tps} are the prompts’ wording, not atlas checkpoints",
                 size=SMALL, color=INK)
    # Title and note are both derived strings that can grow. The title now owns the whole
    # text column, and the note has to stay inside the band between the headings and the
    # first row of cells, so both are measured rather than trusted.
    fig.canvas.draw()
    rend = fig.canvas.get_renderer()
    assert title.get_window_extent(rend).x1 / fig.dpi < W - MARGIN - 0.20, (
        "panel a title reaches the right margin"
    )
    nb = note.get_window_extent(rend)
    assert nb.y1 < min(h.get_window_extent(rend).y0 for h in heads), \
        "the timepoint note overlaps the target headings"
    assert nb.y0 / fig.dpi > H - A_ROW_TOP["sonnet"] + 0.010, \
        "the timepoint note overlaps the first row of cells"

    for model in MODELS:
        top = A_ROW_TOP[model]
        # The name sits above its block. Centring it on the block put it on the same
        # baseline as "insertion site", and the two touched: the field labels are right
        # aligned into the same horizontal band the left margin would have to use. What
        # the round-3 layout actually lacked was air under "no menu given", so the gap
        # between the two blocks carries it.
        ftext(fig, MARGIN, top - 0.05, MODEL_NAME[model], size=SMALL, emph=True)
        for fi, f in enumerate(ALL_FIELDS):
            y = top + fi * A_CELL_H + (A_SPLIT if f == OPEN_FIELD else 0)
            openf = f == OPEN_FIELD
            ftext(fig, A_LAB_R, y + A_CELL_H * 0.64, FIELD_LABEL[f], size=SMALL, ha="right",
                  color=INK, emph=openf)
        if model == MODELS[0]:
            ftext(fig, A_LAB_R, A_ROW_TOP[model] + 5 * A_CELL_H + A_SPLIT + A_CELL_H * 1.52,
                  "no menu given", size=SMALL, ha="right", color=INK)

        for ti, tid in enumerate(TARGETS):
            x0 = A_X0 + ti * (A_BLOCK_W + A_GAP)
            cw = A_BLOCK_W / 10
            for ridx in range(10):
                flags = live[model]["depart"][(tid, ridx)]
                for fi, f in enumerate(ALL_FIELDS):
                    y = top + fi * A_CELL_H + (A_SPLIT if f == OPEN_FIELD else 0)
                    bad = flags[f]
                    rect = Rectangle(
                        (xf(x0 + ridx * cw + 0.006), ytop(fig, y + A_CELL_H - 0.012)),
                        (cw - 0.012) / W, (A_CELL_H - 0.024) / H,
                        transform=fig.transFigure,
                        facecolor=ACCENT if bad else MATCH, edgecolor="none")
                    fig.add_artist(rect)
                    if f == OPEN_FIELD:
                        v = R["_runs"][model][tid][ridx][OPEN_FIELD]
                        ftext(fig, x0 + (ridx + 0.5) * cw, y + A_CELL_H * 0.66,
                              str(v), size=SMALL, ha="center",
                              color="white" if bad else INK)

    # Run index, once, under the lower block.
    bot = A_BOT
    for ti in range(3):
        x0 = A_X0 + ti * (A_BLOCK_W + A_GAP)
        cw = A_BLOCK_W / 10
        for ridx in range(10):
            ftext(fig, x0 + (ridx + 0.5) * cw, bot + 0.11, str(ridx),
                  size=SMALL, ha="center", color=MUTED)
    ftext(fig, A_LAB_R, bot + 0.11, "repeat", size=SMALL, ha="right", color=MUTED)

    # Direct labelling, in place of a legend box.
    # The swatch is centred on the x-height of its own label, not hung below the
    # baseline: at 6 pt a 14 px offset reads as two separate rows.
    key_x, key_base = A_X0, bot + 0.24
    for dx, face, col, lab in [
            (0.0, MATCH, INK, "matches its model × target × field mode"),
            (2.05, ACCENT, ACCENT, "departs from it")]:
        fig.add_artist(Rectangle(
            (xf(key_x + dx), ytop(fig, key_base + 0.012)), 0.062 / W, 0.072 / H,
            transform=fig.transFigure, facecolor=face, edgecolor="none"))
        ftext(fig, key_x + dx + 0.082, key_base, lab, size=SMALL, color=col)

    # The two headline fractions, drawn against each other.  Round 3 could see that the
    # departures were sparse but not how much sparser the five listed-option fields are
    # than the one open one: panel a spreads 4 of 300 over 360 cells, and panel b changed
    # both the counting unit and the grouping.  Both strips are the same length, so the
    # vermillion share IS the rate, and the two rates are read in one glance.
    h = R["headline"]
    strips = [("five listed-option fields", h["scored_matching"], h["scored_total"]),
              (FIELD_LABEL[OPEN_FIELD], h["open_matching"], h["open_total"])]
    ftext(fig, A_X0, A_STRIP_TOP - 0.052,
          "per decision, all 60 runs pooled", size=SMALL, color=INK)
    for i, (lab, match, total) in enumerate(strips):
        top = A_STRIP_TOP + i * A_STRIP_PITCH
        mid = top + A_STRIP_H * 0.72
        ftext(fig, A_LAB_R, mid, lab, size=SMALL, ha="right", color=INK)
        frac = match / total
        for x_in, w_in, face in [(A_X0, A_STRIP_W * frac, MATCH),
                                 (A_X0 + A_STRIP_W * frac, A_STRIP_W * (1 - frac), ACCENT)]:
            fig.add_artist(Rectangle(
                (xf(x_in), ytop(fig, top + A_STRIP_H)), w_in / W, A_STRIP_H / H,
                transform=fig.transFigure, facecolor=face, edgecolor="none"))
        # agstyle records that GREY["faint"] is a 10% step from paper and a laser print can
        # drop it. A 12 mm cell surviving as a gap in a row is still legible; a 58 mm bar
        # losing its fill would leave the orange share floating with no denominator. The
        # hairline keeps the bar's full extent on the page whatever happens to the fill.
        fig.add_artist(Rectangle(
            (xf(A_X0), ytop(fig, top + A_STRIP_H)), A_STRIP_W / W, A_STRIP_H / H,
            transform=fig.transFigure, facecolor="none", edgecolor=GREY["rule"],
            linewidth=0.4))
        ftext(fig, A_X0 + A_STRIP_W + 0.09, mid,
              f"{match} of {total} match, {100 * (1 - frac):.1f}% depart",
              size=SMALL, color=INK)
    # 4 of 300 is 0.031 in of vermillion at this length: thin, and it has to stay drawable.
    assert A_STRIP_W * (1 - h["scored_matching"] / h["scored_total"]) > 0.02, \
        "the listed-option strip's departing segment is too thin to render"

    by_val = {}
    for t, r, f, v in R["named_scored_departures"]:
        by_val.setdefault((FIELD_LABEL[f], v), []).append(f"{t}/{r}")
    bits = "; ".join(f"{f} → {v} ×{len(w)}" for (f, v), w in by_val.items())
    return para(fig, MARGIN, A_STRIP_TOP + 2 * A_STRIP_PITCH + 0.09,
                f"Sonnet’s {d_scored}: {bits}.", size=SMALL, color=INK)


def draw_panel_b(fig, R):
    live = R["_live"]
    # These two rows are the comparison this panel exists for, and after round 3 they are
    # the only two: a decision-level row said what panel a's cells and panel a's strips
    # already say, and a "cells not unanimous" row was a third counting unit carrying no
    # argument. ``blocks_split`` is still derived and asserted in derive(); it is simply
    # not drawn.
    units = [
        ("Runs: five listed-option fields", 30, "runs_scored_departing", "published metric"),
        ("Runs: all six fields", 30, "runs_all_departing", "adds n_seeds"),
    ]
    o_last = live["opus"]["runs_all_departing"]
    panel_letter(fig, "b", x=xf(MARGIN), y=ytop(fig, B_TITLE - 0.075))
    ftext(fig, 0.30, B_TITLE,
          f"Counting n_seeds moves Opus from 0 to {o_last} departing runs",
          size=7.5, emph=True)

    ax = ax_at(fig, B_X0, B_TOP, B_W, len(units) * B_ROW_H, frame=True)
    ax.set_xlim(0, 40)
    ax.set_ylim(len(units) - 0.4, -0.6)
    ax.set_xticks([0, 10, 20, 30, 40])
    ax.set_xticklabels(["0", "10", "20", "30", "40%"])
    ax.set_yticks([])
    tidy(ax, keep=("bottom",))
    ax.spines["bottom"].set_bounds(0, 40)
    for gx in (10, 20, 30, 40):
        ax.axvline(gx, color=GREY["faint"], lw=0.4, zorder=0)
    ftext(fig, B_X0, B_TOP - 0.055, "% of the unit departing, each model", size=SMALL, color=INK)

    # Column heads double as the key: the marker is drawn beside the model's own name.
    head_y = B_TOP - 0.055
    for m, marker_kw in [("sonnet", dict(facecolor="white", edgecolor=ACCENT, linewidth=0.9)),
                         ("opus", dict(color=ACCENT))]:
        fig.add_artist(plt.Circle(
            (xf(B_COL[m] + 0.038), ytop(fig, head_y - 0.022)), 0.024 / W,
            transform=fig.transFigure, **marker_kw))
        ftext(fig, B_COL[m] + 0.11, head_y, MODEL_NAME[m].replace("Claude ", ""),
              size=SMALL, color=INK)

    for i, (lab, denom, key, role) in enumerate(units):
        yrow = B_TOP + (i + 0.55) * B_ROW_H
        # Both surviving rows carry the panel's comparison, so both are set a size up.
        strong = True
        ftext(fig, B_LAB_R, yrow, lab, size=6.8 if strong else SMALL, ha="right",
              color=INK, emph=strong)
        if role:
            rw = text_w(fig, role, SMALL, emph=True)
            ftext(fig, B_LAB_R, yrow + 0.108, role, size=SMALL, ha="right",
                  color=INK, emph=True)
            ftext(fig, B_LAB_R - rw - 0.04, yrow + 0.108, f"n = {denom}  ·",
                  size=SMALL, ha="right", color=MUTED)
        else:
            ftext(fig, B_LAB_R, yrow + 0.108, f"n = {denom}",
                  size=SMALL, ha="right", color=MUTED)
        vals = {m: live[m][key] for m in MODELS}
        pcts = {m: 100 * vals[m] / denom for m in MODELS}
        ax.plot([min(pcts.values()), max(pcts.values())], [i, i],
                color=GREY["rule"], lw=0.5, zorder=1, clip_on=False)
        # clip_on=False: three Opus values are exactly 0 and the axes boundary cut their
        # markers into semicircles, giving one model two apparent glyph shapes.
        ax.scatter([pcts["sonnet"]], [i], s=26, facecolor="white", edgecolor=ACCENT,
                   linewidth=0.9, zorder=3, clip_on=False)
        ax.scatter([pcts["opus"]], [i], s=22, color=ACCENT, zorder=3, clip_on=False)
        for m in MODELS:
            ftext(fig, B_COL[m], yrow, f"{vals[m]}  ({pcts[m]:.0f}%)",
                  size=6.8 if strong else SMALL, color=INK, emph=strong)
    return B_TOP + len(units) * B_ROW_H + 0.17     # below the x tick labels


def draw_panel_c(fig, R):
    menu, obs = R["menu"], R["observed"]
    panel_letter(fig, "c", x=xf(MARGIN), y=ytop(fig, C_TITLE - 0.075))
    ftext(fig, 0.30, C_TITLE,
          f"{R['modal_is_first_option']} of 15 modal answers are the first option the "
          f"prompt printed", size=7.5, emph=True)
    # One subtitle, not two. Round 3 read two explanatory lines before the first chip.
    y_sub = para(fig, 0.30, C_TITLE + 0.150,
                 "Options in the prompt’s order. Filled = chosen, ×runs of 60 pooled over "
                 "models and targets; open = never chosen. “etc” is the prompt’s own "
                 "token; no run returned an unlisted value.",
                 size=SMALL, color=INK, lead=C_SUB_LEAD)
    # ``para`` returns the baseline AFTER the last line, so the last line sits one lead up.
    gap = (C_TOP + C_CHIP_DROP - C_CHIP_H) - (y_sub - C_SUB_LEAD)
    assert gap > 0.04, (
        f"panel c's subtitle clears the first chip row by only {gap:.3f} in"
    )

    def chip(x, y, lab, face, edge, textcol, dashed=False):
        """Draw one option. Returns the next x, and this chip's own left edge and width."""
        w = text_w(fig, lab, SMALL) + 0.11
        fig.add_artist(FancyBboxPatch(
            (xf(x), ytop(fig, y + C_CHIP_DROP)), w / W, C_CHIP_H / H,
            boxstyle="round,pad=0.0,rounding_size=0.004", transform=fig.transFigure,
            facecolor=face, edgecolor=edge, linewidth=0.55,
            linestyle=(0, (1.8, 1.1)) if dashed else "solid"))
        ftext(fig, x + w / 2, y + 0.108, lab, size=SMALL, ha="center", color=textcol)
        return x + w + 0.07, x, w

    # Which targets each chosen value is the MODE for.  Without this a reader meets
    # "MHB_default x19" beside "pIGLET14a x41" and reads the smaller one as a deviation,
    # when it is the modal answer for target 01.
    modes = R["_live"]["sonnet"]["modes"]
    owner = {}
    for f in ALL_FIELDS:
        d = {}
        for tid in TARGETS:
            d.setdefault(modes[(tid, f)], []).append(tid)
        owner[f] = d

    far_right, y, annotated = 0.0, C_TOP, 0
    for f in ALL_FIELDS:
        openf = f == OPEN_FIELD
        counts = dict(obs[f])
        ftext(fig, A_LAB_R, y + 0.108, FIELD_LABEL[f], size=SMALL, ha="right",
              color=INK, emph=openf)
        x, span = C_X0, {}
        if openf:
            x, _, _ = chip(x, y, "<integer>", "white", CHIP_EDGE, INK, dashed=True)
            ftext(fig, x, y + 0.108, "no menu  →", size=SMALL, color=INK)
            x += text_w(fig, "no menu  →", SMALL) + 0.10
            for tok, n in obs[f]:
                x, x0, w = chip(x, y, f"{tok} ×{n}", GREY["band"], "none", INK)
                span[tok] = (x0, w)
        else:
            for tok in menu[f]:
                n = counts.get(tok)
                if n:
                    x, x0, w = chip(x, y, f"{tok} ×{n}", GREY["band"], "none", INK)
                    span[tok] = (x0, w)
                else:
                    # Near-black, like a chosen chip: an option the prompt offered and
                    # nobody took is the evidence for the menu-order claim, and round 3
                    # could not read it. The fill alone says chosen or not.
                    x, _, _ = chip(x, y, tok, "white", CHIP_EDGE, INK,
                                   dashed=(tok == "etc"))
        far_right = max(far_right, x)

        # Which value is the mode, and for which targets, set directly under the chips it
        # describes. Round 2 hung this on the right margin in pale grey half a page away,
        # and the review read "MHB_default ×19" as nineteen departures rather than as
        # target 01's modal answer. Naming all three targets also settles the chips it
        # does NOT name: endogenous ×3 is the mode nowhere.
        #
        # One line per row, not one label per chip: "mode: random in targets 01, 06, 10"
        # is 0.72 in of type over a 0.32 in chip, so per-chip labels overlap each other
        # before they can be centred. The build asserted that and this is the fix.
        if len(counts) > 1:
            annotated += 1
            # Values in the order their chips were drawn, so the note scans with the row.
            parts, first = [("mode:", False, 0.045)], True
            for tok in span:
                tids = owner[f].get(tok)
                if not tids:
                    continue
                noun = ("targets " if len(tids) > 1 else "target ") if first else ""
                # The group separator is a semicolon, not a comma: "in targets 06, 10,
                # MHB_default in 01" lets a reader run the comma on and read a third
                # target called MHB_default.
                parts += [(tok, True, 0.030),
                          (f"in {noun}{', '.join(tids)};", False, 0.055)]
                first = False
            parts[-1] = (parts[-1][0].rstrip(";"), False, 0.0)
            nx = C_X0
            for s, em, pad in parts:
                ftext(fig, nx, y + C_NOTE_DY, s, size=SMALL, color=INK, emph=em)
                nx += text_w(fig, s, SMALL, emph=em) + pad
            assert nx < W - MARGIN, (
                f"panel c row {f}: the mode note overruns the margin by "
                f"{nx - (W - MARGIN):.3f} in"
            )
            y += C_NOTE_H
        y += C_ROW_H
    assert far_right < W - MARGIN, f"panel c chips cross the margin at {far_right:.3f} in"
    assert annotated == C_ANNOTATED, (
        f"{annotated} panel c rows now carry under-chip notes, not {C_ANNOTATED}; "
        "the panel height constant is stale"
    )
    return y


def draw_footer(fig, R):
    """Three statements, and nothing else.

    Round 2 carried four paragraphs here and the review called the block a paragraph wall.
    What survives is what a reader cannot check from the panels: that these are plan text
    and not measurements, that agreement is not correctness, and what is unverified. The
    archived 27/30 correction, the per-item epsilon list and the rebuild command are in
    caption.md.
    """
    rub = R["rubric_insertion_site"]["01"]
    mode01 = R["_live"]["sonnet"]["modes"][("01", "insertion_site")]
    rule(fig, FOOT_TOP - 0.13, color=GREY["faint"])

    # "Nothing was executed" is already the second line of the page, so the footer states
    # the consequence once and does not repeat the premise three times.
    y = para(fig, MARGIN, FOOT_TOP,
             "Every value here is a plan-text token: “log_gap” carries no ε, “MHB_default” "
             "names the legacy chr4 locus and “pIGLET14a” the reporter vector. Nothing "
             "here compares with a log-gap or a target activity elsewhere in this "
             "supplement.")
    y = para(fig, MARGIN, y + 0.045,
             f"Consistency is not correctness: target 01’s rubric prefers "
             f"{rub['preferred']} and accepts {mode01}; both models chose that alternative.")
    head = "Unverified: "
    ftext(fig, MARGIN, y + 0.045, head, size=SMALL, color=INK, emph=True)
    return para(fig, MARGIN + text_w(fig, head, SMALL, emph=True), y + 0.045,
                f"menu order and the chosen value coincide in "
                f"{R['modal_is_first_option']} of 15 modal answers; these runs cannot say "
                f"whether order caused that; a shuffled-menu repeat would. Model "
                f"identifiers are as recorded in May 2026, not re-run.",
                max_w=TEXT_W - text_w(fig, head, SMALL, emph=True))


# ---------------------------------------------------------------------------
# Gates
# ---------------------------------------------------------------------------

def check_fonts():
    """The body chain has no bold face, so weight='bold' silently returns Avenir Light.

    Emphasis in this figure is a heavier FAMILY. If the two faces ever resolve to the same
    file, every emphasis on the page is invisible and the build must say so.
    """
    body = findfont(FontProperties(family=plt.rcParams["font.family"]))
    emph = findfont(FontProperties(family=EMPH_CHAIN))
    assert body != emph, (
        f"the emphasis face and the body face are the same file ({body}); "
        "nothing on this page would read as emphasised"
    )
    return {"body": Path(body).name, "emph": Path(emph).name}


def check_layout(fig):
    """Type floor, page margin, and the prose word budget.

    The margin check is the one that keeps failing while a derived string grows, which is
    exactly why it is an assert and not a glance at the PNG.
    """
    fig.canvas.draw()
    rend = fig.canvas.get_renderer()
    # 6 pt floor for everything, not 5: a reader has to read all of it.
    small = [(t.get_fontsize(), t.get_text()[:30])
             for t in fig.texts if t.get_fontsize() < SMALL - 1e-6]
    assert not small, f"{len(small)} text artists below {SMALL} pt: {small[:4]}"
    over = []
    for t in fig.texts:
        bb = t.get_window_extent(rend)
        if bb.x1 / fig.dpi > W - MARGIN + 0.02 or bb.x0 / fig.dpi < MARGIN - 0.12:
            over.append((round(bb.x0 / fig.dpi, 2), round(bb.x1 / fig.dpi, 2),
                         t.get_text()[:46]))
    assert not over, f"{len(over)} text artists cross the margin: {over[:4]}"

    words = 0
    for t in fig.texts:
        s = t.get_text()
        if re.fullmatch(r"[\d.,%×<>→·\s–—-]*", s):       # a data value or a tick
            continue
        words += len(s.split())
    assert words <= WORD_BUDGET, (
        f"{words} words of prose against a budget of {WORD_BUDGET}; "
        "cut a phrase, do not raise the budget"
    )
    return words


def main():
    style = apply()
    fonts = check_fonts()
    R = derive()
    # Per-run decision dicts, for the n_seeds digits panel a prints.
    R["_runs"] = {
        m: {tid: {r["run_idx"]: r["decisions"]
                  for r in json.loads(
                      (HERE / f"data/reproducibility_summary.{m}.json").read_text()
                  )["all_results"][tid]["runs"]}
            for tid in TARGETS}
        for m in MODELS
    }
    (HERE / "computed_metrics.json").write_text(json.dumps(
        {k: v for k, v in R.items() if not k.startswith("_")},
        indent=2, default=str) + "\n")

    fig = plt.figure(figsize=(W, H))
    assert abs(fig.get_size_inches()[0] - 170 / 25.4) < 1e-9, "width is not 170 mm"
    draw_header(fig, R)
    # Each panel reports the y it ended at, so a panel that grows collides with an assert
    # instead of with the panel under it.
    ya = draw_panel_a(fig, R)
    assert ya < B_TITLE - 0.09, f"panel a runs into panel b: {ya:.3f}"
    yb = draw_panel_b(fig, R)
    assert yb < C_TITLE - 0.09, f"panel b runs into panel c: {yb:.3f}"
    yc = draw_panel_c(fig, R)
    assert yc < FOOT_TOP - 0.16, f"panel c runs into the footer: {yc:.3f}"
    yf = draw_footer(fig, R)
    assert yf < H - 0.04, f"the footer runs off the page: {yf:.3f} of {H}"
    words = check_layout(fig)
    paths = save_all(fig, OUT)
    plt.close(fig)
    print(json.dumps({
        "font": style["font"], "avenir": style["avenir"], "faces": fonts,
        "size_mm": [round(W * 25.4, 1), round(H * 25.4, 1)],
        "prose_words": words, "word_budget": WORD_BUDGET,
        "panel_bottoms_in": {"a": round(ya, 3), "b": round(yb, 3), "c": round(yc, 3),
                             "footer": round(yf, 3)},
        "per_model": R["per_model"],
        "out": {k: str(v) for k, v in paths.items()},
    }, indent=1))


if __name__ == "__main__":
    main()
