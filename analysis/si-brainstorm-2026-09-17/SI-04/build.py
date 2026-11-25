"""SI-4: marker-anchored discovery at the midbrain-hindbrain boundary (MHB).

The one sentence the figure must make a reader believe
------------------------------------------------------
Marker-anchored search recovers the hand-curated fragment COORDINATES at pax2a, and
recovering the coordinates does not put the window above its background.

Everything numeric is re-derived from the frozen inputs under ``data/`` on every build and
asserted. No GPU and no sibling checkout are needed.

Run::

    /home/yang-joon.kim/.conda/envs/litemind_env/bin/python build.py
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
from matplotlib import patheffects as pe
from matplotlib.patches import Rectangle

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[2] / "manuscript-figs" / "harness"),
)
from agstyle import (  # noqa: E402
    apply, ax_at, tint, width_in, save_all, panel_letter,
    WONG, GREY, STRUCT, SMALL, tidy,
)

HERE = Path(__file__).resolve().parent
#: Where the renders land. Unset, they stay in this tree under ``_render/``, mirroring the
#: manuscript layout; the installer sets AGCRE_MS_ROOT to a manuscript checkout. Nothing
#: writes into the manuscript repo by default.
import os  # noqa: E402
_MS_ROOT = Path(os.environ.get("AGCRE_MS_ROOT",
                               Path(__file__).resolve().parents[1] / "_render"))
OUT = _MS_ROOT / "supp_figures/Fig1_agent-architecture/FigS_discovery/SI-04"

FONT = apply()

# ONE accent across all three panels, and it names ONE thing: the pax2a material the
# marker-anchored search returned -- the four regions (a), the window it ranked first
# inside each matched one (b), and those same two windows where they are scored (c).
# Round 6 took the word "recovered" off the page entirely. The review read "2 of 2 curated
# fragments recovered" under panel a as a claim of COORDINATE recovery, which panel b
# immediately contradicts: neither window carries the curated fragment's boundaries. Every
# string on the page now says "overlap", which is what was measured, and panel c names its
# two blue rows by where they came from ("from b") instead of by a verb.  The SIGN of a log-gap
# is already carried by which side of the zero rule a mark sits on, so spending the accent
# on the sign would spend it on information the position already gives.
# Quiet data marks are tints of the palette's black, never a GREY entry -- GREY is chrome
# and may move under the data.
ACC = WONG["blue"]
QUIET = tint(WONG["black"], 0.74)
QUIET_D = tint(WONG["black"], 0.42)
INK = STRUCT["text"]
MUTED = STRUCT["muted"]
# Round 7 follows the author's ruling of 2026-11-08: 8 pt for the panel letters, 6 pt for
# every other string, and no other size. Rounds 5 and 6 had taken the explanatory strings up
# to 8 pt so they could be read at 170 mm; those strings are now in the legend, so the type
# that stays on the page is data labels, which the ruling sets at 6 pt. SUB is a tint of the
# palette's black, like the quiet data tints above, and it keeps a column header subordinate
# to its cells by tone instead of by size. It prints about 25 levels darker than
# STRUCT["muted"].
SUB = tint(WONG["black"], 0.34)
HALO = [pe.withStroke(linewidth=1.5, foreground="white")]

MHB_KEY = "midbrain_hindbrain_boundary"

# ===========================================================================
# 1. Load and verify.  Every assertion below can fail on a change to the data.
# ===========================================================================

Z = HERE / "data" / "zebrahub"
jac = json.loads((HERE / "data" / "jaccard_report.json").read_text())
raw = json.loads((HERE / "data" / "pax2a_raw_peaks_response.json").read_text())
rep = json.loads((HERE / "data" / "pax2a_validation_report.json").read_text())
summ = json.loads((Z / "summary_daniocell.json").read_text())

cand = pd.read_csv(Z / "decima_candidates_daniocell.csv")
tasks = pd.read_csv(Z / "decima_tasks_daniocell.csv")
pred = np.load(Z / "decima_predictions_daniocell.npy")

# --- The checkpoint is Zebrahub, whatever the file names say. --------------
# These files are named *_daniocell and their contents are Zebrahub: 304 heads keyed on
# zebrafish_anatomy_ontology_class_fine, 10 timepoints ending at 10 dpf.  DanioCell is a
# different atlas whose 10 stage bins end at 120 hpf = 5 dpf.  Citing these by file name
# names the wrong checkpoint, so the panel names Zebrahub and this assert pins the reason.
assert "daniocell" in (Z / "decima_candidates_daniocell.csv").name
assert "zebrafish_anatomy_ontology_class_fine" in tasks.columns
assert len(tasks) == 304, len(tasks)
TPS = ["10hpf", "12hpf", "14hpf", "16hpf", "19hpf", "24hpf", "2dpf", "3dpf", "5dpf", "10dpf"]
assert sorted(tasks.timepoint.unique()) == sorted(TPS)
assert len(TPS) == 10 and TPS[-1] == "10dpf"   # 10 timepoints, ending 10 dpf: Zebrahub
assert tasks.zebrafish_anatomy_ontology_class_fine.nunique() == 154

# --- Heads at 16 hpf -------------------------------------------------------
is_16 = tasks.timepoint.eq(summ["timepoint"])
is_mhb = tasks.zebrafish_anatomy_ontology_class_fine.eq(summ["celltype"])
tgt, bkg = is_16 & is_mhb, is_16 & ~is_mhb
assert pred.shape == (14, 304) == (summ["n_candidates"], len(tasks))
assert int(tgt.sum()) == summ["n_target_tasks"] == 1
assert int(bkg.sum()) == summ["n_background_tasks"] == 24

# Seven of the 24 non-MHB heads at 16 hpf are neural.  Whether that makes the background
# harder or easier to beat is a MEASUREMENT, not an intuition, and the measurement goes the
# other way: the neural heads predict LOWER than the other 17 for most candidates, so
# including them lowers B and RAISES the log-gap.  The figure prints what was measured.
NEURAL = {"brain", "floor plate", "neural crest", "neural tube", "optic vesicle",
          "spinal cord neural tube", "telencephalon"}
bkg_names = set(tasks.loc[bkg, "zebrafish_anatomy_ontology_class_fine"])
assert NEURAL < bkg_names and len(NEURAL) == 7
is_neu = tasks.zebrafish_anatomy_ontology_class_fine.isin(NEURAL)
neu, non = bkg & is_neu, bkg & ~is_neu
assert int(neu.sum()) + int(non.sum()) == int(bkg.sum()) == 24
assert (int(neu.sum()), int(non.sum())) == (7, 17)
B_NEU, B_NON = pred[:, neu].mean(1), pred[:, non].mean(1)

# --- Predictions reconstruct from the raw array ----------------------------
order = (Z / "decima_predictions_daniocell.candidate_order.txt").read_text().splitlines()
assert cand.candidate_id.tolist() == order
np.testing.assert_allclose(pred[:, tgt].mean(1), cand.decima_target_mean, rtol=1e-6)
np.testing.assert_allclose(pred[:, bkg].mean(1), cand.decima_background_mean, rtol=1e-6)
assert (cand.decima_target_mean > 0).all() and (cand.decima_background_mean > 0).all()
assert set(cand.seq_len) <= {498, 500}

# --- The log-gap, and its epsilon ------------------------------------------
# Upstream (03_validate_candidates_daniodecima.py:167,194) is a NATURAL log with
# epsilon = 0.01.  It is 0 in SI-X3 and 0.1 in SI-01/02/03/05/X1/X2, so the statistic is
# not comparable across SI items and the panel prints its epsilon.
EPS = 0.01
gap = np.log(cand.decima_target_mean + EPS) - np.log(cand.decima_background_mean + EPS)
np.testing.assert_allclose(gap, cand.decima_log_gap, atol=1e-12)
GAP_ERR = float(np.max(np.abs(gap - cand.decima_log_gap)))   # record it BEFORE the re-sort
N_POS = int((cand.decima_log_gap > 0).sum())
# Sensitivity of the headline count to the background's composition. Derived, never
# asserted to a value: if the data move, the sentence on the page moves with them.
N_NEU_LOWER = int((B_NEU < B_NON).sum())
GAP_NON = np.log(cand.decima_target_mean + EPS) - np.log(B_NON + EPS)
N_POS_NON = int((GAP_NON > 0).sum())
assert N_POS == summ["decima_log_gap"]["n_positive"] == 4
assert abs(summ["decima_target_mean"]["max"] - cand.decima_target_mean.max()) < 1e-9
# A raw log axis would have shown eps = 0, which is a different number for the same
# molecule: the weakest candidate reads -0.142 here and -0.223 at eps = 0.
_gap0 = float(np.log(cand.decima_target_mean / cand.decima_background_mean).min())
assert abs(_gap0 - float(gap.min())) > 0.05

# Two independent views of one quantity: the stored rank column against a rank recomputed
# from the stored log-gap.  Disagreement between two derivations of one fact is the
# cheapest bug detector there is.
RANK = cand.decima_log_gap.rank(ascending=False, method="min").astype(int)
assert (RANK == cand.rank_decima_log_gap).all()
assert sorted(RANK) == list(range(1, 15))

# --- The pax2a search funnel reconciles ------------------------------------
fs = raw["filter_summary"]
N_TOTAL, N_RET = raw["n_total"], raw["n_returned"]
DROP_SIDE, DROP_TYPE = fs["n_dropped_side"], fs["n_dropped_peak_type"]
DROP_DIST, DROP_Z = fs["n_dropped_distance"], fs["n_dropped_min_z"]
assert N_TOTAL - DROP_SIDE - DROP_TYPE - DROP_DIST - DROP_Z == N_RET == 4
assert (N_TOTAL, DROP_SIDE, DROP_TYPE) == (33, 28, 1)
assert DROP_DIST == 0 and DROP_Z == 0      # two filters fired zero times; the panel says so
assert len(raw["peaks"]) == N_RET == len(rep["candidates"])
assert rep["de_genes"] == ["pax2a"] and rep["celltype"] == summ["celltype"]

# The search's own settings. The panel prints "within 50 kb of the pax2a TSS" and the
# caption prints the z >= 2.0 threshold, the 31 cell types the peak z maximises over, and
# the cache's name; all four were read from this free-text note and nothing checked them,
# so a change to the frozen input would have left four wrong numbers on a figure that
# re-derives everything else. Each is pinned here.
NOTES = raw["notes"]
for _s in ("max_distance_bp=50000", "min_z=2.0", "31-celltype", "Zebrahub-Multiome",
           "peak_type_keep=['intergenic', 'promoter']"):
    assert _s in NOTES, (_s, NOTES)
KB_WINDOW = 50

# --- Two of the four returned regions carry a curated counterpart ----------
regions = []
for pk, c in zip(raw["peaks"], rep["candidates"]):
    m = c["peak_metadata"]
    # peak_id encodes chrom-start-end; it must agree with the fields beside it and with
    # the sequence that was actually chopped into windows.
    _ch, _s, _e = pk["peak_id"].split("-")
    assert (_ch, int(_s), int(_e)) == (pk["chrom"], pk["start"], pk["end"])
    assert c["coords"] == f"chr{_ch}:{_s}-{_e}"
    assert int(pk["end"]) - int(pk["start"]) == len(c["full_length_sequence"])
    wins = c["chopped_500bp_windows"]
    top = max(wins, key=lambda w: w["celltype_weighted_count"])
    assert top is wins[0]                     # the stored list is already rank-ordered
    # The cache stores only the three best-ranked cell types per peak.  When MHB is not
    # among them its z is UNREAD, and all the frozen inputs give is the bound top3_z.
    ranked = [(pk[f"top{i}_celltype"], float(pk[f"top{i}_z"])) for i in (1, 2, 3)]
    mhb_z = next((z for ct, z in ranked if ct == MHB_KEY), None)
    regions.append(dict(
        peak_id=pk["peak_id"], start=int(pk["start"]), end=int(pk["end"]),
        length=int(pk["end"]) - int(pk["start"]), ptype=m["peak_type"],
        dist=float(m["distance_to_tss"]), top1_cell=m["top1_celltype"],
        top1_z=float(pk["top1_z"]), max_z=float(m["max_z"]),
        mhb_z=mhb_z, mhb_z_bound=float(pk["top3_z"]),
        match=m["matches_hand_curated"] or "None",
        win_start=int(pk["start"]) + int(top["start"]),
        win_end=int(pk["start"]) + int(top["end"]),
        weighted=int(top["celltype_weighted_count"]),
    ))
matched = [r for r in regions if r["match"] != "None"]
unmatched = [r for r in regions if r["match"] == "None"]
assert len(matched) == 2 and len(unmatched) == 2        # precision 2/4
assert {r["top1_cell"] for r in unmatched} == {"neural_posterior", "neural_crest"}
assert all(r["max_z"] >= 2.0 for r in regions)          # the filter is a max-over-celltype z

# --- The inclusion rule for panel c, recovered from the frozen inputs ------
# Panel c scores 2 of the 4 returned regions, and round 1 called the rule unresolved.  It
# is readable: the 2 scored regions are exactly the 2 whose TOP-RANKED cell type is MHB,
# and MHB is outside the top 3 for both excluded regions.  Panel a's filter ranks a peak by
# the MAXIMUM z over 31 cell types, which is why it returns all four.
assert all((r["top1_cell"] == MHB_KEY) == (r["match"] != "None") for r in regions)
assert all(r["mhb_z"] is not None for r in matched)
assert all(r["mhb_z"] is None for r in unmatched)       # unread, so only a bound exists
MHB_IN = [r["mhb_z"] for r in matched]
MHB_OUT = [r["mhb_z_bound"] for r in unmatched]
# The separation is the finding, so it is asserted as an invariant: every excluded region's
# MHB z is bounded BELOW every included region's MHB z.  If the data move, the build breaks.
assert max(MHB_OUT) < min(MHB_IN), (MHB_OUT, MHB_IN)

# --- Panel b: the geometry that produces each Jaccard ----------------------
assert len(jac) == 2 and {r["match"] for r in matched} == set(jac)   # recall 2/2
lanes = []
for key, row in jac.items():
    reg = next(r for r in matched if r["match"] == key)

    def _iv(s):
        return [int(v) for v in s.split(":")[1].split("-")]

    cur_s, cur_e = _iv(row["hand_curated"])
    win_s, win_e = _iv(row["top1_window"])
    assert (win_s, win_e) == (reg["win_start"], reg["win_end"])
    assert cur_e - cur_s == win_e - win_s == 500     # Jaccard is a pure function of offset
    ov = max(0, min(cur_e, win_e) - max(cur_s, win_s))
    j_calc = ov / (500 + 500 - ov)
    assert abs(j_calc - row["jaccard"]) < 6e-4
    assert row["top1_mhb_weighted"] == reg["weighted"]
    lanes.append(dict(key=key, reg=reg, cur=(cur_s, cur_e), win=(win_s, win_e),
                      jac=j_calc, offset=win_s - cur_s, overlap=ov,
                      chrom=row["hand_curated"].split(":")[0]))
lanes.sort(key=lambda L: -L["reg"]["dist"])              # distal first, then proximal
assert [L["offset"] for L in lanes] == [-53, -20]
assert {L["chrom"] for L in lanes} == {"13"}             # one chromosome, named once

# --- Panels b and c share two sequences ------------------------------------
# enh_008 and enh_009 ARE the two top-ranked windows of panel b, by coordinate.
for L in lanes:
    hit = cand[(cand.chrom.astype(str) == L["chrom"])
               & (cand.start == L["win"][0]) & (cand.end == L["win"][1])]
    assert len(hit) == 1, (L["key"], len(hit))
    L["cand_id"] = hit.candidate_id.iloc[0]
    L["cand_gap"] = float(hit.decima_log_gap.iloc[0])
    L["cand_rank"] = int(hit.rank_decima_log_gap.iloc[0])
    # The z the prediction run carried for this candidate is the peak's top1 z, and that
    # top1 is MHB.  Two tables, one quantity.
    np.testing.assert_allclose(float(hit.v3_z_score.iloc[0]), L["reg"]["top1_z"], rtol=2e-4)
assert [L["cand_id"] for L in lanes] == ["mhb_16hpf_enh_008", "mhb_16hpf_enh_009"]
B_IDS = {L["cand_id"] for L in lanes}
assert {L["cand_rank"] for L in lanes} == {13, 3}

# "Has a curated counterpart" cannot be the inclusion rule for the cohort: 12 of the 14
# designs come from anchor genes for which no curated fragment exists at all.
OTHER_GENES = sorted(set(cand.loc[~cand.candidate_id.isin(B_IDS), "anchor_gene"]))
assert "pax2a" not in OTHER_GENES and len(OTHER_GENES) == 6
assert int((~cand.candidate_id.isin(B_IDS)).sum()) == 12

# ...but that only rules out a REQUIREMENT.  It does not rule out a preference, and at
# pax2a the two candidate rules pick the same two regions, so the frozen inputs cannot
# separate them there.  The reason is this column: the candidate table carries a
# v3_top1_celltype field and it is empty for every row, so the cohort's own selection is
# unrecorded.  If anyone ever fills it, this assert fails and the figure's uncertainty note
# is wrong and must be rewritten -- which is exactly when it should break.
assert "v3_top1_celltype" in cand.columns
assert cand.v3_top1_celltype.isna().all()
# Derived, never asserted to a value: the cohort contains a design below the z >= 2.0
# threshold the pax2a search used, so the cohort was not built by panel a's filter either.
Z_MIN_COHORT = float(cand.v3_z_score.min())
N_SUB2 = int((cand.v3_z_score < 2.0).sum())

# --- The scaffold is INFERRED, not recorded --------------------------------
# summary insertion_site is null, which resolves to the frozen wrapper's default TSS
# ("4", 29480218) with EBFP cargo.  Nothing in the frozen inputs writes "chr4" down, so the
# figure flags it for the author rather than asserting it as provenance.
assert summ["insertion_site"] is None
assert len(cand.anchor_gene.unique()) == 7

# The re-sort invalidates index alignment with gap, so nothing may compare them after it.
cand = cand.sort_values("decima_log_gap", ascending=True).reset_index(drop=True)
del gap

# ===========================================================================
# 2. Draw.  Absolute inches from the top-left; heights are sums, never guesses.
# ===========================================================================
# NO MATHTEXT ANYWHERE.  A string containing $...$ is parsed entirely by mathtext,
# which does not do the per-glyph font fallback the house chain relies on, so an
# epsilon in such a string renders as a dummy box.  Avenir Light also ships no italic
# face here, so gene names are set roman on the page and italicised in the caption.

W = width_in("full")                     # 170 mm

# Round 7 lays the figure out in ROWS, as the author's Figure 1 is laid out. Rounds 2 to 6
# ran two columns of unequal height: a over b on the left, c full height on the right. That
# put the reading order at a, c, b and let the right column's ink cross the break between
# the two left panels, so no gap between panels could be seen. Row 1 now holds the two
# pax2a panels side by side and row 2 the 14-design cohort across the full width. The
# letters run a, b, c in reading order, each row is a band, and the grouping is the
# argument: row 1 is one locus, row 2 is the cohort.
# The two boxes in row 1 are set by what each panel DRAWS, not by halving the page. Panel a
# ends at its "curated overlap" column and panel b at its mark labels, and the two column
# edges below put 5.6 mm of paper between those two edges, which is inside the exemplars'
# 4.2 to 8.1 mm and wider than any gutter inside either panel.
C1_X, C1_W = 0.26, 2.90                  # row 1 left: a, the pax2a search
C2_X, C2_W = 3.33, 3.10                  # row 1 right: b, the two fragment lanes
C3_X, C3_W = 0.26, W - 0.26 - 0.26       # row 2: c, the 14 scored candidates

LINE = 0.118                             # one 6 pt line: the pitch of a scale-bar unit
TOP = 0.125                              # first ink below the top edge
ROW_GAP = 0.158                          # 3.8 mm of paper, measured; exemplars 2.5 to 3.9

# Rounds 2 to 6 wrapped each panel in a title, a subtitle and two or three note blocks.
# Round 7 removes all of them under the author's ruling: an SI figure carries letters, axis
# labels, direct labels, keys and headline numbers, and every sentence, definition, caveat
# and status flag is set in the legend instead. The heights below are therefore the heights
# of the MARKS, and each panel in row 1 ends within a millimetre of the other, so neither
# leaves a band of paper wider than the gap to the row beneath.
A1_T, A1_H = TOP, 0.33                   # a: 33 peaks, one row per filter outcome
A2_T = A1_T + A1_H + 0.06                # a: the 4 returned regions, drawn to scale
A_HDR, A_ROW0, A_PITCH = 0.45, 1.55, 1.60     # table rows, in 6 pt lines
A_SB = A_ROW0 + A_PITCH * 3 + 1.10            # the 500 bp rule under the last region
A2_H = (A_SB + 0.45) * LINE
A_BOT = A2_T + A2_H
# b's height is DERIVED from its own lane geometry, not hand-set. The sum is the layout:
# the first lane's top, one lane pitch, the offset annotation at base + 4.15, the
# scale-bar clearance, and the scale-bar row. If the lane pitch changes, the panel resizes.
# LANE_PITCH came down from 7.6 lines to 5.2 because every string in the lane came down
# from 8 pt to 6 pt: at 5.2 the white between the two lanes is 1.7 mm, which is under the
# 3.4 mm gap to the row below, so a reader can still see where the panel ends.
LANE_PITCH, SB_CLEAR = 5.2, 0.95
B_ROWS = 0.45 + LANE_PITCH + 4.15 + SB_CLEAR + 0.45
B_T, B_H = TOP, B_ROWS * LINE            # b: two lanes of intervals plus a scale bar
B_BOT = B_T + B_H
# Row 2. The plot is as wide as the page, which is what the removed prose paid for, and the
# log-gap axis is 4.1 in instead of 1.1. The scale is UNCHANGED -- the same limits and the
# same linear units -- so the +0.0189 margin that round 4 measured at 0.4 mm from the zero
# rule now draws at about 1.7 mm. The panel argues about that margin, and the geometry can
# now carry it instead of leaving the printed value to carry it alone.
C_T = max(A_BOT, B_BOT) + ROW_GAP
C_H = 1.70                               # c: 14 candidate rows
C_AXLAB_T = C_T + C_H + 0.20             # clear of the 6 pt tick row
H = C_AXLAB_T + 0.17

fig = plt.figure(figsize=(W, H))

# Prose is BUDGETED, because text stripped from a panel reappears somewhere unmeasured.
# Round 2 drew 455 words and the review could not read the qualifications that mattered at
# publication size.  The ceiling comes down to force the cut.
#
# The floor stays, but it was never the real check: a word count cannot tell honesty text
# from padding.  REQUIRED is the check -- every string drawn through the helpers below is
# kept, and the build fails unless each of these appears somewhere on the page.  It cannot
# be satisfied by writing more words, and it fires if a refactor drops the epsilon, the
# checkpoint, the scaffold or the specificity caveat.
WORDS: list[int] = []
TEXTS: list[str] = []
# Round 7. The ceiling is the author's: at most 102 words on a figure and 41 in a panel.
# What is left on the page is data labels -- the three filter counts, the table of four
# regions, the two lane headers, the mark names, the fourteen candidate names, the two
# printed log-gaps, the two scale-bar units and the axis names -- and the count is what
# those labels cost, not a budget anything can be padded up to.
WORD_MAX, WORD_MIN = 118, 95
# The nine commitments below USED TO BE asserted against the drawn strings. The ruling of
# 2026-11-08 moves every sentence, definition, caveat and status flag off the figure and
# into the legend, so the assertion follows them: each string must appear in caption.md.
# The guarantee is unchanged in kind -- a refactor that drops the epsilon, the checkpoint,
# the scaffold or the specificity caveat still fails the build -- and it now binds the text
# a reader actually meets these facts in. UNVERIFIED is also carried to the author in the
# restyle packet, because taking a flag off the page must not take it out of their view.
REQUIRED = [
    "Zebrahub",                 # the checkpoint; the FILE NAMES say daniocell and are wrong
    "ε = 0.01",                 # the epsilon, which is 0, 0.01 or 0.1 across the SI set
    "natural log",
    "chr4", "EBFP",             # the scaffold, which sets the scale of T
    "inferred",                 # ...and nothing in the frozen inputs writes it down
    "not a specificity test",   # clearing a mean is not specificity
    "model predictions",        # these are not measurements
    "UNVERIFIED",               # the cohort rule the author is asked to check
]


def _count(s):
    TEXTS.append(str(s))
    WORDS.append(len([t for t in str(s).replace("\n", " ").split(" ") if t]))
    return s


# Round 1 was hand-wrapped against an estimated character width and six blocks ran off
# their column, which only the rendered PNG showed. Every string below is MEASURED after
# the draw and asserted inside its column, so a bad wrap fails the build instead of
# needing an eye.
# The limit a string is measured against is the right edge of the column it is drawn in,
# and it is SET PER PANEL rather than inferred from where the string starts. Rounds 2 to 6
# inferred it from the midpoint of two columns, which broke every time a column edge moved;
# panel c now spans the page, so there is no midpoint to infer from.
_BOXED: list = []
CUR_LIM = [W - 0.26]
CUR_PANEL = [None]
# How far right each panel's ink reaches, in inches from the page's left edge. Text is
# measured after the draw; a drawn mark registers itself through ``ink_to``. The gap
# between panel a's last ink and panel b's letter is asserted from these, because that gap
# is what tells a reader where one panel ends, and five rounds set it by eye and missed.
INK_R: dict = {}
# Panel a's region rows are a three-column table, so a column that grows collides with its
# neighbour instead of running off the page, and the width guard above would not see it.
# Each adjacent pair is registered here and the gap is asserted.
_PAIRS: list = []


def ink_to(x_in):
    """Record that the current panel draws a mark reaching *x_in* inches from the left."""
    p = CUR_PANEL[0]
    INK_R[p] = max(INK_R.get(p, -1e9), x_in)
    return x_in


def _guard(artist, lim=None):
    _BOXED.append((CUR_PANEL[0], artist, CUR_LIM[0] if lim is None else lim))
    return artist


def ftx(x_in, y_in, s, lim=None, **kw):
    """Figure text placed in inches from the TOP-left."""
    # The author's ruling of 2026-11-08: 6 pt for every string but a panel letter. A string
    # added later without an explicit size lands here, which is where the ruling puts it.
    kw.setdefault("fontsize", SMALL)
    kw.setdefault("color", INK)
    kw.setdefault("va", "top")
    return _guard(fig.text(x_in / W, 1 - y_in / H, _count(s), **kw), lim)


def atx(ax, x, y, s, lim=None, **kw):
    """Axes text, counted against the word budget and measured against its column."""
    kw.setdefault("fontsize", SMALL)         # SMALL, not BODY; see ftx
    kw.setdefault("color", INK)
    return _guard(ax.text(x, y, _count(s), **kw), lim)


def check_widths():
    """Assert every guarded string renders inside its column. Can fail; has failed."""
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    over = []
    for panel, art, lim in _BOXED:
        x1 = art.get_window_extent(r).x1 / fig.dpi
        INK_R[panel] = max(INK_R.get(panel, -1e9), x1)
        if x1 > lim + 0.02:
            over.append((round(x1 - lim, 3), art.get_text()[:48]))
    assert not over, over
    clash = []
    for left, right, gap in _PAIRS:
        x1 = left.get_window_extent(r).x1 / fig.dpi
        x0 = right.get_window_extent(r).x0 / fig.dpi
        if x0 - x1 < gap:
            clash.append((round(x0 - x1, 3), left.get_text()[:28], right.get_text()[:28]))
    assert not clash, clash
    # The break between the two panels of row 1. A reader finds it by the paper between
    # panel a's last mark and panel b's letter, and the exemplar figures put 4.2 to 8.1 mm
    # there. Rounds 2 to 6 set it by eye and left 3.8 mm, which was narrower than a gutter
    # inside panel a's own table, so the table read as two panels and the two panels as one.
    gap_in = (C2_X - 0.20) - INK_R["a"]
    assert 4.2 / 25.4 <= gap_in <= 8.1 / 25.4, (round(gap_in * 25.4, 2), INK_R)
    # Neither panel in row 1 may run off the page, and panel c is held by its own limit.
    assert INK_R["b"] <= W - 0.26, INK_R["b"]
    return len(_BOXED), round(gap_in * 25.4, 2)


# The precision is CHOSEN from the data, never hardcoded: the fewest decimals at which
# every one of the 14 log-gaps prints distinctly, so a printed value identifies exactly
# one row. Two candidates differ in the 4th decimal (+0.01885 against +0.01871), which is
# what forces 4 here; at 3 they would print the same string.
_LABELLED = sorted(set(cand.decima_log_gap))
assert len(_LABELLED) == len(cand)
DECIMALS = next(d for d in range(3, 7)
                if len({f"{v:.{d}f}" for v in _LABELLED}) == len(_LABELLED))


def sgn(v):
    """Signed value, with the typographic minus the rest of the figure uses."""
    return f"{v:+.{DECIMALS}f}".replace("-", "−")


# Only the two recovered windows print their value, and the whole panel-c claim is which
# side of zero each one falls. A printed value that rounded to zero would say nothing, so
# the precision is required to resolve both margins from zero. enh_009's margin is
# +0.0189; this fires if it ever shrinks below half of the last printed digit.
assert all(abs(round(float(cand.loc[cand.candidate_id == i, "decima_log_gap"].iloc[0]),
                     DECIMALS)) > 0 for i in B_IDS)


def bp(v):
    """A danRer11 coordinate, grouped for reading."""
    return f"{int(v):,}"


def cell(name):
    return "MHB" if name == MHB_KEY else name.replace("_", " ")


def head(letter, x, y, lim):
    """Place a panel letter, and set the right edge every string in the panel is held to.

    A panel letter is the only 8 pt type on the page. Rounds 2 to 6 also drew a title that
    stated the finding and a subtitle that carried the scope; the ruling of 2026-11-08 puts
    both in the legend, where the finding can be stated in a sentence a reader can read.
    """
    CUR_LIM[0] = lim
    CUR_PANEL[0] = letter
    return panel_letter(fig, letter, x=(x - 0.20) / W, y=1 - y / H)


def squares(ax, n, x0, y, pitch, side_in, ax_w_in, ax_h_in, color, group=10, gap=0.022):
    """n unit squares at *pitch* inches, in countable sets of *group*. Returns the width.

    At 170 mm a square is about 0.9 mm, and the review could not verify 28 of them by eye in
    an unbroken run. A gap every *group* squares makes the row read as 10 + 10 + 8 without
    adding a mark: the count is still the label's first word, and now the squares show it.
    """
    h = side_in / ax_h_in
    for i in range(n):
        x = x0 + i * pitch + (i // group) * gap
        ax.add_patch(Rectangle((x / ax_w_in, y - h / 2), side_in / ax_w_in, h,
                               facecolor=color, edgecolor="none"))
    return (n - 1) * pitch + ((n - 1) // group) * gap + side_in


# --------------------------------------------------------------- panel a ---
# The scope of the search -- every ATAC peak within 50 kb of the pax2a transcription start
# site -- is in the legend now, with the two filters that fired zero times and the two
# denominators. What stays on the page is the partition and the table it returned.
head("a", C1_X, TOP, C1_X + C1_W)

# Each peak is drawn once, and the partition carries the filter. Round 3 drew all 33 on
# ONE row with three evenly spaced label slots, and the review measured the consequence:
# 28 squares and 1 square need the same label width, so spacing the LABELS spread the
# MARKS and left about 18 mm of empty paper before the four accent squares. Emptiness that
# wide reads as a break in the partition and encodes nothing.
# Stacking the three groups removes it. Every group now starts at the same left edge, its
# label sits beside its own squares in a shared label column, and the three rows are one
# 8 pt line apart, so the block is 33 squares deep in one glance and nothing is adrift.
ax = ax_at(fig, C1_X, A1_T, C1_W, A1_H)
ax.set_xlim(0, 1)
ax.set_ylim(0, 1)
# Round 6 narrows the tally. The review measured the 28 pale squares at about 34 mm across
# to carry one count and one fate, ahead of the four regions the panel argues about. The
# pitch and the side come down about 10%, the three rows sit closer, and the gap to the
# table below closes from 0.26 to 0.18 in. No mark was removed and the sets of ten stay, so
# the count is still verifiable by eye; a square is 0.81 mm at 170 mm instead of 0.86.
PITCH, SIDE, SQ_GAP = 0.042, 0.032, 0.020
LAB_PAD = 0.08                             # inches between a group's last square and its label
groups = [(DROP_SIDE, QUIET, "downstream", INK),
          (DROP_TYPE, QUIET_D, "other type", INK),
          (N_RET, ACC, "returned", ACC)]
assert sum(n for n, _, _, _ in groups) == N_TOTAL   # the partition must exhaust the peaks
# Each label starts where its OWN group ends, not in a shared column. A shared column put
# the label for the single mid-grey square 33 mm to its right, which is the same empty
# paper the round-3 single row had, turned on its side. Ragged is the cost; every label
# touching the marks it names is what it buys, and the count opens each label.
for gi, (n, col, word, lab_col) in enumerate(groups):
    y = 0.85 - 0.345 * gi
    x_lab = squares(ax, n, 0.0, y, PITCH, SIDE, C1_W, A1_H, col, gap=SQ_GAP) + LAB_PAD
    # Tightened from half the column in round 6. The bound is set just under the width the
    # round-5 tally had, so the narrowing the review asked for cannot silently come back.
    assert x_lab < 0.47 * C1_W, (word, x_lab)
    atx(ax, x_lab / C1_W, y, f"{n} {word}", va="center", color=lab_col)
# "Distance and peak-z filters dropped none." is a sentence, so it is in the legend. The
# three counts above still sum to the 33 peaks the search read, which is what the partition
# has to show; that two of the five filters fired zero times is a fact about the method.

# One y unit is one 6 pt text line, so nothing can be placed closer than a line apart.
ax = ax_at(fig, C1_X, A2_T, C1_W, A2_H)
# 0.95 in, not 0.70. The bars are the only mark in this panel that encodes a measured
# length, and the three text columns beside them were set at 6 pt in round 7, which freed
# the width. Wider bars also close the gutter between the bars and the distance column.
BAR_IN = 0.76                                     # inches given to the widest region
BPI = max(r["length"] for r in regions) / BAR_IN  # bp per inch
ax.set_xlim(0, C1_W * BPI)
ax.set_ylim(A2_H / LINE, 0)
# Round 2 carried the curated match in the bar's FILL and panel b uses an open rectangle
# for a curated fragment, so the same visual form meant two things. The fill distinction is
# dropped: all four bars are the accent, because all four are pax2a material the search
# returned, and a named column says which carry a curated counterpart.
# The three text columns are set so that NO gutter inside the table is as wide as the gap
# to panel b. Round 6 left 7.6 mm of paper between the cell-type column and the curated
# column while the two panels sat 3.8 mm apart, so the table read as two blocks and the
# break between the panels read as the narrower one. Every gutter here is near 3 mm.
X_DIST, X_CELL, X_CUR = 1.08 * BPI, 1.18 * BPI, 2.08 * BPI
# The bars are peak widths on a shared bp scale, which the 500 bp rule below them fixes.
# Without this header a reader has no name for what the bar length is. Every string in the
# table is 6 pt under the 2026-11-08 ruling, so a header is held under its cells by TONE:
# SUB for the four headers, the main ink for the cells they head.
atx(ax, 0, A_HDR, "ATAC peak", va="center", color=SUB)
atx(ax, X_DIST, A_HDR, "to TSS", ha="right", va="center", color=SUB)
# "top cell type", not "top-ranked cell type, z". The longer header was the widest thing in
# its own column and it left no room for the column beside it; "top" already means highest
# z. Round 7 also drops the ", z": every cell under this header prints its own "z 3.78", so
# the header was naming a quantity the cells already name, at a word the budget needs.
_h2 = atx(ax, X_CELL, A_HDR, "top cell type", va="center", color=SUB)
# "curated overlap" is wider than the column's cells ("enh_008", "none"), so rounds 2 to 6
# centred it over them. The round-7 review read the result as an inconsistency: three
# columns aligned on an edge and the fourth floating. It is LEFT-aligned on its cells now,
# like the two headers before it, and the width it overhangs was paid for by taking the
# bars from 0.80 to 0.76 in and setting all three gutters in the table to 0.10 in.
_h3 = atx(ax, X_CUR, A_HDR, "curated overlap", va="center", color=SUB)
_PAIRS.append((_h2, _h3, 0.04))
for k, r in enumerate(sorted(regions, key=lambda r: -r["dist"])):
    hit, y = r["match"] != "None", A_ROW0 + A_PITCH * k
    # 0.80 of a line, not 0.64. The bars are the only mark in this panel that encodes a
    # measured length, and a taller bar also leaves less white between two table rows than
    # the gap to the row of panels below, which is what tells a reader where a panel ends.
    ax.add_patch(Rectangle((0, y - 0.40), r["length"], 0.80,
                           facecolor=ACC, edgecolor="none"))
    ink_to(C1_X + r["length"] / BPI)
    atx(ax, X_DIST, y, f"{r['dist']/1000:.1f} kb", ha="right", va="center", color=INK)
    # The top-ranked cell type is not decoration: it is the evidence for which two regions
    # panel c scores, and it is why the two unmatched regions were returned at all.
    _c = atx(ax, X_CELL, y, f"{cell(r['top1_cell'])} z {r['top1_z']:.2f}",
             va="center", color=INK)
    # Name the candidate here too, so one string identifies the same molecule in a, b
    # and c and a reader never has to match coordinates across panels.
    _L = next((L for L in lanes if L["reg"]["peak_id"] == r["peak_id"]), None)
    assert (_L is not None) == hit
    # "none", not "no match": the column is headed "curated match", so the cell only has to
    # say the slot is empty, and "no match" repeats the header in every empty cell.
    _m = atx(ax, X_CUR, y, _L["cand_id"].replace("mhb_16hpf_", "") if hit else "none",
             va="center", color=ACC if hit else MUTED)
    _PAIRS.append((_c, _m, 0.05))
_sb = A_SB
ax.plot([0, 500], [_sb, _sb], color=INK, lw=0.9, solid_capstyle="butt")
ink_to(C1_X + 500 / BPI)
# The unit that gives every bar in a and b its magnitude. 6 pt, in the main neutral, which
# is the size every other string on the page now carries.
atx(ax, 620, _sb, "500 bp", va="center", color=INK)

# The two denominators -- 2 of 4 returned regions overlap 2 of 2 curated fragments -- are a
# sentence, so they are in the legend. The table's own "curated overlap" column prints an
# identifier in two of its four rows and "none" in the other two, which is the same count
# in the form a reader can check against the marks beside it.

# --------------------------------------------------------------- panel b ---
# The locus, the assembly and the fact that window and fragment are both 500 bp are in the
# legend. The lane keeps what a reader reads off the marks: which lane, its Jaccard, the
# three intervals by name, and how far the window starts before the fragment.
head("b", C2_X, TOP, C2_X + C2_W)

ax = ax_at(fig, C2_X, B_T, C2_W, B_H)
# The two start-coordinate columns are gone to the caption, which is where the review asked
# for them: nine digits twice per lane at the 6 pt floor were the densest small text on the
# page, and a reader uses the OFFSET, which is printed in words beside the marks.
#
# The width they held goes into the LANE, and the lane is sized to the widest thing drawn
# inside it rather than to a round number. A hand-set 1150 bp against an actual span near
# 950 left about 15 mm of empty paper between every mark and its label -- the same defect
# round 4 removed from panel a, reappearing one panel down. At 2.35 in the drawn 53 bp
# offset is about 3.2 mm at publication size and the 20 bp offset about 1.2 mm, so the
# geometry now carries the comparison the panel is making instead of only its direction.
LANE_IN = 2.59
LANE_BP = max(max(L["reg"]["end"], L["win"][1], L["cur"][1]) - L["reg"]["start"]
              for L in lanes)
assert 800 < LANE_BP < 1200, LANE_BP      # a lane holds one peak; this is its width in bp
BPL = LANE_BP / LANE_IN                           # bp per inch inside a lane
ax.set_xlim(-40, C2_W * BPL)
ax.set_ylim(B_H / LINE, 0)
ROWC = {"peak": QUIET, "win": ACC, "cur": INK}
LABC = {"peak": MUTED, "win": ACC, "cur": INK}
for li, Ln in enumerate(lanes):
    # The lane pitch sets the panel height, not the other way round: B_ROWS is a sum of the
    # rows drawn here. Round 7 took it from 7.6 lines to 5.2 because every string in a lane
    # came down to 6 pt, and the white it leaves between the two lanes is now narrower than
    # the gap to the row of panels below.
    base, o = 0.45 + li * LANE_PITCH, Ln["reg"]["start"]
    kind = "distal intergenic" if Ln["reg"]["ptype"] == "intergenic" else "proximal promoter"
    atx(ax, 0, base, f"{kind}     Jaccard {Ln['jac']:.3f}", va="center")
    # The window carries the name c prints for it, on the mark itself: that is the whole
    # link between the two panels, and a reader should not have to match coordinates.
    # "ATAC peak", not "accessible ATAC peak": panel a's table heads the same bar with
    # the same two words, and one object carrying two names across two panels is a name
    # the reader has to reconcile.
    # The bar is named by the candidate id alone -- the same string a and c use -- so one
    # identifier follows one molecule across all three panels. The legend says the blue
    # bar is the window the search ranked first, so the id does not have to.
    rows = [("peak", Ln["reg"]["start"], Ln["reg"]["end"], "ATAC peak"),
            ("win", Ln["win"][0], Ln["win"][1], Ln["cand_id"].replace("mhb_16hpf_", "")),
            ("cur", Ln["cur"][0], Ln["cur"][1], "curated")]
    for ri, (key, s, e, lab) in enumerate(rows):
        y, filled = base + 1.0 + ri, key != "cur"
        ax.add_patch(Rectangle((s - o, y - 0.35), e - s, 0.70,
                               facecolor=ROWC[key] if filled else "white",
                               edgecolor="none" if filled else INK, linewidth=0.7))
        ink_to(C2_X + (e - o + 40) / BPL)   # the lane axis starts at -40 bp
        # Every mark is named in BOTH lanes. Round 2 named the grey peak only in the upper
        # lane and the lower grey bar was left for the reader to infer.
        atx(ax, (LANE_IN + 0.08) * BPL, y, lab, va="center", color=LABC[key])
    # The offset between the two 500-bp marks is what sets the Jaccard, so it is drawn.
    # At 20 bp the drawn offset is about 0.7 mm at publication size, which is below what a
    # reader can measure off the page: the printed bp value carries the precision and the
    # geometry only has to show WHICH way the window sits.
    ws, cs = Ln["win"][0] - o, Ln["cur"][0] - o
    ax.plot([ws, ws], [base + 1.68, base + 4.15], color=ACC, lw=0.5, ls=(0, (2, 1.6)))
    ax.plot([cs, cs], [base + 2.68, base + 4.15], color=INK, lw=0.5, ls=(0, (2, 1.6)))
    # NO connector between the two guides. At 20 bp a horizontal rule 0.6 mm long between
    # two guides 0.6 mm apart renders as a bracket-shaped blob, and a blob that small
    # cannot be measured off the page anyway. The two guides mark the two starts -- which
    # is the direction -- and the printed bp value carries the magnitude.
    # "53 bp earlier", not "window starts 53 bp earlier". The ruling of 2026-11-08 takes
    # every sentence off the figure, and this is the panel's headline number, so it stays as
    # a number with its direction. The two dashed guides say which start is which, and the
    # legend names the window and the fragment in full.
    assert Ln["offset"] < 0                      # if a window ever starts later, say so
    atx(ax, max(ws, cs) + 0.05 * BPL, base + 4.15,
        f"{abs(Ln['offset'])} bp earlier", ha="left", va="center")
# The scale bar sits SB_CLEAR lines under the last lane's offset annotation, which is what
# B_ROWS reserved for it. Asserting that here means the two cannot drift apart again.
_sb_b = 0.45 + LANE_PITCH * (len(lanes) - 1) + 4.15 + SB_CLEAR
assert abs(_sb_b - (B_H / LINE - 0.45)) < 1e-9, (_sb_b, B_H / LINE)
ax.plot([0, 100], [_sb_b] * 2, color=INK, lw=0.9, solid_capstyle="butt")
ink_to(C2_X + 140 / BPL)
atx(ax, 130, _sb_b, "100 bp", va="center", color=INK)

# --------------------------------------------------------------- panel c ---
_r8, _r9 = (next(L for L in lanes if L["cand_id"].endswith(s)) for s in ("008", "009"))
# The finding -- one pax2a window from b is predicted just above mean background and the
# other below -- is the legend's first sentence now. So is the scope: 14 designs from 7
# anchor genes, sorted by log-gap. The rows are sorted, so a row's rank is its position,
# and the two blue rows are NAMED pax2a enh_008 and enh_009, which is the same pair of
# strings panel b labels its blue bars with. The identifier carries the link between the
# panels; the colour only reinforces it.
head("c", C3_X, C_T - 0.05, W - 0.14)

# LBL_W has to hold the longest row name at 6 pt plus the axis pad, or the names hang off
# the left edge of the page. "lmx1ba prom_013" measured 0.877 in at 8 pt, so about 0.66 in
# at 6 pt; an estimate from character counts set the 8 pt figure 0.06 in short and the
# width guard caught it, so the bound is set with room and asserted either way.
LBL_W, GAP_W, T_W = 0.76, 0.13, 1.20
g_x = C3_X + LBL_W
g_w = C3_W - LBL_W - GAP_W - T_W
t_x = g_x + g_w + GAP_W
axg = ax_at(fig, g_x, C_T, g_w, C_H, frame=True)
axt = ax_at(fig, t_x, C_T, T_W, C_H, frame=True)
axt.patch.set_visible(False)
for a in (axg, axt):
    # Half a row of padding, not two: the old limits left a visible empty band above the
    # top row, so the right column spent height on nothing before any data appeared.
    a.set_ylim(-0.6, len(cand) - 0.4)
    a.set_yticks([])
    a.spines["left"].set_visible(False)
    a.tick_params(left=False, labelleft=False)
# Round 3 ran the axis to +0.30 to leave room for five printed values. Two of those are
# gone, so the limit comes in and the freed room buys a TICK on the positive side: with
# only ticks at 0.0 and below, the four positive dots had no scale to be read against once
# their printed values went.
GX0, GX1 = -0.90, 0.24
TX_LIM = (0.0, 0.235)
axg.set_xlim(GX0, GX1)

# One guide per row in EACH plot, so a dot on the right can be read back to its name on the
# left. Subordinate to every data mark.
#
# The guides STOP at the edge of their own plot. Rounds 2 to 6 ran one guide per row across
# the gutter and into the activity column, and the round-7 review read the result as one
# scale: two plots with different units, different limits and nothing between them but an
# interruption in the bottom spine. The gutter is now paper, which is what separates them.
# It is 3.3 mm, narrower than the 3.8 mm between the rows of panels, so the break inside
# panel c still reads as smaller than the break between panels.
assert GAP_W * 25.4 < ROW_GAP * 25.4, (GAP_W, ROW_GAP)
for k in range(len(cand)):
    axg.plot([GX0, GX1], [k, k], color=GREY["faint"], lw=0.3, zorder=0,
             solid_capstyle="butt")

# The zero rule sits ABOVE the markers, not under them. enh_009's log-gap is +0.0189,
# which is 0.4 mm from zero at this scale and smaller than the marker: with the rule
# hidden behind the dot the dot reads as centred ON zero, and which side it falls is the
# whole claim. With the rule on top it visibly cuts the dot off-centre. The scale is NOT
# expanded to make the margin look larger -- the margin really is that small.
#
# Round 4 measured that cut: at the old width +0.0189 was 1.22 pt from the rule, a 3.6 pt
# marker has a 1.80 pt radius, and MS_DOT is set so the rule crosses past 80% of the
# radius. Round 7 gives the axis the full page width that the removed prose paid for, and
# the same margin now draws about four times further from the rule, so the assertion has
# slack rather than sitting on its bound. The DEPENDABLE sign cue is still the signed value
# printed beside the dot, and that string carries a white halo so it stays readable
# wherever it falls. The geometry supports the number; it does not replace it.
MS_DOT, ZERO_LW = 2.8, 0.40
_pt_per_unit = (g_w * 72) / (GX1 - GX0)
assert min(abs(float(cand.loc[cand.candidate_id == i, "decima_log_gap"].iloc[0]))
           for i in B_IDS) * _pt_per_unit > 0.80 * MS_DOT / 2
axg.axvline(0, color=INK, lw=ZERO_LW, zorder=5)
for k, r in cand.iterrows():
    marked = r.candidate_id in B_IDS
    col = ACC if marked else QUIET_D
    axg.plot([0, r.decima_log_gap], [k, k], color=col, lw=0.9 if marked else 0.7,
             solid_capstyle="butt", zorder=2)
    # ls="none": without it a one-point plot still emits a line in matplotlib's default
    # colour cycle, which puts tab10 hues into the SVG and breaks a palette check.
    axg.plot([r.decima_log_gap], [k], marker="o", ms=MS_DOT, ls="none",
             zorder=3, mfc=col if marked else "white", mec=col, mew=0.7)
    axt.plot([r.decima_target_mean], [k], marker="o", ms=2.8, ls="none",
             mfc=col if marked else QUIET_D, mec="none", zorder=3)
    axt.plot(TX_LIM, [k, k], color=GREY["faint"], lw=0.3, zorder=0,
             solid_capstyle="butt")
    short = r.candidate_id.replace("mhb_16hpf_", "")
    # The pad is 0.012 of the axis, not 0.055. At the round-6 width that was 1.5 mm; at the
    # full-page width it would have been 5.6 mm of paper between a name and its own row.
    atx(axg, -0.012, k, f"{r.anchor_gene} {short}",
        transform=axg.get_yaxis_transform(), ha="right", va="center",
        color=ACC if marked else INK)
    # ONLY the two windows from b print a value. Round 3 also printed the three other
    # positives, and at 170 mm four decimals on four near-coincident dots cost attention
    # that the recovery claim needed: +0.0189 against +0.0187 is a distinction a reader of
    # THIS figure never has to make. How many designs clear the mean is in the legend, and
    # the two rows the figure argues about keep their exact values.
    if marked:
        # This string, not the dot's position, is what tells a reader which side of the
        # mean background enh_009 falls on, so it carries a white halo and is not allowed
        # to sit under a row guide or the zero rule. 6 pt, like everything but the letters.
        _a = axg.annotate(_count(sgn(r.decima_log_gap)),
                          (r.decima_log_gap + (0.014 if r.decima_log_gap > 0 else -0.014),
                           k),
                          ha="left" if r.decima_log_gap > 0 else "right", va="center",
                          fontsize=SMALL, color=ACC, zorder=6, path_effects=HALO)
        _guard(_a)

# NO tick above zero. A tick at 0.2 was tried and removed after looking at the render: the
# activity axis starts 5 mm to the right and its first tick is 0.0, so "0.2  0.0  0.1  0.2"
# ran together as one tick row and a reader had to find the break between two scales. The
# 0.0 and -0.4 ticks already set 0.4 units of spacing, which is what the positive side
# needs to be read against, and the one positive value the figure argues about is printed.
axg.set_xticks([-0.8, -0.4, 0.0])
axt.set_xlim(*TX_LIM)
axt.set_xticks([0, 0.1, 0.2])
axt.tick_params(axis="x", pad=1.4)
# EACH AXIS IS NAMED UNDER ITSELF, and an axis label is one of the few kinds of string the
# ruling leaves on an SI figure. What the log-gap IS -- the equation, the epsilon and the
# background set -- is a definition, so it is in the legend, with the counts that used to
# sit under it. The epsilon matters there because it is 0 in SI-X3, 0.01 here and in SI-06,
# and 0.1 in SI-01/02/03/05/X1/X2: a log-gap is not comparable across the SI set without it.
_axl = ftx(g_x, C_AXLAB_T, "log-gap")
_PAIRS.append((_axl, ftx(t_x, C_AXLAB_T, "T, predicted MHB activity"), 0.10))

# NO footer. The oracle, the scaffold, the specificity limit and the UNVERIFIED cohort rule
# were six lines of prose wrapped around the marks; all four are in the legend now, and the
# UNVERIFIED flag is carried to the author in the restyle packet as well, so taking it off
# the page does not take it out of their view. The assertion that used to pin those strings
# to the drawn text now pins them to caption.md, below.

# ===========================================================================
# 3. Write
# ===========================================================================

N_WORDS = sum(WORDS)
assert WORD_MIN <= N_WORDS <= WORD_MAX, N_WORDS
# Every commitment the figure used to print must be in the legend it moved to. caption.md
# is read as one whitespace-collapsed string, because a phrase that straddles a line break
# in the file is still one phrase on the page.
_CAPTION = " ".join((HERE / "caption.md").read_text().split())
_missing = [t for t in REQUIRED if t not in _CAPTION]
assert not _missing, _missing
N_BOXED, ROW1_GAP_MM = check_widths()

paths = save_all(fig, OUT)
(HERE / "verification.json").write_text(json.dumps({
    "font_resolved": FONT,
    "figure_mm": [round(W * 25.4, 1), round(H * 25.4, 1)],
    "on_figure_words": N_WORDS,
    "row1_panel_gap_mm": ROW1_GAP_MM,
    "required_strings_asserted_in_caption": REQUIRED,
    "checkpoint": "Zebrahub Decima (file names say daniocell; contents are Zebrahub)",
    "n_tasks": int(len(tasks)), "n_timepoints": len(TPS), "last_timepoint": TPS[-1],
    "prediction_array_shape": list(pred.shape),
    "target_heads": int(tgt.sum()), "background_heads": int(bkg.sum()),
    "background_neural_heads": sorted(NEURAL),
    "n_candidates_neural_background_lower": N_NEU_LOWER,
    "n_positive_against_non_neural_background": N_POS_NON,
    "log_gap_epsilon": EPS, "log_gap_base": "natural",
    "log_gap_max_reconstruction_error": GAP_ERR,
    "n_log_gap_positive": N_POS, "n_candidates": int(len(cand)),
    "n_anchor_genes": int(cand.anchor_gene.nunique()),
    "pax2a_funnel": {"total": N_TOTAL, "dropped_side": DROP_SIDE,
                     "dropped_peak_type": DROP_TYPE, "dropped_distance": DROP_DIST,
                     "dropped_min_z": DROP_Z, "returned": N_RET},
    # Not "recall" and not "precision". Both words assert more than the frozen inputs
    # establish: that the 2 unmatched regions are false positives, and that the overlap is
    # exact. The figure and the caption both say "overlap", so these keys do too. Nothing
    # outside this item reads them.
    "curated_fragments_overlapped": "2/2", "returned_regions_overlapping": "2/4",
    "overlap_is_not_exact": "both windows are offset from the curated boundaries; see "
                            "window_offsets_bp",
    "jaccard": {L["key"]: round(L["jac"], 4) for L in lanes},
    "window_offsets_bp": {L["key"]: L["offset"] for L in lanes},
    "panel_b_candidates": [L["cand_id"] for L in lanes],
    "panel_b_candidate_rank_of_14": {L["cand_id"]: L["cand_rank"] for L in lanes},
    "panel_c_selection": {
        "status": "UNVERIFIED -- no frozen input records the cohort's selection rule",
        "association_in_the_frozen_inputs":
            "the 2 scored pax2a regions are exactly the 2 whose top-ranked cell type is "
            "midbrain_hindbrain_boundary",
        "included_mhb_z": [round(z, 3) for z in MHB_IN],
        "excluded_mhb_z_upper_bound": [round(z, 3) for z in MHB_OUT],
        "excluded_top1_celltype": sorted(r["top1_cell"] for r in unmatched),
        "bound_reason": "the peaks cache stores only top1-top3 cell types per peak",
        "confounded_at_pax2a":
            "those 2 are also exactly the 2 with a hand-curated counterpart, so top-cell-"
            "type and curated-overlap pick the same regions here and cannot be separated",
        "curated_overlap_not_required":
            f"{12} of 14 designs come from {len(OTHER_GENES)} anchor genes with no "
            "hand-curated fragment",
        "cohort_rule_column_is_empty": "cand.v3_top1_celltype is null for all 14 rows",
        "cohort_min_v3_z": round(Z_MIN_COHORT, 3),
        "cohort_designs_below_z2": N_SUB2,
    },
    "scaffold": "legacy chr4 TSS (4, 29480218) + EBFP cargo -- INFERRED from "
                "insertion_site: null plus the frozen wrapper default",
    "synthetic_data": False,
}, indent=2) + "\n")
print(f"font={FONT}  {W*25.4:.0f} x {H*25.4:.1f} mm   on-figure words={N_WORDS} "
      f"(max {WORD_MAX})   strings={N_BOXED}   a|b gap {ROW1_GAP_MM} mm")
print(f"funnel {N_TOTAL} -> {N_RET}; {len(matched)}/{N_RET} returned regions overlap "
      f"{len(matched)}/{len(jac)} curated fragments, neither exactly;  "
      f"log-gap eps={EPS} natural log;  {N_POS}/{len(cand)} above mean background")
print(f"panel c selection UNVERIFIED: top1 MHB z {[round(z,2) for z in MHB_IN]} "
      f"against bounds {[round(z,2) for z in MHB_OUT]}; confounded with curated overlap")
print(f"cohort min v3 z = {Z_MIN_COHORT:.3f}; {N_SUB2} design(s) below the z >= 2.0 "
      "threshold the pax2a search used")
for k, v in paths.items():
    print(f"  wrote {v}")
