#!/usr/bin/env python3
"""FigS_simulated_eval: five human experts against ten simulated reviewers.

Rebuilds the figure, the caption, NUMBERS.csv and the source-data table from ./data only.
No network, no GPU, no other worktree. Run:

    LD_LIBRARY_PATH=/home/yang-joon.kim/.conda/envs/gReLu/lib \
        /home/yang-joon.kim/.conda/envs/gReLu/bin/python build.py [--check-only]

The script stops, before it draws anything, if any assertion in `run_checks` fails. The
assertions state their expected values as literals; they do not read them from the
constants they test. Pseudonyms E1 to E5 only. No reviewer name enters any file.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import csv
import json
import math
import re
from pathlib import Path

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager as fm  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch, Rectangle  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "style"))
import panelstats as ps  # noqa: E402
from figure_helpers import apply_style, verify_figure, verify_pdf, has_failures  # noqa: E402

DATA = HERE / "data"
DRAFTS = HERE / "drafts"
FONT = "/home/yang-joon.kim/.local/share/fonts/figure-fonts/AvenirLight.ttf"

# ----------------------------------------------------------------------------- constants
ITEMS = list(ps.ITEMS)
#: The three items with the largest simulated-minus-human gap under the judged rule. The
#: list is typed here so the figure has a name for each row to band. `run_checks` derives the
#: same three from the data and fails if the two sets differ by one name.
DIVERGENT = ["BIO-5", "BIO-6", "DEC-1"]
#: Okabe-Ito. Same encoding as the human panel's own figures (figures.py, PANEL dict):
#: human = black circle, simulated = amber square, in every panel of this figure.
HUMAN = dict(color="#000000", marker="o", ms=2.7)
SIM = dict(color="#E69F00", marker="s", ms=2.5)
GREY = dict(rule="#B4B4B4", text="#6E6E6E", faint="#E6E6E6", guide="#EDEDED")
INK = "#1F2328"


# ----------------------------------------------------------------------------- literals
# Expected values, typed by hand from the human panel's report and from the manuscript.
# Each sits here so that a change to the data, the harness or this script breaks a check.
EXPECT = dict(
    n_traces=34, n_items=15, n_human=5, n_sim=10, human_marks=2550, sim_marks=5100,
    # human_stats.json, 2026-10-06, 2550 of 2550 cells
    human_judged=0.854, human_judged_ci=(0.827, 0.879),
    human_brief=0.746, human_brief_ci=(0.705, 0.785),
    human_alpha=0.303, human_alpha_ci=(0.259, 0.342), human_ac1=0.575,
    sim_judged=0.935, sim_brief=0.850, sim_alpha=0.635, sim_ac1=0.812,
    r_all=0.012, r_rest=0.477, r_rest_p=0.117, r_rest_ci=(-0.13, 0.83),
    mean_gap_points=9.4, n_more_lenient=11,
    gap_judged_points={"BIO-5": 37, "BIO-6": 34, "DEC-1": 36},
    gap_brief_points={"BIO-5": 9, "BIO-6": 27, "DEC-1": 18, "BIO-4": 43},
    rest_gap_range_points=(-14.7, 11.4),
    human_item_judged={"BIO-1": 0.887, "BIO-2": 0.905, "BIO-3": 0.958, "BIO-4": 0.878, "BIO-5": 0.558,
                       "BIO-6": 0.609, "BIO-7": 0.941, "DEC-1": 0.639, "DEC-2": 0.916, "DEC-3": 0.917,
                       "DEC-4": 0.897, "DEC-5": 0.871, "DEC-6": 0.833, "DEC-7": 0.945, "VER-1": 0.800},
    human_item_alpha={"DEC-1": 0.081, "BIO-6": 0.088, "BIO-5": 0.274, "BIO-4": 0.148, "DEC-3": 0.016,
                      "VER-1": -0.077, "BIO-3": -0.041, "DEC-7": 0.317},
    human_item_ac1={"DEC-1": 0.105, "BIO-6": 0.113, "BIO-5": 0.312, "BIO-4": 0.232, "DEC-3": 0.457,
                    "VER-1": 0.571, "BIO-3": 0.878, "DEC-7": 0.885},
    # the first parse (2026-10-05), recorded in the project memory: 2528 of 2550 cells
    first_pass=dict(r_all=0.018, r_rest=0.481, judged=0.853, brief=0.744, ac1=0.572,
                    gap_judged_points_max=38),
    # run-level r(brief, na_agent count) in human_stats.json
    r_brief_vs_naA=-0.857, r2_brief_vs_naA=0.735,
)


# ----------------------------------------------------------------------------- checks
def close(a, b, tol, what):
    if not (abs(a - b) <= tol):
        raise AssertionError(f"{what}: computed {a!r}, expected {b!r} (tolerance {tol})")


def assert_same_set(found, expected, what):
    if set(found) != set(expected) or len(found) != len(expected):
        raise AssertionError(f"{what}: {sorted(found)} != {sorted(expected)}")


def run_checks(H, S, C, H1, C1, hr, hu, HM, sr, su, SM, meta, contam):
    """Return a dict of what each check measured. Any failure raises."""
    log = {}
    hs = json.load(open(DATA / "human_stats.json"))
    ss = json.load(open(DATA / "sim_stats.json"))

    # ---- A1 universe: the constants against the data -----------------------------
    assert_same_set(ITEMS, {k[2] for k in HM}, "ITEMS vs human marks")
    assert_same_set(ITEMS, {k[2] for k in SM}, "ITEMS vs simulated marks")
    assert hu == su and len(hu) == EXPECT["n_traces"], "trace sets differ between panels"
    assert len(hr) == EXPECT["n_human"] and len(sr) == EXPECT["n_sim"], "rater counts"
    assert len(HM) == EXPECT["human_marks"] and len(SM) == EXPECT["sim_marks"], "mark counts"
    assert set(hr) == {"E1", "E2", "E3", "E4", "E5"}, "human raters must be the pseudonyms E1 to E5"
    bands = sorted({meta[r][0] for r in sr})
    models = {r: meta[r][1] for r in sr}
    assert bands == [1, 2, 3, 4, 5], f"bands {bands}"
    assert models == {"R1": "haiku", "R2": "haiku", "R3": "sonnet", "R4": "sonnet", "R5": "sonnet",
                      "R6": "sonnet", "R7": "opus", "R8": "opus", "R9": "opus", "R10": "opus"}, models
    # band and tier move together: this is the confound the caption names
    tier_of_band = {}
    for r in sr:
        tier_of_band.setdefault(meta[r][0], set()).add(meta[r][1])
    log["tiers_by_band"] = {b: sorted(t) for b, t in tier_of_band.items()}
    assert len(contam) == 12 and sum(1 for k, v in SM.items() if (k[1], k[2]) in contam) == 120

    # ---- A2 tallies against the frozen stats files ---------------------------------
    for it in ITEMS:
        d = hs["reliability"]["items"][it]["dist"]
        assert H["items"][it]["tally"] == d, f"human tally {it}"
        d = ss["itemstats"][it]["dist"]
        assert S["items"][it]["tally"] == d, f"simulated tally {it}"

    # ---- A3 human per-item numbers: exact against stats.json -----------------------
    for it in ITEMS:
        p = hs["performance"]["items"][it]
        close(H["items"][it]["judged"], p["judged"], 1e-9, f"human judged {it}")
        close(H["items"][it]["brief"], p["brief"], 1e-9, f"human brief {it}")
        r = hs["reliability"]["items"][it]
        close(H["items"][it]["rel"]["alpha"], r["alpha"], 1e-9, f"human alpha {it}")
        close(H["items"][it]["rel"]["ac1"], r["ac1"], 1e-9, f"human AC1 {it}")
        # the bootstrap streams differ, so the intervals match only to sampling noise
        for a, b in zip(H["items"][it]["ci"]["judged"], p["judged_ci"]):
            close(a, b, 0.03, f"human judged CI {it}")
        for a, b in zip(H["items"][it]["rel"]["alpha_ci"], r["alpha_ci"]):
            close(a, b, 0.03, f"human alpha CI {it}")
        for a, b in zip(H["items"][it]["rel"]["ac1_ci"], r["ac1_ci"]):
            close(a, b, 0.03, f"human AC1 CI {it}")
    for it, v in EXPECT["human_item_judged"].items():
        close(H["items"][it]["judged"], v, 0.0006, f"literal human judged {it}")
    for it, v in EXPECT["human_item_alpha"].items():
        close(H["items"][it]["rel"]["alpha"], v, 0.0006, f"literal human alpha {it}")
    for it, v in EXPECT["human_item_ac1"].items():
        close(H["items"][it]["rel"]["ac1"], v, 0.0006, f"literal human AC1 {it}")

    # ---- A4 pooled human ---------------------------------------------------------
    P = H["pooled"]
    close(P["judged"], hs["performance"]["overall"]["judged"], 1e-9, "pooled human judged")
    close(P["brief"], hs["performance"]["overall"]["brief"], 1e-9, "pooled human brief")
    close(P["alpha"], hs["reliability"]["pooled_alpha"], 1e-9, "pooled human alpha")
    close(P["ac1"], hs["reliability"]["pooled_ac1"], 1e-9, "pooled human AC1")
    close(P["judged"], EXPECT["human_judged"], 0.0006, "literal pooled human judged")
    close(P["brief"], EXPECT["human_brief"], 0.0006, "literal pooled human brief")
    close(P["alpha"], EXPECT["human_alpha"], 0.0006, "literal pooled human alpha")
    close(P["ac1"], EXPECT["human_ac1"], 0.0006, "literal pooled human AC1")
    for key, ref in (("judged_ci", hs["performance"]["overall"]["judged_ci"]),
                     ("brief_ci", hs["performance"]["overall"]["brief_ci"]),
                     ("alpha_ci", hs["reliability"]["pooled_alpha_ci"])):
        for a, b in zip(P[key], ref):
            close(a, b, 0.006, f"pooled human {key}")

    # ---- A5 simulated numbers ------------------------------------------------------
    vs = hs["vs_simulated"]
    for it in ITEMS:
        close(S["items"][it]["brief"], ss["itemstats"][it]["pass_rate"], 1e-9, f"sim brief {it}")
        close(S["items"][it]["judged"], vs["per_item_pass_sim"][it], 1e-9, f"sim judged {it}")
        close(S["items"][it]["rel"]["alpha"], ss["itemstats"][it]["alpha"], 1e-9, f"sim alpha {it}") \
            if S["items"][it]["rel"]["alpha"] == S["items"][it]["rel"]["alpha"] else None
    close(S["pooled"]["alpha"], ss["overall"]["alpha"], 1e-9, "pooled sim alpha")
    close(S["pooled"]["judged"], EXPECT["sim_judged"], 0.0006, "literal pooled sim judged")
    close(S["pooled"]["brief"], EXPECT["sim_brief"], 0.0006, "literal pooled sim brief")
    close(S["pooled"]["alpha"], EXPECT["sim_alpha"], 0.0006, "literal pooled sim alpha")
    close(S["pooled"]["ac1"], EXPECT["sim_ac1"], 0.0006, "literal pooled sim AC1")
    # simulated BIO-1: every mark is Yes, so alpha and AC1 are undefined, not zero
    assert S["items"]["BIO-1"]["tally"] == {"Y": 325, "N": 0, "na_item": 0, "na_agent": 0, "abstain": 15}
    assert S["items"]["BIO-1"]["rel"]["alpha"] != S["items"]["BIO-1"]["rel"]["alpha"]
    assert S["items"]["BIO-1"]["rel"]["ac1"] != S["items"]["BIO-1"]["rel"]["ac1"]

    # ---- A6 the comparison: literals --------------------------------------------
    assert_same_set(C["top3"], DIVERGENT, "DIVERGENT vs the three largest judged gaps")
    assert_same_set(C["top3"], vs["largest_gap_items"], "top3 vs human stats.json")
    close(C["r_all"], vs["r_item_pass"], 1e-9, "r over 15 items vs stats.json")
    close(C["r_rest"], vs["r_item_pass_without_largest_gaps"], 1e-9, "r over 12 items vs stats.json")
    close(C["r_all"], EXPECT["r_all"], 0.0006, "literal r over 15 items")
    close(C["r_rest"], EXPECT["r_rest"], 0.0006, "literal r over 12 items")
    close(C["r_rest_p"], EXPECT["r_rest_p"], 0.0006, "literal p")
    close(C["r_rest_ci"][0], EXPECT["r_rest_ci"][0], 0.006, "literal CI low")
    close(C["r_rest_ci"][1], EXPECT["r_rest_ci"][1], 0.006, "literal CI high")
    close(100 * C["mean_gap"], EXPECT["mean_gap_points"], 0.06, "literal mean gap")
    assert C["n_sim_more_lenient"] == EXPECT["n_more_lenient"]
    for it, v in EXPECT["gap_judged_points"].items():
        close(100 * C["gap_judged"][it], v, 0.5, f"literal judged gap {it}")
    for it, v in EXPECT["gap_brief_points"].items():
        close(100 * C["gap_brief"][it], v, 0.5, f"literal brief gap {it}")
    close(100 * C["rest_gap_range"][0], EXPECT["rest_gap_range_points"][0], 0.06, "gap range low")
    close(100 * C["rest_gap_range"][1], EXPECT["rest_gap_range_points"][1], 0.06, "gap range high")
    # the sign pattern in the human report: four items run the other way
    assert_same_set([i for i in ITEMS if C["gap_judged"][i] < 0], ["BIO-7", "DEC-4", "DEC-5", "VER-1"], "negative gaps")

    # ---- A7 the Pearson resolution: rebuild the first parse -----------------------
    f = EXPECT["first_pass"]
    close(C1["r_all"], f["r_all"], 0.0006, "first-pass r over 15 items")
    close(C1["r_rest"], f["r_rest"], 0.0006, "first-pass r over 12 items")
    close(H1["pooled"]["judged"], f["judged"], 0.0006, "first-pass judged")
    close(H1["pooled"]["brief"], f["brief"], 0.0006, "first-pass brief")
    close(H1["pooled"]["ac1"], f["ac1"], 0.0006, "first-pass AC1")
    close(100 * max(C1["gap_judged"][i] for i in DIVERGENT), f["gap_judged_points_max"], 0.5, "first-pass max gap")
    log["pearson"] = dict(current=[C["r_all"], C["r_rest"]], first_pass=[C1["r_all"], C1["r_rest"]])

    # ---- A8 alpha and AC1: vectorised code against the copied reference ------------
    for name, raters, runs, M, res in (("human", hr, hu, HM, H), ("simulated", sr, su, SM, S)):
        for it in ITEMS:
            u = ps.units_for(M, raters, runs, it)
            ra, rg = ps.kripp_ref(u), ps.gwet_ac1_ref(u)
            va, vg = res["items"][it]["rel"]["alpha"], res["items"][it]["rel"]["ac1"]
            if ra != ra:
                assert va != va, f"{name} {it} alpha should be undefined"
            else:
                close(va, ra, 1e-9, f"{name} alpha {it} vs reference")
            if rg != rg:
                assert vg != vg
            else:
                close(vg, rg, 1e-9, f"{name} AC1 {it} vs reference")

    # ---- A9 run-level r(brief, na_agent count), as the human harness computes it ---
    brief, naa = [], []
    for ru in hu:
        c = ps.counts(HM, hr, hu, "BIO-1", runs_subset=[ru])  # shape probe only
        Y = N = A = 0
        for it in ITEMS:
            cc = ps.counts(HM, hr, hu, it, runs_subset=[ru]).sum(axis=0)
            Y += cc[0]; N += cc[1]; A += cc[3]
        brief.append(Y / (Y + N + A)); naa.append(A)
    r = ps.pearson(brief, naa)
    close(r, hs["performance"]["scoring_rule"]["r_brief_vs_na_agent"], 1e-9, "r(brief, na_agent) vs stats.json")
    close(r, EXPECT["r_brief_vs_naA"], 0.0006, "literal r(brief, na_agent)")
    close(r * r, EXPECT["r2_brief_vs_naA"], 0.0006, "literal R2")
    log["r_brief_vs_naA"] = [r, r * r]

    # ---- A10 mutation tests: every one-name edit of a constant must fail a check ---
    def universe_check(items):
        assert_same_set(items, {k[2] for k in HM}, "ITEMS vs human marks")

    def divergent_check(items):
        assert_same_set(items, C["top3"], "DIVERGENT vs data")

    n_mut = 0
    for it in ITEMS:
        try:
            universe_check([i for i in ITEMS if i != it])
        except AssertionError:
            n_mut += 1
        else:
            raise AssertionError(f"removing {it} from ITEMS was not caught")
    try:
        universe_check(ITEMS + ["BIO-8"])
    except AssertionError:
        n_mut += 1
    else:
        raise AssertionError("adding a name to ITEMS was not caught")
    for it in DIVERGENT:
        try:
            divergent_check([i for i in DIVERGENT if i != it])
        except AssertionError:
            n_mut += 1
        else:
            raise AssertionError(f"removing {it} from DIVERGENT was not caught")
    for it in ITEMS:
        if it in DIVERGENT:
            continue
        try:
            divergent_check(DIVERGENT + [it])
        except AssertionError:
            n_mut += 1
        else:
            raise AssertionError(f"adding {it} to DIVERGENT was not caught")
    assert n_mut == 15 + 1 + 3 + 12, n_mut
    log["mutations_caught"] = n_mut
    return log


# ----------------------------------------------------------------------------- drawing
W_MM, MM = 183.0, 1 / 25.4


def setup_fonts():
    fm.fontManager.addfont(FONT)
    apply_style()
    plt.rcParams.update({
        "figure.autolayout": False, "savefig.bbox": "standard", "pdf.fonttype": 42, "ps.fonttype": 42,
        "font.family": "sans-serif", "font.sans-serif": ["Avenir Light", "Avenir", "Arial", "DejaVu Sans"],
        "axes.titlesize": 8, "font.size": 6, "axes.labelsize": 6, "xtick.labelsize": 6, "legend.fontsize": 6,
    })
    got = Path(fm.findfont("Avenir Light", fallback_to_default=False))
    if got.name != "AvenirLight.ttf":
        raise RuntimeError(f"Avenir Light resolved to {got}")
    return got


def draw(H, S, C, rubric):
    setup_fonts()
    short = {r["code"]: r["short"] for r in rubric}
    n_rows = len(ITEMS)
    pitch = 5.9
    top_title = 7.5
    label_w = 40.0
    x0 = 39.0
    col_w = 18.0
    gaps = [8.0, 8.5, 4.5, 6.5, 4.5]
    xs = [x0]
    for g in gaps:
        xs.append(xs[-1] + col_w + g)
    y_pool = n_rows + 0.45
    plot_h = (y_pool + 1.0) * pitch
    below = 11.0
    legend_h = 6.0
    H_MM = 1.5 + top_title + plot_h + below + legend_h + 1.0
    assert xs[-1] + col_w <= W_MM - 1.0, f"columns reach {xs[-1] + col_w:.1f} mm"
    fig = plt.figure(figsize=(W_MM * MM, H_MM * MM), dpi=150)
    fig.patch.set_facecolor("white")

    def rect(x, y_top, w, h):
        return [x / W_MM, 1 - (y_top + h) / H_MM, w / W_MM, h / H_MM]

    y_plot_top = 1.5 + top_title
    ypos = {it: i for i, it in enumerate(ITEMS)}
    ylim = (y_pool + 0.5, -0.5)  # inverted: first item at the top

    # one full-width band behind each divergent row
    for it in DIVERGENT:
        yy = ypos[it]
        top = y_plot_top + (yy - ylim[1]) / (ylim[0] - ylim[1]) * plot_h  # y of row centre in mm
        fig.add_artist(Rectangle((1.0 / W_MM, 1 - (top + pitch / 2) / H_MM),
                                 (W_MM - 2.0) / W_MM, pitch / H_MM, transform=fig.transFigure,
                                 facecolor=GREY["faint"], edgecolor="none", zorder=0))
    # hairline above the pooled row
    sep_y = y_plot_top + ((n_rows - 1 + y_pool) / 2 - ylim[1]) / (ylim[0] - ylim[1]) * plot_h
    fig.add_artist(Line2D([1.0 / W_MM, (W_MM - 1.0) / W_MM], [1 - sep_y / H_MM] * 2, color=GREY["rule"],
                          lw=0.4, transform=fig.transFigure, zorder=1))

    # (title, x-label, getter for (h_value, h_ci, s_value, s_ci), xlim, ticks, letter?)
    def jud(d):
        return d["judged"], d["ci"]["judged"]

    def bri(d):
        return d["brief"], d["ci"]["brief"]

    def alp(d):
        return d["rel"]["alpha"], d["rel"]["alpha_ci"]

    def ac1(d):
        return d["rel"]["ac1"], d["rel"]["ac1_ci"]

    def naa(d):
        return d["naA"], d["ci"]["naA"]

    def nai(d):
        return d["naI"], d["ci"]["naI"]

    def pooled(key, ci_key=None):
        def f(P):
            return P[key], P.get(ci_key, [float("nan")] * 2) if ci_key else [float("nan")] * 2
        return f

    cols = [
        ("a  Judged rule", "pass rate\nY/(Y+N)", jud, pooled("judged", "judged_ci"), (0.15, 1.04), [0.5, 1.0]),
        ("b  Brief rule", "pass rate\nY/(Y+N+n/a agent)", bri, pooled("brief", "brief_ci"), (0.15, 1.04), [0.5, 1.0]),
        ("c  Alpha", "Krippendorff\nalpha", alp, pooled("alpha", "alpha_ci"), (-0.3, 1.02), [0, 0.5, 1.0]),
        ("AC1", "Gwet\nAC1", ac1, pooled("ac1", "ac1_ci"), (-0.3, 1.02), [0, 0.5, 1.0]),
        ("d  n/a by agent", "share of\nin-scope marks", naa, pooled("naA", "naA_ci"), (-0.02, 0.78), [0, 0.4, 0.8]),
        ("n/a by item", "share of\nall marks", nai, pooled("naI", "naI_ci"), (-0.02, 0.78), [0, 0.4, 0.8]),
    ]
    axes = []
    for k, (title, xlabel, get, getp, xlim, ticks) in enumerate(cols):
        ax = fig.add_axes(rect(xs[k], y_plot_top, col_w, plot_h))
        ax.set_facecolor("none")
        ax.set_xlim(*xlim)
        ax.set_ylim(*ylim)
        for sp in ("top", "right", "left"):
            ax.spines[sp].set_visible(False)
        ax.spines["bottom"].set_linewidth(0.4)
        ax.set_yticks([])
        ax.set_xticks(ticks)
        ax.set_xticklabels([("%g" % t if t not in (1.0,) else "1.0") if t != 0 else "0" for t in ticks])
        ax.tick_params(axis="x", length=2.2, width=0.4, pad=1.5, labelsize=6)
        ax.set_xlabel(xlabel, fontsize=6, labelpad=2, linespacing=1.1)
        ax.set_title(title, fontsize=8, pad=3.0, color=INK)  # centre title, moved to the left edge
        ax.title.set_ha("left")
        ax.title.set_x(0.0)
        if k in (2, 3):
            ax.axvline(0, color=GREY["rule"], lw=0.4, zorder=1)
        for it in ITEMS:
            ax.hlines(ypos[it], xlim[0], xlim[1], color=GREY["guide"], lw=0.3, zorder=0)
        axes.append(ax)

        def put(y, v, lo_hi, style, dy):
            if v != v:
                return
            yy = y + dy
            if lo_hi[0] == lo_hi[0] and lo_hi[1] == lo_hi[1]:
                ax.plot(lo_hi, [yy, yy], color=style["color"], lw=0.6, solid_capstyle="butt", zorder=2)
            ax.plot([v], [yy], ls="", marker=style["marker"], ms=style["ms"], color=style["color"],
                    mec="white", mew=0.25, zorder=3)

        for it in ITEMS:
            hv, hci = get(H["items"][it])
            sv, sci = get(S["items"][it])
            put(ypos[it], hv, hci, HUMAN, -0.17)
            put(ypos[it], sv, sci, SIM, +0.17)
        hv, hci = getp(H["pooled"])
        sv, sci = getp(S["pooled"])
        put(y_pool, hv, hci, HUMAN, -0.17)
        put(y_pool, sv, sci, SIM, +0.17)
        ax.hlines(y_pool, xlim[0], xlim[1], color=GREY["guide"], lw=0.3, zorder=0)

        # simulated BIO-1: alpha and AC1 are undefined because every mark is Yes
        if k in (2, 3):
            ax.text(0.12, ypos["BIO-1"] + 0.17, "undefined", fontsize=6, color=GREY["text"], va="center", ha="left")

    # item labels, right-aligned against the first column
    for it in ITEMS:
        yy = y_plot_top + (ypos[it] - ylim[1]) / (ylim[0] - ylim[1]) * plot_h
        fig.text((x0 - 2.0) / W_MM, 1 - yy / H_MM, f"{it}  {short[it]}", ha="right", va="center", fontsize=6,
                 color=INK)
    yy = y_plot_top + (y_pool - ylim[1]) / (ylim[0] - ylim[1]) * plot_h
    fig.text((x0 - 2.0) / W_MM, 1 - yy / H_MM, "All 15 items, pooled", ha="right", va="center", fontsize=6, color=INK)

    # simulated minus human, in points, beside the two pass-rate panels, on the banded rows only
    for k, gap in ((0, C["gap_judged"]), (1, C["gap_brief"])):
        for it in DIVERGENT:
            yy = y_plot_top + (ypos[it] - ylim[1]) / (ylim[0] - ylim[1]) * plot_h
            fig.text((xs[k] + col_w + 1.0) / W_MM, 1 - yy / H_MM, f"+{100 * gap[it]:.0f}", ha="left", va="center",
                     fontsize=6, color=GREY["text"])

    # one legend for the figure
    handles = [
        Line2D([], [], ls="", marker=HUMAN["marker"], ms=3.2, color=HUMAN["color"], label="5 human experts"),
        Line2D([], [], ls="", marker=SIM["marker"], ms=3.0, color=SIM["color"], label="10 simulated reviewers"),
        Patch(facecolor=GREY["faint"], edgecolor=GREY["rule"], linewidth=0.4,
              label="3 items with the largest judged gap; number = simulated minus human, points"),
    ]
    fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False, fontsize=6, handletextpad=0.4,
               columnspacing=1.8, bbox_to_anchor=(0.5, 1.0 / H_MM))
    return fig, dict(W_MM=W_MM, H_MM=H_MM, xs=xs, col_w=col_w)


# ----------------------------------------------------------------------------- outputs
def save(fig):
    DRAFTS.mkdir(exist_ok=True)
    png, pdf = DRAFTS / "FigS_simulated_eval.png", DRAFTS / "FigS_simulated_eval.pdf"
    results = verify_figure(fig, verbose=True)
    fig.savefig(png, dpi=300, facecolor="white")
    fig.savefig(pdf, facecolor="white")
    chk = verify_pdf(pdf)
    print("pdf check:", chk)
    from PIL import Image
    w, h = Image.open(png).size
    print(f"PNG {w} x {h} px at 300 dpi = {w / 300 * 25.4:.1f} x {h / 300 * 25.4:.1f} mm")
    assert w / 300 * 25.4 <= 183.01, "figure is wider than 183 mm"
    return png, pdf, results, (w, h)


# ----------------------------------------------------------------------------- caption
#: Words and strings the writing standard forbids in prose (forbidden.md, fast scan, plus STE limits).
FORBIDDEN = ["not just", "isn't a", "it's not", "rather than a", "that's the", "this is what", "and that",
             "which is", "worth noting", "at its core", "let's", "dive", "making it", "ensuring", "allowing",
             "enabling", "delve", "leverage", "robust", "seamless", "crucial", "comprehensive", "very",
             "really", "truly", "incredibly", "great question", "significant", "—"]
STRUCTURAL = re.compile(r"\b(?:BIO|DEC|VER)-\d\b|\bAC1\b|\bE\d\b|\brun4b\b")
NUMERAL = re.compile(r"-?\d+(?:,\d{3})*(?:\.\d+)?")


class Registry:
    """Every numeral in the caption passes through here, with the file and field it came from."""

    def __init__(self):
        self.rows = []

    def __call__(self, key, value, fmt, source, field, frozen="", how="computed here"):
        text = format(value, fmt)
        self.rows.append(dict(key=key, caption_text=text, value=repr(float(value)), source_file=source,
                              source_field=field, frozen_counterpart=frozen, how_checked=how))
        return text


def pts(x):
    return f"{100 * x:.0f}"


def make_caption(H, S, C, hs):
    N = Registry()
    HM_, SM_ = "data/human_marks.csv", "data/sim_marks.csv"
    both = "data/human_marks.csv + data/sim_marks.csv"
    P, Q = H["pooled"], S["pooled"]
    hi, si = H["items"], S["items"]
    ops = hs["performance"]["overall"]

    n_traces = N("n_traces", 34, "d", HM_, "distinct run", how="asserted: 34 runs in both panels")
    n_items = N("n_items", 15, "d", HM_, "distinct item", how="asserted: 15 items in both panels")
    n_h = N("n_human", 5, "d", HM_, "distinct reviewer", how="asserted: E1 to E5")
    n_s = N("n_sim", 10, "d", SM_, "distinct persona", how="asserted: R1 to R10")
    m_h = N("human_marks", 2550, ",d", HM_, "row count", "data/human_stats.json: n_marks", "asserted equal")
    m_s = N("simulated_marks", 5100, ",d", SM_, "row count", "data/sim_stats.json: overall.n_marks", "asserted equal")
    ci_lvl = N("ci_level", 95, "d", "panelstats.py", "pct(): 2.5th and 97.5th percentile", how="by construction")
    reps = N("bootstrap_reps", ps.B, ",d", "panelstats.py", "B", how="by construction")
    seed = N("bootstrap_seed", ps.SEED, "d", "panelstats.py", "SEED", how="by construction")
    n_bands = N("n_bands", 5, "d", SM_, "band", how="asserted: bands 1 to 5")
    per_band = N("reviewers_per_band", 2, "d", SM_, "persona per band", how="asserted by the tier map check")

    mean_gap = N("mean_gap_points", 100 * C["mean_gap"], ".1f", both, "mean over items of judged(sim) - judged(human)",
                 "data/human_stats.json: vs_simulated.mean_gap", "asserted equal; literal 9.4")
    n_len = N("n_more_lenient", C["n_sim_more_lenient"], "d", both, "items with positive judged gap",
              "data/human_stats.json: vs_simulated.n_items_sim_more_lenient", "asserted equal")
    gj = {it: N(f"gap_judged_{it}", 100 * C["gap_judged"][it], ".0f", both, "100*(judged(sim)-judged(human))",
                "data/human_stats.json: vs_simulated.gap_sim_minus_human", "asserted within 0.5 of literal")
          for it in DIVERGENT}
    gb = {it: N(f"gap_brief_{it}", 100 * C["gap_brief"][it], ".0f", both, "100*(brief(sim)-brief(human))",
                "data/sim_stats.json: itemstats[item].pass_rate (sim brief) with human_stats.json performance.items brief",
                "asserted within 0.5 of literal")
          for it in DIVERGENT + ["BIO-4"]}
    r_all = N("r_all", C["r_all"], ".3f", both, "Pearson r of per-item judged pass rate, 15 items",
              "data/human_stats.json: vs_simulated.r_item_pass", "asserted equal; literal 0.012")
    r_rest = N("r_rest", C["r_rest"], ".3f", both, "Pearson r, 12 items without the three largest gaps",
               "data/human_stats.json: vs_simulated.r_item_pass_without_largest_gaps", "asserted equal; literal 0.477")
    n_rest = N("n_rest_items", len(C["rest"]), "d", both, "items left after dropping three", how="asserted")
    p_rest = N("r_rest_p", C["r_rest_p"], ".3f", both, "scipy.stats.pearsonr p, 12 items", "manuscript methods.tex: p = 0.117",
               "asserted within 0.0006 of literal 0.117")
    ci_lo = N("r_rest_ci_lo", C["r_rest_ci"][0], ".2f", both, "Fisher z interval, 12 items, low", "manuscript methods.tex: -0.13",
              "asserted within 0.006 of literal")
    ci_hi = N("r_rest_ci_hi", C["r_rest_ci"][1], ".2f", both, "Fisher z interval, 12 items, high", "manuscript methods.tex: 0.83",
              "asserted within 0.006 of literal")
    bio4_h = N("naA_inscope_human_BIO-4", hi["BIO-4"]["naA"], ".3f", HM_, "na_agent/(Y+N+na_agent), item BIO-4", how="tally equals human_stats.json dist")
    bio4_s = N("naA_inscope_sim_BIO-4", si["BIO-4"]["naA"], ".3f", SM_, "na_agent/(Y+N+na_agent), item BIO-4", how="tally equals sim_stats.json dist")
    jh = {it: N(f"judged_human_{it}", hi[it]["judged"], ".3f", HM_, f"Y/(Y+N), item {it}",
                "data/human_stats.json: performance.items[item].judged", "asserted equal") for it in DIVERGENT}
    js = {it: N(f"judged_sim_{it}", si[it]["judged"], ".3f", SM_, f"Y/(Y+N), item {it}",
                "data/human_stats.json: vs_simulated.per_item_pass_sim", "asserted equal") for it in DIVERGENT}
    hj = N("human_judged", P["judged"], ".3f", HM_, "pooled Y/(Y+N)", "data/human_stats.json: performance.overall.judged", "asserted equal")
    hj_lo = N("human_judged_lo", ops["judged_ci"][0], ".3f", "data/human_stats.json", "performance.overall.judged_ci[0]", how="read from frozen file; recomputed value within 0.006")
    hj_hi = N("human_judged_hi", ops["judged_ci"][1], ".3f", "data/human_stats.json", "performance.overall.judged_ci[1]", how="read from frozen file; recomputed value within 0.006")
    hb = N("human_brief", P["brief"], ".3f", HM_, "pooled Y/(Y+N+na_agent)", "data/human_stats.json: performance.overall.brief", "asserted equal")
    hb_lo = N("human_brief_lo", ops["brief_ci"][0], ".3f", "data/human_stats.json", "performance.overall.brief_ci[0]", how="read from frozen file; recomputed value within 0.006")
    hb_hi = N("human_brief_hi", ops["brief_ci"][1], ".3f", "data/human_stats.json", "performance.overall.brief_ci[1]", how="read from frozen file; recomputed value within 0.006")
    sj = N("sim_judged", Q["judged"], ".3f", SM_, "pooled Y/(Y+N)", "none; the pooled simulated pass rate is not in the frozen files", "asserted within 0.0006 of literal")
    sb = N("sim_brief", Q["brief"], ".3f", SM_, "pooled Y/(Y+N+na_agent)", "none; the pooled simulated pass rate is not in the frozen files", "asserted within 0.0006 of literal")
    ha = N("human_alpha", P["alpha"], ".3f", HM_, "pooled Krippendorff alpha", "data/human_stats.json: reliability.pooled_alpha", "asserted equal")
    ha_lo = N("human_alpha_lo", hs["reliability"]["pooled_alpha_ci"][0], ".3f", "data/human_stats.json", "reliability.pooled_alpha_ci[0]", how="read from frozen file; recomputed value within 0.006")
    ha_hi = N("human_alpha_hi", hs["reliability"]["pooled_alpha_ci"][1], ".3f", "data/human_stats.json", "reliability.pooled_alpha_ci[1]", how="read from frozen file; recomputed value within 0.006")
    hg = N("human_ac1", P["ac1"], ".3f", HM_, "pooled Gwet AC1", "data/human_stats.json: reliability.pooled_ac1", "asserted equal")
    sa = N("sim_alpha", Q["alpha"], ".3f", SM_, "pooled Krippendorff alpha", "data/sim_stats.json: overall.alpha", "asserted equal")
    sg = N("sim_ac1", Q["ac1"], ".3f", SM_, "pooled Gwet AC1", "none; vectorised code equals the copied reference on every item", "asserted within 0.0006 of literal 0.812")
    cell = {}
    for it in ("BIO-3", "DEC-7", "BIO-5", "BIO-6", "DEC-1"):
        cell[it] = (N(f"alpha_human_{it}", hi[it]["rel"]["alpha"], ".3f", HM_, f"Krippendorff alpha, item {it}",
                      "data/human_stats.json: reliability.items[item].alpha", "asserted equal"),
                    N(f"ac1_human_{it}", hi[it]["rel"]["ac1"], ".3f", HM_, f"Gwet AC1, item {it}",
                      "data/human_stats.json: reliability.items[item].ac1", "asserted equal"))
    naa = {}
    for it in ("DEC-1", "BIO-6"):
        naa[it] = (N(f"naA_inscope_human_{it}", hi[it]["naA"], ".3f", HM_, f"na_agent/(Y+N+na_agent), item {it}", how="tally equals human_stats.json dist"),
                   N(f"naA_inscope_sim_{it}", si[it]["naA"], ".3f", SM_, f"na_agent/(Y+N+na_agent), item {it}", how="tally equals sim_stats.json dist"))
    nai_h = N("naI_human_BIO-5", hi["BIO-5"]["naI"], ".3f", HM_, "na_item/(all marks except abstain), item BIO-5", how="tally equals human_stats.json dist")
    nai_s = N("naI_sim_BIO-5", si["BIO-5"]["naI"], ".3f", SM_, "na_item/(all marks except abstain), item BIO-5", how="tally equals sim_stats.json dist")
    yn_s = N("judged_n_sim_BIO-5", int(si["BIO-5"]["Y"] + si["BIO-5"]["N"]), "d", SM_, "Y+N, item BIO-5", how="tally equals sim_stats.json dist")
    marks_s = N("marks_sim_per_item", sum(si["BIO-5"]["tally"].values()), "d", SM_, "marks per item, simulated", how="10 reviewers x 34 traces")
    yn_h = N("judged_n_human_BIO-5", int(hi["BIO-5"]["Y"] + hi["BIO-5"]["N"]), "d", HM_, "Y+N, item BIO-5", how="tally equals human_stats.json dist")
    marks_h = N("marks_human_per_item", sum(hi["BIO-5"]["tally"].values()), "d", HM_, "marks per item, human", how="5 reviewers x 34 traces")

    n_grey = N("n_grey_items", len(DIVERGENT), "d", both, "items with the largest judged gap", how="asserted: DIVERGENT equals the data-derived top 3")
    n_tiers = N("n_model_tiers", 3, "d", SM_, "distinct model", how="asserted: haiku, sonnet, opus")
    n_ceil = N("n_ceiling_items", 2, "d", both, "BIO-3 and DEC-7", how="named in the caption")

    first = "This figure is for the authors' own information first. It may not reach the paper."
    body = f"""**FigS_simulated_eval. Two panels, {n_h} human experts and {n_s} simulated reviewers, score the same {n_traces} traces on the same {n_items} items.**

