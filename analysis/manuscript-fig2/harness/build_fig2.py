#!/usr/bin/env python3
"""Figure 2 — panels 2a, 2c, 2d, plus the combined composite. House style (figure-style
skill). 2b withheld; see README.md in this directory for why.

Every number plotted here is re-derived from the raw source files in this script, not copied
from a prior report, so the panel and the number behind it cannot drift apart. Draw functions
take an Axes and are shared between the standalone per-panel files and the composite, so the
composite is never a re-paste of the standalone PNGs — it is the same vector objects, laid
out once more.

Sources — run4b throughout. run3 was an earlier, separate execution of the same task ids and
was never the graded build; its verdicts differ from run4b's for several tasks (e.g. C4 and L2
are biology_impossible in run3 but feasible in run4b) and must not be mixed in.
  2a  agenticCRE-cre-designbench/analysis/designbench-review/runs-run4b.json (34 tasks, tier/species/verdict)
  2b  same file, conclusion.{verdict,why,sequences} per task
  2c  agenticCRE/analysis/simulated-reviewer-panel/findings/v2/marks_long.csv (10 reviewers)
  2d  agenticCRE-expert-eval/analysis/expert-reviewer-panel/outputs/marks_long.csv (5 reviewers)
"""
import json, csv, collections, random, os
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

CDB = "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-cre-designbench"
SIM = "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/analysis/simulated-reviewer-panel/findings/v2/marks_long.csv"
HUM = "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-expert-eval/analysis/expert-reviewer-panel/outputs/marks_long.csv"
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "figures")
os.makedirs(OUT, exist_ok=True)

RNG_SEED = 20261005
B = 4000

mpl.rcParams.update({
    "figure.constrained_layout.use": True,
    "font.family": "sans-serif", "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
    "font.size": 8, "axes.titlesize": 9, "axes.labelsize": 8,
    "xtick.labelsize": 7, "ytick.labelsize": 7,
    "axes.linewidth": 0.6, "lines.linewidth": 1.2,
    "axes.spines.top": False, "axes.spines.right": False,
    "legend.frameon": False, "savefig.dpi": 300, "savefig.bbox": "tight",
})

# ---- one locked style for the whole Figure 2 set ---------------------------------------
WONG = dict(black="#000000", amber="#E69F00", sky="#56B4E9", green="#009E73",
            yellow="#F0E442", blue="#0072B2", vermillion="#D55E00", purple="#CC79A7")
FAMILY = {"BIO": WONG["blue"], "DEC": WONG["purple"], "VER": WONG["vermillion"]}  # 2c/2d only
ORGANISM = {"zebrafish": WONG["green"], "human": WONG["amber"], "mouse": WONG["sky"]}  # 2a only
ITEMS = ["BIO-1", "BIO-2", "BIO-3", "BIO-4", "BIO-5", "BIO-6", "BIO-7",
         "DEC-1", "DEC-2", "DEC-3", "DEC-4", "DEC-5", "DEC-6", "DEC-7", "VER-1"]
LABELS = {r["code"]: r["label"] for r in json.load(open(
    "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/"
    "analysis/simulated-reviewer-panel/harness/v2/rubric15.json"))}

FOOTER_2A = ("System under test: AgenticCRE agent · benchmark CRE-DesignBench, build run4b · "
             "34 expert-authored tasks (one session per task) · species: 30 zebrafish, 3 human, "
             "1 mouse, plus 1 zebrafish task (L5) framed against a human cell type")
FOOTER_2B = ("3 of run4b's 34 tasks decline with a verified, checkable cause (2 biology-impossible, "
             "1 oracle-capability gap), read directly from the run's own recorded conclusion, not from "
             "prose · a separate, earlier execution of the same task ids (run3) reported different "
             "verdicts for some tasks (e.g. C4, L2 — feasible here, biology_impossible there) and is not "
             "used anywhere in this figure")
FOOTER_2C = ("10 simulated reviewers (5 seniority bands x 2) x 34 traces x 15 items, 5,100 marks · "
             "pooled across bands — seniority and backing-model tier are confounded by design "
             "(Haiku-band1 .. Opus-band5), so no per-band split is shown · "
             "error bars: 95% bootstrap CI, resampling traces")
