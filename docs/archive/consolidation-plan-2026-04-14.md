# AgenticCRE Consolidation Plan

**Date**: 2026-04-14
**Status**: Phases 1-5 DONE, Phase 6 (branch merges) pending
**Sources**: Claude Opus audit (verified against codebase) + GPT-5.3 Codex review (per-branch merge guidance)
**Gate PR**: royerlab/agenticCRE#84 (CI + tool naming + placeholder cleanup)

---

## Current State

- **21 worktrees**, 15 active git worktree entries
- **28 merged remote branches** cluttering `git branch -r`
- **Local main is 8 commits behind origin/main** — must sync first
- CI tests unsupported Python versions and lint never fails
- Tool naming drift between execution router and MCP servers
- Motif tools: placeholder in SDK, real code on feature branch, not integrated

### Codex Review Corrections

| Codex Finding | Verified? | Notes |
|---------------|-----------|-------|
| CI tests Python 3.7-3.9 but requires >=3.10 | **Yes** | `.github/workflows/CI.yaml:14` vs `pyproject.toml:13` |
| Makefile uses `some_package` + `--exit-zero` | **Yes** | `Makefile:1,14` |
| WORKFLOW.md references missing scripts | **NO — False positive** | Both `scripts/design/design_all_celltypes.py` and `scripts/analysis/compare_evaluations.py` exist |
| motif_tools.py is placeholder | **Yes** | Returns `enabled: False` at lines 58-59, 105-106 |
| feat/motif-scan-tool not integrated into MCP | **Yes** | `scripts/motif_scan/` — 970-line scanner + 755-line TF cross-ref, standalone CLI |
| Tool naming drift in execution.py | **Yes** | 4 names diverge from MCP registrations |
| Hardcoded HPC paths | **Yes** | `de_tools.py:34`, `slurm_tool_runner.sh:30`, 131 files total |
| Polygraph missing from pyproject.toml | **Yes** | On `polygraph` branch |

---

## Pre-Requisite: Sync Baseline

Before any merges, sync local main and set up a gate PR:

```bash
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE
git checkout main
git pull origin main
```

Then create a **gate PR** for CI/tooling fixes (Phase 2-4 below) before merging any feature branches.

---

## Phase 1: Worktree Cleanup (21 → ~6)

### 1a. Remove 9 Clean Stale Worktrees (zero risk)

These are 0 commits ahead, 0 dirty files, branch merged to main:

| Worktree | Branch | Last Commit | Status |
|----------|--------|-------------|--------|
| agenticCRE-ATAC-peak-seeds | ATAC-peak-seeds | 2026-03-27 | Merged, clean |
| agenticCRE-daniodecima-reproduce | daniodecima-reproduce | 2026-02-23 | Merged, clean |
| agenticCRE-demo-video-gen | demo-video-gen | 2026-03-12 | Merged, clean |
| agenticCRE-evaluation-analysis | evaluation-analysis | 2026-03-01 | Merged, clean |
| agenticCRE-motif-scan | motif-scan | 2026-03-29 | Merged, clean |
| agenticCRE-reasoning-improve | reasoning-improve | 2026-03-02 | Merged, clean |
| agenticCRE-refactor | refactor-phase3 | 2026-03-28 | Merged, clean |
| agenticCRE-sdk-migrate | claude-agent-sdk | 2026-03-07 | Merged, clean |
| agenticCRE-tools-expand | tools-expand | 2026-02-12 | Merged, clean |

```bash
for wt in ATAC-peak-seeds daniodecima-reproduce demo-video-gen evaluation-analysis \
          motif-scan reasoning-improve refactor sdk-migrate tools-expand; do
  git worktree remove "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-${wt}"
done
```

### 1b. Triage 6 Dirty-But-Merged Worktrees

| Worktree | Branch | Dirty Files | Decision |
|----------|--------|-------------|----------|
| agenticCRE-agent-ux | agent-ux | 1 untracked CSV (experiment artifact) | **Remove** — artifact only |
| agenticCRE-gumbel-softmax | gumbel-softmax | 1 untracked `.claude/TODO.md` | **Remove** — no value |
| agenticCRE-test-agent | manual-run | 4 untracked CSVs (optimization histories) | **Remove** — artifacts only |
| agenticCRE-ism-construct | cross-locus-comparison | slides .pptx + generate script | **Save** pptx to `results/`, then remove |
| agenticCRE-obj-functions | obj-functions | 2 modified + 4 untracked (log_gap scripts) | **Save** to tarball, then remove |
| agenticCRE-ISM-design-daniocell | ISM-design-daniocell | 2 modified source + 6 untracked DanioCell scripts | **Save** to tarball (future work), then remove |

