#!/usr/bin/env python3
"""
Visualize validated zebrafish tissue groupings.

This script creates multiple visualizations of the 14 validated tissue groups:
1. Hierarchical tree diagram (germ layer → tissue → celltypes)
2. Sunburst/circular plot
3. Bar charts of group sizes
4. Comparison tables (original vs refined)

Usage:
    python scripts/visualize_tissue_groups.py --output reports/figures/tissue_groups/
"""

import argparse
import json
from pathlib import Path
from typing import Dict, List, Tuple
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import Rectangle
import numpy as np


# Color scheme for germ layers
GERM_LAYER_COLORS = {
    'ectoderm': '#FF6B6B',      # Red
    'mesoderm': '#4ECDC4',      # Teal
    'endoderm': '#FFE66D',      # Yellow
    'none (separate lineage)': '#95A5A6'  # Gray
}

# Color scheme for tissue groups (lighter shades within germ layer color)
TISSUE_GROUP_COLORS = {
    # Ectoderm groups (red family)
    'neural': '#FF8787',
    'neural_crest_derivatives': '#FF9999',
    'epidermis': '#FFAAAA',
    'sensory': '#FFBBBB',

    # Mesoderm groups (teal/blue family)
    'skeletal_muscle': '#5DD9D2',
    'cardiac': '#6EE5DE',
    'blood_hematopoietic': '#7FF1EA',
    'vascular_endothelial': '#90F7F0',
    'kidney_renal': '#A1FFF9',
    'appendicular_mesenchyme': '#88DDD6',
    'notochord': '#6FC5BE',
    'lateral_mesoderm': '#B2F5F0',

    # Endoderm groups (yellow family)
    'endoderm_gut': '#FFED8A',

    # Germline (gray)
    'germline': '#BDC3C7'
}


def load_tissue_groups(json_path: str) -> Dict:
    """Load validated tissue groupings from JSON."""
    with open(json_path, 'r') as f:
        data = json.load(f)
    return data


def create_germ_layer_hierarchy(tissue_groups: Dict) -> Dict[str, List[str]]:
    """
    Organize tissue groups by germ layer.

    Returns:
        Dict mapping germ layer → list of tissue group names
    """
    hierarchy = {}
    for group_name, group_info in tissue_groups.items():
        germ_layer = group_info['germ_layer']
        if germ_layer not in hierarchy:
            hierarchy[germ_layer] = []
        hierarchy[germ_layer].append(group_name)

    return hierarchy


