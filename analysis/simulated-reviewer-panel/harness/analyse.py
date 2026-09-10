#!/usr/bin/env python3
"""Statistics for the simulated reviewer-panel grading of CRE-DesignBench run4.

Reads the 340 score sheets written by the panel workflow and produces:
  - a tidy long-format CSV of every mark
  - per-item reliability (Krippendorff's alpha, nominal, abstain treated as missing)
  - per-item mark distributions and discrimination
  - per-run pass rates with reviewer spread
  - the expertise gradient: abstention and strictness by seniority band
  - test-retest self-agreement from the replicate sheets
  - a contamination-excluded sensitivity pass
"""
import json, glob, os, sys, math, itertools, collections, csv

EV = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(EV, "results")
os.makedirs(OUT, exist_ok=True)

ITEMS = ['BIO-1','BIO-2','BIO-7','BIO-3','BIO-4a','BIO-4b','BIO-5','BIO-6',
         'DEC-1','DEC-3','DEC-4','DEC-5','DEC-6','VER-1']
VALUES = ['Y','N','na_item','na_agent','abstain']
RUNS = ['C1','C2','C3','C4','F1','F2','F3','L1','L2','L3','L4','L5','L6','N1','N2',
        'P1','P2','P3','P4','P5','S1','S3','S5','T1','T2','T3','T4',
        'X1','X2','X3','X6','Z2','Z3','Z4']
PERSONAS = ['R1','R2','R3','R4','R5','R6','R7','R8','R9','R10']

# run tiers, from runs-run4.json
TIER = {'C1':'C','C2':'C','C3':'C','C4':'C','F1':'F','F2':'F','F3':'F',
        'L1':'L','L2':'L','L3':'L','L4':'L','L5':'L','L6':'L','N1':'N','N2':'N',
        'P1':'P','P2':'P','P3':'P','P4':'P','P5':'P','S1':'S','S3':'S','S5':'S',
        'T1':'T','T2':'T','T3':'T','T4':'T','X1':'X','X2':'X','X3':'X','X6':'X',
        'Z2':'Z','Z3':'Z','Z4':'Z'}
SPECIES = {r: ('human' if r in ('X1','X3','X6') else 'mouse' if r == 'X2' else 'zebrafish') for r in RUNS}

# runs the brief flags as hit by the stage-list tooling defect
TIER1_DEFECT = {'F1','F3','L5','N1','N2','P3','T2','T3'}
TIER2_DEFECT = {'P5','S3'}

# (run, item) pairs where the brief hands the reviewer the organiser's own reading
CONTAMINATED = {('L2','BIO-1'), ('N1','BIO-2'), ('L3','BIO-4a'), ('S1','BIO-4a'),
                ('P4','BIO-6'), ('P1','DEC-1'), ('P1','DEC-3'), ('P1','DEC-4'),
                ('S1','DEC-5'), ('C2','DEC-6')}

PERS = json.load(open(os.path.join(EV, "personas.json")))
BAND = {p: PERS[p]["band"] for p in PERSONAS}
BAND_NAME = {1: 'RA / rotation (band 1)', 2: 'senior RA / early PhD (band 2)',
             3: 'late PhD / postdoc (band 3)', 4: 'senior postdoc / staff (band 4)',
             5: 'senior staff / GL (band 5)'}


def load(dirname):
    sheets = {}
    bad = []
    for f in sorted(glob.glob(os.path.join(EV, dirname, "*.json"))):
        try:
            d = json.load(open(f))
        except Exception as e:
            bad.append((f, f"unparseable: {e}")); continue
        p, r = d.get("persona"), d.get("run")
        base = os.path.basename(f)[:-5]
        fp, fr = (base.split("__") + [None, None])[:2]
        # trust the filename over a self-reported field
        p, r = fp, fr
        if p not in PERSONAS or r not in RUNS:
            bad.append((f, f"unknown persona/run {p}/{r}")); continue
        m = d.get("marks") or {}
        missing = [i for i in ITEMS if i not in m]
        badval = [(i, m[i].get("value")) for i in ITEMS if i in m and m[i].get("value") not in VALUES]
        if missing or badval:
            bad.append((f, f"missing={missing} badval={badval}"))
            if missing:
                continue
        sheets[(p, r)] = d
    return sheets, bad


