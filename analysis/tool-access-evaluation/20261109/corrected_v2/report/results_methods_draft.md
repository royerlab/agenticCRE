# Manuscript draft: matched tool-access study

## Interpretation status

Controller infrastructure review designated this execution valid for the prespecified descriptive comparison. All 24 frozen sessions have normal known-cost SDK terminals, exact intended tool inventories, matched shared configuration, and concordant raw tool/handler evidence; frozen scientific assets and all original validations verify, and offline reports reproduce exactly. Validity is restricted to the descriptive added-curated-interface comparison under the strict output contract. Incompletely specified layout/source-field rules, adaptive post-hoc sensitivity, and a per-call iteration/aggregate-forward instrument that does not enforce aggregate optimizer starts must be disclosed. This designation does not certify whole-answer scientific correctness, biological efficacy, general reliability, or human effort savings.

## Results

Of 24 prespecified sessions, 24 were attempted. The primary endpoint was verified in 9/12 low-level-API sessions and 8/12 curated-access sessions. Terminal noncompletion occurred in 3/12 B and 4/12 C sessions; 0 B and 0 C sessions remain pending. A terminal resource limit or absent artifact is observed endpoint noncompletion, not a biological failure.

Across the 12 matched task–repetition pairs, 8 had two verified completions, 1 had B only, 0 had C only, 3 had neither, and 0 remained pending. The separate validator verdicts were pass/fail/unknown = 9/2/1 for B and 8/4/0 for C. An unknown scientific or evidence verdict remains unknown even when terminal endpoint noncompletion is observed.

Known SDK spend was $9.54 across all attempted runs, including failures and unplanned attempts; pooled cost per verified completion was $0.56.

The trusted scientific-event log shows curated-tool use in 10/12 C sessions, no curated use in 2/12, and unknown uptake in 0/12. Exact repeated scientific method/input calls totaled 47 in 12/12 B logs and 13 in 12/12 C logs. Submitted Python code totaled 79278 bytes in 12/12 B logs and 230507 bytes in 12/12 C logs. These diagnostics describe integration behavior and are not independent task successes.

SDK-visible study tool uses totaled 241 in 24/24 raw message logs; controller handler entries totaled 241 in 24/24 logs. SDK client tool-result errors totaled 0, including 0 interruption messages. These client-side errors are distinct from backend scientific errors; attempted tool uses and backend scientific calls are different units and must not be subtracted as if one-to-one.

Externally timestamped first-correct deliverables were available for 17/24 sessions; final elapsed time was available for 24/24. No human labor or time was measured. A resource limit or an absent artifact does not establish verified completion.

### Primary endpoint by task

| Task | B verified/noncompletion/pending | C verified/noncompletion/pending | Both verified | B only | C only | Neither | Pending pair |
|---|---:|---:|---:|---:|---:|---:|---:|
| S1 | 2/0/0 | 2/0/0 | 2 | 0 | 0 | 0 | 0 |
| S2 | 2/0/0 | 2/0/0 | 2 | 0 | 0 | 0 | 0 |
| C1 | 2/0/0 | 2/0/0 | 2 | 0 | 0 | 0 | 0 |
| C2 | 2/0/0 | 2/0/0 | 2 | 0 | 0 | 0 | 0 |
| W1 | 0/2/0 | 0/2/0 | 0 | 0 | 0 | 2 | 0 |
| W2 | 1/1/0 | 0/2/0 | 0 | 1 | 0 | 1 | 0 |

Each task had two B/C repetitions. A terminal run with no verified deliverable is noncompletion; a run still in progress or lacking terminal timing evidence is pending.

### Validator verdicts by task

