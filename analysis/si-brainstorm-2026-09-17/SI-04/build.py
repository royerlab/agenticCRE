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
    WONG, GREY, STRUCT, BODY, tidy,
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
# Round 5. The review measured the 6 pt strings at 170 mm and found the ones a reader needs
# -- the subtitles, panel a's column headings and distances, the epsilon, the scaffold, the
# footer -- harder to read than the main labels. Everything a reader must read to interpret
# the evidence is now BODY (8 pt). Round 6 took the last two SMALL strings -- the scale-bar
# units -- up to BODY too, so the only 6 pt type left is agstyle's tick labels, and every
# drawn string carries an explicit size. A subtitle sits at the same size as its title and needs a tone to
# stay subordinate. SUB is a tint of the palette's black, like the quiet data tints above,
# and it prints about 25 levels darker than STRUCT["muted"].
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
L_X, L_W = 0.26, 3.12                    # left column: panels a, b
R_X, R_W = 3.58, 2.99                    # right column: panel c

LINE = 0.118                             # one 6 pt line: the pitch of a scale-bar unit
LN8 = 0.167                              # one line of a wrapped 8 pt block (linespacing 1.5)

# Round 2 set almost every string at 6 pt and put a fifth of the page into two provenance
# paragraphs.  Round 3 moves the full oracle description, the scaffold history and the
# resolved file-naming note into the caption, and spends the freed height on type: the
# labels a reader must actually read -- region identity, cell type and z, window and
# fragment names, candidate names -- are now BODY (8 pt), and no secondary string is
# set in STRUCT["faint"].  The floor is still 6 pt and nothing sits below it.
# Round 4 consolidated the qualifications BY PURPOSE rather than trimming them word by
# word, into three blocks each holding one kind of thing. Round 5 pays for the type.
# Round 6 fixes the ORDER, which is what the round-5 review measured: panel c wrapped its
# plot in a title, a subtitle, a three-line count block, an equation block, a model
# statement and a scaffold statement, and a reader met prose before reaching any evidence.
# The counts now sit BELOW the plot with the rest of the notes, so the right column reads
# title, subtitle, EVIDENCE, then two note blocks; the model and scaffold statements are
# one block instead of two; and the footer is one line instead of two.
A1_T, A1_H = 0.56, 0.38                  # a: 33 peaks, one row per filter outcome
A_ZERO_T = A1_T + A1_H + 0.02            # a: the two filters that fired zero times
# 0.22, not 0.26. The review measured the 33-square tally as taking substantial prominence
# before the four regions the panel is about; closing this gap and shrinking the squares
# moves the table up without removing a mark. 0.18 was tried first and looked wrong in the
# render: the tally, the zero-filter sentence and the table header read as one block of
# five text lines with no break between the filter and the regions it returned.
A2_T, A2_H = A_ZERO_T + 0.22, 8.0 * LINE  # a: the 4 returned regions, drawn to scale
A_NOTE_T = A2_T + A2_H + 0.12            # 0.12: the scale-bar unit is 8 pt now, not 6
# The note under a is ONE line in round 6, not two, so the reservation drops from two
# lines to one and the panel break is carried by an explicit gap rather than by a blank
# line left over from a string that got shorter.
B_TITLE_T = A_NOTE_T + 1 * LN8 + 0.30
# b's height is DERIVED from its own lane geometry, not hand-set. Round 5 typed 12.4 lines
# and round 6 typed 14.0, and neither number knew where the last annotation fell, so the
# scale bar sat 0.29 in below it. The sum is the layout: the first lane's top, one lane
# pitch, the offset annotation at base + 4.15, 1.2 lines of clearance, and the scale-bar
# row. If the lane pitch ever changes, the panel resizes itself.
LANE_PITCH, SB_CLEAR = 7.6, 1.6   # 1.2 put the scale bar 3.6 mm under the last annotation
B_ROWS = 0.45 + LANE_PITCH + 4.15 + SB_CLEAR + 0.55
B_T, B_H = B_TITLE_T + 0.40, B_ROWS * LINE  # b: two lanes of intervals plus a scale bar
C_T, C_H = 0.80, 1.92                    # c: 14 candidate rows, straight under the title
C_AXLAB_T = C_T + C_H + 0.22             # clear of the 6 pt tick row, which 0.12 was not
# ONE note block for the statistic and its counts, flush at R_X under BOTH axis titles,
# and a second for provenance. The review found the equation hanging under the row-name
# column while "T, predicted MHB activity" sat under its own axis, so the two measures had
# inconsistent attachment; the axis row now carries a short "log-gap" under its own axis
# and the definition moved down here.
C_DEF_T = C_AXLAB_T + 2 * LN8 + 0.14     # c: what the log-gap is, and how many clear zero
C_ORACLE_T = C_DEF_T + 5 * LN8 + 0.14    # c: the oracle and the scaffold, in one block
FOOT_T = max(B_T + B_H, C_ORACLE_T + 3 * LN8) + 0.16
H = FOOT_T + 1 * LN8 + 0.07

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
# Round 6 brings the ceiling down again, and the words came out of two places the review
# named: the footer, which argued the selection question in 38 words and now states it in
# 16, and the two provenance statements, which merged into one block. Nothing honest left
# the page -- all nine REQUIRED strings below still render.
WORD_MAX, WORD_MIN = 262, 210
REQUIRED = [
    "Zebrahub",                 # the checkpoint; the FILE NAMES say daniocell and are wrong
    "ε = 0.01",                 # the epsilon, which is 0, 0.01 or 0.1 across the SI set
    "natural log",
    "chr4", "EBFP",             # the scaffold, which sets the scale of T
    "inferred",                 # ...and nothing in the frozen inputs writes it down
    "not a specificity test",   # clearing a mean is not specificity
    "model predictions",        # these are not measurements
    "UNVERIFIED",               # the block the author is asked to check
]
# "at most" left this list in round 5 with the string it guarded. It pinned the parenthesis
# "(the other 2 have MHB z at most 2.05)" in the footer, which the review read as the
# densest clause in the densest block, and panel a already shows the same fact in a form a
# reader can use: it prints each region's TOP-RANKED cell type, so MHB being top for exactly
# two of the four is visible rather than argued. The two bounds, and the point that 2.05
# sits just above the z >= 2.0 threshold, are in the caption. "inferred" takes its place and
# guards a commitment nothing else on this list did: the scaffold was not read anywhere.