**auto-design** (14 dirty, V9 Phase 2 running): **Keep** — active work.

### 1c. Delete 28 Merged Remote Branches

```bash
git branch -r --merged origin/main | grep -v 'origin/main' | grep -v 'origin/HEAD' | \
  sed 's|origin/||' | xargs -I{} git push origin --delete {}
```

### After Phase 1: ~6 Active Worktrees

| Worktree | Branch | Ahead | Dirty | Purpose |
|----------|--------|-------|-------|---------|
| agenticCRE (main) | feat/motif-scan-tool | 2 | 3 | Motif scanning module |
| agenticCRE-auto-design | auto-design | 0 | 14 | V9 AutoDesign pipeline |
| agenticCRE-design-seq-examples | design-seq-examples | 5 | 6 | Paper content |
| agenticCRE-polygraph | polygraph | 9 | 0 | OOD scoring |
| agenticCRE-seed-exploration | seed-exploration-pareto | 4 | 0 | Pareto analysis/slides |
| agenticCRE-data-pipeline | data-pipeline | 2 | 0 | Minor (context file) |

---

## Phase 2: Gate PR — CI & Lint Fix

**Target**: Single PR on main before merging feature branches.

### `.github/workflows/CI.yaml`

```yaml
# BEFORE
python-version: ["3.7", "3.8", "3.9", "3.10"]
uses: actions/checkout@v2
uses: actions/setup-python@v1

# AFTER
python-version: ["3.10", "3.11", "3.12"]
uses: actions/checkout@v4
uses: actions/setup-python@v5
```

Add `TEST_MODE=fast` env var to test step.

### `Makefile`

```makefile
# BEFORE
PACKAGE_NAME := some_package
flake8 . --count --statistics --exit-zero

# AFTER
PACKAGE_NAME := agenticcre
flake8 src/agenticcre/ tests/ --count --statistics --max-line-length 120
```

Remove `--exit-zero` so lint failures actually block CI.

---

## Phase 3: Tool Naming Alignment (same gate PR)

### `src/agenticcre/sdk/execution.py` lines 64-76

| Current (LOCAL_ONLY_TOOLS) | Actual MCP Tool Name | Action |
|----------------------------|---------------------|--------|
| `atac_score` | `atac_peaks_near_tss` | **Rename** |
| `de_analyze` | `de_analysis` | **Rename** |
| `promoter_extract` | `extract_promoters` | **Rename** |
| `atlas_query` | `atlas_search` | **Rename** |
| `motif_scan` | (placeholder, `enabled: False`) | **Remove** |
| `motif_interpret` | (placeholder, `enabled: False`) | **Remove** |

Also grep for old names across `src/agenticcre/` to catch any other references.

---

## Phase 4: Motif Placeholder Cleanup (same gate PR)

1. Remove placeholder functions from `src/agenticcre/sdk/tools/motif_tools.py`
   (keep file with docstring pointing to `scripts/motif_scan/`)
2. Remove `motif_scan` and `motif_interpret` from `src/agenticcre/mcp/analysis_server.py` MCP registration
3. Update tool count in `analysis_server.py` docstring (12 → 10)
4. Leave `scripts/motif_scan/` as standalone CLI tools

---

## Phase 5: Hardcoded Path Extraction (same gate PR or separate)

### `src/agenticcre/sdk/tools/de_tools.py` line 34

```python
# BEFORE
"/hpc/projects/data.science/yangjoon.kim/rnaquarium_gene_embedding_analysis/data/zebrahub_master.h5ad"

# AFTER
os.environ.get("AGENTICCRE_ATLAS_PATH",
    "/hpc/projects/data.science/yangjoon.kim/rnaquarium_gene_embedding_analysis/data/zebrahub_master.h5ad")
```

### `scripts/slurm/slurm_tool_runner.sh` line 30

```bash
# BEFORE
"/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/..."

# AFTER
${AGENTICCRE_DECIMA_CHECKPOINT:-"/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/..."}
```

Document new env vars in CLAUDE.md.

---

## Phase 6: Branch-by-Branch Merge Checklist

After the gate PR merges, work through feature branches in this order.

### 6a. `manual-run` → Hotfix PR

