---
description: Submit one run_optimizer.py optimizer run as a right-sized GPU SLURM job (gReLu env; sm_120 node excluded).
argument-hint: <method> <outdir> [--time HH:MM:SS] [--mem 8G] [-- <run_optimizer overrides>]
---

Submit a single MHB optimizer run on GPU using the canonical matched config. Arguments: `$ARGUMENTS`
(method = `fastseqprop_ste` | `fastseqprop_gumbel` | `ledidi`; outdir = absolute path).

Do this:
1. Resolve the repo root of the worktree you're in as `WT`; `mkdir -p <outdir>`.
2. Submit via `sbatch` with these BAKED-IN defaults (never omit the first two):
   - `--partition=gpu --gres=gpu:1 --exclude=gpu-i-1` — `gpu-i-1` is a pro6000 / sm_120 card; gReLu's torch has no kernel for it and crashes with "no kernel image".
   - `--cpus-per-task=2 --mem=8G` — single-seq DanioDecima runs use <2.5 GB (see `slurm-resources.md`); only bump for ISM at high budget.
   - `--time=00:25:00` default for FSP/Ledidi single-seq; use several hours for ISM or high-budget SA/AdaLead (override with `--time`).
   - wrap command: `cd $WT && source scripts/activate_grelu.sh && export AGENTICCRE_EXECUTION_MODE=direct && python analysis/mhb-optimizer-benchmark/run_optimizer.py --method <method> --outdir <outdir>` plus any HP overrides the caller passed after `--` (e.g. `--lr 0.05 --temp-anneal 0.99 --tag <name>`).
   - Prefer writing a small sbatch script file over `--wrap` if the command has quoting (avoids shell-escaping headaches).
3. Print the submitted job id and suggest `/slurm-poll <jobid>` to watch it.

If any command fails with `bwrap: pivot_root: Invalid argument` (RHEL8 HPC sandbox), rerun it with the sandbox disabled.