def _count(s):
    TEXTS.append(str(s))
    WORDS.append(len([t for t in str(s).replace("\n", " ").split(" ") if t]))
    return s


# Round 1 was hand-wrapped against an estimated character width and six blocks ran off
# their column, which only the rendered PNG showed. Every string below is MEASURED after
# the draw and asserted inside its column, so a bad wrap fails the build instead of
# needing an eye. L_LIM is the left column's right edge, R_LIM the page's.
L_LIM, R_LIM = L_X + L_W, W - 0.12
_BOXED: list = []
# Panel a's region rows are a three-column table set at two sizes, so a column that grows
# collides with its neighbour instead of running off the page, and the width guard above
# would not see it.  Each adjacent pair is registered here and the gap is asserted.
_PAIRS: list = []


def _guard(artist, wide):
    _BOXED.append((artist, wide))
    return artist


def ftx(x_in, y_in, s, wide=False, **kw):
    """Figure text placed in inches from the TOP-left."""
    # The default is BODY, not SMALL. Round 5's review found the strings carrying the
    # scientific qualification sitting at the 6 pt floor because that was the default, and
    # round 6 took the last two 6 pt strings (the scale-bar units) up to 8 pt as well.
    # A string added later without an explicit size must not silently land on the floor.
    kw.setdefault("fontsize", BODY)
    kw.setdefault("color", INK)
    kw.setdefault("va", "top")
    return _guard(fig.text(x_in / W, 1 - y_in / H, _count(s), **kw), wide)


def atx(ax, x, y, s, wide=False, **kw):
    """Axes text, counted against the prose budget and measured against its column."""
    kw.setdefault("fontsize", BODY)          # BODY, not SMALL; see ftx
    kw.setdefault("color", INK)
    return _guard(ax.text(x, y, _count(s), **kw), wide)


