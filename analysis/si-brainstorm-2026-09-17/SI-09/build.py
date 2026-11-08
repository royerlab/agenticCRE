#!/usr/bin/env python3
"""Render SI-9: the preserved grounding corpus, and the record of the panels that were cut.

What this figure is
-------------------
One panel. 120 dots, one per agent run of the powered cell-type-grounding evaluation,
placed by the size of that run's final text file. The claim is that every planned run is
recorded, and that no grounding outcome is verified or reported here.

The planned denominator is READ, not assumed. :func:`load_protocol` parses the design from
the powered section of `data/source/mammalian-celltype-resolution-eval.md` -- 4 cells x 2
modes x N=15 = 120 headless runs, 2026-06-26 -- after checking that document's SHA256
against `data/source_provenance.json`. A balanced corpus and a complete one look identical
in a manifest, so the build also asserts that every session id carries the protocol date
and that every source path sits under the protocol's own log base. Without those, "120
recorded runs" would be a count of what survived rather than a count of what was planned.

Under the plot, a hairline and three short notes: why the outcome panels were cut, what the
manifest reconciliation does and does not establish, and the conventions this item runs
under. Each sets in its own column, 40 to 60 characters to the line, at a width
:func:`column_widths` searches for rather than apportions. The first draft of this block
ran the full 170 mm measure in four paragraphs, about 168 characters to the line, and the
reviewer could not absorb it; the measure, not the content, was the defect. Every
qualification it carried is still here, the three columns come out 7 lines each, and the
page is 6.5 mm shorter than that draft.

What this build verifies, and what it does not
----------------------------------------------
It re-derives every count and the byte total from the manifest and reconciles them against
two independently written views, and it verifies the protocol document by hash. It does not
re-read the preserved TEXTS and recomputes none of their hashes: `data/raw/` is absent from
this package, and :func:`check_sources_absent` asserts that it is. Those hashes were
recorded once, at preservation on 2026-09-17, by a different process. The figure therefore
claims a reconciled manifest, never a verified output file, and the TO CHECK note on the
page says so in those terms.

What this figure is NOT
-----------------------
It reports no outcome. The 2026-09-17 draft of this item carried three further panels
showing correct-commitment, abstention and modal-agreement rates. Those counts were
invented to test the layout; `metadata.json` records that they "must never be cited as
evidence". They are CUT, not restyled. Restyling a synthetic panel launders it: the
invented numbers would inherit the credibility of the house style and become quotable.

The regex triage in `data/NONPUBLICATION_regex_triage_scores.json` is real but its own
author marked it non-publication, and it disagrees with the historic summary table in
`data/source/mammalian-celltype-resolution-eval.md` that it would replace (substring
cardiomyocyte: 0.80 against 1.00; substring pneumocyte: 0.40 against 0.67). Two
derivations of one quantity that do not reconcile are not a result. Nothing from that file
is plotted.

Two asserts retire this figure automatically
--------------------------------------------
`check_sources_absent` fails the build if `data/raw/` or `data/validated_extractions.json`
appears. The first means the preserved texts became readable, so the 87-byte run must be
inspected and the TO CHECK note removed. The second means an adjudicated extraction now
exists, so the outcome panels must be rebuilt from it instead of shipping a corpus-only
figure. The cut is self-retiring rather than permanent.

Rebuild
-------
    /home/yang-joon.kim/.conda/envs/litemind_env/bin/python build.py

Editing the PDF by hand will be lost on the next build.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HARNESS = str(Path(__file__).resolve().parents[2] / "manuscript-figs" / "harness")
sys.path.insert(0, HARNESS)
from agstyle import (apply, ax_at, tint, width_in, save_all, panel_letter,  # noqa: F401
                     WONG, GREY, STRUCT, BODY, SMALL, TINY, tidy, MM, EMPH_CHAIN)

D = Path(__file__).resolve().parent
#: Where the renders land. Unset, they stay in this tree under ``_render/``, mirroring the
#: manuscript layout; the installer sets AGCRE_MS_ROOT to a manuscript checkout. Nothing
#: writes into the manuscript repo by default.
import os  # noqa: E402
_MS_ROOT = Path(os.environ.get("AGCRE_MS_ROOT",
                               Path(__file__).resolve().parents[1] / "_render"))
OUT = _MS_ROOT / "supp_figures/Fig2_evaluation/FigS_grounding/SI-09"

MODES = ["substring", "fetch_all"]
#: Ground-truth order. The four cells the powered run covers; hepatocyte is the pilot
#: control and is deliberately absent from this corpus.
CELLS = ["cardiomyocyte_heart", "tuft_small_intestine", "beta_cell_pancreas", "pneumocyte_lung"]
CELL_LABEL = {
    "cardiomyocyte_heart": "cardiomyocyte (heart)",
    "tuft_small_intestine": "tuft cell (small intestine)",
    "beta_cell_pancreas": "beta cell (pancreas)",
    "pneumocyte_lung": "pneumocyte (lung)",
}
PILOT_ONLY_CELL = "hepatocyte_liver"

#: What metadata.json recorded on 2026-09-17. The build reconciles against it rather than
#: trusting it: if the manifest and the metadata ever disagree, the build stops.
EXPECT_FILES, EXPECT_GROUPS, EXPECT_PER_GROUP, EXPECT_BYTES = 120, 8, 15, 603690
CENSUS_VERSION = "2025-11-08"

#: The protocol of record. The figure's headline is a RATIO -- runs recorded over runs
#: planned -- and a planned denominator typed into this script would be an assumption
#: wearing a number. It is parsed from the evaluation document instead, and that document
#: is checked against the SHA256 written when it was copied into this package.
PROTOCOL_DOC = "data/source/mammalian-celltype-resolution-eval.md"
POWERED_HEADING = "# Powered eval (N=15)"
#: Fires on a design line in EITHER section: the N=5 pilot writes "cell types", the powered
#: run writes "cells". The pattern therefore matches twice over the whole document, and the
#: section slice is what selects the powered design. A pattern that could only ever match
#: the one line we want proves nothing when it matches it.
DESIGN_RE = re.compile(
    r"(\d+)\s*cells?(?:\s+types?)?\s*[x×]\s*(\d+)\s*modes?\s*[x×]\s*"
    r"\*\*N=(\d+)\*\*\s*=\s*(\d+)\s*headless runs")
DATE_RE = re.compile(r"\*\*Date:\*\*\s*(\d{4}-\d{2}-\d{2})")
LOGBASE_RE = re.compile(r"--log-base\s+([\w./-]+)")

ACCENT = WONG["blue"]
#: Every word this script prints on the page, counted. The budget is the measured count,
#: not a ceiling with room in it, so the next word added has to displace one. It came down
#: from 233 when the four full-measure paragraphs became three columned notes, and again
#: from 209 when eight "n = 15" labels became eight counts under one column head: that one
#: change paid for the planned denominator, where it came from, its date, and the words
#: that keep it from reading as a pre-registration.
WORD_BUDGET = 206
TYPE_FLOOR_PT = 6.0

#: Everything at SMALL is set one cut heavier than the house Avenir Light. The row labels
#: and the notes are the part of this figure a reader must not skim, and at 6 pt Avenir
#: Light's strokes thin out against the blue dots. Weight is the fix, not size: the locked
#: style defines 8 / 6 / 5 pt and this build adds no size of its own.
SMALL_FAMILY = EMPH_CHAIN

# Layout, in inches from the top-left of the page. Heights are sums of these, never guessed.
PAGE_W = width_in("full")
MARGIN = 0.08              # left and right type margin
INDENT = 0.17              # cell-type labels hang under their mode label
AX_X, AX_W = 1.35, 4.55    # the strip plot's own box
AX_TOP, AX_H = 0.64, 1.45
XLABEL_Y = AX_TOP + AX_H + 0.22    # under the tick labels
RULE_Y = XLABEL_Y + 0.21           # the one hairline, under the axis block
NOTES_Y = RULE_Y + 0.10            # top of the three notes
GUTTER = 0.26                      # between the note columns
MIN_COL = 1.60                     # narrowest a note column may be set
HEAD_SLACK = 0.02                  # clearance a note heading keeps inside its column
LEAD_GAP = 0.03            # between a note's heading and its body
BOTTOM = 0.10

#: Leading is quoted at SMALL and scaled by size, so a line promoted to BODY still
#: contributes a known height to the page sum.
LEADING_AT_SMALL = 0.105   # baseline-to-baseline, inches


def leading(size=SMALL):
    return LEADING_AT_SMALL * size / SMALL


@lru_cache(maxsize=None)
def _advance(s, size, family):
    """Measured width of one string, in inches. Cached: :func:`column_widths` re-wraps the
    same three notes at several hundred widths and asks for the same strings each time,
    which took 59 s of font metrics before this cache and under 2 s after it."""
    from matplotlib.backends.backend_agg import RendererAgg
    from matplotlib.font_manager import FontProperties
    global _RENDERER
    if _RENDERER is None:
        _RENDERER = RendererAgg(64, 64, 72)
    prop = FontProperties(family=list(family), size=size)
    return _RENDERER.get_text_width_height_descent(s, prop, False)[0] / 72.0


def text_width(s, size=SMALL, family=None):
    """Width of *s* in inches, from the font's own advance widths.

    A character count is not a width: the first columned draft estimated 25.7 characters to
    the inch from the old full-measure block and a line of capitals and digits overran its
    column by 0.2 mm. This measures the string matplotlib will actually set, through the
    same Agg path the figure is drawn with, at 72 dpi so a pixel is a point.
    """
    return _advance(s, size, tuple(family or SMALL_FAMILY))


_RENDERER = None


def wrap_to(text, width, size=SMALL, family=None):
    """Greedy word wrap to a column *width* inches wide, measured rather than counted."""
    lines, cur = [], ""
    for word in text.split():
        trial = f"{cur} {word}" if cur else word
        if cur and text_width(trial, size, family) > width:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return lines or [""]


# ---------------------------------------------------------------------------
# Data.  Loaded from source and asserted on every build.
# ---------------------------------------------------------------------------

def load_manifest():
    """The 120 preserved runs: mode, cell, session id, size, hash."""
    with (D / "data/observed_corpus_manifest.csv").open() as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["bytes"] = int(r["bytes"])
    return rows


def load_inventory():
    """An independently written per-group count, used only to reconcile the manifest."""
    with (D / "data/observed_inventory.csv").open() as f:
        return list(csv.DictReader(f))


def load_protocol():
    """The PLANNED design, read from the evaluation document and verified by hash.

    This is the figure's denominator. Eight inventories that agree with each other
    establish a balanced corpus and nothing more: a balanced subset of a larger plan
    reconciles exactly as well as a complete run. The plan is therefore taken from the
    document that recorded it before the corpus was preserved, the document is checked
    against its provenance hash, and the arithmetic on its own design line is re-done here.
    """
    doc = D / PROTOCOL_DOC
    prov = json.loads((D / "data/source_provenance.json").read_text())
    entry = next((p for p in prov if p["local_path"] == PROTOCOL_DOC), None)
    assert entry, f"{PROTOCOL_DOC} has no entry in data/source_provenance.json"
    assert entry["tracked"], "the protocol document did not come from a tracked source"
    digest = hashlib.sha256(doc.read_bytes()).hexdigest()
    assert digest == entry["sha256"], (
        f"{PROTOCOL_DOC} hashes to {digest[:12]}, provenance records "
        f"{entry['sha256'][:12]}: the protocol of record changed after it was copied here")

    text = doc.read_text()
    assert POWERED_HEADING in text, f"no {POWERED_HEADING!r} section in {PROTOCOL_DOC}"
    powered = text[text.index(POWERED_HEADING):]
    # The N=5 pilot design line is the control that proves this pattern can fire on a
    # section we do NOT want. If it ever stops matching, the single hit below is no
    # longer evidence that the slice picked the right design.
    all_hits = DESIGN_RE.findall(text)
    assert len(all_hits) == 2, \
        f"{len(all_hits)} design lines in the document, expected 2 (pilot and powered)"
    hits = DESIGN_RE.findall(powered)
    assert len(hits) == 1, f"{len(hits)} design lines in the powered section, expected 1"
    cells, modes, per_group, planned = (int(x) for x in hits[0])
    # The pilot N the footer tells a reader not to pool with. Read from the same document
    # as the powered design, so the two cannot drift apart on the page.
    pilot_n = int(all_hits[0][2])
    assert pilot_n != per_group, \
        f"the pilot and the powered run both report N = {pilot_n}; the slice found one design twice"
    assert cells * modes * per_group == planned, (
        f"the protocol's own arithmetic does not close: "
        f"{cells} x {modes} x {per_group} is not {planned}")

    # The date is taken from the design line itself, not from the section. The powered
    # section carries later subsections with dates of their own (a re-validation run), and
    # the date this figure prints has to be the date of the design it printed.
    m = DESIGN_RE.search(powered)
    cut = powered.find("\n", m.end())
    line = powered[powered.rfind("\n", 0, m.start()) + 1:cut if cut != -1 else len(powered)]
    dates = DATE_RE.findall(line)
    assert len(dates) == 1, f"{len(dates)} dates on the design line, expected 1: {line!r}"
    assert len(DATE_RE.findall(powered)) > 1, \
        "the powered section now carries one date; the line-scoped search is no longer the check it was"
    bases = {b.rsplit("/", 1)[-1] for b in LOGBASE_RE.findall(powered)}
    assert len(bases) == 1, f"the powered section names {len(bases)} log bases: {bases}"
    return {"cells": cells, "modes": modes, "per_group": per_group, "planned": planned,
            "pilot_n": pilot_n, "date": dates[0], "log_base": bases.pop()}


def check_corpus(rows, inventory, meta, truth, plan):
    """Every number this figure prints, re-derived and reconciled. Returns the findings.

    These assert invariants, not conclusions: totals reconcile, groups are complete, two
    independently written views of the same counts agree, and the labels resolve against
    the ground truth. If the corpus is ever re-preserved differently, the build stops.
    """
    # 1-3. The corpus is 120 distinct preserved runs.
    assert len(rows) == EXPECT_FILES, f"manifest has {len(rows)} rows, expected {EXPECT_FILES}"
    assert len({r["run_id"] for r in rows}) == EXPECT_FILES, "run ids are not unique"
    assert len({r["sha256"] for r in rows}) == EXPECT_FILES, "two preserved files share a hash"

    # 4-5. It is balanced: 2 modes x 4 cells, 15 runs in every group.
    groups = Counter((r["mode"], r["cell"]) for r in rows)
    assert set(groups) == {(m, c) for m in MODES for c in CELLS}, f"unexpected groups: {set(groups)}"
    assert len(groups) == EXPECT_GROUPS, f"{len(groups)} groups, expected {EXPECT_GROUPS}"
    assert set(groups.values()) == {EXPECT_PER_GROUP}, f"group sizes are not all 15: {groups}"

    # 6. The total this figure prints is the sum of the parts.
    total = sum(r["bytes"] for r in rows)
    assert total == EXPECT_BYTES, f"manifest sums to {total} bytes, metadata says {EXPECT_BYTES}"

    # 7. Reconcile against metadata.json, which was written separately.
    inv = meta["observed_inventory"]
    assert (inv["n_files"], inv["n_groups"], inv["per_group"], inv["total_bytes"]) == \
        (EXPECT_FILES, EXPECT_GROUPS, EXPECT_PER_GROUP, EXPECT_BYTES), \
        f"metadata.json observed_inventory disagrees with the manifest: {inv}"

    # 8. Reconcile against observed_inventory.csv, a third independent view.
    for r in inventory:
        assert groups[(r["mode"], r["cell"])] == int(r["n_final_text"]), \
            f"observed_inventory.csv disagrees with the manifest at {r['mode']}/{r['cell']}"
        assert r["evidence"] == "OBSERVED_FILE_INVENTORY", \
            f"inventory row is not marked observed: {r}"
    assert len(inventory) == EXPECT_GROUPS, "inventory does not cover all eight groups"

    # 9. Exactly one run is near-empty, and the figure names it. If a second one appears,
    #    the singular on the page is wrong and the build must stop.
    tiny = [r for r in rows if r["bytes"] < 1000]
    assert len(tiny) == 1, f"{len(tiny)} runs under 1 kB; the figure names exactly one"
    empty = tiny[0]
    assert empty["bytes"] == 87, f"the near-empty run is {empty['bytes']} bytes, not 87"

    # 10-12. The labels resolve, and the reference version on the page is read, not typed.
    assert set(CELLS) <= set(truth), "a plotted cell type is missing from the ground truth"
    assert PILOT_ONLY_CELL in truth and PILOT_ONLY_CELL not in {r["cell"] for r in rows}, \
        "the pilot control cell is no longer the one ground-truth cell outside this corpus"
    assert truth["census_version"] == CENSUS_VERSION, \
        f"ground truth is Census {truth['census_version']}, the figure prints {CENSUS_VERSION}"

    # 13. Nothing synthetic reaches the page. Every plotted row came from the manifest of
    #     preserved files, which carries a source path and a hash for each run.
    for r in rows:
        assert r["source_path"] and r["sha256"], f"a plotted run has no provenance: {r}"
        assert r["local_path"].startswith("data/raw/"), f"unexpected local path: {r['local_path']}"

    # 14-15. The recorded corpus IS the planned run. The design parsed from the protocol
    #        document has to match the grid this figure draws, run for run.
    assert (plan["cells"], plan["modes"], plan["per_group"]) == \
        (len(CELLS), len(MODES), EXPECT_PER_GROUP), \
        f"the protocol plans {plan['cells']}x{plan['modes']}x{plan['per_group']}, the figure draws " \
        f"{len(CELLS)}x{len(MODES)}x{EXPECT_PER_GROUP}"
    assert plan["planned"] == len(rows), \
        f"{len(rows)} runs recorded against {plan['planned']} planned; the headline is a ratio " \
        "and both of its numbers must be derived"

    # 16-17. Two ways the preserved rows are tied to that run rather than to some other.
    #        Balance alone cannot do this: any 15-per-group subset balances.
    stamp = plan["date"].replace("-", "")
    strays = [r["run_id"] for r in rows if r["run_id"].split("_")[1] != stamp]
    assert not strays, \
        f"{len(strays)} session ids are not from the protocol date {plan['date']}: {strays[:3]}"
    off_base = [r["run_id"] for r in rows if f"/logs/{plan['log_base']}/" not in r["source_path"]]
    assert not off_base, \
        f"{len(off_base)} runs are not under the protocol log base {plan['log_base']}: {off_base[:3]}"

    return {"total_bytes": total, "empty": empty,
            "span_kb": (min(r["bytes"] for r in rows) / 1000, max(r["bytes"] for r in rows) / 1000)}


def check_sources_absent():
    """Fail the build if the material that would retire this figure has appeared.

    The figure prints two statements of absence. Each is asserted here, so neither can
    quietly go stale: if the thing exists, the build stops and says what to do instead.
    """
    raw = D / "data/raw"
    assert not raw.exists(), (
        f"{raw} now exists. The preserved texts are readable again: inspect the 87-byte "
        "run, then remove the TO CHECK note from this figure.")
    validated = D / "data/validated_extractions.json"
    assert not validated.exists(), (
        f"{validated} now exists. An adjudicated extraction is available: rebuild the "
        "outcome panels from it instead of shipping a corpus-only figure.")


# ---------------------------------------------------------------------------
# Drawing
# ---------------------------------------------------------------------------

def dodge(values, min_sep, lane):
    """Vertical offsets that let a reader count overlapping dots.

    x stays exact. Points closer than *min_sep* on x take the lowest free lane, lanes
    alternating above and below the row. Deterministic, and it encodes nothing.
    """
    order = sorted(range(len(values)), key=lambda i: values[i])
    lanes = []            # lanes[k] = x of the last point placed in lane k
    out = [0.0] * len(values)
    for i in order:
        x = values[i]
        k = next((k for k, last in enumerate(lanes) if x - last >= min_sep), None)
        if k is None:
            lanes.append(x)
            k = len(lanes) - 1
        else:
            lanes[k] = x
        out[i] = (0 if k == 0 else ((k + 1) // 2) * (1 if k % 2 else -1)) * lane
    return out


def strip(ax, rows, plan, words):
    """One dot per run, blocked by resolution mode, one row per requested cell type.

    The right-hand column is the per-row form of the headline: what the manifest records,
    under a heading that names what was planned. It reads "15" and not "15/15", because
    this project's own evaluation document writes accuracies in exactly that shape
    ("fetch_all grounded 15/15"), and a score is the one thing this figure must not appear
    to report.
    """
    #: Label columns, as axes fractions derived from the inch layout. Writing them in
    #: inches and converting keeps the labels aligned with the paragraphs below the panel.
    fx = lambda x_in: (x_in - AX_X) / AX_W

    #: A mode heading sits 0.55 above its own first row and 1.40 under the block before it,
    #: so it reads as the head of the block below rather than floating between the two.
    ys, labels = {}, []
    y = 10.0
    for mode in MODES:
        labels.append((MARGIN, y + 0.55, mode, STRUCT["text"]))
        for cell in CELLS:
            ys[(mode, cell)] = y
            labels.append((MARGIN + INDENT, y, CELL_LABEL[cell], GREY["text"]))
            y -= 1.0
        y -= 0.95

    for (mode, cell), yy in ys.items():
        group = [r for r in rows if r["mode"] == mode and r["cell"] == cell]
        xs = [r["bytes"] / 1000 for r in group]
        off = dodge(xs, min_sep=0.22, lane=0.165)
        # Rows sit one unit apart. A dodge that reached half a unit would put a run in the
        # neighbouring row's band and a reader would count it there.
        assert max(abs(o) for o in off) <= 0.38, \
            f"{mode}/{cell} dodges {max(abs(o) for o in off):.2f} units into the next row"
        ax.scatter(xs, [yy + o for o in off], s=4.2, facecolor=ACCENT, edgecolor="white",
                   linewidth=0.25, zorder=3, clip_on=False)
        ax.text(1.022, yy, str(len(group)), ha="left", va="center", fontsize=SMALL,
                color=GREY["text"], fontfamily=SMALL_FAMILY,
                transform=ax.get_yaxis_transform())
        words.append(str(len(group)))

    for x_in, yy, text, color in labels:
        ax.text(fx(x_in), yy, text, ha="left", va="center", fontsize=SMALL, color=color,
                fontfamily=SMALL_FAMILY, transform=ax.get_yaxis_transform())
        words.append(text)

    ax.set_xlim(0, 13.0)
    ax.set_ylim(min(ys.values()) - 0.65, 11.05)
    ax.set_xticks([0, 3, 6, 9, 12])
    ax.set_yticks([])
    tidy(ax, keep=("bottom",))
    ax.tick_params(labelsize=SMALL, colors=GREY["text"])
    for t in ax.get_xticklabels():
        t.set_fontfamily(SMALL_FAMILY)
    for s in ax.spines.values():
        s.set_color(GREY["rule"])
    return ys


def callout(ax, ys, empty, rows, words):
    """Name the near-empty run beside its own dot, on its own row.

    Direct labelling, not a leader into the margin: a label set above the dot would sit on
    the row above and read as that row's. The gap it is placed in is measured, so the label
    cannot collide with a neighbouring run if the corpus is ever re-preserved.
    """
    yy = ys[(empty["mode"], empty["cell"])]
    x = empty["bytes"] / 1000
    same_row = sorted(r["bytes"] / 1000 for r in rows
                      if r["mode"] == empty["mode"] and r["cell"] == empty["cell"])
    gap = same_row[1] - x
    assert gap > 1.6, f"no room to label the near-empty run: next run is {gap:.2f} kB away"
    ax.text(x + 0.30, yy, f"{empty['bytes']} bytes", ha="left", va="center",
            fontsize=SMALL, color=STRUCT["text"], fontfamily=SMALL_FAMILY)
    words.extend([str(empty["bytes"]), "bytes"])


def para(fig, x_in, y_in, text, width=None, size=SMALL, color=None, emph=False, words=None):
    """Place a paragraph by absolute inches from the top-left. Returns the next free y.

    *width* is the column the text must wrap inside. Each placed line carries that column's
    right edge with it, so :func:`check_text_fits` checks a note against its own column and
    not merely against the page: a line that spilled into the next column would otherwise
    pass every check here while reading as two notes run together.
    """
    W, H = fig.get_size_inches()
    width = (PAGE_W - 2 * MARGIN) if width is None else width
    kw = dict(fontsize=size, color=color or GREY["text"], ha="left", va="top")
    family = EMPH_CHAIN if emph else (SMALL_FAMILY if size <= SMALL else None)
    if family:
        kw["fontfamily"] = family
    if words is not None:
        words.extend(text.split())
    y = y_in
    for ln in wrap_to(text, width, size, kw.get("fontfamily")):
        t = fig.text(x_in / W, 1 - y / H, ln, **kw)
        t.si09_col_x1, t.si09_col_w = x_in + width, width
        y += leading(size)
    return y


def wrapped_lines(text, width, size=SMALL, family=None):
    """Line count of *text* set in a *width*-inch column. The page height is its sum."""
    return len(wrap_to(text, width, size, family))


def _narrowest(head, body, target, floor, cap, step=0.01):
    """The narrowest column, at or above *floor*, that sets this note in *target* lines.

    Greedy wrapping is monotone in the column: a wider column never takes more lines. The
    scan can therefore stop at the first width that fits and that width is the minimum.
    """
    w = floor
    while w <= cap + 1e-9:
        if wrapped_lines(head, w) + wrapped_lines(body, w) <= target:
            return w
        w += step
    return None


def column_widths(notes):
    """Split the type column across the three notes so the page is as short as it can be.

    The page height is the TALLEST column, so that is the quantity to minimise, and the
    two obvious rules both miss it. Equal columns let the longest note set the height
    while white space stands beside the shortest. Width in proportion to content, which
    this figure used until round 4, is only a proxy: it came out at 7 / 9 / 6 lines, and a
    hill-climb could not escape 7 / 7 / 8 because every single trade made some column
    worse before any made the page shorter.

    So the height is searched directly. For each line count in turn, ask what the
    narrowest column is that sets each note in that many lines; the smallest count whose
    three minima fit the type column is the shortest the page can be. The leftover width
    is then shared out in proportion to what each note holds, which cannot cost a line
    because it only widens columns. Nothing is sized by eye.
    """
    avail = PAGE_W - 2 * MARGIN - 2 * GUTTER
    # Two floors. A column under MIN_COL cannot hold this figure's longest unbreakable
    # tokens -- a session id, a manifest path -- and would set them one to a line. And a
    # column must hold its own heading on ONE line: the headings are what a reader scans,
    # and a heading that wrapped also pushed its body a line down, off the baseline the
    # other two bodies share.
    floors = [max(MIN_COL, text_width(h) + HEAD_SLACK) for h, _ in notes]
    assert sum(floors) <= avail, "the three headings do not fit the type column between them"
    want = [text_width(h) + text_width(b) for h, b in notes]
    for target in range(1, 40):
        mins = [_narrowest(h, b, target, f, avail) for (h, b), f in zip(notes, floors)]
        if any(m is None for m in mins) or sum(mins) > avail:
            continue
        slack = avail - sum(mins)
        w = [m + slack * x / sum(want) for m, x in zip(mins, want)]
        break
    else:
        raise AssertionError("the notes cannot be set in three columns at this measure")
    tallest = max(wrapped_lines(h, x) + wrapped_lines(b, x) for x, (h, b) in zip(w, notes))
    assert tallest <= target, \
        f"sharing out the slack cost a line: {tallest} against the {target} that was fitted"
    for x, f, (h, _) in zip(w, floors, notes):
        assert x >= f - 1e-9, f"a note column came out at {x:.2f} in, under {f:.2f}: {h!r}"
    assert abs(sum(w) - avail) < 1e-6, "the note columns do not fill the type column"
    x = MARGIN
    out = []
    for width in w:
        out.append((x, width))
        x += width + GUTTER
    return out


def rule(fig, x0_in, x1_in, y_in):
    W, H = fig.get_size_inches()
    fig.add_artist(plt.Line2D([x0_in / W, x1_in / W], [1 - y_in / H] * 2,
                              color=GREY["faint"], linewidth=0.5,
                              transform=fig.transFigure))


def check_contrast(fig):
    """Every word on the page reaches 4.5:1 against white (WCAG AA for normal text).

    The qualifications on this figure are the part a reader must not skim, and the first
    rebuild set the footer in STRUCT["faint"], which measures 2.52:1 and read as decoration
    beside the blue dots. STRUCT["muted"] measures 4.46:1 and still misses the threshold at
    6 pt. The threshold is checked here rather than judged by eye, so no later edit can
    quietly pale a caveat back out.
    """
    def luminance(rgb):
        f = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
        r, g, b = (f(c) for c in rgb)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    worst = None
    for t in fig.findobj(matplotlib.text.Text):
        if not t.get_text().strip():
            continue
        ratio = 1.05 / (luminance(matplotlib.colors.to_rgb(t.get_color())) + 0.05)
        if worst is None or ratio < worst[0]:
            worst = (ratio, t.get_text()[:40], t.get_color())
    assert worst and worst[0] >= 4.5, \
        f"text at {worst[0]:.2f}:1 contrast, below the 4.5:1 floor: {worst[2]} {worst[1]!r}"
    return worst[0]


def check_text_fits(fig):
    """No text runs off the page, and no note runs out of its column.

    Measured from the rendered boxes, not from a guess. The first draft of this figure
    silently clipped eight row labels off the left edge and ran four paragraphs past the
    right. Both were invisible to every other assert here, because every number on the page
    was correct. The column check is the same failure one measure smaller, and it is the
    second, independent measurement of every note line: :func:`wrap_to` sets the line from
    the font's advance widths before the figure exists, and this reads the box the figure
    actually drew. A line that spilled into the next column would otherwise pass every
    check here while reading as two notes run together.
    """
    fig.canvas.draw()
    rend = fig.canvas.get_renderer()
    W, H = fig.get_size_inches()
    px = fig.dpi
    widest = -99.0        # the closest any note line comes to its column edge, in inches
    for t in fig.findobj(matplotlib.text.Text):
        if not t.get_text().strip():
            continue
        bb = t.get_window_extent(renderer=rend)
        assert bb.x0 >= -1.0 and bb.x1 <= W * px + 1.0, \
            f"text runs off the page horizontally: {t.get_text()[:60]!r}"
        assert bb.y0 >= -1.0 and bb.y1 <= H * px + 1.0, \
            f"text runs off the page vertically: {t.get_text()[:60]!r}"
        limit = getattr(t, "si09_col_x1", None)
        if limit is not None:
            assert bb.x1 <= limit * px + 1.0, (
                f"a line overruns its {t.si09_col_w:.2f} in column by "
                f"{(bb.x1 / px - limit) * 25.4:.2f} mm: {t.get_text()[:60]!r}")
            if t.si09_col_w < PAGE_W - 2 * MARGIN - 1e-9:   # a note line, not the headline
                widest = max(widest, bb.width / px - t.si09_col_w)
    return widest


def main():
    resolved = apply()
    rows = load_manifest()
    inventory = load_inventory()
    meta = json.loads((D / "metadata.json").read_text())
    truth = json.loads((D / "data/source/mammalian_resolution_ground_truth.json").read_text())
    plan = load_protocol()
    check_sources_absent()
    found = check_corpus(rows, inventory, meta, truth, plan)

    # Three notes under the hairline, one per column: what was cut, what the reconciliation
    # does and does not establish, and the conventions this item runs under. Each heading
    # states its own point, so a reader takes the three without reading the bodies.
    empty = found["empty"]
    # The preservation date is READ, like every other number on the page. It was typed once,
    # and a typed date beside a hash is the kind of thing that stays at 2026-09-17 after the
    # corpus is preserved again.
    preserved = meta["created"]
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", preserved), \
        f"metadata.json created is not a date: {preserved!r}"
    notes = [
        ("Panels b–d are cut, not restyled.",
         "Their commitment, abstention and modal-agreement rates came from counts "
         "invented to exercise the layout; this item's metadata says never to cite them "
         "as evidence. The texts have no adjudicated extraction."),
        # The second note has to say WHY verification stopped, not only that it did. A
        # round that said "no preserved text was read" and left out "they are not here"
        # read as unfinished work rather than as material the package does not hold.
        ("TO CHECK — manifest reconciled, no preserved text read.",
         # "Every count is re-derived and reconciled against two independent views" became
         # "re-derived and reconciled against two independent views": the subject is the
         # heading's own subject and restating it cost two words, which the headline needed
         # to narrow its second clause from "never measured" to "not verified here".
         "Counts are re-derived and reconciled against two independent views. The "
         "preserved texts are not in this package: none was read, no hash recomputed. "
         f"Those hashes date from preservation, "
         f"{preserved}. The {empty['bytes']}-byte run is {empty['mode']}, "
         f"{CELL_LABEL[empty['cell']].split(' (')[0]}, "
         f"{'_'.join(empty['run_id'].split('_')[:3])}; whether it failed or was "
         "truncated is unconfirmed."),
        # "Powered run" is in the heading because the instruction that follows it -- do not
        # pool -- is the consequential one, and it was buried mid-paragraph. The epsilon
        # and scaffold line stays in the heading too: every item in this SI set states both
        # where a reader meets the panel, and for this item both are "none".
        # The DENOMINATOR is sourced here, in the note that says which run this is, and not
        # in the TO CHECK note: where the plan came from is established, not outstanding.
        ("Powered run; no scaffold, no log-gap, no epsilon.",
         f"Planned N: the hash-checked protocol, written with the run on {plan['date']}. "
         "Every session id carries that date. Do not pool with the "
         f"N = {plan['pilot_n']} pilot table. This item resolves a target "
         f"label, not sequence activity. Cell Ontology/Census {truth['census_version']}. "
         "data/observed_corpus_manifest.csv: one SHA256 per run."),
    ]

    # The page height is a SUM, not a guess: every note is wrapped to its own column first,
    # and the figure is made exactly tall enough to hold the tallest of the three.
    cols = column_widths(notes)
    note_lines = [wrapped_lines(h, w) + wrapped_lines(b, w)
                  for (_, w), (h, b) in zip(cols, notes)]
    W = PAGE_W
    H = (NOTES_Y                        # top of the notes
         + max(note_lines) * leading()  # the tallest column
         + LEAD_GAP                     # its heading-to-body gap
         + BOTTOM)
    fig = plt.figure(figsize=(W, H))
    words = []

    # The headline carries BOTH claims. Every planned run is recorded, and no outcome has
    # been measured from them. A title that named only the first would let the mode-blocked
    # lengths below it read as the result the figure does not have. It is a RATIO because
    # "120 recorded runs" is compatible with a balanced subset of a larger plan: the
    # denominator is what makes it a completeness claim, and it is read, not typed.
    #
    # SECOND CLAUSE NARROWED: "not verified or reported HERE", not "never measured".
    # An independent review caught the earlier wording as an overclaim and it was right.
    # "no grounding outcome has been measured" is categorical and historical: it asserts the
    # measurement never happened anywhere. What this package supports is narrower and is
    # about THIS package. The evaluation document does carry accuracy and reproducibility
    # tables; what is missing here is the per-run adjudication needed to verify an outcome,
    # so no outcome can be checked from what is in front of the reader.
    # A figure may say what it cannot show. It may not say what was never done, unless it
    # has looked everywhere, and this one has not.
    para(fig, MARGIN, 0.10,
         f"{len(rows)} of {plan['planned']} planned runs recorded; no grounding outcome "
         "is verified or reported here",
         size=BODY, color=STRUCT["text"], emph=True, words=words)
    # The one sentence that blocks the misreading sits directly above the plot, at the
    # title's size. It is the thing a reader must not miss, so it is not at the floor.
    para(fig, MARGIN, 0.31,
         "Text length is a corpus diagnostic. It does not measure grounding performance.",
         size=BODY, color=STRUCT["text"], words=words)
    # The dodge is a drawing device, not a variable. Saying so costs seven words, paid for
    # by dropping "15 repeats per group" from the footer, which the eight n = 15 labels
    # already carry.
    para(fig, MARGIN, 0.51,
         "One dot is one run; vertical offset separates overlapping dots.",
         words=words)

    # The head of the right-hand column, set so that its second line shares a baseline
    # with the line to its left. It names the planned per-group N once, where the recorded
    # counts are, so the headline's ratio can be checked row by row and not only in total.
    ncol_x = AX_X + 1.022 * AX_W
    ncol_w = PAGE_W - MARGIN - ncol_x
    # Both lines take the structural dark, because both are the head. The planned
    # denominator set paler than the words above it would read as an aside, and it is the
    # half of the ratio a reader cannot get from the dots.
    y = para(fig, ncol_x, 0.51 - leading(), "runs recorded", width=ncol_w,
             color=STRUCT["text"], words=words)
    para(fig, ncol_x, y, f"({plan['per_group']} planned)", width=ncol_w,
         color=STRUCT["text"], words=words)

    ax = ax_at(fig, AX_X, AX_TOP, AX_W, AX_H, frame=True)
    ys = strip(ax, rows, plan, words)
    callout(ax, ys, empty, rows, words)
    para(fig, AX_X, XLABEL_Y, "final text size (kB)", words=words)

    rule(fig, MARGIN, W - MARGIN, RULE_Y)

    for (x_in, col_w), (head, body) in zip(cols, notes):
        y = para(fig, x_in, NOTES_Y, head, width=col_w, color=STRUCT["text"],
                 emph=True, words=words)
        para(fig, x_in, y + LEAD_GAP, body, width=col_w, words=words)

    # Type floor and word budget. Fix the cause, never the budget: cut a word that earns
    # less. A caption that is not counted is a caption that grows.
    sizes = [t.get_fontsize() for t in fig.findobj(matplotlib.text.Text) if t.get_text()]
    assert min(sizes) >= TYPE_FLOOR_PT, f"type below the {TYPE_FLOOR_PT} pt floor: {min(sizes)}"
    assert len(words) <= WORD_BUDGET, f"{len(words)} words on the page, budget {WORD_BUDGET}"
    assert abs(fig.get_size_inches()[0] - 170 * MM) < 1e-9, "figure is not exactly 170 mm wide"
    contrast = check_contrast(fig)
    widest = check_text_fits(fig)

    paths = save_all(fig, OUT)
    plt.close(fig)
    print(f"font: {resolved['font']}  (Avenir present: {resolved['avenir']})")
    print(f"{len(rows)} runs, {found['total_bytes']:,} bytes, "
          f"{found['span_kb'][0]:.3f}-{found['span_kb'][1]:.2f} kB")
    print(f"{len(words)} words on the page (budget {WORD_BUDGET}); "
          f"{W * 25.4:.1f} x {H * 25.4:.1f} mm; palest type {contrast:.2f}:1")
    print("notes: " + " / ".join(f"{n} lines in {w:.2f} in"
                                 for n, (_, w) in zip(note_lines, cols))
          + f"; tightest line clears its column by {-widest * 25.4:.1f} mm; "
          f"below the rule {(H - RULE_Y) / H * 100:.0f}% of the page")
    for ext, p in paths.items():
        print(f"  {ext}: {p}")


if __name__ == "__main__":
    main()