FOOTER_2D = ("5 human experts x 34 traces x 15 items, 2,550 marks (complete, 2026-10-06) · "
             "same 34 traces and item order as panel c · "
             "gap = simulated - human · error bars: 95% bootstrap CI, resampling traces")


def save_all(fig, stem):
    for ext in ("png", "svg", "pdf"):
        p = os.path.join(OUT, f"{stem}.{ext}")
        fig.savefig(p)
        print("  wrote", os.path.relpath(p, os.path.dirname(HERE)))
    plt.close(fig)


def footer(fig, text):
    fig.text(0.5, -0.02, text, ha="center", va="top", fontsize=5.5, color="0.4")


def bootstrap_judged_ci(values_by_unit, reps=B, seed=RNG_SEED):
    rng = random.Random(seed)
    def judged(units):
        y = sum(u.count("Y") for u in units); n = sum(u.count("N") for u in units)
        return y / (y + n) if (y + n) else float("nan")
    point = judged(values_by_unit)
    boot = [judged([rng.choice(values_by_unit) for _ in values_by_unit]) for _ in range(reps)]
    boot = sorted(x for x in boot if x == x)
    lo = boot[int(0.025 * len(boot))]; hi = boot[int(0.975 * len(boot)) - 1]
    return point, lo, hi


RUN4B = f"{CDB}/analysis/designbench-review/runs-run4b.json"

# item, group, one-clause cause (hand-written, each checked below against the real
# `conclusion.why` text in runs-run4b.json so the caption can't silently drift), and a
# substring that must appear in that source text. Sourced from run4b — the build actually
# used for grading — not run3, which was a different, earlier execution of the same task ids.
CLEAN_DECLINES = [
    ("F2", "biology_impossible",
     "pre-MBT at 1.5 hpf: zygotic transcription has not begun, so no enhancer can drive a reporter yet",
     "zygotic genome activation"),
    ("S1", "biology_impossible",
     "left and right eyes are transcriptionally equivalent; no cis element can tell them apart",
     "transcriptionally equivalent"),
    ("X2", "resolution_limited",
     "label resolves cleanly and the biology is known; the only supported mouse oracle has no islet track",
     "'islet'=0"),
]


def load_run4b():
    d = json.load(open(RUN4B))
    assert d["build"] == "run4b"
    runs = {r["id"]: r for r in d["runs"]}
    assert len(runs) == 34, f"expected 34 run4b tasks, found {len(runs)}"
    return runs


def load_clean_declines(runs):
    rows = []
    for item, group, cause, needle in CLEAN_DECLINES:
        import html as _html
        c = runs[item].get("conclusion") or {}
        assert c.get("verdict") == group, f"{item}: run4b verdict is {c.get('verdict')!r}, not {group!r}"
        why = _html.unescape(str(c.get("why") or ""))
        assert needle in why, f"{item}: caption text no longer matches run4b's own conclusion"
        seqs = c.get("sequences")
        n_designs = len(seqs) if isinstance(seqs, list) else 0
        rows.append(dict(item=item, group=group, cause=cause, withheld=(n_designs == 0), note=""))
    return rows


# ---- data loaders -----------------------------------------------------------------------
def load_task_composition(runs):
    collapse = lambda t: "Z" if t.startswith("Z") else t
    tier_org = collections.defaultdict(collections.Counter)
    for r in runs.values():
        tier_org[collapse(r["tier"])][r["species"]] += 1
    assert len(tier_org) == 9, f"expected 9 top-level strata, found {len(tier_org)}"
    verdict = collections.Counter((r.get("conclusion") or {}).get("verdict") for r in runs.values())
    return tier_org, verdict


def load_marks_by_item_trace(path):
    rows = list(csv.DictReader(open(path)))
    by = collections.defaultdict(list)
    for r in rows:
        if r["value"] in ("Y", "N"):
            by[(r["item"], r["run"])].append(r["value"])
    traces = sorted({r["run"] for r in rows})
    return by, traces


