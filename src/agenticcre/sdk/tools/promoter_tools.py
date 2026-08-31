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
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union
import warnings

from agenticcre import paths as _manifest_paths
from agenticcre.data import paths as _paths


def _manifest(name: str):
    """Resolve a genome artifact through the data manifest, or None.

    Two path resolvers coexist in this repo. ``agenticcre.data.paths`` is keyed
    on configs/paths.yaml, which does not exist in a stock checkout, so it
    returns None. ``agenticcre.paths`` is manifest-backed and falls through to
    the lab/HPC ``legacy_default``, so it resolves the real genomes with zero
    configuration.

    A live mouse agent run hit exactly this seam: extract_promoters reported
    "mouse reference genome not configured" while the same FASTA resolved fine
    one layer down, which the agent flagged as an infrastructure inconsistency.
    """
    try:
        resolved = _manifest_paths.resolve(name)
    except Exception:  # noqa: BLE001 - a manifest miss must never break import
        return None
    return str(resolved) if resolved else None


# Default genome file paths resolved via env / configs/paths.yaml, falling back
# to the data manifest (no personal or absolute lab paths baked in). Values may
# be None; AGENTICCRE_* env-var overrides in GENOME_PATH_ENV_VARS still take
# precedence at lookup time.
DEFAULT_GENOME_PATHS = {
    "zebrafish": {
        "fasta": _paths.resolve("zebrafish_fasta") or _manifest("zebrafish_grcz11_fasta"),
        "gtf": _paths.resolve("zebrafish_gtf") or _manifest("zebrafish_grcz11_gtf"),
        "assembly": "GRCz11",
    },
    "human": {
        "fasta": (os.environ.get("AGENTICCRE_HUMAN_FASTA")
                  or os.environ.get("AGENTICCRE_HG38_FASTA")
                  or _manifest("human_grch38_fasta")),
        "gtf": (os.environ.get("AGENTICCRE_HUMAN_GTF")
                or os.environ.get("AGENTICCRE_HG38_GTF")
                or _manifest("human_grch38_gtf")),
        "assembly": "GRCh38",
    },
    "mouse": {
        # mm10 is the mouse default: it is Borzoi's training build, the assembly
        # of the Rosa26_mouse insertion site, and the build Borzoi's own track
        # annotations are on -- i.e. everything on the DESIGN path.
        #
        # It is NOT the whole story, and the gap is load-bearing. NCBI's mouse
        # annotation is GRCm39 (accession NC_000067.7; see
        # annotations/gene_coords.py ASSEMBLY_BY_SPECIES), so
        # mammalian_known_cres returns GRCm39 intervals and cannot do otherwise.
        # Reading those out of the mm10 FASTA yields a region 24.7% identical to
        # the intended one -- chance, for a 4-letter alphabet -- and a live run
        # scored Borzoi on exactly that. The true element sat 72,262 bp away.
        #
        # Which is why, for a species with more than one staged build,
        # extract_genomic_sequences REQUIRES assembly= rather than guessing:
        # provenance is not inferable at the call site, and guessing is what
        # caused the bug. assembly= then SELECTS the matching FASTA, so
        # GRCm39-sourced coordinates still resolve correctly.
        #
        # FASTA and GTF are resolved as a PAIR so they cannot diverge.
        "fasta": (os.environ.get("AGENTICCRE_MOUSE_FASTA")
                  or os.environ.get("AGENTICCRE_MM10_FASTA")
                  or _manifest("mouse_mm10_fasta")),
        "gtf": (os.environ.get("AGENTICCRE_MOUSE_GTF")
                or os.environ.get("AGENTICCRE_MM10_GTF")
                or _manifest("mouse_mm10_gtf")),
        "assembly": "mm10",
    },
}