def check_widths():
    """Assert every guarded string renders inside its column. Can fail; has failed."""
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    over = []
    for art, wide in _BOXED:
        bb = art.get_window_extent(r)
        x0, x1 = bb.x0 / fig.dpi, bb.x1 / fig.dpi
        # Which column a string belongs to is read from where it STARTS, so the threshold
        # has to track R_X. It was a literal 3.5 while R_X was 3.74; R_X moved to 3.58 this
        # round and panel c's row labels began failing against the LEFT column's limit.
        lim = R_LIM if (wide or x0 > (L_LIM + R_X) / 2) else L_LIM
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
    return len(_BOXED)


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


def head(letter, x, y, title, sub):
    """Panel letter, a title that states the FINDING, and a quiet subtitle under it.

    The subtitle carries the n, the scope and the units, so it is set at the same size as
    the title and separated from it by tone. Round 4 set it 2 pt smaller in a pale grey and
    the review could not read it at 170 mm.
    """
    panel_letter(fig, letter, x=(x - 0.20) / W, y=1 - y / H)
    ftx(x, y, title, fontsize=BODY, color=INK, linespacing=1.32)
    ftx(x, y + 0.168 + 0.148 * title.count("\n"), sub, fontsize=BODY, color=SUB)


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
# The subtitle no longer says "33 ... one square each": the three row labels below it name
# their own counts and those counts sum to 33, so the subtitle would be restating the marks.
# What it has to carry is the scope of the search, which nothing else on the page gives.
# "overlap", not "match". One verb for one relation, in the title, the column header and
# the conclusion below, and it is the relation that was measured. "Match" and "recovered"
# both invite the reading panel b exists to refuse: that a returned region carries the
# curated fragment's coordinates. None does.
head("a", L_X, 0.20, "4 regions returned at pax2a; 2 overlap a curated fragment",
     f"ATAC peaks within {KB_WINDOW} kb of the pax2a TSS")

# Each peak is drawn once, and the partition carries the filter. Round 3 drew all 33 on
# ONE row with three evenly spaced label slots, and the review measured the consequence:
# 28 squares and 1 square need the same label width, so spacing the LABELS spread the
# MARKS and left about 18 mm of empty paper before the four accent squares. Emptiness that
# wide reads as a break in the partition and encodes nothing.
# Stacking the three groups removes it. Every group now starts at the same left edge, its
# label sits beside its own squares in a shared label column, and the three rows are one
# 8 pt line apart, so the block is 33 squares deep in one glance and nothing is adrift.
ax = ax_at(fig, L_X, A1_T, L_W, A1_H)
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
    x_lab = squares(ax, n, 0.0, y, PITCH, SIDE, L_W, A1_H, col, gap=SQ_GAP) + LAB_PAD
    # Tightened from L_W/2 in round 6. The bound is set just under the width the round-5
    # tally had (1.40 in), so the narrowing the review asked for cannot silently come back.
    assert x_lab < 0.44 * L_W, (word, x_lab)
    atx(ax, x_lab / L_W, y, f"{n} {word}", va="center", fontsize=BODY, color=lab_col)
ftx(L_X, A_ZERO_T, "Distance and peak-z filters dropped none.",
    fontsize=BODY, color=SUB)

