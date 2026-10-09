#!/usr/bin/env python3
"""Figures for the human expert panel. One PNG, SVG and PDF per figure, v2 style.

v2 style (approved 2026-10-08 on panel 01):
  - font chain: Avenir Light first, then Nunito Sans Light, Arial, DejaVu Sans. Avenir is
    licensed and not installed on the HPC, so renders use Nunito Sans Light until the font
    is copied in; a rebuild then picks Avenir up with no code change.
  - 8 pt for titles and axis labels; 6 pt for ticks, legends, annotations and footers.
  - every figure is 85 mm wide (half of a 170 mm page), so two panels sit side by side.
  - the canvas is saved whole (savefig.bbox = "standard"), never tight-cropped, so the width
    stays exactly 85 mm.
  - text stays editable: live SVG text (svg.fonttype none) and TrueType in the PDF (42).
  - the figure-style skill helpers apply the base style and run the 18-check harness.

Every figure names the system under test and the panel in a grey footer, so a saved PNG is
sourceable on its own. A fixed band at the bottom holds the legend row and the footer, so
neither can land on the plot or on the x-label.
"""
import json, logging, os, re, sys
from pathlib import Path

import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

# figure-style skill helpers, loaded from the plugin cache (the marketplace copy is not used)
_cache = sorted(Path.home().glob(".claude/plugins/cache/*/figure-style/*/scripts"))
for d in reversed(_cache):
    if (d / "figure_helpers.py").exists():
        sys.path.insert(0, str(d))
        break
from figure_helpers import apply_style, save_figure

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = Path(ROOT) / "figures"
OUT.mkdir(parents=True, exist_ok=True)
S = json.load(open(os.path.join(ROOT, "outputs", "stats.json")))

MM = 1 / 25.4
HALF_WIDTH = 85 * MM          # half of a 170 mm page width
BODY, SMALL = 8, 6            # titles and axis labels; ticks, legends, annotations, footers

# Nunito Sans has no Greek glyphs (alpha in panel 04). With font.family = "sans-serif" matplotlib
# resolves ONE font from font.sans-serif; naming the chain in font.family makes it fall back
# per glyph, so alpha comes from DejaVu Sans. The missing-name warnings are expected.
FONT_CHAIN = ["Avenir Light", "Avenir", "Nunito Sans Light", "Arial", "DejaVu Sans"]
logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)

apply_style()
mpl.rcParams.update({
    "font.family": FONT_CHAIN,
    "font.sans-serif": FONT_CHAIN,
    "font.size": BODY,
    "axes.titlesize": BODY, "axes.labelsize": BODY,
    "legend.fontsize": SMALL, "legend.frameon": False,
    "xtick.labelsize": SMALL, "ytick.labelsize": SMALL,
    "axes.linewidth": 0.4, "xtick.major.width": 0.4, "ytick.major.width": 0.4,
    "xtick.major.size": 2.5, "ytick.major.size": 2.5,
    "svg.fonttype": "none",   # live text in SVG, so it is editable in Illustrator
    "svg.hashsalt": "agenticcre-figures",   # fixed salt: element ids no longer change on every build
    "pdf.fonttype": 42,
    "figure.autolayout": False,
    "savefig.bbox": "standard",   # keep the full canvas: exactly 85 mm wide, no tight-crop drift
})

# ---- one source of truth for every encoding in the set ---------------------------------
WONG = dict(black="#000000", amber="#E69F00", sky="#56B4E9", green="#009E73",
            yellow="#F0E442", blue="#0072B2", vermillion="#D55E00", purple="#CC79A7")
VALUE = {   # answer -> colour, fixed across every figure
    "Y": WONG["green"], "N": WONG["vermillion"], "na_agent": WONG["blue"],
    "na_item": WONG["sky"], "abstain": "0.70"}
