# External data & model paths

AgenticCRE needs several external datasets and model checkpoints that are **not
committed to this repository** (they are large and/or third-party). The shipped
source contains no machine-specific paths — instead, each dataset is resolved at
run time from an **environment variable**, a per-worktree **`configs/paths.yaml`**
(copy `configs/paths.example.yaml`), or a **user-level shared config**.
Repo-internal data under `data/` is found automatically relative to the repo root.

Resolution order for every entry: **environment variable → per-worktree
`configs/paths.yaml` → shared config (`$AGENTICCRE_PATHS_FILE`, default
`~/.config/agenticcre/paths.yaml`) → built-in default / clear error.** See
`src/agenticcre/data/paths.py`.

> **Git worktrees:** `configs/paths.yaml` is git-ignored and does **not**
> propagate between worktrees — a fresh worktree would otherwise resolve nothing
> and the Decima tools would fail. Put your machine's paths in the **shared
> config** (`~/.config/agenticcre/paths.yaml`) once and every worktree resolves
> them. A required path that is still unset now raises a clear, actionable error
> (`paths.require`) instead of a cryptic `NoneType` deep in a downstream library.

## Quick start

```bash
# Recommended — ONE shared config for all git worktrees:
mkdir -p ~/.config/agenticcre
cp configs/paths.example.yaml ~/.config/agenticcre/paths.yaml   # then edit paths
# (or point $AGENTICCRE_PATHS_FILE at a config elsewhere)

# OR per-worktree / per-shell:
cp configs/paths.example.yaml configs/paths.yaml   # then edit paths, OR:
export DECIMA_CHECKPOINT_DIR=/path/to/decima/checkpoint/version_0
export AGENTICCRE_CISBP_PWM_DIR=/path/to/celloracle/motif_data
# ... (see the table below)
```

## Datasets

