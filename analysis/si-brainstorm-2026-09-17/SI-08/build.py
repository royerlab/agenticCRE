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

Round-5 changes, against the author's rulings of 2026-11-08
------------------------------------------------------------
The author tightened Figure 1 by hand and ruled that every SI figure follows it. The
rulings are in ``figure-restyle-2026-11/BRIEF_SHARED.md``. What changed here:

1. No titles. The figure title, the metadata line under it, and the three panel titles
   are gone. Every removed string is in ``legend.md``, verbatim, under its panel letter.
2. No prose. The three-statement footer, panel a's timepoint note, panel a's departure
   list, panel c's subtitle and panel c's three under-chip mode notes all moved to
   ``legend.md``. So did the two ``n = 30`` lines and the two role notes in panel b.
   What stays on the page is letters, headers, axis and tick labels, keys, data values
   and the two headline fractions.
3. Two type sizes, not six. 8 pt for the panel letters and for a header that names a
   block of data (the three target headings, the two model names). 6 pt for everything
   else. No 7, 7.5, 6.75 or 9 pt.
4. No gridlines in panel b, and the bottom spine only.
5. The two page-wide hairlines are gone; nothing on the page is chrome.
6. The prose budget now counts the page the way the house checker does, and separates
   prose from the data values and tick labels that ruling 8 keeps on the page.

Run with the licensed-font environment:
    /home/yang-joon.kim/.conda/envs/litemind_env/bin/python build.py
