# AgenticCRE Worktree / PR Status Audit

Generated: 2026-05-02 14:22

## Executive Summary

- Total worktrees: **13**.
- Open PRs: **1** (#101 `peaks-parts-list`).
- Attention flags: **3 dirty**, **11 >10 commits behind origin/main**, **8 branches with merged PR history**.

## Worktree Status Table

| Worktree | Branch | Behind | Ahead | Dirty | PR | Status | Last Activity |
|----------|--------|--------|-------|-------|----|--------|---------------|
| agenticCRE | `feat/agent-stream-repl-logdir` | **51** | 1 | 8 files | — | Active (dirty) (needs rebase) | 16 hours ago |
| agenticCRE-peaks-parts-list | `peaks-parts-list` | **51** | 1 | 6 files | #101 open | Active (dirty) (needs rebase) | 18 hours ago |
| agenticCRE-ISM-design-daniocell | `ISM-design-daniocell` | **51** | 13 | clean | — | Active (needs rebase) | 2 days ago |
| agenticCRE-census | `census-integration` | 7 | 0 | clean | #91 merged | Active (merged) | 2 days ago |
| agenticCRE-docs-update | `docs/mammalian-census-claude-md` | 8 | 0 | clean | #95 merged | Active (merged) | 25 hours ago |
| agenticCRE-census-de | `census-de-tools` | **50** | 1 | clean | #92 merged | Active (needs rebase) | 2 days ago |
| agenticCRE-eval-plan-quality | `eval-plan-quality` | **13** | 0 | clean | #89 merged | Active (merged) | 4 days ago |
| agenticCRE-support-mammalian | `support-mammalian` | **49** | 0 | clean | #90 merged | Recent (needs rebase) (merged) | 7 days ago |
| agenticCRE-auto-design | `wip/v9-archive` | **85** | 1 | clean | — | Idle (needs rebase) | 11 days ago |
| agenticCRE-polygraph | `polygraph` | **43** | 0 | clean | #88 merged | Idle (needs rebase) (merged) | 11 days ago |
| agenticCRE-design-seq-examples | `design-seq-examples` | **45** | 0 | clean | #86 merged | Stale (needs rebase) (merged) | 3 weeks ago |
| agenticCRE-seed-exploration | `seed-exploration-pareto` | **46** | 0 | clean | #87 merged | Stale (needs rebase) (merged) | 3 weeks ago |
| agenticCRE-spatialagent-inspired | `spatialagent-inspired` | **51** | 0 | 10 files | — | Stale (dirty) (needs rebase) | 3 weeks ago |

## Attention Needed

### Dirty worktrees
- `agenticCRE` (`feat/agent-stream-repl-logdir`): 8 files
- `agenticCRE-peaks-parts-list` (`peaks-parts-list`): 6 files
- `agenticCRE-spatialagent-inspired` (`spatialagent-inspired`): 10 files

### Worktrees >10 commits behind `origin/main`
- `agenticCRE` (`feat/agent-stream-repl-logdir`): behind 51, ahead 1
- `agenticCRE-ISM-design-daniocell` (`ISM-design-daniocell`): behind 51, ahead 13
- `agenticCRE-auto-design` (`wip/v9-archive`): behind 85, ahead 1
- `agenticCRE-census-de` (`census-de-tools`): behind 50, ahead 1
- `agenticCRE-design-seq-examples` (`design-seq-examples`): behind 45, ahead 0
- `agenticCRE-eval-plan-quality` (`eval-plan-quality`): behind 13, ahead 0
- `agenticCRE-peaks-parts-list` (`peaks-parts-list`): behind 51, ahead 1
- `agenticCRE-polygraph` (`polygraph`): behind 43, ahead 0
- `agenticCRE-seed-exploration` (`seed-exploration-pareto`): behind 46, ahead 0
- `agenticCRE-spatialagent-inspired` (`spatialagent-inspired`): behind 51, ahead 0
- `agenticCRE-support-mammalian` (`support-mammalian`): behind 49, ahead 0

### Open PRs
- PR #101 `peaks-parts-list` — docs: add handoff for marker-gene peak query utility (updated 2026-05-02T21:07:22Z)

## Per-Worktree Details

#### `agenticCRE` — branch: `feat/agent-stream-repl-logdir` (current working directory)

**Status**: 8 files | Behind main by 51 | Ahead by 1
**PR**: —
**Last 3 commits**:
- `49647f5` (HEAD -> feat/agent-stream-repl-logdir) feat: Claude-Code-like REPL + log-dir for `agenticcre stream`
- `dcabaee` (spatialagent-inspired, main) Merge pull request #83 from royerlab/polygraph
- `fd1ecc7` docs: add conceptual overview to polygraph design doc
**Purpose**: inferred from branch name/commits: feat/agent stream repl logdir.
**Recommendation**: inspect uncommitted changes before switching or rebasing; rebase onto `origin/main` before resuming development.

#### `agenticCRE-peaks-parts-list` — branch: `peaks-parts-list`

**Status**: 6 files | Behind main by 51 | Ahead by 1
**PR**: #101 open
**Last 3 commits**:
- `be1f22f` (HEAD -> peaks-parts-list, origin/peaks-parts-list) docs: add handoff for marker-gene peak query utility
- `dcabaee` (spatialagent-inspired, main) Merge pull request #83 from royerlab/polygraph
- `fd1ecc7` docs: add conceptual overview to polygraph design doc
**Purpose**: inferred from branch name/commits: peaks parts list.
**Recommendation**: inspect uncommitted changes before switching or rebasing; rebase onto `origin/main` before resuming development; review/merge or update open PR.

#### `agenticCRE-ISM-design-daniocell` — branch: `ISM-design-daniocell`

**Status**: clean | Behind main by 51 | Ahead by 13
**PR**: —
**Last 3 commits**:
- `d04a0b4` (HEAD -> ISM-design-daniocell) docs: add session wrap-up — ISM-design-daniocell (Apr 12-30)
- `a7c03c1` feat: add cross-model validation — 16 Zebrahub MHB designs through DanioCell
- `cfc2090` docs: add null baseline analysis and unified celltype×timepoint objective
**Purpose**: inferred from branch name/commits: ISM design daniocell.
**Recommendation**: rebase onto `origin/main` before resuming development.

#### `agenticCRE-census` — branch: `census-integration`

**Status**: clean | Behind main by 7 | Ahead by 0
**PR**: #91 merged
**Last 3 commits**:
- `998a2e8` (HEAD -> census-integration) Merge origin/main into census-integration
- `401b621` (census-de-tools-v2) feat(census): add census_browse for human + mouse celltype/tissue discovery
- `fb6d3f3` Merge pull request #90 from royerlab/support-mammalian
**Purpose**: inferred from branch name/commits: census integration.
**Recommendation**: merged branch; can be archived/removed if no local-only files are needed.

#### `agenticCRE-docs-update` — branch: `docs/mammalian-census-claude-md`

**Status**: clean | Behind main by 8 | Ahead by 0
**PR**: #95 merged
**Last 3 commits**:
- `77c8d2c` (HEAD -> docs/mammalian-census-claude-md, origin/docs/mammalian-census-claude-md) docs(CLAUDE.md): document gReLU + Census integrations and mammalian sites
- `fb6d3f3` Merge pull request #90 from royerlab/support-mammalian
- `970a37a` Merge pull request #89 from royerlab/eval-plan-quality
**Purpose**: inferred from branch name/commits: docs/mammalian census claude md.
**Recommendation**: merged branch; can be archived/removed if no local-only files are needed.

#### `agenticCRE-census-de` — branch: `census-de-tools`

**Status**: clean | Behind main by 50 | Ahead by 1
**PR**: #92 merged
**Last 3 commits**:
- `e8155ce` (HEAD -> census-de-tools) feat(census): add validate_expression + de_genes (Tools 2-3)
- `401b621` (census-de-tools-v2) feat(census): add census_browse for human + mouse celltype/tissue discovery
- `dcabaee` (spatialagent-inspired, main) Merge pull request #83 from royerlab/polygraph
**Purpose**: inferred from branch name/commits: census de tools.
**Recommendation**: rebase onto `origin/main` before resuming development.

#### `agenticCRE-eval-plan-quality` — branch: `eval-plan-quality`

**Status**: clean | Behind main by 13 | Ahead by 0
**PR**: #89 merged
**Last 3 commits**:
- `e012892` (HEAD -> eval-plan-quality, origin/eval-plan-quality) docs: rewrite scoring rubric v2 — 5 designed-for + 11 not-designed-for
- `10bd77d` fix: increase spacing to eliminate box/text overlaps in schematics
- `9c374c8` style: rewrite eval schematics with figure-style plugin
**Purpose**: inferred from branch name/commits: eval plan quality.
**Recommendation**: consider rebase before major work; merged branch; can be archived/removed if no local-only files are needed.

#### `agenticCRE-support-mammalian` — branch: `support-mammalian`

**Status**: clean | Behind main by 49 | Ahead by 0
**PR**: #90 merged
**Last 3 commits**:
- `32a0dab` (HEAD -> support-mammalian, origin/support-mammalian) feat(grelu): add human + mouse enhancer design via Borzoi / ATAC-CATlas / MPRA-Gosai
- `437cd6d` feat(construct): add AAVS1 + Rosa26 mammalian insertion sites
- `dcabaee` (spatialagent-inspired, main) Merge pull request #83 from royerlab/polygraph
**Purpose**: inferred from branch name/commits: support mammalian.
**Recommendation**: rebase onto `origin/main` before resuming development; merged branch; can be archived/removed if no local-only files are needed.

#### `agenticCRE-auto-design` — branch: `wip/v9-archive`

**Status**: clean | Behind main by 85 | Ahead by 1
**PR**: —
**Last 3 commits**:
- `8c967ae` (HEAD -> wip/v9-archive, origin/wip/v9-archive) wip: archive V9 Phase 1/2 results (parked, did not beat V8)
- `1792d4d` (auto-design) feat: ISM→AdaLead benchmark — 80-seed Pareto experiments (negative result)
- `166cbc9` feat: ISM→AdaLead benchmark — 8-seed MHB experiment (negative result)
**Purpose**: inferred from branch name/commits: wip/v9 archive.
**Recommendation**: rebase onto `origin/main` before resuming development.

#### `agenticCRE-polygraph` — branch: `polygraph`

**Status**: clean | Behind main by 43 | Ahead by 0
**PR**: #88 merged
**Last 3 commits**:
- `1229186` (HEAD -> polygraph, origin/polygraph) docs: add agent eval framework design and paper gap analysis
- `a506eb7` docs: add key learnings summary and updated architecture to design doc
- `3482c3e` docs: add rigorous statistical validation of reference set comparison
**Purpose**: inferred from branch name/commits: polygraph.
**Recommendation**: rebase onto `origin/main` before resuming development; merged branch; can be archived/removed if no local-only files are needed.

#### `agenticCRE-design-seq-examples` — branch: `design-seq-examples`

**Status**: clean | Behind main by 45 | Ahead by 0
**PR**: #86 merged
**Last 3 commits**:
- `eb94cec` (HEAD -> design-seq-examples, origin/design-seq-examples) fix(drl): use repo-relative FASTA path and gitignore generated outputs
- `90ad1e2` fix(drl): use absolute path for FASTA in tiling notebook
- `aa7e7b2` fix(drl): use --set-kernel python3 for jupytext execution
**Purpose**: inferred from branch name/commits: design seq examples.
**Recommendation**: rebase onto `origin/main` before resuming development; merged branch; can be archived/removed if no local-only files are needed.

#### `agenticCRE-seed-exploration` — branch: `seed-exploration-pareto`

**Status**: clean | Behind main by 46 | Ahead by 0
**PR**: #87 merged
**Last 3 commits**:
- `4d4a8ab` (HEAD -> seed-exploration-pareto, origin/seed-exploration-pareto) fix: replace hardcoded paths with repo-relative or env var defaults
- `80c14fa` feat: slide deck generation for Pareto MHB analysis
- `02345f6` docs: add sweep results and conclusions to Pareto analysis report
**Purpose**: inferred from branch name/commits: seed exploration pareto.
**Recommendation**: rebase onto `origin/main` before resuming development; merged branch; can be archived/removed if no local-only files are needed.

#### `agenticCRE-spatialagent-inspired` — branch: `spatialagent-inspired`

**Status**: 10 files | Behind main by 51 | Ahead by 0
**PR**: —
**Last 3 commits**:
- `dcabaee` (HEAD -> spatialagent-inspired, main) Merge pull request #83 from royerlab/polygraph
- `fd1ecc7` docs: add conceptual overview to polygraph design doc
- `8eb7bcd` feat: add publication-quality saturation plot and update design doc
**Purpose**: inferred from branch name/commits: spatialagent inspired.
**Recommendation**: inspect uncommitted changes before switching or rebasing; rebase onto `origin/main` before resuming development.

## Cleanup Suggestions

No automatic cleanup recommended yet. Several worktrees correspond to recently merged research branches and may still contain useful artifacts; confirm before removing.

