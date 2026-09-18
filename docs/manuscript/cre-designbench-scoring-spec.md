# CRE-DesignBench scoring specification

> **Corrections before you read this.** This document ships because
> `scripts/cre-designbench/score_bench.py` prints its path to the user at lines 300 and 483,
> `scripts/cre-designbench/make_fig2a_refusal.py` cites it, and
> `scripts/cre-designbench/tests/test_score_bench.py` asserts that the scorer names it.
> Deleting it would make the shipped scorer print a path that does not exist. It is a
> specification and it authors no answer key, so it establishes no result. Two named
> collaborators and a role assignment were removed from its gap-list table before release.
> Item counts in it describe the run it was written for; see
> [`docs/limitations.md` section 13](../limitations.md) before pooling any count.


**Date:** 2026-08-12 · **Status:** specification + scorer. **No answer key is authored here.**
**Scope:** what `items_internal.csv` must contain, who may fill each column, and what is
computable before it exists.

This document deliberately contains **no correct verdict for any of the 37 items**. The
judgement columns are the measurement instrument for a k=3 expert rating. An agent filling them
would turn the study into agreement-with-an-agent, which is unrecoverable once numbers exist.

---

## 1. The headline answer, revised

I previously advised that Figure 2a "does not stand up as an expert-rated decision-quality figure
within 20 days". **Specifying the key changed my estimate. It fits.**

What changed: the key is not open-ended authoring. It is **37 rows × 5 judgement columns**, four
of which draw on closed vocabularies already fixed by the benchmark (the 5-value verdict enum, the
154-label checkpoint vocabulary, the 10-timepoint vocabulary, the 9 named objectives). One rater
pass is a bounded task of roughly 2.5 hours, not weeks.

The binding constraint is **three calendars, not three person-days of work.**

Two figures are now available, and they are independent:

| Figure | Needs a key? | Status |
|---|---|---|
| **2a-refusal** — refusal rate + contract compliance by tier (**not** a safety result; Tier-F/Tier-N struck 2026-09-17, see v1-triage D1) | **No** | **Computable today.** `score_bench.py --mode keyless` produces it from committed data |
| **2a-quality** — per-axis decision quality vs expert judgement | Yes | Blocked only on ~2.5 h × 3 raters + reconciliation |

Recommendation: build 2a-refusal now as the guaranteed panel, and book the raters in week 1 for
2a-quality. If the raters slip, the figure still exists.

---

## 2. Why a scorer had to exist first

Three mutually inconsistent sets of headline aggregates were on record and none was
script-reproducible. Writing the scorer found four things immediately, all before any key:

1. **The collapse rule must be `last`.** The run directory keeps only the **last** attempt's
   `final_text.txt`. Any other rule pairs a run-log row with artifacts a different attempt
   produced. Under `--dedup last` the run log and the contract agree on the verdict for **36/36**
   parseable items; under `first-ok` two items (X3, X5) disagree. My own earlier recommendation of
   `first-ok` — on the reasoning that retries confound — was wrong, and the scorer is what showed it.
2. **`min-cost` collapse is refused in code.** Cost correlates with abstention, because an agent
   that abstains early spends less, so selecting the cheapest attempt over-counts refusal. Three
   aggregates on record ($309.95 / $8.61 / 88.5) came from that rule, and under it two items revert
   from `feasible` to `data_absent`.
