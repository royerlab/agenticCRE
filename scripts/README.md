# scripts/ — Active Scripts

Active script subdirectories, grouped by sub-agent role from the role-based agent refactor (PR-C). Dormant work is in [`_archive/scripts-2026-05/`](../_archive/scripts-2026-05/README.md).

**Categorization principle:** scripts are bucketed by what they *encode* (intent), not what they *call* (mechanism). A script that pins down "MHB @ 16hpf, 3 wet-lab picks" is biologist work even though it internally calls Decima. A script that's a generic "give me any tissue and I'll run ISM" is ai-ml-scientist work.

## biologist (encodes a specific experimental design decision)

Scripts where the script itself is the artifact of a biologist's decision about *what experiment to design* — target cell type, insertion site, seed strategy choice — even when they call ML tools internally.

| Dir | Purpose |
|---|---|
| [`pareto_master_mhb/`](pareto_master_mhb/) | Master Pareto + TF-motif analysis for MHB @ 16hpf (PR #110); 3 wet-lab picks. |
| [`peaks_parts_list/`](peaks_parts_list/) | Peaks-parts-list pipeline + 7-tissue Decima validation (PR #102); motif-centered ATAC seed strategy. |
| [`m6_canonical/`](m6_canonical/) | Canonical M6 smoke-test bundle (job 32573335; PR #133) — the reference end-to-end demo run. |

## ai-ml-scientist (generic ML tool execution)

Parameterized pipelines for prediction and sequence optimization. The biologist sets parameters; these scripts run the model at scale.

| Dir | Purpose |
|---|---|
| [`design/`](design/) | General sequence-design entry points (multi-tissue, MHB, hematopoietic, etc.) and SLURM submission templates under `design/slurm/`. |
| [`run-ISM/`](run-ISM/) | ISM optimization runs — Zebrahub + DanioCell. Bulk of active SLURM scripts for the paper pipeline. |

## comp-biologist (motif analysis + sequence interpretation)

Scripts that handle motif scanning, TF cross-referencing, and biological interpretation of designed sequences.

| Dir | Purpose |
|---|---|
| [`motif_scan/`](motif_scan/) | Reusable motif scanner with named DB resolution (JASPAR/CisBP/HOCOMOCO) and TF cross-reference. |
| [`genome-wide/`](genome-wide/) | Genome-wide motif/expression analysis utilities. |
| [`analysis/`](../_archive/scripts-2026-06/analysis/) | Archived. Cross-experiment analysis (cluster comparison, aggregation methods, simple-vs-weighted, muscle-promoter profile). |

## Infrastructure (cross-cutting tooling)

Not role-specific — shared helpers, evaluation framework, and execution glue.

| Dir | Purpose |
|---|---|
| [`e2e-tests/`](e2e-tests/) | End-to-end smoke tests (e.g., `zebrafish_16hpf_pre_ism.py`). |
| [`evaluation/`](evaluation/) | Evaluation framework — batch design evaluation, eval metrics, MPRA bench. Includes `evaluation/slurm/`. |
| [`inspection/`](../_archive/scripts-2026-06/inspection/) | Archived. Debug/diagnose scripts for the agent + MCP servers. |
| [`slurm/`](slurm/) | Shared SLURM wrappers and submission helpers (post-`module load data.science` retirement). |
| [`utils/`](utils/) | Shared helpers used across pipelines. |
| [`verify/`](../_archive/scripts-2026-06/verify/) | Archived. Verification scripts (e.g., for the M3 synthesis server, PR #107). |
| [`visualization/`](visualization/) | Plotting helpers (lightsheet objective comparisons, etc.). |

## Loose files at scripts/ root

A few one-off scripts live at the root of `scripts/` rather than in a subdir:

- `generate_slides_*.py` — `/generate-slides`-style PPTX generation for reports (2026-03-26, 04-04, Pareto MHB, preview).
- `mhb_design_fixed_v2.sh` — SLURM template for MHB design using shared FS for output (supersedes a `/tmp`-using v1; salvaged in PR #141).

## What changed in 2026-05-19

13 dormant subdirectories were moved to [`_archive/scripts-2026-05/`](../_archive/scripts-2026-05/README.md). See that README for the full table of what was archived and how to revive a directory if needed.

`cns_v1_tissue/` (gitignored content) remains on disk as a local-only working area but is not tracked.
