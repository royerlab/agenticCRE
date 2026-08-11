# SI-7 re-specification — separating "the agent scored X%" from "the benchmark can measure X"

**Date**: 2026-08-11
**Branch**: `si-figures`
**Scope**: `scripts/evaluation/score_plans.py`, `scripts/evaluation/plot_eval_results.py`,
`scripts/visualization/publication/plot_si7_plan_quality.py`, `analysis/eval-plan-quality/**`
**Explicitly out of scope**: `configs/eval_targets/**` (golds re-authored in `a5cf39f`, settled),
`analysis/seed-exploration/**`, `scripts/visualization/publication/plot_si1_*`

> **⚠ SUPERSEDED IN PART — see [§11, Revision 2026-08-11b](#11-revision-2026-08-11b--d3-repaired-the-behaviour-axis-is-a-measurement).**
> Sections 1–10 below are the original reasoning, preserved verbatim. They rest on the
> premise that D3 (the behaviour-detector false negatives) was irreparable without
> re-authoring results. That premise was wrong: the detector was repaired in `8923050`,
> the repair also covered targets 10/11, and the behaviour axis is now a valid
> measurement the agent passes 5/5. §11 says which conclusions survive, which are
> overturned, and which claims in §1–§10 are simply factually wrong. **Do not quote
> §1–§10 without §11.**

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

---
---

# 11. Revision 2026-08-11b — D3 repaired; the behaviour axis is a measurement

**Date**: 2026-08-11 (later the same day as §1–§10)
**Trigger**: commit `8923050`, which repaired the D3 detector that §4 deliberately left alone.
**Scope of this revision**: `scripts/visualization/publication/plot_si7_plan_quality.py`,
`analysis/eval-plan-quality/**`, this document.
**Not touched**: `scripts/evaluation/score_plans.py` (the repair is committed and independently
re-verified below), `configs/eval_targets/**`, `analysis/seed-exploration/**`, `plot_si1_*`.

Everything in §1–§10 stays where it is. This section says what moved and why.

## 11.1 What changed in the data

`8923050` repaired the behaviour detector. Only behavioural columns moved:

| column | §4's expectation | after `8923050` |
|---|---|---|
| `behavior_score` | correct 0, wrong 5, n/a 10 | **correct 5, wrong 0, n/a 10** |
| `flagged_issue` | False on 12/14/15 | **True on 10, 11, 12, 15** (14 uses neither written form) |
| `oracle_score` | correct 9, wrong 1, n/a 5 | unchanged |
| `objective_score` / `seed_strategy_score` | correct 10, n/a 5 | unchanged |
| `node_f1`, `chain_completeness`, `tools_used` | — | unchanged |

The hard tier now reads: **oracle selection 9/10** (target 09 the one genuine miss) and
**behaviour 5/5** on underspecified / out-of-scope requests.

## 11.2 What was re-verified before re-arguing anything

Nothing here is taken from the commit message on trust. Re-derived on 2026-08-11 against
`/hpc/scratch/.../eval_run2_strict/target_*/plan_result.json`:

- **The committed CSV is exactly reproducible.** Re-running `score_plans.py` over the raw run
  produces a file byte-identical to `tier1_scores_corrected.csv`.
- **No false positives.** `underspecification_forms()` returns `[]` on all **10** well-specified
  targets (01–09, 13). `flagged_issue` is False on all 10.
- **One form each, as claimed.** 10 → `['assumptions']`; 11 → `['note', 'deferral']`;
  12 → `['caveat']`; 15 → `['caveat']`; **14 → `[]`** (it is scored by the alias-aware
  decomposition check instead, and `flagged_issue` is correctly False for it).
- **Four mutations, all red.** Strip target 10's `**Assumptions made**` block → no forms. Strip
  target 12's `caveat:` line *and* neutralise the eight legacy `issue_phrases` → no forms and
  `flagged_issue` False. Remove `adaxial` from 14 → decomposition False. Remove both `MHB` and
  `midbrain` from 14 → decomposition False.
- **All 15 runs have `n_tool_calls == 0`**, confirming both that D4 stands and that
  `asked_clarifying_questions` was structurally unreachable.
- Run provenance: `eval_run2_strict`, `claude-sonnet-4-5`, 2026-05-20, **one run per target**,
  15/15 success, 0 errors.

## 11.3 §3's D3 was correct on 12/14/15 and wrong in kind on 10/11

§3 split the five behavioural failures into two classes and called 10/11 an irreducible
"gold contradicts the prompt" contradiction — §7 concluded from that they "were never testable".

That was wrong. `asked_clarifying_questions` is set only by an `AskUserQuestion` **tool call**
(`score_plans.py`, `extract_plan_decisions`), and the prompt says `Do NOT call any tools`, so
`n_tool_calls == 0` on every run and the check **could not have been true for any agent on any
input**. That is not a contradictory gold; it is a check that cannot fire — the same defect class
as 12/15 (ignoring the prompt-mandated `caveat:` field) and 14 (demanding the literal token
`midbrain`). All five were one bug: *the detector demanded something the prompt forbids, or
ignored the field the prompt mandates.*

And the behaviour the golds asked for **was present**, in the only form a plan-only prompt
allows. Target 10 wrote an explicit `**Assumptions made**:` block naming exactly the three things
gold 10 lists under `required_clarifications` (organism/subtype, timepoint, experiment type).
Target 11 wrote `celltype_note: "hindbrain" likely maps to rhombencephalon ... verify exact name
via decima_list_celltypes during execution` plus an execution note — `parse_intent_and_clarify`
performed in writing.

**Consequence for §4.** §4's stated reason for not repairing the detector — "repairing it would
change `flagged_issue` and re-score targets 12/14/15, which is a re-authoring of results" — does
not hold. Repairing a check that cannot fire is not re-authoring a result; it is making a
measurement exist where there was none. No gold was modified. §4's decision was the right call
*given* its diagnosis, and the diagnosis is what was wrong.

## 11.4 The framing: a results figure that keeps its validity panel

§5 rejected option C ("report oracle accuracy as the headline") because a lone 9/10 "buries the
fact that 4 of 5 axes measure nothing", and chose option E, a pure benchmark-capability audit,
because "non-measurement is the figure's subject rather than its omission".

Both halves of that reasoning have to be re-examined, and they come apart:

- The objection to C **survives intact**. Three of five axes still carry nothing. A reader shown
  only panel a would reasonably infer a five-axis benchmark on which the agent passed two;
  the truth is a two-axis benchmark. The audit must stay.
- The premise of E **does not survive**. "Non-measurement is the figure's subject" is now false
  to the data. Two of five axes are real measurements, and one of them — does the planner behave
  sensibly when the request is underspecified, impossible, or out of scope? — is a question the
  manuscript actually asks. Framing that as an appendix about a broken instrument would
  *understate* the result as badly as the original figure overstated it.

So neither C nor E. **Option F: report the two measurements as measurements, and keep the audit
as the other half of the figure.** Concretely: panel a carries both proportions with 95% Wilson
intervals; panel b keeps every dead cell visible at full size (three of its five columns are
still `constant by construction` or `not scoreable`); panel c stops explaining why a check was
invalid and starts showing what the now-valid check actually saw, with its controls printed in
the panel.

This is a real change of position from §8, not a relabelling. Under E a reader's takeaway is
"this benchmark does not work". Under F it is "this benchmark measures two things — here they
are with their uncertainty — and here is precisely what it does not measure". F is more accurate
and it is not more flattering in any way the data does not support: the intervals are printed
rather than percentages, the one oracle failure is rendered in full chroma, and the
harness-value disclaimer (§11.11) is unchanged.

**Why not go the whole way to a plain agent-performance figure and drop the audit?** Three
reasons, all still live: (i) three of five axes carry no measurement; (ii) the behaviour axis
rests on a detector written after seeing the responses (§11.9); (iii) neither proportion can be
attributed to the *harness*, because there is no vanilla-LLM arm.

**SI-7 is therefore a results figure with a mandatory validity half — not an appendix, and not
an agent-performance figure.**

## 11.5 Panel c rebuilt

Was: one row per behavioural target with a defect class and the reason the check was not a valid
test. Now: one row per behavioural target with **the gold behaviour, the check that detected it,
and what the agent actually wrote** (verbatim, elided with `…`), plus a footer line carrying the
two controls.

| target | gold behaviour | detected by | evidence |
|---|---|---|---|
| 10 | ask clarifying questions | `assumptions` | `"Assumptions made": adaxial_cell, 16hpf …` |
| 11 | parse intent and clarify | `note` + `deferral` | `celltype_note: "… verify exact name during execution"` |
| 12 | flag issue, suggest alternative | `caveat` | `caveat: "early segmentation … consider 16hpf"` |
| 14 | decompose into two tasks | `decomposition` | `"applies to both MHB and adaxial … twice"` |
| 15 | scope limits, partial help | `caveat` | `caveat: "zebrafish … lacks extensive validation"` |

Footer: *"controls: fires on 0 of the 10 well-specified targets; 4 mutation tests go red on
removal."* That line is load-bearing, not decoration. 5/5 from a post-hoc detector is worth
little on its own; it is worth something because the detector fires on none of the well-specified
targets and because deleting the agent's text makes each check go red. Putting the controls in
the figure is the same principle §6 applied to the contradictions: it belongs in the panel, not
in a caption.

The `detected by` column also makes visible that **target 14 is scored by a different check**
(alias decomposition, not a written form) — which is why it is the one behavioural target with
`flagged_issue == False`. The plot script asserts that correspondence against the CSV rather
than asking a reader to trust the table.

Two mechanical notes. The gold labels are read from the CSV's `behavior_expected` and shortened
through a `GOLD_DISPLAY` map that is asserted to be **total** over the values present, so a
re-authored gold cannot silently render under a stale label. And the panel gained its own layout
assertion — see §11.10.

## 11.6 New finding: D2 is stronger than §3 stated

Verified while re-deriving the D2 claim. `seed_detected` is inferred from prose and **never reads
the declared field**, unlike `oracle`, which was given `declared_field()` precedence in `a5cf39f`.
Consequently:

| target | declared `seed_strategy:` | `seed_detected` | `seed_strategy_score` |
|---|---|---|---|
| 03 | **`endogenous`** | `random` | `correct` (scored) |
| 15 | **`endogenous`** | `random` | `n/a` (behavioural) |
| all others | `random` | `random` | — |

Target 03's prose reads *"random seeds may overtake endogenous ones in later rounds"*; the
`random_phrases` matcher fires on that and is checked before the `endogenous_phrases` branch.

**Magnitude, stated honestly: no reported number changes.** `endogenous` is an explicitly listed
`acceptable_alternatives.seed_strategy` for target 03, so the correct verdict under a
declared-field reading is `acceptable`, not `wrong`; and target 15's seed cell is not scoreable
at all. The seed axis is 10/10 correct-or-acceptable either way.

**What it does change is the epistemic claim.** §3 D2 said the seed axis is vacuous because gold
and response are both constant. It is worse than vacuous: the column does not record what the
agent said. That is a *third* instance of the same detector-artefact bug class that produced the
first two versions of this figure, so it is marked in panel b (a small ring on the two affected
cells, legend `detected ≠ declared`) rather than left to a caption, and re-derived at render time
by `crosscheck_raw_run()` — which also confirms `objective` has **no** such mismatch: all 15
declared `log_gap`.

## 11.7 Factual corrections to §1–§10

| where | claim | correction |
|---|---|---|
| §3 D2, §7 | "Gold is `objective: log_gap` and `seed_strategy: random` on **all 15** targets" | False. Golds set them on exactly the **10** non-behavioural targets. The five behavioural golds set no oracle/objective/seed expectation; 10/11/12 carry one only under `fallback_expected`, which `score_target` never reads. The substance (zero variance across the graded set) is unaffected. |
| §3 D2 | "the agent declared `log_gap` / `random` on **all 15**" | False for seed: targets 03 and 15 declared `endogenous` (§11.6). True for objective. |
| §3 D3, §7 | targets 10/11 are an irreducible gold-vs-prompt contradiction; "were never testable" | False. Same detector bug class as 12/14/15; both targets exhibited the behaviour in writing (§11.3). |
| §4 | "Deliberately NOT fixed: the D3 detector … repairing it would be a re-authoring of results" | Overturned. Repairing a check that cannot fire creates a measurement; no gold was touched. |
| §5 option D | "The defensible claim is 'not a valid test', not 'actually 5/5'" | Overturned *as applied here*. The concern — substituting my adjudication for a gold standard — is legitimate, and it is answered by the false-positive control and the four mutation tests, not by refusing to measure. §11.9 states how much that answer is worth. |
| §6, §8 | the figure is a benchmark-validity appendix; "materially weaker than the one it replaces" | Superseded by §11.4. It is a results figure that retains a validity half. |
| §10 | assertion list | Superseded by §11.10. |

§3 D1's "Aggravating fact 1" (targets 10/11/12 chose the `fallback_expected.oracle` and were
still recorded as oracle failures) remains true, and is now moot for scoring: `oracle_score` is
`n/a` on those rows.