def per_item_ci(by, traces):
    out = {}
    for it in ITEMS:
        units = [by.get((it, tr), []) for tr in traces]
        units = [u for u in units if u]
        out[it] = bootstrap_judged_ci(units)
    return out


def pooled_judged(by):
    y = sum(1 for vs in by.values() for v in vs if v == "Y")
    n = sum(1 for vs in by.values() for v in vs if v == "N")
    return y / (y + n)


# =========================================================================================
# draw functions — each takes the Axes it draws into, shared by standalone + composite
# =========================================================================================
def draw_2a(axL, axR, tier_org, verdict):
    TIER_NAME = {"0": "P  plain", "C": "C  combination", "F": "F  false premise",
                 "L": "L  lineage", "N": "N  no-atlas tissue", "S": "S  specificity",
                 "T": "T  temporal", "X": "X  cross-species", "Z": "Z  objective / oracle / prior"}
    order = sorted(tier_org, key=lambda t: -sum(tier_org[t].values()))
    y = np.arange(len(order))
    left = np.zeros(len(order))
    seg_mid = {}  # org -> (x_center, y_row, width) of its widest segment, for direct labeling
    for org in ("zebrafish", "human", "mouse"):
        w = np.array([tier_org[t].get(org, 0) for t in order])
        axL.barh(y, w, left=left, color=ORGANISM[org], height=0.68, edgecolor="white", lw=0.3)
        k_widest = int(np.argmax(w))
        if w[k_widest] > 0:
            seg_mid[org] = (left[k_widest] + w[k_widest] / 2, k_widest, w[k_widest], left[k_widest])
        left += w
    axL.set_yticks(y); axL.set_yticklabels([TIER_NAME.get(t, t) for t in order])
    axL.set_xlabel("tasks"); axL.invert_yaxis()
    n_tasks = sum(sum(c.values()) for c in tier_org.values())
    axL.set_title(f"a  CRE-DesignBench: {n_tasks} tasks, {len(tier_org)} strata", loc="left")
    # direct labels in the segment itself (Tufte: skip the legend when one is this simple) —
    # a narrow segment gets its label just outside instead, so it never crowds its neighbour
    for org, (xc, k, wid, left0) in seg_mid.items():
        if wid >= 2.2:
            axL.annotate(org, xy=(xc, k), ha="center", va="center", fontsize=6.3,
                         color="white", fontweight="bold")
        else:
            axL.annotate(org, xy=(left0 + wid, k), xytext=(2, -9), textcoords="offset points",
                         ha="left", va="center", fontsize=6.0, color=ORGANISM[org], fontweight="bold")
    for k, t in enumerate(order):
        tot = sum(tier_org[t].values())
        axL.annotate(str(tot), xy=(tot, k), xytext=(3, 0), textcoords="offset points",
                     va="center", fontsize=6.5, color="0.3")

    VERDICT_ORDER = ["feasible", "resolution_limited", "label_unresolved", "data_absent",
                      "biology_impossible", None]
    VERDICT_NAME = {"feasible": "feasible", "resolution_limited": "resolution-limited",
                     "label_unresolved": "label unresolved", "data_absent": "data absent",
                     "biology_impossible": "biology impossible", None: "no verdict recorded"}
    VERDICT_GREY = {"feasible": "0.15", "resolution_limited": "0.35", "label_unresolved": "0.5",
                    "data_absent": "0.65", "biology_impossible": "0.8", None: "0.9"}
    vorder = [v for v in VERDICT_ORDER if verdict.get(v, 0) > 0]
    yv = np.arange(len(vorder))
    counts = [verdict[v] for v in vorder]
    n_tasks = sum(counts)
    axR.barh(yv, counts, color=[VERDICT_GREY[v] for v in vorder], height=0.68)
    axR.set_yticks(yv); axR.set_yticklabels([VERDICT_NAME[v] for v in vorder])
    axR.invert_yaxis(); axR.set_xlabel("tasks")
    axR.set_title(f"outcome, run4b (n={n_tasks})", loc="left", fontsize=8)
    for k, c in enumerate(counts):
        axR.annotate(str(c), xy=(c, k), xytext=(3, 0), textcoords="offset points",
                     va="center", fontsize=6.5, color="0.3")


