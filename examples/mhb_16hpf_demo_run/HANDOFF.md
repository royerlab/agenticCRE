# Handoff — MHB @ 16hpf full-pipeline agent demo (run 2)

Full filepaths for every output of the paper's main-figure demo run, so another
Claude Code session can locate the reasoning traces, ISM trajectories, and
decisions without re-deriving anything.

## What this run was
- **Run:** SLURM job `33909994`, 2026-06-10, ~4h31m, **$8.33**, exit 0.
- **Model:** `claude-opus-4-7` (orchestrator + biologist + ai-ml-scientist + comp-biologist).
- **Task:** design synthetic enhancers for the zebrafish **midbrain–hindbrain boundary (MHB)** at **16 hpf**, `chr4 MHB_default` locus, EBFP cargo.
- **Pipeline (4 steps):** biologist discovery (12 endogenous candidates, top anchor `en2b`) → same-seed multi-objective ISM sweep `{random_seed42, en2b}` × `{log_gap, simple, target_only}` = 6 designs @100 iters → comp-biologist uniform re-score of all sequences → Pareto front + ranked top-3 in the master report.
- **Result (the objective trade-off — the figure):** `ism_random_seed42_target_only` T=6.56/log_gap=0.12 (max activity, off-target-dominant); `ism_random_seed42_log_gap` T=1.41/log_gap=1.21 (max specificity); `ism_en2b_simple` T≈4.3/log_gap≈0.65 (balanced). This clean trade-off across objectives is why the multi-objective sweep matters.

The same run exists in two places: a **committed, browsable summary on `main`** and the **full raw outputs on scratch** (gitignored — raw `.jsonl`/`.json` logs are kept off the public repo).

## Session roots
```
COMMITTED (on main; stable, greppable, travels with the repo):
  /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/examples/mhb_16hpf_demo_run/

SCRATCH (full raw outputs; HPC only, gitignored):
  /hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/mhb_16hpf_demo/20260609_222328_bd405893/session_20260609_222330_c69322ed/
```
(Other scratch dirs under `.../mhb_16hpf_demo/`: `20260609_153245_74c60fef/` = run 1, the buggy $39 run; `20260609_142436_882fadc2/` = an earlier abort. Run 2 above is canonical.)

## Table 1 — Committed on `main` (read these first)

| What it is | Full path |
|---|---|
| Browsable full-run trace (all tool calls + reasoning, 4 roles) | `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/examples/mhb_16hpf_demo_run/run2_full_pipeline_trace.html` |
| Run overview / file guide | `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/examples/mhb_16hpf_demo_run/README.md` |
| **Decision & picks (readable)** | `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/examples/mhb_16hpf_demo_run/session_20260609_222330_c69322ed/master_report.md` |
| Full structured master report | `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/examples/mhb_16hpf_demo_run/session_20260609_222330_c69322ed/master_report.json` |
| Human-readable conversation transcript | `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/examples/mhb_16hpf_demo_run/session_20260609_222330_c69322ed/transcript.md` |
| Graded per-step reasoning (CSV) | `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/examples/mhb_16hpf_demo_run/session_20260609_222330_c69322ed/reasoning_grading.csv` |
| Reasoning summary | `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/examples/mhb_16hpf_demo_run/session_20260609_222330_c69322ed/reasoning_summary.md` |
| Biologist reasoning review (graded) | `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/examples/mhb_16hpf_demo_run/session_20260609_222330_c69322ed/biologist_reasoning_review.md` |
| ML-scientist reasoning review (graded) | `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/examples/mhb_16hpf_demo_run/session_20260609_222330_c69322ed/ai-ml-scientist_reasoning_review.md` |
| Comp-biologist reasoning review (graded) | `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/examples/mhb_16hpf_demo_run/session_20260609_222330_c69322ed/comp-biologist_reasoning_review.md` |
| Ranked candidates table | `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/examples/mhb_16hpf_demo_run/session_20260609_222330_c69322ed/ranked_candidates.csv` |
| Methods summary | `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/examples/mhb_16hpf_demo_run/session_20260609_222330_c69322ed/methods_summary.md` |
| Result summary | `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/examples/mhb_16hpf_demo_run/session_20260609_222330_c69322ed/result_summary.txt` |
| ISM trajectory — random seed42, log_gap | `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/examples/mhb_16hpf_demo_run/session_20260609_222330_c69322ed/ism_random_seed42_log_gap.csv` |
| ISM trajectory — random seed42, simple | `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/examples/mhb_16hpf_demo_run/session_20260609_222330_c69322ed/ism_random_seed42_simple.csv` |
| ISM trajectory — random seed42, target_only | `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/examples/mhb_16hpf_demo_run/session_20260609_222330_c69322ed/ism_random_seed42_target_only.csv` |
| ISM trajectory — en2b warm-start, log_gap | `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/examples/mhb_16hpf_demo_run/session_20260609_222330_c69322ed/ism_en2b_log_gap.csv` |
| ISM trajectory — en2b warm-start, simple | `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/examples/mhb_16hpf_demo_run/session_20260609_222330_c69322ed/ism_en2b_simple.csv` |
| ISM trajectory — en2b warm-start, target_only | `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/examples/mhb_16hpf_demo_run/session_20260609_222330_c69322ed/ism_en2b_target_only.csv` |

