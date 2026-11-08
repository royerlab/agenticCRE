#!/usr/bin/env python3
"""Supplementary Figure 2: a mean-background summary hides where a design leaks.

Built from frozen real predictions in ``data/``. CPU only; no checkpoint, no repository
import, no GPU. Every plotted number is recomputed here and asserted against an independent
original metrics table that this script does not otherwise use.

Run::

    /home/yang-joon.kim/.conda/envs/litemind_env/bin/python build.py

Writes ``SI-02.{png,pdf,svg}`` into the manuscript's SI figure directory, plus
``data/plotted_design_metrics.csv`` and ``validation.json`` beside this script.
"""
from __future__ import annotations

import json
import sys

from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "manuscript-figs" / "harness"))
from agstyle import (apply, ax_at, tint, width_in, save_all, panel_letter,
                     WONG, GREY, STRUCT, BODY, SMALL, TINY, tidy)

apply()

#: The house scale is BODY 8 / SMALL 6 / TINY 5. This item sets 25 row labels, three panel
#: titles and two running notes, and at SMALL an independent reviewer could not read them in
#: print. MID is the scale's own midpoint, not a new size: everything a reader must read is
#: set at MID or above, and SMALL is kept for marks a reader only glances at.
MID = (BODY + SMALL) // 2
assert TINY < SMALL < MID < BODY, "MID must sit inside the house scale, not beside it"

ROOT = Path(__file__).resolve().parent
#: Where the renders land. Unset, they stay in this tree under ``_render/``, mirroring the
#: manuscript layout; the installer sets AGCRE_MS_ROOT to a manuscript checkout. Nothing
#: writes into the manuscript repo by default.
import os  # noqa: E402
_MS_ROOT = Path(os.environ.get("AGCRE_MS_ROOT",
                               Path(__file__).resolve().parents[1] / "_render"))
OUT = _MS_ROOT / "supp_figures/Fig1_agent-architecture/FigS_celltype_profiles/SI-02"

TARGET = "midbrain hindbrain boundary"
ARMS = ["simple-gap", "log-gap"]
ARM_COLOR = {"simple-gap": WONG["vermillion"], "log-gap": WONG["blue"]}
ARM_LABEL = {"simple-gap": "Simple gap", "log-gap": "Log gap"}
#: Two strengths of one hue. The exemplar carries its emphasis mostly by area (7.5 against
#: 4.0 pt^2), so round 4 could raise the background tint without the two strengths merging:
#: the round-3 reviewer could not match a pale dot to its row at 170 mm.
DOT_TINT, TICK_TINT = 0.22, 0.30
ARM_TAG = {"simple-gap": "S", "log-gap": "L"}
RANKS = [f"individual_rank{i}" for i in range(1, 6)]
#: S1-S5 and L1-L5. The number is the design's rank under its own objective, so the label
#: needs no key beyond the subtitle, and one design can be followed across all three panels.
DID = {arm: {c: f"{ARM_TAG[arm]}{i}" for i, c in enumerate(RANKS, 1)} for arm in ARMS}
#: The traceable design in panel a is rank 1 under each objective. A rule, not a choice: the
#: build asserts rank 1 really is the best-scoring design in its arm.
EXEMPLAR = RANKS[0]

#: The log-gap objective's pseudocount. NOT assumed -- :func:`recover_epsilon` proves it
#: from the optimizer scores recorded with each design, and the build fails if it cannot.
EPS = 0.1
EPS_REJECT = [0.0, 0.01]

#: The target activity another SI item quotes for "the legacy chr4 + EBFP scaffold", traced
#: to SI-X3/data/source_README.md: "T ~= 10.4" for the old element@chr4-TSS + EBFP model.
#: QUOTED, not derived -- it is the only number on this page the build cannot measure, which
#: is exactly why the page prints it beside the number it CAN measure and asks the author.
QUOTED_LEGACY_T = 10.4

#: Visible words, excluding tick labels. Round 1 of review put about 400 words on the page
#: and the reviewer could not find the result inside them. Cutting a word that earns less is
#: the only way to pass this; raising it is not.
WORD_BUDGET = 230

# ---------------------------------------------------------------------------
# Data.  Everything the figure prints is derived in this block and asserted.
# ---------------------------------------------------------------------------

def load_arm(arm):
    """Return (per-design wide frame, original metrics, run summary, metadata, all rows)."""
    d = ROOT / "data" / arm
    cells = pd.read_csv(d / "per_celltype_activities.csv")
    original = pd.read_csv(d / "specificity_metrics.csv").set_index("condition")
    summary = json.loads((d / "length_experiment_summary.json").read_text())
    meta = pd.read_csv(d / "condition_metadata.csv").set_index("condition")
    frame = (cells[cells.condition.isin(RANKS)]
             .pivot(index="celltype", columns="condition", values="activity")[RANKS])
    assert frame.shape == (25, 5), f"{arm}: expected 25 cell types x 5 designs, got {frame.shape}"
    assert frame.notna().all().all(), f"{arm}: missing predictions"
    assert TARGET in frame.index, f"{arm}: target row absent"
    assert frame.drop(index=TARGET).index.nunique() == 24, f"{arm}: off-target count is not 24"
    return frame, original, summary, meta, cells


def log_gap(t, b, eps):
    return np.log(t + eps) - np.log(b + eps)


def recover_epsilon(rows, meta, arm):
    """Prove the log-gap pseudocount instead of trusting the column name.

    Each design carries the score the optimizer selected it on, parsed from its description.
    For the log-gap arm that score is a log gap. Only one pseudocount reproduces it, so the
    build measures which, and refuses to continue if the accepted value is not separated
    from the rejected ones. An epsilon that cannot be wrong is not a verified epsilon.
    """
    out = []
    for row in rows:
        desc = meta.loc[row["condition"], "description"]
        recorded = float(desc.rsplit("specificity=", 1)[1].rstrip(") "))
        if arm == "log-gap":
            got = log_gap(row["target"], row["background_mean"], EPS)
            assert abs(got - recorded) < 2e-3, (
                f"log-gap {row['condition']}: eps={EPS} gives {got:.5f}, "
                f"optimizer recorded {recorded:.5f}")
            for bad in EPS_REJECT:
                miss = abs(log_gap(row["target"], row["background_mean"], bad) - recorded)
                assert miss > 0.1, (
                    f"log-gap {row['condition']}: eps={bad} also reproduces the recorded "
                    f"score (off by {miss:.4f}); the epsilon check cannot discriminate")
        else:
            got = row["simple_gap"]
            assert abs(got - recorded) < 2e-2, (
                f"simple-gap {row['condition']}: recomputed gap {got:.5f} does not match "
                f"the optimizer's recorded {recorded:.5f}")
        out.append({"condition": row["condition"], "recorded_optimizer_score": recorded,
                    "recomputed": got})
    return out


frames, originals, summaries, metas, selected = {}, {}, {}, {}, {}
verification, eps_evidence, seeds = [], {}, {}
#: Target activity over EVERY condition in the frozen run, not only the ten plotted designs.
#: The author note is built from this, so the page compares a measured ceiling with the
#: quoted one instead of asserting that a number it never shows is wrong.
t_ceiling, n_conditions = {}, {}

