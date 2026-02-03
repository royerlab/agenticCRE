# Worktree: reasoning-improve

## Focus
Refactoring TaskPlanner prompts for better chain-of-thought reasoning

## Key Files (ONLY modify these)
- `src/agenticcre/planning/task_planner.py` - **Primary focus** - Goal parsing and task decomposition prompts
- `src/agenticcre/agents/base_agent.py` - Agent reasoning prompts (secondary)
- `src/agenticcre/agents/meta_agent.py` - Orchestration prompts (secondary)

## Current Goals
1. **Refactor goal parsing prompt** (lines 169-196 in task_planner.py)
   - Improve extraction accuracy for target_celltype, timepoint, offtargets
   - Add domain-specific hints for zebrafish development stages
   - Handle ambiguous inputs more gracefully

2. **Refactor task decomposition prompt** (lines 259-301)
   - Remove hard-coded subtask sequences
   - Add tool capability descriptions to enable dynamic selection
   - Improve reasoning trace quality

3. **Refactor replanning prompt** (lines 338-427)
   - Better failure analysis
   - More creative alternative strategies

## Out of Scope (modify in other worktrees)
- `src/agenticcre/tools/` → use **tools-expand** worktree
- `tests/` → use **test-agent** worktree
- `src/agenticcre/design/` → use **loss-functions** worktree
- `src/agenticcre/data/`, `src/agenticcre/similarity/` → use **data-pipeline** worktree
- `scripts/analyze_*`, `scripts/plot_*`, `reports/` → use **evaluation-analysis** worktree

## Development Notes
- Pattern matching in `select_agent_for_task()` is order-sensitive - check validation patterns before design patterns
- ReasoningParser uses regex to extract `[REASONING]`, `[TOOL SELECTION]`, `[EXPECTED]`, `[DEVIATION]` blocks
- Prompt changes affect all task execution - requires careful A/B testing against known-good outputs

## Merge Strategy
This worktree can be merged to main independently. No dependencies on other worktrees.
To pick up changes from other worktrees after they merge: `git rebase main`
