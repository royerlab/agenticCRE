# CZ CELLxGENE Census Integration — Design Plan

Branch: `census-integration` at `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-census`

## Why

agenticCRE's celltype discovery is currently model-frozen. For zebrafish we have the 304-task Decima list; for human/mouse (just added in PR #90) we have Borzoi's 7,611 / 2,608 fixed track names. The agent has no programmatic way to:

1. Browse human/mouse scRNA-seq atlases for a target tissue and discover available celltypes.
2. Compute differentially-expressed marker genes for a celltype to inform ISM seeds and objectives.
3. Sanity-check designed sequence outputs against population-level expression baselines.

CZ CELLxGENE Census is a SOMA/TileDB store that aggregates ~125M+ public single-cell RNA-seq cells across ~1,845 datasets, indexed by tissue / cell type / disease / assay, in a single canonical schema. No auth, free, streams from S3.

This PR closes the discovery / DE / validation gap with three tools that fit the same SDK → MCP shape used by `decima_*`, `coda_*`, and `grelu_*`.

## Scope

### In scope (this worktree)

Three new tools, mirroring the Decima/CODA/gReLU shape:

| Tool | Risk | Cost | Returns |
|---|---|---|---|
| `census_search_celltypes(organism, tissue, contains, top_n)` | LOW | <1s | Ranked celltype list with counts and source datasets |
| `census_de_genes(organism, target_celltype, off_target_celltypes, n_genes, max_cells)` | MEDIUM | 30–120s | Wilcoxon top-N marker genes + log2FC + adj p-value |
| `census_validate_expression(organism, gene_ids, target_celltype)` | LOW | <5s | Per-gene mean expression in target celltype |

Plus the standard SDK + MCP scaffolding:

