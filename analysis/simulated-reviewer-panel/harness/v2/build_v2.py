#!/usr/bin/env python3
"""Recover any missing V2 sheets, compute the statistics, and emit the V2 console data."""
import json, glob, os, re, ast, math, itertools, collections, csv, sys

EV = os.path.dirname(os.path.abspath(__file__))
TD = sys.argv[1] if len(sys.argv) > 1 else None      # workflow transcript dir, for recovery
ITEMS = [i["code"] for i in json.load(open(EV + "/rubric15.json"))]
RUB = {i["code"]: i for i in json.load(open(EV + "/rubric15.json"))}
VALUES = ["Y", "N", "na_item", "na_agent", "abstain"]
RUNS = sorted(os.path.basename(p)[:-4] for p in glob.glob(EV + "/panes_v2/*.txt"))
PERS = json.load(open(EV + "/personas.json"))
ORDER = ["R1","R2","R3","R4","R5","R6","R7","R8","R9","R10"]
CONTAM = {tuple(x) for x in json.load(open(EV + "/contaminated_v2.json"))}


def recover(td, outdir, want):
    """Sheets that returned valid data but were never written. Identify by the target path
    in the agent's own prompt, never by the agent's self-reported persona field."""
    if not td or not os.path.isdir(td):
        return 0
    res = {}
    for l in open(os.path.join(td, "journal.jsonl")):
        r = json.loads(l)
        if r.get("type") == "result":
            res[r["agentId"]] = r["result"]
    pat = re.compile(r"Write your sheet to (\S+?)/(R\d+)__([A-Z]\d+)\.json")
    n = 0
    for f in glob.glob(os.path.join(td, "agent-*.jsonl")):
        aid = os.path.basename(f)[6:-6]
        if aid not in res:
            continue
        m = pat.search(open(f, errors="replace").read(80000))
        if not m or not m.group(1).endswith(outdir.split("/")[-1]):
            continue
        pid, run = m.group(2), m.group(3)
        if (pid, run) in want:
            continue
        try:
            o = ast.literal_eval(res[aid]) if isinstance(res[aid], str) else res[aid]
        except Exception:
            continue
        if not isinstance(o, dict) or "marks" not in o:
            continue
        o["persona"], o["run"] = pid, run
        o["_recovered_from_journal"] = True
        json.dump(o, open(f"{outdir}/{pid}__{run}.json", "w"), indent=1)
        want.add((pid, run)); n += 1
    return n


def load(dirname):
    sheets, bad = {}, []
    for f in sorted(glob.glob(os.path.join(EV, dirname, "*.json"))):
        base = os.path.basename(f)[:-5]
        if "__" not in base:
            continue
        p, r = base.split("__", 1)
        try:
            d = json.load(open(f))
        except Exception as e:
            bad.append((base, str(e))); continue
        m = d.get("marks") or {}
        if any(i not in m or m[i].get("value") not in VALUES for i in ITEMS):
            bad.append((base, "missing or invalid item")); continue
        sheets[(p, r)] = d
    return sheets, bad


def kripp(units):
    co = collections.Counter()
    for v in units:
        if len(v) < 2: continue
        for a, b in itertools.permutations(v, 2): co[(a, b)] += 1.0 / (len(v) - 1)
    if not co: return float("nan")
    cats = sorted({c for p in co for c in p})
    nc = {c: sum(co[(c, k)] for k in cats) for c in cats}
    n = sum(nc.values())
    if n <= 1: return float("nan")
    Do = sum(v for (a, b), v in co.items() if a != b)
    De = sum(nc[a] * nc[b] for a in cats for b in cats if a != b) / (n - 1)
    return float("nan") if De == 0 else 1.0 - Do / De


def pct(units):
    t = a = 0
    for v in units:
        for x, y in itertools.combinations(v, 2):
            t += 1; a += (x == y)
    return a / t if t else float("nan")


def scored(v):
    return 1 if v == "Y" else (0 if v in ("N", "na_agent") else None)