def plot_hierarchical_tree(tissue_data: Dict, output_path: Path):
    """
    Create hierarchical tree diagram: germ layers → tissue groups → celltypes.

    Format:
    ECTODERM (68 celltypes)
    ├─ Neural (44)
    ├─ Neural Crest (8)
    ├─ Epidermis (5)
    └─ Sensory (11)
    """
    tissue_groups = tissue_data['tissue_groups']
    hierarchy = create_germ_layer_hierarchy(tissue_groups)

    # Create figure
    fig, ax = plt.subplots(figsize=(12, 10))
    ax.axis('off')

    y_pos = 0.95
    x_indent = 0.05
    line_height = 0.025

    # Title
    ax.text(0.5, y_pos, 'Zebrafish Tissue Group Hierarchy',
            ha='center', va='top', fontsize=16, fontweight='bold')
    y_pos -= line_height * 2

    # Iterate through germ layers
    for germ_layer in ['ectoderm', 'mesoderm', 'endoderm', 'none (separate lineage)']:
        if germ_layer not in hierarchy:
            continue

        # Count total celltypes in this germ layer
        group_names = hierarchy[germ_layer]
        total_celltypes = sum(
            tissue_groups[group_name]['n_celltypes']
            for group_name in group_names
        )

        # Germ layer header
        color = GERM_LAYER_COLORS[germ_layer]
        ax.add_patch(Rectangle((x_indent, y_pos - line_height * 0.8),
                                0.9, line_height * 0.9,
                                facecolor=color, alpha=0.3, edgecolor=color))

        ax.text(x_indent + 0.01, y_pos, f"{germ_layer.upper()} ({total_celltypes} celltypes)",
                ha='left', va='top', fontsize=12, fontweight='bold', color=color)
        y_pos -= line_height * 1.2

        # Tissue groups within germ layer
        for i, group_name in enumerate(sorted(group_names)):
            group_info = tissue_groups[group_name]
            n_celltypes = group_info['n_celltypes']
            display_name = group_info['name']

            # Determine tree branch character
            if i < len(group_names) - 1:
                branch = '├─'
            else:
                branch = '└─'

            # Draw tissue group
            group_color = TISSUE_GROUP_COLORS.get(group_name, '#CCCCCC')
            ax.text(x_indent + 0.03, y_pos, f"{branch} {display_name} ({n_celltypes})",
                    ha='left', va='top', fontsize=10,
                    color=group_color, fontweight='bold')
            y_pos -= line_height * 0.9

        y_pos -= line_height * 0.5  # Extra space between germ layers

    # Add summary
    total_groups = len(tissue_groups)
    total_celltypes = sum(g['n_celltypes'] for g in tissue_groups.values())

    ax.text(0.5, 0.05, f"Total: {total_groups} tissue groups | {total_celltypes} celltypes",
            ha='center', va='bottom', fontsize=10, style='italic')

    plt.tight_layout()
    plt.savefig(output_path / 'tissue_hierarchy_tree.png', dpi=300, bbox_inches='tight')
    plt.close()

    print(f"✓ Created hierarchical tree: {output_path / 'tissue_hierarchy_tree.png'}")


def plot_group_sizes_barplot(tissue_data: Dict, output_path: Path):
    """Create bar plot of tissue group sizes."""
    tissue_groups = tissue_data['tissue_groups']

    # Extract group names and sizes
    group_names = []
    sizes = []
    colors = []
    germ_layers = []

    for group_name, group_info in sorted(tissue_groups.items(),
                                         key=lambda x: x[1]['n_celltypes'],
                                         reverse=True):
        group_names.append(group_info['name'])
        sizes.append(group_info['n_celltypes'])
        colors.append(TISSUE_GROUP_COLORS.get(group_name, '#CCCCCC'))
        germ_layers.append(group_info['germ_layer'])

    # Create bar plot
    fig, ax = plt.subplots(figsize=(12, 6))

    bars = ax.barh(group_names, sizes, color=colors, alpha=0.8, edgecolor='black', linewidth=0.5)

    # Add value labels
    for i, (bar, size) in enumerate(zip(bars, sizes)):
        ax.text(bar.get_width() + 0.5, bar.get_y() + bar.get_height() / 2,
                f'{size}', ha='left', va='center', fontsize=9)

    ax.set_xlabel('Number of Celltypes', fontsize=12)
    ax.set_title('Zebrafish Tissue Group Sizes', fontsize=14, fontweight='bold')
    ax.set_xlim(0, max(sizes) * 1.15)

    # Add legend for germ layers
    legend_elements = [
        mpatches.Patch(facecolor=GERM_LAYER_COLORS['ectoderm'], label='Ectoderm', alpha=0.8),
        mpatches.Patch(facecolor=GERM_LAYER_COLORS['mesoderm'], label='Mesoderm', alpha=0.8),
        mpatches.Patch(facecolor=GERM_LAYER_COLORS['endoderm'], label='Endoderm', alpha=0.8),
        mpatches.Patch(facecolor=GERM_LAYER_COLORS['none (separate lineage)'], label='Germline', alpha=0.8)
    ]
    ax.legend(handles=legend_elements, loc='lower right')

    plt.tight_layout()
    plt.savefig(output_path / 'tissue_group_sizes.png', dpi=300, bbox_inches='tight')
    plt.close()

    print(f"✓ Created group size bar plot: {output_path / 'tissue_group_sizes.png'}")