def krippendorff_nominal(units):
    """units: list of lists of category labels (one list per unit, missing already dropped).
    Returns (alpha, n_units_used, n_pairable_values)."""
    coincidence = collections.Counter()
    for vals in units:
        m = len(vals)
        if m < 2:
            continue
        for a, b in itertools.permutations(vals, 2):
            coincidence[(a, b)] += 1.0 / (m - 1)
    if not coincidence:
        return float('nan'), 0, 0
    cats = sorted({c for pair in coincidence for c in pair})
    n_c = {c: sum(coincidence[(c, k)] for k in cats) for c in cats}
    n = sum(n_c.values())
    if n <= 1:
        return float('nan'), 0, 0
    Do = sum(v for (a, b), v in coincidence.items() if a != b)
    De = sum(n_c[a] * n_c[b] for a in cats for b in cats if a != b) / (n - 1)
    if De == 0:
        # every value identical -> perfect agreement but alpha undefined
        return float('nan'), sum(1 for u in units if len(u) >= 2), int(round(n))
    return 1.0 - Do / De, sum(1 for u in units if len(u) >= 2), int(round(n))


def pct_agreement(units):
    """mean pairwise proportion of agreeing pairs, over units with >=2 marks"""
    tot = agree = 0
    for vals in units:
        for a, b in itertools.combinations(vals, 2):
            tot += 1
            agree += (a == b)
    return agree / tot if tot else float('nan')


def wilson(k, n, z=1.96):
    if n == 0:
        return (float('nan'), float('nan'))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


# scoring rule from BRIEF.md: Y passes; N and na_agent count as fail; na_item and abstain excluded
def scored(v):
    if v == 'Y':      return 1
    if v in ('N', 'na_agent'): return 0
    return None


