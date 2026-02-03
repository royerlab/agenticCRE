# Worktree: tools-expand

## Focus
Adding new tools, models, and skills to the toolkit

## Key Files (ONLY modify these)
- `src/agenticcre/tools/` - New tool implementations
- `src/agenticcre/tools/tool_discovery.py` - Registry expansion
- `src/agenticcre/sdk/tools/` - SDK tool wrappers
- `src/agenticcre/skills/` - Claude Code slash commands

## Candidates for New Tools
- Motif detection (TF-MoDISco, FIMO integration)
- Model checkpoint management (Decima, gReLU variants)
- Sequence analysis tools (GC content, repeat detection)
- Database integrations (ENCODE, Ensembl)
- Validation tools (structure prediction, thermodynamics)

## Out of Scope (modify in other worktrees)
- `src/agenticcre/planning/`, `src/agenticcre/agents/` → use **reasoning-improve** worktree
- `tests/` → use **test-agent** worktree
- `src/agenticcre/design/` → use **loss-functions** worktree
- `src/agenticcre/data/`, `src/agenticcre/similarity/` → use **data-pipeline** worktree
- `scripts/analyze_*`, `scripts/plot_*`, `reports/` → use **evaluation-analysis** worktree

## Development Notes
- Tool additions are additive and testable in isolation
- Low coupling with reasoning changes
- Register new tools in `tool_discovery.py` for agent discovery
- Follow existing tool patterns for consistency

## Merge Strategy
This worktree can be merged to main independently. No dependencies on other worktrees.
To pick up changes from other worktrees after they merge: `git rebase main`
