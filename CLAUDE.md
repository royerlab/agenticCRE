# AgenticCRE Development Context

This file provides context for AI assistants working on this codebase.

## Project Overview

AgenticCRE is an agentic toolkit for cis-regulatory element (CRE) design using Claude AI. It provides:
- **SDK** (`src/agenticcre/sdk/`): Python client for programmatic access
- **Skills** (`src/agenticcre/skills/`): Claude Code slash commands for interactive use
- **Tools**: Decima predictions, motif analysis, sequence optimization

## Key Architecture

```
src/agenticcre/
├── sdk/
│   ├── client.py          # AgenticCREClient - main entry point
│   ├── result.py          # DesignResult, ReasoningStep, ReasoningTrace
│   ├── prompts.py         # System prompts, decision trees, guardrails
│   ├── agent_definitions.py  # Agent configs, coordination patterns
│   └── tools/             # Tool implementations
└── skills/                # Claude Code skills (slash commands)
```

## Environment Setup

```bash
module load anaconda
module load data.science
conda activate gReLu
```

## Reference Data Paths

**Zebrafish Genome (GRCz11):**
```
Base: /hpc/reference/sequencing_alignment/alignment_references/zebrafish_genome_GRCz11/
├── genes/genes.gtf.gz    # Gene annotations (Ensembl)
├── fasta/genome.fa       # Genome sequence (with .fai index)
└── reference.json        # Metadata
```

**DanioDecima Model Checkpoint:**
```
/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0
```

## Running Tests

Multi-level testing framework with mock infrastructure:

```bash
# Fast feedback loop (< 1 sec) - during development
TEST_MODE=fast pytest tests/unit -x -q

# Before committing (< 2 min)
pytest tests/ -m "not e2e and not slow" -v

# Full E2E on GPU (submit as SLURM job)
sbatch tests/run_e2e_slurm.sh
```

Test modes (set via `TEST_MODE` env var):
- **fast**: Mock everything (default)
- **standard**: Mock GPU tools only, run real CPU tools
- **full**: Run everything real (requires GPU + API key)

See `tests/README.md` for full documentation.

---

## Current Focus (Jan 2025)

### Recently Completed: Orchestration Improvements

Implemented guided autonomy, better tool selection, and transparent reasoning for reproducibility and paper-ready audit trails.

**Documentation**: `docs/design/ORCHESTRATION_IMPLEMENTATION.md`

**Key additions**:
- `ReasoningStep` / `ReasoningTrace` dataclasses in `result.py`
- `ToolCallHooks`, `ReasoningParser`, `ReasoningLogger` in `client.py`
- Tool selection decision tree and deviation guardrails in `prompts.py`
- Coordination patterns (`should_delegate`, `select_agent_for_task`) in `agent_definitions.py`
- Comprehensive test suite in `tests/test_reasoning.py`

### Recently Completed: Architecture Analysis (Jan 2025)

Compared agenticCRE with protein-design-skills framework to identify improvement opportunities.

**Documentation**:
- `docs/claude-designs-proteins-agent-architecture.md` - Comprehensive architecture comparison
- `docs/P0_improvelment_plan_claude_designs_proteins.md` - Prioritized improvement roadmap

**Key insights**:
- protein-design-skills uses documentation-driven orchestration (no central agent code)
- agenticCRE has stronger reasoning infrastructure (ReasoningTrace, hooks) but lacks domain-specific QC intelligence
- Priority gaps identified: QC framework, sample outputs in skills, cross-skill references
- Campaign health assessment deferred to production phase

### Priority Tasks (P0)

1. **Comprehensive QC Framework** - Create `src/agenticcre/sdk/qc.py` with composite scoring for CRE designs (expression, specificity, motif preservation, synthesis complexity)
2. **Add Sample Outputs to Skills** - Enhance all SKILL.md files with example outputs and interpretation guides
3. **Cross-Skill References** - Add `related_skills` and `next_steps` to SKILL.md frontmatter for workflow awareness
4. **Wire hooks into design() loop** - Infrastructure exists but needs integration in the main agent loop

### Next Up (P1)

