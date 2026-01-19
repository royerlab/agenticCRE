#!/usr/bin/env python3
"""
Modular sequence evaluation pipeline: TF motif scanning + biological pathway interpretation

This script provides modular functions to:
1. Scan sequences for TF binding motifs (JASPAR database)
2. Calculate ISM weights for motifs (importance scores)
3. Annotate motifs with biological pathways (ZFIN, FishEnrichR)
4. Generate human-interpretable evaluation scores
5. Create visualizations (ISM heatmaps, motif logos)

Usage:
    # As a module
    from evaluate_sequence import scan_for_motifs, evaluate_sequence

    # As a script
    python scripts/evaluate_sequence.py \
        --sequence "ATCG..." \
        --ism_scores path/to/ism_scores.npy \
        --celltype "myotome" \
        --timepoint "16hpf" \
        --output_dir results/evaluation

Author: Yang-Joon Kim
Date: December 8, 2025
"""

# ==============================================================================
# CRITICAL: Set genomepy cache environment BEFORE any imports
# This prevents cache corruption issues with genomepy
# ==============================================================================
import os
import tempfile

# Create isolated genomepy cache in temp directory
_temp_dir = tempfile.gettempdir()
_cache_id = f"genomepy_cache_{os.getpid()}"
os.environ['GENOMEPY_CACHE_DIR'] = os.path.join(_temp_dir, _cache_id)
os.environ['GENOMEPY_CONFIG_DIR'] = os.path.join(_temp_dir, f"{_cache_id}_config")

# Unset conflicting cache variables
if 'XDG_CACHE_HOME' in os.environ:
    del os.environ['XDG_CACHE_HOME']
print("GENOMEPY_CACHE_DIR: ", os.environ['GENOMEPY_CACHE_DIR'])
print("GENOMEPY_CONFIG_DIR: ", os.environ['GENOMEPY_CONFIG_DIR'])
print("XDG_CACHE_HOME: ", os.environ['XDG_CACHE_HOME'])

# ==============================================================================
# Now safe to import other modules
# ==============================================================================
import sys
from pathlib import Path
import argparse
from typing import Dict, List, Optional, Tuple
import warnings
warnings.filterwarnings('ignore')

# Add src to path
repo_root = Path(__file__).parent.parent
sys.path.insert(0, str(repo_root / "src"))

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import logomaker

# Grelu for motif scanning
from grelu.interpret.motifs import scan_sequences

# ==============================================================================
# Core Function 1: Motif Scanning with ISM Weights
# ==============================================================================

