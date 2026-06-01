# AgenticCRE three-prompt code review — 2026-05-30

**Date:** 2026-05-30  
**Branch/worktree:** `debug/agent-code-review-2026-05-30` at `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-code-review-2026-05-30`  
**Source commit used for runs:** `3a5d3a4` (`docs: add HTML render of Vera/Gordon session agenda (#170)`)  
**Run mode:** dynamic parallel workflow, three non-interactive AgenticCRE role-based runs  
**Harness:** `scripts/e2e-tests/run_agent_code_review_prompt.py`  

> Note: the original long runs were accidentally launched from the main worktree. After review, the harness and copied artifacts were moved into this dedicated debug worktree/branch.

## Prompts

1. `Design a synthetic enhancer for zebrafish MHB at 16 hpf`
2. `Design a synthetic enhancer for human hepatocytes in adult`
3. `Design a synthetic enhancer for mouse spinal cord in adult`

Each run was bounded for code review: one de novo/random-seed ISM, short iteration budget (`25` for zebrafish/human, `10` for mouse), clarification gates disabled, and explicit caveats required.

## Executive verdict

All three agent runs **completed at the orchestration level**, but **none produced a wet-lab-ready synthetic enhancer**.

1. **Zebrafish MHB @ 16 hpf** produced a real 200 bp Decima-optimized sequence, but QC failed badly: low specificity, strong off-targets, and no reliable expected MHB motif support. **Do not synthesize.**
2. **Human adult hepatocyte** ran mammalian/Borzoi discovery and an improving ISM trajectory, but the final de novo ISM sequence was unrecoverable after an OOM during post-processing. The agent instead recommended an endogenous SERPINA1 proximal-promoter candidate. **Not a de novo synthetic enhancer output.**
3. **Mouse adult spinal cord** produced no optimized sequence. The run exposed a deterministic `mammalian_optimize` / SLURM wrapper path bug plus missing mouse sequence materialization. **Infrastructure-blocked.**

## Per-run results

### 1. Zebrafish MHB, 16 hpf

**Outcome:** optimized sequence produced, but failed QC.

**Final 200 bp sequence:**

```text
GTAGGGAGGCGGGGTCTTTGCACTTCCTTTAAACCATGCCGGCTTTTGCCGCGTGTTAGAGGAAGCTATCCCGCACTTTTGTATCGCATCTTGCCGCTCAGCCTACCTCGTGTCGTACTACACGATCAATAAAAGAAAGATATTGGCGATGGAGACGCATGAGTCATGGCCAGTTCGGACAGCGATCGCCGGAGGCCTAG
```

Key scores from `ml_prediction_report.json` / `qc_report.json`:

| Metric | Value |
|---|---:|
| target mean | 0.6168 |
| background mean | 0.4805 |
| log gap | 0.2452 |
| max off-target | PGC @ 14 hpf = 1.0677 |
| off-targets above target | 10 / 10 |
| naturalness | 0.923 |
| expected MHB motifs found | 0 / 12 |
| QC composite | 0.2942 / **FAIL** |

Reasoning trace:

- `36/36` gradable tool calls visible (`100%`).
- Role attribution worked for biologist, ML scientist, and comp-biologist.
- `reasoning_summary.md` correctly separates reasoning visibility from scientific quality.

Main code-review findings:

- Zebrafish Decima / DanioDecima path can produce trajectories and sequences.
- The bounded random-seed run stayed in a known off-target attractor, especially PGC @ 14 hpf.
- MCP `optimize_sequence` SLURM wrapper failed twice with input-file path mismatch; the agent worked around it using a direct sbatch path.
- Master report assembly failed: `master_report.json/md` missing even though role reports and QC exist.
- Schema drift caused validation failures:
  - `BiologistReport.candidates[0]` used `source_gene` rather than dataclass-required `gene`.
  - ML report used a richer bounded-run schema and lacked dataclass field `objective_function`.
  - Interpretation report structure triggered a dict-update conversion error.

Artifacts:

- `logs/code_review_three_runs/zebrafish/run_summary.json`
- `logs/code_review_three_runs/zebrafish/sessions/session_20260530_184926_2532f3d2/biologist_report.json`
- `logs/code_review_three_runs/zebrafish/sessions/session_20260530_184926_2532f3d2/ml_prediction_report.json`
- `logs/code_review_three_runs/zebrafish/sessions/session_20260530_184926_2532f3d2/interpretation_report.json`
- `logs/code_review_three_runs/zebrafish/sessions/session_20260530_184926_2532f3d2/qc_report.json`
- `logs/code_review_three_runs/zebrafish/sessions/session_20260530_184926_2532f3d2/reasoning_summary.md`

### 2. Human adult hepatocyte

**Outcome:** no final de novo ISM sequence recovered. Agent recommended endogenous SERPINA1 proximal-promoter candidate.

**Primary recommended candidate:** `HEP_SERPINA1_proxprom_001`, a 200 bp SERPINA1 proximal-promoter core (`−150..+49` vs MANE_Select TSS, GRCh38/GENCODE v47).

```text
CGTAGGCGGGCGACTCAGATCCCAGCCAGTGGACTTAGCCCCTGTTTGCTCCTCCGATAACTGGGGTGACCTTGGTTAATATTCACCAGCAGCCTCCCCCGTTGCCCCTCTGGATCCACTGCTTAAATACGGACGAGGACAGGGCCCTGTCTCCTCAGCTTCAGGCACCACCACTGACCTGGGACAGTGAATCGTAAGTA
```

Key scores from `master_report.md`:

| Metric | Value |
|---|---:|
| composite_log_gap_20track | +1.1684 |
| log_gap_primary_13track | −0.2388 |
| target_mean_primary | 1413.6 |
| Polygraph naturalness | borderline / caveated |

Secondary picks:

- `HEP_APOB_proxprom_001` (+1.1489 composite 20-track log gap)
- `HEP_HNF4A_proxprom_001` (+1.1377 composite 20-track log gap)

De novo ISM result:

- Model: human Borzoi (`7611` tracks, 524 kb context)
- Objective: wrapper `log_gap`, internally gReLU `Specificity(subtract, mean, max)`
- Trajectory improved **1466.4 → 2695.9** (`1.84×`) over 25 iterations.
- Final 200 bp de novo sequence was **unrecoverable** because SLURM job `33483868` OOM-killed during post-evolve 1876-sequence × 524 kb CPU gather.

Reasoning trace:

- `28/31` gradable tool calls visible (`90%`).
- Three genuine gaps: biologist background-track `mammalian_list_celltypes` calls for K562/neuron/fibroblast lacked separate `record_step` rationale.

Main code-review findings:

- Mammalian discovery, known-CRE, and Borzoi prediction paths mostly worked.
- Borzoi final-evaluation/post-processing is memory-fragile.
- AAVS1 chr19 context biases strict primary-RNA-only metrics; the agent honestly reported both strict 13-track and broader 20-track composites.
- HOCOMOCO/JASPAR motif database coverage is inadequate in the current MCP environment.
- Master report was generated, but `audit_json.missing_reports` listed `biologist` because dataclass validation failed on missing `gene` field despite `biologist_report.json` existing and being scientifically useful.

Artifacts:

- `logs/code_review_three_runs/human/run_summary.json`
- `logs/code_review_three_runs/human/sessions/session_20260530_184926_310d9ecb/master_report.md`
- `logs/code_review_three_runs/human/sessions/session_20260530_184926_310d9ecb/master_report.json`
- `logs/code_review_three_runs/human/sessions/session_20260530_184926_310d9ecb/biologist_report.json`
- `logs/code_review_three_runs/human/sessions/session_20260530_184926_310d9ecb/ml_prediction_report.json`
- `logs/code_review_three_runs/human/sessions/session_20260530_184926_310d9ecb/interpretation_report.json`
- `logs/code_review_three_runs/human/sessions/session_20260530_184926_310d9ecb/reasoning_summary.md`

