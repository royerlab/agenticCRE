"""Render the manuscript-width notochord plate with the FASTA and labeled atlas attached.

The editable legend is notochord-report-caption.tex next to this script.
"""

import argparse
import io
import json
from pathlib import Path

import fitz
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
import numpy as np

from atlas import MISSING_COLOR, TARGET_COLOR, draw_heatmap, draw_key, load_atlas, write_atlas
from run_data import load_cached_run, write_fasta

HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs"
WIDTH, HEIGHT = 165.9, 146.0  # mm, at final manuscript size
INK, SECONDARY, RULE = "#282828", "#50565b", "#aab2b8"
BLUE, ORANGE = "#0072B2", "#b44e00"
FLOOR_COLOR = "#604485"
LABELS = {
    "ISM_random_seed_42": "Random 42",
    "ISM_NOTO16_C02_noto_v2": "C02 noto v2",
    "ISM_NOTO16_C03_foxa2": "C03 foxa2",
    "ISM_NOTO16_C01_tbxta": "C01 tbxta",
    "ISM_random_seed_1337": "Random 1337",
}
SHORT = ["42", "C02", "C03", "C01", "1337"]


def style():
    plt.rcParams.update({
        "font.family": ["Avenir Light", "Arial"], "font.size": 6, "text.color": INK,
        "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK,
        "axes.edgecolor": INK, "axes.linewidth": 0.5, "xtick.major.width": 0.45,
        "ytick.major.width": 0.45, "xtick.major.size": 2, "ytick.major.size": 2,
        "pdf.fonttype": 42, "axes.unicode_minus": False, "savefig.bbox": None,
    })


def label(fig, x, y, text, **kwargs):
    return fig.text(x / WIDTH, 1 - y / HEIGHT, text, **{"va": "top", **kwargs})


def panel(fig, letter, x, y):
    label(fig, x, y, letter, fontsize=8)


def axes(fig, x, y, width, height):
    return fig.add_axes([x / WIDTH, 1 - (y + height) / HEIGHT, width / WIDTH, height / HEIGHT])


def rule(fig, x1, x2, y, color=RULE):
    fig.add_artist(Line2D([x1 / WIDTH, x2 / WIDTH], [1 - y / HEIGHT] * 2,
                          transform=fig.transFigure, linewidth=0.45, color=color))


def request(fig, run):
    panel(fig, "a", 2, 2.2)
    label(fig, 7, 2.6, "Prompt: “" + run["prompt_excerpt"] + "”", fontfamily="Avenir")
    segments = [
        (7, 22, "Enhancer (200 bp)", BLUE, "#e6f2f8"),
        (30, 27, "Mouse beta-globin minP", RULE, "white"),
        (58, 20, "mNeonGreen", RULE, "white"),
        (79, 18, "SV40 poly(A)", RULE, "white"),
    ]
    for current, following in zip(segments, segments[1:]):
        rule(fig, current[0] + current[1], following[0], 10)
    for left, width, name, edge, fill in segments:
        fig.add_artist(Rectangle((left / WIDTH, 1 - 11.9 / HEIGHT), width / WIDTH, 3.8 / HEIGHT,
                                 transform=fig.transFigure, edgecolor=edge, facecolor=fill, lw=0.55))
        label(fig, left + width / 2, 10, name, va="center", ha="center")
    label(fig, 102, 10, "DanioDecima (Zebrahub)", va="center")


def scatter(fig, run):
    panel(fig, "b", 2, 20.4)
    ax = axes(fig, 16.5, 23.8, 57.5, 30.7)
    ax.spines[["right", "top"]].set_visible(False)
    for source, desc, color, marker in [("endogenous", "Endogenous", SECONDARY, "o"),
                                        ("ism", "Optimized", BLUE, "D")]:
        rows = [r for r in run["rows"] if r["source"] == source]
        ax.scatter([r["target_mean"] for r in rows], [r["log_gap"] for r in rows],
                   s=13, marker=marker, label=desc, facecolor=color if source == "ism" else "white",
                   edgecolor=color, linewidth=0.65)
    # Label the five distinct inserts; starts 42 and 777 have the same DNA.
    callouts = {
        "ISM_random_seed_42": ("Random 42", (3, 8), "center"),
        "ISM_NOTO16_C02_noto_v2": ("C02 v2", (-13, 7), "right"),
        "ISM_NOTO16_C03_foxa2": ("C03", (-14, 0), "right"),
        "ISM_NOTO16_C01_tbxta": ("C01", (-9, -2), "right"),
        "ISM_random_seed_1337": ("Random 1337", (3, -10), "center"),
    }
    for row in run["designs"]:
        name, offset, align = callouts[row["id"]]
        ax.annotate(name, (row["target_mean"], row["log_gap"]), xytext=offset,
                    textcoords="offset points", ha=align, va="center", color=BLUE,
                    arrowprops=dict(arrowstyle="-", color=BLUE, lw=0.45, shrinkA=1, shrinkB=3))
    ax.set(xlim=(0, 1.25), ylim=(0, 1.66), xticks=[0, 0.3, 0.6, 0.9, 1.2],
           yticks=[0, 0.5, 1, 1.5], xlabel="Predicted notochord activity", ylabel="Specificity (log gap)")
    ax.legend(loc="lower right", frameon=False, handletextpad=0.3, borderpad=0.15)


