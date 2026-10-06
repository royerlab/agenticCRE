#!/usr/bin/env python3
"""Statistics for the human expert panel, matching the simulated panel's methods.

Two questions, kept separate because they are different questions:
  A. Does the rubric work?          inter-rater reliability, discrimination
  B. How does the agent perform?    pass rates per item, per run, per task tier

Every interval is a 95% bootstrap interval. Marks within one run are correlated, so the
agent-performance intervals resample RUNS (cluster bootstrap), never individual marks.
"""
import csv, json, os, math, random, itertools, collections

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ITEMS = ["BIO-1","BIO-2","BIO-3","BIO-4","BIO-5","BIO-6","BIO-7",
         "DEC-1","DEC-2","DEC-3","DEC-4","DEC-5","DEC-6","DEC-7","VER-1"]
VALUES = ["Y", "N", "na_item", "na_agent", "abstain"]
B = 4000
RNG = random.Random(20261005)
RUN4 = ("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-cre-designbench/"
        "analysis/designbench-review/runs-run4.json")
SIM = ("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/"
       "analysis/simulated-reviewer-panel/findings/v2/marks_long.csv")


# ---------------------------------------------------------------- scoring rules
def brief(v):      # the instrument's own rule: na_agent counts as a fail
    return 1 if v == "Y" else (0 if v in ("N", "na_agent") else None)

def judged(v):     # what the reviewer actually judged: Yes against No, nothing else
    return 1 if v == "Y" else (0 if v == "N" else None)


# ---------------------------------------------------------------- reliability
def kripp(units):
    co = collections.Counter()
    for u in units:
        if len(u) < 2: continue
        for a, b in itertools.permutations(u, 2):
            co[(a, b)] += 1.0 / (len(u) - 1)
    if not co: return float("nan")
    cats = sorted({c for p in co for c in p})
    nc = {c: sum(co[(c, k)] for k in cats) for c in cats}
    n = sum(nc.values())
    if n <= 1: return float("nan")
    Do = sum(v for (a, b), v in co.items() if a != b)
    De = sum(nc[a] * nc[b] for a in cats for b in cats if a != b) / (n - 1)
    return float("nan") if De == 0 else 1 - Do / De

def gwet_ac1(units):
    """Gwet's AC1 for many raters, nominal. Unlike alpha it does not collapse when one
    category dominates, so it is the companion statistic when most marks are Yes."""
    units = [u for u in units if len(u) >= 2]
    cats = sorted({c for u in units for c in u}); q = len(cats)
    if q < 2 or not units: return float("nan")
    pa = sum(sum(1 for a, b in itertools.combinations(u, 2) if a == b) / math.comb(len(u), 2)
             for u in units) / len(units)
    tot = collections.Counter(c for u in units for c in u); n = sum(tot.values())
    pe = sum((tot[k] / n) * (1 - tot[k] / n) for k in cats) / (q - 1)
    return (pa - pe) / (1 - pe) if pe < 1 else float("nan")

def pct_agree(units):
    t = a = 0
    for u in units:
        for x, y in itertools.combinations(u, 2):
            t += 1; a += x == y
    return a / t if t else float("nan")

def ci(xs):
    xs = sorted(x for x in xs if x == x)
    if not xs: return [float("nan"), float("nan")]
    return [xs[int(0.025 * (len(xs) - 1))], xs[int(0.975 * (len(xs) - 1))]]

def mean(xs):
    xs = [x for x in xs if x is not None and x == x]
    return sum(xs) / len(xs) if xs else float("nan")


