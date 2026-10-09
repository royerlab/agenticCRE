#!/usr/bin/env python3
"""Figure 2 — the a-e composite plus five standalone panels. v2 style (figure-style skill helpers).

Composite letter -> standalone file in ../figures/:
  a  2a_benchmark_overview         b  2b_calibrated_abstention     c  rubric_schematic
  d  no standalone here; it is analysis panel 01 (expert-reviewer-panel), drawn from stats.json
  e  2d_human_vs_ai_concordance
2c_ai_graded_eval (the simulated panel's per-item pass rate) is standalone only.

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

v2 style (approved 2026-10-08 on panel 01 of the expert-panel set):
  - font chain: Avenir Light first, then Nunito Sans Light, Arial, DejaVu Sans. Avenir is
    licensed: it is installed per user (~/.local/share/fonts), never committed. Without it the
    build falls back to Nunito Sans Light with no code change.
  - 8 pt for titles and axis labels; 6 pt for ticks, legends, annotations and footers.
  - widths on an 85 / 170 mm grid: 2c and 2d are 85 mm; 2a, 2b and the composite are 170 mm,
    and 2a is two 85 mm halves. The canvas is saved whole (savefig.bbox = "standard"), never
    tight-cropped, so each width stays exact.
  - text stays editable: live SVG text (svg.fonttype none) and TrueType in the PDF (42).
  - every panel is a stack of sub-figures: a plot region, then a fixed band for the legend row
    and the footer. Constrained layout runs inside the plot region only, so the x-label, the
    legend and the footer cannot collide. The composite nests the same pieces.
"""
import json, csv, collections, logging, random, os, re, sys
from pathlib import Path

import matplotlib as mpl
mpl.use("Agg")
import matplotlib.image
import matplotlib.pyplot as plt
import matplotlib.ticker
import numpy as np

# figure-style skill helpers, loaded from the plugin cache (the marketplace copy is not used)
_cache = sorted(Path.home().glob(".claude/plugins/cache/*/figure-style/*/scripts"))
for d in reversed(_cache):
    if (d / "figure_helpers.py").exists():
        sys.path.insert(0, str(d))
        break
from figure_helpers import apply_style, save_figure

CDB = "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-cre-designbench"
SIM = "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/analysis/simulated-reviewer-panel/findings/v2/marks_long.csv"
HUM = "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-expert-eval/analysis/expert-reviewer-panel/outputs/marks_long.csv"
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = Path(os.path.dirname(HERE)) / "figures"
OUT.mkdir(parents=True, exist_ok=True)

RNG_SEED = 20261005
B = 4000

MM = 1 / 25.4
HALF_WIDTH, FULL_WIDTH = 85 * MM, 170 * MM
BODY, SMALL = 8, 6            # titles and axis labels; ticks, legends, annotations, footers

# Nunito Sans has no Greek glyphs. With font.family = "sans-serif" matplotlib resolves ONE font
# from font.sans-serif; naming the chain in font.family makes it fall back per glyph.
# The missing-name warnings (Avenir is not installed here) are expected.
FONT_CHAIN = ["Avenir Light", "Avenir", "Nunito Sans Light", "Arial", "DejaVu Sans"]
EMPH_CHAIN = ["Avenir", "Nunito Sans", "Arial", "DejaVu Sans"]   # one cut heavier, for emphasis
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
    "savefig.bbox": "standard",   # keep the full canvas: exact widths, no tight-crop drift
})

# ---- one locked style for the whole Figure 2 set ---------------------------------------
WONG = dict(black="#000000", amber="#E69F00", sky="#56B4E9", green="#009E73",
            yellow="#F0E442", blue="#0072B2", vermillion="#D55E00", purple="#CC79A7")
FAMILY = {"BIO": WONG["blue"], "DEC": WONG["purple"], "VER": WONG["vermillion"]}  # 2c/2d only
FAMILY_NAME = {"BIO": "biology", "DEC": "decisions", "VER": "verification"}
ORGANISM = {"zebrafish": WONG["green"], "human": WONG["amber"], "mouse": WONG["sky"]}  # 2a only
ITEMS = ["BIO-1", "BIO-2", "BIO-3", "BIO-4", "BIO-5", "BIO-6", "BIO-7",
         "DEC-1", "DEC-2", "DEC-3", "DEC-4", "DEC-5", "DEC-6", "DEC-7", "VER-1"]
LABELS = {r["code"]: r["label"] for r in json.load(open(
    "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/"
    "analysis/simulated-reviewer-panel/harness/v2/rubric15.json"))}

PASS_DEF = "pass rate = yes / (yes + no)"
FOOTER_2A = ("System under test: AgenticCRE agent · benchmark CRE-DesignBench, build run4b · "
             "34 expert-authored tasks (one session per task) · species: 30 zebrafish, 3 human, "
             "1 mouse, plus 1 zebrafish task (L5) framed against a human cell type")
FOOTER_2B = ("3 of run4b's 34 tasks decline with a verified, checkable cause (2 biology-impossible, "
             "1 oracle-capability gap), read directly from the run's own recorded conclusion, not from "
             "prose")
FOOTER_2C = ("10 simulated reviewers (5 seniority bands x 2) x 34 traces x 15 items, 5,100 marks · "
             f"{PASS_DEF} · "
             "pooled across bands — seniority and backing-model tier are confounded by design "
             "(Haiku-band1 .. Opus-band5), so no per-band split is shown · "
             "error bars: 95% bootstrap CI, resampling traces")
FOOTER_2D = ("5 human experts x 34 traces x 15 items, 2,550 marks (complete, 2026-10-06) · "
             f"{PASS_DEF} · "
             "same 34 traces and item order as panel c · "
             "gap = simulated - human · error bars: 95% bootstrap CI, resampling traces")
FOOTER_HUMAN = ("5 human experts x 34 traces x 15 items, 2,550 marks (complete, 2026-10-06) · "
                f"{PASS_DEF} · error bars: 95% bootstrap CI, resampling traces")          # composite panel d
FOOTER_VS = ("human panel as in d, against 10 simulated reviewers (5 seniority bands x 2) x 34 traces x "
             f"15 items, 5,100 marks · {PASS_DEF} · same 34 traces and item order as panel d · "
             "simulated panel pooled across bands — seniority and backing-model tier are confounded by "
             "design (Haiku-band1 .. Opus-band5), so no per-band split is shown · "
             "gap = simulated - human · error bars: 95% bootstrap CI, resampling traces")   # composite panel e
TITLE = "Figure 2 — decision quality at scale: CRE-DesignBench"

# composite layout: row 1 = a-left | a-right | (b over c, the rubric schematic) in one 170 mm row,
# row 2 = d | e at 85 mm each. Panel d is panel 01 of the expert-panel set, drawn from the same
# stats.json; build_fig2 asserts that its order, points and CIs match that file, and that panel e
# (human vs AI) uses the same order, human points and CIs, and the same x scale.
STATS = ("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-expert-eval/"
         "analysis/expert-reviewer-panel/outputs/stats.json")
