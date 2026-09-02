# Ledidi returns the input sequence unchanged

**Status:** open. Two contributing bugs are fixed; the main defect is not.
**Found:** 2026-09-01, during the CRE-DesignBench Run4 Phase D campaign.
**Branch:** `fix/ledidi-default-routing` (commits `9bbcf80`, `6b9dcdc`).
**Worktree:** `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-ledidi-default`

## A second, unrelated defect from the same run

`mammalian_optimize` hangs until the MCP idle timeout and cost about 40 hours of
GPU wall on X4 and X5 without producing a design. It is a different root cause in
different code, and neither fix helps the other. See
[mammalian_optimize hangs until the MCP idle timeout](mammalian-optimize-hangs.md).

## Symptom

`ledidi_edit` and `ledidi_optimize` both report success and return the starting
sequence with no bases changed. Eight calls across two independent runs produced
zero edits.

| source | calls | hamming(in, out) | num_edits | final_score |
|---|---|---|---|---|
| Run4 pilot, `ledidi_edit` | 6 | 0 | 0 | +0.00014, -0.0026, +0.0017 |
| GPU probe, `ledidi_optimize` defaults | 1 | — | 0 | -0.0010 |
| GPU probe, `ledidi_optimize` n_restarts=3 | 1 | — | 0 | -0.0010 |

The scores sit within 0.003 of zero. The target was `cartilage element` at
`5dpf`, then `dermal bone` and `cranial cartilage` at the same timepoint.

## Why this went unnoticed for a whole pilot

Two fail-open layers stack.

1. `ledidi_optimize` catches the exception from a failed restart and returns
   `{"error": "All restarts failed"}` instead of raising.
2. The harness records that dictionary as `success=True` and `is_error=False`.

A total optimizer failure therefore appears in `tool_calls.jsonl` as a successful
call. Any audit that counts `is_error` reports a clean run. The Run3-vs-Run4 tool
failure comparison missed this for the same reason.

The agent then behaved correctly. Its prompt permits a fallback when a Ledidi
call errors, so it called `decima_optimize` twice and spent 32 of the cell's 119
minutes on ISM. Read the trace without this note and the agent looks disobedient.

## Leading hypothesis: the loss is broadcast against the wrong shape

torch emits this warning on every call:

```
UserWarning: Using a target size (torch.Size([2, 1])) that is different to the
input size (torch.Size([2, 2, 1])). This will likely lead to incorrect results
due to broadcasting.
  return F.mse_loss(input, target, reduction=self.reduction)
```

`ledidi_tools.py:641` builds the setpoint as a `(1, 1)` tensor:

```python
y_bar = torch.tensor([[-float(target_specificity)]], dtype=torch.float32).to(device)
```

`ledidi/ledidi.py:410` indexes the model output as `self.model(X_hat)[:, self.target]`
and the result reaches the loss with shape `(2, 2, 1)`. A wrongly broadcast MSE
gives a gradient that does not correspond to the objective, which matches zero
edits. This hypothesis is UNVERIFIED. Confirm the intended shapes before changing
either side.

Note that the objective fix from PR #279 is already present: `git merge-base
--is-ancestor 3f80315 HEAD` returns true on this branch. The setpoint sign and the
maximisation direction are not the problem.

## Reproduction

Runtime is about 3 minutes on one GPU. Files are on scratch so both the login node
and the compute node can read them.

```bash
S=/hpc/scratch/group.data.science/yangjoon.kim/cre-designbench/ledidi_probe
sbatch --exclude=gpu-i-1 $S/timing.slurm     # measures defaults and n_restarts=3
sbatch --exclude=gpu-i-1 $S/probe.slurm      # compares batch_size 16 against 2
cat $S/timing.out $S/probe.out
```

Two environment rules apply, and breaking either wastes a job.

- `--exclude=gpu-i-1` is required. Its pro6000 (sm_120) fails the gReLu torch
  build with `CUDA error: no kernel image is available for execution on the
  device`. `scripts/cre-designbench/submit_bench.slurm:9` already excludes it; a
  hand-written script must add it. A probe without the flag failed this way.
- SLURM `--output` must point at scratch. A path under `/tmp` is node-local, so
  the log is written on the compute node and the login node sees an empty file.
  One probe failed in 7 seconds with no output for this reason.

## What is already fixed

`ledidi_optimize` forwarded `batch_size=16` into `ledidi_edit`, whose own default
is 2 with the comment "Small batch due to large 524kb genomic context". Every
random-start call raised `RuntimeError: integer out of range`. Measured on
`gpu-f-1` with the same target:

```
ledidi_optimize(batch_size=16) -> RuntimeError: integer out of range
ledidi_optimize(batch_size=2)  -> OK, best_score=-0.00099
```

Commit `6b9dcdc` sets the default to 2 and adds
`tests/unit/test_ledidi_batch_size_parity.py`, which pins every forwarded default
against the callee. This fix converted a crash into a visible no-op, which is how
the zero-edit defect surfaced.

Commit `9bbcf80` is separate and unrelated to the defect. It routes the
default-optimizer lever into `sdk_agents.get_orchestrator_prompt_for_sdk`, the
builder `agent.py:498` actually calls, and replaces the ai-ml-scientist's
mandatory `decima_optimize_seeds` sweep. Before it, the lever sat in
`prompts.get_orchestrator_prompt`, which nothing calls, so 37 cells ran ISM while
every log printed `default optimizer: ledidi`.

## Open question for the manuscript

The optimizer implementation audit ranks Ledidi last at 0.98 against ISM's 0.99 on
the real-reporter scaffold. If Ledidi produced no edits in that experiment too,
then 0.98 is the score of the starting sequence rather than a measurement of
Ledidi. Check `num_edits` in the SI-3 Ledidi trajectories before citing that
number. This is UNVERIFIED and it does not follow from the evidence above, because
the SI-3 arm ran different code at a different date.

## Artifacts

| what | where |
|---|---|
| Run4 pilot cell (N1, timed out at 2 h) | `/hpc/scratch/group.data.science/yangjoon.kim/cre-designbench/run4_pilot_ledidi/N1/rep0/` |
| per-step reasoning, args and results | that cell's `session_*/observation_log.jsonl` |
| probe scripts, logs, job ids | `/hpc/scratch/group.data.science/yangjoon.kim/cre-designbench/ledidi_probe/` |
| probe job ids | 35961782 (batch size), 35961811 (timing) |

`observation_log.jsonl` is the only place that carries the tool arguments, the
result payload and the agent's own reasoning together. `trace.json` is absent when
a cell hits its wall, and the truncated `result_summary` in the log cuts long
tracebacks, so read the raw return from a fresh probe rather than the log.

## Cost, for whoever decides whether this is worth fixing

Measured per call on one GPU: `ledidi_optimize` takes 0.8 min at its defaults and
1.7 min at `n_restarts=3`. `decima_optimize` takes 16 min. Ledidi is roughly 20
times cheaper per call, so a working implementation removes the term that caused
most of the Run4 wall timeouts. In the pilot, ISM took 32 of 42 minutes of real
tool time.
