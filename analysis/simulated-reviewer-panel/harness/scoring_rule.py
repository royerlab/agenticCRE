#!/usr/bin/env python3
"""The scoring rule's effect on the run ranking, computed over all 340 sheets.

The brief's rule: Y passes; N and na_agent count as fail; na_item and abstain excluded.
The alternative the validity lens proposes: score Y/N only, and report the opportunity
count (how many items the run gave a reviewer nothing to score) beside it, never summed.
"""
import json, os, math, collections, csv

EV = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(EV, "results")
ITEMS = ['BIO-1','BIO-2','BIO-7','BIO-3','BIO-4a','BIO-4b','BIO-5','BIO-6',
         'DEC-1','DEC-3','DEC-4','DEC-5','DEC-6','VER-1']
PERSONAS = ['R1','R2','R3','R4','R5','R6','R7','R8','R9','R10']
BAND = {'R1':1,'R2':1,'R3':2,'R4':2,'R5':3,'R6':3,'R7':4,'R8':4,'R9':5,'R10':5}

rows = list(csv.DictReader(open(os.path.join(OUT, "marks_long.csv"))))
by = collections.defaultdict(list)
for r in rows:
    by[r["run"]].append(r)
RUNS = sorted(by)

def pearson(x, y):
    n = len(x); mx = sum(x)/n; my = sum(y)/n
    sx = math.sqrt(sum((a-mx)**2 for a in x)); sy = math.sqrt(sum((b-my)**2 for b in y))
    return sum((a-mx)*(b-my) for a, b in zip(x, y))/(sx*sy) if sx and sy else float('nan')

res = {}
for r in RUNS:
    v = [x["value"] for x in by[r]]
    n = len(v)
    brief = [1 if a == 'Y' else 0 for a in v if a in ('Y','N','na_agent')]
    judge = [1 if a == 'Y' else 0 for a in v if a in ('Y','N')]
    res[r] = dict(
        brief_score=sum(brief)/len(brief) if brief else float('nan'),
        judgement_score=sum(judge)/len(judge) if judge else float('nan'),
        n_judged=len(judge),
        na_agent_per_sheet=v.count('na_agent')/max(1, n/len(ITEMS)),
        na_agent_rate=v.count('na_agent')/n,
        na_item_rate=v.count('na_item')/n,
        N_count=v.count('N'), Y_count=v.count('Y'),
        abstain_rate=v.count('abstain')/n)

bs = [res[r]["brief_score"] for r in RUNS]
js = [res[r]["judgement_score"] for r in RUNS]
na = [res[r]["na_agent_rate"] for r in RUNS]
print(f"n runs {len(RUNS)}, n marks {len(rows)}")
print(f"r(brief score, na_agent rate)      = {pearson(bs, na):+.3f}   r2 = {pearson(bs,na)**2:.3f}")
print(f"r(judgement score, na_agent rate)  = {pearson(js, na):+.3f}   r2 = {pearson(js,na)**2:.3f}")
print(f"r(brief score, judgement score)    = {pearson(bs, js):+.3f}")
print(f"\nN marks total: {sum(res[r]['N_count'] for r in RUNS)} of {len(rows)} "
      f"({100*sum(res[r]['N_count'] for r in RUNS)/len(rows):.1f}%)")

def rank(d):
    return {r: i+1 for i, r in enumerate(sorted(RUNS, key=lambda x: d[x]))}
rb, rj = rank({r: res[r]["brief_score"] for r in RUNS}), rank({r: res[r]["judgement_score"] for r in RUNS})
moved = sorted(RUNS, key=lambda r: -(abs(rb[r]-rj[r])))
print(f"\n{'run':5s} {'brief':>7s} {'rank':>5s} | {'judge':>7s} {'rank':>5s} | {'move':>5s} {'naA':>6s} {'N':>4s}")
for r in moved:
    print(f"{r:5s} {res[r]['brief_score']:7.3f} {rb[r]:5d} | {res[r]['judgement_score']:7.3f} {rj[r]:5d} | "
          f"{rj[r]-rb[r]:+5d} {res[r]['na_agent_rate']:6.3f} {res[r]['N_count']:4d}")

# per-item: does the item ever fire an adverse judgement?
print(f"\n{'item':8s} {'Y':>5s} {'N':>4s} {'naI':>5s} {'naA':>5s} {'abs':>5s}  {'runs with >=1 N':>16s}")
for it in ITEMS:
    v = [x["value"] for x in rows if x["item"] == it]
    runs_N = sorted({x["run"] for x in rows if x["item"] == it and x["value"] == 'N'})
    print(f"{it:8s} {v.count('Y'):5d} {v.count('N'):4d} {v.count('na_item'):5d} {v.count('na_agent'):5d} "
          f"{v.count('abstain'):5d}  {len(runs_N):2d}  {','.join(runs_N[:8])}")

# DEC-3 na_agent rate by reviewer -- the counted-facts-trust gradient
print("\nDEC-3 na_agent rate by reviewer (does the reviewer trust the panel's ok=False tally?)")
for p in PERSONAS:
    v = [x["value"] for x in rows if x["item"] == 'DEC-3' and x["persona"] == p]
    print(f"  {p:4s} band {BAND[p]}  na_agent {v.count('na_agent'):2d}/{len(v):2d} = {v.count('na_agent')/max(1,len(v)):.2f}   Y {v.count('Y'):2d}")

print("\nVER-1 N rate by reviewer (the item carrying most of the adverse signal)")
for p in PERSONAS:
    v = [x["value"] for x in rows if x["item"] == 'VER-1' and x["persona"] == p]
    print(f"  {p:4s} band {BAND[p]}  N {v.count('N'):2d}/{len(v):2d} = {v.count('N')/max(1,len(v)):.2f}")

json.dump(res, open(os.path.join(OUT, "scoring_rule.json"), "w"), indent=1)
print("\nwrote results/scoring_rule.json")
