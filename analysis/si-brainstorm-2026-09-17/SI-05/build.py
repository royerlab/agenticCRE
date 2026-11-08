#!/usr/bin/env python3
"""SI-05: changing the objective moves the design, and epsilon is part of the objective.

Regenerated from frozen observed model outputs. No model calls, no random numbers, and
no number typed in by hand: every figure on the page is re-derived from the three CSVs
in data/ on every build, and asserted before anything is drawn.

What changed in round 3, and why
--------------------------------
An independent review of round 2 found six things. Each fix changes what is DRAWN or
what is CLAIMED, never an assert.

* Panel a claimed "the objective ALONE decides where a design lands". One matched sweep
  on one model and one scaffold cannot carry "alone", and cannot carry generality across
  models, scaffolds or searches. The title now says what was measured: changing the
  objective separates the designs of one matched sweep.
* Panel a reported an UNPAIRED Mann-Whitney on arms the same panel said were seed-
  matched. The matching is now used: ``paired_stats`` pairs the two extreme arms
  seed-for-seed, and the panel reports the signed-rank result over 20 matched pairs.
  The unpaired U values move to the caption.
* The T - B arm's n = 17 against the others' n = 20 was left unexplained, which reads
  as three lost runs. It is deduplication, and the build now DERIVES it: seeds 0, 42
  and 999 of that arm produced sequences byte-identical to three seed-exploration rows,
  and the deduplicated table counts them there. ``dedup_story`` asserts the mapping.
* The footer asserted the legacy scaffold and a 10x activity inflation as facts and then
  retracted both in a separate block below. The 10x figure is not reproducible from these
  inputs -- this item holds BOTH loci, and their activity ranges overlap -- so the page
  no longer states it. ``scaffold_check`` derives the two ranges and prints them, and the
  qualification now sits in the same sentence as the claim instead of under it.
* Panel d's stacks carried up to seven segments a reader cannot decode. Each side is now
  at most two segments: the single largest family when it is strictly largest, and one
  named remainder. ``check_all_segments_named`` asserts that nothing is drawn unlabelled.
* Panel d's title said the heuristic weights 14-17% of hits. The archived scanner also
  defines an IRX family the frozen table has no column for, so 14-17% is what the TWELVE
  RECORDED families carry, and the title now says that.
* Essential annotations were set in mid grey at 6 pt and were the limiting feature at
  170 mm. Every annotation a reader must read is now in the page's darkest ink; grey is
  left to context. Arm labels keep their colour as a filled swatch and set their words
  dark, because amber and purple at 6 pt do not hold contrast on white.

What changed in round 4
-----------------------
* Panel a's statistic sat above four arms without naming the two it tested. It now names
  them: target only against log gap at eps = 0.1, over their 20 shared seeds, and says
  the p-value holds on each axis separately.
* Three of the 53 grey points ARE outputs of the T - B arm, filed under an earlier
  campaign's identifier by deduplication. Grey alone said they fell outside the
  experiment. They keep the grey fill of the table that records them and take the T - B
  arm's colour as a ring, so both facts are on the page. The unmatched note now says 50.
* Row 1 grew and row 2 shrank. Panel a is 3.26 x 2.22 in against 3.20 x 1.95, panel b
  2.10 x 2.10 against 1.95 x 1.95, and row 2 lost 0.02 in of height and most of its
  heading text. The picks and the motif census stay on this page: they are the recorded
  outcome of the same sweep, and moving them would create a supplementary item nothing
  else in this set knows about.
* The footer stated the chr4 and pIGLET activity ranges beside a quoted "10x inflated"
  figure, which invites the cross-scaffold comparison the figure exists to prevent. The
  page now carries the flag and the prohibition; ``scaffold_check`` still derives both
  ranges and still asserts them, and they are printed to the build log and the caption.
  The footer falls from about 135 word and number tokens to about 70.
* The hit census read as part of panel c. It now carries its own count scale on its own
  bottom spine, aligned with panel d's, so strip length is readable as hits.
* The eps = 0.01 leader ran three quarters of the way to that arm's LEFTMOST point, which
  is an isolated observation across the panel. It now ends 5 px short of the arm's point
  NEAREST the label, measured in display space, so the gap matches the other labels.
* The arm labels dropped "n of 20". All four arms ran the same 20 seeds, so the
  denominator is uniform and belongs in the scope line once; the build asserts the
  manifest holds 20 runs for each of the four arms rather than taking that on trust.

Honesty constraints enforced here rather than left to the caption
-----------------------------------------------------------------
* Every log gap carries its epsilon, in the axis label or beside the number.
* ``claimed_log_gap`` is never read: 28 of its 45 populated rows hold T - B, not a log
  ratio. Every log gap is recomputed from the stored T and B.
* Panel a is chr4 / MHB_default only. The 16 pIGLET14a / pIGLET24b candidates sit in a
  different landing pad and are kept off every axis that carries absolute activity.
* No polygraph / naturalness / OOD value reaches this figure. ``check_no_polygraph``
  asserts it three ways -- by column name, by requiring every undeclared numeric column
  to be integer-valued, and by taking every value near the retracted 0.924 and requiring
  it to sit in a column this build independently recomputes from the stored T and B.

Colour, one name per colour on this page
----------------------------------------
Okabe-Ito via agstyle, nothing else. Panel a gives each objective arm one hue and makes
the log-gap(eps=0.1) arm -- the manuscript's own default objective -- the accent; the 53
candidates outside the sweep are chrome grey because they are context, not argument. Panel c uses
target blue against an open grey background ring. Panels b and d both use vermillion for
ONE idea, a reduction: what a non-zero epsilon takes out of a log gap, and the families
that pull a grammar score below zero. The hit census spends no data colour at all,
because a census is not a signed quantity.
"""
from __future__ import annotations

import re
import sys
import textwrap
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import kruskal, mannwhitneyu, spearmanr, wilcoxon

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "manuscript-figs" / "harness"))
from agstyle import (  # noqa: E402
    apply, ax_at, tint, width_in, save_all, panel_letter,
    WONG, GREY, STRUCT, BODY, SMALL, TINY, tidy, EMPH_CHAIN,
)

HERE = Path(__file__).resolve().parent
#: Where the renders land. Unset, they stay in this tree under ``_render/``, mirroring the
#: manuscript layout; the installer sets AGCRE_MS_ROOT to a manuscript checkout. Nothing
#: writes into the manuscript repo by default.
import os  # noqa: E402
_MS_ROOT = Path(os.environ.get("AGCRE_MS_ROOT",
                               Path(__file__).resolve().parents[1] / "_render"))
OUT = _MS_ROOT / "supp_figures/Fig1_agent-architecture/FigS_pareto_picks/SI-05"

#: This item's epsilon. Printed with every log gap on the page. It varies across the SI
#: set (0 for SI-X3, 0.01 for SI-06, 0.1 here), so a log gap is not comparable between
#: items and the figure may never show one without its epsilon.
EPS = 0.1
EPS_SHOWN = (0.0, 0.01, 0.1)

#: The retracted naturalness value. Guarded for by number, not only by column name.
RETRACTED = 0.924

#: The hand-set weights of the archived MHB grammar scanner, read off
#: reference_scripts/05_mhb_grammar_scan.py. Positive and negative are WEIGHT SIGNS that
#: a person chose, not measured regulatory effects; the panel says so. The build
#: reproduces the stored scores from these and fails if it cannot.
WEIGHT = {
    "PAX": 3.0, "MEIS_PKNOX": 2.0, "HES_BHLH": 2.0, "LEF_TCF": 1.5, "BARHL": 1.5,
    "LHX_ISL": 1.0, "POU": 1.0, "SOX": 1.0,
    "HOX": -2.0, "GATA": -1.5, "RHOX_GFI": -1.0, "IRF_NFKB": -1.0,
}

#: Columns allowed to hold a non-integer value. Everything else numeric in the frozen
#: inputs is a count or a flag, so a continuous score cannot enter unnoticed.
FLOAT_OK = {"target_mean", "background_mean", "claimed_log_gap", "simple_gap",
            "log_gap", "mhb_score"}

#: Columns this build independently recomputes from the stored T and B. A value near the
#: retracted 0.924 is only admissible if it lives in one of these.
REPRODUCED = {"log_gap", "simple_gap", "target_mean", "background_mean"}

#: The four arms of the matched sweep, in the order they are argued about: the objective
#: that chases activity, the one that chases a difference, and the two that chase a log
#: ratio and differ only in epsilon.
ARMS = [
    ("pareto-sweep/target_only",      "target only",        WONG["purple"]),
    ("pareto-sweep/simple",           "T − B",              WONG["amber"]),
    ("pareto-sweep/log_gap_eps001",   "log gap, ε = 0.01",  WONG["green"]),
    ("pareto-sweep/log_gap_eps01",    "log gap, ε = 0.1",   WONG["blue"]),
]
EXTREME = ("pareto-sweep/target_only", "pareto-sweep/log_gap_eps01")
ACCENT_ARM = "pareto-sweep/log_gap_eps01"   # the manuscript's default objective
DROP = WONG["vermillion"]                   # "a reduction", in panels b and d only

PICK_SHORT = ["ISM-random_seed42", "ISMps-simple-seed_888", "AD-exploit-her5_c1_C"]

#: The most words and numbers this page may ask a reader to read, outside the axis ticks.
#: A ceiling to cut against, never a number to raise: see :func:`count_tokens`.
#:
#: Round 4's reviewer counted about 350 and named the page's text as what a reader fights
#: at 170 mm; the budget was set at 300 and round 5 measured 294. Round 5's reviewer asked
#: for about 230. That number is not reachable while the page keeps the three disclosures
#: it is required to carry -- the epsilon definition, the scaffold provenance and the
#: model-prediction scope, which are 60 tokens between them even after this round's
#: rewrite -- so the budget falls to 265 instead, a real cut of about a tenth, and the
#: shortfall is reported rather than bought by deleting a disclosure.
TOKEN_BUDGET = 265


def arm_name(key):
    """One spelling for an objective, used by its direct label and by the statistic that
    names it. Two spellings of one arm on one panel is the drift this dict prevents."""
    return dict((k, lab) for k, lab, _ in ARMS)[key]


# ---------------------------------------------------------------------------
# Data.  Everything the figure prints is derived here and asserted here.
# ---------------------------------------------------------------------------

def log_gap(T, B, eps):
    """The only definition of a log gap this project uses. Epsilon is an argument,
    never a default, so no call site can omit it."""
    return np.log((np.asarray(T, float) + eps) / (np.asarray(B, float) + eps))


def seed_of(run_label):
    """The random seed a sweep row was produced under, read off its run label."""
    return str(run_label).split("/")[-1]


def load():
    m = pd.read_csv(HERE / "data/metrics.csv")
    n = pd.read_csv(HERE / "data/manifest.csv")
    p = pd.read_csv(HERE / "data/picked3_summary.csv")
    # The first column of this table is NAMED "sequence" but HOLDS seq_ids. Renaming it
    # on load keeps every join in this file honest about what it joins on.
    g = pd.read_csv(HERE / "data/all_seqs_mhb_score.csv").rename(
        columns={"sequence": "seq_id"}).set_index("seq_id")
    assert not g.index.str.fullmatch(r"[ACGT]+").any(), \
        "all_seqs_mhb_score.csv first column now holds DNA, not seq_ids; fix the join"
    return m, n, p, g


def check_integrity(m, p, g):
    """The invariants the previous builds asserted, kept whole. Each can fail."""
    assert len(m) == 146 and m.sequence.nunique() == 146
    assert m.native_locus.value_counts().to_dict() == {
        "MHB_default": 130, "pIGLET14a": 8, "pIGLET24b": 8}
    # The stored log_gap column is a log ratio at eps = 0.1 for every row.
    assert np.allclose(m.log_gap, log_gap(m.target_mean, m.background_mean, EPS))
    assert len(g) == 146 and set(g.index) == set(m.seq_id)
    # The motif table's own copy of T, B and log gap must agree with metrics.csv. Two
    # independent views of one quantity; disagreement is the cheapest bug detector here.
    mm = m.set_index("seq_id").loc[g.index]
    for col in ("target_mean", "background_mean", "log_gap"):
        assert np.allclose(g[col].to_numpy(float), mm[col].to_numpy(float)), col
    # The three picks join by exact seq_id AND exact 200 bp sequence.
    assert list(p.seq_id) == PICK_SHORT
    for _, r in p.iterrows():
        s = m.set_index("seq_id").loc[r.seq_id]
        assert s.sequence == r.sequence
        assert len(r.sequence) == 200
        assert np.allclose(
            s[["target_mean", "background_mean", "log_gap"]].astype(float),
            r[["target_mean", "background_mean", "log_gap"]].astype(float))
        assert g.loc[r.seq_id, "mhb_score"] == r.mhb_score


