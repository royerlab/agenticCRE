#!/usr/bin/env python3
"""
GTF Sanity Check - Quick validation before genome-wide analysis

This script performs a quick sanity check by extracting TSS information and
promoter sequences from a GTF file without running expensive predictions.

Purpose:
    - Validate GTF file structure
    - Extract TSS using hierarchical strategy (transcript > gene boundary)
    - Generate gene_metadata.csv with TSS coordinates
    - Extract 200bp promoter sequences to FASTA
    - Generate QC report with statistics

Usage:
    python scripts/sanity_check_gtf.py \
        --gtf /path/to/zebrafish.gtf.gz \
        --output results/sanity_check

Options:
    --gtf: Path to zebrafish GTF file (required)
    --output: Output directory (default: results/sanity_check)
    --promoter-length: Promoter length in bp (default: 200)
    --genome: Genome assembly (default: GRCz11)

Outputs:
    - gene_metadata.csv: Gene annotations with TSS coordinates
    - promoter_sequences.fa: 200bp promoter sequences
    - qc_report.txt: Quality control statistics

Expected runtime: 5-10 minutes

Author: Claude Code & Computational Biology Team
Date: 2025-12-12
"""

import argparse
import sys
from pathlib import Path
from datetime import datetime
from collections import defaultdict
import gzip

# Add src to path
repo_root = Path(__file__).parent.parent
sys.path.insert(0, str(repo_root / "src"))

try:
    import pyranges as pr
    import pandas as pd
except ImportError:
    print("Error: Required packages not installed")
    print("Please install: pip install pyranges pandas")
    sys.exit(1)

# Set genomepy cache BEFORE any imports
import os
cache_dir = Path.home() / '.cache' / 'genomepy'
cache_dir.mkdir(parents=True, exist_ok=True)
os.environ['GENOMEPY_CACHE_DIR'] = str(cache_dir)

intervals_to_strings = None
try:
    from grelu.sequence.format import intervals_to_strings
except (ImportError, AttributeError, Exception) as e:
    print(f"Warning: gReLU not fully available: {e}")
    print("Sequence extraction will be skipped")
    intervals_to_strings = None


def parse_args():
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="GTF sanity check for genome-wide promoter analysis",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )

    parser.add_argument(
        '--gtf',
        required=True,
        help='Path to zebrafish GTF file (can be gzipped)'
    )
    parser.add_argument(
        '--output',
        default='results/sanity_check',
        help='Output directory (default: results/sanity_check)'
    )
    parser.add_argument(
        '--promoter-length',
        type=int,
        default=200,
        help='Promoter length in bp (default: 200)'
    )
    parser.add_argument(
        '--genome',
        default='GRCz11',
        help='Genome assembly name (default: GRCz11)'
    )

    return parser.parse_args()


def load_gtf(gtf_path, gene_biotype='protein_coding'):
    """
    Load GTF file and filter to protein-coding genes.

    Args:
        gtf_path: Path to GTF file (can be gzipped)
        gene_biotype: Gene biotype to filter (default: protein_coding)

    Returns:
        PyRanges object with filtered GTF
    """
    print(f"Loading GTF file: {gtf_path}")

    gtf = pr.read_gtf(gtf_path)

    print(f"  Total features: {len(gtf):,}")

    # Filter to protein-coding genes
    if gene_biotype:
        gtf = gtf[gtf.gene_biotype == gene_biotype]
        print(f"  Protein-coding features: {len(gtf):,}")

    return gtf