VALUE_LABEL = {"Y": "yes", "N": "no", "na_agent": "n/a agent", "na_item": "n/a item", "abstain": "abstain"}
VALUES = ["Y", "N", "na_agent", "na_item", "abstain"]
PANEL = {   # panel -> style, fixed
    "human": dict(color=WONG["black"], marker="o", label="5 human experts"),
    "sim":   dict(color=WONG["amber"], marker="s", label="10 simulated reviewers"),
}
FAMILY = {"BIO": WONG["blue"], "DEC": WONG["purple"], "VER": WONG["vermillion"]}
FAMILY_NAME = {"BIO": "biology", "DEC": "decisions", "VER": "verification"}

# footer pieces, joined with " · " and wrapped at those joints
BASE = ["AgenticCRE agent", "CRE-DesignBench run4b", f"{S['n_runs']} traces × {S['n_items']} items",
        f"{S['n_reviewers']} human experts, {S['n_marks']:,} marks"]
PASS_DEF = "pass rate = yes / (yes + no)"
CI_NOTE = "error bars: 95% bootstrap CI, resampling traces"

P = S["performance"]
R = S["reliability"]
ITEMS = list(P["items"].keys())
LABELS = {}
rub = os.path.join("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE",
                   "analysis/simulated-reviewer-panel/harness/v2/rubric15.json")
if os.path.exists(rub):
    LABELS = {r["code"]: r["label"] for r in json.load(open(rub))}


# ---- layout helpers ---------------------------------------------------------------------
FOOT_X_PAD = 0.04      # inches, left and right margin of the footer
FOOT_BOTTOM = 0.05     # inches, from the canvas bottom to the last footer line
BAND_GAP = 0.05        # inches, between footer and legend, and between legend and x-label


def new_fig():
    return plt.subplots(figsize=(HALF_WIDTH, 3.0), layout="constrained")


def tidy_ticks(ax):
    """Tick marks render as markers (thickness = markeredgewidth, already 0.4). Set the unused
    line width as well, so the harness, which reads get_linewidth(), measures what is drawn."""
    ax.tick_params(width=0.4, length=2.5)
    for axis in (ax.xaxis, ax.yaxis):
        for t in axis.get_major_ticks():
            t.tick1line.set_linewidth(0.4)
            t.tick2line.set_linewidth(0.4)


def _width_in(fig, s):
    t = fig.text(0, 0, s, fontsize=SMALL)
    w = t.get_window_extent(fig.canvas.get_renderer()).width / fig.dpi
    t.remove()
    return w


def wrap_footer(fig, parts, width_in):
    """Greedy wrap that breaks at the ' · ' joints. A part that fits on a line of its own is never
    split; a part wider than a line continues on the current line and breaks at spaces."""
    lines, cur = [], ""
    for part in parts:
        cand = part if not cur else f"{cur} · {part}"
        if _width_in(fig, cand) <= width_in:
            cur = cand
        elif _width_in(fig, part) <= width_in:
            lines.append(cur)
            cur = part
        else:
            cur = f"{cur} ·" if cur else ""
            for word in part.split(" "):
                cand = word if not cur else f"{cur} {word}"
                if _width_in(fig, cand) <= width_in:
                    cur = cand
                else:
                    lines.append(cur)
                    cur = word
    if cur:
        lines.append(cur)
    return lines


def finish(fig, plot_h, footer_parts, handles=None, ncol=None):
    """Size the canvas as plot_h plus a bottom band, then fill the band.

    Band, from the bottom up: footer, legend row(s), a gap. Constrained layout keeps the axes,
    tick labels and x-label inside the rest of the canvas (layout rect), so nothing collides.
    """
    W = fig.get_size_inches()[0]
    lines = wrap_footer(fig, footer_parts, W - 2 * FOOT_X_PAD)
    probe = fig.text(0, 0, "\n".join(lines), fontsize=SMALL)
    foot_h = probe.get_window_extent(fig.canvas.get_renderer()).height / fig.dpi
    probe.remove()
    band = FOOT_BOTTOM + foot_h
    leg_h = 0.0
    legend_kw = dict(ncol=ncol or len(handles or []), fontsize=SMALL, handletextpad=0.3,
                     columnspacing=1.0, borderaxespad=0, borderpad=0.1, labelspacing=0.3)
    if handles:
        probe = fig.legend(handles=handles, loc="lower left", **legend_kw)
        leg_h = probe.get_window_extent(fig.canvas.get_renderer()).height / fig.dpi
        probe.remove()
        band += BAND_GAP + leg_h
    band += BAND_GAP
    H = plot_h + band
    fig.set_size_inches(W, H)
    fig.text(FOOT_X_PAD / W, FOOT_BOTTOM / H, "\n".join(lines), ha="left", va="bottom",
             fontsize=SMALL, color="0.4")
    if handles:
        fig.legend(handles=handles, loc="lower center",
                   bbox_to_anchor=(0.5, (FOOT_BOTTOM + foot_h + BAND_GAP) / H), **legend_kw)
    fig.get_layout_engine().set(rect=(0, band / H, 1, 1 - band / H))