# One y unit is one 6 pt text line, so nothing can be placed closer than a line apart.
ax = ax_at(fig, L_X, A2_T, L_W, A2_H)
BAR_IN = 0.70                                     # inches given to the widest region
BPI = max(r["length"] for r in regions) / BAR_IN  # bp per inch
ax.set_xlim(0, L_W * BPI)
ax.set_ylim(A2_H / LINE, 0)
# Round 2 carried the curated match in the bar's FILL and panel b uses an open rectangle
# for a curated fragment, so the same visual form meant two things. The fill distinction is
# dropped: all four bars are the accent, because all four are pax2a material the search
# returned, and a named column says which carry a curated counterpart.
X_DIST, X_CELL, X_CUR = 1.12 * BPI, 1.20 * BPI, 2.42 * BPI
# The bars are peak widths on a shared bp scale, which the 500 bp rule below them fixes.
# Without this header a reader has no name for what the bar length is. The headers and the
# distances are 8 pt: they name the columns a reader has to read to use the table, and at
# 6 pt grey the review could not read them against the 8 pt rows they head.
atx(ax, 0, 0.45, "ATAC peak", va="center", fontsize=BODY, color=SUB)
atx(ax, X_DIST, 0.45, "to TSS", ha="right", va="center", fontsize=BODY, color=SUB)
# "top cell type, z", not "top-ranked cell type, z". The longer header measured 1.096 in
# against cells 1.086 in wide, so it was the widest thing in its own column and it left no
# room for the column beside it; "top" already means highest z, which is what the cells
# print. The cells are unchanged. Headers name a column; they do not have to restate it.
_h2 = atx(ax, X_CELL, 0.45, "top cell type, z", va="center", fontsize=BODY, color=SUB)
# "curated overlap" is wider than the column's cells ("enh_008", "none") and left-aligning
# it ran it 1.9 mm off the column -- the width guard caught that, which is what it is for.
# The header is CENTRED over its own cells instead of the bars being shrunk to make room:
# the bars encode a measured length and the review asked for them to carry more weight,
# not less. The centre is the cells' left edge plus half the widest cell.
_h3 = atx(ax, X_CUR + 0.18 * BPI, 0.45, "curated overlap", ha="center", va="center",
          fontsize=BODY, color=SUB)
_PAIRS.append((_h2, _h3, 0.04))
for k, r in enumerate(sorted(regions, key=lambda r: -r["dist"])):
    hit, y = r["match"] != "None", 1.65 + 1.35 * k
    # 0.64 of a line, not 0.52. The review asked for the four returned regions to carry
    # more visual weight than the 33-square tally above them; the bars are the only mark in
    # this panel that encodes a measured length, so the weight goes there.
    ax.add_patch(Rectangle((0, y - 0.32), r["length"], 0.64,
                           facecolor=ACC, edgecolor="none"))
    atx(ax, X_DIST, y, f"{r['dist']/1000:.1f} kb", ha="right", va="center",
        fontsize=BODY, color=INK)
    # The top-ranked cell type is not decoration: it is the evidence for which two regions
    # panel c scores, and it is why the two unmatched regions were returned at all.
    _c = atx(ax, X_CELL, y, f"{cell(r['top1_cell'])} z {r['top1_z']:.2f}",
             va="center", fontsize=BODY, color=INK)
    # Name the candidate here too, so one string identifies the same molecule in a, b
    # and c and a reader never has to match coordinates across panels.
    _L = next((L for L in lanes if L["reg"]["peak_id"] == r["peak_id"]), None)
    assert (_L is not None) == hit
    # "none", not "no match": the column is headed "curated match", so the cell only has to
    # say the slot is empty, and "no match" repeats the header in every empty cell.
    _m = atx(ax, X_CUR, y, _L["cand_id"].replace("mhb_16hpf_", "") if hit else "none",
             va="center", fontsize=BODY, color=ACC if hit else MUTED)
    _PAIRS.append((_c, _m, 0.05))
_sb = 1.65 + 1.35 * len(regions) + 0.25
ax.plot([0, 500], [_sb, _sb], color=INK, lw=0.9, solid_capstyle="butt")
# Round 6: 8 pt in the main neutral, not 6 pt in a pale grey. The house rule allows a unit
# at the floor, but the review measured the two scale-bar labels as the weakest type on the
# page while they are what gives every bar length in a and b its magnitude. Both columns
# had the room. No 6 pt string is left on the figure except agstyle's tick labels.
atx(ax, 620, _sb, "500 bp", va="center", fontsize=BODY, color=INK)