"""
from __future__ import annotations

import csv
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties, findfont
from matplotlib.patches import Ellipse, FancyBboxPatch, Rectangle

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[2] / "manuscript-figs" / "harness"),
)
from agstyle import (  # noqa: E402
    apply, ax_at, width_in, save_all, panel_letter,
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
#: One spelling of each model on the page, in panel a and in panel b's key. The full
#: display names and the recorded identifiers are in caption.md.
MODEL_SHORT = {"sonnet": "Sonnet 4.5", "opus": "Opus 4.7"}
TARGETS = ["01", "06", "10"]
TARGET_FILE = {"01": "01_mhb_16hpf", "06": "06_neuron_24hpf", "10": "10_vague_muscle"}

ACCENT = WONG["vermillion"]        # the figure's ONE accent: departs from its mode
MATCH = GREY["faint"]              # a decision equal to its within-target mode
INK = STRUCT["text"]               # anything a reader must read
MUTED = GREY["text"]               # secondary labels; still prints at 43% grey
#: An offered-but-unchosen chip: outline only, no fill.  Round 2 lightened this to a tint
#: of GREY["rule"] so it would not compete with the departures; round 3 found the result
#: too faint to read at print size, and the unchosen options are the evidence for the
#: menu-order claim.  The outline is now the mid neutral, and what separates a chosen chip
#: from an unchosen one is the FILL, not the weight of the type or the line.  It stays a
#: neutral rather than STRUCT["edge"], which is a blue-grey, so the page keeps one hue.
CHIP_EDGE = GREY["mid"]

#: Words of prose the page may carry, counting every token that holds a letter or a digit
#: and then subtracting the tokens marked as data (see :data:`DATA_TEXT`).  Round 1
#: carried about 630 and was called unreadable at 170 mm; rounds 2 to 4 cut it to 500,
#: 450 and 410.  The author's ruling of 2026-11-08 sends every sentence to the legend, so
#: round 5 keeps labels and nothing else.  Raising this number is not a way to pass the
#: build; cut a label that earns less.
WORD_BUDGET = 80

#: Text artists that carry a data value, a tick label or a repeat index.  Ruling 8 keeps
#: every data encoding and ruling 3 keeps tick labels, so these tokens are on the page by
#: instruction.  They count toward the house checker's X2 total and not toward
#: :data:`WORD_BUDGET`, and the build prints both numbers.
DATA_TEXT: list = []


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


def target_detail(t):
    """What a target's heading says after its number.

    Round 4 wrote "muscle, no cell type or timepoint" here. The qualification is a
    caveat, so the author's ruling sends it to the legend and the heading names the
    target and nothing else.
    """
    if t["celltype"] and t["timepoint"]:
        return f"{t['celltype']}, {t['timepoint']}"
    return "muscle"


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
              "target_detail": {t: target_detail(targets[t]) for t in TARGETS},
              "target_label": {t: f"{t}  {target_detail(targets[t])}" for t in TARGETS}}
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
MARGIN = 0.11                 # left and right page margin, inches
HEAD_PT = BODY                # 8 pt: a panel letter, or a header that names a data block

#: Gap between two panels, in inches.  The author's ruling puts the exemplar range at 2.5
#: to 3.9 mm, and the house checker refuses a gap narrower than the widest white band
#: inside a panel.  0.136 in is 3.4 mm; every internal band below is held under that.
PANEL_GAP = 0.136

# Panel a.  The cell is 0.112 in rather than round 2's 0.122: the matrix repeats a grey
# square 360 times and the review called that weight a competitor to the 17 departures.
A_TOP = 0.10                                    # top of the panel letter
A_HEAD = A_TOP + 0.090                          # target headings, 8 pt
#: The three target blocks fill the column, 0.125 in apart. Round 4 set them 0.20 in
#: apart, which is 5.1 mm: wider than the gap between two panels, so the house checker
#: read the page as more than three panels. Within a block the cells sit 0.6 mm apart, so
#: 3.2 mm still separates the targets by a factor of five.
A_LAB_R, A_X0, A_GAP = 1.30, 1.38, 0.125
A_BLOCK_W = (W - MARGIN - A_X0 - 2 * A_GAP) / 3
A_CELL_H, A_SPLIT = 0.112, 0.046
A_BLOCK_H = 5 * A_CELL_H + A_SPLIT + A_CELL_H   # 0.718
#: The model name is set in the left gutter, on its block's first row, not on a line
#: above the block. Round 4 set it above, which opened a 5.4 mm band between the two
#: matrices: wider than the gap that separates panel a from panel b, so the referee read
#: the page as four panels. The blocks now sit 0.10 in apart with nothing between them.
#: The Opus name's cap rises 0.022 in above its own block, into this band, so the white a
#: reader sees is about the gap itself: 3.1 mm, under the 3.3 mm that separates panel a
#: from panel b, and two and a half times the 1.2 mm that sets n_seeds off inside a block.
A_BLOCK_GAP = 0.12
A_ROW_TOP = {"sonnet": 0.33, "opus": 0.33 + A_BLOCK_H + A_BLOCK_GAP}
A_BOT = A_ROW_TOP["opus"] + A_BLOCK_H
A_TICK = A_BOT + 0.10                           # repeat index baseline
A_KEY = A_TICK + 0.14                           # key baseline
# The two proportion strips that close panel a: one per decision group, drawn at the same
# length so the vermillion share is the comparison a reader makes.
A_STRIP_TOP = A_KEY + 0.075
#: 3.90 in, not round 4's 2.30. The listed-option strip departs on 1.3% of its length, so
#: at 2.30 in that share rendered as a 0.8 mm sliver and the comparison the pair exists
#: for could not be read. The longer strip also uses the width the matrix above uses.
A_STRIP_W, A_STRIP_H, A_STRIP_PITCH = 3.90, 0.092, 0.152
A_END = A_STRIP_TOP + A_STRIP_PITCH + A_STRIP_H

# Panel b.  Two rows, not four: the decision-level row repeated panel a and the new
# strips, and the "cells not unanimous" row was a third counting unit.
B_LETTER = A_END + PANEL_GAP
#: The axis label and the two model names sit on one baseline, clear of the letter rather
#: than level with it: level with the letter they read as a panel title, and the house
#: checker treats a line level with the letter as a header and not as panel ink.
B_HEAD = B_LETTER + 0.125
# The Opus markers at exactly 0% are drawn unclipped and so hang about 0.03 in to the
# left of the axes, into the label gutter. The gutter is 0.10 in, not 0.08.
#: Panel b sits on the same two verticals as panels a and c: its row labels end where
#: their field labels end, and its plot starts where their first cell and first chip
#: start. Round 4 set it 1.1 in further right and left the page with three left edges.
B_LAB_R, B_X0 = A_LAB_R, A_X0
B_TOP, B_ROW_H = B_HEAD + 0.060, 0.190
B_XMAX = 40                                     # per cent, the axis limit
#: Each count is set beside its own marker, 0.05 in to the right and 0.045 in above the
#: line that joins the pair. Round 4 set the four counts in two columns against the right
#: margin, which left a 15 mm gutter between the columns and 25 mm between the plot and
#: the first of them: three gutters inside one panel, every one of them wider than the
#: gap that separates this panel from the next.
B_VAL_DX, B_VAL_DY = 0.05, 0.045
#: The tick labels print about 0.016 in above where a plain line-height estimate puts
#: them, so round 4's 0.145 made the b-to-c gap 0.4 mm wider than the a-to-b gap.
B_END = B_TOP + 2 * B_ROW_H + 0.129             # below the x tick labels

# Panel c.  Six rows of chips; the under-chip mode notes moved to the legend.
C_LETTER = B_END + PANEL_GAP
C_X0, C_ROW_H = 1.38, 0.172
C_CHIP_DROP, C_CHIP_H = 0.150, 0.118   # chip box bottom below the row top, and its height
C_TOP = C_LETTER - (C_CHIP_DROP - C_CHIP_H)     # chip box top meets the letter top
C_BOT = C_TOP + 5 * C_ROW_H + C_CHIP_DROP
#: The key sits far enough under the last row of chips not to read as a seventh row, and
#: close enough that the band stays narrower than the gap between two panels.
C_KEY = C_BOT + 0.195                           # key baseline
C_END = C_KEY + 0.030

H = round(C_END + 0.090, 2)   # the page is as tall as the ink, and no taller


def fp(size, emph=False):
    return dict(size=size, **({"fontfamily": EMPH_CHAIN} if emph else {}))


def text_w(fig, s, size, emph=False):
    """Width of *s* in inches, measured, so a chip is never sized by eye."""
    t = fig.text(0, 0, s, **fp(size, emph))
    fig.canvas.draw()
    w = t.get_window_extent(fig.canvas.get_renderer()).width / fig.dpi
    t.remove()
    return w


def ytop(fig, y_in):
    """Figure-fraction y for an inch offset measured from the top."""
    return 1 - y_in / H


def xf(x_in):
    return x_in / W


def ftext(fig, x_in, y_in, s, size=SMALL, color=INK, ha="left", va="baseline",
          emph=False, data=False, **kw):
    """Draw one string. ``data=True`` marks it as a value or a tick, not as prose."""
    t = fig.text(xf(x_in), ytop(fig, y_in), s, color=color, ha=ha, va=va,
                 **fp(size, emph), **kw)
    if data:
        DATA_TEXT.append(t)
    return t


def draw_panel_a(fig, R):
    live = R["_live"]
    d_scored = live["sonnet"]["scored_decisions_departing"] + \
        live["opus"]["scored_decisions_departing"]
    d_open = live["sonnet"]["n_seeds_departing_runs"] + live["opus"]["n_seeds_departing_runs"]

    panel_letter(fig, "a", x=xf(MARGIN), y=ytop(fig, A_TOP))

    # The three target headings are the only text over the matrix. The round-4 title and
    # the timepoint note are in legend.md.
    # The target number is the header and carries the header size; the cell type and the
    # timepoint beside it are a label and carry the body size. Set whole at 8 pt, target
    # 01's heading is wider than its own block and runs into target 06's.
    heads = []
    for ti, tid in enumerate(TARGETS):
        x0 = A_X0 + ti * (A_BLOCK_W + A_GAP)
        heads.append(ftext(fig, x0, A_HEAD, tid, size=HEAD_PT, color=INK, data=True))
        heads.append(ftext(fig, x0 + text_w(fig, tid, HEAD_PT) + 0.07, A_HEAD,
                           R["target_detail"][tid], size=SMALL, color=INK))
    fig.canvas.draw()
    rend = fig.canvas.get_renderer()
    for ti in range(len(TARGETS)):
        right = heads[2 * ti + 1].get_window_extent(rend).x1 / fig.dpi
        limit = (A_X0 + (ti + 1) * (A_BLOCK_W + A_GAP) if ti < len(TARGETS) - 1
                 else W - MARGIN)
        assert right < limit, (
            f"target {TARGETS[ti]}'s heading is {right - limit:.3f} in too wide for its "
            "own block"
        )
    assert min(h.get_window_extent(rend).y0 for h in heads) / fig.dpi \
        > H - A_ROW_TOP["sonnet"] + 0.010, \
        "a target heading overlaps the first row of cells"

    names, labels = [], []
    for model in MODELS:
        top = A_ROW_TOP[model]
        # The name sits in the left gutter, on the first row of its own block. "oracle" is
        # the shortest of the six field labels, so the gutter is at its widest here.
        names.append(ftext(fig, MARGIN, top + A_CELL_H * 0.64, MODEL_SHORT[model],
                           size=HEAD_PT, color=INK))
        for fi, f in enumerate(ALL_FIELDS):
            y = top + fi * A_CELL_H + (A_SPLIT if f == OPEN_FIELD else 0)
            openf = f == OPEN_FIELD
            labels.append(ftext(fig, A_LAB_R, y + A_CELL_H * 0.64, FIELD_LABEL[f],
                                size=SMALL, ha="right", color=INK, emph=openf))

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
                              str(v), size=SMALL, ha="center", data=True,
                              color="white" if bad else INK)

    # The model name shares the left gutter with the field labels. Nothing guarantees the
    # two clear each other once a name or a label changes, so the build measures it.
    fig.canvas.draw()
    for n in names:
        nb = n.get_window_extent(rend)
        for lab in labels:
            lb = lab.get_window_extent(rend)
            assert not (nb.x1 > lb.x0 and lb.y0 < nb.y1 and nb.y0 < lb.y1), (
                f"the model name {n.get_text()!r} touches the field label "
                f"{lab.get_text()!r} in the left gutter"
            )

    # Run index, once, under the lower block.
    for ti in range(3):
        x0 = A_X0 + ti * (A_BLOCK_W + A_GAP)
        cw = A_BLOCK_W / 10
        for ridx in range(10):
            ftext(fig, x0 + (ridx + 0.5) * cw, A_TICK, str(ridx),
                  size=SMALL, ha="center", color=MUTED, data=True)
    ftext(fig, A_LAB_R, A_TICK, "repeat", size=SMALL, ha="right", color=MUTED)

    # Direct labelling, in place of a legend box.  The full definition of a departure --
    # a value unequal to the mode of its own model x target x field cell -- is in
    # legend.md; the key names the two fills and nothing else.
    # The swatch is centred on the x-height of its own label, not hung below the
    # baseline: at 6 pt a 14 px offset reads as two separate rows.
    for dx, face, col, lab in [(0.0, MATCH, INK, "matches mode"),
                               (0.80, ACCENT, ACCENT, "departs")]:
        fig.add_artist(Rectangle(
            (xf(A_X0 + dx), ytop(fig, A_KEY + 0.012)), 0.062 / W, 0.072 / H,
            transform=fig.transFigure, facecolor=face, edgecolor="none"))
        ftext(fig, A_X0 + dx + 0.082, A_KEY, lab, size=SMALL, color=col)

    # The two headline fractions, drawn against each other.  Round 3 could see that the
    # departures were sparse but not how much sparser the five listed-option fields are
    # than the one open one: panel a spreads 4 of 300 over 360 cells, and panel b changed
    # both the counting unit and the grouping.  Both strips are the same length, so the
    # vermillion share IS the rate, and the two rates are read in one glance.
    #
    # Each strip names its own counting unit, because panel b counts runs over the same
    # 60 records and the two denominators differ. "per decision, all 60 runs pooled" was
    # a header over the pair in round 4; it is in legend.md.
    h = R["headline"]
    strips = [("listed-option decisions", h["scored_matching"], h["scored_total"]),
              (f"{FIELD_LABEL[OPEN_FIELD]} decisions",
               h["open_matching"], h["open_total"])]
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
        ftext(fig, A_X0 + A_STRIP_W + 0.09, mid, f"{match}/{total}",
              size=SMALL, color=INK, data=True)
    # 4 of 300 is 0.031 in of vermillion at this length: thin, and it has to stay drawable.
    assert A_STRIP_W * (1 - h["scored_matching"] / h["scored_total"]) > 0.02, \
        "the listed-option strip's departing segment is too thin to render"

    # The four departing values are still derived and asserted, and the sentence that
    # named them -- "Sonnet's 4: seed strategy -> endogenous x3; insertion site ->
    # pIGLET14a x1." -- is now in legend.md. Their positions are read off the matrix.
    by_val = {}
    for t, r, f, v in R["named_scored_departures"]:
        by_val.setdefault((FIELD_LABEL[f], v), []).append(f"{t}/{r}")
    assert d_scored == sum(len(w) for w in by_val.values()) == 4 and d_open == 13
    return A_END


def draw_panel_b(fig, R):
    live = R["_live"]
    # These two rows are the comparison this panel exists for, and after round 3 they are
    # the only two: a decision-level row said what panel a's cells and panel a's strips
    # already say, and a "cells not unanimous" row was a third counting unit carrying no
    # argument. ``blocks_split`` is still derived and asserted in derive(); it is simply
    # not drawn.
    #
    # The two row labels name the counting unit, because panel a's strips count decisions
    # over the same 60 records. "published metric", "adds n_seeds" and the two "n = 30"
    # lines are in legend.md, and so is the round-4 title.
    units = [
        ("runs: five listed-option fields", 30, "runs_scored_departing"),
        ("runs: all six fields", 30, "runs_all_departing"),
    ]
    panel_letter(fig, "b", x=xf(MARGIN), y=ytop(fig, B_LETTER))

    # The two value columns are sized from the measured type, then set against the right
    # margin, and the plot takes what is left. Round 4 placed them at fixed offsets and
    # left a 15 mm gutter between them, which is wider than the gap between two panels.
    # The plot runs the full width of the matrices above, so its right edge is theirs and
    # not 10 mm short of it. Round 4 sized it to leave room for a column of counts, and
    # the referee read the near-miss as a failed alignment.
    pcts = {(i, m): 100 * live[m][k] / d for i, (_, d, k) in enumerate(units) for m in MODELS}
    val = {(i, m): f"{live[m][k]}  ({pcts[(i, m)]:.0f}%)"
           for i, (_, d, k) in enumerate(units) for m in MODELS}
    val_w = max(text_w(fig, v, SMALL) for v in val.values())
    B_W = W - MARGIN - B_X0
    B_H = len(units) * B_ROW_H
    far = B_X0 + B_W * max(pcts.values()) / B_XMAX + B_VAL_DX + val_w
    assert far <= W - MARGIN + 0.01, (
        f"the count beside the rightmost marker crosses the margin by {far - W + MARGIN:.3f} in"
    )

    ax = ax_at(fig, B_X0, B_TOP, B_W, B_H, frame=True)
    ax.set_xlim(0, B_XMAX)
    # 0.75 above the first row and below the last, so the lower row clears the tick
    # labels under it by more than the white between the two rows.
    ax.set_ylim(len(units) - 0.75, -0.75)
    ax.set_xticks([0, 10, 20, 30, 40])
    # The unit is in the axis label, so no tick repeats it. The last label is set flush
    # right, because centred on its own tick it would cross the page margin.
    ax.set_xticklabels(["0", "10", "20", "30", "40"])
    ax.get_xticklabels()[-1].set_ha("right")
    ax.set_yticks([])
    # Ruling 5: the bottom spine only, no gridlines. Round 4 ruled four grey verticals
    # here, and the ticks carry the same reading.
    tidy(ax, keep=("bottom",))
    ax.spines["bottom"].set_bounds(0, 40)
    x = ftext(fig, B_X0, B_HEAD, "% of runs departing", size=SMALL, color=INK)
    kx = B_X0 + text_w(fig, "% of runs departing", SMALL) + 0.26

    # The key: the marker is drawn beside the model's own name, once. It is an ellipse in
    # figure fractions and so a circle on the page, at the diameter its own scatter call
    # uses; round 4 drew a Circle in figure fractions, which renders as an oval whenever
    # the page is not square, and the referee read two glyph shapes for one model.
    for m, s, marker_kw in [
            ("sonnet", 26, dict(facecolor="white", edgecolor=ACCENT, linewidth=0.9)),
            ("opus", 22, dict(color=ACCENT))]:
        d = math.sqrt(s) / 72.0                 # scatter size is an area in points squared
        fig.add_artist(Ellipse(
            (xf(kx + d / 2), ytop(fig, B_HEAD - 0.022)), d / W, d / H,
            transform=fig.transFigure, **marker_kw))
        ftext(fig, kx + d + 0.045, B_HEAD, MODEL_SHORT[m], size=SMALL, color=INK)
        kx += d + 0.045 + text_w(fig, MODEL_SHORT[m], SMALL) + 0.20
    assert kx - 0.20 < W - MARGIN, "panel b's key crosses the right margin"

    def y_of(i):
        """Baseline, in inches from the page top, of the marker for row *i*."""
        lo, hi = ax.get_ylim()
        return B_TOP + B_H * (i - hi) / (lo - hi)

    for i, (lab, denom, key) in enumerate(units):
        yrow = y_of(i)
        ftext(fig, B_LAB_R, yrow + 0.022, lab, size=SMALL, ha="right", color=INK)
        vals = {m: live[m][key] for m in MODELS}
        ax.plot([min(pcts[(i, m)] for m in MODELS), max(pcts[(i, m)] for m in MODELS)],
                [i, i], color=GREY["rule"], lw=0.5, zorder=1, clip_on=False)
        # clip_on=False: three Opus values are exactly 0 and the axes boundary cut their
        # markers into semicircles, giving one model two apparent glyph shapes.
        ax.scatter([pcts[(i, "sonnet")]], [i], s=26, facecolor="white", edgecolor=ACCENT,
                   linewidth=0.9, zorder=3, clip_on=False)
        ax.scatter([pcts[(i, "opus")]], [i], s=22, color=ACCENT, zorder=3, clip_on=False)
        # Each count beside its own marker, above the line that joins the pair.
        for m in MODELS:
            ftext(fig, B_X0 + B_W * pcts[(i, m)] / B_XMAX + B_VAL_DX, yrow - B_VAL_DY,
                  val[(i, m)], size=SMALL, color=INK, data=True)
        assert vals["opus"] <= vals["sonnet"], (
            f"{key}: Opus no longer departs less often than Sonnet, so the lower marker "
            "is no longer the one whose count is read first"
        )
    # Both denominators are 30, which is what makes the two rows comparable. The number
    # left the page with the "n = 30" lines, so it is asserted instead.
    assert {d for _, d, _ in units} == {30}, "the two run-level rows no longer share n"
    return B_END


def draw_panel_c(fig, R):
    menu, obs = R["menu"], R["observed"]
    panel_letter(fig, "c", x=xf(MARGIN), y=ytop(fig, C_LETTER))

    def chip(x, y, lab, face, edge, textcol, dashed=False, data=True):
        """Draw one option. Returns the next x, and this chip's own left edge and width."""
        w = text_w(fig, lab, SMALL) + 0.11
        fig.add_artist(FancyBboxPatch(
            (xf(x), ytop(fig, y + C_CHIP_DROP)), w / W, C_CHIP_H / H,
            boxstyle="round,pad=0.0,rounding_size=0.004", transform=fig.transFigure,
            facecolor=face, edgecolor=edge, linewidth=0.55,
            linestyle=(0, (1.8, 1.1)) if dashed else "solid"))
        ftext(fig, x + w / 2, y + 0.108, lab, size=SMALL, ha="center", color=textcol,
              data=data)
        return x + w + 0.07, x, w

    # Which targets each chosen value is the MODE for.  A reader who meets
    # "MHB_default x19" beside "pIGLET14a x41" can read the smaller one as a deviation
    # when it is target 01's modal answer. Round 4 answered that with a line of type
    # under each such row; the author's ruling sends those three lines to legend.md, so
    # this derivation now feeds an assert that keeps the legend's sentences true.
    modes = R["_live"]["sonnet"]["modes"]
    owner = {}
    for f in ALL_FIELDS:
        d = {}
        for tid in TARGETS:
            d.setdefault(modes[(tid, f)], []).append(tid)
        owner[f] = d
    multi = [f for f in ALL_FIELDS if len(obs[f]) > 1]
    assert multi == ["seed_strategy", "insertion_site", OPEN_FIELD], (
        f"the rows on which more than one value was chosen changed: {multi}; "
        "the mode sentences in legend.md are now wrong"
    )
    assert owner["insertion_site"] == {"pIGLET14a": ["06", "10"], "MHB_default": ["01"]}, \
        "the insertion-site modes moved; legend.md names the wrong targets"
    assert owner["seed_strategy"] == {"random": TARGETS} and owner[OPEN_FIELD] == {"5": TARGETS}

    far_right, y = 0.0, C_TOP
    for f in ALL_FIELDS:
        openf = f == OPEN_FIELD
        counts = dict(obs[f])
        ftext(fig, A_LAB_R, y + 0.108, FIELD_LABEL[f], size=SMALL, ha="right",
              color=INK, emph=openf)
        x, span = C_X0, {}
        if openf:
            # The prompt printed "<integer>" and no options. The arrow carries that; the
            # words "no menu" are in legend.md.
            x, _, _ = chip(x, y, "<integer>", "white", CHIP_EDGE, INK, dashed=True)
            ftext(fig, x + 0.01, y + 0.108, "→", size=SMALL, color=INK, data=True)
            x += text_w(fig, "→", SMALL) + 0.09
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
        y += C_ROW_H
    assert far_right < W - MARGIN, f"panel c chips cross the margin at {far_right:.3f} in"

    # The key names what the two fills mean and what a count counts. The sentence it
    # replaces, and the note on the dashed chips, are in legend.md.
    # "chosen ×runs", not "chosen in ×runs of 60": the denominator is readable off the
    # row itself, because each row's counts sum to 60, and the sentence that states the
    # pooling is in legend.md.
    kx, _, _ = chip(C_X0, C_KEY - 0.108, "chosen ×runs", GREY["band"], "none",
                    INK, data=False)
    kx, _, _ = chip(kx + 0.10, C_KEY - 0.108, "never chosen", "white", CHIP_EDGE, INK,
                    data=False)
    # The dashed outline is a token the prompt itself printed, not an option a run could
    # pick. Without this entry "<integer>" reads as an option nobody chose, although the
    # integers beside it are what the runs returned.
    kx, _, _ = chip(kx + 0.10, C_KEY - 0.108, "prompt token", "white", CHIP_EDGE, INK,
                    dashed=True, data=False)
    assert kx < W - MARGIN, f"panel c's key crosses the right margin at {kx:.3f} in"
    return C_END