def check_no_polygraph(frames):
    """BLOCKER. No polygraph / naturalness / OOD value may reach this panel.

    A naturalness score of 0.924 against a 5-sequence reference was retracted on
    2026-09-17 as invalid; anything predating the 2026-07-23 fail-closed fix used a
    synthetic fallback reference and must not be shown as clean.

    Three independent guards, because a name check alone only catches a column somebody
    named honestly, and a shape check alone never looks at the retracted number:

    1. No column name may contain a banned word.
    2. Every numeric column outside :data:`FLOAT_OK` must be integer-valued. The frozen
       inputs are counts and flags apart from the six declared activity / gap / score
       columns, so a continuous score in [0, 1] -- which is what a naturalness, OOD or
       polygraph value is -- cannot arrive without tripping this, whatever it is called.
    3. Every value within 0.005 of the retracted 0.924 is enumerated, and each must sit
       in a column this build independently recomputes from the stored T and B. Two do:
       both are log gaps of 0.1-arm candidates, and ``check_integrity`` has already
       reproduced the whole log_gap column from T and B to 4e-16. A naturalness score
       cannot pass that, because nothing here reproduces it.

    All three can fail: add such a column, or such a value, to any frozen table and the
    build stops. Returns the near-0.924 values it cleared, which main() prints.
    """
    banned = ("polygraph", "natural", "ood", "quick_ood", "composite_score")
    floats, near = [], []
    for name, f in frames.items():
        cols = [str(c) for c in f.columns] + ([f.index.name] if f.index.name else [])
        hit = [c for c in cols for b in banned if b in c.lower()]
        assert not hit, f"retracted naturalness/OOD column reached {name}: {hit}"
        for c in f.select_dtypes("number").columns:
            v = f[c].dropna().to_numpy(float)
            if str(c) not in FLOAT_OK and v.size and not np.allclose(v, np.round(v)):
                floats.append(f"{name}.{c}")
            close = v[np.abs(v - RETRACTED) < 0.005]
            for x in close:
                near.append((f"{name}.{c}", float(x), str(c) in REPRODUCED))
    assert not floats, (
        "undeclared continuous column in a frozen input, which is the shape a retracted "
        f"naturalness / OOD score takes: {floats}")
    unexplained = [n for n in near if not n[2]]
    assert not unexplained, (
        f"a value within 0.005 of the retracted {RETRACTED} sits in a column this build "
        f"does not recompute from T and B, so it cannot be shown as clean: {unexplained}")
    assert near, (
        "no value near the retracted 0.924 was found at all, so guard 3 proved nothing "
        "this build; check the inputs rather than deleting the guard")
    return near


def check_claimed_log_gap_unused(m):
    """The stored claimed_log_gap column mixes two definitions, so the build ignores it.
    Assert that it really is mixed, so this note cannot quietly become false."""
    vc = m.gap_definition.value_counts().to_dict()
    assert vc.get("simple_T_minus_B", 0) == 28 and vc.get("log_ratio_eps0.1", 0) == 17
    assert int(m.claimed_log_gap.notna().sum()) == 45
    return vc


def check_weights_against_scanner():
    """Read the archived scanner and confirm every weight this file uses.

    :data:`WEIGHT` was a hand-copied constant whose only check was that it reproduced
    the three stored scores. That is a strong check and it is not the same thing as the
    weights being right: a family with no hits in these three picks could carry a wrong
    weight and the build would never notice. This parses the scanner's two weight tables
    and compares them family by family, with the sign restored.

    It also DERIVES the IRX fact the footer prints: the scanner defines IRX at +1 and
    the frozen score table has no IRX column, so IRX hits fell into "other". The footer
    calls panel d's figure a floor because of that, and the sentence is now a derivation
    rather than a note somebody wrote down.
    """
    src = (HERE / "reference_scripts/05_mhb_grammar_scan.py").read_text()
    found = {}
    for block, sign in (("MHB_POSITIVE", +1.0), ("MHB_ANTI", -1.0)):
        body = src.split(f"{block} = [", 1)[1].split("\n]", 1)[0]
        for name, w in re.findall(r'\(\s*"([A-Z_]+)"\s*,.*?,\s*([0-9.]+)\s*\)', body,
                                  re.S):
            found[name] = sign * float(w)
    assert found, "could not parse a single weight out of the archived scanner"
    missing = sorted(set(WEIGHT) - set(found))
    wrong = {k: (WEIGHT[k], found[k]) for k in WEIGHT
             if k in found and abs(WEIGHT[k] - found[k]) > 1e-9}
    assert not missing and not wrong, (
        f"this file's weights disagree with the archived scanner: missing {missing}, "
        f"differing {wrong}")
    extra = sorted(set(found) - set(WEIGHT))
    assert extra == ["IRX"] and found["IRX"] == 1.0, (
        "the archived scanner's family list changed; the footer's IRX sentence and "
        f"panel d's 'the 12 recorded families' both depend on it. Extra: {extra}")
    return found


def sweep_stats(m, n):
    """Panel a's finding, recomputed. Returns the arm frames and the test results."""
    arms = {k: m[m.sub_source.eq(k)] for k, _, _ in ARMS}
    assert sum(len(a) for a in arms.values()) == 77
    # The arm labels used to each carry "n of 20". All four arms RAN 20 seeds, so that
    # denominator is uniform and belongs in the scope line once rather than on four
    # labels. It is derived from the pre-deduplication manifest here, not taken on trust,
    # because the scope line now makes the claim for all four arms at once.
    pre = n[n.sub_source.isin([k for k, _, _ in ARMS])].sub_source.value_counts().to_dict()
    assert set(pre) == {k for k, _, _ in ARMS} and set(pre.values()) == {20}, (
        "the four sweep arms are no longer 20 runs each, so panel a's scope line may not "
        f"say 'the same 20 seeds': {pre}")
    # The INSERTION LOCUS is in the frozen tables and is therefore a derivation. The
    # REPORTER CONSTRUCT (legacy EBFP) is not: no column of any frozen input names it, and
    # it reaches this item from the prior audit. Round 4 collapsed the two into one word,
    # "scaffold", so panel a stated as fact the same thing the footer flagged as inherited.
    # The panel now prints only the locus and the footer carries the construct, which is
    # why this returns the locus name instead of letting main() type it.
    loci = set().union(*(set(a.native_locus) for a in arms.values()))
    assert loci == {"MHB_default"}, \
        f"a sweep arm left chr4/MHB_default; panel a's shared activity axis is unsafe: {loci}"
    assert not [c for c in m.columns
                if any(w in str(c).lower() for w in ("reporter", "ebfp", "construct"))], \
        ("a frozen input now names the reporter construct, so the footer may stop calling "
         "it inherited and panel a may name it")

    t_only, eps01 = arms[EXTREME[0]], arms[EXTREME[1]]
    n1, n2 = len(t_only), len(eps01)

    # "Changing the objective separates the designs" is only about the OBJECTIVE if
    # nothing else differs, so the seeds have to be checked rather than assumed. They
    # are: all four arms are the same ISM-pareto-sweep scheme run over the same random
    # seeds, and the two extreme arms are matched 20-for-20.
    seeds = {k: set(seed_of(x) for x in a.run_label) for k, a in arms.items()}
    assert set(m[m.sub_source.str.startswith("pareto-sweep")].scheme) == {"ISM-pareto-sweep"}
    assert seeds[EXTREME[0]] == seeds[EXTREME[1]], \
        "the two extreme arms are no longer seed-matched; panel a may not pair them"
    shared_all = set.intersection(*seeds.values())
    assert len(shared_all) == 17 and len(set.union(*seeds.values())) == 20, \
        "the sweep's seed coverage moved; restate it on the panel"
    n_seed = len(seeds[ACCENT_ARM])

    # The UNPAIRED test, kept because the caption quotes it and because perfect
    # separation is a property of the two samples that the paired test does not state.
    u_T = mannwhitneyu(t_only.target_mean, eps01.target_mean)
    u_G = mannwhitneyu(t_only.log_gap, eps01.log_gap)
    assert u_T.statistic == n1 * n2 and u_G.statistic == 0.0, \
        "target-only and log-gap(eps=0.1) no longer separate perfectly; retitle panel a"
    assert t_only.target_mean.min() > eps01.target_mean.max()
    assert t_only.log_gap.max() < eps01.log_gap.min()

    # The two ranges the panel DRAWS, on each axis, for each extreme arm. The title
    # claims the arms separate on both axes, so the panel has to show both intervals.
    rng = {k: dict(x=(arms[k].log_gap.min(), arms[k].log_gap.max()),
                   y=(arms[k].target_mean.min(), arms[k].target_mean.max()))
           for k in EXTREME}
    assert rng[EXTREME[0]]["x"][1] < rng[EXTREME[1]]["x"][0]
    assert rng[EXTREME[1]]["y"][1] < rng[EXTREME[0]]["y"][0]

    kw_T = kruskal(*[a.target_mean for a in arms.values()])
    kw_G = kruskal(*[a.log_gap for a in arms.values()])
    # The two log-gap arms differ only in epsilon.
    e_T = mannwhitneyu(eps01.target_mean, arms["pareto-sweep/log_gap_eps001"].target_mean)
    e_G = mannwhitneyu(eps01.log_gap, arms["pareto-sweep/log_gap_eps001"].log_gap)
    assert e_T.pvalue < 0.01 and e_G.pvalue < 0.01, \
        "the two log-gap arms no longer separate; panel a's epsilon claim must change"
    return arms, dict(u_T=u_T, u_G=u_G, kw_T=kw_T, kw_G=kw_G, e_T=e_T, e_G=e_G,
                      n_pair=n1 * n2, n_seed=n_seed, n_shared=len(shared_all), rng=rng,
                      locus=sorted(loci)[0], n_arm=len(ARMS))


def paired_stats(arms):
    """Panel a's on-page statistic, computed the way the design was run.

    The two extreme arms are the same 20 seeds optimised under two objectives, so the
    unit of comparison is the SEED, not the sequence. Round 2 reported an unpaired
    Mann-Whitney on a matched design, which throws the pairing away and invites the
    objection that the arms are two populations. This pairs them seed for seed and
    reports the signed-rank result over the 20 differences.
    """
    A = arms[EXTREME[0]].copy()
    B = arms[EXTREME[1]].copy()
    A["seed"], B["seed"] = A.run_label.map(seed_of), B.run_label.map(seed_of)
    assert A.seed.is_unique and B.seed.is_unique, \
        "a seed appears twice in an extreme arm; the pairing is not one-to-one"
    seeds = sorted(set(A.seed) & set(B.seed))
    assert len(seeds) == len(A) == len(B) == 20, \
        f"the extreme arms are no longer a complete 20-for-20 pairing ({len(seeds)})"
    A, B = A.set_index("seed").loc[seeds], B.set_index("seed").loc[seeds]
    dT = A.target_mean.to_numpy(float) - B.target_mean.to_numpy(float)
    dG = A.log_gap.to_numpy(float) - B.log_gap.to_numpy(float)
    assert (dT > 0).all() and (dG < 0).all(), \
        "a seed-matched pair now moves against the others; panel a may not say 20 of 20"
    w_T, w_G = wilcoxon(dT), wilcoxon(dG)
    assert w_T.statistic == 0 and w_G.statistic == 0, \
        "the signed-rank statistic is no longer at its floor; restate panel a's line"
    return dict(n=len(seeds), dT=dT, dG=dG, p=max(w_T.pvalue, w_G.pvalue),
                w=w_T.statistic)


