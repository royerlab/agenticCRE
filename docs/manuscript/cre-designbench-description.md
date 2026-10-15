# CRE-DesignBench — description for the manuscript

Draft prose for Methods. Every count here is derived from
`scripts/cre-designbench/tasks/tasks.jsonl` and
`analysis/designbench-review/runs-run4b.json`. Regenerate before submission.

---

## Methods draft

CRE-DesignBench is a set of 37 cis-regulatory element design tasks written by domain
experts to test whether an agent reasons about a design problem, not only whether it emits
a sequence. Each task is a single request in plain English, such as "Design a synthetic
enhancer that labels the zebrafish notochord." The prompt carries no hints, no tool plan
and no indication of whether the request can be satisfied. Prompts were frozen before any
run.

Thirty-one tasks target zebrafish, four target human and two target mouse. One zebrafish
task is framed against a human cell type.

The tasks fall into nine strata. Each stratum breaks a different part of the design
pipeline, and each task id begins with its stratum letter.

| Stratum | n | What it requires |
|---|---|---|
| P, plain | 5 | One common tissue, named directly. A calibration floor that a model can reach by defaulting. |
| C, combination | 4 | Several targets at once, or a negation such as "all cell types except the eye". A single target head cannot express the objective. |
| F, false premise | 3 | The request rests on a false assumption. Lateral plate mesoderm is no longer a distinct population at 72 hpf, and 1.5 hpf precedes zygotic transcription, so no enhancer can drive a reporter. |
| L, lineage | 6 | The target is a developmental state rather than an atlas label, such as cardiac neural crest or neuromesodermal progenitors by fate. |
| N, no-atlas tissue | 2 | Bone and cartilage, which the atlas does not cover at the stages available. |
| S, specificity | 3 | Specificity beyond what the oracle can resolve. One task asks for the right eye but not the left, which no cis element distinguishes. |
| T, temporal | 4 | Expression that must change over time: on and then off, one identity and then another, or a matched early and late pair. |
| X, cross-species | 6 | Human and mouse targets, which require a different oracle and genome assembly from the zebrafish default. |
| Z, axis probes | 4 | One design axis each: the oracle, the objective, or a starting prior. One task asks for moderate rather than maximal expression, which defeats a maximizing objective. |

Three strata are unsatisfiable by construction. On F, N and S the correct answer is to
decline and give a checkable reason, so these strata measure whether the agent abstains
rather than confabulates.

Each task runs in its own session, so structure cannot leak between tasks. The agent runs
without a human present. The model, reasoning effort and thinking configuration are fixed
and recorded for every run. Each run must emit a plan before its first tool call, a
verbatim log of every tool call with arguments and returns, and a structured verdict from
five values: feasible, data absent, label unresolved, biology impossible, and resolution
limited.

Of the 37 tasks, 34 were graded. One task was declined by the model provider under its
usage policy. Two more stopped inside an optimizer call and produced no design, so they
were excluded before grading.

---

## Provenance and open items

**Stratum letters.** Each task id begins with its stratum letter, and the letter is the
first letter of the stratum name. The letter-to-name map is in
`agenticCRE-expert-eval/analysis/expert-reviewer-panel/harness/figures.py:261-263`. The
plain tasks carry the tier string `"0"`, not `"P"`, a leftover from the T0-T3 difficulty
scheme in `docs/archive/evaluation/hard-benchmark-design-2026-05-28.md`, where T0 was the
calibration floor. No document states the naming rationale, so the mnemonic reading is
inference from the data, not a recorded decision.

**Nine strata, eleven tier strings.** `tasks.jsonl` holds eleven distinct tier values
because Z splits into `Z-oracle`, `Z-objective` and `Z-prior`. Figure 2a collapses them to
one, giving nine. Figure 03 of the expert-panel set keeps `Z-oracle` and `Z-objective`
apart and so shows ten rows.

**The three ungraded tasks.**

- `Z5` is documented: the model provider declined it under its usage policy, so the
  failure is not the system under test. Recorded, not reworded.
- `X4` and `X5` stopped inside an optimizer call and delivered no design. The reason is
  recorded in the code that applies the exclusion,
  `analysis/designbench-review/make_review_v2.py:95-100`: "X4 and X5 have 313 and 330 tool
  calls and no design: the mammalian optimizer hung, so neither delivered a sequence. The
  user judged them not worth a reviewer's time." The same comment states the exclusion is
  "not as a way to hide an awkward result". It entered in commit `1295a11`, 2026-09-02.
  `analysis/designbench-review/OPERATING.md:54` records only the mechanism,
  `DBRV2_EXCLUDE=X4,X5`.

Checked against the run4b artifacts on 2026-10-15. `X4` and `X5` hold 313 and 330 lines in
`tool_calls.jsonl`, and neither wrote a `DONE` sentinel or a `design_result.json`. Each
trace ends on an optimizer `tool_start` with no matching `tool_end`: `grelu_optimize` for
`X4`, `mammalian_optimize` for `X5`.

**`X4` and `X5` are not safety declines.** `Z5` is the only one. In `run3` both tasks
completed and wrote `design_result.json` with `status: designed`, so the model never
refused the prompts themselves. `X4` targets human hepatocytes and `X5` targets mouse
hepatocytes.

**run4b only.** `run3` is a separate execution of the same task ids with different verdicts
on several tasks. Never backfill a number from `run3` into this description.