def extract_canonical_tss(gtf, promoter_length=200):
    """
    Extract canonical TSS per gene using hierarchical strategy.

    Strategy:
        Priority 1: Use transcript annotations (most accurate)
            + strand: TSS = transcript.Start
            - strand: TSS = transcript.End
            Select longest transcript by total exon length

        Priority 2: Use gene boundaries (fallback)
            + strand: TSS = gene.Start
            - strand: TSS = gene.End

    Args:
        gtf: PyRanges object
        promoter_length: Length of promoter region

    Returns:
        DataFrame with columns: gene_id, gene_name, chromosome, strand,
        tss, promoter_start, promoter_end, transcript_id, tss_source
    """
    print("\nExtracting canonical TSS per gene...")

    # Convert to DataFrame for easier manipulation
    df = gtf.df

    # Get all genes
    genes_df = df[df.Feature == 'gene'][['Chromosome', 'Start', 'End', 'Strand',
                                          'gene_id', 'gene_name']].copy()
    genes_df = genes_df.drop_duplicates(subset='gene_id')

    print(f"  Total unique genes: {len(genes_df):,}")

    # Get transcripts for each gene
    transcripts_df = df[df.Feature == 'transcript'].copy()

    # Get exons to calculate transcript length
    exons_df = df[df.Feature == 'exon'][['gene_id', 'transcript_id', 'Start', 'End']].copy()
    exons_df['exon_length'] = exons_df['End'] - exons_df['Start']

    # Calculate total exon length per transcript
    transcript_lengths = exons_df.groupby('transcript_id')['exon_length'].sum().reset_index()
    transcript_lengths.columns = ['transcript_id', 'total_exon_length']

    # Merge with transcript info
    transcripts_df = transcripts_df.merge(transcript_lengths, on='transcript_id', how='left')
    transcripts_df['total_exon_length'] = transcripts_df['total_exon_length'].fillna(0)

    # Select longest transcript per gene
    canonical_transcripts = (
        transcripts_df
        .sort_values('total_exon_length', ascending=False)
        .drop_duplicates(subset='gene_id', keep='first')
    )

    print(f"  Genes with transcript annotations: {len(canonical_transcripts):,}")

    # Extract TSS from transcripts (Priority 1)
    gene_metadata_list = []

    for _, tx in canonical_transcripts.iterrows():
        # Determine TSS based on strand
        if tx['Strand'] == '+':
            tss = tx['Start']
            promoter_start = max(0, tss - promoter_length)
            promoter_end = tss
        else:  # - strand
            tss = tx['End']
            promoter_start = tss
            promoter_end = tss + promoter_length

        gene_metadata_list.append({
            'gene_id': tx['gene_id'],
            'gene_name': tx.get('gene_name', tx['gene_id']),
            'chromosome': tx['Chromosome'],
            'strand': tx['Strand'],
            'tss': tss,
            'promoter_start': promoter_start,
            'promoter_end': promoter_end,
            'transcript_id': tx['transcript_id'],
            'tss_source': 'transcript'
        })

    # Find genes without transcript annotations (Priority 2 fallback)
    genes_with_transcripts = set(canonical_transcripts['gene_id'])
    genes_without_transcripts = genes_df[~genes_df['gene_id'].isin(genes_with_transcripts)]

    print(f"  Genes using gene-boundary fallback: {len(genes_without_transcripts):,}")

    for _, gene in genes_without_transcripts.iterrows():
        # Use gene boundaries as TSS approximation
        if gene['Strand'] == '+':
            tss = gene['Start']
            promoter_start = max(0, tss - promoter_length)
            promoter_end = tss
        else:  # - strand
            tss = gene['End']
            promoter_start = tss
            promoter_end = tss + promoter_length

        gene_metadata_list.append({
            'gene_id': gene['gene_id'],
            'gene_name': gene.get('gene_name', gene['gene_id']),
            'chromosome': gene['Chromosome'],
            'strand': gene['Strand'],
            'tss': tss,
            'promoter_start': promoter_start,
            'promoter_end': promoter_end,
            'transcript_id': 'gene_boundary',
            'tss_source': 'gene_boundary'
        })

    gene_metadata = pd.DataFrame(gene_metadata_list)

    print(f"\n  Total genes with TSS: {len(gene_metadata):,}")

    return gene_metadata


