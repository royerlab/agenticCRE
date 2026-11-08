"""SI-X3 -- temporal cross-checkpoint check on the real pIGLET14a reporter.

Replots 30 recorded DanioCell predictions for three notochord designs. No model
inference, no QC score, no lead recommendation. Every number printed on the page
is re-derived here from the frozen CSV, from the agenticCRE stage vocabulary, or
from the construct registry the scoring run itself called, so the figure cannot
drift from its inputs.

What this build changes, and why
--------------------------------
1.  THE HEADLINE IS OPERATIONAL.  It used to say the designs "hold their
    specificity" and then "lose it".  Neither panel defines those two states and
    the data does not support them: ln(T/B) is positive in all thirty rows and
    its minimum is 0.465.  The headline now quotes the quantity at its two named
    bins and says it stays above zero, and ``findings`` derives and asserts both
    ranges and the sign.

2.  THE EPSILON AND THE SCAFFOLD ARE STATED, AND SO IS WHAT IS NOT MEASURED.
    Every log-gap here is ln(T/B) at epsilon = 0 and the footer says so, with the
    0.92 ln-unit shift to the pipeline default and the prohibition that follows.
    The ten-fold difference against the legacy chr4+EBFP scaffold is marked
    "(not measured here)", because it comes from other SI items and not from
    this table.  One limitation stays unresolved and stays on the page in
    vermillion under the heading MEMBERSHIP: the table records cell-type counts,
    never membership, so every background mean and burden averages an unknown
    set and the decomposition is exact for aggregates only.

3.  THE PAGE COUNTS ITS OWN WORDS, AND THE CEILING ONLY FALLS.  Every visible
    string is counted at build time and the eight largest are printed before the
    assert fires.  The ceiling went 400 -> 372 -> 364 -> 361 across review rounds
    and a later round may spend only words it frees.  What the page gave back
    went into the plots: b 1.26 -> 1.34 in, c 0.68 -> 0.76, d 0.98 -> 1.06,
    e 0.30 -> 0.44, and c's bars from 0.300 to 0.395 of their box.

4.  TEXT A READER MUST READ IS 8 PT IN THE BODY COLOUR.  Two review rounds named
    pale type carrying interpretation.  GREY is now reserved for marks that
    belong to a grey thing: the background series' own label, the unrun-bin
    labels and the strip's "not to scale" note.

Regenerate:  <litemind_env>/bin/python build.py
"""
from __future__ import annotations

import importlib.util
import re
import sys
import textwrap
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HARNESS = str(Path(__file__).resolve().parents[2] / "manuscript-figs" / "harness")
sys.path.insert(0, HARNESS)
from agstyle import (  # noqa: E402
    apply, ax_at, tint, width_in, save_all, panel_letter,
    WONG, GREY, STRUCT, BODY, SMALL, TINY, tidy, EMPH_CHAIN,
)

HERE = Path(__file__).resolve().parent
CSV = HERE / "data" / "noto_temporal_daniocell.csv"
#: Where the renders land. Unset, they stay in this tree under ``_render/``, mirroring the
#: manuscript layout; the installer sets AGCRE_MS_ROOT to a manuscript checkout. Nothing
#: writes into the manuscript repo by default.
import os  # noqa: E402
_MS_ROOT = Path(os.environ.get("AGCRE_MS_ROOT",
                               Path(__file__).resolve().parents[1] / "_render"))
OUT = _MS_ROOT / "supp_figures/Fig1_agent-architecture/FigS_real_scaffold_temporal/SI-X3"

AGCRE = Path("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE")
VOCAB = AGCRE / "src/agenticcre/data/stage_vocabularies.py"
SCORER = AGCRE / "analysis/scaffold-campaigns/noto_temporal_daniocell.py"
CONSTRUCTS = AGCRE / "configs/constructs.yaml"
SEQDATA = AGCRE / "data"

#: The one accent. Everything that is a designed sequence takes it; nothing else does.
ACC = WONG["blue"]
#: The three designs are separated by line style, not by hue, because the claim is
#: that they AGREE. A second and third hue would assert they are three arguments.
STYLE = {"random_seed_42": "-", "noto_v2": "--", "foxa2": ":"}
LABEL = {
    "NOTO_v2_ISM_random_seed_42": "random_seed_42",
    "NOTO_v2_ISM_NOTO16_C02_noto_v2": "noto_v2",
    "NOTO_v2_ISM_NOTO16_C03_foxa2": "foxa2",
}
#: What the panels PRINT beside each curve. The full identifiers do not fit in the
#: label gutter without taking a quarter of the page width from the plots, so the
#: caption carries them in full and the panels carry the distinguishing part.
SHORT_NAME = {"random_seed_42": "seed_42", "noto_v2": "noto_v2", "foxa2": "foxa2"}
EPS_CANON = 0.1          # the pipeline's canonical log-gap epsilon
EPS_CSV = 0.0            # what this CSV's log_gap column actually used

#: The shared stage axis, declared ONCE.
#:
#: Panels b, d and e are categorical axes over the fourteen DanioCell bins; panel c is a
#: 0-1 axes placed in the same box, and its bars start on the same transition rule.  Round 2
#: measured that rule 2 mm to the right in c, and the cause was arithmetic: c mapped the bin
#: index with ``(i + 0.5 + 0.7) / 14`` while the other three run from -0.7 to 13.7, a span of
#: 14.4.  Both now go through :func:`stage_frac`, and ``main`` asserts the rule lands at the
#: same figure x in b and in c, so the alignment is checked rather than promised.
X_LO, X_HI_PAD = -0.7, -0.3


def stage_span(names):
    """The x limits every panel over the stage axis uses."""
    return X_LO, len(names) + X_HI_PAD


def stage_frac(names, x):
    """Data x on the stage axis, as a fraction of the shared panel box."""
    lo, hi = stage_span(names)
    return (x - lo) / (hi - lo)


# ---------------------------------------------------------------------------
# Provenance.  Read from the files the scoring run used, asserted every build.
# ---------------------------------------------------------------------------

def load_vocabulary():
    """Read the checkpoint stage axes from agenticCRE rather than retyping them.

    Retyping is how "DanioCell has ten stage bins" got written down: ten is what
    this RUN covers, fourteen is what the checkpoint has.  Reading the module
    makes that distinction impossible to lose.
    """
    assert VOCAB.exists(), f"stage vocabulary not found at {VOCAB}"
    spec = importlib.util.spec_from_file_location("_agvocab", VOCAB)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    daniocell = [s.strip() for s in mod.DANIOCELL_STAGE_GROUPS]
    zebrahub = list(mod.ZEBRAHUB_DECIMA_TIMEPOINTS)
    assert len(daniocell) == 14, f"expected 14 DanioCell stage groups, got {len(daniocell)}"
    assert len(zebrahub) == 10, f"expected 10 Zebrahub timepoints, got {len(zebrahub)}"
    assert zebrahub[-1] == "10dpf" and daniocell[-1] == "120"
    axes = {k: mod.model_stage_axis(k) for k in
            ("zebrahub-decima-v2", "daniocell-decima-v3")}
    return dict(
        daniocell=daniocell, zebrahub=zebrahub,
        zh_heads=axes["zebrahub-decima-v2"]["n_heads"],
        dc_heads=axes["daniocell-decima-v3"]["n_heads"],
        zh_first=zebrahub[0], zh_last=zebrahub[-1],
        dc_first=daniocell[0], dc_last=daniocell[-1],
    )


def _fasta(path):
    """Minimal FASTA reader: the registry's own files, by record name."""
    assert path.exists(), f"construct sequence file not found at {path}"
    out, name = {}, None
    for line in path.read_text().splitlines():
        line = line.strip()
        if line.startswith(">"):
            name = line[1:].split()[0]
            out[name] = []
        elif name and line:
            out[name].append(line)
    return {k: "".join(v) for k, v in out.items()}


def load_construct():
    """Part lengths from the registry ``build_scaffold()`` reads.

    The version this replaces printed these lengths from the campaign README and
    carried an orange TO CHECK line saying so.  The scoring script calls
    ``agenticcre.construct.build_scaffold()``, which reads ``constructs.yaml``
    and ``data/*.fa``, so the construct that was actually placed in the model
    window is recoverable from the repository and does not have to be taken on
    the README's word.

    What is asserted is the DEFAULT SELECTION -- which promoter, which
    fluorescent protein, which site -- because that is the claim panel a makes.
    The lengths are then measured from the selected records, so a corrected
    sequence file moves the figure instead of contradicting it.
    """
    txt = CONSTRUCTS.read_text()
    blk = txt.split("\ndefaults:")[1]
    d = {}
    for key in ("fluorescent_protein", "insertion_site", "minimal_promoter",
                "transcript_leader"):
        m = re.search(rf'^\s+{key}:\s*"([^"]+)"', blk, re.M)
        assert m, f"{key} missing from the defaults block of {CONSTRUCTS}"
        d[key] = m.group(1)
    assert re.search(r"^\s+include_utr:\s*true", blk, re.M), \
        "the default construct no longer carries a polyA; panel a must change"
    assert d["fluorescent_protein"] == "mNeonGreen", d
    assert d["minimal_promoter"] == "beta_globin_min", d
    assert d["insertion_site"] == "pIGLET14a", d

    site = txt.split("\n  pIGLET14a:")[1].split("\n  pIGLET24b:")[0]
    chrom = re.search(r'chromosome:\s*"(\d+)"', site).group(1)
    pos = int(re.search(r"position:\s*(\d+)", site).group(1))

    fp = _fasta(SEQDATA / "fluorescent_proteins.fa")[d["fluorescent_protein"]]
    mp = _fasta(SEQDATA / "minimal_promoters.fa")[d["minimal_promoter"]]
    utr = _fasta(SEQDATA / "utr_sequences.fa")["SV40_polyA"]
    return dict(minp=len(mp), fp=len(fp), polya=len(utr),
                leader=len(d["transcript_leader"]),
                fp_name=d["fluorescent_protein"], site=d["insertion_site"],
                chrom=chrom, pos=pos)