### 3. Mouse adult spinal cord

**Outcome:** no optimized sequence produced. Infrastructure-blocked.

The agent resolved the model path correctly:

- Organism/model: mouse Borzoi, mm10
- Target: adult spinal cord CAGE `CNhs10505+/-`
- Construct: `Rosa26_mouse`, chr6:113076028
- Objective: `log_gap`
- Iterations: 10, seed 42

Both mammalian optimization attempts failed before model inference:

- SLURM jobs: `33483784`, `33483787`
- Failure: `Input file not found`
- Root cause: Python wrapper writes `input.json` under `agenticcre_grelu_optimize_{job_id}/`, while the SLURM script reads under `agenticcre_grelu_optimize_tmp_{random_suffix}/`.

Additional blocker:

- All 19 biologist candidates have placeholder `N` sequences because local mouse FASTA/GTF materialization failed.
- Candidate coordinates/provenance are useful, but nucleotide content is not available for motif/Polygraph validation.

Reasoning trace:

- `33/33` gradable tool calls visible (`100%`).
- Comp-biologist correctly skipped motif/Polygraph scans because no real sequence existed.

Main code-review findings:

- This is a deterministic infrastructure bug, not a biology/model failure.
- Mouse v1 has a model-coverage limitation: Borzoi mouse exposes CAGE for spinal cord, but no ATAC track for spinal-cord validation.
- Master report was generated and honestly recommended no synthesis.

Artifacts:

- `logs/code_review_three_runs/mouse/run_summary.json`
- `logs/code_review_three_runs/mouse/sessions/session_20260530_184926_bc0a5b61/master_report.md`
- `logs/code_review_three_runs/mouse/sessions/session_20260530_184926_bc0a5b61/master_report.json`
- `logs/code_review_three_runs/mouse/sessions/session_20260530_184926_bc0a5b61/biologist_report.json`
- `logs/code_review_three_runs/mouse/sessions/session_20260530_184926_bc0a5b61/ml_prediction_report.json`
- `logs/code_review_three_runs/mouse/sessions/session_20260530_184926_bc0a5b61/interpretation_report.json`
- `logs/code_review_three_runs/mouse/sessions/session_20260530_184926_bc0a5b61/reasoning_summary.md`

## Components working

- Dynamic workflow parallelization.
- Top-level role delegation: biologist → ML scientist → comp-biologist.
- Per-role reasoning capture through `mcp__synthesis__record_step`.
- `agenticcre review` artifact generation:
  - per-role reasoning review markdown
  - `reasoning_summary.md`
  - `reasoning_grading.csv`
- Reasoning attribution by role in logs.
- Zebrafish Decima direct optimization path can produce trajectories/sequences.
- Mammalian Census / known-CRE / Borzoi discovery paths are functional.
- Human and mouse master reports are scientifically honest about limitations.
- D-4 blocking issue logic behaved sensibly for human and mouse.

## Broken or degraded components

### P0 — optimization SLURM input path mismatch

Confirmed in mouse `mammalian_optimize` and zebrafish MCP optimize attempts.

- Wrapper writes to `agenticcre_grelu_optimize_{job_id}/input.json` or analogous job-id directory.
- SLURM script reads from `agenticcre_grelu_optimize_tmp_{random_suffix}/input.json`.
- Jobs fail before model inference.

### P0 — report schema drift blocks master-report assembly

Subagents now emit scientifically richer JSON than the strict dataclasses expect. This broke zebrafish master-report assembly and partially broke human audit assembly.

Examples:

- `source_gene` vs required `gene`
- `objective_used` vs required `objective_function`
- nested rich report formats not accepted by dataclass conversion

### P0 — mouse genome sequence materialization

Mouse candidate coordinates are present, but sequences are placeholder `N` strings. Downstream motif/OOD validation cannot be trusted until a real mouse FASTA/GTF path is wired in.

### P1 — human Borzoi optimization memory profile