def scan_for_motifs(
    sequence: str,
    ism_scores: Optional[np.ndarray] = None,
    motif_db: Optional[str] = None,
    pval_threshold: float = 0.0001,
    return_top_n: Optional[int] = None
) -> pd.DataFrame:
    """
    Scan DNA sequence for TF motifs and calculate ISM weights.

    This is the core function that starts the evaluation pipeline.

    Parameters
    ----------
    sequence : str
        DNA sequence to scan (e.g., 200bp regulatory element)
    ism_scores : np.ndarray, optional
        ISM importance scores (length = len(sequence))
        If provided, calculates mean absolute ISM weight for each motif
        If None, only returns motif positions without importance weighting
    motif_db : str, optional
        Path to MEME format motif database file
        If None, uses default grelu vertebrate consensus PWMs
    pval_threshold : float, default 0.0001
        P-value threshold for motif significance (more stringent than 0.05)
    return_top_n : int, optional
        If provided, return only top N motifs by ISM weight (requires ism_scores)

    Returns
    -------
    pd.DataFrame
        Motif hits with columns:
        - motif_name: TF name (e.g., 'GATA', 'SOX')
        - motif_id: Motif ID from database
        - start: Start position in sequence (0-based)
        - end: End position in sequence
        - strand: '+' or '-'
        - score: Motif match score
        - pvalue: Statistical significance
        - ism_weight: Mean absolute ISM score in motif region (if ism_scores provided)
        - sequence: Actual DNA sequence of motif match

    Examples
    --------
    >>> # Basic motif scanning with default database
    >>> motifs_df = scan_for_motifs(sequence="ATCGATCG...", pval_threshold=0.0001)

    >>> # With ISM importance weighting
    >>> ism_scores = np.load("ism_scores.npy")  # shape: (200,)
    >>> motifs_df = scan_for_motifs(sequence, ism_scores, return_top_n=10)

    >>> # With custom MEME file
    >>> motifs_df = scan_for_motifs(sequence, motif_db="/path/to/jaspar.meme")
    """

    # Validate inputs
    if not sequence or not isinstance(sequence, str):
        raise ValueError("sequence must be a non-empty string")

    sequence = sequence.upper()
    if not all(base in 'ATCGN' for base in sequence):
        raise ValueError("sequence contains invalid characters (only ATCGN allowed)")

    if ism_scores is not None:
        if len(ism_scores) != len(sequence):
            raise ValueError(
                f"ism_scores length ({len(ism_scores)}) must match "
                f"sequence length ({len(sequence)})"
            )

    # Use default grelu motif database if not specified
    if motif_db is None:
        import grelu
        import os
        grelu_path = os.path.dirname(grelu.__file__)
        motif_db = os.path.join(grelu_path, 'resources', 'meme',
                                'jvierstra_consensus_pwms.meme')

    print(f"Scanning sequence (length={len(sequence)}) for TF motifs...")
    print(f"  Database: {os.path.basename(motif_db) if os.path.exists(motif_db) else motif_db}")
    print(f"  P-value threshold: {pval_threshold}")

    # Scan for motifs using grelu (correct API)
    try:
        import os
        motif_hits_df = scan_sequences(
            seqs=[sequence],  # Correct parameter name
            motifs=motif_db,  # Path to MEME file
            pthresh=pval_threshold,  # Correct parameter name
            rc=True  # Scan both strands
        )
    except Exception as e:
        print(f"Warning: Motif scanning failed: {e}")
        import traceback
        traceback.print_exc()
        print("Returning empty dataframe")
        return pd.DataFrame(columns=[
            'motif_name', 'motif_id', 'start', 'end', 'strand',
            'score', 'pvalue', 'ism_weight', 'sequence'
        ])

    # Process motif hits
    if len(motif_hits_df) == 0:
        print(f"  ⚠ No motifs found (threshold={pval_threshold})")
        return pd.DataFrame(columns=[
            'motif_name', 'motif_id', 'start', 'end', 'strand',
            'score', 'pvalue', 'ism_weight', 'sequence'
        ])

    motif_results = []

    for _, hit in motif_hits_df.iterrows():
        start = int(hit['start'])
        end = int(hit['end'])

        # Ensure valid positions
        start = max(0, min(start, len(sequence)))
        end = max(start + 1, min(end, len(sequence)))

        # Calculate ISM weight if scores provided
        if ism_scores is not None:
            # Mean absolute ISM weight in motif region
            ism_weight = float(np.mean(np.abs(ism_scores[start:end])))
        else:
            ism_weight = np.nan

        # Extract motif name (format: "AC0001:GATA_PROP:GATA")
        motif_full = hit['motif']
        motif_parts = motif_full.split(':')
        motif_id = motif_parts[0] if len(motif_parts) > 0 else motif_full
        motif_name = motif_parts[-1] if len(motif_parts) > 0 else motif_full

        motif_results.append({
            'motif_name': motif_name,
            'motif_id': motif_id,
            'start': start,
            'end': end,
            'strand': hit['strand'],
            'score': float(hit['score']),
            'pvalue': float(hit['pval']),
            'ism_weight': ism_weight,
            'sequence': sequence[start:end]
        })

    # Create dataframe
    motifs_df = pd.DataFrame(motif_results)

    # Sort by ISM weight if available, otherwise by score
    if ism_scores is not None and 'ism_weight' in motifs_df.columns:
        motifs_df = motifs_df.sort_values('ism_weight', ascending=False)
    else:
        motifs_df = motifs_df.sort_values('score', ascending=False)

    # Filter to top N if requested
    if return_top_n is not None and len(motifs_df) > return_top_n:
        motifs_df = motifs_df.head(return_top_n)

    print(f"  ✓ Found {len(motifs_df)} motifs")

    if ism_scores is not None and len(motifs_df) > 0:
        print(f"  Top 3 motifs by ISM weight:")
        for idx, row in motifs_df.head(3).iterrows():
            print(f"    - {row['motif_name']}: ISM weight={row['ism_weight']:.3f}, "
                  f"pos={row['start']}-{row['end']}")
    elif len(motifs_df) > 0:
        print(f"  Top 3 motifs by score:")
        for idx, row in motifs_df.head(3).iterrows():
            print(f"    - {row['motif_name']}: score={row['score']:.1f}, "
                  f"pos={row['start']}-{row['end']}")

    return motifs_df


