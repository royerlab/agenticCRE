#!/usr/bin/env python3
"""Figures for the human expert panel. One PNG per figure, house style (figure-style skill).

Every figure names the system under test and the panel in a grey footer, so a saved PNG is
sourceable on its own.
"""
import json, os, csv, collections
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "figures")
os.makedirs(OUT, exist_ok=True)
S = json.load(open(os.path.join(ROOT, "outputs", "stats.json")))

mpl.rcParams.update({
    "figure.figsize": (3.5, 3.5), "figure.constrained_layout.use": True,
    "font.family": "sans-serif", "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
    "font.size": 8, "axes.titlesize": 9, "axes.labelsize": 8,
    "xtick.labelsize": 7, "ytick.labelsize": 7,
    "axes.linewidth": 0.6, "lines.linewidth": 1.2,
    "axes.spines.top": False, "axes.spines.right": False,
    "legend.frameon": False, "savefig.dpi": 300, "savefig.bbox": "tight",
})

# ---- one source of truth for every encoding in the set ---------------------------------
WONG = dict(black="#000000", amber="#E69F00", sky="#56B4E9", green="#009E73",
            yellow="#F0E442", blue="#0072B2", vermillion="#D55E00", purple="#CC79A7")
VALUE = {   # answer -> colour, fixed across every figure
    "Y": WONG["green"], "N": WONG["vermillion"], "na_agent": WONG["blue"],
    "na_item": WONG["sky"], "abstain": "0.70"}
VALUE_LABEL = {"Y": "Yes", "N": "No", "na_agent": "n/a agent", "na_item": "n/a item", "abstain": "abstain"}
VALUES = ["Y", "N", "na_agent", "na_item", "abstain"]
PANEL = {   # panel -> style, fixed
    "human": dict(color=WONG["black"], marker="o", label="5 human experts"),
    "sim":   dict(color=WONG["amber"], marker="s", label="10 simulated reviewers"),
}
FAMILY = {"BIO": WONG["blue"], "DEC": WONG["purple"], "VER": WONG["vermillion"]}
FOOTER = ("System under test: AgenticCRE agent · benchmark CRE-DesignBench, build run4b · "
          f"{S['n_runs']} traces × {S['n_items']} items · {S['n_reviewers']} human experts, "
          f"{S['n_marks']:,} marks")
CI_NOTE = "error bars: 95% bootstrap CI, resampling runs"


def footer(fig, extra=""):
    fig.text(0.5, -0.02, FOOTER + (("\n" + extra) if extra else ""),
             ha="center", va="top", fontsize=5.5, color="0.4")


def save(fig, stem):
    for ext in ("png", "svg", "pdf"):
        p = os.path.join(OUT, f"{stem}.{ext}")
        fig.savefig(p)
        print("  wrote", os.path.relpath(p, ROOT))
    plt.close(fig)


P = S["performance"]
R = S["reliability"]
ITEMS = list(P["items"].keys())
LABELS = {}
rub = os.path.join("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE",
                   "analysis/simulated-reviewer-panel/harness/v2/rubric15.json")
if os.path.exists(rub):
    LABELS = {r["code"]: r["label"] for r in json.load(open(rub))}