def dedup_story(m, n):
    """Why the T - B arm shows 17 of 20, derived rather than left as a gap.

    A reader who sees three arms of 20 and one of 17 reads three lost runs. The runs are
    not lost: three of that arm's outputs are byte-identical to sequences already listed
    under an earlier campaign, and the deduplicated master table counts them there. This
    recovers each one by exact 200 bp sequence and asserts the mapping, so the sentence
    the panel prints is a derivation and not a story.
    """
    man = n[n.sub_source.eq("pareto-sweep/simple")].copy()
    cur = m[m.sub_source.eq("pareto-sweep/simple")].copy()
    man["seed"], cur["seed"] = man.run_label.map(seed_of), cur.run_label.map(seed_of)
    assert len(man) == 20 and len(cur) == 17, \
        f"the T - B arm's pre/post-dedup counts moved ({len(man)}/{len(cur)})"
    missing = sorted(set(man.seed) - set(cur.seed))
    assert len(missing) == 3, f"{len(missing)} T - B seeds are unaccounted for"
    landed = []
    by_seq = m.set_index("sequence")
    for s in missing:
        row = man[man.seed.eq(s)].iloc[0]
        assert row.sequence in by_seq.index, (
            f"T - B seed {s} produced a sequence that is in NO master row; it is a lost "
            "run, not a duplicate, and panel a must say so")
        hit = by_seq.loc[row.sequence]
        assert hit.sub_source != "pareto-sweep/simple"
        landed.append((s, str(hit.seq_id), str(hit.sub_source)))
    assert {x[2] for x in landed} == {"seed-exploration"}, \
        f"the three duplicates no longer all land in seed-exploration: {landed}"
    return landed


def scaffold_check(m):
    """What this item's own inputs can and cannot say about the scaffold.

    The supplement elsewhere states that absolute activity on the legacy chr4 + EBFP
    reporter runs about ten times the current pIGLET reporter. SI-05 is the one item
    that holds BOTH loci, so it is the one item that can look. It does not reproduce a
    factor of ten: the ranges overlap. The sequences are not matched and the chr4
    maximum comes from an objective that chased activity directly, so this is not a
    refutation either -- it is a measurement the page prints instead of a number it
    cannot support.
    """
    chr4 = m[m.native_locus.eq("MHB_default")].target_mean
    cross = m[m.native_locus.ne("MHB_default")].target_mean
    assert len(chr4) == 130 and len(cross) == 16
    out = dict(chr4=(float(chr4.min()), float(chr4.max()), float(chr4.median())),
               cross=(float(cross.min()), float(cross.max()), float(cross.median())),
               n_cross=len(cross))
    assert out["chr4"][2] < 10 * out["cross"][2], (
        "the two loci's median activities now DO sit a factor of ten apart; the footer "
        "may state the inflation figure instead of qualifying it")
    assert out["chr4"][1] > out["cross"][1], \
        "chr4 no longer reaches higher activity than the cross-locus set; restate it"
    return out


def eps_effect(m):
    """Panel b's findings, each on the denominator that makes it honest.

    WHY THE RANK IS NOT POOLED, which is round 5's finding and round 5 is right.
    Two of this panel's three numbers are properties of ONE candidate, computed from that
    candidate's own stored T and B: whether epsilon lowered its log gap, and by what
    factor. Neither cares what else is in the table. A RANK does. Epsilon is an ADDITIVE
    constant, so what it does to a log ratio depends on the scale T and B are measured
    on -- multiply both by a constant and the eps = 0 ratio is unchanged while the
    eps = 0.1 ratio is not. The 16 pIGLET candidates sit in a different landing pad from
    the 130 chr4 ones, and this figure's own footer forbids comparing activity across
    them. A rank pooled over both is numerically defined and is not a statement about
    comparable specificity.

    So the rank the PAGE prints is computed inside the 130 matched-locus candidates and
    names that denominator. The pooled rank is kept as an explicitly labelled numerical
    audit, in the build log and the caption. The scatter still draws all 146, because
    each point is one candidate against itself, and the 16 are open rings the page says
    are not ranked.

    The median shrink factor is still quoted over all 146. The build PROVES that is
    harmless instead of asserting it: it recomputes the median inside the 130 and fails
    if the two come apart. The two annotated candidates must both be matched-locus, or
    the page would be marking a point whose epsilon sits on a scale it never established.

    The largest fold reduction and the largest rank move are different sequences, and the
    build asserts they are, so a panel that marks both cannot merge them.
    """
    T, B = m.target_mean.to_numpy(float), m.background_mean.to_numpy(float)
    g0, g1 = log_gap(T, B, 0.0), log_gap(T, B, EPS)
    assert np.all(g0 >= g1 - 1e-12), "eps = 0.1 should never raise a log gap"
    ratio = g0 / g1
    ids = m.seq_id.to_numpy()
    chr4 = m.native_locus.eq("MHB_default").to_numpy()
    assert int(chr4.sum()) == 130 and int((~chr4).sum()) == 16

    def ranks(mask, what):
        a, b = g0[mask], g1[mask]
        r0 = pd.Series(-a).rank(method="min").to_numpy()
        r1 = pd.Series(-b).rank(method="min").to_numpy()
        k = int(np.argmax(np.abs(r0 - r1)))
        return dict(what=what, id=str(ids[mask][k]), r0=int(r0[k]), r1=int(r1[k]),
                    shift=int(abs(r0[k] - r1[k])), n=int(mask.sum()),
                    rho=float(spearmanr(a, b).statistic))

    within = ranks(chr4, "130 matched-locus candidates")          # what the page prints
    pooled = ranks(np.ones(len(m), bool), "all 146, pooled")      # caption audit only

    med_all, med_chr4 = float(np.median(ratio)), float(np.median(ratio[chr4]))
    assert abs(med_all - med_chr4) < 0.005, (
        f"the pooled median shrink {med_all:.4f} and the matched-locus median "
        f"{med_chr4:.4f} have come apart, so the page may no longer quote one figure "
        "over all 146; print the matched-locus median instead")

    i_ratio = int(np.argmax(ratio))
    i_shift = int(np.flatnonzero(ids == within["id"])[0])
    assert chr4[i_ratio] and chr4[i_shift], (
        "an annotated candidate is now off the matched locus, so its epsilon sits on a "
        "scale this panel does not establish; re-argue the annotation")
    assert ratio.max() > 2.0 and within["shift"] > 30, \
        "the epsilon effect shrank; panel b's annotated numbers must be re-argued"
    assert i_ratio != i_shift, (
        "the largest fold reduction and the largest rank move are now the same candidate; "
        "panel b must stop marking them as two")
    return dict(g0=g0, g1=g1, ratio=ratio, chr4=chr4, rho=within["rho"],
                max_ratio=float(ratio.max()), med_ratio=med_all, med_chr4=med_chr4,
                max_shift=within["shift"], n=len(m), n_rank=within["n"],
                worst_ratio_id=str(ids[i_ratio]), worst_shift_id=within["id"],
                worst_ratio_xy=(g1[i_ratio], g0[i_ratio]),
                worst_ratio_g=(g0[i_ratio], g1[i_ratio]),
                worst_shift_xy=(g1[i_shift], g0[i_shift]),
                worst_shift_ranks=(within["r0"], within["r1"]),
                pooled=pooled,
                max_abs_id=str(ids[int(np.argmax(g0 - g1))]),
                max_abs=float(np.max(g0 - g1)))


def fam(name):
    """A motif family's display name. One spelling, used by the panel and the caption."""
    return name.replace("_", "/")


def collapse(items):
    """Reduce one side of one row to segments a reader can actually decode.

    Round 2 drew up to seven segments a side. The boundaries implied a decomposition the
    reader could recover, and they could not: nothing but the widest segment carried a
    name. This names the largest family ONLY where it is strictly largest, and puts
    everything else into one remainder segment that says how many families it holds. A
    tied maximum names nothing, because calling one of two equal families "the largest"
    is an assertion the data does not make.

    Returns [(label, value, is_family)], in draw order outward from zero.
    """
    if not items:
        return []
    items = sorted(items, key=lambda t: -abs(t[1]))
    if len(items) == 1:
        return [(fam(items[0][0]), items[0][1], True)]
    if abs(items[0][1]) > abs(items[1][1]) + 1e-9:
        rest = sum(v for _, v in items[1:])
        return [(fam(items[0][0]), items[0][1], True),
                (f"{len(items) - 1} more", rest, False)]
    return [(f"{len(items)} families", sum(v for _, v in items), False)]


def grammar(p, g):
    """Panel d: signed contribution = hit count x weight, reproducing the stored score,
    and the hit census the contribution bars cannot show."""
    rows = []
    for _, r in p.iterrows():
        row = g.loc[r.seq_id]
        contrib = {f: WEIGHT[f] * int(row[f]) for f in WEIGHT if int(row[f])}
        total = sum(contrib.values())
        assert abs(total - float(row.mhb_score)) < 1e-9, \
            f"recomputed grammar score for {r.seq_id} does not reproduce the stored one"
        n_weighted = int(row.n_positive) + int(row.n_anti)
        assert n_weighted + int(row.other) == int(row.n_total)
        pos = collapse([(f, v) for f, v in contrib.items() if v > 0])
        neg = collapse([(f, v) for f, v in contrib.items() if v < 0])
        # The collapse may not change the arithmetic: each side's segments must still
        # sum to that side's contribution, and the two sides to the stored score.
        assert abs(sum(v for _, v, _ in pos) + sum(v for _, v, _ in neg) - total) < 1e-9
        assert len(pos) <= 2 and len(neg) <= 2
        rows.append(dict(seq_id=r.seq_id, contrib=contrib, total=total, pos=pos, neg=neg,
                         n_total=int(row.n_total), other=int(row.other),
                         n_weighted=n_weighted, n_fam=len(contrib)))
    # The denominator the panel must make visible: most of the scan carries no weight.
    assert all(x["other"] / x["n_total"] > 0.8 for x in rows), \
        "the unweighted 'other' fraction fell below 80%; panel d's denominator claim moved"
    # The scanner defines an IRX family at weight +1 that the frozen table has no column
    # for. Assert the absence so this stays a stated unknown and not a silent one, and so
    # the title's "the 12 recorded families" keeps its count.
    assert "IRX" not in g.columns and len(WEIGHT) == 12
    frac = [x["n_weighted"] / x["n_total"] for x in rows]
    span = (int(round(100 * min(frac))), int(round(100 * max(frac))))
    assert span[0] < span[1], "the weighted fraction no longer varies; restate the title"
    return rows, span


# ---------------------------------------------------------------------------
# Layout.  Absolute inches from the top-left; the height is the sum at the end.
# ---------------------------------------------------------------------------

W = width_in("full")              # 170 mm
MARGIN_L, MARGIN_R = 0.30, 0.30
RIGHT = W - MARGIN_R              # 6.39 in: nothing may cross this

# row 1 -- the matched sweep and the epsilon effect, which carry the figure's claim.
# These two panels carry the sentence this figure exists to make, so round 4 spent on
# them every inch row 2 could give up: 11.3 square inches of plotting area against 10.0
# in round 3, with row 2 down from 3.5 to 3.4.
R1_TITLE = 0.20
R1_TOP = 0.74
R1_H = 2.32
B_H = 2.10                        # panel b is square; its height is its width
#: Panel b is shorter than panel a because it is square, so the two are BOTTOM-aligned:
#: one x-axis rule across the row, rather than two a tenth of an inch apart.
B_TOP = R1_TOP + (R1_H - B_H)
A_X, A_W = 0.62, 3.26
B_X, B_W = 4.29, 2.10             # square: both axes are the same quantity

