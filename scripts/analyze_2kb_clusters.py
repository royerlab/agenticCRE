#!/usr/bin/env python3
"""
Cluster biological enrichment analysis for 2kb promoters.

Analyzes the biological meaning of Leiden clusters by:
1. Extracting genes from each cluster
2. Running FishEnrichR pathway enrichment
3. Visualizing enrichment results

Usage:
    python scripts/analyze_2kb_clusters.py
"""

import os
import sys
import gzip
import time
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import scanpy as sc
import warnings
warnings.filterwarnings('ignore')

# Add utils to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from utils.FishEnrichR import FishEnrichR

# Configuration
INPUT_FILE = 'results/all_promoters_2kb_analysis/promoter_activity_matrix.csv'
GTF_FILE = '/hpc/reference/sequencing_alignment/alignment_references/zebrafish_genome_GRCz11/genes/genes.gtf.gz'
OUTPUT_DIR = 'results/all_promoters_analysis_comp'
CLUSTER_DIR = f'{OUTPUT_DIR}/cluster_gene_lists_2kb'
ENRICHMENT_DIR = f'{OUTPUT_DIR}/FishEnrichR_results_2kb'

# Clustering parameters
LEIDEN_RESOLUTION = 0.7

# FishEnrichR parameters
GENE_SET_LIBRARY = 'GO_Biological_Process_2018'  # or 'WikiPathways_2018'
TOP_N_TERMS = 10

# Visualization parameters
FIG_WIDTH = 12
BAR_HEIGHT = 0.35
P_VALUE_THRESHOLD = 0.05


def load_gene_id_mapping(gtf_path: str) -> dict:
    """Load Ensembl gene ID to gene symbol mapping from GTF file."""
    print(f"Loading gene mapping from {gtf_path}...")

    gene_map = {}

    with gzip.open(gtf_path, 'rt') as f:
        for line in f:
            if line.startswith('#'):
                continue

            fields = line.strip().split('\t')
            if len(fields) < 9:
                continue

            if fields[2] != 'gene':
                continue

            # Parse attributes
            attrs = fields[8]
            gene_id = None
            gene_name = None

            for attr in attrs.split(';'):
                attr = attr.strip()
                if attr.startswith('gene_id'):
                    gene_id = attr.split('"')[1]
                elif attr.startswith('gene_name'):
                    gene_name = attr.split('"')[1]

            if gene_id and gene_name:
                gene_map[gene_id] = gene_name

    print(f"  Loaded {len(gene_map)} gene ID -> symbol mappings")
    return gene_map


def load_activity_matrix(filepath: str) -> pd.DataFrame:
    """Load activity matrix from CSV and handle NaN values."""
    print(f"Loading {filepath}...")
    df = pd.read_csv(filepath, index_col=0)
    print(f"  Shape: {df.shape}")

    # Handle NaN values
    nan_rows = df.isna().any(axis=1).sum()
    if nan_rows > 0:
        print(f"  Found {nan_rows} rows with NaN values, dropping them...")
        df = df.dropna()
        print(f"  New shape: {df.shape}")

    return df


def compute_clustering(df: pd.DataFrame) -> sc.AnnData:
    """Create AnnData and compute clustering."""
    print("Computing clustering...")

    # Create AnnData
    adata = sc.AnnData(X=df.values)
    adata.obs_names = df.index.astype(str)
    adata.var_names = df.columns.astype(str)

    # Scale data
    print("  Scaling data...")
    sc.pp.scale(adata)

    # Compute neighbors
    print("  Computing neighbors...")
    sc.pp.neighbors(adata, random_state=42)

    # Leiden clustering
    print(f"  Running Leiden clustering (resolution={LEIDEN_RESOLUTION})...")
    sc.tl.leiden(adata, resolution=LEIDEN_RESOLUTION, random_state=42)

    n_clusters = len(adata.obs['leiden'].unique())
    print(f"  Found {n_clusters} clusters")

    return adata


def export_cluster_gene_lists(adata: sc.AnnData, gene_map: dict, output_dir: str) -> dict:
    """Export gene lists per cluster as text files."""
    print(f"\nExporting gene lists to {output_dir}...")

    cluster_genes = {}
    clusters = sorted(adata.obs['leiden'].unique(), key=int)

    for cluster in clusters:
        # Get gene IDs in this cluster
        mask = adata.obs['leiden'] == cluster
        gene_ids = adata.obs_names[mask].tolist()

        # Convert to gene symbols
        gene_symbols = []
        unmapped_count = 0
        for gid in gene_ids:
            if gid in gene_map:
                gene_symbols.append(gene_map[gid])
            else:
                unmapped_count += 1

        cluster_genes[cluster] = gene_symbols

        # Write to file
        output_file = os.path.join(output_dir, f'cluster_{cluster}_genes.txt')
        with open(output_file, 'w') as f:
            for gene in gene_symbols:
                f.write(f"{gene}\n")

        print(f"  Cluster {cluster}: {len(gene_symbols)} genes (symbols), {unmapped_count} unmapped")

    return cluster_genes