def verify_scoring():
    """Re-read the generating script and assert what the figure says it did.

    Three of the four lines the earlier version carried under TO CHECK are
    answered here, from the script that produced the frozen CSV:

      target_mean   a MEAN over every track whose identity.super is notochord
                    in that stage bin, not a single head
      threshold     half of THAT BIN'S OWN target, which is why it moves
      16 hpf        the one optimisation stage; 24 and 48 hpf are stages the
                    temporal check was asked to report

    Each is a string match against the source, so a rewrite of the scoring
    script takes this figure down rather than leaving it asserting history.
    """
    assert SCORER.exists(), f"the generating script is not at {SCORER}"
    src = SCORER.read_text()
    flat = " ".join(src.split())
    checks = {
        'TARGET = "notochord"': "the target cell-type label",
        'ctcol = "identity.super"': "the cell-type column",
        'tmask = ((df[ctcol] == TARGET) & (df[tpcol] == st)).to_numpy()':
            "the target mask as every notochord track in the bin",
        'tmean = float(preds[tmask].mean())':
            "target_mean as a MEAN over those tracks",
        'bg = pd.DataFrame({"ct": df.loc[bmask, ctcol].to_numpy(), "a": preds[bmask]})'
        '.groupby("ct")["a"].mean()':
            "the background as a per-cell-type mean",
        'n50 = int((bg > 0.5 * tmean).sum())':
            "the burden threshold as half of that bin's own target",
        'n_celltypes_bg=n_bg': "the denominator as the count of those cell types",
        'REQUESTED = {"14-21": "16 hpf", "24-34": "24 hpf", "48-58": "48 hpf"}':
            "the requested-stage map",
        "were OPTIMIZED at 16 hpf on the Zebrahub":
            "16 hpf as the single optimisation stage",
        "we report ALL stages for context":
            "24 and 48 hpf as reporting requests rather than design targets",
    }
    for needle, what in checks.items():
        assert " ".join(needle.split()) in flat, \
            f"{SCORER.name} no longer shows {what}: {needle!r}"
    seqs = re.findall(r'"NOTO[^"]*":\s*"([ACGT]+)"', src)
    assert len(seqs) == 3, f"expected 3 designed sequences in {SCORER.name}, got {len(seqs)}"
    assert {len(s) for s in seqs} == {200}, sorted(len(s) for s in seqs)

    # EACH REQUESTED HOUR ACTUALLY FALLS INSIDE THE BIN IT IS MARKED AT.
    #
    # Panel b's key now says the filled triangle is the 16 hpf design stage "mapped
    # to this bin", which is a claim about two different stage vocabularies: 16 hpf
    # is a Zebrahub timepoint and 14-21 is a DanioCell bin. The scorer's REQUESTED
    # map is matched as a string above, which only proves the map was not edited.
    # This checks the arithmetic the key asserts, so a re-binned atlas moves the
    # triangle or takes the build down rather than leaving the key wrong.
    req = dict(re.findall(r'"(\d+-\d+)":\s*"(\d+) hpf"', src))
    assert len(req) == 3, req
    for binname, hour in req.items():
        lo, hi = (int(v) for v in binname.split("-"))
        assert lo <= int(hour) <= hi, (
            f"{hour} hpf does not fall inside the DanioCell bin {binname} it is marked at")
    return dict(cre_bp=200, design_stage="16 hpf", reported=("24 hpf", "48 hpf"),
                design_bin="14-21")


# ---------------------------------------------------------------------------
# Data.  Loaded, re-derived and asserted on every build.
# ---------------------------------------------------------------------------

def load_data(vocab):
    df = pd.read_csv(CSV)
    df["design"] = df.sequence.map(LABEL)

    # --- shape -------------------------------------------------------------
    assert len(df) == 30, f"expected 30 rows, got {len(df)}"
    assert df.design.notna().all(), f"unmapped sequence ids: {set(df.sequence) - set(LABEL)}"
    assert df.design.nunique() == 3 and df.stage.nunique() == 10
    assert not df.duplicated(["design", "stage"]).any()
    assert set(df.groupby("design").size()) == {10}

    # --- the fraction reconciles with its own counts ------------------------
    recomputed = (100 * df.n_above_50pct / df.n_celltypes_bg).round(1)
    assert np.allclose(df.frac_50pct, recomputed), "frac_50pct does not match its counts"
    assert (df.n_above_50pct <= df.n_celltypes_bg).all()

    # --- the denominator is a property of the BIN, not of the design --------
    per_bin = df.groupby("stage").n_celltypes_bg.nunique()
    assert (per_bin == 1).all(), f"denominator differs between designs in {list(per_bin[per_bin>1].index)}"

    # --- the x axis is ten of fourteen, and we name which four are absent ---
    present = [s for s in vocab["daniocell"] if s in set(df.stage)]
    absent = [s for s in vocab["daniocell"] if s not in set(df.stage)]
    assert len(present) == 10 and len(absent) == 4, (present, absent)
    assert set(df.stage) <= set(vocab["daniocell"]), (
        f"stage names not in the DanioCell vocabulary: {set(df.stage) - set(vocab['daniocell'])}")
    assert absent == ["3-4", "5-6", "72-82", "96-106"], absent

    # --- THE EPSILON.  Both halves must be able to fail. --------------------
    lg0 = np.log(df.target_mean / df.bg_mean)
    lg1 = np.log((df.target_mean + EPS_CANON) / (df.bg_mean + EPS_CANON))
    assert np.abs(df.log_gap - lg0).max() < 0.0025, (
        "the log_gap column is NOT ln(T/B) at epsilon = 0; recheck before drawing an epsilon")
    assert np.abs(df.log_gap - lg1).max() > 0.5, (
        "the log_gap column is indistinguishable from the epsilon = 0.1 definition; "
        "the epsilon annotation would then be unfounded")
    df["lg0"], df["lg1"] = lg0, lg1
    df["eps_shift"] = lg0 - lg1
    assert (df.eps_shift > 0).all(), "epsilon = 0.1 must shrink every gap here"

    # the floor explains itself: every row the epsilon moves most is a row that
    # sits wholly under it
    below = (df.target_mean < EPS_CANON) & (df.bg_mean < EPS_CANON)
    assert below.sum() == 6 and set(df.loc[below, "stage"]) == {"7-9", "10-12"}, (
        "rows under the epsilon floor are no longer exactly the two earliest bins")
    assert df.loc[below, "eps_shift"].min() > df.loc[~below, "eps_shift"].median()

    # --- the design request ------------------------------------------------
    req = df.dropna(subset=["requested"])
    assert set(req.requested) == {"16 hpf", "24 hpf", "48 hpf"} and len(req) == 9, (
        sorted(set(req.requested.dropna())), len(req))

    return df, present, absent