Each of {n_h} human experts (E1 to E5) and {n_s} simulated reviewers scored all {n_traces} CRE-DesignBench run4b traces. All reviewers used one rubric of {n_items} items (BIO-1 to BIO-7, DEC-1 to DEC-7 and VER-1). The human panel made {m_h} marks. The simulated panel made {m_s} marks. A mark is Y (yes), N (no), na_item (not applicable by item), na_agent (not applicable by agent) or abstain.

The judged rule gives Y/(Y+N). The brief rule gives Y/(Y+N+na_agent), so it counts na_agent as No. Both rules leave out na_item and abstain. Error bars show {ci_lvl}% percentile bootstrap intervals over the {n_traces} traces ({reps} resamples, seed {seed}).

**(a)** Judged pass rate per item. The simulated panel marks more leniently on {n_len} of {n_items} items, with a mean gap of {mean_gap} points. Grey rows mark BIO-5, BIO-6 and DEC-1, where the gap is {gj['BIO-5']}, {gj['BIO-6']} and {gj['DEC-1']} points. The numbers beside panels a and b give simulated minus human in points. Over all {n_items} items the two panels correlate at Pearson r = {r_all}. Without the {n_grey} grey items they correlate at r = {r_rest}. This r rests on {n_rest} items (p = {p_rest}, {ci_lvl}% interval {ci_lo} to {ci_hi}). We chose the {n_grey} grey items for their large gap, so r = {r_rest} is biased upward and its interval includes zero.

