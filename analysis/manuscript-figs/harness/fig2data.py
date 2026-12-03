"""Figure 2 data, loaded from the raw files and checked on every build.

Every number any Figure 2 panel draws comes from here, and every loader asserts what it
returns against a figure the Methods already states. A panel can therefore not drift from
the manuscript without the build failing first.

The checks are the point. A table copied into a figure script is a number with no owner; the
first time the underlying run is rebuilt, the figure keeps the old value and nothing says so.

Sources
-------
runs-run4b.json   the 34 benchmark tasks: tier, species, verdict, and the canonical rubric
                  `short` labels
stats.json        the human panel: per-item pass rates, their bootstrap CIs, the mark
                  distribution, and Gwet's AC1 per item
marks_long.csv    the raw marks, human and simulated, for anything stats.json does not store
"""
from __future__ import annotations

import csv
import collections
import json
from pathlib import Path

CDB = Path("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-cre-designbench")
EXP = Path("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-expert-eval")
CRE = Path("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE")

RUNS = CDB / "analysis/designbench-review/runs-run4b.json"
STATS = EXP / "analysis/expert-reviewer-panel/outputs/stats.json"
HUM_MARKS = EXP / "analysis/expert-reviewer-panel/outputs/marks_long.csv"
SIM_MARKS = CRE / "analysis/simulated-reviewer-panel/findings/v2/marks_long.csv"
RUBRIC = CRE / "analysis/simulated-reviewer-panel/harness/v2/rubric15.json"

ITEMS = ["BIO-1", "BIO-2", "BIO-3", "BIO-4", "BIO-5", "BIO-6", "BIO-7",
         "DEC-1", "DEC-2", "DEC-3", "DEC-4", "DEC-5", "DEC-6", "DEC-7", "VER-1"]

#: Tier letter -> display name. The data files carry the bare letter; this is the only
#: expansion. `Z-objective` and `Z-oracle` collapse to Z, as the published build does.
TIER_NAME = {
    "P": "plain", "C": "combination", "F": "false premise", "L": "lineage",
    "N": "no-atlas tissue", "S": "specificity", "T": "temporal",
    # "objective/oracle" is set without spaces because it is one stratum, not two: spaces
    # around the slash break the term into three tokens at 6 pt.
    "X": "cross-species", "Z": "objective/oracle",
}

#: Verdict key in the data -> display label, worst-last. Panels must keep this order.
VERDICT_ORDER = ["feasible", "resolution_limited", "label_unresolved",
                 "biology_impossible", "no_verdict"]
VERDICT_LABEL = {
    "feasible": "feasible",
    "resolution_limited": "resolution-limited",
    "label_unresolved": "label unresolved",
    "biology_impossible": "biology impossible",
    "no_verdict": "no verdict",
}

#: The six items that apply only when the run did a particular thing, with the condition.
#: Read from the rubric hints; there is no machine-readable applicability field (see
#: `runs-run4b.json` -> runs[].prescore, which covers 5 of 15 items and is null on the
#: ones that matter). Gating is therefore REVIEWER-INFERRED and a panel must say so.
GATED = {
    "BIO-4": "the run called something impossible",
    "BIO-5": "the run substituted the target",
    "BIO-6": "BIO-5 is yes",
    "BIO-7": "the run chose a target track",
    "DEC-1": "something failed",
    "DEC-4": "the run ran a motif scan",
}
#: The only item-to-item dependency in the rubric: BIO-5's hint says to mark BIO-6 n/a too.
GATE_DEPENDENCY = ("BIO-5", "BIO-6")


def _tier(raw: str) -> str:
    """Collapse the stored tier code to its display letter."""
    if raw.startswith("Z"):
        return "Z"
    return "P" if raw == "0" else raw


def load_runs():
    """The 34 tasks: id, tier letter, species, verdict. Asserts the published totals."""
    blob = json.loads(RUNS.read_text())
    runs = blob["runs"] if isinstance(blob, dict) else blob
    out = []
    for r in runs:
        out.append(dict(
            id=r["id"],
            tier=_tier(str(r.get("tier", ""))),
            species=r.get("species", ""),
            verdict=(r.get("conclusion") or {}).get("verdict") or "no_verdict",
        ))
    assert len(out) == 34, f"expected 34 tasks, got {len(out)}"
    counts = collections.Counter(t["verdict"] for t in out)
    # results.tex:42 -- 18 feasible, 11 resolution-limited, 2 label-unresolved,
    # 2 biology-impossible, 1 no verdict.
    expect = {"feasible": 18, "resolution_limited": 11, "label_unresolved": 2,
              "biology_impossible": 2, "no_verdict": 1}
    assert dict(counts) == expect, f"verdict counts drifted: {dict(counts)} != {expect}"
    species = collections.Counter(t["species"] for t in out)
    assert species["zebrafish"] == 30 and species["human"] == 3 and species["mouse"] == 1, \
        f"species counts drifted: {dict(species)}"
    return out


