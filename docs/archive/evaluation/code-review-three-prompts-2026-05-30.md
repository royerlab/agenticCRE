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
| naturalness | 0.923 — **RETRACTED, invalid, do not cite** (pre-fix polygraph scorer; see `analysis/notochord-16hpf/README.md` item 0) |
| expected MHB motifs found | 0 / 12 |
| QC composite | 0.2942 / **FAIL** — composite **RETRACTED** (carries the invalid naturalness term at weight 0.15, `src/agenticcre/sdk/qc.py:327-334`); the FAIL stands, it is set by the blocking-issue list and not by the composite (`:506-512`) |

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

---

## Verification rerun — 2026-06-02

**Branch/commit:** `debug/agent-code-review-2026-05-30` @ `77aea7c` (`fix(agent): stabilize code-review design pipeline`), 1 commit ahead of `main` @ `60d19a9`, working tree clean.
**Decisions for this rerun:** bounded code-review budget (zebrafish/human ISM iters=25, mouse=10), `Rosa26_mouse_GRCm39` TSS proxy accepted (only centers a 524 kb window; wet-lab caveat recorded), CisBP-only motifs (HOCOMOCO v12 still unavailable), model `claude-opus-4-7` (for comparability).
**Sessions:** zebrafish `session_20260602_112143_e9a9c5ad`, human `session_20260602_112143_fbe11b0c`, mouse `session_20260602_112146_fef69c8c`. Launched ~11:21; completed zebrafish 12:35, mouse 12:56, human 13:00.
**Pre-flight gate:** `TEST_MODE=fast pytest tests/unit -q` → **819 passed / 4 failed**; the 4 are only the deprecated-CODA registry tests (`test_coda_tools.py`). No new regressions.

### Verdict: all four target criteria PASS

