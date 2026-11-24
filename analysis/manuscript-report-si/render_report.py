"""Build the S13 discussion figure from the self-contained Multicolor Enhancer Workbench."""
import argparse
import hashlib
from pathlib import Path
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Rectangle
from matplotlib.ticker import FixedLocator, FuncFormatter, MaxNLocator, NullLocator

from heatmaps import (NO_HEAD, TARGET_EDGE, WINDOW_EDGE, plot_heatmap,
                      plot_heatmap_key, write_labeled_heatmaps)
from workbench import load_data, plot_scatter, selected_seed

WIDTH, HEIGHT = 165.9, 223
INK = "#20252a"
GREY = "#596168"
TASK_IDS = ("G01-pax2a", "G02-rbm24a")


def fasta_records(text):
    records = {}
    for line in text.strip().splitlines():
        if line.startswith(">"):
            key = line[1:].split()[0]
            if key in records:
                raise ValueError(f"Duplicate FASTA header {key}")
            records[key] = ""
        elif line.strip():
            records[key] += line.strip()
    return records


def export_task_fasta(out, data, task):
    content = data["fasta"][task["task"]]
    records = fasta_records(content)
    lead = selected_seed(task)
    ids = {}
    for identifier, sequence in records.items():
        ids[hashlib.md5(sequence.encode("ascii")).hexdigest()] = identifier
    if set(ids) != {seed["md5"] for seed in task["seeds"]} or len(records) != len(task["seeds"]):
        raise ValueError(f"FASTA records differ from candidates in {task['task']}")
    file = out / f"{task['task']}.fasta"
    file.write_bytes(content.encode())
    return file.name, len(records), ids[lead["md5"]]


