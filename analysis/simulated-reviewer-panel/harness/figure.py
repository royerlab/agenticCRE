#!/usr/bin/env python3
"""Evaluation figures for the simulated reviewer-panel grading of CRE-DesignBench run4."""
import json, os, math, itertools
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

EV = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(EV, "results")
S = json.load(open(os.path.join(OUT, "stats.json")))
SR = json.load(open(os.path.join(OUT, "scoring_rule.json")))

ITEMS = ['BIO-1','BIO-2','BIO-7','BIO-3','BIO-4a','BIO-4b','BIO-5','BIO-6',
         'DEC-1','DEC-3','DEC-4','DEC-5','DEC-6','VER-1']
VALUES = ['Y','N','na_agent','na_item','abstain']
VLAB = {'Y':'Yes','N':'No','na_agent':'n/a agent (counts as No)','na_item':'n/a item (excluded)','abstain':'abstain'}
CV = {'Y':'#009E73','N':'#D55E00','na_agent':'#0072B2','na_item':'#56B4E9','abstain':'#BBBBBB'}
PERSONAS = ['R1','R2','R3','R4','R5','R6','R7','R8','R9','R10']

plt.rcParams.update({
    "font.size": 8, "axes.titlesize": 9, "axes.labelsize": 8,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.titleweight": "bold", "figure.dpi": 150,
    "xtick.labelsize": 7, "ytick.labelsize": 7, "legend.fontsize": 7,
    "axes.grid": False,
})


def f(x, d=np.nan):
    try:
        v = float(x)
        return v if v == v else d
    except (TypeError, ValueError):
        return d


