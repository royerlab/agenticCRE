"""Auditable Census DE → gene-boundary promoter seeds.

Uses local versioned GTF gene features, not an arbitrary last transcript TSS.
Assembly identities are caller declarations: FASTA cannot prove its own build.
"""
from __future__ import annotations

import gzip
import re
from pathlib import Path

from agenticcre.sdk.tools.promoter_tools import _extract_sequence_from_fasta


def promoter_seeds(de_result, *, fasta_path, gtf_path, assembly,
                   annotation_assembly, annotation_release, upstream=100,
                   downstream=100):
    """Return fixed-length, strand-oriented sequences and explicit rejection reasons.

    Coordinates are zero-based half-open, TSS is a zero-based base position.
    Minus-strand intervals include the TSS as the first downstream base.
    Windows crossing a contig boundary are rejected, never shifted or padded.
    Version suffixes on Ensembl IDs are normalized; conflicting loci are rejected.
    """
    aliases = {'hg38': 'GRCh38', 'mm10': 'GRCm38', 'mm39': 'GRCm39'}
    def canonical(value):
        return aliases.get(value, value)

    if not assembly or canonical(assembly) != canonical(annotation_assembly):
        raise ValueError('FASTA and annotation assembly must match explicitly')
    if not annotation_release or not de_result.get('census_version'):
        raise ValueError('annotation_release and census_version are required')
    allowed = {'human': {'GRCh38'}, 'mouse': {'GRCm38', 'GRCm39'}}
    if canonical(assembly) not in allowed.get(de_result.get('organism'), set()):
        raise ValueError('Census organism and assembly mismatch')
    if any(isinstance(x, bool) or not isinstance(x, int) or x < 0 for x in (upstream, downstream)) or upstream + downstream < 1:
        raise ValueError('window lengths must be nonnegative integers with positive total')
    def normalize(value):
        return re.sub(r'\.\d+$', '', value)

    records = de_result.get('top_genes', [])
    wanted = {normalize(row['feature_id']) for row in records}
    loci = {}
    opener = gzip.open if str(gtf_path).endswith('.gz') else open
    with opener(gtf_path, 'rt') as handle:
        for line in handle:
            if line.startswith('#'):
                continue
            fields = line.rstrip('\n').split('\t')
            if len(fields) != 9 or fields[2] != 'gene':
                continue
            attrs = dict(re.findall(r'(\w+) "([^"]+)"', fields[8]))
            gene_id = normalize(attrs.get('gene_id', ''))
            if gene_id not in wanted:
                continue
            start, end = int(fields[3]) - 1, int(fields[4])
            if start < 0 or end <= start or fields[6] not in ('+', '-'):
                raise ValueError(f'Invalid GTF gene coordinates: {gene_id}')
            locus = (fields[0], start if fields[6] == '+' else end - 1, fields[6])
            loci.setdefault(gene_id, set()).add(locus)
    seeds, rejected, seen = [], [], set()
    for rank, row in enumerate(records, 1):
        gene_id = normalize(row['feature_id'])
        reason = None
        if gene_id in seen:
            reason = 'duplicate_de_id'
        seen.add(gene_id)
        candidates = loci.get(gene_id, set())
        if reason is None and len(candidates) != 1:
            reason = 'missing_coordinates' if not candidates else 'ambiguous_gene_loci'
        if reason:
            rejected.append({'feature_id': row['feature_id'], 'reason': reason})
            continue
        chrom, tss, strand = next(iter(candidates))
        start, end = ((tss - upstream, tss + downstream) if strand == '+' else
                      (tss - downstream + 1, tss + upstream + 1))
        if start < 0:
            reason = 'contig_boundary'
        else:
            try:
                sequence = _extract_sequence_from_fasta(str(fasta_path), chrom, start, end, strand)
                if len(sequence) != upstream + downstream:
                    reason = 'contig_boundary'
                elif set(sequence) - set('ACGT'):
                    reason = 'non_acgt_sequence'
            except (ValueError, KeyError) as exc:
                reason = f'missing_contig: {exc}'
        if reason:
            rejected.append({'feature_id': row['feature_id'], 'reason': reason})
            continue
        seeds.append({**row, 'feature_id': gene_id, 'de_rank': rank,
                      'sequence': sequence, 'chrom': chrom, 'start': start,
                      'end': end, 'strand': strand, 'tss': tss,
                      'length': len(sequence)})
    return {'sequences': seeds, 'rejected': rejected, 'assembly': assembly,
            'annotation_assembly': annotation_assembly, 'annotation_release': annotation_release,
            'fasta_path': str(Path(fasta_path).resolve()), 'gtf_path': str(Path(gtf_path).resolve()),
            'coordinate_system': '0-based half-open; tss is 0-based base',
            'tss_policy': 'gene feature boundary; no transcript selection',
            'census': {k: v for k, v in de_result.items() if k != 'top_genes'},
            'upstream': upstream, 'downstream': downstream}
