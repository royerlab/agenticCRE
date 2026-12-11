#!/usr/bin/env python3
"""
Generate trajectory comparison plots for all 25 celltypes.

For each target celltype, creates a side-by-side comparison plot showing:
- Left panel: Simple approach trajectories
- Right panel: Similarity-weighted approach trajectories
- Lines: Target (bold), 3 most similar off-targets, 3 most dissimilar off-targets

Usage:
    python scripts/plot_all_trajectories.py
    python scripts/plot_all_trajectories.py --celltype myotome  # Single celltype only
"""

import sys
import argparse
from pathlib import Path

# Add src to path
repo_root = Path(__file__).parent.parent
sys.path.insert(0, str(repo_root / "src"))

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from typing import List, Tuple, Dict

# Configuration
OUTPUT_BASE = repo_root / "results" / "directed_evo_celltypes_16hpf"
DESIGNS_DIR = OUTPUT_BASE / "designs"
FIGURES_DIR = OUTPUT_BASE / "figures" / "trajectories"
SIMILARITY_MATRIX_FILE = repo_root / "data" / "similarities" / "expression_pearson.csv"

# All celltypes at 16hpf
CELLTYPES = [
    "adaxial cell", "brain", "common myeloid progenitor", "ectodermal cell",
    "floor plate", "hatching gland cell", "head mesenchyme", "heart",
    "hematopoietic system", "lateral mesoderm", "lens placode",
    "midbrain hindbrain boundary", "myotome", "neural crest", "neural tube",
    "notochord", "optic vesicle", "otic placode", "paraxial mesoderm",
    "periderm", "pronephros", "somite", "spinal cord neural tube",
    "telencephalon", "trigeminal placode"
]

# Celltype name mappings for similarity matrix
CELLTYPE_NAME_MAPPING = {
    "adaxial cell": "Adaxial_Cells",
    "brain": "Neural_Anterior",  # or Neural_Posterior
    "somite": "Somites",
    "myotome": "Muscle",
    "paraxial mesoderm": "PSM",
    "lateral mesoderm": "Lateral_Mesoderm",
    "neural crest": "Neural_Crest",
    "notochord": "Notochord",
    # Add more mappings as needed - many celltypes don't have direct matches
}


def sanitize_celltype(celltype: str) -> str:
    """Convert celltype to filesystem-safe name."""
    return celltype.replace(" ", "_").replace("/", "_")


def load_similarity_matrix() -> pd.DataFrame:
    """Load celltype similarity matrix."""
    df = pd.read_csv(SIMILARITY_MATRIX_FILE, index_col=0)
    return df


def map_celltype_to_similarity_name(celltype: str) -> str:
    """Map celltype to name used in similarity matrix."""
    return CELLTYPE_NAME_MAPPING.get(celltype, None)