def plot_germ_layer_sunburst(tissue_data: Dict, output_path: Path):
    """
    Create sunburst plot showing germ layers and tissue groups.

    Inner ring: Germ layers
    Outer ring: Tissue groups
    """
    tissue_groups = tissue_data['tissue_groups']
    hierarchy = create_germ_layer_hierarchy(tissue_groups)

    # Prepare data for sunburst
    germ_layer_sizes = []
    germ_layer_labels = []
    germ_layer_colors_list = []

    tissue_group_sizes = []
    tissue_group_labels = []
    tissue_group_colors_list = []

    for germ_layer in ['ectoderm', 'mesoderm', 'endoderm', 'none (separate lineage)']:
        if germ_layer not in hierarchy:
            continue

        group_names = hierarchy[germ_layer]

        # Germ layer total
        total_celltypes = sum(
            tissue_groups[group_name]['n_celltypes']
            for group_name in group_names
        )
        germ_layer_sizes.append(total_celltypes)
        germ_layer_labels.append(f"{germ_layer}\n({total_celltypes})")
        germ_layer_colors_list.append(GERM_LAYER_COLORS[germ_layer])

        # Individual tissue groups
        for group_name in sorted(group_names):
            group_info = tissue_groups[group_name]
            tissue_group_sizes.append(group_info['n_celltypes'])
            tissue_group_labels.append(f"{group_info['name']}\n({group_info['n_celltypes']})")
            tissue_group_colors_list.append(TISSUE_GROUP_COLORS.get(group_name, '#CCCCCC'))

    # Create sunburst plot
    fig, ax = plt.subplots(figsize=(12, 12), subplot_kw=dict(aspect="equal"))

    # Inner ring: Germ layers
    wedges1, texts1 = ax.pie(germ_layer_sizes,
                              labels=germ_layer_labels,
                              colors=germ_layer_colors_list,
                              radius=1.0,
                              startangle=90,
                              wedgeprops=dict(width=0.4, edgecolor='white', linewidth=2),
                              textprops={'fontsize': 11, 'weight': 'bold'})

    # Outer ring: Tissue groups
    wedges2, texts2 = ax.pie(tissue_group_sizes,
                              labels=tissue_group_labels,
                              colors=tissue_group_colors_list,
                              radius=1.4,
                              startangle=90,
                              wedgeprops=dict(width=0.4, edgecolor='white', linewidth=1),
                              textprops={'fontsize': 8})

    ax.set_title('Zebrafish Tissue Groups\nInner Ring: Germ Layers | Outer Ring: Tissue Groups',
                 fontsize=14, fontweight='bold', pad=20)

    plt.tight_layout()
    plt.savefig(output_path / 'tissue_sunburst.png', dpi=300, bbox_inches='tight')
    plt.close()

    print(f"✓ Created sunburst plot: {output_path / 'tissue_sunburst.png'}")


def create_comparison_table(tissue_data: Dict, output_path: Path):
    """
    Create markdown table comparing key tissue group features.
    """
    tissue_groups = tissue_data['tissue_groups']

    # Create markdown table
    md_lines = [
        "# Zebrafish Tissue Groups - Quick Reference",
        "",
        "| Group | Germ Layer | N Celltypes | Key Markers | Origin | Confidence |",
        "|-------|------------|-------------|-------------|--------|------------|"
    ]

    for group_name in sorted(tissue_groups.keys(), key=lambda x: tissue_groups[x]['group_id']):
        group_info = tissue_groups[group_name]

        name = group_info['name']
        germ_layer = group_info['germ_layer']
        n_celltypes = group_info['n_celltypes']
        markers = ', '.join(group_info['key_markers'][:3])  # First 3 markers
        origin = group_info['developmental_origin'][:50] + '...' if len(group_info['developmental_origin']) > 50 else group_info['developmental_origin']
        confidence = group_info['confidence']

        md_lines.append(f"| {name} | {germ_layer} | {n_celltypes} | {markers} | {origin} | {confidence} |")

    md_lines.extend([
        "",
        f"**Total**: {len(tissue_groups)} groups, {sum(g['n_celltypes'] for g in tissue_groups.values())} celltypes",
        "",
        "**Generated from**: `data/celltype_tissue_groups_refined.json`",
        "",
        "**See also**: `CELLTYPE_TISSUE_GROUPING_VALIDATION.md` for full validation report"
    ])

    # Write to file
    with open(output_path / 'tissue_groups_reference_table.md', 'w') as f:
        f.write('\n'.join(md_lines))

    print(f"✓ Created reference table: {output_path / 'tissue_groups_reference_table.md'}")