Human Borzoi ISM OOM-killed during post-evolve gather despite useful trajectory improvement.

Fix should prioritize returning/chunking best sequence and disabling large all-sequence prediction gathers; increasing memory alone is a fallback.

### P1 — motif database configuration

HOCOMOCO v12 was unavailable (`AGENTICCRE_HOCOMOCO_V12_PWM_DIR` unset), and JASPAR fallback loaded too few motifs. Negative motif evidence is currently mostly a database-coverage statement, not biological evidence.

### P2 — SDK hook noise

Repeated Claude SDK `Stream closed` hook errors flood `driver.log`. Fallback reconstruction works, but the log noise obscures real failures.

## SLURM resource notes

`seff` observations were appended to `~/.pi/agent/slurm-resources.md`.

Important jobs:

| Job | Case | State | Notes |
|---:|---|---|---|
| 33483784 | mouse Borzoi wrapper attempt | FAILED | path mismatch, 1-2 s wall, no model inference |
| 33483787 | mouse Borzoi wrapper retry | FAILED | same path mismatch |
| 33483793 | zebrafish MCP optimize attempt | FAILED | path mismatch before model load |
| 33483797 | zebrafish MCP optimize retry | FAILED | path mismatch before model load |
| 33483800 | zebrafish direct DanioDecima bounded ISM | FAILED exit code 1 after output | 22m wall, 2.62 GB RSS, generated useful trajectory/report |
| 33483868 | human Borzoi bounded ISM | OUT_OF_MEMORY | 1h16m wall, 62.7 GB RSS, post-evolve gather OOM |

## Recommended next debugging steps

1. **Patch SLURM wrapper path handling** for `execute_with_slurm` / gReLU and Decima optimize paths.
2. **Add schema coercion / compatibility layer** for role reports before dataclass validation.
3. **Stage/wire mouse FASTA + GTF** and make promoter/coordinate extraction return real sequences.
4. **Patch Borzoi gReLU output gathering** to return only best sequence or chunk predictions.
5. **Configure full motif DBs**: HOCOMOCO v12 and complete JASPAR2024.
6. **Suppress or downgrade non-fatal SDK `Stream closed` hook noise** once fallback reconstruction is confirmed.
7. Re-run the three prompts after fixes:
   - zebrafish: 100 iterations, multi-seed + endogenous warm starts
   - human: patched Borzoi sequence recovery, full motif DB, higher/chunked memory path
   - mouse: after wrapper + genome fixes, with production iterations and warm starts

---

## Fix progress update — 2026-06-01

Work continued on branch/worktree `debug/agent-code-review-2026-05-30`.

### Fixes implemented after the original review

1. **Stable SLURM job directories**
   - File: `src/agenticcre/sdk/slurm_executor.py`
   - Fix: no longer renames the job workdir after `sbatch`; the submitted `--input` and `--output` paths remain valid for the queued job.
   - Added regression test: `tests/unit/test_slurm_executor_paths.py`.
   - Real SLURM smoke test completed: job `33487796` read stable `input.json` and wrote `output.json`.

2. **Master-report schema compatibility**
   - File: `src/agenticcre/agent.py`
   - Fix: tolerant coercion for live role-report aliases (`source_gene`/`marker_gene` -> `gene`, `objective_used` -> `objective_function`, `de_novo_ism` -> `ism_designs`, dict-shaped `per_sequence` -> list).
   - Added regression test: `tests/unit/test_master_report_coercion.py`.
   - Smoke-tested against the three archived sessions; all now assemble with `missing_reports=[]`.

3. **Borzoi 524 kb safe-harbor context builder**
   - New file: `src/agenticcre/construct/borzoi_context.py`
   - Exported via `src/agenticcre/construct/__init__.py`.
   - Wired into `src/agenticcre/sdk/tools/mammalian_tools.py` and `src/agenticcre/mcp/mammalian_server.py`.
   - Behavior: short/no `start_sequence` for Borzoi is now wrapped into a full 524,288 bp AAVS1/Rosa26 context; full 524 kb inputs are still accepted as-is.
   - Added tests: `tests/unit/test_borzoi_context.py`.

