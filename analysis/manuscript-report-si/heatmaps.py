"""Print the DanioCell activity matrices embedded in the Multicolor Enhancer Workbench."""


import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.colors import LinearSegmentedColormap, LogNorm
from matplotlib.patches import Rectangle
from matplotlib.ticker import NullLocator
import numpy as np


# The eleven sRGB stops and logarithmic interpolation domain used by the workbench.
WORKBENCH_COLORS = (
    "#440154", "#482475", "#414487", "#355f8d", "#2a788e", "#21918c",
    "#22a884", "#44be70", "#7ad151", "#bddf26", "#fde725",
)
NO_HEAD = "#ececec"
WINDOW_EDGE = "#374151"
TARGET_EDGE = "#9c4535"


def matrix(data, task, seed):
    """Get reported activity in the task-specific clustered row order and stage order."""
    off = data["offtarget"]
    rows = task["row_order"]
    stages = off["stages"]
    requested = set(off["requested"][task["task"]])
    n_target = task["n_on_rows"]
    if set(rows[:n_target]) != requested or len(set(rows)) != len(rows):
        raise ValueError(f"Unexpected on-target row order in {task['task']}")
    values = np.array(off["matrices"][seed["off_key"]], dtype=float)
    if values.shape != (len(rows), len(stages)) or np.isfinite(values).sum() != 1042:
        raise ValueError(f"Invalid coverage in workbench heatmap {seed['off_key']}")
    return np.ma.masked_invalid(values)


def _draw(ax, data, task, values, first, stop, labels, show_stages):
    off = data["offtarget"]
    stages = off["stages"]
    n_target = task["n_on_rows"]
    cmap = LinearSegmentedColormap.from_list("workbench_viridis", WORKBENCH_COLORS)
    cmap.set_bad(NO_HEAD)
    norm = LogNorm(vmin=off["range"]["min"], vmax=off["range"]["max"], clip=True)
    # A masked entry is unsupported. A reported zero would clip to the lower
    # endpoint of the activity scale, which is visually distinct from missing.
    image = ax.imshow(values[first:stop], cmap=cmap, norm=norm, interpolation="nearest",
                      aspect="auto", origin="upper")
    n_rows = stop - first
    for col, stage in enumerate(stages):
        if stage in off["batch_stages"]:
            ax.add_patch(Rectangle((col - .5, -.5), 1, n_rows, fill=False,
                                   lw=.4, ec=WINDOW_EDGE))
    target_count = max(0, min(stop, n_target) - first)
    if target_count:
        ax.add_patch(Rectangle((-.5, -.5), len(stages), target_count,
                               fill=False, lw=.65, ec=TARGET_EDGE, clip_on=False))
    ax.set_xlim(-.5, len(stages) - .5)
    ax.set_ylim(n_rows - .5, -.5)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.tick_params(axis="both", length=0, pad=1)
    if show_stages:
        ax.set_xticks(np.arange(len(stages)), stages, size=6, rotation=55,
                      ha="right", rotation_mode="anchor")
    else:
        ax.set_xticks([])
    if labels:
        ax.set_yticks(np.arange(n_rows), task["row_order"][first:stop], size=6)
        for tick in ax.get_yticklabels()[:target_count]:
            tick.set_color(TARGET_EDGE)
    else:
        ax.set_yticks([])
    return image


def plot_heatmap(ax, data, task, seed, *, show_stages=True):
    """Draw one full 152 × 14 overview with the task's target rows outlined at the top."""
    values = matrix(data, task, seed)
    return _draw(ax, data, task, values, 0, values.shape[0], False, show_stages)


def plot_heatmap_key(cax, image, *, orientation="horizontal"):
    """Add the shared workbench log-activity scale in a dedicated axes."""
    ticks = [0.001, 0.01, 0.1, 1, 10]
    cb = cax.figure.colorbar(image, cax=cax, orientation=orientation, ticks=ticks)
    axis = cb.ax.xaxis if orientation == "horizontal" else cb.ax.yaxis
    axis.set_minor_locator(NullLocator())
    cb.set_ticklabels(["0.001", "0.01", "0.1", "1", "10"])
    cb.ax.tick_params(labelsize=6, width=.4, length=2, pad=1)
    cb.outline.set_linewidth(.4)
    return cb


def write_labeled_heatmaps(path, data, selections):
    """Write one full, readable two-column landscape matrix per sequence to a PDF."""
    with PdfPages(path, metadata={"Title": "DanioDecima predictions by cell type and stage",
                                  "CreationDate": None, "ModDate": None}) as pdf:
        for task, seed in selections:
            values = matrix(data, task, seed)
            fig = plt.figure(figsize=(277 / 25.4, 202 / 25.4))
            fig.text(.017, .975, f"{task['gene']}  /  {seed['seq_id']}", fontsize=8, va="top")
            fig.text(.017, .95, f"Sequence ID  {seed['md5']}      •      DanioCell-trained DanioDecima",
                     fontsize=6, va="top")
            split = (len(values) + 1) // 2
            for left, first, stop in ((.170, 0, split), (.658, split, len(values))):
                ax = fig.add_axes([left, .135, .32, .775])
                image = _draw(ax, data, task, values, first, stop, True, True)
            fig.text(.495, .08, "Developmental window (hpf)", ha="center", fontsize=6)
            key = fig.add_axes([.14, .047, .21, .014])
            plot_heatmap_key(key, image)
            fig.text(.015, .05, "Predicted activity", fontsize=6)
            fig.text(.42, .053, "Red outline: requested tissues   •   Outlined columns: four batch windows",
                     fontsize=6)
            fig.text(.42, .03, "Gray: no model output   •   Duplicate cell-type/window outputs: maximum",
                     fontsize=6)
            pdf.savefig(fig)
            plt.close(fig)
