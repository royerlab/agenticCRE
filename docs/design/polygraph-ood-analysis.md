# Polygraph OOD Analysis for Designed CRE Sequences

> **Corrections before you read this.** This document ships because
> `src/agenticcre/sdk/prompts.py` names it as the `Source:` for the out-of-distribution
> guidance it gives the agent, and because `src/agenticcre/sdk/qc.py`,
> `src/agenticcre/sdk_agents.py` and `src/agenticcre/skills/comp-biologist/SKILL.md` cite it.
> Two bounds apply.
>
> - **The measured discrimination is in a different file and is weaker than "validated".**
>   `analysis/polygraph-validation/README.md` records pooled AUROC 0.7644 for
>   `polygraph_score` and 0.7503 for `quick_ood_score` against its own stated bar of about
>   0.8. Both tools separate gross failure modes and barely separate GC-matched or
>   dinucleotide-shuffled controls.
> - **The synthetic-reference fallback this document discusses is gone.**
>   `simulated_reference` is now always `False` in
>   `src/agenticcre/sdk/tools/polygraph_tools.py`, and
>   `tests/unit/test_polygraph_failclose.py` holds that gate. Any naturalness number produced
>   before that change is invalid, not merely uncertain.
>
> See [`docs/limitations.md` §3](../limitations.md).


## What This Module Does

After ISM optimization produces designed CRE sequences, we need to know:
**are these sequences realistic, or has optimization pushed them into degenerate territory?**