for arm in ARMS:
    frame, original, summary, meta, cells = load_arm(arm)
    frames[arm], originals[arm], summaries[arm], metas[arm] = frame, original, summary, meta
    t_ceiling[arm] = float(cells.loc[cells.celltype == TARGET, "activity"].max())
    n_conditions[arm] = int(cells.condition.nunique())

    rows = []
    for cond in RANKS:
        t = frame.loc[TARGET, cond]
        bg = frame.drop(index=TARGET)[cond]
        rows.append({
            "arm": arm, "design": DID[arm][cond], "condition": cond,
            "target": t, "background_mean": bg.mean(),
            "simple_gap": t - bg.mean(),
            "log_gap_eps_0.1": log_gap(t, bg.mean(), EPS),
            "n_offtargets_above_half_target": int((bg > .5 * t).sum()),
            "n_offtargets_above_target": int((bg > t).sum()),
            "worst_offtarget": bg.idxmax(), "worst_offtarget_activity": bg.max(),
            "worst_offtarget_over_target": bg.max() / t,
            "worst_offtarget_over_background_mean": bg.max() / bg.mean(),
        })
        # Independent check: the five aggregates above must reproduce the ORIGINAL metrics
        # table, which this figure does not otherwise read.
        for new_key, old_key in [("target", "target"), ("background_mean", "bg_mean"),
                                 ("simple_gap", "simple_gap"), ("log_gap_eps_0.1", "log_gap"),
                                 ("n_offtargets_above_half_target", "n_above_50pct")]:
            assert np.isclose(rows[-1][new_key], original.loc[cond, old_key], atol=1e-9), (
                f"{arm} {cond}: {new_key} disagrees with the original {old_key}")

    eps_evidence[arm] = recover_epsilon(rows, meta, arm)
    selected[arm] = pd.DataFrame(rows).set_index("condition")

    # Provenance facts, read from the frozen run summary rather than typed in.
    assert summary["target_celltype"] == TARGET, f"{arm}: summary target mismatch"
    assert summary["timepoint"] == "16hpf", f"{arm}: timepoint is {summary['timepoint']!r}"
    assert summary["n_target_tasks"] == 1 and summary["n_background_tasks"] == 24, (
        f"{arm}: head split is not 1 + 24")
    assert summary["n_tasks"] == 304, f"{arm}: oracle head count is {summary['n_tasks']}"
    assert (meta.loc[RANKS, "length"] == 200).all(), f"{arm}: a design is not 200 bp"
    seeds[arm] = [meta.loc[c, "description"].split(": ", 1)[1].split(" (")[0] for c in RANKS]
    # The panel calls the exemplar "rank 1" and a reader will read that as "the best one".
    # It is only true while the file's rank order and the recorded scores agree.
    recorded = [e["recorded_optimizer_score"] for e in eps_evidence[arm]]
    assert recorded[0] == max(recorded), (
        f"{arm}: {EXEMPLAR} is not the best-scoring design ({recorded}); panel a may not "
        f"call it rank 1")
    verification.append({
        "arm": arm, "n_selected_designs": 5, "n_cell_types": 25, "aggregate_match": True,
        "timepoint": summary["timepoint"], "oracle_heads": summary["n_tasks"],
        "epsilon_recovered": EPS, "epsilon_rejected": EPS_REJECT,
        "design_ids": [DID[arm][c] for c in RANKS],
        "initializations": seeds[arm],
        "exemplar": DID[arm][EXEMPLAR],
        "normalization": "activity / target; no pseudocount",
    })

assert list(frames["simple-gap"].index) == list(frames["log-gap"].index), \
    "the two arms do not share a cell-type vocabulary"

# The one quantity on this page the build cannot derive is the T ~= 10.4 that SI-X3's source
# README reports for the old element@chr4-TSS + EBFP model. What the build CAN derive is the
# highest target activity anywhere in this run, which is what the author note prints beside
# it. The assert can fire: if a future freeze does reach 10.4 the note is wrong and must go.
T_CEILING = max(t_ceiling.values())
assert n_conditions["simple-gap"] == n_conditions["log-gap"], (
    f"the two arms hold different condition counts {n_conditions}; the author note quotes "
    f"one number for both")
N_CONDITIONS = n_conditions["simple-gap"]
assert T_CEILING < QUOTED_LEGACY_T, (
    f"target activity now reaches {T_CEILING:.2f}, which no longer contradicts the quoted "
    f"T ~ {QUOTED_LEGACY_T}; the author note on the figure is stale, resolve and remove it")
assert max(selected[a].target.max() for a in ARMS) <= T_CEILING, (
    "a plotted design exceeds the ceiling measured over all conditions")

# The chr4 insertion coordinate is NOT in the frozen inputs. Assert that, so that if the
# tools module is ever frozen here the build fails and says to derive the locus instead of
# quoting the materials audit for it. The caption states the coordinate is absent; this is
# the check behind that sentence.
frozen_src = "\n".join(p.read_text() for p in sorted((ROOT / "source_scripts").glob("*.py")))
assert "cargo_seq=EBFP_SEQ" in frozen_src, "frozen predictor no longer passes the EBFP cargo"
assert "29480218" not in frozen_src, (
    "the insertion coordinate is now present in the frozen inputs: derive it and correct "
    "the caption sentence that calls it absent")

all_metrics = pd.concat(selected.values()).reset_index()
all_metrics.to_csv(ROOT / "data" / "plotted_design_metrics.csv", index=False)
(ROOT / "validation.json").write_text(json.dumps(
    {"designs": verification, "epsilon_evidence": eps_evidence}, indent=2) + "\n")

# Findings are printed, never asserted: if the data move, the figure must change, not break.
n_exceed = {a: int((selected[a].n_offtargets_above_target > 0).sum()) for a in ARMS}
med_half = {a: int(selected[a].n_offtargets_above_half_target.median()) for a in ARMS}
med_simple = {a: selected[a].simple_gap.median() for a in ARMS}
med_log = {a: selected[a]["log_gap_eps_0.1"].median() for a in ARMS}

ratio = {a: frames[a].divide(frames[a].loc[TARGET], axis=1) for a in ARMS}
mean_ratio = pd.concat([ratio[a] for a in ARMS], axis=1).mean(axis=1)
order = [TARGET] + mean_ratio.drop(index=TARGET).sort_values(ascending=False).index.tolist()
assert order[0] == TARGET and len(order) == 25
row_label = ["MHB (target)"] + [c[0].upper() + c[1:] for c in order[1:]]
row_of = {ct: i for i, ct in enumerate(order)}

# How far the worst off-target runs past the one number the score keeps. This is panel a's
# finding, so the title reads it from here rather than carrying a typed-in adjective.
peak_over_mean = max(float(selected[a].worst_offtarget_over_background_mean.max())
                     for a in ARMS)
act_max = max(float(frames[a].max().max()) for a in ARMS)
rat_max = max(float(ratio[a].max().max()) for a in ARMS)

# The three marks panel b rings, each tied to the design that made it.
exceed = [(row_of[r.worst_offtarget], float(r.worst_offtarget_over_target), arm, r.design)
          for arm in ARMS for _, r in selected[arm].iterrows()
          if r.n_offtargets_above_target > 0]
n_offtarget_preds = 2 * 5 * 24
assert sum(selected[a].n_offtargets_above_target.sum() for a in ARMS) == len(exceed), (
    "a design has more than one off-target above its target, so the per-design worst value "
    "no longer enumerates the exceedances; ring them from the full matrix instead")
assert len({d for *_, d in exceed}) == len(exceed), "two rings would carry the same design id"
assert all(i != 0 for i, *_ in exceed), "an exceedance landed on the target row"

#: The rows a reader has a reason to match between the two panels and the detail: the ones
#: where some design crosses its own target. DERIVED from the crossings, so the emphasis can
#: never name a row the data does not single out. Round 3: 25 identical pale guides made
#: matching one background row to panel b laborious, and the rings solved it for panel b only.
CROSS_ROWS = sorted({i for i, *_ in exceed})
assert 0 < len(CROSS_ROWS) < 6, (
    f"{len(CROSS_ROWS)} of 24 off-target rows would be tinted; at that share the tint stops "
    f"picking anything out and becomes a second, meaningless grid")