def get_similar_and_dissimilar_celltypes(
    target_celltype: str,
    all_celltypes: List[str],
    similarity_matrix: pd.DataFrame,
    n_similar: int = 3,
    n_dissimilar: int = 3
) -> Tuple[List[str], List[str]]:
    """
    Identify most similar and dissimilar off-target celltypes.

    Returns:
        (similar_celltypes, dissimilar_celltypes)
    """
    target_mapped = map_celltype_to_similarity_name(target_celltype)

    if target_mapped is None or target_mapped not in similarity_matrix.index:
        # No similarity data - use heuristic selection
        print(f"    ⚠ No similarity data for {target_celltype}, using heuristic selection")

        # Heuristic: muscle-related vs non-muscle
        muscle_related = ["myotome", "somite", "adaxial cell", "paraxial mesoderm"]
        neural_related = ["brain", "neural crest", "neural tube", "spinal cord neural tube"]

        if target_celltype in muscle_related:
            similar = [ct for ct in muscle_related if ct != target_celltype and ct in all_celltypes][:n_similar]
            dissimilar = [ct for ct in neural_related if ct in all_celltypes][:n_dissimilar]
        elif target_celltype in neural_related:
            similar = [ct for ct in neural_related if ct != target_celltype and ct in all_celltypes][:n_similar]
            dissimilar = [ct for ct in muscle_related if ct in all_celltypes][:n_dissimilar]
        else:
            # Default: pick any
            other_celltypes = [ct for ct in all_celltypes if ct != target_celltype]
            similar = other_celltypes[:n_similar]
            dissimilar = other_celltypes[-n_dissimilar:]

        return similar, dissimilar

    # Get similarity scores to all other celltypes
    similarities = {}
    for ct in all_celltypes:
        if ct == target_celltype:
            continue
        ct_mapped = map_celltype_to_similarity_name(ct)
        if ct_mapped and ct_mapped in similarity_matrix.columns:
            sim = similarity_matrix.loc[target_mapped, ct_mapped]
            similarities[ct] = sim

    if not similarities:
        # No similarity data available
        print(f"    ⚠ No similarity data available, using default selection")
        other_celltypes = [ct for ct in all_celltypes if ct != target_celltype]
        return other_celltypes[:n_similar], other_celltypes[-n_dissimilar:]

    # Sort by similarity
    sorted_celltypes = sorted(similarities.items(), key=lambda x: x[1], reverse=True)

    # Most similar (highest similarity)
    similar = [ct for ct, sim in sorted_celltypes[:n_similar]]

    # Most dissimilar (lowest similarity)
    dissimilar = [ct for ct, sim in sorted_celltypes[-n_dissimilar:]]

    return similar, dissimilar


def load_trajectories(celltype: str, approach: str) -> pd.DataFrame:
    """Load trajectory data for one design."""
    celltype_safe = sanitize_celltype(celltype)
    design_dir = DESIGNS_DIR / f"{celltype_safe}_{approach}"
    traj_file = design_dir / "celltype_trajectories_per_round.csv"

    return pd.read_csv(traj_file)


def plot_trajectory_comparison(
    target_celltype: str,
    similar_celltypes: List[str],
    dissimilar_celltypes: List[str],
    similarity_matrix: pd.DataFrame
):
    """Create side-by-side trajectory comparison plot."""

    # Load trajectories
    try:
        simple_traj = load_trajectories(target_celltype, "simple")
        weighted_traj = load_trajectories(target_celltype, "weighted")
    except FileNotFoundError as e:
        print(f"    ✗ Missing trajectory file: {e}")
        return

    # Create figure with two subplots
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 6), sharey=True)

    # Define colors
    target_color = "#8B0A50"  # Dark red
    similar_colors = ["#2ECC71", "#27AE60", "#1E8449"]  # Greens
    dissimilar_colors = ["#E74C3C", "#C0392B", "#922B21"]  # Reds

    celltypes_to_plot = [target_celltype] + similar_celltypes + dissimilar_celltypes

    # Plot simple approach (left panel)
    for i, ct in enumerate(celltypes_to_plot):
        if ct not in simple_traj.columns:
            continue

        if ct == target_celltype:
            color = target_color
            linewidth = 3
            linestyle = "-"
            label = f"Target ({ct})"
        elif ct in similar_celltypes:
            idx = similar_celltypes.index(ct)
            color = similar_colors[idx]
            linewidth = 2
            linestyle = "--"
            label = ct
        else:  # dissimilar
            idx = dissimilar_celltypes.index(ct)
            color = dissimilar_colors[idx]
            linewidth = 2
            linestyle = "-"
            label = ct

        ax1.plot(
            simple_traj['round'],
            simple_traj[ct],
            color=color,
            linewidth=linewidth,
            linestyle=linestyle,
            label=label,
            alpha=0.9
        )

    ax1.set_xlabel("Optimization Round", fontsize=12)
    ax1.set_ylabel("Predicted Activity", fontsize=12)
    ax1.set_title("Simple Approach: Equal Off-Target Penalization", fontsize=13, fontweight='bold')
    ax1.legend(loc='best', fontsize=9, framealpha=0.9)
    ax1.grid(True, alpha=0.3)

    # Plot weighted approach (right panel)
    for i, ct in enumerate(celltypes_to_plot):
        if ct not in weighted_traj.columns:
            continue

        if ct == target_celltype:
            color = target_color
            linewidth = 3
            linestyle = "-"
            label = f"Target ({ct})"
        elif ct in similar_celltypes:
            idx = similar_celltypes.index(ct)
            color = similar_colors[idx]
            linewidth = 2
            linestyle = "--"
            label = ct
        else:  # dissimilar
            idx = dissimilar_celltypes.index(ct)
            color = dissimilar_colors[idx]
            linewidth = 2
            linestyle = "-"
            label = ct

        ax2.plot(
            weighted_traj['round'],
            weighted_traj[ct],
            color=color,
            linewidth=linewidth,
            linestyle=linestyle,
            label=label,
            alpha=0.9
        )

    ax2.set_xlabel("Optimization Round", fontsize=12)
    ax2.set_title("Similarity-Weighted: Dissimilarity Penalization", fontsize=13, fontweight='bold')
    ax2.legend(loc='best', fontsize=9, framealpha=0.9)
    ax2.grid(True, alpha=0.3)

    # Overall title
    fig.suptitle(
        f"Activity Trajectory Comparison: {target_celltype.title()}",
        fontsize=15,
        fontweight='bold',
        y=0.98
    )

    plt.tight_layout()

    # Save
    celltype_safe = sanitize_celltype(target_celltype)
    output_file = FIGURES_DIR / f"{celltype_safe}_comparison.png"
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    plt.close()

    print(f"    ✓ {output_file.name}")


