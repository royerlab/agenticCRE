# TF-Dense Region Finder — Trimming Endogenous Peaks Down to ISM Seeds

**Status:** design + initial implementation
**Branch:** `feat/tf-dense-regions`
**Module:** `scripts/motif_scan/region_finder.py`

## Motivation

Endogenous regulatory regions (e.g. ATAC peaks, ChIP peaks) are typically
500 bp – 2 kb wide. Decima ISM operates on a fixed 200 bp window. Today
we pick the window naively — usually centered on the peak summit (max
accessibility) — but that wastes information when:

- a peak contains a single dense **TF cluster** flanked by motif-poor
  "deserts" — the summit may not coincide with the cluster
- a peak contains **multiple discrete clusters** — the summit picks one
  and ignores the rest
- the summit reflects nucleosome positioning, not TF density

A motif-density preprocessing step lets us start ISM from the most
*regulatory-information-dense* 200 bp slice, which empirically gives ISM
a better starting basin and reduces the optimization budget to find the
same enhancer.

Standard term in the field: **"core enhancer"** or **"CRM (cis-regulatory
module) trimming."** Yin et al. *Cell Systems* 2025 and Sasse et al. 2024
do this as preprocessing before model-guided optimization.

## Goal

Given an arbitrary-length DNA sequence (a peak), return the top-*K*
non-overlapping 200 bp windows ranked by TF-binding density.
Use those windows as ISM seed candidates.

## Pipeline placement

```
ATAC peak (1 kb)                       # extract_peaks_for_celltype()
    |
    v
TF density scan (sliding 200 bp window) # find_tf_dense_regions()  <-- this module
    |
    v
Top-K core regions (200 bp each)        # ISM seed candidates
    |
    v
ISM optimization                        # decima_optimize() with each seed
```

## Approaches considered

### 1. Sliding window of motif `-log10(p)` sum  — chosen for v1

For each window position, sum `-log10(FIMO p-value)` across all hits whose
midpoint falls inside the window. Take the top-*K* windows after non-maximum
suppression (NMS) to enforce min separation.

| Pro | Con |
|---|---|
| 50 lines on top of existing `motif_scanner.py` | Sensitive to FIMO threshold choice |
| No new dependencies | Doesn't account for nonlinear cooperation |
| Score is interpretable (sum of evidence) | Same-family hits inflate score |

### 2. Density-thresholded merging (Cluster-Buster style)

Compute per-base motif coverage; smooth with a Gaussian kernel (~50 bp);
take all positions above a threshold; merge adjacent runs into
variable-length clusters; for each cluster, take the central 200 bp.
Useful when a peak has clearly separated TF clusters.

| Pro | Con |
|---|---|
| Variable-length output reflects true cluster shape | Two new knobs (kernel width, threshold) |
| Naturally handles multi-cluster peaks | Doesn't return fixed 200 bp seeds — extra trim step needed |

### 3. Attribution-guided (Decima)

Run Decima on the full peak with sliding inference, compute per-base
attribution (gradient × input or DeepLIFT), pick the window with highest
cumulative attribution. Captures TFs *Decima cares about*, not just
JASPAR matches.

| Pro | Con |
|---|---|
| Model-faithful — tracks what the predictor uses | Requires GPU |
| Captures grammar Decima learned that JASPAR may miss | Attribution noise on shuffled / OOD inputs |
| Can disagree with JASPAR by ~20% — useful tie-breaker | Slower (multiple forward + backward passes per peak) |

### Decision

**v1: ship approach #1.** It's a small addition, has zero new deps, runs
on CPU, and gives a baseline to compare against.

**v2 (follow-up): add `--use-attribution` flag** that swaps in approach #3.
This makes #1 the always-available default and #3 the model-aware upgrade.

Approach #2 is interesting but overlaps with #1 (a thresholded density
plot is implicit in the sliding-window score). We can add a `--mode cluster`
flag later if needed.

## Score modes (v1)

All three are cheap to compute from the same FIMO scan, so we expose them
as a `--score` flag:

| Mode | Definition | When to prefer |
|---|---|---|
| `n_hits` | raw count of motif hits whose midpoint falls in the window | sanity-check / fastest |
| `neg_log_p_sum` *(default)* | `Σ -log10(p_i)` over hits in window | weighs strong hits more than weak |
| `n_unique_families` | number of distinct TF families represented | favors composite enhancers |