# Panel a follows one design per arm from its mean background to its largest off-target.
trace = {a: selected[a].loc[EXEMPLAR] for a in ARMS}
for a in ARMS:
    assert trace[a].worst_offtarget in row_of, f"{a}: exemplar's worst off-target has no row"
    assert trace[a].background_mean < trace[a].worst_offtarget_activity, (
        f"{a}: the exemplar's largest off-target does not exceed its own mean background, "
        f"so panel a's arrow would point backwards")

# ---------------------------------------------------------------------------
# Layout.  Absolute inches from the top-left; the height is a sum, never a guess.
# ---------------------------------------------------------------------------

W = width_in("full")                     # 170 mm
GUT_L, GUT_R = 0.05, 0.10                # page margins
LABEL_W = 1.30                           # row-label gutter, shared by panels a and b
PANEL_GAP = 0.30
PANEL_W = (W - GUT_L - LABEL_W - 0.02 - PANEL_GAP - GUT_R) / 2
X_A = GUT_L + LABEL_W + 0.02
X_B = X_A + PANEL_W + PANEL_GAP
# Panel c sits in panel a's column and the author note in panel b's, so the bottom band is
# the same two columns the rows are. Round 3 ran the bottom as one stack, which left the
# lower left of the page empty beside the detail and the lower right empty beside the note.
X_C, C_H = 0.52, 1.42
C_W = X_B - X_C - 0.32
CXLIM, CYLIM = (0.80, 2.80), (0.65, 1.27)
NOTE_X = X_B
NOTE_W = W - NOTE_X - GUT_R

#: Rows 0-24 hold the 25 cell types; 25.0 down is the summary band. One axes, so a hairline
#: drawn from a row to its tick in the band is one line with no seam, and the two panels
#: cannot drift out of row alignment.
YLO, YHI, BAND_TOP = -0.62, 32.1, 25.0
LANE_Y = {"simple-gap": 26.8, "log-gap": 30.3}
BAND_LABEL_Y = 28.55
TICK_H = 0.50
#: Each traced design is named at BOTH ends of its arrow, above the lane at the solid line
#: that marks its mean and below the lane at the dotted line that marks its largest
#: off-target. TAG_DY is the offset of those two label rows from the lane.
TAG_DY = 0.82
ROWSBAND_H = 4.085
ROW_PITCH_MM = ROWSBAND_H / (YHI - YLO) * 25.4
OFFSET = {"simple-gap": -0.22, "log-gap": 0.22}
LANE_GAP_MM = (OFFSET["log-gap"] - OFFSET["simple-gap"]) * ROW_PITCH_MM
# Round 1 put the two lanes 1.1 mm apart and the reviewer read five-dot groups as blobs.
assert LANE_GAP_MM >= 1.35, f"the two lanes are {LANE_GAP_MM:.2f} mm apart; 1.35 is the floor"
assert ROW_PITCH_MM >= 3.1, f"row pitch {ROW_PITCH_MM:.2f} mm is below the 3.1 mm floor"

#: One line of MID type expressed in band units, so the band's height is a CONSEQUENCE of the
#: labels it carries rather than a number tuned until nothing looked wrong. Each assert below
#: owns one clearance: band top, between the lanes, page bottom, and tick to label.
LINE_UNITS = (MID / 72) / (ROWSBAND_H / (YHI - YLO))
assert TAG_DY >= TICK_H + 0.22 + 0.05, (
    f"a lane label at {TAG_DY} would sit on the exemplar's own tick")
assert LANE_Y["simple-gap"] - TAG_DY - LINE_UNITS > BAND_TOP + 0.05, (
    "the simple-gap lane's upper label crosses the rule that separates rows from band")
assert (LANE_Y["simple-gap"] + TAG_DY + LINE_UNITS
        < LANE_Y["log-gap"] - TAG_DY - LINE_UNITS), "the two lanes' labels meet"
assert LANE_Y["log-gap"] + TAG_DY + LINE_UNITS < YHI, (
    "the log-gap lane's lower label runs past the foot of the panel")

LINE, BLOCK_GAP, CHECK_PAD, CHECK_INDENT, LINESPACING = 0.125, 0.060, 0.055, 0.09, 1.40

# The subtitle already says "the top five under each objective", so this says only what the
# subtitle does not: how the two sets were chosen, and that they differ by more than their
# objective. It qualifies panel c's comparison and nothing else, so round 4 moved it from the
# margin column to the line directly under panel c.
# "seeds", not "initializations": panel c already calls L4 "seeded from sox19a", and one
# term for one thing beats a second word chosen to vary the prose.
CAVEAT = ("Not a benchmark:",
          "each set was selected by its own score, from different seeds.")
# The round-2 reviewer was right that the insertion coordinate is author-only: this figure
# never prints it, so a reader-facing note about it argues with a claim the page does not
# make. It moved to the caption. One unverified quantity stays, under the author's standing
# instruction that what cannot be verified is marked ON the figure. Round 3 wrote it as a
# bare assertion that someone else's number is unmeasured; round 4 prints the ceiling this
# build derives beside the number it contradicts, so the note carries evidence.
NOTES = [("AUTHOR CHECK.",
          f"T reaches {T_CEILING:.1f} over all {N_CONDITIONS} conditions, not the "
          f"{QUOTED_LEGACY_T} quoted for this scaffold.")]
CHECK_HEAD = NOTES[-1][0]


def wrap_in(figure, renderer, s, avail_in, size=MID):
    """Greedy word wrap to an inch width, measured with the renderer, not guessed."""
    probe = figure.text(0, 0, "", fontsize=size)
    lines, cur = [], ""
    for word in s.split():
        trial = f"{cur} {word}".strip()
        probe.set_text(trial)
        if cur and probe.get_window_extent(renderer).width / figure.dpi > avail_in:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    probe.remove()
    return lines + ([cur] if cur else [])


# Wrap the caveat block on a throwaway canvas, so the page height below is a SUM that
# already contains the block's real extent rather than a guess that the block then breaks.
_probe_fig = plt.figure(figsize=(W, 2.0))
_probe_r = _probe_fig.canvas.get_renderer()
blocks, note_h = [], 0.0
for _head, _body in NOTES:
    _check = _head == CHECK_HEAD
    _lines = wrap_in(_probe_fig, _probe_r, _body, NOTE_W - (CHECK_INDENT if _check else 0.0))
    blocks.append((_head, _lines, _check))
    note_h += (CHECK_PAD if _check else 0.0) + LINE * (1 + len(_lines)) + BLOCK_GAP
#: The caveat runs under panel c on the page's left measure, stopping short of the note
#: column. Wrapped on the probe, so its height below is the measured one.
CAVEAT_WRAP = NOTE_X - X_C - 0.10
CAVEAT_LINES = wrap_in(_probe_fig, _probe_r, f"{CAVEAT[0]} {CAVEAT[1]}", CAVEAT_WRAP)
CNOTE_H = LINE * len(CAVEAT_LINES) + 0.06
assert len(CAVEAT_LINES) == 1, (
    f"the caveat wrapped to {len(CAVEAT_LINES)} lines over {CAVEAT_WRAP:.2f} in; it sits on "
    f"one line under panel c, so shorten it rather than letting it grow a block")
plt.close(_probe_fig)

