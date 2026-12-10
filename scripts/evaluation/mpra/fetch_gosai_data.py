#!/usr/bin/env python3
"""
Fetch and preprocess Gosai et al. Nature 2024 MPRA dataset.

This module provides functions to download and preprocess the MPRA benchmark
dataset from Zenodo, converting it to a standardized parquet format for
efficient loading during model evaluation.

Dataset Reference:
    Gosai, S.J., Castro, R.I., Fuentes, N. et al.
    "Machine-guided design of cell-type-targeting cis-regulatory elements."
    Nature 634, 1211-1220 (2024).
    DOI: https://doi.org/10.1038/s41586-024-08070-z

Data Sources:
    - Zenodo: https://zenodo.org/records/10698014 (Supplementary Table S2)
    - GitHub: https://github.com/sjgosai/boda2

Dataset Summary:
    - 776,474 sequences (200bp) measured in K562, HepG2, SK-N-SH cells
    - Test set (chr7, chr13): 62,582 elements
    - Validation set (chr9, chr21, chrX): used during model development

Usage:
    # Download and preprocess the full dataset
    python fetch_gosai_data.py --output_dir data/mpra

    # Download only the test set
    python fetch_gosai_data.py --output_dir data/mpra --test_only

    # From Python
    from fetch_gosai_data import download_gosai_data, preprocess_gosai_data

    raw_path = download_gosai_data(output_dir="data/mpra")
    df = preprocess_gosai_data(raw_path, test_only=True)
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path
from typing import List, Optional, Tuple, Union

import pandas as pd

# =============================================================================
# Constants
# =============================================================================

# Zenodo record ID for the Gosai et al. 2024 dataset
ZENODO_RECORD_ID = "10698014"
ZENODO_BASE_URL = f"https://zenodo.org/records/{ZENODO_RECORD_ID}"

# Cell types in the dataset (in order as indexed in Malinois model)
CELL_TYPES = ["K562", "HepG2", "SKNSH"]

# Chromosome splits as defined in boda2 training
# TEST_CHROMOSOMES (chr7, chr13): boda2's held-out split, reported as the test set in the paper.
# VALIDATION_CHROMOSOMES (chr9, chr21, chrX): held out during hyperparameter tuning.
# Training: chr1-6, chr8, chr10-12, chr14-20, chr22.
TEST_CHROMOSOMES = ["chr7", "chr13"]
VALIDATION_CHROMOSOMES = ["chr9", "chr21", "chrX"]

# Expected file from Zenodo (Supplementary Table S2)
# Note: The actual filename may vary - check Zenodo page for exact name
EXPECTED_FILE_PATTERNS = [
    "Table_S2*.tsv",
    "Table_S2*.csv",
    "supplementary_table_S2*.tsv",
    "mpra_data*.tsv",
    "sequence_activity*.tsv",
]

# Default output paths
DEFAULT_RAW_SUBDIR = "raw"
DEFAULT_PROCESSED_FILENAME = "gosai_test_set.parquet"


# =============================================================================
# Download Functions
# =============================================================================


def download_gosai_data(
    output_dir: Union[str, Path],
    force_download: bool = False,
) -> Optional[Path]:
    """
    Download Gosai et al. MPRA dataset from Zenodo.

    This function attempts to download Supplementary Table S2 from the Zenodo
    record. If automatic download fails (e.g., due to network restrictions),
    it provides instructions for manual download.

    Parameters
    ----------
    output_dir : str or Path
        Directory to save downloaded files.
    force_download : bool, default False
        Re-download even if file already exists.

    Returns
    -------
    Path or None
        Path to the downloaded file, or None if download failed.

    Notes
    -----
    The Zenodo record contains multiple files. This function targets
    Supplementary Table S2, which contains the MPRA activity measurements.

    If automatic download fails, the function prints instructions for
    manual download from the Zenodo web interface.

    Examples
    --------
    >>> raw_path = download_gosai_data("data/mpra")
    >>> if raw_path is not None:
    ...     print(f"Downloaded to: {raw_path}")
    ... else:
    ...     print("Please download manually from Zenodo")
    """
    output_dir = Path(output_dir)
    raw_dir = output_dir / DEFAULT_RAW_SUBDIR
    raw_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 70)
    print("GOSAI ET AL. MPRA DATASET DOWNLOAD")
    print("=" * 70)
    print(f"\nZenodo Record: {ZENODO_BASE_URL}")
    print(f"Output directory: {raw_dir}")
    print()

    # Check for existing files
    existing_files = list(raw_dir.glob("*.tsv")) + list(raw_dir.glob("*.csv"))
    if existing_files and not force_download:
        print(f"Found existing file(s): {[f.name for f in existing_files]}")
        print("Use --force to re-download.")
        return existing_files[0]

    # Try using zenodo-get if available
    try:
        result = subprocess.run(
            ["zenodo_get", "-h"],
            capture_output=True,
            timeout=10
        )
        zenodo_get_available = result.returncode == 0
    except (subprocess.SubprocessError, FileNotFoundError):
        zenodo_get_available = False

    if zenodo_get_available:
        print("Attempting download with zenodo_get...")
        try:
            result = subprocess.run(
                ["zenodo_get", "-d", ZENODO_RECORD_ID, "-o", str(raw_dir)],
                capture_output=True,
                text=True,
                timeout=3600  # 1 hour timeout for large files
            )
            if result.returncode == 0:
                print("Download successful!")
                downloaded_files = list(raw_dir.glob("*.tsv")) + list(raw_dir.glob("*.csv"))
                if downloaded_files:
                    return downloaded_files[0]
            else:
                print(f"zenodo_get failed: {result.stderr}")
        except subprocess.TimeoutExpired:
            print("Download timed out. Please try manual download.")
        except Exception as e:
            print(f"Download error: {e}")

    # Try using wget/curl as fallback
    # Note: Direct file URLs may require looking up the exact file ID
    print("\nAttempting direct download with wget/curl...")

    # Common file URL pattern (may need adjustment based on actual Zenodo structure)
    # The exact URL requires inspecting the Zenodo page
    potential_urls = [
        f"https://zenodo.org/records/{ZENODO_RECORD_ID}/files/Table_S2.tsv",
        f"https://zenodo.org/records/{ZENODO_RECORD_ID}/files/supplementary_table_S2.tsv",
    ]

    for url in potential_urls:
        filename = url.split("/")[-1]
        output_path = raw_dir / filename

        try:
            # Try wget first
            result = subprocess.run(
                ["wget", "-q", "--show-progress", "-O", str(output_path), url],
                timeout=3600
            )
            if result.returncode == 0 and output_path.exists() and output_path.stat().st_size > 0:
                print(f"Downloaded: {output_path}")
                return output_path
            else:
                output_path.unlink(missing_ok=True)
        except (subprocess.SubprocessError, FileNotFoundError):
            pass

        try:
            # Try curl as fallback
            result = subprocess.run(
                ["curl", "-L", "-o", str(output_path), url],
                timeout=3600
            )
            if result.returncode == 0 and output_path.exists() and output_path.stat().st_size > 0:
                print(f"Downloaded: {output_path}")
                return output_path
            else:
                output_path.unlink(missing_ok=True)
        except (subprocess.SubprocessError, FileNotFoundError):
            pass

    # If all automatic methods fail, provide manual instructions
    _print_manual_download_instructions(raw_dir)
    return None


def _print_manual_download_instructions(output_dir: Path) -> None:
    """Print instructions for manual dataset download."""
    print("\n" + "=" * 70)
    print("MANUAL DOWNLOAD REQUIRED")
    print("=" * 70)
    print("""
