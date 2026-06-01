---
role: ai-ml-scientist-agent
loaded_when: "OPTIONAL/Phase-2 alt-oracle; NOT appended to any agent prompt yet"
status: not-yet-integrated
spec_anchors:
  - docs/design/crested-oracle-integration.md (D-1..D-5)
---

# crested — SKILL (DeepZebraFish accessibility oracle)

> **Inert by default.** `status: not-yet-integrated` → `load_skill("crested")`
> returns `""`. The MCP tools are also gated behind `AGENTICCRE_ENABLE_CRESTED=1`.
> Do not graduate until the Phase-2 Decima benchmark validates the oracle.

CREsted predicts cell-type-specific **chromatin accessibility** (scATAC peak
regression) from sequence — **not gene expression**. This is one causal step
upstream of expression; treat it as a *complementary* oracle to Decima, not a
drop-in replacement. See the prior negative result that ATAC specificity does not
predict Decima expression specificity (`docs/design/peak-seed-analysis.md`).

## Model
- **DeepZebraFish** (`crested.get_model("DeepZebraFish")`): developing zebrafish
  embryo scATAC, 20 stages, **639 cell-type x timepoint output classes**, ~2114 bp
  peak-regression input window. Confirm genome assembly (GRCz11/danRer11) before
  comparing coordinates with Decima.

## Tools (gated; `mcp__crested__*`)
- `crested_list_celltypes(contains=...)` — resolve from the 639 classes first.
- `crested_predict(sequence, celltypes=[...])` — accessibility vector (N, C).
- `crested_design(target_celltype, n_sequences, n_mutations)` — in-silico evolution.

## Caveats
- Native window is ~2114 bp; synthetic design slots are short (~200 bp). Scoring a
  short element requires embedding it in a flanked 2114 bp window (Phase-2 helper).
- Accessibility != expression; do not rank for expression-driven objectives without
  the Phase-2 CREsted-vs-Decima benchmark.

## Citation
CREsted: modeling genomic and synthetic cell type-specific enhancers across tissues
and species. bioRxiv 2025.04.02.646812. https://github.com/aertslab/crested