DETAIL_H = 0.40
# HEAD runs the full width. Below it the page is two columns, and each runs its own stack
# from the same top. "dhead" is new in round 4: the detail's heading used to share a row
# with panel a's note, with panel b's axis label between it and the rows it names, and the
# reviewer read the detail as a fourth panel. It now sits directly above those rows.
HEAD = [("margin", 0.13), ("eyebrow", 0.14), ("title", 0.22), ("subtitle", 0.30),
        ("gap1", 0.10), ("letter", 0.15), ("lanekey", 0.19), ("ptitle", 0.28),
        ("rows", ROWSBAND_H),
        ("xtick", 0.16), ("xlabel", 0.17), ("pnote", 0.20), ("gap2", 0.16)]
C_STACK = [("letter2", 0.15), ("ptitle2", 0.28), ("cplot", C_H), ("xtick2", 0.16),
           ("xlabel2", 0.17), ("cnote", CNOTE_H)]
D_STACK = [("dhead", 0.16), ("detail", DETAIL_H), ("dtick", 0.17), ("dxlabel", 0.17)]

TOP, _y = {}, 0.0
for _name, _h in HEAD:
    TOP[_name] = _y
    _y += _h
BOTTOM_TOP = _y
for _stack in (C_STACK, D_STACK):
    _y = BOTTOM_TOP
    for _name, _h in _stack:
        TOP[_name] = _y
        _y += _h
C_BOTTOM = BOTTOM_TOP + sum(h for _, h in C_STACK)
D_BOTTOM = BOTTOM_TOP + sum(h for _, h in D_STACK)
# The author note is the last thing in panel b's column. It is centred in what the detail
# leaves above panel c's foot, so the margin above and below it is equal and the column
# ends level with the other one instead of in a slab of white.
NOTE_TOP = D_BOTTOM + max(0.12, (C_BOTTOM - D_BOTTOM - (note_h - BLOCK_GAP)) / 2)
H = max(C_BOTTOM, D_BOTTOM) + 0.14
assert NOTE_TOP + (note_h - BLOCK_GAP) <= C_BOTTOM + 1e-9, (
    f"the author note ends {NOTE_TOP + note_h - BLOCK_GAP:.2f} in down, past panel c's "
    f"foot at {C_BOTTOM:.2f} in")

fig = plt.figure(figsize=(W, H))
in_x = lambda v: v / W
in_y = lambda v: 1 - v / H


def ftext(x_in, y_in, s, size=MID, color=STRUCT["muted"], weight=None, **kw):
    kw.setdefault("va", "top")
    kw.setdefault("ha", "left")
    if weight:
        kw["fontweight"] = weight
    return fig.text(in_x(x_in), in_y(y_in), s, fontsize=size, color=color, **kw)


RENDERER = fig.canvas.get_renderer()


def wrapped(x_in, y_in, s, avail_in, **kw):
    """Place running text wrapped to the width actually available at *x_in*."""
    return ftext(x_in, y_in, "\n".join(wrap_in(fig, RENDERER, s, avail_in,
                                               kw.get("size", MID))),
                 linespacing=1.5, **kw)


# ---- header ---------------------------------------------------------------
ftext(GUT_L, TOP["eyebrow"], "Supplementary Figure 2", size=MID, color=GREY["text"])
ftext(W - GUT_R, TOP["eyebrow"], "Predictions, not measurements",
      size=MID, color=GREY["text"], ha="right")
ftext(GUT_L, TOP["title"], "A mean-background summary hides where a design leaks",
      size=BODY + 1, color=STRUCT["text"], weight="bold")
wrapped(GUT_L, TOP["subtitle"],
        f"Ten designed 200-bp sequences, the top five under each objective, re-predicted "
        f"with Zebrahub Decima at {summaries['log-gap']['timepoint'][:2]} hpf: the "
        f"midbrain–hindbrain boundary (MHB) head and "
        f"{summaries['log-gap']['n_background_tasks']} background heads of "
        f"{summaries['log-gap']['n_tasks']}. Legacy EBFP scaffold; absolute activity "
        f"does not transfer across SI panels.",
        W - GUT_L - GUT_R, color=GREY["text"])

# ---- panels a and b -------------------------------------------------------
Y = np.arange(25)


def row_panel(x_in, values_by_arm, band_by_arm, xmax, xticks, band_label, band_label_x,
              xticklabels=None, labels=False, skip_target_row=False):
    """One 25-row lane plot over a per-design summary band.

    ``skip_target_row`` drops the target row's ten marks, for panel b, where every one of
    them is 1.0 by construction. Ten dots that cannot be anything else encode nothing, and
    drawn on top of each other they also deny the reader the "five per lane" count.
    """
    ax = ax_at(fig, x_in, TOP["rows"], PANEL_W, ROWSBAND_H, frame=True)
    tidy(ax, keep=("bottom",))
    ax.tick_params(axis="y", left=False, labelleft=labels, length=0, pad=3,
                   labelsize=MID, colors=STRUCT["text"])
    ax.set_xlim(0, xmax)
    ax.set_ylim(YHI, YLO)
    ax.set_yticks(Y, row_label if labels else [""] * 25)
    ax.set_xticks(xticks, xticklabels if xticklabels else [str(t) for t in xticks])
    ax.tick_params(axis="x", labelsize=MID, colors=STRUCT["text"])
    ax.set_axisbelow(True)
    # No vertical grid: the only verticals in panel a are the two traced means, and a grid
    # would make them read as more of the same chrome.
    # Row guides at a 10% step from paper. Round 2 drew them at a 3% step, which a reader
    # could not follow across the gutter between the two panels; the bridges below carry the
    # same tone through the gutter, so one row is one unbroken guide across both panels.
    # The two rows where a design crosses its own target are tinted across their full width,
    # in both panels and through the gutter between them, so one row is one continuous band
    # rather than twenty-five identical guides a reader counts along.
    for i in CROSS_ROWS:
        ax.axhspan(i - 0.5, i + 0.5, color=GREY["faint"], lw=0, zorder=0.5)
    for i in range(2, 25):
        ax.axhline(i - 0.5, color=GREY["faint"], lw=0.3, zorder=0.6)
    ax.axhline(0.5, color=STRUCT["edge"], lw=0.5, zorder=0.7)       # target row, no band
    ax.axhline(BAND_TOP, color=STRUCT["edge"], lw=0.5, zorder=0.7)  # rows | summary band
    for arm in ARMS:
        v = values_by_arm[arm].loc[order].values
        rows_drawn = slice(1, None) if skip_target_row else slice(None)
        ex = RANKS.index(EXEMPLAR)
        other = [j for j in range(5) if j != ex]
        ax.scatter(v[rows_drawn][:, other].ravel(),
                   np.repeat(Y[rows_drawn] + OFFSET[arm], len(other)),
                   s=4.0, color=tint(ARM_COLOR[arm], DOT_TINT), linewidths=0, zorder=3)
        ax.scatter(v[rows_drawn, ex], Y[rows_drawn] + OFFSET[arm], s=7.5,
                   color=ARM_COLOR[arm], linewidths=0, zorder=4)
        # Summary band: one tick per design, on the panel's own x scale.
        for cond, bv in band_by_arm[arm].items():
            is_ex = cond == EXEMPLAR
            ax.vlines(bv, LANE_Y[arm] - TICK_H - (0.22 if is_ex else 0),
                      LANE_Y[arm] + TICK_H + (0.22 if is_ex else 0),
                      color=ARM_COLOR[arm] if is_ex else tint(ARM_COLOR[arm], TICK_TINT),
                      lw=1.1 if is_ex else 0.8, zorder=4)
    # The band is named where it is drawn, not in a footnote: the two bands carry different
    # quantities and a reader must not have to leave the panel to find out which. Panel a
    # names its band in the row-label gutter, which is empty beside the band and crossed by
    # nothing; panel b has no gutter and uses the empty left end of its own band.
    if band_label_x is None:
        ax.set_ylabel(band_label, fontsize=MID, color=GREY["text"], linespacing=1.45,
                      rotation=0, ha="right", va="center", labelpad=3)
        ax.yaxis.set_label_coords(-0.02, 1 - (BAND_LABEL_Y - YLO) / (YHI - YLO))
    else:
        STRIKE_CHECK.append(ax.text(
            band_label_x * xmax, BAND_LABEL_Y, band_label, ha="left", va="center",
            fontsize=MID, color=GREY["text"], linespacing=1.45, zorder=6))
    return ax


