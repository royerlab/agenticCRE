# CZ CELLxGENE Census Reference

Internal reference for the [`cellxgene_census`](https://chanzuckerberg.github.io/cellxgene-census/)-backed tools in agenticCRE.

- Upstream Python API: https://chanzuckerberg.github.io/cellxgene-census/python-api.html
- Tutorials: https://chanzuckerberg.github.io/cellxgene-census/examples.html
- Schema: https://chanzuckerberg.github.io/cellxgene-census/cellxgene_census_schema.html

This PR ships **one tool**: `census_browse`. Tools 2 (`census_validate_expression`) and 3 (`census_de_genes`) are scoped for the follow-up; see `docs/design/census-integration-plan.md`.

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

## Drill-down URLs

- API root: https://chanzuckerberg.github.io/cellxgene-census/python-api.html
- Examples: https://chanzuckerberg.github.io/cellxgene-census/examples.html
- Quick start: https://chanzuckerberg.github.io/cellxgene-census/cellxgene_census_docsite_quick_start.html
- Schema: https://chanzuckerberg.github.io/cellxgene-census/cellxgene_census_schema.html
- LTS release calendar: https://chanzuckerberg.github.io/cellxgene-census/cellxgene_census_docsite_data_release_info.html