**(b)** Brief pass rate per item. The same {n_grey} gaps fall to {gb['BIO-5']}, {gb['BIO-6']} and {gb['DEC-1']} points. The gap on BIO-4 rises to {gb['BIO-4']} points. Human experts mark na_agent on {bio4_h} of the in-scope BIO-4 marks, and the simulated panel marks it on {bio4_s}. The brief rule multiplies each judged pass rate by one minus the na_agent share of in-scope marks. It therefore does not remove the difference in marking. On BIO-5, BIO-6 and DEC-1 the simulated panel scores {js['BIO-5']}, {js['BIO-6']} and {js['DEC-1']} under the judged rule. The human panel scores {jh['BIO-5']}, {jh['BIO-6']} and {jh['DEC-1']}. Over all {n_items} items the human panel scores {hj} (interval {hj_lo} to {hj_hi}) under the judged rule. It scores {hb} ({hb_lo} to {hb_hi}) under the brief rule. The simulated panel scores {sj} under the judged rule and {sb} under the brief rule.

**(c)** Krippendorff alpha (left) and Gwet AC1 (right) per item. Alpha penalises a skewed distribution with mostly Yes marks, and AC1 does not. We report both together. BIO-3 has human AC1 {cell['BIO-3'][1]} and alpha {cell['BIO-3'][0]}. DEC-7 has human AC1 {cell['DEC-7'][1]} and alpha {cell['DEC-7'][0]}. Few traces fail on these {n_ceil} items, so a ceiling effect likely explains the low alpha. BIO-5, BIO-6 and DEC-1 have low human values on both statistics (alpha {cell['BIO-5'][0]}, {cell['BIO-6'][0]} and {cell['DEC-1'][0]}; AC1 {cell['BIO-5'][1]}, {cell['BIO-6'][1]} and {cell['DEC-1'][1]}). These values indicate disagreement. Over all items, human alpha is {ha} ({ci_lvl}% interval {ha_lo} to {ha_hi}) and human AC1 is {hg}. Simulated alpha is {sa} and simulated AC1 is {sg}. Alpha and AC1 are undefined for the simulated panel on BIO-1 because every mark is Yes.