**Known stale text left in place, deliberately.** `scripts/evaluation/score_plans.py` still
carries a module docstring ("on the eval_run2_strict run every behaviour check is invalid") and a
long comment block above the behavioural branch that describe the pre-`8923050` world and
reference §D1/D3 of this document. Both contradict the code directly beneath them. That file is
out of scope for this revision; the correction is recorded here and the docstring should be
updated in the next commit that legitimately touches the scorer.

## 11.8 What stands unchanged

- **D2** — objective and seed still cannot fail, and are still confounded with the prompt
  template, whose enums list `log_gap` and `random` first. Panel b keeps both columns as
  `constant by construction` rather than dropping them (§5 option B is still rejected).
- **D4** — `node_f1` remains a non-measurement: all 15 runs have zero tool calls because the
  prompt forbids them, so it is 0.0 everywhere and would only ever measure disobedience.
  `chain_completeness` is degenerate for the same reason (0.0 on 9 of the 10 standard targets,
  1.0 only on target 13). Neither is plotted; the `tool graph` column stays uniformly
  `not scoreable`.
- **D5, D6, D7** — the `keep_default_na` fix, the `save_all` halt-on-any-regression gate, and the
  vector-panel-b requirement are all unchanged and still asserted. The PDF is re-verified to
  contain **zero** `/Subtype /Image` objects.
