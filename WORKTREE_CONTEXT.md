# Worktree: test-agent

## Focus
Testing the Agent's behavior and logging results

## Key Files (ONLY modify these)
- `tests/` - Agent-focused unit and integration tests
- `results/agent-test-V*/` - Agent test output analysis
- New: Agent behavior test harness
- New: Chain-of-thought validation scripts

## Goals
- Test that agents select correct tools for given prompts
- Validate chain-of-thought reasoning quality
- Log and compare agent decisions across runs
- Regression tests for prompt changes (detects reasoning drift)
- Capture and validate SLURM job outputs from agent runs

## Out of Scope (modify in other worktrees)
- `src/agenticcre/planning/`, `src/agenticcre/agents/` → use **reasoning-improve** worktree
- `src/agenticcre/tools/`, `src/agenticcre/sdk/tools/` → use **tools-expand** worktree
- `src/agenticcre/design/` → use **loss-functions** worktree
- `src/agenticcre/data/`, `src/agenticcre/similarity/` → use **data-pipeline** worktree
- `scripts/analyze_*`, `scripts/plot_*`, `reports/` → use **evaluation-analysis** worktree

## Development Notes
- Agent testing is behavioral - validates the reasoning system works as designed
- Independent from tool implementation or data pipelines
- Use `tests/test_reasoning.py` as reference for reasoning infrastructure tests
- File-based logging creates session directories under `logs/session_YYYYMMDD_HHMMSS_{id}/`

## Merge Strategy
This worktree can be merged to main independently. No dependencies on other worktrees.
To pick up changes from other worktrees after they merge: `git rebase main`