ftx(L_X, A_NOTE_T,
    # ONE kind of thing under panel a: the two recovery denominators. Round 3 put a second
    # sentence here about which regions panel c scores, which is a statement about the
    # cohort, and the same subject was argued again in the footer. All of it is in the
    # footer now, so a reader meets the selection question once instead of twice.
    # The reason the two unmatched regions were returned at all -- the peak filter ranks on
    # a maximum z over 31 cell types, not on an MHB z -- is in the caption. The top-ranked
    # cell type column above shows the consequence, which is what a reader needs here.
    # NOT "precision". The frozen inputs establish agreement with a curated reference set;
    # they do not establish that the 2 unmatched regions are false positives. They may be
    # real enhancers nobody curated. "Overlap" says only what was measured.
    # NOT "recovered" either, which is the round-6 change. The review read "2 of 2 curated
    # fragments recovered" as a claim about COORDINATES, and panel b's own title -- the
    # windows land 53 and 20 bp off -- is the refusal of that reading. One verb, "overlap",
    # now carries the relation in the title, the column header and here.
    # One sentence, both denominators, no repeated subject. The two-line version said
    # "returned regions" twice to carry 4 words that the single sentence carries in 0.
    f"{len(matched)} of {N_RET} returned regions overlap "
    f"{len(matched)} of {len(jac)} curated fragments.",
    fontsize=BODY, linespacing=1.5)

# --------------------------------------------------------------- panel b ---
head("b", L_X, B_TITLE_T,
     "Windows land 53 and 20 bp off the curated fragments",
     "danRer11 chr13; window and fragment both 500 bp")

ax = ax_at(fig, L_X, B_T, L_W, B_H)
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
LANE_IN = 2.35
LANE_BP = max(max(L["reg"]["end"], L["win"][1], L["cur"][1]) - L["reg"]["start"]
              for L in lanes)
assert 800 < LANE_BP < 1200, LANE_BP      # a lane holds one peak; this is its width in bp
BPL = LANE_BP / LANE_IN                           # bp per inch inside a lane
ax.set_xlim(-40, L_W * BPL)
ax.set_ylim(B_H / LINE, 0)
ROWC = {"peak": QUIET, "win": ACC, "cur": INK}
LABC = {"peak": MUTED, "win": ACC, "cur": INK}
for li, Ln in enumerate(lanes):
    # 6.4 lines of lane pitch, not 5.3: the offset annotation moved from 6 pt to 8 pt and
    # at the old pitch its descender sat on the next lane's header. The extra height was
    # dead space -- the right column sets the figure height -- so it costs nothing.
    # The lane pitch sets the panel height, not the other way round. Round 6 gave panel b
    # the height the right column's reordering freed, as lane separation rather than as
    # paper between the panel and the footer, and the page is still shorter than round 5's.
    base, o = 0.45 + li * LANE_PITCH, Ln["reg"]["start"]
    kind = "distal intergenic" if Ln["reg"]["ptype"] == "intergenic" else "proximal promoter"
    atx(ax, 0, base, f"{kind}     Jaccard {Ln['jac']:.3f}", va="center", fontsize=BODY)
    # The window carries the name c prints for it, on the mark itself: that is the whole
    # link between the two panels, and a reader should not have to match coordinates.
    # "ATAC peak", not "accessible ATAC peak": panel a's table heads the same bar with
    # the same two words, and one object carrying two names across two panels is a name
    # the reader has to reconcile. The subtitle of a already says the peaks are accessible.
    # The bar is named by the candidate id alone -- the same string a and c use -- so one
    # identifier follows one molecule across all three panels. The subtitle says the blue
    # bar is the window, so the id does not have to.
    rows = [("peak", Ln["reg"]["start"], Ln["reg"]["end"], "ATAC peak"),
            ("win", Ln["win"][0], Ln["win"][1], Ln["cand_id"].replace("mhb_16hpf_", "")),
            ("cur", Ln["cur"][0], Ln["cur"][1], "curated")]
    for ri, (key, s, e, lab) in enumerate(rows):
        y, filled = base + 1.0 + ri, key != "cur"
        ax.add_patch(Rectangle((s - o, y - 0.35), e - s, 0.70,
                               facecolor=ROWC[key] if filled else "white",
                               edgecolor="none" if filled else INK, linewidth=0.7))
        # Every mark is named in BOTH lanes. Round 2 named the grey peak only in the upper
        # lane and the lower grey bar was left for the reader to infer.
        atx(ax, (LANE_IN + 0.10) * BPL, y, lab, va="center", fontsize=BODY,
            color=LABC[key])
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
    assert Ln["offset"] < 0                      # if a window ever starts later, say so
    atx(ax, max(ws, cs) + 0.05 * BPL, base + 4.15,
        f"window starts {abs(Ln['offset'])} bp earlier", ha="left", va="center",
        fontsize=BODY)