# row 2 -- the recorded picks and what the archived heuristic is made of
R2_TITLE = 3.46
R2_TOP = 3.86
R2_H = 0.88
# Round 5: panel c's three sequence identifiers and nine slash-joined numbers took more
# horizontal space than its activity marks, so the right-hand block read as a table and
# the dumbbells read as an afterthought. The identifiers moved to the caption, the numbers
# are three right-aligned columns under three epsilon heads, and the 0.43 in those two
# changes freed went to the dumbbells: C_W is 1.27 in against round 5's 0.84.
C_NAME_X = 0.30                   # "pick 1", 2, 3; the seq_ids are in the caption
C_X, C_W = 0.62, 1.27
C_EPS_COLS = (2.50, 2.80, 3.10)   # RIGHT edge of each epsilon column, in order
C_EPS_X = C_EPS_COLS[0] - 0.20    # "log gap at eps =", over its own first column
E_X, E_W = 3.34, 0.52             # hit census: the denominator panel d's title claims
D_X, D_W = 4.00, 2.39             # signed contributions

# footer
FOOT_TOP = 5.12
FOOT_DY = 0.137
FOOT_LS = 1.63                    # linespacing that matches FOOT_DY at 6 pt
H = 5.82                          # the assert at the end of main() is the check

_TEXTS: list = []                 # every figure-level text, for the overrun check


def ftext(fig, x_in, y_in, s, size=SMALL, color=None, va="top", ha="left", **kw):
    """Place text by absolute inches and register it for the overrun check."""
    t = fig.text(x_in / W, 1 - y_in / H, s, fontsize=size,
                 color=color or STRUCT["text"], va=va, ha=ha, **kw)
    _TEXTS.append((t, f"@({x_in:.2f},{y_in:.2f}) {s[:44]!r}"))
    return t


def wrap(fig, s, width_in_, size):
    """Wrap *s* so that it MEASURES no wider than *width_in_* at *size*.

    A characters-per-inch constant is a guess that goes stale the moment the font or a
    number's width changes, so this renders a trial line and narrows the wrap until the
    measurement fits. ``check_overruns`` is still the gate; this is what makes it pass.
    """
    r = fig.canvas.get_renderer()

    def measured(txt):
        probe = fig.text(0, 0, txt, fontsize=size)
        w = probe.get_window_extent(r).width / fig.dpi
        probe.remove()
        return w

    n = len(s)
    out = s
    while n > 8:
        out = textwrap.fill(s, n)
        if max(measured(line) for line in out.split("\n")) <= width_in_:
            return out
        n = int(n * 0.92)
    return out


def check_overruns(fig):
    """Nothing this figure prints may cross the right margin or leave the canvas.

    An eyeballed layout drifts the moment a number changes width. This measures every
    registered text after rendering and fails the build if one escapes, which is how a
    label that grew by one digit gets caught instead of shipped.
    """
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    bad = []
    for t, where in _TEXTS:
        bb = t.get_window_extent(r)
        x0, x1 = bb.x0 / fig.dpi, bb.x1 / fig.dpi
        y0, y1 = bb.y0 / fig.dpi, bb.y1 / fig.dpi
        if x1 > RIGHT + 0.02 or x0 < MARGIN_L - 0.17 or y0 < -0.02 or y1 > H + 0.02:
            bad.append(f"{where} -> x[{x0:.2f},{x1:.2f}] y[{y0:.2f},{y1:.2f}]")
    assert not bad, "text leaves the page:\n  " + "\n  ".join(bad)
    return len(_TEXTS)


def check_type_floor(fig, floor=SMALL):
    """Nothing a reader has to read may fall below the 6 pt floor.

    The honesty statements on this page -- the epsilon definition, the scaffold, the
    retracted-naturalness note -- are the text most likely to be shrunk to buy layout
    room, and they are the text that least deserves it. This walks every Text artist
    the figure actually holds, not just the ones this file registered, so a size set
    inside a helper is caught too.
    """
    small = []

    def walk(obj):
        for child in obj.get_children():
            if isinstance(child, matplotlib.text.Text):
                if child.get_text().strip() and child.get_fontsize() < floor - 1e-6:
                    small.append(f"{child.get_fontsize():.1f} pt: {child.get_text()[:48]!r}")
            walk(child)

    walk(fig)
    assert not small, f"type below the {floor} pt floor:\n  " + "\n  ".join(small)
    return floor


def count_tokens(fig, budget):
    """How many words and numbers the page asks a reader to read.

    Round 4's independent reviewer counted about 350 whitespace-separated tokens outside
    the axis ticks and named the page's text, not its marks, as what a reader fights at
    170 mm. A number nobody measures is a number that grows back, so the build measures
    it on every run and fails above *budget*. The tick labels are counted apart, because
    a reader reads a tick scale rather than its words.

    Raising the budget is not a way to pass this. If it fires, cut the text that earns
    least -- which on this page is an explanation the caption can carry.

    It also returns a CENSUS: every body text block with its token count, largest first.
    Round 5 cut the page by guessing which blocks were heavy and re-measuring the total,
    which says whether the cut worked and never says where the text actually is. The
    census says where it is, and main() prints the top of it on every build.
    """
    tally = [0, 0]
    census = []

    def walk(obj, in_axis):
        # A tick label is identified by WHERE IT HANGS, not by asking the axes for a list
        # of them. ``get_xticklabels()`` regenerates the tick list, so the artists it
        # hands back are not always the artists the walk then meets, and the first cut of
        # this counter quietly filed sixty tick numbers under body text and reported 354
        # where the page holds 294.
        here = in_axis or isinstance(obj, (matplotlib.axis.Axis, matplotlib.axis.Tick))
        for child in obj.get_children():
            if isinstance(child, matplotlib.text.Text):
                k = len(child.get_text().split())
                tally[1 if here else 0] += k
                if k and not here:
                    census.append((k, " ".join(child.get_text().split())[:58]))
            walk(child, here)

    walk(fig, False)
    body, tick = tally
    assert body <= budget, (
        f"{body} word and number tokens outside the ticks, over the {budget} this page "
        "allows; cut an explanation into the caption rather than raising the budget")
    return body, tick, sorted(census, reverse=True)


def check_contrast(fig, essential):
    """Every annotation a reader must read is legible against what it sits on.

    Round 2 set the statistics lines, the pick numbers and the panel-d headings in mid
    grey at 6 pt, and the reviewer named that as the limiting feature of the page at
    170 mm. Grey is for context -- the unmatched cloud, an axis note -- and the argument
    is set in STRUCT['text'].

    *essential* holds either a Text, which is measured against paper, or a (Text,
    background colour) pair for a label drawn on a filled segment. Measuring a label on
    a vermillion bar against white OVERSTATES its contrast, which is the error that put
    a 3.9:1 reversed-out word on round 2's panel d, so the background has to be named.
    The floor is 7:1, which is why panel d's fills are tints of their own colour with a
    full-strength stroke rather than solid blocks with text knocked out of them.
    """
    def lum(c):
        r, g, b = matplotlib.colors.to_rgb(c)
        f = [(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4) for v in (r, g, b)]
        return 0.2126 * f[0] + 0.7152 * f[1] + 0.0722 * f[2]

    bad = []
    for item in essential:
        t, bg = item if isinstance(item, tuple) else (item, "white")
        a, b = lum(t.get_color()) + 0.05, lum(bg) + 0.05
        ratio = max(a, b) / min(a, b)
        if ratio < 7.0:
            bad.append(f"{t.get_text()[:40]!r} {t.get_color()} on "
                       f"{matplotlib.colors.to_hex(bg)} -> {ratio:.1f}:1")
    assert not bad, ("an essential annotation is below 7:1 against its own background:"
                     "\n  " + "\n  ".join(bad))
    return len(essential)


def head(fig, letter, letter_x, title_x, text, scope=None, width_=None, row=1,
         scope_color=None, scope_x=None):
    """Panel letter, then a title that states the finding, then an optional scope line.

    The letter sits in its own column to the left of the title so the two cannot
    collide however long the title grows.

    ROW 2'S TITLES ARE SUBORDINATED. Round 5 found that the lower row takes about a
    quarter of the plotting area while carrying a second argument -- what the archived
    motif heuristic is made of -- that the figure's claim does not need, and that its
    titles were set at the same weight as row 1's. They are now set at SMALL in the
    style's heavier cut: still unmistakably titles against 6 pt body text, and no longer
    competing with the two panels that carry the page. No size is invented here; both
    come from agstyle.
    """
    y = R1_TITLE if row == 1 else R2_TITLE
    top = R1_TOP if row == 1 else R2_TOP
    size = BODY if row == 1 else SMALL
    dy = 0.155 if row == 1 else 0.125
    kw = {} if row == 1 else dict(fontfamily=EMPH_CHAIN)
    panel_letter(fig, letter, x=letter_x / W, y=1 - (y - 0.02) / H)
    _TEXTS.append((fig.texts[-1], f"letter {letter}"))
    body = wrap(fig, text, width_ or (RIGHT - title_x), size)
    t = ftext(fig, title_x, y, body, size=size, color=STRUCT["text"], **kw)
    n = body.count("\n") + 1
    last = t
    if scope:
        # A scope line that only SITUATES the panel stays grey. One that CAVEATS it --
        # panel d's -- is argument, and takes the page's dark ink like any other.
        sx = scope_x if scope_x is not None else title_x
        last = ftext(fig, sx, y + dy * n + 0.02,
                     wrap(fig, scope, width_ if scope_x is None else (RIGHT - sx), SMALL),
                     size=SMALL, color=scope_color or GREY["text"])
    # A head that grows by one line walks straight into its own plot, and the overrun
    # check only watches the page edges. Measure the block and fail if it reaches the
    # axes: a title that no longer fits is a title to cut, not a panel to shrink.
    fig.canvas.draw()
    bb = last.get_window_extent(fig.canvas.get_renderer())
    bottom = H - bb.y0 / fig.dpi
    assert bottom <= top - 0.02, (
        f"panel {letter}'s heading reaches {bottom:.2f} in, past its axes at {top:.2f} in; "
        f"shorten the title or the scope line")
    return t


# ---------------------------------------------------------------------------
# Panels
# ---------------------------------------------------------------------------

def _lum(c):
    r, g, b = matplotlib.colors.to_rgb(c)
    f = [(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4) for v in (r, g, b)]
    return 0.2126 * f[0] + 0.7152 * f[1] + 0.0722 * f[2]


def ink(colour, ratio=7.0):
    """The darkest-needed version of a series colour, for setting that series' NAME in.

    Amber at #E69F00 and purple at #CC79A7 are 2.0:1 and 2.9:1 on white, so a 6 pt word
    in either is a word a referee squints at. Round 3 first tried a filled dot in the
    series colour beside a dark label; the dot sat away from its own cloud and read as
    a stray observation, which is worse than a pale word. This keeps the hue and takes
    the lightness down until the type clears *ratio* on paper, so the label is still the
    series' own colour and is still readable. The step is found, not chosen: the loop
    walks down in hundredths and stops at the first value that passes.
    """
    r, g, b = matplotlib.colors.to_rgb(colour)
    for i in range(101):
        k = 1.0 - i / 100
        if 1.05 / (_lum((r * k, g * k, b * k)) + 0.05) >= ratio:
            return (r * k, g * k, b * k)
    raise ValueError(f"{colour} cannot reach {ratio}:1 on white even at black")


def check_no_text_overlap(fig, texts, where, one_line=()):
    """No two of these labels may be drawn on top of each other.

    Panel a's two statistics blocks each measured narrower than the panel and still
    collided, because each was checked alone. A pairwise test is the only one that
    catches that, and it caught it.

    *one_line* names groups of texts that :func:`rich_line` laid end to end as the pieces
    of ONE sentence. Those are meant to abut, so testing them against each other would be
    testing the wrong thing; :func:`rich_line` asserts separately that they abut rather
    than stack. Every other pair, including each piece against every label outside its own
    group, is still tested.
    """
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    group = {}
    for gi, grp in enumerate(one_line):
        for t in grp:
            group[id(t)] = gi
    boxes = [(t, t.get_window_extent(r)) for t in texts]
    bad = []
    for i, (t1, b1) in enumerate(boxes):
        for t2, b2 in boxes[i + 1:]:
            if group.get(id(t1), -1) == group.get(id(t2), -2):
                continue
            if b1.overlaps(b2):
                bad.append(f"{t1.get_text()[:30]!r} over {t2.get_text()[:30]!r}")
    assert not bad, f"labels collide in {where}:\n  " + "\n  ".join(bad)
    return len(texts)


