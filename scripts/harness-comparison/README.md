# Harness comparison pilot

The October 2026 study is complete: P1/L3/Z3 × ON/OFF × three repetitions,
18 observations in total. The [completed-study results](#completed-study-results)
below include costs, judgments and provenance. The staging instructions document
the original protocol; they are not a request to submit more jobs.

The default study freezes fresh matched ON and OFF arms for P1, L3 and Z3,
with replicate 0 and attempt 1 initially. These are a prespecified diagnostic
set: a routine notochord request, a lineage/fate interpretation request, and
an activity-priority request. One replicate per task and arm is exploratory, not
a harness effect estimate or a reproducibility study. Add replicate indices with
`--replicates 0 1 2` when preparing a larger study; attempts remain explicit
per-run records and are never retried implicitly.

The OFF arm removes the bundled role delegation, domain workflow instructions
and report scaffolding. It retains organism context, scientific tool
descriptions/defaults, shared availability preflight, and the asynchronous ISM
collection guard. It is therefore an ablation of the bundled harness, not an
agent without any supporting code or biological information. This comparison
cannot isolate biological priors from generic orchestration; that needs a later
arm retaining generic orchestration while removing the biological workflow.

Both arms receive the same frozen task prompt and concise prose deliverable
contract, model/reasoning configuration, scientific tool access, data and budgets. ON
additionally has delegation and reporting tools. OFF does not
need ON's role reports. A later ON comparison must use the same versions,
limits and contract. Older human-reviewed traces remain descriptive reference
material and cannot serve as a matched control for these new executions.

`prepare_study.py` freezes selected prompts, source, tracked runtime data, the
construct FASTAs referenced by `configs/constructs.yaml`, and launch settings;
it fails before creating a study if a required local asset is missing. It also
includes the shared celltype similarity matrix and records its source path and
hash. Large external datasets and model resources remain shared dependencies.
The snapshot manifest records size and
SHA-256 for every frozen file, and `--verify` checks the manifest and file
contents. `run_task.py` writes immutable per-attempt artifacts and never
implicitly retries.
The study records both arms, replicate indices, model and budget settings, the
`CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT` execution setting, and the pinned Claude CLI
path, version, size and SHA-256. `--verify` checks that the external executable
still matches its recorded identity. The study snapshot
and source hashes should be verified before launch. For diagnostic collection, the matched runner uses the native CLI output cap of 100000 tokens and MCP result-size limit of 200000 characters. When the CLI emits one of its exact oversized-result wrappers, artifact capture preserves the referenced spill file from `~/.claude/projects/*/tool-results/` with its original path, size and SHA-256; these files are diagnostic artifacts and are never injected back into model input. Any follow-up run with changed capture or output-limit code requires a new immutable study freeze; do not alter or reuse a frozen attempt.

Before launch, require the native output-delivery smoke to pass both the default spill case and the fixed configuration case (both limits plus tool metadata set, using the exact opaque marker, with Read and Bash unavailable). This synthetic-only test checks transport preservation, not archived payload compatibility; an archived-payload smoke was rejected and was not run. A source-bridge run may reuse earlier real GPU scaffold/cap evidence only when scientific algorithms, data and checkpoint are unchanged and the transport-only diffs have been audited. Do not reuse the fresh excluded 20261008T191500Z diagnostic replicate-0 attempt for repaired repetitions.

Declared external
model/data paths remain shared dependencies; metadata is not a claim
that every large external file has been content-hashed. Failed or time-limited
attempts stay in the denominator, and a retry is a separately recorded attempt.

## Preflight and matched launch

For a new experimental version, choose a new study directory and supply a local
`configs/paths.yaml` so both arms share the same model and data locations. The
examples below use the historical HPC installation; replace those paths for
another environment and supply `--cli-path` to `prepare_study.py` when needed.
These utilities require the repository's scientific assets and runtime for a live
run; their offline tests do not require the archived study or an API key.

In particular, `data/similarities/celltype_similarity_cosine.csv` is a required
local scientific asset that is not distributed in this checkout. Obtain it from
the shared project data before staging. The accepted historical study used
SHA-256 `0f0dc7c02d6095c33d58fe4c248c378b8a833a8436fd3baa0be56f3872b42180`.
Preparation fails explicitly if this file or a configured construct FASTA is
missing. External model weights and datasets must also be provisioned; a passing
offline test suite does not establish live runtime readiness.

```bash
export STUDY_ROOT=/path/to/a/new/study
python scripts/harness-comparison/prepare_study.py \
  --repo-root "$PWD" \
  --local-paths /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/configs/paths.yaml \
  --output-root "$(dirname "$STUDY_ROOT")" \
  --study-name "$(basename "$STUDY_ROOT")"
python scripts/harness-comparison/prepare_study.py --verify "$STUDY_ROOT"
```

Before allocating a GPU, check the pinned CLI's extracted native timeout
functions. This makes no API calls and does not test live MCP transport:

```bash
mkdir -p "$STUDY_ROOT/slurm"
python scripts/harness-comparison/probe_cli_timeout.py \
  --cli-path /hpc/mydata/yang-joon.kim/.local/share/claude/versions/2.1.291 \
  --out "$STUDY_ROOT/cli-timeout-probe.json"
```

Then submit the GPU runtime preflight:

```bash
sbatch --export=ALL,STUDY_ROOT="$STUDY_ROOT" \
  --output="$STUDY_ROOT/slurm/preflight_%j.out" \
  "$STUDY_ROOT/snapshot/scripts/harness-comparison/submit_preflight.slurm"
```

Proceed only when `preflight/gpu-<job-id>/preflight.json` has `status: passed`
and `cli-timeout-probe.json` has `status: passed`. The CLI probe checks native
timeout computation only. The GPU preflight loads the frozen task mappings,
similarity matrix, reference sequences, tissue groups and reporter scaffold;
confirms the Decima model is on CUDA and makes real prediction/optimizer calls;
checks output trajectories and worker limits. The direct cap check uses a
32 bp sequence for 20 iterations. The async route uses two accepted 200 bp
seeds for one iteration each (the third request is capped by the frozen
`max_opt_inits=2`). These are runtime and data-availability checks, not
biological quality assertions. The probe uses no LLM/API budget; the GPU
preflight uses no LLM/API budget but consumes one A100 allocation and performs
scientific model computation. Review `preflight.json`, `worker_boundaries.json`,
and the hashed CSV trajectories under the preflight output directory.

After preflight passes, submit each matched task/arm once at replicate 0,
attempt 1:

```bash
for task in P1 L3 Z3; do
  for arm in on off; do
    sbatch --chdir="$STUDY_ROOT" \
      --export=ALL,STUDY_ROOT="$STUDY_ROOT",TASK_ID="$task",ARM="$arm",REP=0,ATTEMPT=1 \
      --output="$STUDY_ROOT/slurm/${task}_${arm}_%j.out" \
      "$STUDY_ROOT/snapshot/scripts/harness-comparison/submit_task.slurm"
  done
done
```

Each of the six attempts has a `$35` API budget ceiling, so the aggregate
ceiling is `$210` before any separately authorized retries. GPU allocations
and other cluster resources are separate from that API budget. Attempts retain
cost and terminal status, including failures and time limits. After all six
have terminal artifacts, create a read-only acceptance report:

```bash
python "$STUDY_ROOT/snapshot/scripts/harness-comparison/audit_study.py" \
  "$STUDY_ROOT" --out "$STUDY_ROOT/audit_study.json"
```

A `ready_for_orchestrator_review` result means capture and matched controls are
consistent enough for review; it does not establish biological validity or
task success. Review `audit_study.json`, each attempt's `run_meta.json`,
`evaluation.json`, `design_result.json`, and trace artifacts. API costs are
summed in the audit where known; partial runs can leave cost unknown.

## Scoring

```bash
python scripts/harness-comparison/score_run.py PATH/TO/ATTEMPT
```

This reads `run_meta.json`, `design_result.json`, `final_text.txt`,
`raw_tool_calls.json` and available session tool logs, then writes
`evaluation.json`. It imports only the Python standard library and never calls
a model or a scientific tool. `evaluation.schema.json` describes the output;
`criteria.json` freezes task-specific review questions without inventing a
biological answer key.

The output separates:

- **Process status:** launcher completion, failure, time limit, running or unknown.
  Completion does not mean the requested task succeeded.
- **Tool outcomes:** success, failure or pending after inspecting available
  outer and inner MCP error states. A returned empty result can be successful.
  A terminal event without its body remains pending because inner errors cannot
  be checked. Science, infrastructure and unknown tools are counted separately.
- **Async work:** submission/acceptance is pending work even when the RPC
  succeeded. Collection is linked through job IDs; SDK tool-use IDs deduplicate
  mirrored records, while separate polling/retry calls remain separate. An
  observed failed seed collection is a failure with results collected, not a
  successful scientific result.
- **Artifact checks:** final prose, DNA alphabet and trace linkage, and finite
  reported scores. No fixed stage, optimizer, mandatory sequence, role report,
  or arbitrary score threshold is imposed. Exact DNA linkage to a return does
  not prove the sequence was generated by an optimizer or fits the target.
- **Scientific assessment:** every biological criterion and overall task outcome
  starts `pending_review`. A supported limitation can be a successful answer,
  but receives no automatic pass. A missing final answer on a terminated run
  fails artifact presence; it does not invent a biological judgment.
- **Efficiency:** recorded wall time, API cost, turns, token usage and limits;
  absent values remain null. No weighted efficiency composite is computed.

Tool success rates use resolved calls as their denominator; always display
pending counts/fractions alongside them. Zero calls give a null success rate,
not 100%. Scientific tool classification identifies interface purpose;
scientific work performed through a generic shell would remain infrastructure
in these interface-level counts. Unknown tools remain explicit.

Agent-reported scores, model predictions and self-verdicts are observations.
They are not independent biological validation or proof of in vivo expression.
A task-level assessment can evaluate whether the available evidence supports
the requested computational design or a limitation, while biological validation
remains unassessed. Decision consistency and correctness are distinct: a stable
misinterpretation can be reproducible and wrong.

## Independent assessment

An optional separate review file can resolve criteria:

```bash
python scripts/harness-comparison/score_run.py PATH/TO/ATTEMPT --assessment review.json
```

The file must identify `task_id`, `assessor`, and review entries with `status`,
`reason`, and nonempty `evidence` references for resolved judgments. For example,
`biological_checks` maps `P1.stage_assumption` to such an entry. An optional
`task_outcome` entry uses the same structure. Permitted review states are
`pending_review`, `pass`, `fail`, and `not_applicable`. A task pass requires every
registered biological criterion to have been reviewed and no failed machine
checks. Applicability itself needs justification; labeling every item N/A does
not establish that a limitation was supported. The scorer records the review
file's hash and assessor but does not certify the assessor's independence.
Keep review files outside agent-visible inputs.

P1 permits more than one defensible stage. L3 requires keeping progenitors and
derivatives conceptually separate. Z3 assesses activity-priority intent rather
than a particular tool name. Evidence references point to files and optionally
JSON pointers or log lines; reviewers must actually inspect the cited evidence.
Human panel labels and old ON outputs do not automatically resolve new runs.

## Offline validation

```bash
python -m pytest tests/unit/test_harness_comparison_scoring.py -q
```

Tests cover nested MCP failures, valid empty returns, pending and failed async
work, deduplication, zero calls, missing final output, neutral treatment of role
reports, separate independent review, and schema compatibility.


## Follow-up implementation after the accepted six-run pilot

This section records the staging design before the twelve repeats were approved
and completed. It remains useful for interpreting the archived manifests.

The accepted study is `20261008T210217Z-output-fixed-staged`. Its original six
rep0 attempts, frozen source and primary verdicts remain unchanged. The next
increment is exactly P1/L3/Z3 × ON/OFF × rep1/rep2, with attempt 1 and no
implicit retries. This adds 12 observations, bringing each task/arm to three
observations including rep0. The earlier six-job approval does not cover this
increment; generated commands are for review, not automatic submission.

The versioned contract is
[`implementation/experiment_spec.json`](implementation/experiment_spec.json).
It defines four supplemental evidence dimensions: target/objective alignment,
candidate provenance and prediction linkage, numerical accuracy, and claim
support. Resource measurements remain separate. The dimensions are retrospective
diagnostics on rep0, with definitions frozen before additional repetitions;
they do not replace the original all-criteria task verdicts.

`build_dimension_report.py` reads the existing review and resource ledger plus
explicit, evidence-linked supplemental annotations. It validates the source
review SHA256, exact cell identities, source-attempt paths, evidence files and
JSON pointers, and writes a new JSON/CSV/HTML report outside the frozen study.
It does not infer scientific correctness from successful tool calls, invent
missing costs, score a weighted composite, or change the original assessments.
A dimension pass applies to inspected evidence, not every possible claim.

```bash
PILOT_REVIEW=/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE-harness-comparison/reviews/20261008T210217Z-output-fixed-staged
/home/yang-joon.kim/.conda/envs/gReLu/bin/python -B \
  scripts/harness-comparison/build_dimension_report.py \
  --review-json "$PILOT_REVIEW/deferred_analysis/astra_review.json" \
  --resources-json "$PILOT_REVIEW/deferred_analysis/resource_summary.json" \
  --dimension-assessments "$PILOT_REVIEW/implementation_20261009/dimension_assessments.json" \
  --out-dir "$PILOT_REVIEW/implementation_20261009/a_new_dimension_report_version"
```

`prepare_repeats.py` is a study-specific staging helper, pinned to the accepted
October 8 snapshot hash and its review directories. It is not a generic repeat
launcher. It stages the next 12 cells without calling a model or submitting a
job. It checks the accepted snapshot and pinned CLI, rep0 control
fingerprints, source approval scope, existing attempt/submission records and
budget. Its manifest includes balanced launch order, exact commands, the
$35/run ($420 total) configured API ceiling, and an 18-cell aggregation manifest.
The pilot-based projection is approximately $140 API and 39 GPU-reservation
hours for the new 12 runs; this is not a guarantee and excludes evaluation and
infrastructure charges. The launch operator must recheck the queue and frozen
inputs immediately before any separately approved submission.

```bash
/home/yang-joon.kim/.conda/envs/gReLu/bin/python -B \
  scripts/harness-comparison/prepare_repeats.py \
  --out "$PILOT_REVIEW/implementation_20261009/a_new_repeat_stage_manifest.json"
```

The embedded `aggregation_manifest` is consumable by `summarize_repeats.py`.
Rep0 points to its completed external assessments and assessed evaluations;
rep1/rep2 assessment paths are explicitly pending. Missing planned runs are
not scientific failures or zero-cost observations. Every launched failure or
timeout remains in the cohort. The former six-job post-processing SLURM job is
finished and must not be reused as though it monitored the new 12 jobs.

Keep model/settings, scientific seed behavior, source, data availability and
per-call caps unchanged in this cohort. Record stage/head/objective selections
as outcomes. Repeat consistency of those decisions is distinct from their
correctness; identical DNA is optional. New prompts, seed policies or strict
total-compute limits define another version and cannot silently pool with rep0.
The three-task sample does not support generalization to all 34 human-reviewed
tasks, and three repetitions per cell provide only coarse descriptive evidence.

`human_calibration_inventory.py` records the rubric crosswalk and source hashes.
It derives panel counts from the checked-in report and counts task/rubric IDs
from the local task and score-template files. It does not ingest private scores.
For a new inventory version:

```bash
/home/yang-joon.kim/.conda/envs/gReLu/bin/python -B scripts/harness-comparison/human_calibration_inventory.py --review "$PILOT_REVIEW/deferred_analysis/astra_review.json" --out "$PILOT_REVIEW/implementation_20261009/a_new_human_inventory.json"
```

Existing human ratings can calibrate a grader only against the exact historical
answers they rated and overlapping rubric items. A matching P1/L3/Z3 task ID
is insufficient to transfer human marks to these new outputs. The inventory
script records available rubric evidence and missing exact-output linkage;
it does not claim human calibration from aggregate figures or comments alone.

The guidance-only condition is a later, separately frozen cohort. The current
specification proposes OFF plus a hash-pinned curated guidance block, with
OFF's tool access, lack of roles and deliverable contract unchanged. Full ON
versus that arm still bundles other guidance, orchestration and reporting
changes. No current repeat manifest includes this third arm, and no claim of
isolated biological-prior causality is supported by the present comparison.


## Completed-study results

The [results bundle](../../analysis/harness-comparison/20261008T210217Z-output-fixed-staged/) contains the
18-run table, evidence-linked internal assessments, decision reproducibility
summaries, resource accounting, API costs and the three frozen task prompts.
The twelve additional runs completed under the unchanged protocol. All 18
executions were accepted; the original six verdicts and their supplemental
dimension annotations were preserved. Only the twelve new answers were newly
assessed in the recovery analysis, completed October 11, 2026.

| Measurement | ON (9 runs) | OFF (9 runs) |
| --- | ---: | ---: |
| Strict whole-answer adequacy passes | 0 | 1 |
| Alignment passes | 6 | 6 |
| Candidate provenance passes | 9 | 9 |
| Numerical accuracy passes | 6 | 6 |
| Claim support passes | 0 | 1 |
| SDK-reported API cost | $193.73 | $17.38 |
| GPU reservation hours | 34.92 | 15.71 |

Non-pass dimension outcomes include mixed judgments; consult the per-run table
for their distinction. A strict adequacy failure can coexist with a traceable,
useful computational candidate. L3's future-fate requirement was not established
by either arm's proxy designs. Z3 OFF rep1 was the sole strict adequacy pass.
This small study does not establish a quality advantage for the full ON harness.

The original six runs cost **$70.07**, the twelve repeats **$141.04**, and all
18 runs **$211.10**. Totals are calculated before rounding, so displayed subtotals
can differ by one cent from the displayed total. The twelve repeats reserved
31.35 GPU-hours; all 18 reserved 50.63 GPU-hours. API figures come from saved
Claude SDK session totals, not provider invoices. The metadata does not permit
independent verification of nested-agent billing or a per-role breakdown.
Codex/Astra orchestration and evaluation charges, and cluster charges, are
excluded. Reservation time is not active GPU utilization.

Assessments were made by an internal, unblinded GPT-6 Astra reviewer. They are
neither new human-panel ratings nor experimental biological validation. Three
repetitions of three tasks describe workflow variability, including scientific
tool randomness; they do not isolate LLM randomness or support a claim across
the 34 historically human-reviewed tasks. Decision agreement, exact DNA identity and scientific
adequacy are separate outcomes.

[provenance.json](../../analysis/harness-comparison/20261008T210217Z-output-fixed-staged/provenance.json)
records original and published file hashes, the frozen source manifest, source
patch identity and historical runtime settings. Exported files retain all
judgments and numerical strings. The HPC archive prefix is replaced with
`archive://`, and CSV line endings are normalized to LF. Resolve the prefix
using `archive_reference.hpc_root` in the
provenance file. Those evidence references point to the external archive, not
files supplied by this checkout. Raw transcripts, trajectories, executable
snapshots, private human ratings and notifications remain outside this bundle.

The first repeat-reporting collector failed before assessment. Versioned recovery
repaired evidence collection and assessed the completed runs without scientific
reruns. The HPC-specific collector and automation remain in that archive; a
scratch-only test importing the failed collector is intentionally not part of
the portable suite. This repository publishes the benchmark utilities and final
derived results, not a self-contained reproduction of the recovery pipeline.
The historical study ran from its frozen snapshot with uncommitted changes;
the later publication branch is not that runtime. New runs from this branch
require a new freeze and must not be pooled as unchanged historical repetitions.

## Interpreting a fair comparison

The completed OFF condition already has the same scientific tools and data as
ON. Its result therefore cannot quantify the value of tool access itself. ON
also changes guidance, delegation, context and reporting, so this contrast does
not isolate biological knowledge as the cause of a difference.

A later version can separate the questions with four conditions:

| Condition | Access and guidance | Comparison it supports |
| --- | --- | --- |
| A: generalist without scientific tools | Same model, task and reporting contract; no scientific tool access | A versus B measures the benefit of access under these conditions |
| B: generalist with tools | Shared scientific tools, data and factual documentation; minimal workflow guidance | Baseline for guidance |
| C: tools plus biological guidance | B plus a frozen guidance block; same roles and reporting contract as B | B versus C tests the added guidance |
| D: guidance plus orchestration | C plus delegation and coordination; identical biological guidance and output contract | C versus D tests orchestration under that guidance |

Match model version, reasoning settings, available scientific resources, evidence
contract and budget ceilings. Report actual cost and scientific work separately;
equal ceilings do not mean equal consumption. Prespecify outcomes and use held-out
tasks before interpreting benefits. Separate target alignment, candidate
provenance, numerical accuracy, unsupported claims and supported limitations;
tool-call success remains diagnostic. A no-tools arm may correctly disclose an
evidence gap, so report evidence-backed task completion separately from answer
honesty. Use a factorial design if the goal is to estimate interactions between
guidance and orchestration.

Comparisons with Claude Science, Claude Cowork or another complete agent should
be labeled system comparisons: each brings its own execution environment and
harness. Document the exact product/model version, enabled tools, supplied data,
human interventions and budgets. Use matched tasks and independent outcome
assessment, and avoid attributing a whole-system difference solely to biological
guidance. None of these new conditions has been run in the published study.