## Table 2 — Scratch only (raw logs; NOT in the repo)

Root: `/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/mhb_16hpf_demo/20260609_222328_bd405893/session_20260609_222330_c69322ed/`

| What it is | Full path |
|---|---|
| **Full structured reasoning trace** | `.../session_20260609_222330_c69322ed/reasoning_trace.json` |
| Every tool call + reasoning + args + result + risk + role | `.../session_20260609_222330_c69322ed/observation_log.jsonl` |
| Tool-call log (tool, id, role) | `.../session_20260609_222330_c69322ed/tool_calls.jsonl` |
| Biologist raw obs log | `.../session_20260609_222330_c69322ed/biologist_observation_log.jsonl` |
| Biologist untruncated reasoning | `.../session_20260609_222330_c69322ed/biologist_reasoning.jsonl` |
| ML-scientist raw obs log | `.../session_20260609_222330_c69322ed/ai-ml-scientist_observation_log.jsonl` |
| ML-scientist untruncated reasoning | `.../session_20260609_222330_c69322ed/ai-ml-scientist_reasoning.jsonl` |
| Comp-biologist raw obs log | `.../session_20260609_222330_c69322ed/comp-biologist_observation_log.jsonl` |
| Comp-biologist untruncated reasoning | `.../session_20260609_222330_c69322ed/comp-biologist_reasoning.jsonl` |
| Biologist structured report | `.../session_20260609_222330_c69322ed/biologist_report.json` |
| ML-scientist prediction report | `.../session_20260609_222330_c69322ed/ml_prediction_report.json` |
| Comp-biologist interpretation report | `.../session_20260609_222330_c69322ed/interpretation_report.json` |
| Run metadata (usage, cost, num_turns) | `.../session_20260609_222330_c69322ed/metadata.json` |

## Best entry points
- **Browse the whole run visually:** open `run2_full_pipeline_trace.html` (Table 1).
- **What the agent decided and why:** `master_report.md` (Table 1).
- **Raw, untruncated step-by-step reasoning:** `reasoning_trace.json` + `observation_log.jsonl` (Table 2, scratch only).

## Caveats
- `final_sequences.fasta` is **0 bytes** (a known `_write_final_sequences` nit) — the designed sequences live in `ranked_candidates.csv` + `master_report.json` + the six `ism_*.csv` trajectories instead.
- On scratch, `.../20260609_222328_bd405893/ism_csv/` holds only leftover staging tmp dirs + `mcp_diagnostics.log`; the actual 6 ISM CSVs landed in the **session dir** (both locations above).
- 5 of 6 ISM designs entered the Pareto (one child job didn't finish in time); the analysis is over the 5 completed designs + the endogenous candidates.

## Re-running / re-rendering
The live demo pipeline is in the `agenticCRE-mhb-agent-demo` worktree at `scripts/demos/mhb_16hpf/` (branch `mhb-agent-demo`):
```
# full GPU demo (CPU coordinator + 6 parallel GPU ISM jobs)
sbatch scripts/demos/mhb_16hpf/submit_mhb_demo.sh
# biologist-only pre-ISM (login node)
python scripts/demos/mhb_16hpf/zebrafish_mhb_16hpf_pre_ism.py --model claude-opus-4-7
# re-render any session to HTML
python scripts/demos/mhb_16hpf/render_mhb_trace_html.py \
    --session <RUN_DIR>/session_* --out trace.html \
    --log-file observation_log.jsonl --report master_report.json --all-roles
```
Outputs land under `$AGENTICCRE_MHB_RESULTS_ROOT/mhb_16hpf_demo/<run_id>/` (default `/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results`).