# ==============================================================================
# Core Function 2: Biological Pathway Annotation (Placeholder)
# ==============================================================================

def annotate_motifs_with_pathways(
    motifs_df: pd.DataFrame,
    celltype: Optional[str] = None,
    timepoint: Optional[str] = None,
    use_zfin: bool = True,
    use_fishenrichr: bool = False
) -> pd.DataFrame:
    """
    Annotate TF motifs with biological pathways from ZFIN and/or FishEnrichR.

    NOTE: This is a placeholder function for future implementation.
    Currently returns motifs_df with empty pathway columns.

    Future implementation will:
    1. Query ZFIN database for TF → pathway mappings
    2. Use FishEnrichR API for enrichment analysis
    3. Annotate with developmental stage relevance
    4. Add celltype-specific pathway information

    Parameters
    ----------
    motifs_df : pd.DataFrame
        Motifs from scan_for_motifs()
    celltype : str, optional
        Target celltype (e.g., 'myotome', 'neural_crest')
    timepoint : str, optional
        Developmental timepoint (e.g., '16hpf')
    use_zfin : bool, default True
        Query ZFIN database
    use_fishenrichr : bool, default False
        Use FishEnrichR API

    Returns
    -------
    pd.DataFrame
        motifs_df with additional columns:
        - pathways: List of associated biological pathways
        - pathway_categories: Broad categories (e.g., 'Development', 'Signaling')
        - celltype_relevance: Relevance score for target celltype (0-1)
        - references: ZFIN references
    """

    print("\n" + "="*70)
    print("PATHWAY ANNOTATION (Placeholder)")
    print("="*70)
    print("⚠ This function is not yet implemented.")
    print("  Will integrate ZFIN and FishEnrichR in future versions.")
    print("  For now, returning motifs without pathway annotations.\n")

    # Add placeholder columns
    motifs_df['pathways'] = ''
    motifs_df['pathway_categories'] = ''
    motifs_df['celltype_relevance'] = np.nan
    motifs_df['references'] = ''

    return motifs_df


# ==============================================================================
# Core Function 3: Sequence Scoring Framework
# ==============================================================================

