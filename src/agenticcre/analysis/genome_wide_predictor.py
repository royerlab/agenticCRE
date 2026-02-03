#!/usr/bin/env python3
"""
Genome-Wide Promoter Activity Predictor

This module provides infrastructure for parallelized genome-wide promoter
activity prediction using DanioDecima model across SLURM array jobs.

Classes:
    GenomeWidePredictor: Main predictor class for batch processing

Functions:
    load_gene_data: Load gene metadata and sequences
    get_n_batches: Calculate total number of batches

Author: Claude Code & Computational Biology Team
Date: 2025-12-12
"""

import numpy as np
import pandas as pd
from pathlib import Path
from typing import Dict, List, Tuple
from tqdm import tqdm


class GenomeWidePredictor:
    """
    Parallelization-friendly predictor for genome-wide promoter activity.

    This class supports SLURM array job parallelization by processing
    individual batches of genes independently with checkpoint/resume capability.
    """

    def __init__(
        self,
        checkpoint_dir: str,
        gene_metadata: pd.DataFrame,
        promoter_sequences: Dict[str, str],
        output_dir: str = "results/all_promoters_analysis",
        batch_size: int = 512
    ):
        """
        Initialize predictor with DanioDecima model.

        Args:
            checkpoint_dir: Path to DanioDecima checkpoint
            gene_metadata: DataFrame with gene info (from sanity check)
            promoter_sequences: Dict of gene_id -> 200bp sequence
            output_dir: Directory for outputs
            batch_size: Genes per batch (default: 512)
        """
        self.checkpoint_dir = checkpoint_dir
        self.gene_metadata = gene_metadata
        self.promoter_sequences = promoter_sequences
        self.output_dir = Path(output_dir)
        self.batch_size = batch_size

        # Create output directories
        self.batches_dir = self.output_dir / "batches"
        self.batches_dir.mkdir(parents=True, exist_ok=True)

        # Initialize ZebrafishDecimaTools (lazy loaded)
        self.tools = None

    def _load_model(self):
        """Lazy load model (60-90s overhead)."""
        if self.tools is None:
            from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

            print("Loading DanioDecima model...")
            self.tools = ZebrafishDecimaTools(
                checkpoint_dir=self.checkpoint_dir,
                genome='GRCz11',
                tss_location=('4', 29480218),  # Standard chr4 locus
                window_size=524288,
                tss_offset=163840
            )
            print(f"✓ Model loaded from {self.checkpoint_dir}")

    def predict_single_batch(self, batch_idx: int) -> Tuple[np.ndarray, List[str]]:
        """
        Predict activity for a single batch of genes.

        Args:
            batch_idx: Batch index (0-48 for 49 total batches)

        Returns:
            predictions: np.ndarray (n_genes, 304)
            gene_ids: List of gene IDs in this batch
        """
        # Load model if not already loaded
        self._load_model()

        # Get gene indices for this batch
        start_idx = batch_idx * self.batch_size
        end_idx = min(start_idx + self.batch_size, len(self.gene_metadata))

        batch_genes = self.gene_metadata.iloc[start_idx:end_idx]
        gene_ids = batch_genes['gene_id'].tolist()

        print(f"\nBatch {batch_idx}: Processing genes {start_idx}-{end_idx-1}")
        print(f"  Total genes in batch: {len(gene_ids)}")

        # Predict for each gene
        predictions = []
        failed_count = 0

        for gene_id in tqdm(gene_ids, desc=f"Batch {batch_idx}"):
            try:
                seq = self.promoter_sequences[gene_id]

                # Convert to uppercase (model requires uppercase sequences)
                seq = seq.upper()

                # Predict activity (304 tasks)
                pred = self.tools.predict_activity(
                    element_sequence=seq,
                    cargo_seq='',  # No cargo for promoters
                    return_numpy=True
                )

                predictions.append(pred)

            except Exception as e:
                print(f"  Warning: Failed to predict {gene_id}: {e}")
                # Append NaN vector for failed predictions
                predictions.append(np.full(304, np.nan))
                failed_count += 1

        predictions_array = np.vstack(predictions)  # Shape: (n_genes, 304)

        print(f"✓ Batch {batch_idx} complete: {predictions_array.shape}")
        if failed_count > 0:
            print(f"  ⚠ {failed_count} predictions failed (NaN vectors)")

        return predictions_array, gene_ids

    def save_batch(self, batch_idx: int, predictions: np.ndarray, gene_ids: List[str]):
        """Save batch checkpoint as NPZ file."""
        batch_file = self.batches_dir / f"batch_{batch_idx:03d}.npz"

        np.savez(
            batch_file,
            predictions=predictions,
            gene_ids=np.array(gene_ids)
        )

        print(f"  Saved: {batch_file}")

    def batch_exists(self, batch_idx: int) -> bool:
        """Check if batch checkpoint already exists."""
        batch_file = self.batches_dir / f"batch_{batch_idx:03d}.npz"
        return batch_file.exists()


def load_gene_data(output_dir: str = "results/all_promoters_analysis"):
    """
    Load gene metadata and sequences from sanity check.

    Args:
        output_dir: Directory containing gene_metadata.csv and promoter_sequences.fa

    Returns:
        gene_metadata: DataFrame with gene information
        promoter_sequences: Dict[gene_id, sequence]
    """
    from pyfaidx import Fasta

    output_path = Path(output_dir)

    # Load gene metadata
    print("Loading gene metadata...")
    gene_metadata = pd.read_csv(output_path / "gene_metadata.csv")
    print(f"  Loaded {len(gene_metadata):,} genes")

    # Load sequences from FASTA
    print("Loading promoter sequences...")
    fasta_file = output_path / "promoter_sequences.fa"
    fasta = Fasta(str(fasta_file))

    promoter_sequences = {}
    for record in fasta:
        gene_id = record.name.split('|')[0]
        promoter_sequences[gene_id] = str(record)

    print(f"  Loaded {len(promoter_sequences):,} sequences")

    return gene_metadata, promoter_sequences


def get_n_batches(gene_metadata: pd.DataFrame, batch_size: int = 512) -> int:
    """
    Calculate total number of batches.

    Args:
        gene_metadata: DataFrame with gene information
        batch_size: Number of genes per batch

    Returns:
        Number of batches needed
    """
    import math
    return math.ceil(len(gene_metadata) / batch_size)
