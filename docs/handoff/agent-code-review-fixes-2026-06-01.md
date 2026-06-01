# Handoff — AgenticCRE three-prompt code-review fixes

**Date:** 2026-06-01  
**Worktree:** `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-code-review-2026-05-30`  
**Branch:** `debug/agent-code-review-2026-05-30`  
**Base commit:** `3a5d3a4 docs: add HTML render of Vera/Gordon session agenda (#170)`  
**Primary report:** `docs/evaluation/code-review-three-prompts-2026-05-30.md`

## Context

We ran three bounded AgenticCRE design/code-review prompts in parallel:

1. `Design a synthetic enhancer for zebrafish MHB at 16 hpf`
2. `Design a synthetic enhancer for human hepatocytes in adult`
3. `Design a synthetic enhancer for mouse spinal cord in adult`

The original review found that orchestration/reasoning review mostly worked, but no wet-lab-ready sequence was produced. Major blockers were:

- SLURM input path mismatch causing optimization jobs to fail before model inference.
- Role-report schema drift causing missing/partial master reports.
- Mammalian/Borzoi missing real 524 kb safe-harbor context construction.
- Mouse candidate sequences becoming `N` placeholders because mouse reference paths were wrong/missing.
- Human Borzoi OOM during post-evolve prediction gather.
- Motif DB env/config issues causing fallback/basic scans.
- Non-fatal Claude SDK hook `Stream closed` noise in one-shot runs.

This branch fixes those issues enough for a follow-up code-review rerun.

## Key changes made

### 1. Stable SLURM job directories

**Files:**

- `src/agenticcre/sdk/slurm_executor.py`
- `tests/unit/test_slurm_executor_paths.py`

**Problem:** `_submit_job()` wrote `input.json` in a temp dir, submitted `sbatch` using that temp path, then renamed the temp dir to a job-ID path. The queued job still read the old path and failed with `Input file not found`.

**Fix:** use a unique random-suffix directory as the stable job directory for the lifetime of the job. Do not rename it after `sbatch`; optionally create a job-ID symlink for browsing only.

**Validation:**

- Unit regression test added.
- Real lightweight SLURM smoke test passed: job `33487796` read stable `input.json` and wrote `output.json`.
- `seff` recorded in `~/.pi/agent/slurm-resources.md`.

### 2. Master-report schema compatibility

**Files:**

- `src/agenticcre/agent.py`
- `tests/unit/test_master_report_coercion.py`

**Problem:** live subagents emitted useful JSON with aliases/richer schemas, but strict dataclass parsing rejected them. Examples: `source_gene` instead of `gene`, `objective_used` instead of `objective_function`, `de_novo_ism` instead of `ism_designs`, dict-shaped `per_sequence`.

**Fix:** added tolerant coercion in master-report assembly:

- `target_celltype` → `celltype`
- `source_gene` / `marker_gene` / `anchor_gene` → `gene`
- `genomic_coords` / `genomic_coordinates` → `coords`
- `objective_used` / `de_novo_ism.objective` → `objective_function`
- `de_novo_ism` / `ism_runs` → canonical `ism_designs`
- dict `per_sequence` → list of `{sequence_id, ...}` entries

**Validation:**

- Unit regression test added.
- Smoke-tested against original archived sessions:
  - zebrafish: `missing=[] bio=True ml=True interp=True designs=1`
  - human: `missing=[] bio=True ml=True interp=True designs=1`
  - mouse: `missing=[] bio=True ml=True interp=True designs=1`

### 3. Borzoi 524 kb safe-harbor context construction

**Files:**

- `src/agenticcre/construct/borzoi_context.py` new
- `src/agenticcre/construct/__init__.py`
- `src/agenticcre/sdk/tools/mammalian_tools.py`
- `src/agenticcre/mcp/mammalian_server.py`
- `tests/unit/test_borzoi_context.py`
- mammalian tool/server tests updated

**Problem:** Borzoi requires a 524,288 bp input. The mammalian wrapper only reported AAVS1/Rosa26 metadata and did not reliably materialize real flanks.

**Fix:** new `build_borzoi_context()` helper:

- resolves insertion site from construct registry,
- resolves FASTA from env vars/lab defaults,
- fetches the 524 kb genomic window,
- splices a short mutable element into the center,
- returns full sequence + `element_window` + metadata.

Mammalian Borzoi calls now:

- accept full 524 kb `start_sequence` as-is,
- treat short `start_sequence` as the mutable element and flank it,
- generate/flank a random 200 bp element when `start_sequence` is omitted.

**Validation:**

- Unit tests with mock FASTA.
- Real human AAVS1 context built successfully using:
  `/hpc/reference/sequencing_alignment/alignment_references/GRCH38.gencode.v47.primary_assembly_Cellranger_20250321/fasta/genome.fa`.