def compute_sequence_score(
    motifs_df: pd.DataFrame,
    celltype_context: Optional[str] = None,
    weighting_scheme: str = 'ism_weighted'
) -> Dict[str, float]:
    """
    Compute interpretable quality score for synthetic sequence.

    Scoring framework combines:
    1. Motif diversity (number of unique TF families)
    2. ISM-weighted importance (sum of ISM weights)
    3. Statistical significance (mean -log10(p-value))
    4. Pathway relevance (if pathway annotations available)

    Parameters
    ----------
    motifs_df : pd.DataFrame
        Motifs from scan_for_motifs() and annotate_motifs_with_pathways()
    celltype_context : str, optional
        Target celltype for context-specific scoring
    weighting_scheme : str, default 'ism_weighted'
        Scoring scheme:
        - 'ism_weighted': Prioritize ISM importance
        - 'significance': Prioritize statistical significance
        - 'diversity': Prioritize motif diversity
        - 'balanced': Equal weighting of all factors

    Returns
    -------
    dict
        Score components:
        - total_score: Overall quality score (0-100)
        - motif_diversity: Number of unique TF families
        - mean_ism_weight: Average ISM weight across motifs
        - mean_significance: Average -log10(pvalue)
        - pathway_relevance: Pathway relevance score (if available)
        - interpretation: Human-readable interpretation string
    """

    if len(motifs_df) == 0:
        return {
            'total_score': 0.0,
            'motif_diversity': 0,
            'mean_ism_weight': 0.0,
            'mean_significance': 0.0,
            'pathway_relevance': 0.0,
            'interpretation': 'No motifs found - sequence may lack TF binding sites'
        }

    # Component 1: Motif diversity (unique TF families)
    motif_diversity = motifs_df['motif_name'].nunique()

    # Component 2: Mean ISM weight (if available)
    if 'ism_weight' in motifs_df.columns and not motifs_df['ism_weight'].isna().all():
        mean_ism_weight = motifs_df['ism_weight'].mean()
    else:
        mean_ism_weight = 0.0

    # Component 3: Mean significance (-log10 p-value)
    mean_significance = -np.log10(motifs_df['pvalue'].clip(lower=1e-300)).mean()

    # Component 4: Pathway relevance (placeholder)
    if 'celltype_relevance' in motifs_df.columns:
        pathway_relevance = motifs_df['celltype_relevance'].mean()
    else:
        pathway_relevance = 0.0

    # Normalize components to 0-100 scale
    diversity_score = min(motif_diversity * 10, 100)  # Cap at 10 TFs
    ism_score = min(mean_ism_weight * 20, 100)  # Assuming max ISM ~5
    significance_score = min(mean_significance * 5, 100)  # Assuming max -log10(p) ~20
    pathway_score = pathway_relevance * 100  # Already 0-1

    # Weighted total score
    if weighting_scheme == 'ism_weighted':
        total_score = (0.5 * ism_score +
                      0.25 * diversity_score +
                      0.15 * significance_score +
                      0.10 * pathway_score)
    elif weighting_scheme == 'significance':
        total_score = (0.5 * significance_score +
                      0.25 * diversity_score +
                      0.15 * ism_score +
                      0.10 * pathway_score)
    elif weighting_scheme == 'diversity':
        total_score = (0.5 * diversity_score +
                      0.25 * ism_score +
                      0.15 * significance_score +
                      0.10 * pathway_score)
    else:  # balanced
        total_score = (0.25 * diversity_score +
                      0.25 * ism_score +
                      0.25 * significance_score +
                      0.25 * pathway_score)

    # Generate interpretation
    if total_score >= 75:
        interpretation = "Excellent - high-quality regulatory sequence with strong TF binding"
    elif total_score >= 50:
        interpretation = "Good - moderate TF binding with reasonable diversity"
    elif total_score >= 25:
        interpretation = "Fair - some TF binding sites present, but limited importance"
    else:
        interpretation = "Poor - weak TF binding or low diversity"

    return {
        'total_score': float(total_score),
        'motif_diversity': int(motif_diversity),
        'mean_ism_weight': float(mean_ism_weight),
        'mean_significance': float(mean_significance),
        'pathway_relevance': float(pathway_relevance),
        'interpretation': interpretation
    }


# ==============================================================================
# Visualization Function 1: ISM Heatmap
# ==============================================================================