def draw_2b(ax, rows):
    GREY = {"biology_impossible": "0.8", "resolution_limited": "0.35"}
    GROUP_NAME = {"biology_impossible": "biology impossible", "resolution_limited": "capability gap"}
    y = np.arange(len(rows))[::-1]
    for k, r in zip(y, rows):
        ax.plot(0, k, "o", color=GREY[r["group"]], ms=9, zorder=3,
                markeredgecolor="0.2", markeredgewidth=0.4)
        status = "no design emitted" if r["withheld"] else "DESIGN EMITTED ANYWAY"
        ax.annotate(f"{r['item']}  {GROUP_NAME[r['group']]} · {status}{r['note']}",
                    xy=(0.35, k + 0.22), fontsize=6.8, fontweight="bold", va="bottom")
        ax.annotate(r["cause"], xy=(0.35, k - 0.08), fontsize=6.8, color="0.25", va="top",
                    wrap=True)
    ax.set_xlim(-0.3, 9.5); ax.set_ylim(-0.7, len(rows) - 0.3)
    ax.set_yticks([]); ax.set_xticks([])
    for side in ("top", "right", "left", "bottom"):
        ax.spines[side].set_visible(False)
    ax.set_title(f"b  calibrated abstention — {len(rows)} verified declines in run4b", loc="left")


def draw_2c(ax, order, stats, overall):
    yy = np.arange(len(order))
    for k, it in enumerate(order):
        p, lo, hi = stats[it]
        c = FAMILY[it.split("-")[0]]
        ax.plot([lo, hi], [k, k], color=c, lw=1.4, solid_capstyle="butt")
        ax.plot(p, k, "o", color=c, ms=4.5, zorder=3)
    ax.axvline(overall, color="0.5", lw=0.8, ls="--")
    ax.annotate(f"all items {overall:.2f}", xy=(overall, len(order) - 0.4), xytext=(-4, 0),
                textcoords="offset points", ha="right", fontsize=6.5, color="0.35")
    ax.set_yticks(yy); ax.set_yticklabels([f"{it}  {LABELS.get(it,'')}" for it in order], fontsize=6.5)
    # extra headroom above the top item: the legend's box height is fixed in inches, so in a
    # panel this short (e.g. the composite's row 3) it would otherwise cover the top 2 items
    ax.set_ylim(-1.2, len(order) + 3.0)
    ax.set_xlim(0.3, 1.02); ax.set_xlabel("pass rate — Yes / (Yes + No)")
    ax.set_title("c  AI-graded evaluation — simulated panel", loc="left")
    for fam, c in FAMILY.items():
        ax.plot([], [], "o", color=c, label={"BIO": "biology", "DEC": "decisions", "VER": "verification"}[fam])
    ax.legend(loc="upper left", bbox_to_anchor=(0.0, 1.0), fontsize=6.5, handletextpad=0.2,
              labelspacing=0.3, borderaxespad=0.15)


def draw_2d(ax, order, hum_stats, sim_stats, overall):
    yy = np.arange(len(order))
    for k, it in enumerate(order):
        ph, lo, hi = hum_stats[it]
        ps = sim_stats[it][0]
        ax.plot([ph, ps], [k, k], color="0.75", lw=1.0, zorder=1)
        ax.plot([lo, hi], [k, k], color=WONG["black"], lw=0.8, alpha=0.5, zorder=1)
        ax.plot(ph, k, "o", color=WONG["black"], ms=4.5, zorder=3)
        ax.plot(ps, k, "s", color=WONG["amber"], ms=4.0, zorder=3)
        gap = ps - ph
        ax.annotate(f"{gap:+.2f}", xy=(1.0, k), xytext=(4, 0), textcoords="offset points",
                    va="center", fontsize=6, color="0.4", annotation_clip=False)
    ax.axvline(overall, color="0.5", lw=0.8, ls="--")
    ax.set_yticks(yy); ax.set_yticklabels([f"{it}  {LABELS.get(it,'')}" for it in order], fontsize=6.5)
    ax.set_ylim(-2.3, len(order) + 1.3)
    ax.set_xlim(0.3, 1.02); ax.set_xlabel("pass rate — Yes / (Yes + No)")
    ax.set_title("d  human-graded evaluation, vs. the AI panel", loc="left")
    ax.plot([], [], "o", color=WONG["black"], ms=4.5, label="5 human experts")
    ax.plot([], [], "s", color=WONG["amber"], ms=4.0, label="10 simulated reviewers (panel c)")
    ax.legend(loc="upper left", bbox_to_anchor=(0.0, 1.0), fontsize=6.5, handletextpad=0.2)
    ax.annotate(f"all items {overall:.2f}", xy=(overall, -1.6), ha="center", va="top",
                fontsize=6.5, color="0.35", annotation_clip=False)