XMAX_A, XMAX_B = 5.75, 1.22
#: In-panel labels that no vertical rule may run through. Appended as they are placed and
#: checked against the rendered geometry at the end of the build.
STRIKE_CHECK = []
#: Every vertical rule a panel draws, as (x, y_from, y_to) in that panel's data coordinates,
#: appended where it is drawn. A rule is a SEGMENT: panel a's two traced means stop at their
#: own lane in the summary band, so a label in the other lane is not struck by them. Checking
#: x alone made the build refuse a label that nothing crosses.
VERTICALS = {"a": [], "b": [], "c": [], "d": []}

ax_a = row_panel(X_A, frames, {a: selected[a].background_mean for a in ARMS},
                 XMAX_A, list(range(6)), "Ticks: each design's\nmean background", None,
                 labels=True)
ax_b = row_panel(X_B, ratio, {a: selected[a].worst_offtarget_over_target for a in ARMS},
                 XMAX_B, [0, 0.25, 0.5, 0.75, 1.0],
                 "Ticks: each design's\nlargest off-target", 0.004,
                 xticklabels=["0", "0.25", "0.5", "0.75", "1"], skip_target_row=True)

# Panel a: follow ONE design per objective from the single number its score keeps to the
# off-target that number averages away. The hairline is the mean, the dotted leader is the
# largest off-target, and the arrow between them in the band carries the ratio.
#
# Round 3: both lines run the full height of the row stack, and only the dotted one was ever
# named; following either took three trips between the target row, an off-target row and the
# band. Each line is now named where it ENDS, inside the lane, on its own side of it: the
# mean above, the cell type the dotted line descends from below. One trip, not three.
for arm in ARMS:
    t = trace[arm]
    did = DID[arm][EXEMPLAR]
    ax_a.plot([t.background_mean] * 2, [0.5, LANE_Y[arm]], color=ARM_COLOR[arm], lw=0.6,
              solid_capstyle="butt", zorder=2)
    VERTICALS["a"].append((t.background_mean, 0.5, LANE_Y[arm]))
    wr = row_of[t.worst_offtarget]
    # A round DOT pattern at 1.0 pt against a 0.6 pt continuous hairline. Round 3 drew it as
    # a 2.2/1.8 dash at 0.7 pt in an 18% tint, which at 170 mm read as a paler solid line.
    # It also runs 0.6 of a row PAST the lane, so it ends on the label that names it.
    ax_a.plot([t.worst_offtarget_activity] * 2, [wr + OFFSET[arm], LANE_Y[arm] + 0.60],
              color=ARM_COLOR[arm], lw=1.0, ls=(0, (1.0, 1.9)), dash_capstyle="round",
              zorder=2)
    VERTICALS["a"].append((t.worst_offtarget_activity, wr + OFFSET[arm], LANE_Y[arm] + 0.60))
    ax_a.annotate("", xy=(t.worst_offtarget_activity, LANE_Y[arm]),
                  xytext=(t.background_mean, LANE_Y[arm]),
                  arrowprops=dict(arrowstyle="-|>", lw=0.7, color=ARM_COLOR[arm],
                                  shrinkA=0, shrinkB=0, mutation_scale=5), zorder=5)
    # The arrow's tail, named above the lane and placed OFF its own line: a label a line runs
    # through is a label a reader has to decode twice. "S1 mean" says what the solid vertical
    # is, at the vertical, which is what the band's tick caption had to carry before.
    STRIKE_CHECK.append(ax_a.text(
        t.background_mean + 0.012 * XMAX_A, LANE_Y[arm] - TAG_DY, f"{did} mean", ha="left",
        va="bottom", fontsize=MID, color=ARM_COLOR[arm], fontweight="bold", zorder=6))
    # "2.1×" alone leaves the denominator to be inferred. The arrow starts at the mean, so
    # naming the mean at its head costs two characters and removes the inference.
    STRIKE_CHECK.append(ax_a.text(
        t.worst_offtarget_activity + 0.015 * XMAX_A, LANE_Y[arm],
        f"{t.worst_offtarget_over_background_mean:.1f}× mean", ha="left", va="center",
        fontsize=MID, color=ARM_COLOR[arm], fontweight="bold", zorder=6))
    # The arrow's head, named BELOW the lane at the foot of the dotted line. The two labels
    # therefore sit on opposite sides of the lane, which is the second thing that tells the
    # two line types apart. It names a row, so it is set in the row labels' weight.
    #
    # It reads back toward the arrow, unless that would push a long cell-type name off the
    # left of the panel, in which case it goes to the other side. Measured on the render, so
    # a shorter arrow in later data cannot silently shove a name into the row-label gutter.
    lab = ax_a.text(t.worst_offtarget_activity - 0.012 * XMAX_A, LANE_Y[arm] + TAG_DY,
                    t.worst_offtarget, ha="right", va="top", fontsize=MID,
                    color=ARM_COLOR[arm], zorder=6)
    if ax_a.transData.inverted().transform(
            (lab.get_window_extent(RENDERER).x0, 0))[0] < 0.0:
        lab.set_x(t.worst_offtarget_activity + 0.012 * XMAX_A)
        lab.set_ha("left")
    STRIKE_CHECK.append(lab)
    # The exemplar's own target, so the chain mean -> target -> off-target is one design's.
    ax_a.text(t.target + 0.07, OFFSET[arm], did, ha="left", va="center", fontsize=MID,
              color=ARM_COLOR[arm], fontweight="bold", zorder=6)
ax_a.set_xlabel("Predicted activity (model units)", fontsize=MID,
                color=STRUCT["text"], labelpad=2)

# Bridge every row guide through the gutter between panels a and b. Panel b carries no row
# labels, so a reader assigns a profile to a cell type by running their eye left along the
# row; a guide that stops at the frame makes them do that across white space.
# The rows axes runs set_ylim(YHI, YLO), so YLO is at the TOP of the axes and the fraction
# runs with yd, not against it. Written the other way round the bridges come out mirrored
# about the middle row, which is why the assert below checks this against the axes itself.
_row_y = lambda yd: TOP["rows"] + (yd - YLO) / (YHI - YLO) * ROWSBAND_H
# Each panel tints the crossing rows inside its own frame; these two rectangles carry the
# tint through the gaps the panels leave, so the strip runs unbroken from the row's NAME,
# across panel a, across the gutter and across panel b. A tinted row whose label sits off
# the tint is still a row a reader has to count along to find.
for _i in CROSS_ROWS:
    _y0, _y1 = in_y(_row_y(_i + 0.5)), in_y(_row_y(_i - 0.5))
    for _x0, _x1 in [(GUT_L, X_A), (X_A + PANEL_W, X_B)]:
        # Below the axes, not above them: a figure artist with a positive zorder paints over
        # the row labels, which is how this strip hid the two names it exists to connect.
        fig.add_artist(plt.Rectangle(
            (in_x(_x0), _y0), in_x(_x1) - in_x(_x0), _y1 - _y0,
            transform=fig.transFigure, facecolor=GREY["faint"], edgecolor="none",
            zorder=-1))
