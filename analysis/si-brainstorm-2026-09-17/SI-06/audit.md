# SI-6 asset audit — 2026-09-17

**Outcome: REAL_DATA.** A complete three-panel discussion draft was regenerated from surviving candidate-level scores. No new model inference, GPU run, synthetic observations, or hand-entered plot values were needed.

## Roots

- Current SI worktree (W): `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/.worktrees/si-brainstorm-2026-09-17`
- Original source worktree (S): `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-peaks-parts-list`
- All new files are confined to `W/analysis/si-brainstorm-2026-09-17/SI-06/`.

## Recovered materials and tracked state

| Material | Exact path under root | State and use |
|---|---|---|
| Plotting table | `S/results/peaks-parts-list/all_peaks_cross_tissue.csv` | Exists, 68,907 bytes, 280 rows × 22 columns. Ignored by S `.gitignore:5:results/`; frozen byte-for-byte in `data/`. Primary source for every plotted observation. |
| Original summary | `S/results/peaks-parts-list/summary_cross_tissue.csv` | Exists, 3,471 bytes, 14 rows. Same ignored status; frozen byte-for-byte in `data/`. Used only as a verification reference. |
| Model/stage/construct configuration | `S/configs/celltype_mapping_parts_list_to_decima.yaml` | Existing source configuration; byte-for-byte copy in `data/`. Matching file is tracked in W. Contains exact checkpoint directories, target labels, stages, and configured pIGLET14a/EBFP scaffold. |
| Constituent scores | `S/results/peaks-parts-list/{tissue}/decima_validation_{zebrahub,daniocell}.csv` | All 14 survive under ignored results. Every aggregate row matches these tables for peak order and expression log-gap. Not duplicated because aggregate is sufficient for CPU replotting. |
| Full predictions | `S/results/peaks-parts-list/{tissue}/decima_predictions_{zebrahub,daniocell}.npy` | All 14 exist. Per-tissue arrays approximately 24 KB / 82 KB. Not needed by this draft; not copied. |
| Task metadata + ordering | `S/results/peaks-parts-list/{tissue}/decima_tasks_{zebrahub,daniocell}.csv` and `decima_predictions_{zebrahub,daniocell}.peak_order.txt` | All exist beside arrays. Supports a future full task-selection re-derivation without GPU inference. Not copied. |
| Run metadata | `S/results/peaks-parts-list/{tissue}/validation_stats_{zebrahub,daniocell}.json` | All 14 survive. Contents frozen together in `data/validation_metadata.json`, keyed by original relative path. Includes checkpoints, task counts, stages, fp_name=EBFP and insertion_site=pIGLET14a. |
| Original aggregation/plotting code | `W/scripts/peaks_parts_list/10_cross_tissue_summary.py` | Tracked; aggregates constituent tables and makes original box and scatter panels. Original save calls produce PNG only. |
| Upstream selection/extraction/validation code | `W/scripts/peaks_parts_list/{01_select_candidates,02_extract_motif_centered_windows,03_validate_seeds_decima}.py` | Exists; validation script inspected for scoring equation and selected task indices. Not rerun. |
| Existing cross-tissue panels | `W/analysis/peaks-parts-list/figures/peaks-parts-list/cross_tissue_v3_vs_decima.png` and `cross_tissue_logap_box.png` | Tracked PNGs. Original scientific content was regenerated from data for editable PDF/SVG and a new within-tissue comparison panel; original images are not embedded. |
| Methods/report | `W/docs/research/peaks-parts-list-preliminary.md` | Tracked. Confirms candidate selection, legacy pIGLET14a+EBFP construct and prior associations. Its between-tissue mechanism language is not adopted as a proven explanation. |
| Promoted-artifact README | `W/analysis/peaks-parts-list/README.md` | Tracked. Says no uncommitted heavy outputs; this is misleading because the figure-backing tables and constituent predictions are ignored in S. |

For `{tissue}`, use exactly `midbrain_hindbrain_boundary`, `epidermis`, `neural_crest`, `hemangioblasts`, `hindbrain`, `optic_cup`, `hatching_gland`.

## What was verified

1. All 280 rows are finite in plotted columns; 140 distinct peak IDs; no duplicate tissue/checkpoint/peak rows; 20 rows in each of 14 combinations.
2. Aggregate candidate IDs/order and expression-specificity values match all 14 constituent score CSVs.
3. Recomputing natural-log(T + 0.01) − natural-log(B + 0.01) matches all stored log-gap values to maximum absolute error 7.11 × 10⁻¹⁵.
4. Every within-tissue ρ and p matches the original 14-row summary exactly at CSV precision.
5. Recomputed pooled Zebrahub: ρ = 0.02184076447049048, p = 0.7978449913273697, n = 140.
6. Recomputed pooled DanioCell: ρ = 0.42517329601364506, p = 1.6386390412191913e-7, n = 140.
7. One of 14 within-tissue tests has nominal p < 0.05; zero pass BH across these 14 tests at q < 0.05. Minimum adjusted q = 0.4424232777276272. BH is new transparent analysis in this draft, not a claim inherited from the older report.
8. The generator ran successfully on CPU and exported PDF, PNG and SVG. The PNG was visually inspected. Source hashes and byte sizes are recorded in `data/source_manifest.json`; recomputed results are saved in `data/statistics.json` and `data/correlations_recomputed.csv`.

## Scientific boundaries and remaining work

- Source scores are model predictions, not new wet-lab evidence. No GPU rerun or exhaustive validation of the historical inference environment was performed.
- Legacy scaffold: the run metadata/configuration records pIGLET14a and EBFP. The script reads `fp_name` but does not explicitly forward it to `decima_predict`; this audit did not independently reconstruct the historical SDK default. Do not silently relabel this as the final reporter scaffold.
- Checkpoint names and stages are explicit in the figure. Zebrahub: 16 hpf except epidermis/hindbrain at 19 hpf. DanioCell: 14–21 hpf bin for all tissues. Targets are mapped labels with unequal developmental windows.
- Pooled DanioCell is positively associated. The plotted within-tissue tests neither prove no association nor establish that a between-tissue confound causes the pooled result. Selection and low n limit inference.
- V3 z-score is used as the source accessibility prioritization score; this draft does not independently validate the upstream V3 score construction or underlying accessibility assay.
- P-values are exploratory asymptotic Spearman tests. A publication revision could add a prespecified permutation analysis and confidence intervals; no intervals are invented here.
- An ATAC-seeds-versus-ISM panel and an escalation-rule intervention are absent because this table does not test those claims. They require suitable new evidence.
- This draft freezes the critical plotting tables in a reviewable repository folder but does not commit them. Full constituent arrays remain in the original source worktree; publication archival decisions remain for the main integration.

## Regeneration

From any directory, run:

```bash
LD_LIBRARY_PATH=/home/yang-joon.kim/.conda/envs/gReLu/lib \
/home/yang-joon.kim/.conda/envs/gReLu/bin/python \
/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/.worktrees/si-brainstorm-2026-09-17/analysis/si-brainstorm-2026-09-17/SI-06/build.py
```

The folder is self-contained: alternatively use `python build.py` with numpy, pandas, scipy and matplotlib installed. Original worktree and model checkpoints are not needed to regenerate these panels.