def draw(out, data, tasks, exports):
    fig = plt.figure(figsize=(WIDTH / 25.4, HEIGHT / 25.4), facecolor="white")

    def ax(x, y, w, h):
        return fig.add_axes((x / WIDTH, 1 - (y + h) / HEIGHT, w / WIDTH, h / HEIGHT))

    def text(x, y, value, size=6, **kw):
        return fig.text(x / WIDTH, 1 - y / HEIGHT, value, va="top", fontsize=size, **kw)

    def panel(y, letter, title):
        text(1, y, letter, 8)
        text(6, y, title, 8)

    def rule(y):
        fig.add_artist(plt.Line2D([.01, .99], [1-y/HEIGHT]*2, color="#ced2d4", lw=.4,
                                  transform=fig.transFigure))

    panel(1, "a", "Design requests")
    lefts = (8, 89)
    for x, task in zip(lefts, tasks):
        text(x, 7, task["gene"], 8)
        first_sentence = task["prompt"]["brief"].split(". ")[0] + "."
        text(x, 11.5, textwrap.fill("“" + first_sentence + "”", 73), linespacing=1.15)
        text(x, 18.5, "Targets: " + ", ".join(task["tissues"]), color=GREY)
    text(8, 23.5, "DanioCell  ·  DanioDecima pretrained rep0  ·  1,047 outputs  ·  pIGLET14a / β-globin minimal promoter / mNeonGreen")
    rule(29)
    panel(31, "b", "Candidates and comparison sequences")
    handles = []
    for col, (task, x) in enumerate(zip(tasks, (16, 97))):
        axis = ax(x, 41, 60, 23)
        handles, labels = plot_scatter(axis, task, view="pooled", show_ylabel=col == 0)
        axis.set_title(task["gene"], fontsize=7, pad=2)
        axis.set_xlabel("Corrected pooled specificity", labelpad=1)
        lead = selected_seed(task)
        point = (lead["pooled"]["specificity"], lead["pooled"]["activity"])
        natural = next(p for p in task["baseline_points"]
                       if p["label"] == "endogenous 200 bp" and p["seq_id"] == lead["seq_id"])
        axis.plot([natural["specificity"], point[0]], [natural["activity"], point[1]],
                  lw=.6, color="#a8adad", zorder=1)
        name = lead["seq_id"].split(":")[0].split("_")[0]
        axis.annotate(name, point, xytext=(2, -9), textcoords="offset points",
                      fontsize=6, color=INK, ha="left")
        axis.set_gid("pooled")
    for h, label, x in zip(handles, labels, (9, 37, 67, 96, 122, 145)):
        key = ax(x-2, 75, 1, 1)
        key.set_axis_off()
        key.legend([h], [label.replace("Upstream of TSS","Upstream")], loc="center left",
                   bbox_to_anchor=(0, .5), borderpad=0, borderaxespad=0, handlelength=.9,
                   handletextpad=.35, frameon=False, fontsize=6)

    rule(79.5)
    panel(81.5, "c", "Activity by requested cell type and developmental window")
    for col, (task, x) in enumerate(zip(tasks, (16, 97))):
        axis = ax(x, 91, 60, 23)
        keys, names = plot_scatter(axis, task, view="cells", show_ylabel=col == 0)
        axis.set_title(task["gene"], fontsize=7, pad=2)
        axis.set_xlabel("Same-window specificity, ln(target / background)", labelpad=1)
        axis.set_gid("cells")
        legend = ax(x - 5, 124.4, 67, 8)
        legend.set_axis_off()
        legend.legend(keys, names, loc="upper left", ncol=2, frameon=False,
                      borderpad=0, borderaxespad=0, handlelength=.9, labelspacing=.22,
                      columnspacing=1.1, handletextpad=.35, fontsize=6)

    for kind in ("pooled", "cells"):
        charts = [axis for axis in fig.axes if axis.get_gid() == kind]
        all_points = [v for axis in charts for series in axis.collections for v in series.get_offsets()]
        low = min(v[0] for v in all_points); high = max(v[0] for v in all_points)
        pad = max((high - low)*.055, .01)
        ylow = min(v[1] for v in all_points) / 1.25
        yhigh = max(v[1] for v in all_points) * 1.25
        for axis in charts:
            axis.set_xlim(low - pad, high + pad)
            axis.xaxis.set_major_locator(MaxNLocator(nbins=5))
            axis.set_ylim(ylow, yhigh)
            ticks = [a * (10. ** b) for b in range(-5, 3) for a in (1, 3)]
            axis.yaxis.set_major_locator(FixedLocator([t for t in ticks if ylow <= t <= yhigh]))
            axis.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
            axis.yaxis.set_minor_locator(NullLocator())

    rule(137)
    panel(139, "d", "All cell types and stages for the workbench recommendations")
    for x, task in zip((8, 89), tasks):
        lead = selected_seed(task)
        seq_label = lead["seq_id"].split(":")[0]
        text(x, 145, f"{task['gene']}   /   {seq_label}", 7)
        stats = lead["pooled"]
        text(x, 149.2, f"Mean activity {stats['activity']:.3f}   ·   Pooled specificity {stats['specificity']:+.3f}")
        axis = ax(x, 154, 68, 36)
        im = plot_heatmap(axis, data, task, lead)
        if task is tasks[0]:
            axis.set_ylabel(f"{len(task['row_order'])} cell types", labelpad=2)
    text(82.95, 199.3, "Developmental window (hpf)", ha="center")
    key = ax(23, 204.3, 37, 1.6)
    plot_heatmap_key(key, im)
    text(2, 203.7, "Activity")
    for x, fc, ec, label in ((67, NO_HEAD, NO_HEAD, "No output"), (88, "none", TARGET_EDGE, "Target rows"),
                             (116, "none", WINDOW_EDGE, "Batch design windows")):
        fig.add_artist(Rectangle((x / WIDTH, 1 - 206.6 / HEIGHT), 2.6/WIDTH, 1.8/HEIGHT,
                                 facecolor=fc, edgecolor=ec, lw=.6, transform=fig.transFigure))
        text(x+3.9, 204, label)

    rule(210.4)
    panel(212, "e", "FASTA exports")
    for x, (file, count, identifier) in zip((36, 99), exports):
        text(x, 212.6, f"{file}  ·  {count} records", url=file)
        text(x, 217.2, ">" + identifier, color=GREY)
    meta = {"Title": "S13 | What the enhancer design report returns", "CreationDate": None, "ModDate": None}
    fig.savefig(out/"S13-report.pdf", metadata=meta)
    fig.savefig(out/"S13-report.png", dpi=300)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    font_manager.findfont("Avenir Light", fallback_to_default=False)
    plt.rcParams.update({"font.family": ["Avenir Light","Arial","DejaVu Sans"], "font.size": 6,
                         "text.color": INK, "axes.labelcolor": INK, "axes.linewidth": .5,
                         "xtick.labelsize": 6, "ytick.labelsize": 6, "axes.unicode_minus": False,
                         "pdf.fonttype": 42, "svg.fonttype": "none", "savefig.bbox": None})
    data=load_data(args.artifact)
    by_task={t["task"]:t for t in data["tasks"]}
    tasks=[by_task[name] for name in TASK_IDS]
    args.output.mkdir(parents=True, exist_ok=True)
    exports=[export_task_fasta(args.output, data, task) for task in tasks]
    draw(args.output,data,tasks,exports)
    write_labeled_heatmaps(args.output/"S13-all-eight-heatmaps.pdf", data,
                           [(task, seed) for task in tasks for seed in task["seeds"]])


if __name__ == "__main__":
    main()