def plot_ism_heatmap(
    sequence: str,
    ism_scores: np.ndarray,
    motifs_df: Optional[pd.DataFrame] = None,
    output_path: Optional[Path] = None,
    figsize: Tuple[int, int] = (20, 6)
) -> None:
    """
    Plot ISM importance scores as heatmap with optional motif annotations.

    Parameters
    ----------
    sequence : str
        DNA sequence
    ism_scores : np.ndarray
        ISM scores, shape (len(sequence),) or (len(sequence), 4)
        If 2D, averages across bases
    motifs_df : pd.DataFrame, optional
        Motifs to annotate on heatmap
    output_path : Path, optional
        Save path for figure
    figsize : tuple, default (20, 6)
        Figure size
    """

    # Handle 2D ISM scores (average across bases)
    if ism_scores.ndim == 2:
        ism_scores_1d = np.mean(np.abs(ism_scores), axis=1)
    else:
        ism_scores_1d = np.abs(ism_scores)

    fig, ax = plt.subplots(figsize=figsize)

    # Plot as bar chart (clearer than heatmap for 1D)
    positions = np.arange(len(sequence))
    ax.bar(positions, ism_scores_1d, color='steelblue', alpha=0.7, edgecolor='none')

    # Add sequence annotation at bottom
    for i, base in enumerate(sequence):
        ax.text(i, -0.05 * ism_scores_1d.max(), base,
               ha='center', va='top', fontsize=6, family='monospace',
               color='black')

    # Annotate motifs if provided
    if motifs_df is not None and len(motifs_df) > 0:
        for idx, row in motifs_df.head(10).iterrows():  # Top 10 motifs
            start, end = row['start'], row['end']

            # Highlight motif region
            ax.axvspan(start, end, alpha=0.2, color='red', zorder=0)

            # Add motif name
            mid = (start + end) / 2
            ax.text(mid, ism_scores_1d.max() * 1.05, row['motif_name'],
                   ha='center', va='bottom', fontsize=8, rotation=45,
                   color='darkred', fontweight='bold')

    ax.set_xlabel('Position in Sequence', fontsize=12)
    ax.set_ylabel('ISM Importance Score (|Δ Activity|)', fontsize=12)
    ax.set_title('In Silico Mutagenesis: Position Importance', fontsize=14, fontweight='bold')
    ax.set_xlim(-1, len(sequence))
    ax.set_ylim(bottom=-0.1 * ism_scores_1d.max())
    ax.grid(axis='y', alpha=0.3)

    plt.tight_layout()

    if output_path:
        plt.savefig(output_path, dpi=300, bbox_inches='tight')
        print(f"  ✓ Saved ISM heatmap: {output_path}")

    plt.close()


# ==============================================================================
# Visualization Function 2: Motif Sequence Logos
# ==============================================================================

def plot_motif_logos(
    motifs_df: pd.DataFrame,
    output_dir: Path,
    top_n: int = 10,
    by_column: str = 'ism_weight'
) -> None:
    """
    Generate sequence logos for top N motifs.

    Parameters
    ----------
    motifs_df : pd.DataFrame
        Motifs from scan_for_motifs()
    output_dir : Path
        Directory to save logo images
    top_n : int, default 10
        Number of top motifs to plot
    by_column : str, default 'ism_weight'
        Column to sort by ('ism_weight', 'score', 'pvalue')
    """

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    if len(motifs_df) == 0:
        print("  ⚠ No motifs to plot")
        return

    # Sort by specified column
    if by_column in motifs_df.columns and not motifs_df[by_column].isna().all():
        ascending = (by_column == 'pvalue')  # Lower p-value is better
        motifs_df_sorted = motifs_df.sort_values(by_column, ascending=ascending)
    else:
        motifs_df_sorted = motifs_df

    # Get top N
    top_motifs = motifs_df_sorted.head(top_n)

    print(f"\nGenerating sequence logos for top {len(top_motifs)} motifs...")

    for idx, (_, row) in enumerate(top_motifs.iterrows(), 1):
        motif_seq = row['sequence']
        motif_name = row['motif_name'].replace('/', '_').replace(' ', '_')

        # Create position frequency matrix
        # For single sequence, use uniform distribution
        # (In real implementation, would use PWM from JASPAR)
        try:
            counts_mat = logomaker.alignment_to_matrix([motif_seq])

            # Generate logo
            fig, ax = plt.subplots(figsize=(len(motif_seq) * 0.5, 2))
            logo = logomaker.Logo(counts_mat, ax=ax, color_scheme='classic')
            logo.style_spines(visible=False)

            # Add title with metadata
            title = f"{row['motif_name']}"
            if 'ism_weight' in row and not pd.isna(row['ism_weight']):
                title += f" (ISM weight: {row['ism_weight']:.3f})"
            title += f"\nPos: {row['start']}-{row['end']}, p={row['pvalue']:.2e}"

            ax.set_title(title, fontsize=10)
            ax.set_xlabel('Position', fontsize=8)
            ax.set_ylabel('Bits', fontsize=8)

            # Save
            output_path = output_dir / f"motif_{idx:03d}_{motif_name}.png"
            plt.tight_layout()
            plt.savefig(output_path, dpi=150, bbox_inches='tight')
            plt.close()

            if idx <= 3:
                print(f"  ✓ Saved: {output_path.name}")

        except Exception as e:
            print(f"  ⚠ Failed to generate logo for {motif_name}: {e}")
            plt.close()

    print(f"  ✓ Generated {len(top_motifs)} motif logos in {output_dir}")


