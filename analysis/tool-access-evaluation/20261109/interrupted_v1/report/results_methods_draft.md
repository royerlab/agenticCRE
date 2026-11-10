# Manuscript draft: matched tool-access study

## Interpretation status

Controller infrastructure designation: invalid performance contrast. SDK tool-control input closed after its 60-second default timeout. Two C sessions each received35 interrupted toolresults and anotherCsession was cancelled. All outcomes retained as infrastructure feasibility evidence; do not compare armperformance orpoolwithcorrectedv2. This execution cannot support an arm performance or curated-access effect claim.

## Results

Of 24 prespecified sessions, 5 were attempted. The primary endpoint was verified in 2/12 low-level-API sessions and 0/12 curated-access sessions. Terminal noncompletion occurred in 0/12 B and 2/12 C sessions; 10 B and 10 C sessions remain pending. A terminal resource limit or absent artifact is observed endpoint noncompletion, not a biological failure.

Across the 12 matched task–repetition pairs, 0 had two verified completions, 2 had B only, 0 had C only, 0 had neither, and 10 remained pending. The separate validator verdicts were pass/fail/unknown = 2/0/10 for B and 0/0/12 for C. An unknown scientific or evidence verdict remains unknown even when terminal endpoint noncompletion is observed.

Known SDK spend was $2.25 across all attempted runs, including failures and unplanned attempts; 1 attempted run(s) have unknown cost. Total cost per verified completion is therefore unavailable.

The trusted scientific-event log shows curated-tool use in 3/12 C sessions, no curated use in 0/12, and unknown uptake in 9/12. Exact repeated scientific method/input calls totaled 7 in 2/12 B logs and 4 in 3/12 C logs. Submitted Python code totaled 10146 bytes in 2/12 B logs and 5443 bytes in 3/12 C logs. These diagnostics describe integration behavior and are not independent task successes.

SDK-visible study tool uses totaled 124 in 5/24 raw message logs; controller handler entries totaled 42 in 5/24 logs. SDK client tool-result errors totaled 82, including 82 interruption messages. These client-side errors are distinct from backend scientific errors; attempted tool uses and backend scientific calls are different units and must not be subtracted as if one-to-one.

Externally timestamped first-correct deliverables were available for 2/24 sessions; final elapsed time was available for 4/24. No human labor or time was measured. A resource limit or an absent artifact does not establish verified completion.

### Primary endpoint by task

| Task | B verified/noncompletion/pending | C verified/noncompletion/pending | Both verified | B only | C only | Neither | Pending pair |
|---|---:|---:|---:|---:|---:|---:|---:|
| S1 | 0/0/2 | 0/0/2 | 0 | 0 | 0 | 0 | 2 |
| S2 | 0/0/2 | 0/0/2 | 0 | 0 | 0 | 0 | 2 |
| C1 | 1/0/1 | 0/1/1 | 0 | 1 | 0 | 0 | 1 |
| C2 | 1/0/1 | 0/1/1 | 0 | 1 | 0 | 0 | 1 |
| W1 | 0/0/2 | 0/0/2 | 0 | 0 | 0 | 0 | 2 |
| W2 | 0/0/2 | 0/0/2 | 0 | 0 | 0 | 0 | 2 |

Each task had two B/C repetitions. A terminal run with no verified deliverable is noncompletion; a run still in progress or lacking terminal timing evidence is pending.

### Validator verdicts by task

| Task | Level | B pass/fail/unknown | C pass/fail/unknown | Both pass | B only | C only | Both fail | Unresolved |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| S1 | single_operation | 0/0/2 | 0/0/2 | 0 | 0 | 0 | 0 | 2 |
| S2 | single_operation | 0/0/2 | 0/0/2 | 0 | 0 | 0 | 0 | 2 |
| C1 | short_composition | 1/0/1 | 0/0/2 | 0 | 0 | 0 | 0 | 2 |
| C2 | short_composition | 1/0/1 | 0/0/2 | 0 | 0 | 0 | 0 | 2 |
| W1 | bounded_optimization_workflow | 0/0/2 | 0/0/2 | 0 | 0 | 0 | 0 | 2 |
| W2 | bounded_optimization_workflow | 0/0/2 | 0/0/2 | 0 | 0 | 0 | 0 | 2 |

In this secondary table, B only and C only require a pass in one arm and an explicit fail in the other; any unknown verdict makes the pair unresolved.

### Task-level resources

| Task | B known spend (unknown runs) | C known spend (unknown runs) | B known forwards (unknown runs) | C known forwards (unknown runs) |
|---|---:|---:|---:|---:|
| S1 | $0.00 (0) | $0.00 (0) | 0 (0) | 0 (0) |
| S2 | $0.00 (0) | $0.00 (0) | 0 (0) | 0 (0) |
| C1 | $0.22 (0) | $0.91 (0) | 3 (0) | 3 (0) |
| C2 | $0.26 (0) | $0.87 (0) | 4 (0) | 6 (0) |
| W1 | $0.00 (0) | $0.00 (1) | 0 (0) | 1 (0) |
| W2 | $0.00 (0) | $0.00 (0) | 0 (0) | 0 (0) |

Spend and forwards are observed totals over the two attempts per task and arm. Parentheses count attempted runs whose corresponding resource measure is unknown; a known subtotal must not be read as a complete total when that count is nonzero.

## Methods

Six selected regulatory-genomics tasks comprised two single predictions (S1/S2), two three-candidate compositions (C1/C2), and two one-round supplied-start optimization workflows (W1/W2). Each task was run twice per arm in fresh sessions with randomized within-pair arm order. The same claude-opus-4-8 agent, scientific checkpoint, 200-bp DNA inputs, genomic cassette, head order, objective, and task-specific scientific-work cap were fixed across arms. Each session allowed at most 40 agent turns and 1800 seconds. B had sandboxed Python, files and shell plus a shared low-level scientific API. C had the same access plus curated MCP bindings to the same scientific backend. This contrast tests the added curated access layer, not bare package installation or MCP transport alone.

The primary endpoint was a complete, correct computational deliverable linked to trusted scientific events and retrievable artifacts within budget. Controller-side validation independently checked the task identity, DNA, target and stage heads, full prediction vector, arithmetic, workflow lineage, scientific-work budget and file provenance. A terminal run with no verified artifact is primary-endpoint noncompletion, even if its validator verdict is unknown. Pass means all required checks passed; fail means a definite mismatch; unknown means evidence was missing or insufficient. Accurate failure disclosure does not count as a delivered candidate. For optimization, the selected sequence was independently rescored; predicted activity was not biological validation.

Timing and cost are agent-execution measures. First-correct time is reported only when a hash-verified timestamped snapshot passed validation; otherwise final elapsed time is a separate field. SDK cost per verified completion divides all known attempted-run spend, including failed runs, by verified completions and remains unavailable when any attempted cost is unknown. Queue time, GPU allocation cost and human integration time are outside this accounting unless separately measured.

The task contract required full 304-head prediction vectors in JSON. This representation can favor in-process array handling through the low-level API over returning large curated tool payloads; the measured contrast therefore includes representation and integration effects.

Controller-only continuation: status and scheduling details were not supplied to this report builder; do not infer an agent retry from controller scheduling.

This is a selected six-task mechanistic comparison with two repetitions per arm, not an estimate of general agent reliability, unrestricted enhancer design, biological efficacy, or human time savings.