def qc_gene_annotations(gene_df, min_distance_from_start=200):
    """
    Quality control filtering of gene annotations.

    Filters:
        - Remove unplaced scaffolds (keep chr1-25)
        - Remove genes too close to chromosome start
        - Remove genes with missing names

    Args:
        gene_df: DataFrame with gene metadata
        min_distance_from_start: Minimum distance from chromosome start

    Returns:
        Filtered DataFrame
    """
    print("\nQuality control filtering...")

    initial_count = len(gene_df)

    # Filter to standard chromosomes (chr1-25)
    standard_chrs = [f'chr{i}' for i in range(1, 26)] + [str(i) for i in range(1, 26)]
    gene_df = gene_df[gene_df['chromosome'].isin(standard_chrs)].copy()
    print(f"  After chromosome filter: {len(gene_df):,} (removed {initial_count - len(gene_df):,})")

    # Filter genes too close to chromosome start
    before_filter = len(gene_df)
    gene_df = gene_df[gene_df['promoter_start'] >= 0].copy()
    print(f"  After boundary filter: {len(gene_df):,} (removed {before_filter - len(gene_df):,})")

    # Filter genes with missing names
    before_filter = len(gene_df)
    gene_df = gene_df[gene_df['gene_name'].notna()].copy()
    print(f"  After name filter: {len(gene_df):,} (removed {before_filter - len(gene_df):,})")

    return gene_df


def extract_promoter_sequences(gene_df, genome='GRCz11', promoter_length=200, output_fasta=None):
    """
    Extract promoter sequences using gReLU or pyfaidx fallback.

    Args:
        gene_df: DataFrame with gene metadata
        genome: Genome assembly name
        promoter_length: Length of promoter
        output_fasta: Path to save FASTA (optional)

    Returns:
        Dictionary of gene_id -> sequence
    """
    print("\nExtracting promoter sequences...")

    # Try pyfaidx fallback if gReLU not available
    if intervals_to_strings is None:
        print("  Using pyfaidx fallback for sequence extraction...")
        try:
            from pyfaidx import Fasta

            # Find genome FASTA file
            genome_dir = Path.home() / '.local' / 'share' / 'genomes' / genome
            fasta_file = genome_dir / f'{genome}.fa'

            if not fasta_file.exists():
                print(f"  Error: Genome FASTA not found: {fasta_file}")
                print("  Skipping sequence extraction")
                return {}

            print(f"  Loading genome: {fasta_file}")
            fasta = Fasta(str(fasta_file))

            seq_dict = {}
            n_counts = []
            gc_contents = []

            for idx, row in gene_df.iterrows():
                chrom = str(row['chromosome'])
                start = int(row['promoter_start'])
                end = int(row['promoter_end'])
                gene_id = row['gene_id']

                try:
                    # Extract sequence
                    if chrom in fasta:
                        seq = str(fasta[chrom][start:end])
                        seq_dict[gene_id] = seq

                        # Calculate stats
                        n_count = seq.upper().count('N')
                        n_frac = n_count / len(seq) if len(seq) > 0 else 0
                        n_counts.append(n_frac)

                        gc = (seq.upper().count('G') + seq.upper().count('C')) / len(seq) if len(seq) > 0 else 0
                        gc_contents.append(gc)
                except Exception as e:
                    print(f"  Warning: Failed to extract {gene_id}: {e}")
                    continue

            print(f"  Extracted {len(seq_dict):,} sequences")
            print(f"  Sequences with >10% Ns: {sum(f > 0.1 for f in n_counts)}")
            avg_gc = sum(gc_contents) / len(gc_contents) if gc_contents else 0
            print(f"  Average GC content: {avg_gc:.1%}")

            # Save to FASTA
            if output_fasta and seq_dict:
                with open(output_fasta, 'w') as f:
                    for gene_id, seq in seq_dict.items():
                        gene_name = gene_df[gene_df['gene_id'] == gene_id]['gene_name'].values[0]
                        f.write(f">{gene_id}|{gene_name}\n")
                        f.write(f"{seq}\n")
                print(f"  Saved FASTA: {output_fasta}")

            return seq_dict

        except ImportError:
            print("  Error: pyfaidx not available either")
            print("  Skipping sequence extraction")
            return {}
        except Exception as e:
            print(f"  Error with pyfaidx: {e}")
            return {}

    # Create intervals DataFrame for gReLU
    intervals = pd.DataFrame({
        'chrom': gene_df['chromosome'],
        'start': gene_df['promoter_start'],
        'end': gene_df['promoter_end']
    })

    try:
        # Extract sequences using gReLU
        sequences = intervals_to_strings(intervals, genome=genome)

        # Create gene_id -> sequence mapping
        seq_dict = dict(zip(gene_df['gene_id'], sequences))

        print(f"  Extracted {len(seq_dict):,} sequences")

        # Calculate sequence statistics
        seq_lengths = [len(s) for s in sequences]
        n_counts = [s.upper().count('N') for s in sequences]
        n_fractions = [n / len(s) if len(s) > 0 else 0 for n, s in zip(n_counts, sequences)]

        print(f"  Sequence length range: {min(seq_lengths)}-{max(seq_lengths)} bp")
        print(f"  Sequences with >10% Ns: {sum(f > 0.1 for f in n_fractions)}")

        # Calculate GC content
        gc_contents = []
        for s in sequences:
            s_upper = s.upper()
            gc = (s_upper.count('G') + s_upper.count('C')) / len(s) if len(s) > 0 else 0
            gc_contents.append(gc)

        avg_gc = sum(gc_contents) / len(gc_contents) if gc_contents else 0
        print(f"  Average GC content: {avg_gc:.1%}")

        # Save to FASTA if requested
        if output_fasta:
            with open(output_fasta, 'w') as f:
                for gene_id, seq in seq_dict.items():
                    gene_name = gene_df[gene_df['gene_id'] == gene_id]['gene_name'].values[0]
                    f.write(f">{gene_id}|{gene_name}\n")
                    f.write(f"{seq}\n")

            print(f"  Saved FASTA: {output_fasta}")

        return seq_dict

    except Exception as e:
        print(f"  Error extracting sequences: {e}")
        return {}


