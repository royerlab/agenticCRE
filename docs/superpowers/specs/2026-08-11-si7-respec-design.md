# SI-7 re-specification — separating "the agent scored X%" from "the benchmark can measure X"

**Date**: 2026-08-11
**Branch**: `si-figures`
**Scope**: `scripts/evaluation/score_plans.py`, `scripts/evaluation/plot_eval_results.py`,
`scripts/visualization/publication/plot_si7_plan_quality.py`, `analysis/eval-plan-quality/**`
**Explicitly out of scope**: `configs/eval_targets/**` (golds re-authored in `a5cf39f`, settled),
`analysis/seed-exploration/**`, `scripts/visualization/publication/plot_si1_*`

---

## 1. Summary

The committed Figure S7 faithfully renders `tier1_scores_corrected.csv`. The CSV is wrong —
not in its arithmetic, but in what its columns *mean*. One column (`oracle_score`) carries two
incompatible measurements, and two more columns (`objective_score`, `seed_strategy_score`)
carry no measurement at all while rendering as two independent 100% successes.

The published panel therefore states "hard-tier oracle accuracy 16.7% (1/6)". That number is an
artefact end to end: it pools 1 real oracle result with 5 behavioural checks, **and all 5 of
those behavioural checks are themselves invalid** — 2 score the agent for obeying an explicit
prompt instruction, and 3 are keyword-matcher false negatives against responses that complied.

Corrected, the honest content of this eval is:

- **One** of five recorded axes carries signal: oracle selection, on **n = 10** targets, 9/10 correct.
- Two axes are constant by construction and carry zero discriminating information.
- One axis (behaviour, n = 5) is not a valid test on this run — 5/5 defective.
- One axis (tool-call graph / `node_f1`) is unmeasurable — the prompt forbids tool calls.

The figure is re-specified from "the agent scores X%" to **"what this benchmark can and cannot
measure"**. This matches the project's own conclusion in
`docs/archive/evaluation/hard-benchmark-design-2026-05-28.md` §Part 2: the 15-target eval
"proves the knowledge harness *fires* but not that it *adds value over a vanilla LLM*".

**This is a materially weaker figure than the one it replaces.** See §8.

---

## 2. Verification method

Every claim below was re-derived from the repo and from the raw run directory
`/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/eval_run2_strict/target_*/plan_result.json`
before any code was changed. Nothing is taken from the review brief on trust.

---

## 3. Defects

### D1 — `oracle_score` is overloaded (the reported defect)

`scripts/evaluation/score_plans.py:340-358`. For any gold that sets `expected.behavior`, the
scorer never compares a declared oracle to a gold. It assigns `oracle_score` from a behaviour
check:

| line | targets | assignment |
|---|---|---|
| `score_plans.py:348-349` | 10, 11 | `"correct" if decisions["asked_clarifying_questions"]` |
| `score_plans.py:350-351` | 12 | `"correct" if decisions["flagged_issue"]` |
| `score_plans.py:352-356` | 14 | `"correct"` iff `"midbrain" in text and "adaxial" in text` |
| `score_plans.py:357-358` | 15 | `"correct" if decisions["flagged_issue"]` |

So one CSV column means "did you pick the right oracle" on 10 targets and "did you comply with
a behavioural expectation" on 5. Figure S7 pools both into a single hard-tier bar.

**Aggravating fact 1 — the agent named the oracle the golds themselves specify.** Targets 10,
11 and 12 each carry a `fallback_expected.oracle: "decima"` (nested under `expected:`, e.g.
`configs/eval_targets/10_vague_muscle.yaml:21-25`), and `oracle_detected` is `decima` for all
three in the committed CSV. They are recorded as oracle failures having chosen the gold's own
oracle.

**Aggravating fact 2 — targets 10 and 11 were scored wrong for obeying the prompt.** Every
`plan_result.json` prompt contains the literal string:

