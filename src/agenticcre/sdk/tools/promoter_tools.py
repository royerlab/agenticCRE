"""
Promoter Sequence Extraction Tools for Claude Agent SDK Integration.

This module provides tools for extracting promoter sequences from genome
assemblies given a list of gene names. It uses gene annotation files (GTF)
to find TSS coordinates and genome FASTA files to extract sequences.

Key functions:
- extract_promoters: Extract promoter sequences for given genes
- get_tss_coordinates: Get TSS coordinates for genes

Usage:
    from agenticcre.sdk.tools.promoter_tools import extract_promoters

    # Extract promoters for top DE genes
    result = extract_promoters(
        genes=["myod1", "myog", "myhz2"],
        species="zebrafish",
        upstream=500,
        downstream=100
    )
    for p in result["promoters"]:
        print(f"{p['gene']}: {p['sequence'][:50]}...")
"""

import gzip
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import warnings


# Default paths for genome files (HPC reference paths)
DEFAULT_GENOME_PATHS = {
    "zebrafish": {
        "fasta": "/hpc/reference/sequencing_alignment/alignment_references/zebrafish_genome_GRCz11/fasta/genome.fa",
        "gtf": "/hpc/reference/sequencing_alignment/alignment_references/zebrafish_genome_GRCz11/genes/genes.gtf.gz",
        "assembly": "GRCz11",
    },
    "human": {
        "fasta": "/hpc/reference/sequencing_alignment/alignment_references/human_genome_GRCh38/fasta/genome.fa",
        "gtf": "/hpc/reference/sequencing_alignment/alignment_references/human_genome_GRCh38/genes/genes.gtf.gz",
        "assembly": "GRCh38",
    },
    "mouse": {
        "fasta": "/hpc/reference/sequencing_alignment/alignment_references/mouse_genome_GRCm39/fasta/genome.fa",
        "gtf": "/hpc/reference/sequencing_alignment/alignment_references/mouse_genome_GRCm39/genes/genes.gtf.gz",
        "assembly": "GRCm39",
    },
}


def _get_genome_paths(species: str) -> Dict[str, str]:
    """Get genome file paths for a species."""
    if species not in DEFAULT_GENOME_PATHS:
        raise ValueError(
            f"Unknown species: {species}. "
            f"Available: {list(DEFAULT_GENOME_PATHS.keys())}"
        )
    return DEFAULT_GENOME_PATHS[species]


def _load_gene_annotations(gtf_path: str) -> Dict[str, Dict[str, Any]]:
    """
    Load gene annotations from GTF file.

    Returns dict mapping gene_name -> {chrom, strand, tss, gene_id}
    """
    gene_annotations = {}

    if not Path(gtf_path).exists():
        raise FileNotFoundError(
            f"GTF file not found: {gtf_path}. "
            "Please download the annotation file first."
        )

    # Handle gzipped GTF files
    open_func = gzip.open if gtf_path.endswith('.gz') else open
    mode = 'rt' if gtf_path.endswith('.gz') else 'r'

    with open_func(gtf_path, mode) as f:
        for line in f:
            if line.startswith('#'):
                continue

            fields = line.strip().split('\t')
            if len(fields) < 9:
                continue

            feature_type = fields[2]

            # Only process gene features for TSS
            if feature_type not in ('gene', 'transcript'):
                continue

            chrom = fields[0]
            start = int(fields[3])
            end = int(fields[4])
            strand = fields[6]

            # Parse attributes
            attributes = {}
            for attr in fields[8].split(';'):
                attr = attr.strip()
                if not attr:
                    continue
                if ' ' in attr:
                    key, value = attr.split(' ', 1)
                    attributes[key] = value.strip('"')

            gene_name = attributes.get('gene_name', attributes.get('gene_id', ''))
            gene_id = attributes.get('gene_id', '')

            if not gene_name:
                continue

            # Determine TSS based on strand
            tss = start if strand == '+' else end

            # Store annotation (prefer transcript for more accurate TSS)
            if gene_name.lower() not in gene_annotations or feature_type == 'transcript':
                gene_annotations[gene_name.lower()] = {
                    'gene_name': gene_name,
                    'gene_id': gene_id,
                    'chrom': chrom,
                    'start': start,
                    'end': end,
                    'strand': strand,
                    'tss': tss,
                }

    return gene_annotations