# The scale bar sits SB_CLEAR lines under the last lane's offset annotation, which is what
# B_ROWS reserved for it. Asserting that here means the two cannot drift apart again.
_sb_b = 0.45 + LANE_PITCH * (len(lanes) - 1) + 4.15 + SB_CLEAR
assert abs(_sb_b - (B_H / LINE - 0.55)) < 1e-9, (_sb_b, B_H / LINE)
ax.plot([0, 100], [_sb_b] * 2, color=INK, lw=0.9, solid_capstyle="butt")
atx(ax, 130, _sb_b, "100 bp", va="center", fontsize=BODY, color=INK)

# --------------------------------------------------------------- panel c ---
_r8, _r9 = (next(L for L in lanes if L["cand_id"].endswith(s)) for s in ("008", "009"))
# The title states what a reader should conclude, not which variable is plotted. Round 2
# gave the two numbers and left the reading to the viewer, and the review read the panel as
# a blanket claim that neither recovered window clears background. One of them does.
# The two values are NOT in the title: both are printed beside their own points, and a
# title that repeats them spends the figure's most prominent line on information the marks
# already carry. "predicted" is in the title because the title is what a reader takes away
# at print size, and its evidential status cannot sit only in a note below the axes.
# "just above", not "above". The margin is +0.0189 against a range that runs to -0.9, and
# round 4 measured it on the page at about 0.4 mm from the zero rule. A title that says
# "above" lets a reader carry away a separation the data do not contain; the word that
# describes what is drawn is the word that goes in the title.
# Round 6: "One pax2a window from b", not "One recovered window". The two blue rows are
# identified by where they came from, which panel b labels with the same two strings, and
# the figure no longer uses a verb that implies coordinate recovery anywhere.
head("c", R_X, 0.20,
     "One pax2a window from b is predicted just above\n"
     "mean background, the other below",
     # The two ranks are not printed: the rows are sorted by log-gap, so a row's rank is
     # its position and printing it would spend words on what the order already says.
     # "blue = b's windows" is gone too. The two blue rows are NAMED pax2a enh_008 and
     # enh_009, and panel b labels its blue bars with the same two strings, so the
     # identifier already carries the link and the colour only reinforces it.
     f"14 designs, {cand.anchor_gene.nunique()} anchor genes, sorted by log-gap")

# NOTHING SITS BETWEEN THE SUBTITLE AND THE PLOT. Round 5 put the two counts and the
# specificity limit here, three lines of prose above the evidence, and the round-5 review
# measured the result: the panel's argument had to be assembled by reading before any mark
# was reached. The counts are not gone -- they are below the plot with the statistic they
# count, where a reader meets them after seeing the dots they describe.
# LBL_W has to hold the longest row name at 8 pt plus the axis pad, or the names hang off
# the left edge of panel c into the gutter. "lmx1ba prom_013" measures 0.877 in rendered,
# which is the number that sets this; an estimate from character counts set it 0.06 short
# and the width guard caught it.
LBL_W, GAP_W, T_W = 0.98, 0.20, 0.70
g_x = R_X + LBL_W
g_w = R_W - LBL_W - GAP_W - T_W
t_x = g_x + g_w + GAP_W
axg = ax_at(fig, g_x, C_T, g_w, C_H, frame=True)
axt = ax_at(fig, t_x, C_T, T_W, C_H, frame=True)
axt.patch.set_visible(False)        # let the row guides drawn in axg show through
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
axg.set_xlim(GX0, GX1)

# One guide per row, carried across the gap into the activity column, so a dot on the right
# can be read back to its name on the left. Subordinate to every data mark.
GUIDE_R = GX0 + (t_x + T_W - g_x) / g_w * (GX1 - GX0)
for k in range(len(cand)):
    axg.plot([GX0, GUIDE_R], [k, k], color=GREY["faint"], lw=0.3, zorder=0,
             clip_on=False, solid_capstyle="butt")