def main():
    parser = argparse.ArgumentParser(description="Generate trajectory comparison plots")
    parser.add_argument(
        "--celltype",
        type=str,
        default=None,
        help="Generate plot for single celltype only"
    )

    args = parser.parse_args()

    print("=" * 80)
    print("GENERATE TRAJECTORY COMPARISON PLOTS")
    print("=" * 80)
    print()

    # Create output directory
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Output directory: {FIGURES_DIR}")
    print()

    # Load similarity matrix
    print("Loading similarity matrix...")
    try:
        similarity_matrix = load_similarity_matrix()
        print(f"  ✓ Loaded: {similarity_matrix.shape}")
        print()
    except Exception as e:
        print(f"  ✗ Error: {e}")
        print("  Continuing with heuristic celltype selection...")
        similarity_matrix = None
        print()

    # Determine which celltypes to process
    if args.celltype:
        if args.celltype not in CELLTYPES:
            print(f"ERROR: Unknown celltype '{args.celltype}'")
            print(f"Available: {', '.join(CELLTYPES)}")
            sys.exit(1)
        celltypes_to_process = [args.celltype]
    else:
        celltypes_to_process = CELLTYPES

    print(f"Generating plots for {len(celltypes_to_process)} celltypes...")
    print()

    # Generate plots
    for i, target_ct in enumerate(celltypes_to_process, 1):
        print(f"[{i}/{len(celltypes_to_process)}] {target_ct}")

        # Identify similar and dissimilar celltypes
        similar, dissimilar = get_similar_and_dissimilar_celltypes(
            target_ct,
            CELLTYPES,
            similarity_matrix if similarity_matrix is not None else pd.DataFrame(),
            n_similar=3,
            n_dissimilar=3
        )

        print(f"    Similar:    {', '.join(similar)}")
        print(f"    Dissimilar: {', '.join(dissimilar)}")

        # Generate plot
        plot_trajectory_comparison(target_ct, similar, dissimilar, similarity_matrix)

    print()
    print("=" * 80)
    print("PLOTTING COMPLETE")
    print("=" * 80)
    print()
    print(f"Generated {len(celltypes_to_process)} plots in: {FIGURES_DIR}")
    print()


if __name__ == "__main__":
    main()