def save(fig, stem):
    png = OUT / f"{stem}.png"
    results = save_figure(fig, png, halt_on_fail=False, bbox_inches=None)   # PNG + PDF + checks
    svg = png.with_suffix(".svg")
    fig.savefig(svg)                                                        # live-text SVG
    pt = float(re.search(r'width="([\d.]+)pt"', svg.read_text()[:600]).group(1))
    bad = [f"{r.severity.upper()} {r.name}" for r in results if not r.passed]
    print(f"SUMMARY {stem}: {sum(r.passed for r in results)}/{len(results)} checks, "
          f"width {pt * 25.4 / 72:.2f} mm, size {fig.get_size_inches()[1] * 25.4:.1f} mm tall; "
          f"{'; '.join(bad) or 'no warnings'}")
    plt.close(fig)


# ---- 01 the headline: what the agent gets right, item by item --------------------------
def fig01():
    order = sorted(ITEMS, key=lambda i: P["items"][i]["judged"])
    fig, ax = new_fig()
    for k, it in enumerate(order):
        v = P["items"][it]
        lo, hi = v["judged_ci"]
        c = FAMILY[it.split("-")[0]]
        ax.plot([lo, hi], [k, k], color=c, lw=1.0, solid_capstyle="butt")
        ax.plot(v["judged"], k, "o", color=c, ms=3.5, zorder=3)
    overall = P["overall"]["judged"]
    ax.axvline(overall, color="0.5", lw=0.6, ls="--")
    ax.annotate(f"all items {overall:.2f}", xy=(overall, len(order) - 0.55),
                xytext=(-3, 0), textcoords="offset points", ha="right", va="center",
                fontsize=SMALL, color="0.35")
    ax.set_yticks(range(len(order)))
    ax.set_yticklabels([f"{it}  {LABELS.get(it, '')}" for it in order])
    ax.set_ylim(-0.6, len(order) - 0.2)
    ax.set_xlim(0.3, 1.0)
    ax.set_xlabel("pass rate")
    ax.set_ylabel("rubric item")
    tidy_ticks(ax)
    ax.set_title("agent pass rate by rubric item", loc="right")
    finish(fig, 3.0, [*BASE, PASS_DEF, CI_NOTE],
           handles=[plt.Line2D([], [], ls="", marker="o", color=c, ms=3.5, label=FAMILY_NAME[f])
                    for f, c in FAMILY.items()])
    save(fig, "01_agent_pass_rate_by_item")


