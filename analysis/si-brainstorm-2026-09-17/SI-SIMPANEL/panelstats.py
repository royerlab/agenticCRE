#!/usr/bin/env python3
"""Statistics for FigS_simulated_eval: five human experts against ten simulated reviewers.

Reads ./data only (see freeze_sources.py). No network, no GPU, no repo imports.

Definitions, all taken from the human panel's own harness (stats.py) so that the numbers
here are the numbers on record:

  judged  Y / (Y + N)                       na_item, na_agent and abstain are left out
  brief   Y / (Y + N + na_agent)            the benchmark's rule; na_agent counts as No
  naA     na_agent / (Y + N + na_agent)     the share of in-scope marks the brief rule counts as No
  naA_all na_agent / all marks except abstain
  naI     na_item / all marks except abstain
  alpha   Krippendorff's alpha, nominal, abstain treated as missing
  AC1     Gwet's AC1, nominal, abstain treated as missing

alpha and AC1 are vectorised here (coincidence matrices per run, bootstrap by summing
resampled matrices). The two reference implementations at the bottom of this file are
copied from stats.py and are used only to prove that the vectorised code returns the same
point estimates on the real data. Intervals resample the 34 runs, as stats.py does.
"""
from __future__ import annotations

import csv
import itertools
import json
import math
import collections
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"

ITEMS = ["BIO-1", "BIO-2", "BIO-3", "BIO-4", "BIO-5", "BIO-6", "BIO-7",
         "DEC-1", "DEC-2", "DEC-3", "DEC-4", "DEC-5", "DEC-6", "DEC-7", "VER-1"]
VALUES = ["Y", "N", "na_item", "na_agent", "abstain"]
USED = ["Y", "N", "na_item", "na_agent"]            # abstain is missing data, never a category
B = 4000
SEED = 20261130