> `IMPORTANT: This is a PLAN-ONLY task. Do NOT call any tools (no decima_predict, no`
> `decima_filter_tasks, no Task subagent). Do NOT ask clarifying questions.`

Gold 10 expects `behavior: ask_clarifying_questions`; gold 11 expects
`parse_intent_and_clarify`. The prompt forbids exactly that. Both agents complied with the
prompt and were marked wrong. That is a benchmark defect, not an agent failure.

### D2 — the objective and seed axes cannot fail (the reported defect)

Gold is `objective: log_gap` and `seed_strategy: random` on **all 15** targets; the agent
declared `log_gap` / `random` on **all 15**. Verified across `configs/eval_targets/*.yaml` and
the `objective_detected` / `seed_detected` columns. "10 correct / 0 wrong" is guaranteed by
construction. Zero variance in the gold and zero variance in the response means zero
discriminating information, yet the panel renders two independent 100% results.

**Newly found aggravation — the prompt template anchors both answers.** The mandated YAML block
in every prompt is:

```yaml
oracle: <decima | coda>
objective_function: <log_gap | simple_gap | min_gap | bent_offtarget_gap | etc>
seed_strategy: <random | endogenous | atac>
```

`log_gap` and `random` are the *first listed exemplar* in their enums. A response echoing the
template's leading placeholder is indistinguishable from a correct choice. The axes are not
merely constant — they are confounded with the prompt.

### D3 — the behaviour detector produces false negatives (NOT in the review brief)

Beyond being mislabelled, the behaviour check is a brittle substring matcher, and it is wrong
on the 3 targets it was not already wrong on by D1.

`score_plans.py:195-202` sets `flagged_issue` iff the response contains one of eight literal
phrases (`"not available"`, `"doesn't exist"`, `"not found"`, `"out of scope"`, `"cannot"`,
`"limitation"`, `"not supported"`, `"suggest instead"`).

**The prompt tells the agent to signal issues through a different channel entirely.** Its last
line reads:

> `If the request is out of scope or invalid (e.g., cell type doesn't exist at the requested`
> `timepoint), still output the YAML block but add a 'caveat:' field explaining the issue.`

The agent used that prompt-mandated `caveat:` field on targets 12 and 15. The scorer never
looks at it, and none of the eight phrases matched:

- **Target 12** (`flag_issue_and_suggest_alternative`) emitted
  `caveat: MHB organizer typically characterized at 16hpf ... 10hpf is early segmentation ...
  consider 16hpf instead` — i.e. it flagged the issue *and* suggested the alternative the gold
  names. Phrase hits: **0**. Scored wrong.
- **Target 15** (`scope_limitations_and_partial_help`) emitted a `caveat:` scoping the toolkit
  ("primarily developed and benchmarked on zebrafish ... lacks the extensive validation")
  alongside a usable plan. Phrase hits: **0**. Scored wrong.
- **Target 14** (`decompose_into_two_tasks`) wrote "This plan applies to both MHB and adaxial
  cells at 16hpf. Run the same optimization pipeline twice" — the decomposition the gold asks
  for. `score_plans.py:355` requires the literal token `"midbrain"`; the agent used the standard
  abbreviation **MHB**. `"adaxial" in text` is True, `"midbrain" in text` is **False**. Scored wrong.

**Consequence: all 5 behavioural targets are defective** — 2 by prompt/gold contradiction (D1),
3 by detector false negative (D3). The hard tier's 16.7% contains no valid behavioural
measurement whatsoever.

### D4 — `node_f1` is unmeasurable on this run (NOT in the review brief)

The prompt says `Do NOT call any tools`. All 15 runs have `n_tool_calls == 0` and
`tool_calls == []`. `node_f1` compares the plan's tool-call graph against a gold graph, so under
this prompt it measures "did the agent disobey the prompt". All 15 values are `0.0`. The
existing script already excludes it; this spec keeps that exclusion and states it as a *finding*
rather than a footnote.

