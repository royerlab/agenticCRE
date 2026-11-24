# External data & model setup

How AgenticCRE makes its datasets (Zebrahub / DanioCell) and model checkpoints
(DanioDecima, plus the already-public Borzoi / Decima / ATAC-CATlas / MPRA-Gosai)
available to users outside the lab — without hosting a GPU service.

> **Status:** scaffolding landed (this branch). Artifact *uploads*, the per-tool
> *rewiring*, and checksum population are follow-ups — see [Roadmap](#roadmap).

## Strategy: registry-first, tiered, local cache

Bring the data to the user via **public registries + a local cache**, rather
than hosting a server:

- **Models** mostly already live on **HuggingFace** (`Genentech/*`) and are pulled
  on demand by the gReLU / `hf_hub_download` loaders — nothing to host. The one
  exception is **DanioDecima**, which must be uploaded to HF (it currently lives
  on a non-backed-up `/hpc/scratch` path).
- **Reference genomes** come straight from **Ensembl / GENCODE / UCSC**.
- **Lab-generated data** (atlases, ATAC, the V3 peak cache, embeddings) goes to
  **Zenodo** (citable DOI + checksums) when the originating atlas lacks a public release.
- **Small config/sequence files** ship **inside the package**.

A hosted MCP/GPU inference server is intentionally *not* the default (open-ended
cost, uptime, and security burden). If GPU-less access is needed later, prefer a
**serverless** endpoint (Modal / Replicate / HF Inference Endpoints) behind one
tool — see [Roadmap](#roadmap).

## How resolution works

`agenticcre.paths.resolve()` is the single source of truth. For any artifact it
returns the **first existing path** by precedence:

1. **Env override** — the artifact's env var(s), e.g. `AGENTICCRE_GRCZ11_FASTA`,
   `DECIMA_CHECKPOINT_DIR`, `ZEBRAHUB_ATLAS_PATH`. *(HPC sets these → unchanged.)*
2. **Local cache** — `AGENTICCRE_DATA_DIR/<dest>` (default: the platform cache
   dir, e.g. `~/Library/Caches/agenticcre`). This is where `fetch-data` writes.
3. **Legacy default** — the original lab/HPC path, so existing HPC runs keep
   working with zero changes.

```python
from agenticcre import paths
fasta = paths.resolve(
    "zebrafish_grcz11_fasta",
    env_vars=("AGENTICCRE_GRCZ11_FASTA", "AGENTICCRE_ZEBRAFISH_FASTA"),
    legacy_default="/hpc/reference/.../zebrafish_genome_GRCz11/fasta/genome.fa",
    require=True,
)
```

The catalog of artifacts (source, dest, env var, legacy path, tier, license,
sha256) lives in `src/agenticcre/data/data_manifest.yaml`.

## Discovery availability before planning

Zebrafish sessions now include an offline data preflight in the orchestrator
and every delegated role's instructions, also saved as
`result.metadata["data_preflight"]`. Missing optional analyses must be skipped
or reported as blocked before planning. The snapshot checks runtime-resolved
files; it does not load models, download data, or certify schemas and content.

The RNA master/RNA/ATAC/BED and V3 peak-cache consumers can resolve locally
staged files through the manifest cache. Explicit runtime environment/config
paths still take precedence. A pending public source does not disable a
compatible local file. A peak cache alone does not supply the external
`marker_gene_peaks` utility, and H5AD/BAM presence alone does not enable the
BED-based `atac_peaks_near_tss` query. That query returns an operational error
when the BED is missing; it never substitutes simulated peaks.

Multiome and precomputed embedding files are reported separately as staged
assets without asserting automatic tool integration. Missing precomputed
embeddings do not disable analyses that accept explicit reference sequences.
Public publication, hashes, and a clean-cache end-to-end discovery run remain
separate release requirements tracked in issue #349.

## Tiers of accessibility

| Tier | Setup | Unlocks |
|------|-------|---------|
| **0** | `pip install` only | construct design, **CZ CELLxGENE Census** discovery, JASPAR scans, in-package configs |
| **1** | `agenticcre fetch-data --tier 1` (CPU) | genomes + motif DBs + atlases + peak cache → promoter/TSS, peaks-from-DE, motif scoring, polygraph, DE |
| **2** | `fetch-data --tier 2` + **CUDA GPU** | DanioDecima / Borzoi predict + ISM/optimization |

## `agenticcre fetch-data`

```bash
agenticcre fetch-data --list                 # show every artifact + resolution status
agenticcre fetch-data --tier 1 --dry-run     # what tier-1 would download (no network)
agenticcre fetch-data --tier 1               # stage CPU data into the cache
agenticcre fetch-data --artifact daniodecima_checkpoint
agenticcre fetch-data --check                # compare cached files with their manifest checksums
agenticcre fetch-data --data-dir /scratch/agenticcre --tier 1   # custom cache root
```

Anything already satisfied by an env var or the legacy path is **skipped**.
`managed-grelu` artifacts (Borzoi etc.) are reported but not pre-staged — gReLU
fetches them at model-load time. Backends: `hf_model`/`hf_dataset` →
`hf_hub_download`; `url` → streaming HTTP (+gunzip); `zenodo` → DOI→file;
`census_api` → no download. Gated HF repos honor `HF_TOKEN`.

### Naming the zebrafish checkpoint: `$AGENTICCRE_ZEBRAFISH_CHECKPOINT`

There are two zebrafish Decima checkpoints and they share **no** stage strings.
A design call that omits `timepoint` needs to know which one will load. When
the checkpoint is unknown the tools refuse: a guessed stage matches zero heads
and returns a green zero-target result that reads like a successful run.

The identity is worked out in this order:

1. `$AGENTICCRE_ZEBRAFISH_CHECKPOINT` — set it to `daniocell` or `zebrahub`.
   Anything else is ignored, so a typo cannot pick a vocabulary.
2. `n_tasks` in the `hparams.yaml` beside the checkpoint: 1047 DanioCell,
   304 Zebrahub.
3. The `n_tasks` the manifest records for the artifact staged at that path.
   `fetch-data` downloads the `.ckpt` alone and stages no `hparams.yaml`, so on
   a downloaded cache this is what names the checkpoint. An `hparams.yaml` that
   disagrees wins, and the disagreement is reported.

```bash
export AGENTICCRE_ZEBRAFISH_CHECKPOINT=zebrahub   # or daniocell
```

Set it when you point `DECIMA_CHECKPOINT_DIR` at a directory whose
`hparams.yaml` is missing or unreadable, and whenever you want a run to record
the checkpoint explicitly.
### What `--check` reports

`--check` compares each selected artifact in the cache with the `checksum` in the
manifest (`md5:<hex>` or `sha256:<hex>`). It prints one line for each artifact:
`ok <name> (<algo>)`, `MISMATCH <name>: ...`, `missing <name>`, or
`skipped <name>: no checksum recorded`. A count line follows, for example
`verified 1 of 2 artifacts: 0 failed, 1 skipped (no checksum recorded)`.

The command exits 1 in each of these cases, and exits 0 otherwise:

- A digest does not match, or the file for a recorded digest is missing.
- No selected artifact has a recorded digest, so nothing was verified.
- An artifact has no recorded digest, and you named it with `--artifact` or its file
  is in the cache.

An artifact with no digest and no file in the cache is listed as skipped. It does not
change the exit code.

As of 2026-10-22 the packaged manifest records no digest for any of its 28 artifacts.
On a stock install `--check` therefore exits 1, with or without `--artifact`. The
output for the DanioDecima checkpoint is in
[Running AgenticCRE on a laptop or desktop](desktop-install.md#get-the-checkpoint).

## Roadmap

**Phase 1 — scaffolding (this branch).** `agenticcre/paths.py`, the draft
`data_manifest.yaml`, the `fetch-data` CLI, and tests. Additive and safe — no
existing tool behavior changes (everything still falls back to env/legacy paths).

**Phase 2 — rewire tools through `paths.resolve()`** (keep env overrides as top
precedence). Files: `sdk/tools/promoter_tools.py`, `construct/borzoi_context.py`,
`sdk/tools/peaks_parts_list_tools.py`, `motif_window_tools.py`, `comp_bio_tools.py`,
`atlas_tools.py`, `de_tools.py`, `atac_tools.py`, `polygraph_tools.py`,
`tools/zebrafish_decima_tools.py` (+ **HF-first** checkpoint loading),
`sdk/tools/decima_tools.py`, and `agent.py`'s MCP `passthrough_env` block. Also
fix paths that are really **repo-relative files referenced by absolute `/hpc`
paths** (atlas registry, multiome h5ad, embeddings) to use `importlib.resources`.

**Phase 3 — publish artifacts + fill the manifest.** Upload DanioDecima to HF;
deposit unpublished atlases, peak caches and embeddings on Zenodo; set real
URLs, `sha256`, `size`, `license`, and HF `repo_id`/Zenodo `doi`.

**Phase 4 (optional) — remote inference** for GPU-less users via a serverless
endpoint behind the prediction tool (Tier 2b).

## RNA expression sources

| Atlas | Access for expression analysis |
| --- | --- |
| Human and mouse | Query cell metadata and expression through the [CELLxGENE Census API](https://chanzuckerberg.github.io/cellxgene-census/notebooks/api_demo/census_query_extract.html). |
| Zebrahub | The [Discover collection API](https://api.cellxgene.cziscience.com/curation/v1/collections/051dcb93-8464-4f9a-86e5-6db84a90e425) lists H5AD assets for the full atlas and stage- and lineage-specific datasets. |
| DanioCell | Browse the separate [Farrell Lab atlas](https://daniocell.nichd.nih.gov/) for cell identities and developmental stages. |

The linked Zebrahub collection contained 17 datasets when checked on 2026-11-23.
A live Wilcoxon comparison in each of the 17 expression assets used 20 target
and 20 background cells. [Per-dataset groups and versions](../validation/zebrahub-discover-2026-11-23.json)
The full atlas contains 120,444 cells. The stage and lineage datasets overlap the full
atlas, so select one dataset per comparison. Census release `2025-11-08` covers
human, mouse and three additional primates. [Census release contents](https://chanzuckerberg.github.io/cellxgene-census/cellxgene_census_docsite_data_release_info.html)

For Zebrahub, `zebrahub_list_datasets` returns dataset IDs and titles. Pass either
to `zebrahub_list_celltypes` to see the labels available in that dataset, then
use the same selector for `zebrahub_de_genes`. Supplying just a timepoint such
as `16hpf` selects the stage dataset. Omitting both selectors selects the full
atlas. The first query downloads the selected H5AD (1.65 GB for the full
atlas) into the `zebrahub` subdirectory of the AgenticCRE data cache.
`max_cells` bounds the cells used for DE after download.

## Open decisions (block Phase 3)

- **DanioDecima HF org + license** (`czbiohub-sf/` vs `royerlab/`). Highest
  priority — the scratch checkpoint is not backed up.
- **Atlas sizes** → Zenodo (≤50 GB/record) vs HF dataset vs bucket.
- **Per-artifact licenses** (Genentech redistribution terms, Zebrahub release,
  derived embeddings/parquet).
- **Genome pinning** — lab Cellranger FASTAs vs vanilla Ensembl/GENCODE; verify
  whether Borzoi/Decima expect **mm10 vs GRCm39** (both appear in the code).
- **Vendor** the cisBP-Danio 115-motif consensus CSV in-package? (<1 MB, yes.)
- **CODA/Malinois** (deprecated) — Zenodo for benchmark reproducibility, or leave
  HPC-only?
- **Checksums** — record a digest (`md5:<hex>` or `sha256:<hex>`) in the manifest for
  every published artifact. Until then `--check` exits 1, because it has nothing to
  compare a cached file with.

## GPU note

Even with weights staged locally, **Tier-2 forward passes (DanioDecima, Borzoi)
need a CUDA GPU**; CPU/MPS works but is slow. Borzoi additionally wants
`PYTORCH_CUDA_ALLOC_CONF=expandable_segments`.
