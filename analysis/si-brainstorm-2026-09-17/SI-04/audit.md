# SI-4 material audit and draft decisions

Audit date: 2026-09-17. All inspection and rendering were CPU-only. Source worktrees were read without changes. This directory contains the new editable PDF/SVG and PNG, a self-contained plotting script, frozen real source inputs, source-code snapshots, caption and a machine-readable manifest. No synthetic data were needed.

## Original locations and preservation state

- Selected worktree: `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/.worktrees/si-brainstorm-2026-09-17`.
- Discovery worktree: `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-biologist-peaks-distal`.
- Tissue parts-list worktree: `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-peaks-parts-list`.

Exact original absolute paths, byte lengths, SHA-256 hashes, tracked status and ignore rules for **29 preserved files** are recorded in `sources_manifest.json`. These copies total about 227 KB. The source data and snapshots are available locally under `data/` and `source_code/`; rendering needs neither sibling worktree nor GPU.

| Material | Original path relative to its worktree | Availability / status |
|---|---|---|
| Two Jaccard observations and window coordinates | discovery: `analysis/biologist_peaks_distal_mhb/jaccard_report.json` | Present; ignored by `.gitignore:7:analysis/biologist_peaks_distal_mhb/`; frozen |
| Raw accessible peaks and pax2a validation report | discovery: `analysis/biologist_peaks_distal_mhb/{raw_peaks_response,biologist_report_mhb_pax2a_validation}.json` | Present; ignored; frozen |
| Fourteen endogenous candidate sequences and activity summaries | discovery: `analysis/biologist_peaks_distal_mhb/zebrahub_decima_validation/decima_candidates_daniocell.csv` | Present; ignored; frozen including actual sequences |
| Full 14×304 predictions, task table, candidate order, job log and summary | discovery: `analysis/biologist_peaks_distal_mhb/zebrahub_decima_validation/` | Present; ignored; frozen |
| Upstream validation and overlay generators | discovery: `scripts/biologist_peaks_distal/01_validate_mhb_pax2a.py`, `03_validate_candidates_daniodecima.py`, `04_overlay_endogenous_on_pareto.py` | Present and tracked on source branch; frozen as audit code snapshots |
| Original overlay caption/research note | discovery: `docs/research/biologist-peaks-distal-pareto-overlay.md` | Present and tracked on source branch; frozen |
| Original overlay renders | selected: `analysis/biologist-peaks-distal/figures/biologist_peaks_distal_mhb/overlay_pareto_endogenous{,_zoom}.{pdf,png}` | All 4 present and tracked; not reused because mixed contexts need correction |
| Parts-list figure bank | selected: `analysis/peaks-parts-list/figures/peaks-parts-list/` | 32 present and tracked; 16 PNG-only files are timecourse/cross-tissue panels |
| Tissue validation tables | parts-list: `results/peaks-parts-list/{epidermis,hatching_gland,hemangioblasts,hindbrain,midbrain_hindbrain_boundary,neural_crest,optic_cup}/decima_validation_{zebrahub,daniocell}.csv` | All 14 present, gitignored; frozen in `data/parts_list_reference/`; not plotted here |
| Tissue full arrays, task tables and seeds | parts-list: corresponding `results/peaks-parts-list/<tissue>/` directories | Located; large/full tissue array bank not copied for this focused draft |
| Tissue validation/replot scripts | selected: `scripts/peaks_parts_list/03_validate_seeds_decima.py`, `07_pareto_parts_list_vs_ism.py`, `08_*`, `09_pareto_compare_models.py`, `10_cross_tissue_summary.py` | Existing code bank; current draft does not execute the GPU prediction scripts |

The old statement “no heavy outputs” in promoted artifact READMEs does not describe the ignored backing tables. This draft now preserves the 14 candidate sequences, relevant full prediction array, and the 14 tissue summary tables within its own source bundle.

## Numerical verification

`build.py` verifies rather than invents quantitative evidence:

- Saved Jaccard values 0.808 and 0.923 agree to rounding with interval-derived values 447/553 ≈ 0.808318 and 480/520 ≈ 0.923077.
- Source array is `(14, 304)` with a matching candidate-order file.
- Selecting 16 hpf produces exactly 1 MHB target and 24 background heads.
- Recomputed target means differ from saved CSV by at most 8.4e-17; recomputed background means by at most 2.99e-8 (float32 reduction).
- Four of the 14 designs have target mean above background mean. Designs are not statistical replicates.
- `verification.json` records these checks. No inference is made from the ranking of motif counts or from high Jaccard to experimental enhancer activity.

## Scientific corrections and gaps

1. **Scaffold context is explicit.** The original job log records the chr4 genomic region. The frozen Decima wrapper uses default TSS `(4, 29480218)` and default EBFP cargo; the job supplies no insertion-site override. Thus these are legacy chr4 + EBFP predictions. The saved summary's `insertion_site: null` means default, not scaffold-free. By contrast, the tissue parts-list arm uses pIGLET14a + EBFP. Panel C contains only the one chr4 arm.
2. **The misleading filename is retained only as provenance.** The 14-row CSV and NPY names contain `daniocell`, but their containing directory, job log, checkpoint path and 304-task table identify the Zebrahub run. The figure labels the checkpoint correctly.
3. **Additional original-overlay defect:** `03_validate_candidates_daniodecima.py` calculates endogenous `decima_log_gap` with epsilon 0.01. The overlay loads that column unchanged while the historical master and its fallback use epsilon 0.1. Comparing those two logged specificity coordinates would mix objective definitions even after restricting loci. The new panel plots the independently verified T and B values directly.
4. **This is an MHB worked example.** The original SI title promised discovery across tissues. Two pax2a fragments are insufficient evidence for general recovery accuracy. The tissue bank remains available for a separate clearly labeled pIGLET14a panel; it is not quietly pooled with chr4 evidence.
5. **Upstream recreation still has environment dependencies.** Original discovery scripts require the repo, motif/genome/cache assets; prediction recreation requires the named checkpoint and GPU environment. Those full pipelines were not rerun. The final figure can be regenerated offline from the frozen inputs using `build.py`.
6. **No missing evidence is disguised.** Panel A is explicitly conceptual. Panels B/C contain real saved observations/predictions; no synthetic plot or simulated efficacy effect appears.

## Regenerate

From this directory:

```bash
/home/yang-joon.kim/.conda/envs/gReLu/bin/python build.py
```

Outputs: `SI-04.pdf`, `SI-04.png`, `SI-04.svg`, `verification.json`. PDF uses embedded editable text and SVG retains text. `freeze_sources.py` is optional provenance-refresh code tied to the original absolute source locations; it is not needed to render. Upstream source-code snapshots are not the self-contained figure build entrypoint.