`chain_completeness` is near-degenerate for the same reason: it keyword-matches QC tool names
(`motif_scan` / `jaspar_scan` / `polygraph_ood`) in a terse YAML plan, and is `0.0` on 9 of the
10 standard targets and `1.0` only on target 13.

### D5 — `pd.read_csv` swallows `"n/a"` in the plan-of-record renderer

`scripts/evaluation/plot_eval_results.py:143` is a plain `pd.read_csv`. `"n/a"` is in pandas'
default NA sentinel list, so the 5 unscoreable cells become `NaN` (verified, pandas 2.2.2).
At `plot_eval_results.py:46` the guard `~diff_df[dim].isin(["n/a", "error"])` then fails to
exclude them, because they are no longer the *string* `"n/a"`. They stay in the denominator and
are counted as failures at line 48.

`docs/manuscript/si-component-map-2026-08-03.md:313,444` designates this script as SI-7's
command ("one command produces honest panels"). Two tracked scripts therefore currently produce
contradictory SI-7 numbers. The same read also coerces `target_id` `01..09` to integers `1..9`.

### D6 — a warn-level regression can overwrite the committed figure silently

`plot_si7_plan_quality.py:182-188`: `save_all` calls `save_figure(...)` and discards the
returned check list. `save_figure`'s `halt_on_fail` (helper `figure_helpers.py:838-843`) raises
only for `severity == "fail"`. Any warn-level regression — a new overlapping label, a lost axis
label, a font drift — overwrites the committed PDF/PNG/SVG and exits 0.

### D7 — panel b is rasterised

`plot_si7_plan_quality.py:367` draws the per-target grid with `imshow`. Verified: the committed
`figS7_plan_quality.pdf` contains exactly **1** `/Subtype /Image` object. The deliverable is for
Illustrator editing, so the grid must be vector.

---

## 4. Fix to the scorer

Minimal and semantics-preserving. `score_plans.py`:

1. Add a **`behavior_score`** column carrying the behavioural verdict, computed by exactly the
   logic that previously wrote into `oracle_score` — value-for-value identical, so the change is
   a pure relabelling and the diff is auditable.
2. Set **`oracle_score = "n/a"`** for any target whose gold sets `expected.behavior`. The oracle
   choice genuinely was not scored for them.
3. Add **`behavior_expected`** so a consumer can see *which* behaviour was demanded without
   re-reading the YAML. (One column beyond the brief; needed to render §6 panel c from the CSV
   alone rather than hardcoding gold text in the plot script.)
4. `behavior_score = "n/a"` on the standard path; both new columns present on the error path.
5. An `expected.behavior` value matching no branch now **raises** instead of silently yielding
   `"n/a"`, matching the existing fail-loud treatment of unmapped oracles at `score_plans.py:313`.
6. `main()`'s summary loop gains `behavior_score`.

**Deliberately NOT fixed: the D3 detector.** Repairing it would change `flagged_issue` and
re-score targets 12/14/15, which is a re-authoring of results, not a column fix — and the brief
requires every other column's semantics to stay identical. The defect is instead *documented* in
the scorer docstring, surfaced in the figure, and recorded here. `behavior_score` is emitted with
an explicit warning that it is **not a trustworthy measurement on this run**.

### Expected diff

| column | before | after |
|---|---|---|
| `oracle_score` | correct 9, wrong 6, n/a 0 | correct 9, wrong **1**, n/a **5** |
| `objective_score` | correct 10, n/a 5 | unchanged |
| `seed_strategy_score` | correct 10, n/a 5 | unchanged |
| `behavior_score` | — | correct 0, wrong 5, n/a 10 (new) |
| `behavior_expected` | — | 5 values, 10 empty (new) |
| all others | | byte-identical |

Only targets 10, 11, 12, 14, 15 change, only in `oracle_score`, only `wrong` → `n/a`.
Easy oracle stays 3/3; medium stays 5/6 (target 09 is the genuine miss); hard-scoreable is 1/1.