FIGURES_PY = ("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-expert-eval/"
              "analysis/expert-reviewer-panel/harness/figures.py")
ROW1_MM = (58, 52, 60)       # a-left, a-right, (b over c): column widths, sum to 170 mm
assert sum(ROW1_MM) == 170
D_XLIM, D_XTICKS = (0.3, 1.0), [0.5, 0.75, 1.0]   # shared scale of every per-item pass-rate panel


# =========================================================================================
# layout helpers — a panel is [plot region | band]; the band holds the legend row and footer
# =========================================================================================
FOOT_X_PAD = 0.04      # inches, left and right margin of the footer
FOOT_BOTTOM = 0.05     # inches, from the bottom of the band to the last footer line
BAND_GAP = 0.05        # inches, between footer and legend, and above the legend
PARA_GAP = 0.05        # inches, between footer paragraphs
TITLE_H = 0.20         # inches, strip above every panel for its title
TITLE2_H = 0.34        # inches, taller strip for row 1, whose titles wrap to two lines


def tidy_ticks(ax):
    """Tick marks render as markers (thickness = markeredgewidth, already 0.4). Set the unused
    line width as well, so the harness, which reads get_linewidth(), measures what is drawn."""
    ax.tick_params(width=0.4, length=2.5)
    for axis in (ax.xaxis, ax.yaxis):
        for t in axis.get_major_ticks():
            t.tick1line.set_linewidth(0.4)
            t.tick2line.set_linewidth(0.4)


def _renderer(fig):
    return fig.canvas.get_renderer()


def _width_in(fig, s, family=None, size=SMALL):
    t = fig.text(0, 0, s, fontsize=size, **({"fontfamily": family} if family else {}))
    w = t.get_window_extent(_renderer(fig)).width / fig.dpi
    t.remove()
    return w


def _height_pt(fig, s, family=None, size=SMALL):
    t = fig.text(0, 0, s, fontsize=size, **({"fontfamily": family} if family else {}))
    h = t.get_window_extent(_renderer(fig)).height / fig.dpi * 72
    t.remove()
    return h


def wrap_footer(fig, parts, width_in, family=None, sep=" · "):
    """Greedy wrap that breaks at the joints between parts (`sep`, ' · ' by default). A part that
    fits on a line of its own is never split; a part wider than a line continues on the current
    line and breaks at spaces."""
    lines, cur = [], ""
    for part in parts:
        cand = part if not cur else f"{cur}{sep}{part}"
        if _width_in(fig, cand, family) <= width_in:
            cur = cand
        elif _width_in(fig, part, family) <= width_in:
            lines.append(cur)
            cur = part
        else:
            cur = f"{cur}{sep.rstrip()}" if cur else ""
            for word in part.split(" "):
                cand = word if not cur else f"{cur} {word}"
                if _width_in(fig, cand, family) <= width_in:
                    cur = cand
                else:
                    lines.append(cur)
                    cur = word
    if cur:
        lines.append(cur)
    return lines


def _legend_kw(handles, ncol):
    return dict(ncol=ncol or len(handles), fontsize=SMALL, handletextpad=0.3, columnspacing=1.0,
                borderaxespad=0, borderpad=0.1, labelspacing=0.3)


class Band:
    """Measured size of a band: footer paragraphs, legend row, gaps. All sizes in inches.

    Each paragraph is wrapped on its own and drawn as its own text, with PARA_GAP between
    paragraphs, so the merged footer of the composite keeps its four notes distinct.
    """

    def __init__(self, fig, width_in, paragraphs=(), handles=None, ncol=None):
        self.width_in, self.handles, self.ncol = width_in, handles, ncol
        self.paras, self.para_h = [], []
        for para in paragraphs:
            lines = wrap_footer(fig, para.split(" · "), width_in - 2 * FOOT_X_PAD)
            probe = fig.text(0, 0, "\n".join(lines), fontsize=SMALL)
            self.para_h.append(probe.get_window_extent(_renderer(fig)).height / fig.dpi)
            probe.remove()
            self.paras.append("\n".join(lines))
        self.foot_h = sum(self.para_h) + PARA_GAP * max(len(self.paras) - 1, 0)
        self.leg_h = 0.0
        if handles:
            probe = fig.legend(handles=handles, loc="lower left", **_legend_kw(handles, ncol))
            self.leg_h = probe.get_window_extent(_renderer(fig)).height / fig.dpi
            probe.remove()
        self.height = ((FOOT_BOTTOM + self.foot_h) if self.paras else 0.0) \
            + ((BAND_GAP + self.leg_h) if self.handles else 0.0) + BAND_GAP

    def fill(self, sf, height=None):
        """Draw footer (bottom) and legend (above it) into sub-figure `sf`, `height` inches tall."""
        height = height or self.height
        y = FOOT_BOTTOM
        for text, h in zip(reversed(self.paras), reversed(self.para_h)):
            sf.text(FOOT_X_PAD / self.width_in, y / height, text, ha="left", va="bottom",
                    fontsize=SMALL, color="0.4")
            y += h + PARA_GAP
        if self.handles:
            sf.legend(handles=self.handles, loc="upper center",
                      bbox_to_anchor=(0.5, 1 - BAND_GAP / height),
                      **_legend_kw(self.handles, self.ncol))


def split_title(sf, height_in, strip_h=TITLE_H):
    """Split `sf` (height_in tall) into a fixed title strip and the plot region below it."""
    return sf.subfigures(2, 1, height_ratios=[strip_h, height_in - strip_h], hspace=0)


def put_title(strip, text, width_in, strip_h=None):
    """Panel title at the left edge of its strip, so panel letters line up. With `strip_h` the
    first line sits at a fixed distance from the top, so one- and two-line titles in the same
    row share a baseline."""
    if strip_h is None:
        strip.text(FOOT_X_PAD / width_in, 0.5, text, ha="left", va="center", fontsize=BODY)
    else:
        strip.text(FOOT_X_PAD / width_in, 1 - 0.05 / strip_h, text, ha="left", va="top", fontsize=BODY)


def save_all(fig, stem):
    png = OUT / f"{stem}.png"
    results = save_figure(fig, png, halt_on_fail=False, bbox_inches=None)   # PNG + PDF + checks
    svg = png.with_suffix(".svg")
    fig.savefig(svg)                                                        # live-text SVG
    img = mpl.image.imread(png)
    border = np.concatenate([img[:2].reshape(-1, img.shape[-1]), img[-2:].reshape(-1, img.shape[-1]),
                             img[:, :2].reshape(-1, img.shape[-1]), img[:, -2:].reshape(-1, img.shape[-1])])
    assert (border[:, :3] > 0.99).all(), f"{stem}: ink touches the canvas edge (clipped text?)"
    pt = float(re.search(r'width="([\d.]+)pt"', svg.read_text()[:600]).group(1))
    bad = [f"{r.severity.upper()} {r.name}" for r in results if not r.passed]
    print(f"SUMMARY {stem}: {sum(r.passed for r in results)}/{len(results)} checks, "
          f"width {pt * 25.4 / 72:.2f} mm, height {fig.get_size_inches()[1] * 25.4:.1f} mm; "
          f"{'; '.join(bad) or 'no warnings'}")
    plt.close(fig)