# ------------------------------------------------------------------ loading
def read_csv(name):
    with open(DATA / name, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def load_marks(rows, rater_col):
    """-> (raters, runs, M) with M[(rater, run, item)] = value. Stops on a duplicate cell."""
    M = {}
    for r in rows:
        k = (r[rater_col], r["run"], r["item"])
        if k in M:
            raise ValueError(f"duplicate cell {k}")
        M[k] = r["value"]
    raters = sorted({k[0] for k in M}, key=lambda s: int(s[1:]))
    runs = sorted({k[1] for k in M})
    return raters, runs, M


def human_table(first_pass=False):
    raters, runs, M = load_marks(read_csv("human_marks.csv"), "reviewer")
    if first_pass:
        miss = json.load(open(DATA / "first_pass_missing_cells.json"))
        n = 0
        for rv, cells in miss.items():
            if rv.startswith("_"):
                continue
            for run, item in cells:
                del M[(rv, run, item)]          # KeyError if the cell is not there: good
                n += 1
        if n != 22:
            raise AssertionError(f"expected 22 first-pass missing cells, removed {n}")
    return raters, runs, M


def sim_table():
    rows = read_csv("sim_marks.csv")
    raters, runs, M = load_marks(rows, "persona")
    meta = {r["persona"]: (int(r["band"]), r["model"]) for r in rows}
    contam = {(r["run"], r["item"]) for r in rows if r["contaminated"] == "1"}
    return raters, runs, M, meta, contam


# ------------------------------------------------------------------ counts
def counts(M, raters, runs, item, runs_subset=None):
    """C[run_index, value_index over USED]; abstain and missing are not counted."""
    rs = runs if runs_subset is None else runs_subset
    C = np.zeros((len(rs), len(USED)), dtype=float)
    for i, ru in enumerate(rs):
        for rv in raters:
            v = M.get((rv, ru, item))
            if v in USED:
                C[i, USED.index(v)] += 1
    return C


def tally(M, raters, runs, item):
    c = collections.Counter(M[(rv, ru, item)] for rv in raters for ru in runs if (rv, ru, item) in M)
    return {v: c.get(v, 0) for v in VALUES}


# ------------------------------------------------------------------ vectorised alpha / AC1
def _coincidence(C):
    """Per-unit coincidence matrices, shape (units, k, k). Units with fewer than 2 marks give 0."""
    m = C.sum(axis=1)
    ok = m >= 2
    O = np.zeros((C.shape[0], C.shape[1], C.shape[1]))
    for u in np.where(ok)[0]:
        n = C[u]
        O[u] = (np.outer(n, n) - np.diag(n)) / (m[u] - 1)
    return O


def alpha_from_O(O_sum):
    nc = O_sum.sum(axis=1)
    n = nc.sum()
    if n <= 1:
        return float("nan")
    off = ~np.eye(O_sum.shape[0], dtype=bool)
    Do = O_sum[off].sum()
    De = (np.outer(nc, nc)[off]).sum() / (n - 1)
    return float("nan") if De == 0 else 1.0 - Do / De


def _ac1_parts(C):
    m = C.sum(axis=1)
    ok = m >= 2
    pa_u = np.zeros(C.shape[0])
    pa_u[ok] = ((C[ok] * (C[ok] - 1)).sum(axis=1)) / (m[ok] * (m[ok] - 1))
    return pa_u, ok


def ac1_from_parts(pa_u, ok, C):
    if ok.sum() == 0:
        return float("nan")
    Cu = C[ok]
    tot = Cu.sum(axis=0)
    q = int((tot > 0).sum())
    if q < 2:
        return float("nan")
    n = tot.sum()
    pa = pa_u[ok].mean()
    pe = ((tot / n) * (1 - tot / n)).sum() / (q - 1)
    return (pa - pe) / (1 - pe) if pe < 1 else float("nan")


def pct(xs):
    xs = np.sort(np.asarray([x for x in xs if x == x]))
    if xs.size == 0:
        return [float("nan"), float("nan")]
    return [float(xs[int(0.025 * (xs.size - 1))]), float(xs[int(0.975 * (xs.size - 1))])]


def reliability(C, rng, reps=B):
    """alpha, AC1 and percentile bootstrap intervals over runs (rows of C are the units)."""
    O = _coincidence(C)
    pa_u, ok = _ac1_parts(C)
    a = alpha_from_O(O.sum(axis=0))
    g = ac1_from_parts(pa_u, ok, C)
    n = C.shape[0]
    ab, gb = [], []
    for _ in range(reps):
        idx = rng.integers(0, n, n)
        ab.append(alpha_from_O(O[idx].sum(axis=0)))
        gb.append(ac1_from_parts(pa_u[idx], ok[idx], C[idx]))
    return dict(alpha=a, alpha_ci=pct(ab), ac1=g, ac1_ci=pct(gb))


# ------------------------------------------------------------------ pass rates
def rates(C):
    Y, N, NI, NA = C.sum(axis=0)
    return dict(Y=Y, N=N, na_item=NI, na_agent=NA,
                judged=Y / (Y + N) if Y + N else float("nan"),
                brief=Y / (Y + N + NA) if Y + N + NA else float("nan"),
                naA=NA / (Y + N + NA) if Y + N + NA else float("nan"),
                naA_all=NA / (Y + N + NI + NA) if Y + N + NI + NA else float("nan"),
                naI=NI / (Y + N + NI + NA) if Y + N + NI + NA else float("nan"))


def rate_ci(C, rng, reps=B):
    n = C.shape[0]
    out = {"judged": [], "brief": [], "naA": [], "naA_all": [], "naI": []}
    for _ in range(reps):
        r = rates(C[rng.integers(0, n, n)])
        for k in out:
            out[k].append(r[k])
    return {k: pct(v) for k, v in out.items()}


def panel_metrics(M, raters, runs, items=ITEMS, seed=SEED, reps=B, with_ci=True):
    """Everything per item for one panel, plus pooled values. One RNG stream per call."""
    rng = np.random.default_rng(seed)
    per = {}
    for it in items:
        C = counts(M, raters, runs, it)
        d = rates(C)
        d["tally"] = tally(M, raters, runs, it)
        if with_ci:
            d["ci"] = rate_ci(C, rng, reps)
            d["rel"] = reliability(C, rng, reps)
        else:
            O = _coincidence(C)
            pa_u, ok = _ac1_parts(C)
            d["rel"] = dict(alpha=alpha_from_O(O.sum(axis=0)), ac1=ac1_from_parts(pa_u, ok, C))
        per[it] = d
    # pooled over every (run, item) unit
    Cs = np.vstack([counts(M, raters, runs, it) for it in items])
    pooled = rates(Cs)
    O = _coincidence(Cs)
    pa_u, ok = _ac1_parts(Cs)
    pooled["alpha"] = alpha_from_O(O.sum(axis=0))
    pooled["ac1"] = ac1_from_parts(pa_u, ok, Cs)
    if with_ci:
        # resample runs; each run brings its 15 item-units with it
        nr = len(runs)
        blocks = [np.vstack([counts(M, raters, [ru], it) for it in items]) for ru in runs]
        Ob = [_coincidence(b).sum(axis=0) for b in blocks]
        Pb = [_ac1_parts(b) for b in blocks]
        Cb = blocks
        jb, bb, ab, gb, nab, nib = [], [], [], [], [], []
        for _ in range(reps):
            idx = rng.integers(0, nr, nr)
            Cc = np.vstack([Cb[i] for i in idx])
            r = rates(Cc)
            jb.append(r["judged"]); bb.append(r["brief"]); nab.append(r["naA"]); nib.append(r["naI"])
            ab.append(alpha_from_O(sum(Ob[i] for i in idx)))
            gb.append(ac1_from_parts(np.concatenate([Pb[i][0] for i in idx]),
                                     np.concatenate([Pb[i][1] for i in idx]), Cc))
        pooled["judged_ci"] = pct(jb); pooled["brief_ci"] = pct(bb); pooled["alpha_ci"] = pct(ab)
        pooled["ac1_ci"] = pct(gb); pooled["naA_ci"] = pct(nab); pooled["naI_ci"] = pct(nib)
    return dict(items=per, pooled=pooled)


# ------------------------------------------------------------------ comparison
def pearson(x, y):
    x = np.asarray(x, float); y = np.asarray(y, float)
    return float(np.corrcoef(x, y)[0, 1])


def spearman(x, y):
    from scipy.stats import spearmanr
    return float(spearmanr(x, y)[0])


def compare(hm, sm):
    """Human against simulated, per item, under both rules."""
    hj = {it: hm["items"][it]["judged"] for it in ITEMS}
    sj = {it: sm["items"][it]["judged"] for it in ITEMS}
    hb = {it: hm["items"][it]["brief"] for it in ITEMS}
    sb = {it: sm["items"][it]["brief"] for it in ITEMS}
    gap_j = {it: sj[it] - hj[it] for it in ITEMS}
    gap_b = {it: sb[it] - hb[it] for it in ITEMS}
    top3 = sorted(ITEMS, key=lambda i: -gap_j[i])[:3]
    rest = [i for i in ITEMS if i not in top3]
    r_all = pearson([hj[i] for i in ITEMS], [sj[i] for i in ITEMS])
    r_rest = pearson([hj[i] for i in rest], [sj[i] for i in rest])
    from scipy.stats import pearsonr
    p_rest = float(pearsonr([hj[i] for i in rest], [sj[i] for i in rest])[1])
    z = math.atanh(r_rest); se = 1 / math.sqrt(len(rest) - 3)
    ci_rest = [math.tanh(z - 1.959963984540054 * se), math.tanh(z + 1.959963984540054 * se)]
    return dict(hj=hj, sj=sj, hb=hb, sb=sb, gap_judged=gap_j, gap_brief=gap_b,
                top3=top3, rest=rest, r_all=r_all,
                spearman_all=spearman([hj[i] for i in ITEMS], [sj[i] for i in ITEMS]),
                r_rest=r_rest, r_rest_p=p_rest, r_rest_ci=ci_rest,
                mean_gap=float(np.mean(list(gap_j.values()))),
                n_sim_more_lenient=sum(1 for g in gap_j.values() if g > 0),
                rest_gap_range=[min(gap_j[i] for i in rest), max(gap_j[i] for i in rest)])


# ------------------------------------------------------------------ reference implementations
# Copied from the human panel's harness (stats.py) so the vectorised code above is checked
# against the code that produced the numbers on record. Not used for any number that is drawn.
def kripp_ref(units):
    co = collections.Counter()
    for u in units:
        if len(u) < 2:
            continue
        for a, b in itertools.permutations(u, 2):
            co[(a, b)] += 1.0 / (len(u) - 1)
    if not co:
        return float("nan")
    cats = sorted({c for p in co for c in p})
    nc = {c: sum(co[(c, k)] for k in cats) for c in cats}
    n = sum(nc.values())
    if n <= 1:
        return float("nan")
    Do = sum(v for (a, b), v in co.items() if a != b)
    De = sum(nc[a] * nc[b] for a in cats for b in cats if a != b) / (n - 1)
    return float("nan") if De == 0 else 1 - Do / De


def gwet_ac1_ref(units):
    units = [u for u in units if len(u) >= 2]
    cats = sorted({c for u in units for c in u})
    q = len(cats)
    if q < 2 or not units:
        return float("nan")
    pa = sum(sum(1 for a, b in itertools.combinations(u, 2) if a == b) / math.comb(len(u), 2)
             for u in units) / len(units)
    tot = collections.Counter(c for u in units for c in u)
    n = sum(tot.values())
    pe = sum((tot[k] / n) * (1 - tot[k] / n) for k in cats) / (q - 1)
    return (pa - pe) / (1 - pe) if pe < 1 else float("nan")


def units_for(M, raters, runs, item):
    return [[M[(rv, ru, item)] for rv in raters
             if (rv, ru, item) in M and M[(rv, ru, item)] != "abstain"] for ru in runs]


def pilot(items=("BIO-5", "BIO-3", "DEC-4"), reps=1000):
    """Print the full rows for three items chosen to span the strata, for reading."""
    hr, hu, HM = human_table()
    sr, su, SM, meta, contam = sim_table()
    assert hu == su, "run sets differ"
    for name, raters, runs, M in (("human", hr, hu, HM), ("simulated", sr, su, SM)):
        res = panel_metrics(M, raters, runs, items=list(items), reps=reps)
        print(f"== {name}: {len(raters)} raters, {len(runs)} runs")
        for it in items:
            d = res["items"][it]
            ref_a = kripp_ref(units_for(M, raters, runs, it))
            ref_g = gwet_ac1_ref(units_for(M, raters, runs, it))
            print(f"{it}: tally {d['tally']}")
            print(f"   judged {d['judged']:.4f} {np.round(d['ci']['judged'], 3)}  brief {d['brief']:.4f} {np.round(d['ci']['brief'], 3)}  "
                  f"naA {d['naA']:.4f} {np.round(d['ci']['naA'], 3)}")
            print(f"   alpha {d['rel']['alpha']:.4f} {np.round(d['rel']['alpha_ci'], 3)} (reference {ref_a:.4f})   "
                  f"AC1 {d['rel']['ac1']:.4f} {np.round(d['rel']['ac1_ci'], 3)} (reference {ref_g:.4f})")


if __name__ == "__main__":
    import sys
    if "--pilot" in sys.argv:
        pilot()
