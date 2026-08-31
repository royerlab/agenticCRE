# Gotchas: headless agentic design runs + Decima ISM on SLURM

Operational lessons from headless `agenticcre design` runs (notochord@16hpf, 2026-07).
These are failure modes that pass silently — exit code 0 / "COMPLETED" — so they
cost hours if you trust job status alone.

## 1. A headless agentic run can exit 0 having done NO real work

**Symptom.** `agenticcre design "<goal>" --no-ui --engine sdk` finishes in ~2 min
with `Status: COMPLETED (analysis task)`, a `master_report.md`, and exit 0 — but
**no `decima_optimize` ever ran** (empty `ism_csv/`, empty `sacct` for child
jobs), and the "report" is just the orchestrator's to-do list.

**Cause.** The orchestrator delegated the optimization to the ml-scientist
"in the background" and told itself *"the harness will wake me automatically —
no polling needed."* There is **no such background-completion mechanism** inside
a single `AgenticCREAgent.run()`; the delegated sub-agent must run to completion
within the turn loop. The run ended before any ISM was submitted. It was also
mis-classified as an *analysis* task rather than a *design* task.

**Trigger.** An over-prescriptive goal that scripts the orchestration —
"skip discovery, write a stub `biologist_report.json`, delegate to the
ml-scientist, then produce a master report." A plain design-framed goal
("design a synthetic enhancer for X at Y") runs the full pipeline correctly.

**Guidance.**
- **Verify actual tool execution, not exit status** — check `ism_csv/` for
  trajectory CSVs and `sacct`/`squeue` for child `agenticcre_decima_optimize`
  jobs before trusting a "COMPLETED" design run.
- Keep design goals **task-framed, not delegation-scripted**. Don't instruct the
  orchestrator to write stubs or delegate "in the background."
- For a **mechanical re-optimization of known sequences** (e.g. re-running a
  prior winner at a new insertion site), skip the agent entirely and call
  `decima_optimize` directly (one GPU job per config) — deterministic, can't
  silently no-op. See `analysis/notochord-16hpf/multisite/run_one_ism.py`.

## 2. DanioDecima direct-mode ISM reports SLURM "FAILED exit 135" but the results are valid

**Symptom.** A GPU ISM job (`AGENTICCRE_EXECUTION_MODE=direct`) shows SLURM
`State=FAILED, ExitCode=135`, yet its trajectory CSV and result JSON are fully
written and the `.out` ends with the normal `DONE ... T=... B=...` line.

**Cause.** Exit 135 = 128 + 7 = **SIGBUS** (`Bus error (core dumped)`) during
CUDA/Python interpreter **teardown**, *after* the optimization has finished and
written its outputs. It is benign end-of-process noise (torch/CUDA + NFS on
exit), not a computation failure.

**Guidance.**
- **Do not resubmit on exit 135** if the `.out` shows the final `DONE` line and
  the `result_*.json` exists — the science is complete.
- To silence it, end the launcher with `os._exit(0)` (skips teardown) or append
  `|| true` after the `python` call in the sbatch script.

## 3. Don't read a failed/partial child-batch as "the run is broken"

During a live run, the ml-scientist submitted 2 batches of ISM child jobs that
failed on a transient `configs/paths.yaml` resolution race (`decima_src` not
resolved → `DecimaModel.__init__() got an unexpected keyword argument
'init_mode'`), then **self-healed** and a third batch ran fine. Inspecting only
the failed batches (or an empty `squeue | grep <prefix>`) reads as "broken."
**Check live `squeue -u $USER` for running/resubmitted child jobs and the newest
trajectory CSVs before concluding a run is dead.**

## 4. Optimized enhancer activity does NOT transfer across insertion sites

Re-optimizing the notochord@16hpf winners at the safe-harbor loci gave target
activity **2–6× lower** than the same warm-starts optimized at the Decima default
MHB locus (ihhb T: 10.36 @ MHB → 3.27 @ pIGLET14a → 1.80 @ pIGLET24b). The MHB
default is an unusually favorable/accessible context, so its absolute T
**overpromises** for a real knock-in. **Always re-optimize (not just re-predict)
at the intended insertion site**; the flanking context is baked into the Decima
524 kb window via `decima_optimize(insertion_site=...)`. For notochord@16hpf,
pIGLET14a > pIGLET24b. Full comparison: `analysis/notochord-16hpf/multisite/`.

## 5. Aggregate gap/log_gap hides a broad off-target shoulder — always run the per-celltype 50% audit

The pIGLET14a re-optimized designs looked healthy on aggregate metrics
(`log_gap` 0.57–0.71, `background_mean` ~1.5), but the mandatory per-celltype
off-target audit (re-predict → does any 16hpf cell type exceed 50% of the
notochord target?) **FAILED both**: 12–20 of 24 cell types sat at 50–65% of
target. `min_gap` with `top_k=1` only penalizes the single worst off-target per
step, leaving the rest of the background as an unsuppressed shoulder; at a
low-activity locus (target ~3 vs ~10 at MHB) that shoulder clears 50%. The
aggregate mean never revealed it. This is the concrete restatement of the
existing rule (`docs/lessons/objective-function-evaluation-protocol.md`): the
per-celltype re-prediction is mandatory and can overturn an aggregate-metric
recommendation. It did here — the earlier "ship col2a1b_pIGLET14a" call was
reversed by the audit.