def findings(df, vocab, present, absent):
    """Derive every number the page prints.  Findings are printed, not asserted."""
    win = ["14-21", "24-34", "36-46", "48-58"]
    late = ["60-70", "84-94", "108-118", "120"]
    early = ["7-9", "10-12"]
    m = {k: df.stage.isin(v) for k, v in dict(window=win, late=late, early=early).items()}
    nbg = df.drop_duplicates("stage").set_index("stage").n_celltypes_bg
    f = dict(
        win=win, late=late, early=early,
        win_lo=df[m["window"]].frac_50pct.min(), win_hi=df[m["window"]].frac_50pct.max(),
        late_lo=df[m["late"]].frac_50pct.min(), late_hi=df[m["late"]].frac_50pct.max(),
        early_lo=df[m["early"]].frac_50pct.min(), early_hi=df[m["early"]].frac_50pct.max(),
        eps_max=df.eps_shift.max(), eps_med=df.eps_shift.median(),
        eps_early_lo=df[m["early"]].eps_shift.min(), eps_early_hi=df[m["early"]].eps_shift.max(),
        lg_win_lo=df[m["window"]].lg0.min(), lg_win_hi=df[m["window"]].lg0.max(),
        lg_late_lo=df[m["late"]].lg0.min(), lg_late_hi=df[m["late"]].lg0.max(),
        t_lo=df.target_mean.min(), t_hi=df.target_mean.max(),
        b_lo=df.bg_mean.min(), b_hi=df.bg_mean.max(),
        nbg_lo=int(nbg.min()), nbg_hi=int(nbg.max()),
        nbg_jump=nbg["14-21"] / nbg["10-12"],
        nbg_pair=(int(nbg["10-12"]), int(nbg["14-21"])),
        nbg_flat=(int(nbg["48-58"]), int(nbg["60-70"])),
        num_lo=int(df.n_above_50pct.min()), num_hi=int(df.n_above_50pct.max()),
        absent=absent, n_present=len(present), n_vocab=len(vocab["daniocell"]),
    )
    assert f["nbg_pair"][0] != f["nbg_pair"][1], (
        "e's title says d's burdens either side of 14-21 are fractions of different "
        "populations; the two denominators are now equal", f["nbg_pair"])

    # the peak bin of each design's target activity, derived not assumed
    f["peak_bins"] = sorted(df.loc[df.groupby("design").target_mean.idxmax(), "stage"].unique())
    assert f["peak_bins"] == ["48-58"], (
        "panel b's title names 48-58 as the peak for all three designs", f["peak_bins"])

    # WHERE THE BACKGROUND STOPS RISING. An earlier title said the background
    # "rises throughout", which the last bin makes false: every design peaks at
    # 108-118 and comes down at 120. Panel b's title no longer carries the
    # background at all, because c shows the two moves are not the same size and
    # a title naming both made them look equal. These asserts stay: the CAPTION
    # states the monotone rise and the peak bin, so the claim still has to be
    # true on every build, and it is now the caption that cannot outlive it.
    bg_peaks = sorted(df.loc[df.groupby("design").bg_mean.idxmax(), "stage"].unique())
    assert len(bg_peaks) == 1, ("the three backgrounds no longer peak in one bin", bg_peaks)
    f["bg_peak"] = bg_peaks[0]
    upto = present[: present.index(f["bg_peak"]) + 1]
    for design, g in df.groupby("design"):
        v = g.set_index("stage").loc[upto, "bg_mean"].values
        assert (np.diff(v) > 0).all(), (
            f"{design}'s background no longer rises at every step up to {f['bg_peak']}")
    assert f["bg_peak"] != present[-1], (
        "the background now peaks in the last bin, so 'to 108-118' says nothing")

    # WHY THE GAP CLOSES.  An independent review called the first version's claim
    # -- "the background rises, the target does not collapse" -- unsupported, and it
    # was right.  ln(gap) = ln(T) - ln(B), so the two moves decompose exactly, and
    # across 48-58 -> 60-70 the target carries three quarters of the loss.  Panel c
    # draws this per design; the numbers below are its bar lengths.
    A, B = "48-58", "60-70"
    rows, tr, br, share = {}, [], [], []
    for design, g in df.groupby("design"):
        g = g.set_index("stage")
        dT = np.log(g.target_mean[B] / g.target_mean[A])
        dB = np.log(g.bg_mean[B] / g.bg_mean[A])
        assert dT < 0 < dB, "the 60 hpf transition no longer falls target-down, background-up"
        assert abs((dT - dB) - (g.log_gap[B] - g.log_gap[A])) < 0.005, \
            "the decomposition does not reconcile with the recorded log_gap"
        rows[design] = dict(target=abs(dT), background=dB, lost=abs(dT) + dB,
                            share=100 * abs(dT) / (abs(dT) + dB))
        tr.append(np.exp(dT))
        br.append(np.exp(dB))
        share.append(rows[design]["share"])
    assert min(share) >= 75.0, (
        "c's title says the target's fall supplies three quarters of the lost ln(T/B); "
        "the smallest share is now below 75%", sorted(round(v, 1) for v in share))
    f.update(t_ratio=(min(tr), max(tr)), b_ratio=(min(br), max(br)),
             t_share=(min(share), max(share)), trans=(A, B), decomp=rows,
             lost_hi=max(r["lost"] for r in rows.values()))

    # THE CRITERION THE HEADLINE IS MEASURED ON.  Round 3 said the page claimed the
    # designs "hold" and then "lose" specificity while no panel defined either state,
    # and it was right: the quantity is continuous and it never changes sign.  What
    # the data supports is a WEAKENING of a preference that stays a preference, so the
    # headline now quotes ln(T/B) on both sides of the transition and says it stays
    # above zero.  Both halves are derived here and asserted, including the sign,
    # which is the half that makes "weakens" honest and "lost" false.
    f["lg_at"] = {s: (df.loc[df.stage == s, "lg0"].min(), df.loc[df.stage == s, "lg0"].max())
                  for s in (A, B)}
    assert f["lg_at"][A][0] > f["lg_at"][B][1], (
        "the two transition bins' ln(T/B) ranges now overlap, so the headline's "
        "'falls from X to Y' would be false", f["lg_at"])
    f["lg_min_all"] = df.lg0.min()
    assert f["lg_min_all"] > 0, (
        "ln(T/B) is no longer positive in every row, so the headline may not say the "
        "preference survives", df.loc[df.lg0 <= 0, ["sequence", "stage", "lg0"]])

    # WHICH off-targets.  Round 2 called the words "mostly RPE and pigment lineages"
    # an unsupported biological attribution.  It IS supported -- the frozen table
    # carries a `worst_offtarget` column -- but the panel asserted it without a
    # number, which is the same defect seen from the reader's side.  Counted here,
    # asserted here, and printed on the panel as a count.
    late_rows = df[df.stage.isin(f["late"])]
    assert len(late_rows) == 12
    top = late_rows.worst_offtarget.value_counts()
    f["late_worst"] = top.index[0]
    f["late_worst_n"] = int(top.iloc[0])
    pigment = late_rows.worst_offtarget.str.contains(
        "pigment|melano|xantho|irido", case=False, regex=True)
    f["late_pigment_n"] = int(pigment.sum())
    assert f["late_worst"] == "retinal pigmented epithelium", f["late_worst"]
    assert f["late_pigment_n"] == len(late_rows), (
        "a late worst off-target is no longer a pigment lineage, so the panel's "
        f"wording must change: {sorted(set(late_rows.loc[~pigment, 'worst_offtarget']))}")
    return f


# ---------------------------------------------------------------------------
# Drawing helpers
# ---------------------------------------------------------------------------

def fan(values, lo, hi, minsep):
    """Spread label positions so none collide, keeping their order.

    Two of the three designs end within 0.03 of a decade of each other, so their
    labels would overlap at their own heights. The fan moves them apart by the
    smallest amount that separates them and draws a leader back to the mark.
    """
    values = np.asarray(values, dtype=float)
    order = np.argsort(values)
    out = np.empty_like(values)
    cur = lo
    for i in order:                       # push up from the bottom
        cur = max(cur, values[i])
        out[i] = cur
        cur += minsep
    excess = out[order[-1]] - hi
    if excess > 0:                        # then push the whole stack back down
        cur = hi
        for i in order[::-1]:
            cur = min(cur, out[i])
            out[i] = cur
            cur -= minsep
    assert np.all(np.diff(out[order]) >= minsep - 1e-9), "label fan failed to separate"
    return out


def pretty(stage):
    """Bin names print with an en dash, the way every other range on the page does."""
    return stage.replace("-", "–")


def unit(timepoint):
    """``'10hpf'`` -> ``'10 hpf'``.  The checkpoint module closes the unit up.

    It parses rather than slices, so a timepoint the module writes some other way
    takes the build down instead of printing half of itself on the page.
    """
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(hpf|dpf)", timepoint)
    assert m, f"unparsed checkpoint timepoint {timepoint!r}"
    return f"{m.group(1)} {m.group(2)}"


#: A white mat for a label that sits over a construction rule.
#:
#: Four annotations inside b and d span the transition rule or an unrun-bin
#: hairline, and the rule printed straight through the letterforms: "off-target"
#: and "a pigment" each carried a dashed grey line through their x-height. The mat
#: is white on white paper and adds no tone of its own; it only decides which of
#: two marks owns the pixels where they cross, and the answer is the words.
MAT = dict(facecolor="white", edgecolor="none", pad=1.2)


def series(ax, xi, yv, style, colour, lw, **kw):
    """Draw one design's curve, measured segments saturated and gap spans pale.

    A line drawn at full weight straight across an unscored bin asserts a
    measurement that was never made.  Breaking it outright was the first fix and
    it turned 84-94, which sits between two unscored bins, into a lone dot.

    The version this replaces drew every gap span as a pale SOLID hairline, on
    the argument that a dotted gap would collide with foxa2's dotted identity.
    That reasoning is overruled: it cost the identity encoding of all three
    designs at exactly the bins where their trajectories converge, and the
    reviewer could not follow a design through the late stages.  A gap keeps its
    design's line style and is marked only by tone, so style means design and
    pale means "spans a bin that was not run", each one thing.

    THE TONE IS SET AGAINST THE CONSTRUCTION GUIDES, NOT BY EYE.  At tint 0.70 the
    pale grey background spans printed at level 201, five levels from the 196 of
    the unrun-bin hairlines, and round 2 reported that their dash patterns could
    not be told apart at 170 mm.  A gap span is DATA and a guide is chrome, so the
    gap moves toward its own colour (tint 0.42, level 161 for the grey series) and
    the guides move away from it (``GREY["band"]``, level 212).  The weights part
    them again: 0.9x the measured stroke against the 0.4 of every guide.
    """
    xi = list(xi)
    pale = tint(colour, 0.36)
    for (a, xa), (b, xb) in zip(enumerate(xi), enumerate(xi[1:], 1)):
        gap = xb != xa + 1
        ax.plot([xa, xb], [yv[a], yv[b]],
                linestyle=style,
                color=pale if gap else colour, lw=lw * (0.9 if gap else 1.0),
                zorder=kw.get("zorder", 3) - (1 if gap else 0), solid_capstyle="round")
    ax.plot(xi, yv, linestyle="none", **kw)


def text_overflow(fig, margin=0.08):
    """Name every text object whose box leaves the canvas.

    The first build ran four footer lines off the right edge, and nothing in the
    script knew.  This is the check that would have caught it, so it runs on
    every build and takes the figure down when it fires.
    """
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    W, H = fig.get_size_inches()
    bad = []
    for t in fig.findobj(matplotlib.text.Text):
        s = t.get_text().strip()
        if not s or not t.get_visible():
            continue
        try:
            bb = t.get_window_extent(renderer=r)
        except Exception:
            continue
        x0, x1 = bb.x0 / fig.dpi, bb.x1 / fig.dpi
        y0, y1 = bb.y0 / fig.dpi, bb.y1 / fig.dpi
        if x0 < -margin or x1 > W + margin or y0 < -margin or y1 > H + margin:
            bad.append(f"{s.splitlines()[0][:44]!r} at [{x0:.2f},{x1:.2f}]x[{y0:.2f},{y1:.2f}]")
    return bad