def ranking(fig, designs):
    panel(fig, "c", 82.5, 20.4)
    xs = [87.5, 121, 139, 162]
    for j, (x, title) in enumerate(zip(xs, ["Design", "Activity", "Log gap", "Floor plate / target"])):
        label(fig, x, 21.0, title, ha="left" if j == 0 else "right", fontfamily="Avenir")
    rule(fig, xs[0], xs[-1], 25.0)
    for i, row in enumerate(designs):
        ratio = row["offtargets"]["floor plate"] / row["target_mean"]
        entries = [LABELS[row["id"]], f'{row["target_mean"]:.3f}',
                   f'{row["log_gap"]:.3f}', f"{100 * ratio:.1f}%"]
        for j, (x, value) in enumerate(zip(xs, entries)):
            label(fig, x, 27.3 + 5.9 * i, value, ha="left" if j == 0 else "right",
                  color=ORANGE if j == 3 and not row["passes_50pct"] else INK)


def zebrahub(fig, designs):
    panel(fig, "d", 2, 65.5)
    label(fig, 34, 66.0, "Zebrahub · 16 hpf", fontfamily="Avenir")
    ordered = sorted(designs[0]["offtargets"], key=designs[0]["offtargets"].get, reverse=True)
    values = np.array([[r["target_mean"] for r in designs]] +
                      [[r["offtargets"][cell] for r in designs] for cell in ordered])
    ax = axes(fig, 34, 74.4, 40, 56.0)
    image = ax.imshow(values, cmap="magma", norm=Normalize(0, 1.2), aspect="auto",
                      interpolation="nearest")
    ax.set_yticks(range(len(ordered) + 1), ["notochord"] + ordered)
    ax.get_yticklabels()[0].set_color(TARGET_COLOR)
    ax.get_yticklabels()[1 + ordered.index("floor plate")].set_color(FLOOR_COLOR)
    ax.set_xticks(range(len(designs)), SHORT)
    ax.tick_params(axis="x", top=True, labeltop=True, bottom=False, labelbottom=False, length=0, pad=1)
    ax.tick_params(axis="y", length=0, pad=2)
    ax.axhline(0.5, color="white", lw=0.55)
    for spine in ax.spines.values():
        spine.set_visible(False)
    bar = fig.colorbar(image, cax=axes(fig, 34, 134.1, 40, 2),
                       orientation="horizontal", ticks=[0, 0.4, 0.8, 1.2])
    bar.outline.set_visible(False)
    bar.ax.tick_params(length=1.5, pad=1)
    label(fig, 54, 141.0, "Predicted activity (linear scale)", ha="center")


def daniocell(fig, atlas, top_id):
    panel(fig, "e", 82.5, 65.5)
    label(fig, 101.5, 66.0, "DanioCell · Random 42", fontfamily="Avenir")
    ax = axes(fig, 101.5, 74.4, 60.5, 43.6)
    image = draw_heatmap(ax, atlas, top_id)
    cells = ["notochord", "floor plate", "melanoblasts", "xanthoblasts"]
    ax.set_yticks([atlas.cells.index(c) for c in cells], cells)
    ax.get_yticklabels()[0].set_color(TARGET_COLOR)
    floor_label = ax.get_yticklabels()[cells.index("floor plate")]
    floor_label.set_color(FLOOR_COLOR)
    floor_label.set_fontfamily("Avenir")
    floor_label.set_x(-0.026)
    floor_row = atlas.cells.index("floor plate")
    for x, marker in [(-0.009, ">"), (1.009, "<")]:
        ax.plot(x, floor_row, marker=marker, ms=3.1, color=FLOOR_COLOR, mew=0,
                transform=ax.get_yaxis_transform(), clip_on=False)
    ax.set_xlabel("Developmental window (hpf)", labelpad=1)
    bar = draw_key(axes(fig, 101.5, 134.1, 36, 2), image)
    bar.outline.set_visible(False)
    label(fig, 119.5, 141.0, "Predicted activity (log scale)", ha="center")
    fig.add_artist(Rectangle((145 / WIDTH, 1 - 136.1 / HEIGHT), 2.6 / WIDTH, 2 / HEIGHT,
                             transform=fig.transFigure, color=MISSING_COLOR, linewidth=0))
    label(fig, 149, 135.1, "No output", va="center")


def build(output_dir=OUT):
    style()
    output_dir.mkdir(exist_ok=True, parents=True)
    run = load_cached_run()
    designs = run["designs"]
    if list(LABELS) != [r["id"] for r in designs]:
        raise ValueError("Sequence labels and report ranking disagree")
    atlas = load_atlas(HERE / "data" / "daniocell_predictions.csv")
    provenance = json.loads((HERE / "data" / "daniocell_provenance.json").read_text())
    if set(atlas.matrices) != set(LABELS) or provenance["inserts_sha256"] != {
            row["id"]: row["sha256"] for row in designs}:
        raise ValueError("DanioCell and Zebrahub profiles must describe the same five inserts")

    fasta = write_fasta(run, output_dir / "notochord-16hpf.fasta")
    atlas_pdf = output_dir / "notochord-atlas.pdf"
    write_atlas(atlas_pdf, atlas, titles=LABELS)

    fig = plt.figure(figsize=(WIDTH / 25.4, HEIGHT / 25.4))
    request(fig, run)
    scatter(fig, run)
    ranking(fig, designs)
    zebrahub(fig, designs)
    daniocell(fig, atlas, designs[0]["id"])
    stream = io.BytesIO()
    fig.savefig(stream, format="pdf", dpi=600,
                metadata={"Title": "A design report for a zebrafish notochord enhancer at 16 hpf"})
    plt.close(fig)
    with fitz.open(stream=stream.getvalue(), filetype="pdf") as doc:
        for path in (atlas_pdf, fasta):
            doc.embfile_add(path.name, path.read_bytes(), filename=path.name)
        doc.save(output_dir / "notochord-report.pdf", garbage=4, deflate=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=OUT)
    build(parser.parse_args().output_dir)