def check_footer_claims(R):
    """The footer left the page; its three statements must still be true of these data.

    Round 4 printed them under a hairline. The author's ruling of 2026-11-08 sends every
    sentence to the legend, so legend.md and caption.md carry them verbatim and this
    function keeps them derived: a later change to the frozen records that falsified one
    of them would otherwise pass unseen.
    """
    rub = R["rubric_insertion_site"]["01"]
    mode01 = R["_live"]["sonnet"]["modes"][("01", "insertion_site")]
    assert rub["preferred"] == "pIGLET14a" and mode01 == "MHB_default" \
        and mode01 in rub["acceptable"], \
        "the 'consistency is not correctness' sentence in legend.md is now wrong"
    assert R["modal_is_first_option"] == 14, \
        "the 'Unverified' sentence in legend.md quotes 14 of 15 modal answers"
    assert R["scope"]["recorded_tool_calls"] == 0, \
        "legend.md says 0 tool calls in all 60 runs"
    assert OPEN_FIELD in R["menu"] and R["menu"][OPEN_FIELD] == ["integer"], \
        "legend.md says the prompt printed <integer> and no menu for n_seeds"
    return {"target01_preferred": rub["preferred"], "target01_mode": mode01,
            "modal_is_first_option": R["modal_is_first_option"]}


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