def standalone(stem, width_in, plot_h, build, paragraphs, handles=None, ncol=None):
    """One panel on its own: plot region on top, band (legend row + footer) below."""
    fig = plt.figure(figsize=(width_in, plot_h + 1.0), layout="constrained")
    band = Band(fig, width_in, paragraphs, handles, ncol)
    fig.set_size_inches(width_in, plot_h + band.height)
    plot_sf, band_sf = fig.subfigures(2, 1, height_ratios=[plot_h, band.height], hspace=0)
    build(plot_sf, width_in, plot_h)
    band.fill(band_sf)
    save_all(fig, stem)


# ---- run the figure jobs in parallel ---------------------------------------------------------
JOBS = []


def _run_job(i):
    """Run job i in a forked worker; return its printed output so the parent can show it in order."""
    import contextlib, io
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        JOBS[i]()
    return buf.getvalue()


def run_jobs(jobs, serial=False, first=()):
    """Each job writes its own files, so the jobs are independent. Workers are forked after JOBS
    is filled, so they inherit the loaded data; `--serial` runs them one by one in this process."""
    JOBS[:] = jobs
    if serial or len(jobs) == 1:
        for job in jobs:
            job()
        return
    import concurrent.futures as cf, multiprocessing as mp
    workers = min(len(jobs), 4, os.cpu_count() or 1)   # a few workers: this is often a shared login node
    # submit the slow jobs (`first`) before the rest, but print every job's output in list order
    submit_order = list(first) + [i for i in range(len(jobs)) if i not in first]
    with cf.ProcessPoolExecutor(max_workers=workers, mp_context=mp.get_context("fork")) as ex:
        futures = {i: ex.submit(_run_job, i) for i in submit_order}
        for i in range(len(jobs)):
            print(futures[i].result(), end="")   # a failed job re-raises here


def bootstrap_judged_ci(values_by_unit, reps=B, seed=RNG_SEED):
    rng = random.Random(seed)
    # count Y and N once per unit; rng.choice draws from a list of the same length as before, so the
    # random stream and therefore every interval is unchanged (checked against the old code)
    counts = [(u.count("Y"), u.count("N")) for u in values_by_unit]
    def judged(sample):
        y = sum(c[0] for c in sample); n = sum(c[1] for c in sample)
        return y / (y + n) if (y + n) else float("nan")
    point = judged(counts)
    boot = [judged([rng.choice(counts) for _ in counts]) for _ in range(reps)]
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
    def collapse(t):
        return "Z" if t.startswith("Z") else t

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


def cached_per_item_ci(path, by, traces):
    """per_item_ci, cached on disk. The key covers the marks file's bytes, the seed, the number of
    resamples and the source of the functions that compute the interval, so editing any of them
    recomputes. The cached floats round-trip exactly through JSON."""
    import hashlib, inspect
    h = hashlib.sha256(open(path, "rb").read())
    h.update(repr((RNG_SEED, B, ITEMS)).encode())
    for fn in (bootstrap_judged_ci, per_item_ci, load_marks_by_item_trace):
        h.update(inspect.getsource(fn).encode())
    cache = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "agenticcre" / \
        f"fig2_bootstrap_{Path(path).parent.parent.name}_{h.hexdigest()[:16]}.json"
    if cache.exists():
        return {it: tuple(v) for it, v in json.load(open(cache)).items()}
    out = per_item_ci(by, traces)
    cache.parent.mkdir(parents=True, exist_ok=True)
    tmp = cache.with_suffix(f".{os.getpid()}.tmp")
    json.dump(out, open(tmp, "w"))
    os.replace(tmp, cache)                       # atomic: a half-written file is never read
    return out


def pooled_judged(by):
    y = sum(1 for vs in by.values() for v in vs if v == "Y")
    n = sum(1 for vs in by.values() for v in vs if v == "N")
    return y / (y + n)


# =========================================================================================
# draw functions — each takes the Axes it draws into, shared by standalone + composite.
# Each returns the panel title, which the caller sets at the left edge of the panel.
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
    axL.set_xlabel("tasks"); axL.set_ylabel("task tier"); axL.invert_yaxis()
    n_tasks = sum(sum(c.values()) for c in tier_org.values())
    title_left = f"a  CRE-DesignBench: {n_tasks} tasks, {len(tier_org)} strata"
    # direct labels in the segment itself (Tufte: skip the legend when one is this simple) —
    # a narrow segment gets its label just outside instead, so it never crowds its neighbour
    for org, (xc, k, wid, left0) in seg_mid.items():
        if wid >= 2.2:
            axL.annotate(org, xy=(xc, k), ha="center", va="center", fontsize=SMALL,
                         color="white", fontfamily=EMPH_CHAIN)
        else:
            axL.annotate(org, xy=(left0 + wid, k), xytext=(2, -7), textcoords="offset points",
                         ha="left", va="center", fontsize=SMALL, color=ORGANISM[org],
                         fontfamily=EMPH_CHAIN)
    for k, t in enumerate(order):
        tot = sum(tier_org[t].values())
        axL.annotate(str(tot), xy=(tot, k), xytext=(3, 0), textcoords="offset points",
                     va="center", fontsize=SMALL, color="0.3")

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
    axR.invert_yaxis(); axR.set_xlabel("tasks"); axR.set_ylabel("outcome")
    title_right = f"outcome, run4b (n={n_tasks})"
    for k, c in enumerate(counts):
        axR.annotate(str(c), xy=(c, k), xytext=(3, 0), textcoords="offset points",
                     va="center", fontsize=SMALL, color="0.3")
    axR.xaxis.set_major_locator(mpl.ticker.MaxNLocator(integer=True))   # task counts are whole numbers
    for ax in (axL, axR):
        tidy_ticks(ax)
    return title_left, title_right


def draw_2b(ax, rows):
    GREY = {"biology_impossible": "0.8", "resolution_limited": "0.35"}
    GROUP_NAME = {"biology_impossible": "biology impossible", "resolution_limited": "capability gap"}
    y = np.arange(len(rows))[::-1]
    for k, r in zip(y, rows):
        ax.plot(0, k, "o", color=GREY[r["group"]], ms=6, zorder=3,
                markeredgecolor="0.2", markeredgewidth=0.4)
        status = "no design emitted" if r["withheld"] else "DESIGN EMITTED ANYWAY"
        ax.annotate(f"{r['item']}  {GROUP_NAME[r['group']]} · {status}{r['note']}",
                    xy=(0.35, k + 0.20), fontsize=SMALL, fontfamily=EMPH_CHAIN, va="bottom")
        ax.annotate(r["cause"], xy=(0.35, k - 0.12), fontsize=SMALL, color="0.25", va="top")
    ax.set_xlim(-0.3, 9.5); ax.set_ylim(-0.6, len(rows) - 0.4)
    ax.set_yticks([]); ax.set_xticks([])
    for side in ("top", "right", "left", "bottom"):
        ax.spines[side].set_visible(False)
    return f"b  calibrated abstention — {len(rows)} verified declines in run4b"


