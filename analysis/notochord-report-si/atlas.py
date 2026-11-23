"""Draw notochord DanioCell heatmaps from per-head predictions for the archived designs."""

from dataclasses import dataclass
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.colors import LogNorm
from matplotlib.patches import Rectangle
from matplotlib.ticker import NullLocator
import numpy as np
import pandas as pd


TARGET = "notochord"
DESIGN_BIN = "14-21"
MISSING_COLOR = "#E6E8EA"
TARGET_COLOR = "#923B30"
STAGE_COLOR = "#263746"


@dataclass
class Atlas:
    cells: list
    stages: list
    matrices: dict
    duplicate_pairs: list
    norm: LogNorm


def load_atlas(csv_path):
    """Preserve every annotated cell type and stage and the maximum of duplicate heads."""
    table = pd.read_csv(csv_path)
    table["stage"] = table["stage"].str.strip()
    table["celltype"] = table["celltype"].str.strip()
    scores = table["predicted_activity"].to_numpy()
    if not np.isfinite(scores).all() or (scores < 0).any():
        raise ValueError("Expected one finite, nonnegative prediction per recorded head")

    tracks = table[["head_index", "celltype", "stage"]].drop_duplicates()
    if len(tracks) != 1047 or tracks["head_index"].nunique() != 1047:
        raise ValueError("Expected the same 1,047 annotated DanioCell tracks in all profiles")
    coverage = tracks.groupby(["celltype", "stage"]).size()
    duplicates = coverage[coverage > 1]
    if (len(coverage) != 1042 or len(duplicates) != 5
            or set(duplicates.index.get_level_values("celltype")) != {"retinal progenitors"}
            or not (duplicates == 2).all()):
        raise ValueError("Unexpected duplicate-head pattern in the DanioCell annotation")

    cells = [TARGET] + sorted(set(tracks["celltype"]) - {TARGET}, key=str.casefold)
    stages = sorted(set(tracks["stage"]), key=lambda stage: int(stage.split("-")[0]))
    if TARGET not in set(tracks["celltype"]) or len(cells) != 152 or len(stages) != 14:
        raise ValueError("Expected notochord within 152 cell types and 14 stage bins")
    matrices = {}
    for sequence, part in table.groupby("sequence_id", sort=False):
        if len(part) != len(tracks) or part["head_index"].nunique() != len(tracks):
            raise ValueError(f"Incomplete or duplicated DanioCell prediction vector for {sequence}")
        matrix = part.pivot_table(index="celltype", columns="stage",
                                  values="predicted_activity", aggfunc="max")
        matrices[sequence] = matrix.reindex(index=cells, columns=stages)
    if len(matrices) != 5:
        raise ValueError("Expected the five distinct notochord designs for the shared scale")
    pooled = np.array([matrix.values for matrix in matrices.values()])
    positive = pooled[pooled > 0]
    if not positive.size or positive.min() == positive.max():
        raise ValueError("A shared logarithmic scale requires varying positive activity")
    return Atlas(cells, stages, matrices, duplicates.index.to_list(),
                 LogNorm(positive.min(), positive.max(), clip=True))


def draw_heatmap(ax, atlas, sequence_id, rows=None, *, stage_ticks=True, row_labels=False):
    """Draw an overview, selected cell types, or a labeled block of an atlas page."""
    selected = atlas.matrices[sequence_id] if rows is None else atlas.matrices[sequence_id].loc[rows]
    cmap = plt.get_cmap("viridis").copy()
    cmap.set_bad(MISSING_COLOR)
    values = np.ma.masked_invalid(selected.values)
    image = ax.imshow(values, origin="upper", aspect="auto", interpolation="nearest",
                      cmap=cmap, norm=atlas.norm)
    nrows, nstages = selected.shape
    duplicate_centers = [(atlas.stages.index(stage), selected.index.get_loc(cell))
                         for cell, stage in atlas.duplicate_pairs if cell in selected.index]
    if duplicate_centers:
        x, y = zip(*duplicate_centers)
        ax.scatter(x, y, s=3 if nrows < 80 else 1.5, c="white",
                   linewidths=.25, edgecolors=STAGE_COLOR)
    stage_index = atlas.stages.index(DESIGN_BIN)
    ax.add_patch(Rectangle((stage_index - .5, -.5), 1, nrows, fill=False,
                           edgecolor=STAGE_COLOR, lw=.6, clip_on=False))
    if TARGET in selected.index:
        row_index = selected.index.get_loc(TARGET)
        ax.add_patch(Rectangle((-.5, row_index - .5), nstages, 1, fill=False,
                               edgecolor=TARGET_COLOR, lw=.6, clip_on=False))
    if stage_ticks:
        ax.set_xticks(np.arange(nstages), atlas.stages, fontsize=6, rotation=68,
                      ha="right", rotation_mode="anchor")
    else:
        ax.set_xticks([])
    if row_labels:
        ax.set_yticks(np.arange(nrows), selected.index, fontsize=6)
        if TARGET in selected.index:
            ax.get_yticklabels()[selected.index.get_loc(TARGET)].set_color(TARGET_COLOR)
    else:
        ax.set_yticks([])
    ax.tick_params(axis="both", length=0, pad=1.3)
    for spine in ax.spines.values():
        spine.set_visible(False)
    return image


