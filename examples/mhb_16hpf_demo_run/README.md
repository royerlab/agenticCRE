# MHB @ 16hpf — Full-Pipeline Agent Demo (run 2)

The first clean **end-to-end** `AgenticCREAgent` design run for the zebrafish midbrain-hindbrain boundary at 16 hpf — the paper's main-figure demo. Produced after the bug fixes in PR #186 (the earlier #183-era run hit the slurm-race / ISM-timeout / empty-Pareto bugs).

## 👀 Quick look
Open **[`run2_full_pipeline_trace.html`](run2_full_pipeline_trace.html)** in a browser — a self-contained walkthrough of the whole run: the agent's ranked picks + Pareto front up top, then all **103 tool calls** across the four roles (biologist · ai-ml-scientist · comp-biologist · orchestrator) with reasoning, args, and results.

## Pipeline (what the agent did)
1. **Biologist discovery** → 12 endogenous candidates (top anchor `en2b` promoter, chr2:29,975,673, V3 MHB z=9.55).
2. **Same-seed multi-objective ISM sweep** → 2 seeds (`random_seed42`, `en2b` warm-start) × 3 objectives (`log_gap`, `simple`, `target_only`) = 6 designs, 100 iters each, parallel GPU jobs.
3. **Comp-biologist uniform re-score** → all sequences scored at the same locus so they're comparable.
4. **Pareto + the agent's own ranked top-3** → master report.

## Endogenous sequence handoff

The Biologist and AI/ML Scientist entries in the [archived report](session_20260609_222330_c69322ed/master_report.json) agree on the gene, coordinates and sequence for all 12 endogenous candidates. Eleven are windows from ATAC peaks. Their sequences match the GRCz11 reference at the recorded 0-based, half-open coordinates.

One example connects all three observations in the same run. In the local Zebrahub 16 hpf comparison, `pou3f3b` ranked sixth for differential expression. The Biologist recorded a linked peak and its 200 bp window at `chr6:14949022-14949222`. The AI/ML Scientist recorded the identical sequence and a mean prediction of 0.05580 across 304 Zebrahub Decima tracks. That aggregate cannot establish target-cell activity by itself. The public CELLxGENE Discover expression runs and the DanioCell checkpoint have separate validation requirements.

## Result — the objective trade-off (the figure)

| Pick (role) | Design | T (activity) | log_gap (specificity) |
|---|---|--:|--:|
| max activity | `ism_2_random_seed42_target_only` | **6.56** | 0.12 |
| max specificity | `ism_0_random_seed42_log_gap` | 1.41 | **1.21** |
| balanced (max simple-gap) | `ism_4_en2b_simple` | 4.28 | 0.65 |

`target_only` maximizes MHB activity but leaks (low log_gap); `log_gap` maximizes specificity; `simple` balances both — exactly why the multi-objective sweep matters.

## File guide (`session_20260609_222330_c69322ed/`)
- `master_report.{json,md}` — the deliverable: Pareto front, `ranked_candidates`, `final_picks`, agent summary.
- `tool_calls.jsonl` — every tool call (tool, id, role). `observation_log.jsonl` — per-call reasoning + args + result + risk + role.
- `{biologist,ai-ml-scientist,comp-biologist}_observation_log.jsonl` / `_reasoning.jsonl` / `_reasoning_review.md` — per-role traces (the `_reasoning.jsonl` is the untruncated `record_step` reasoning; `_reasoning_review.md` is the graded `agenticcre review` output).
- `biologist_report.json` / `ml_prediction_report.json` / `interpretation_report.json` — per-role structured reports.
- `ism_*.csv` — the 6 ISM optimization trajectories (one per seed × objective).
- `ranked_candidates.csv` — the Pareto-ranked table. `reasoning_trace.json` / `transcript.md` — full trace / human-readable conversation.

## Provenance
- **Run:** SLURM job 33909994, 2026-06-10, model `claude-opus-4-7`, ~4h31m, $8.33. Scratch run dir: `…/mhb_16hpf_demo/20260609_222328_bd405893/`.
- **Code:** branch `mhb-demo-followup` / PR #186 (multi-objective sweep + Pareto ranking + the 3 bug fixes + cost instrumentation).
- Re-render the HTML for any session: `python scripts/e2e-tests/render_mhb_trace_html.py --session <dir> --out trace.html --log-file observation_log.jsonl --report master_report.json --all-roles`.

## Caveats
- **The biologist pre-screened by model score in this run, which D-11 forbids** (issue #252, fixed after this run). The biologist agent held `predict_activity` and called it 17 times on its own candidates. Its `record_step` reasoning names the act: "Pre-screen the 11 endogenous ATAC-anchored candidates with Decima", and "the audit-grade MHB-specific activity readout the ML scientist will use to rank warm-start seeds" — the second is the D-13 forward pass, run by the wrong role. `master_report.json` carries the residue: `decima_prescreen_{mean,max,min,std}` on the biologist candidates, plus `decima_task_idx_mhb_16hpf`, `decima_cargo` and `decima_target_track_value` in the gitignored `biologist_report.json`. None of those keys are in `RECOMMENDED_PROVENANCE_KEYS`.

  **The candidate ranking is unaffected.** `rank_formula` in this report is `0.40*de_rank_norm + 0.25*lit_norm + 0.15*atac_norm + 0.20*specificity_z_norm` — the prescreen values never entered `rank_score`, and no candidate was dropped on them (the one documented drop, fgf8a, cites V3 z-scores). So the D-12 claim that biological selection used DE rank, literature and ATAC/specificity holds for this run. What fails is D-11's role separation: the biologist should not have run the predictor at all. The tool grant is closed on `main`; the numbers above are left in place as the historical record.
- **Polygraph naturalness/OOD values predate the fix** — any naturalness/OOD polygraph values in
  `run2_full_pipeline_trace.html` were produced by a synthetic-reference fallback (unseeded random
  reference) and are INVALID; do not cite them. See
  `docs/superpowers/specs/2026-07-23-polygraph-real-references-design.md`. The public correction
  is `docs/limitations.md` section 3.

  **Widened 2026-09-17. The same values are in three more tracked files in this bundle** and were
  not covered by the sentence above: `session_20260609_222330_c69322ed/result_summary.txt` prints
  `naturalness: 0.9223`, and `session_20260609_222330_c69322ed/master_report.json` carries the
  seven scores plus a `polygraph_caveat` field, twice. All of them are invalid.

  **One residual conclusion is also withdrawn.** The `polygraph_caveat` field advises treating the
  result as "no OOD outlier flagged". That is still a conclusion the scorer cannot support: its own
  reference held `n_natural=1` against `n_synthetic=6`, so a flat 0.922-0.924 panel is what you
  would see whether or not an outlier was present, and the absence of a flag is therefore not
  evidence that no outlier exists. Nothing about out-of-distribution status is measured here, in
  either direction.
- `final_sequences.fasta` was not written by this run (a known minor `_write_final_sequences` nit; the sequences live in `ranked_candidates.csv` + `master_report.json` + the `ism_*.csv` trajectories).
- 5 of 6 ISM designs entered the Pareto (one child job didn't finish in time); the analysis is over the 5 completed designs + the endogenous candidates.