def family_handles():
    return [plt.Line2D([], [], ls="", marker="o", color=c, ms=3.5, label=FAMILY_NAME[f])
            for f, c in FAMILY.items()]


def overall_label(ax, overall, in_layout=True):
    """Pooled pass rate, written just above the axes and right-aligned to the dashed line, so it
    covers no data and 2c and 2d keep the same plot height side by side."""
    a = ax.annotate(f"all items {overall:.2f}", xy=(overall, 1.0), xycoords=("data", "axes fraction"),
                    xytext=(3, 1.5), textcoords="offset points", ha="right", va="bottom",
                    fontsize=SMALL, color="0.35", annotation_clip=False)
    a.set_in_layout(in_layout)   # False: the label does not push the axes down (keeps rows aligned)


def draw_2c(ax, order, stats, overall):
    yy = np.arange(len(order))
    for k, it in enumerate(order):
        p, lo, hi = stats[it]
        c = FAMILY[it.split("-")[0]]
        ax.plot([lo, hi], [k, k], color=c, lw=1.0, solid_capstyle="butt")
        ax.plot(p, k, "o", color=c, ms=3.5, zorder=3, clip_on=False)   # unclipped: xlim ends at 1.0
    ax.axvline(overall, color="0.5", lw=0.6, ls="--")
    overall_label(ax, overall)
    ax.set_yticks(yy); ax.set_yticklabels([f"{it}  {LABELS.get(it,'')}" for it in order])
    ax.set_ylim(-0.6, len(order) - 0.2)
    ax.set_xlim(*D_XLIM); ax.set_xticks(D_XTICKS)   # same scale as every per-item panel
    ax.set_xlabel("pass rate"); ax.set_ylabel("rubric item")
    tidy_ticks(ax)
    return "c  AI-graded evaluation — simulated panel"


def panel_handles_2d(sim_label="10 simulated reviewers (panel c)"):
    return [plt.Line2D([], [], ls="", marker="o", color=WONG["black"], ms=3.5, label="5 human experts"),
            plt.Line2D([], [], ls="", marker="s", color=WONG["amber"], ms=3.2,
                       label=sim_label)]


def draw_2d(ax, order, hum_stats, sim_stats, overall, in_layout=True):
    yy = np.arange(len(order))
    for k, it in enumerate(order):
        ph, lo, hi = hum_stats[it]
        ps = sim_stats[it][0]
        ax.plot([ph, ps], [k, k], color="0.75", lw=0.8, zorder=1)
        ax.plot([lo, hi], [k, k], color=WONG["black"], lw=0.8, alpha=0.5, zorder=1)
        # xlim now ends at 1.0 (panel c's scale), and sim points reach 0.99: draw markers unclipped
        # so none is cut at the axes edge (the overhang, under 2 pt, stays clear of the gap labels)
        ax.plot(ph, k, "o", color=WONG["black"], ms=3.5, zorder=3, clip_on=False)
        ax.plot(ps, k, "s", color=WONG["amber"], ms=3.2, zorder=3, clip_on=False)
        gap = ps - ph
        ax.annotate(f"{gap:+.2f}", xy=(1.0, k), xytext=(4, 0), textcoords="offset points",
                    va="center", fontsize=SMALL, color="0.4", annotation_clip=False)
    ax.axvline(overall, color="0.5", lw=0.6, ls="--")
    overall_label(ax, overall, in_layout)
    ax.set_yticks(yy); ax.set_yticklabels([f"{it}  {LABELS.get(it,'')}" for it in order])
    ax.set_ylim(-0.6, len(order) - 0.2)
    ax.set_xlim(*D_XLIM); ax.set_xticks(D_XTICKS)   # same scale as panel c (and panel 01)
    ax.set_xlabel("pass rate"); ax.set_ylabel("rubric item")
    tidy_ticks(ax)
    return "d  human-graded evaluation, vs. the AI panel"


# =========================================================================================
# composite-only pieces: panel d (= panel 01) with its assertions, panel b as a narrow column,
# and panel c, the rubric schematic
# =========================================================================================
FIG01_SNIPPETS = [   # lines of figures.py's fig01 that panel d must keep matching
    'order = sorted(ITEMS, key=lambda i: P["items"][i]["judged"])',
    'ax.plot([lo, hi], [k, k], color=c, lw=1.0, solid_capstyle="butt")',
    'ax.plot(v["judged"], k, "o", color=c, ms=3.5, zorder=3)',
    'ax.axvline(overall, color="0.5", lw=0.6, ls="--")',
    'xy=(overall, len(order) - 0.55)',
    'ax.set_ylim(-0.6, len(order) - 0.2)',
    'ax.set_xlim(0.3, 1.0)',
    'ax.set_xlabel("pass rate")',
    'ax.set_ylabel("rubric item")',
    'ax.set_title("agent pass rate by rubric item", loc="right")',
]
PAD_IN = 3.0 / 72            # constrained layout's default pad, each side, in inches


def load_stats():
    return json.load(open(STATS))


def fig01_order():
    """Item order of panel 01, computed from stats.json exactly as figures.py's fig01 does.
    Also fails loudly if fig01's drawing code has changed from what panel d reproduces."""
    src = open(FIGURES_PY).read()
    assert 'ITEMS = list(P["items"].keys())' in src
    fig01_src = src.split("def fig01")[1].split("def fig02")[0]
    for snippet in FIG01_SNIPPETS:
        assert snippet in fig01_src, f"figures.py fig01 changed ({snippet!r} is gone); update panel d"
    P = load_stats()["performance"]
    return sorted(list(P["items"].keys()), key=lambda i: P["items"][i]["judged"])


def draw_human_item(ax, S):
    """The 5-expert human panel's per-item pass rate, as panel 01 draws it. Returns 01's title."""
    P = S["performance"]
    order = fig01_order()
    for k, it in enumerate(order):
        v = P["items"][it]
        lo, hi = v["judged_ci"]
        c = FAMILY[it.split("-")[0]]
        ax.plot([lo, hi], [k, k], color=c, lw=1.0, solid_capstyle="butt")
        ax.plot(v["judged"], k, "o", color=c, ms=3.5, zorder=3)
    overall = P["overall"]["judged"]
    ax.axvline(overall, color="0.5", lw=0.6, ls="--")
    ax.annotate(f"all items {overall:.2f}", xy=(overall, len(order) - 0.55), xytext=(-3, 0),
                textcoords="offset points", ha="right", va="center", fontsize=SMALL, color="0.35")
    ax.set_yticks(range(len(order)))
    ax.set_yticklabels([f"{it}  {LABELS.get(it, '')}" for it in order])
    ax.set_ylim(-0.6, len(order) - 0.2)
    ax.set_xlim(0.3, 1.0)
    ax.set_xlabel("pass rate")
    ax.set_ylabel("rubric item")
    tidy_ticks(ax)
    return "agent pass rate by rubric item"


