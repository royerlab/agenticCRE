# CZ CELLxGENE Census Reference

Internal reference for the [`cellxgene_census`](https://chanzuckerberg.github.io/cellxgene-census/)-backed tools in agenticCRE.

- Upstream Python API: https://chanzuckerberg.github.io/cellxgene-census/python-api.html
- Tutorials: https://chanzuckerberg.github.io/cellxgene-census/examples.html
- Schema: https://chanzuckerberg.github.io/cellxgene-census/cellxgene_census_schema.html

This doc covers all three Census tools:

- **`census_browse`** — celltype/tissue discovery (4 modes; ~1-7s)
- **`census_validate_expression`** — population mean/var of a gene list in a target celltype (expression streaming capped at 100,000 cells by default; metadata discovery still scales with matching cells)
- **`census_de_genes`** — Wilcoxon top-N markers via scanpy (~10s for max_cells=5,000; ~30-90s for max_cells=50,000)

---

## What Census is

A SOMA/TileDB store aggregating ~125M+ public single-cell RNA-seq cells across ~1,845 datasets in a single canonical schema. No auth, free, streams from S3. Indexed on `tissue`, `tissue_general`, `cell_type`, `disease`, `assay`, plus per-cell metadata in `obs`.

We use it to disambiguate user requests like "design for liver" (171 celltypes) or "design for hepatocyte" (mostly liver, but also adrenal gland, yolk sac).

---

## Install + setup

```bash
pip install cellxgene-census  # already in pyproject.toml dependencies
```

Default LTS pin: `2025-11-08`. Override via `AGENTICCRE_CENSUS_VERSION` env var:

```bash
export AGENTICCRE_CENSUS_VERSION=2024-07-01  # earlier LTS for reproducibility
```

Always pin a dated LTS string. **Never use `"stable"` or `"latest"`** in code — those are pointers and break reproducibility.

---

## Tool: `census_browse`

Single tool, four modes selected by which arguments are passed.

```python
census_browse(
    organism="human" | "mouse",        # required (default "human")
    tissue=None | str,                  # e.g., "lung", "liver"
    cell_type=None | str,               # e.g., "hepatocyte"
    contains=None | str,                # case-insensitive substring on celltype label
    top_n=30,                           # cap on returned rows
    use_tissue_general=True,            # True → coarse "tissue_general"; False → fine "tissue"
    census_version=None,                # override env var
)
```

Always filters on `is_primary_data == True` to dedupe cells that appear across datasets. Backed by a single `cellxgene_census.get_obs(...)` call.

### Mode A — `tissue` only

Returns ranked celltypes available in that tissue.

```python
>>> census_browse(organism="human", tissue="liver", top_n=5)
{
  "mode": "celltypes_in_tissue",
  "n_cells_in_tissue": 1625338,
  "n_distinct_celltypes": 898,
  "top_celltypes": [
    {"cell_type": "malignant cell",  "n_cells": 196802},
    {"cell_type": "T cell",          "n_cells": 160708},
    {"cell_type": "hepatocyte",      "n_cells": 112485},
    {"cell_type": "macrophage",      "n_cells": 109647},
    {"cell_type": "periportal region hepatocyte", "n_cells": 90251},
  ],
  "guidance": "Multiple celltypes match this tissue. If the user did not "
              "specify a celltype, ask them which one to target before "
              "invoking grelu_optimize.",
}
```

**Agent action when guidance suggests asking:** call `AskUserQuestion` with the top celltypes as options.

### Mode B — `cell_type` only

Returns the tissues that celltype appears in, with the dominant tissue's fraction.

```python
>>> census_browse(organism="human", cell_type="hepatocyte", top_n=5)
{
  "mode": "tissues_for_celltype",
  "n_cells": 122143,
  "n_distinct_tissues": 7,
  "dominant_tissue": "liver",
  "dominant_fraction": 0.921,
  "top_tissues": [
    {"tissue": "liver",         "n_cells": 112485},
    {"tissue": "adrenal gland", "n_cells":   8330},
    ...
  ],
  "guidance": "Celltype is dominantly in 'liver' (92.1% of cells) — safe "
              "to proceed with that tissue.",
}
```

**Agent action:** if `dominant_fraction > 0.7`, proceed with the dominant tissue. Otherwise call `AskUserQuestion` for the tissue.

### Mode C — both `tissue` and `cell_type`

Returns the joint cell count and a biological-plausibility flag.

```python
>>> census_browse(organism="human", tissue="liver", cell_type="hepatocyte")
{"mode": "joint", "n_cells": 112485, "biologically_plausible": true,
 "guidance": "Found 112,485 cells matching the 'hepatocyte' × 'liver' combination — proceed."}

>>> census_browse(organism="human", tissue="lung", cell_type="hepatocyte")
{"mode": "joint", "n_cells": 2, "biologically_plausible": false,
 "guidance": "Only 2 cells match this celltype × tissue. This is "
             "biologically rare or possibly mislabeled. Confirm with the "
             "user before designing."}
```

`biologically_plausible` threshold: `n_cells >= 100`.

### Mode D — neither (atlas-wide)

Returns the top-N celltypes across the whole organism, optionally filtered by `contains`.

```python
>>> census_browse(organism="mouse", contains="myo", top_n=3)
{
  "mode": "atlas_wide",
  "n_cells_total": 18384205,
  "n_distinct_celltypes": 3,
  "top_celltypes": [
    {"cell_type": "myoblast",         "n_cells": 560653},
    {"cell_type": "myofibroblast cell","n_cells": 134640},
    {"cell_type": "myotube",          "n_cells": 129801},
  ],
}
```

---

## Schema gotchas

### Two organism naming conventions

The same organism appears in two forms across the API:

| Where | Form | Example |
|---|---|---|
| `summary_cell_counts.organism` column, `obs.organism` | snake_case | `homo_sapiens` |
| `cellxgene_census.get_anndata(census, organism=...)` kwarg | binomial with space | `"Homo sapiens"` |

Our wrapper handles both. Internally `_normalize_organism("human")` returns `("homo_sapiens", "Homo sapiens")` for both purposes. User-facing args always use `"human"` / `"mouse"`.

### `tissue` vs `tissue_general`

Census has two columns:
- `tissue` (fine): e.g., `"caudate lobe of liver"`, `"left lobe of liver"`, `"intrahepatic bile duct"`
- `tissue_general` (coarse): just `"liver"`

Default to `tissue_general` for almost all queries. Only flip `use_tissue_general=False` if the user is asking about a specific anatomical sub-region.

### `is_primary_data == True` always required

The same cells appear across multiple datasets. Census flags one dataset per cell as `is_primary_data == True`; any query that doesn't apply this filter will double-count. We bake it into every `census_browse` query.

### `feature_id` is Ensembl

When the gene tools land in the follow-up PR, note that Census `var.feature_id` is the Ensembl ID (e.g., `ENSG00000118137`). Symbol lookups need a separate mapping step.

---

## Performance

| Mode | Typical query | Wall time |
|---|---|---|
| Mode A (tissue=liver, 1.6M cells) | get_obs with tissue filter | ~7s |
| Mode B (hepatocyte, 122k cells) | get_obs with celltype filter | ~2s |
| Mode C (joint, small) | get_obs with both filters | ~2-3s |
| Mode D (atlas-wide) | get_obs with no filter | ~2s (lazy) |

These are first-call times on HPC compute. Small metadata tables (`summary_cell_counts`, `datasets`) are cached in the singleton after first access; subsequent same-mode calls are sub-second.

---

## Failure modes

| Failure | What you see | Remediation |
|---|---|---|
| HPC outbound network blocked | `ConnectionError` / S3 timeout | Confirm `https://s3.amazonaws.com` reachable from compute node; SLURM jobs need outbound network |
| `AGENTICCRE_CENSUS_VERSION` set to an invalid string | `ValueError: Census version 'X' not found` | Use `cellxgene_census.get_census_version_directory()` to list valid LTS versions |
| User passes unsupported organism | `{"error": "Invalid input to census_browse", "details": "Unsupported organism: 'zebrafish'..."}` | Use `"human"` or `"mouse"`; for zebrafish stick with `decima_*` tools |
| User passes a celltype not in Census | Mode B returns `n_cells: 0`, no dominant tissue | Use Mode D with `contains=` to discover the right label first |

The SDK wrapper distinguishes input-validation errors (no `suggestion` key) from network failures (includes a `suggestion` key with remediation hint).

---

## Tool: `census_validate_expression`

Population-level mean and variance for a list of Ensembl gene IDs in a target celltype (and optionally a target tissue). Use it AFTER design to sanity-check that the marker genes near a designed sequence are actually expressed in the target celltype.

```python
census_validate_expression(
    gene_ids=["ENSG00000118137", "ENSG00000110245"],   # APOA1, APOC3 (Ensembl, not symbols)
    target_celltype="hepatocyte",
    organism="human" | "mouse",
    tissue="liver",                  # optional; uses tissue_general by default
    use_tissue_general=True,
    census_version=None,             # override env var
)
```

Returns:

```python
{
  "organism": "human",
  "target_celltype": "hepatocyte",
  "tissue": "liver",
  "n_cells": 112485,
  "n_genes_requested": 2,
  "n_genes_found": 2,
  "genes": [
    {"feature_id": "ENSG00000118137", "feature_name": "APOA1", "mean": 72.12, "variance": 183291.46},
    {"feature_id": "ENSG00000110245", "feature_name": "APOC3", "mean": 34.77, "variance":  60331.26},
  ],
  "missing_gene_ids": [],
  "guidance": "Computed expression for 2/2 requested genes across 112,485 hepatocyte cells.",
  "census_version": "2025-11-08",
}
```

**Performance**: sparse-array index and tile reads can dominate even for a small gene list. A 100,000-cell, three-gene T-cell query did not finish within 100 seconds in the bounded probe below. Apply `tissue` to narrow the cell population where biologically appropriate; the under-30-second target remains unverified.

**Genes-not-found path**: any Ensembl IDs not in Census's `var` table are returned in `missing_gene_ids`. Common cause: passing gene symbols instead of IDs (Census uses `feature_id` = Ensembl).

**Biological sanity check** (verified): hepatocyte/T-cell APOA1 mean ratio ≈ 3,600× — the tool reports tissue-specific expression cleanly.

---

## Tool: `census_de_genes`

Wilcoxon top-N differentially-expressed (marker) genes for a target celltype vs off-targets, via `cellxgene_census.get_anndata` + `scanpy.tl.rank_genes_groups`. Output drives endogenous-seed selection: top markers' promoters are good candidate ISM seeds for cell-type-specific enhancer design.

```python
census_de_genes(
    target_celltype="hepatocyte",
    organism="human" | "mouse",
    off_target_celltypes=["T cell", "macrophage"],   # None = vs all other celltypes
    tissue="liver",
    n_genes=50,
    max_cells=50000,                 # subsample cap; 5,000 = fast iteration
    use_tissue_general=True,
    seed=0,                          # subsampling reproducibility
    census_version=None,
)
```

Returns:

```python
{
  "organism": "human",
  "target_celltype": "hepatocyte",
  "off_target_celltypes": ["T cell", "macrophage"],
  "tissue": "liver",
  "method": "wilcoxon",
  "n_cells_used": 5000, "n_cells_target": 1466, "n_cells_off": 3534,
  "subsampled": true, "max_cells": 5000,
  "top_genes": [
    {"feature_id": "ENSG00000084674", "feature_name": "APOB",
     "score": 80.5, "log2fc": 7.95, "pval": 0.0, "adj_pval": 0.0, "rank": 1},
    {"feature_id": "ENSG00000171564", "feature_name": "FGB",  "log2fc": 6.90, ...},
    {"feature_id": "ENSG00000091513", "feature_name": "TF",   "log2fc": 7.49, ...},
    ...
  ],
  "guidance": "Computed top-50 hepatocyte markers via Wilcoxon over 5,000 cells (1,466 target / 3,534 off-target). Subsampled — re-run with larger max_cells for more power.",
  "census_version": "2025-11-08",
}
```

**Performance**: ~10s for `max_cells=5000`, ~50s for `max_cells=50000`. Cell counts > `max_cells` are always subsampled (seeded). The bottleneck is `get_anndata` (densification + S3 download), not the scanpy call.

**Reference strategy**:

- If `off_target_celltypes` is **provided**, the query pulls only target + off-target cells, and DE compares target vs other listed celltypes.
- If **omitted**, `get_anndata` returns every primary celltype matching the tissue filter, and the tool injects a synthetic group `(target | "other")` so Wilcoxon is target vs everything else. This is more biologically rigorous but pulls more cells (slower, harder to subsample meaningfully).

**Biological sanity check** (verified, hepatocyte vs T cell + macrophage in liver): top 15 markers are APOB, FGB, FGG, TF, FGA, PLG, A1CF, ALB, PAH, C3, ALDOB, CPS1, ASGR1, GC, MGST1 — every one a textbook liver-secreted protein.

---

## Drill-down URLs

- API root: https://chanzuckerberg.github.io/cellxgene-census/python-api.html
- Examples: https://chanzuckerberg.github.io/cellxgene-census/examples.html
- Quick start: https://chanzuckerberg.github.io/cellxgene-census/cellxgene_census_docsite_quick_start.html
- Schema: https://chanzuckerberg.github.io/cellxgene-census/cellxgene_census_schema.html
- LTS release calendar: https://chanzuckerberg.github.io/cellxgene-census/cellxgene_census_docsite_data_release_info.html

Expression validation streams at most `max_cells=100000` cells (integer ≥2),
selected uniformly without replacement using `seed=0`. Only observation IDs
are fetched for all matching cells; the expression matrix is never loaded in
full. IDs are sorted before and after sampling for reproducibility across
metadata row ordering. `n_cells` counts analyzed cells; `n_cells_matching`
counts all matches. Results include the seed, cap, subsampling flag and SHA-256
of sorted little-endian int64 sampled IDs. Pin `census_version` for repeatability.
All three Census tools treat celltype, tissue and gene inputs as literal strings, including
quotes and backslashes. An empty metadata match returns without opening an
expression axis query. Variance uses the upstream sample convention (`ddof=1`),
recorded as `variance_ddof`; if only one cell matches, its mean is still returned
but variance is `null` with explanatory guidance. This avoids emitting nonfinite
JSON numbers for an undefined statistic. See the [upstream aggregation API](https://chanzuckerberg.github.io/cellxgene-census/notebooks/experimental/mean_variance.html)
for the variance divisor.

This estimates pooled-cell expression, not donor-balanced expression; rare
transcripts need not meet a 5% relative-error bound. The requested <30s live
T-cell benchmark and full-population comparison remain separate acceptance checks.

A bounded live check on 2026-10-01 used Census `2025-11-08`, primary human
`T cell` observations, CD3D/CD3E/TRAC, and seed 0. Metadata found 1,267,019
cells in 4.90s. The sampled call did not finish within 30s; at process elapsed
82s its RSS reached 4,925,076 KiB, so the run was terminated before the
full-population comparison. This shows the row cap alone does not establish
latency or process-memory bounds: SOMA/backend overhead exceeded a simple
three-gene array estimate. No mean/variance accuracy claim follows from this
aborted run. See `docs/validation/census-expression-cap-2026-10-01.json`.

Inspection of the installed Census source found 1GiB initial buffers for both
`py.init_buffer_bytes` and `soma.init_buffer_bytes`; the native SOMA context
reported 128 compute/I/O workers, a 10GiB total reader budget, and 5/10GiB fixed/
variable read budgets. The mean/variance helper prefetches one Arrow batch,
while its accumulator size scales with gene count. Expression validation now
passes explicit 8MiB initial buffers, a 512MiB total reader budget, 64MiB fixed/
variable budgets, and two compute/I/O workers. These are backend configuration
budgets, **not** a hard process RSS guarantee: metadata, Python, native indexes,
and concurrent buffers are additional. Results record the exact configuration.
The aborted benchmark above used the previous unbounded backend defaults.

A single reduced-budget retry used an external 512MiB process-RSS watchdog
(polling every 100ms) and 480s wall limit. After imports, baseline peak RSS was
521,880 KiB (509.6MiB). The watchdog stopped the process at 526,424 KiB after
4.08s, before metadata preflight completed. Consequently this retry provides
no sampled latency or expression accuracy result. In this environment, import
baseline alone nearly consumes the authorized process budget; further live
validation needs separately provisioned resources. See
`docs/validation/census-expression-bounded-retry-2026-10-01.json`.

A final probe allowed 1GiB process RSS to accommodate the measured import
baseline. Metadata preflight succeeded in 7.97s; the expression query failed
with a native SOMA error: fragment R-tree metadata alone required 206,546,888
bytes, exceeding the then-configured 128MiB reader budget. Peak observed RSS
was 997,220 KiB and total elapsed time 29.52s; no statistics were returned.
The default reader budget was therefore increased to 512MiB, above that
measured minimum with headroom for reading, while retaining the smaller buffers and two workers. Latency, accuracy and total process-memory
acceptance remain open pending the correctness probe described below. Full evidence is in
`docs/validation/census-expression-1gib-probe-2026-10-01.json`.

The correctness-only probe with the final 512MiB reader budget used a 2GiB
process watchdog and 120s wall cap. Metadata preflight completed in 6.76s.
At 30.21s total elapsed, observed RSS reached 2,190,580 KiB and the watchdog
terminated the process; sampled statistics had not returned. Therefore this
probe does not establish sampled latency or accuracy, and no full-population
comparison ran. The configured backend budgets do not bound total native
query/index/buffer overhead. Further optimization/profiling is still required;
issue #99 remains open. Evidence:
`docs/validation/census-expression-correctness-probe-2026-10-01.json`.

A follow-up bounded reader-budget investigation found an additional native failure
mode. TileDB's default sparse-reader allocation gives array data 10% of the
512 MiB total budget (about 51 MiB). The pinned Census fragment index required
206,547,478 bytes, and tile offsets then required another 139,419,664 bytes.
Using 50% for array data still failed after about 22 seconds with roughly
2.2 GiB RSS. Allocating 80% to array data and 10% to coordinates, with a
256 MiB tile upper limit, got past those allocation errors without raising the
total reader budget. The 100,000-cell, three-gene query still had not returned
statistics when a 100-second wall watchdog stopped it; peak RSS was
2,357,772 KiB. These settings address the observed allocation error, not the
latency target or accuracy criterion. No full-population comparison ran. See
`docs/validation/census-expression-reader-budget-probes-2026-10-01.json`.
