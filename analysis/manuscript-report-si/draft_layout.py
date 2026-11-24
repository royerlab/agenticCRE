"""Render the SI report layout discussion proof from a DanioCell coverage CSV."""
import argparse
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.patches import Rectangle
import numpy as np


def draw(coverage, output):
    with coverage.open() as handle:
        records = list(csv.DictReader(handle))
    cells = sorted({r["celltype"] for r in records}, key=str.casefold)
    stages = sorted({r["stage"] for r in records}, key=lambda s: int(s.split("-")[0]))
    mask = np.zeros((len(cells), len(stages)), dtype=bool)
    for r in records:
        mask[cells.index(r["celltype"]), stages.index(r["stage"])] = int(r["n_heads"]) > 0

    plt.rcParams.update({"font.family": "Avenir Light", "font.size": 6, "pdf.fonttype": 42})
    w, h = 165.9, 164
    fig = plt.figure(figsize=(w / 25.4, h / 25.4), facecolor="white")
    ink, secondary, rule = "#1f2328", "#535b60", "#c1c7cb"

    def text(x, y, value, size=6, color=ink, **kwargs):
        return fig.text(x / w, 1 - y / h, value, va="top", fontsize=size, color=color, **kwargs)

    def axes(x, y, width, height):
        return fig.add_axes((x / w, 1 - (y + height) / h, width / w, height / h))

    def heading(x, y, letter, title):
        text(x, y, letter, 8)
        text(x + 5, y, title, 8)

    def line(x1, x2, y):
        fig.add_artist(plt.Line2D([x1 / w, x2 / w], [1 - y / h] * 2,
                                  linewidth=.45, color=rule, transform=fig.transFigure))

    text(2, 1, "Master report  /  proposed S13 layout", 9)
    text(163, 2, "Discussion proof", 6, ha="right", color=secondary)
    line(2, 164, 6.7)
    heading(2, 8.5, "a", "Request and prediction model")
    text(7, 14.5, "Original user prompt for each example", 7)
    text(7, 20.5, "Requested target and stage")
    text(65, 20.5, "Atlas and dataset")
    text(113, 20.5, "Checkpoint and version")
    line(2, 164, 26)

    heading(2, 29, "b", "Predicted activity and specificity")
    scatter = axes(17, 38, 53, 21)
    scatter.spines[["top", "right"]].set_visible(False)
    for spine in scatter.spines.values():
        spine.set_linewidth(.5)
        spine.set_color(secondary)
    scatter.set(xticks=[], yticks=[], xlabel="Predicted target activity", ylabel="Specificity")
    scatter.text(.50, .52, "Candidate points from the report", transform=scatter.transAxes,
                 ha="center", va="center", fontsize=6, color=secondary)
    heading(82, 29, "c", "Top sequences selected in the report")
    for x, field in ((87, "Report ID"), (109, "Target"), (130, "Activity"), (148, "Specificity")):
        text(x, 37, field)
    line(87, 163, 41)
    text(87, 45, "IDs link the highlighted points, heatmaps and FASTA.", color=secondary)

    heading(2, 69, "d", "Predicted activity across cell types and developmental time")
    text(7, 75, "Layout preview uses DanioCell track coverage only. The final panels will show predicted activity.", color=secondary)
    colors = ListedColormap(["#f3f0ec", "#90a6ae"])
    for x, name in ((12, "Selected sequence 1"), (90, "Selected sequence 2")):
        text(x, 82, name, 7)
        ax = axes(x, 87, 66, 48)
        ax.imshow(mask, cmap=colors, vmin=0, vmax=1, interpolation="nearest", aspect="auto")
        ax.set_xticks(range(len(stages)))
        ax.set_xticklabels(stages, fontsize=6, rotation=56, ha="right", rotation_mode="anchor")
        ax.tick_params(axis="both", length=0, pad=2)
        ax.set_yticks([])
        if x == 12:
            ax.set_ylabel(f"{len(cells)} cell types", labelpad=3)
        for spine in ax.spines.values():
            spine.set_visible(False)
    text(82.95, 146, "Developmental time (hpf)", ha="center")
    for x, col, word in ((12, "#90a6ae", "Model output available"), (67, "#f3f0ec", "No output for this cell type and stage")):
        fig.add_artist(Rectangle((x / w, 1 - 152.5 / h), 3 / w, 2.2 / h,
                                 transform=fig.transFigure, facecolor=col, edgecolor=rule, linewidth=.35))
        text(x + 4.5, 150, word)
    line(2, 164, 155)
    heading(2, 157, "e", "FASTA export")
    text(38, 158, "Report filename, record count and a matching FASTA header")
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, metadata={"Title": "Master report SI layout discussion proof"})
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("coverage", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    draw(args.coverage, args.output)