def stage_axis(ax, vocab, present, absent, labels=True, rules=True):
    """Fourteen slots, ten of them run.  The four absent bins stay visible.

    A filled band at each absent bin was the first try and it was the largest tone
    on the page: four grey columns across 4/14 of the width, carrying one word.
    A dotted hairline says the same thing for a fiftieth of the ink.
    """
    names = vocab["daniocell"]
    ax.set_xlim(*stage_span(names))
    ax.set_xticks(range(len(names)))
    if labels:
        # EVERY bin name prints in the body colour, the four unrun ones included.
        # They were set in GREY["mid"] so that tone would say "nothing here", and
        # round 7 read the four slots a reader most needs to notice as the four
        # weakest labels on the axis. What separates them is that they carry no bar
        # and are marked "not run" in e, which is a statement, not a tint.
        ax.set_xticklabels(names, rotation=45, ha="right", fontsize=SMALL)
        for t in ax.get_xticklabels():
            t.set_color(STRUCT["text"])
    else:
        ax.set_xticklabels([])
    if rules:
        # Only the INTERIOR gaps get a rule. 3-4 and 5-6 sit before any data, so a
        # rule there interrupts nothing and only crowds the left margin; 72-82 and
        # 96-106 are bins a line is drawn straight across, which is the thing a
        # reader has to be warned about.
        first = min(names.index(s) for s in present)
        drawn = [n for n in absent if names.index(n) > first]
        assert drawn == ["72-82", "96-106"], drawn
        for n in drawn:
            ax.axvline(names.index(n), color=GREY["band"], lw=0.4, ls=(0, (1, 2)), zorder=0)


def transition_rule(ax, names, stage, y0=None, y1=None):
    """The one vertical rule that marks the 48-58 -> 60-70 transition.

    It is drawn at the same x in b, c, d and e, and all four axes share a left
    edge and a width, so the rule lines up down the page and the four panels read
    as four views of one event.
    """
    kw = dict(color=GREY["mid"], lw=0.5, ls=(0, (3, 2)), zorder=1)
    x = names.index(stage) + 0.5
    if y0 is None:
        ax.axvline(x, **kw)
    else:
        ax.plot([x, x], [y0, y1], **kw)
    return x


# ---------------------------------------------------------------------------
# Panels
# ---------------------------------------------------------------------------

def panel_a(fig, x, y, w, h, vocab, con, prov, present):
    """The construct and the two checkpoints.

    Boxed chips with fills and rules were the first two tries, and the reviewer
    priced them: four large filled boxes and two horizontal rules spending a
    sixth of the page on grouping the reader already sees, with box widths that
    looked like a length encoding while drawing 129 bp almost as wide as 711 bp.
    What is left is one strip of equal symbolic segments that says so, the TSS
    the model window is anchored on, and two lines of workflow text.
    """
    ax = ax_at(fig, x, y, w, h)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    # Laid out in INCHES from the top of the box, so a row that goes does not drag
    # every other mark with it. Round 7 asked for a's third prose row to go; the
    # strip and the TSS annotation had to stay where they were while it went.
    def fy(inches_from_top):
        return 1.0 - inches_from_top / h

    # --- the construct, as one strip --------------------------------------
    #
    # The CRE segment carries "(ISM)" itself. It used to be a prose row below the
    # strip saying "ISM mutates the CRE only", which is a sentence spent naming the
    # one segment the accent already points at. The word sits in the segment it
    # applies to, and the caption spells the abbreviation out.
    parts = [(f"CRE  {prov['cre_bp']} bp  (ISM)", True),
             (f"β-globin minP  {con['minp']} bp", False),
             (f"{con['fp_name']}  {con['fp']} bp", False),
             (f"SV40 polyA  {con['polya']} bp", False)]
    seg, gap = 1.0 / len(parts), 0.010
    top, bot = fy(0.015), fy(0.120)
    for i, (text, is_cre) in enumerate(parts):
        left = i * seg + gap / 2
        ax.add_patch(plt.Rectangle(
            (left, bot), seg - gap, top - bot,
            facecolor=tint(ACC, 0.86) if is_cre else "none",
            edgecolor=ACC if is_cre else STRUCT["edge"], linewidth=0.5))
        ax.text(left + (seg - gap) / 2, (top + bot) / 2, text, ha="center", va="center",
                fontsize=SMALL, color=ACC if is_cre else STRUCT["text"])
    # the TSS: the enhancer and the promoter end on it, the transcript starts on it
    #
    # Set at BODY in the body colour, not 6 pt grey. Round 3 found it among the
    # smallest and palest text on the page while carrying the one fact that makes
    # the strip readable as a transcription unit: where the transcript starts.
    ax.plot([0.5, 0.5], [fy(0.130), fy(0.004)], color=STRUCT["arrow"], lw=0.7, zorder=3)
    ax.text(0.5, fy(0.142), f"TSS  (+{con['leader']} bp leader)", ha="center", va="top",
            fontsize=BODY, color=STRUCT["text"])
    # The construct is named on its own strip, at the strip's own 6 pt. The genomic
    # coordinate moved to the caption at round 7: it identifies the integration site
    # for somebody repeating the run and is read nowhere on the page.
    # "reporter", not the bare name: the label sits under the leftmost segment and
    # the one word is what stops it reading as that segment's own name.
    ax.text(0.0, fy(0.155), f"{con['site']} reporter", ha="left", va="top",
            fontsize=SMALL, color=STRUCT["text"])
    ax.text(1.0, fy(0.155), "equal segments, not to scale", ha="right", va="top",
            fontsize=SMALL, color=GREY["text"])

    # --- the two checkpoints, as ALIGNED FIELDS ----------------------------
    #
    # Round 3 read panel a as a paragraph of prose competing with the plots. The
    # same facts are set as a label column and a value column, so the eye can take
    # the rows as a table and skip the one it does not need. A down-arrow between
    # DESIGNED and SCORED was an earlier try and it encoded nothing the two words
    # do not: at this row pitch it was a 0.1 in stub.
    #
    # BOTH RANGES ARE READ, NOT TYPED. "10 timepoints" was derived and the span it
    # covers was a literal beside it, which is the half that goes wrong: the two
    # checkpoints both have ten of something and they end at 10 dpf and at 5 dpf.
    # The endpoints now come from the vocabulary module with the counts, so a
    # changed axis cannot leave a stale range next to a fresh count.
    zh, dc = vocab["zebrahub"], vocab["daniocell"]
    span_zh = f"{unit(vocab['zh_first'])}–{unit(vocab['zh_last'])}"
    dc_hpf = int(vocab["dc_last"])
    assert dc_hpf % 24 == 0, f"DanioCell's last bin {dc_hpf} hpf is not whole days"
    span_dc = f"{pretty(vocab['dc_first'])} to {dc_hpf} hpf = {dc_hpf // 24} dpf"
    rows = [
        ("DESIGNED", f"Zebrahub-Decima, {len(zh)} timepoints "
                     f"({span_zh}), design stage {prov['design_stage']}"),
        ("SCORED", f"DanioCell-Decima, {len(dc)} bins ({span_dc}), {len(present)} run; "
                   f"{prov['design_stage']} falls in {pretty(prov['design_bin'])}"),
    ]
    for (head, body), inches in zip(rows, (0.300, 0.452)):
        ax.text(0.0, fy(inches), head, fontsize=BODY, color=STRUCT["text"],
                va="top", ha="left")
        ax.text(0.118, fy(inches), body, fontsize=BODY, va="top", ha="left",
                color=STRUCT["text"])
    return ax