# The zero rule sits ABOVE the markers, not under them. enh_009's log-gap is +0.0189,
# which is 0.4 mm from zero at this scale and smaller than the marker: with the rule
# hidden behind the dot the dot reads as centred ON zero, and which side it falls is the
# whole claim. With the rule on top it visibly cuts the dot off-centre. The scale is NOT
# expanded to make the margin look larger -- the margin really is that small.
#
# Round 4 measured that cut: at this scale +0.0189 is 1.22 pt from the rule, a 3.6 pt
# marker has a 1.80 pt radius, and MS_DOT is set so the rule crosses past 80% of the
# radius instead of round 3's 68%. Round 5 keeps the measurement and demotes what it
# proves. 0.43 mm of displacement is a hint, not a sign a reader can rely on in print, and
# an assert about a radius ratio cannot make it one. The DEPENDABLE sign cue is the signed
# value printed beside the dot, and that string now carries a white halo so it stays
# readable wherever it falls. The geometry supports the number; it does not replace it.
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
    short = r.candidate_id.replace("mhb_16hpf_", "")
    atx(axg, -0.055, k, f"{r.anchor_gene} {short}",
        transform=axg.get_yaxis_transform(), ha="right", va="center",
        fontsize=BODY, color=ACC if marked else INK)
    # ONLY the two recovered windows print a value. Round 3 also printed the three other
    # positives, and at 170 mm four decimals on four near-coincident dots cost attention
    # that the recovery claim needed: +0.0189 against +0.0187 is a distinction a reader of
    # THIS figure never has to make. The count above zero is stated in words above the
    # panel instead, and the two rows the figure argues about keep their exact values.
    if marked:
        # 8 pt with a white halo. This string, not the dot's position, is what tells a
        # reader which side of the mean background enh_009 falls on, so it is set at the
        # size the rest of the figure's readable text uses and it is not allowed to sit
        # under a row guide or the zero rule.
        _a = axg.annotate(_count(sgn(r.decima_log_gap)),
                          (r.decima_log_gap + (0.042 if r.decima_log_gap > 0 else -0.042),
                           k),
                          ha="left" if r.decima_log_gap > 0 else "right", va="center",
                          fontsize=BODY, color=ACC, zorder=6, path_effects=HALO)
        _guard(_a, True)

# NO tick above zero. A tick at 0.2 was tried and removed after looking at the render: the
# activity axis starts 5 mm to the right and its first tick is 0.0, so "0.2  0.0  0.1  0.2"
# ran together as one tick row and a reader had to find the break between two scales. The
# 0.0 and -0.4 ticks already set 0.4 units of spacing, which is what the positive side
# needs to be read against, and the one positive value the figure argues about is printed.
axg.set_xticks([-0.8, -0.4, 0.0])
axt.set_xlim(0, 0.235)
axt.set_xticks([0, 0.1, 0.2])
axt.tick_params(axis="x", pad=1.4)
# EACH AXIS IS NAMED UNDER ITSELF. Round 5 hung the whole definition -- name, equation,
# epsilon and background -- flush at R_X, which put it under the row-name column well left
# of the axis it describes, while "T, predicted MHB activity" sat directly under its own
# axis. The review measured that inconsistency. The two axes now carry matching short
# titles at their own left edges, and the definition is a separate note below both.
_axl = ftx(g_x, C_AXLAB_T, "log-gap", fontsize=BODY)
_PAIRS.append((_axl,
               ftx(t_x, C_AXLAB_T, "T, predicted\nMHB activity",
                   wide=True, fontsize=BODY, linespacing=1.5), 0.10))

# ONE note for the statistic: what it is, what B is, and how many designs clear it. The
# counts moved here from above the plot, so a reader meets the dots first and the number
# that summarises them second, and both counts keep their own denominator in full.
# The epsilon is here because it is 0 in SI-X3, 0.01 here and in SI-06, and 0.1 in
# SI-01/02/03/05/X1/X2: a log-gap is not comparable across the SI set without it.
ftx(R_X, C_DEF_T,
    "ln(T + ε) − ln(B + ε), natural log, ε = 0.01.\n"
    f"B = mean of {int(bkg.sum())} background heads.\n"
    # Both counts keep their own denominator. Round 4's failure was "3 of 14 the
    # non-neural 17", which dropped the verb and the noun; "against the 17 non-neural
    # heads" keeps both, so the second count still names the background set it used.
    f"{N_POS} of {len(cand)} designs clear that mean, {N_POS_NON} of {len(cand)} "
    f"against\nthe {int(non.sum())} non-neural heads alone. Clearing a mean is\n"
    "not a specificity test.",
    wide=True, fontsize=BODY, linespacing=1.5)