def run_fishenrichr_analysis(cluster_genes: dict, output_dir: str) -> dict:
    """Run FishEnrichR enrichment analysis on each cluster."""
    print(f"\nRunning FishEnrichR analysis ({GENE_SET_LIBRARY})...")

    enrichr = FishEnrichR()
    results = {}

    for cluster, genes in cluster_genes.items():
        print(f"  Analyzing cluster {cluster} ({len(genes)} genes)...")

        if len(genes) < 5:
            print(f"    Skipping - too few genes")
            results[cluster] = None
            continue

        try:
            # Submit gene list
            response = enrichr.analyze_genes(genes, description=f"Cluster_{cluster}")
            user_list_id = response.get('userListId')

            if not user_list_id:
                print(f"    Error: No userListId returned")
                results[cluster] = None
                continue

            # Small delay to avoid rate limiting
            time.sleep(0.5)

            # Get enrichment results
            enrichment = enrichr.get_enrichment(user_list_id, GENE_SET_LIBRARY)

            # Parse results
            if GENE_SET_LIBRARY in enrichment:
                terms = enrichment[GENE_SET_LIBRARY]

                # Convert to dataframe
                # FishEnrichR returns: [rank, term, pval, zscore, combined_score, overlapping_genes, adjusted_pval, ...]
                df_data = []
                for term_data in terms:
                    if len(term_data) >= 7:
                        df_data.append({
                            'rank': term_data[0],
                            'term': term_data[1],
                            'pvalue': term_data[2],
                            'zscore': term_data[3],
                            'combined_score': term_data[4],
                            'genes': term_data[5],
                            'adjusted_pvalue': term_data[6] if len(term_data) > 6 else term_data[2]
                        })

                if df_data:
                    df = pd.DataFrame(df_data)
                    df = df.sort_values('combined_score', ascending=False)

                    # Save to file
                    output_file = os.path.join(output_dir, f'cluster_{cluster}_enrichment.txt')
                    df.to_csv(output_file, sep='\t', index=False)

                    results[cluster] = df
                    print(f"    Found {len(df)} enriched terms")
                else:
                    results[cluster] = None
                    print(f"    No enrichment results")
            else:
                results[cluster] = None
                print(f"    No results for {GENE_SET_LIBRARY}")

        except Exception as e:
            print(f"    Error: {e}")
            results[cluster] = None

        # Delay between requests
        time.sleep(1)

    return results


def plot_enrichment_summary(enrichment_results: dict, cluster_genes: dict, output_dir: str):
    """Create summary visualization of enrichment results."""
    print("\nCreating enrichment visualizations...")

    # Get number of clusters with results
    valid_results = {k: v for k, v in enrichment_results.items() if v is not None and len(v) > 0}
    n_clusters = len(valid_results)

    if n_clusters == 0:
        print("  No enrichment results to visualize")
        return

    # Create color map matching UMAP colors
    cmap = plt.cm.tab20
    cluster_colors = {c: cmap(int(c) % 20) for c in enrichment_results.keys()}

    # Create individual plots for each cluster
    for cluster, df in valid_results.items():
        fig, ax = plt.subplots(figsize=(FIG_WIDTH, max(4, TOP_N_TERMS * 0.4)))

        # Get top N terms
        top_terms = df.head(TOP_N_TERMS).copy()

        # Truncate long term names
        top_terms['term_short'] = top_terms['term'].apply(
            lambda x: x[:50] + '...' if len(x) > 50 else x
        )

        # Create horizontal bar plot
        y_pos = np.arange(len(top_terms))
        bars = ax.barh(y_pos, top_terms['combined_score'], height=0.7)

        # Color bars by significance
        for i, (bar, pval) in enumerate(zip(bars, top_terms['pvalue'])):
            if pval > P_VALUE_THRESHOLD:
                bar.set_color('lightgray')
                bar.set_alpha(0.7)
            else:
                bar.set_color(cluster_colors[cluster])

        ax.set_yticks(y_pos)
        ax.set_yticklabels(top_terms['term_short'])
        ax.invert_yaxis()
        ax.set_xlabel('Combined Score')
        ax.set_title(f'Cluster {cluster} Enrichment ({len(cluster_genes[cluster])} genes)\n{GENE_SET_LIBRARY}')

        # Add legend
        from matplotlib.patches import Patch
        legend_elements = [
            Patch(facecolor=cluster_colors[cluster], label=f'p < {P_VALUE_THRESHOLD}'),
            Patch(facecolor='lightgray', alpha=0.7, label=f'p >= {P_VALUE_THRESHOLD}')
        ]
        ax.legend(handles=legend_elements, loc='lower right')

        plt.tight_layout()

        # Save individual plot
        output_file = os.path.join(output_dir, f'cluster_{cluster}_enrichment_barplot.png')
        plt.savefig(output_file, dpi=150, bbox_inches='tight')
        plt.close()
        print(f"  Saved {output_file}")

    # Create combined summary figure (top 3 terms per cluster)
    fig, axes = plt.subplots(
        nrows=min(n_clusters, 7),
        ncols=2 if n_clusters > 7 else 1,
        figsize=(16 if n_clusters > 7 else 12, min(n_clusters, 7) * 2.5)
    )

    if n_clusters == 1:
        axes = [axes]
    else:
        axes = axes.flatten() if hasattr(axes, 'flatten') else [axes]

    for idx, (cluster, df) in enumerate(sorted(valid_results.items(), key=lambda x: int(x[0]))):
        if idx >= len(axes):
            break

        ax = axes[idx]
        top_3 = df.head(3)

        # Truncate term names more aggressively for summary
        terms = [t[:35] + '...' if len(t) > 35 else t for t in top_3['term']]

        y_pos = np.arange(len(top_3))
        bars = ax.barh(y_pos, top_3['combined_score'], height=0.6)

        for bar, pval in zip(bars, top_3['pvalue']):
            if pval > P_VALUE_THRESHOLD:
                bar.set_color('lightgray')
            else:
                bar.set_color(cluster_colors[cluster])

        ax.set_yticks(y_pos)
        ax.set_yticklabels(terms, fontsize=8)
        ax.invert_yaxis()
        ax.set_xlabel('Combined Score', fontsize=8)
        ax.set_title(f'Cluster {cluster} (n={len(cluster_genes[cluster])})', fontsize=10)
        ax.tick_params(axis='both', labelsize=8)

    # Hide unused axes
    for idx in range(len(valid_results), len(axes)):
        axes[idx].set_visible(False)

    plt.suptitle(f'2kb Promoter Cluster Enrichment Summary\n({GENE_SET_LIBRARY}, Top 3 terms per cluster)',
                 fontsize=14, y=1.02)
    plt.tight_layout()

    # Save summary
    output_file = os.path.join(output_dir, 'cluster_enrichment_2kb_summary.png')
    plt.savefig(output_file, dpi=150, bbox_inches='tight')
    print(f"  Saved {output_file}")

    output_file = os.path.join(output_dir, 'cluster_enrichment_2kb_summary.pdf')
    plt.savefig(output_file, bbox_inches='tight')
    print(f"  Saved {output_file}")

    plt.close()