def panel_b(fig, x, y, w, h, df, vocab, present, absent, f, prov):
    ax = ax_at(fig, x, y, w, h, frame=True)
    names = vocab["daniocell"]
    stage_axis(ax, vocab, present, absent, labels=False)
    ax.set_yscale("log")
    ax.set_ylim(0.009, 5.2)
    ax.set_yticks([0.01, 0.03, 0.1, 0.3, 1, 3])
    ax.set_yticklabels(["0.01", "0.03", "0.1", "0.3", "1", "3"], fontsize=SMALL)
    ax.minorticks_off()
    ax.set_ylabel("predicted activity\n(DanioCell scale)", fontsize=SMALL, linespacing=1.3)

    # The epsilon, drawn where it sits on this scale.  It was labelled "floor",
    # and round 2 was right that the word is wrong: an additive pseudocount is not
    # a floor and not a threshold, and the plotted predictions cross below it.
    # What the line does is locate the predictions against the pseudocount, which
    # is why the two bins that lie under it in BOTH series are the two where
    # epsilon = 0 and epsilon = 0.1 diverge most.  A long dash at 0.5 parts it from
    # a pale gap span, which is the nearest thing to it in tone.
    ax.axhline(EPS_CANON, color=GREY["rule"], lw=0.5, ls=(0, (9, 3)), zorder=1)
    # Wrapped to stay inside the empty left margin. One line reading "both below it
    # at 7-9, 10-12" reached the 14-21 column and ran at the grey curves there.
    ax.text(-0.55, 0.128, f"ε = {EPS_CANON} reference;\nboth below at\n7–9, 10–12",
            fontsize=BODY, color=STRUCT["text"], va="bottom", ha="left", linespacing=1.3)

    xs = {n: i for i, n in enumerate(names)}
    ends = {}
    for design, g in df.groupby("design"):
        g = g.set_index("stage").loc[[s for s in names if s in g.stage.values]]
        xi = [xs[s] for s in g.index]
        series(ax, xi, g.bg_mean.values, STYLE[design], GREY["text"], 0.95, zorder=2,
               marker="o", ms=1.6, mfc=GREY["text"], mec="none")
        series(ax, xi, g.target_mean.values, STYLE[design], ACC, 1.0, zorder=3,
               marker="o", ms=2.0, mfc=ACC, mec="none")
        ends[design] = (xi[-1], g.target_mean.iloc[-1])

    transition_rule(ax, names, f["trans"][0])

    # Direct labels, fanned in log space so no two collide. Two of the three end
    # within 0.03 of a decade of each other, so at their own heights they overlap.
    dsgn = list(ends)
    ly = fan([np.log10(ends[d][1]) for d in dsgn], np.log10(0.30), np.log10(4.6), 0.270)
    for d, yl in zip(dsgn, ly):
        xe, ye = ends[d]
        # Two samples per design, STACKED, not laid end to end. Round 5 reported the
        # side-by-side pair reading as a single two-tone line, which is what it looks
        # like: grey dashed butted against blue dashed is a dash-dot stroke. One above
        # the other says "these two curves, one design" and nothing else.
        ax.plot([xe + 0.18, xe + 0.44], [ye, 10 ** yl], color=GREY["rule"], lw=0.4,
                clip_on=False, zorder=2)
        ax.plot([xe + 0.62, xe + 0.94], [10 ** (yl + 0.062)] * 2, STYLE[d], color=ACC,
                lw=1.0, clip_on=False, zorder=3)
        ax.plot([xe + 0.62, xe + 0.94], [10 ** (yl - 0.062)] * 2, STYLE[d],
                color=GREY["text"], lw=0.95, clip_on=False, zorder=3)
        ax.text(xe + 1.04, 10 ** yl, SHORT_NAME[d], fontsize=BODY, color=ACC, va="center",
                ha="left", clip_on=False)
    # The background curves are direct-labelled under their own right-hand end,
    # in the band between the epsilon floor and the lowest late background value.
    # Round 2 found the label inside the curve field with a leader; round 3 found
    # it resting on the pale gap span, which is the same defect one decade down.
    ax.text(xs["60-70"] + 0.15, 0.142, "background = mean of other cell types",
            fontsize=BODY, color=GREY["text"], va="bottom", ha="left", bbox=MAT)

    # The stages the run was asked about, marked on the axis itself. The filled
    # mark is the one stage the designs were OPTIMISED at; the open marks are the
    # two the temporal check was asked to report. The generating script's own
    # docstring separates them, which is what resolved this.
    tr = ax.get_xaxis_transform()
    ax.plot([xs["14-21"]], [-0.055], marker="^", ms=4.0, color=ACC, mec="none",
            transform=tr, clip_on=False, zorder=5)
    for s in ["24-34", "48-58"]:
        ax.plot([xs[s]], [-0.055], marker="^", ms=4.0, mfc="white", mec=STRUCT["muted"],
                mew=0.6, transform=tr, clip_on=False, zorder=5)
    # The unrun-bin convention is NOT keyed inside this panel. A drawn sample sat at
    # the foot of it for one round, at an activity of 0.013 on a live log axis, and a
    # grey stroke carrying dots there is a seventh low background series as far as
    # the eye is concerned. It is drawn on the shared stage axis's own caption row
    # instead, which is where the convention belongs: that axis serves b, d and e,
    # and all three draw pale spans.

    # The two bins the dashed rule parts, named where the rule is.
    rx = names.index(f["trans"][0]) + 0.5
    for stage, dx, ha in ((f["trans"][0], -0.12, "right"), (f["trans"][1], 0.12, "left")):
        ax.text(rx + dx, 0.0135, pretty(stage), fontsize=SMALL, color=STRUCT["text"],
                va="bottom", ha=ha)
    return ax


def panel_c(fig, x, y, w, h, vocab, f):
    """Where the lost ln(T/B) came from, one stacked bar per design.

    Panel b's title rests on a fraction that six activity curves cannot show: a
    reader sees the target fall and the background rise, and has no way to read
    75-81% off the page.  The version this replaces printed that sentence as a
    four-line paragraph inside the plot.  The bars carry it instead, and they
    start on the transition rule that runs down b, c, d and e, so the quantity
    and the event it belongs to are at the same x.

    Two things changed after round 2.  The bar origin was 2.1 mm right of the rule
    in b, d and e, because this panel mapped the bin index over a span of 14 while
    the categorical axes run over 14.4; both now call :func:`stage_frac` and main
    asserts the two land at the same figure x.  And the design names sat at the
    far left under long hairline leaders, spending the left half of the panel on
    three words and three rules.  The names now sit against the bars, and the
    space they vacated carries the identity that makes a STACKED bar legitimate:
    the two moves are logarithms of the same ratio, so they add exactly.
    """
    ax = ax_at(fig, x, y, w, h)
    names = vocab["daniocell"]
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    x0 = stage_frac(names, names.index(f["trans"][0]) + 0.5)     # the transition rule
    # Round 3 asked for the decomposition bars and their ruler to be enlarged with the
    # space the prose gave back. The bars must START on the transition rule, so the only
    # width available is what lies right of it; 0.395 of the panel leaves a 0.036 margin
    # and is the largest span that keeps the ruler's "1.0" inside the box.
    span = 0.395                                                 # width of the longest bar
    sc = span / f["lost_hi"]

    # THE BARS' ZERO IS A SOLID BASELINE, NOT A COPY OF THE DASHED TRANSITION RULE.
    #
    # It was that rule, repeated here so the alignment with b, d and e could be seen.
    # The alignment is real and it stays: the line sits at the same page x, asserted
    # in main() to within 0.004 in. But the dashed grey stroke NAMES the 48-58 ->
    # 60-70 boundary in the three panels that carry a stage axis, and this panel's
    # axis is natural-log units, where that same x is zero lost ln(T/B). One glyph
    # may not mean a stage boundary in three panels and a scale origin in the
    # fourth, so here it is drawn as what it is: the zero of the ruler below it.
    #
    # It stops above the ruler row: run to the panel floor it printed through the
    # ruler's own "0.0", and a rule crossing a number it does not label is a number
    # a reader has to re-read.
    ax.plot([x0, x0], [0.155, 0.97], color=GREY["mid"], lw=0.6, zorder=1)
    # The bar is tall enough to hold 8 pt type with its ascenders inside it. A
    # thinner bar with the share sitting half outside was the first try, and a
    # share that overhangs the thing it is the share of is a share a reader has
    # to assign.
    order = ["random_seed_42", "noto_v2", "foxa2"]
    ys = [0.74, 0.50, 0.26]
    hh = 0.098
    for design, yc in zip(order, ys):
        r = f["decomp"][design]
        wt, wb = r["target"] * sc, r["background"] * sc
        ax.add_patch(plt.Rectangle((x0, yc - hh), wt, 2 * hh, facecolor=ACC,
                                   edgecolor="none", zorder=3))
        ax.add_patch(plt.Rectangle((x0 + wt, yc - hh), wb, 2 * hh,
                                   facecolor=GREY["band"], edgecolor="none", zorder=3))
        # Name and line style, right against the bar they belong to.
        ax.plot([x0 - 0.050, x0 - 0.012], [yc, yc], STYLE[design], color=ACC, lw=1.0,
                zorder=3)
        ax.text(x0 - 0.060, yc, SHORT_NAME[design], fontsize=BODY, color=ACC,
                ha="right", va="center")
        # The share goes INSIDE the segment it is the share OF. In its own column
        # to the right of the bar it read as a property of the whole bar, which is
        # the one thing it is not.
        ax.text(x0 + wt - 0.008, yc, f"{r['share']:.0f}%", fontsize=BODY,
                color="white", ha="right", va="center", zorder=4)

    # Why a STACK is exact here and not an approximation. Round 3 asked for the
    # explanatory half of this block to go and the identity to stay, and the identity
    # is the half that does the work: it is why two differently-sourced quantities may
    # be laid end to end at all.
    ax.text(x0 - 0.175, ys[1], "ln(T/B) = ln T − ln B", fontsize=BODY,
            color=STRUCT["text"], ha="right", va="center")

    # Direct labels on the top bar only, each against the segment it names. The
    # grey segment is a fifth the width of its own label, so that label sits above
    # it on a short leader rather than beside the end of the whole bar, where it
    # read as a label for the bar.
    #
    # BOTH SAY "MEAN". Round 3 pointed out that the grey segment is the rise of an
    # average over whatever cell types a bin happens to hold, which is not evidence
    # that any one background cell type got louder; the same is true of the target,
    # a mean over that bin's notochord tracks. Naming the mean in the label is what
    # keeps the bar a statement about the recorded aggregates.
    top = f["decomp"][order[0]]
    ax.text(x0 + 0.010, ys[0], "target mean falls", fontsize=BODY, color="white",
            ha="left", va="center", zorder=4)
    gx = x0 + (top["target"] + top["background"] / 2) * sc
    ax.plot([gx, gx], [ys[0] + hh + 0.015, ys[0] + hh + 0.090], color=GREY["rule"],
            lw=0.4, zorder=2)
    ax.text(gx, ys[0] + hh + 0.110, "background mean rises", fontsize=BODY,
            color=GREY["text"], ha="center", va="bottom", clip_on=False)

    # A ruler, so the bars carry a magnitude and not only a proportion. Round 3 found
    # it and its epsilon label among the palest text on the page while carrying the
    # units the bars are measured in, so both are now in the body colour and the label
    # is at BODY, with clear space held open beneath it by the row geometry in main().
    # The ruler ends where the LONGEST BAR ends, so no quantity on the panel lies off
    # its own scale. Round 3 left it at 1.0 while the top bar reached 1.21; rounding the
    # end up to the next 0.4 instead put a 1.6 tick a third of a panel past any data,
    # which trades one wrong end for the other. Ticks every 0.4 up to the last one that
    # fits, and the ruler's own end carries the rest.
    rmax = f["lost_hi"]
    ticks = np.arange(0.0, rmax + 1e-9, 0.4)
    assert ticks[-1] <= rmax and rmax - ticks[-1] < 0.4, (ticks, rmax)
    ax.plot([x0, x0 + rmax * sc], [0.105, 0.105], color=GREY["rule"], lw=0.4, zorder=2)
    for v in ticks:
        ax.plot([x0 + v * sc] * 2, [0.105, 0.080], color=GREY["rule"], lw=0.4, zorder=2)
        ax.text(x0 + v * sc, 0.060, f"{v:.1f}", fontsize=SMALL, color=STRUCT["text"],
                ha="center", va="top")
    ax.text(x0 + rmax / 2 * sc, -0.115, "lost ln(T/B)", fontsize=BODY,
            color=STRUCT["text"], ha="center", va="top", clip_on=False)
    return ax, x0


