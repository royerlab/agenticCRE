# MHB @ 16hpf — Full-Pipeline Agent Demo (run 2)

The first clean **end-to-end** `AgenticCREAgent` design run for the zebrafish midbrain-hindbrain boundary at 16 hpf — the paper's main-figure demo. Produced after the bug fixes in PR #186 (the earlier #183-era run hit the slurm-race / ISM-timeout / empty-Pareto bugs).

## 👀 Quick look
Open **[`run2_full_pipeline_trace.html`](run2_full_pipeline_trace.html)** in a browser — a self-contained walkthrough of the whole run: the agent's ranked picks + Pareto front up top, then all **103 tool calls** across the four roles (biologist · ai-ml-scientist · comp-biologist · orchestrator) with reasoning, args, and results.

## Pipeline (what the agent did)
1. **Biologist discovery** → 12 endogenous candidates (top anchor `en2b` promoter, chr2:29,975,673, V3 MHB z=9.55).
2. **Same-seed multi-objective ISM sweep** → 2 seeds (`random_seed42`, `en2b` warm-start) × 3 objectives (`log_gap`, `simple`, `target_only`) = 6 designs, 100 iters each, parallel GPU jobs.
3. **Comp-biologist uniform re-score** → all sequences scored at the same locus so they're comparable.
4. **Pareto + the agent's own ranked top-3** → master report.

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
- **Polygraph naturalness/OOD values predate the fix** — any naturalness/OOD polygraph values in `run2_full_pipeline_trace.html` were produced by a synthetic-reference fallback (unseeded random reference) and are INVALID; do not cite them. See `docs/superpowers/specs/2026-07-23-polygraph-real-references-design.md`.
- `final_sequences.fasta` was not written by this run (a known minor `_write_final_sequences` nit; the sequences live in `ranked_candidates.csv` + `master_report.json` + the `ism_*.csv` trajectories).
- 5 of 6 ISM designs entered the Pareto (one child job didn't finish in time); the analysis is over the 5 completed designs + the endogenous candidates.