def main():
    def good(p):
        try:
            d = json.load(open(p)); return isinstance(d, dict) and "marks" in d
        except Exception:
            return False
    # a file that will not parse is worse than an absent one: recovery must replace it
    want = {tuple(os.path.basename(p)[:-5].split("__", 1))
            for p in glob.glob(EV + "/marks_v2/*.json") if good(p)}
    n1 = recover(TD, EV + "/marks_v2", want)
    wantr = {tuple(os.path.basename(p)[:-5].split("__", 1))
             for p in glob.glob(EV + "/retest_v2/*.json") if good(p)}
    n2 = recover(TD, EV + "/retest_v2", wantr)
    print(f"recovered {n1} sheets, {n2} retest sheets from the journal")

    sheets, bad = load("marks_v2")
    retest, _ = load("retest_v2")
    print(f"loaded {len(sheets)}/{len(ORDER)*len(RUNS)} sheets, {len(retest)} retest")
    miss = [(p, r) for p in ORDER for r in RUNS if (p, r) not in sheets]
    if miss: print(f"!! still missing {len(miss)}: {miss[:12]}")
    if bad:  print(f"!! {len(bad)} malformed: {bad[:6]}")

    rows = []
    for (p, r), d in sorted(sheets.items()):
        for i in ITEMS:
            m = d["marks"][i]
            rows.append(dict(persona=p, band=PERS[p]["band"], model=PERS[p]["model"],
                             run=r, item=i, value=m["value"], scored=scored(m["value"]),
                             contaminated=int((r, i) in CONTAM),
                             self_confidence=d.get("self_confidence_1_5"),
                             reason=(m.get("reason") or "").replace("\n", " ")))
    os.makedirs(EV + "/results_v2", exist_ok=True)
    with open(EV + "/results_v2/marks_long.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)

    item_stats = {}
    for i in ITEMS:
        units, dist = [], collections.Counter()
        for r in RUNS:
            v = [sheets[(p, r)]["marks"][i]["value"] for p in ORDER if (p, r) in sheets]
            for x in v: dist[x] += 1
            units.append([x for x in v if x != "abstain"])
        sc = [x for x in (scored(x) for x in dist.elements()) if x is not None]
        prs = []
        for r in RUNS:
            s = [scored(sheets[(p, r)]["marks"][i]["value"]) for p in ORDER if (p, r) in sheets]
            s = [x for x in s if x is not None]
            if s: prs.append(sum(s) / len(s))
        mu = sum(prs) / len(prs) if prs else float("nan")
        item_stats[i] = dict(alpha=kripp(units), pct_agreement=pct(units),
                             dist={v: dist.get(v, 0) for v in VALUES},
                             pass_rate=(sum(sc) / len(sc)) if sc else float("nan"),
                             run_passrate_sd=(math.sqrt(sum((x - mu) ** 2 for x in prs) / len(prs)) if len(prs) > 1 else float("nan")))

    run_stats = {}
    for r in RUNS:
        allv = [sheets[(p, r)]["marks"][i]["value"] for p in ORDER for i in ITEMS if (p, r) in sheets]
        brief = [x for x in (scored(v) for v in allv) if x is not None]
        judge = [1 if v == "Y" else 0 for v in allv if v in ("Y", "N")]
        run_stats[r] = dict(brief_score=(sum(brief) / len(brief)) if brief else float("nan"),
                            judgement_score=(sum(judge) / len(judge)) if judge else float("nan"),
                            N_count=allv.count("N"), na_agent_rate=allv.count("na_agent") / max(1, len(allv)))

    rev = {}
    for p in ORDER:
        mine = [sheets[(p, r)] for r in RUNS if (p, r) in sheets]
        allv = [d["marks"][i]["value"] for d in mine for i in ITEMS]
        sc = [x for x in (scored(v) for v in allv) if x is not None]
        conf = [d["self_confidence_1_5"] for d in mine if d.get("self_confidence_1_5") is not None]
        rev[p] = dict(band=PERS[p]["band"], model=PERS[p]["model"], effort=PERS[p]["effort"],
                      title=PERS[p]["title"], n=len(mine),
                      dist={v: allv.count(v) for v in VALUES},
                      pass_rate=(sum(sc) / len(sc)) if sc else float("nan"),
                      abstain_rate=allv.count("abstain") / max(1, len(allv)),
                      mean_conf=(sum(conf) / len(conf)) if conf else float("nan"))

    tr = {}
    for (p, r) in sorted(retest):
        if (p, r) not in sheets: continue
        a, b = sheets[(p, r)]["marks"], retest[(p, r)]["marks"]
        use = [(a[i]["value"], b[i]["value"]) for i in ITEMS
               if a[i]["value"] != "abstain" and b[i]["value"] != "abstain"]
        tr[p] = tr.get(p, []) + [sum(1 for x, y in use if x == y) / max(1, len(use))]
    retest_p = {p: sum(v) / len(v) for p, v in tr.items()}

    pooled = [[sheets[(p, r)]["marks"][i]["value"] for p in ORDER
               if (p, r) in sheets and sheets[(p, r)]["marks"][i]["value"] != "abstain"]
              for r in RUNS for i in ITEMS]

    VC = {v: k for k, v in enumerate(VALUES)}
    M = {}
    for (p, r), d in sheets.items():
        for i in ITEMS:
            M.setdefault(r, {}).setdefault(i, [None] * 10)
            M[r][i][ORDER.index(p)] = [VC[d["marks"][i]["value"]], d["marks"][i]["reason"].strip()]

    src = json.load(open("/hpc/projects/data.science/yangjoon.kim/github_repos/"
                         "agenticCRE-cre-designbench/analysis/designbench-review/runs-run4.json"))
    dm = lambda s: re.sub(r"\[\[(\w+):([^\]]*)\]\]", lambda m: m.group(2), str(s))
    runs_meta = {x["id"]: dict(task=dm(x["task"]), tier=x["tier"], species=x["species"],
                               verdict=str((x.get("conclusion") or {}).get("verdict")),
                               calls=(x.get("counts") or {}).get("all"),
                               failed=(x.get("counts") or {}).get("failed")) for x in src["runs"]}

    out = dict(order=ORDER, items=ITEMS,
               itemtext={i: RUB[i]["label"] for i in ITEMS},
               itemhint={i: RUB[i]["hint"] for i in ITEMS},
               values=VALUES, marks=M, runs=runs_meta,
               personas={p: dict(band=PERS[p]["band"], model=PERS[p]["model"],
                                 effort=PERS[p]["effort"], title=PERS[p]["title"]) for p in ORDER},
               itemstats=item_stats, scoring=run_stats, reviewers=rev,
               contaminated=[list(x) for x in sorted(CONTAM)],
               overall=dict(alpha=kripp(pooled), pct=pct(pooled),
                            n_sheets=len(sheets), n_marks=len(rows),
                            n_no=sum(1 for x in rows if x["value"] == "N"),
                            retest=(sum(sum(v) / len(v) for v in tr.values()) / len(tr)) if tr else float("nan"),
                            retest_per=retest_p))
    json.dump(out, open(EV + "/panel_data_v2.json", "w"), separators=(",", ":"), default=str)
    print(f"\npooled alpha {out['overall']['alpha']:.3f} | %agr {out['overall']['pct']:.3f} | "
          f"{out['overall']['n_no']} of {len(rows)} marks are No "
          f"({100*out['overall']['n_no']/len(rows):.1f}%) | retest {out['overall']['retest']:.3f}")
    print(f"\n{'item':8s} {'alpha':>7s} {'%agr':>6s} {'pass':>6s} {'Y':>5s} {'N':>4s} {'naI':>5s} {'naA':>5s} {'abs':>4s} {'runSD':>6s}")
    for i in ITEMS:
        s = item_stats[i]; d = s["dist"]; t = sum(d.values())
        print(f"{i:8s} {s['alpha']:7.3f} {s['pct_agreement']:6.3f} {s['pass_rate']:6.3f} "
              f"{100*d['Y']/t:5.1f} {100*d['N']/t:4.1f} {100*d['na_item']/t:5.1f} "
              f"{100*d['na_agent']/t:5.1f} {100*d['abstain']/t:4.1f} {s['run_passrate_sd']:6.3f}")


if __name__ == "__main__":
    main()
