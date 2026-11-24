"""Read the exported workbench and draw its two specificity–activity views."""
import colorsys
from html.parser import HTMLParser
import json
import math
from pathlib import Path

from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter, LogLocator, NullFormatter


class _EmbeddedData(HTMLParser):
    """Extract only the report's data script. Never execute the artifact's JavaScript."""

    def __init__(self):
        super().__init__()
        self.active = False
        self.chunks = []

    def handle_starttag(self, tag, attrs):
        if tag == "script":
            attrs = dict(attrs)
            self.active = attrs.get("id") == "data" and attrs.get("type") == "application/json"

    def handle_data(self, text):
        if self.active:
            self.chunks.append(text)

    def handle_endtag(self, tag):
        if tag == "script":
            self.active = False


def load_data(html_path):
    """Return the verbatim report data with tasks, per-task FASTA and the all-head grid."""
    parser = _EmbeddedData()
    parser.feed(Path(html_path).read_text(encoding="utf-8"))
    parser.close()
    if not parser.chunks:
        raise ValueError("No workbench data script in HTML export")
    data = json.loads("".join(parser.chunks))
    if not all(key in data for key in ("tasks", "offtarget", "fasta")):
        raise ValueError("The export is missing required workbench data")
    return data


def selected_seed(task):
    """Return the task's explicit recommendation against the endogenous baseline."""
    seeds = [seed for seed in task["seeds"] if seed["seq_id"] == task["endo_pick"]]
    if len(seeds) != 1:
        raise ValueError(f"{task['task']} has no unique endogenous-baseline recommendation")
    return seeds[0]


def cell_color(name):
    """Match the workbench's JavaScript ctColor, including its signed 32-bit hash."""
    value = 0
    for char in name:
        value = (value * 31 + ord(char)) & 0xFFFFFFFF
    if value >= 2**31:
        value -= 2**32
    return colorsys.hls_to_rgb(abs(value) % 360 / 360, 0.46, 0.62)


def _key(marker, color, *, filled=True):
    return Line2D([], [], linestyle="none", marker=marker, markersize=3.5,
                  markerfacecolor=color if filled else "white", markeredgecolor=color,
                  markeredgewidth=0.6)


def _cell_points(ax, task, lead):
    entries = [(seed, point) for seed in task["seeds"] for point in seed["points"]
               if point["has_head"] and point["activity"] is not None and point["gap"] is not None]
    by_stage = len({point["celltype"] for _, point in entries}) == 1
    categories = {}
    for seed, point in entries:
        key = point["stage"].strip() if by_stage else point["celltype"]
        color = cell_color(key)
        categories[key] = color
        chosen = seed is lead
        ax.scatter(point["gap"], point["activity"], s=15 if chosen else 7, color=color,
                   alpha=0.9 if chosen else 0.23, linewidths=0.8 if seed["is_control"] else 0.3,
                   linestyles="dashed" if seed["is_control"] else "solid",
                   zorder=3 if chosen else 2)
    return [_key("o", c) for c in categories.values()], list(categories)


def _pooled_points(ax, task, lead):
    colors = {"ATAC-seeded": "#0E6E6B", "Random-seeded": "#9C5A08",
              "Endogenous start": "#A33328", "Random start": "#9C5A08",
              "Proximal peak": "#9C5A08", "Upstream of TSS": "#76828E"}
    keys = {}
    seeds = {s["seq_id"]: s for s in task["seeds"]}
    for point in task["baseline_points"]:
        if point["specificity"] is None or point["activity"] is None:
            continue
        label = point["label"]
        if label == "endogenous 200 bp":
            # The HTML uses this single legend label for both kinds of 200-bp start.
            seed = seeds[point["seq_id"]]
            category = "Endogenous start" if seed["endo"]["is_endo"] else "Random start"
        elif label.startswith("proximal"):
            category = "Proximal peak"
        else:
            category = "Upstream of TSS"
        marker = "s" if point["length_matched"] else "D"
        color = colors[category]
        keys[category] = _key(marker, color, filled=False)
        ax.scatter(point["specificity"], point["activity"], s=12, marker=marker,
                   linewidths=0.65, facecolors="white", edgecolors=color, zorder=2)
    for seed in task["seeds"]:
        pooled = seed["pooled"]
        if not pooled or pooled["activity"] is None:
            continue
        # The published statistic is already corrected for the count of scored stages.
        n = len(pooled["per_stage"])
        if n and not math.isclose(pooled["specificity"], pooled["specificity_raw_softmin"]
                                  + math.log(n) / 4, abs_tol=0.00011):
            raise ValueError(f"Unexpected soft-min correction for {task['task']} / {seed['seq_id']}")
        category = "Random-seeded" if seed["is_control"] else "ATAC-seeded"
        color = colors[category]
        keys[category] = _key("o", color)
        ax.scatter(pooled["specificity"], pooled["activity"], s=21 if seed is lead else 12,
                   color=color, alpha=1 if seed is lead else 0.55, linewidths=0.6,
                   linestyles="dashed" if seed["is_control"] else "solid", zorder=4)
    labels = [key for key in colors if key in keys]
    return [keys[key] for key in labels], labels


def plot_scatter(ax, task, *, view="cells", show_ylabel=True):
    """Draw recommended seed at full opacity; return handles, labels for a shared legend.

    'cells' shows each available seed × requested cell type × stage. 'pooled'
    shows each final seed plus its recorded comparison DNA controls. Supply the
    native task dictionary from load_data. Axes keep the workbench orientation.
    """
    lead = selected_seed(task)
    if view == "cells":
        handles, labels = _cell_points(ax, task, lead)
        xlabel, ylabel = "Same-stage specificity (ln target/background)", "Predicted target activity"
    elif view == "pooled":
        handles, labels = _pooled_points(ax, task, lead)
        xlabel, ylabel = "Pooled specificity (corrected soft-min)", "Mean predicted target activity"
    else:
        raise ValueError(f"Unknown scatter view {view!r}")
    ax.set_yscale("log")
    ax.set_xlabel(xlabel)
    if show_ylabel:
        ax.set_ylabel(ylabel)
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(width=0.5, length=2, pad=2)
    for spine in ("left", "bottom"):
        ax.spines[spine].set_linewidth(0.5)
    ax.margins(x=0.12, y=0.12)
    if ax.get_xlim()[0] < 0 < ax.get_xlim()[1]:
        ax.axvline(0, linewidth=0.5, linestyle=(0, (2, 2)), color="#7D858A", zorder=0)
    ymin, ymax = ax.get_ylim()
    subs = (1,) if math.log10(ymax / ymin) > 1.4 else (1, 2, 5)
    ax.yaxis.set_major_locator(LogLocator(base=10, subs=subs))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda y, _: f"{y:g}"))
    ax.yaxis.set_minor_formatter(NullFormatter())
    ax.tick_params(axis="y", which="minor", length=0)
    return handles, labels