This module wraps [Genentech's Polygraph](https://github.com/Genentech/polygraph) package
(Lal et al., *Genome Biology* 2025) to quantify how similar/dissimilar designed sequences
are from endogenous regulatory sequences — the **out-of-distribution (OOD) degree**.

It complements two existing QC metrics:
- **Specificity** (log-gap): target vs off-target expression
- **Predicted activity**: absolute expression in target cell type
- **OOD distance** (this module): similarity to natural regulatory elements

## Conceptual Overview: Why OOD Scoring Matters

### The Problem

ISM optimization maximizes a model's predicted specificity (log-gap). But the model
(DanioDecima) was trained on genomic windows — natural DNA. If ISM pushes a sequence
into a region of sequence space that has no natural counterpart, the model's prediction
becomes **extrapolation, not interpolation**. The designed sequence might score well
on the model but fail in vivo because the model has never seen anything like it.

This is the same logic as **applicability domain** in cheminformatics: don't trust
a drug-property model's prediction for a molecule that looks nothing like its training
data.

### How Polygraph Works

Polygraph does **not** learn a representation in the deep learning sense — there is
no training step. Instead, it:

1. **Computes a fixed embedding** for each sequence (designed or endogenous) using:
   - **k-mer frequencies** (default, CPU): count all 6-mers to get a 4,096-dim vector.
     Captures compositional properties — GC bias, dinucleotide patterns, short motifs.
   - **Nucleotide Transformer** (GPU, optional): a pre-trained DNA foundation model
     producing richer embeddings that capture longer-range sequence grammar.
   - **HyenaDNA log-likelihood** (GPU, optional): directly scores how "natural" a
     sequence looks to a DNA language model.

2. **Places all sequences in the same embedding space** — both the 5,000 endogenous
   ATAC peak sequences and the N designed sequences get the same transformation.

3. **Compares distributions** using statistical tools: distance-to-nearest-reference,
   KNN density, SVM classifiers, Hotelling T2 test.

### The Chain of Reasoning

```
  ISM optimizes sequence          DanioDecima predicts
  for specificity (log-gap)  -->  high target expression  -->  Good score!
                                                                  |
                                                           But is it trustworthy?
                                                                  |
                                                                  v
                                                          Polygraph measures:
                                                          how far is this sequence
                                                          from natural regulatory
                                                          elements?
                                                                  |
                                                         ┌────────┴────────┐
                                                         v                 v
                                                      CLOSE              FAR
                                                   (in-dist)          (out-of-dist)
                                                       |                  |
                                                  Prediction is      Prediction is
                                                  interpolation      extrapolation
                                                       |                  |
                                                  Likely reliable    May fail in vivo
```

### Embedding Space Intuition

```
   Endogenous regulatory          Designed CRE
   sequences (ATAC peaks)         sequences (ISM-optimized)
           |                              |
           v                              v
      k-mer embedding                k-mer embedding
           |                              |
           v                              v
   ┌──────────────────────────────────────────────┐
   |          Shared embedding space               |
   |                                               |
   |    o o o o o o          * *                   |   * close to o = in-distribution
   |     o o o o o        * *                      |     (model predictions reliable)
   |    o o o o o o                                |
   |     o o o o o                  X              |   X far from o = out-of-distribution
   |    o o o o o o                                |     (model predictions unreliable)
   └──────────────────────────────────────────────┘
```

The k-mer approach is simple but effective — it catches the most common failure modes
of ISM: extreme GC bias, repetitive sequences, and loss of natural sequence complexity.

### What We Are NOT Doing

- **Not** training a generative model of endogenous sequences
- **Not** computing a likelihood in the probabilistic sense (except in optional
  HyenaDNA mode, which we are not using by default)

## Key Concepts

### Reference Sets

We provide two reference sets that capture different aspects of "natural" zebrafish
regulatory DNA:

#### 1. Zebrahub ATAC Peaks (`zebrafish_atac`)

4,998 sequences from zebrahub scATAC-seq peaks:
- Source: `all_peaks_annotated.csv` (640K peaks, 28 cell types, 6 timepoints)
- Sampling: stratified by chromosome (25 chroms), 5000 requested, 4998 valid
- Extraction: central 200bp from each peak (matching ISM design length)
- Genome: GRCz11 (`/hpc/reference/.../zebrafish_genome_GRCz11/fasta/genome.fa`)
- Stats: GC = 0.431 +/- 0.065, deterministic (seed=42)

These are **endogenous regulatory elements defined by chromatin accessibility**.

#### 2. DanioDecima Training TSS Regions (`decima_train`)

18,352 sequences from DanioDecima's training data:
- Source: `celltypes_chrom_split_v1/data.h5` (31,767 genes total, train split only)
- Extraction: 200bp at TSS offset (163,840bp into each gene's 524kb window)

This is the **exact genomic position where ISM places designed elements** during
optimization. These 200bp sequences represent what the model saw at this position
during training — the native promoter/regulatory sequence of each zebrafish gene.

```
Gene window (524,288bp):
|<---- 163,840bp ---->|<- 200bp ->|<---- remaining ---->|
     upstream context   TSS region   downstream + cargo
                         ▲
                         └── extracted for reference set
```

Stats: GC = 0.434 +/- 0.080 (wider spread than ATAC, reflecting promoter diversity
across all genes vs accessible peaks only).

#### Important Caveat

The DanioDecima reference is a **proxy** for the model's training distribution, not
the exact training input. The model actually sees the **full 524kb window** with the
200bp element embedded in genomic context — not the 200bp in isolation. The model's
internal representation integrates long-range context (neighboring genes, chromatin
state signals encoded in sequence) that our 200bp k-mer comparison cannot capture.

However, for k-mer OOD scoring of the designed element, comparing 200bp-to-200bp is
the right granularity: we are asking "does this 200bp sequence have the compositional
properties of a natural regulatory element?" rather than "would the model's full 524kb
context match?"

#### 3. Systematic Full-Window Tiles (`decima_systematic`)

20,000 non-overlapping 200bp tiles reservoir-sampled from 48 million total tiles
across all training windows:
- Source: same H5, but tiles every position (0, 200, 400, ..., 524,000) per gene
- 47,977,094 valid tiles out of 48,142,528 (99.66%)
- 9.62 billion k-mers counted → aggregate distribution saved as `.npz`
- Stats: GC = 0.366 +/- 0.088

This captures the **complete k-mer distribution** the model saw during training:
intergenic, intronic, coding, UTR, and regulatory sequences.

#### 4. Combined Reference (`combined_regulatory_genomic`)

24,998 sequences with group labels:
- "regulatory": 4,998 scATAC peaks (GC=0.431) — biologically defined enhancers/promoters
- "genomic": 20,000 systematic tiles (GC=0.366) — the full training distribution

This enables Polygraph to answer: "is a designed sequence closer to known regulatory
elements, or to generic genomic DNA?"

#### Reference Set Comparison — Statistical Validation (Apr 2026)

We rigorously compared three reference sets using 800 data points (8 MHB seeds ×
100 ISM rounds). For each sequence at each round, we computed k-mer KNN distance
against all three references and evaluated pairwise agreement.

**Methods**: Pearson and Spearman correlation, Lin's concordance correlation
coefficient (CCC), paired Wilcoxon signed-rank test, and Bland-Altman analysis
(mean difference and 95% limits of agreement).

| Comparison | Pearson r | Spearman ρ | CCC | Bland-Altman mean diff | 95% LoA |
|------------|-----------|------------|-----|----------------------|---------|
| ATAC vs Decima TSS | 0.930 | 0.888 | 0.923 | -0.00012 | [-0.00092, 0.00068] |
| ATAC vs Decima systematic | 0.948 | 0.908 | 0.894 | -0.00039 | [-0.00110, 0.00033] |
| Decima TSS vs Decima systematic | 0.951 | 0.903 | 0.922 | -0.00026 | [-0.00096, 0.00043] |

**Interpretation**:

- **All pairwise Pearson r > 0.93**: The three reference sets rank sequences
  in nearly the same order. A sequence that appears OOD against one reference
  will appear OOD against all three.

- **CCC > 0.89 for all pairs**: Not just correlated, but concordant — the
  absolute values agree, not just the ranking.

- **Bland-Altman mean differences < 0.0004**: The systematic bias between
  any two references is < 0.4% of the typical KNN distance (~0.096). For
  practical purposes, the scores are interchangeable.

- **95% limits of agreement within +/- 0.001**: 95% of individual
  score differences fall within 1% of baseline.

- **Wilcoxon p < 0.05 for all pairs**: There IS a statistically significant
  difference (with 800 data points, even tiny effects are significant).
  But the effect size is negligible — the mean difference is 100x smaller
  than the inter-seed variability.

**Key findings from per-round trajectory analysis**:

- **ISM does NOT systematically push sequences out of distribution** — OOD distance
  deltas across 100 rounds are tiny (< 0.005 out of ~0.096 baseline)
- **Endogenous seeds start slightly closer** to the reference than random seeds
  (biologically expected — they are actual genomic sequences)
- **Per-seed Pearson r > 0.85** for all seeds across all reference pairs

**Conclusion**: The scATAC peak reference (N=5,000) is sufficient for OOD scoring.
The DanioDecima training distribution gives concordant results (CCC > 0.89) despite
having different GC content (0.366 vs 0.431). This is because the k-mer KNN distance
captures more than GC alone — it measures the full 4,096-dimensional compositional
fingerprint, and designed regulatory sequences are equidistant from both references
in this high-dimensional space.

### Embedding Space

Polygraph computes 6-mer frequency vectors (4^6 = 4096 dimensions) for each sequence,
then uses Euclidean distance in this space to measure similarity. This captures:
- Dinucleotide/trinucleotide composition
- GC content (implicitly)
- Sequence complexity
- Motif-like patterns (short repeated elements)

Higher-dimensional embeddings (Nucleotide Transformer, Enformer) are supported but
require GPU and are not used in the default CPU-only mode.

### OOD Metrics

| Metric | What it measures | Good value | Bad value |
|--------|-----------------|------------|-----------|
| **k-mer KNN distance** | Mean Euclidean distance to 10 nearest reference sequences | Low (near reference median) | High (>> reference 95th percentile) |
| **OOD percentile** | Where the sequence falls in the reference self-distance distribution | < 80% | > 95% |
| **Edit distance** | Levenshtein distance to nearest reference sequence | < 100 | > 150 (for 200bp seqs) |
| **GC content** | GC fraction | 0.35-0.55 (zebrafish regulatory) | < 0.25 or > 0.65 |
| **SVM AUROC** | Can a classifier distinguish designed from reference? | < 0.7 (indistinguishable) | > 0.9 (clearly different) |
| **1-NN ref fraction** | Fraction of designed seqs whose nearest neighbor is a reference seq | > 0.8 | < 0.5 |
| **Hotelling T2 p-value** | Statistical test for distributional shift | > 0.05 (no shift) | < 0.01 (significant shift) |

**Interpreting SVM AUROC with small N**: With < 10 designed sequences, SVM AUROC is
unreliable (overfitting). Trust distance-based metrics (KNN distance, OOD percentile)
for small batches. SVM becomes meaningful with >= 20 designed sequences.

## Reference Set Size Validation (Saturation Analysis)

We validated that N=5,000 reference sequences is sufficient by running a saturation
analysis: sampling increasing numbers of ATAC peaks (N=100 to 50,000) and tracking
how OOD metrics change.

**Query set**: 8 MHB ISM-designed sequences (pIGLET14a, 3 endogenous + 5 random seeds).

### Results

| N | Query KNN dist | Delta | Ref self median | Time |
|---|---------------|-------|-----------------|------|
| 100 | 0.0990 | — | 0.0993 | 5s |
| 500 | 0.0979 | 0.0004 | 0.0976 | 11s |
| 1,000 | 0.0975 | 0.0004 | 0.0971 | 19s |
| **5,000** | **0.0966** | **0.0005** | **0.0958** | **194s** |
| 10,000 | 0.0963 | 0.0003 | 0.0953 | 375s |
| 50,000 | 0.0955 | 0.0005 | 0.0938 | 1684s |

### Interpretation

**Panel A (Query KNN distance)** — the primary metric. Drops from 0.099 (N=100) to
0.095 (N=50K), with diminishing returns: the delta between N=5K and N=50K is only
~0.001 (1% relative change), while compute cost increases 10x.

**Panel B (OOD percentile)** — rises monotonically with N. This is a metric artifact:
as more reference sequences are added, the internal distribution tightens, so the same
absolute query distance falls at a higher percentile. This does not indicate inadequate
coverage — it reflects the reference distribution becoming better-resolved.

**Panels C & D (Internal distribution)** — reference self-distances decrease
monotonically as N grows, because denser sampling means each reference peak has closer
neighbors. The IQR (Panel C) narrows slowly, confirming the distribution shape is
stable even as the location shifts.

### Conclusion

**N=5,000 is sufficient for practical OOD scoring.** Going to 50K buys 1% improvement
in absolute distance at 10x the compute cost. The reference set's k-mer distribution
shape stabilizes by N~2,000; beyond that, only the nearest-neighbor resolution improves
marginally.

To reproduce: `python _archive/scripts-2026-05/polygraph/saturation_analysis.py --query-dir <ISM_DIR> --output-dir <OUT>`

## Two Analysis Levels

### 1. Quick Per-Sequence Score (CPU, ~5 seconds)

For rapid QC after each ISM optimization run:

```python
from agenticcre.polygraph import quick_ood_score

result = quick_ood_score(
    sequences=["ATCGATCG..." * 25],
    reference_set="zebrafish_atac",
)
# result["per_sequence"][0] = {
#     "kmer_knn_distance": 0.096,
#     "nearest_ref_distance": 0.095,
#     "gc_content": 0.48,
#     "ood_percentile": 67.0,
#     "edit_distance_to_nearest": 45,
# }
```

### 2. Batch Analysis (CPU, ~30 seconds)

For comprehensive assessment after all designs are complete. Produces paper-quality plots:

```python
from agenticcre.polygraph import batch_ood_analysis

report = batch_ood_analysis(
    designed_sequences=["ATCG...", "GCTA...", ...],
    reference_set="zebrafish_atac",
    output_dir="results/polygraph/",
    sequence_labels=["seed_42_MHB", "seed_73_MHB", ...],
)
# Outputs:
#   results/polygraph/umap_designed_vs_reference.png   (paper figure)
#   results/polygraph/pca_designed_vs_reference.png
#   results/polygraph/distance_to_reference_boxplot.png
#   results/polygraph/ood_per_sequence_scores.csv
#   results/polygraph/ood_summary.json
```

### CLI Script

```bash
# From FASTA
python _archive/scripts-2026-05/polygraph/run_ood_analysis.py \
    --fasta designed_sequences.fa \
    --output-dir results/polygraph/ --report

# From ISM trajectory directory
python _archive/scripts-2026-05/polygraph/run_ood_analysis.py \
    --ism-dir results/seed-exploration-mhb/ \
    --output-dir results/polygraph/ --report

# Quick mode (per-sequence scores only)
python _archive/scripts-2026-05/polygraph/run_ood_analysis.py \
    --fasta seqs.fa --output-dir results/ --quick
```

## Architecture

```
src/agenticcre/polygraph/
├── __init__.py          # Public API: quick_ood_score, batch_ood_analysis
├── reference.py         # Reference set loading, combined DataFrame construction
├── scoring.py           # quick_ood_score() — k-mer KNN, edit distance, GC
└── analysis.py          # batch_ood_analysis() — wraps polygraph.embedding.embedding_analysis()

_archive/scripts-2026-05/polygraph/
├── build_reference_set.py               # Extract seqs from ATAC peaks + GRCz11
├── build_decima_reference.py            # Extract 200bp at TSS from DanioDecima training
├── build_decima_systematic_reference.py # Tile full 524kb windows (48M tiles, aggregate k-mer dist)
├── build_decima_fullwindow_reference.py # Random sampling from full windows (superseded by systematic)
├── build_combined_reference.py          # Merge ATAC ("regulatory") + tiles ("genomic")
├── run_ood_analysis.py                  # CLI: FASTA/CSV/ISM-dir input, quick or batch mode
├── ood_trajectory.py                    # Per-round OOD tracking across ISM optimization
├── compare_references.py                # Rigorous pairwise statistical comparison
├── saturation_analysis.py               # Reference set size validation (N=100..50K)
└── plot_saturation.py                   # Publication-quality saturation figure

data/references/
├── zebrafish_atac_reference.{tsv,fa,csv}              # 4998 ATAC peak seqs
├── decima_train_tss_reference.{tsv,fa,csv}            # 18352 TSS-only seqs
├── decima_systematic_train_20k_reference.{tsv,fa,csv} # 20000 systematic tiles
├── decima_systematic_aggregate_kmer.npz               # Aggregate 6-mer dist (48M tiles)
├── decima_fullwindow_train_20k_reference.{tsv,fa,csv} # 20000 random tiles (superseded)
└── combined_regulatory_genomic_reference.{tsv,fa}     # 24998 combined (regulatory + genomic)
```

### MCP Integration

Two new tools in the analysis MCP server (14 total, up from 12):
- `quick_ood_score` — per-sequence fast scoring
- `batch_ood_analysis` — comprehensive batch analysis

Also registered in the SDK tool registry (`polygraph_ood` module, 42 total tools).

## Dependencies

Requires [Genentech/polygraph](https://github.com/Genentech/polygraph) (MIT license):

```bash
# Clone and install (editable, no-deps to avoid conflicts with gReLu)
git clone https://github.com/Genentech/polygraph.git /path/to/polygraph
pip install --no-deps -e /path/to/polygraph

# Install missing deps
pip install editdistance hotelling geosketch upsetplot scikit_posthocs
```

Already present in gReLu env: scanpy, anndata, torch, sklearn, pymemesuite, plotnine.

## Test Results (Apr 2026)

| Input | N | OOD % | KNN dist | Interpretation |
|-------|---|-------|----------|----------------|
| Muscle enhancer (FASTA) | 3 | 44% | 0.090 | In-distribution |
| MHB ISM trajectories (pIGLET14a) | 8 | — | 0.019 | Below ref median (strongly in-dist) |
| Muscle enhancer (single seq, registry) | 1 | 67% | 0.096 | Mildly above median, still in-dist |

Key finding: ISM-designed sequences cluster **within** the ATAC reference cloud on UMAP,
with distance-to-reference comparable to or lower than reference self-distances.

## Paper Figure Plan

- **Panel A**: UMAP of designed sequences (5 tissue types x N seeds) overlaid on reference
- **Panel B**: Boxplot of distance-to-reference across tissue types
- **Panel C**: ISM trajectory showing OOD distance over optimization rounds (does it diverge?)
- **Panel D**: Per-tissue GC content and edit distance distributions

## Polygraph Package Reference

Key functions from Genentech's polygraph used by this module:

```python
# Sequence composition (CPU)
polygraph.sequence.kmer_frequencies(seqs, k=6, normalize=True) -> DataFrame
polygraph.sequence.gc(seqs) -> list
polygraph.sequence.min_edit_distance(seqs, reference_seqs) -> list

# Embedding analysis (CPU) — the main entry point
polygraph.embedding.embedding_analysis(matrix, seqs, reference_group, ...) -> AnnData
# Runs: PCA, UMAP, differential analysis, 1-NN, KNN diversity,
#        distance-to-reference, Hotelling T2, SVM classifier

# Individual steps (we call these directly to handle small groups)
polygraph.embedding.embedding_pca(ad)
polygraph.embedding.embedding_umap(ad, n_neighbors)
polygraph.embedding.reference_1nn(ad, reference_group)
polygraph.embedding.group_diversity(ad, n_neighbors)
polygraph.embedding.dist_to_reference(ad, reference_group)
polygraph.embedding.distribution_shift(ad, reference_group)
polygraph.classifier.groupwise_svm(ad, reference_group, cv=5)
```

Full API: see research agent notes or https://genentech.github.io/polygraph

## Rebuilding the Reference Sets

All scripts are deterministic (seed=42). Output is reproducible.

```bash
# 1. ATAC peaks (requires HPC genome access + pysam)
python _archive/scripts-2026-05/polygraph/build_reference_set.py \
    --n-samples 5000 --output-dir data/references/

# 2. DanioDecima TSS-only
python _archive/scripts-2026-05/polygraph/build_decima_reference.py \
    --output-dir data/references/ --split train

# 3. Systematic full-window tiles (48M tiles, ~28 min)
python _archive/scripts-2026-05/polygraph/build_decima_systematic_reference.py \
    --output-dir data/references/ --n-subsample 20000

# 4. Combined reference
python _archive/scripts-2026-05/polygraph/build_combined_reference.py \
    --output-dir data/references/
```

## Key Learnings and Summary

### What We Built

An OOD analysis module wrapping Genentech's Polygraph that scores designed CRE
sequences on their similarity to endogenous regulatory elements. This is the third
QC axis for designed sequences, complementing specificity (log-gap) and predicted
activity.

### What We Learned

1. **ISM does not push sequences out of distribution.** Across 8 MHB seeds and
   100 ISM rounds, OOD distance changes by < 0.005 (< 5% relative). Single-base
   ISM mutations preserve the compositional properties of natural regulatory DNA.

2. **The choice of reference set does not matter (for k-mer OOD).** Three very
   different reference sets — scATAC peaks (regulatory regions, GC=0.431),
   DanioDecima TSS regions (promoters, GC=0.434), and systematic full-window
   tiles (full genome, GC=0.366) — give statistically concordant OOD scores
   (Pearson r > 0.93, CCC > 0.89, mean bias < 0.04% of baseline).

3. **5,000 reference sequences is sufficient.** Saturation analysis shows the
   query KNN distance changes by only 1% (0.001 absolute) between N=5K and N=50K.
   The k-mer frequency space is well-covered by 5K sequences.

4. **The DanioDecima training distribution is a proxy, not the exact input.**
   The model sees full 524kb windows with the 200bp element in genomic context.
   Our 200bp k-mer comparison captures compositional OOD but cannot capture
   context-dependent OOD (e.g., a normal-looking element placed at an unusual
   genomic locus). This is an inherent limitation of the k-mer approach.

5. **GC content alone does not explain OOD distance.** The full-window reference
   (GC=0.366) and ATAC reference (GC=0.431) differ substantially in GC, yet
   produce nearly identical OOD rankings for designed sequences (Pearson r=0.948).
   The 4,096-dimensional k-mer fingerprint captures richer structure than GC alone.

6. **Endogenous seeds start closer to references than random seeds.** This is
   biologically expected — endogenous seeds are actual genomic sequences. This
   validates that the OOD metric has biological signal, not just noise.

### What We Did Not Do (Future Work)

- **Nucleotide Transformer embeddings**: Richer GPU-based embeddings that could
  catch longer-range sequence grammar violations (e.g., unusual codon patterns,
  splice-like motifs). Deferred — k-mer approach is sufficient for ISM-designed
  sequences which preserve natural compositional properties.

- **OOD penalty in ISM objective**: Polygraph's `evolve` module supports an
  `alpha` parameter that penalizes distance from reference during optimization.
  Could be integrated into ISM to actively prevent OOD drift. Not needed given
  finding #1 (ISM doesn't drift), but could be useful for more aggressive
  optimization methods (e.g., GAN-based sequence generation).

- **Per-tissue reference sets**: Using tissue-specific ATAC peaks as reference
  for tissue-specific designs. The current analysis uses a pan-tissue reference.
  Tissue-specific references would answer a more targeted question: "does this
  designed muscle enhancer look like a natural muscle regulatory element?"
