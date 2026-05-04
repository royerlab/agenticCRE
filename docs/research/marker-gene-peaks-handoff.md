# Handoff — Marker-gene → peaks query utility

*Source repo:* `zebrahub-multiome-analysis` (branch `peak-parts-list`)
*Use case in AgenticCRE:* DE genes → peaks → proximal/distal split → TF motif scan → ISM seeds

## What this gives you

A reusable utility that takes a list of marker / DE genes and returns a
DataFrame of all chromatin peaks associated with those genes, along with
their celltype-specificity z-scores (V3 leave-one-out z-score across
31 celltypes). One row per peak.

The intended workflow for AgenticCRE:

```
DE gene list  ──►  peaks_for_genes()  ──►  filter peak_type
                                            ├─► proximal (promoter, near-TSS)
                                            └─► distal   (intronic, intergenic)
                                                    │
                                                    ▼
                                            FIMO / motif scan
                                                    │
                                                    ▼
                                            ISM seeds, decima screen, etc.
```

## Where the utility lives

```
/hpc/projects/data.science/yangjoon.kim/zebrahub_multiome/
  zebrahub-multiome-analysis/
    scripts/utils/
      marker_gene_peaks.py        # query function + CLI
      build_peak_metadata_cache.py # one-time cache builder
    notebooks/EDA_peak_parts_list/outputs/V3/
      peak_metadata_cache.parquet  # 77 MB cache (gitignored, prebuilt)
```

The parquet is **not** in git (it's output), but it's already prebuilt
and sits on the shared filesystem — any user can read it.

## Use from a Python notebook / script

```python
import sys
sys.path.insert(0,
    "/hpc/projects/data.science/yangjoon.kim/zebrahub_multiome/"
    "zebrahub-multiome-analysis/scripts/utils")

from marker_gene_peaks import peaks_for_genes

# Example: hemangioblast DE genes
de_genes = ["gata1a", "tal1", "lmo2", "etv2", "fli1a"]
peaks = peaks_for_genes(
    de_genes,
    min_z=2.0,            # filter generic peaks
    include_linked=True,
    include_nearest=True,
    wide=False,           # set True to also get all 31 z_<celltype> columns
)
print(peaks.shape)        # e.g., (60, 22)
print(peaks.head())
```

## Use from the CLI / Agent

```bash
PYTHON=/hpc/user_apps/data.science/conda_envs/single-cell-base/bin/python
UTIL=/hpc/projects/data.science/yangjoon.kim/zebrahub_multiome/\
zebrahub-multiome-analysis/scripts/utils/marker_gene_peaks.py

# Inline gene list
$PYTHON $UTIL --genes gata1a,tal1,lmo2,etv2,fli1a -o de_peaks.csv

# From a file (one gene per line)
$PYTHON $UTIL --genes-file my_de_genes.txt --min-z 2.0 -o de_peaks.csv

# Include all 31 celltype z-score columns
$PYTHON $UTIL --genes-file my_de_genes.txt --wide -o de_peaks_wide.csv
```

## Output schema

One row per peak. Default (compact) columns:

| Column | Meaning |
|---|---|
| `peak_id` | Master h5ad index (`{chrom}-{start}-{end}`) |
| `chrom`, `start`, `end`, `length` | danRer11 coordinates |
| `peak_type` | `promoter`, `exonic`, `intronic`, `intergenic` |
| `distance_to_tss` | bp to nearest TSS (capped at 50 kb upstream) |
| `linked_gene` | Cicero co-accessibility link gene (sparse — ~15K peaks) |
| `nearest_gene` | Closest TSS gene (~500K peaks) |
| `query_gene` | Which input gene matched this peak |
| `via_linked`, `via_nearest` | Bool flags for match source |
| `top1_celltype` / `top1_z` | Most-specific celltype + V3 z-score |
| `top2_celltype` / `top2_z` | 2nd-ranked |
| `top3_celltype` / `top3_z` | 3rd-ranked |
| `max_z` | Equal to `top1_z` (alias) |
| `tau`, `gini`, `max_accessibility` | Global specificity metrics |

With `--wide`: adds 31 columns `z_NMPs, z_PSM, …, z_tail_bud` — the full
V3 z-score matrix row for each peak.

## Splitting proximal vs distal

The `peak_type` column lets you classify directly:

```python
proximal = peaks[peaks["peak_type"] == "promoter"]
distal   = peaks[peaks["peak_type"].isin(["intronic", "intergenic"])]
```

Or use `distance_to_tss` for a custom cutoff:

```python
proximal = peaks[peaks["distance_to_tss"] <= 2000]
distal   = peaks[peaks["distance_to_tss"] > 2000]
```

Note: `distance_to_tss` is bounded at 50 kb in the upstream pipeline —
peaks farther than that are not annotated. For long-range enhancers,
rely on `linked_gene` (Cicero co-accessibility) which can extend beyond
this window.

## Caveats

1. **Gene name case sensitivity.** Names are matched exactly. Most
   zebrafish symbols are lowercase (`foxd3`, `sox10`, `tbxta`). Check
   ZFIN if unsure.
2. **`linked_gene` is sparse.** Only ~15 K of 640 K peaks have a
   Cicero-linked gene; ~500 K have a `nearest_gene`. By default we
   accept either (use `--no-nearest` or `--no-linked` to restrict).
3. **`max_z` is the V3 leave-one-out z-score.** This is the celltype-
   level specificity score (not raw accessibility). Higher = more
   celltype-restricted. A `max_z` of 0 means the peak's accessibility
   in its top celltype is at the mean of other celltypes; values > 5
   are biologically meaningful.
4. **Multiple peaks per gene.** Each gene typically has 5–50 associated
   peaks. The utility returns all of them, sorted by `max_z`. Take the
   top N if you want a focused list.
5. **Coordinates are danRer11.** Use the same FASTA when extracting
   sequences:
   `/hpc/reference/sequencing_alignment/fasta_references/danRer11.primary.fa`

## Suggested follow-on workflow for AgenticCRE

```python
import pandas as pd
from marker_gene_peaks import peaks_for_genes
import pysam

# 1. Get peaks for DE gene list
peaks = peaks_for_genes(de_genes, min_z=2.0)

# 2. Split proximal / distal
proximal = peaks[peaks["peak_type"] == "promoter"]
distal   = peaks[peaks["peak_type"].isin(["intronic", "intergenic"])]

# 3. Extract sequences
fa = pysam.FastaFile(
    "/hpc/reference/sequencing_alignment/fasta_references/danRer11.primary.fa")

def fetch_seq(row):
    return fa.fetch(f"chr{row.chrom}", int(row.start), int(row.end))

proximal["sequence"] = proximal.apply(fetch_seq, axis=1)
distal["sequence"]   = distal.apply(fetch_seq, axis=1)

# 4. Hand off to motif scanner / ISM pipeline
# ...
```

## Rebuilding the cache

If the upstream V3 z-score matrix changes (e.g., reprocessing of the
peak parts list), rebuild the cache:

```bash
sbatch /hpc/projects/data.science/yangjoon.kim/zebrahub_multiome/\
zebrahub-multiome-analysis/scripts/utils/build_peak_metadata_cache.py
# (or run interactively — takes ~12 s)
```

## Contact

Branch and PR for the utility: `peak-parts-list` in
`zebrahub-multiome-analysis`. See the file docstrings for full API
documentation.