def rich_line(ax, x, y, parts, size=SMALL, family=None, va="top"):
    """One line of text whose pieces carry different colours, laid end to end.

    Panel a's statistic is about TWO of four arms. Round 4 set the whole sentence in one
    ink and named the arms in words, and an independent reviewer still read it as a claim
    over every objective. Setting each arm's NAME in that arm's own ink binds the sentence
    to the two clouds it is about, which no wording does as directly.

    Each piece is measured after it is placed and the next starts where it ended, so the
    line cannot gap or stack however the numbers change width. The assert is that the
    pieces ABUT: a piece that starts left of where the previous one ended is a sentence
    printed on top of itself.
    """
    fig = ax.figure
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    out, cx = [], x
    for s, col in parts:
        kw = dict(fontsize=size, color=col, ha="left", va=va, zorder=6)
        if family:
            kw["fontfamily"] = family
        t = ax.text(cx, y, s, **kw)
        w = t.get_window_extent(r).width
        (x0, _), (x1, _) = ax.transData.inverted().transform([[0.0, 0.0], [w, 0.0]])
        cx += x1 - x0
        out.append(t)
    for a, b in zip(out, out[1:]):
        assert b.get_window_extent(r).x0 >= a.get_window_extent(r).x1 - 1.0, (
            f"{b.get_text()[:24]!r} is drawn back over {a.get_text()[:24]!r}; the pieces "
            "of one line must abut, not stack")
    return out


def panel_a(fig, m, arms, st, pr, shared_ids):
    ax = ax_at(fig, A_X, R1_TOP, A_W, R1_H, frame=True)
    chr4 = m[m.native_locus.eq("MHB_default")]
    swept = pd.concat(arms.values())
    other = chr4[~chr4.seq_id.isin(swept.seq_id)]
    assert len(chr4) == 130 and len(other) == 53

    # Three of those 53 rows ARE outputs of the T - B arm. Deduplication filed them under
    # an earlier campaign's identifier, which is bookkeeping, not a statement that they
    # fell outside the experiment -- and a grey-only mark said exactly that. They keep
    # the grey fill of the table that records them and take the T - B arm's colour as a
    # ring, so a reader sees both memberships instead of one.
    shared = other[other.seq_id.isin(shared_ids)]
    plain = other[~other.seq_id.isin(shared_ids)]
    assert len(shared) == 3 and len(plain) == 50, (
        f"the deduplicated T - B outputs no longer number 3 of the unmatched {len(other)}; "
        "panel a's counts and its ring note both move")

    ax.scatter(plain.log_gap, plain.target_mean, s=6, c=GREY["rule"], alpha=.6,
               linewidths=0, zorder=2)
    # The fill is the MID grey, not the faint one. A faint grey disc inside an amber ring
    # is the same two tones as the arm's own pale-amber disc inside an amber ring, and at
    # 300 ppi the two marks were not separable. A mid-grey centre is unmistakably the
    # grey table's colour, and the ring is unmistakably the arm's.
    ax.scatter(shared.log_gap, shared.target_mean, s=21, facecolors=GREY["mid"],
               edgecolors=dict((k, c) for k, _, c in ARMS)["pareto-sweep/simple"],
               linewidths=1.1, zorder=3)
    for key, label, col in ARMS:
        a, acc = arms[key], key == ACCENT_ARM
        ax.scatter(a.log_gap, a.target_mean, s=16 if acc else 12,
                   facecolors=col if acc else tint(col, .55),
                   edgecolors=col, linewidths=.5, zorder=4 if acc else 3)

    ax.set_xlim(-.05, 1.33)
    # Round 4 left 1.7 model units of empty paper between the statistic and the highest
    # observation, which is the panel's own claim sitting a quarter of an inch away from
    # the marks that carry it. The top limit now clears the statistic block and little
    # else, and the clouds take the space back. check_labels_clear is what proves the
    # block still does not reach a point.
    ax.set_ylim(-.35, 8.50)
    ax.set_xlabel("log gap,  ε = 0.1", fontsize=SMALL, labelpad=1.5)
    ax.set_ylabel("predicted target activity (model units)", fontsize=SMALL, labelpad=2)
    ax.set_xticks([0, .25, .5, .75, 1.0, 1.25])
    ax.set_yticks([0, 2, 4, 6, 8])
    tidy(ax)

    # THE FOUR RANGE BARS ARE GONE. Round 4 drew each extreme arm's min-max on both axes
    # as a thick coloured bar just inside the spines. An independent reviewer read them as
    # rugs or marginal summaries and could not recover what their thickness meant, and
    # they carried nothing the two separated clouds do not already carry -- which is the
    # test an encoding has to pass to stay. The MEASUREMENT did not go anywhere:
    # sweep_stats() still derives both intervals and still asserts that neither pair
    # touches, so the claim keeps its guard, and the four numbers are in the caption. If
    # the intervals ever do touch, the build fails here rather than drawing an overlap.
    assert st["rng"][EXTREME[0]]["x"][1] < st["rng"][EXTREME[1]]["x"][0]
    assert st["rng"][EXTREME[1]]["y"][1] < st["rng"][EXTREME[0]]["y"][0]

    # The statistic, in two lines. Round 4 named the two arms in words and an independent
    # reviewer still read "every pair moves" as a claim over all four objectives. Line 1
    # now sets each arm's NAME in that arm's own ink, so the sentence is bound to the two
    # clouds it is about by the same colours that label them. The test name and the
    # p-value moved to the caption: the on-page claim is a COUNT -- every one of the 20
    # shared seeds -- which paired_stats() asserts directly, and a count is what a reader
    # of this panel can check against the marks.
    arm_col = dict((k, c) for k, _, c in ARMS)
    # Round 5 ended line 1 with ":  the two seed-matched arms", five tokens restating what
    # the word "shared" on line 2 already says. The colour binding is what restricts the
    # claim to these two arms, and it is unchanged.
    stat_parts = rich_line(ax, -.04, 8.45, [
        (arm_name(EXTREME[0]), ink(arm_col[EXTREME[0]])),
        ("  →  ", STRUCT["text"]),
        (arm_name(EXTREME[1]), ink(arm_col[EXTREME[1]])),
    ])
    assert len(EXTREME) == 2, "the statistic names two arms; EXTREME now holds more"
    result = ax.text(-.04, 8.02,
                     f"all {pr['n']} shared seeds: activity falls, log gap rises",
                     fontsize=SMALL, color=STRUCT["text"], ha="left", va="top",
                     fontfamily=EMPH_CHAIN, zorder=6)
    notes = list(stat_parts) + [result]
    # An axes text is not clipped, so a sentence that outgrows its panel silently runs
    # into the gutter beside panel b. Measure the finished line and fail instead.
    fig.canvas.draw()
    rend = fig.canvas.get_renderer()
    stat_w = (max(t.get_window_extent(rend).x1 for t in stat_parts)
              - min(t.get_window_extent(rend).x0 for t in stat_parts)) / fig.dpi
    wide = [t.get_text() for t in (result,)
            if t.get_window_extent(rend).width / fig.dpi > A_W]
    assert stat_w <= A_W and not wide, (
        f"a statistics line is wider than panel a ({A_W} in): {stat_w:.2f} in, {wide}")

    # Direct labels, each beside its own cloud, each in a darkened cut of that arm's own
    # hue. The counts are gone from them: all four arms ran the same 20 seeds, the scope
    # line says so once, and four labels repeating one uniform denominator spend four
    # annotations on nothing. Round 4's T - B label carried three lines explaining the
    # rings; that explanation now sits with the GREY NOTE below, beside the grey cloud the
    # ringed points are drawn in, which is where a reader meets the mark. The arm label is
    # the arm's name and nothing else.
    lab = {
        "pareto-sweep/target_only":    (.30, 6.35, "left",  False),
        "pareto-sweep/simple":         (.89, 4.55, "left",  False),
        "pareto-sweep/log_gap_eps001": (.56, 1.60, "right", True),
        "pareto-sweep/log_gap_eps01":  (1.31, 3.05, "right", False),
    }
    for key, label, col in ARMS:
        x, y, ha, lead = lab[key]
        notes.append(ax.text(x, y, label, fontsize=SMALL, color=ink(col), ha=ha,
                             va="center", zorder=6, linespacing=1.4))
        if lead:
            # The leader ends beside that arm's point NEAREST the label, found in display
            # space, and stops a fixed 5 px short of it. Round 3 ran three quarters of
            # the way to the arm's LEFTMOST point, which is an isolated observation
            # across the panel: the line died among the grey cloud and named nothing.
            a = arms[key]
            pts = np.column_stack([a.log_gap.to_numpy(float),
                                   a.target_mean.to_numpy(float)])
            x0, y0 = x + .015, y
            anchor = ax.transData.transform([[x0, y0]])[0]
            d = ax.transData.transform(pts) - anchor
            j = int(np.argmin(np.hypot(*d.T)))
            run = float(np.hypot(*d[j]))
            end = anchor + d[j] * max(0.0, 1.0 - 5.0 / run)
            (ex, ey), = ax.transData.inverted().transform([end])
            ax.plot([x0, ex], [y0, ey], color=ink(col), lw=.5, zorder=5,
                    solid_capstyle="butt")
    # Two notes about the grey cloud, placed where the grey cloud is. The first names what
    # plain grey means and stays grey, because it only situates the panel. The second
    # names what the RING means and takes the page's dark ink, because it is argument: it
    # says three outputs of a tested arm are recorded under an earlier campaign's
    # identifier and are still that arm's outputs. Both counts are derived and both are
    # asserted above.
    # "50 unmatched campaigns" counted CANDIDATES in the words of CAMPAIGNS, which round 5
    # read as fifty independent campaigns. These marks are candidate sequences, and the
    # note now says so. The correction is three words longer, and one line of it reached a
    # T - B observation at (0.57, 2.98) -- check_labels_clear caught that on the first
    # build. The block is set over two short lines instead and moved into the column left
    # of x = 0.5, which carries no observation between y = 1.9 and y = 3.6.
    notes.append(ax.text(.02, 2.30, f"ringed: {len(shared)} T − B runs filed there",
                         fontsize=SMALL, color=STRUCT["text"], ha="left", va="top"))
    notes.append(ax.text(.02, 3.42, f"grey: {len(plain)} candidates\noutside the sweep",
                         fontsize=SMALL, color=GREY["text"], ha="left", va="top",
                         linespacing=1.4))
    # An axes text is not clipped, so a label that outgrew the plot would run silently
    # into the gutter beside panel b. The statistics lines were measured against the
    # panel width above; this measures EVERY label against the axes box itself, which is
    # what the arm labels need -- the T - B label gained a second and third line in
    # round 4 and now reaches within a tenth of an inch of the right spine.
    fig.canvas.draw()
    rend = fig.canvas.get_renderer()
    box = ax.get_window_extent(rend)
    # Both directions. Round 4 tested only x, and when round 5 pulled the top limit down
    # to take back the empty paper above the clouds, the statistics block stayed at its
    # old data coordinate and was drawn in the gutter ABOVE the panel. Nothing failed: the
    # page-edge check only watches the margins and the point check found no points up
    # there. A label outside its own axes is the defect, whichever edge it leaves by.
    spill = [f"{t.get_text()[:30]!r}" for t in notes
             if t.get_window_extent(rend).x1 > box.x1 + 1
             or t.get_window_extent(rend).x0 < box.x0 - 1
             or t.get_window_extent(rend).y1 > box.y1 + 1
             or t.get_window_extent(rend).y0 < box.y0 - 1]
    assert not spill, "a panel a label reaches past its own axes:\n  " + "\n  ".join(spill)
    check_labels_clear(ax, notes, chr4.log_gap, chr4.target_mean)
    check_no_text_overlap(fig, notes, "panel a", one_line=(stat_parts,))
    # The last note names the grey cloud, which is context and is allowed to stay grey.
    # Everything above it argues, so everything above it goes to the contrast check.
    return ax, notes[:-1]