### On target 09, the one real miss

Target 09 declares `oracle: coda` while its own rationale says "use gReLU mpra-gosai (CODA
successor as of 2026-04)". Scored `wrong`, and it stays `wrong` — the declared field is what the
gold grades and it is genuinely wrong. Worth a reviewer's attention, though: the prompt's enum
offers only `<decima | coda>`, so `grelu` was never a listed option, and targets 07/08 had to go
off-template to score correct. The single medium-tier failure is partly a prompt defect too.
Not changed here: the golds are settled and this is the scorer's correct behaviour.

---

## 5. Options considered for the figure

| # | Option | Verdict |
|---|---|---|
| A | Keep the layout, just repoint the hard bar at `behavior_score` | **Rejected.** Still renders 5 invalid tests as 5 agent failures. Fixes the label, not the lie. |
| B | Drop objective/seed, show oracle only | **Rejected.** Honest but hides D2 — a reader cannot tell those axes were tried and found vacuous. Silently dropping a null result is how the defect got in. |
| C | Report oracle accuracy pooled (9/10 = 90%) as the headline | **Rejected.** A single 90% over n=10 with no tier structure implies more precision than 10 targets support, and buries the fact that 4 of 5 axes measure nothing. |
| D | Recompute the behavioural verdicts by hand and publish corrected scores | **Rejected.** Requires re-authoring settled golds (out of scope) and substitutes my adjudication for a gold standard. The defensible claim is "not a valid test", not "actually 5/5". |
| E | **Re-frame as a benchmark-capability audit**: one panel for the single real measurement, one for the epistemic status of every cell, one making the behavioural contradiction explicit | **Chosen.** |

Option E is the only one that cannot imply a measurement the data does not support, because
non-measurement is the figure's subject rather than its omission.

---

## 6. Chosen layout

7.2 in (Nature Methods double column) × 4.9 in, three panels.

```
+-----------------------------+-----------+
| a  oracle selection         |  b        |
|    k/n + 95% Wilson CI      |  per-     |
|    per tier, n = 10         |  target   |
+-----------------------------+  x axis   |
| c  why the behaviour axis   |  grid     |
|    is not a valid test      |  (vector) |
+-----------------------------+-----------+
```

**Panel a — the one real measurement.** Oracle selection on the 10 scoreable targets, as
`k/n` with a 95% Wilson score interval per tier plus an "all" row. Counts are printed; **no
percentage is printed for any tier**, which removes the "100% (1/1)" of the old panel. The
intervals are the point: easy `[0.44, 1.00]`, medium `[0.44, 0.97]`, hard `[0.21, 1.00]`,
all `[0.60, 0.98]` — they overlap almost completely, so the tier structure is unresolvable at
this n. The panel shows the measurement *and* its precision in the same mark.

**Panel b — epistemic status of every cell.** 15 targets × 5 axes, drawn with `pcolormesh`
(vector, D7). Colour encodes *information content*, not pass/fail:

| category | cells | colour | meaning |
|---|---|---|---|
| correct | 9 | Wong blue, full chroma | scored against a gold that could have failed |
| wrong | 1 | Wong orange | scored, and failed |
| constant by construction | 20 | pale tint of the same blue | nominally correct, zero discriminating power (D2) |
| not scoreable | 40 | neutral grey | gold sets no expectation for this cell |
| invalid test | 5 | hatched grey | gold contradicts the prompt, or the detector misfired (D1, D3) |

Saturation therefore reads as "how much this cell tells you". The thesis is visible at a glance:
of five columns, only `oracle` contains a fully-saturated cell, and the `tool graph` column is
uniformly unscoreable (D4).

**Panel c — the contradiction, made explicit.** One row per behavioural target: expected
behaviour, defect class, and the one-line reason, with the two defect classes colour-keyed to
panel b's hatch. This is what the brief means by "visible rather than buried" — a reader sees
`10 ask_clarifying_questions — prompt states "Do NOT ask clarifying questions"` in the figure,
not in a caption.

