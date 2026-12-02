# Polygraph OOD discrimination-validation (Task 8)

The real-reference work (Tasks 1-7; its plan document is not part of the public release)
gave `polygraph_score` and `quick_ood_score` real biological references (a natural zebrafish CRE
catalog and DanioDecima training windows) instead of a synthetic fallback. That work *assumed* the
underlying k-mer `ood_percentile` signal discriminates real, in-distribution sequences from
adversarial/degenerate ones. This experiment tests that assumption empirically instead of leaving
it assumed.

Run: `python analysis/polygraph-validation/run_validation.py` (seed=42 throughout, k=6, CPU only;
the three degenerate negatives cost ~6.5 min wall on a 32-core node, and the ten species classes
add ten more scored sets of 500 per tool). Script: [`run_validation.py`](run_validation.py).
Post-processing: [`summarize_species_contrast.py`](summarize_species_contrast.py). Figure:
[`ood_discrimination_validation.png`](ood_discrimination_validation.png) /
[`.pdf`](ood_discrimination_validation.pdf).

## Method

For each tool / reference pair, build a held-out positive set (sequences the tool's cached
reference embedding never saw), build three degenerate negative sets matched N-for-N to the
positives, score both with the tool, and compute `sklearn.metrics.roc_auc_score(labels,
ood_percentile)` with label 1 = negative/OOD.

Since issue #587 the run also scores **species negatives**: real human and mouse cCREs, which are
genuine regulatory DNA and are not zebrafish. They are reported in their own columns. **The pooled
AUROC stays defined over the three degenerate negatives only**, so adding them cannot move a
number already in the manuscript.

### Positives (held-out, never seen by the tool's reference)

| Tool | Reference | Positive construction | N |
|---|---|---|---|
| `polygraph_score` | `zebrafish_cre_catalog` | The 500 CRE-catalog rows with `heldout==True` in `data/references/zebrafish_cre_catalog_reference_metadata.csv` (excluded from the reference TSV at build time — `scripts/build_cre_catalog_reference.py`). Re-extracted as 200bp windows from GRCz11 by `(chrom, start, end)` via `pyfaidx`. | 500 |
| `quick_ood_score` | `decima_fullwindow` | The engine caches `load_reference_sequences("decima_fullwindow", max_sequences=5000)`, i.e. `df.sample(n=5000, random_state=42)` on the full ~19,931-row TSV (`data/references/decima_fullwindow_train_20k_reference.tsv`). We reproduce that exact sample, take its complement (14,931 rows the cached reference never included), then draw 500 of them with `df.sample(n=500, random_state=42)`. | 500 |

### Negatives (seed=42, N = #positives per tool, generated independently per tool from that
tool's own positives)