for _yd, _c, _lw in ([(i - 0.5, GREY["faint"], 0.3) for i in range(2, 25)]
                     + [(0.5, STRUCT["edge"], 0.5), (BAND_TOP, STRUCT["edge"], 0.5)]):
    fig.add_artist(plt.Line2D([in_x(X_A + PANEL_W), in_x(X_B)], [in_y(_row_y(_yd))] * 2,
                              transform=fig.transFigure, color=_c, lw=_lw, zorder=0.6))

for xv, lab, col, dash in [(0.5, "half target", GREY["text"], (0, (2.4, 1.6))),
                           (1.0, "target", STRUCT["text"], (0, (1, 0)))]:
    ax_b.axvline(xv, color=col, lw=0.5, ls=dash, zorder=2)
    VERTICALS["b"].append((xv, YLO, YHI))
    # Left of its own rule, not centred on it. Centred, each rule ran through the middle of
    # the word that names it. The target row holds no marks, so the space is free, and both
    # labels are registered below so a later shift cannot put them back on their rules.
    STRIKE_CHECK.append(ax_b.text(xv - 0.025 * XMAX_B, 0, lab, ha="right", va="center",
                                  fontsize=SMALL, color=col, zorder=6))
ax_b.text(0.012, 0, "all = 1", ha="left", va="center", fontsize=MID,
          color=GREY["text"], zorder=6)
ax_b.set_xlabel("Activity ÷ that design's own target", fontsize=MID,
                color=STRUCT["text"], labelpad=2)

# Three marks out of 240 carry panel b's claim. At 170 mm they are a dot's width past the
# reference line, so each gets a ring and its design's name: the ring adds findability, the
# name is what makes "three designs" a statement the picture supports rather than asserts.
ax_b.scatter([v for _, v, _, _ in exceed], [i + OFFSET[a] for i, _, a, _ in exceed],
             s=19, facecolors="none", edgecolors=STRUCT["text"], linewidths=0.5, zorder=6)
#: A label sits right of its ring unless the next ring in the same row is close enough to be
#: covered by it, in which case it goes left. A rule, so a data shift cannot silently stack
#: two names on one mark.
LABEL_CLEAR = 0.075
for i, v, a, did in exceed:
    crowded = any(j == i and 0 < w - v < LABEL_CLEAR for j, w, _, _ in exceed)
    ax_b.text(v + (-0.030 if crowded else 0.026), i + OFFSET[a], did,
              ha="right" if crowded else "left", va="center", fontsize=MID,
              color=ARM_COLOR[a], fontweight="bold", zorder=7)

# Direct labelling of the two lanes, above the row labels the two panels share.
for arm, dy in [("simple-gap", 0.0), ("log-gap", 0.125)]:
    ftext(GUT_L, TOP["lanekey"] + 0.015 + dy,
          f"{ARM_LABEL[arm]}  {DID[arm][RANKS[0]]}–{DID[arm][RANKS[-1]]}"
          + ("  ε = 0.1" if arm == "log-gap" else ""),
          size=MID, color=ARM_COLOR[arm], weight="bold")

panel_letter(fig, "a", in_x(GUT_L), in_y(TOP["letter"]))
panel_letter(fig, "b", in_x(X_B), in_y(TOP["letter"]))
wrapped(X_A, TOP["ptitle"],
        f"A design's largest off-target reaches {peak_over_mean:.1f}× its own mean "
        f"background",
        PANEL_W, size=MID, color=STRUCT["text"], weight="bold")
# "different" used to carry the claim that these are three distinct designs. The detail
# under the panel now draws them as three named rows, so the picture carries it.
wrapped(X_B, TOP["ptitle"],
        f"{n_exceed['simple-gap']} simple-gap designs put an off-target above "
        f"their own target; "
        + ("no log-gap design does" if n_exceed["log-gap"] == 0
           else f"{n_exceed['log-gap']} log-gap designs do"),
        PANEL_W, size=MID, color=STRUCT["text"], weight="bold")
# The lines no longer need a caption: each is named at its own end inside the lane, so what
# is left to say is the one thing a mark cannot say about itself.
wrapped(X_A, TOP["pnote"], "One dot per design.", PANEL_W, color=STRUCT["text"])

# ---- panel b detail -------------------------------------------------------
# Round 3 read this block as a fourth panel, because its heading sat beside panel a's note
# in a row of running text and panel b's axis label came between. The heading now names its
# parent, sits in its own row, and is checked to hold one line, so the gap under it stays
# the 0.06 in the block leaves and cannot grow back when a number gets a digit longer.
_dhead = wrapped(X_B, TOP["dhead"],
                 f"Panel b detail: {len(exceed)} of {n_offtarget_preds} off-targets above "
                 f"target.", PANEL_W, color=STRUCT["text"])
assert "\n" not in _dhead.get_text(), (
    f"the detail heading wrapped to {_dhead.get_text()!r}; its block holds one line, so "
    f"shorten it or give the block another line")
# Two of the three crossings clear the target by about 1%, which at 170 mm is a fraction of
# a millimetre past the rule in panel b: the claim "three designs" was readable only from the
# text. Here each crossing gets its own row, and the quantity is the EXCESS over the design's
# own target, so the zero of the axis is the thing being crossed and the three separate.
DET_LABEL_W = 0.80
DET_W = PANEL_W - DET_LABEL_W
DET_LO, DET_HI = -0.45, 10.5
exceed_sorted = sorted(exceed, key=lambda e: e[1])
MAG = (XMAX_B / PANEL_W) / ((DET_HI - DET_LO) / 100 / DET_W)

ax_d = ax_at(fig, X_B + DET_LABEL_W, TOP["detail"], DET_W, DETAIL_H, frame=True)
tidy(ax_d, keep=("bottom",))
ax_d.set_xlim(DET_LO, DET_HI)
ax_d.set_ylim(len(exceed_sorted) - 0.5, -0.5)
ax_d.set_yticks([])
ax_d.set_xticks([0, 2, 4, 6, 8, 10])
ax_d.tick_params(axis="x", labelsize=MID, colors=STRUCT["text"])
ax_d.axvline(0.0, color=STRUCT["text"], lw=0.5, zorder=2)
VERTICALS["d"].append((0.0, -0.5, len(exceed) - 0.5))
DET_LABELS = []
for k, (i, v, a, did) in enumerate(exceed_sorted):
    pct = (v - 1.0) * 100
    ax_d.scatter([pct], [k], s=19, facecolors="none", edgecolors=STRUCT["text"],
                 linewidths=0.5, zorder=5)
    STRIKE_CHECK.append(ax_d.text(pct + 0.30, k, did, ha="left", va="center", fontsize=MID,
                                  color=ARM_COLOR[a], fontweight="bold", zorder=6))
    STRIKE_CHECK.append(ax_d.text(pct + 1.30, k, f"{v:.3f}×", ha="left", va="center",
                                  fontsize=MID, color=STRUCT["text"], zorder=6))
    # The cell type sits in the gutter, so panel b's unlabelled rows are named here for the
    # two rows a reader has a reason to look up.
    DET_LABELS.append(ax_d.text(DET_LO - 0.25, k, row_label[i], ha="right", va="center",
                                fontsize=MID, color=GREY["text"], clip_on=False, zorder=6))
ax_d.set_xlabel("Excess over own target (%)", fontsize=MID,
                color=STRUCT["text"], labelpad=2)