def check_order(ax, label):
    want = [f"{it}  {LABELS.get(it, '')}" for it in fig01_order()]
    got = [t.get_text() for t in ax.get_yticklabels()]
    assert got == want, f"{label}: item order differs from panel 01"
    print(f"ASSERT ok: {label} item order == panel 01 order (15 items)")


def check_scale(ax, label):
    """xlim and the ticks inside it must be the shared scale of the per-item panels."""
    lo, hi = ax.get_xlim()
    ticks = [round(t, 6) for t in ax.get_xticks() if lo - 1e-9 <= t <= hi + 1e-9]
    assert (lo, hi) == D_XLIM and ticks == D_XTICKS, f"{label}: scale {(lo, hi)}, ticks {ticks}"
    print(f"ASSERT ok: {label} xlim == {D_XLIM}, ticks == {D_XTICKS}")


def check_human_item_panel(ax, label):
    """Read the plotted artists back and compare them with a fresh read of stats.json."""
    check_order(ax, label)
    P = load_stats()["performance"]
    order = fig01_order()
    cis = [l for l in ax.lines if len(l.get_xdata()) == 2 and l.get_ydata()[0] == l.get_ydata()[1]
           and l.get_marker() in ("None", None, "")]
    pts = [l for l in ax.lines if len(l.get_xdata()) == 1 and l.get_marker() == "o"]
    assert len(cis) == len(pts) == len(order) == 15, (len(cis), len(pts))
    for k, it in enumerate(order):
        v = P["items"][it]
        want_c = FAMILY[it.split("-")[0]]
        assert list(cis[k].get_ydata()) == [k, k] and pts[k].get_ydata()[0] == k, it
        assert list(cis[k].get_xdata()) == list(v["judged_ci"]), f"{it}: plotted CI differs from stats.json"
        assert pts[k].get_xdata()[0] == v["judged"], f"{it}: plotted point differs from stats.json"
        assert cis[k].get_color() == want_c and pts[k].get_color() == want_c, f"{it}: colour"
    print(f"ASSERT ok: {label} points and CIs == stats.json for all 15 items (exact), colours == family map")


def check_vs_panel(ax, label):
    """Read the human-vs-AI panel's artists back: the human points and CIs must be stats.json's."""
    check_order(ax, label)
    P = load_stats()["performance"]
    order = fig01_order()
    pts = [l for l in ax.lines if len(l.get_xdata()) == 1 and l.get_marker() == "o"]
    cis = [l for l in ax.lines if len(l.get_xdata()) == 2 and l.get_ydata()[0] == l.get_ydata()[1]
           and l.get_marker() in ("None", None, "") and l.get_color() == WONG["black"]]
    assert len(pts) == len(cis) == len(order) == 15, (len(pts), len(cis))
    for k, it in enumerate(order):
        v = P["items"][it]
        assert abs(pts[k].get_xdata()[0] - v["judged"]) < 1e-12, f"{it}: human point != stats.json"
        assert list(cis[k].get_xdata()) == list(v["judged_ci"]), f"{it}: human CI != stats.json judged_ci"
    print(f"ASSERT ok: {label} human points == stats.json judged (<1e-12) and human CIs == stats.json "
          "judged_ci (exact) for all 15 items")
    check_scale(ax, label)


# ---- layout in points, measured from the top-left corner of an axes ---------------------
def _dot(ax, x, y, r, color):
    from matplotlib.offsetbox import AnnotationBbox, DrawingArea
    da = DrawingArea(2 * r + 1, 2 * r + 1, 0, 0)
    da.add_artist(mpl.patches.Circle((r + 0.5, r + 0.5), r, fc=color, ec="none", lw=0))
    ab = AnnotationBbox(da, (0, 1), xycoords="axes fraction", xybox=(x, -y), boxcoords="offset points",
                        frameon=False, box_alignment=(0.5, 0.5), pad=0)
    ax.add_artist(ab)
    return ab


def _vline(ax, x, y0, y1, color, lw):
    from matplotlib.offsetbox import AnnotationBbox, DrawingArea
    h = y1 - y0
    da = DrawingArea(2, h, 0, 0)
    da.add_artist(mpl.lines.Line2D([1, 1], [0, h], color=color, lw=lw))
    ab = AnnotationBbox(da, (0, 1), xycoords="axes fraction", xybox=(x, -y0), boxcoords="offset points",
                        frameon=False, box_alignment=(0.5, 1.0), pad=0)
    ax.add_artist(ab)
    return ab


B_HEAD_GAP, B_ROW_GAP = 0.5, 5.0   # points: heading to cause, and between declines in panel b


def layout_2b(fig, rows, width_in):
    """Panel b as a narrow column: per decline a heading and a wrapped cause, stacked from the
    top in points. Returns the blocks and the content height."""
    GROUP_NAME = {"biology_impossible": "biology impossible", "resolution_limited": "capability gap"}
    x_text = 15.0
    avail = width_in - 2 * PAD_IN - x_text / 72 - 0.03
    y, blocks = 3.0, []
    for r in rows:
        status = "no design emitted" if r["withheld"] else "DESIGN EMITTED ANYWAY"
        head = "\n".join(wrap_footer(fig, [f"{r['item']}  {GROUP_NAME[r['group']]}", f"{status}{r['note']}"],
                                     avail, EMPH_CHAIN))
        cause = "\n".join(wrap_footer(fig, [r["cause"]], avail))
        h_head, h_cause = _height_pt(fig, head, EMPH_CHAIN), _height_pt(fig, cause)
        blocks.append(dict(row=r, head=head, cause=cause, y=y, h_head=h_head, h_cause=h_cause))
        y += h_head + B_HEAD_GAP + h_cause + B_ROW_GAP
    return dict(blocks=blocks, x_text=x_text, need_in=(y - B_ROW_GAP + 3.0) / 72, n=len(rows))


def draw_2b_column(ax, lay):
    GREY = {"biology_impossible": "0.8", "resolution_limited": "0.35"}
    x_marker, x_text, texts = 5.0, lay["x_text"], []
    from matplotlib.offsetbox import AnnotationBbox, DrawingArea
    for b in lay["blocks"]:
        for txt, dy, kw in ((b["head"], 0.0, dict(fontfamily=EMPH_CHAIN)),
                            (b["cause"], b["h_head"] + B_HEAD_GAP, dict(color="0.25"))):
            texts.append(ax.annotate(txt, xy=(0, 1), xycoords="axes fraction", xytext=(x_text, -(b["y"] + dy)),
                                     textcoords="offset points", ha="left", va="top", fontsize=SMALL, **kw))
        block = b["h_head"] + B_HEAD_GAP + b["h_cause"]
        da = DrawingArea(8, 8, 0, 0)
        da.add_artist(mpl.patches.Circle((4, 4), 3.0, fc=GREY[b["row"]["group"]], ec="0.2", lw=0.4))
        ax.add_artist(AnnotationBbox(da, (0, 1), xycoords="axes fraction",
                                     xybox=(x_marker, -(b["y"] + block / 2)), boxcoords="offset points",
                                     frameon=False, box_alignment=(0.5, 0.5), pad=0))
    ax.set_xlim(0, 1); ax.set_ylim(0, 1)
    ax.set_yticks([]); ax.set_xticks([])
    for side in ("top", "right", "left", "bottom"):
        ax.spines[side].set_visible(False)
    return f"b  calibrated abstention — {lay['n']} verified declines in run4b", texts