### 4. Mouse GRCm39 reference wiring and Rosa26 proxy

**Files:**

- `configs/constructs.yaml`
- `src/agenticcre/sdk/tools/promoter_tools.py`
- `src/agenticcre/sdk/tools/mammalian_tools.py`
- `tests/unit/test_promoter_reference_paths.py`
- `tests/unit/test_construct_registry.py`

**User-provided reference:**

`/hpc/reference/sequencing_alignment/alignment_references/mouse_gencode_M31_GRCm39_cellranger`

Contains:

- `fasta/genome.fa`
- `fasta/genome.fa.fai`
- `genes/genes.gtf.gz`

**Fixes:**

- Mouse default promoter FASTA/GTF now point to this GRCm39 CellRanger reference.
- Added env overrides: `AGENTICCRE_MOUSE_FASTA`, `AGENTICCRE_MOUSE_GTF`, `AGENTICCRE_GRCM39_FASTA`, `AGENTICCRE_GRCM39_GTF`, plus mm10 variants.
- Added `Rosa26_mouse_GRCm39` insertion site at `chr6:113053325`, the `Gt(ROSA)26Sor` TSS from GENCODE M31/GRCm39.
- Mouse Borzoi default now uses `Rosa26_mouse_GRCm39` to match the available reference.

**Important caveat:** this is a GRCm39 **TSS proxy** for code-review/pipeline testing. Verify/liftover the canonical Rosa26 knock-in cut-site before production/wet-lab claims.

**Validation:**

- Real TSS lookup succeeded for `Mnx1`, `Olig2`, `Sox10`, and `Gt(ROSA)26Sor`.
- Real 200 bp promoter extraction succeeded for `Mnx1`, `Olig2`, `Sox10`.
- Real 524 kb mouse GRCm39 context built successfully.

### 5. Arbitrary coordinate sequence extraction

**Files:**

- `src/agenticcre/sdk/tools/promoter_tools.py`
- `src/agenticcre/mcp/discovery_server.py`
- `src/agenticcre/sdk_agents.py`
- `src/agenticcre/hooks.py`
- `tests/unit/test_extract_genomic_sequences.py`
- `tests/unit/test_mcp_servers.py`

**Problem:** mouse literature/VISTA candidates are coordinate intervals, not genes. Without a coordinate extractor, they became 200 bp `N` placeholders.

**Fix:** added `extract_genomic_sequences` tool:

- accepts strings like `chr6:113043843-113044042` or dicts with `chrom/start/end`,
- defaults to 1-based inclusive coordinate interpretation,
- supports strand reverse-complement,
- exposed through MCP discovery server,
- allowed for biologist subagent.

**Validation:**

- Unit tests with mock FASTA.
- Real GRCm39 interval extraction smoke test.

### 6. Borzoi/gReLU OOM mitigation

**Files:**

- `src/agenticcre/tools/grelu_tools.py`
- `tests/unit/test_grelu_tools.py`

**Problem:** `grelu.design.evolve(..., return_preds=True)` can gather predictions for thousands of 524 kb candidate sequences and OOM during post-processing.

**Fix:** set `return_preds=False`, then re-predict only the best sequence per iteration in small chunks. This should recover the final de novo sequence without the prior all-mutant prediction gather.

### 7. Motif DB / reference env propagation

**Files:**

- `src/agenticcre/sdk/tools/comp_bio_tools.py`
- `src/agenticcre/agent.py`
- `tests/unit/test_motif_env_defaults.py`

**Fixes:**

- CisBP now auto-resolves to lab-local CellOracle path when `AGENTICCRE_CISBP_PWM_DIR` is unset:
  `/hpc/projects/data.science/yangjoon.kim/celloracle_data/motif_data`
- AgenticCRE MCP subprocess env forwards motif and reference env vars.
- One-shot runs therefore should not silently lose motif/reference configuration.

### 8. One-shot hook noise mitigation

**Files:**

- `src/agenticcre/agent.py`
- `tests/unit/test_agent.py`

**Problem:** batch `query()` mode produced many non-fatal Claude SDK hook IPC `Stream closed` errors.

**Fix:** `AgenticCREAgent.run()` now disables live SDK hooks for one-shot runs and relies on message-stream/direct `record_step` fallback reconstruction. Interactive mode keeps hooks enabled by default.

## Added docs / harness

- `docs/evaluation/code-review-three-prompts-2026-05-30.md`
  - Original report plus fix-progress update.
- `scripts/e2e-tests/run_agent_code_review_prompt.py`
  - Harness used to run bounded code-review prompts.

## Test status

Targeted regression suites passed during this session:

```text
6 passed    # slurm path + existing slurm executor tests
7 passed    # master-report coercion + slurm path tests
24 passed   # borzoi context + mammalian tools/server tests
54 passed   # mouse reference + borzoi + mammalian + construct/promoter tests
49 passed   # grelu OOM + promoter/reference/borzoi/mammalian tests
70 passed   # motif/env + fimo + grelu + promoter + borzoi + mammalian tests
88 passed   # coordinate extraction + discovery + hooks + agent tests
114 passed  # broad targeted suite incl. agent/hooks/slurm/schema/borzoi/motif/grelu/promoter/mammalian
```

Full unit suite:

```text
TEST_MODE=fast pytest tests/unit -q
804 passed, 4 failed, 11 warnings
```

The 4 failures are all CODA/Malinois registry tests in `tests/unit/test_coda_tools.py`. CODA is deprecated/unregistered and these failures appear unrelated to this PR.

## Files changed / added

### Modified code

- `configs/constructs.yaml`
- `src/agenticcre/agent.py`
- `src/agenticcre/construct/__init__.py`
- `src/agenticcre/hooks.py`
- `src/agenticcre/mcp/discovery_server.py`
- `src/agenticcre/mcp/mammalian_server.py`
- `src/agenticcre/sdk/slurm_executor.py`
- `src/agenticcre/sdk/tools/comp_bio_tools.py`
- `src/agenticcre/sdk/tools/mammalian_tools.py`
- `src/agenticcre/sdk/tools/promoter_tools.py`
- `src/agenticcre/sdk_agents.py`
- `src/agenticcre/tools/grelu_tools.py`

### Added code/tests/docs

- `src/agenticcre/construct/borzoi_context.py`
- `tests/unit/test_borzoi_context.py`
- `tests/unit/test_extract_genomic_sequences.py`
- `tests/unit/test_master_report_coercion.py`
- `tests/unit/test_motif_env_defaults.py`
- `tests/unit/test_promoter_reference_paths.py`
- `tests/unit/test_slurm_executor_paths.py`
- `docs/evaluation/code-review-three-prompts-2026-05-30.md`
- `docs/handoff/agent-code-review-fixes-2026-06-01.md`
- `scripts/e2e-tests/run_agent_code_review_prompt.py`

### Modified tests

- `tests/unit/mammalian/test_mammalian_server.py`
- `tests/unit/mammalian/test_mammalian_tools.py`
- `tests/unit/test_agent.py`
- `tests/unit/test_construct_registry.py`
- `tests/unit/test_grelu_tools.py`
- `tests/unit/test_mcp_servers.py`

## Recommended PR title

`fix(agent): stabilize SLURM optimization and mammalian code-review pipeline`

## Suggested PR body outline

```markdown
## Summary
- Fix SLURM job path mismatch by keeping submitted input/output directories stable.
- Add compatibility adapters for live role-report schema drift so master reports assemble.
- Add Borzoi 524 kb safe-harbor context builder and wire mammalian Borzoi optimize/predict paths.
- Wire mouse GRCm39 CellRanger reference and add Rosa26 GRCm39 proxy site.
- Add arbitrary coordinate sequence extraction for literature/VISTA candidates.
- Reduce Borzoi OOM risk by disabling all-mutant prediction return and chunking best-per-iter re-prediction.
- Auto-resolve CisBP motif data and forward reference/motif env vars to MCP subprocesses.
- Disable live SDK hooks in one-shot query mode to avoid non-fatal Stream closed noise.

## Tests
- Targeted suites passed: 114 / 88 / 70 / 54 / 49 / 24 / 7 / 6 test runs.
- Full fast unit suite: 804 passed, 4 CODA-deprecation registry tests failed, 11 warnings.
```

## Remaining work after PR

1. Re-run the three-prompt harness on this branch:
   - zebrafish: expect master report assembly and no MCP input-path failure.
   - human: expect final Borzoi de novo sequence recovery without OOM.
   - mouse: expect real candidate sequences and SLURM optimization to start past input loading.
2. Decide whether `Rosa26_mouse_GRCm39` TSS proxy is acceptable for production, or liftover/verify canonical GRCm39 Rosa26 cut-site.
3. Follow up on CODA deprecated tests separately; do not block this PR.

## Important caveats for next agent

- Always activate env with `LD_LIBRARY_PATH` pinned to conda first before running gReLU/scipy tests:

```bash
module load anaconda
module load data.science
conda activate gReLu
export LD_LIBRARY_PATH="${CONDA_PREFIX}/lib:${LD_LIBRARY_PATH:-}"
export PYTHONPATH="$PWD/src:${PYTHONPATH:-}"
```

Without this, scipy may import R's old libstdc++ and fail with `GLIBCXX_3.4.30 not found`.

- Logs under `logs/` are gitignored. The copied original run artifacts are local only.
- The root worktree also has a copy of `docs/evaluation/code-review-three-prompts-2026-05-30.md`, but the PR source should be this debug worktree/branch.
