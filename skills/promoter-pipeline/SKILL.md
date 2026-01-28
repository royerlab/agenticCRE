---
name: promoter-pipeline
description: Full end-to-end promoter design workflow from atlas to validated sequences
version: 1.0.0
category: orchestration
dependencies:
  - scanpy
  - torch
  - grelu
---

# Promoter Design Pipeline

Orchestrate the complete promoter design workflow from atlas discovery through validated, cell-type-specific sequences. This skill coordinates multiple tools to produce biologically-validated designs.

## Complete Workflow

```
┌─────────────────────────────────────────────────────────────────┐
│                    PROMOTER DESIGN PIPELINE                      │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  1. ATLAS DISCOVERY                                              │
│     └─> atlas_search(species, timepoint)                        │
│                                                                  │
│  2. DIFFERENTIAL EXPRESSION                                      │
│     └─> de_analysis(celltype, timepoint) → top N genes          │
│                                                                  │
│  3. CHROMATIN ACCESSIBILITY (Optional)                           │
│     └─> atac_peaks_near_tss(genes) → refine boundaries          │
│                                                                  │
│  4. PROMOTER EXTRACTION                                          │
│     └─> extract_promoters(genes) → starting sequences           │
│                                                                  │
│  5. MULTI-INIT OPTIMIZATION                                      │
│     └─> multi_init_optimize(sequences) → candidates             │
│                                                                  │
│  6. VALIDATION                                                   │
│     ├─> jaspar_scan(sequence) → TF motifs                       │
│     ├─> validate_motifs(motifs) → known markers                 │
│     └─> polygraph_score(sequences) → naturalness                │
│                                                                  │
│  7. FINAL SELECTION                                              │
│     └─> Rank by score, motifs, naturalness                      │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

## When to Use

- **Complete design task**: "Design a myotome-specific promoter"
- **Automated workflow**: When you want all steps executed in sequence
- **Best practices**: Ensures all validation steps are performed

## Example Invocation

```
User: Design a cell-type specific promoter for myotome at 16hpf

Agent should execute the full pipeline:

Step 1: Check atlas availability
  → atlas_search("zebrafish", "16hpf")

Step 2: Get DE genes
  → de_analysis("myotome", "16hpf", top_n=10)
  Result: ["myod1", "myog", "myhz2", ...]

Step 3: (Optional) Check ATAC data
  → atac_check_availability("zebrahub", "16hpf")
  → If available: atac_peaks_near_tss(genes)

Step 4: Extract promoters
  → extract_promoters(genes=["myod1", ...], upstream=500)
  Result: 10 starting sequences

Step 5: Run multi-init optimization
  → multi_init_optimize(
      target_celltype="myotome",
      start_sequences=[...],
      use_similarity_weights=True
    )
  Result: 10 optimized candidates ranked by score

Step 6: Validate top candidates
  For top 3 candidates:
    → jaspar_scan(sequence)
    → validate_motifs(motifs, "myotome")
    → polygraph_score([sequence])

Step 7: Generate final report
  Rank candidates by:
    - Specificity score
    - Number of validated markers
    - Naturalness score
```

## Output Structure

```json
{
  "pipeline_summary": {
    "target_celltype": "myotome",
    "timepoint": "16hpf",
    "n_de_genes": 10,
    "n_candidates_optimized": 10,
    "n_candidates_validated": 3
  },
  "top_candidates": [
    {
      "rank": 1,
      "gene_source": "myod1",
      "sequence": "ATCGATCG...",
      "specificity_score": 0.25,
      "validated_markers": 8,
      "missing_markers": ["myf5"],
      "naturalness": 0.85,
      "composite_score": 0.92
    }
  ],
  "validation_details": {
    "jaspar_summary": {...},
    "marker_validation": {...},
    "naturalness_scores": {...}
  }
}
```

## Configuration Options

| Option | Default | Description |
|--------|---------|-------------|
| n_de_genes | 10 | Number of DE genes to extract |
| max_iterations | 100 | ISM iterations per sequence |
| use_similarity_weights | true | Use cell-type similarity |
| n_candidates_to_validate | 3 | Top candidates for full validation |
| skip_atac | false | Skip ATAC refinement |

## Integration Notes

This skill combines:
- `atlas-search` + `de-analysis` (data discovery)
- `promoter-extract` + `atac-peaks` (sequence extraction)
- `multi-init-optimize` (optimization)
- `jaspar-scan` + `motif-validate` + `polygraph-score` (validation)

## SLURM Execution

For HPC environments, the pipeline can be run via SLURM:

```bash
sbatch scripts/slurm_decima.sh --action pipeline \
    --target myotome \
    --timepoint 16hpf \
    --n_genes 10 \
    --iterations 100
```

## Notes

- Full pipeline may take 30-60 minutes depending on settings
- ATAC step is optional and skipped gracefully if data unavailable
- Final ranking considers multiple quality metrics
- Keep top 3-5 candidates for experimental validation