The processed Zebrahub ATAC peak catalog, accessibility summaries, linked-peak
annotations and 115-motif consensus table are not released as a Zenodo record.
The inventory lists the file needed for each lookup and its release status.
[Zebrahub ATAC data: not yet published](external-data-setup.md#zebrahub-atac-data-not-yet-published)

| Key (`paths.yaml`) / env var | What it is | Where to get it |
|---|---|---|
| `decima_checkpoint` / `DECIMA_CHECKPOINT_DIR` | Decima model checkpoint directory (contains `version_0/`). Required for zebrafish Decima prediction/optimization. | Decima (Genentech) checkpoint; the zebrafish-finetuned DanioDecima checkpoint is published at Zenodo version 23699899 and is staged by `agenticcre fetch-data -a daniodecima_checkpoint`; see `docs/reference/desktop-install.md` for the checkpoint identity note. |
| `decima_src` / `DECIMA_SRC_DIR` | `daniodecima-main/src/decima` containing the custom `lightning.py`. | Run `agenticcre fetch-data -a daniodecima_source` or use the pinned public DanioDecima checkout (see [runtime setup](model-runtime-availability.md)). |
| `cisbp_pwm_dir` / `AGENTICCRE_CISBP_PWM_DIR` | CisBP v2 motif PWMs (`CisBP_ver2_<species>.pfm` + `.motif2factors.txt`) for comp-biologist motif scans. | CellOracle: <https://morris-lab.github.io/CellOracle.documentation/> |
| `cisbp_danio_consensus` / `AGENTICCRE_CISBP_DANIO_CONSENSUS` | Zebrafish 115-matrix consensus CSV for Biologist motif-window summaries. | Stage the processed CSV locally. The manifest records its SHA-256. |
| `zebrahub_rna` / `AGENTICCRE_ZEBRAHUB_RNA` | Zebrahub RNA `.h5ad` (Decima-ready). | Zebrahub: <https://zebrahub.ds.czbiohub.org/> |
| `atac_peaks_bed` / `AGENTICCRE_ATAC_PEAKS_BED` | Processed GRCz11 BED used by the peak-near-TSS query. | Stage the BED locally pending the ATAC deposit. |
| `zebrahub_atac` / `AGENTICCRE_ZEBRAHUB_ATAC`, `atac_bam_dir` | ATAC H5AD and BAM directory checked by the availability tool. | See the [upstream data map](https://github.com/czbiohub-sf/zebrahub-multiome-analysis/blob/5d095ee3ce57099291a5808a162b601a84c92d67/README.md#data-availability) for atlas objects and sequencing accessions. |
| `zebrahub_master` / `AGENTICCRE_ZEBRAHUB_MASTER` | Zebrahub master `.h5ad` for DE analysis. | Zebrahub (as above). |
| `peak_cache` / `AGENTICCRE_PEAK_CACHE`, `zebrahub_multiome_dir` / `AGENTICCRE_ZEBRAHUB_MULTIOME_DIR` | V3 linked-peak Parquet and the upstream checkout containing the lookup helper. | Stage the Parquet and use the [pinned lookup helper](external-data-setup.md#inputs-for-a-zebrafish-linked-peak-lookup). |
| `zebrafish_fasta` / `AGENTICCRE_ZEBRAFISH_FASTA`, `zebrafish_gtf` / `_GTF` | GRCz11 genome FASTA + GTF. | Ensembl GRCz11. |
| Human/mouse genomes: `AGENTICCRE_HUMAN_FASTA`/`_GTF`, `AGENTICCRE_HG38_FASTA`/`_GTF`, `AGENTICCRE_MOUSE_FASTA`/`_GTF`, `AGENTICCRE_GRCM39_FASTA`/`_GTF`, `AGENTICCRE_MM10_FASTA`/`_GTF` | Reference genomes for the mammalian (Borzoi) path. | Ensembl / GENCODE. |
| `ledidi_repo` / `LEDIDI_REPO_DIR` | Local clone of `ledidi` (only if using the ledidi optimizer from source). | <https://github.com/jmschrei/ledidi> |

Repo-internal data resolved automatically (no env var needed) under `data/`:
`data/atlases/atlas_registry.json`, `data/references/*` (genomic/embedding
references shipped with the repo).

## Atlas stage axes

Zebrahub and DanioCell registry entries reference versioned `stage_vocabulary`
keys. The loader resolves their stage lists from
`agenticcre.data.stage_vocabularies`, shared with the built-in fallback and agent
prompts. Read resolved metadata with `atlas_info` or `_load_registry`; the JSON
file does not duplicate these model-stage lists.

For these two atlases, `timepoints` is a compatibility alias for the
`model_stage_axis.values` and `timepoint_axis` is `model_heads`. The response
includes the task schema version, task-table column and validation provenance.
The separate `source_stage_axis` remains explicitly unvalidated: model stages
are not evidence that a raw RNA or ATAC source has matching sampled stages.
DanioCell V3 `stage.group` keys retain their significant leading spaces.

`atlas_download` accepts `atlas_id`, `species`, `modality`, `output_dir` and
`force`. It reports local availability or manual-download instructions;
automated downloads are not implemented.

## Notes
- On the CZ Biohub HPC, `source scripts/activate_grelu.sh` sets up the conda env;
  data paths can be exported there or in `configs/paths.yaml`.
- CODA/Malinois is deprecated; its checkpoint path is not required.

## Reproduction-script overrides

The paper-reproduction scripts under `scripts/` resolve the repo root from
`$SLURM_SUBMIT_DIR` (or relative to the script) and read the same env vars as
the package, plus a few script-only overrides (all default to a path under the
repo's `results/`, so they work from a fresh clone):

| Env var | Default | Used by |
|---|---|---|
| `DECIMA_CHECKPOINT_DIR` | (required) | run-ISM / fastseqprop / m6 design scripts |
| `AGENTICCRE_SLURM_OUTPUT_DIR` / `M6_SCRATCH_BASE` | `<repo>/results[/m6]` | SLURM submitters, m6 |
| `AGENTICCRE_AUTODESIGN_DIR` | `<repo>/results/auto_design` | pareto_master_mhb |
| `AGENTICCRE_SEED_EXPLORATION_DIR` / `_ROOT` | `<repo>/results` | pareto_master_mhb, peaks_parts_list |
| `AGENTICCRE_DANIOCELL_EXPLORATION_DIR` | `<repo>/results/ISM-design-daniocell` | peaks_parts_list |
| `AGENTICCRE_CROSS_LOCUS_DIR` | `<repo>/results/ism-constructs-piglet/...` | pareto_master_mhb |
| `AGENTICCRE_MOTIF_SCANNER` / `_JASPAR_MEME` / `_PYTHON` | repo scanner / grelu MEME / `sys.executable` | pareto grammar scan |

Scripts outside the paper-critical set may still contain machine-specific paths
(a documented follow-up); they are not required to reproduce the manuscript.
