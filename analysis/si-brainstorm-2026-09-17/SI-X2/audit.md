# SI-X2 asset audit — 2026-09-17

Status: **REAL_DATA**, assembled as a new three-panel **PRELIMINARY** discussion draft. No GPU work or new experiments. No synthetic observations.

## Scope and availability

Audited the local `agenticCRE-full-exec-benchmark`, `agenticCRE-faithfulness`, and `agenticCRE-no-harness-baseline` archives under `/hpc/projects/data.science/yangjoon.kim/github_repos/`. The latter two contain additional early/delegation/trace attempts, not new replicates of the selected full_exec3 pair. Absence statements below apply to these inspected archives, not an exhaustive cluster search.

- Raw/consolidated source **available**: `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-full-exec-benchmark/results/no-harness/faithfulness_consolidated.csv` (3,345 bytes; five rows). It is untracked and ignored via `.gitignore:5:results/` in its source worktree.
- Per-condition `design_result.json` and `faithfulness.json` **available** at `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-full-exec-benchmark/results/no-harness/full_exec3/claude-opus-4-8__{baseline,harness}/`. Source design files are untracked and ignored under `results/`.
- Selected harness trajectory **available**: `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-full-exec-benchmark/results/no-harness/full_exec3/claude-opus-4-8__harness/session_20260610_004514_215d4d04/ism_ws_myog_distal_22611.csv` (20 trajectory rows, rounds 1–20). Its final target/background/specificity reproduce the harvested JSON values to <1e-10.
- Baseline session final text **available**: `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-full-exec-benchmark/results/no-harness/full_exec3/claude-opus-4-8__baseline/session_20260610_004513_efa0d8ea/final_text.md`.
- Source code **tracked/available**: `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-full-exec-benchmark/scripts/no-harness-benchmark/score_faithfulness.py` and `compare_2a2b.py`.
- Historical report **tracked/available**: `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-full-exec-benchmark/docs/research/no-harness-2a2b-2026-06.md`. It carries stronger interpretations than this draft and is frozen solely as historical context.
- Existing figure panels: no PDF or PNG under the full-exec worktree's `results/no-harness/`. A fresh data-driven compositor is supplied here as `build.py`.
- Completed replacement: `results/no-harness/full_exec4/` is absent in the inspected full-exec archive. The historical report describes it as a future run.

## Data selection and evidence boundaries

The consolidated CSV repeats the same arm identifiers across earlier attempts. Selecting by run_id alone would mix runs. The full_exec3 baseline matches **physical CSV line 4** (data row 3) and the harness matches **physical CSV line 5** (data row 4), uniquely matched using harness status, scorer flags, n_actual, and n_intended_strict against each condition's `faithfulness.json`. `data/pilot_selection.json` records this mapping; `build.py` validates the mapping before plotting. The first, second and fifth data rows are other attempts and are excluded.

Harness `design_result.json` explicitly states `success=false`, `completed_full_run=false`, `harvested_from_csv_after_timeout=true`, and `agent_completed_synthesis=false`. It holds T=2.4142675 and B=0.3590547 from the best harvested seed. The baseline `success=true` and scorer `completed_run=true`; its T=0.456075519323349 and B=0.21633325517177582. The baseline metadata duration is 3,610,310 ms (~60.2 min). Harness six-hour termination is documented both in its design metadata and the historical report.

`compare_2a2b.py` still assigns `completed_design = bool(seq)` in `_quality`, incorrectly reporting a design as complete for the timed-out harness because a harvested sequence exists. **Neither comparison_2a2b.json nor its markdown is figure input.** This task did not modify shared source code.

The CSV contains a harness precision of 1.0 but also `faithfulness_scorable=False`. It is suppressed. The baseline precision/recall/F1 are preserved scorer outputs, not a newly validated LLM-grounding measure. Higher or lower endpoint predictions do not resolve the asymmetric selection and completion processes. No fold-change headline, significance test, confidence interval, biological replicate claim, or cross-scaffold comparison is made.

Scaffold classification remains **legacy by date; cargo unverified**. The old report explicitly assumes equal EBFP-default cargo. That assumption is not promoted to a verified fact here. The stored model identifier is preserved as a string without external model identity verification.

## Frozen materials and reproducibility

`data/source_manifest.json` gives each exact source path, source tracked status, original bytes, SHA-256, and local frozen counterpart. Full design/scorer JSONs, the consolidated CSV, the selected trajectory, and the historical report are frozen; the render is independent of the sibling worktree thereafter. These new assets are not committed by this task.

Run `python build.py` with Python, Matplotlib and its dependencies; the checked environment used `/home/yang-joon.kim/.conda/envs/gReLu/bin/python`. Outputs: `SI-X2.pdf`, `SI-X2.png`, `SI-X2.svg`. PDF keeps editable text, SVG keeps text objects. `build.py` asserts score/scorer consistency and validates harvested endpoint values against the trajectory. The rendered figure was visually inspected; label spacing was refined afterward.

## Remaining scientific work

A publication claim of harness improvement requires replicated, matched-budget completed runs with predefined endpoint selection. Faithfulness needs comparable final reports, including explicit handling of noncompletion. Re-verify reporter scaffold/cargo and pin the scorer version for any future quantitative comparison. These are new-experiment/scientific-design gaps, not figure-layout blockers.