def create_cluster_summary_table(enrichment_results: dict, cluster_genes: dict, output_dir: str):
    """Create a summary table of top enriched terms per cluster."""
    print("\nCreating cluster summary table...")

    summary_data = []

    for cluster in sorted(enrichment_results.keys(), key=int):
        df = enrichment_results[cluster]
        n_genes = len(cluster_genes[cluster])

        if df is not None and len(df) > 0:
            # Get top 3 significant terms
            sig_terms = df[df['pvalue'] < P_VALUE_THRESHOLD].head(3)
            top_terms = ', '.join(sig_terms['term'].tolist()[:3]) if len(sig_terms) > 0 else 'No significant terms'
            top_pval = sig_terms['pvalue'].min() if len(sig_terms) > 0 else 1.0
        else:
            top_terms = 'No results'
            top_pval = 1.0

        summary_data.append({
            'Cluster': cluster,
            'N_Genes': n_genes,
            'Top_Terms': top_terms,
            'Min_Pvalue': f'{top_pval:.2e}'
        })

    summary_df = pd.DataFrame(summary_data)
    output_file = os.path.join(output_dir, 'cluster_enrichment_2kb_table.csv')
    summary_df.to_csv(output_file, index=False)
    print(f"  Saved {output_file}")

    # Print table
    print("\n" + "=" * 80)
    print("Cluster Summary")
    print("=" * 80)
    for _, row in summary_df.iterrows():
        print(f"Cluster {row['Cluster']:>2} ({row['N_Genes']:>4} genes): {row['Top_Terms'][:60]}")


def main():
    print("=" * 70)
    print("2kb Promoter Cluster Biological Enrichment Analysis")
    print("=" * 70)

    # Ensure output directories exist
    os.makedirs(CLUSTER_DIR, exist_ok=True)
    os.makedirs(ENRICHMENT_DIR, exist_ok=True)

    # Load gene ID mapping
    gene_map = load_gene_id_mapping(GTF_FILE)

    # Load activity matrix
    df = load_activity_matrix(INPUT_FILE)

    # Compute clustering
    adata = compute_clustering(df)

    # Export gene lists per cluster
    cluster_genes = export_cluster_gene_lists(adata, gene_map, CLUSTER_DIR)

    # Run FishEnrichR analysis
    enrichment_results = run_fishenrichr_analysis(cluster_genes, ENRICHMENT_DIR)

    # Create visualizations
    plot_enrichment_summary(enrichment_results, cluster_genes, OUTPUT_DIR)

    # Create summary table
    create_cluster_summary_table(enrichment_results, cluster_genes, OUTPUT_DIR)

    print("\n" + "=" * 70)
    print("Analysis complete!")
    print("=" * 70)
    print(f"\nOutput files:")
    print(f"  Gene lists: {CLUSTER_DIR}/")
    print(f"  Enrichment results: {ENRICHMENT_DIR}/")
    print(f"  Summary figures: {OUTPUT_DIR}/cluster_enrichment_2kb_summary.png/pdf")
    print(f"  Summary table: {OUTPUT_DIR}/cluster_enrichment_2kb_table.csv")


if __name__ == '__main__':
    main()