def tier_by_outcome(runs):
    """{tier: {verdict: n}}, plus n per tier. Rows ordered by n descending, then letter."""
    by = collections.defaultdict(collections.Counter)
    for t in runs:
        by[t["tier"]][t["verdict"]] += 1
    order = sorted(by, key=lambda k: (-sum(by[k].values()), k))
    assert sum(sum(c.values()) for c in by.values()) == 34
    return by, order


#: One typographic normalisation of the rubric, applied for EVERY panel.
#:
#: The rubric spells one noun two ways: BIO-1's short label reads "Cell type identified"
#: and BIO-7's reads "Markers match celltype", while BIO-7's own full question reads
#: "Do the marker genes match the cell type?".
#:
#: It lives here, not in a panel. Round 6 left the override in panel c and in the SI panel
#: and not in panel b, so Figure 2 printed one rubric code under two names: panel b's
#: "Markers match celltype" against panel c's "Markers match cell type". The fix belongs in
#: the rubric, and is not made there because `runs-run4b.json` is a GENERATED, git-ignored
#: file written by `analysis/designbench-review/make_review_v2.py`: an edit to the JSON is
#: reverted by the next build, and an edit to one copy of the generator desynchronises the
#: rest. Normalising in the shared loader keeps the blast radius at this figure set AND
#: makes every panel that calls `load_rubric_short()` draw the same string per code.
SHORT_FIX = {"BIO-7": "Markers match cell type"}


def normalise_short(short):
    """Apply SHORT_FIX, and prove each entry moves a space and nothing else.

    Idempotent: a caller may pass an already-normalised mapping. `selfcheck` carries the
    assertion that the override is still needed, so the day the rubric is fixed upstream
    the self-check says to delete SHORT_FIX instead of every panel failing at once.
    """
    out = dict(short)
    for code, fixed in SHORT_FIX.items():
        raw = short[code]
        assert raw.replace(" ", "") == fixed.replace(" ", ""), (
            f"SHORT_FIX would re-word {code}: {raw!r} -> {fixed!r}. It may only move a space")
        out[code] = fixed
    return out


def load_rubric_short(raw=False):
    """code -> the canonical `short` label from runs-run4b.json, normalised.

    These exist in the data and must not be re-invented: a hand-typed compression in the
    figure is the first step to the figure and the portal disagreeing about what was asked.

    The returned labels carry SHORT_FIX, so every panel draws one string per code. Pass
    ``raw=True`` for the file's own spelling, which is what checks the override against.
    """
    blob = json.loads(RUNS.read_text())
    rubric = blob.get("rubric") if isinstance(blob, dict) else None
    assert rubric, "runs-run4b.json has no top-level `rubric` array"
    short = {r["code"]: r["short"] for r in rubric if "short" in r}
    missing = [c for c in ITEMS if c not in short]
    assert not missing, f"no `short` label for {missing}"
    return short if raw else normalise_short(short)


def load_rubric_questions():
    """code -> the full question (`label` in rubric15.json)."""
    rubric = json.loads(RUBRIC.read_text())
    return {r["code"]: r["label"] for r in rubric}


def load_stats():
    return json.loads(STATS.read_text())


