"""
Genome-Wide Promoter Activity Prediction Module

This module implements genome-wide promoter activity analysis using DanioDecima model.
It provides functions for GTF parsing, sequence extraction, and batch prediction across
all zebrafish genes.

Key components:
1. GTF parsing and canonical TSS extraction
2. Promoter sequence extraction (200bp upstream)
3. Batch prediction with checkpointing
4. Quality control and validation

Usage:
    # Parse GTF and extract TSS
    gtf = load_gtf('/path/to/zebrafish.gtf')
    gene_metadata = extract_canonical_tss(gtf)
    gene_metadata = qc_gene_annotations(gene_metadata)

    # Extract sequences
    promoter_seqs = extract_promoter_sequences(gene_metadata)

    # Run predictions
    predictor = GenomeWidePredictor(
        checkpoint_dir='/path/to/checkpoint',
        gene_metadata=gene_metadata,
        promoter_sequences=promoter_seqs
    )
    activity_matrix = predictor.run_genome_wide()
"""

from pathlib import Path
from typing import Dict, List, Optional, Tuple
import numpy as np
import pandas as pd
import pyranges as pr
from tqdm import tqdm
import sys
import warnings

# Add parent directory to path for imports
repo_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(repo_root / "src"))

from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools


def load_gtf(gtf_path: str, gene_biotype: str = "protein_coding") -> pr.PyRanges:
    """
    Load GTF annotation file and filter to protein-coding genes.

    Args:
        gtf_path: Path to GTF file (e.g., Danio_rerio.GRCz11.110.gtf)
        gene_biotype: Filter by gene biotype (default: protein_coding)

    Returns:
        PyRanges object with filtered annotations

    Raises:
        FileNotFoundError: If GTF file not found
        ValueError: If GTF format is invalid

    Example:
        >>> gtf = load_gtf('/data/Danio_rerio.GRCz11.110.gtf')
        >>> print(f"Loaded {len(gtf)} annotations")
    """
    gtf_path = Path(gtf_path)

    if not gtf_path.exists():
        raise FileNotFoundError(f"GTF file not found: {gtf_path}")

    print(f"Loading GTF from {gtf_path}...")

    try:
        # Load GTF with PyRanges
        gtf = pr.read_gtf(str(gtf_path))

        print(f"  Total annotations: {len(gtf):,}")

        # Filter to protein-coding genes if biotype specified
        if gene_biotype is not None:
            if 'gene_biotype' in gtf.columns:
                gtf = gtf[gtf.gene_biotype == gene_biotype]
                print(f"  Filtered to {gene_biotype}: {len(gtf):,} annotations")
            else:
                warnings.warn(f"'gene_biotype' column not found in GTF. Skipping biotype filter.")

        return gtf

    except Exception as e:
        raise ValueError(f"Error parsing GTF file: {e}")


