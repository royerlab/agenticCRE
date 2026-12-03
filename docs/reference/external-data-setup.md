# External data & model setup

How AgenticCRE makes its datasets (Zebrahub / DanioCell) and model checkpoints
(DanioDecima, plus the already-public Borzoi / Decima / ATAC-CATlas / MPRA-Gosai)
available to users outside the lab — without hosting a GPU service.

The manifest includes versioned DanioDecima and genome sources. The exact
linked-peak cache and ATAC BED still require a verified public release.

## Strategy: registry-first, tiered, local cache

Bring the data to the user via **public registries + a local cache**, rather
than hosting a server:

- **Models** mostly already live on **HuggingFace** (`Genentech/*`) and are pulled
  on demand by the gReLU / `hf_hub_download` loaders. The DanioDecima
  checkpoint is pinned to a [versioned Zenodo record](https://zenodo.org/records/23699899).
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

### Inputs for a zebrafish linked-peak lookup

1. For public expression comparisons select a versioned Zebrahub RNA dataset
   through CELLxGENE Discover. Record the dataset version and label column.
   [RNA expression sources](#rna-expression-sources)
2. The linked-peak lookup consumes the GRCz11 V3 Parquet table and a GRCz11
   GTF. Fetch the Ensembl release-110 GTF with
   `agenticcre fetch-data -a zebrafish_grcz11_gtf`. The reference V3 table
   contains 640,830 rows and 52 columns, including 31 cell-type z-score
   columns. The manifest records its byte length and SHA-256. If you obtained
   this table from the data owner, put it at
   `$AGENTICCRE_DATA_DIR/peaks/peak_metadata_cache_v3.parquet` and run
   `agenticcre fetch-data --check -a peak_metadata_cache_v3`.
3. The Python lookup helper is public. Check out the upstream repository at
   `7fdb4d250fe02de99461cab449094f8202bfcabc` as
   `$AGENTICCRE_ZEBRAHUB_MULTIOME_DIR/zebrahub-multiome-analysis`; the tool
   resolves its `scripts/utils/marker_gene_peaks.py` from that checkout.
   The matching helper has SHA-256
   `232883f26682aa894af87f76e1b0bcccea6f5ed91a87525ece863e405e845260`.
   [Pinned upstream helper](https://github.com/czbiohub-sf/zebrahub-multiome-analysis/blob/7fdb4d250fe02de99461cab449094f8202bfcabc/scripts/utils/marker_gene_peaks.py)

The separate proximity-based lookup expects the processed Zebrahub ATAC BED.
The atlas publishers provide raw reads and processed single-cell objects.
An immutable download and redistribution terms for the exact BED and linked-peak
Parquet still need confirmation. [Upstream data access](https://github.com/czbiohub-sf/zebrahub-multiome-analysis#data-availability) · [Release issue](https://github.com/royerlab/agenticCRE/issues/349)

## Tiers of accessibility

| Tier | Setup | Unlocks |
|------|-------|---------|
| **0** | Installed package and relevant optional dependencies | Packaged configuration and public API clients. Census and Discover queries use network access. |
| **1** | Fetch individual genome and annotation records. Stage optional external inputs for the requested analysis. | Reference sequence and gene coordinates. Linked-peak discovery also requires the V3 table and Python helper above. The BED lookup and motif scans have their own input files. |
| **2** | Fetch the named checkpoint or use its model-specific loader and runtime. | Model inference with a compatible checkpoint, dependencies, task metadata and hardware. |

## `agenticcre fetch-data`

```bash
agenticcre fetch-data --list                 # show every artifact + resolution status
agenticcre fetch-data --tier 1 --dry-run     # what tier-1 would download (no network)
agenticcre fetch-data -a zebrafish_grcz11_gtf # download the versioned reference annotation
agenticcre fetch-data --artifact daniodecima_checkpoint
agenticcre fetch-data --check -a zebrafish_grcz11_gtf
agenticcre fetch-data --data-dir ./agenticcre-data -a zebrafish_grcz11_gtf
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

The manifest pins digests for the published DanioDecima checkpoint and Ensembl
release-110 zebrafish GTF. It also records the locally inspected V3 peak cache
and consensus CSV fingerprints for verifying manually staged copies.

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

**Phase 3 — publish remaining artifacts.** Confirm redistribution terms for
the exact derived files and record immutable deposits, byte counts, schemas,
and digests for the supported workflows.

**Phase 4 (optional) — remote inference** for GPU-less users via a serverless
endpoint behind the prediction tool (Tier 2b).

### Planned Zebrahub ATAC deposit

One post-launch Zenodo Dataset record will collect the GRCz11 ATAC peak catalog
and the supporting files used to interpret those peaks. The exact files are
still being inventoried. Cite BioProject PRJNA1164307 for the raw reads and
record which processed samples, stages and filters produced the deposited peak
set. GRCz11 promoter and enhancer embeddings have their own planned record.
[Deposit checklist](https://github.com/royerlab/agenticCRE/issues/571#post-launch-dataset-deposits) · [Upstream file map](https://github.com/czbiohub-sf/zebrahub-multiome-analysis/blob/5d095ee3ce57099291a5808a162b601a84c92d67/README.md#data-availability)

| Proposed files | What they let a user reproduce |
| --- | --- |
| Coordinate-sorted peak BED with stable peak IDs and the score definition | Which accessible regions lie near a gene's transcription start site (`atac_peaks_near_tss`). Record the coordinate convention and the meaning of BED column 5 when present. |
| Peak accessibility matrix and group dictionary | Accessibility by source cell type and stage. Record the peak IDs, sample and cell counts per group, and whether values are counts or normalized summaries. |
| Keyed peak annotations and V3 linked-peak Parquet (`peak_metadata_cache_v3`) | Gene-linked peak retrieval with `peaks_from_de_genes`. Document the peak-to-gene links and the comparison used to compute the 31 cell-type z-scores. Verify the joins against the BED. Identify the `all_peaks_annotated.csv` used to derive the [Polygraph CRE reference windows](../../scripts/build_cre_catalog_reference.py). |
| Coarse-cluster CisBP v2 consensus CSV (`cisbp_danio_consensus_csv`) | Optional zebrafish `score_motif_windows` analysis. Each of the 115 rows gives a motif ID, consensus pattern and TF annotations. The Biologist used this table to rank 500-bp windows near *pax2a*. |

For the consensus CSV, match the staged file to the 38,127-byte entry and
SHA-256 in the manifest, and confirm redistribution terms for this derived
table before uploading it. [Manifest](../../src/agenticcre/data/data_manifest.yaml) · [Consensus export](https://github.com/czbiohub-sf/zebrahub-multiome-analysis/blob/5d095ee3ce57099291a5808a162b601a84c92d67/notebooks/Fig_peak_umap/export_consensus_motifs.py#L64-L92) · [Window-ranking example](../../scripts/biologist_peaks_distal/01_validate_mhb_pax2a.py)

The Computational Biologist's `fimo_scan` uses two upstream CellOracle files.
Cite their pinned versions in the deposit metadata. [Zebrafish PFM](https://raw.githubusercontent.com/morris-lab/CellOracle/23c8fcad13da531a6201187dbc1a7baa7697b266/celloracle/data/motif_data/CisBP_ver2_Danio_rerio.pfm) · [Matching factor map](https://raw.githubusercontent.com/morris-lab/CellOracle/23c8fcad13da531a6201187dbc1a7baa7697b266/celloracle/data/motif_data/CisBP_ver2_Danio_rerio.motif2factors.txt)

For each deposited file, record its source, producing code revision, format,
reuse terms, byte count and checksum. After publication, pin the version DOI
and filenames in the manifest and verify the supported lookups from an empty
cache. [Data availability](https://github.com/royerlab/agenticCRE/issues/349) · [Asset terms](https://github.com/royerlab/agenticCRE/issues/455)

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

- **Atlas sizes** → Zenodo (≤50 GB/record) vs HF dataset vs bucket.
- **Per-artifact licenses** for the derived Zebrahub atlas objects, embeddings
  and peak annotations.
- **Genome pinning** — lab Cellranger FASTAs vs vanilla Ensembl/GENCODE; verify
  whether Borzoi/Decima expect **mm10 vs GRCm39** (both appear in the code).
- **CODA/Malinois** (deprecated) — Zenodo for benchmark reproducibility, or leave
  HPC-only?
- **Checksums** — extend digest coverage to the remaining published artifacts.

## GPU note

Even with weights staged locally, **Tier-2 forward passes (DanioDecima, Borzoi)
need a CUDA GPU**; CPU/MPS works but is slow. Borzoi additionally wants
`PYTORCH_CUDA_ALLOC_CONF=expandable_segments`.