# ---- 01 the headline: what the agent gets right, item by item --------------------------
def fig01():
    order = sorted(ITEMS, key=lambda i: P["items"][i]["judged"])
    fig, ax = plt.subplots(figsize=(4.6, 3.9))
    y = np.arange(len(order))
    for k, it in enumerate(order):
        v = P["items"][it]
        lo, hi = v["judged_ci"]
        c = FAMILY[it.split("-")[0]]
        ax.plot([lo, hi], [k, k], color=c, lw=1.4, solid_capstyle="butt")
        ax.plot(v["judged"], k, "o", color=c, ms=4.5, zorder=3)
    ax.axvline(P["overall"]["judged"], color="0.5", lw=0.8, ls="--")
    ax.annotate(f"all items {P['overall']['judged']:.2f}", xy=(P["overall"]["judged"], len(order) - 0.4),
                xytext=(-4, 0), textcoords="offset points", ha="right", fontsize=6.5, color="0.35")
    ax.set_yticks(y)
    ax.set_yticklabels([f"{it}  {LABELS.get(it, '')}" for it in order], fontsize=6.5)
    ax.set_xlim(0.3, 1.0)
    ax.set_xlabel("pass rate — Yes / (Yes + No)")
    ax.set_title("Where the agent's reasoning holds up, by rubric item")
    for fam, c in FAMILY.items():
        ax.plot([], [], "o", color=c, label={"BIO": "biology", "DEC": "decisions", "VER": "verification"}[fam])
    ax.legend(loc="upper left", fontsize=6.5, handletextpad=0.2)
    footer(fig, CI_NOTE)
    save(fig, "01_agent_pass_rate_by_item")


# ---- 02 per run ------------------------------------------------------------------------
def fig02():
    runs = P["runs"]
    order = sorted(runs, key=lambda r: runs[r]["judged"])
    VERD = {"feasible": WONG["green"], "resolution_limited": WONG["blue"],
            "biology_impossible": WONG["purple"], "label_unresolved": WONG["amber"], "None": "0.5"}
    fig, ax = plt.subplots(figsize=(7.2, 3.0))
    x = np.arange(len(order))
    for k, r in enumerate(order):
        v = runs[r]; lo, hi = v["judged_ci"]; c = VERD.get(v["verdict"], "0.5")
        ax.plot([k, k], [lo, hi], color=c, lw=1.0)
        ax.plot(k, v["judged"], "o", color=c, ms=4, zorder=3)
    ax.axhline(P["overall"]["judged"], color="0.5", lw=0.8, ls="--")
    ax.set_xticks(x); ax.set_xticklabels(order, rotation=90, fontsize=6.5)
    ax.set_ylim(0.3, 1.02); ax.set_ylabel("pass rate — Yes / (Yes + No)")
    ax.set_xlabel("agent design trace")
    ax.set_title("Pass rate per design trace, coloured by the agent's own verdict")
    seen = sorted({runs[r]["verdict"] for r in order}, key=lambda v: list(VERD).index(v) if v in VERD else 99)
    for v in seen:
        n = sum(1 for r in order if runs[r]["verdict"] == v)
        name = "no verdict recorded" if v in (None, "None") else v.replace("_", " ")
        ax.plot([], [], "o", color=VERD.get(v, "0.5"), label=f"{name} (n={n})")
    ax.plot([], [], ls="--", color="0.5", lw=0.8, label="all traces")
    ax.legend(loc="lower right", fontsize=6.3, ncol=3, columnspacing=0.8, handletextpad=0.2)
    footer(fig, "error bars: 95% bootstrap CI, resampling reviewers within the trace")
    save(fig, "02_agent_pass_rate_by_trace")


# ---- 03 per task tier ------------------------------------------------------------------
def fig03():
    T = P["tiers"]
    NAME = {"0": "P · plain", "C": "C · combination", "F": "F · false premise", "L": "L · lineage",
            "N": "N · no-atlas tissue", "S": "S · specificity", "T": "T · temporal",
            "X": "X · cross-species", "Z-objective": "Z · objective", "Z-oracle": "Z · oracle"}
    order = sorted(T, key=lambda t: T[t]["judged"])
    fig, ax = plt.subplots(figsize=(3.6, 3.2))
    for k, t in enumerate(order):
        v = T[t]; lo, hi = v["judged_ci"]
        if lo == lo:
            ax.plot([lo, hi], [k, k], color=WONG["black"], lw=1.2)
        ax.plot(v["judged"], k, "o", color=WONG["black"], ms=4.5, zorder=3)
        ax.annotate(f"n={v['n_runs']}", xy=(1.0, k), xytext=(2, 0), textcoords="offset points",
                    va="center", fontsize=6, color="0.4", annotation_clip=False)
    ax.set_yticks(range(len(order))); ax.set_yticklabels([NAME.get(t, t) for t in order], fontsize=7)
    ax.set_xlim(0.55, 1.0); ax.set_xlabel("pass rate — Yes / (Yes + No)")
    ax.set_title("Pass rate by benchmark task tier")
    footer(fig, CI_NOTE + "; tiers with one trace carry no interval")
    save(fig, "03_agent_pass_rate_by_tier")