Automatic download was not successful. Please download manually:

1. Visit: https://zenodo.org/records/10698014

2. Download Supplementary Table S2 (the file containing MPRA measurements)
   - Look for files named like: Table_S2.tsv, supplementary_table_S2.tsv,
     or similar

3. Save the file to:
   {output_dir}/

4. Re-run this script to process the downloaded file:
   python fetch_gosai_data.py --output_dir {parent_dir} --skip_download

Alternative: Use the boda2 GitHub repository
   git clone https://github.com/sjgosai/boda2
   # Check the data/ directory for preprocessed data or download scripts

Expected file format (TSV/CSV):
   - sequence: 200bp DNA sequence
   - chrom: Chromosome (chr1, chr2, ..., chrX)
   - start, end: Genomic coordinates
   - K562, HepG2, SKNSH: MPRA activity measurements (log2 fold change)
""".format(output_dir=output_dir, parent_dir=output_dir.parent))


# =============================================================================
# Preprocessing Functions
# =============================================================================


def preprocess_gosai_data(
    input_path: Union[str, Path],
    output_dir: Optional[Union[str, Path]] = None,
    test_only: bool = True,
    include_validation: bool = False,
) -> pd.DataFrame:
    """
    Preprocess Gosai et al. MPRA data into standardized parquet format.

    Reads the raw TSV/CSV file, validates the data, filters to the requested
    chromosome set, and saves as parquet for efficient loading.

    Parameters
    ----------
    input_path : str or Path
        Path to the raw data file (TSV or CSV format).
    output_dir : str or Path, optional
        Directory to save processed parquet file. If None, returns DataFrame
        without saving.
    test_only : bool, default True
        If True, filter to test set chromosomes (chr7, chr13) only.
    include_validation : bool, default False
        If True and test_only=True, also include validation chromosomes
        (chr9, chr21, chrX).

    Returns
    -------
    pd.DataFrame
        Preprocessed MPRA data with columns:
        - sequence: 200bp DNA sequence (uppercase)
        - chrom: Chromosome name
        - start: Start coordinate (0-based)
        - end: End coordinate
        - K562: MPRA activity in K562 cells
        - HepG2: MPRA activity in HepG2 cells
        - SKNSH: MPRA activity in SK-N-SH cells

    Raises
    ------
    FileNotFoundError
        If input_path does not exist.
    ValueError
        If required columns are missing from the input file.

    Examples
    --------
    >>> df = preprocess_gosai_data("data/mpra/raw/Table_S2.tsv", test_only=True)
    >>> print(f"Test set size: {len(df)}")
    >>> print(f"Chromosomes: {df['chrom'].unique()}")
    """
    input_path = Path(input_path)

    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    print("=" * 70)
    print("PREPROCESSING GOSAI MPRA DATA")
    print("=" * 70)
    print(f"\nInput: {input_path}")

    # Detect file format and load
    if input_path.suffix.lower() == ".tsv":
        df = pd.read_csv(input_path, sep="\t")
    elif input_path.suffix.lower() == ".csv":
        df = pd.read_csv(input_path)
    elif input_path.suffix.lower() == ".parquet":
        df = pd.read_parquet(input_path)
    else:
        # Try tab-separated first, then comma
        try:
            df = pd.read_csv(input_path, sep="\t")
        except Exception:
            df = pd.read_csv(input_path)

    print(f"Loaded {len(df):,} rows with columns: {list(df.columns)}")

    # Validate required columns
    # Note: Column names may vary - check common patterns
    required_cols_patterns = {
        "sequence": ["sequence", "seq", "dna_sequence"],
        "chrom": ["chrom", "chromosome", "chr"],
        "start": ["start", "pos_start", "begin"],
        "end": ["end", "pos_end", "stop"],
    }

    # Also need activity columns for each cell type
    activity_col_patterns = {
        "K562": ["K562", "k562", "K562_activity"],
        "HepG2": ["HepG2", "hepg2", "HepG2_activity"],
        "SKNSH": ["SKNSH", "sknsh", "SK-N-SH", "SKNSH_activity"],
    }

    # Map actual column names
    column_mapping = {}

    for target_col, patterns in {**required_cols_patterns, **activity_col_patterns}.items():
        found = False
        for pattern in patterns:
            matches = [c for c in df.columns if pattern.lower() in c.lower()]
            if matches:
                column_mapping[matches[0]] = target_col
                found = True
                break
        if not found and target_col in required_cols_patterns:
            raise ValueError(f"Required column not found: {target_col} (patterns: {patterns})")

    # Rename columns to standardized names
    df = df.rename(columns=column_mapping)

    # Ensure sequence is uppercase and valid
    df["sequence"] = df["sequence"].str.upper()

    # Validate sequence content
    invalid_seqs = df["sequence"].str.contains("[^ATCGN]", regex=True, na=False).sum()
    if invalid_seqs > 0:
        print(f"Warning: {invalid_seqs} sequences contain non-ATCGN characters")
        # Replace invalid characters with N
        df["sequence"] = df["sequence"].str.replace("[^ATCGN]", "N", regex=True)

    # Validate sequence length (should be 200bp)
    seq_lengths = df["sequence"].str.len()
    if not (seq_lengths == 200).all():
        non_200 = (seq_lengths != 200).sum()
        print(f"Warning: {non_200} sequences are not 200bp")
        print(f"  Length distribution: {seq_lengths.value_counts().head()}")

    # Standardize chromosome names
    df["chrom"] = df["chrom"].astype(str)
    if not df["chrom"].str.startswith("chr").all():
        df["chrom"] = "chr" + df["chrom"].astype(str).str.replace("chr", "")

    print(f"\nChromosome distribution:")
    print(df["chrom"].value_counts().sort_index())

    # Filter to requested chromosome set
    if test_only:
        target_chroms = TEST_CHROMOSOMES.copy()
        if include_validation:
            target_chroms.extend(VALIDATION_CHROMOSOMES)

        print(f"\nFiltering to chromosomes: {target_chroms}")
        df = df[df["chrom"].isin(target_chroms)]
        print(f"After filtering: {len(df):,} sequences")

    # Select and order columns
    output_cols = ["sequence", "chrom", "start", "end"]
    for cell_type in CELL_TYPES:
        if cell_type in df.columns:
            output_cols.append(cell_type)

    df = df[output_cols].reset_index(drop=True)

    # Save to parquet
    if output_dir is not None:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        output_path = output_dir / DEFAULT_PROCESSED_FILENAME
        df.to_parquet(output_path, index=False)
        print(f"\nSaved processed data to: {output_path}")
        print(f"  Rows: {len(df):,}")
        print(f"  Columns: {list(df.columns)}")

    # Print summary statistics
    print("\n" + "-" * 70)
    print("SUMMARY STATISTICS")
    print("-" * 70)
    print(f"Total sequences: {len(df):,}")
    print(f"Chromosomes: {sorted(df['chrom'].unique())}")

    for cell_type in CELL_TYPES:
        if cell_type in df.columns:
            activity = df[cell_type]
            print(f"\n{cell_type} activity:")
            print(f"  Mean: {activity.mean():.3f}")
            print(f"  Std:  {activity.std():.3f}")
            print(f"  Min:  {activity.min():.3f}")
            print(f"  Max:  {activity.max():.3f}")

    return df


def load_gosai_test_set(
    data_dir: Union[str, Path] = "data/mpra",
    cell_type: Optional[str] = None,
) -> Union[pd.DataFrame, Tuple[pd.DataFrame, str]]:
    """
    Load the preprocessed Gosai test set.

    Convenience function to load the preprocessed parquet file containing
    the test set (chr7, chr13).

    Parameters
    ----------
    data_dir : str or Path, default "data/mpra"
        Directory containing the processed parquet file.
    cell_type : str, optional
        If provided, return only the activity column for this cell type.
        Must be one of: "K562", "HepG2", "SKNSH".

    Returns
    -------
    pd.DataFrame
        Preprocessed test set data.

    Raises
    ------
    FileNotFoundError
        If the processed parquet file does not exist.
    ValueError
        If an invalid cell_type is specified.

    Examples
    --------
    >>> # Load full test set
    >>> df = load_gosai_test_set("data/mpra")
    >>> print(f"Test set: {len(df)} sequences")

    >>> # Load with specific cell type focus
    >>> df = load_gosai_test_set("data/mpra", cell_type="K562")
    >>> print(f"K562 activity range: {df['K562'].min():.2f} to {df['K562'].max():.2f}")
    """
    data_dir = Path(data_dir)
    parquet_path = data_dir / DEFAULT_PROCESSED_FILENAME

    if not parquet_path.exists():
        raise FileNotFoundError(
            f"Processed test set not found: {parquet_path}\n"
            f"Run `python fetch_gosai_data.py --output_dir {data_dir}` first."
        )

    df = pd.read_parquet(parquet_path)

    if cell_type is not None:
        if cell_type not in CELL_TYPES:
            raise ValueError(f"Invalid cell_type: {cell_type}. Must be one of {CELL_TYPES}")
        if cell_type not in df.columns:
            raise ValueError(f"Cell type {cell_type} not found in data. Available: {list(df.columns)}")

    return df


# =============================================================================
# Command-Line Interface
# =============================================================================


def main():
    """Command-line interface for fetching and preprocessing Gosai MPRA data."""
    parser = argparse.ArgumentParser(
        description="Download and preprocess Gosai et al. Nature 2024 MPRA dataset",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    # Download and preprocess test set (chr7, chr13)
    python fetch_gosai_data.py --output_dir data/mpra

    # Skip download (process existing file)
    python fetch_gosai_data.py --output_dir data/mpra --skip_download --input_file data/mpra/raw/Table_S2.tsv

    # Include validation chromosomes
    python fetch_gosai_data.py --output_dir data/mpra --include_validation

    # Process full dataset (all chromosomes)
    python fetch_gosai_data.py --output_dir data/mpra --full_dataset
        """,
    )

    parser.add_argument(
        "--output_dir",
        type=str,
        default="data/mpra",
        help="Output directory for downloaded and processed files",
    )
    parser.add_argument(
        "--input_file",
        type=str,
        help="Path to already downloaded raw file (skip download step)",
    )
    parser.add_argument(
        "--skip_download",
        action="store_true",
        help="Skip download step, only preprocess existing file",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Force re-download even if file exists",
    )
    parser.add_argument(
        "--full_dataset",
        action="store_true",
        help="Process full dataset (all chromosomes), not just test set",
    )
    parser.add_argument(
        "--include_validation",
        action="store_true",
        help="Include validation chromosomes (chr9, chr21, chrX) with test set",
    )

    args = parser.parse_args()

    output_dir = Path(args.output_dir)

    # Step 1: Download (unless skipped)
    if args.skip_download:
        if args.input_file:
            raw_path = Path(args.input_file)
        else:
            # Look for existing files
            raw_dir = output_dir / DEFAULT_RAW_SUBDIR
            existing_files = list(raw_dir.glob("*.tsv")) + list(raw_dir.glob("*.csv"))
            if not existing_files:
                print(f"No raw files found in {raw_dir}")
                print("Use --input_file to specify the file path, or remove --skip_download")
                sys.exit(1)
            raw_path = existing_files[0]
    else:
        raw_path = download_gosai_data(output_dir, force_download=args.force)

    # Step 2: Preprocess
    if raw_path is None:
        print("\nDownload incomplete. Please download manually and re-run with --skip_download")
        sys.exit(1)

    df = preprocess_gosai_data(
        input_path=raw_path,
        output_dir=output_dir,
        test_only=not args.full_dataset,
        include_validation=args.include_validation,
    )

    print("\n" + "=" * 70)
    print("DONE")
    print("=" * 70)
    print(f"Processed {len(df):,} sequences")
    print(f"Output: {output_dir / DEFAULT_PROCESSED_FILENAME}")


if __name__ == "__main__":
    main()