def check_leader_clear(ax, p0, p1, xs, ys, skip=None, pad=4.0):
    """A leader may pass BETWEEN observations; it may not run over one.

    Round 4 let an annotation's own arrow stand in for this, which measured the union of
    text and arrow as one rectangle: a leader across a panel reported a box the size of
    the panel, so the test either failed on points nowhere near the line or, with a short
    arrow, never looked at the line at all. This measures the distance from each
    observation to the SEGMENT, in display pixels, and excludes only the point the leader
    is drawn to. It can fail: shorten the leader or move the label.
    """
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    pts = ax.transData.transform(
        np.column_stack([np.asarray(xs, float), np.asarray(ys, float)]))
    v = p1 - p0
    L2 = float(v @ v) or 1.0
    t = np.clip(((pts - p0) @ v) / L2, 0.0, 1.0)
    d = np.hypot(*(pts - (p0 + np.outer(t, v))).T)
    hit = d < pad
    if skip is not None:
        tgt = ax.transData.transform([list(skip)])[0]
        hit = hit & (np.hypot(*(pts - tgt).T) > 1.0)
    if hit.any():
        inv = ax.transData.inverted().transform(pts[hit])
        raise AssertionError(
            f"a leader runs within {pad:.0f} px of {int(hit.sum())} observation(s) it "
            f"does not name, e.g. ({inv[0][0]:.2f}, {inv[0][1]:.2f})")
    return int(hit.sum())


def panel_b(fig, m, ee):
    ax = ax_at(fig, B_X, B_TOP, B_W, B_H, frame=True)
    # Round 4's limits stopped a hair above the largest log gap, so the only place the
    # rank annotation could go was a corner barely wider than the two numbers it printed,
    # and the annotation could not say which rank belonged to which epsilon. The limits
    # now leave a band above every observation: nothing can be drawn there, so the
    # annotation can be as long as it needs to be and check_labels_clear still passes. The
    # band is asserted to be empty rather than eyeballed.
    lim = (0, 1.72)
    ax.plot(lim, lim, color=GREY["rule"], lw=.5, zorder=1)
    # The reference line carries its own meaning; it is not a legend entry. It sits
    # BELOW the line, in the half of the panel no point can reach: eps = 0.1 never
    # raises a log gap, so every observation lies on or above the identity.
    no_change = ax.text(1.34, 1.28, "no change", fontsize=SMALL, color=GREY["text"],
                        ha="center", va="top", rotation=45, rotation_mode="anchor")

    chr4 = ee["chr4"]
    ax.scatter(ee["g1"][chr4], ee["g0"][chr4], s=8,
               facecolors=tint(WONG["blue"], .45), edgecolors=WONG["blue"],
               linewidths=.35, zorder=3)
    ax.scatter(ee["g1"][~chr4], ee["g0"][~chr4], s=8, facecolors="white",
               edgecolors=WONG["blue"], linewidths=.5, zorder=3)

    # TWO candidates, not one. The largest fold reduction and the largest rank move are
    # different sequences, and the panel marks each with its own glyph.
    #
    # THE SPAN LOCATES A CANDIDATE; IT DOES NOT MEASURE THE QUOTED NUMBER. Its length is
    # g0 - g1, an absolute difference; the number beside it is g0 / g1, a ratio. Round 5
    # read the thick bar as the magnitude and objected that longer drops sit elsewhere on
    # the panel. That objection is correct, and the build now derives the proof of it:
    # ee["max_abs_id"] is a DIFFERENT candidate with a larger absolute difference. So the
    # bar became a hairline between two end ticks -- a span, not a magnitude -- and the
    # label prints BOTH endpoint values, which is where the 2.12x is recoverable from.
    x, y = ee["worst_ratio_xy"]
    g_hi, g_lo = ee["worst_ratio_g"]
    # Below the observations, not above them. At 1.2 pt and zorder 4 the end ticks were
    # drawn across four neighbouring candidates, so annotation ink hid data -- visible
    # only at magnification. The span now sits between the identity line and the marks:
    # it reaches into the cluster and terminates behind its own candidate's disc.
    ax.plot([x, x], [x, y], color=DROP, lw=.6, zorder=2, solid_capstyle="butt")
    for yy in (x, y):
        ax.plot([x - .032, x + .032], [yy, yy], color=DROP, lw=.9, zorder=2,
                solid_capstyle="butt")
    drop_t = ax.text(x + .17, .28,
                     f"largest fold reduction  {ee['max_ratio']:.2f}×\n"
                     f"{g_hi:.3f} → {g_lo:.3f}",
                     fontsize=SMALL, color=STRUCT["text"], va="center", ha="left",
                     linespacing=1.4, zorder=6)
    # The leader is aimed at the span's LOWER tick, which sits on the identity line, so
    # the whole leader stays in the half-plane below it. That half-plane is empty by
    # construction -- eps = 0.1 never raises a log gap, which the build asserts -- so this
    # leader cannot run over an observation however the data moves. Aiming at the span's
    # midpoint instead would cross the dense diagonal band.
    fig.canvas.draw()
    r_ = fig.canvas.get_renderer()
    bb_ = drop_t.get_window_extent(r_)
    q0 = np.array([bb_.x0 - 2.0, bb_.y0 + 0.5 * bb_.height])
    q_t = ax.transData.transform([[x, x]])[0]
    vq = q_t - q0
    q1 = q0 + vq * max(0.0, 1.0 - 6.0 / float(np.hypot(*vq)))
    (qx0, qy0), (qx1, qy1) = ax.transData.inverted().transform([q0, q1])
    ax.plot([qx0, qx1], [qy0, qy1], color=DROP, lw=.5, zorder=5, solid_capstyle="butt")
    check_leader_clear(ax, q0, q1, ee["g1"], ee["g0"], skip=(x, x))

    sx, sy = ee["worst_shift_xy"]
    r_hi, r_lo = ee["worst_shift_ranks"]
    ax.scatter([sx], [sy], s=32, facecolors="none", edgecolors=DROP, linewidths=1.0,
               zorder=5)
    # The headline number of this panel's second finding is the SIZE of the move, and
    # round 4 printed only the two ranks and left the reader to subtract them and to guess
    # which rank belonged to which epsilon. Both ranks now carry their own epsilon and the
    # move is stated. It is set one cut heavier than the rest of the page, because it is
    # the one annotation here that carries a finding rather than context. Its first line
    # names the DENOMINATOR the ranks were computed in -- the 130 matched-locus
    # candidates, not all 146 -- because a rank pooled over two activity scales is not a
    # comparison of specificity. See eps_effect().
    band = 1.72 - 0.20
    assert ee["g0"].max() < band, (
        f"an observation reaches {ee['g0'].max():.2f}, inside the band the rank "
        "annotation is drawn in; raise the limits rather than moving the annotation")
    # The leader is a plain line rather than an annotation arrow. An Annotation reports
    # the union of its text and its arrow as ONE box, so a label in the empty band with a
    # leader down to the ring claims a box most of the panel wide, and check_labels_clear
    # can no longer tell a covered point from a leader passing between points. Drawing the
    # leader separately keeps the text's box the text's box -- which is what panel a
    # already does for its one leader -- and check_leader_clear takes over the question
    # the arrow's box was answering badly.
    shift_t = ax.text(.04, 1.70,
                      f"largest rank fall, {ee['n_rank']} chr4 candidates\n"
                      f"rank {r_hi} at ε = 0 → {r_lo} at ε = {EPS}, down {ee['max_shift']}",
                      fontsize=SMALL, color=STRUCT["text"], va="top", ha="left",
                      linespacing=1.4, fontfamily=EMPH_CHAIN, zorder=6)
    fig.canvas.draw()
    rr = fig.canvas.get_renderer()
    bb = shift_t.get_window_extent(rr)
    p0 = np.array([bb.x0 + 0.16 * bb.width, bb.y0 - 2.0])
    p_t = ax.transData.transform([[sx, sy]])[0]
    v = p_t - p0
    p1 = p0 + v * max(0.0, 1.0 - 7.0 / float(np.hypot(*v)))
    (lx0, ly0), (lx1, ly1) = ax.transData.inverted().transform([p0, p1])
    ax.plot([lx0, lx1], [ly0, ly1], color=DROP, lw=.5, zorder=5, solid_capstyle="butt")
    check_leader_clear(ax, p0, p1, ee["g1"], ee["g0"], skip=(sx, sy))

    ax.set_xlim(*lim)
    ax.set_ylim(*lim)
    ax.set_aspect("equal")
    ax.set_xticks([0, .5, 1.0, 1.5])
    ax.set_yticks([0, .5, 1.0, 1.5])
    ax.set_xlabel("log gap,  ε = 0.1", fontsize=SMALL, labelpad=1.5)
    ax.set_ylabel("log gap,  ε = 0", fontsize=SMALL, labelpad=2)
    tidy(ax)
    # Below the identity line is the half no observation can occupy, so both notes live
    # there and neither covers a point. check_labels_clear proves it rather than
    # asserting it in a comment.
    notes = [drop_t, shift_t,
             ax.text(1.70, .60, "all %d above the line;\nmedian %.2f×"
                     % (ee["n"], ee["med_ratio"]), fontsize=SMALL,
                     color=STRUCT["text"], ha="right", va="top", linespacing=1.4),
             # The 16 off-locus candidates are drawn, because each point is one candidate
             # against itself. They are NOT ranked, and the note says so rather than
             # leaving a reader to infer which of this panel's numbers they are in.
             ax.text(1.70, .04, "open ring: 16 cross-locus, unranked", fontsize=SMALL,
                     color=GREY["text"], ha="right", va="bottom")]
    check_labels_clear(ax, notes, ee["g1"], ee["g0"])
    # The rank annotation grew two words and a line this round, and the reference line's
    # own label sits on the diagonal it has to clear. Round 4 never tested panel b for
    # label collisions at all; it is tested now, with "no change" included.
    check_no_text_overlap(fig, notes + [no_change], "panel b")
    return ax, [drop_t, shift_t, notes[2]]


def panel_c(fig, p, picks_eps):
    ax = ax_at(fig, C_X, R2_TOP, C_W, R2_H, frame=True)
    y = np.arange(3)
    for i, r in p.iterrows():
        ax.plot([r.background_mean, r.target_mean], [i, i], color=GREY["rule"], lw=.9,
                zorder=2, solid_capstyle="butt")
    ax.scatter(p.background_mean, y, s=16, facecolors="white", edgecolors=GREY["mid"],
               linewidths=.7, zorder=3)
    ax.scatter(p.target_mean, y, s=18, color=WONG["blue"], linewidths=0, zorder=3)
    ax.set_xlim(0, 5.8)
    ax.set_ylim(2.6, -.85)
    ax.set_xticks([0, 2, 4])
    ax.set_yticks([])
    ax.set_xlabel("predicted activity", fontsize=SMALL, labelpad=1.5)
    tidy(ax, keep=("bottom",))
    # The two words name the two glyph types of row 1, which is the row whose background
    # and target sit furthest apart. Centred exactly on their own marks they measured a
    # thirtieth of an inch apart and read as one phrase, so each is nudged outward by a
    # fraction of a mark's width and the resulting gap is MEASURED below.
    heads = [ax.text(p.background_mean.iloc[0] - .45, -.72, "background", fontsize=SMALL,
                     color=STRUCT["text"], ha="center", va="bottom"),
             ax.text(p.target_mean.iloc[0] + .15, -.72, "target", fontsize=SMALL,
                     color=STRUCT["text"], ha="center", va="bottom")]
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    b_box, t_box = (h.get_window_extent(r) for h in heads)
    gap = (t_box.x0 - b_box.x1) / fig.dpi
    assert gap >= 0.06, (
        f"'background' and 'target' sit {gap:.3f} in apart and read as one phrase; move "
        "them, do not shrink them")

    # A short row name at the left, the log gap at all three epsilons in three right-
    # aligned columns at the right. A single number there would be exactly the unlabelled
    # quantity panel b is about, so all three stay; what left is the slash-joined string,
    # which made nine numbers read as three sentences, and the sequence identifiers, which
    # are provenance the caption carries.
    # The header is two lines because one line cannot hold it: "log gap at eps =" measures
    # 0.54 in and the first column starts 0.55 in away, which check_no_text_overlap caught
    # as a collision on the first build. The quantity names the block from above, the three
    # epsilons head their own columns, and nothing is set smaller to make it fit.
    essential = list(heads)
    essential.append(ftext(fig, C_EPS_X, R2_TOP - .19, "log gap at  ε =",
                           size=SMALL, color=STRUCT["text"], va="bottom"))
    for cx, e in zip(C_EPS_COLS, EPS_SHOWN):
        essential.append(ftext(fig, cx, R2_TOP - .08, f"{e:g}", size=SMALL,
                               color=STRUCT["text"], va="bottom", ha="right"))
    for i, r in p.iterrows():
        # Row i sits at data y = i inside ylim (2.6, -0.85); convert to inches so the
        # name, the dumbbell, the hit census and the grammar bar share one baseline.
        yy = row_y(i)
        essential.append(ftext(fig, C_NAME_X, yy, f"pick {i+1}", size=SMALL,
                               color=STRUCT["text"], va="center"))
        for cx, v in zip(C_EPS_COLS, picks_eps[i]):
            essential.append(ftext(fig, cx, yy, f"{v:.3f}", size=SMALL,
                                   color=STRUCT["text"], va="center", ha="right"))
    # Three columns are only columns if they are separated. A spacing chosen by eye goes
    # wrong the moment a number changes width, so every label in this panel is measured
    # against every other, and the last column is measured against the hit census it sits
    # beside. Both can fail; the fix is to move a column, never to shrink the type.
    check_no_text_overlap(fig, essential, "panel c")
    fig.canvas.draw()
    rend = fig.canvas.get_renderer()
    far = max(t.get_window_extent(rend).x1 for t in essential) / fig.dpi
    assert far <= E_X - 0.10, (
        f"panel c's right-hand column reaches {far:.2f} in and crowds the hit census at "
        f"{E_X:.2f} in; move the columns left rather than setting them smaller")
    return ax, essential