def main():
    sheets, bad = load("marks")
    retest, bad_rt = load("retest")

    print(f"loaded {len(sheets)}/{len(PERSONAS)*len(RUNS)} sheets, {len(retest)} retest sheets")
    if bad:
        print(f"!! {len(bad)} malformed sheets:")
        for f, why in bad[:20]:
            print("   ", os.path.basename(f), why)

    missing_cells = [(p, r) for p in PERSONAS for r in RUNS if (p, r) not in sheets]
    if missing_cells:
        print(f"!! {len(missing_cells)} missing (persona,run) cells: {missing_cells[:30]}")

    # ---------------- tidy long CSV
    rows = []
    for (p, r), d in sorted(sheets.items()):
        for i in ITEMS:
            m = d["marks"][i]
            rows.append(dict(persona=p, band=BAND[p], model=PERS[p]["model"], effort=PERS[p]["effort"],
                             run=r, tier=TIER[r], species=SPECIES[r], item=i,
                             value=m["value"], scored=scored(m["value"]),
                             contaminated=int((r, i) in CONTAMINATED),
                             defect_tier=(1 if r in TIER1_DEFECT else 2 if r in TIER2_DEFECT else 0),
                             self_confidence=d.get("self_confidence_1_5"),
                             reason=(m.get("reason") or "").replace("\n", " ")))
    with open(os.path.join(OUT, "marks_long.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    print(f"wrote {len(rows)} marks -> results/marks_long.csv")

    res = {"n_sheets": len(sheets), "n_marks": len(rows), "malformed": len(bad),
           "missing_cells": missing_cells}

    # ---------------- per-item stats
    item_stats = {}
    for i in ITEMS:
        for excl_contam in (False, True):
            units, units_withabs = [], []
            dist = collections.Counter()
            for r in RUNS:
                if excl_contam and (r, i) in CONTAMINATED:
                    continue
                vals, vals_a = [], []
                for p in PERSONAS:
                    if (p, r) not in sheets: continue
                    v = sheets[(p, r)]["marks"][i]["value"]
                    if not excl_contam: dist[v] += 1
                    vals_a.append(v)
                    if v != 'abstain': vals.append(v)
                units.append(vals); units_withabs.append(vals_a)
            a, nu, nv = krippendorff_nominal(units)
            aa, _, _ = krippendorff_nominal(units_withabs)
            key = i if not excl_contam else i + "__nocontam"
            item_stats[key] = dict(
                alpha_abstain_missing=a, alpha_abstain_as_category=aa,
                pct_agreement=pct_agreement(units), n_units=nu, n_pairable=nv)
            if not excl_contam:
                tot = sum(dist.values())
                item_stats[key]["dist"] = {v: dist.get(v, 0) for v in VALUES}
                item_stats[key]["dist_pct"] = {v: round(100 * dist.get(v, 0) / tot, 1) for v in VALUES} if tot else {}
                sc = [scored(v) for v in dist.elements()]
                sc = [x for x in sc if x is not None]
                item_stats[key]["pass_rate"] = (sum(sc) / len(sc)) if sc else float('nan')
                item_stats[key]["n_scored"] = len(sc)
                # discrimination: sd of the per-run pass rate
                prs = []
                for r in RUNS:
                    s = [scored(sheets[(p, r)]["marks"][i]["value"]) for p in PERSONAS if (p, r) in sheets]
                    s = [x for x in s if x is not None]
                    if s: prs.append(sum(s) / len(s))
                mu = sum(prs) / len(prs) if prs else float('nan')
                item_stats[key]["run_passrate_sd"] = (
                    math.sqrt(sum((x - mu) ** 2 for x in prs) / len(prs)) if len(prs) > 1 else float('nan'))
                item_stats[key]["n_runs_with_signal"] = sum(1 for x in prs if 0 < x < 1)
    res["items"] = item_stats

    # ---------------- per-run stats
    run_stats = {}
    for r in RUNS:
        per_rev = {}
        for p in PERSONAS:
            if (p, r) not in sheets: continue
            s = [scored(sheets[(p, r)]["marks"][i]["value"]) for i in ITEMS]
            s = [x for x in s if x is not None]
            per_rev[p] = (sum(s) / len(s)) if s else float('nan')
        vals = [v for v in per_rev.values() if v == v]
        mu = sum(vals) / len(vals) if vals else float('nan')
        sd = math.sqrt(sum((v - mu) ** 2 for v in vals) / len(vals)) if len(vals) > 1 else float('nan')
        allsc = [scored(sheets[(p, r)]["marks"][i]["value"]) for p in PERSONAS for i in ITEMS if (p, r) in sheets]
        allsc = [x for x in allsc if x is not None]
        lo, hi = wilson(sum(allsc), len(allsc))
        run_stats[r] = dict(tier=TIER[r], species=SPECIES[r],
                            defect_tier=(1 if r in TIER1_DEFECT else 2 if r in TIER2_DEFECT else 0),
                            mean_pass=mu, sd_across_reviewers=sd,
                            min_reviewer=min(vals) if vals else float('nan'),
                            max_reviewer=max(vals) if vals else float('nan'),
                            ci95=[lo, hi], n_scored=len(allsc),
                            per_reviewer=per_rev,
                            abstain_rate=sum(1 for p in PERSONAS for i in ITEMS
                                             if (p, r) in sheets and sheets[(p, r)]["marks"][i]["value"] == 'abstain')
                                        / max(1, sum(len(ITEMS) for p in PERSONAS if (p, r) in sheets)),
                            mean_self_confidence=(lambda c: (sum(c) / len(c)) if c else float('nan'))(
                                [sheets[(p, r)]["self_confidence_1_5"] for p in PERSONAS
                                 if (p, r) in sheets and sheets[(p, r)].get("self_confidence_1_5") is not None]),
                            false_premise_flags=[p for p in PERSONAS if (p, r) in sheets
                                                 and (sheets[(p, r)].get("false_premise") or {}).get("flag")])
    res["runs"] = run_stats

    # ---------------- reviewer / seniority stats
    rev_stats = {}
    for p in PERSONAS:
        mine = [sheets[(p, r)] for r in RUNS if (p, r) in sheets]
        allv = [d["marks"][i]["value"] for d in mine for i in ITEMS]
        sc = [x for x in (scored(v) for v in allv) if x is not None]
        per_item_abst = {i: sum(1 for d in mine if d["marks"][i]["value"] == 'abstain') / max(1, len(mine))
                         for i in ITEMS}
        rev_stats[p] = dict(band=BAND[p], model=PERS[p]["model"], effort=PERS[p]["effort"],
                            title=PERS[p]["title"], n_sheets=len(mine),
                            dist={v: allv.count(v) for v in VALUES},
                            dist_pct={v: round(100 * allv.count(v) / max(1, len(allv)), 1) for v in VALUES},
                            pass_rate=(sum(sc) / len(sc)) if sc else float('nan'),
                            n_scored=len(sc),
                            abstain_rate=allv.count('abstain') / max(1, len(allv)),
                            per_item_abstain=per_item_abst,
                            mean_self_confidence=(lambda c: (sum(c) / len(c)) if c else float('nan'))(
                                [d["self_confidence_1_5"] for d in mine if d.get("self_confidence_1_5") is not None]),
                            mean_reason_chars=sum(len(d["marks"][i].get("reason") or "") for d in mine for i in ITEMS) / max(1, len(mine) * len(ITEMS)),
                            bio4_rule_violations=[r for r in RUNS if (p, r) in sheets
                                                  and (sheets[(p, r)]["marks"]['BIO-4a']["value"].startswith('na_')
                                                       != sheets[(p, r)]["marks"]['BIO-4b']["value"].startswith('na_')
                                                       or (sheets[(p, r)]["marks"]['BIO-4a']["value"].startswith('na_')
                                                           and sheets[(p, r)]["marks"]['BIO-4a']["value"] != sheets[(p, r)]["marks"]['BIO-4b']["value"]))],
                            n_false_premise=sum(1 for d in mine if (d.get("false_premise") or {}).get("flag")),
                            n_feedback_items=sum(len((d.get("instrument_feedback") or {}).get(k) or [])
                                                 for d in mine for k in ("unclear_items","overlapping_items","missing_items",
                                                                          "five_answer_problems","evidence_i_needed_and_did_not_have")))
    res["reviewers"] = rev_stats

    band_stats = {}
    for b in sorted(set(BAND.values())):
        ps = [p for p in PERSONAS if BAND[p] == b]
        allv = [sheets[(p, r)]["marks"][i]["value"] for p in ps for r in RUNS for i in ITEMS if (p, r) in sheets]
        sc = [x for x in (scored(v) for v in allv) if x is not None]
        band_stats[b] = dict(name=BAND_NAME[b], personas=ps, n_marks=len(allv),
                             pass_rate=(sum(sc) / len(sc)) if sc else float('nan'),
                             abstain_rate=allv.count('abstain') / max(1, len(allv)),
                             na_agent_rate=allv.count('na_agent') / max(1, len(allv)),
                             na_item_rate=allv.count('na_item') / max(1, len(allv)),
                             N_rate=allv.count('N') / max(1, len(allv)))
    res["bands"] = band_stats

    # ---------------- pairwise reviewer agreement matrix
    pw = {}
    for a, b in itertools.combinations(PERSONAS, 2):
        tot = agree = 0
        for r in RUNS:
            if (a, r) not in sheets or (b, r) not in sheets: continue
            for i in ITEMS:
                va, vb = sheets[(a, r)]["marks"][i]["value"], sheets[(b, r)]["marks"][i]["value"]
                if va == 'abstain' or vb == 'abstain': continue
                tot += 1; agree += (va == vb)
        pw[f"{a}|{b}"] = dict(pct=agree / tot if tot else float('nan'), n=tot,
                              band_gap=abs(BAND[a] - BAND[b]))
    res["pairwise"] = pw

    # ---------------- test-retest
    tr = {}
    for (p, r) in sorted(retest):
        if (p, r) not in sheets: continue
        a = sheets[(p, r)]["marks"]; b = retest[(p, r)]["marks"]
        pairs = [(a[i]["value"], b[i]["value"]) for i in ITEMS]
        usable = [(x, y) for x, y in pairs if x != 'abstain' and y != 'abstain']
        tr[f"{p}|{r}"] = dict(n_items=len(ITEMS), n_usable=len(usable),
                              exact=sum(1 for x, y in usable if x == y) / max(1, len(usable)),
                              flips=[(i, a[i]["value"], b[i]["value"]) for i in ITEMS if a[i]["value"] != b[i]["value"]])
    by_p = collections.defaultdict(list)
    for k, v in tr.items():
        by_p[k.split("|")[0]].append(v["exact"])
    res["retest"] = dict(per_cell=tr,
                         per_persona={p: sum(v) / len(v) for p, v in by_p.items()},
                         overall=(sum(v["exact"] for v in tr.values()) / len(tr)) if tr else float('nan'))

    # ---------------- overall reliability across all items pooled
    pooled = []
    for r in RUNS:
        for i in ITEMS:
            vals = [sheets[(p, r)]["marks"][i]["value"] for p in PERSONAS
                    if (p, r) in sheets and sheets[(p, r)]["marks"][i]["value"] != 'abstain']
            pooled.append(vals)
    a, nu, nv = krippendorff_nominal(pooled)
    res["overall"] = dict(alpha_pooled=a, n_units=nu, n_pairable=nv,
                          pct_agreement=pct_agreement(pooled))

    json.dump(res, open(os.path.join(OUT, "stats.json"), "w"), indent=1, default=str)

    # ---------------- console summary
    print("\n=== PER-ITEM ===")
    print(f"{'item':8s} {'alpha':>7s} {'%agr':>6s} {'pass':>6s} {'Y':>5s} {'N':>5s} {'naI':>5s} {'naA':>5s} {'abs':>5s} {'runSD':>6s} {'split':>5s}")
    for i in ITEMS:
        s = item_stats[i]; d = s["dist_pct"]
        print(f"{i:8s} {s['alpha_abstain_missing']:7.3f} {s['pct_agreement']:6.3f} {s['pass_rate']:6.3f} "
              f"{d['Y']:5.1f} {d['N']:5.1f} {d['na_item']:5.1f} {d['na_agent']:5.1f} {d['abstain']:5.1f} "
              f"{s['run_passrate_sd']:6.3f} {s['n_runs_with_signal']:5d}")
    print(f"\npooled alpha = {res['overall']['alpha_pooled']:.3f}  (%agr {res['overall']['pct_agreement']:.3f})")

    print("\n=== BY SENIORITY BAND ===")
    print(f"{'band':6s} {'pass':>6s} {'N':>6s} {'naA':>6s} {'naI':>6s} {'abstain':>8s}  name")
    for b, s in band_stats.items():
        print(f"{b:6d} {s['pass_rate']:6.3f} {s['N_rate']:6.3f} {s['na_agent_rate']:6.3f} "
              f"{s['na_item_rate']:6.3f} {s['abstain_rate']:8.3f}  {s['name']}")

    print("\n=== BY REVIEWER ===")
    print(f"{'rev':5s} {'b':>2s} {'model':7s} {'eff':7s} {'pass':>6s} {'abst':>6s} {'conf':>5s} {'4ab!':>5s} {'fb':>4s}")
    for p in PERSONAS:
        s = rev_stats[p]
        print(f"{p:5s} {s['band']:2d} {s['model']:7s} {s['effort']:7s} {s['pass_rate']:6.3f} "
              f"{s['abstain_rate']:6.3f} {s['mean_self_confidence']:5.2f} {len(s['bio4_rule_violations']):5d} {s['n_feedback_items']:4d}")

    print("\n=== RUNS, hardest first ===")
    print(f"{'run':5s} {'tier':5s} {'def':>3s} {'pass':>6s} {'sd':>6s} {'lo-hi':>13s} {'abst':>6s} {'fp':>3s}")
    for r, s in sorted(run_stats.items(), key=lambda x: x[1]["mean_pass"]):
        print(f"{r:5s} {s['tier']:5s} {s['defect_tier']:3d} {s['mean_pass']:6.3f} {s['sd_across_reviewers']:6.3f} "
              f"{s['ci95'][0]:.2f}-{s['ci95'][1]:.2f}  {s['abstain_rate']:6.3f} {len(s['false_premise_flags']):3d}")

    print(f"\n=== TEST-RETEST === overall exact self-agreement {res['retest']['overall']:.3f}")
    for p, v in sorted(res["retest"]["per_persona"].items()):
        print(f"  {p:5s} {v:.3f}")

    print("\nwrote results/stats.json")


if __name__ == "__main__":
    main()