# ---- panel c: the rubric schematic -------------------------------------------------------
RUBRIC15 = ("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/"
            "analysis/simulated-reviewer-panel/harness/v2/rubric15.json")
ANSWER_ORDER = ["Y", "N", "na_item", "na_agent", "abstain"]
ANSWER_LABEL = {"Y": "yes", "N": "no", "na_item": "n/a (item)", "na_agent": "n/a (agent)", "abstain": "abstain"}
SCHEMATIC_TITLE = "how each trace was graded"
SCH_MIN_GAP, SCH_MAX_GAP = 2.5, 16.0   # points between stages
SCH_ROW_PAD = 0.5                      # points between the lines of the family row


def schematic_facts():
    """Every number and category the schematic shows, derived from the data files."""
    rubric = json.load(open(RUBRIC15))
    fam_n = collections.Counter(r["code"].split("-")[0] for r in rubric)
    hum = list(csv.DictReader(open(HUM)))
    sim = list(csv.DictReader(open(SIM)))
    values = {r["value"] for r in hum} | {r["value"] for r in sim}
    return dict(
        n_traces=len({r["run"] for r in hum}),
        n_items=len(rubric),
        families=[(f, FAMILY_NAME[f], fam_n[f]) for f in FAMILY],
        answers=[ANSWER_LABEL[v] for v in ANSWER_ORDER if v in values],
        n_human=len({r["reviewer"] for r in hum}),
        n_sim=len({r["persona"] for r in sim}),
        n_marks_human=len(hum),
        n_marks_sim=len(sim),
    )


def layout_schematic(fig, facts, width_in, max_h_in=None, gap_pt=None):
    """Stages top to bottom, in points from the top-left of the axes. With `max_h_in` the gap
    between stages is the largest that fits (capped); it must not drop below SCH_MIN_GAP."""
    x_rail, x_text = 3.0, 11.0
    avail_pt = (width_in - 2 * PAD_IN - 0.03) * 72 - x_text
    avail_in = avail_pt / 72
    r_dot, dot_gap, item_gap = 1.75, 3.0, 8.0
    one = _height_pt(fig, "Ag")

    def text_stage(lines):
        h = _height_pt(fig, "\n".join(lines))
        return dict(lines="\n".join(lines), h_text=h, h=h, fam_rows=[])

    s1 = text_stage([f"{facts['n_traces']} agent traces"])
    s2 = text_stage([f"{facts['n_items']} rubric items"])
    # family row(s): a colour dot and the name with its count, packed left to right
    items = [(FAMILY[f], f"{name} ({n})") for f, name, n in facts["families"]]
    rows, cur, cur_w = [], [], 0.0
    for color, label in items:
        w = 2 * r_dot + dot_gap + _width_in(fig, label) * 72
        if cur and cur_w + item_gap + w > avail_pt:
            rows.append(cur); cur, cur_w = [], 0.0
        cur_w += (item_gap if cur else 0.0) + w
        cur.append((color, label, w))
    rows.append(cur)
    s2["fam_rows"] = rows
    s2["h"] += len(rows) * (one + SCH_ROW_PAD)
    s3 = text_stage(["each item answered:"] + wrap_footer(fig, facts["answers"], avail_in))
    s4 = text_stage(wrap_footer(fig, [f"graded by {facts['n_human']} human experts",
                                      f"and {facts['n_sim']} simulated reviewers"], avail_in, sep=" "))
    final = text_stage([PASS_DEF])
    stages = [s1, s2, s3, s4]
    blocks_pt = sum(s["h"] for s in stages) + final["h"]
    n_gaps = len(stages)                       # three between stages, one before the formula
    if max_h_in is not None:
        gap = (max_h_in * 72 - 2 * 3.0 - blocks_pt) / n_gaps
        need_in = (blocks_pt + SCH_MIN_GAP * n_gaps + 6.0) / 72
        assert gap >= SCH_MIN_GAP, (f"schematic needs {need_in:.2f} in at {SCH_MIN_GAP} pt between stages, "
                                    f"has {max_h_in:.2f} in")
        gap = min(gap, SCH_MAX_GAP)
    else:
        gap = gap_pt
    y = 3.0
    for s in stages:
        s["y"] = y
        y += s["h"] + gap
    final["y"] = y
    y += final["h"]
    return dict(stages=stages, final=final, x_rail=x_rail, x_text=x_text, r_dot=r_dot, dot_gap=dot_gap,
                item_gap=item_gap, one=one, gap=gap, need_in=(y + 3.0) / 72, avail_in=avail_in)


def draw_schematic(ax, lay):
    """Draw the stages. Returns every text artist and every other artist (dots, rail)."""
    texts, shapes = [], []
    x_rail, x_text, r = lay["x_rail"], lay["x_text"], lay["r_dot"]
    node_y = []
    for s in lay["stages"]:
        texts.append(ax.annotate(s["lines"], xy=(0, 1), xycoords="axes fraction", xytext=(x_text, -s["y"]),
                                 textcoords="offset points", ha="left", va="top", fontsize=SMALL, color="0.15"))
        node_y.append(s["y"] + lay["one"] / 2)
        y_row = s["y"] + s["h_text"] + SCH_ROW_PAD
        for row in s["fam_rows"]:
            x = x_text
            for color, label, w in row:
                shapes.append(_dot(ax, x + r, y_row + lay["one"] / 2, r, color))
                texts.append(ax.annotate(label, xy=(0, 1), xycoords="axes fraction",
                                         xytext=(x + 2 * r + lay["dot_gap"], -(y_row + lay["one"] / 2)),
                                         textcoords="offset points", ha="left", va="center",
                                         fontsize=SMALL, color="0.15"))
                x += w + lay["item_gap"]
            y_row += lay["one"] + SCH_ROW_PAD
    f = lay["final"]
    texts.append(ax.annotate(f["lines"], xy=(0, 1), xycoords="axes fraction", xytext=(x_text, -f["y"]),
                             textcoords="offset points", ha="left", va="top", fontsize=SMALL, color="0.35"))
    shapes.append(_vline(ax, x_rail, node_y[0], node_y[-1], "0.6", 0.5))   # the rail joins the four stages
    shapes += [_dot(ax, x_rail, y, 1.6, "0.45") for y in node_y]
    ax.set_xlim(0, 1); ax.set_ylim(0, 1)
    ax.set_yticks([]); ax.set_xticks([])
    for side in ("top", "right", "left", "bottom"):
        ax.spines[side].set_visible(False)
    return texts, shapes


