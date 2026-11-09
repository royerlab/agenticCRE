# Tooling and reproducibility evaluation: completed work

The matched access-layer experiment and two bounded replay cohorts are complete. The strongest supported claim is that agenticCRE exposes regulatory-genomics operations to natural-language agents and retains computational evidence that can be inspected and checked. These experiments do not establish reduced human effort or a benefit from the full three-role harness.

## Matched access-layer experiment

Six selected tasks, two repetitions per condition, 24 sessions; the same Claude Opus 4.8 backbone, scientific backend, physical context, inputs and resource limits. B provides a low-level Python API. C provides that same API plus curated MCP tools. Both already use agenticCRE's integrated scientific backend. This is an added-interface comparison, not raw packages versus the whole agenticCRE system.

| Measurement | B: low-level API | C: added curated tools |
|---|---:|---:|
| Frozen strict deliverable passes | 9/12 | 8/12 |
| Single prediction and candidate-ranking passes | 8/8 | 8/8 |
| Optimization-workflow strict passes | 1/4 | 0/4 |
| Separate post-hoc shape sensitivity: computational-field passes | 11/12 | 9/12 |
| SDK API cost, all outcomes | $3.2158 | $6.3229 |
| Cost per strict pass, including unsuccessful spend | $0.3573 | $0.7904 |
| Median final session time, all 12 outcomes | 61.1 s | 259.3 s |
| Oracle evaluations | 2,440 | 2,432 |

All 24 sessions reached normal SDK termination, with known costs and no SDK interruptions. The frozen summary contains a generic unknown-cost caveat; it does not apply to this completed cohort. The one unknown-cost attempt belongs to the excluded infrastructure pilot. Ten of twelve C sessions actually used a curated tool; two used only the shared API. This is a comparison of available interfaces, not mandatory use of one interface. The sample is descriptive, with only six selected tasks and two repetitions per arm.

All 16 prediction and ranking sessions passed. Seven of eight workflow sessions produced optimized DNA and independently rescored it. Only one workflow met every frozen output check. Three additional workflows passed a separate, fixed post-hoc shape analysis that preserved every DNA sequence, number and source event. The prompt did not fully specify three layout restrictions enforced by the checker; these secondary results must not replace the primary scores.

The remaining workflow findings differ: one C run has an extra-row/ranking inconsistency; two C runs place a real optimizer event in `source_event_id` while correctly naming the later prediction in a separate `rescore_event_id`, which conflicts with the checker's source-field requirement; one B run lost the optimizer payload, exhausted its budget attempting recovery, and disclosed that it returned the starting sequence. All 43 reported candidate rows match observed DNA/vectors and have correct required numerical fields, but only 41/43 declared source IDs link the corresponding prediction. The prompt names `source_event_id` without explicitly requiring a prediction event, so these two failures are source-field mismatches against the checker, not fabricated evidence or absent rescoring. Ancillary prose and accounting still contain errors. Computational-field verification is not a whole-answer or biological-adequacy grade.

Curated availability did not improve the measured strict endpoint and had higher recorded cost in this small study. Scientific call wall time was similar (430.2 versus 433.9 seconds for prediction/optimization, including errors). The full 304-head JSON requirement can favor in-process array handling and includes representation/transfer effort in the contrast. Submitted code bytes include copied arrays; repeated backend-call counts include metadata probes. Neither measures human labor. The backend enforced a one-round limit per optimization call and a total forward cap, but did not enforce the requested one-start limit as an aggregate attempt count; the B recovery failure attempted a second partial optimization within that cap.

## Bounded replay experiment

Two separate 30-session cohorts and two smoke tests are published in [PR #497](https://github.com/royerlab/agenticCRE/pull/497). The corrected v2 uses Claude Sonnet 4.5, three questions on one fixed candidate panel, ten repetitions each, and only two replay tools, with no Python/calculator/shell. All 120 requests hit replay and request sequences repeated within each task.

The frozen parser accepted 15/30 answers; all 15 decisions were correct and consistent. None passed the full numerical contract. A separate post-hoc parser recovered all 30 correct, consistent decisions; numerical-contract passes remained 0/30. This shows that repeated requests and decisions need not yield accurate reported calculations under this restricted interface. It is not a measurement of the production agent's numerical reliability or full-workflow reproducibility. The earlier v1 replay coverage/parser failures remain a separate cohort.

## Costs and resources

| Recorded benchmark API cost | USD |
|---|---:|
| Corrected 24-session access study | 9.53873320 |
| Access pilot and short/long smoke tests, known charges | 2.38822690 |
| Both replay cohorts and their smoke tests | 5.86393500 |
| **Known subtotal** | **17.79089510** |

One cancelled access-pilot attempt has unknown actual cost; its configured $7 cap remains an accounting reservation, not a measured charge. These are recorded benchmark usage costs, not provider-invoice reconciliation. Interactive development/orchestrator/reviewer charges are unavailable; historical 18-run harness costs are excluded.

The corrected study reserved one GPU, eight CPUs and 96 GB for 1 h 20 min 24 s (1.34 GPU-reservation hours). Including scientific preflight and the interrupted pilot allocations, reservation totals 1.6464 GPU-hours. Reservation and scientific-call wall time are not measured GPU utilization. The replay cohorts used no GPU or new scientific inference. Scientific predictions use a fixed genomic cassette context with an unvalidated TSS-placement assumption; computational validation does not validate that biological placement or enhancer efficacy.

## Manuscript and remaining work

Use [the proposed Results text](manuscript_results.tex) alongside the separate human decision-quality evaluation, with detailed methods and limitations in the supplement. Prefer: “agenticCRE exposes established regulatory-genomics operations to natural-language agents and preserves linked computational evidence for inspection.” Attach the observed task-specific completion counts. The present comparison does not support “reduces effort,” a general reliability claim, or a three-role harness advantage.

No additional expert panel is needed for these computational checks. Further experiments are conditional on a broader claim: a matched raw-library baseline for whole-system integration benefit; measured human time/interventions for human-effort savings; or repeated production P1/L3/Z3 workflows for production reproducibility. The original full-harness 30-run draft remains unexecuted; the bounded replay study is a narrower diagnostic. Before another paid cohort, make the public output schema explicit, return durable scientific artifacts and computed summaries, and enforce the intended aggregate optimization-attempt limit. Treat those repairs as a new experimental version.

The final evidence package contains 481 selected files in a 2.34 MB archive. An independent offline replay reproduced all 24 original validations, the summary, and the fixed sensitivity exactly. [Reproduction instructions](reproduction.md), [cost ledger](execution_cost_ledger.json), [strict-result figure](corrected_v2/figures/access_study.pdf), and [claim scope](claim_scope.md) accompany [PR #496](https://github.com/royerlab/agenticCRE/pull/496). Manuscript source files were left unchanged. No further paid runs are queued by these studies.