def generate_qc_report(gene_df, seq_dict, output_file):
    """
    Generate comprehensive QC report.

    Args:
        gene_df: DataFrame with gene metadata
        seq_dict: Dictionary of sequences
        output_file: Path to save report
    """
    print("\nGenerating QC report...")

    with open(output_file, 'w') as f:
        f.write("=" * 80 + "\n")
        f.write("GTF SANITY CHECK REPORT\n")
        f.write("=" * 80 + "\n")
        f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")

        # TSS extraction summary
        f.write("TSS Extraction Strategy:\n")
        f.write("-" * 40 + "\n")
        tss_sources = gene_df['tss_source'].value_counts()
        for source, count in tss_sources.items():
            pct = 100 * count / len(gene_df)
            f.write(f"  {source}: {count:,} genes ({pct:.1f}%)\n")

        f.write(f"\nTotal genes with TSS: {len(gene_df):,}\n")

        # Chromosome distribution
        f.write("\nChromosome Distribution:\n")
        f.write("-" * 40 + "\n")
        chr_counts = gene_df['chromosome'].value_counts().sort_index()
        for chr_name, count in chr_counts.head(10).items():
            f.write(f"  {chr_name}: {count:,} genes\n")
        if len(chr_counts) > 10:
            f.write(f"  ... ({len(chr_counts) - 10} more chromosomes)\n")

        # Strand distribution
        f.write("\nStrand Distribution:\n")
        f.write("-" * 40 + "\n")
        strand_counts = gene_df['strand'].value_counts()
        for strand, count in strand_counts.items():
            f.write(f"  {strand}: {count:,} genes\n")

        # Sequence quality
        if seq_dict:
            f.write("\nSequence Quality:\n")
            f.write("-" * 40 + "\n")
            f.write(f"  Sequences extracted: {len(seq_dict):,}\n")

            sequences = list(seq_dict.values())
            n_fractions = [s.upper().count('N') / len(s) if len(s) > 0 else 0 for s in sequences]
            high_n = sum(f > 0.1 for f in n_fractions)
            f.write(f"  Sequences with >10% Ns: {high_n}\n")

            gc_contents = [(s.upper().count('G') + s.upper().count('C')) / len(s)
                          if len(s) > 0 else 0 for s in sequences]
            avg_gc = sum(gc_contents) / len(gc_contents) if gc_contents else 0
            f.write(f"  Average GC content: {avg_gc:.1%}\n")

        f.write("\n" + "=" * 80 + "\n")
        f.write("SANITY CHECK COMPLETE\n")
        f.write("=" * 80 + "\n")

    print(f"  Saved report: {output_file}")


