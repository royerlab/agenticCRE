---
name: promoter-extract
description: Extract promoter sequences from genome for given genes
version: 1.0.0
category: gene-analysis
dependencies:
  - pyfaidx
---

# Promoter Sequence Extraction

Extract DNA sequences from promoter regions (around TSS) for a list of genes. These sequences can be used as starting points for optimization.

## When to Use

- **Initialize optimization**: Get natural promoter sequences for DE genes
- **Compare designed vs natural**: Extract natural promoters for comparison
- **Validate gene locations**: Confirm TSS coordinates and extract flanking regions

## Prerequisites

- Genome FASTA file for the species (e.g., GRCz11.fa for zebrafish)
- Gene annotation GTF file for TSS coordinates
- Files should be at configured paths or set via environment variables

## Parameters

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| genes | array | Yes | - | List of gene names (e.g., ["myod1", "myog"]) |
| species | string | No | "zebrafish" | Species name |
| upstream | integer | No | 500 | Base pairs upstream of TSS |
| downstream | integer | No | 100 | Base pairs downstream of TSS |

## Example Usage

```
User: Extract 500bp upstream promoters for the top DE genes from myotome

Agent should:
1. First run de_analysis to get top genes
2. Call extract_promoters(genes=["myod1", "myog", ...], upstream=500)
3. Return sequences ready for optimization
```

## Expected Output

```json
{
  "promoters": [
    {
      "gene": "myod1",
      "gene_id": "ENSDARG00000035187",
      "sequence": "ATCGATCG...",
      "chrom": "chr1",
      "start": 12345,
      "end": 12945,
      "strand": "+",
      "tss": 12845,
      "length": 600
    }
  ],
  "n_found": 10,
  "n_missing": 0,
  "genome": "GRCz11"
}
```

## Integration with Workflow

This skill bridges DE analysis and optimization:

```
DE analysis → Promoter extraction → Multi-init optimization
     ↓              ↓                       ↓
  gene list    starting seqs        optimized sequences
```

## Related Skills

- `de-analysis`: Get gene list input
- `multi-init-optimize`: Use extracted promoters as starting sequences
- `atac-peaks`: Refine promoter boundaries with accessibility data

## Notes

- Sequences are returned in 5' to 3' orientation regardless of strand
- For minus-strand genes, coordinates are adjusted appropriately
- Default 600bp total (500 up + 100 down) works well for Decima optimization