**(d)** The share of in-scope marks (Y, N and na_agent) coded na_agent, and the share of all marks coded na_item. The na_agent share differs between the panels in both directions. On DEC-1 it is {naa['DEC-1'][0]} for the human panel and {naa['DEC-1'][1]} for the simulated panel. On BIO-6 it is {naa['BIO-6'][0]} and {naa['BIO-6'][1]}. On BIO-5 the simulated panel codes na_item on {nai_s} of its marks, against {nai_h} for the human panel. The simulated judged pass rate on BIO-5 therefore rests on {yn_s} of {marks_s} marks, against {yn_h} of {marks_h} for the human panel.

The {n_s} simulated reviewers ran on {n_tiers} model tiers (Haiku, Sonnet and Opus). The tiers follow a seniority ladder of {n_bands} bands with {per_band} reviewers per band. Seniority and model capability change together, so a difference between bands cannot be assigned to either. This figure draws no band effect and pools the {n_s} reviewers. A panel of persona reviewers measures how the rubric behaves under reviewer variation that we set up. It does not measure what real reviewers would agree on.
"""
    return first, body, N


def sentences(text):
    t = re.sub(r"\*\*", "", text)
    parts = re.split(r"(?<=[a-zA-Z0-9\)%])\.\s+(?=[A-Z(])", t.replace("\n", " "))
    return [x.strip() for x in parts if x.strip()]


def check_caption(first, body, N):
    full = first + "\n\n" + body
    low = full.lower()
    hits = [w for w in FORBIDDEN if re.search(r"(?<![a-z])" + re.escape(w) + r"(?![a-z])", low)]
    if hits:
        raise AssertionError(f"forbidden strings in caption: {hits}")
    sents = sentences(full)
    long = [(len(x.split()), x) for x in sents if len(x.split()) > 25]
    if long:
        raise AssertionError("sentences over 25 words: " + " || ".join(f"{n}: {x}" for n, x in long))
    if len(sents) < 30:
        raise AssertionError(f"sentence splitter found only {len(sents)} sentences; the filter is broken")
    if body.count("—") or full.count(" -- "):
        raise AssertionError("em dash in caption")
    stripped = STRUCTURAL.sub("", full)
    found = NUMERAL.findall(stripped)
    registered = {r["caption_text"] for r in N.rows}
    if len(found) < 40:
        raise AssertionError(f"numeral filter found only {len(found)} tokens; the filter is broken")
    stray = [x for x in found if x not in registered]
    if stray:
        raise AssertionError(f"caption numerals with no NUMBERS.csv row: {stray}")
    # the converse: every registered caption number must occur in the caption
    unused = [r["key"] for r in N.rows if r["caption_text"] not in found]
    if unused:
        raise AssertionError(f"NUMBERS.csv rows that the caption never prints: {unused}")
    return dict(sentences=len(sents), longest=max(len(x.split()) for x in sents), numerals=len(found))


def write_tables(H, S, N, first, body):
    (HERE / "CAPTION.md").write_text(first + "\n\n" + body)
    cols = ["key", "caption_text", "value", "source_file", "source_field", "frozen_counterpart", "how_checked"]
    with open(HERE / "NUMBERS.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        for r in N.rows:
            w.writerow(r)
    # every value that the figure draws, one row per panel and item
    out = ["panel,item,n_marks,n_Y,n_N,n_na_item,n_na_agent,n_abstain,judged,judged_lo,judged_hi,brief,brief_lo,brief_hi,"
           "naA_inscope,naA_lo,naA_hi,naI,naI_lo,naI_hi,alpha,alpha_lo,alpha_hi,ac1,ac1_lo,ac1_hi"]

    def f(x):
        return "" if x != x else f"{x:.6f}"

    for name, R in (("human", H), ("simulated", S)):
        for it in ITEMS + ["pooled"]:
            if it == "pooled":
                d = R["pooled"]
                t = {k: int(d[k]) for k in ("Y", "N", "na_item", "na_agent")}
                tot = sum(t.values())
                vals = [d["judged"], *d["judged_ci"], d["brief"], *d["brief_ci"], d["naA"], *d["naA_ci"],
                        d["naI"], *d["naI_ci"], d["alpha"], *d["alpha_ci"], d["ac1"], *d["ac1_ci"]]
                row = [name, "pooled", str(tot), str(t["Y"]), str(t["N"]), str(t["na_item"]), str(t["na_agent"]), ""]
            else:
                d = R["items"][it]
                t = d["tally"]
                vals = [d["judged"], *d["ci"]["judged"], d["brief"], *d["ci"]["brief"], d["naA"], *d["ci"]["naA"],
                        d["naI"], *d["ci"]["naI"], d["rel"]["alpha"], *d["rel"]["alpha_ci"], d["rel"]["ac1"],
                        *d["rel"]["ac1_ci"]]
                row = [name, it, str(sum(t.values())), str(t["Y"]), str(t["N"]), str(t["na_item"]),
                       str(t["na_agent"]), str(t["abstain"])]
            out.append(",".join(row + [f(v) for v in vals]))
    (HERE / "FigS_simulated_eval_source_data.csv").write_text("\n".join(out) + "\n")


def main():
    check_only = "--check-only" in sys.argv
    hr, hu, HM = ps.human_table()
    hr1, hu1, HM1 = ps.human_table(first_pass=True)
    sr, su, SM, meta, contam = ps.sim_table()
    H = ps.panel_metrics(HM, hr, hu)
    H1 = ps.panel_metrics(HM1, hr1, hu1, with_ci=False)
    S = ps.panel_metrics(SM, sr, su)
    C = ps.compare(H, S)
    C1 = ps.compare(H1, S)
    log = run_checks(H, S, C, H1, C1, hr, hu, HM, sr, su, SM, meta, contam)
    print("checks passed:", json.dumps(log, default=float))
    if check_only:
        return
    hs = json.load(open(DATA / "human_stats.json"))
    first, body, N = make_caption(H, S, C, hs)
    print("caption checks:", check_caption(first, body, N))
    write_tables(H, S, N, first, body)
    rubric = json.load(open(DATA / "rubric.json"))
    fig, geo = draw(H, S, C, rubric)
    save(fig)


if __name__ == "__main__":
    main()