# ---- 04 does the rubric work: alpha and AC1 --------------------------------------------
def fig04():
    I = R["items"]
    order = sorted(ITEMS, key=lambda i: I[i]["ac1"] if I[i]["ac1"] == I[i]["ac1"] else -1)
    fig, ax = plt.subplots(figsize=(4.2, 3.9))
    y = np.arange(len(order))
    for k, it in enumerate(order):
        a = I[it]
        lo, hi = a["alpha_ci"]
        ax.plot([lo, hi], [k - 0.15, k - 0.15], color=WONG["vermillion"], lw=1.0)
        ax.plot(a["alpha"], k - 0.15, "o", color=WONG["vermillion"], ms=3.8)
        lo, hi = a["ac1_ci"]
        ax.plot([lo, hi], [k + 0.15, k + 0.15], color=WONG["blue"], lw=1.0)
        ax.plot(a["ac1"], k + 0.15, "s", color=WONG["blue"], ms=3.8)
    for v, lab in [(0.667, "0.667"), (0.80, "0.80")]:
        ax.axvline(v, color="0.6", lw=0.6, ls=":")
        ax.annotate(lab, xy=(v, len(order) - 0.3), ha="center", fontsize=6, color="0.4")
    ax.axvline(0, color="0.3", lw=0.6)
    ax.set_yticks(y); ax.set_yticklabels(order, fontsize=7)
    ax.set_xlim(-0.25, 1.0); ax.set_xlabel("agreement between the 5 experts")
    ax.set_title("Does the rubric work? Inter-rater agreement per item")
    ax.plot([], [], "o-", color=WONG["vermillion"], label=f"Krippendorff α (pooled {R['pooled_alpha']:.2f})", ms=3.8)
    ax.plot([], [], "s-", color=WONG["blue"], label=f"Gwet AC1 (pooled {R['pooled_ac1']:.2f})", ms=3.8)
    ax.plot([], [], ":", color="0.6", label="0.667 tentative, 0.80 acceptable")
    ax.legend(loc="lower right", fontsize=6.3)
    footer(fig, "abstain treated as missing; α collapses when most marks are Yes, AC1 does not — "
                "report both. 95% bootstrap CI over traces")
    save(fig, "04_rubric_reliability")


# ---- 05 reviewers --------------------------------------------------------------------
def fig05():
    RV = S["reviewers"]
    revs = sorted(RV, key=lambda r: int(r[1:]))
    fig, ax = plt.subplots(figsize=(3.5, 2.6))
    left = np.zeros(len(revs))
    for v in VALUES:
        w = np.array([RV[r]["dist"][v] / RV[r]["n"] for r in revs])
        ax.barh(revs, w, left=left, color=VALUE[v], height=0.7, label=VALUE_LABEL[v], edgecolor="white", lw=0.3)
        left += w
    for k, r in enumerate(revs):
        ax.annotate(f"{RV[r]['judged']:.2f}", xy=(1.0, k), xytext=(3, 0), textcoords="offset points",
                    va="center", fontsize=6.5, annotation_clip=False)
    ax.annotate("pass rate", xy=(1.0, -0.62), xytext=(3, 0), textcoords="offset points",
                fontsize=6, color="0.4", annotation_clip=False)
    ax.set_xlim(0, 1); ax.set_xlabel("share of the reviewer's marks")
    ax.invert_yaxis()
    ax.set_title("How each expert answered")
    ax.legend(bbox_to_anchor=(0.5, -0.24), loc="upper center", ncol=5, fontsize=6, handlelength=1, columnspacing=0.6)
    footer(fig, "reviewers pseudonymised E1–E5")
    save(fig, "05_reviewer_answer_mix")


