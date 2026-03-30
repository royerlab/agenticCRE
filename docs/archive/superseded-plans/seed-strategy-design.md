# Gene Initialization & Seed Strategy Design

**Date**: 2026-03-03
**Status**: In progress
**Related PRs**: #22 (gene-explore-utils), #23 (design-seq-examples)

---

## Problem Statement

When designing a CRE for a target gene, the user needs a **starting sequence** (seed) for optimization. The quality of the seed affects convergence speed and final optimum (from seed exploration work: endogenous seeds start fast but plateau; random seeds overtake by round 50-100).

The question: where should the seed come from?

## Tiered Strategy

A hierarchy based on what data is available for the organism/locus:

| Tier | Data required | Strategy | Sequence source |
|------|--------------|----------|-----------------|
| **0** | Gene name only | Extract N bp upstream of TSS | Promoter-proximal (200bp default) |
| **1** | scRNA-seq atlas | Extract upstream regions for top X marker genes | Multiple endogenous promoters as seeds |
| **2** | scATAC-seq atlas | Look up peaks linked to gene, assemble candidate enhancer, optimize | Chromatin-accessibility-informed |
| **-** | None / de novo | Random sequence | No biological bias |

Each tier adds more biological signal to the starting point.

### Tier 0: Default (gene name only)

- Extract N bp upstream of TSS using `extract_promoters()`
- Already implemented in `explore.py` → `GeneTarget(upstream=200)`
- Suitable when no atlas data is available or for quick prototyping

### Tier 1: scRNA-seq marker promoters

- Use `gene_lookup.get_marker_genes(celltype)` to get top marker genes
- Extract 200bp upstream of each marker's TSS
- Use each as an independent seed for optimization
- **Rationale**: genes co-expressed in the same cell type share regulatory grammar (common TF binding sites). For notochord: tbxta, noto, foxa2, shha all have T-box and Fox motifs in their regulatory regions.
- **Already actionable** with existing tools

Example for tbxta/notochord:
```python
markers = get_marker_genes("notochord")  # ['ta', 'tbxta', 'tbx6', 'ntla', 'noto', 'foxa2', 'shha', 'col2a1a']
# Extract 200bp upstream of top 5, use each as a seed
```

**Considerations**:
- Promoter-proximal regions aren't always where specificity lives (e.g., tbxta E1/E2 are within -2.1kb, further than our 200bp window)
- But even a mediocre seed provides biologically relevant starting motifs that optimization can build on
- Top 3-5 markers is a reasonable default (diminishing returns beyond that)

### Tier 2: scATAC-seq peak lookup

- Look up ATAC peaks linked to the target gene
- Select the most relevant peak(s) based on cell-type specificity
- Extract 200bp from the peak region, use as seed
- Optionally: combine motifs from multiple peaks into one synthetic element (more ambitious, future work)

**Data source**: Zebrahub-Multiome scATAC-seq dataset (zebrafish)

**Open questions** (to be resolved during scATAC branch work):
- Peak-gene linkage method (distance-based? correlation-based? Cicero/ArchR?)
- Peak UMAP for cell-type-specific peak selection
- If a gene has multiple peaks (e.g., 3 peaks of 300-500bp), do we:
  - (a) Pick the single most relevant peak, extract 200bp → simpler, conservative
  - (b) Combine motifs from multiple peaks into one synthetic 200bp → ambitious, future
- Integration with existing `GeneTarget` / `DesignConfig` interface

**Owner**: Yang-Joon (separate branch)

### Random seeds

- No biological bias, pure optimization from scratch
- Slower start but sometimes reaches higher optimum
- Always include as a control/comparison
- Number of replicates: TBD (revisit after other items complete)

## Implementation Plan

### Phase 1: Immediate (tbxta example)

- [x] Tier 0: `explore_target()` with endogenous 200bp seed (PR #22)
- [ ] Tier 1: add `seed_strategy="marker_promoters"` to `GeneTarget` or new `DesignConfig`
- [ ] Extract top 3-5 notochord marker promoters as seeds
- [ ] Run optimization from each seed + random control
- [ ] Compare convergence and final specificity

### Phase 2: Parameterize seed strategy

- [ ] Add `seed_strategy` field to `GeneTarget` or create `DesignConfig` dataclass
- [ ] Options: `"endogenous"` (default), `"marker_promoters"`, `"atac_peaks"`, `"random"`
- [ ] `"marker_promoters"` uses `gene_lookup.get_marker_genes()` + `extract_promoters()`
- [ ] `"atac_peaks"` raises `NotImplementedError` until Tier 2 is built

### Phase 3: scATAC-seq peak lookup (separate branch)

- [ ] Build peak-gene linkage from Zebrahub-Multiome
- [ ] Create lookup dict: gene → list of peaks with coordinates and cell-type scores
- [ ] Integrate with seed strategy as `"atac_peaks"` option
- [ ] Experiment with peak UMAP for cell-type-specific peak selection

## Sequence Length Constraint

- Default: 200bp (matches Decima input size)
- Users can specify custom length via `GeneTarget(upstream=N)`
- For longer elements (e.g., 500bp for reporter constructs): Decima scores on 200bp windows within the element — would need a sliding-window or tiling approach (future work)
- For now, keep fixed at 200bp for the optimization loop

## Other Design Parameters (noted for later)

- **Off-target penalty**: `lambda_offtarget=1.0` (default, confirmed)
- **Number of random seeds**: TBD — revisit after Tier 1 implementation
- **Temporal pattern**: start with single-timepoint (16hpf), then try `"sustained"` across timepoints