| # | Criterion (from above) | Result | Evidence |
|---|---|---|---|
| 1 | No SLURM input-path failures | ✅ **PASS** | Zero "Input file not found" in any job; every optimize job reaches `GPU available / LOCAL_RANK 0` (model load + inference). Job dirs now use stable random suffixes (`…_jkm08i_0`, `…_k3gpbjd9`, `…_2unwzazv`) with the job-id as a **symlink** — fix #1 live (contrast the old 2026-05-30 `…_tmp_*` + job-id-dir pattern). |
| 2 | Mouse real sequences | ✅ **PASS** | **17/17** biologist candidates have real ACGT sequences (0 `N`-placeholders; original = all-`N`). De-novo ISM completed on GRCm39/`Rosa26_mouse_GRCm39` (best iter 10). Fixes #4/#5 confirmed. |
| 3 | Human Borzoi final de-novo seq, no OOM | ✅ **PASS (qualified)** | Human `master_report.md` recommends an actual **200 bp de-novo Borzoi ISM sequence** (not the original's endogenous SERPINA1 fallback), using "AAVS1 hg38 524 kb flanks (real FASTA)" (fix #3). All 25 iterations ran; sequence recovered. **Qualifier:** succeeds only on a 141 GB **h200** — see "GPU VRAM" below. |
| 4 | Master report assembles | ✅ **PASS** | All three runs: `status` completed/designed, `success: true`, **`missing_reports: []`**, `master_report.json` + `.md` present (original: zebrafish master report missing, human listed `biologist` missing). Fix #2 confirmed. |

### Before → after (per case)

| Case | Original (2026-05-30) | Rerun (2026-06-02) |
|---|---|---|
| Zebrafish MHB 16 hpf | sequence produced, QC FAIL (composite 0.294, 10/10 off-targets above target), master report **missing** | sequence produced, QC **WARN** (composite 0.360, log_gap 0.250, **0 off-targets above target**), master report **assembled** |
| Human hepatocyte | de-novo seq **unrecoverable** (post-evolve CPU OOM) → SERPINA1 fallback | **de-novo seq recovered** & recommended; final log_gap −1.895 (weak, bounded run); ran on h200 |
| Mouse spinal cord | **infra-blocked**, all-`N` candidates, no optimized seq | full pipeline; **17/17 real candidates** + completed de-novo ISM (target 318.5 vs bg 466.0) |

**Sequence quality is still weak across all three** (zebrafish QC WARN 0.360; mouse QC FAIL 0.369; human log_gap −1.895, target < background) — **expected** for bounded single-seed 10–25-iter runs and honestly caveated by each agent. The verification target was *pipeline integrity*, which now passes end-to-end; none of these are wet-lab-ready.

### New issues surfaced (independent of the 8 fixes)

- **P1 — Borzoi VRAM OOM relocated, not eliminated.** Fix #6 patched the post-evolve CPU gather, but human Borzoi 524 kb ISM now OOMs on **GPU VRAM** *inside* `grelu.design.evolve` at iteration 1 (batched forward pass on full-524 kb context — amplified by fix #3 always building full-length context): "Tried to allocate 64 GiB" on a 40 GB GPU, 32 GiB on an 80 GB GPU. `seff` of the successful run shows only 20 GB *host* RAM used — the constraint is VRAM. It completes **only on a 141 GB h200**; the agent retries until it lands on one. **Fix:** cap `evolve`'s internal `batch_size`/chunk the per-iteration prediction, set `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`, and/or pin `--gres=gpu:h200`.
- **P1 — Blackwell `pro6000` GPUs (sm_120) incompatible** with the gReLu env's PyTorch (supports ≤ sm_90): `NVIDIA RTX PRO 6000 Blackwell … is not compatible`. Jobs landing on `gpu-i-1` (and similar) die ~30–44 s; the agent burns retries. **Fix:** `--exclude` the pro6000 nodes / add a `--constraint`, or upgrade PyTorch (cu12x build with sm_120).
- **P2 — `sae_seqlets` (comp-bio tfmodisco/SAE) fast-failed then retried** (`33560003_*` 6–9 s on `gpu-f-1`); a retry batch eventually succeeded (interpretation reports assembled). Likely the same GPU/VRAM lottery.
- **P2 — harness `run_summary.json` extraction gap:** the compact summary reports `model_used`/`objective_function: "unknown"` and `n_designs: 0` even though the real values are in `master_report.json`/`result_summary.txt`. Cosmetic (does not affect the agent's own report), but the harness's field extraction should be aligned to the live report schema.
- **P3 — benign launch artifact:** jobs inherited Claude Code's `$TMPDIR` (`/tmp/claude-5223/…`), so `slurmstepd` logged `Unable to create TMPDIR … Setting TMPDIR to /tmp`. Harmless (fell back to `/tmp`); avoided by launching outside the Claude Code shell or `unset`ting `TMPDIR` before submit.
- **note — one 38-min optimize failure** (`33557621`, `gpu-g-2`) failed with no captured stderr error after running 38 min; most likely a late VRAM OOM or preemption. The agent retried successfully, so it did not block the run.

### SLURM jobs (`seff`)

| Job | Case / step | State | Wall | Host mem (eff) | Node |
|---:|---|---|---|---|---|
| 33557742 | zebrafish DanioDecima optimize | COMPLETED | 43:07 | 0.99 GB (3.0% of 32G) | gpu-a-3 |
| 33557471 | mouse Borzoi predict | COMPLETED | 0:41 | 1.52 GB (1.9% of 80G) | gpu-b-1 |
| 33559695 | mouse Borzoi optimize | COMPLETED | 23:42 | 16.3 GB (20.4% of 80G) | gpu-h-7 (h200) |
| 33560772 | mouse ISM-final predict | COMPLETED | 0:37 | 0.44 GB | gpu-b-5 |
| 33557881 | human Borzoi ISM (v3) | COMPLETED | 1:02:05 | 20.5 GB (25.6% of 80G) | gpu-h-7 (h200) |
| 33557479 / 33557614 | mouse / human Borzoi optimize (early) | FAILED | 34 s / 44 s | — | gpu-b-1 / gpu-i-1 (Blackwell) |
| 33557692 / 33557813 | human Borzoi ISM v1 / v2 | FAILED | 39 s / 32 s | — | gpu-a-3 / gpu-f-2 (VRAM OOM) |
| 33557621 | mouse Borzoi optimize | FAILED | 38:26 | — | gpu-g-2 (no stderr; late OOM?) |
| 33560003_0..2 | comp-bio sae_seqlets | FAILED→retried | 6–9 s | — | gpu-f-1 |

Host RAM is massively over-provisioned everywhere (≤ 26% of request); the real resource is **GPU VRAM**. Recommended sizing for reruns: zebrafish DanioDecima `--mem=8G` is plenty; mammalian Borzoi optimize/ISM needs a **large-VRAM GPU (h200 141 GB preferred; ≥ 80 GB risky at 524 kb)** with `--mem=32G` host, `--time` ≥ 1.5 h for human at 25 iters.

### Bottom line

All 8 fixes are validated end-to-end. The three original **P0** blockers — SLURM input-path mismatch, role-report schema drift blocking master-report assembly, and mouse `N`-placeholder sequences — are **resolved**. The human Borzoi **P1 OOM is mitigated but relocated** to the evolve-internal GPU forward pass and currently depends on landing on a 141 GB h200; a follow-up (batch-size cap / VRAM-aware chunking) is needed before it runs reliably on common GPUs. Two new environment issues (Blackwell `pro6000` incompatibility; VRAM sizing) are documented above. Sequence *quality* remains weak as expected for the bounded budget — the production-scale rerun (100 iters, multi-seed, warm starts) remains the separate next step if wet-lab-ready candidates are wanted.

---

## Mitigations implemented — 2026-06-02

Both new infra issues were fixed (TDD; 10 new unit tests; full fast suite **829 passed / 4 failed**, the 4 being only the pre-existing deprecated-CODA registry tests).

### A — Blackwell GPU steering (configurable, no hardcoded nodes)

- `src/agenticcre/sdk/slurm_executor.py::_build_sbatch_command` now emits `--constraint`/`--exclude` from `slurm_config` **or** env vars `AGENTICCRE_SLURM_CONSTRAINT` / `AGENTICCRE_SLURM_EXCLUDE` (both unset → no behavior change).
- `src/agenticcre/agent.py` forwards `AGENTICCRE_SLURM_CONSTRAINT`, `AGENTICCRE_SLURM_EXCLUDE`, `AGENTICCRE_BORZOI_EVOLVE_BATCH` into the MCP subprocess (where SLURM submission happens).
- Operator usage on this cluster: `export AGENTICCRE_SLURM_EXCLUDE=<pro6000 nodes>` (or a `--constraint` of compatible GPU features) to keep gReLU jobs off Blackwell sm_120 nodes until PyTorch is upgraded.
- Tests: `tests/unit/test_slurm_executor_paths.py` (2), `tests/unit/test_motif_env_defaults.py` (1).

### B — Borzoi 524 kb VRAM OOM (fixed on a 40 GB GPU, not just h200)

`src/agenticcre/tools/grelu_tools.py`:
- Cap `grelu.design.evolve` `batch_size` to `BORZOI_EVOLVE_BATCH_SIZE` (default 4, env `AGENTICCRE_BORZOI_EVOLVE_BATCH`) for insertion-site models — the evolve loop now fits a 40 GB GPU.
- Re-predict the best-per-iteration sequences **one at a time** for insertion-site models (`predict_on_seqs` retains ~9 GiB of activation per 524 kb sequence; a batch of 4 needs ~37 GiB and OOMs at the attention `einsum`).
- `_free_cuda()` (`gc.collect()` + `torch.cuda.empty_cache()`) between evolve and re-predict and between chunks.
- `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` set at import (operator value respected).
- Tests: `tests/unit/test_grelu_tools.py` (6 — evolve-cap, eval-cap, free-cuda called/safe, alloc-conf default/respect).

**Real-hardware re-verify (4 rounds, same 40 GB a100 the original OOM'd on):**

| Round | Change under test | Result on 40 GB a100 |
|---|---|---|
| v1 | evolve batch cap only | evolve **fit** (iters 0–3); OOM moved to post-evolve re-predict (eval batch 8) |
| v2 | + eval cap 4 + `empty_cache` | same OOM — 36.87 GiB was *allocated/live*, not cached |
| v3 | + `gc.collect()` | same OOM — not a collectable cycle; the 36.87 GiB is the re-predict's *own* batch-4 forward |
| **v4** | **eval re-predict batch = 1** | ✅ **completed, no OOM** — real 524 kb de-novo sequence returned (`gpu-d-2`, 11:40) |

Net: the human Borzoi 524 kb de-novo ISM now completes on a **40 GB** GPU (criterion #3 upgraded from "h200-only" to "fits a 40 GB GPU"). Trade-off: the per-iteration evolve is slower at batch 4 and the re-predict is serial, but reliability is the goal; both are env-tunable. (Re-verify harness: `logs/reverify_borzoi_oom/{run_reverify.py,reverify.sbatch}` — gitignored scratch.)