# ---- 06 human vs simulated -----------------------------------------------------------
def fig06():
    V = S.get("vs_simulated")
    if not V: return
    h, s_, g = V["per_item_pass_human"], V["per_item_pass_sim"], V["gap_sim_minus_human"]
    order = sorted(g, key=lambda i: g[i])          # largest leniency at the top
    fig, ax = plt.subplots(figsize=(4.6, 3.9))
    for k, it in enumerate(order):
        ax.plot([h[it], s_[it]], [k, k], color="0.75", lw=1.0, zorder=1)
        ax.plot(h[it], k, ls="", ms=4.5, zorder=3, **{k2: v for k2, v in PANEL["human"].items() if k2 != "label"})
        ax.plot(s_[it], k, ls="", ms=4.0, zorder=3, **{k2: v for k2, v in PANEL["sim"].items() if k2 != "label"})
        ax.annotate(f"{g[it]:+.2f}", xy=(1.0, k), xytext=(4, 0), textcoords="offset points",
                    va="center", fontsize=6, color="0.4", annotation_clip=False)
    ax.annotate("sim − human", xy=(1.0, len(order) - 0.35), xytext=(4, 0), textcoords="offset points",
                fontsize=5.8, color="0.4", annotation_clip=False)
    ax.set_yticks(range(len(order)))
    ax.set_yticklabels([f"{it}  {LABELS.get(it, '')}" for it in order], fontsize=6.5)
    ax.set_xlim(0.5, 1.0); ax.set_xlabel("pass rate — Yes / (Yes + No)")
    for key in ("human", "sim"):
        ax.plot([], [], ls="", ms=4.5, **PANEL[key])
    ax.legend(loc="upper left", bbox_to_anchor=(0.0, 0.52), fontsize=6.5, handletextpad=0.2)
    big = ", ".join(V["largest_gap_items"])
    ax.set_title(f"Simulated reviewers were more lenient on {V['n_items_sim_more_lenient']} of 15 items")
    footer(fig, f"Pearson r across 15 items = {V['r_item_pass']:.2f}; without {big}, r = "
                f"{V['r_item_pass_without_largest_gaps']:.2f} ({V['n_items_without_largest_gaps']} items). "
                "Simulated: claude-haiku-4-5-20251001, claude-sonnet-5, claude-opus-5; same 34 traces × 15 items")
    save(fig, "06_human_vs_simulated")


# ---- 07 the scoring rule ---------------------------------------------------------------
def fig07():
    runs = P["runs"]; rule = P["scoring_rule"]
    fig, ax = plt.subplots(figsize=(3.5, 3.5))
    ax.plot([0.3, 1.0], [0.3, 1.0], color="0.6", lw=0.7, ls="--")
    xs = [runs[r]["judged"] for r in runs]; ys = [runs[r]["brief"] for r in runs]
    na = [runs[r]["na_agent"] for r in runs]
    sc = ax.scatter(xs, ys, c=na, cmap="viridis", s=18, edgecolor="black", lw=0.3, zorder=3)
    cb = fig.colorbar(sc, ax=ax, shrink=0.75)
    cb.set_label("n/a-agent marks in the trace", fontsize=7); cb.outline.set_visible(False)
    ax.set_xlim(0.3, 1.0); ax.set_ylim(0.3, 1.0)
    ax.set_xlabel("pass rate — what the experts judged\n(Yes / (Yes + No))")
    ax.set_ylabel("pass rate — the brief's rule\n(n/a agent counted as No)")
    ax.set_title(f"The brief's rule tracks n/a-agent marks\n(R² = {rule['r2']:.2f})")
    footer(fig, f"Spearman between the two scores = {rule['spearman_brief_vs_judged']:.2f}")
    save(fig, "07_scoring_rule")


if __name__ == "__main__":
    for f in (fig01, fig02, fig03, fig04, fig05, fig06, fig07):
        f()