GENOME_PATH_ENV_VARS = {
    "zebrafish": {
        "fasta": ("AGENTICCRE_ZEBRAFISH_FASTA", "AGENTICCRE_GRCZ11_FASTA"),
        "gtf": ("AGENTICCRE_ZEBRAFISH_GTF", "AGENTICCRE_GRCZ11_GTF"),
    },
    "human": {
        "fasta": ("AGENTICCRE_HUMAN_FASTA", "AGENTICCRE_HG38_FASTA"),
        "gtf": ("AGENTICCRE_HUMAN_GTF", "AGENTICCRE_HG38_GTF"),
    },
    "mouse": {
        "fasta": ("AGENTICCRE_MOUSE_FASTA", "AGENTICCRE_GRCM39_FASTA", "AGENTICCRE_MM10_FASTA"),
        "gtf": ("AGENTICCRE_MOUSE_GTF", "AGENTICCRE_GRCM39_GTF", "AGENTICCRE_MM10_GTF"),
    },
}


def _first_existing_env_path(env_vars: Tuple[str, ...]) -> Optional[str]:
    """Return first existing path named by env vars, or None if unset/missing."""
    for env_var in env_vars:
        raw = os.environ.get(env_var, "").strip()
        if raw and Path(raw).exists():
            return raw
    return None


def _get_genome_paths(species: str) -> Dict[str, str]:
    """Get genome file paths for a species, honoring AGENTICCRE_* overrides."""
    if species not in DEFAULT_GENOME_PATHS:
        raise ValueError(
            f"Unknown species: {species}. "
            f"Available: {list(DEFAULT_GENOME_PATHS.keys())}"
        )
    paths = dict(DEFAULT_GENOME_PATHS[species])
    envs = GENOME_PATH_ENV_VARS.get(species, {})
    fasta_override = _first_existing_env_path(envs.get("fasta", ()))
    gtf_override = _first_existing_env_path(envs.get("gtf", ()))
    if fasta_override:
        paths["fasta"] = fasta_override
    if gtf_override:
        paths["gtf"] = gtf_override
    return paths


# Transcript biotypes whose 5' end is NOT a transcription start site. Ensembl
# and GENCODE build these isoforms from fragmentary evidence, so their 5'
# boundary routinely sits deep inside the gene body, often inside a coding exon.
#
# A future release adding another 5'-truncated biotype falls into tier 2 and
# could win on the most-5' rule. Review this list when a reference is bumped.
UNRELIABLE_TSS_BIOTYPES = frozenset({
    'retained_intron',
    'processed_transcript',
    'nonsense_mediated_decay',
    'non_stop_decay',
    'protein_coding_CDS_not_defined',
})


def _biotype(attributes: Dict[str, str], kind: str) -> str:
    """Read a gene or transcript biotype under either GTF spelling.

    Ensembl writes ``gene_biotype`` / ``transcript_biotype``; GENCODE writes
    ``gene_type`` / ``transcript_type``. Both are staged here and the split runs
    along the species line: GRCz11 is Ensembl (1,121,727 ``transcript_biotype``
    occurrences, 0 ``transcript_type``), while GENCODE v47 human and vM31 mouse
    are the mirror image (0 and 0 against 4,038,715 and 1,848,455). Reading one
    spelling only puts every mammalian isoform in a single tier and leaves the
    biotype provenance empty for all 77,307 human and 56,832 mouse genes.
    """
    return attributes.get(f'{kind}_biotype') or attributes.get(f'{kind}_type', '')