def extract_canonical_tss(gtf: pr.PyRanges, promoter_length: int = 200) -> pd.DataFrame:
    """
    Extract canonical TSS (transcription start site) for each gene.

    Selects the longest transcript per gene (by CDS length) as canonical.
    For each canonical transcript, extracts TSS and 200bp upstream promoter region.

    Args:
        gtf: PyRanges object with GTF annotations
        promoter_length: Length of promoter region upstream of TSS (default: 200bp)

    Returns:
        DataFrame with columns:
            - gene_id: Ensembl gene ID
            - gene_name: Gene symbol
            - chromosome: Chromosome name
            - strand: + or -
            - tss: TSS coordinate (accounting for strand)
            - promoter_start: Start of promoter region
            - promoter_end: End of promoter region (same as TSS)
            - transcript_id: Selected canonical transcript ID
            - transcript_length: Length of transcript CDS/exons

    Logic:
        1. Group annotations by gene_id
        2. For each gene, select longest transcript by CDS length
        3. Extract TSS: transcript start if +strand, end if -strand
        4. Compute promoter region: 200bp upstream of TSS

    Example:
        >>> gene_df = extract_canonical_tss(gtf)
        >>> print(f"Extracted TSS for {len(gene_df)} genes")
    """
    print("\nExtracting canonical TSS for each gene...")

    # Convert to pandas DataFrame for easier manipulation
    df = gtf.as_df()

    # Filter to transcript-level features
    transcript_df = df[df['Feature'] == 'transcript'].copy()

    if len(transcript_df) == 0:
        raise ValueError("No transcript features found in GTF")

    print(f"  Total transcripts: {len(transcript_df):,}")

    # Calculate transcript length (end - start)
    transcript_df['transcript_length'] = transcript_df['End'] - transcript_df['Start']

    # For each gene, select longest transcript
    gene_transcripts = {}

    for gene_id in transcript_df['gene_id'].unique():
        gene_trans = transcript_df[transcript_df['gene_id'] == gene_id]

        # Select transcript with longest length
        longest_idx = gene_trans['transcript_length'].idxmax()
        longest_trans = gene_trans.loc[longest_idx]

        gene_transcripts[gene_id] = longest_trans

    print(f"  Unique genes: {len(gene_transcripts):,}")

    # Convert to DataFrame
    canonical_df = pd.DataFrame(gene_transcripts).T

    # Extract TSS and compute promoter region
    tss_data = []

    for idx, row in canonical_df.iterrows():
        # TSS: start of transcript on +strand, end on -strand
        if row['Strand'] == '+':
            tss = row['Start']
            promoter_start = max(0, tss - promoter_length)  # Don't go below 0
            promoter_end = tss
        else:  # -strand
            tss = row['End']
            promoter_start = tss
            promoter_end = tss + promoter_length

        tss_data.append({
            'gene_id': row['gene_id'],
            'gene_name': row.get('gene_name', row['gene_id']),
            'chromosome': str(row['Chromosome']),
            'strand': row['Strand'],
            'tss': tss,
            'promoter_start': promoter_start,
            'promoter_end': promoter_end,
            'transcript_id': row['transcript_id'],
            'transcript_length': row['transcript_length']
        })

    result_df = pd.DataFrame(tss_data)

    print(f"  Extracted TSS for {len(result_df):,} genes")
    print(f"  Chromosome range: {result_df['chromosome'].unique()[:10]}")

    return result_df


def qc_gene_annotations(
    gene_df: pd.DataFrame,
    valid_chromosomes: Optional[List[str]] = None,
    min_distance_from_start: int = 200
) -> pd.DataFrame:
    """
    Quality control and filtering of gene annotations.

    Filters:
        1. Remove genes on unplaced scaffolds (keep standard chromosomes)
        2. Remove genes with promoter start < min_distance_from_start
        3. Remove genes with missing names or IDs
        4. Flag overlapping promoters (report only, don't filter)

    Args:
        gene_df: DataFrame from extract_canonical_tss()
        valid_chromosomes: List of valid chromosome names (default: 1-25 for zebrafish)
        min_distance_from_start: Minimum distance from chromosome start (default: 200bp)

    Returns:
        Filtered DataFrame with QC flags added

    Example:
        >>> gene_df_qc = qc_gene_annotations(gene_df)
        >>> print(f"Passed QC: {len(gene_df_qc)} / {len(gene_df)} genes")
    """
    print("\nRunning quality control on gene annotations...")

    initial_count = len(gene_df)
    df = gene_df.copy()

    # 1. Filter to valid chromosomes (zebrafish chr1-25)
    if valid_chromosomes is None:
        # Default: zebrafish standard chromosomes
        valid_chromosomes = [str(i) for i in range(1, 26)]  # chr1-chr25

    df['chromosome'] = df['chromosome'].astype(str)
    before = len(df)
    df = df[df['chromosome'].isin(valid_chromosomes)].copy()
    after = len(df)
    print(f"  Chromosome filter: {after} / {before} genes ({before - after} removed)")

    # 2. Filter genes too close to chromosome start
    before = len(df)
    df = df[df['promoter_start'] >= min_distance_from_start].copy()
    after = len(df)
    print(f"  Distance filter: {after} / {before} genes ({before - after} removed)")

    # 3. Remove genes with missing IDs or names
    before = len(df)
    df = df[df['gene_id'].notna()].copy()
    df = df[df['gene_name'].notna()].copy()
    after = len(df)
    if before != after:
        print(f"  Missing ID/name filter: {after} / {before} genes ({before - after} removed)")

    # 4. Check for overlapping promoters (report only)
    df_sorted = df.sort_values(['chromosome', 'promoter_start'])
    overlaps = 0

    for chrom in df_sorted['chromosome'].unique():
        chrom_genes = df_sorted[df_sorted['chromosome'] == chrom]

        for i in range(len(chrom_genes) - 1):
            curr = chrom_genes.iloc[i]
            next_gene = chrom_genes.iloc[i + 1]

            # Check if current promoter end overlaps with next promoter start
            if curr['promoter_end'] > next_gene['promoter_start']:
                overlaps += 1

    if overlaps > 0:
        print(f"  Warning: {overlaps} overlapping promoter pairs detected (not filtered)")

    print(f"\nQC Summary:")
    print(f"  Initial genes: {initial_count:,}")
    print(f"  Final genes: {len(df):,}")
    print(f"  Filtered out: {initial_count - len(df):,} ({100*(initial_count - len(df))/initial_count:.1f}%)")

    return df.reset_index(drop=True)