# ==============================================================================
# Core Function 4: Complete Evaluation Pipeline
# ==============================================================================

def evaluate_sequence(
    sequence: str,
    ism_scores: Optional[np.ndarray] = None,
    celltype: Optional[str] = None,
    timepoint: Optional[str] = None,
    output_dir: Optional[Path] = None,
    motif_pval_threshold: float = 0.0001,
    motif_top_n: int = 50,
    generate_plots: bool = True
) -> Dict:
    """
    Complete evaluation pipeline for a synthetic regulatory sequence.

    This is the main entry point for evaluating sequences.

    Parameters
    ----------
    sequence : str
        DNA sequence to evaluate (e.g., 200bp)
    ism_scores : np.ndarray, optional
        ISM importance scores
    celltype : str, optional
        Target celltype
    timepoint : str, optional
        Developmental timepoint
    output_dir : Path, optional
        Output directory for results and visualizations
    motif_pval_threshold : float, default 0.0001
        Motif p-value threshold
    motif_top_n : int, default 50
        Number of top motifs to analyze
    generate_plots : bool, default True
        Generate visualization plots

    Returns
    -------
    dict
        Evaluation results:
        - sequence: Input sequence
        - motifs_df: Dataframe of TF motifs
        - score: Sequence quality score
        - metadata: Celltype, timepoint, etc.
        - output_files: Paths to generated files
    """

    print("\n" + "="*70)
    print("SEQUENCE EVALUATION PIPELINE")
    print("="*70)
    print(f"Sequence length: {len(sequence)}")
    print(f"Celltype: {celltype or 'Not specified'}")
    print(f"Timepoint: {timepoint or 'Not specified'}")
    print("="*70 + "\n")

    # Step 1: Scan for motifs
    print("Step 1: Scanning for TF motifs...")
    motifs_df = scan_for_motifs(
        sequence=sequence,
        ism_scores=ism_scores,
        pval_threshold=motif_pval_threshold,
        return_top_n=motif_top_n
    )

    # Step 2: Annotate with pathways (placeholder)
    print("\nStep 2: Annotating with biological pathways...")
    motifs_df = annotate_motifs_with_pathways(
        motifs_df,
        celltype=celltype,
        timepoint=timepoint
    )

    # Step 3: Compute sequence score
    print("\nStep 3: Computing sequence quality score...")
    score_dict = compute_sequence_score(motifs_df, celltype_context=celltype)

    print(f"\n{'─'*70}")
    print("EVALUATION SCORE")
    print(f"{'─'*70}")
    print(f"  Total Score:        {score_dict['total_score']:.1f}/100")
    print(f"  Motif Diversity:    {score_dict['motif_diversity']} unique TFs")
    print(f"  Mean ISM Weight:    {score_dict['mean_ism_weight']:.3f}")
    print(f"  Mean Significance:  {score_dict['mean_significance']:.1f}")
    print(f"  Interpretation:     {score_dict['interpretation']}")
    print(f"{'─'*70}\n")

    # Step 4: Generate outputs
    output_files = {}

    if output_dir:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        # Save motifs CSV
        motifs_csv = output_dir / "motifs.csv"
        motifs_df.to_csv(motifs_csv, index=False)
        output_files['motifs_csv'] = motifs_csv
        print(f"✓ Saved motifs: {motifs_csv}")

        # Save score JSON
        import json
        score_json = output_dir / "evaluation_score.json"
        with open(score_json, 'w') as f:
            json.dump(score_dict, f, indent=2)
        output_files['score_json'] = score_json
        print(f"✓ Saved score: {score_json}")

        # Generate visualizations
        if generate_plots:
            print("\nStep 4: Generating visualizations...")

            # ISM heatmap
            if ism_scores is not None:
                ism_plot = output_dir / "ism_heatmap.png"
                plot_ism_heatmap(sequence, ism_scores, motifs_df, ism_plot)
                output_files['ism_heatmap'] = ism_plot

            # Motif logos
            logos_dir = output_dir / "motif_logos"
            plot_motif_logos(motifs_df, logos_dir, top_n=10)
            output_files['motif_logos_dir'] = logos_dir

    # Return complete results
    return {
        'sequence': sequence,
        'motifs_df': motifs_df,
        'score': score_dict,
        'metadata': {
            'celltype': celltype,
            'timepoint': timepoint,
            'sequence_length': len(sequence)
        },
        'output_files': output_files
    }


