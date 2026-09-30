# SI-02 materials audit — 2026-09-17

## Outcome

**REAL_DATA.** The SI-2 panels are fully redrawn from surviving per-cell-type predictions. No fake observations, inferred missing data, or substituted bent-mean-gap values are used. The standalone `build.py` produces `SI-02.pdf`, `SI-02.svg`, and `SI-02.png` without the original checkpoint or any GPU work. The original 21-condition tables, NPZ model outputs, sequence metadata, experiment summaries, and three generator scripts are frozen in this folder.

The pasted August 3/4 plan is accurate that these data cannot recover the bent_mean_gap experiment. It understates current replot readiness: the complete small source inputs remain readable in the seed-exploration worktree and have now been copied into this deliverable. The current SI worktree also contains the newer tracked 80-run sweep; that supports SI-1 and is deliberately not re-used as the main SI-2 panel.

## Exact source locations and tracking

`W` = `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/.worktrees/si-brainstorm-2026-09-17`

`E` = `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration`

The source worktree is on branch `seed-exploration-pareto`, HEAD `4d4a8ab30752d56fe355c3a0851b75377cc6ad4b` at audit time.

| Asset | Exact source relative to E or W | Observed status / use |
|---|---|---|
| Real per-cell-type values | `E/results/sequence-length-mhb-{log-gap,simple-gap}/predictions/per_celltype_activities.csv` | Present; gitignored in E; 525 rows per objective = 21 conditions × 25 cell types. Frozen byte-for-byte in `data/{log-gap,simple-gap}/`. All plotted values come from these files. |
| Original aggregate metrics | Same two directories: `specificity_metrics.csv` | Present; gitignored. Frozen byte-for-byte. Used to verify recomputed quantities for all ten plotted designs. |
| Full model outputs | Same two directories: `raw_predictions.npz` | Present; gitignored, ~31 kB each. Frozen byte-for-byte; not needed for the CSV-only figure regeneration. |
| Sequence metadata | Same two directories: `condition_metadata.csv` | Present; gitignored. Frozen byte-for-byte; includes the sequences and all length-study conditions. |
| Selection/provenance | Same two directories: `length_experiment_summary.json` | Present; gitignored. Frozen byte-for-byte; supplies initial design identities and timestamps March 4/5, 2026. |
| Original predictor | `E/scripts/sequence_length/01_predict_concatenated_lengths.py` | Tracked in E, source copy under `source_scripts/`. Hard-coded Zebrahub checkpoint and EBFP cargo; invokes the legacy default insertion context. |
| Original metrics/profile generator | `E/scripts/sequence_length/_analyze_specificity_metrics.py` | Tracked in E, source copy retained. Computes the per-cell-type CSV and PNG/PDF profile renders. Original rerun requires checkpoint task annotations; the new `build.py` does not. |
| Original ordered-heatmap generator | `E/scripts/sequence_length/_plot_expression_heatmap.py` | Tracked in E, source copy retained. |
| Existing panels | `W/analysis/seed-exploration/figures/sequence-length-mhb-{log-gap,simple-gap}/celltype_expression_profiles.{pdf,png}` | Tracked in W and present. Suitable raw visual material; redrawn here for a unified comparison. |
| Existing fraction heatmaps | Same W figure directories: `offtarget_fraction_heatmap.{pdf,png}`, `expression_heatmap_similarity_ordered.{pdf,png}` | Tracked in W and present. |
| Individual 200-bp profile panel | `W/analysis/seed-exploration/figures/sequence-length-mhb-simple-gap/individual_200bp_celltype_profiles.{pdf,png}` | Tracked and present for simple-gap only. No corresponding log-gap pair found in those directories. |
| Alternate 80-run real data | `W/analysis/seed-exploration/data/pareto-sweep-mhb/sweep_predictions_percelltype.csv` | Tracked and present, 80 runs across four settings. Current SI-1 source, not used here to avoid repeating SI-1. |
| Lost benchmark's surviving prose | `W/docs/lessons/objective-function-evaluation-protocol.md`, section “The Bent Mean-Gap Example” | Contains reported bent_mean_gap T=3.97, B=2.04, 10/24; these are not inputs to this figure. |

A byte size and SHA-256 manifest for every frozen original input is in `source_manifest.json`. Figure-table output is `data/plotted_design_metrics.csv`; validation results are `validation.json`.

## What changed relative to the requested claim

The figure asks whether a mean background hides the tissue distribution, using a real descriptive comparison. It does **not** re-label simple-gap as bent_mean_gap. In the selected five-per-objective sets the median raw gap is 2.5157 vs 1.2220, while median counts above half-target are 6 vs 3 and any-target-exceedance occurs for 3/5 vs 0/5. All numbers are recomputed from the full 25-cell-type profiles.

These top-five sets are not matched seeds. Simple-gap initializations: random seeds 42, 7, 2024, 37, 0. Log-gap: random seeds 0, 42, 123, endogenous sox19a, random seed 1. The common rank number does not indicate a paired seed. Selection and initialization differences preclude a clean causal objective comparison or population-level inference.

## Normalization and other safeguards

- The original `fraction_of_target` column uses `activity / (T + 0.01)`. The new heatmap deliberately recomputes exact `activity / T`, so its target row is 1 and its exceedance markers are exact.
- The original `ratio` field means `T / (B + 0.1)`, not T/B. It is not plotted.
- For each of the ten selected sequences, target, mean background, raw gap, log-gap with epsilon 0.1, and count above half-target reproduce the independent original metrics CSV to numerical precision.
- Each profile has one target and exactly 24 distinct off-target cell types, checked in the build script.
- Each plotted value fits the displayed relative-activity color range; no saturating outlier is omitted.
- Five design values are displayed individually and their mean is marked. No technical/biological replicates or statistical uncertainty are implied.
- Legacy scaffold context appears in the figure and caption. The original source defaults to `('4', 29480218)` in `E/src/agenticcre/tools/zebrafish_decima_tools.py` and the predictor passes inline EBFP cargo.
- No new predictions, experiments, or GPU runs were requested or executed.

## Regeneration

From this folder:

```bash
python build.py
```

Dependencies: numpy, pandas, matplotlib. Tested with:

```bash
LD_LIBRARY_PATH=/home/yang-joon.kim/.conda/envs/gReLu/lib \
  /home/yang-joon.kim/.conda/envs/gReLu/bin/python build.py
```

Original source scripts are archival provenance copies; they are not the recommended route for rebuilding the composed draft. Their repository-relative path assumptions are unchanged.

## Remaining gaps and decisions

1. The historical bent_mean_gap inverted-ranking claim still needs its original per-cell-type data or a new explicitly identified experiment. This figure must not be cited as the recreation of that experiment.
2. Decide whether the final manuscript uses this selected-design case study or a matched-seed comparison from the tracked 80-run sweep. The latter would substantially overlap current SI-1.
3. Original rendering of the simple-gap individual-200bp panel has no separately identified standalone generator; this new script fully regenerates its replacement from saved data.
4. Full raw-head recomputation from NPZ needs the original checkpoint's head labels. The CSV-driven draft is self-contained; no newly frozen head-annotation map is claimed.
5. Inputs and outputs are newly created working files in the draft branch, not committed by this task. `source_manifest.json` records checksums, not a claim of Git permanence.