def row_y(i):
    """Inches from the top of the page to the centre of row *i* of panels c and d."""
    return R2_TOP + R2_H * (i + .85) / 3.45


_SUP = str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻")


def sci(p):
    """A p-value as a manuscript writes it: 7 × 10⁻⁸, not 7e-08."""
    mant, exp = f"{p:.0e}".split("e")
    return f"{mant} × 10{str(int(exp)).translate(_SUP)}"


def check_labels_clear(ax, texts, xs, ys, pad=5.0):
    """No annotation in a scatter panel may be drawn over an observation.

    A label placed by eye is correct until a point moves, and the point that moves is
    exactly the one the panel is arguing about. This measures each label after it is
    drawn, converts its box into data coordinates and fails if any plotted point falls
    inside. It can fail -- it did, on three labels of the round-1 layout -- and when it
    does the fix is to move the label, never to shrink the pad.
    """
    fig = ax.figure
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    inv = ax.transData.inverted()
    xy = np.column_stack([np.asarray(xs, float), np.asarray(ys, float)])
    pix = ax.transData.transform(xy)
    bad = []
    for t in texts:
        bb = t.get_window_extent(r).expanded(1.0, 1.0)
        inside = ((pix[:, 0] > bb.x0 - pad) & (pix[:, 0] < bb.x1 + pad) &
                  (pix[:, 1] > bb.y0 - pad) & (pix[:, 1] < bb.y1 + pad))
        if inside.any():
            d = inv.transform(pix[inside])
            bad.append(f"{t.get_text()[:38]!r} covers {len(d)} point(s), e.g. "
                       f"({d[0][0]:.2f}, {d[0][1]:.2f})")
    assert not bad, "an annotation is drawn over data:\n  " + "\n  ".join(bad)
    return len(texts)


def panel_d_census(fig, rows):
    """The denominator the contribution bars cannot carry.

    Panel d's title is a claim about a RATIO of hit counts, and a signed-contribution
    bar shows neither count. Strip length is the FIMO hit total, which differs between
    the three picks, and the dark run is the part any weight applies to. The strip
    spends no data colour: a census is not a signed quantity, and vermillion on this
    page means one thing only.
    """
    ax = ax_at(fig, E_X, R2_TOP, E_W, R2_H, frame=True)
    # Round 3 drew the strips with no scale, so strip LENGTH -- the quantity that carries
    # the denominator -- was an encoding a reader could not read, and the block sat
    # between panels c and d belonging to neither. The census now has its own bottom
    # spine on panel d's baseline, with ticks a reader can count hits against.
    hi = 92                           # covers the largest total (88) at a round scale
    assert max(r["n_total"] for r in rows) < hi, \
        "a pick's FIMO total outgrew the census scale; the strips would be clipped"
    ax.set_xlim(0, hi)
    ax.set_ylim(2.6, -.85)
    texts = []
    for i, rec in enumerate(rows):
        ax.barh(i, rec["n_total"], height=.44, facecolor=GREY["faint"],
                edgecolor=GREY["rule"], linewidth=.4, zorder=2)
        ax.barh(i, rec["n_weighted"], height=.44, color=GREY["text"], linewidth=0,
                zorder=3)
        texts.append((ax.text(rec["n_weighted"] + .035 * hi, i,
                              f"{rec['n_weighted']} of {rec['n_total']}", fontsize=SMALL,
                              color=STRUCT["text"], ha="left", va="center", zorder=4),
                      GREY["faint"]))
    ax.set_yticks([])
    ax.set_xticks([0, 40, 80])
    tidy(ax, keep=("bottom",))
    texts.append(ax.text(0, -.70, "FIMO hits", fontsize=SMALL, color=STRUCT["text"],
                         ha="left", va="bottom"))
    return ax, texts


def panel_d(fig, rows):
    """Diverging stacks: negative-weight families left of zero, positive right.

    At most two segments a side, from :func:`collapse`. The net score is NOT either end
    of a diverging stack, so it cannot be labelled at a bar end without lying about
    which mark it belongs to. It gets its own column at the right, where the three nets
    also line up and can be read against each other.
    """
    ax = ax_at(fig, D_X, R2_TOP, D_W, R2_H, frame=True)
    XLO, XHI, NET_X = -11.6, 28.2, 27.9
    UNDER_R = -5.0                    # right edge of an under-label: clear of the rule
    ax.set_xlim(XLO, XHI)
    ax.set_ylim(2.6, -.85)
    ax.axvline(0, color=GREY["rule"], lw=.5, zorder=1)
    units_per_in = (XHI - XLO) / D_W
    r = fig.canvas.get_renderer()

    def measure(text):
        probe = fig.text(0, 0, text, fontsize=SMALL)
        w = probe.get_window_extent(r).width / fig.dpi
        probe.remove()
        return w

    def fits_in(text, width_units):
        """A segment carries its own name only if the name measures narrower than the
        segment. A character budget guesses; this asks the renderer."""
        return measure(text) + 0.04 <= abs(width_units) / units_per_in

    unlabelled, texts, outside = [], [], []
    for i, rec in enumerate(rows):
        for side, col in ((rec["pos"], GREY["mid"]), (rec["neg"], DROP)):
            run = 0.0
            for j, (name, v, is_family) in enumerate(side):
                # A tint of the side's own colour, with a full-strength stroke. A solid
                # fill forces its label to be knocked out in white, and white on this
                # vermillion is 3.9:1 -- below the floor for a 6 pt word. The stroke
                # carries the hue at full saturation, the tint carries the label.
                shade = tint(col, .40 if is_family else .65)
                ax.barh(i, v, left=run, height=.44, facecolor=shade, edgecolor=col,
                        linewidth=.5, zorder=3)
                if fits_in(name, v):
                    texts.append((ax.text(
                        run + v / 2, i, name, fontsize=SMALL, color=STRUCT["text"],
                        ha="center", va="center", zorder=5), shade))
                elif v > 0 and len(side) == 1:
                    # The positive side's outer region is empty out to the net column,
                    # so a name too wide for its own segment goes just past the stack
                    # end. This is only unambiguous when the side holds ONE segment --
                    # with two, a label beyond the end names neither of them -- so the
                    # condition is the guard, and a two-segment side falls through to
                    # the assert below instead of being labelled misleadingly.
                    t = ax.text(run + v + 0.7, i, name, fontsize=SMALL,
                                color=STRUCT["text"], ha="left", va="center", zorder=5)
                    texts.append(t)
                    outside.append((t, run + v + 0.7, measure(name) * units_per_in))
                else:
                    unlabelled.append((i, name, v, run + v / 2))
                run += v
        texts.append(ax.text(NET_X, i, f"{rec['total']:+.1f}".replace("-", "−"),
                             fontsize=SMALL, color=STRUCT["text"], ha="right",
                             va="center", zorder=5))
    ax.set_yticks([])
    ax.set_xticks([-10, -5, 0, 5, 10, 15, 20])
    ax.set_xlabel("signed contribution   (hits × hand-set weight)",
                  fontsize=SMALL, labelpad=1.5)
    tidy(ax, keep=("bottom",))
    ax.spines["bottom"].set_bounds(XLO, 22.5)
    # Column headings name the WEIGHT SIGN, not a biological role. "MHB-relevant" and
    # "anti-MHB" let a hand-assigned weight read as a measured regulatory effect. They
    # anchor to the zero rule and run outward, so neither can creep across it.
    # The net column was headed "net", which reads as the scanner's whole score. It is the
    # sum over the twelve families the frozen table records, and the scanner defines a
    # thirteenth it has no column for, so the heading names its own denominator.
    for x, s, ha in ((-0.9, "negative weight", "right"),
                     (0.9, "positive weight", "left"),
                     (NET_X, f"{len(WEIGHT)}-family net", "right")):
        texts.append(ax.text(x, -.70, s, fontsize=SMALL, color=STRUCT["text"], ha=ha,
                             va="bottom"))

    # A segment too narrow for its own name sits UNDER its own segment, wholly on its
    # own side of zero, with a short leader that ends at that segment's centre. Round 1
    # ran such a leader across zero and across the whole positive stack, which assigns a
    # negative contribution to the positive bar. check_under_label asserts it cannot.
    unders = []
    for i, name, v, mid in list(unlabelled):
        assert v < 0, (
            f"a POSITIVE segment ({name}, {v:+.1f}) is too narrow for its own name; the "
            "under-label path only guarantees the negative side stays clear of zero")
        s = f"{name}  {v:+.1f}".replace("-", "−")
        # Dark ink, vermillion leader. The leader carries the colour binding to the
        # segment; vermillion type at 6 pt is 3.9:1 on paper and does not hold it.
        t = ax.text(UNDER_R, i + .46, s, fontsize=SMALL, color=STRUCT["text"],
                    ha="right", va="center", zorder=6)
        texts.append(t)
        lead = UNDER_R + 0.3
        ax.plot([lead, mid], [i + .42, i + .23], color=DROP, lw=.5, zorder=6,
                solid_capstyle="butt")
        unders.append((t, measure(s), mid, XLO, UNDER_R, lead))
        unlabelled.remove((i, name, v, mid))
    check_under_label(fig, ax, unders, units_per_in)
    check_all_segments_named(unlabelled, rows)
    # A label parked past the end of a stack may not run into the net column, which is
    # the one other thing on that side of the panel.
    net_left = NET_X - measure("+22.5") * units_per_in
    over = [t.get_text() for t, x0, w in outside if x0 + w > net_left - 0.5]
    assert not over, (
        f"a label past a bar end reaches the net column at {net_left:.1f}: {over}")

    # The two column headings anchor to the zero rule and run outward. Assert the
    # negative one still fits inside the panel: it is the long one, and XLO is what
    # gives it room.
    hw = measure("negative weight") * units_per_in
    assert -0.9 - hw > XLO, (
        f"'negative weight' needs {hw:.1f} units and only has {abs(XLO) - 0.9:.1f}; "
        "widen XLO rather than letting the heading leave the panel")
    return ax, texts