# ---- panel c --------------------------------------------------------------

def crowded_ids(arm, thresh_in=0.045):
    """Design ids whose mark sits within a marker width of another mark, in inches.

    A reader cannot count five designs where three marks are drawn, so the panel says which
    ids are hidden. Measured on the rendered geometry, not asserted: if the scores move the
    note must change with them, and if nothing overlaps there is nothing to say.
    """
    m = selected[arm]
    pts = [((m.loc[c, "simple_gap"] - CXLIM[0]) / (CXLIM[1] - CXLIM[0]) * C_W,
            (m.loc[c, "log_gap_eps_0.1"] - CYLIM[0]) / (CYLIM[1] - CYLIM[0]) * C_H,
            DID[arm][c]) for c in RANKS]
    return sorted(d for x1, y1, d in pts
                  if any(np.hypot(x1 - x2, y1 - y2) < thresh_in
                         for x2, y2, e in pts if e != d))


def id_span(ids):
    """Render a set of design ids compactly: a consecutive run becomes "L1-L4"."""
    nums = sorted(int(d[1:]) for d in ids)
    tag = ids[0][0]
    if nums == list(range(nums[0], nums[-1] + 1)) and len(nums) > 2:
        return f"{tag}{nums[0]}–{tag}{nums[-1]}"
    return ", ".join(f"{tag}{n}" for n in nums[:-1]) + f" and {tag}{nums[-1]}"


hidden = {a: crowded_ids(a) for a in ARMS}

cx = ax_at(fig, X_C, TOP["cplot"], C_W, C_H, frame=True)
tidy(cx)
cx.tick_params(labelsize=MID, colors=STRUCT["text"])
for arm in ARMS:
    m = selected[arm]
    endo = [c for c in RANKS if "endogenous" in metas[arm].loc[c, "description"]]
    plain = [c for c in RANKS if c not in endo and c != EXEMPLAR]
    cx.scatter(m.loc[plain, "simple_gap"], m.loc[plain, "log_gap_eps_0.1"],
               s=10, color=tint(ARM_COLOR[arm], DOT_TINT), linewidths=0.4,
               edgecolors="white", zorder=4)
    # The design panel a traces keeps the same emphasis here, so the reader can carry it
    # into the score reversal instead of meeting ten anonymous points.
    cx.scatter(m.loc[[EXEMPLAR], "simple_gap"], m.loc[[EXEMPLAR], "log_gap_eps_0.1"],
               s=16, color=ARM_COLOR[arm], linewidths=0.4, edgecolors="white", zorder=6)
    cx.annotate(DID[arm][EXEMPLAR],
                (m.loc[EXEMPLAR, "simple_gap"], m.loc[EXEMPLAR, "log_gap_eps_0.1"]),
                textcoords="offset points", xytext=(5, 3), fontsize=MID,
                color=ARM_COLOR[arm], fontweight="bold", ha="left", va="bottom", zorder=8)
    for c in endo:
        # An OPEN diamond, not a ring: a ring already means "above target" in panel b, and
        # one mark may not carry two meanings across a figure a reader reads front to back.
        x0, y0 = m.loc[c, "simple_gap"], m.loc[c, "log_gap_eps_0.1"]
        cx.scatter([x0], [y0], s=26, marker="D", facecolors="white",
                   edgecolors=ARM_COLOR[arm], linewidths=0.9, zorder=7)
        # ONE leader into this cluster, not two. The seeded design and the designs a reader
        # cannot count are the same marks, so two annotations would point a reader at the
        # same place twice and collide while doing it. Sent down-left: L1's own label sits
        # up-right of this point.
        crowd = (f"{id_span(hidden[arm])} overlap here.\n"
                 if DID[arm][c] in hidden[arm] else "")
        cx.annotate(f"{crowd}{DID[arm][c]} (diamond): seeded from sox19a", (x0, y0),
                    textcoords="offset points", xytext=(-26, -26), fontsize=MID,
                    color=STRUCT["text"], linespacing=1.4, ha="left", va="top",
                    arrowprops=dict(arrowstyle="-", lw=0.5, color=STRUCT["arrow"],
                                    shrinkA=1, shrinkB=3), zorder=8)
cx.set_xlim(*CXLIM)
cx.set_ylim(*CYLIM)
cx.set_xticks([1.0, 1.5, 2.0, 2.5])
cx.set_yticks([0.7, 0.9, 1.1])
cx.set_xlabel("Simple gap,  T − mean B", fontsize=MID, color=STRUCT["text"], labelpad=2)
cx.set_ylabel("Log gap,  ε = 0.1", fontsize=MID, color=STRUCT["text"], labelpad=2)
for arm, dx, dy, ha in [("log-gap", -0.09, 0.055, "right"),
                        ("simple-gap", -0.05, -0.05, "right")]:
    m = selected[arm]
    cx.text(m.simple_gap.median() + dx, m["log_gap_eps_0.1"].median() + dy,
            ARM_LABEL[arm], fontsize=MID, color=ARM_COLOR[arm], fontweight="bold",
            ha=ha, va="bottom" if dy > 0 else "top")


panel_letter(fig, "c", in_x(GUT_L), in_y(TOP["letter2"]))
wrapped(X_C, TOP["ptitle2"],
        "Simple-gap designs win on simple gap, log-gap designs on log gap",
        NOTE_X - X_C - 0.30, size=MID, color=STRUCT["text"], weight="bold")

# ---- caveat under panel c, author note beside it --------------------------
# The qualification sits where the comparison is, on the line under panel c's own axis.
ftext(X_C, TOP["cnote"], "\n".join(CAVEAT_LINES), size=MID, color=STRUCT["text"],
      linespacing=LINESPACING)

note_top = NOTE_TOP
assert note_top + note_h < H, (
    f"caveat block overruns the page: needs {note_h:.2f} in from {note_top:.2f} in "
    f"of {H:.2f} in")

y = note_top
for head, lines, check in blocks:
    x0 = NOTE_X + (CHECK_INDENT if check else 0.0)
    if check:
        y += CHECK_PAD
        check_top = y
    ftext(x0, y, head, size=MID,
          color=WONG["vermillion"] if check else STRUCT["text"], weight="bold")
    ftext(x0, y + LINE, "\n".join(lines), size=MID, color=STRUCT["text"],
          linespacing=LINESPACING)
    y += LINE * (1 + len(lines)) + BLOCK_GAP
fig.add_artist(plt.Line2D(
    [in_x(NOTE_X)] * 2, [in_y(check_top - 0.015), in_y(y - BLOCK_GAP + 0.01)],
    transform=fig.transFigure, color=WONG["vermillion"], lw=0.9, zorder=6))

# ---------------------------------------------------------------------------
# Layout invariants, checked against the rendered text.
# ---------------------------------------------------------------------------
fig.canvas.draw()
r = fig.canvas.get_renderer()
widest = max((t.get_window_extent(r).width / fig.dpi) for t in ax_a.get_yticklabels())
assert widest <= LABEL_W, f"row labels need {widest:.2f} in, gutter is {LABEL_W:.2f} in"
band_name_x0 = ax_a.yaxis.label.get_window_extent(r).x0 / fig.dpi
assert band_name_x0 >= GUT_L, (
    f"panel a's band name starts {band_name_x0:.2f} in from the page edge, inside the "
    f"{GUT_L:.2f} in margin")
assert act_max < XMAX_A and rat_max < XMAX_B, "a plotted value falls outside its axis limits"
for a in ARMS:
    assert 0 < selected[a].background_mean.min() and selected[a].background_mean.max() < XMAX_A
    assert selected[a].worst_offtarget_over_target.max() < XMAX_B, "a band tick leaves panel b"
