# Git Worktree Status Report

**Generated**: 2026-03-04 12:55
**Main branch**: `main` @ `acbb232`
**Total worktrees**: 12 (1 main + 11 feature)

---

## Executive Summary

11 feature worktrees across the project. **4 actively developed** (`sdk-migrate`, `obj-functions`, `design-seq-examples`, `daniodecima-reproduce`), **1 open PR** (#26 sdk-migrate). **5 worktrees can be cleaned up** (merged, no unique commits). 2 worktrees have dirty files needing review.

## Worktree Status Table

| Worktree | Branch | Behind | Ahead | Dirty | PR | Status | Last Activity |
|----------|--------|--------|-------|-------|----|--------|---------------|
| `sdk-migrate` | `claude-agent-sdk` | 9 | 4 | clean | #26 open | **Active** | 16 min ago |
| `obj-functions` | `obj-functions` | **14** | 2 | clean | #25 merged | **Active** | just now |
| `design-seq-examples` | `design-seq-examples` | 8 | 2 | clean | #23 merged | **Active** | 2 hours ago |
| `evaluation-analysis` | `evaluation-analysis` | **16** | 0 | clean | #20 merged | Active (merged) | 3 days ago |
| `reasoning-improve` | `reasoning-improve` | **31** | 0 | clean | #21 merged | Active (merged) | 3 days ago |
| `seed-exploration` | `seed-seq-init` | **23** | 0 | 1 file | #18 merged | Recent (merged, dirty) | 5 days ago |
| `daniodecima-reproduce` | `daniodecima-reproduce` | **42** | 0 | clean | — | Idle (needs rebase) | 9 days ago |
| `CODA-model` | `CODA-model` | **69** | 0 | 4 files | #11 merged | Stale (merged, dirty, needs rebase) | 2 weeks ago |
| `data-pipeline` | `data-pipeline` | **105** | 2 | clean | — | Stale (needs rebase) | 3 weeks ago |
| `test-agent` | `manual-run` | **91** | 1 | clean | #5 merged | Stale (merged, needs rebase) | 3 weeks ago |
| `tools-expand` | `tools-expand` | **101** | 0 | clean | #7 merged | Stale (merged, needs rebase) | 3 weeks ago |

---

## Attention Needed

### Dirty worktrees (uncommitted changes)
- **`CODA-model`** — 4 uncommitted files. Branch also 69 commits behind main.
- **`seed-exploration`** — 1 uncommitted file. Branch 23 behind main.

### Far behind main (>20 commits) — rebase before resuming
- **`data-pipeline`** — 105 behind (stale, 3 weeks)
- **`tools-expand`** — 101 behind (stale, 3 weeks)
- **`test-agent`** — 91 behind (stale, 3 weeks)
- **`CODA-model`** — 69 behind (stale, 2 weeks)
- **`daniodecima-reproduce`** — 42 behind (idle, 9 days)
- **`reasoning-improve`** — 31 behind
- **`seed-exploration`** — 23 behind

### Merged branches (can be cleaned up)
- **`reasoning-improve`** — PR #21 merged, 0 ahead. Safe to remove.
- **`evaluation-analysis`** — PR #20 merged, 0 ahead. Safe to remove.
- **`tools-expand`** — PR #7 merged, 0 ahead. Safe to remove.
- **`CODA-model`** — PR #11 merged, 0 ahead. Review dirty files first.
- **`seed-exploration`** — PR #18 merged, 0 ahead. Review 1 dirty file first.
- **`test-agent`** — PR #5 merged, 1 ahead (just a context doc). Likely safe to remove.

---

## Per-Worktree Details

#### `agenticCRE-sdk-migrate` — branch: `claude-agent-sdk`

**Status**: Clean | Behind main by 9 | Ahead by 4
**PR**: **#26 OPEN** — "Migrate from custom agent loop to Claude Agent SDK"
**Last 3 commits**:
- `aae4e47` docs: update CLAUDE.md, README, add demo and diagnostic scripts
- `2feb064` feat(api): update public API and retire old infrastructure
- `d3edd99` feat(agent): implement AgenticCREAgent with SDK hooks and specialist agents
**Purpose**: Major migration from custom agent loop to Claude Agent SDK
**Recommendation**: **Active, PR open.** Rebase onto main before merge review.

---

#### `agenticCRE-obj-functions` — branch: `obj-functions`

**Status**: Clean | Behind main by 14 | Ahead by 2
**PR**: #25 merged (2026-03-04) — "docs: update CLAUDE.md with benchmark context and priorities"
**Last 3 commits**:
- `59c1a02` feat(plotting): add 6 publication figure scripts for MHB benchmark
- `31d061c` feat(plotting): add shared infrastructure for publication figures
- `3d88049` docs: update CLAUDE.md with objective function benchmark context
**Purpose**: Objective function variants and publication figures for MHB benchmark
**Recommendation**: **Active** (committed just now). 2 new commits ahead — needs a new PR for the plotting scripts.

---

#### `agenticCRE-design-seq-examples` — branch: `design-seq-examples`

**Status**: Clean | Behind main by 8 | Ahead by 2
**PR**: #23 merged (2026-03-03) — "feat(tbxta): exploration notebook and design reasoning"
**Last 3 commits**:
- `88b534a` feat(tbxta): add Seed generation, design notebook, and motif analysis
- `f74fa22` feat(tbxta): add exploration notebook, knowledge doc, and design reasoning
- `416da3f` feat(utils): add reusable gene exploration utility module
**Purpose**: Gene-specific design examples (tbxta), with notebooks and motif analysis
**Recommendation**: **Active** (2 hours ago). 2 commits ahead — ready for a new PR. Rebase onto main first.

---

#### `agenticCRE-evaluation-analysis` — branch: `evaluation-analysis`

**Status**: Clean | Behind main by 16 | Ahead by 0
**PR**: #20 merged (2026-03-02) — "feat(evaluation): add motif-to-celltype evaluation pipeline"
**Last 3 commits**:
- `baa4fff` feat(evaluation): add simplified motif-to-celltype evaluation pipeline
- `db615fc` chore: add docs/weekly/ to gitignore
- `9398516` Merge pull request #19 from royerlab/obj-functions
**Purpose**: Evaluation analysis — motif-to-celltype evaluation pipeline
**Recommendation**: All PRs merged, 0 ahead. **Safe to remove.**

---

#### `agenticCRE-reasoning-improve` — branch: `reasoning-improve`

**Status**: Clean | Behind main by 31 | Ahead by 0
**PR**: #21 merged (2026-03-02) — "refactor: tiered reasoning"
**Last 3 commits**:
- `23517c5` test(reasoning): add tiered reasoning and prompt assembly tests
- `fdb6b24` feat(reasoning): add tiered parsing and risk_tier to ReasoningStep
- `ebeb32d` refactor(prompts): replace rigid reasoning blocks with tiered system
**Purpose**: Reasoning infrastructure improvements (tiered parsing, prompt assembly)
**Recommendation**: All PRs merged, 0 ahead. **Safe to remove.**

---

#### `agenticCRE-seed-exploration` — branch: `seed-seq-init`

**Status**: Dirty (1 file) | Behind main by 23 | Ahead by 0
**PR**: #18 merged (2026-02-28) — "Seed sequence exploration"
**Last 3 commits**:
- `0da41a1` feat(seed-exploration): parameterize scripts, add adaxial cell + MHB extended seeds
- `f4544e9` docs: add seed sequence exploration design doc
- `7344ea6` feat(seed-exploration): add endogenous sequences for MHB marker genes
**Purpose**: Seed sequence initialization exploration (MHB + adaxial cell experiments)
**Recommendation**: PR merged, 0 ahead. Review 1 dirty file, then safe to remove.

---

#### `agenticCRE-daniodecima-reproduce` — branch: `daniodecima-reproduce`

**Status**: Clean | Behind main by 42 | Ahead by 0
**PR**: None
**Last 3 commits**:
- `d013024` fix(tests): resolve 10 pre-existing test failures
- `0429e95` chore: update default model to claude-opus-4-6
- `f203856` Merge pull request #13 from royerlab/reasoning-improve
**Purpose**: Reproducing DanioDecima model results (zebrafish)
**Recommendation**: Idle but likely still needed for ongoing exploration. Rebase before resuming work.

---

#### `agenticCRE-CODA-model` — branch: `CODA-model`

**Status**: Dirty (4 files) | Behind main by 69 | Ahead by 0
**PR**: #11 merged (2026-02-18) — "fix(scripts): correct cell type mappings in cross-species transfer test"
**Last 3 commits**:
- `0026fe0` fix(scripts): correct cell type mappings in cross-species transfer test
- `8e91ac6` fix(coda): resolve PyTorch 2.6+ and FlankBuilder compatibility issues
- `43af20b` fix(coda): validate params before model loading, fix test assertions
**Purpose**: CODA/Malinois human MPRA model integration — cross-species transfer testing
**Recommendation**: All PRs merged. Review 4 dirty files, then remove worktree.

---

#### `agenticCRE-data-pipeline` — branch: `data-pipeline`

**Status**: Clean | Behind main by 105 | Ahead by 2
**PR**: None
**Last 3 commits**:
- `7919fe6` chore: stop tracking WORKTREE_CONTEXT.md
- `95777bb` docs: add worktree context file for data-pipeline branch
- `c6a8f41` chore: add WORKTREE_CONTEXT.md to .gitignore
**Purpose**: Data pipeline infrastructure (early-stage — only context docs committed)
**Recommendation**: Very stale (3 weeks, 105 behind). 2 ahead commits are housekeeping only. Remove unless work is planned.

---

#### `agenticCRE-test-agent` — branch: `manual-run`

**Status**: Clean | Behind main by 91 | Ahead by 1
**PR**: #5 merged (2026-02-10) — "docs: add git worktree workflow"
**Last 3 commits**:
- `e6b7742` docs: add worktree context file for manual-run branch
- `db7144f` Merge pull request #5 from royerlab/test-agent
- `8c02eae` docs: add git worktree workflow and update testing docs
**Purpose**: Test agent and manual run experiments (early-stage testing infrastructure)
**Recommendation**: Very stale (3 weeks), 91 behind. All PRs merged. **Safe to remove.**

---

#### `agenticCRE-tools-expand` — branch: `tools-expand`

**Status**: Clean | Behind main by 101 | Ahead by 0
**PR**: #7 merged (2026-02-12) — "feat(tools): add Ledidi gradient-based sequence editing"
**Last 3 commits**:
- `caa6451` fix(ledidi): attempt element-region-only edit penalty for Decima
- `fcfcec3` feat(tools): add Ledidi gradient-based sequence editing tools
- `da495db` chore: stop tracking WORKTREE_CONTEXT.md
**Purpose**: Tools expansion — Ledidi gradient-based sequence editing
**Recommendation**: Very stale (3 weeks), 101 behind, all merged. **Safe to remove.**

---

## Cleanup Suggestions

### Safe to remove immediately (clean, merged, 0 ahead)

```bash
git worktree remove /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-reasoning-improve
git worktree remove /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-tools-expand
git worktree remove /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-evaluation-analysis
```

### Review dirty files first, then remove

```bash
git -C /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-CODA-model status
git worktree remove /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-CODA-model

git -C /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration status
git worktree remove /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration
```

### Likely removable (stale, only housekeeping commits ahead)

```bash
git worktree remove /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-test-agent
git worktree remove /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-data-pipeline
```

### After removing worktrees, clean up branches

```bash
git branch -d reasoning-improve tools-expand evaluation-analysis CODA-model seed-seq-init manual-run data-pipeline
# Only if you also want to clean remote:
git push origin --delete reasoning-improve tools-expand manual-run data-pipeline
```

### Keep Active

| Worktree | Reason |
|----------|--------|
| `sdk-migrate` | Open PR #26, active migration |
| `obj-functions` | Active development, publication figures in progress |
| `design-seq-examples` | Active development (2h ago), new commits to PR |
| `daniodecima-reproduce` | Ongoing exploration work |