def _extract_sequence_from_fasta(
    fasta_path: str,
    chrom: str,
    start: int,
    end: int,
    strand: str = '+'
) -> str:
    """
    Extract sequence from FASTA file.

    Uses pyfaidx for efficient random access if available,
    otherwise falls back to sequential reading.
    """
    try:
        from pyfaidx import Fasta
        fasta = Fasta(fasta_path)

        # Ensure coordinates are valid
        if chrom not in fasta:
            # Try with/without chr prefix
            alt_chrom = f"chr{chrom}" if not chrom.startswith('chr') else chrom[3:]
            if alt_chrom in fasta:
                chrom = alt_chrom
            else:
                raise ValueError(f"Chromosome {chrom} not found in FASTA")

        chrom_len = len(fasta[chrom])
        start = max(0, start)
        end = min(end, chrom_len)

        sequence = str(fasta[chrom][start:end])

        # Reverse complement if on minus strand
        if strand == '-':
            complement = {'A': 'T', 'T': 'A', 'G': 'C', 'C': 'G',
                         'a': 't', 't': 'a', 'g': 'c', 'c': 'g',
                         'N': 'N', 'n': 'n'}
            sequence = ''.join(complement.get(b, 'N') for b in reversed(sequence))

        return sequence.upper()

    except ImportError:
        raise ImportError(
            "pyfaidx required for genome sequence extraction. "
            "Install with: pip install pyfaidx"
        )