def draw_key(cax, image):
    """Draw the common color scale, with ticks expressed in predicted activity units."""
    lower, upper = image.get_clim()
    powers = np.arange(np.ceil(np.log10(lower)), np.floor(np.log10(upper)) + 1)
    ticks = 10. ** powers
    if len(ticks) > 6:
        ticks = ticks[::2]
    if len(ticks) < 2:
        ticks = [lower, upper]
    bar = cax.figure.colorbar(image, cax=cax, orientation="horizontal", ticks=ticks)
    bar.set_ticklabels([f"{x:.2g}" for x in ticks])
    bar.ax.xaxis.set_minor_locator(NullLocator())
    bar.ax.tick_params(width=.4, length=2, labelsize=6, pad=1.5)
    bar.outline.set_linewidth(.4)
    return bar


def write_atlas(output_pdf, atlas, titles=None):
    """Write one 165.9 mm-wide labeled page for every distinct scored sequence."""
    width, height = 165.9, 237
    output_pdf = Path(output_pdf)
    output_pdf.parent.mkdir(parents=True, exist_ok=True)
    style = {"font.family": ["Avenir Light", "Arial", "sans-serif"], "font.size": 6,
             "pdf.fonttype": 42, "savefig.bbox": None}
    metadata = {"Title": "Notochord designs | DanioCell predictions across cell types and stages",
                "CreationDate": None, "ModDate": None}
    with plt.rc_context(style), PdfPages(output_pdf, metadata=metadata) as pdf:
        for sequence in atlas.matrices:
            fig = plt.figure(figsize=(width / 25.4, height / 25.4))

            def text(x, y, value, size=6, **kwargs):
                return fig.text(x / width, 1 - y / height, value, va="top", fontsize=size, **kwargs)

            def box(x, y, w, h):
                return fig.add_axes((x / width, 1 - (y + h) / height, w / width, h / height))

            text(2, 1.4, (titles or {}).get(sequence, "DanioCell activity across developmental windows"),
                 size=8)
            text(2, 6.5, f"Sequence ID  {sequence}")
            text(2, 10.3, "DanioCell re-score   ·   152 cell types   ·   14 developmental bins")
            middle = (len(atlas.cells) + 1) // 2
            for x, names in ((40.2, atlas.cells[:middle]), (123.6, atlas.cells[middle:])):
                image = draw_heatmap(box(x, 16, 40.6, 186.7), atlas, sequence,
                                     names, row_labels=True)
            text(width / 2, 211.8, "Developmental window (hpf)", ha="center")
            text(2, 220.0, "Predicted activity")
            draw_key(box(21.2, 219.8, 40, 2), image)
            for x, face, edge, label in ((66, MISSING_COLOR, MISSING_COLOR, "No output"),
                                         (87, "none", TARGET_COLOR, "Notochord"),
                                         (109, "none", STAGE_COLOR, "14–21 hpf (contains 16 hpf)")):
                rect = Rectangle((x / width, 1 - 222 / height), 3.2 / width, 2.2 / height,
                                 transform=fig.transFigure, edgecolor=edge, facecolor=face,
                                 lw=.7, clip_on=False)
                fig.add_artist(rect)
                text(x + 4.5, 219.8, label)
            text(2, 228.5, "The log scale spans all five profiles. White dots mark five retinal progenitor bins with two outputs. Each shows the higher prediction.")
            pdf.savefig(fig)
            plt.close(fig)