# ---- 02 per run ------------------------------------------------------------------------
def fig02():
    runs = P["runs"]
    order = sorted(runs, key=lambda r: runs[r]["judged"])
    VERD = {"feasible": WONG["green"], "resolution_limited": WONG["blue"],
            "biology_impossible": WONG["purple"], "label_unresolved": WONG["amber"], "None": "0.5"}
    fig, ax = new_fig()
    x = np.arange(len(order))
    for k, r in enumerate(order):
        v = runs[r]; lo, hi = v["judged_ci"]; c = VERD.get(v["verdict"], "0.5")
        ax.plot([k, k], [lo, hi], color=c, lw=0.8)
        ax.plot(k, v["judged"], "o", color=c, ms=3.0, zorder=3)
    ax.axhline(P["overall"]["judged"], color="0.5", lw=0.6, ls="--")
    ax.set_xticks(x)
    ax.set_xticklabels(order, rotation=90)
    ax.set_xlim(-0.8, len(order) - 0.2)
    ax.set_ylim(0.3, 1.02)
    ax.set_ylabel("pass rate")
    ax.set_xlabel("agent design trace")
    tidy_ticks(ax)
    ax.set_title("pass rate per design trace,\ncoloured by the agent's own verdict", loc="right")
    seen = sorted({runs[r]["verdict"] for r in order}, key=lambda v: list(VERD).index(v) if v in VERD else 99)
    handles = []
    for v in seen:
        n = sum(1 for r in order if runs[r]["verdict"] == v)
        name = "no verdict recorded" if v in (None, "None") else v.replace("_", " ")
        handles.append(plt.Line2D([], [], ls="", marker="o", color=VERD.get(v, "0.5"), ms=3.0,
                                  label=f"{name} (n={n})"))
    handles.append(plt.Line2D([], [], ls="--", color="0.5", lw=0.6, label="all traces"))
    finish(fig, 2.5, [*BASE, PASS_DEF, "error bars: 95% bootstrap CI, resampling reviewers within the trace"],
           handles=handles, ncol=3)
    save(fig, "02_agent_pass_rate_by_trace")


# ---- 03 per task tier ------------------------------------------------------------------
def fig03():
    T = P["tiers"]
    NAME = {"0": "P · plain", "C": "C · combination", "F": "F · false premise", "L": "L · lineage",
            "N": "N · no-atlas tissue", "S": "S · specificity", "T": "T · temporal",
            "X": "X · cross-species", "Z-objective": "Z · objective", "Z-oracle": "Z · oracle"}
    order = sorted(T, key=lambda t: T[t]["judged"])
    fig, ax = new_fig()
    for k, t in enumerate(order):
        v = T[t]; lo, hi = v["judged_ci"]
        if lo == lo:
            ax.plot([lo, hi], [k, k], color=WONG["black"], lw=1.0, solid_capstyle="butt")
        ax.plot(v["judged"], k, "o", color=WONG["black"], ms=3.5, zorder=3)
        ax.annotate(f"n={v['n_runs']}", xy=(1.0, k), xytext=(3, 0), textcoords="offset points",
                    va="center", fontsize=SMALL, color="0.4", annotation_clip=False)
    ax.set_yticks(range(len(order)))
    ax.set_yticklabels([NAME.get(t, t) for t in order])
    ax.set_ylim(-0.6, len(order) - 0.4)
    ax.set_xlim(0.55, 1.0)
    ax.set_xlabel("pass rate")
    ax.set_ylabel("task tier")
    tidy_ticks(ax)
    ax.set_title("pass rate by benchmark task tier", loc="right")
    finish(fig, 2.3, [*BASE, PASS_DEF, CI_NOTE, "tiers with one trace carry no interval"])
    save(fig, "03_agent_pass_rate_by_tier")


