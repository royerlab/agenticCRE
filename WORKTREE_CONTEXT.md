# Worktree: evaluation-analysis

## Focus
Evaluation metrics, comparative analysis, and visualization

## Key Files (ONLY modify these)
- `scripts/compute_specificity_metrics.py`
- `scripts/analyze_simple_vs_weighted.py`
- `scripts/plot_trajectory_comparison.py`
- `reports/` - Analysis output templates

## Goals
- Standardize evaluation metrics
- Automate comparative analysis (simple vs weighted)
- Improve visualization consistency
- Generate reproducible analysis reports

## Out of Scope (modify in other worktrees)
- `src/agenticcre/planning/`, `src/agenticcre/agents/` → use **reasoning-improve** worktree
- `src/agenticcre/tools/`, `src/agenticcre/sdk/tools/` → use **tools-expand** worktree
- `tests/` → use **test-agent** worktree
- `src/agenticcre/design/` → use **loss-functions** worktree
- `src/agenticcre/data/`, `src/agenticcre/similarity/` → use **data-pipeline** worktree

## Development Notes
- Analysis scripts evolve independently of core design code
- Can iterate on visualizations without touching agents/tools
- Results from `results/agent-test-V*/` are primary analysis targets

## Merge Strategy
This worktree can be merged to main independently. No dependencies on other worktrees.
To pick up changes from other worktrees after they merge: `git rebase main`