def extract_promoter_sequences(
    gene_df: pd.DataFrame,
    genome: str = 'GRCz11',
    promoter_length: int = 200,
    output_fasta: Optional[str] = None,
    n_threshold: float = 0.1
) -> Dict[str, str]:
    """
    Extract promoter sequences for all genes using gReLU.

    Uses gReLU's intervals_to_strings() function to extract genomic sequences
    efficiently. Handles strand orientation automatically.

    Args:
        gene_df: DataFrame from extract_canonical_tss() or qc_gene_annotations()
        genome: Genome assembly name (default: GRCz11 for zebrafish)
        promoter_length: Expected promoter length for QC (default: 200bp)
        output_fasta: Optional path to save sequences as FASTA file
        n_threshold: Threshold for N content (default: 0.1 = 10%)

    Returns:
        Dictionary mapping gene_id -> promoter_sequence (uppercase ATCG)

    QC Checks:
        - Counts N's in sequences
        - Reports genes with >n_threshold N content
        - Verifies all sequences are correct length
        - Checks for duplicate sequences

    Example:
        >>> seq_dict = extract_promoter_sequences(gene_df, output_fasta='promoters.fa')
        >>> print(f"Extracted {len(seq_dict)} sequences")
        >>> print(f"Example: {list(seq_dict.values())[0][:50]}...")
    """
    print(f"\nExtracting {promoter_length}bp promoter sequences from {genome}...")

    try:
        from grelu.sequence.format import intervals_to_strings
    except ImportError:
        raise ImportError("gReLU not installed. Install with: pip install grelu")

    # Create intervals DataFrame for gReLU
    # Note: gReLU expects 0-based coordinates, but GTF is 1-based
    # PyRanges handles this conversion, but we need to be careful
    intervals = pd.DataFrame({
        'chrom': gene_df['chromosome'],
        'start': gene_df['promoter_start'],
        'end': gene_df['promoter_end'],
        'strand': gene_df['strand']
    })

    print(f"  Extracting sequences for {len(intervals):,} genes...")

    # Extract sequences using gReLU (handles FASTA indexing automatically)
    try:
        sequences = intervals_to_strings(intervals, genome=genome)
    except Exception as e:
        raise RuntimeError(f"Error extracting sequences with gReLU: {e}\n"
                         f"Make sure {genome} genome is installed and indexed.")

    # Create gene_id -> sequence mapping
    seq_dict = dict(zip(gene_df['gene_id'], sequences))

    print(f"  Successfully extracted {len(seq_dict):,} sequences")

    # QC: Check sequence lengths
    seq_lengths = [len(seq) for seq in sequences]
    if not all(length == promoter_length for length in seq_lengths):
        length_dist = pd.Series(seq_lengths).value_counts()
        print(f"  Warning: Sequence length variation detected:")
        print(f"{length_dist}")

    # QC: Check for N's in sequences
    n_counts = {gene_id: seq.upper().count('N') for gene_id, seq in seq_dict.items()}
    high_n_genes = [gid for gid, count in n_counts.items()
                    if count > promoter_length * n_threshold]

    if high_n_genes:
        print(f"  Warning: {len(high_n_genes)} genes have >{n_threshold*100:.0f}% N's:")
        for gid in high_n_genes[:5]:  # Show first 5
            print(f"    {gid}: {n_counts[gid]} N's")
        if len(high_n_genes) > 5:
            print(f"    ... and {len(high_n_genes) - 5} more")

    # QC: Check for duplicate sequences
    seq_values = list(seq_dict.values())
    unique_seqs = len(set(seq_values))
    if unique_seqs < len(seq_values):
        print(f"  Info: {len(seq_values) - unique_seqs} duplicate sequences detected")

    # Save to FASTA if requested
    if output_fasta:
        output_path = Path(output_fasta)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        print(f"  Writing sequences to {output_path}...")
        with open(output_path, 'w') as f:
            for gene_id, seq in seq_dict.items():
                gene_name = gene_df[gene_df['gene_id'] == gene_id]['gene_name'].iloc[0]
                f.write(f">{gene_id}|{gene_name}\n")
                f.write(f"{seq}\n")

        print(f"  Saved FASTA to {output_path}")

    return seq_dict