| Negative type | Construction |
|---|---|
| `gc_matched_random` | iid ACGT bases per position; per-sequence GC fraction matched to its paired positive. |
| `dinuc_shuffle` | Exact dinucleotide-content-preserving shuffle (Altschul & Erikson 1985 "last-edge" trick — fix each character's last outgoing transition, randomly permute the rest, re-walk the sequence). Verified on 200 random trials to reproduce identical mono- and di-nucleotide counts and identical first/last characters. Same higher-order structure destroyed, same low-order composition preserved. |
| `homopolymer_lowcomplex` | Short (1-3bp) tandem-repeat/homopolymer unit tiled to 200bp — maximally degenerate, a sanity floor. |

Motif-scramble negative was optional per the task brief and was skipped (three negative types
already span the difficulty range needed to answer the discrimination question).

### Species negatives (real cCREs from another species) — issue #587

All three degenerate negatives are synthetic. None of them asks the question a reader will ask:
does a zebrafish naturalness score tell zebrafish regulatory sequence from *real regulatory
sequence of another species*? If a human cCRE scores as natural against the zebrafish reference,
the score measures "is this DNA-like", not "is this a zebrafish CRE".

Source: ENCODE cCRE Registry V4 (Moore et al. 2026, doi 10.1038/s41586-025-09909-9), 3600 distal
enhancer-like + 900 promoter-like windows per species, GRCh38/hg38 and GRCm38/mm10, SHA-256 pinned
for every input and output in `data/references/mammalian_cre_catalog_provenance.json`. Rebuild with
`scripts/build_mammalian_cre_references.py`. The loader hard-fails if any window is not exactly
200 bp, because a length mismatch would confound the k-mer distance on its own.

**Genome bulk composition is the confound, and one-dimensional matching backfires.** Zebrafish
catalog positives sit at GC 0.4292, human cCREs at 0.4850, mouse at 0.5136. A 6-mer distance moves
with GC, so the raw column cannot separate species from composition. Matching is required — but in
cCREs GC and CpG are negatively coupled, because the CpG-island promoters *are* the high-GC
windows. Matching one axis therefore drives the other further away:

| control | construction | \|dGC\| | \|dCpG o/e\| | what it bounds |
|---|---|---|---|---|
| raw | 500 drawn at seed 42 | 0.0558 | 0.2250 | nothing |
| `_gcmatched` | 1-D greedy match on GC | 0.0000 | 0.3102 | GC only — **CpG gets worse** |
| `_cpgmatched` | 1-D greedy match on CpG o/e | 0.0943 | 0.0035 | CpG only — **GC gets worse** |
| `_gccpgmatched` | 2-D greedy match, standardised | 0.0034 | 0.0503 | GC *and* CpG — **the control** |
| `_dinucmatched` | 16-D greedy match on all dinucleotide frequencies | 0.0015 | 0.2141 | *other* composition, CpG left free |

Residuals are against the zebrafish catalog positives (GC 0.4292, CpG o/e 0.5223), human class.
Each matcher draws without replacement from the full 4500-window catalog, not from the 500 already
sampled. The last row is **not** a stronger version of the fourth: it spends its budget across all
16 axes, so it bounds other composition while leaving CpG largely free.

`_gcmatched` and `_cpgmatched` are a near-orthogonal **contrast**, not two points on a
dose-response curve. The first holds GC and releases CpG; the second does the reverse. Comparing
their AUROCs identifies which axis carries any separation.

Support overlap was measured before matching, against the positives' 5-95 percentile bands
(GC [0.3248, 0.5350], CpG [0.1035, 1.1090]): human 67.7% GC / 75.8% CpG / **47.6% joint**
(2142/4500), mouse 67.3% / 78.5% / **49.5% joint** (2228/4500). The pools overlap the positives
heavily on both axes. A difference in means is not a difference in support, and reasoning from the
means alone gives the wrong answer here.

### Query of interest (reported, NOT labelled as positive or negative)

**`analysis/pareto_master_mhb/all_seqs.fasta`** — 146 sequences, all 200bp, `scheme` breakdown:
77 `ISM-pareto-sweep`, 46 `AutoDesign`, 16 `ISM-locus`, 7 `ISM` (all @ `MHB_default`). This is a
genuine ISM/AutoDesign design-pipeline output set (the Pareto-Master MHB bundle referenced in
project memory), not a synthetic stand-in. Scored (not labelled) with both tools.

### Fidelity check (why the numbers can be trusted)

`quick_ood_score` recomputes its 500-sample reference self-distance null distribution (the
distribution `ood_percentile` is a percentile *of*) on **every call**, at a fixed cost of
~100-130s **independent of batch size** — this is not covered by the module-level reference
k-mer cache. Calling the real wrapper once per group (positives, 3 negative types, ISM query =
5+ calls per tool) would cost 10+ minutes of pure redundant fixed overhead per tool alone, well
outside a practical single run. Instead the script:

1. Calls the real `polygraph_score` / `quick_ood_score` wrapper **once per tool** on a 3-sequence
   probe, paying the fixed cost exactly once — a genuine correctness check against production, not
   a shortcut around it.
2. Reuses the **same production reference k-mer cache**
   (`agenticcre.polygraph.scoring._get_cached_reference_kmers`) plus an independently recomputed
   copy of the self-distance null distribution (identical formula, identical `RandomState(42)`
   sample) to score the full positive+negative+query workload with the **identical per-sequence
   formula**, parallelised across CPU cores (`multiprocessing.Pool`, fork).
3. Asserts the parallel fast path reproduces the wrapper's probe output. Result: **max abs
   diff = 0.0000** for both tools (bit-exact match, not just close).

This is a performance restructuring of already-verified math, not a different algorithm — see the
"Performance note" in the script docstring. **Side finding / follow-up ticket:** the per-call
recomputation of the self-distance null distribution in `scoring.py` (lines ~94-104) is a real
latent inefficiency — it does not need to be recomputed per call since it only depends on
`(reference_set, k, n_neighbors, seed)`, not on the designed sequences being scored. Worth caching
alongside the k-mer reference embedding in a follow-up.

## Results

**AUROC** (`roc_auc_score(labels, ood_percentile)`, label 1 = negative/OOD; label 0 = held-out
positive/in-distribution). Bar for "discriminates": AUROC > ~0.8.

| Tool (reference) | vs `gc_matched_random` | vs `dinuc_shuffle` | vs `homopolymer_lowcomplex` | **pooled (all 3, n=1500)** |
|---|---|---|---|---|
| `polygraph_score` (`zebrafish_cre_catalog`) | 0.6800 | 0.6143 | 0.9989 | **0.7644** |
| `quick_ood_score` (`decima_fullwindow`) | 0.6414 | 0.6098 | 0.9997 | **0.7503** |

Positive-set summary: catalog held-out positives (n=500) `ood_percentile` mean=55.7,
median=60.4. Decima held-out positives (n=500) mean=50.4, median=51.5. (A well-calibrated
reference should place held-out in-distribution sequences centered near the reference's own
median, which is what we see — median ~50-60 out of 0-100.)

### Species negatives — the control ladder (n=500 per class)

| control | `polygraph_score` human | mouse | `quick_ood_score` human | mouse |
|---|---|---|---|---|
| raw | 0.6453 | 0.6868 | 0.7546 | 0.8017 |
| `_gcmatched` (GC held, CpG free) | 0.5869 | 0.5847 | 0.5925 | 0.6596 |
| `_cpgmatched` (CpG held, GC free) | 0.6957 | 0.6976 | 0.7863 | 0.8060 |
| **`_gccpgmatched` (both held)** | **0.5951** | **0.5799** | **0.6150** | **0.6615** |
| `_dinucmatched` (16-D) | 0.5681 | 0.5623 | 0.5833 | 0.6370 |

**GC carries the separation, on both tools and both species.** Holding GC drops the AUROC by
0.058 to 0.162. Holding CpG *raises* it by 0.004 to 0.050. Removing the GC difference removes the
separation; removing the CpG difference does not.

Read the raw row with care. Raw mouse on `quick_ood_score` is 0.8017, above the ~0.8 bar. Matching
GC takes 0.14 of that away. Reporting the raw column alone would have supported a species-signal
claim that the control does not support.

**The Decima ladder is less well controlled than the catalog ladder, and the two should not be
presented as equals.** Decima positives sit at GC 0.3679, below most of the mammalian range, so
joint support overlap is 65.1% (human) and 59.2% (mouse) and the (GC, CpG) match residual is
0.391 and 0.622 standardised units, against 0.215 and 0.234 for the catalog. Its controlled
columns still carry unmatched GC; the catalog's do not.

### Where the score places real regulatory DNA

| | `polygraph_score` | `quick_ood_score` |
|---|---|---|
| held-out zebrafish cCREs (n=500) | 55.7 | 50.4 |
| real human cCREs (n=500) | 70.6 | 75.7 |
| real mouse cCREs (n=500) | 74.8 | 80.2 |
| ISM/AutoDesign designs (n=146) | 78.1 | 83.5 |

Mean `ood_percentile`. The score ranks the designs as less natural than real human regulatory DNA,
by 7.5 percentile points on `polygraph_score`.

**ISM/AutoDesign query distribution** (Pareto-Master MHB bundle, n=146, not labelled):

| Tool | mean | median | 5th-95th pct |
|---|---|---|---|
| `polygraph_score` (`zebrafish_cre_catalog`) | 78.1 | 79.7 | [49.4, 94.4] |
| `quick_ood_score` (`decima_fullwindow`) | 83.5 | 85.0 | [69.4, 91.7] |

Fidelity check for both tools: `max_abs_diff = 0.0000` (exact match vs. the real production
wrapper on the 3-sequence probe).

Figure: 2 (tool) x 2 (ROC curves | score distributions) panels,
`ood_discrimination_validation.png`/`.pdf`. Species classes are drawn dotted and degenerate classes
solid, so real-biology and synthetic negatives separate by line style.

Per-window scores for every class are written to
[`ood_scores_with_species.tsv`](ood_scores_with_species.tsv) (columns: `tool`, `group`,
`group_kind` ∈ {`positive`, `degenerate_negative`, `species_negative`, `unlabelled_query`},
`index`, `ood_percentile`). Run `summarize_species_contrast.py` against it to reproduce the ladder
and the GC/CpG contrast. The split exists so that a further question costs a read, not a re-score.

## Interpretation — this is an ADVISORY metric, and the finding is mixed, reported honestly

**The k-mer OOD signal discriminates near-perfectly against maximally degenerate sequences**
(homopolymer/low-complexity runs: AUROC 0.999-1.000 for both tools) — it reliably catches gross
structural pathology (repeats, collapsed diversity).

**It discriminates weakly against sequences that already match basic nucleotide-composition
statistics** (GC-matched random: AUROC 0.64-0.68; dinucleotide-shuffled: AUROC 0.61-0.61) — barely
better than chance-to-modest for both tools. Pooled AUROC (0.75, 0.76) falls **below** the ~0.8
"discriminates" bar specified in the task brief.

**It does not discriminate zebrafish cCREs from real human or mouse cCREs** once genome
composition is matched (AUROC 0.580-0.662 across both tools and both species, against 0.5 for
chance). The raw columns reach 0.645-0.802, and the controls show that difference is genome GC.
This is the strongest available test, because an ENCODE cCRE is unambiguously real regulatory DNA
and a shuffle is not — and the score fails it.

This makes mechanistic sense given the metric is a k=6 k-mer frequency vector: k-mer composition
overlaps heavily with dinucleotide/mononucleotide composition, so a negative that is explicitly
constructed to preserve those low-order statistics (dinuc-shuffle exactly; GC-matched
approximately) removes most of the signal the k-mer embedding can see. The metric is
fundamentally a **composition-based** OOD detector, not a motif/grammar-based one — it does not
"know" about TF-binding-site syntax, only k-mer frequency.

**Recommended use (do not treat as a hard gate):**
- **Trust it** as a gross-degeneracy sanity check — catches homopolymer runs, tandem repeats, and
  similarly collapsed-diversity failure modes essentially perfectly (AUROC ~1.0).
- **Do not trust it alone** to certify that a synthetic sequence is "natural" against a
  composition-plausible adversary (dinucleotide-shuffled or GC-matched constructs would slip past
  a naive percentile cutoff at a similar rate to natural sequences).
- **No single global cutoff is well-supported** by this data — a threshold picked to catch
  GC-matched/dinuc-shuffled negatives at reasonable sensitivity would also flag a large fraction of
  genuine held-out natural sequences (the distributions substantially overlap; see the figure's
  score-distribution panels). If a cutoff is needed, the only well-separated one is *catching the
  bottom of the barrel* (near-100th-percentile homopolymer runs) — not a general natural/synthetic
  discriminator.
- The **ISM/AutoDesign query** (Pareto-Master MHB bundle) skews toward higher `ood_percentile`
  than held-out natural positives (mean 78-84 vs. 50-56), consistent with prior project findings
  that optimization-pipeline sequences deviate from natural composition (e.g. the documented
  endogenous-vs-ISM activity gap, T≈0.2 vs T≈7.0). This is expected and not itself evidence of a
  problem with those sequences — the OOD percentile flags *composition* deviation, not *functional*
  quality. It's one more advisory signal to weigh alongside expression prediction and motif
  analysis, not a standalone accept/reject gate.
- **The species negatives put a scale on that.** The same score places real human cCREs at 70.6 and
  real mouse cCREs at 74.8, against 78.1 for the designs. The designs sit 7.5 percentile points
  above real human regulatory DNA on a yardstick that calls that DNA unnatural too. So a high
  percentile on a design is a statement about distance from the reference set's bulk 6-mer
  composition, and it is not evidence that the design is unnatural. Any text that reports the
  design percentile should report the mammalian cCRE percentiles beside it.

**Bottom line:** the OOD signal is real but partial. It is a solid **gross-artifact filter**, not
a general-purpose naturalness certifier. Treat `ood_percentile` / `naturalness` as one advisory
input among several (motif grammar, expression prediction, edit distance) — this validation does
not support using it as a sole pass/fail gate at any single cutoff.

The species negatives sharpen the same conclusion with a biological control rather than a
synthetic one. After matching GC and CpG, the score separates zebrafish cCREs from human and mouse
cCREs at AUROC 0.580-0.662. It measures distance from the reference set's bulk 6-mer composition.
A reviewer can argue about whether a pooled 0.7644 against synthetic negatives is good; a reviewer
cannot argue that an ENCODE cCRE is fake.

---

# Polygraph naturalness — supplementary figure

Reproduction code for the Nature Methods SI figure explaining the k-mer
out-of-distribution (OOD) naturalness score used to QC designed CREs
(`polygraph_score` / `quick_ood_score`; see the `agenticcre.polygraph` engine and
the `zebrafish_cre_catalog` reference).

## What's here (committed)

| File | Role |
|------|------|
| `fig_embed.json` | **Canonical input data** for the figure — real validation numbers, cached so the panels regenerate in seconds without the GPU/engine. |
| `export_polygraph_panels.py` | Renders the **data panels** — c (UMAP), d (OOD histogram), e (calibration) — from `fig_embed.json`. |
| `export_polygraph_schematics.py` | Renders the **schematic panels** — a (reference construction), b (k-mer embedding). |

## What's NOT committed (local-only, gitignored)

`figures/` — the rendered panels (`panel_{a..e}_*.{pdf,svg,png}`). These are
**regenerated on demand** and deliberately kept out of git (see the
`analysis/polygraph-validation/figures/` rule in the repo `.gitignore`). Download
them from the HPC filesystem and edit in Illustrator / Affinity Designer.

## Regenerate

```bash
module load anaconda && conda activate gReLu   # only numpy + matplotlib are needed
python analysis/polygraph-validation/export_polygraph_panels.py
python analysis/polygraph-validation/export_polygraph_schematics.py
# -> writes analysis/polygraph-validation/figures/panel_{a..e}_*.{pdf,svg,png}
```

Each panel is emitted three ways: **`.svg`** (cleanest per-object import; text kept
as text via `svg.fonttype=none`), **`.pdf`** (vector, TrueType-embedded
`pdf.fonttype=42`), and **`.png`** (300 dpi raster). Palette matches the manuscript's
semantic colors (promoter = slate, distal = tan, design = sage, control = red).

## Data provenance (`fig_embed.json`)

The numbers were produced by the polygraph validation run over the
`zebrafish_cre_catalog` reference (n ≈ 4,500 endogenous 200 bp CREs, GRCz11 scATAC)
and the MHB ISM / AutoDesign designs, then PCA(50) → UMAP (`n_neighbors=30`,
`min_dist=0.25`). It holds: 1,500 subsampled reference UMAP points
(`umap.ref`, class 0 = distal / 1 = promoter), 5 design points + naturalness
(`umap.designs`), the within-reference 10-NN distance null (`hist.null`, median
0.0957 / 95th 0.0987), per-design distances/scores (`hist.designs`), the
off-manifold homopolymer distance (0.168), and the calibration summary
(CRE 0.43 / design 0.22 / dinuc-shuffle 0.36 / homopolymer 0.00).

An interactive version of this figure also lives in the Claude Designs project
*AgenticCRE-figures* (`figS_polygraph.jsx`), section `figS`.