def plot_validation_status(tissue_data: Dict, output_path: Path):
    """Create pie chart of validation status distribution."""
    tissue_groups = tissue_data['tissue_groups']

    # Count validation statuses
    status_counts = {}
    for group_info in tissue_groups.values():
        status = group_info['validation_status']
        status_counts[status] = status_counts.get(status, 0) + 1

    # Map status to readable labels
    status_labels = {
        'approved_no_changes': 'Approved (no changes)',
        'expanded': 'Expanded',
        'revised': 'Revised',
        'revised_renamed': 'Revised & Renamed',
        'revised_ysl_flagged': 'Revised (YSL flagged)',
        'major_restructure': 'Major Restructure',
        'new_group_for_broad_lpm': 'New Group'
    }

    labels = [status_labels.get(s, s) for s in status_counts.keys()]
    sizes = list(status_counts.values())
    colors = plt.cm.Set3(range(len(labels)))

    # Create pie chart
    fig, ax = plt.subplots(figsize=(10, 8))

    wedges, texts, autotexts = ax.pie(sizes, labels=labels, colors=colors,
                                        autopct='%1.0f%%',
                                        startangle=90,
                                        textprops={'fontsize': 10})

    # Make percentage text bold
    for autotext in autotexts:
        autotext.set_color('white')
        autotext.set_fontweight('bold')

    ax.set_title('Tissue Group Validation Status Distribution', fontsize=14, fontweight='bold')

    plt.tight_layout()
    plt.savefig(output_path / 'validation_status_distribution.png', dpi=300, bbox_inches='tight')
    plt.close()

    print(f"✓ Created validation status plot: {output_path / 'validation_status_distribution.png'}")