- **Keep**: `d7ce7ec` — SLURM concurrency fix (unique job dirs via tempfile + rename)
- **PR shape**: Single-commit hotfix
- **Validation**: SLURM submission smoke test, verify unique output paths

### 6b. `feat/motif-scan-tool` → Scripts-Only or Integration PR

- **Keep**: `86fed72` (scanner), `133a535` (TF cross-ref), `4f5e866` (README/report)
- **Decision**: (A) scripts-only experimental PR, or (B) integration PR wiring into analysis_server/registry
- **Drop**: Doc claims of integration if going with option A
- **Validation**: Tests for scanner I/O + FDR logic + report generation

### 6c. `design-seq-examples` → Docs/Examples PR

- **Keep**: DRL examples and utility code (`e9b740e..fd47451`)
- **Drop**: Generated notebook outputs, large artifacts
- **PR shape**: Docs/examples only, separate from runtime code
- **Validation**: Run example scripts in dry-run, confirm paths are relative/portable

### 6d. `auto-design` → Split into 2 PRs

- **PR 1**: Core algorithm changes (`d6dbc06` — AdaLead warm-start + OOM fix)
- **PR 2**: Benchmark/report (if tracking on main)
- **Drop**: Large benchmark artifacts and SLURM logs from `auto_design/benchmark/*`
- **Validation**: One reproducible benchmark script + small fixture

### 6e. `seed-exploration-pareto` → Analysis/Docs PR

- **Keep**: `66b1309`, `37f46a4`, `c72e0e2`, `76ac150` (analysis/report pipeline)
- **Drop**: Generated slides, bulky outputs
- **Validation**: Run one analysis command on small subset

### 6f. `cross-locus-comparison` → Research Workflow PR

- **Keep**: `cd79848` (cross-locus scripts + design doc)
- **Drop/parameterize**: Environment-specific paths
- **Validation**: Dry-run `_archive/scripts-2026-05/cross_locus/*`, check required inputs documented

### 6g. `polygraph` → Split into 2 PRs (stacked branch — important)

- **PR 1 (runtime)**: Cherry-pick `ebca011`, `5febea6`, `25b2bc1`, `48ebe3f`
- **PR 2 (docs)**: `43b421e`, `acd6744`, `8eb7bcd`, `fd1ecc7` as needed
- **Drop**: Inherited commits from other branches (auto-design, cross-locus, motif-scan)
- **Drop/trim**: Heavy reference data files unless truly required in-repo
- **Required fixes**:
  - Add `polygraph` dependency to `pyproject.toml` optional-dependencies
  - Add fallback behavior when polygraph unavailable
  - Fix MCP serialization for `batch_ood_analysis` (currently drops non-JSON results)
- **Validation**: Test MCP serialization round-trip

### 6h. `data-pipeline` → Close or No-Op

- Currently only stops tracking `WORKTREE_CONTEXT.md`
- **Action**: Close branch unless new code lands

---

## Summary

| Phase | Scope | Risk | Time Est |
|-------|-------|------|----------|
| Pre-req | Sync local main (`git pull`) | None | 1 min |
| 1a | Remove 9 clean worktrees | None | 5 min |
| 1b | Triage 6 dirty worktrees (save + remove) | Low | 15 min |
| 1c | Delete 28 merged remote branches | Low | 5 min |
| 2 | Fix CI/Lint (gate PR) | Low | 15 min |
| 3 | Tool naming alignment (gate PR) | Low | 10 min |
| 4 | Motif placeholder cleanup (gate PR) | Low | 10 min |
| 5 | Hardcoded path extraction | Low | 15 min |
| 6a-6h | Branch merges (8 items) | Medium | 2-4 hours total |

**Total**: ~3-5 hours of focused work, spread across sessions as needed.

---

## Verification Checklist

After all phases:

- [ ] `git worktree list` shows ~6 entries (down from 21)
- [ ] `git branch -r` shows only active branches
- [ ] `make lint` fails on real issues (no `--exit-zero`)
- [ ] CI passes on Python 3.10-3.12
- [ ] `grep -r "motif_scan\|motif_interpret" src/agenticcre/sdk/execution.py` returns nothing
- [ ] `grep -r "atac_score\|de_analyze\|promoter_extract\|atlas_query" src/agenticcre/` returns nothing
- [ ] `TEST_MODE=fast pytest tests/unit -x -q` passes
- [ ] All 8 feature branches have PRs open or merged