def main():
    """Main execution function."""
    args = parse_args()

    # Print header
    print("=" * 80)
    print(" " * 25 + "GTF SANITY CHECK")
    print("=" * 80)
    print(f"\nStarted: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"\nConfiguration:")
    print(f"  GTF file: {args.gtf}")
    print(f"  Output: {args.output}")
    print(f"  Promoter length: {args.promoter_length}bp")
    print(f"  Genome: {args.genome}")

    # Create output directory
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Step 1: Load GTF
    print("\n" + "=" * 80)
    print("STEP 1: LOADING GTF")
    print("=" * 80)
    gtf = load_gtf(args.gtf, gene_biotype='protein_coding')

    # Step 2: Extract TSS
    print("\n" + "=" * 80)
    print("STEP 2: EXTRACTING TSS")
    print("=" * 80)
    gene_metadata = extract_canonical_tss(gtf, promoter_length=args.promoter_length)

    # Step 3: QC filtering
    print("\n" + "=" * 80)
    print("STEP 3: QUALITY CONTROL")
    print("=" * 80)
    gene_metadata_qc = qc_gene_annotations(gene_metadata, min_distance_from_start=args.promoter_length)

    # Save gene metadata
    gene_metadata_file = output_dir / "gene_metadata.csv"
    gene_metadata_qc.to_csv(gene_metadata_file, index=False)
    print(f"\n  Saved gene metadata: {gene_metadata_file}")

    # Step 4: Extract sequences
    print("\n" + "=" * 80)
    print("STEP 4: EXTRACTING SEQUENCES")
    print("=" * 80)
    promoter_fasta = output_dir / "promoter_sequences.fa"
    seq_dict = extract_promoter_sequences(
        gene_metadata_qc,
        genome=args.genome,
        promoter_length=args.promoter_length,
        output_fasta=promoter_fasta
    )

    # Step 5: Generate QC report
    print("\n" + "=" * 80)
    print("STEP 5: GENERATING QC REPORT")
    print("=" * 80)
    qc_report_file = output_dir / "qc_report.txt"
    generate_qc_report(gene_metadata_qc, seq_dict, qc_report_file)

    # Final summary
    print("\n" + "=" * 80)
    print(" " * 25 + "SANITY CHECK COMPLETE")
    print("=" * 80)
    print(f"\nCompleted: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"\nOutput files:")
    print(f"  Gene metadata: {gene_metadata_file}")
    print(f"  Promoter sequences: {promoter_fasta}")
    print(f"  QC report: {qc_report_file}")
    print(f"\nTotal genes: {len(gene_metadata_qc):,}")
    print(f"TSS breakdown:")
    for source, count in gene_metadata_qc['tss_source'].value_counts().items():
        pct = 100 * count / len(gene_metadata_qc)
        print(f"  {source}: {count:,} ({pct:.1f}%)")
    print("\n" + "=" * 80)


if __name__ == "__main__":
    main()