def panel_d(fig, x, y, w, h, df, vocab, present, absent, f):
    ax = ax_at(fig, x, y, w, h, frame=True)
    names = vocab["daniocell"]
    stage_axis(ax, vocab, present, absent, labels=False)
    ax.set_ylim(0, 72)
    ax.set_yticks([0, 20, 40, 60])
    ax.tick_params(labelsize=SMALL)
    # The axis names the quantity; the 8 pt subtitle directly above the plot carries
    # the definition and the moving threshold. Round 3 counted the page's visible
    # tokens and asked for repeated explanations to be consolidated, and this axis
    # label was the definition's second copy, set six points smaller than the first.
    ax.set_ylabel("off-target\nburden (%)", fontsize=SMALL, linespacing=1.3)

    xs = {n: i for i, n in enumerate(names)}
    thin = {s for s in present if df.loc[df.stage == s, "n_celltypes_bg"].iloc[0] < 15}
    transition_rule(ax, names, f["trans"][0])
    for design, g in df.groupby("design"):
        g = g.set_index("stage").loc[[s for s in names if s in g.stage.values]]
        xi = [xs[s] for s in g.index]
        series(ax, xi, g.frac_50pct.values, STYLE[design], ACC, 1.0, zorder=3)
        for s, v in zip(g.index, g.frac_50pct):
            open_ = s in thin
            ax.plot([xs[s]], [v], marker="o", ms=2.6, zorder=4,
                    mfc="white" if open_ else ACC, mec=ACC, mew=0.6)

    # The one thing on this panel that neither the title nor the plot carries:
    # WHICH cell types, as a count out of the frozen table's own column. It sits
    # above every plotted value, because the version this replaces wrapped it to
    # four narrow lines that ran straight through the 60-70 and 84-94 points.
    #
    # It is set in the body colour, not the accent. The accent names a designed
    # sequence on every panel of this figure, and an off-target lineage is the one
    # thing it is not; in blue this sentence claimed a kinship with the curves it
    # sits above. The blue is also what made it the loudest thing in the panel.
    # Its mat is opaque, so its TOP decides what it can hide. A two-line block
    # wide enough to carry this sentence reaches the 108-118 column, and anywhere
    # below 62% it buries the 84-94 points at 32.4 to 38.7. Set against the top of
    # the panel it clears every plotted value, and the only point above it, foxa2
    # at 7-9, sits four columns to its left.
    ax.text(xs["14-21"] + 0.25, 70,
            "every worst off-target from 60 hpf is a pigment lineage",
            fontsize=BODY, color=STRUCT["text"], ha="left", va="top", linespacing=1.3,
            bbox=MAT)
    # The open-marker key sits BESIDE the open markers, between the 7-9 pair above
    # it and the 10-12 pair below it, so no leader is needed. It had a leader from
    # the top of the panel, which cost a hairline and put the key into the only
    # band the sentence above could occupy.
    ax.text(xs["10-12"] + 0.30, 30, "open: under 15 cell types",
            fontsize=BODY, color=STRUCT["text"], va="center", ha="left", bbox=MAT)
    return ax


def panel_e(fig, x, y, w, h, df, vocab, present, absent, f):
    """The denominator of panel d, as a bar and as its own number.

    Both earn their place. The bar is what makes the six-fold jump visible in one
    look; the number is what lets a reader separate 12 from 14, which is the
    distinction the 'not comparable' claim in d rests on.  The arrow and the
    "105 -> 104" that used to sit among the bars are gone: the title states both,
    and a fact stated twice was the single most repeated note on the old page.
    """
    ax = ax_at(fig, x, y, w, h)
    names = vocab["daniocell"]
    nbg = df.drop_duplicates("stage").set_index("stage").n_celltypes_bg
    ax.set_xlim(*stage_span(names))
    ax.set_ylim(0, 1)
    for i, n in enumerate(names):
        if n in absent:
            # Body colour, not GREY["mid"]: this is the only mark that says the bin
            # was never scored, and round 7 found it fainter than the counts beside
            # it. The empty slot already carries the absence; the words name it.
            ax.text(i, 0.06, "not run", ha="center", va="bottom", fontsize=SMALL,
                    color=STRUCT["text"], rotation=90)
            continue
        v = int(nbg[n])
        ax.add_patch(plt.Rectangle((i - 0.30, 0.0), 0.60, 0.74 * v / f["nbg_hi"],
                                   facecolor=GREY["band"], edgecolor="none"))
        ax.text(i, 0.80, str(v), ha="center", va="bottom", fontsize=SMALL,
                color=STRUCT["text"])
    ax.plot([-0.7, len(names) - 0.3], [0, 0], color=GREY["rule"], lw=0.4)
    for n in absent:
        if names.index(n) > min(names.index(s) for s in present):
            ax.axvline(names.index(n), color=GREY["band"], lw=0.4, ls=(0, (1, 2)), zorder=0)
    transition_rule(ax, names, f["trans"][0])
    ax.set_ylabel("cell types\navailable", fontsize=SMALL, linespacing=1.3,
                  rotation=0, ha="right", va="center", color=STRUCT["text"])
    ax.yaxis.set_label_coords(-0.014, 0.40)
    return ax


# ---------------------------------------------------------------------------
# Figure
# ---------------------------------------------------------------------------

def run_of(fig, x, y, parts, fontsize):
    """Lay out ``parts`` of (text, colour) left to right from figure x, y.

    Matplotlib cannot colour part of a string, and a key whose glyphs do not take the
    colour of the markers they stand for is a key the reader has to translate. Each
    segment is placed, measured in the real font, and the next one starts after it.
    """
    r = fig.canvas.get_renderer()
    W = fig.get_size_inches()[0]
    for text, colour in parts:
        t = fig.text(x, y, text, fontsize=fontsize, color=colour, va="top", ha="left")
        x += t.get_window_extent(renderer=r).width / fig.dpi / W
    return x


def wrap_to(fig, text, inches, fontsize):
    """Wrap *text* so no line exceeds *inches*, measured in the real font."""
    r = fig.canvas.get_renderer()
    probe = fig.text(0, 0, text, fontsize=fontsize)
    full = probe.get_window_extent(renderer=r).width / fig.dpi
    probe.remove()
    cpi = max(len(text) / full, 1e-6)
    return textwrap.fill(text, width=max(int(inches * cpi), 20))


