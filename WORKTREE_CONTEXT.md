# Worktree: loss-functions

## Focus
Design objectives and loss function development

## Key Files (ONLY modify these)
- `src/agenticcre/design/simple_loss.py`
- `src/agenticcre/design/similarity_weighted_loss.py`
- `src/agenticcre/design/zebrafish_loss.py`
- New: Multi-objective loss functions, temporal dynamics

## Goals
- Experiment with different similarity weighting schemes (power functions)
- Develop multi-tissue targeting objectives
- Add temporal dynamics loss components
- Implement smoothness penalties for biological plausibility

## Out of Scope (modify in other worktrees)
- `src/agenticcre/planning/`, `src/agenticcre/agents/` → use **reasoning-improve** worktree
- `src/agenticcre/tools/`, `src/agenticcre/sdk/tools/` → use **tools-expand** worktree
- `tests/` → use **test-agent** worktree
- `src/agenticcre/data/`, `src/agenticcre/similarity/` → use **data-pipeline** worktree
- `scripts/analyze_*`, `scripts/plot_*`, `reports/` → use **evaluation-analysis** worktree

## Development Notes
- Loss function changes directly affect design outcomes
- Requires careful validation against biological expectations
- Isolating this allows A/B testing of approaches
- Consider testing with `results/agent-test-V*/` outputs

## Merge Strategy
This worktree can be merged to main independently. No dependencies on other worktrees.
To pick up changes from other worktrees after they merge: `git rebase main`