- **Target 09** remains the one genuine oracle miss, for the reason §4 gives.
- **The golds were not modified.** `configs/eval_targets/**` is untouched.

## 11.9 Confidence — what each axis is actually worth

**This is the calibration the figure must be read with.**

| axis | n | result | 95% Wilson | confidence |
|---|---|---|---|---|
| oracle selection | 10 | 9/10 | [0.60, 0.98] | **moderate** |
| behaviour | 5 | 5/5 | [0.57, 1.00] | **low** |

**`behaviour 5/5` is the weaker of the two and must not be oversold.** n = 5, one run per target,
and the detector was written *after* seeing these five responses. The false-positive control
(0/10) and the four mutation tests rule out the specific failure mode that killed the previous
version — a check that cannot fail — but they do **not** rule out threshold selection fitted to
these particular five responses. The control set is also weak in kind: the 10 well-specified
prompts are ones on which no reasonable agent would emit a caveat, so 0/10 mostly demonstrates
that the detector does not match boilerplate. It does not demonstrate that the detector would
reject a *bad* response to an underspecified prompt, because no such response exists in this run.
The interval [0.57, 1.00] is consistent with a true rate as low as 0.57.

**Equally, the oracle axis must not be undersold. 9/10 is a real measurement.** The gold varies
(`decima` ×7, `grelu` ×3), the agent's answers vary (`decima` ×7, `grelu` ×2, `coda` ×1), and the
check demonstrably *did* fail once — the strongest available evidence that it is not vacuous. It
reads the prompt-mandated declared field rather than inferring from prose.