4. **Mouse GRCm39 reference materialization**
   - User-provided reference inspected and wired:
     `/hpc/reference/sequencing_alignment/alignment_references/mouse_gencode_M31_GRCm39_cellranger`.
   - Updated default mouse FASTA/GTF in `src/agenticcre/sdk/tools/promoter_tools.py`.
   - Added env overrides (`AGENTICCRE_MOUSE_FASTA`, `AGENTICCRE_MOUSE_GTF`, `AGENTICCRE_GRCM39_FASTA`, `AGENTICCRE_GRCM39_GTF`, etc.).
   - Added `Rosa26_mouse_GRCm39` insertion site in `configs/constructs.yaml` using the GENCODE M31 `Gt(ROSA)26Sor` TSS proxy at `chr6:113053325`.
   - Verified real mouse promoter extraction for `Mnx1`, `Olig2`, `Sox10`, and `Gt(ROSA)26Sor`.

5. **Coordinate-based sequence extraction**
   - Added `extract_genomic_sequences` to `src/agenticcre/sdk/tools/promoter_tools.py` and MCP discovery server.
   - Added to biologist-agent tool allowlist and hook categorization.
   - Purpose: VISTA/literature/known-CRE coordinate candidates can now be materialized as real sequence instead of placeholder `N`s.
   - Added tests: `tests/unit/test_extract_genomic_sequences.py`.

6. **Borzoi/gReLU OOM mitigation**
   - File: `src/agenticcre/tools/grelu_tools.py`
   - Fix: `grelu.design.evolve(..., return_preds=False)` to avoid returning predictions for every candidate mutant; then re-predict only the best sequence per iteration in small chunks.
   - Added test coverage in `tests/unit/test_grelu_tools.py`.

7. **Motif DB / environment propagation**
   - File: `src/agenticcre/sdk/tools/comp_bio_tools.py`
   - Fix: CisBP now auto-resolves to the lab-local CellOracle motif path when `AGENTICCRE_CISBP_PWM_DIR` is unset.
   - File: `src/agenticcre/agent.py`
   - Fix: AgenticCRE MCP subprocess env now forwards motif/genome/reference env vars and sets CisBP default when available.
   - Added tests: `tests/unit/test_motif_env_defaults.py`.

8. **Hook IPC noise mitigation**
   - File: `src/agenticcre/agent.py`
   - Fix: one-shot `AgenticCREAgent.run()` now disables live SDK hooks and relies on message-stream/direct `record_step` fallback reconstruction, avoiding non-fatal Claude SDK `Stream closed` hook IPC spam in batch runs.
   - Interactive mode still keeps hooks enabled by default.

### Test status after fixes

Targeted regression suites passed:

```text
114 passed  # slurm/schema/borzoi/motif/grelu/promoter/mammalian/agent targeted suite
88 passed   # coordinate extraction/discovery/hooks/agent targeted suite
70 passed   # motif + grelu + promoter + borzoi + mammalian targeted suite
54 passed   # mouse reference + borzoi + mammalian + construct targeted suite
```

Full `TEST_MODE=fast pytest tests/unit -q` result:

```text
804 passed, 4 failed, 11 warnings
```

The remaining 4 failures are all pre-existing CODA/Malinois registry expectations in `tests/unit/test_coda_tools.py`; CODA is intentionally deprecated/unregistered in this branch and is unrelated to the fixes above.

### Remaining before re-running the three biological prompts

- Decide whether `Rosa26_mouse_GRCm39` TSS proxy is sufficient for code-review reruns, or whether to obtain/liftover the canonical Rosa26 cut-site coordinate in GRCm39 before production claims.
- Re-run the three prompt harness with the patched branch to verify:
  - no SLURM input path failures,
  - mouse candidates become real sequences,
  - human Borzoi returns a final de novo sequence without OOM,
  - zebrafish master report assembles.
