# Notochord enhancer @ 16hpf — agentic design

Headless AgenticCRE run for the goal **"design synthetic enhancer for zebrafish notochord in 16hpf stage"**.

- **Organism / assembly:** *Danio rerio* (GRCz11) · **Target:** notochord · **Timepoint:** 16hpf
- **Engine:** SDK-native `AgenticCREAgent` (biologist → ai-ml-scientist → comp-biologist), `--engine sdk --no-ui`, model `claude-opus-4-7`
- **Coordinator job:** SLURM `34656296` (CPU coordinator + child GPU ISM jobs), wall 9h09m, COMPLETED
- **Insertion site of this run:** Decima **default MHB locus** (chr4:29480218) — see caveat #1

## Recommended designs (agent's cross-population ranking)

| Rank | Design | Warm-start | T_mean | log_gap | Worst off-target | Verdict |
|------|--------|-----------|-------:|--------:|------------------|---------|
| 1 | `r1_seedY_ihhb` | *ihhb* (Indian Hedgehog b) | **10.36** (~207× endogenous) | 1.09 | adaxial 47.7% ✅ | **Ship to wet lab** |
| 2 | `r1_seedX_col2a1b` | *col2a1b* (notochord ECM) | 7.59 | 1.03 | paraxial mesoderm 49.4% ✅ | Backup / diversifier |
| 3 | `r1_seedZ_tbxta` | *tbxta* (Brachyury) | 1.6 | 0.76 | 3/5 off-targets >50% ❌ | Diagnostic only — do not ship |

Pipeline ran **1 revise round**: Round-0 random-seed `log_gap` ISM was rejected by the comp-biologist for off-target dominance (paraxial mesoderm 73% of target) + RNG seed collapse; Round-1 used endogenous warm-starts + `min_gap` → HIGH-severity count 3→0. The 20 endogenous candidates all sit at T≈0.05 (expected ~200× endogenous ceiling, not a defect).

## Caveats before wet-lab
0. **Polygraph naturalness/OOD values predate the fix** — any naturalness/OOD polygraph values in `reasoning_trace.html`, `interpretation_report.json`, or `interpretation_report.round_0.json` were produced by a synthetic-reference fallback and are INVALID; do not cite them. The run's own record states the cause: the round-1 `polygraph_small_reference` issue reads "polygraph_score returned n_natural=1, n_synthetic=2 for zebrafish_enhancers reference set" — a 3-sequence reference of which 2 were synthetic. Commit `b5ddc41` (2026-07-23) dropped the synthetic path; this run is dated 2026-07-02. Each JSON carries a `_contamination_warning` key listing every affected field. Two consequences: the `qc_composite_top3` composite scores are **derived** from the contaminated naturalness component and are equally invalid; and the claim that "warm-starting from endogenous did not improve naturalness, refuting the hypothesis" — which appears both in `revise_delta_summary` item (3) and in the `polygraph_small_reference` description — is **void rather than reversed**, because it compares values from the contaminated scorer. Do not restate it. See PR #228. The design spec for the fix is not part of the public release; the public correction is `docs/limitations.md` section 3.
   *Pipeline finding worth citing:* the comp-biologist detected the tiny reference set, described it accurately, then rated it LOW severity ("this is a caveat only") and drew a conclusion from the numbers anyway. The QC layer caught the problem and under-weighted it — the contamination was recorded and dismissed, never hidden.
1. **Insertion site** — all ISM ran at the Decima default MHB locus, **not** pIGLET14a/24b. Re-optimize at the intended safe-harbor site before cloning (sequences diverge). → **Cross-locus follow-up done: [`multisite/`](multisite/)** (SLURM array `34658342`, pIGLET14a + pIGLET24b). Findings: (a) safe-harbor activity is **2–6× lower** than the MHB numbers here (MHB is an unusually favorable context — T=10.36 overpromises for a pIGLET knock-in); (b) the **off-target audit FAILS both pIGLET14a designs** (12–20 of 24 celltypes >50% of target) — neither is ship-ready. The MHB-default `r1_seedY_ihhb` is the only design passing the audit (worst off-target 47.7%), but it's at chr4, not a safe-harbor site. See [`multisite/`](multisite/).
2. **Motif-DB gap** — only JASPAR2024 was available; T-box/Fox/Sox9 (notochord-canonical) could not be scanned. QC WARN reflects this coverage gap, not negative biology.

## Artifacts

**Committed here (public-safe summaries):**
- `master_report.md` — full agent report (population summary, top-3, evidence, caveats)
- `methods_summary.md` — methods paragraph
- `reasoning_trace.html` — browsable reasoning/observation trace (485 KB, self-contained)
- `sequences/final_sequences.fasta` — 23 sequences (20 endogenous @ T≈0.05 + 3 ISM designs), headers carry T/B/log_gap/pareto flags
- `sequences/ranked_candidates.csv` — ranked table with target/background/gap metrics
- `run_notochord_16hpf.sbatch` — the exact coordinator launch script (reproducibility)
- `interpretation_report.json` / `interpretation_report.round_0.json` — comp-biologist structured findings for both revise rounds; the evidence for the HIGH-count 3→0 self-correction. Each carries a `_contamination_warning` key — see caveat 0

**Gitignored, on HPC scratch** (raw logs / heavy / regenerable):
`/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/notochord_16hpf/job_34656296/`
- `session_.../{reasoning_trace.json, transcript.md, observation_log.jsonl, tool_calls.jsonl, *_reasoning.jsonl, *_reasoning_review.md, reasoning_grading.csv}` — full raw trace + review artifacts
- `session_.../{master_report.json, qc_report.json, biologist_report.json, ml_prediction_report*.json, full_profiles.json}` — raw report JSON. (`interpretation_report*.json` moved to the committed list above.)
- `session_.../ism_random_seed{A,B,C}_v3.csv` (Round-0 log_gap, rejected) + `ism_r1_seed{X,Y,Z}_*_mingap.csv` (Round-1, accepted) — ISM trajectories
- `ism_csv/` — child ISM SLURM job dirs (`slurm_%j.out/.err`) + `mcp_diagnostics.log`

## Reproduce
```bash
cd <this worktree>
sbatch analysis/notochord-16hpf/run_notochord_16hpf.sbatch   # coordinator; child GPU jobs auto-submitted
```
