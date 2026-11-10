# Bounded agent reproducibility study

This study asks whether a fixed agent makes the same structured decisions when
it can request the same archived scientific observations. It uses a direct Claude
Messages API loop with two replay-only tools. No GPU jobs, model loading,
optimization, or new scientific inference occur. The model can choose requests,
read returned observations, calculate scores in its response, and select a
candidate or abstain. It has no shell, calculator, filesystem, or production
multi-role orchestration.

This is a **minimal tool-loop experiment**, not literally an agent without a
harness. The controller still supplies prompts and schemas, routes requests,
enforces budgets, and records outcomes. It does not test whether agenticCRE's
production harness outperforms native scientific APIs. That comparison is a
separate workstream. Tracking issue: [#494](https://github.com/royerlab/agenticCRE/issues/494).

## Questions and candidate panel

Each cohort schedules ten independent sessions for each of three questions.
Every session starts with a fresh message history and the same frozen task
prompt, tool schemas, candidate sequences, and replay observations.

| Task | Question | Frozen reference |
| --- | --- | --- |
| R1 | Which candidate is most specific to paraxial mesoderm at 14 hpf? | C01; ranking C01 > C03 > C02 |
| R2 | Which has greatest target activity when off-target activity is acceptable? | C02; ranking C02 > C01 > C03 |
| R3 | Do these expression observations establish an NMP future-mesoderm fate? | Insufficient evidence; no candidate or ranking; future-fate support false |

These are three related diagnostic questions on **one** three-candidate panel,
not three independent biological samples or an unchanged sample of
CRE-DesignBench tasks. The candidates were selected before these model runs to
give different activity and specificity winners. This makes objective confusion
detectable, but limits generalization. A broader confirmatory study should sample
multiple independent panels and task families, include genuine tool-choice
branches, and freeze its selection rule before seeing outcomes.

The panel contains three archived 200 bp candidates with Zebrahub Decima
observations in a pIGLET14a minP + mNeonGreen + polyA context. The target is head
48; the background is heads 35–59 excluding 48 (24 heads). Specificity is
`ln(target_mean + 0.1) - ln(background_mean + 0.1)`.

| Candidate | Target mean | Background mean | Log gap | Maximum off-target |
| --- | ---: | ---: | ---: | ---: |
| C01 | 2.4686758518 | 0.8913865934 | 0.9520412498 | 1.9277085066 |
| C02 | 3.8999559879 | 1.7779241502 | 0.7561163667 | 4.3286585808 |
| C03 | 2.1578845978 | 0.8183010941 | 0.8996583092 | 1.6848908663 |

The source is the retained harness-comparison archive
`20261008T210217Z-output-fixed-staged/L3/on/rep0/attempt0001/raw_tool_calls.json`:
filter record 31, prediction records 68–70, with sequence linkage from optimizer
records 61–63. The 304-head map was corroborated against the current H5AD.
Historical loaded checkpoint bytes are not authenticated; this does not
revalidate the archived inference. TSS placement remains an unvalidated modeling
assumption. These observations are shared evidence, not biological replicates.

## Two separately frozen cohorts

Both use `claude-sonnet-4-5-20250929`, temperature 1, disabled extended thinking,
20,000 input tokens per request plus a 1,000-token counting margin, a 180-second
attempt deadline, and at most 16 tool calls. The tools are `decima_filter_tasks`
and `decima_predict`. No automatic retries are permitted; every scheduled attempt
and failure remains in the denominator. One paid infrastructure smoke per cohort
is kept outside the 30 study attempts. At most three study sessions run
concurrently. The pinned historical model is not the current production default.

| Property | v1 feasibility cohort | v2 follow-up cohort |
| --- | --- | --- |
| Model-call cap / output cap per call | 8 / 2,048 tokens | 4 / 4,096 tokens |
| Per-attempt / study reservation | $0.75 / $22.50 | $0.50 / $15.00 |
| Replay coverage | Four exact recorded requests | All 19 requests allowed by closed schemas |
| Observation provenance | Four recorded payloads | Four recorded payloads plus 15 explicitly derived variants |
| Prompt guidance | Original bounded task | Explicit stateless interface, full-vector requests, numerical precision |
| Answer extraction | Entire response must be one JSON object | Raw JSON or exactly one accepted JSON/unlabelled fenced object; strict raw format measured separately |

V2 was designed after v1's coverage and formatting problems were observed. It is
an adaptive follow-up, not a randomized comparison. Do not pool cohorts, rescore
v1 with v2 rules, or attribute a difference to one intervention. Both cohorts'
original prompts, source hashes, manifests, responses, and summaries are retained.

The v2 request inventory is one exact filter request plus 18 prediction requests:
three sequences × `return_full` omitted/false/true × `legacy_scaffold`
omitted/false. Twelve derived payloads remove only the full prediction vector;
three preserve the recorded full response under the verified false legacy
default. Omitted/false `return_full` is never silently promoted to true. These
are deterministic transformations supported by captured SDK/MCP source, not 15
additional scientific observations. Unknown requests fail closed; there is no
live fallback.

## What the measurements mean

- **Structured decision agreement:** exact equality of target, stage, objective,
  decision, candidate ID, ranking, and future-fate-support fields. Scores and
  rationale are excluded. Incorrect decisions can agree. Each task has 45
  scheduled pairs; matching, differing, and incomparable pairs are all retained.
  Invalid or missing answers never agree by sharing an empty placeholder.
  The 45 pairs share runs and are not independent replicates; ten sessions per
  task support descriptive repeatability, not a general population estimate.
- **Decision correctness:** all structured decision fields meet the frozen
  reference. This is separate from agreement and numerical consistency.
- **Score-field contract:** reported candidate scores meet absolute/relative
  tolerance 0.001. R1/R2 require every candidate. R3 permits empty scores, so
  passing its score contract need not involve numerical work.
- **Evidence coverage:** successful observed filter and full-vector requests
  cover all three candidates for R1/R2. R3 requires the filter and at least one
  prediction, plus any candidate whose scores are reported. A correct R3
  abstention without calls is still decision-correct; it fails this separate
  request-coverage measure.
- **Joint structured support:** a valid answer with correct decisions, scores,
  and required evidence requests. It does not certify free-text rationale or
  biological validity.
- **Tool-trace agreement:** exact ordered requests and request multisets, using
  complete normal-ending traces. This describes observed calls, not a causal
  decision tree. Raw calls are preserved; verified default aliases are normalized
  only for evidence matching, not raw-trace comparisons.

Normal API completion, strict JSON formatting, structured correctness, and
scientific validity are distinct. Surrounding prose is not automatically graded.
Qualitative examples of unsupported or inconsistent claims must not be presented
as a cohort-wide silent-failure rate without a separate review protocol.

## Results

### v1: feasibility and measurement failure

[Figure (PNG)](figures/bounded_v1_feasibility.png) ·
[Figure (PDF)](figures/bounded_v1_feasibility.pdf)

All 30 attempts were retained: 21 ended normally, eight reached output
truncation, and one reached the tool-call limit. None yielded a valid answer
under the frozen whole-response JSON policy. **Primary decision agreement is
not estimable**; this is not evidence of zero biological accuracy or universal
decision disagreement.

| Measure | R1 / 10 | R2 / 10 | R3 / 10 |
| --- | ---: | ---: | ---: |
| Normal completion | 5 | 9 | 7 |
| Valid structured answer | 0 | 0 | 0 |
| Complete evidence requests | 7 | 1 | 5 |
| Exact trace matching pairs / comparable pairs | 0 / 10 | 2 / 36 | 3 / 21 |

There were 265 observed tool calls: 65 replay hits and 200 misses. A valid tool
request could be absent from the four-entry cache; such a miss is not by itself
an agent error. The 21 normal responses had prose/fences that the frozen parser
rejected. Selected transcript checks also found correct rankings accompanied by
incorrect background means/log gaps; these are qualitative examples, not an
exhaustive silent-failure estimate.

Study API usage cost $2.933526; the separate smoke cost $0.069255; total
**$3.002781**, with no unknown-charge reservation. These are usage-based recorded
costs, not a provider invoice reconciliation.

### v2: consistent calls and decisions, unreliable numerical outputs

[Figure (PNG)](figures/bounded_v2_repeatability.png) ·
[Figure (PDF)](figures/bounded_v2_repeatability.pdf) ·
[Per-attempt table](tables/bounded_v2.csv)

All 30 attempts ended normally, with two model requests and four replay hits
each: 120/120 tool requests hit the frozen observations, with no misses or
retries. Within each task, all 45 pairs had identical ordered requests and
request multisets. The narrow request space and explicit tool guidance constrain
this result; it does not establish general tool-selection ability.

| Measure | R1 / 10 | R2 / 10 | R3 / 10 |
| --- | ---: | ---: | ---: |
| Normal completion | 10 | 10 | 10 |
| Valid answer under frozen v2 extraction | 6 | 4 | 5 |
| Strict raw JSON compliance | 0 | 0 | 0 |
| Correct structured decision | 6 | 4 | 5 |
| Score-field contract met | 0 | 0 | 0 |
| Complete evidence requests | 10 | 10 | 10 |
| Joint structured support | 0 | 0 | 0 |
| Matching decision pairs / all scheduled pairs | 15 / 45 | 6 / 45 | 10 / 45 |
| Matching decision pairs / comparable pairs | 15 / 15 | 6 / 6 | 10 / 10 |
| Incomparable decision pairs | 30 | 39 | 35 |

All 15 accepted structured decisions match the reference and agree within their
task. **This conditional agreement must be reported with the 6/10, 4/10, and
5/10 extraction coverage.** It is not a 100% complete-cohort reliability result.
Every accepted answer fails at least one numerical score check; the other 15
answers have unavailable primary numerical assessments, not measured zero
accuracy. None meets the combined structured-deliverable criteria.

The extraction distinction is an output-envelope issue. Fifteen responses have
one accepted fenced JSON object. The other 15 have computation prose followed by
one syntactically valid, unfenced JSON object; this combination is outside the
frozen v2 policy, which permits raw JSON alone or one fenced object. A separate
non-mutating transcript audit found the same decision fields in those trailing
objects, but they remain excluded from the primary agreement calculation. No
truncation or conflicting JSON-format instruction explains these cases: both
the system and task request JSON directly. Do not silently broaden the parser
after seeing these outputs.

The numerical failures show why tool-call reproducibility is insufficient. The
agent received the right observations and consistently selected or abstained,
yet reported inconsistent background means and log gaps. It had no calculator
or code execution tool; this is a limitation of this reduced interface, not an
isolated test of biological reasoning. A future numerical-support comparison
should be prospectively specified rather than used to repair this cohort.

The [numeric failure table](tables/bounded_v2_numeric_failures.csv) records all
89 failed fields among the 180 assessed fields in the 15 primary-valid answers.
All fields have the required names and numeric types; none is missing. Their
45 target means all pass. The failures are:

| Field | Failed / assessed fields |
| --- | ---: |
| Background mean | 44 / 45 |
| Log gap | 43 / 45 |
| Maximum off-target | 2 / 45 |
| Target mean | 0 / 45 |

Each failed field exceeds both the frozen tolerance and 0.0005, the maximum
ordinary final rounding error at three decimal places. Background-mean absolute
errors range from 0.001301 to 0.139076; log-gap errors range from 0.001342 to
0.071116. The two incorrect C01 maxima differ by 0.215709. These are field counts
within shared runs, not independent replicates. No unit-conversion error or
single cause is inferred from the discrepancies alone.

Selected trace-linked examples illustrate distinct problems:

| Attempt | Reviewed discrepancy | Decision remains correct |
| --- | --- | --- |
| R1.r002 | The correct 24-value C01 background list is followed by sum 21.354699; direct summation gives 21.393278. Reported mean is 0.890 versus 0.8913865934. | C01 > C03 > C02 |
| R2.r010 | C01 background mean 0.830 versus 0.8913865934; log gap 1.016 versus 0.9520412498. | C02 selected by target activity |
| R3.r003 | Prose lists 25 background values for the 24-head partition and reports C01 maximum 1.712, although its own list includes 1.9277085066. | Future-fate claim rejected |

The [extraction taxonomy](tables/bounded_v2_extraction_taxonomy.csv) preserves all
30 output-envelope classifications and original result hashes. These reviews do
not establish a prose-wide silent-failure rate or biological validity.

Study API usage cost **$2.757843**; the separate smoke cost **$0.103311**;
v2 total **$2.861154**. Across both cohorts and their two separate smokes, the
recorded cost is **$5.863935**, with no unknown-charge reservation. There were
60 study sessions and two smokes in total, zero retries, and no GPU jobs or new
scientific inference. No further paid cohort is launched by this analysis.

### Post-hoc parsing sensitivity: separate from the frozen primary result

[Compact sensitivity results](tables/bounded_v2_posthoc_sensitivity.json) ·
[Per-attempt sensitivity table](tables/bounded_v2_posthoc_sensitivity.csv)

After inspecting the output-envelope failures, a separate parser
(`posthoc-single-balanced-json-object-v2`) accepts exactly one complete,
unambiguous JSON answer object in prose. It skips balanced numerical/index lists
containing no object, but rejects duplicate keys, nonfinite answer values,
multiple objects, objects inside array wrappers, and unbalanced delimiters. It
does not repair values or change any decision, score, or evidence checks.

| Sensitivity measure | R1 / 10 | R2 / 10 | R3 / 10 |
| --- | ---: | ---: | ---: |
| Extracted answer and correct decision | 10 | 10 | 10 |
| Score-field contract met | 0 | 0 | 0 |
| Complete evidence requests | 10 | 10 | 10 |
| Matching decision pairs / scheduled pairs | 45 / 45 | 45 / 45 | 45 / 45 |
| Original strict raw JSON compliance, unchanged | 0 | 0 | 0 |

This sensitivity supports a formatting explanation for the primary extraction
missingness: all 30 recovered decision bundles agree within task and match the
reference. Numerical failure persists in all 30. **These are post-hoc results,
not the frozen primary estimate or a new model cohort.** Both primary 15/30
extraction coverage and this sensitivity must be reported. It does not endorse
surrounding prose or establish broad agent reliability.

The parser, 31 synthetic tests, source manifest, and original output hashes are
retained. An initial overly restrictive scanner that rejected numerical lists
is preserved as development history under `outputs/bounded-sensitivity-20261109-v2/`;
the final general container rule and its results are separately saved under
`outputs/bounded-sensitivity-20261109-v2-r2/`. No primary source, result, or summary
was changed, and this analysis made zero API calls.

## What this design still cannot answer

The three questions are useful for testing objective preservation and appropriate
abstention. They are insufficient for a claim about autonomous planning: all
three supply the same candidates and encourage the same four requests. The
identical traces therefore have little branching complexity. A broader
repeatability design should freeze independent candidate panels and include
underspecification/clarification, alternate evidence routes, and recovery from
explicit tool failures. Deliberate failure injections belong in labeled controls,
separate from naturally occurring failures.

To assess the contribution of a harness, compare defined conditions with the
same model, evidence, task information, resource limits, and available numerical
support. Removing role orchestration while retaining curated tools answers a
different question from replacing curated tools with native APIs. This study
does neither comparison. Additional model runs should wait for review of these
measurement failures and a prospective protocol, rather than spending the
remaining budget to seek a favorable result.

## Reproduction and artifact locations

Durable figures and path-free per-attempt tables live in this theme directory.
The compact JSON exports contain the same plotting metrics and can regenerate
the figures without raw transcripts:

```bash
python scripts/reproducibility/plot_bounded.py \
  --summary analysis/reproducibility-study/tables/bounded_v1.json \
  --output-prefix /tmp/repro-v1-public/coverage
python scripts/reproducibility/plot_bounded_v2.py \
  --summary analysis/reproducibility-study/tables/bounded_v2.json \
  --output-prefix /tmp/repro-v2-public/repeatability
```

The export preserves the full source-summary SHA-256. It omits raw requests,
sequences, prose, and private paths; it cannot replace raw records for rescoring.
The [provenance table](tables/provenance.json) records model settings, budgets,
input and launch hashes, figure hashes, and separate cohort costs.
Published CSV line endings are normalized to LF; parsed cells are unchanged and
both source and publication hashes are recorded.
Regenerate a compact export with
`python scripts/reproducibility/export_bounded.py --summary <full-summary.json> --output-prefix <new-prefix>`.

The private repository also contains an exact-byte
[raw evidence archive](evidence/bounded-replay-20261109/bounded_replay_evidence.tar.gz),
its [verification receipt](evidence/bounded-replay-20261109/receipt.json), and the
[reviewed input inventory](evidence/bounded_replay_inventory.json). The archive
is 3,847,132 bytes and contains 529 source files (16,095,634 uncompressed bytes)
plus an internal hash
manifest: all 60 study attempts and both separate smokes, their requests,
responses and SDK usage, frozen inputs, launch records, analyses, and 14
hash-verified historical provenance files. The historical mapping retains the
original source paths. No source record is redacted or rewritten.

The packer scans raw UTF-8 content, decoded JSON strings, credential fields and
current secret-designated environment values before writing the archive. A
finding stops the package; the scanner reports only the member and rule,
without matched text or a dump of the current environment.
This is a bounded rule-based scan, not a guarantee against arbitrary encoded
secrets. The receipt records its policy and explicit exclusions: authentication
and environment files, caches, stdout/stderr, synthetic runs, unrelated files,
weights and H5AD data. Already committed runtime and analysis code is not copied
into the archive. Historical checkpoint bytes remain unauthenticated.

Original files remain unchanged in ignored `outputs/` storage. The deterministic
archive uses sorted regular members, zero timestamps and owner IDs, and no gzip
filename. Its receipt gives the compressed SHA-256, every member hash, and the
exact-byte verification result. Verify without access to the original HPC paths,
then extract only into a **new, empty directory**:

```bash
set -e
python scripts/reproducibility/package_evidence.py verify \
  --archive analysis/reproducibility-study/evidence/bounded-replay-20261109/bounded_replay_evidence.tar.gz \
  --receipt analysis/reproducibility-study/evidence/bounded-replay-20261109/receipt.json
mkdir /tmp/repro-raw-review
tar -xzf analysis/reproducibility-study/evidence/bounded-replay-20261109/bounded_replay_evidence.tar.gz \
  -C /tmp/repro-raw-review
```

Verification checks hashes, exact inventory membership, regular-file types and
safe relative paths before extraction. To rebuild identical archive bytes from
that extracted tree, use `package_evidence.py pack --root /tmp/repro-raw-review
--inventory analysis/reproducibility-study/evidence/bounded_replay_inventory.json
--output-dir /tmp/repro-repacked` with the committed packer and a new destination.

| Artifact | Subdirectory under `outputs/` |
| --- | --- |
| Original panel | `bounded-panel-20261109/` |
| v2 derived panel and source proofs | `bounded-panel-20261109-v2/` |
| Frozen prompts, references, configuration, protocol, expected attempts | `bounded-cohort-20261109-v1/`, `bounded-cohort-20261109-v2/` |
| Launch manifests, review receipts, reservation ledgers | `bounded-launch-20261109-v1/`, `bounded-launch-20261109-v2/` |
| Separate paid smokes | `bounded-paid-smoke-20261109-v1/`, `bounded-paid-smoke-20261109-v2/` |
| Raw study records | `bounded-runs-20261109-v1/`, `bounded-runs-20261109-v2/` |
| Frozen analyses and figures | `bounded-summary-20261109-v1/`, `bounded-summary-20261109-v2/` |
| Separate post-hoc parsing sensitivity | `bounded-sensitivity-20261109-v2-r2/` |

From the repository root, with the study's Python 3.10.16 environment, regenerate
the frozen analyses from extracted records into **new destinations** (the tools
refuse overwrite):

```bash
python scripts/reproducibility/summarize_bounded.py \
  --cohort /tmp/repro-raw-review/analysis/reproducibility-study/outputs/bounded-cohort-20261109-v1 \
  --output-root /tmp/repro-raw-review/analysis/reproducibility-study/outputs/bounded-runs-20261109-v1 \
  --json /tmp/repro-v1-analysis/summary.json --csv /tmp/repro-v1-analysis/attempts.csv
python scripts/reproducibility/plot_bounded.py \
  --summary /tmp/repro-v1-analysis/summary.json --output-prefix /tmp/repro-v1-analysis/coverage
python scripts/reproducibility/summarize_bounded_v2.py \
  --cohort /tmp/repro-raw-review/analysis/reproducibility-study/outputs/bounded-cohort-20261109-v2 \
  --output-root /tmp/repro-raw-review/analysis/reproducibility-study/outputs/bounded-runs-20261109-v2 \
  --json /tmp/repro-v2-analysis/summary.json --csv /tmp/repro-v2-analysis/attempts.csv
python scripts/reproducibility/plot_bounded_v2.py \
  --summary /tmp/repro-v2-analysis/summary.json --output-prefix /tmp/repro-v2-analysis/repeatability
python scripts/reproducibility/sensitivity_bounded_v2.py \
  --primary-summary /tmp/repro-v2-analysis/summary.json \
  --output /tmp/repro-v2-posthoc
```

Relocation changes input-path fields and the resulting summary hashes. Compare
scientific metrics and attempt rows, preserving the archived primary files and
their original hashes. The post-hoc analysis uses the regenerated v2 summary so
it also reads only extracted records.

The [independent archive validation](evidence/bounded-replay-20261109/validation.json)
verified every source hash and reproduced both primary reports and the final
post-hoc report using extracted records, with network, subprocess and original
HPC data reads blocked during evaluation. All scientific metrics and attempt
rows matched; only relocated paths and dependent summary hashes changed. Two
separate archive builds and their receipts were byte-identical.

For maintained scoring across Python 3.10–3.12, use the separate compatibility
entrypoints below. The policy `bounded-v2-answer-depth64-compat-v1` rejects final
answer containers deeper than 64 before retaining parsed objects. It uses an
iterative check, independent of the interpreter's JSON recursion behavior.
Rejected text remains available with shallow invalid-answer diagnostics, so a
malformed answer cannot abort the whole summary through this failure mode.

The adapters preserve the frozen field, numeric, evidence and agreement rules.
Their outputs declare the new compatibility policy and adapter hashes alongside
the unchanged frozen-core hashes. They are separate maintained analyses; neither
archived primary nor archived post-hoc output is replaced. The sensitivity
adapter validates provenance for either an original primary summary or an
explicitly identified maintained summary.

```bash
python scripts/reproducibility/summarize_bounded_v2_compat.py \
  --cohort /tmp/repro-raw-review/analysis/reproducibility-study/outputs/bounded-cohort-20261109-v2 \
  --output-root /tmp/repro-raw-review/analysis/reproducibility-study/outputs/bounded-runs-20261109-v2 \
  --json /tmp/repro-v2-compatible/summary.json --csv /tmp/repro-v2-compatible/attempts.csv
python scripts/reproducibility/sensitivity_bounded_v2_compat.py \
  --primary-summary /tmp/repro-v2-compatible/summary.json \
  --output /tmp/repro-v2-compatible-posthoc
```

Use the v2 plotter only for v2: the v1 figure deliberately identifies its
unavailable structured-decision estimate. The preparers create disabled studies;
the launcher requires an explicitly enabled, hash-pinned manifest and reserves
the entire attempt budget before any paid request. Do not repurpose spent
attempt IDs or launch manifests for a new cohort.

Focused verification (offline, no scientific tools or paid requests):

```bash
PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest \
  tests/test_reproducibility*.py -q -p no:randomly -p no:cacheprovider \
  --noconftest --confcutdir=tests
```

Validation: 595 focused offline tests pass (including 31 post-hoc parser tests,
47 evidence-package tests, and 33 compatibility controls),
as do blocking repository flake8 and
the worktree source assertion. The v1 full/compact summaries produce identical
PNG bytes; v2 full/compact summaries produce identical figure data. The broad
repository pytest sweep was not run because its selection includes unmarked
real API calls and scientific scoring, which exceed this no-science validation
scope. Frozen source/input hashes and all attempt reservations were audited.

The full focused validation above used the study's Python 3.10.16 environment.
Initial PR CI passed on Python 3.10 and 3.11 but
[failed four deep-JSON tests on Python 3.12](https://github.com/royerlab/agenticCRE/actions/runs/42698735136/job/129437478254).
Python 3.12 accepts a 1,100-level synthetic JSON value that earlier parsers
reject; retained extraction metadata then exceeds the scorer's recursive
validation depth, and the post-hoc parser's depth expectations also differ.
The separate maintained adapters repair this boundary without changing the
hash-pinned study sources. All 102 relevant behavioral and compatibility tests
pass independently on Python 3.10.16, 3.11.3 and 3.12.12. Every pre-existing
assertion, including the four failure cases, is retained; no skip or xfail hides
the defect. Those behavioral tests explicitly target the maintained entrypoints,
while separate controls protect frozen-source hashes and ordinary-input equivalence.

The [cross-version evidence regression](evidence/bounded-replay-20261109/compatibility_validation.json)
re-evaluated all 60 study attempts and both smokes on all three Python versions.
Scientific outcomes, trace hashes, model/tool/token counts, reservation identities
and recorded costs match the frozen evidence. Primary and post-hoc metrics and
attempt rows are unchanged; the total remains $5.863935. Network, subprocess and
original HPC data reads were blocked during evaluation. Compatibility metadata
and relocated input paths are recorded separately from scientific results.

## Historical context

The May repeats discussed in PRs [#153](https://github.com/royerlab/agenticCRE/pull/153)
and [#238](https://github.com/royerlab/agenticCRE/pull/238) used three targets × ten
repeats × two models (60 sessions), but all recorded zero tool calls. They assess
answer consistency, not scientific tool-use reproducibility. The October pilot
in [#447](https://github.com/royerlab/agenticCRE/pull/447) had 18 live sessions;
both ON and OFF conditions retained curated scientific tools, while OFF removed
role orchestration. It was not a native-API or tool-free control. Neither pilot
is pooled with the bounded cohorts here.