def main():
    rows = list(csv.DictReader(open(os.path.join(ROOT, "outputs", "marks_long.csv"))))
    REV = sorted({r["reviewer"] for r in rows}, key=lambda s: int(s[1:]))
    RUNS = sorted({r["run"] for r in rows})
    M = {(r["reviewer"], r["run"], r["item"]): r["value"] for r in rows}

    meta = {x["id"]: x for x in json.load(open(RUN4))["runs"]}
    tier = {r: meta[r]["tier"] if r in meta else "?" for r in RUNS}
    verdict = {r: str((meta.get(r, {}).get("conclusion") or {}).get("verdict")) for r in RUNS}
    contam = set()
    sim_stats = os.path.join(os.path.dirname(SIM), "stats.json")
    if os.path.exists(sim_stats):
        contam = {tuple(x) for x in json.load(open(sim_stats)).get("contaminated", [])}

    def cell(rv, ru, it): return M.get((rv, ru, it))

    # ============ A. does the rubric work? ============
    items = {}
    for it in ITEMS:
        units = [[cell(rv, ru, it) for rv in REV if cell(rv, ru, it) not in (None, "abstain")] for ru in RUNS]
        units_nc = [[cell(rv, ru, it) for rv in REV if cell(rv, ru, it) not in (None, "abstain")]
                    for ru in RUNS if (ru, it) not in contam]
        boot = []
        for _ in range(B):
            s = [RNG.choice(units) for _ in units]
            boot.append(kripp(s))
        dist = collections.Counter(cell(rv, ru, it) for rv in REV for ru in RUNS if cell(rv, ru, it))
        tot = sum(dist.values())
        bac = []
        for _ in range(B // 4):
            bac.append(gwet_ac1([RNG.choice(units) for _ in units]))
        items[it] = dict(
            alpha=kripp(units), alpha_ci=ci(boot), alpha_no_contam=kripp(units_nc),
            ac1=gwet_ac1(units), ac1_ci=ci(bac),
            pct_agreement=pct_agree(units),
            dist={v: dist.get(v, 0) for v in VALUES},
            n=tot)

    pooled = [[cell(rv, ru, it) for rv in REV if cell(rv, ru, it) not in (None, "abstain")]
              for ru in RUNS for it in ITEMS]
    pboot = []
    for _ in range(B // 4):
        rs = [RNG.choice(RUNS) for _ in RUNS]
        pboot.append(kripp([[cell(rv, ru, it) for rv in REV if cell(rv, ru, it) not in (None, "abstain")]
                            for ru in rs for it in ITEMS]))

    pairwise = {}
    for a, b in itertools.combinations(REV, 2):
        t = g = 0
        for ru in RUNS:
            for it in ITEMS:
                x, y = cell(a, ru, it), cell(b, ru, it)
                if x in (None, "abstain") or y in (None, "abstain"): continue
                t += 1; g += x == y
        pairwise[f"{a}|{b}"] = dict(agree=g / t if t else float("nan"), n=t)

    # ============ B. how does the agent perform? ============
    def run_score(ru, rule, its=ITEMS, revs=REV):
        s = [rule(cell(rv, ru, it)) for rv in revs for it in its if cell(rv, ru, it)]
        s = [x for x in s if x is not None]
        return (sum(s) / len(s)) if s else float("nan"), len(s)

    runs = {}
    for ru in RUNS:
        bj, nj = run_score(ru, judged); bb, nb = run_score(ru, brief)
        rb = []
        for _ in range(B // 4):
            rv = [RNG.choice(REV) for _ in REV]
            rb.append(run_score(ru, judged, revs=rv)[0])
        runs[ru] = dict(tier=tier[ru], verdict=verdict[ru],
                        judged=bj, judged_ci=ci(rb), judged_n=nj, brief=bb, brief_n=nb,
                        N=sum(1 for rv in REV for it in ITEMS if cell(rv, ru, it) == "N"),
                        na_agent=sum(1 for rv in REV for it in ITEMS if cell(rv, ru, it) == "na_agent"))

    def overall(rule, runs_subset):
        num = den = 0
        for ru in runs_subset:
            for rv in REV:
                for it in ITEMS:
                    s = rule(cell(rv, ru, it))
                    if s is None: continue
                    num += s; den += 1
        return num / den if den else float("nan")

    def cluster_ci(rule, runs_subset):
        bs = []
        for _ in range(B):
            rs = [RNG.choice(runs_subset) for _ in runs_subset]
            bs.append(overall(rule, rs))
        return ci(bs)

    perf = dict(
        judged=overall(judged, RUNS), judged_ci=cluster_ci(judged, RUNS),
        brief=overall(brief, RUNS), brief_ci=cluster_ci(brief, RUNS))

    per_item_perf = {}
    for it in ITEMS:
        def ov(rule, rs): 
            v = [rule(cell(rv, ru, it)) for ru in rs for rv in REV if cell(rv, ru, it)]
            v = [x for x in v if x is not None]
            return sum(v) / len(v) if v else float("nan"), len(v)
        j, nj = ov(judged, RUNS)
        bs = [ov(judged, [RNG.choice(RUNS) for _ in RUNS])[0] for _ in range(B // 2)]
        per_item_perf[it] = dict(judged=j, judged_ci=ci(bs), n=nj, brief=ov(brief, RUNS)[0])

    tiers = {}
    for t in sorted(set(tier.values())):
        rs = [r for r in RUNS if tier[r] == t]
        tiers[t] = dict(runs=rs, n_runs=len(rs), judged=overall(judged, rs),
                        judged_ci=cluster_ci(judged, rs) if len(rs) > 1 else [float("nan")] * 2,
                        brief=overall(brief, rs))

    vgroups = {}
    for v in sorted(set(verdict.values())):
        rs = [r for r in RUNS if verdict[r] == v]
        vgroups[v] = dict(runs=rs, n_runs=len(rs), judged=overall(judged, rs), brief=overall(brief, rs))

    # brief-rule vs judgement: how much of the run ranking does na_agent drive?
    def pearson(x, y):
        n = len(x); mx, my = sum(x) / n, sum(y) / n
        sx = math.sqrt(sum((a - mx) ** 2 for a in x)); sy = math.sqrt(sum((b - my) ** 2 for b in y))
        return sum((a - mx) * (b - my) for a, b in zip(x, y)) / (sx * sy) if sx and sy else float("nan")
    def spearman(x, y):
        rk = lambda v: {i: r for r, i in enumerate(sorted(range(len(v)), key=lambda k: v[k]))}
        rx, ry = rk(x), rk(y)
        return pearson([rx[i] for i in range(len(x))], [ry[i] for i in range(len(y))])
    ok = [r for r in RUNS if runs[r]["judged"] == runs[r]["judged"]]
    bj = [runs[r]["brief"] for r in ok]; jj = [runs[r]["judged"] for r in ok]
    na = [runs[r]["na_agent"] for r in ok]
    rule = dict(r_brief_vs_na_agent=pearson(bj, na), r2=pearson(bj, na) ** 2,
                spearman_brief_vs_judged=spearman(bj, jj))

    reviewers = {}
    for rv in REV:
        v = [cell(rv, ru, it) for ru in RUNS for it in ITEMS if cell(rv, ru, it)]
        c = collections.Counter(v)
        s = [judged(x) for x in v if judged(x) is not None]
        reviewers[rv] = dict(n=len(v), dist={k: c.get(k, 0) for k in VALUES},
                             judged=sum(s) / len(s) if s else float("nan"),
                             abstain_rate=c.get("abstain", 0) / max(1, len(v)),
                             comments=sum(1 for r in rows if r["reviewer"] == rv and r["comment"]))

    # ============ C. human panel vs simulated panel ============
    sim = None
    if os.path.exists(SIM):
        srows = list(csv.DictReader(open(SIM)))
        S = collections.defaultdict(list)
        for r in srows: S[(r["run"], r["item"])].append(r["value"])
        hp = {it: per_item_perf[it]["judged"] for it in ITEMS}
        sp = {}
        for it in ITEMS:
            v = [judged(x) for ru in RUNS for x in S.get((ru, it), [])]
            v = [x for x in v if x is not None]
            sp[it] = sum(v) / len(v) if v else float("nan")
        ha = {it: items[it]["alpha"] for it in ITEMS}
        # majority answer per cell, human vs simulated
        agree = tot = 0
        for ru in RUNS:
            for it in ITEMS:
                h = collections.Counter(cell(rv, ru, it) for rv in REV if cell(rv, ru, it) not in (None, "abstain"))
                s = collections.Counter(x for x in S.get((ru, it), []) if x != "abstain")
                if not h or not s: continue
                tot += 1; agree += h.most_common(1)[0][0] == s.most_common(1)[0][0]
        common = [it for it in ITEMS if hp[it] == hp[it] and sp[it] == sp[it]]
        gap = {it: sp[it] - hp[it] for it in common}
        # the three items where the simulated panel was most lenient; r on the rest says
        # whether the two panels agree outside those items
        outliers = sorted(common, key=lambda i: -gap[i])[:3]
        rest = [i for i in common if i not in outliers]
        sim = dict(per_item_pass_human=hp, per_item_pass_sim=sp, gap_sim_minus_human=gap,
                   r_item_pass=pearson([hp[i] for i in common], [sp[i] for i in common]),
                   spearman_item_pass=spearman([hp[i] for i in common], [sp[i] for i in common]),
                   largest_gap_items=outliers,
                   r_item_pass_without_largest_gaps=pearson([hp[i] for i in rest], [sp[i] for i in rest]),
                   n_items_without_largest_gaps=len(rest),
                   mean_gap=sum(gap.values()) / len(gap),
                   n_items_sim_more_lenient=sum(1 for g in gap.values() if g > 0),
                   majority_cell_agreement=agree / tot if tot else float("nan"), cells_compared=tot)

    out = dict(n_reviewers=len(REV), n_runs=len(RUNS), n_items=len(ITEMS),
               n_marks=len(rows), contaminated=[list(x) for x in sorted(contam)],
               reliability=dict(pooled_alpha=kripp(pooled), pooled_alpha_ci=ci(pboot),
                                pooled_ac1=gwet_ac1(pooled),
                                pooled_pct_agreement=pct_agree(pooled), items=items, pairwise=pairwise),
               performance=dict(overall=perf, items=per_item_perf, runs=runs,
                                tiers=tiers, verdicts=vgroups, scoring_rule=rule),
               reviewers=reviewers, vs_simulated=sim,
               method=dict(bootstrap_reps=B, seed=20261005,
                           interval="95% percentile bootstrap; agent-performance intervals resample runs",
                           alpha="Krippendorff nominal, abstain treated as missing"))
    json.dump(out, open(os.path.join(ROOT, "outputs", "stats.json"), "w"), indent=1, default=str)

    f3 = lambda x: "  nan" if x != x else f"{x:.3f}"
    print(f"AGENT PERFORMANCE (n={len(RUNS)} runs, {len(REV)} reviewers)")
    print(f"  judged  Y/(Y+N)            {f3(perf['judged'])}  95% CI {f3(perf['judged_ci'][0])}-{f3(perf['judged_ci'][1])}")
    print(f"  brief   na_agent counts as No {f3(perf['brief'])}  95% CI {f3(perf['brief_ci'][0])}-{f3(perf['brief_ci'][1])}")
    print(f"  r(brief, na_agent) = {f3(rule['r_brief_vs_na_agent'])}  R2 {f3(rule['r2'])} | "
          f"spearman(brief, judged) = {f3(rule['spearman_brief_vs_judged'])}")
    print(f"\nRUBRIC RELIABILITY  pooled alpha {f3(out['reliability']['pooled_alpha'])} "
          f"[{f3(out['reliability']['pooled_alpha_ci'][0])}, {f3(out['reliability']['pooled_alpha_ci'][1])}]"
          f"  AC1 {f3(out['reliability']['pooled_ac1'])}  %agree {f3(out['reliability']['pooled_pct_agreement'])}")
    print(f"\n{'item':7s} {'alpha':>6s} {'95%CI':>13s} {'%agr':>5s} | {'agent pass':>10s} {'95%CI':>13s}  {'Y':>4s} {'N':>4s} {'naI':>4s} {'naA':>4s} {'abs':>4s}")
    for it in ITEMS:
        a = items[it]; p = per_item_perf[it]; d = a["dist"]
        print(f"{it:7s} {f3(a['alpha']):>6s} [{f3(a['alpha_ci'][0])},{f3(a['alpha_ci'][1])}] {f3(a['pct_agreement']):>5s} | "
              f"{f3(p['judged']):>10s} [{f3(p['judged_ci'][0])},{f3(p['judged_ci'][1])}]  "
              f"{d['Y']:4d} {d['N']:4d} {d['na_item']:4d} {d['na_agent']:4d} {d['abstain']:4d}")
    print("\nBY TASK TIER")
    for t, v in tiers.items():
        print(f"  {t:12s} n={v['n_runs']:2d}  judged {f3(v['judged'])}  [{f3(v['judged_ci'][0])},{f3(v['judged_ci'][1])}]  brief {f3(v['brief'])}")
    print("\nBY AGENT VERDICT")
    for t, v in vgroups.items():
        print(f"  {t:20s} n={v['n_runs']:2d}  judged {f3(v['judged'])}  brief {f3(v['brief'])}")
    print("\nREVIEWERS")
    for rv, v in reviewers.items():
        d = v["dist"]
        print(f"  {rv}  n={v['n']}  judged {f3(v['judged'])}  N={d['N']} naA={d['na_agent']} naI={d['na_item']} abs={d['abstain']}  comments={v['comments']}")
    if sim:
        print(f"\nHUMAN vs SIMULATED  r(per-item pass) = {f3(sim['r_item_pass'])} "
              f"(spearman {f3(sim['spearman_item_pass'])}) | without {','.join(sim['largest_gap_items'])}: "
              f"r = {f3(sim['r_item_pass_without_largest_gaps'])} on {sim['n_items_without_largest_gaps']} items | "
              f"mean gap sim-human {f3(sim['mean_gap'])}, sim more lenient on {sim['n_items_sim_more_lenient']}/15 | "
              f"majority answer agrees on {f3(sim['majority_cell_agreement'])} of {sim['cells_compared']} cells")


if __name__ == "__main__":
    main()