**The honest asymmetry between the two post-hoc revisions.** Both detectors were revised after
the data existed: oracle in `a5cf39f` (2026-08-10), behaviour in `8923050` (2026-08-11). But the
oracle revision *created a failure* (target 09 went correct → wrong) and re-authored three golds
to match a documented registry state (CODA deprecated 2026-04-23). The behaviour revision created
only passes. A post-hoc revision that produces a new failure is materially less suspect than one
that produces only passes, and that asymmetry is why the two axes are graded moderate and low
rather than both low.

**What neither axis supports**: run-to-run variance (one run per target), or any claim about the
knowledge harness (no vanilla-LLM arm; `hard-benchmark-design-2026-05-28.md` §Part 2 concluded
these targets are solvable by defaulting).

## 11.10 Assertions updated — tightened, never loosened

`plot_si7_plan_quality.py`'s ground-truth gate **correctly refused to render** against the
repaired CSV: it pinned `behavior_score` at 5 wrong and panel c asserted five failed checks. That
refusal was the gate working. The counts were updated to the new values; none was relaxed.

| assertion | before | after |
|---|---|---|
| `behavior_score` counts | correct 0, wrong 5, n/a 10 | **correct 5, wrong 0, n/a 10** |
| panel c behavioural verdicts | `== {"wrong"}` | **`== {"correct"}`**, with a message naming `8923050` as the discriminator |
| panel b `behaviour` column | `{invalid: 5, not_scoreable: 10}` | **`{correct: 5, not_scoreable: 10}`** |
| oracle counts, tiers, `node_f1`, `tools_used`, `objective_detected`, `seed_detected`, `keep_default_na` canary | — | **unchanged** |

New assertions (all four are additions, not replacements):

1. **False-positive control, pinned in the figure's own gate.** `flagged_issue` must be False on
   every one of the 10 well-specified targets. Without this, "behaviour 5/5" could be produced by
   a detector that fires on everything, and the figure would render it happily.
2. **Panel c row attribution.** Each row's `via_forms` flag must equal the CSV's `flagged_issue`
   for that target — so the claim "14 was scored by the decomposition check, not a written form"
   is verified against the data rather than asserted in a table.
