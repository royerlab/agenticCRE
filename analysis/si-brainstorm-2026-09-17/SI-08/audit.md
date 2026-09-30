# SI-08 audit and draft — 2026-09-17

**Disposition: REAL_DATA.** A complete three-panel figure can be regenerated from frozen local inputs using `python build.py`. The figure has been rendered as PDF, PNG and SVG and visually checked. Its claim is repeat consistency of five selected categorical plan decisions over three prompts, not biological accuracy, identical whole plans, or reproducibility of designed sequences.

## Evidence recovered after the August 3 plan

A newer preservation worktree exists at `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-repro-promote`. HEAD `253e9a51513c3d431c67b81c61f2d7972e3bc99d`, dated 2026-08-11, includes these tracked files:

- `analysis/reproducibility-cross-model/reproducibility_summary.sonnet.json`
- `analysis/reproducibility-cross-model/reproducibility_summary.opus.json`
- `analysis/reproducibility-cross-model/derive_reproducibility_table.py`
- `analysis/reproducibility-cross-model/reproducibility_by_run_axis.csv` (300 rows)
- `analysis/reproducibility-cross-model/README.md`

Thus the old statement that the archived 60-row CSV is the only tracked source is now stale across worktrees. These promoted assets are not present in this draft worktree's base; the two summaries and source derivation script are frozen here. Both summaries were checked **byte-for-byte identical** to their scratch originals:

- `/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/reproducibility_v2/reproducibility_summary.json`
- `/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/reproducibility_opus/reproducibility_summary.json`

The base-worktree source `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/.worktrees/si-brainstorm-2026-09-17/docs/archive/evaluation/human-review/all_decisions_summary.csv` is tracked and contains 60 rows. Its frozen copy is `data/all_decisions_summary.csv`. Every one of its 300 categorical decisions was independently compared with the summary JSON records during rendering.

The scratch roots above each contain 30 `target_*/run_*/plan_result.json` records. Inspection found zero recorded `tool_calls` in all 60. Those raw files contain reasoning traces and were not copied into this discussion packet. Filename searches under those two roots found no sequence, FASTA, NPZ, or trajectory artifacts. The data are historic May 20 runs; this work did not run any model or GPU job.

## Counts and denominators, recomputed

| Unit | Sonnet 4.5 | Opus 4.7 |
|---|---:|---:|
| Individual decisions matching within-target/model mode | 146/150 | 150/150 |
| Target–axis combinations with all 10 repeats matching | 12/15 | 15/15 |
| Runs with all five decisions matching their respective modes | 26/30 | 30/30 |

The five axes come directly from the original evaluation runner: `oracle`, `objective_function`, `seed_strategy`, `insertion_site`, `optimizer`. All 15 modes agree between the two models. No missing categorical values or duplicate model/target/run keys were found. Sonnet deviations occur in four distinct runs: target 01 run 4 seed strategy, target 01 run 9 insertion site, and target 06 runs 0 and 9 seed strategy. This explains the correction from the archived **27/30** to **26/30**. Three non-perfect target–axis combinations cannot be subtracted from 30 runs.

`n_seeds`, rationale and caveat text are excluded from the selected-axis metric, and are not constant even for Opus. We do not label the metric "same answer every time" or claim that the chosen alternatives are correct; this draft does not re-adjudicate a gold standard.

## Code and prompt provenance

The original `scripts/evaluation/run_reproducibility_eval.py` is tracked in the base repository; it defines the five axes and strict repeat workflow. `agenticCRE-repro-promote/analysis/reproducibility-cross-model/derive_reproducibility_table.py` is a tracked, small derivation source. It has been frozen as `provenance/derive_reproducibility_table.source.py` for reference; its original relative input layout differs, and the reproduction entrypoint for this folder is **`build.py`**.

The historical strict prompt survives as an **uncommitted modification to a tracked file** at `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-eval-run/scripts/evaluation/run_plan_quality_eval.py`, worktree HEAD `4cef9df86ce67fc384a642dc244b542ef7395303`. It is frozen as `provenance/strict_prompt_runner.snapshot.py`, and its complete current diff as `provenance/strict_prompt_uncommitted.patch`. The snapshot requests YAML and instructs no tool calls; `allowed_tools = ["Read"]` and `max_turns = 5`. It is historical provenance, not a runnable standalone snapshot of the complete framework or proof of the exact historical software environment.

The three target YAML definitions are tracked in that eval-run worktree and preserved under `provenance/`: `01_mhb_16hpf.yaml`, `06_neuron_24hpf.yaml`, `10_vague_muscle.yaml`. File paths, source state and SHA-256 hashes are recorded in `provenance/source_manifest.json`.

No publication figure generator or rendered SI-8 panel was found in the bounded inspected reproducibility materials. This folder's new `build.py` reads only frozen inputs, checks the archived CSV against both summaries, recomputes all statistics, writes `computed_metrics.json`, and renders all three formats. It uses Python, NumPy and Matplotlib; there are no API calls or imports from AgenticCRE. All new outputs remain uncommitted for review.

## Panel design and remaining gaps

A: Sonnet target × decision heatmap, real counts and modal values. B: corresponding Opus heatmap, same color scale. C: summary with all three counting units, exact denominators, and a plan-only scope note. Every panel is real data; no placeholder is needed.

This is sufficient for a manuscript claim limited to selected plan consistency. A sequence edit-distance panel would require repeated complete design runs with retained sequences; existing ISM seed-diversity figures cannot answer that question. Generalization beyond the three prompts, current models, end-to-end tool behavior, or accuracy requires new evaluation. The excluded numerical and free-text decisions should remain explicit in the final caption. The data describe plans with legacy model and site vocabulary, without any reporter assay or expression predictions; no scaffold-performance label belongs on this plot.

Validation: all 300 selected decisions agree across frozen CSV and JSON; both summaries match scratch byte-for-byte; expected per-model counts are asserted; all 60 raw runs record zero tool calls; rendered PNG inspected for readability; PDF uses embedded TrueType text and SVG retains editable text.
