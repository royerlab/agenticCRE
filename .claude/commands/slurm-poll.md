---
description: Poll SLURM job(s) until terminal, print final state + resource use, then run seff and record right-sizing.
argument-hint: <jobid> [<jobid> ...]
---

Poll the given SLURM job id(s) until ALL reach a terminal state. Arguments: `$ARGUMENTS`

Do this:
1. Loop on `sacct -j <id> --format=JobID,JobName,State,Elapsed,MaxRSS -n` for each id until its State is one of COMPLETED / FAILED / TIMEOUT / CANCELLED. Sleep ~30 s between polls; for multi-hour jobs keep each bash call under 10 min and re-poll across calls.
   - **Do NOT** conclude "done" from an empty `squeue | grep <name>` — job names are not a reliable filter (a workflow/agent may rename jobs). Verify via `sacct` State (or `squeue -u $USER` with no name filter). See `feedback_partial_slurm_reads.md`.
2. When all jobs are terminal, print a summary table: JobID, State, Elapsed, MaxRSS.
3. For each COMPLETED job run `seff <id>`; per the workspace SLURM-monitoring workflow, record CPU/mem/time efficiency in the `slurm-resources.md` memory and flag over-provisioning (memory, CPU, or walltime efficiency < 50%) with a right-sized recommendation.

If a command hits `bwrap: pivot_root: Invalid argument` (RHEL8 HPC sandbox), rerun it with the sandbox disabled.