def create_summary_report(tissue_data: Dict, output_path: Path):
    """Create comprehensive summary report."""
    tissue_groups = tissue_data['tissue_groups']
    metadata = tissue_data['metadata']
    validation_summary = tissue_data['validation_summary']

    lines = [
        "# Zebrafish Tissue Groups - Summary Report",
        "",
        f"**Version**: {metadata['version']}",
        f"**Date**: {metadata['date']}",
        f"**Source**: {metadata['validation_source']}",
        "",
        "## Overview",
        "",
        f"- **Total Groups**: {metadata['n_groups']}",
        f"- **Total Celltypes**: {metadata['n_celltypes']}",
        f"- **High Confidence Groups**: {validation_summary['high_confidence_recommendations']}",
        f"- **Medium Confidence Groups**: {validation_summary['medium_confidence']}",
        "",
        "## Germ Layer Distribution",
        ""
    ]

    # Count by germ layer
    hierarchy = create_germ_layer_hierarchy(tissue_groups)
    for germ_layer in ['ectoderm', 'mesoderm', 'endoderm', 'none (separate lineage)']:
        if germ_layer not in hierarchy:
            continue

        group_names = hierarchy[germ_layer]
        total_celltypes = sum(
            tissue_groups[group_name]['n_celltypes']
            for group_name in group_names
        )

        lines.append(f"- **{germ_layer.capitalize()}**: {len(group_names)} groups, {total_celltypes} celltypes")

    lines.extend([
        "",
        "## Major Changes from Original Groupings",
        ""
    ])

    for change in validation_summary['major_changes']:
        lines.append(f"- {change.replace('_', ' ').title()}")

    lines.extend([
        "",
        "## Key Biological Insights",
        "",
        "### 1. Cardiac vs Skeletal Muscle Separation",
        "- **Cardiac muscle**: Anterior lateral plate mesoderm (nkx2.5, gata4)",
        "- **Skeletal muscle**: Paraxial mesoderm/somites (myod, myf5)",
        "- **Implication**: Different developmental origins despite both being 'muscle'",
        "",
        "### 2. Blood vs Vasculature Separation",
        "- **Blood/Hematopoietic**: Circulating cells (gata1, pu.1)",
        "- **Vascular/Endothelial**: Vessel walls (fli1a, kdrl)",
        "- **Implication**: Different cell types from same lateral plate origin",
        "",
        "### 3. Neural Crest Expansion",
        "- Pigment cells (melanocyte, xanthophore)",
        "- Cranial skeleton (cranial cartilage, chondrocranium)",
        "- Peripheral glia (Schwann cells)",
        "- **Implication**: Diverse fates from common neural crest origin",
        "",
        "## Usage in Reward Functions",
        "",
        "These validated groupings can be used for:",
        "",
        "1. **Threshold-based clustering** (Section 3.1.3 in REWARD_FUNCTION_DESIGN_DEEP_DIVE.md)",
        "   - Define 'similar' group as same tissue group",
        "   - Define 'dissimilar' group as different tissue groups",
        "",
        "2. **Hierarchical penalty structures** (Section 4.4 in REWARD_FUNCTION_DESIGN_DEEP_DIVE.md)",
        "   - Distance 1: Same tissue group",
        "   - Distance 2: Same germ layer, different tissue",
        "   - Distance 3: Different germ layer",
        "",
        "3. **Tiered optimization** (TIERED_OPTIMIZATION_STRATEGY.md)",
        "   - Stage 1: Broad tissue specificity (germ layer level)",
        "   - Stage 2: Tissue group specificity",
        "   - Stage 3: Celltype-specific refinement",
        "",
        "## Files Generated",
        "",
        "1. `tissue_hierarchy_tree.png` - Hierarchical tree diagram",
        "2. `tissue_group_sizes.png` - Bar plot of group sizes",
        "3. `tissue_sunburst.png` - Sunburst plot of hierarchy",
        "4. `validation_status_distribution.png` - Validation status breakdown",
        "5. `tissue_groups_reference_table.md` - Quick reference table",
        "",
        "## References",
        "",
        "- **Full validation**: `CELLTYPE_TISSUE_GROUPING_VALIDATION.md`",
        "- **JSON source**: `data/celltype_tissue_groups_refined.json`",
        "- **ZFIN ontology**: https://zfin.org/action/ontology/ontology-search",
        ""
    ])

    with open(output_path / 'tissue_groups_summary.md', 'w') as f:
        f.write('\n'.join(lines))

    print(f"✓ Created summary report: {output_path / 'tissue_groups_summary.md'}")


def main():
    parser = argparse.ArgumentParser(
        description='Visualize validated zebrafish tissue groupings'
    )
    parser.add_argument(
        '--json',
        type=str,
        default='data/celltype_tissue_groups_refined.json',
        help='Path to tissue groupings JSON file'
    )
    parser.add_argument(
        '--output',
        type=str,
        default='reports/figures/tissue_groups/',
        help='Output directory for figures'
    )

    args = parser.parse_args()

    # Load data
    print(f"Loading tissue groupings from: {args.json}")
    tissue_data = load_tissue_groups(args.json)

    # Create output directory
    output_path = Path(args.output)
    output_path.mkdir(parents=True, exist_ok=True)
    print(f"Output directory: {output_path}")
    print()

    # Generate visualizations
    print("Generating visualizations...")
    plot_hierarchical_tree(tissue_data, output_path)
    plot_group_sizes_barplot(tissue_data, output_path)
    plot_germ_layer_sunburst(tissue_data, output_path)
    plot_validation_status(tissue_data, output_path)

    # Generate tables and reports
    print("\nGenerating reference materials...")
    create_comparison_table(tissue_data, output_path)
    create_summary_report(tissue_data, output_path)

    print("\n" + "="*60)
    print("✓ All visualizations and reports generated successfully!")
    print(f"  Output location: {output_path}")
    print("="*60)


if __name__ == '__main__':
    main()