def main():
    fig = plt.figure(figsize=(13.5, 11.0))
    gs = fig.add_gridspec(3, 6, hspace=0.62, wspace=1.5,
                          left=0.065, right=0.985, top=0.925, bottom=0.055)

    # ---------------- A: per-item mark distribution
    axA = fig.add_subplot(gs[0, 0:3])
    y = np.arange(len(ITEMS))[::-1]
    left = np.zeros(len(ITEMS))
    for v in VALUES:
        w = np.array([S["items"][i]["dist_pct"][v] for i in ITEMS])
        axA.barh(y, w, left=left, color=CV[v], height=0.72, edgecolor="white", linewidth=0.5)
        left += w
    axA.set_yticks(y); axA.set_yticklabels(ITEMS)
    axA.set_xlim(0, 100); axA.set_xlabel("% of the 340 marks on this item")
    axA.set_title("A · What the panel actually answered, per item")
    axA.legend(handles=[Patch(facecolor=CV[v], label=VLAB[v]) for v in VALUES],
               loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=3, frameon=False)

    # ---------------- B: per-item reliability
    axB = fig.add_subplot(gs[0, 3:6])
    al = np.array([f(S["items"][i]["alpha_abstain_missing"]) for i in ITEMS])
    aln = np.array([f(S["items"].get(i + "__nocontam", {}).get("alpha_abstain_missing")) for i in ITEMS])
    cols = ["#0072B2" if a >= 0.667 else "#E69F00" if a >= 0.4 else "#D55E00" for a in np.nan_to_num(al, nan=-9)]
    axB.barh(y, np.nan_to_num(al, nan=0), color=cols, height=0.6)
    ok = ~np.isnan(aln)
    axB.scatter(aln[ok], y[ok], s=14, facecolor="white", edgecolor="black",
                linewidth=0.8, zorder=5, label="worked-example pairs excluded")
    for lv, lab in [(0.667, "0.667 tentative"), (0.8, "0.80 acceptable")]:
        axB.axvline(lv, color="#444444", lw=0.8, ls="--")
        axB.text(lv, len(ITEMS) - 0.2, lab, fontsize=6, rotation=90, va="top", ha="right", color="#444444")
    axB.axvline(0, color="black", lw=0.8)
    nanmask = np.isnan(al)
    for yy in y[nanmask]:
        axB.text(0.03, yy, "$\\alpha$ undefined — no reviewer ever disagreed",
                 fontsize=6.5, va="center", ha="left", color="#B84A00", style="italic")
    axB.set_yticks(y); axB.set_yticklabels(ITEMS)
    lo = min(-0.15, np.nanmin(al) - 0.1) if not np.all(nanmask) else -0.15
    axB.set_xlim(lo, 1.0)
    axB.set_xlabel("Krippendorff's $\\alpha$ (nominal, 10 reviewers, abstain = missing)")
    axB.set_title("B · Do reviewers agree? Reliability per item")
    axB.legend(loc="lower right", frameon=False)

    # ---------------- C: abstention by seniority band
    axC = fig.add_subplot(gs[1, 0:3])
    bands = sorted(S["bands"], key=lambda b: int(b))
    M = np.zeros((len(bands), len(ITEMS)))
    for bi, b in enumerate(bands):
        ps = S["bands"][b]["personas"]
        for ii, it in enumerate(ITEMS):
            M[bi, ii] = 100 * np.mean([S["reviewers"][p]["per_item_abstain"][it] for p in ps])
    im = axC.imshow(M, aspect="auto", cmap="magma_r", vmin=0, vmax=max(1, M.max()))
    axC.set_xticks(range(len(ITEMS))); axC.set_xticklabels(ITEMS, rotation=45, ha="right")
    axC.set_yticks(range(len(bands)))
    axC.set_yticklabels([f"band {b}  {S['bands'][b]['personas'][0]}–{S['bands'][b]['personas'][-1]}" for b in bands],
                        fontsize=6.5)
    for bi in range(len(bands)):
        for ii in range(len(ITEMS)):
            if M[bi, ii] > 0.5:
                axC.text(ii, bi, f"{M[bi,ii]:.0f}", ha="center", va="center", fontsize=6,
                         color="white" if M[bi, ii] > M.max() * 0.55 else "black")
    axC.set_title("C · Where expertise runs out: abstention rate (%) by seniority band")
    axC.set_ylabel("junior $\\rightarrow$ senior")
    fig.colorbar(im, ax=axC, pad=0.012, fraction=0.03).set_label("% abstained", fontsize=7)

    # ---------------- D: the scoring rule inverts the ranking
    axD = fig.add_subplot(gs[1, 3:6])
    runs = sorted(SR, key=lambda r: SR[r]["judgement_score"])
    jsr = np.array([SR[r]["judgement_score"] for r in runs])
    bsr = np.array([SR[r]["brief_score"] for r in runs])
    nA  = np.array([SR[r]["na_agent_rate"] for r in runs])
    x = np.arange(len(runs))
    axD.vlines(x, np.minimum(jsr, bsr), np.maximum(jsr, bsr), color="#CCCCCC", lw=1.0, zorder=1)
    axD.scatter(x, jsr, s=30, marker="o", facecolor="#009E73", edgecolor="black",
                linewidth=0.4, zorder=3, label="judgement only (Y vs N)")
    axD.scatter(x, bsr, s=30, marker="v", facecolor="#D55E00", edgecolor="black",
                linewidth=0.4, zorder=3, label="the brief's rule (n/a agent = No)")
    worst = [r for r in runs if SR[r]["na_agent_rate"] > 0.15]
    for r in worst:
        i = runs.index(r)
        axD.annotate("", xy=(i, bsr[i]), xytext=(i, jsr[i]),
                     arrowprops=dict(arrowstyle="-|>", color="#D55E00", lw=1.0, alpha=0.75), zorder=2)
    axD.set_xticks(x); axD.set_xticklabels(runs, rotation=90, fontsize=6)
    axD.set_ylim(0.55, 1.04); axD.set_ylabel("fraction of marks passed")
    axD.set_xlabel("run, ordered by what reviewers actually judged")
    axD.set_title("D · The scoring rule inverts the ranking")
    axD.legend(loc="lower left", frameon=False)
    axD.text(0.99, 0.03,
             "r(the two scores) = +0.09\n"
             "r(brief score, n/a agent rate) = $-$0.96, $R^2$ = 0.93\n"
             "L1 and X3 drew zero No marks from any reviewer",
             transform=axD.transAxes, ha="right", va="bottom", fontsize=6.5,
             bbox=dict(boxstyle="round,pad=0.3", fc="#FFF6EC", ec="#D55E00", lw=0.6))

    # ---------------- E: strictness by band
    axE = fig.add_subplot(gs[2, 0:2])
    bx = [int(b) for b in bands]
    pr = [f(S["bands"][b]["pass_rate"]) for b in bands]
    ab = [f(S["bands"][b]["abstain_rate"]) for b in bands]
    na = [f(S["bands"][b]["na_agent_rate"]) for b in bands]
    nr = [f(S["bands"][b]["N_rate"]) for b in bands]
    axE.plot(bx, pr, "-o", color="#009E73", label="pass rate", lw=1.6, ms=5)
    axE.plot(bx, nr, "-s", color="#D55E00", label="marked No", lw=1.4, ms=4)
    axE.plot(bx, na, "-^", color="#0072B2", label="n/a agent", lw=1.4, ms=4)
    axE.plot(bx, ab, "-v", color="#888888", label="abstained", lw=1.4, ms=4)
    axE.set_xticks(bx); axE.set_xlabel("seniority band (1 = rotation student, 5 = group leader)")
    axE.set_ylabel("fraction of marks"); axE.set_ylim(bottom=0)
    axE.set_title("E · Does seniority change the verdict?")
    axE.legend(frameon=False, loc="best")

    # ---------------- F: reliability floor/ceiling
    axF = fig.add_subplot(gs[2, 2:4])
    pw = [f(v["pct"]) for v in S["pairwise"].values()]
    rt = list(S["retest"]["per_persona"].values())
    parts = [np.array([p for p in pw if p == p]), np.array([f(r) for r in rt if f(r) == f(r)])]
    bp = axF.boxplot(parts, widths=0.5, patch_artist=True, showfliers=False,
                     medianprops=dict(color="black", lw=1.3))
    for patch, col in zip(bp["boxes"], ["#E69F00", "#0072B2"]):
        patch.set_facecolor(col); patch.set_alpha(0.55); patch.set_edgecolor("black")
    for k, arr in enumerate(parts):
        axF.scatter(np.full(len(arr), k + 1) + np.linspace(-0.13, 0.13, len(arr)), arr,
                    s=12, color="black", alpha=0.55, zorder=4)
    axF.set_xticks([1, 2])
    axF.set_xticklabels([f"between reviewers\n({len(parts[0])} pairs)",
                         f"same reviewer, twice\n({len(parts[1])} reviewers)"])
    axF.set_ylabel("exact agreement (abstains dropped)")
    axF.set_ylim(0, 1.02)
    axF.set_title("F · The instrument's ceiling")
    if len(parts[1]):
        axF.axhline(float(np.median(parts[1])), color="#0072B2", lw=0.9, ls=":")

    # ---------------- G: discrimination
    axG = fig.add_subplot(gs[2, 4:6])
    sd = np.array([f(S["items"][i]["run_passrate_sd"]) for i in ITEMS])
    pr_i = np.array([f(S["items"][i]["pass_rate"]) for i in ITEMS])
    al2 = np.nan_to_num(al, nan=0.0)
    sc = axG.scatter(pr_i, sd, c=al2, cmap="viridis", s=48, edgecolor="black", linewidth=0.5,
                     vmin=min(0, np.nanmin(al)), vmax=1)
    order = np.argsort(sd)
    for k, i in enumerate(order):
        if sd[i] < 0.06:                       # the dead cluster: fan the labels out
            dy = (k % 6) * 11 - 4
            axG.annotate(ITEMS[i], (pr_i[i], sd[i]), fontsize=6, ha="right", va="center",
                         xytext=(-30, dy), textcoords="offset points",
                         arrowprops=dict(arrowstyle="-", lw=0.4, color="#999999",
                                         shrinkA=1, shrinkB=2))
        else:
            axG.annotate(ITEMS[i], (pr_i[i], sd[i]), fontsize=6,
                         xytext=(4, 4), textcoords="offset points")
    axG.axhspan(-0.02, 0.10, color="#D55E00", alpha=0.06, zorder=0)
    axG.axhline(0.10, color="#D55E00", lw=0.9, ls="--")
    axG.text(0.02, 0.112, "below the line: the item barely separates one run from another",
             fontsize=6, color="#D55E00")
    axG.set_xlabel("item pass rate (pooled over runs and reviewers)")
    axG.set_ylabel("SD of pass rate across the 34 runs")
    axG.set_title("G · Which items carry information?")
    axG.set_xlim(-0.12, 1.10); axG.set_ylim(-0.03, 0.50)
    fig.colorbar(sc, ax=axG, pad=0.012, fraction=0.04).set_label("$\\alpha$", fontsize=7)

    n_sheets = S["n_sheets"]; n_marks = S["n_marks"]
    fig.suptitle(
        "CRE-DesignBench run4 — ten simulated zebrafish-biologist reviewers, graded independently\n"
        f"{n_sheets} score sheets · {n_marks} marks · 34 traces × 14 items × 10 reviewers · "
        f"pooled $\\alpha$ = {f(S['overall']['alpha_pooled']):.2f} · "
        f"only {sum(v['N_count'] for v in SR.values())} marks ({100*sum(v['N_count'] for v in SR.values())/n_marks:.1f}%) are No",
        fontsize=11, fontweight="bold", y=0.985)

    for ext in ("png", "pdf"):
        p = os.path.join(OUT, f"designbench_reviewer_panel.{ext}")
        fig.savefig(p, bbox_inches="tight", dpi=200 if ext == "png" else None)
        print("wrote", p)
    plt.close(fig)

    # ---------------- supplementary: pairwise matrix + seniority gap
    f2, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.6))
    Mp = np.full((10, 10), np.nan)
    for k, v in S["pairwise"].items():
        a, b = k.split("|")
        i, j = PERSONAS.index(a), PERSONAS.index(b)
        Mp[i, j] = Mp[j, i] = f(v["pct"])
    np.fill_diagonal(Mp, np.nan)
    im = a1.imshow(Mp, cmap="RdYlBu", vmin=np.nanmin(Mp), vmax=np.nanmax(Mp))
    a1.set_xticks(range(10)); a1.set_xticklabels(PERSONAS, rotation=90)
    a1.set_yticks(range(10)); a1.set_yticklabels(PERSONAS)
    for i in range(10):
        for j in range(10):
            if i != j:
                a1.text(j, i, f"{Mp[i,j]:.2f}"[1:], ha="center", va="center", fontsize=5.5)
    a1.set_title("Pairwise exact agreement between reviewers")
    f2.colorbar(im, ax=a1, fraction=0.046, pad=0.02)

    gaps = sorted({v["band_gap"] for v in S["pairwise"].values()})
    data = [[f(v["pct"]) for v in S["pairwise"].values() if v["band_gap"] == g] for g in gaps]
    bp = a2.boxplot(data, positions=gaps, widths=0.55, patch_artist=True, showfliers=False,
                    medianprops=dict(color="black", lw=1.2))
    for patch in bp["boxes"]:
        patch.set_facecolor("#56B4E9"); patch.set_alpha(0.6); patch.set_edgecolor("black")
    for g, arr in zip(gaps, data):
        a2.scatter(np.full(len(arr), g) + np.linspace(-0.16, 0.16, max(len(arr), 1)), arr,
                   s=14, color="black", alpha=0.6, zorder=4)
    a2.set_xlabel("difference in seniority band between the two reviewers")
    a2.set_ylabel("exact agreement")
    a2.set_title("Does a seniority gap reduce agreement?")
    f2.tight_layout()
    for ext in ("png", "pdf"):
        p = os.path.join(OUT, f"designbench_reviewer_panel_supp.{ext}")
        f2.savefig(p, bbox_inches="tight", dpi=200 if ext == "png" else None)
        print("wrote", p)


if __name__ == "__main__":
    main()
