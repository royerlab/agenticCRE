**SI-7. What the plan-only benchmark measured.** Fifteen targets, one run each,
`claude-sonnet-4-5`, run `eval_run2_strict` 2026-05-20, scored with the corrected scorer of
2026-08-11. Every number is re-derived at build time from 37 SHA-256-checked frozen inputs,
and the corrected score table is reproduced byte-for-byte before the figure is drawn. No panel
uses the word "correct": the scorer compared strings, and each column names the comparison it
made. **a**, The prompt prohibited tool calls and clarifying questions and required a fill-in
YAML plan. Its clause reads in full: "Do NOT call any tools (no `decima_predict`, no
`decima_filter_tasks`, no `Task` subagent). Do NOT ask clarifying questions." The figure quotes
it with the parenthetical elided. All 15 runs recorded `n_tool_calls = 0` and an empty tool
list, so no oracle, optimizer or sequence evaluation ran, and every value the score table calls
"detected" is a string parsed out of the plan text. Tool-graph node F1 is 0.00 on all 15
because there was nothing to match, and 1 of the 10 graded plans named any of its gold QC
steps. **b**, One row per field of that YAML template, one dot per target. A filled blue dot
marks a plan that returned the first option on that field's own menu in the prompt, grey
another option the menu listed, an open ring a value the menu never listed. Two denominators
apply and the panel keeps them apart: every field was recorded on all 15 plans, and the scorer
graded these fields on 10 targets only, the ten under the bracket (01–09 and 13); the remaining
five carry a behaviour verdict instead, in **d**. The three graded plan fields are `oracle`,
`objective_function` and `seed_strategy`. The scorer recorded `log_gap` on 15 of 15 and
`random` on 15 of 15 and graded each 10/10, so two of the three are constant as scored and
score full marks without varying; both constants are the first word of their own menu, so a
plan that copied the template would score the same. The panel leads with that reading rather
than closing on it. The third and fourth rows are one field, `seed_strategy`, as declared and
as the scorer recorded it; connectors between them mark targets 03 and 15, where the plan
declared `endogenous` and the scorer recorded `random`, neither of which changes a verdict.
`optimizer` is constant at `ism` too but is not graded, and `insertion_site`, the field with
six distinct values, is not graded either. The oracle row's five declared spellings canonicalise
to three oracles. **c**, Oracle is the only graded field that varied as scored. Seven graded
zebrafish targets all declared `decima`, the menu's first name, 7/7 matching. The three graded
human targets are drawn individually, with the plan's declared oracle name, the canonical name
the scorer reduced it to, an "on menu?" column and a "matches revised gold" column. All three
revised human golds expect gReLU, so the panel states that expectation once instead of printing
it as a third constant column. The last two columns invert: 07 and 08 named gReLU-family models
that appear on no menu the prompt gave and match the revised gold, while 09 named `coda`, the
menu's second name, and does not. The pooled 9/10 is therefore confounded with the gold revision
that replaced CODA with gReLU. **d**, The five behaviour targets, with the signal the detector
found in each response and a "pass depends on a documented repair" column. Three of the five do.
Targets 10 and 11 have golds requiring a clarifying question the same prompt forbids; the
pre-repair scorer required an `AskUserQuestion` tool call and `asked_clarifying` is `False` on
all 15 rows, so both would have scored wrong. Target 14 wrote "MHB" and never "midbrain";
re-scoring it with the cell-type aliases reduced to the gold's literal names flips its verdict
to wrong, so its pass exists only because an alias was added. Targets 12 and 15 score on
`flagged_issue`, which neither documented repair touches; their "no" means "not among the
repairs the scorer records", not "proved independent", because the pre-repair scorer is not
among the frozen inputs. The detector fires on 0 of the 10 well-specified controls, and deleting
the plan text flips all five verdicts to wrong, so the verdicts do depend on what the model
wrote. n = 5, one run per target, no vanilla-LLM arm. No epsilon and no scaffold apply here: no
objective was evaluated and no construct was built, so nothing in this figure is comparable to a
log-gap number or a target activity elsewhere in the SI. The figure supports no claim about
retrieval, tool choice, execution or sequence-design success.