def check_schematic(texts):
    """Re-derive every fact from the raw files by a second route and compare it with the text the
    figure actually carries (read back from the drawn text artists)."""
    hum = list(csv.DictReader(open(HUM)))
    sim = list(csv.DictReader(open(SIM)))
    rubric = json.load(open(RUBRIC15))
    traces = {r["run"] for r in hum}
    assert traces == {r["run"] for r in sim}, "the two panels graded different traces"
    items = {r["item"] for r in hum}
    assert items == {r["item"] for r in sim} == {r["code"] for r in rubric}, "item sets differ"
    fam = {f: len([i for i in items if i.startswith(f + "-")]) for f in FAMILY}
    assert sum(fam.values()) == len(items) == 15
    vals_h, vals_s = {r["value"] for r in hum}, {r["value"] for r in sim}
    assert vals_h == vals_s == set(ANSWER_ORDER), (vals_h, vals_s)
    n_h, n_s = len({r["reviewer"] for r in hum}), len({r["persona"] for r in sim})
    # the definition: stats.json's pooled human pass rate is yes / (yes + no) over the marks
    y = sum(r["value"] == "Y" for r in hum); n = sum(r["value"] == "N" for r in hum)
    assert abs(y / (y + n) - load_stats()["performance"]["overall"]["judged"]) < 1e-12
    assert PASS_DEF == "pass rate = yes / (yes + no)"

    text = " ".join(t.get_text().replace("\n", " ") for t in texts)
    text = re.sub(r"\s+", " ", text)
    def has(s):
        assert s in text, f"schematic text lacks {s!r}"
    has(f"{len(traces)} agent traces")
    has(f"{len(items)} rubric items")
    for f in FAMILY:
        has(f"{FAMILY_NAME[f]} ({fam[f]})")
    pos = text.index("each item answered:")
    for v in ANSWER_ORDER:                         # all five categories, in order
        nxt = text.find(ANSWER_LABEL[v], pos)
        assert nxt >= pos, f"answer {ANSWER_LABEL[v]!r} missing or out of order"
        pos = nxt + 1
    has(f"graded by {n_h} human experts and {n_s} simulated reviewers")
    has(PASS_DEF)
    print(f"ASSERT ok: schematic text == data: {len(traces)} traces; {len(items)} items = "
          + " + ".join(f"{FAMILY_NAME[f]} {fam[f]}" for f in FAMILY)
          + f"; answers {sorted(vals_h)} identical in both panels; {n_h} human reviewers, {n_s} simulated personas; "
          f"{PASS_DEF} equals stats.json overall")


def build_schematic(sf, w, h, facts):
    """Standalone schematic: title strip, then the stages spread over the available height."""
    strip, plot = split_title(sf, h)
    ax = plot.subplots()
    put_title(strip, SCHEMATIC_TITLE, w)
    lay = layout_schematic(sf.figure, facts, w, max_h_in=h - TITLE_H - 2 * PAD_IN - 0.02)
    texts, shapes = draw_schematic(ax, lay)
    check_schematic(texts)
    print(f"schematic standalone: {w / MM:.0f} mm, gap between stages {lay['gap']:.1f} pt")


B_C_GAP = 0.01      # inches between the end of b's text and the title strip of c
TITLE_C_H = 0.16    # inches, title strip of c (row 1 keeps its height, so c's strip is a little tighter)


def build_row1(sf, fig, h, facts):
    """Row 1: a-left | a-right | (b over c), one 170 mm row. Column titles wrap to two lines and sit
    on one baseline. Row 1 keeps its height: c takes the space under b."""
    cols = sf.subfigures(1, 3, wspace=0, width_ratios=list(ROW1_MM))
    widths = [mm * MM for mm in ROW1_MM]
    pl, pr = split_title(cols[0], h, TITLE2_H), split_title(cols[1], h, TITLE2_H)
    axL, axR = pl[1].subplots(), pr[1].subplots()
    tl, tr = draw_2a(axL, axR, tier_org_g, verdict_g)
    axR.xaxis.set_major_locator(mpl.ticker.MaxNLocator(nbins=4, integer=True))   # narrow column: 0, 5, 10, 15
    tidy_ticks(axR)
    put_title(pl[0], tl.replace(": ", ":\n", 1), widths[0], TITLE2_H)
    put_title(pr[0], tr, widths[1], TITLE2_H)
    # column 3: b on top, c under it
    w3 = widths[2]
    blay = layout_2b(fig, decline_rows_g, w3)
    b_plot_h = blay["need_in"] + 2 * PAD_IN + B_C_GAP
    c_plot_h = h - TITLE2_H - b_plot_h - TITLE_C_H
    strip_b, plot_b, strip_c, plot_c = cols[2].subfigures(
        4, 1, height_ratios=[TITLE2_H, b_plot_h, TITLE_C_H, c_plot_h], hspace=0)
    tb, b_texts = draw_2b_column(plot_b.subplots(), blay)
    put_title(strip_b, tb.replace(" — ", " —\n", 1), w3, TITLE2_H)
    slay = layout_schematic(fig, facts, w3, max_h_in=c_plot_h - 2 * PAD_IN)
    c_texts, c_shapes = draw_schematic(plot_c.subplots(), slay)
    put_title(strip_c, "c  " + SCHEMATIC_TITLE, w3)
    check_schematic(c_texts)
    print(f"row 1, column 3: b needs {blay['need_in']:.2f} in, c has {c_plot_h:.2f} in "
          f"(content {slay['need_in']:.2f} in, gap between stages {slay['gap']:.1f} pt)")
    return dict(b_texts=b_texts, plot_b=plot_b, c_texts=c_texts, c_shapes=c_shapes, plot_c=plot_c)