class GenomeWidePredictor:
    """
    Predict promoter activity genome-wide using DanioDecima model.

    Performs batch predictions with checkpointing for resumability.
    Uses standardized genomic context (chr4:29480218) for consistent predictions.

    Attributes:
        tools: ZebrafishDecimaTools instance for predictions
        gene_metadata: DataFrame with gene annotations
        promoter_sequences: Dict mapping gene_id -> sequence
        batch_size: Number of genes per batch
        output_dir: Directory for saving results

    Example:
        >>> predictor = GenomeWidePredictor(
        ...     checkpoint_dir='/path/to/checkpoint',
        ...     gene_metadata=gene_df,
        ...     promoter_sequences=seq_dict,
        ...     batch_size=512
        ... )
        >>> activity_matrix = predictor.run_genome_wide()
    """

    def __init__(
        self,
        checkpoint_dir: str,
        gene_metadata: pd.DataFrame,
        promoter_sequences: Dict[str, str],
        batch_size: int = 512,
        output_dir: str = "results/genome_wide_promoters",
        device: str = 'cuda'
    ):
        """
        Initialize genome-wide predictor.

        Args:
            checkpoint_dir: Path to Decima experiment directory
            gene_metadata: DataFrame with gene annotations
            promoter_sequences: Dict of gene_id -> sequence
            batch_size: Number of genes per batch (default: 512)
            output_dir: Directory for saving results
            device: Device to use ('cuda' or 'cpu')
        """
        print("\n" + "=" * 70)
        print("INITIALIZING GENOME-WIDE PREDICTOR")
        print("=" * 70)

        # Initialize ZebrafishDecimaTools with standard genomic context
        print("\nLoading DanioDecima model...")
        self.tools = ZebrafishDecimaTools(
            checkpoint_dir=checkpoint_dir,
            genome='GRCz11',
            tss_location=('4', 29480218),  # Standard insertion locus
            window_size=524288,            # 524kb window
            tss_offset=163840,             # Element insertion offset
            device=device
        )

        self.gene_metadata = gene_metadata
        self.promoter_sequences = promoter_sequences
        self.batch_size = batch_size
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        print(f"\nConfiguration:")
        print(f"  Genes: {len(gene_metadata):,}")
        print(f"  Sequences: {len(promoter_sequences):,}")
        print(f"  Batch size: {batch_size}")
        print(f"  Output directory: {self.output_dir}")
        print(f"  Device: {device}")

    def predict_batch(
        self,
        batch_idx: int,
        gene_ids: List[str]
    ) -> Tuple[np.ndarray, List[str]]:
        """
        Predict activity for a batch of genes.

        Args:
            batch_idx: Batch number (for logging/checkpointing)
            gene_ids: List of gene IDs in this batch

        Returns:
            Tuple of (predictions array of shape (n_genes, 304), list of gene IDs)

        Note:
            Failed predictions are filled with NaN and reported.
        """
        batch_predictions = []
        successful_genes = []

        for gene_id in tqdm(gene_ids, desc=f"Batch {batch_idx+1}", leave=False):
            sequence = self.promoter_sequences.get(gene_id)

            if sequence is None:
                print(f"  Warning: No sequence for {gene_id}, skipping")
                continue

            try:
                # Predict activity (no cargo sequence for promoter analysis)
                pred = self.tools.predict_activity(
                    element_sequence=sequence,
                    cargo_seq='',  # Empty cargo for promoter analysis
                    return_numpy=True
                )

                batch_predictions.append(pred)
                successful_genes.append(gene_id)

            except Exception as e:
                print(f"  Error predicting {gene_id}: {e}")
                # Append NaN vector for failed predictions
                batch_predictions.append(np.full(304, np.nan))
                successful_genes.append(gene_id)

        return np.array(batch_predictions), successful_genes

    def run_genome_wide(self, resume: bool = True) -> pd.DataFrame:
        """
        Run genome-wide predictions with checkpointing.

        Strategy:
            1. Divide genes into batches
            2. Process each batch with GPU
            3. Save intermediate results to disk (resumable)
            4. Consolidate all batches into final matrix
            5. Add task metadata as column names

        Args:
            resume: Whether to resume from existing batches (default: True)

        Returns:
            DataFrame of shape (n_genes, 304) with activity predictions
            Rows: gene IDs
            Columns: celltype_timepoint (e.g., "myotome_16hpf")

        Output files:
            - batches/batch_{idx:03d}.npz: Intermediate batch results
            - promoter_activity_matrix.csv: Final consolidated matrix
        """
        print("\n" + "=" * 70)
        print("RUNNING GENOME-WIDE PREDICTION")
        print("=" * 70)

        gene_ids = list(self.promoter_sequences.keys())
        n_genes = len(gene_ids)
        n_batches = (n_genes + self.batch_size - 1) // self.batch_size

        print(f"\nPrediction plan:")
        print(f"  Total genes: {n_genes:,}")
        print(f"  Batch size: {self.batch_size}")
        print(f"  Total batches: {n_batches}")
        print(f"  Resume mode: {resume}")
        print()

        # Create batches directory
        batches_dir = self.output_dir / "batches"
        batches_dir.mkdir(exist_ok=True)

        # Process batches
        all_predictions = []
        all_gene_ids = []

        for batch_idx in range(n_batches):
            start_idx = batch_idx * self.batch_size
            end_idx = min(start_idx + self.batch_size, n_genes)
            batch_gene_ids = gene_ids[start_idx:end_idx]

            # Check if batch already processed (resumption)
            batch_file = batches_dir / f"batch_{batch_idx:03d}.npz"

            if resume and batch_file.exists():
                print(f"[{batch_idx+1}/{n_batches}] Loading existing batch from {batch_file}")
                batch_data = np.load(batch_file, allow_pickle=True)
                batch_predictions = batch_data['predictions']
                batch_gene_ids_loaded = batch_data['gene_ids'].tolist()

                all_predictions.append(batch_predictions)
                all_gene_ids.extend(batch_gene_ids_loaded)

            else:
                # Predict batch
                print(f"\n[{batch_idx+1}/{n_batches}] Processing batch...")
                batch_predictions, batch_gene_ids_pred = self.predict_batch(
                    batch_idx, batch_gene_ids
                )

                # Save batch
                np.savez(
                    batch_file,
                    predictions=batch_predictions,
                    gene_ids=np.array(batch_gene_ids_pred)
                )
                print(f"  Saved batch to {batch_file}")

                all_predictions.append(batch_predictions)
                all_gene_ids.extend(batch_gene_ids_pred)

        # Consolidate all batches
        print("\n" + "=" * 70)
        print("CONSOLIDATING RESULTS")
        print("=" * 70)

        predictions_matrix = np.vstack(all_predictions)

        print(f"\nPrediction matrix shape: {predictions_matrix.shape}")
        print(f"  Genes: {predictions_matrix.shape[0]:,}")
        print(f"  Tasks: {predictions_matrix.shape[1]}")

        # Get task metadata for column names
        task_df = self.tools.task_df
        column_names = [
            f"{row['zebrafish_anatomy_ontology_class_fine']}_{row['timepoint']}"
            for _, row in task_df.iterrows()
        ]

        # Create DataFrame
        activity_df = pd.DataFrame(
            predictions_matrix,
            index=all_gene_ids,
            columns=column_names
        )

        # Save final matrix
        output_file = self.output_dir / "promoter_activity_matrix.csv"
        activity_df.to_csv(output_file)

        print(f"\n{' RESULTS ':=^70}")
        print(f"Saved activity matrix to: {output_file}")
        print(f"  Shape: {activity_df.shape}")
        print(f"  Memory: {activity_df.memory_usage(deep=True).sum() / 1e6:.1f} MB")

        # Summary statistics
        print(f"\nActivity statistics:")
        print(f"  Mean: {activity_df.mean().mean():.4f}")
        print(f"  Std: {activity_df.std().mean():.4f}")
        print(f"  Min: {activity_df.min().min():.4f}")
        print(f"  Max: {activity_df.max().max():.4f}")
        print(f"  NaN count: {activity_df.isna().sum().sum()}")

        print("\n" + "=" * 70)
        print("GENOME-WIDE PREDICTION COMPLETE")
        print("=" * 70)

        return activity_df
