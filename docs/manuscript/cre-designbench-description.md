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
were excluded before grading. The excluded task ids are `Z5` (declined), `X4` and `X5` (no design).
The counts here come from run4b only. Do not backfill a number from `run3`, which is a separate execution of the same task ids.

This is draft description text for a benchmark that is defined in scripts/cre-designbench/.
