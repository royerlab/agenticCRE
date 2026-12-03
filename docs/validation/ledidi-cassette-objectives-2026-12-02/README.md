# Two Ledidi objectives on a fixed zebrafish reporter

On December 2, 2026, four completed live agent sessions optimized the same 200 bp starting element with the same Zebrahub DanioDecima checkpoint. Switching from the simple gap to the log gap lowered predicted target activity in both cases. Mean background fell further as a fraction of target, from 56% to 32% for notochord and from 57% to 33% for primordial germ cells. Each case used one starting sequence. The measurements describe model predictions from those four runs.

| Case and stage | Training objective | Final target | Final mean background | Final simple gap | Final log gap | Background / target | Edits / 200 |
|---|---|---:|---:|---:|---:|---:|---:|
| P1 · notochord, 16 hpf | `simple` | 3.528 | 1.989 | 1.538 | 0.552 | 56.4% | 66 |
| P1 · notochord, 16 hpf | `log_gap` | 0.882 | 0.280 | 0.603 | 0.950 | 31.7% | 58 |
| L2 · primordial germ cell, 12 hpf | `simple` | 3.590 | 2.060 | 1.530 | 0.535 | 57.4% | 79 |
| L2 · primordial germ cell, 12 hpf | `log_gap` | 0.817 | 0.271 | 0.546 | 0.904 | 33.2% | 92 |

The initial log gap was 0.250 for P1 and 0.393 for L2 in both arms. Every table entry comes from an independent prediction on the selected element in its original cassette context. Background averages 24 other same-stage heads for P1 and 22 for L2. That average can conceal a highly active individual off-target head. The [measurement file](evidence.json) retains full precision.

## What ran

- **Cases.** The frozen P1 prompt leaves stage open. The test operator selected 16 hpf. L2 asks for the earliest primordial germ cells. The operator selected 12 hpf, the earliest stage this checkpoint represents for that cell type. Earlier biological onset remains unresolved. These tests exercised the optimization portion of the benchmark. [Frozen CRE-DesignBench questions](../../../scripts/cre-designbench/tasks/tasks.jsonl)
- **Input.** Each job used the 1,181 bp fluorescent reporter at pIGLET14a on GRCz11. Bases 1–200 were editable (1-based, inclusive). All four exports matched the input at each of the remaining 981 positions. The single-record input FASTA can be passed to the design CLI. The output FASTA contains all four complete exports. SHA-256 digests in the measurement file cover uppercase DNA bases, excluding the header and whitespace. [Input reporter](input_reporter.fasta) · [Selected reporters](selected_reporters.fasta)
- **Decisions.** The test operator fixed the cassette, stage, optimizer, objective and budget. The orchestrator presented the plan and collected scripted approval. The ML scientist called the optimizer and requested predictions on both the original and edited sequence. Each call used the same checkpoint file. Its SHA-256 digest was `e31a2f2c96da4f1e9493139847e40d2d91fd352e3825b9fbae5ab9d119d56642`. [Checkpoint guide](../../reference/danio-optimization-pilot.md)
- **Loss.** Let T be target activity and B mean same-stage background. Ledidi trained toward a setpoint of 5 using either T − B or ln(T + 0.1) − ln(B + 0.1), with a linear edit penalty of 0.001. The table gives the two specificity scores before the setpoint transformation and edit penalty. Each successful H200 run used seed 42, one start from the supplied interval and 60 iterations.
- **Code provenance.** The simple-gap sessions ran on revision `9f84aa44` from PR #582. The log-gap sessions used a run-local adaptation of that revision to forward the selected objective to the existing native Ledidi loss and expose it at approval. The current CLI exposes that choice through `--cassette-ledidi-objective`. The historical gradient observer saw 62 differentiable log-gap evaluations in each log-gap run with zero numerical-floor events. The simple-gap sessions recorded their native hard scores and omitted the per-forward observer. [Original cassette PR](https://github.com/royerlab/agenticCRE/pull/582)

## Replay

From a checkout with the real Zebrahub checkpoint, GRCz11 reference and CUDA available, the [replay command](../../../scripts/validation/replay_ledidi_cassette.py) can run a chosen case and objective from the single-record input. It generates new measurements using the current implementation. The recorded values here come from the four historical live sessions.

For example, in a fresh process on the allocated GPU, run

```bash
python scripts/validation/replay_ledidi_cassette.py --case P1 --objective log_gap --output results/p1-log-gap
```

Choose `P1` or `L2` and `simple` or `log_gap`. Use a new output directory for each run. The command checks the archive's weight digest, calls the native optimizer, independently rescores the input and selected sequence, and writes the reporter FASTA and `replay.json`. The receipt records whether the sequence has the same DNA bases as the archived export. The historical H200 runs used PyTorch 2.6.0 and Ledidi 2.1.0. [Checkpoint and genome setup](../../reference/danio-optimization-pilot.md)

The PR implementation replayed all four arms on H200 GPUs. Each replay reproduced the archived reporter sequence SHA-256 and independent target and mean-background scores.

The companion HPC installation report covers wheel installation and a fixed numerical Ledidi test on CPU and GPU. [Installation PR #591](https://github.com/royerlab/agenticCRE/pull/591)

## Verification and retries

The native optimizer's start and final scores matched independent predictions of the original and edited element under each run's approved objective. The selected element matched the editable portion of its exported FASTA. The hard-score and candidate-selection guards recorded no fallback in any successful run. [Native scores, independent predictions, guard records and sequence hashes](evidence.json)

Two initial simple-gap jobs stopped before optimization when the scoring subprocess loaded an incompatible system C++ library. After correcting its library path, the L2 job scored the baseline and ran out of memory on a 40 GB A100 during optimization. The successful L2 simple-gap run repeated the baseline, optimization and rescore on an H200. Both log-gap L2 approval retries stopped before optimization. The first used an approval option label the scripted operator did not recognize. The second omitted the plan details from the question payload. The successful L2 log-gap session displayed the fixed test settings alongside the agent's question and recorded the approval. Only the four completed H200 sessions contribute to the table.
