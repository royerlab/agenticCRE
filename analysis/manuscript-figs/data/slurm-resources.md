# SLURM resource observations — manuscript figure jobs

Recorded per the workspace rule: after a job completes, run `seff`, compare requested against
actual, and write down what the next run should ask for.

## 2026-10-23 — notochord endogenous re-scoring (Figure 1c baseline)

Four jobs scored 200 bp elements through DanioDecima on the pIGLET14a reporter scaffold.
Each job loads the checkpoint once, then runs 6 to 52 forward passes.

| Job | Name | GPU | State | Wall | CPU eff | Mem used | Mem eff |
|---|---|---|---|---|---|---|---|
| 37567008 | noto_endo_rescore | RTX A6000 | COMPLETED | 43 s | 22.1% of 2 cores | 460 MB | 3.7% of 12 GB |
| 37567063 | noto_leader_ab | RTX A6000 | COMPLETED | 30 s | 41.7% of 2 cores | 933 MB | 7.6% of 12 GB |
| 37567266 | noto_noise | A40 | COMPLETED | 39 s | 19.2% of 2 cores | 2.15 GB | 17.9% of 12 GB |
| 37567353 | noto_batch | RTX A6000 | COMPLETED | 24 s | 35.4% of 2 cores | not sampled | — |

Job 37567353 ran for 24 s, which is shorter than the accounting sampler's interval, so `seff`
reports 12 KB. Read the 2.15 GB from job 37567266 as the peak for this job shape.

A fifth job, 37567143, asked for an A100 and was cancelled while pending. The A6000 and A40
queues were empty and gave an immediate start.

### Correction to the earlier entry in this file

An earlier version of this section stated that these jobs ran on CPU, that no GPU was
allocated or needed, and that a GPU should not be requested for work of this size. That is
wrong for jobs 37567008 and 37567063, and the record contradicts it on three counts:

- `sacct -o AllocTRES` reports `gres/gpu=1` on both jobs.
- Both job logs print `NVIDIA RTX A6000, 49140 MiB` from `nvidia-smi`.
- Both logs print `Device: cuda` from the DanioDecima loader.

Every job in the table above requested and used one GPU. Whether the same work would finish in
reasonable time on CPU alone is untested here, so this file makes no claim either way.

### Recommended for the next job of this shape

Tens of 200 bp sequences, one oracle, one checkpoint load, no training:

    --partition=gpu --gres=gpu:a6000:1 --cpus-per-task=2 --mem=6G --time=00:15:00 \
    --exclude=gpu-i-1,gpu-i-2

- **Memory: 12 GB was a 5.6x over-provision.** The largest observed footprint was 2.15 GB.
  6 GB keeps roughly 3x headroom over that.
- **CPUs: keep 2.** CPU efficiency ran 19–42%, so the work is GPU-bound and more cores buy
  nothing.
- **Walltime: 15 minutes.** The longest run was 43 s. The margin covers a cold checkpoint load.
- **GPU class: name a6000 or a40 explicitly.** Both started immediately, while a bare
  `--gres=gpu:a100:1` sat pending. The forward pass is bit-identical on the two classes
  (measured in job 37567266), so the cheaper class costs nothing in accuracy.
- **Keep `--exclude=gpu-i-1,gpu-i-2`.** Those are RTX PRO 6000 (sm_120) nodes, and
  `/hpc/projects/data.science/yangjoon.kim/slurm-resources.md` records that every Decima
  forward pass on them fails. Naming a GPU class also avoids them.

### A caution for anyone reading `sacct` here

Several `agenticcre_decima_predict` jobs FAILED on 2026-10-22 within one second each. They are
unrelated to the figure work and predate it. Filter by start date before concluding that a
scoring path is broken; one agent on this task read those rows and reported, wrongly, that the
re-scoring had failed.