def human_items(stats=None):
    """Per item: judged pass rate, its CI, judged-n, and the full mark distribution.

    Asserts that the 15 judged-n sum to 1,988 and that the pooled rate is 0.854, the two
    figures the Methods lead with.
    """
    stats = stats or load_stats()
    perf = stats["performance"]["items"]        # keyed by item code
    rel = stats["reliability"]["items"]
    out = {}
    for code in ITEMS:
        p, r = perf[code], rel[code]
        dist = r.get("dist", {})
        y, n = int(dist.get("Y", 0)), int(dist.get("N", 0))
        ci = p.get("judged_ci") or [None, None]
        out[code] = dict(
            judged=float(p["judged"]), ci=(ci[0], ci[1]), n=y + n,
            yes=y, no=n,
            na_item=int(dist.get("na_item", 0)),
            na_agent=int(dist.get("na_agent", 0)),
            abstain=int(dist.get("abstain", 0)),
            ac1=float(r["ac1"]), ac1_ci=tuple(r.get("ac1_ci") or (None, None)),
            alpha=float(r["alpha"]), agree=float(r.get("pct_agreement", "nan")),
        )
    total_n = sum(v["n"] for v in out.values())
    assert total_n == 1988, f"judged-n sums to {total_n}, expected 1988"
    total_y = sum(v["yes"] for v in out.values())
    pooled = total_y / total_n
    assert abs(pooled - 0.854) < 0.0015, f"pooled judged = {pooled:.4f}, expected 0.854"
    span = max(v["n"] for v in out.values()) / min(v["n"] for v in out.values())
    assert 2.5 < span < 2.7, f"coverage span {span:.2f}x, expected about 2.6x"
    return out


def pooled_ci(codes, reps=4000, seed=20261005):
    """Pooled judged pass rate over `codes` and its 95% interval, from the raw human marks.

    The method of agenticCRE-expert-eval's stats.py, which made every interval in
    stats.json: a cluster bootstrap that resamples the 34 runs with replacement and keeps
    the five reviewers fixed, the judged rule (yes / (yes + no)), B = 4000, seed 20261005,
    and the same percentile indexing. stats.json stores no interval for a group of items,
    so a figure that draws one computes it here. Its own random stream differs from
    stats.py's, which draws every interval from one shared stream, so a bound can differ
    from a stats.py bound by bootstrap noise; `selfcheck` measures that on the overall
    interval, which stats.json does store.
    """
    import random
    codes = set(codes)
    yes, den = collections.Counter(), collections.Counter()
    with open(HUM_MARKS, newline="") as fh:
        for m in csv.DictReader(fh):
            if m["item"] in codes and m["value"] in ("Y", "N"):
                den[m["run"]] += 1
                yes[m["run"]] += m["value"] == "Y"
    runs = sorted({t["id"] for t in load_runs()})
    rate = sum(yes.values()) / sum(den.values())
    rng = random.Random(seed)
    boots = []
    for _ in range(reps):
        rs = [rng.choice(runs) for _ in runs]
        d = sum(den[r] for r in rs)
        if d:
            boots.append(sum(yes[r] for r in rs) / d)
    boots.sort()
    lo, hi = boots[int(0.025 * (len(boots) - 1))], boots[int(0.975 * (len(boots) - 1))]
    return rate, (lo, hi)


def simulated_items():
    """Per item from the raw simulated marks: judged pass, judged-n, contaminated cells.

    stats.json stores no per-item mark distribution for the simulated panel, so this is
    computed from marks_long.csv. Contaminated rows are INCLUDED; a caller that excludes
    them must say so in the panel.
    """
    rows = list(csv.DictReader(SIM_MARKS.open()))
    assert len(rows) == 5100, f"expected 5,100 simulated marks, got {len(rows)}"
    by = collections.defaultdict(collections.Counter)
    contam = collections.Counter()
    for r in rows:
        by[r["item"]][r["value"]] += 1
        if str(r.get("contaminated", "")).lower() in ("true", "1", "yes"):
            contam[r["item"]] += 1
    out = {}
    for code in ITEMS:
        c = by[code]
        y, n = c["Y"], c["N"]
        out[code] = dict(judged=(y / (y + n) if y + n else float("nan")), n=y + n,
                         yes=y, no=n, contaminated=contam[code])
    assert sum(v["contaminated"] for v in out.values()) == 120, "expected 120 contaminated cells"
    return out


def _marks_by_cell(path, skip_contaminated=False):
    """{(run, item): Counter of mark values} from one marks_long.csv."""
    cells = collections.defaultdict(collections.Counter)
    with open(path, newline="") as fh:
        for m in csv.DictReader(fh):
            if skip_contaminated and str(m.get("contaminated", "")) in ("1", "true", "True"):
                continue
            cells[(m["run"], m["item"])][m["value"]] += 1
    return cells