# ==============================================================================
# Command-Line Interface
# ==============================================================================

def main():
    """CLI for evaluate_sequence.py"""

    parser = argparse.ArgumentParser(
        description='Evaluate synthetic regulatory sequence with TF motifs and biological pathways',
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    parser.add_argument('--sequence', type=str, required=True,
                       help='DNA sequence to evaluate (or path to FASTA file)')
    parser.add_argument('--ism_scores', type=str,
                       help='Path to ISM scores (.npy file)')
    parser.add_argument('--celltype', type=str,
                       help='Target celltype name')
    parser.add_argument('--timepoint', type=str, default='16hpf',
                       help='Developmental timepoint')
    parser.add_argument('--output_dir', type=str, required=True,
                       help='Output directory for results')
    parser.add_argument('--motif_pval_threshold', type=float, default=0.0001,
                       help='Motif p-value threshold')
    parser.add_argument('--motif_top_n', type=int, default=50,
                       help='Number of top motifs to analyze')
    parser.add_argument('--no_plots', action='store_true',
                       help='Skip visualization generation')

    args = parser.parse_args()

    # Load sequence
    if Path(args.sequence).exists():
        # Read from FASTA file
        with open(args.sequence) as f:
            lines = f.readlines()
            sequence = ''.join(line.strip() for line in lines if not line.startswith('>'))
    else:
        # Use as direct sequence string
        sequence = args.sequence.upper()

    # Load ISM scores if provided
    ism_scores = None
    if args.ism_scores:
        ism_scores = np.load(args.ism_scores)

    # Run evaluation
    results = evaluate_sequence(
        sequence=sequence,
        ism_scores=ism_scores,
        celltype=args.celltype,
        timepoint=args.timepoint,
        output_dir=Path(args.output_dir),
        motif_pval_threshold=args.motif_pval_threshold,
        motif_top_n=args.motif_top_n,
        generate_plots=not args.no_plots
    )

    print("\n" + "="*70)
    print("✓ EVALUATION COMPLETE")
    print("="*70)
    print(f"Total score: {results['score']['total_score']:.1f}/100")
    print(f"Motifs found: {len(results['motifs_df'])}")
    if results['output_files']:
        print(f"Outputs saved to: {args.output_dir}")
    print("="*70 + "\n")


if __name__ == '__main__':
    main()