# ---- 04 does the rubric work: alpha and AC1 --------------------------------------------
def fig04():
    I = R["items"]
    order = sorted(ITEMS, key=lambda i: I[i]["ac1"] if I[i]["ac1"] == I[i]["ac1"] else -1)
    fig, ax = new_fig()
    y = np.arange(len(order))
    for k, it in enumerate(order):
        a = I[it]
        lo, hi = a["alpha_ci"]
        ax.plot([lo, hi], [k - 0.15, k - 0.15], color=WONG["vermillion"], lw=0.8, solid_capstyle="butt")
        ax.plot(a["alpha"], k - 0.15, "o", color=WONG["vermillion"], ms=3.0)
        lo, hi = a["ac1_ci"]
        ax.plot([lo, hi], [k + 0.15, k + 0.15], color=WONG["blue"], lw=0.8, solid_capstyle="butt")
        ax.plot(a["ac1"], k + 0.15, "s", color=WONG["blue"], ms=3.0)
    for v, lab in [(0.667, "0.667"), (0.80, "0.80")]:
        ax.axvline(v, color="0.6", lw=0.5, ls=":")
        ax.annotate(lab, xy=(v, len(order) - 0.3), ha="center", fontsize=SMALL, color="0.4")
    ax.axvline(0, color="0.3", lw=0.5)
    ax.set_yticks(y)
    ax.set_yticklabels(order)
    ax.set_ylim(-0.7, len(order) + 0.3)
    ax.set_xlim(-0.25, 1.0)
    ax.set_xlabel("agreement between the 5 experts")
    ax.set_ylabel("rubric item")
    tidy_ticks(ax)
    ax.set_title("does the rubric work?\ninter-rater agreement per item", loc="right")
    handles = [
        plt.Line2D([], [], ls="-", marker="o", color=WONG["vermillion"], ms=3.0, lw=0.8,
                   label=f"Krippendorff α (pooled {R['pooled_alpha']:.2f})"),
        plt.Line2D([], [], ls="-", marker="s", color=WONG["blue"], ms=3.0, lw=0.8,
                   label=f"Gwet AC1 (pooled {R['pooled_ac1']:.2f})"),
        plt.Line2D([], [], ls=":", color="0.6", lw=0.8, label="0.667 tentative, 0.80 acceptable"),
    ]
    finish(fig, 3.0, [*BASE, "abstain treated as missing; α collapses when most marks are yes, AC1 does not — "
                      "report both", "95% bootstrap CI over traces"],
           handles=handles, ncol=2)
    save(fig, "04_rubric_reliability")


# ---- 05 reviewers --------------------------------------------------------------------
def fig05():
    RV = S["reviewers"]
    revs = sorted(RV, key=lambda r: int(r[1:]))
    fig, ax = new_fig()
    left = np.zeros(len(revs))
    for v in VALUES:
        w = np.array([RV[r]["dist"][v] / RV[r]["n"] for r in revs])
        ax.barh(revs, w, left=left, color=VALUE[v], height=0.7, edgecolor="white", lw=0.3)
        left += w
    for k, r in enumerate(revs):
        ax.annotate(f"{RV[r]['judged']:.2f}", xy=(1.0, k), xytext=(3, 0), textcoords="offset points",
                    va="center", fontsize=SMALL, annotation_clip=False)
    ax.annotate("pass rate", xy=(1.0, -0.65), xytext=(3, 0), textcoords="offset points",
                va="center", fontsize=SMALL, color="0.4", annotation_clip=False)
    ax.set_xlim(0, 1)
    ax.set_ylim(len(revs) - 0.4, -1.0)
    ax.set_xlabel("share of the reviewer's marks")
    ax.set_ylabel("reviewer")
    tidy_ticks(ax)
    ax.set_title("how each expert answered", loc="right")
    handles = [mpl.patches.Patch(facecolor=VALUE[v], label=VALUE_LABEL[v]) for v in VALUES]
    finish(fig, 1.7, [*BASE, PASS_DEF, "reviewers pseudonymised E1–E5"], handles=handles)
    save(fig, "05_reviewer_answer_mix")