The empirical finding from the field (Yin et al., Sasse et al.) is that
**TF-family diversity** picks better seeds than raw count, especially on
long peaks. We default to `neg_log_p_sum` because it's the closest
single-number proxy to "regulatory evidence" without overweighting any
one criterion. Users running comparative experiments should try
`n_unique_families` as a second pass.

## Non-maximum suppression

With window=200, step=20, each base is covered by 10 windows. Greedy
top-*K* without NMS will return clustered windows centered on the same
peak. We enforce **`min_separation = window_size // 2`** (default 100 bp)
between selected windows. Algorithm:

```
1. Compute scores for all candidate windows.
2. Sort by score (desc).
3. Greedy pick: take the top-scoring window, remove all windows whose
   midpoint is within min_separation of any already-picked window.
4. Stop at top_k or when no candidates remain.
```

## API

```python
from motif_scan.region_finder import find_tf_dense_regions

regions = find_tf_dense_regions(
    sequence=peak_seq,                   # any length
    motif_db="jaspar_consensus",         # or "jaspar2026_vertebrates"
    window_size=200,                     # output region length
    step=20,                             # sliding step
    top_k=3,                             # top regions to return
    score="neg_log_p_sum",               # see Score modes
    pthresh=0.001,                       # FIMO threshold
    nms_min_separation=None,             # default: window_size // 2
)
# returns: list[dict] with keys:
#   start, end, score, n_hits, n_unique_families,
#   top_motifs (list of (motif, count)), sequence
```

## CLI

```bash
# Single sequence
python scripts/motif_scan/region_finder.py \
    --sequence ATCG...XYZ \
    --output-dir results/regions/

# FASTA of peaks
python scripts/motif_scan/region_finder.py \
    --fasta data/atac_peaks.fa \
    --output-dir results/regions/ \
    --motif-db jaspar2026_vertebrates \
    --top-k 3 --score neg_log_p_sum
```

Outputs:

| File | Description |
|---|---|
| `regions.csv` | One row per (peak, ranked region): peak_id, rank, start, end, score, n_hits, n_unique_families, sequence |
| `regions.fa` | FASTA of the top regions, ready for ISM |

## Tests

Smoke tests run inline as `python region_finder.py --self-test`:

1. **All-A sequence (1 kb)** — should return regions but with score = 0
   or near-0; smoke for "no motifs" case.
2. **One known SOX site embedded in 1 kb random** — top region should
   span the SOX site; verifies localization.
3. **Two SOX sites 500 bp apart in 1 kb random** — with `top_k=2` and
   default NMS, both should be returned; verifies multi-cluster pickup.

## Known caveat: low-complexity regions

Smoke-tested on real 2 kb zebrafish promoters (`ttn.1`, `ttn.2`,
`si:dkey-9l20.3`). The function works mechanically but reveals an
expected pitfall: **`(TA)n` and `(CA)n` repeats produce hundreds of
spurious motif hits at p < 0.001**, and any window covering such a
repeat scores wildly higher than a real TF cluster. On `ttn.2`, the
top region scored 1041 with 291 hits, dominated by a `(tatatatatat…)`
stretch.

Three options for handling this:

1. **Pre-filter the input** — soft-mask low-complexity regions with
   `dustmasker` (NCBI BLAST+) before scanning. Cleanest but adds a
   dependency.
2. **Post-filter regions by sequence entropy** — drop windows with
   Shannon entropy below a threshold (e.g. 1.7 bits/base). Cheap and
   self-contained.
3. **Score on `n_unique_families`** — a (TA)n repeat hits many MA-IDs
   but typically maps to only 1–2 TF families. Scoring on family
   diversity is naturally robust to repeats.

For v1 we recommend **option 3 (score=`n_unique_families`)** when
operating on un-masked peaks. Option 2 (entropy filter) is a small
follow-up. Option 1 is the gold standard but pulls in a tool that the
gReLu env doesn't currently have.

## Future work

- **Attribution-guided picking** (`--use-attribution`): reuse the Decima
  model to compute per-base attribution; pick by cumulative attribution
  instead of motif `-log p` sum. Separate PR.
- **BED + genome FASTA input**: extract peak sequences from a BED file
  on the fly. Currently the user pre-extracts to FASTA.
- **Per-peak density plot** (`plot_tf_density`): visualize the score
  trace across the peak with chosen regions overlaid. Useful for
  debugging and figure panels.
- **ISM-tied evaluation**: run ISM from "summit-centered 200 bp" vs
  "TF-density-picked 200 bp" on a held-out peak set and measure the
  difference in final specificity / step count to convergence. This is
  the validation we need to claim the preprocessing is worth doing.
