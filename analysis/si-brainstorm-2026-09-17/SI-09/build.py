#!/usr/bin/env python3
"""Render SI-9: the preserved grounding corpus, and the record of the panels that were cut.

What this figure is
-------------------
One panel, lettered a. 120 dots, one per agent run of the powered cell-type-grounding
evaluation, placed by the size of that run's final text file. The claim is that every
planned run is recorded, and that no grounding outcome is verified or reported here.

The claim is made in the LEGEND, not on the page. Under the author's rulings of
2026-11-08 an SI figure carries no title and no sentence: it carries the panel letter,
the axis label, the row labels, the counts column and one direct label on the near-empty
run. Every sentence the 2026-10-25 build set on the page -- the headline, the two lines
above the plot, and the three notes under the hairline -- now sits in `caption.md`
verbatim. The qualifications did not shrink; they moved.

The planned denominator is READ, not assumed. :func:`load_protocol` parses the design from
the powered section of `data/source/mammalian-celltype-resolution-eval.md` -- 4 cells x 2
modes x N=15 = 120 headless runs, 2026-06-26 -- after checking that document's SHA256
against `data/source_provenance.json`. A balanced corpus and a complete one look identical
in a manifest, so the build also asserts that every session id carries the protocol date
and that every source path sits under the protocol's own log base. Without those, "120
recorded runs" would be a count of what survived rather than a count of what was planned.

What this build verifies, and what it does not
----------------------------------------------
It re-derives every count and the byte total from the manifest and reconciles them against
two independently written views, and it verifies the protocol document by hash. It does not
re-read the preserved TEXTS and recomputes none of their hashes: `data/raw/` is absent from
this package, and :func:`check_sources_absent` asserts that it is. Those hashes were
recorded once, at preservation on 2026-09-17, by a different process. The figure therefore
claims a reconciled manifest, never a verified output file, and the TO CHECK note in the
legend says so in those terms.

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
inspected and the TO CHECK note struck from the legend. The second means an adjudicated extraction now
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
                     WONG, GREY, STRUCT, BODY, SMALL, TINY, tidy, MM, EMPH_CHAIN,
                     FONT_CHAIN)

D = Path(__file__).resolve().parent
#: Where the renders land. Unset, they stay in this tree under ``_render/``, mirroring the
#: manuscript layout; the installer sets AGCRE_MS_ROOT to a manuscript checkout. Nothing
#: writes into the manuscript repo by default.
import os  # noqa: E402
_MS_ROOT = Path(os.environ.get("AGCRE_MS_ROOT",
                               Path(__file__).resolve().parents[1] / "_render"))
OUT = _MS_ROOT / "supp_figures/Fig2_evaluation/FigS_grounding/SI-09"
#: The strings the author's 2026-11-08 rulings took off the page, written out on every
#: build. They stay derived here rather than typed into a legend by hand.
LEGEND = D / "legend_auto.md"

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
#: from 233 to 209 to 206 while the page still carried its own documentation, and to 43
#: when the author's 2026-11-08 rulings sent every sentence to the legend. What is left is
#: the panel letter, eight row labels, eight counts, the counts head, the axis label and
#: one direct label on the near-empty run.
WORD_BUDGET = 43
TYPE_FLOOR_PT = 6.0

#: Avenir Light, the house face, and the face the author's hand-tightened Figure 1 sets.
#: The 2026-10-25 build set every word at 6 pt one cut heavier, because seven-line note
#: columns at 6 pt Light thinned out against the blue dots. Those columns are now in the
#: legend, so the figure comes back to Light and matches Figure 1 cut for cut.
SMALL_FAMILY = FONT_CHAIN

# Layout, in inches from the top-left of the page. Heights are sums of these, never guessed.
PAGE_W = width_in("full")
MARGIN = 0.08              # left and right type margin
LETTER_Y = 0.06            # top of the panel letter
LABEL_X = MARGIN + 0.11    # mode labels; the letter stands left of all of the panel's ink
INDENT = 0.17              # cell-type labels hang under their mode label
AX_X, AX_W = 1.29, 4.46    # the strip plot's own box
AX_TOP, AX_H = 0.26, 1.62

# The row rhythm, in the plot's own y units. One unit is one row. The three gaps have to
# come out in order -- a mode header closer to the rows it heads than the rows are to each
# other, and both well inside the gap between the two blocks -- and at 8 pt a header that
# cleared its first row at 6 pt no longer does. :func:`check_row_rhythm` measures all three
# from the rendered boxes.
MODE_HDR = 0.95            # a mode header sits this far above its own first row
BLOCK_GAP = 1.56           # extra units between the two mode blocks
TOP_PAD = 0.50             # headroom above the first mode header
BOT_PAD = 0.65             # below the last row
XLABEL_Y = AX_TOP + AX_H + 0.20    # under the tick labels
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

    #: A mode heading sits :data:`MODE_HDR` above its own first row and further under the
    #: block before it, so it reads as the head of the block below rather than floating
    #: between the two.
    #: It is the one header inside this panel, so it takes the header size, 8 pt. The four
    #: cell labels under it take 6 pt. Size carries the hierarchy, as it does in Figure 1.
    ys, labels = {}, []
    y = 10.0
    for mode in MODES:
        labels.append((LABEL_X, y + MODE_HDR, mode, BODY, "si09_mode"))
        for cell in CELLS:
            ys[(mode, cell)] = y
            labels.append((LABEL_X + INDENT, y, CELL_LABEL[cell], SMALL, "si09_cell"))
            y -= 1.0
        y -= BLOCK_GAP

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
        t = ax.text(1.022, yy, str(len(group)), ha="left", va="center", fontsize=SMALL,
                    color=STRUCT["text"], fontfamily=SMALL_FAMILY,
                    transform=ax.get_yaxis_transform())
        t.si09_count = True
        words.extend(str(len(group)).split())

    for x_in, yy, text, size, tag in labels:
        t = ax.text(fx(x_in), yy, text, ha="left", va="center", fontsize=size,
                    color=STRUCT["text"], fontfamily=SMALL_FAMILY,
                    transform=ax.get_yaxis_transform())
        setattr(t, tag, True)
        words.extend(text.split())

    ax.set_xlim(0, 13.0)
    ax.set_ylim(min(ys.values()) - BOT_PAD, 10.0 + MODE_HDR + TOP_PAD)
    ax.set_xticks([0, 3, 6, 9, 12])
    ax.set_yticks([])
    # Left and bottom spines, as the author's ruling 5 of 2026-11-08 sets them, and no
    # others. The left spine carries no scale: y is categorical, it has no ticks and no
    # labels, and the dodge inside a row is a drawing device. It stands at x = 0 kB, which
    # is the true origin of the one scale this panel has, and it bounds the plot so that
    # the row labels read as a column outside it. Two independent reviews asked for it.
    tidy(ax, keep=("left", "bottom"))
    ax.tick_params(labelsize=SMALL, colors=STRUCT["text"])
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


def para(fig, x_in, y_in, text, width=None, size=SMALL, color=None, emph=False, words=None,
         va="top", tag=None):
    """Place a paragraph by absolute inches from the top-left. Returns the next free y.

    *width* is the column the text must wrap inside. Each placed line carries that column's
    right edge with it, so :func:`check_text_fits` checks a line against its own column and
    not merely against the page: a line that spilled into the next column would otherwise
    pass every check here while reading as two labels run together.

    *va* is the vertical anchor. *tag* names an attribute set on every placed line, so a
    later check can find this block among the figure's text without matching its string.
    """
    W, H = fig.get_size_inches()
    width = (PAGE_W - 2 * MARGIN) if width is None else width
    kw = dict(fontsize=size, color=color or STRUCT["text"], ha="left", va=va)
    family = EMPH_CHAIN if emph else (SMALL_FAMILY if size <= SMALL else None)
    if family:
        kw["fontfamily"] = family
    if words is not None:
        words.extend(text.split())
    y = y_in
    for ln in wrap_to(text, width, size, kw.get("fontfamily")):
        t = fig.text(x_in / W, 1 - y / H, ln, **kw)
        t.si09_col_x1, t.si09_col_w = x_in + width, width
        if tag:
            setattr(t, tag, True)
        y += leading(size)
    return y


def write_legend(headline, standfirst, notes):
    """Write every string this figure used to set on the page, to :data:`LEGEND`.

    The author's rulings of 2026-11-08 keep an SI figure free of sentences. A caveat moved
    off a figure and typed into a caption stops being derived, and this item's caveats
    carry eight numbers that the build reads from source on each run: the planned and
    recorded counts, the preservation date, the near-empty run's size, mode, cell and
    session id, the protocol date, the pilot N and the Census version. Writing the legend
    from the same strings the figure used to draw keeps the caption and the data on one
    chain, so a re-preserved corpus moves both or neither.
    """
    out = ["<!-- Written by SI-09/build.py. Do not edit; edit the build. -->",
           "", "# SI-09 legend text", "",
           "Every string below was set on the figure before the author's rulings of "
           "2026-11-08. Each is reproduced verbatim, and each number in it is derived on "
           "every build.", "", "## Headline", "", headline, "", "## Above the plot", ""]
    out += [f"- {s}" for s in standfirst]
    out += ["", "## Notes, formerly under the hairline", ""]
    for head, body in notes:
        out += [f"**{head}** {body}", ""]
    LEGEND.write_text("\n".join(out).rstrip() + "\n")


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


def check_row_rhythm(fig, floor_mm=0.8):
    """The three vertical gaps in the row block come out in order, and none of them closes.

    A mode header has to read as the head of the four rows under it: nearer to them than
    they are to each other, and well clear of the block above. The first restyled draft
    promoted the headers from 6 pt to 8 pt, which is the author's size for a header, and
    the taller line closed the gap the 6 pt line had. This measures the white between the
    rendered boxes rather than the distance between their centres, so a later change of
    size cannot quietly reopen that collision.
    """
    fig.canvas.draw()
    rend = fig.canvas.get_renderer()
    px = fig.dpi
    rows = sorted(((t.get_window_extent(renderer=rend), kind)
                   for t in fig.findobj(matplotlib.text.Text)
                   for kind in ("si09_mode", "si09_cell") if getattr(t, kind, False)),
                  key=lambda r: -r[0].y1)
    assert len(rows) == len(MODES) * (1 + len(CELLS)), \
        f"{len(rows)} row labels found, expected {len(MODES) * (1 + len(CELLS))}"
    header, between, block = [], [], []
    for (above, kind_a), (below, kind_b) in zip(rows, rows[1:]):
        gap = (above.y0 - below.y1) / px * 25.4
        (header if kind_a == "si09_mode" else block if kind_b == "si09_mode"
         else between).append(gap)
    assert min(header) >= floor_mm, \
        f"a mode header clears its first row by {min(header):.2f} mm, under {floor_mm} mm"
    assert max(header) < min(between), (
        f"a mode header stands {max(header):.2f} mm off its rows, which are "
        f"{min(between):.2f} mm apart: the header does not read as their head")
    assert min(block) > max(between), (
        f"the two mode blocks are {min(block):.2f} mm apart, no more than the "
        f"{max(between):.2f} mm between rows inside one")
    return min(header), min(between), min(block)


def check_head_clears(fig, floor_mm=2.5):
    """The counts head must stand clear of the first recorded count.

    An independent review of the first restyled draft read the head's second line and the
    first "15" under it as one column of numbers, which makes the planned count look like
    a ninth row. The head moved up to the panel letter's line; this measures the gap it
    gained, from the rendered boxes, so a later edit cannot close it again in silence.
    """
    fig.canvas.draw()
    rend = fig.canvas.get_renderer()
    boxes = lambda flag: [t.get_window_extent(renderer=rend)
                          for t in fig.findobj(matplotlib.text.Text)
                          if getattr(t, flag, False)]
    head, counts = boxes("si09_head"), boxes("si09_count")
    assert head and counts, "the counts head or the counts are not tagged"
    gap = (min(b.y0 for b in head) - max(b.y1 for b in counts)) / fig.dpi * 25.4
    assert gap >= floor_mm, \
        f"the counts head clears the first count by {gap:.2f} mm, under the {floor_mm} mm floor"
    return gap


def main():
    resolved = apply()
    rows = load_manifest()
    inventory = load_inventory()
    meta = json.loads((D / "metadata.json").read_text())
    truth = json.loads((D / "data/source/mammalian_resolution_ground_truth.json").read_text())
    plan = load_protocol()
    check_sources_absent()
    found = check_corpus(rows, inventory, meta, truth, plan)

    # The three notes the 2026-10-25 build set under a hairline: what was cut, what the
    # reconciliation does and does not establish, and the conventions this item runs under.
    # The author's 2026-11-08 rulings take them off the page. They are still BUILT here,
    # word for word, and written to legend_auto.md, because five of their numbers are
    # derived -- the preservation date, the near-empty run's size, mode, cell and session
    # id, the protocol date, the pilot N and the Census version. A legend typed by hand
    # would hold those numbers at the values they had on the day someone typed them.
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

    # The headline the 2026-10-25 build set over the plot, and the two lines under it.
    # Same reason as the notes: both numbers in the ratio are derived, so the legend takes
    # the built string rather than a typed copy of it.
    headline = (f"{len(rows)} of {plan['planned']} planned runs recorded; no grounding "
                "outcome is verified or reported here")
    standfirst = ["Text length is a corpus diagnostic. It does not measure grounding "
                  "performance.",
                  "One dot is one run; vertical offset separates overlapping dots."]
    write_legend(headline, standfirst, notes)

    # The page height is a SUM, not a guess. With the notes in the legend it is the plot
    # plus its axis label: nothing is padded to fill a page.
    W = PAGE_W
    H = XLABEL_Y + leading() + BOTTOM
    fig = plt.figure(figsize=(W, H))
    words = []

    # One panel, so one letter, lowercase Avenir Light at 8 pt, left of all of the panel's
    # ink. The caption refers to the figure as a.
    panel_letter(fig, "a", x=MARGIN / W, y=1 - LETTER_Y / H)
    words.append("a")

    ax = ax_at(fig, AX_X, AX_TOP, AX_W, AX_H, frame=True)
    ys = strip(ax, rows, plan, words)
    callout(ax, ys, empty, rows, words)
    # Centred under its own axis, as the author's Figure 1 sets an axis label.
    xlab = "final text size (kB)"
    para(fig, AX_X + (AX_W - text_width(xlab)) / 2, XLABEL_Y, xlab, words=words)

    # The head of the counts column. It names the planned per-group N once, beside the
    # recorded counts, so the ratio the legend states can be checked row by row. It is a
    # header, so it takes 8 pt, and it sits on the panel letter's own line: set lower, at
    # the first mode label, its second line crowded the first count and the two read as
    # one column of numbers. :func:`check_head_clears` measures that gap on every build.
    ncol_x = AX_X + 1.022 * AX_W
    ncol_w = PAGE_W - MARGIN - ncol_x
    y = para(fig, ncol_x, LETTER_Y, "runs recorded", width=ncol_w, size=BODY,
             color=STRUCT["text"], words=words, tag="si09_head")
    para(fig, ncol_x, y, f"({plan['per_group']} planned)", width=ncol_w, size=BODY,
         color=STRUCT["text"], words=words, tag="si09_head")

    # Type floor and word budget. Fix the cause, never the budget: cut a word that earns
    # less. A caption that is not counted is a caption that grows.
    sizes = [t.get_fontsize() for t in fig.findobj(matplotlib.text.Text) if t.get_text()]
    assert min(sizes) >= TYPE_FLOOR_PT, f"type below the {TYPE_FLOOR_PT} pt floor: {min(sizes)}"
    assert len(words) <= WORD_BUDGET, f"{len(words)} words on the page, budget {WORD_BUDGET}"
    assert abs(fig.get_size_inches()[0] - 170 * MM) < 1e-9, "figure is not exactly 170 mm wide"
    contrast = check_contrast(fig)
    widest = check_text_fits(fig)
    head_gap = check_head_clears(fig)
    rhythm = check_row_rhythm(fig)

    paths = save_all(fig, OUT)
    plt.close(fig)
    print(f"font: {resolved['font']}  (Avenir present: {resolved['avenir']})")
    print(f"{len(rows)} runs, {found['total_bytes']:,} bytes, "
          f"{found['span_kb'][0]:.3f}-{found['span_kb'][1]:.2f} kB")
    print(f"{len(words)} words on the page (budget {WORD_BUDGET}); "
          f"{W * 25.4:.1f} x {H * 25.4:.1f} mm; palest type {contrast:.2f}:1")
    print(f"counts head clears its column by {-widest * 25.4:.1f} mm and the first count "
          f"by {head_gap:.1f} mm; rows: header {rhythm[0]:.1f} / between {rhythm[1]:.1f} / "
          f"block {rhythm[2]:.1f} mm; "
          f"legend: {LEGEND} ({sum(len(h.split()) + len(b.split()) for h, b in notes)} "
          f"words in the three notes)")
    for ext, p in paths.items():
        print(f"  {ext}: {p}")


if __name__ == "__main__":
    main()