# ---- 06 human vs simulated -----------------------------------------------------------
def fig06():
    V = S.get("vs_simulated")
    if not V:
        return
    h, s_, g = V["per_item_pass_human"], V["per_item_pass_sim"], V["gap_sim_minus_human"]
    order = sorted(g, key=lambda i: g[i])          # largest leniency at the top
    fig, ax = new_fig()
    for k, it in enumerate(order):
        ax.plot([h[it], s_[it]], [k, k], color="0.75", lw=0.8, zorder=1)
        ax.plot(h[it], k, ls="", ms=3.5, zorder=3, **{k2: v for k2, v in PANEL["human"].items() if k2 != "label"})
        ax.plot(s_[it], k, ls="", ms=3.2, zorder=3, **{k2: v for k2, v in PANEL["sim"].items() if k2 != "label"})
        ax.annotate(f"{g[it]:+.2f}", xy=(1.0, k), xytext=(4, 0), textcoords="offset points",
                    va="center", fontsize=SMALL, color="0.4", annotation_clip=False)
    ax.annotate("sim −\nhuman", xy=(1.0, len(order) - 0.45), xytext=(4, 0), textcoords="offset points",
                va="bottom", fontsize=SMALL, color="0.4", annotation_clip=False)
    ax.set_yticks(range(len(order)))
    ax.set_yticklabels([f"{it}  {LABELS.get(it, '')}" for it in order])
    ax.set_ylim(-0.6, len(order) - 0.2)
    ax.set_xlim(0.5, 1.0)
    ax.set_xticks([0.5, 0.75, 1.0])
    ax.set_xlabel("pass rate")
    ax.set_ylabel("rubric item")
    tidy_ticks(ax)
    big = ", ".join(V["largest_gap_items"])
    ax.set_title(f"simulated reviewers were more lenient\non {V['n_items_sim_more_lenient']} of 15 items",
                 loc="right")
    handles = [plt.Line2D([], [], ls="", ms=3.5, **PANEL[key]) for key in ("human", "sim")]
    finish(fig, 3.0, [*BASE, PASS_DEF,
                      f"Pearson r across 15 items = {V['r_item_pass']:.2f}; without {big}, r = "
                      f"{V['r_item_pass_without_largest_gaps']:.2f} ({V['n_items_without_largest_gaps']} items)",
                      "Simulated: claude-haiku-4-5-20251001, claude-sonnet-5, claude-opus-5",
                      "same 34 traces × 15 items"],
           handles=handles)
    save(fig, "06_human_vs_simulated")


# ---- 07 the scoring rule ---------------------------------------------------------------
def fig07():
    runs = P["runs"]; rule = P["scoring_rule"]
    fig, ax = new_fig()
    ax.plot([0.3, 1.0], [0.3, 1.0], color="0.6", lw=0.6, ls="--")
    xs = [runs[r]["judged"] for r in runs]; ys = [runs[r]["brief"] for r in runs]
    na = [runs[r]["na_agent"] for r in runs]
    sc = ax.scatter(xs, ys, c=na, cmap="viridis", s=14, edgecolor="black", lw=0.3, zorder=3)
    cb = fig.colorbar(sc, ax=ax, shrink=0.75)
    cb.set_label("n/a-agent marks in the trace")
    cb.outline.set_visible(False)
    cb.ax.tick_params(width=0.4, length=2.5)
    ax.set_xlim(0.3, 1.0)
    ax.set_ylim(0.3, 1.0)
    ax.set_xlabel("pass rate: what the experts judged\n(yes / (yes + no))")
    ax.set_ylabel("pass rate: the brief's rule\n(n/a agent counted as no)")
    tidy_ticks(ax)
    ax.set_title(f"the brief's rule tracks n/a-agent marks\n(R² = {rule['r2']:.2f})", loc="right")
    finish(fig, 3.0, [*BASE, f"Spearman between the two scores = {rule['spearman_brief_vs_judged']:.2f}"])
    save(fig, "07_scoring_rule")


# ---- run the figure jobs in parallel ---------------------------------------------------------
JOBS = []


def _run_job(i):
    """Run job i in a forked worker; return its printed output so the parent can show it in order."""
    import contextlib, io
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        JOBS[i]()
    return buf.getvalue()


def run_jobs(jobs, serial=False):
    """Each job writes its own files, so the jobs are independent. Workers are forked after JOBS
    is filled, so they inherit the loaded data; `--serial` runs them one by one in this process."""
    JOBS[:] = jobs
    if serial or len(jobs) == 1:
        for job in jobs:
            job()
        return
    import concurrent.futures as cf, multiprocessing as mp
    workers = min(len(jobs), 4, os.cpu_count() or 1)   # a few workers: this is often a shared login node
    with cf.ProcessPoolExecutor(max_workers=workers, mp_context=mp.get_context("fork")) as ex:
        for out in ex.map(_run_job, range(len(jobs))):   # a failed job re-raises here
            print(out, end="")


if __name__ == "__main__":
    run_jobs([fig01, fig02, fig03, fig04, fig05, fig06, fig07], serial="--serial" in sys.argv)