def main():
    resolved = apply()
    vocab = load_vocabulary()
    con = load_construct()
    prov = verify_scoring()
    df, present, absent = load_data(vocab)
    f = findings(df, vocab, present, absent)

    W = width_in("full")                      # 170 mm
    L, R = 0.62, 0.86                         # left gutter, right gutter (direct labels)
    PW = W - L - R
    # (letter/title top, subtitle top or None, axes top, axes height)
    #
    # Round 3 asked for the words the page gave back to go into the plots, and for
    # b-e to grow, the decomposition bars and their ruler most of all. Every plot is
    # taller than it was: b 1.26 -> 1.42, c 0.68 -> 0.76, d 0.98 -> 1.12, e 0.30 ->
    # 0.36, and c's bars span 0.395 of their box instead of 0.300. Panel a lost a
    # text row's worth of height because its four prose lines became aligned fields.
    #
    # ROUND 7 TOOK 0.14 IN OUT OF a AND 0.14 OUT OF THE FOOTER, and the page keeps
    # neither: every row below a moved up and the figure is 7 mm shorter, so the
    # plots are a larger share of what a reader looks at. That was the finding --
    # text dominating the reading sequence -- and buying a taller plot with it would
    # have left the ratio where it was.
    rows = [
        ("a", 0.74, None, 0.90, 0.52),
        ("b", 1.58, 1.725, 1.96, 1.34),
        # c's axes sit 0.22 in below its title, not 0.18: the grey segment's label
        # stands above the top bar and overflows the axes by about 0.04 in, which
        # is the space this gap holds open. At 0.18 it printed into the title.
        ("c", 3.52, None, 3.74, 0.76),
        # d's title sits 0.30 in below c's axes, not 0.20: c's ruler label is now at
        # BODY and hangs about 0.14 in under its box, and round 3 asked for clear
        # space beneath that ruler rather than a label that runs at the next title.
        ("d", 4.80, 4.945, 5.18, 1.06),
        ("e", 6.44, None, 6.62, 0.44),
    ]
    X_CAPTION, FOOTER = 7.40, 7.70
    H = 8.78
    fig = plt.figure(figsize=(W, H))

    # THE HEADLINE.  Round 2 read the page as a miniature report whose central
    # result had to be hunted for: five finding-sentences of equal weight, each
    # introducing a plot, with the one claim they jointly make stated nowhere.
    # It is stated here, in the one heavier cut the house style carries, and the
    # panels below it are the evidence for it in order.
    #
    # IT NO LONGER SAYS "HOLD" AND "LOSE". Round 3 found that the page claimed a
    # categorical loss of specificity while neither b nor d defined the two states,
    # and the data does not support one: ln(T/B) is positive in all thirty rows and
    # the smallest is 0.47. What falls is the size of a preference that survives, so
    # the headline quotes that quantity on both sides of the transition and says it
    # stays above zero. Both ranges and the sign are derived in findings().
    a_lo, a_hi = f["lg_at"][f["trans"][0]]
    b_lo, b_hi = f["lg_at"][f["trans"][1]]
    #
    # TWO LINES, broken at the colon: the claim, then the quantity it is measured on.
    # One line of this length runs 0.8 in past the trim, and the overflow check says
    # so on every build rather than letting it print off the page.
    fig.text(0.14 / W, 1 - 0.19 / H,
             "Notochord preference weakens from 60 hpf on a second checkpoint, "
             "mainly as target activity falls.\n"
             # THE EPSILON IS IN THE HEADLINE. The standing rule on this project is
             # that every log-gap carries the epsilon it was computed at, and this is
             # the line a reader takes the number from. It costs three of the
             # twenty-five words this round freed. c's title keeps its own copy: a
             # log-gap and its parameter may not be a page apart.
             f"ln(T/B) at ε = {EPS_CSV:.0f} is {a_lo:.1f}–{a_hi:.1f} "
             f"at {pretty(f['trans'][0])} hpf, "
             f"{b_lo:.1f}–{b_hi:.1f} at {pretty(f['trans'][1])}, "
             f"above zero in all {len(df)} rows.",
             fontsize=BODY + 1, va="top", ha="left", color=STRUCT["text"],
             linespacing=1.40, fontfamily=EMPH_CHAIN)
    # The caveat a reviewer said was the smallest and palest text on the page. It
    # stays directly under the headline, so nothing separates the claim from the
    # thing the claim is not.
    fig.text(0.14 / W, 1 - 0.505 / H,
             "Model predictions only.  No wet-lab validation, no QC score, no recommended lead.",
             fontsize=BODY, va="top", ha="left", color=STRUCT["text"])

    titles = {
        "a": "Designed on Zebrahub-Decima, scored on DanioCell-Decima without retraining",
        # b's title names the peak and the decline and stops. Its earlier second
        # clause -- the background's monotone rise to 108-118 -- is what the grey
        # curves are for, and carrying it in the title made the target's fall and
        # the background's rise look like two findings of equal size when c shows
        # they are not. The derivation and its asserts stay in findings(), where
        # they now guard the caption rather than the title.
        "b": f"Target peaks at {pretty(f['peak_bins'][0])} hpf and falls to "
             f"{f['t_ratio'][0]:.2f}–{f['t_ratio'][1]:.2f}× by {pretty(f['trans'][1])} hpf",
        # The per-design shares are printed inside the bars, so the title carries
        # the floor of the three rather than repeating their range. FLOOR, not
        # round: at a true minimum of 74.6 a rounded "75" would make "at least"
        # false, and the bars beside it would print the counter-example.
        "c": f"The target's fall supplies three quarters of the lost ln(T/B), "
             f"{pretty(f['trans'][0])} → {pretty(f['trans'][1])} hpf, ε = 0",
        "d": f"Off-target burden is {f['win_lo']:.1f}–{f['win_hi']:.1f}% from 14–21 to "
             f"48–58 hpf, then {f['late_lo']:.1f}–{f['late_hi']:.1f}% from 60 hpf",
        # Round 2 was right about the old wording. A denominator that jumps 6.1x
        # makes two fractions hard to compare; it says nothing about whether the
        # underlying specificity improved, and "is not better specificity" claimed
        # exactly that. What the count supports is that the comparison is not
        # available. The 105 -> 104 qualification moves to the footer note that is
        # about membership, which is the thing it is really about.
        # The two COUNTS, not their ratio. "jumps 6.1x" is a derived number for a
        # pair the panel prints under its own bars, and the claim does not rest on
        # the size of the jump but on the two populations being different sets.
        "e": f"{f['nbg_pair'][0]} → {f['nbg_pair'][1]} cell types at 14–21 hpf: d's "
             f"burdens either side describe different populations",
    }
    subtitles = {
        "b": "target = mean of the bin's notochord tracks",
        "d": "burden = cell types above half the bin's own target; the threshold falls with b's target",
    }
    for key, top, sub, atop, h in rows:
        panel_letter(fig, key, x=0.14 / W, y=1 - top / H)
        fig.text(0.38 / W, 1 - top / H, titles[key], fontsize=BODY,
                 va="top", ha="left", color=STRUCT["text"])
        if sub is not None:
            t = fig.text(0.38 / W, 1 - sub / H, subtitles[key], fontsize=BODY,
                         va="top", ha="left", color=STRUCT["text"])
            if key == "b":
                # The triangle key, on the same row as b's subtitle and outside the
                # plot. Each glyph takes its marker's own colour.
                fig.canvas.draw()
                x = (t.get_window_extent(renderer=fig.canvas.get_renderer()).x1
                     / fig.dpi / W) + 0.26 / W
                run_of(fig, x, 1 - sub / H, [
                    ("▲ ", ACC),
                    (f"{prov['design_stage']} design stage, mapped to its bin     ",
                     STRUCT["text"]),
                    ("△ ", STRUCT["muted"]),
                    ("also reported", STRUCT["text"]),
                ], BODY)

    geom = {k: (L, atop, PW, h) for k, _, _, atop, h in rows}
    panel_a(fig, 0.38, rows[0][3], W - 0.38 - 0.22, rows[0][4], vocab, con, prov,
            present)
    ax_b = panel_b(fig, *geom["b"], df, vocab, present, absent, f, prov)
    ax_c, c_x0 = panel_c(fig, *geom["c"], vocab, f)
    ax_d = panel_d(fig, *geom["d"], df, vocab, present, absent, f)
    ax_e = panel_e(fig, *geom["e"], df, vocab, present, absent, f)

    # --- the transition rule lands at ONE page x in b, c, d and e --------------
    #
    # Round 2 measured c's rule 2 mm right of the others and called the promised
    # continuous alignment absent. It was. This is the check that makes the
    # promise testable: b, d and e place the rule through transData on the
    # categorical axis, c places it through stage_frac on a 0-1 axes, and the two
    # routes have to agree on the page to within a tenth of a millimetre.
    x_rule = vocab["daniocell"].index(f["trans"][0]) + 0.5
    at = {k: a.transData.transform((v, 0))[0] / fig.dpi
          for k, a, v in (("b", ax_b, x_rule), ("c", ax_c, c_x0),
                          ("d", ax_d, x_rule), ("e", ax_e, x_rule))}
    off = {k: abs(v - at["b"]) for k, v in at.items()}
    assert max(off.values()) < 0.004, (
        "the transition rule does not land at one page x: "
        + ", ".join(f"{k} {v * 25.4:+.2f} mm" for k, v in off.items()))

    # --- no white mat sits on top of a plotted point --------------------------
    #
    # The mats keep the construction rules out of the annotations' letterforms.
    # They are opaque, so the same patch would hide a measurement just as happily,
    # and it would hide it SILENTLY: white on white leaves nothing to notice. Each
    # mat is therefore checked against every point the two line panels plot.
    #
    # THREE, not four. The fourth was b's unrun-bin key, which left the plotting
    # rectangle for the stage axis's caption row and needs nothing behind it there.
    fig.canvas.draw()
    rend = fig.canvas.get_renderer()
    mats = [t.get_bbox_patch().get_window_extent(rend)
            for t in fig.findobj(matplotlib.text.Text)
            if t.get_bbox_patch() is not None and t.get_visible()]
    assert len(mats) == 3, f"expected 3 matted labels, found {len(mats)}"
    idx = {n: i for i, n in enumerate(vocab["daniocell"])}
    plotted = []
    for _, r in df.iterrows():
        plotted.append((ax_b, idx[r.stage], r.target_mean))
        plotted.append((ax_b, idx[r.stage], r.bg_mean))
        plotted.append((ax_d, idx[r.stage], r.frac_50pct))
    hidden = [(a, xv, yv) for a, xv, yv in plotted
              for bb in mats
              if bb.contains(*a.transData.transform((xv, yv)))]
    assert not hidden, f"a white mat covers {len(hidden)} plotted point(s): {hidden[:3]}"

    # one shared stage axis, under the denominator track
    axx = ax_at(fig, L, rows[4][3] + rows[4][4], PW, 0.001, frame=True)
    axx.set_yticks([])
    for s in axx.spines.values():
        s.set_visible(False)
    stage_axis(axx, vocab, present, absent, labels=True, rules=False)
    axx.tick_params(axis="x", length=2.0, width=0.4)
    # "Grey bins were not run" is gone: e prints "not run" in each of those four
    # slots, so the caption was naming a thing the panel above it already says.
    cap = fig.text(L / W, 1 - X_CAPTION / H,
                   "DanioCell stage bin (hpf), unequal; spacing carries no time.",
                   fontsize=BODY, ha="left", va="top", color=STRUCT["text"])

    # --- the unrun-bin convention, SHOWN, on the axis row it belongs to --------
    #
    # It was a sentence in b ("pale: spans a bin not run"), which asks a reader to
    # match a description of tone against short faint sections of six curves, and
    # then a drawn sample inside b, which put a grey dotted stroke at a readable
    # activity on a live log axis. It is drawn here, on the shared stage axis's own
    # caption row, outside every plotting rectangle: a measured-weight segment with
    # a dot at each measured point running into a pale one.
    assert absent, "nothing is drawn pale: the unrun-bin key has nothing to explain"
    fig.canvas.draw()
    kx = cap.get_window_extent(renderer=fig.canvas.get_renderer()).x1 / fig.dpi + 0.34
    ky = 1 - (X_CAPTION + 0.043) / H
    seg = [(kx, kx + 0.19, GREY["text"], 0.95),
           (kx + 0.19, kx + 0.40, tint(GREY["text"], 0.36), 0.95 * 0.9)]
    for xa, xb, colour, lw in seg:
        fig.add_artist(plt.Line2D(
            [xa / W, xb / W], [ky, ky], color=colour, lw=lw, solid_capstyle="round"))
    fig.add_artist(plt.Line2D(
        [(kx + d) / W for d in (0.0, 0.19, 0.40)], [ky] * 3, linestyle="none",
        marker="o", ms=1.6, mfc=GREY["text"], mec="none"))
    fig.text((kx + 0.50) / W, ky, "unrun bin", fontsize=BODY,
             ha="left", va="center", color=STRUCT["text"])

    # --- the footer.  Every number here is derived above. ------------------
    HEAD_X, BODY_X = 0.14, 1.14
    BODY_W = W - BODY_X - 0.16
    notes = [
        # "the real wet-lab reporter" sat four lines under "Model predictions
        # only", and round 2 had to reconcile the two. The construct is the real
        # one and every activity on the page is still a prediction; both halves
        # are stated here in one line so neither has to be inferred.
        ("SCAFFOLD", STRUCT["text"], STRUCT["text"],
         f"{con['site']}, the wet-lab construct, but every activity here is a prediction. "
         "Do not compare these activities with legacy chr4+EBFP SI items, about ten "
         "times higher (not measured here)."),
        ("EPSILON", STRUCT["text"], STRUCT["text"],
         f"Log-gaps are ln(T/B) at ε = 0. Do not compare them with an ε = {EPS_CANON} "
         f"log-gap: the pipeline default ln((T+{EPS_CANON})/(B+{EPS_CANON})) moves all 30 "
         f"rows, by up to {f['eps_max']:.2f} ln units."),
        # Headed NOT VERIFIED, not TO CHECK. The content is a finished limitation
        # on what the frozen table can support, and round 2 read the old heading
        # as a production instruction left in the artwork.
        #
        # THE HEADING KEEPS THE VERMILLION AND THE BODY DOES NOT. Round 3 measured
        # the two-line orange block as louder than the headline, which made the
        # unresolved caveat the first thing the eye landed on. One orange word is
        # enough to find it.
        #
        # IT NAMES b, c AND d, not d alone. Round 3 was right that the membership
        # question is not confined to the burden: b's grey curves and c's grey
        # segment are the same average over whatever cell types a bin holds, and a
        # changed membership moves them without any shared cell type changing.
        # ROUND 7 SHORTENED THE BODY, NOT THE CAVEAT. What it must still say is that
        # the table records counts and never membership, and that the quantities b, c
        # and d average are therefore averages over an unknown set. "exact for those
        # aggregates, not for matched cell types" is the same statement read the
        # other way round, and it is in the caption.
        ("MEMBERSHIP", WONG["vermillion"], STRUCT["text"],
         "The table records counts only "
         f"({f['nbg_flat'][0]} then {f['nbg_flat'][1]} across 60 hpf), never membership: "
         "the background means, the decomposition and the burdens average an "
         "unknown set."),
    ]
    y = 1 - FOOTER / H
    line = 0.136 / H
    rend0 = fig.canvas.get_renderer()
    for head, head_colour, body_colour, body in notes:
        body = wrap_to(fig, body, BODY_W, BODY)
        h = fig.text(HEAD_X / W, y, head, fontsize=BODY, va="top", ha="left",
                     color=head_colour, fontweight="bold")
        # The heading column is fixed, and a heading wider than it prints straight
        # through the first word of its own body -- in white-on-white terms, silently.
        # "MEMBERSHIP UNKNOWN" did exactly that before it became "MEMBERSHIP".
        hw = h.get_window_extent(renderer=rend0).width / fig.dpi
        assert hw <= BODY_X - HEAD_X - 0.08, (
            f"the footer heading {head!r} is {hw:.2f} in wide and runs into its body "
            f"column at {BODY_X - HEAD_X:.2f} in")
        fig.text(BODY_X / W, y, body, fontsize=BODY, va="top", ha="left",
                 color=body_colour, linespacing=1.35)
        y -= line * (body.count("\n") + 1) + 0.060 / H

    # --- type floor --------------------------------------------------------
    floor = min([t.get_fontsize() for t in fig.findobj(matplotlib.text.Text)
                 if t.get_text().strip()])
    assert floor >= SMALL, f"type below the {SMALL} pt floor: {floor} pt"
    assert TINY < SMALL  # the floor constant is the small one, not the unit one

    # --- somebody counts the words -----------------------------------------
    #
    # Round 2 counted about 500 visible words and numeric labels and said the
    # central result was hard to find among them. Text stripped from a panel
    # reappears in the next panel's annotation, or in the footer, unmeasured, so
    # the count is taken here and budgeted. PROSE is what a reader has to read as
    # sentences: every 8 pt string. The 6 pt strings are tick labels, per-bin
    # counts and part lengths, which are read as marks, and they are counted
    # separately rather than hidden inside one total.
    #
    # THE CEILING IS A RATCHET, NOT A TARGET. It was first set at 290 by guess and
    # fired at 429, and the words came out of the page rather than the ceiling out
    # of the check: the headline took the finding out of five equal titles, b's
    # title gave up the background clause the grey curves already carry, the x
    # caption gave up "grey bins were not run" that e prints in each empty slot,
    # b's triangle key gave up the stages the axis under it names, and all three
    # footer notes were rewritten shorter. That reached 394, which is what the
    # ceiling is now. What remains is the three honesty notes, the two checkpoint
    # axes and the panel titles, and none of those may be bought back with a
    # higher number: a later round may spend only words it frees.
    prose, small, blocks = [], [], []
    for t in fig.findobj(matplotlib.text.Text):
        s = t.get_text().strip()
        if not s or not t.get_visible():
            continue
        if t.get_fontsize() >= BODY:
            prose.extend(s.split())
            blocks.append((len(s.split()), " ".join(s.split())))
        else:
            small.extend(s.split())
    n_prose, n_small = len(prose), len(small)
    blocks.sort(reverse=True)
    # Printed BEFORE the assert: a budget that fires without saying where the words
    # are is a budget that gets raised instead of met.
    print(f"on-page words   : {n_prose} prose (8 pt) + {n_small} labels (6 pt) "
          f"= {n_prose + n_small} visible tokens")
    print("longest blocks  :")
    for n, s in blocks[:8]:
        print(f"  {n:>3}  {s[:88]}")
    assert n_prose <= 339, f"on-page prose is {n_prose} words, over the 339-word ceiling"

    # --- nothing runs off the page ----------------------------------------
    overflow = text_overflow(fig, margin=0.08)
    assert not overflow, "text outside the canvas: " + "; ".join(overflow)
    rend = fig.canvas.get_renderer()
    ys = [t.get_window_extent(renderer=rend).y0 / fig.dpi
          for t in fig.findobj(matplotlib.text.Text)
          if t.get_text().strip() and t.get_visible()]
    bottom_margin = min(ys)

    out = save_all(fig, OUT)
    plt.close(fig)

    # --- findings, printed not asserted ------------------------------------
    print(f"font            : {resolved['font']} (Avenir present: {resolved['avenir']})")
    print(f"figure          : {W*25.4:.0f} x {H*25.4:.0f} mm, "
          f"bottom margin {bottom_margin*25.4:.1f} mm")
    print("rule alignment  : " + ", ".join(f"{k} {v*25.4:+.3f} mm" for k, v in off.items()))
    print(f"construct       : CRE {prov['cre_bp']} + minP {con['minp']} | TSS +{con['leader']} "
          f"| {con['fp_name']} {con['fp']} + polyA {con['polya']} at {con['site']} "
          f"chr{con['chrom']}:{con['pos']}")
    print(f"stage bins      : {f['n_present']} of {f['n_vocab']} run; absent {f['absent']}")
    print(f"burden window   : {f['win_lo']:.1f}-{f['win_hi']:.1f} %")
    print(f"burden late     : {f['late_lo']:.1f}-{f['late_hi']:.1f} %")
    print(f"burden early    : {f['early_lo']:.1f}-{f['early_hi']:.1f} % on n = 12-14, not comparable")
    print(f"log-gap window  : {f['lg_win_lo']:.3f}-{f['lg_win_hi']:.3f}  (eps 0)")
    print(f"log-gap late    : {f['lg_late_lo']:.3f}-{f['lg_late_hi']:.3f}  (eps 0)")
    print(f"eps 0 -> 0.1    : max {f['eps_max']:.4f}, median {f['eps_med']:.4f}")
    print(f"denominator     : {f['nbg_lo']}-{f['nbg_hi']}, jump {f['nbg_jump']:.2f}x at 14-21")
    print(f"target peak bin : {f['peak_bins']}")
    for d in ("random_seed_42", "noto_v2", "foxa2"):
        r = f["decomp"][d]
        print(f"  decomp {d:<15}: target {r['target']:.3f} + background {r['background']:.3f} "
              f"= {r['lost']:.3f} lost ln-gap, target share {r['share']:.1f}%")
    print(f"wrote           : {', '.join(str(p) for p in out.values())}")


if __name__ == "__main__":
    main()