1. **Integration tests for ReasoningParser** - Test with actual Claude responses, not just synthetic examples
2. **End-to-end reasoning trace test** - Run full design workflow and verify reasoning trace captures all steps
3. **Create qc-evaluate skill** - Expose QC framework to Claude for interactive use
4. **Interactive deviation approval** - Pause for user confirmation on high-risk deviations
5. **Real-time CSV writing for optimization** - Update `optimization_history_*.csv` incrementally during each iteration instead of writing at the end. Enables quicker debugging when optimization isn't proceeding as planned. Affects: `zebrafish_decima_tools.py:optimize_sequence()`, `decima_tools.py`, `similarity_optimize_tools.py`, `multi_init_tools.py`
6. **Integrate MultiTissueLoss into decima_optimize** - Current `optimize_sequence()` uses simple `target_mean - background_mean` which allows both to increase together. Wire in `MultiTissueLoss` from `src/agenticcre/design/multi_tissue_loss.py` to enable: (1) weighted target tissues, (2) tunable `lambda_offtarget` for stronger background suppression, (3) `similarity_weighted` mode for penalizing similar off-target tissues. See `docs/ISM_caveats.md` for detailed diagnosis.
7. **Claude Agent SDK Migration** - Evaluate hybrid approach: keep current `AgenticCREClient` for SLURM routing and reasoning capture, add Agent SDK for parallel subagent execution and MCP ecosystem access. Branch: `claude-agent-sdk`, worktree: `agenticCRE-sdk-migrate`. See `docs/architecture/migration_to_agent_sdk.md` for full analysis.

### Key Files to Know

| File | Purpose |
|------|---------|
| `src/agenticcre/sdk/result.py` | ReasoningStep, ReasoningTrace, TaskCategory, Confidence enums |
| `src/agenticcre/sdk/client.py` | ToolCallHooks, ReasoningParser, ReasoningLogger |
| `src/agenticcre/sdk/prompts.py` | TOOL_SELECTION_DECISION_TREE, REASONING_REQUIREMENTS |
| `src/agenticcre/sdk/agent_definitions.py` | should_delegate(), select_agent_for_task(), create_handoff() |
| `tests/test_reasoning.py` | Comprehensive test suite for reasoning infrastructure |
| `docs/claude-designs-proteins-agent-architecture.md` | Architecture comparison with protein-design-skills |
| `docs/P0_improvelment_plan_claude_designs_proteins.md` | P0 improvement roadmap (QC, skills, cross-refs) |
| `docs/architecture/migration_to_agent_sdk.md` | Claude Agent SDK migration analysis and plan |

### Development Notes

- Pattern matching in `select_agent_for_task()` is order-sensitive - check validation patterns before design patterns
- ReasoningParser uses regex to extract `[REASONING]`, `[TOOL SELECTION]`, `[EXPECTED]`, `[DEVIATION]` blocks
- File-based logging creates session directories under `logs/session_YYYYMMDD_HHMMSS_{id}/`

---

## Session Learnings (Jan 2025)

### 1. Genomepy Cache Directory
Create per-run cache directories to avoid corruption:
```
/hpc/mydata/yang-joon.kim/cache/genomepy/{run_id}/
```
Each optimization run should use its own subdirectory.

### 2. API Timeout for Long Tools
Set `max_tool_time=600` in `AgenticCREClient`. Tools like `decima_optimize` (100 iterations) can take 10+ minutes.

### 3. SLURM Time Limits
Agentic runs need **6+ hours** (not 2). The agent may try multiple tools, retry with different parameters, and run multiple optimization cycles.

### 4. Optimization History Logging
All optimization tools auto-generate CSV logs (`optimization_history_{tool}_{celltype}_{timestamp}.csv`). Always log intermediate results - essential for debugging and trajectory analysis.

---

## Git Worktree Workflow

This project uses git worktrees for parallel development on multiple branches.

### Branch Update Strategy

**Don't rebase constantly** - only rebase a feature branch when:
- You're about to open a PR
- You need changes from `main` (new features, bug fixes)
- There are conflicts you want to resolve early

```bash
# In your feature branch worktree
git fetch origin
git rebase origin/main
```

### Keeping Worktrees in Sync

```bash
# In main worktree - update regularly
cd /path/to/main-worktree
git pull origin main

# In feature worktrees - only update when needed
cd /path/to/feature-worktree
git fetch origin
# Check how far behind you are:
git log --oneline HEAD..origin/main
# Rebase only if needed:
git rebase origin/main
```

### Best Practices

- **Main worktree**: Pull frequently (stays current)
- **Feature worktrees**: Fetch often, rebase only before PR or when needed
- **Don't** rebase after every PR merge (too much churn)
- **Don't** merge `main` into feature branches (creates messy history)

### After PR is Merged

```bash
# Option 1: Remove worktree if done
git worktree remove /path/to/feature-worktree

# Option 2: Rebase to continue work on that branch
cd /path/to/feature-worktree
git fetch origin
git rebase origin/main
```

### Claude's Role

When working in a feature branch worktree, Claude should:
1. Check if branch is significantly behind `main` before major work
2. Suggest rebasing if there might be conflicts with recent `main` changes
3. Before creating a PR, remind to rebase onto `origin/main`