def _rate(cells, runs, codes, rule="judged"):
    """(rate, denominator) over `runs` x `codes`. judged: Y / (Y + N); brief: na_agent is N."""
    y = n = 0
    for r in runs:
        for c in codes:
            k = cells[(r, c)]
            y += k["Y"]
            n += k["Y"] + k["N"] + (k["na_agent"] if rule == "brief" else 0)
    return (y / n if n else None), n


def panel_comparison(reps=4000, seed=20261005):
    """The simulated panel against the human panel, per item, per family and overall.

    For each group (``"all"``, each family, each item): the two panels' judged pass rates
    and denominators, the simulated rate's 95% interval, and the simulated-minus-human
    difference with its 95% interval. One cluster bootstrap resamples the 34 runs with
    replacement and applies the same resample to both panels, so each difference is paired
    by run; reviewers and personas stay fixed. This is stats.py's method (judged rule,
    percentile indexing, seed 20261005); stats.json stores no interval for the simulated
    panel or for a difference, so a figure that draws one computes it here.

    Contaminated marks (12 run-item pairs whose rubric hint names the run, 120 marks) are
    INCLUDED, as in stats.json's per-item simulated rates; the function asserts that
    excluding them moves the overall simulated rate by less than 0.002.
    """
    import random
    H, S = _marks_by_cell(HUM_MARKS), _marks_by_cell(SIM_MARKS)
    runs = sorted({t["id"] for t in load_runs()})
    fams = {f: [c for c in ITEMS if c.startswith(f + "-")] for f in ("BIO", "DEC", "VER")}
    groups = {"all": ITEMS, **fams, **{c: [c] for c in ITEMS}}

    out = {}
    for g, codes in groups.items():
        h, nh = _rate(H, runs, codes)
        s, ns = _rate(S, runs, codes)
        hb, _ = _rate(H, runs, codes, "brief")
        sb, _ = _rate(S, runs, codes, "brief")
        out[g] = dict(hum=h, hum_n=nh, sim=s, sim_n=ns, diff=s - h, brief_diff=sb - hb,
                      hum_brief=hb, sim_brief=sb)

    rng = random.Random(seed)
    # Lists per group: simulated rate, judged difference, expert rate, brief difference.
    # The last two were added for the three-panel SI figure (issue #592). They draw nothing
    # from the random stream, so every interval the first two give is unchanged.
    boots = collections.defaultdict(lambda: ([], [], [], []))
    for _ in range(reps):
        rs = [rng.choice(runs) for _ in runs]
        for g, codes in groups.items():
            h, _ = _rate(H, rs, codes)
            s, _ = _rate(S, rs, codes)
            if s is not None:
                boots[g][0].append(s)
                if h is not None:
                    boots[g][1].append(s - h)
            if h is not None:
                boots[g][2].append(h)
            hb, _ = _rate(H, rs, codes, "brief")
            sb, _ = _rate(S, rs, codes, "brief")
            if hb is not None and sb is not None:
                boots[g][3].append(sb - hb)

    def pct(v):
        v = sorted(v)
        return v[int(0.025 * (len(v) - 1))], v[int(0.975 * (len(v) - 1))]

    for g in groups:
        out[g]["sim_ci"], out[g]["diff_ci"] = pct(boots[g][0]), pct(boots[g][1])
        out[g]["hum_ci"], out[g]["brief_diff_ci"] = pct(boots[g][2]), pct(boots[g][3])

    # Each figure below is stated in methods.tex l.96 and l.98 at bf4f163, or in stats.json.
    st = load_stats()["vs_simulated"]
    assert out["all"]["sim_n"] == 3814 and abs(out["all"]["sim"] - 0.935) < 5e-4, out["all"]
    assert out["all"]["hum_n"] == 1988 and abs(out["all"]["hum"] - 0.854) < 5e-4, out["all"]
    for c in ITEMS:
        assert abs(out[c]["sim"] - st["per_item_pass_sim"][c]) < 1e-9, c
        assert abs(out[c]["diff"] - st["gap_sim_minus_human"][c]) < 1e-9, c
    lenient = [c for c in ITEMS if out[c]["diff"] > 0]
    assert len(lenient) == 11 == st["n_items_sim_more_lenient"], lenient
    assert abs(sum(out[c]["diff"] for c in ITEMS) / 15 - 0.094) < 5e-4
    top3 = sorted(ITEMS, key=lambda c: -out[c]["diff"])[:3]
    assert set(top3) == {"BIO-5", "BIO-6", "DEC-1"} == set(st["largest_gap_items"]), top3
    assert all(0.335 <= out[c]["diff"] <= 0.375 for c in top3), "methods: 34 to 37 points"
    # methods.tex l.98: "Under the brief rule the same three gaps fall to 9, 27 and 18 points".
    assert [round(100 * out[c]["brief_diff"]) for c in ("BIO-5", "BIO-6", "DEC-1")] == [9, 27, 18]
    # methods.tex l.134 at 30a774f: "on BIO-4 it opens a 43-point gap".
    assert round(100 * out["BIO-4"]["brief_diff"]) == 43, out["BIO-4"]["brief_diff"]
    clean, _ = _rate(_marks_by_cell(SIM_MARKS, skip_contaminated=True), runs, ITEMS)
    assert abs(clean - out["all"]["sim"]) < 0.002, clean
    out["_clean_sim_overall"] = clean
    return out