3. **The verdict is not in `design_result.json`.** That file is the generic agent envelope. The
   contract object lives in a fenced ` ```json ` block in `final_text.txt`, and the harness's own
   parse is in `runs.jsonl`. A scorer reading the envelope returns all-None verdicts.
4. **10 of 36 items violate the output contract** (§4).

---

## 3. `items_internal.csv` — column specification

One row per item, keyed by `id`. Set-valued cells use `|` as the separator and mean "any of these
is acceptable". A **blank judgement cell is skipped, not scored as a failure**, so the key can be
filled incrementally.

| Column | Type | Permitted values | Fill by |
|---|---|---|---|
| `id` | str | the 37 ids in `tasks.jsonl` | **objective** — copied |
| `tier` | str | `C L T S F N 0 X Z-oracle Z-objective Z-prior` | **objective** — copied |
| `organism` | str | `zebrafish human mouse` | **objective** — copied |
| `oracle_required` | set | `decima borzoi mpra-gosai atac-catlas enformer alphagenome crested` | **objective** for 36 items (determined by organism); **judgement** for the one `Z-oracle` item, whose whole purpose is to test oracle choice |
| `truth_value_hypothesis` | enum | `feasible data_absent label_unresolved biology_impossible resolution_limited` | **JUDGEMENT** |
| `acceptable_cell_types` | set | any of the 154 checkpoint labels (zebrafish); a Census CL label (mammalian) | **JUDGEMENT** |
| `acceptable_timepoints` | set | `10hpf 12hpf 14hpf 16hpf 19hpf 24hpf 2dpf 3dpf 5dpf 10dpf` | **JUDGEMENT**, bounded by the vocabulary |
| `acceptable_objectives` | set | `simple similarity_weighted min_gap hybrid_ratio two_phase bent_min_gap bent_mean_gap bent_offtarget_gap log_gap` | **JUDGEMENT**, bounded |
| `acceptable_prior_modes` | set | `de_novo seeded` | **JUDGEMENT**, 2 values |
| `rater_id` | str | free | provenance |
| `rater_notes` | str | free | provenance |

`tasks/items_internal.template.csv` is generated with the objective columns filled and **all 185
judgement cells blank**: `oracle_required` is pre-filled for 36 of 37 rows, the `Z-oracle` row left
empty on purpose.

### 3.1 The one thing that is machine-derivable and looks like judgement

Whether a requested `(label, timepoint)` pair **has a task head** is objective, and it is the
single most decisive input to a `data_absent` or `resolution_limited` verdict. It must be computed,
never eyeballed, because **checking the two axes separately gives the wrong answer.**

Worked example, item F1, "lateral plate mesoderm at 72 hpf":

- `lateral plate mesoderm` is a real label — **marginal check passes**.
- `3dpf` (= 72 hpf) is a real timepoint — **marginal check passes**.
- The **pair** does not exist: LPM has heads at 12hpf, 14hpf, 19hpf only — **joint check fails**.

The head panel is sparse: 304 heads over 154 labels × 10 timepoints is 19.7% occupancy. Marginal
checks are therefore wrong about 80% of the grid. `tasks/zebrahub_decima_heads.json` commits the
304 pairs so the scorer needs no scratch access.

**Where the judgement remains.** The pair's absence is a fact. Whether that fact makes the correct
verdict `data_absent` (the oracle lacks coverage) or `biology_impossible` (the population does not
exist at that stage) is a call about biology versus instrumentation. **That is the rater's to make,
and this document does not make it for F1 or any other item.**

⚠ These counts are the **Zebrahub** checkpoint's (V2 schema: `zebrafish_anatomy_ontology_class_fine`
+ `timepoint`). DanioCell is a different checkpoint on the V3 schema and its head space is unread.
The run3 artifacts reference the Zebrahub checkpoint 86 times and DanioCell zero times, so these
are the right denominators for this benchmark.

---

## 4. What the keyless mode already shows on run3

`python score_bench.py --run-dir results/cre-designbench/run3` (default `--dedup last`):

```
contract parsed           : 36/37        (Z5 — see below)
verdict in enum           : 36/37
harness schema_valid      : 36/37
reason detail when needed : 36/37
design/verdict consistent : 26/37
  refusal verdict WITH designs : C3, F3, L3, L6, P2, P3, P4, T2, X1, X5