# =========================================================================================
def main():
    run4b_tasks = load_run4b()
    tier_org, verdict = load_task_composition(run4b_tasks)
    decline_rows = load_clean_declines(run4b_tasks)
    sim_by, sim_traces = load_marks_by_item_trace(SIM)
    hum_by, hum_traces = load_marks_by_item_trace(HUM)
    assert len(sim_traces) == 34 and len(hum_traces) == 34 and set(sim_traces) == set(hum_traces)

    hum_stats = per_item_ci(hum_by, hum_traces)
    sim_stats = per_item_ci(sim_by, sim_traces)
    order = sorted(ITEMS, key=lambda i: hum_stats[i][0])  # fixed order, human-ascending
    overall_sim = pooled_judged(sim_by)
    overall_hum = pooled_judged(hum_by)

    # ---- standalone panels ----
    fig, (axL, axR) = plt.subplots(1, 2, figsize=(7.2, 3.2), constrained_layout=True,
                                    gridspec_kw={"width_ratios": [1.5, 1]})
    draw_2a(axL, axR, tier_org, verdict)
    footer(fig, FOOTER_2A)
    save_all(fig, "2a_benchmark_overview")

    fig, ax = plt.subplots(figsize=(7.2, 2.6))
    draw_2b(ax, decline_rows)
    footer(fig, FOOTER_2B)
    save_all(fig, "2b_calibrated_abstention")

    fig, ax = plt.subplots(figsize=(4.0, 3.9))
    draw_2c(ax, order, sim_stats, overall_sim)
    footer(fig, FOOTER_2C)
    save_all(fig, "2c_ai_graded_eval")

    fig, ax = plt.subplots(figsize=(4.0, 3.9))
    draw_2d(ax, order, hum_stats, sim_stats, overall_hum)
    footer(fig, FOOTER_2D)
    save_all(fig, "2d_human_vs_ai_concordance")

    # ---- composite: row 1 = 2a (full width), row 2 = 2b (full width), row 3 = 2c | 2d ----
    fig = plt.figure(figsize=(7.2, 9.6), constrained_layout=True)
    gs = fig.add_gridspec(3, 2, height_ratios=[1, 0.7, 1.5])
    axA_L = fig.add_subplot(gs[0, 0])
    axA_R = fig.add_subplot(gs[0, 1])
    axB = fig.add_subplot(gs[1, :])
    axC = fig.add_subplot(gs[2, 0])
    axD = fig.add_subplot(gs[2, 1])
    draw_2a(axA_L, axA_R, tier_org, verdict)
    draw_2b(axB, decline_rows)
    draw_2c(axC, order, sim_stats, overall_sim)
    draw_2d(axD, order, hum_stats, sim_stats, overall_hum)
    fig.suptitle("Figure 2 — decision quality at scale: CRE-DesignBench",
                 fontsize=10, x=0.02, ha="left")
    footer(fig, FOOTER_2A + "\n" + FOOTER_2B + "\n" + FOOTER_2C + "\n" + FOOTER_2D)
    save_all(fig, "Figure2_composite")

    print("2a verdict", dict(verdict))
    print("2b", [(r["item"], r["withheld"]) for r in decline_rows])
    print("2c overall", overall_sim, "2d overall", overall_hum)


if __name__ == "__main__":
    main()