def _tss_rank(
    feature_type: str,
    attribute_column: str,
    attributes: Dict[str, str],
    strand: str,
    tss: int,
    start: int,
    end: int,
) -> Tuple[int, int, int, str]:
    """Sort key deciding which GTF row supplies a gene's TSS. Lower wins.

    Tiers, best first: an Ensembl-canonical transcript; a transcript whose
    biotype matches the gene's; any other transcript that is not a known
    5'-truncated biotype; the gene row; a 5'-truncated transcript. The gene row
    outranks a truncated transcript because its 5' boundary is the outermost
    boundary of the locus, so a window anchored there cannot land in an exon.

    WHAT WENT WRONG BEFORE. The previous code used GTF file order: it overwrote
    the stored TSS on every transcript row, so whichever isoform the GTF listed
    last won. Any 5'-truncated isoform listed after a full-length one took the
    TSS, whatever its biotype -- biotype was never the mechanism. Of the 4,879
    GRCz11 genes this repairs, the old pick was an ordinary ``protein_coding``
    transcript for 3,002 (62%), ``retained_intron`` for 1,183,
    ``processed_transcript`` for 604 and ``nonsense_mediated_decay`` for 90. On
    the armA_Z2 seeds it handed krt92, fabp2 and tm4sf4 a 5' end 384-657 bp
    into the gene body. krt92's 200 bp "promoter" then translated as a
    53-residue keratin rod-domain reading frame
    (YLEKVRTLERANADLELKIRQFLDSKTAPSARDYSAYYATISDLQVKVLYVTC). fabp2's window
    straddled the start codon rather than being coding throughout: 133 bp
    non-coding plus 68 bp coding, with the FABP2 initiator ATG and
    MTFNGTWKVDRNENYE inside it (first CDS base 25,848,648).

    THE MOST-5' TERM DOES MOST OF THE WORK. ``-tss if strand == '-' else tss``
    is not a determinism detail. Remove it, leaving tier + longest span +
    transcript id, and 490 GRCz11 genes get a TSS inside their own first CDS
    instead of 6, while every one of the four armA_Z2 expectations still holds.
    Do not replace it with another deterministic tie-break.
    (Measured: coro7 chr3, four protein_coding isoforms, longest-span pick
    11,922,713 against an outermost 5' end of 12,381,272.)

    POLICY, and it is a scientific choice, not a repair. Where a locus has
    several equally annotated protein-coding first exons, this returns the
    OUTERMOST annotated 5' end, which is what a genome browser shows for the
    symbol. It cannot pick the isoform dominant in the target cell type;
    nothing in this tool sees expression. That case is common, not marginal:
    7,394 of the 10,928 GRCz11 names whose TSS moves had a ``protein_coding``
    old pick, so for those the tool is choosing between two legitimate
    promoters. grid1b (chr12) has protein_coding starts at 12,112,384 and
    12,789,853; ctnna2 (chr1) has nine transcripts across seven distinct
    starts, spanning 42,224,769 to 42,874,410.

    Tier 0 is dormant on GRCz11 (``grep -c Ensembl_canonical`` returns 0) and
    fires for every gene on GENCODE v47 and vM31, which is why the tier
    ordering below is the only defence if a reference without canonical tags is
    ever configured for human or mouse.
    """
    transcript_biotype = _biotype(attributes, 'transcript')
    gene_biotype = _biotype(attributes, 'gene')

    if feature_type == 'gene':
        tier = 3
    elif 'Ensembl_canonical' in attribute_column:
        tier = 0
    elif transcript_biotype and transcript_biotype == gene_biotype:
        tier = 1
    elif transcript_biotype not in UNRELIABLE_TSS_BIOTYPES:
        tier = 2
    else:
        tier = 4

    return (
        tier,
        -tss if strand == '-' else tss,
        start - end,
        attributes.get('transcript_id', ''),
    )


