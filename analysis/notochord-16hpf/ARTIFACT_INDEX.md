# Notochord @ 16hpf — artifact index

Map of every artifact from this effort: **committed** (public-safe, on `main`) and
**gitignored on HPC scratch** (raw logs / traces / heavy data). Scratch base:
`/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/`

## The three runs

| Run | What | Job(s) | Scratch dir |
|-----|------|--------|-------------|
| 1 | MHB-default agentic design (full pipeline + revise) | `34656296` | `notochord_16hpf/job_34656296/session_20260701_234910_3be1390a/` |
| 2 | Cross-locus re-optimization (direct ISM) + off-target audit | array `34658342`, audit `34675013` | `notochord_16hpf_multisite/direct_34658342/` |
| 2b | Cross-locus **agentic attempt that silently no-op'd** | `34657646` | `notochord_16hpf_multisite/job_34657646/session_*/` |

## Committed (browse on `main` / in this worktree)

| File | Contents |
|------|----------|
| `reasoning_trace.html` | **Run 1 agent reasoning/observation stream — open first** |
| `master_report.md` | Run 1 agent's final proposal (top-3, evidence, caveats) |
| `methods_summary.md` | Run 1 methods paragraph |
| `README.md` | Run 1 overview + corrected recommendations |
| `sequences/final_sequences.fasta` | 23 Run-1 sequences (20 endogenous + 3 ISM), T/B/log_gap in headers |
| `sequences/ranked_candidates.csv` | Run 1 ranked metrics table |
| `run_notochord_16hpf.sbatch` | Run 1 launcher |
| `multisite/README.md` | Cross-locus table + **off-target audit FAIL** writeup |
| `multisite/cross_locus_comparison.csv` | T/B/gap per (warm-start × locus) |
| `multisite/multisite_sequences.fasta` | 4 cross-locus ISM designs |
| `multisite/offtarget_audit.json` | Per-celltype 50%-rule audit (flags + top5; FAIL verdicts) |
| `multisite/run_one_ism.py`, `submit_multisite_ism_array.sh` | Cross-locus ISM launcher |
| `multisite/run_offtarget_audit.py`, `submit_offtarget_audit.sh` | Off-target audit launcher |
| `figures/` | SI figures (off-target heatmap etc.) |
| `docs/lessons/agentic-headless-run-gotchas.md` | 5 operational lessons (separate PR) |

## Gitignored on HPC scratch — "what the agent proposed" (Run 1)

Dir: `notochord_16hpf/job_34656296/session_20260701_234910_3be1390a/`

| File | The agent's proposal / reasoning |
|------|----------------------------------|
| `transcript.md`, `reasoning_trace.{md,json}` | Full conversation + reasoning trace |
| `{biologist,ai-ml-scientist,comp-biologist}_reasoning.jsonl` | Per-role `record_step` reasoning |
| `observation_log.jsonl` | Every tool call + reasoning |
| `biologist_report.json`, `candidates_prescreen.csv` | Biologist → 20 endogenous candidates |
| `ml_prediction_report.json` (+ `.round_0.json`), `ism_r1_seed*_mingap.csv`, `ism_random_seed*_v3.csv` | ML-scientist → ISM designs, objectives, trajectories |
| `interpretation_report.json` (+ `.round_0.json`), `full_profiles.json` | Comp-biologist → off-target audit, per-celltype profiles, revise signal |
| `{role}_reasoning_review.md`, `reasoning_grading.csv`, `reasoning_summary.md` | `agenticcre review` gradeable artifacts |
| `master_report.json`, `qc_report.json`, `final_sequences.fasta` | Final proposal + QC |
| `cost_breakdown.json` | Token/$ per role |

## Gitignored on HPC scratch — cross-locus (Run 2)

Dir: `notochord_16hpf_multisite/direct_34658342/`
- `result_{ihhb,col2a1b}_{pIGLET14a,pIGLET24b}.json` — optimized design + T/B per (warm-start × locus)
- `ism_*.csv` — 4 ISM trajectories
- `offtarget_audit/offtarget_audit.json` — audit result
- `offtarget_profiles.csv` — full per-celltype % of target for all designs (heatmap source)

## Figure-ready data

- **SI Panel B — off-target heatmap** (celltype × design, % of target): `multisite/offtarget_profiles.csv` → `figures/offtarget_heatmap.{png,pdf}`
- **SI Panel A — cross-locus activity** (T at MHB vs pIGLET14a vs pIGLET24b, log): `multisite/offtarget_profiles_summary.json` → `figures/crosslocus_activity.{png,pdf}`
- **ISM trajectories**: `ism_*.csv`
- All Decima scores are **Zebrahub Decima (V2)** — name the checkpoint in every caption (per CLAUDE.md).

## PRs
- #215 (MERGED) — Run 1 + Run 2 bundles
- #217 (open) — `docs/lessons/` + audit corrections + this index + heatmap