| Task | Level | B pass/fail/unknown | C pass/fail/unknown | Both pass | B only | C only | Both fail | Unresolved |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| S1 | single_operation | 2/0/0 | 2/0/0 | 2 | 0 | 0 | 0 | 0 |
| S2 | single_operation | 2/0/0 | 2/0/0 | 2 | 0 | 0 | 0 | 0 |
| C1 | short_composition | 2/0/0 | 2/0/0 | 2 | 0 | 0 | 0 | 0 |
| C2 | short_composition | 2/0/0 | 2/0/0 | 2 | 0 | 0 | 0 | 0 |
| W1 | bounded_optimization_workflow | 0/2/0 | 0/2/0 | 0 | 0 | 0 | 2 | 0 |
| W2 | bounded_optimization_workflow | 1/0/1 | 0/2/0 | 0 | 1 | 0 | 0 | 1 |

In this secondary table, B only and C only require a pass in one arm and an explicit fail in the other; any unknown verdict makes the pair unresolved.

### Task-level resources

| Task | B known spend (unknown runs) | C known spend (unknown runs) | B known forwards (unknown runs) | C known forwards (unknown runs) |
|---|---:|---:|---:|---:|
| S1 | $0.41 (0) | $0.56 (0) | 4 (0) | 2 (0) |
| S2 | $0.41 (0) | $0.72 (0) | 3 (0) | 2 (0) |
| C1 | $0.38 (0) | $1.25 (0) | 7 (0) | 6 (0) |
| C2 | $0.49 (0) | $1.80 (0) | 7 (0) | 10 (0) |
| W1 | $0.70 (0) | $1.07 (0) | 1207 (0) | 1206 (0) |
| W2 | $0.84 (0) | $0.92 (0) | 1212 (0) | 1206 (0) |

Spend and forwards are observed totals over the two attempts per task and arm. Parentheses count attempted runs whose corresponding resource measure is unknown; a known subtotal must not be read as a complete total when that count is nonzero.

## Methods

Six selected regulatory-genomics tasks comprised two single predictions (S1/S2), two three-candidate compositions (C1/C2), and two one-round supplied-start optimization workflows (W1/W2). Each task was run twice per arm in fresh sessions with randomized within-pair arm order. The same claude-opus-4-8 agent, scientific checkpoint, 200-bp DNA inputs, genomic cassette, head order, objective, and task-specific scientific-work cap were fixed across arms. Each session allowed at most 40 agent turns and 1800 seconds. B had sandboxed Python, files and shell plus a shared low-level scientific API. C had the same access plus curated MCP bindings to the same scientific backend. This contrast tests the added curated access layer, not bare package installation or MCP transport alone.

The primary endpoint was a complete, correct computational deliverable linked to trusted scientific events and retrievable artifacts within budget. Controller-side validation independently checked the task identity, DNA, target and stage heads, full prediction vector, arithmetic, workflow lineage, scientific-work budget and file provenance. A terminal run with no verified artifact is primary-endpoint noncompletion, even if its validator verdict is unknown. Pass means all required checks passed; fail means a definite mismatch; unknown means evidence was missing or insufficient. Accurate failure disclosure does not count as a delivered candidate. For optimization, the selected sequence was independently rescored; predicted activity was not biological validation.

Timing and cost are agent-execution measures. First-correct time is reported only when a hash-verified timestamped snapshot passed validation; otherwise final elapsed time is a separate field. SDK cost per verified completion divides all known attempted-run spend, including failed runs, by verified completions and remains unavailable when any attempted cost is unknown. Queue time, GPU allocation cost and human integration time are outside this accounting unless separately measured.

The task contract required full 304-head prediction vectors in JSON. This representation can favor in-process array handling through the low-level API over returning large curated tool payloads; the measured contrast therefore includes representation and integration effects.

Controller-only continuation: Corrected v2 completed all 24 prespecified sessions in one allocation without controller continuation or selective replacement. Interrupted v1 attempts are retained separately and excluded from this comparison.

This is a selected six-task mechanistic comparison with two repetitions per arm, not an estimate of general agent reliability, unrestricted enhancer design, biological efficacy, or human time savings.