def _load_gene_annotations(gtf_path: str) -> Dict[str, Dict[str, Any]]:
    """
    Load gene annotations from GTF file.

    Returns dict mapping gene_name -> {chrom, strand, tss, gene_id,
    transcript_id, transcript_biotype, tss_feature}.

    The TSS comes from the best-ranked annotation row for the gene, chosen by
    ``_tss_rank``, never from whichever row the GTF happens to list last.

    ``tss_feature`` is the GTF feature the TSS came from, 'transcript' or
    'gene'. The name avoids a collision, and the collision would have been
    with the AGENT rather than with Python: annotations/__init__.py:31,166
    already exports a TSS provenance column whose value is the annotation
    PROVIDER ("NCBI"), and mammalian_tools.py:427 tells the agent in prose not
    to mix that provider's TSS with the GENCODE TSS this function returns.
    Both tools are on the biologist allowlist and land in one context, so
    giving that column's name a second meaning here would mislead the reader
    of the trace even though every caller keeps working.
    """
    gene_annotations = {}
    best_rank: Dict[str, Tuple[int, int, int, str]] = {}

    if not gtf_path or not Path(gtf_path).exists():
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

            # Store annotation, keeping the best-ranked row for this locus.
            #
            # DUPLICATE GENE NAMES ARE FROZEN, DELIBERATELY. One gene NAME can
            # belong to distinct loci: 371 names on GRCz11, mostly mir-430
            # clusters and si: clones (phtf2 has two gene_ids on chr4, at
            # 31,259-45,642 and 38,344-45,396). Ranking those against each
            # other would compare coordinates across chromosomes, which means
            # nothing, so a new gene_id replaces the entry outright and keeps
            # the pre-existing last-locus-wins behaviour. That is a separate
            # defect in this function, left unfixed on purpose, and it is what
            # inflates the naive post-fix residual from 6 genes to 328. The
            # rank decides only between isoforms of ONE locus.
            #
            # RESIDUAL, measured per gene_id over single-locus names:
            # 4,883 GRCz11 genes returned a TSS downstream of their own first
            # CDS base before this change and 6 do after (GENCODE v47 human
            # 9,092 -> 1,163; vM31 mouse 7,862 -> 665). Every residual gene has
            # a gene row and none is truncated-only. On all three references 0
            # residual genes put the TSS downstream of the SELECTED
            # transcript's own first CDS base, so what remains is the metric
            # comparing one isoform's 5' end against a different isoform's
            # more-5' CDS, not a promoter window inside coding sequence. The 6
            # GRCz11 cases are 3 TR_J_gene loci and 2 si: clones whose
            # annotated CDS starts 1-40 bp before the gene record, plus
            # cr387932.1, whose first CDS sits 14,377 bp outside its own gene
            # interval. The tool still emits no warning for them.
            key = gene_name.lower()
            rank = _tss_rank(
                feature_type, fields[8], attributes, strand, tss, start, end
            )
            stored = gene_annotations.get(key)
            same_locus = stored is not None and stored['gene_id'] == gene_id
            if not same_locus or rank < best_rank[key]:
                best_rank[key] = rank
                gene_annotations[key] = {
                    'gene_name': gene_name,
                    'gene_id': gene_id,
                    'chrom': chrom,
                    'start': start,
                    'end': end,
                    'strand': strand,
                    'tss': tss,
                    'transcript_id': attributes.get('transcript_id', ''),
                    'transcript_biotype': _biotype(attributes, 'transcript'),
                    'tss_feature': feature_type,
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
            - tss_coords: List of {gene, chrom, tss, strand, gene_id,
              transcript_id, transcript_biotype, tss_feature}
            - found: Number of genes found
            - missing: List of genes not found
            - species: Species queried

    Which isoform supplies the TSS: where a locus has several equally
    annotated protein-coding first exons, this returns the OUTERMOST annotated
    5' end, which is what a genome browser shows for the symbol. It cannot pick
    the isoform dominant in the target cell type; nothing in this tool sees
    expression. Read ``transcript_id`` and ``transcript_biotype`` to see which
    isoform was used. ``tss_feature`` is the GTF feature ('transcript' or
    'gene'); it is not the NCBI provenance column that mammalian_known_cres
    returns (annotations/__init__.py:166), and the two TSSs must not be mixed
    in one calculation.
    """
    # Get paths
    if gtf_path is None:
        paths = _get_genome_paths(species)
        gtf_path = paths["gtf"]

    # No reference configured -> graceful error instead of Path(None) / raise.
    if not gtf_path:
        return {
            "error": (
                f"{species} reference genome not configured; set "
                f"AGENTICCRE_{species.upper()}_FASTA/_GTF or configs/paths.yaml "
                f"— see docs/reference/DATA.md"
            ),
            "tss_coords": [],
            "found": 0,
            "missing": list(genes),
            "n_missing": len(genes),
            "species": species,
        }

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
                'transcript_id': ann.get('transcript_id', ''),
                'transcript_biotype': ann.get('transcript_biotype', ''),
                'tss_feature': ann.get('tss_feature', ''),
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
                - transcript_id: Isoform whose 5' end supplied the TSS
                - transcript_biotype: Biotype of that isoform
                - tss_feature: GTF feature the TSS came from
                  ('transcript'/'gene'). Not the NCBI provenance column
                  mammalian_known_cres returns (annotations/__init__.py:166).
                - length: Sequence length
            - genome: Genome assembly used
            - n_found: Number of genes with promoters extracted
            - n_missing: Number of genes not found
            - missing_genes: List of genes not found in annotation

    Which isoform supplies the TSS: where a locus has several equally
    annotated protein-coding first exons, this returns the OUTERMOST annotated
    5' end, which is what a genome browser shows for the symbol. It cannot pick
    the isoform dominant in the target cell type; nothing in this tool sees
    expression. A window from an earlier release of this tool is a different
    molecule and must be re-derived, not relabelled: on GRCz11, 10,928 of
    31,192 gene names move (35.0%, median 1,503 bp, max 677,469 bp, 343 above
    100 kb); on GENCODE v47, 29,684 of 77,307 human names (38.4%, 1,934 above
    100 kb, max 2,297,947 bp); on vM31, 18,170 of 56,832 mouse names (32.0%,
    789 above 100 kb, max 2,229,033 bp). No gene_id and no chromosome changes.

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

    # No reference configured (env / configs/paths.yaml unset) -> graceful error
    # rather than constructing Path(None) downstream.
    if not fasta_path or not gtf_path:
        return {
            "error": (
                f"{species} reference genome not configured; set "
                f"AGENTICCRE_{species.upper()}_FASTA/_GTF or configs/paths.yaml "
                f"— see docs/reference/DATA.md"
            ),
            "species": species,
            "genome": genome,
        }

    # Check if files exist
    if not fasta_path or not Path(fasta_path).exists():
        return {
            "error": f"Genome FASTA not found: {fasta_path}",
            "suggestion": "Download the genome file or set GENOME_FASTA_PATH environment variable",
            "species": species,
            "genome": genome,
        }

    if not gtf_path or not Path(gtf_path).exists():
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
                'transcript_id': ann.get('transcript_id', ''),
                'transcript_biotype': ann.get('transcript_biotype', ''),
                'tss_feature': ann.get('tss_feature', ''),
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


def _parse_region(region: Union[str, Dict[str, Any]], one_based: bool = True) -> Dict[str, Any]:
    """Parse a genomic region string/dict into chrom/start/end/strand/name.

    String format is ``chr:start-end`` with commas allowed.  Coordinates are
    interpreted as 1-based inclusive by default, matching common browser/GTF
    notation; set ``one_based=False`` for 0-based half-open inputs.
    """
    if isinstance(region, dict):
        chrom = str(region.get("chrom") or region.get("chromosome") or "")
        start = int(region["start"])
        end = int(region["end"])
        strand = str(region.get("strand", "+"))
        name = str(region.get("name") or region.get("id") or region.get("gene") or f"{chrom}:{start}-{end}")
    elif isinstance(region, str):
        m = re.match(r"^([^:]+):(\d[\d,]*)-(\d[\d,]*)(?:\(([+-])\))?$", region.strip())
        if not m:
            raise ValueError(
                f"Invalid region {region!r}; expected 'chr:start-end' or dict with chrom/start/end"
            )
        chrom = m.group(1)
        start = int(m.group(2).replace(",", ""))
        end = int(m.group(3).replace(",", ""))
        strand = m.group(4) or "+"
        name = region
    else:
        raise ValueError(f"region must be string or dict, got {type(region).__name__}")

    if end < start:
        raise ValueError(f"Region end {end} is before start {start}: {region!r}")
    start0 = start - 1 if one_based else start
    end0 = end if one_based else end
    return {"name": name, "chrom": chrom, "start0": start0, "end0": end0, "strand": strand}


# Alternate builds a species has available, beyond its annotation-space default.
# assembly= SELECTS among these; it is not merely an assertion against the
# default. Mouse genuinely runs two builds at once -- NCBI/GENCODE annotation is
# GRCm39, while Borzoi flanks, the Rosa26 site and the UW ATAC atlas are all
# mm10 -- so a caller holding an mm10 coordinate must be able to read mm10 bases.
_ASSEMBLY_ARTIFACTS_BY_SPECIES: dict[str, dict[str, str]] = {
    "human": {"grch38": "human_grch38_fasta", "hg38": "human_grch38_fasta"},
    "mouse": {"grcm39": "mouse_grcm39_fasta", "mm10": "mouse_mm10_fasta"},
    "zebrafish": {"grcz11": "zebrafish_grcz11_fasta", "danrer11": "zebrafish_grcz11_fasta"},
}


def _resolve_requested_assembly(
    requested: Optional[str], resolved: str, species: str
) -> tuple[Optional[str], Optional[str], Optional[str]]:
    """Honour an explicit ``assembly``, or explain which build was assumed.

    Returns ``(fasta_override, assembly_in_use, warning)``.

    Reading one build's coordinates out of another's FASTA does not error -- it
    silently returns different DNA. Measured on mouse chr1:135,682,711-135,684,242,
    mm10 vs GRCm39 at the same coordinates is **24.7% identical** (chance for a
    4-letter alphabet); the intended element sits 72,262 bp away. A live run
    scored Borzoi on that wrong region and called it "Real mm10 sequence".

    Selecting rather than asserting matters because the failure is symmetric.
    Refusing a non-default build would leave mm10-sourced coordinates -- the
    Rosa26 site, Borzoi track annotations -- silently served GRCm39 bases, which
    is the same bug facing the other way.
    """
    if not requested:
        builds = sorted(_ASSEMBLY_ARTIFACTS_BY_SPECIES.get(species, {}))
        distinct = set(_ASSEMBLY_ARTIFACTS_BY_SPECIES.get(species, {}).values())
        if len(distinct) > 1:
            # REQUIRED, not defaulted. Where two builds are genuinely in play the
            # call site cannot know which one the caller's coordinates came from,
            # and guessing is precisely what produced the run3 defect: NCBI's
            # GRCm39 intervals read out of the mm10 FASTA, 24.7% identical to the
            # truth, scored by Borzoi, reported as "Real mm10 sequence".
            #
            # A warning was not enough. It is trivially ignorable, and the wrong
            # answer is a plausible-looking string of ACGT rather than an error.
            raise ValueError(
                f"assembly= is required for {species}: more than one build is "
                f"staged ({builds}), and the same interval on each is ~25% "
                "identical (chance), so guessing returns wrong DNA rather than "
                "an error. Pass the build your COORDINATES are on -- "
                f"{resolved} for design-path coordinates (insertion site, Borzoi "
                "tracks), or the annotation build for anything from "
                "mammalian_known_cres / NCBI (see its `assembly` field)."
            )
        return None, resolved, None

    want = requested.strip().lower()
    if want == resolved.strip().lower():
        return None, resolved, None

    artifact = _ASSEMBLY_ARTIFACTS_BY_SPECIES.get(species, {}).get(want)
    if artifact:
        path = _manifest(artifact)
        if path:
            return path, requested, None
        raise FileNotFoundError(
            f"Assembly {requested!r} requested for {species}, but artifact "
            f"{artifact!r} is not staged. Run "
            f"`agenticcre fetch-data --artifact {artifact}`. Reading these "
            f"coordinates from the {resolved} FASTA instead would return the "
            "wrong sequence rather than an error."
        )

    raise ValueError(
        f"Unknown assembly {requested!r} for {species}. Known: "
        f"{sorted(_ASSEMBLY_ARTIFACTS_BY_SPECIES.get(species, {}))}. Extracting "
        f"from the {resolved} default would silently return the wrong sequence."
    )


def extract_genomic_sequences(
    regions: List[Union[str, Dict[str, Any]]],
    species: str = "zebrafish",
    genome: Optional[str] = None,
    fasta_path: Optional[str] = None,
    one_based: bool = True,
    assembly: Optional[str] = None,
) -> Dict[str, Any]:
    """Extract arbitrary genomic intervals from a species FASTA.

    Use this for literature/VISTA/known-CRE coordinates where the agent already
    has a genomic interval and should not emit placeholder ``N`` sequences.

    Args:
        assembly: build the ``regions`` coordinates are on (e.g. "GRCm39",
            "mm10"). Raises if it disagrees with the FASTA being read. Omit only
            when the coordinates came from this same species default.
    """
    paths = _get_genome_paths(species)
    # An explicit fasta_path already names the file, so there is no ambiguity for
    # assembly= to resolve and requiring it would be pure friction.
    if fasta_path is not None and not assembly:
        fasta_override, assembly_in_use, assembly_warning = None, paths["assembly"], None
    else:
        fasta_override, assembly_in_use, assembly_warning = _resolve_requested_assembly(
            assembly, paths["assembly"], species
        )
    if fasta_path is None:
        fasta_path = fasta_override or paths["fasta"]
    if genome is None:
        genome = assembly_in_use

    if not fasta_path:
        return {
            "error": (
                f"{species} reference genome not configured; set "
                f"AGENTICCRE_{species.upper()}_FASTA/_GTF or configs/paths.yaml "
                f"— see docs/reference/DATA.md"
            ),
            "species": species,
            "genome": genome,
        }

    if not Path(fasta_path).exists():
        return {
            "error": f"Genome FASTA not found: {fasta_path}",
            "suggestion": "Set the species-specific AGENTICCRE_*_FASTA environment variable",
            "species": species,
            "genome": genome,
        }

    sequences = []
    failed = []
    for region in regions:
        try:
            parsed = _parse_region(region, one_based=one_based)
            seq = _extract_sequence_from_fasta(
                fasta_path,
                parsed["chrom"],
                parsed["start0"],
                parsed["end0"],
                parsed["strand"],
            )
            sequences.append({
                "name": parsed["name"],
                "sequence": seq,
                "chrom": parsed["chrom"],
                "start": parsed["start0"] + 1 if one_based else parsed["start0"],
                "end": parsed["end0"] if one_based else parsed["end0"],
                "start0": parsed["start0"],
                "end0": parsed["end0"],
                "strand": parsed["strand"],
                "length": len(seq),
            })
        except Exception as e:
            failed.append({"region": region, "error": str(e)})

    return {
        "sequences": sequences,
        "genome": genome,
        "species": species,
        # Stated, never inferred. A live run read this tool's output alongside
        # GRCm39 NCBI coordinates and described the result as "Real mm10
        # sequence" -- confident, unhedged, and wrong. The build the bases
        # actually came from is not something a caller should have to deduce.
        "assembly": assembly_in_use,
        "fasta_path": fasta_path,
        "coordinate_convention": "1-based inclusive" if one_based else "0-based half-open",
        "n_found": len(sequences),
        "n_failed": len(failed),
        "failed_regions": failed,
        **({"assembly_warning": assembly_warning} if assembly_warning else {}),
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
        "name": "extract_genomic_sequences",
        "description": (
            "Extract DNA for arbitrary genomic intervals such as VISTA, ENCODE, "
            "or literature-derived enhancer coordinates. Coordinates may be "
            "strings like 'chr6:113043843-113054294' or dicts with chrom/start/end. "
            "Default coordinate convention is 1-based inclusive."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "regions": {
                    "type": "array",
                    "items": {"type": ["string", "object"]},
                    "description": "Genomic intervals to extract",
                },
                "species": {
                    "type": "string",
                    "enum": ["zebrafish", "human", "mouse"],
                    "default": "zebrafish",
                },
                "one_based": {
                    "type": "boolean",
                    "default": True,
                    "description": "Interpret starts as 1-based inclusive coordinates (default true).",
                },
            },
            "required": ["regions"],
        },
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
    "extract_genomic_sequences": extract_genomic_sequences,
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