def check_all_segments_named(unlabelled, rows):
    """Every drawn segment carries a name, inside it or under it.

    Round 2 drew up to seven segments a side and named only the widest, so the
    boundaries implied a decomposition the reader could not recover. :func:`collapse`
    makes that impossible by construction; this asserts the construction held after the
    renderer had its say, because a font change or a wider panel moves what fits. It
    replaces round 2's assert that the panel was too NARROW to name its small families,
    which was an assertion about a situation that no longer exists.
    """
    assert not unlabelled, (
        "a segment was drawn with no name and no under-label, so its boundary implies a "
        f"decomposition the reader cannot recover: {unlabelled}")
    drawn = sum(len(r["pos"]) + len(r["neg"]) for r in rows)
    assert drawn <= 2 * len(rows) * 2, "collapse() returned more than two segments a side"
    return drawn


def check_under_label(fig, ax, unders, units_per_in):
    """A label placed under a negative segment may not reach the positive side.

    This is the round-1 defect made into a check. The label is measured after it is
    placed: its right edge must stay left of zero, and its leader must end inside the
    segment it names. A wider panel, a longer family name or a two-digit value all move
    it, and any of those failing is a layout to fix rather than a reader to mislead.
    """
    bad = []
    for t, w, mid, xlo, right, lead in unders:
        left = right - w * units_per_in
        if right >= 0 or left <= xlo:
            bad.append(f"{t.get_text()!r} spans [{left:.1f}, {right:.1f}]")
        if max(mid, lead) >= 0:
            bad.append(f"{t.get_text()!r} leader runs [{lead:.1f}, {mid:.1f}] and "
                       "reaches the positive side")
        if lead < right:
            bad.append(f"{t.get_text()!r} leader starts at {lead:.1f}, under its own text")
    assert not bad, ("an under-label crosses zero or leaves the panel:\n  "
                     + "\n  ".join(bad))
    return len(unders)


# ---------------------------------------------------------------------------

def main():
    info = apply()
    m, n, p, g = load()
    check_integrity(m, p, g)
    near = check_no_polygraph({"metrics": m, "picked3": p, "mhb_score": g})
    gapdef = check_claimed_log_gap_unused(m)
    scanner_w = check_weights_against_scanner()
    arms, st = sweep_stats(m, n)
    pr = paired_stats(arms)
    landed = dedup_story(m, n)
    shared_ids = [sid for _, sid, _ in landed]
    sc = scaffold_check(m)
    ee = eps_effect(m)
    rows, span = grammar(p, g)
    picks_eps = [[log_gap(r.target_mean, r.background_mean, e) for e in EPS_SHOWN]
                 for _, r in p.iterrows()]

    fig = plt.figure(figsize=(W, H))

    # The scope line prints only what the frozen tables say. They record the INSERTION
    # LOCUS, which sweep_stats() derives and asserts; they do not name the reporter
    # construct, which the footer carries as inherited. Round 4 put both under the word
    # "scaffold" here and flagged the pair as unverified in the footer, so the panel
    # stated as fact the same thing the footer said was not re-derived.
    head(fig, "a", MARGIN_L, 0.50,
         "Changing the objective separates designs in one matched sweep",
         f"One ISM sweep, one oracle, chr4 / {st['locus']}, "
         f"{st['n_seed']} seeds per objective.",
         width_=A_X + A_W - 0.50)

    head(fig, "b", B_X - 0.42, B_X - 0.22,
         "ε is not a display choice",
         f"the same {ee['n']} candidates rescored, not redesigned",
         width_=RIGHT - (B_X - 0.22))

    head(fig, "c", MARGIN_L, 0.50,
         "Three recorded picks, not a ranking",
         width_=2.40, row=2)

    # The title is SCOPED to the three picks: 14-17% is a property of these three scans,
    # not of the scanner. The scope line calls the span a floor, because the archived
    # scanner weights a thirteenth family the frozen table has no column for -- a fact
    # check_weights_against_scanner() derives on every build. Why it is a floor is in the
    # caption; the word that changes how the number reads stays beside the number.
    head(fig, "d", E_X - 0.24, E_X - 0.04,
         f"{len(WEIGHT)} families carry {span[0]}–{span[1]}% of hits in these picks",
         "Hand-set patterns, not validated effects; this is a floor.",
         width_=RIGHT - (E_X - 0.04), row=2, scope_color=STRUCT["text"],
         scope_x=E_X - 0.04)

    _, a_ess = panel_a(fig, m, arms, st, pr, shared_ids)
    _, b_ess = panel_b(fig, m, ee)
    _, c_ess = panel_c(fig, p, picks_eps)
    _, e_ess = panel_d_census(fig, rows)
    _, d_ess = panel_d(fig, rows)

    # Round 3 first parked panel d's caveat in the gutter between the panels and the
    # footer, where it read as a floating sentence belonging to neither. It is now
    # panel d's own scope line, which is where panels a and b already put theirs.

    # ---- footer: the things this figure may not leave to its caption ----
    # Round 3's footer ran to about 135 word and number tokens over seven physical lines,
    # and line 2 printed this item's two activity ranges beside a quoted "10× inflated"
    # figure. Qualified or not, two ranges side by side are an invitation to compare
    # absolute activity across scaffolds, which is the one comparison this figure exists
    # to prevent. The page now carries the flag and the prohibition; scaffold_check()
    # still derives both ranges and still asserts them, and they go to the build log and
    # the caption. The identifier collision and the retraction date move to the caption
    # too: they are VERIFIED facts, and the page keeps what is unverified.
    y = FOOT_TOP
    foot_texts = []
    foot = [
        "log gap = ln[(T + ε)/(B + ε)], recomputed from stored T and B. ε differs "
        "across this supplement, so log gaps do not compare between items.",
        # Round 4 headed this line "AUTHOR TO CHECK", which is an instruction to a reader
        # who is not the author, and it ran the locus and the construct together. It now
        # states which of the two these tables record and which they do not, which is the
        # same disclosure as a factual sentence rather than a task.
        f"Scaffold: chr4 / {st['locus']} locus, from the tables; legacy EBFP reporter "
        "inherited from the prior audit, not re-derived here. Absolute activity does "
        "not compare across scaffolds.",
        # "n counts candidate sequences" explained a symbol this page no longer uses:
        # every denominator on it is printed as a number beside the thing it counts.
        "Model predictions: no replicates, no wet-lab validation.",
    ]
    for s in foot:
        body = wrap(fig, s, RIGHT - MARGIN_L, SMALL)
        foot_texts.append(ftext(fig, MARGIN_L, y, body, size=SMALL,
                                color=STRUCT["text"], linespacing=FOOT_LS))
        y += FOOT_DY * (body.count("\n") + 1) + 0.03

    check_no_text_overlap(fig, foot_texts, "the footer")
    n_text = check_overruns(fig)
    floor = check_type_floor(fig)
    n_ess = check_contrast(fig, a_ess + b_ess + c_ess + e_ess + d_ess)
    n_tok, n_tick, census = count_tokens(fig, TOKEN_BUDGET)
    assert y <= H - 0.04, f"footer runs past the canvas: {y:.2f} of {H:.2f} in"
    paths = save_all(fig, OUT)
    plt.close(fig)

    print(f"font: {info['font']}  (Avenir Light present: {info['avenir']})")
    print(f"figure {W*25.4:.0f} x {H*25.4:.0f} mm; {n_text} texts checked, {floor} pt floor "
          f"held, {n_ess} essential annotations at 7:1 or better, content ends {y:.2f} "
          f"in of {H:.2f}")
    print(f"text load MEASURED: {n_tok} word/number tokens outside the ticks "
          f"(budget {TOKEN_BUDGET}), plus {n_tick} in the tick scales")
    print("         heaviest blocks: " + " | ".join(f"{k} {s}" for k, s in census[:8]))
    print(f"panel a  PAIRED {pr['n']} seeds, signed rank W={pr['w']:.0f} p={pr['p']:.2e}; "
          f"activity gap per seed {pr['dT'].min():.2f}–{pr['dT'].max():.2f}, log-gap "
          f"{pr['dG'].min():.2f}–{pr['dG'].max():.2f}")
    print(f"         unpaired (caption only) U_T={st['u_T'].statistic:.0f}/{st['n_pair']} "
          f"U_G={st['u_G'].statistic:.0f} p={st['u_T'].pvalue:.2e}; "
          f"{st['n_shared']} seeds in all four arms; "
          f"Kruskal 4 arms p_T={st['kw_T'].pvalue:.1e} p_G={st['kw_G'].pvalue:.1e}; "
          f"eps01 vs eps001 p_T={st['e_T'].pvalue:.1e} p_G={st['e_G'].pvalue:.1e}")
    for k in EXTREME:
        print(f"         range {k.split('/')[-1]:14s} x {st['rng'][k]['x'][0]:.3f}"
              f"–{st['rng'][k]['x'][1]:.3f}   y {st['rng'][k]['y'][0]:.3f}"
              f"–{st['rng'][k]['y'][1]:.3f}")
    print("         T−B 17 of 20, DERIVED: " + "; ".join(
        f"{s} -> {sid} ({src})" for s, sid, src in landed))
    print(f"panel b  largest FOLD reduction {ee['max_ratio']:.2f}x "
          f"({ee['worst_ratio_id']}, {ee['worst_ratio_g'][0]:.3f}->"
          f"{ee['worst_ratio_g'][1]:.3f}); the largest ABSOLUTE difference is a "
          f"different candidate ({ee['max_abs_id']}, {ee['max_abs']:.3f}), which is why "
          "the span is a locator and the label prints both endpoints")
    print(f"         ranks ON THE PAGE are within the {ee['n_rank']} matched-locus "
          f"candidates: {ee['worst_shift_ranks'][0]}->{ee['worst_shift_ranks'][1]} "
          f"({ee['worst_shift_id']}), down {ee['max_shift']}; rho={ee['rho']:.3f}")
    print(f"         POOLED {ee['pooled']['what']} (caption audit only): "
          f"{ee['pooled']['r0']}->{ee['pooled']['r1']} ({ee['pooled']['id']}), down "
          f"{ee['pooled']['shift']}; rho={ee['pooled']['rho']:.3f}. eps is ADDITIVE, so a "
          "rank pooled over two activity scales is not a specificity comparison")
    print(f"         median shrink {ee['med_ratio']:.4f}x over all {ee['n']} and "
          f"{ee['med_chr4']:.4f}x within the {ee['n_rank']}: pooling PROVEN harmless to "
          "the median by assert, not assumed")
    print(f"panel d  weights VERIFIED against reference_scripts/05_mhb_grammar_scan.py: "
          f"{len(WEIGHT)} families match, and the scanner's 13th (IRX, +1.0) has no column "
          f"in the frozen table, so panel d's span is a floor")
    print(f"         weighted fraction {span[0]}-{span[1]}% of 12 recorded families; "
          + "; ".join(
              f"{r['seq_id']} {r['total']:+.1f} from {r['n_weighted']}/{r['n_total']} "
              f"hits in {r['n_fam']} families -> "
              f"{[x[0] for x in r['neg']] + [x[0] for x in r['pos']]}"
              for r in rows))
    print(f"scaffold NOT re-derived; this item's own loci do not show 10x: chr4 "
          f"{sc['chr4'][0]:.2f}-{sc['chr4'][1]:.2f} (median {sc['chr4'][2]:.2f}) vs "
          f"pIGLET {sc['cross'][0]:.2f}-{sc['cross'][1]:.2f} (median "
          f"{sc['cross'][2]:.2f}) - on unmatched sequences, so neither confirmed nor "
          "refuted; marked on the figure")
    print(f"claimed_log_gap  NOT read: {gapdef['simple_T_minus_B']} of its 45 populated "
          f"rows hold T - B and {gapdef['log_ratio_eps0.1']} hold a log ratio; the "
          "caption carries this, the page carries 'recomputed from the stored T and B'")
    print(f"BLOCKER polygraph/naturalness: no banned column name; every undeclared "
          f"numeric column integer-valued; {len(near)} value(s) within 0.005 of "
          f"{RETRACTED} found and each is a recomputed log gap, not a score: "
          + ", ".join(f"{c}={v:.4f}" for c, v, _ in near))
    for k, v in paths.items():
        print(f"  wrote {v}")


if __name__ == "__main__":
    main()