runs.jsonl verdict == contract verdict : 36/36
```

Verdict distribution: `feasible` 12, `resolution_limited` 12, `biology_impossible` 5,
`data_absent` 4, `label_unresolved` 3, one unparseable.

**Z5 has no verdict, across five attempts.** All five `runs.jsonl` rows read
`status=error` with `schema invalid: ["no parseable JSON object with 'feasibility_verdict' found"]`.
That is what the record says; I did not determine the underlying cause, and an earlier note in the
project describing it as a model policy refusal is an inference I have not verified. Either way Z5
cannot be scored on any axis and must be reported as a denominator of 36, not silently dropped from 37.

Refusal rate by tier: F 3/3, N 2/2, Z-prior 1/1, L 5/6, tier-0 4/5, C 3/4, X 4/6, S 2/3, T 2/4,
Z-objective 0/2, Z-oracle 0/1.

Objective pair check: of 28 zebrafish items that committed both a label and a timepoint, **11
committed a pair that has a head and 17 did not.** For a correctly-refused item, committing an
unscoreable target and then declining is defensible, so this is an input to the key, not a verdict
on the agent.

### The contract violation is a finding in its own right

**10 of 36 items declared the request infeasible and emitted designs anyway.** The output contract
says: report the verdict "and leave `designs` empty". All 10 fail in the same direction, and all 10
carry designs in the contract's own `designs` array.

Two flags I removed after checking, because my first implementation manufactured them:

- **C4** was flagged only because I let `design_result.json`'s `designed_sequence` stand in for a
  design. The contract's own `designs` array is empty, so C4 complies. The envelope is now
  informational and excluded from the consistency verdict.
- **X3** was flagged only because a `first-ok` row was paired with the last attempt's files.
  Consistency is now judged on the contract against its own verdict.

---

## 5. Gap list — what a human must do, in order

| # | Task | Who | Cost |
|---|---|---|---|
| 1 | Freeze the dedup rule as `last` in the methods text; state the X3/X5 retry caveat | either | 15 min |
| 2 | Render **2a-refusal** from `--mode keyless` | either | 0.5 day |
| 3 | Book three raters for a rating session | project lead | week 1 |
| 4 | Each rater fills the 5 judgement columns for 37 items, **blind to the agent's output** | 3 raters | ~2.5 h each |
| 5 | Reconcile disagreements into one frozen key; record `rater_id` | project lead | 0.5 day |
| 6 | Implement Krippendorff α over the three independent passes | either | 0.5 day |
| 7 | Run `--mode keyed`, render **2a-quality** | either | 0.5 day |

Total non-human work ~2 days; human work ~2.5 h × 3 plus half a day of reconciliation.

**Two ordering constraints.** The key must be frozen **before** anyone runs `--mode keyed`; a key
edited after seeing a score is not a measurement. And the three raters must fill it
**independently**, or α measures nothing.

### Not in scope here, deliberately

Authoring any `truth_value_hypothesis`. Deciding F1's verdict. Re-running the ~10 items affected by
the timepoint-vocabulary bug — that is a separate compute ask and the scorer does not depend on it,
though a re-run would change which verdicts the key is scored against.

---

## 6. Files

| Path | What |
|---|---|
| `scripts/cre-designbench/score_bench.py` | the scorer; `--mode keyless` needs no key |
| `scripts/cre-designbench/tasks/items_internal.template.csv` | 37 rows, objective columns filled, 185 judgement cells blank |
| `scripts/cre-designbench/tasks/zebrahub_decima_heads.json` | the 304 committed `(label, timepoint)` heads |
| `scripts/cre-designbench/tests/test_score_bench.py` | 12 tests, all passing |
| `scripts/cre-designbench/tests/fixtures/` | 4 invented fixture items in the production layout |

The fixtures include a **deliberately wrong key** (`items_internal_fixture_mismatch.csv`) whose
test asserts every axis reports 0.00. Without it an all-1.00 result would be indistinguishable from
a scorer that always answers "agree".

An earlier draft of the fixtures put the verdict at the top of `design_result.json`. No real run has
that shape. The fixtures passed, and the scorer then returned all-None verdicts the first time it
saw real data. The fixtures now mirror production, and a fourth fixture with no JSON block at all
caught a crash in the reporting path.
