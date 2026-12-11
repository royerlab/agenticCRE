# Tool-access evaluation

This directory contains two separate studies: a read-only audit of historical agent outputs and a prospective comparison of two access layers for the same scientific implementation. Neither replaces the 34-task human decision-quality evaluation.

## Historical audit

`reproduce.sh` rebuilds the 20261108 reports from the recorded archive paths. Missing evidence is reported as unknown. Event-only logs do not establish successful tool execution; supplied `designed_sequence.txt` files are checked against actual selected sequences and predictor inputs. Original harness verdicts are preserved.

`reproduce.sh` reads four archives that are not distributed with the repository: the recorded run4 output tree, the designbench portal JSON, the reviewer marks CSV and the harness-comparison pilot root. `inventory_run4b.py` requires `--marks`, `--portal` and `--portal-builder` inputs from those archives, so this stage cannot be rerun from a clean clone.

The committed report under `analysis/tool-access-evaluation/20261108/` is the frozen 20261108 output. `build_report.py` has changed since then, so a new run emits different text, such as the status cell and the closing section.

## Matched access-layer comparison

The 20261109 study has six tasks, two arms, and two repetitions (24 sessions): two single predictions, two ranking/composition tasks, and two supplied-start, one-round ISM workflows. Both arms receive the same generalist model, resource caps, scientific backend, ordinary sandboxed Python/files/shell, and output contract.

- **B:** a low-level Python RPC client exposing the native metadata, `filter_celltypes`, prediction, and optimization operations.
- **C:** the same client plus curated MCP filtering, prediction, and optimization bindings.

This is a comparison of curated bindings against a low-level API to a shared backend. It is not a bare-package installation benchmark, a comparison of MCP transport alone, or a full role/delegation harness ablation. The backend supplies model loading and the fixed physical context to both arms.

The six tasks use actual 200-bp sequences recovered from prior tool inputs. The scientific checkpoint, ordered prediction heads, insertion locus, FASTA window, promoter, and reporter cargo are verified. Frozen archival scores are used for task selection; fresh native-versus-curated parity is checked before agent execution. Both optimization objectives have one-round reference searches and independent rescoring. The matched workflow cap is 610 model-evaluated sequences, rather than an identical number of requests or consumed forwards.

### Components

`prepare_inputs.py` reconstructs source inputs and controller reference provenance. **Do not mount its output directory into an agent sandbox.** The source `input_manifest.json` includes resolved indices for controller validation despite its historical visibility label; `run_access_study.py` creates the actual agent-visible task with those indices removed. `controller_reference.json` and all archived transcripts remain outside the namespace.

`scientific_backend.py` owns the frozen kernel, scientific-work counter, context checks, and append-only events. `sandbox_exec.py` mounts only public API documentation, ordinary runtime libraries, and a writable per-attempt workspace. It provides no network, host repository, model credentials, or historical answers to agent-authored code.

`reference_preflight.py` verifies source assets and the actual genomic window, tests the namespace on the allocated node, and compares native/curated predictions and one-round optimization. `api_smoke.py` tests actual SDK tool exposure and sandbox execution with arithmetic only, outside the measured cohort.

`prepare_access_study.py` freezes task order, model/runtime hashes, source hashes, limits, and all 24 cell IDs. `run_access_study.py` launches independent SDK sessions, isolates CLI configuration, checks the actual exposed tool list, logs SDK cost and code/tool traces, and captures deliverable snapshots. Unknown cost blocks another paid session. Source and scorer files are frozen before outcomes; original attempts are never overwritten or silently retried.

`validate_deliverable.py` checks exact candidate DNA, source prediction events, full vectors, objective arithmetic, ranking, target/off-target identities, cassette context, and scientific budget. Workflow predictions must occur after the matched optimizer; W1 starting-score claims need their own source. Optional tool errors do not automatically fail an otherwise correct deliverable. Scientific improvement is reported separately from correct execution and evidence.

`summarize_access_study.py` retains every planned session and extra attempt in the denominator/accounting. First-correct timing requires a validated, hashed snapshot. Cost per correct deliverable includes failed-attempt spend and is unavailable when any attempted cost is unknown.

### Reproduction and execution

Use the configured gReLu Python with its library directory; no inference runs during the focused unit tests:

```bash
LD_LIBRARY_PATH=$CONDA_PREFIX/lib \
python -B -m pytest -q tests/test_tool_access_*.py
```

The frozen study manifest and submission receipts are indexed in `analysis/tool-access-evaluation/20261109/`. Live execution requires a separate manifest-bound readiness receipt after reference parity, runtime isolation, API smoke, and independent review pass.

SLURM wrappers use one A100, eight CPUs, and 96 GB requested memory. The reference wrapper has a two-hour wall cap; the study wrapper has a six-hour wall cap and builds its report on completion. Report actual allocation time separately from these caps. SDK costs are recorded usage, not provider invoices or total development cost.

## Interpretation

The primary endpoint is a correct, verifiable computational deliverable within budget. Tool successes, retries, code volume, cost, and timing diagnose how it was produced. The study supports descriptive comparisons on six selected tasks; it does not establish population-level reliability, wet-lab efficacy, or human time savings. Keep results separate from the earlier 18-run harness pilot and the reduced single-agent frozen-observation reproducibility study.