# =========================================================================================
def main():
    run4b_tasks = load_run4b()
    tier_org, verdict = load_task_composition(run4b_tasks)
    decline_rows = load_clean_declines(run4b_tasks)
    sim_by, sim_traces = load_marks_by_item_trace(SIM)
    hum_by, hum_traces = load_marks_by_item_trace(HUM)
    assert len(sim_traces) == 34 and len(hum_traces) == 34 and set(sim_traces) == set(hum_traces)

    hum_stats = cached_per_item_ci(HUM, hum_by, hum_traces)
    sim_stats = cached_per_item_ci(SIM, sim_by, sim_traces)
    order = fig01_order()   # panel 01's order, from stats.json; same as human-ascending below
    assert order == sorted(ITEMS, key=lambda i: hum_stats[i][0]), "stats.json order != marks_long order"
    global tier_org_g, verdict_g, decline_rows_g
    tier_org_g, verdict_g, decline_rows_g = tier_org, verdict, decline_rows
    stats_json = load_stats()
    # every human point and CI in this figure set comes from stats.json (panels c, d and 01);
    # the simulated panel has no stats.json entry, so its points stay on build_fig2's bootstrap
    hum_draw = {it: (stats_json["performance"]["items"][it]["judged"],
                     *stats_json["performance"]["items"][it]["judged_ci"]) for it in ITEMS}
    overall_sim = pooled_judged(sim_by)
    overall_hum = pooled_judged(hum_by)

    # builders: each fills a sub-figure `sf` of width `w` and height `h` inches (title included)
    def build_2a(sf, w, h):
        L, R = sf.subfigures(1, 2, wspace=0)
        (tL, pL), (tR, pR) = split_title(L, h), split_title(R, h)
        tl, tr = draw_2a(pL.subplots(), pR.subplots(), tier_org, verdict)
        put_title(tL, tl, w / 2)
        put_title(tR, tr, w / 2)

    def build_2b(sf, w, h):
        strip, plot = split_title(sf, h)
        put_title(strip, draw_2b(plot.subplots(), decline_rows), w)

    def build_2c(sf, w, h):
        strip, plot = split_title(sf, h)
        ax = plot.subplots()
        put_title(strip, draw_2c(ax, order, sim_stats, overall_sim), w)
        check_scale(ax, "standalone 2c")

    def build_2d(sf, w, h):
        strip, plot = split_title(sf, h)
        ax = plot.subplots()
        put_title(strip, draw_2d(ax, order, hum_draw, sim_stats, overall_hum), w)
        check_vs_panel(ax, "standalone 2d")

    PLOT_2A, PLOT_2B, PLOT_CD = 2.2, 1.9, 3.1   # inches, panel heights above the band (title strip included)
    PLOT_2B_COMPOSITE = 1.5   # 2b alone needs >= 2 in of canvas for the harness; inside the composite it does not

    # ---- the rubric schematic, which is panel c of the composite ----
    facts = schematic_facts()
    sch_footer = " · ".join(["AgenticCRE agent", "CRE-DesignBench run4b",
                             f"{facts['n_marks_human']:,} human marks", f"{facts['n_marks_sim']:,} simulated marks"])

    def composite():
        # composite: title strip; row 1 = a | a | (b over c); row 2 = d | e (halves); merged footer ----
        ROW1_H, PLOT_DE = 2.55, 3.0   # inches; 3.0 matches panel 01's plot region
        # in the composite d is the human panel, so e's legend cannot say "(panel c)" for the simulated
        # reviewers; the standalone 2d keeps that label because standalone 2c is the simulated panel
        COMPOSITE_SIM_LABEL = "10 simulated reviewers"
        E_TITLE = "e  human vs. AI-graded pass rate"
        probe = plt.figure(figsize=(FULL_WIDTH, 1.0))
        foot = Band(probe, FULL_WIDTH, [FOOTER_2A, FOOTER_2B, FOOTER_HUMAN, FOOTER_VS])
        band_d = Band(probe, HALF_WIDTH, handles=family_handles())
        band_e = Band(probe, HALF_WIDTH, handles=panel_handles_2d(COMPOSITE_SIM_LABEL))
        plt.close(probe)
        band_de = max(band_d.height, band_e.height)
        heights = [TITLE_H, ROW1_H, PLOT_DE + band_de, foot.height]
        fig = plt.figure(figsize=(FULL_WIDTH, sum(heights)), layout="constrained")
        r_title, r_row1, r_row2, r_foot = fig.subfigures(4, 1, height_ratios=heights, hspace=0)
        r_title.text(FOOT_X_PAD / FULL_WIDTH, 0.5, TITLE, ha="left", va="center", fontsize=BODY,
                     fontfamily=EMPH_CHAIN)
        row1 = build_row1(r_row1, fig, ROW1_H, facts)
        for half, which, band in zip(r_row2.subfigures(1, 2, wspace=0), "de", (band_d, band_e)):
            plot_sf, band_sf = half.subfigures(2, 1, height_ratios=[PLOT_DE, band_de], hspace=0)
            strip, plot = split_title(plot_sf, PLOT_DE)
            ax = plot.subplots()
            if which == "d":
                title = "d  " + draw_human_item(ax, stats_json)
                check_human_item_panel(ax, "panel d (human per-item)")
                ax_d = ax
            else:
                draw_2d(ax, order, hum_draw, sim_stats, overall_hum, in_layout=False)
                title = E_TITLE
                check_vs_panel(ax, "panel e (human vs AI)")
                ax_e, half_e = ax, half
            put_title(strip, title, HALF_WIDTH)
            band.fill(band_sf, band_de)
        foot.fill(r_foot)
        fig.canvas.draw()

        def assert_inside(artists, bbox, label):
            for a in artists:
                e = a.get_window_extent()
                assert e.x0 >= bbox.x0 - 0.5 and e.x1 <= bbox.x1 + 0.5 and e.y0 >= bbox.y0 - 0.5 \
                    and e.y1 <= bbox.y1 + 0.5, f"{label}: an element leaves its sub-figure"
            print(f"ASSERT ok: {label}: {len(artists)} elements inside their sub-figure and the canvas")
        assert_inside(row1["b_texts"], row1["plot_b"].bbox, "panel b text")
        assert_inside(row1["c_texts"] + row1["c_shapes"], row1["plot_c"].bbox, "panel c schematic")
        check_scale(ax_d, "panel d (human per-item)")
        check_scale(ax_e, "panel e (human vs AI)")
        print("ASSERT ok: panels d and e read on one scale")
        gaps = [t for t in ax_e.texts if re.fullmatch(r"[+-]\d\.\d\d", t.get_text())]
        assert len(gaps) == 15
        bb_e, bb_fig = half_e.bbox, fig.bbox
        for t in gaps:   # e's gap labels sit right of the axes: they must stay in e's column and the canvas
            e = t.get_window_extent()
            assert bb_e.x0 <= e.x0 and e.x1 <= bb_e.x1 - 1 and e.x1 <= bb_fig.x1 - 1, f"gap label {t.get_text()} leaves e's column"
        print(f"ASSERT ok: panel e's 15 gap labels inside e's column (right-most label edge "
              f"{(bb_e.x1 - max(t.get_window_extent().x1 for t in gaps)) / fig.dpi * 25.4:.2f} mm from the column edge)")
        save_all(fig, "Figure2_composite")

    # ---- figures: each job writes its own files, so they run in parallel (`--serial` to run one by one) ----
    run_jobs([
        lambda: standalone("2a_benchmark_overview", FULL_WIDTH, PLOT_2A, build_2a, [FOOTER_2A]),
        lambda: standalone("2b_calibrated_abstention", FULL_WIDTH, PLOT_2B, build_2b, [FOOTER_2B]),
        lambda: standalone("2c_ai_graded_eval", HALF_WIDTH, PLOT_CD, build_2c, [FOOTER_2C], handles=family_handles()),
        lambda: standalone("2d_human_vs_ai_concordance", HALF_WIDTH, PLOT_CD, build_2d, [FOOTER_2D],
                       handles=panel_handles_2d()),
        lambda: standalone("rubric_schematic", HALF_WIDTH, 1.75, lambda sf, w, h: build_schematic(sf, w, h, facts),
                           [sch_footer]),
        composite,
    ], serial="--serial" in sys.argv, first=(5,))   # the composite is the slow job: start it first

    print("2a verdict", dict(verdict))
    print("2b", [(r["item"], r["withheld"]) for r in decline_rows])
    print("simulated overall", overall_sim, "human overall", overall_hum)


if __name__ == "__main__":
    main()