- `src/agenticcre/tools/census_tools.py` — base layer (`CensusTools` class)
- `src/agenticcre/sdk/tools/census_tools.py` — agent-facing wrappers, schemas, dispatcher
- Register in `discovery_server.py` (already exists; carries the other discovery tools like `de_analysis`, `extract_promoters`, `atlas_*`)
- `TOOL_RISK_CLASSIFICATION` entries in `sdk/prompts.py`
- Census tutorial-derived guidance for `ORGANISM_CONTEXT["human"]` / `["mouse"]` (when to use Census vs gReLU's tasks DataFrame)
- Tests with mocked `cellxgene_census.open_soma`
- `docs/reference/census-doc.md` reference (Census API, our wrapper conventions, gotchas)

### Explicitly NOT in scope

- **Endogenous seed extraction** (DE genes → promoter sequences → ISM seeds). Census only exposes Ensembl IDs, not coordinates. Coordinate lookup needs an Ensembl/UCSC/genomepy step that should land alongside the same `build_borzoi_input()` helper noted as deferred in PR #90.
- **Any SLURM routing.** Census tools are network + CPU only (no GPU). All three run on the login node by default.
- **Spatial transcriptomics.** Census flagged as "NEW" and minimally documented — defer.
- **Custom DE methods.** Wilcoxon-via-scanpy only for now; t-test or MAST can be follow-ups.

## Architectural decisions

### 1. Census version pinning

Default to `census_version="2025-11-08"` (current LTS as of 2026-04-28). Configurable via `AGENTICCRE_CENSUS_VERSION` env var. Use **only LTS strings**, never `"stable"` or `"latest"` — those are pointers and break reproducibility.

### 2. Singleton handle

One `CensusTools(census_version=..., max_cache_age_s=3600)` per process. Holds a lazy `cellxgene_census.open_soma(...)` context-managed inside each public method (Census handles are cheap to open; keeping one open across calls is fragile).

Cached in-memory:
- `summary_cell_counts` (small, ~2,620 × 7) — used by every `search_celltypes` call
- `datasets` (~1,845 × 11) — for source-dataset lookups

### 3. Organism normalization

User-facing API takes the same `"human"` / `"mouse"` strings we already use everywhere else. Internal helper `_normalize_organism(s)` maps:
- `"human"` → `("homo_sapiens", "Homo sapiens")` (TileDB column value, API kwarg)
- `"mouse"` → `("mus_musculus", "Mus musculus")`

### 4. DE-gene routing

`census_de_genes` does its own subsampling: pull at most `max_cells=50000` cells via `get_anndata(...)` with `obs_value_filter` restricted to target + off-target celltypes (and `is_primary_data == True` always). Then `scanpy.tl.rank_genes_groups(method="wilcoxon")`. Return top-N genes per group as a list of dicts.

Login-node default; **no SLURM routing.** If a user blows past 50k cells they'll see a slow but bounded query, and we can add SLURM later if it becomes a problem.

### 5. Result format for tool calls

Return compact dicts with the **most useful** numbers, not raw DataFrames:

```python
# census_search_celltypes
{
  "organism": "human",
  "tissue": "lung",
  "matches": [
    {"celltype": "B cell", "total_cells": 1234567, "unique_cells": 654321,
     "n_datasets": 42, "ontology_term_id": "CL:0000236"},
    ...
  ],
  "n_total_human_celltypes": 903,
  "census_version": "2025-11-08",
}

# census_de_genes
{
  "organism": "human",
  "target_celltype": "hepatocyte",
  "off_target_celltypes": ["fibroblast", "T cell"],
  "n_cells_used": 47832,
  "subsampled": True,
  "method": "wilcoxon",
  "top_genes": [
    {"feature_id": "ENSG00000118137", "feature_name": "APOA1",
     "log2fc": 5.42, "adj_pval": 1.2e-15, "rank": 1},
    ...
  ],
  "census_version": "2025-11-08",
}
```

Markdown rendering of these dicts happens in the agent's reply, not in our tool result — keeps tool returns JSON-serializable and machine-readable.

### 6. Network failure handling

Every Census call needs internet. If `open_soma()` raises, return a structured error:
```python
{"error": "Census unavailable", "details": str(e),
 "suggestion": "Verify HPC outbound network access; try again in a minute."}
```
Don't crash the agent loop.

## Implementation order

1. **`census_search_celltypes` first.** Smallest, no DE, validates the whole singleton + open_soma + tasks-table + organism-normalization stack. Should be <100 LoC.
2. **`census_validate_expression` second.** Adds `mean_variance` integration but no scanpy. ~80 LoC.
3. **`census_de_genes` last.** Heaviest — `get_anndata` + scanpy + subsampling. ~150 LoC.

Tests, MCP wiring, and prompt updates land alongside each tool.

## Critical files to touch

| Path | Action |
|---|---|
| `src/agenticcre/tools/census_tools.py` | **Create** — `CensusTools` base class |
| `src/agenticcre/sdk/tools/census_tools.py` | **Create** — SDK wrappers, schemas, dispatcher |
| `src/agenticcre/sdk/tools/__init__.py` | Add lazy re-exports |
| `src/agenticcre/sdk/tools/registry.py` | New `register_census_tools()` + add to `register_all_tools()` |
| `src/agenticcre/mcp/discovery_server.py` | Register 3 new MCP tools |
| `src/agenticcre/sdk/prompts.py` | Add 3 entries to `TOOL_RISK_CLASSIFICATION`; augment `ORGANISM_CONTEXT["human"]`/`["mouse"]` with Census-vs-gReLU guidance |
| `tests/unit/test_census_tools.py` | **Create** — mocked `open_soma` |
| `docs/reference/census-doc.md` | **Create** — Census API reference |
| `pyproject.toml` (or equivalent) | Add `cellxgene-census` + `scanpy` to dependencies |

## Verification

1. Unit tests pass with `cellxgene_census.open_soma` mocked.
2. Manual smoke check (no SLURM needed):
   ```bash
   python -c "
   from agenticcre.sdk.tools.census_tools import census_search_celltypes
   r = census_search_celltypes(organism='human', tissue='lung', top_n=5)
   print(r)
   "
   ```
3. Same for `census_de_genes(organism='human', target_celltype='hepatocyte', n_genes=10, max_cells=5000)` — should return ~30s.
4. Open the agent and ask "What human cell types are available in lung tissue?" — verify reasoning trace shows `census_search_celltypes` selection.

## Risks / gotchas captured

- **Schema can shift between weekly releases**; always pin LTS in our config.
- **Memory:** `get_anndata` densifies. 50k × 20k float32 = ~4GB. Always pass `column_names` and `var_value_filter` if possible.
- **`is_primary_data == True`** filter is essential — same cells appear across datasets.
- **`feature_id`** in Census is Ensembl, not symbol; gene symbol queries need a mapping step.
- **Raw counts only**; no normalized layers. Wilcoxon on raw counts is fine.
- **First DE call after process start** loads the schema (~5s overhead). Cache in singleton.
- **No login-shell required** — `cellxgene-census` needs only `pip install`. Verified in the `gReLu` env (1.17.0).