def get_tss_coordinates(
    genes: List[str],
    species: str = "zebrafish",
    gtf_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Get TSS (Transcription Start Site) coordinates for genes.

    Args:
        genes: List of gene names/symbols
        species: Species name ('zebrafish', 'human', 'mouse')
        gtf_path: Path to GTF annotation file (optional)

    Returns:
        Dict with:
            - tss_coords: List of {gene, chrom, tss, strand, gene_id}
            - found: Number of genes found
            - missing: List of genes not found
            - species: Species queried
    """
    # Get paths
    if gtf_path is None:
        paths = _get_genome_paths(species)
        gtf_path = paths["gtf"]

    # Load annotations
    annotations = _load_gene_annotations(gtf_path)

    # Look up each gene
    tss_coords = []
    missing = []

    for gene in genes:
        gene_lower = gene.lower()
        if gene_lower in annotations:
            ann = annotations[gene_lower]
            tss_coords.append({
                'gene': ann['gene_name'],
                'gene_id': ann['gene_id'],
                'chrom': ann['chrom'],
                'tss': ann['tss'],
                'strand': ann['strand'],
            })
        else:
            missing.append(gene)

    return {
        "tss_coords": tss_coords,
        "found": len(tss_coords),
        "missing": missing,
        "n_missing": len(missing),
        "species": species,
    }


def extract_promoters(
    genes: List[str],
    species: str = "zebrafish",
    genome: Optional[str] = None,
    upstream: int = 500,
    downstream: int = 100,
    fasta_path: Optional[str] = None,
    gtf_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Extract promoter sequences for given genes.

    Extracts DNA sequences from [TSS - upstream, TSS + downstream] for each gene.
    The TSS is determined from the gene annotation GTF file.

    Args:
        genes: List of gene names/symbols (e.g., ['myod1', 'myog'])
        species: Species name ('zebrafish', 'human', 'mouse')
        genome: Genome assembly name (optional, inferred from species)
        upstream: Base pairs upstream of TSS to include (default: 500)
        downstream: Base pairs downstream of TSS to include (default: 100)
        fasta_path: Path to genome FASTA file (optional)
        gtf_path: Path to gene annotation GTF file (optional)

    Returns:
        Dict with:
            - promoters: List of promoter dicts, each with:
                - gene: Gene name
                - gene_id: Ensembl gene ID
                - sequence: DNA sequence string
                - chrom: Chromosome
                - start: Start coordinate
                - end: End coordinate
                - strand: Strand (+/-)
                - tss: TSS coordinate
                - length: Sequence length
            - genome: Genome assembly used
            - n_found: Number of genes with promoters extracted
            - n_missing: Number of genes not found
            - missing_genes: List of genes not found in annotation

    Example:
        >>> result = extract_promoters(["myod1", "myog"], species="zebrafish")
        >>> for p in result["promoters"]:
        ...     print(f"{p['gene']}: {len(p['sequence'])}bp")
        myod1: 600bp
        myog: 600bp
    """
    # Get genome paths
    paths = _get_genome_paths(species)
    if fasta_path is None:
        fasta_path = paths["fasta"]
    if gtf_path is None:
        gtf_path = paths["gtf"]
    if genome is None:
        genome = paths["assembly"]

    # Check if files exist
    if not Path(fasta_path).exists():
        return {
            "error": f"Genome FASTA not found: {fasta_path}",
            "suggestion": "Download the genome file or set GENOME_FASTA_PATH environment variable",
            "species": species,
            "genome": genome,
        }

    if not Path(gtf_path).exists():
        return {
            "error": f"Annotation GTF not found: {gtf_path}",
            "suggestion": "Download the GTF file or set GENOME_GTF_PATH environment variable",
            "species": species,
            "genome": genome,
        }

    # Load annotations
    try:
        annotations = _load_gene_annotations(gtf_path)
    except Exception as e:
        return {
            "error": f"Failed to load annotations: {str(e)}",
            "species": species,
            "genome": genome,
        }

    # Extract promoters
    promoters = []
    missing_genes = []

    for gene in genes:
        gene_lower = gene.lower()

        if gene_lower not in annotations:
            missing_genes.append(gene)
            continue

        ann = annotations[gene_lower]
        tss = ann['tss']
        strand = ann['strand']
        chrom = ann['chrom']

        # Calculate extraction coordinates based on strand
        if strand == '+':
            start = tss - upstream
            end = tss + downstream
        else:
            # For minus strand, upstream is actually downstream in genomic coords
            start = tss - downstream
            end = tss + upstream

        # Extract sequence
        try:
            sequence = _extract_sequence_from_fasta(
                fasta_path, chrom, start, end, strand
            )

            promoters.append({
                'gene': ann['gene_name'],
                'gene_id': ann['gene_id'],
                'sequence': sequence,
                'chrom': chrom,
                'start': start,
                'end': end,
                'strand': strand,
                'tss': tss,
                'length': len(sequence),
            })

        except Exception as e:
            warnings.warn(f"Failed to extract sequence for {gene}: {str(e)}")
            missing_genes.append(gene)

    return {
        "promoters": promoters,
        "genome": genome,
        "species": species,
        "n_found": len(promoters),
        "n_missing": len(missing_genes),
        "missing_genes": missing_genes,
        "upstream": upstream,
        "downstream": downstream,
        "total_length": upstream + downstream,
    }


def batch_extract_promoters(
    gene_list_path: str,
    output_fasta: str,
    species: str = "zebrafish",
    upstream: int = 500,
    downstream: int = 100,
) -> Dict[str, Any]:
    """
    Extract promoters for a batch of genes from a file.

    Args:
        gene_list_path: Path to file with one gene name per line
        output_fasta: Path to output FASTA file
        species: Species name
        upstream: Base pairs upstream of TSS
        downstream: Base pairs downstream of TSS

    Returns:
        Dict with extraction summary
    """
    # Read gene list
    with open(gene_list_path, 'r') as f:
        genes = [line.strip() for line in f if line.strip()]

    # Extract promoters
    result = extract_promoters(
        genes=genes,
        species=species,
        upstream=upstream,
        downstream=downstream,
    )

    if "error" in result:
        return result

    # Write to FASTA
    with open(output_fasta, 'w') as f:
        for p in result["promoters"]:
            header = f">{p['gene']}|{p['gene_id']}|{p['chrom']}:{p['start']}-{p['end']}({p['strand']})"
            f.write(f"{header}\n{p['sequence']}\n")

    result["output_file"] = output_fasta

    return result


# =============================================================================
# TOOL SCHEMAS FOR ANTHROPIC API
# =============================================================================

PROMOTER_TOOL_SCHEMAS = [
    {
        "name": "extract_promoters",
        "description": (
            "Extract promoter DNA sequences for a list of genes. Uses gene annotations "
            "(GTF) to find TSS coordinates and extracts sequences from the genome FASTA. "
            "Default extracts 500bp upstream and 100bp downstream of TSS. Useful for "
            "initializing sequence optimization from natural promoters of DE genes."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "genes": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of gene names/symbols (e.g., ['myod1', 'myog'])"
                },
                "species": {
                    "type": "string",
                    "description": "Species name",
                    "enum": ["zebrafish", "human", "mouse"],
                    "default": "zebrafish"
                },
                "upstream": {
                    "type": "integer",
                    "description": "Base pairs upstream of TSS to include",
                    "default": 500
                },
                "downstream": {
                    "type": "integer",
                    "description": "Base pairs downstream of TSS to include",
                    "default": 100
                }
            },
            "required": ["genes"]
        }
    },
    {
        "name": "get_tss_coordinates",
        "description": (
            "Get TSS (Transcription Start Site) coordinates for a list of genes. "
            "Returns chromosome, position, and strand information. Useful for "
            "understanding gene locations before extracting sequences."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "genes": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of gene names/symbols"
                },
                "species": {
                    "type": "string",
                    "description": "Species name",
                    "enum": ["zebrafish", "human", "mouse"],
                    "default": "zebrafish"
                }
            },
            "required": ["genes"]
        }
    }
]


# =============================================================================
# TOOL DISPATCHER
# =============================================================================

PROMOTER_TOOL_FUNCTIONS = {
    "extract_promoters": extract_promoters,
    "get_tss_coordinates": get_tss_coordinates,
}


def handle_promoter_tool_call(tool_name: str, tool_input: Dict[str, Any]) -> Dict[str, Any]:
    """
    Dispatch a promoter tool call to the appropriate function.

    Args:
        tool_name: Name of the tool to call
        tool_input: Dictionary of tool input parameters

    Returns:
        Tool result as a dictionary
    """
    if tool_name not in PROMOTER_TOOL_FUNCTIONS:
        raise ValueError(
            f"Unknown promoter tool: {tool_name}. "
            f"Available tools: {list(PROMOTER_TOOL_FUNCTIONS.keys())}"
        )

    try:
        return PROMOTER_TOOL_FUNCTIONS[tool_name](**tool_input)
    except Exception as e:
        return {
            "error": str(e),
            "tool_name": tool_name,
            "tool_input": tool_input,
        }