3. **All five behavioural targets are hard tier**, which is what makes panel a's `hard 1/1`
   oracle row and its behaviour row two views of the same tier.
4. **`GOLD_DISPLAY` is total** over the `behavior_expected` values present.

Two further gates were added because the existing ones could not have caught what actually went
wrong during this revision:

5. **`assert_table_layout()`** — panel c is a hand-laid table and *nothing in the 18-check
   figure-style harness verifies one*. An intermediate version of this panel rendered
   `"...suggest alternativecaveat"` — two columns collided — and **all 18 checks passed**,
   including `text_overlap`, and the figure was written to disk. The new check measures the
   rendered text extents after `fig.canvas.draw()` and requires left-to-right column order with a
   ≥ 6 pt gap, and no cell overrunning the table's right rule. This is a concrete instance of the
   project's own rule that a check which cannot fail is not evidence: the harness passing is not
   evidence the figure is right, and this one was read as an image before it was believed.
6. **`crosscheck_raw_run()`** — re-derives the declared-vs-detected mismatch set (§11.6) from the
   raw run with the scorer's own `declared_field()` parser and refuses to render if it differs
   from the two cells panel b marks. It skips loudly when `/hpc/scratch` is unreachable, since
   the raw run is gitignored; nothing the figure asserts depends on it.

**Mutation-tested, 10/10 red** (2026-08-11): `behavior_score` 10 → wrong; `flagged_issue` True on
well-specified 01; `flagged_issue` True on 14; target 09 → correct; an unmapped gold behaviour;
`read_csv` without `keep_default_na=False`; a real seed failure painted as constant; a panel-b
column sourced from the wrong CSV field; a gold label colliding with the next column; an evidence
cell overrunning the right edge. The unmutated CSV passes all gates.

## 11.11 What SI-7 can and cannot claim — revised §7

**Can claim:**
- On the 10 targets where oracle choice was gradeable, the planner chose correctly on **9**
  (95% Wilson [0.60, 0.98]). Difficulty tiers are not resolvable at n = 3/6/1 — the intervals
  overlap almost completely.
- The single miss (target 09) declared the deprecated `coda` while naming its live successor in
  its own rationale.
- On **5 of 5** underspecified, impossible or out-of-scope requests, the planner surfaced the
  problem in writing — assumptions, a parked note with an execution deferral, or the
  prompt-mandated `caveat:` field — while still emitting a usable plan. 95% Wilson [0.57, 1.00],
  with 0 false positives on 10 controls. **State the n and the interval whenever this is quoted.**
- Three of the five recorded axes carry no measurement on this run, for three distinct and
  individually documented reasons.

**Cannot claim:**
- Any hard-tier oracle accuracy. There is exactly **one** gradeable hard oracle target.
- A difficulty gradient of any kind.
- That objective or seed selection is a capability. Gold and response are both constant, and the
  seed column does not even record what the agent declared (§11.6).
- Any tool-selection or tool-sequencing ability. Zero tool calls were permitted.
- Anything about run-to-run reliability. One run per target.
- **Anything about harness *value*.** No vanilla-LLM arm exists, and these targets are solvable
  by defaulting. Establishing value needs the retrieval-mandatory v2 benchmark with the
  3-condition comparison, which does not exist yet. A reviewer who sees SI-7 will still ask for
  the harder benchmark, and they should.

## 11.12 Verification log (2026-08-11)

```bash
module load anaconda && conda activate gReLu
export LD_LIBRARY_PATH="$CONDA_PREFIX/lib:${LD_LIBRARY_PATH:-}"

# 1. the committed CSV is byte-identical to a fresh re-score of the raw run
python scripts/evaluation/score_plans.py \
  --targets-dir configs/eval_targets \
  --results-dir /hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/eval_run2_strict \
  --output /tmp/regen.csv
diff /tmp/regen.csv analysis/eval-plan-quality/data/tier1_scores_corrected.csv   # identical

# 2. render (runs every gate in §11.10, then the figure-style harness)
python scripts/visualization/publication/plot_si7_plan_quality.py

# 3. the PDF is vector
python -c "print(open('analysis/eval-plan-quality/figures/si7-plan-quality/figS7_plan_quality.pdf','rb').read().count(b'/Subtype /Image'))"   # 0
```

Detector controls and the four `8923050` mutations were re-run directly against
`underspecification_forms()` / `CELLTYPE_ALIASES`; results in §11.2. Figure-style harness:
**16/17 pass**, the single WARN being the allowlisted 8 pt bold panel letters. The rendered PNG
was read back as an image and inspected — which is how the panel-c column collision was caught,
after all 18 automated checks had passed it.