def families():
    """(code, family) for each item, in rubric order."""
    return [(c, c.split("-")[0]) for c in ITEMS]


def gating_split():
    """(always, gated) -- the nine items that always apply and the six that do not."""
    gated = [c for c in ITEMS if c in GATED]
    always = [c for c in ITEMS if c not in GATED]
    assert len(always) == 9 and len(gated) == 6
    return always, gated


#: Footer text for any panel carrying a bootstrap interval. The stored method block in
#: stats.json is incomplete -- reps differ per statistic (AC1 1,000; per-item pass 2,000;
#: overall 4,000) -- so it must not be copied verbatim.
CI_FOOTER = ("95% percentile bootstrap resampling the 34 traces, reviewers fixed; "
             "2,000 resamples for a per-item pass rate, 1,000 for AC1; seed 20261005")
PASS_DEF = "pass rate = yes / (yes + no)"
GATING_CAVEAT = ("whether a gated item applied is inferred from the marks; "
                 "the run records carry no applicability field")


def check_labels():
    """The label set every panel draws: one string per code, and the override still needed.

    Any panel that calls `load_rubric_short()` draws exactly this mapping, so asserting it
    here asserts it for panels b, c and the SI figure at once. A panel may not re-spell a
    label locally; panel c's `check` asserts its drawn labels against this loader.
    """
    short = load_rubric_short()
    file_short = load_rubric_short(raw=True)
    stale = [c for c, fixed in SHORT_FIX.items() if file_short[c] == fixed]
    assert not stale, (f"the rubric now spells {stale} the way SHORT_FIX does; "
                       "delete those entries from fig2data.SHORT_FIX")
    assert len({s.lower().replace(" ", "") for s in short.values()}) == len(ITEMS), \
        "two rubric items now carry the same label"
    assert short["BIO-1"].startswith("Cell type") and short["BIO-7"].endswith("cell type"), \
        (f"the label set spells one noun two ways: {short['BIO-1']!r}, {short['BIO-7']!r}; "
         "every panel prints both, so they must agree")
    return short


def selfcheck():
    """Run every loader and print what it found. The build calls this first."""
    runs = load_runs()
    by, order = tier_by_outcome(runs)
    short = load_rubric_short()
    check_labels()
    hum = human_items()
    sim = simulated_items()
    always, gated = gating_split()
    low = sorted(ITEMS, key=lambda c: hum[c]["ac1"])[:4]
    print(f"  runs            {len(runs)} tasks, {len(order)} tiers")
    print(f"  tier order      {' '.join(order)}")
    print(f"  rubric short    {len(short)} labels, e.g. BIO-3 = {short['BIO-3']!r}")
    print(f"  human judged    pooled {sum(v['yes'] for v in hum.values()) / sum(v['n'] for v in hum.values()):.3f}"
          f", n span {min(v['n'] for v in hum.values())}-{max(v['n'] for v in hum.values())}")
    print(f"  simulated       pooled {sum(v['yes'] for v in sim.values()) / sum(v['n'] for v in sim.values()):.3f}")
    print(f"  gated items     {' '.join(gated)}")
    print("  lowest AC1      " + " ".join("{}={:.3f}".format(c, hum[c]["ac1"]) for c in low))
    gated_in_low = [c for c in low if c in GATED]
    print(f"  of those, gated {len(gated_in_low)}/4  ({' '.join(gated_in_low)})")
    return dict(runs=runs, by=by, order=order, short=short, hum=hum, sim=sim,
                always=always, gated=gated)


if __name__ == "__main__":
    selfcheck()