# ONE block for provenance, not two. Round 5 split the oracle and the scaffold into two
# two-line statements, and the review counted them among the six separate text blocks
# wrapped around this plot. They are one kind of thing -- what produced these numbers and
# in what context -- so they are one block, and every qualification survives the merge:
# the checkpoint's name, that the values are predictions, the scaffold, and that it was
# inferred rather than recorded. The file names say daniocell and the contents are
# Zebrahub, so the checkpoint can never be cited from the file names; that correction and
# the literal insertion_site: null are in the caption.
ftx(R_X, C_ORACLE_T,
    "Zebrahub Decima at 16 hpf; model predictions,\n"
    "not measurements. Legacy chr4+EBFP scaffold,\n"
    "inferred: T is not comparable across SI panels.",
    fontsize=BODY, linespacing=1.5)

# ---------------------------------------------------------------- footer ---
# ONE block for everything about which designs panel c scores, and the LIMITATION opens
# it. Round 3 opened with "UNVERIFIED: ... for the author to check", which the review read
# as an unresolved production instruction rather than as a scientific limit, and it argued
# half the same point under panel a. The UNVERIFIED flag stays, because the author asked
# for unverified material to be visible on the figure rather than only in a report; the
# production phrasing goes, because the flag alone already names what is unchecked.
# Round 5 drops the parenthesis "(the other 2 have MHB z at most 2.05)". It was the densest
# clause in the densest block, it needed its own sentence to explain which z it bounded,
# and panel a already shows the same fact in a form a reader can use: every returned region
# prints its TOP-RANKED cell type, so "MHB is top for exactly two of the four" is on the
# page as evidence rather than as an assertion. The bound, and the point that 2.05 sits
# just above the z >= 2.0 threshold the search used, are in the caption.
# Round 6 cuts this from 38 words over two full-width lines to 16 on one, which is the
# review's own suggested fix. The argument it spelled out is now carried by the statement
# itself: if two rules pick the same regions, these inputs cannot say which applied. The
# bounds, the empty v3_top1_celltype column and the her5 design below the z threshold are
# in the caption and in verification.json. The UNVERIFIED flag stays and opens the line,
# because the author asked for unverified material to be visible on the figure.
ftx(L_X, FOOT_T,
    f"Cohort selection UNVERIFIED: at pax2a, MHB-top status and curated overlap pick the "
    f"same {len(matched)} regions.",
    wide=True, fontsize=BODY)

# ===========================================================================
# 3. Write
# ===========================================================================

N_WORDS = sum(WORDS)
assert WORD_MIN <= N_WORDS <= WORD_MAX, N_WORDS
_ALL = " ".join(TEXTS).replace("\n", " ")
_missing = [t for t in REQUIRED if t not in _ALL]
assert not _missing, _missing
N_BOXED = check_widths()

paths = save_all(fig, OUT)
(HERE / "verification.json").write_text(json.dumps({
    "font_resolved": FONT,
    "figure_mm": [round(W * 25.4, 1), round(H * 25.4, 1)],
    "on_figure_words": N_WORDS,
    "on_figure_required_strings": REQUIRED,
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
      f"(max {WORD_MAX})   strings={N_BOXED}")
print(f"funnel {N_TOTAL} -> {N_RET}; {len(matched)}/{N_RET} returned regions overlap "
      f"{len(matched)}/{len(jac)} curated fragments, neither exactly;  "
      f"log-gap eps={EPS} natural log;  {N_POS}/{len(cand)} above mean background")
print(f"panel c selection UNVERIFIED: top1 MHB z {[round(z,2) for z in MHB_IN]} "
      f"against bounds {[round(z,2) for z in MHB_OUT]}; confounded with curated overlap")
print(f"cohort min v3 z = {Z_MIN_COHORT:.3f}; {N_SUB2} design(s) below the z >= 2.0 "
      "threshold the pax2a search used")
for k, v in paths.items():
    print(f"  wrote {v}")
