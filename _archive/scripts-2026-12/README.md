# Archived scripts, 2026-12 (repository audit)

The 2026-12 repository audit found these scripts broken, tied to one local setup, or written for a single finished task. They stay here as a record and are not part of the reproduction pipeline.

| Item | Why archived |
|------|--------------|
| `evaluation/plot_eval_results.py` | It is not the publication renderer; `scripts/visualization/publication/plot_si7_plan_quality.py` draws that figure. |
| `evaluation/run_eye_enhancer_analysis.py` | It cannot run: it imports `print_sanity_report`, which `sanity_checks.py` does not define, and its input directory is not tracked. |
| `ledidi_fix/` | One-off probe and verification scripts for the merged Ledidi unchanged-input fix (#517); the submit scripts point at a private worktree. |
| `maintenance/prune_worktrees.sh` | It works only on one local worktree layout and hard-codes about 70 worktree names. |
| `visualization/plot_three_way_trajectory_comparison.py` | It reads untracked CSVs, computes the repository root one level too shallow and prints fixed conclusions. |
| `visualization/plot_all_trajectories.py` | It computes the repository root one level too shallow and reads untracked inputs. |
| `visualization/cluster_gene_expression_tracks.py` | It is a near-copy of `scripts/visualization/cluster_gene_expression.py` that skips the per-cell-type aggregation, and it reads untracked inputs. |
| `visualization/plot_muscle_gene_heatmaps.py` | It reads untracked inputs under `results/`. |
| `visualization/visualize_myf5_olfactory_bias.py` | It reads untracked inputs under `results/`. |
| `visualization/publication/` | `_common.py` resolved `RESULTS_DIR` to `scripts/results` at its original path, and the four plot scripts that read from it (`plot_celltype_diagnosis.py`, `plot_pareto_frontier.py`, `plot_radar_comparison.py`, `plot_trajectory_all_objectives.py`) read untracked inputs there. `plot_objective_schematics.py` reads no input and is archived with the set; `plot_radar_comparison.py` also plots a hard-coded "stability" axis. |