sizes = [t.get_fontsize() for t in fig.findobj(matplotlib.text.Text) if t.get_text().strip()]
assert min(sizes) >= 6, f"type below the 6 pt floor: {min(sizes)} pt"
# The crossing-row strip is painted on the FIGURE so it can cross the gutters, and a figure
# artist above the axes paints out the very row labels it exists to connect. The failure is
# invisible in the code and obvious only in the render, so it is checked here instead.
assert all(a.get_zorder() < ax_a.get_zorder()
           for a in fig.artists if isinstance(a, plt.Rectangle)), (
    "a figure-level band sits above the axes and will paint over panel a's row labels")

# Panels a and b now carry labels at hand-chosen data coordinates: band names, ring ids,
# reference-rule names and the two band annotations. Each was placed in a gap that the
# CURRENT numbers leave open, so the page checks that the gaps are still there.
XSPAN = {"a": XMAX_A, "b": XMAX_B, "c": CXLIM[1] - CXLIM[0], "d": DET_HI - DET_LO}
assert len(VERTICALS["a"]) == 4 and len(VERTICALS["b"]) == 2 and len(VERTICALS["d"]) == 1, (
    f"a panel stopped registering its rules: {[len(v) for v in VERTICALS.values()]}")
# The gutter bridges are placed from a hand-written mapping of data y to inches. Check it
# against the axes that owns the rows: a bridge that misses its guide by more than a quarter
# of a row reads as a second, wrong set of guides.
for _yd in (0.5, 12.5, BAND_TOP):
    _want = fig.get_size_inches()[1] - ax_a.transData.transform((0, _yd))[1] / fig.dpi
    assert abs(_row_y(_yd) - _want) < 0.25 * ROW_PITCH_MM / 25.4, (
        f"gutter bridge for row y={_yd} lands at {_row_y(_yd):.3f} in; the panel puts it "
        f"at {_want:.3f} in")

widest_det = max(t.get_window_extent(r).width / fig.dpi for t in DET_LABELS)
assert widest_det + 0.04 <= DET_LABEL_W, (
    f"the detail's cell-type labels need {widest_det + 0.04:.2f} in, gutter is "
    f"{DET_LABEL_W:.2f} in")
for t in DET_LABELS:
    assert t.get_window_extent(r).x0 / fig.dpi >= X_B, (
        "a detail row label bleeds left of panel b's column")
for ax, name in [(ax_a, "a"), (ax_b, "b"), (cx, "c"), (ax_d, "d")]:
    xmax, verticals = XSPAN[name], VERTICALS[name]
    placed = [t for t in ax.texts if t.get_text().strip()]
    boxes = [(t, t.get_window_extent(r).expanded(1.02, 1.08)) for t in placed]
    for i, (t1, b1) in enumerate(boxes):
        for t2, b2 in boxes[i + 1:]:
            assert not b1.overlaps(b2), (
                f"panel {name}: {t1.get_text().splitlines()[0][:34]!r} collides with "
                f"{t2.get_text().splitlines()[0][:34]!r}")
    # A registered label must also not be struck through by one of that panel's verticals.
    # Panel a's band name sits in the gutter and is checked separately.
    for t in placed:
        if t not in STRIKE_CHECK:
            continue
        bb = t.get_window_extent(r)
        (bx0, by0), (bx1, by1) = ax.transData.inverted().transform(
            [(bb.x0, bb.y0), (bb.x1, bb.y1)])
        ylo, yhi = sorted((by0, by1))
        for xv, yv0, yv1 in verticals:
            if not bx0 - 0.01 * xmax <= xv <= bx1 + 0.01 * xmax:
                continue
            assert min(yv0, yv1) > yhi or max(yv0, yv1) < ylo, (
                f"panel {name}: {t.get_text().splitlines()[0]!r} spans x {bx0:.2f}-"
                f"{bx1:.2f}, y {ylo:.2f}-{yhi:.2f}, and the rule at x {xv:.2f} "
                f"(y {yv0:.2f}-{yv1:.2f}) runs through it")

# Round 1 scored 64 with ~400 visible words and a reviewer who could not find the result in
# them. The budget is a real gate: it fails the build, and the fix is to cut a sentence.
tick_ids = {id(lbl) for ax in fig.axes for axis in (ax.xaxis, ax.yaxis)
            for tick in (*axis.get_major_ticks(), *axis.get_minor_ticks())
            for lbl in (tick.label1, tick.label2)}
assert len(tick_ids) >= 2 * (25 + 6 + 5), "the tick-label exclusion stopped matching ticks"
visible = [t for t in fig.findobj(matplotlib.text.Text)
           if t.get_text().strip() and id(t) not in tick_ids]
n_words = sum(len(t.get_text().split()) for t in visible)
assert n_words <= WORD_BUDGET, (
    f"{n_words} visible words, budget {WORD_BUDGET}; cut a sentence that earns less")

# Nothing may run off the page. A hand-broken line that fits today silently overruns the
# moment a number in it gets one digit longer, so the page checks its own edges.
page = fig.dpi * np.array([W, H])
for t in fig.texts:
    bb = t.get_window_extent(r)
    assert -1 <= bb.x0 and bb.x1 <= page[0] + 1 and -1 <= bb.y0 and bb.y1 <= page[1] + 1, (
        f"text runs off the page: {t.get_text().splitlines()[0][:60]!r} "
        f"spans x {bb.x0 / fig.dpi:.2f}–{bb.x1 / fig.dpi:.2f} in of {W:.2f} in")

paths = save_all(fig, OUT)
plt.close(fig)

print(f"figure {W * 25.4:.0f} x {H * 25.4:.1f} mm -> {paths['png']}")
print(f"  row pitch {ROW_PITCH_MM:.2f} mm, lane gap {LANE_GAP_MM:.2f} mm, "
      f"{n_words} visible words of {WORD_BUDGET}")
for arm in ARMS:
    t = trace[arm]
    print(f"  {ARM_LABEL[arm]:<11} median simple gap {med_simple[arm]:.2f} | "
          f"median log gap (eps 0.1) {med_log[arm]:.2f} | "
          f"median off-targets > half target {med_half[arm]}/24 | "
          f"designs with an off-target > target {n_exceed[arm]}/5 | "
          f"seeds {', '.join(seeds[arm])}")
    print(f"              traced {DID[arm][EXEMPLAR]}: mean B {t.background_mean:.3f}, "
          f"T {t.target:.3f}, largest off-target {t.worst_offtarget_activity:.3f} "
          f"({t.worst_offtarget}) = {t.worst_offtarget_over_background_mean:.2f}x its mean")
print("  rings " + ", ".join(f"{d} {row_label[i]} {v:.3f}" for i, v, _, d in exceed))
print(f"  detail: excess over own target {', '.join(f'{(v - 1) * 100:.1f}%' for _, v, _, _ in exceed_sorted)}"
      f" at {MAG:.0f}x panel b's x scale")
print(f"  panel c overlapping marks: simple-gap {hidden['simple-gap'] or 'none'}, "
      f"log-gap {hidden['log-gap'] or 'none'}")
print(f"  epsilon {EPS} verified against recorded optimizer scores; "
      f"{EPS_REJECT} rejected. 250 predictions validated.")
print(f"  author check: T ceiling {T_CEILING:.2f} over {N_CONDITIONS} conditions per arm "
      f"(derived) against the quoted legacy T ~ {QUOTED_LEGACY_T} (SI-X3 source README, "
      f"not derivable here)")
print(f"  rows tinted across both panels: {[row_label[i] for i in CROSS_ROWS]}")