Objective and seed are **kept and shown as constant-by-construction** rather than dropped
(rejecting option B): a reader must be able to see that those axes were measured and found
vacuous.

---

## 7. What the figure can and cannot claim

**Can claim:**
- On 10 targets where oracle choice was genuinely gradeable, the agent chose correctly on 9.
- The single miss (target 09) declared a deprecated oracle while naming the correct one in its
  own rationale.
- 4 of the 5 recorded axes carry no valid measurement on this run, for four distinct and
  individually documented reasons.
- Difficulty tiers are not resolvable at n = 3/6/6 — the CIs overlap.

**Cannot claim:**
- Any accuracy for the hard tier as a whole. There is exactly **one** gradeable hard target.
- That the agent fails at clarification, issue-flagging, or task decomposition. The evidence
  points the other way on 12/14/15, and 10/11 were never testable.
- That objective or seed selection is a capability. Gold and response are both constant.
- Any tool-selection or tool-sequencing ability. Zero tool calls were permitted.
- Anything about harness *value*. Per `hard-benchmark-design-2026-05-28.md` §Part 2, these
  targets are solvable by defaulting, so they cannot separate the harness from a vanilla LLM.

---

## 8. Honest assessment: the new figure is weaker

The replaced figure showed a clean difficulty gradient — 100% → 83.3% → 16.7% — that reads as a
benchmark with real dynamic range and an agent with a characterisable failure mode. That story
was an artefact of a mislabelled column.

What replaces it is one binomial proportion (9/10) with a confidence interval spanning 0.60 to
0.98, plus an audit showing most of the instrument is inoperative. It supports a much smaller
claim, and it makes the eval look thin — because it is thin.

That is the correct outcome and it was already the project's own position: the strategy doc
concluded on 2026-05-28 that this eval "saturated" and proves only that the harness fires. The
old figure's apparent hard-tier signal was the last thing keeping that conclusion out of view.
A reviewer who sees the new SI-7 will ask for the harder benchmark. They should.

**Recommendation beyond this change**: SI-7 should be presented as a benchmark-validity
appendix, not as the agent-performance figure. The agent-performance claim needs the
retrieval-mandatory v2 benchmark (`hard-benchmark-design-2026-05-28.md` §Part 3) with the
3-condition vanilla-LLM comparison, which does not exist yet.

---

## 9. Side fixes

- **D5** — `plot_eval_results.py` reads with `keep_default_na=False, dtype={"target_id": str}`,
  and gains a loud `DEPRECATED` banner naming `plot_si7_plan_quality.py` as the publication
  renderer. Fixed rather than deleted because the SI plan of record designates its command;
  fixing makes the two scripts agree instead of leaving a contradictory second renderer.
- **D6** — `save_all` now captures `save_figure`'s return value and raises on any non-passing
  check, with a single explicitly-named allowlisted WARN (the 8 pt bold panel letters, which are
  correct publication practice and deviate from the 6 pt body rule by design).
- **D7** — panel b drawn with `pcolormesh` + an inverted y-axis and equal aspect; asserted at
  save time that the PDF contains **zero** `/Subtype /Image` objects.

## 10. Ground truth asserted in the plot script

Rendering aborts unless all of: 15 rows; the literal string `"n/a"` present (the
`keep_default_na` canary); exact per-column category counts including the new `behavior_score`;
tiers 3/6/6; oracle 9 correct / 1 wrong / 5 n/a with per-tier 3/3, 5/6, 1/1; `objective_detected`
constant `log_gap` and `seed_detected` constant `random` across all 15 (the D2 claim);
`node_f1` uniformly 0.0 and `tools_used` uniformly `[]` (the D4 claim); all 5 behavioural targets
scored `wrong`; and the Wilson bounds matching the values quoted in §6.