def count_tokens(s):
    """Count the way the house checker counts: a token that holds a letter or a digit."""
    return sum(1 for tok in s.split() if any(ch.isalnum() for ch in tok))


def check_layout(fig):
    """Type sizes, page margin, and the prose word budget.

    The margin check is the one that keeps failing while a derived string grows, which is
    exactly why it is an assert and not a glance at the PNG.
    """
    fig.canvas.draw()
    rend = fig.canvas.get_renderer()
    # The author's ruling of 2026-11-08: 8 pt for a panel letter or a header, 6 pt for
    # everything else, and no size in between. Round 4 set six sizes on this page.
    sizes = sorted({round(t.get_fontsize(), 3) for t in fig.texts})
    assert sizes == [SMALL, HEAD_PT], f"the page sets {sizes} pt, not [{SMALL}, {HEAD_PT}]"
    big = [t.get_text()[:30] for t in fig.texts if t.get_fontsize() > SMALL + 1e-6]
    assert len(big) == 3 + len(MODELS) + len(TARGETS), (
        f"{len(big)} artists are set at {HEAD_PT} pt: {big}; only the three panel "
        "letters, the two model names and the three target headings may be"
    )
    over = []
    for t in fig.texts:
        bb = t.get_window_extent(rend)
        if bb.x1 / fig.dpi > W - MARGIN + 0.02 or bb.x0 / fig.dpi < MARGIN - 0.12:
            over.append((round(bb.x0 / fig.dpi, 2), round(bb.x1 / fig.dpi, 2),
                         t.get_text()[:46]))
    assert not over, f"{len(over)} text artists cross the margin: {over[:4]}"

    total = sum(count_tokens(t.get_text()) for t in fig.texts)
    data = sum(count_tokens(t.get_text()) for t in DATA_TEXT)
    prose = total - data
    assert prose <= WORD_BUDGET, (
        f"{prose} words of prose against a budget of {WORD_BUDGET}; "
        "cut a label, do not raise the budget"
    )
    return {"prose": prose, "data_values_and_ticks": data, "all_tokens": total}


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

    footer = check_footer_claims(R)

    fig = plt.figure(figsize=(W, H))
    assert abs(fig.get_size_inches()[0] - 170 / 25.4) < 1e-9, "width is not 170 mm"
    # Each panel reports the y it ended at, so a panel that grows collides with an assert
    # instead of with the panel under it.
    ya = draw_panel_a(fig, R)
    assert ya < B_LETTER, f"panel a runs into panel b: {ya:.3f}"
    yb = draw_panel_b(fig, R)
    assert yb < C_LETTER, f"panel b runs into panel c: {yb:.3f}"
    yc = draw_panel_c(fig, R)
    assert yc < H - 0.04, f"panel c runs off the page: {yc:.3f} of {H}"
    words = check_layout(fig)
    paths = save_all(fig, OUT)
    plt.close(fig)
    print(json.dumps({
        "font": style["font"], "avenir": style["avenir"], "faces": fonts,
        "size_mm": [round(W * 25.4, 1), round(H * 25.4, 1)],
        "words": words, "word_budget": WORD_BUDGET,
        "panel_gap_mm": round(PANEL_GAP * 25.4, 2),
        "panel_bottoms_in": {"a": round(ya, 3), "b": round(yb, 3), "c": round(yc, 3)},
        "footer_claims_rechecked": footer,
        "per_model": R["per_model"],
        "out": {k: str(v) for k, v in paths.items()},
    }, indent=1))


if __name__ == "__main__":
    main()
