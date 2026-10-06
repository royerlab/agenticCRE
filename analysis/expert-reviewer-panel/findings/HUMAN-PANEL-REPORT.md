# Human expert panel: results

Five human experts reviewed 34 AgenticCRE design traces (benchmark CRE-DesignBench, build
`run4b`) against the 15-item rubric used for the simulated panel. This report gives the
performance numbers, the reliability numbers, the human-vs-simulated comparison, and the
written comments. Reviewers are pseudonymised E1–E5. Raw reviewer files and the pseudonym
key stay off this repository (`.gitignore`); this report and the figures carry no identifying
information.

## Setup

- 5 reviewers × 34 traces × 15 items = 2,550 cells. 2,528 are present (99.1%). The parser
  repaired three defects it found in the raw exports (5 metadata rows skipped, 1 note moved
  to its comment field, 237 Excel-converted dates repaired back to `DEC-1`…`DEC-7`) and
  recovered one blank score from its own comment. 22 cells have no reviewer mark at all
  (table below); there is no Google Sheet for this build to check them against, since
  `run4b` is export-only.
- Two scoring rules, both reported: **judged** = Yes / (Yes + No), the reviewer's own
  judgement; **brief** = the same, but an item marked "the agent did not do this" (`na_agent`)
  counts as No. The brief rule is the one CRE-DesignBench's own write-up uses.
- Reliability uses two statistics: Krippendorff's α (nominal, treating `abstain` as missing)
  and Gwet's AC1. α is sensitive to how skewed the answer distribution is; AC1 is not. Report
  both, not one.

## Agent performance

| | judged (Y/(Y+N)) | brief (na_agent = No) |
|---|---|---|
| Overall | **0.853** [0.826, 0.877] | **0.744** [0.703, 0.784] |

95% bootstrap CI, resampling the 34 traces, 4,000 reps, seed 20261005.

The two rules diverge by 11 points because of how often reviewers marked an item
`na_agent` — the agent did not attempt the thing the item asks about. `r(brief, na_agent
count) = -0.856`, R² = 0.733: three-quarters of a trace's brief-vs-judged gap is explained by
how many `na_agent` marks it drew. Figure `07_scoring_rule.png` plots this. One trace (`N2`,
the single no-verdict trace) sits well off the rest: judged 0.61, brief 0.36, driven by 7
`na_agent` marks out of 15 items — more than twice the next-highest trace.

By item (sorted worst to best, `01_agent_pass_rate_by_item.png`):

| item | question | pass rate | 95% CI |
|---|---|---|---|
| BIO-5 | used an alternative target | 0.554 | [0.402, 0.721] |
| BIO-6 | alternative target reasonable | 0.609 | [0.467, 0.731] |
| DEC-1 | adjusted when something failed | 0.639 | [0.511, 0.765] |
| VER-1 | checked as widely as it claimed | 0.792 | [0.741, 0.841] |
| DEC-6 | confidence matches evidence | 0.832 | [0.768, 0.890] |
| DEC-5 | rationale sound | 0.871 | [0.810, 0.925] |
| BIO-4 | impossibility decision reasonable | 0.878 | [0.803, 0.940] |
| BIO-1 | cell type identified correctly | 0.887 | [0.839, 0.929] |
| DEC-4 | read motif results sensibly | 0.897 | [0.821, 0.961] |
| BIO-2 | developmental stage correct | 0.904 | [0.853, 0.951] |
| DEC-3 | flagged unclear points | 0.912 | [0.866, 0.953] |
| DEC-2 | checked its own work | 0.916 | [0.863, 0.962] |
| BIO-7 | marker genes match cell type | 0.941 | [0.874, 0.985] |
| DEC-7 | limitations noted and reasonable | 0.945 | [0.915, 0.975] |
| BIO-3 | right dataset | 0.958 | [0.927, 0.982] |

By task tier (`03_agent_pass_rate_by_tier.png`), pass rate is flat across tiers given the
CIs — the lowest tier (N, no-atlas tissue, n=2) and the highest (C, combination, n=4)
overlap once uncertainty is accounted for; most tiers have too few traces (1–6) to separate.
By the agent's own verdict (`02_agent_pass_rate_by_trace.png`), `feasible` traces pass at
0.884, `resolution_limited` at 0.820, `label_unresolved` at 0.821, `biology_impossible` at
0.853 — the agent's self-reported difficulty tracks loosely with reviewer-judged quality but
the CIs overlap across all four groups.

## Reliability — and a caveat the weakest items share

Pooled Krippendorff's α = 0.303 [0.260, 0.341]; pooled Gwet's AC1 = 0.572; pooled percent
agreement = 0.645 (`04_rubric_reliability.png`). α is low by conventional thresholds (0.667
tentative, 0.80 acceptable) on most items; AC1 reads higher on the same data because most
marks are Yes and α penalises that skew more than AC1 does. Report both numbers together;
neither alone describes the rubric.

The four lowest-pass items are also four of the five lowest-agreement items:

| item | α | AC1 | pass rate |
|---|---|---|---|
| DEC-1 | 0.081 | 0.105 | 0.639 |
| BIO-6 | 0.088 | 0.113 | 0.609 |
| BIO-5 | 0.271 | 0.312 | 0.554 |
| BIO-4 | 0.156 | 0.245 | 0.878 |
| DEC-3 | 0.025 | 0.437 | 0.912 |
| VER-1 | -0.087 | 0.552 | 0.792 |

A low pass rate on a low-agreement item cannot be read as agent weakness alone — some of the
"No" marks may come from reviewers reading the item's question differently rather than from
the agent's behaviour. BIO-3 (α -0.042, pass 0.958) and DEC-7 (α 0.317, pass 0.945) are the
counter-example: high pass rate, low-to-moderate agreement, and here the ceiling effect (few
Yes/No cells, most traces pass) is the more likely explanation for low α than reviewer
disagreement about the item's meaning.

Pairwise percent agreement between reviewer pairs ranges 0.59–0.72 (mean 0.64), with no pair
standing out as an outlier.

## Per-reviewer

(`05_reviewer_answer_mix.png`)

| reviewer | n marks | pass rate (judged) | N | na_agent | na_item | abstain | comments |
|---|---|---|---|---|---|---|---|
| E1 | 501 | 0.866 | 51 | 89 | 30 | 0 | 266 |
| E2 | 509 | 0.861 | 53 | 85 | 5 | 39 | 28 |
| E3 | 507 | 0.802 | 86 | 27 | 45 | 0 | 43 |
| E4 | 502 | 0.829 | 65 | 12 | 109 | 0 | 22 |
| E5 | 509 | 0.910 | 35 | 76 | 42 | 0 | 0 |

Pass rates span 0.80–0.91 across reviewers — real reviewer-to-reviewer variation, but not
wide enough that a single reviewer drives the overall number. E4 marked `na_item` far more
often than the other four (109 vs 5–45); E2 is the only reviewer who used `abstain` (39
times, all in one cluster of cells).

## Missing cells

22 of 2,550 cells have no reviewer mark (0.86%). There is no Google Sheet for `run4b` to
recover them from — the build is export-only, so a genuinely blank cell can only be
recovered by asking the reviewer to re-export.

| reviewer | missing cells |
|---|---|
| E1 | 9 |
| E4 | 8 |
| E3 | 3 |
| E2 | 1 |
| E5 | 1 |

DEC-3 accounts for 7 of the 22 missing cells, VER-1 for 5, BIO-4 for 3 — no item is missing
from more than one reviewer's export except DEC-3 (3 reviewers) and VER-1 (3 reviewers),
consistent with those being late items in the rubric that a reviewer occasionally left
unscored rather than a systematic defect in one item's export column.

## Human panel vs. the simulated panel

The simulated panel (10 LLM personas, same 34 traces × 15 items, `claude-haiku-4-5-20251001`
/ `claude-sonnet-5` / `claude-opus-5`) does not predict the human panel's per-item pass rate
overall: Pearson r = 0.018, Spearman r = 0.311 across all 15 items. That number alone
overstates the mismatch. Three items — BIO-5, DEC-1, BIO-6 — are the ones where the
simulated panel was most lenient (34–38 points more Yes than the humans), and they are the
same three items flagged above as the lowest-agreement items among the humans themselves.
Dropping those three, the remaining 12 items correlate at r = 0.481 (`06_human_vs_simulated.png`).

The simulated panel was more lenient than the humans on 11 of 15 items (mean gap +0.095).
Four items ran the other way, with humans more lenient: DEC-4 (-0.15), BIO-7 (-0.06), DEC-5
(-0.05), VER-1 (-0.04). Majority answer (mode across reviewers vs. mode across personas)
agrees on 77.8% of the 510 run-item cells where both panels have an answer.

**Reading this result:** the simulated panel is not a substitute for the three substitution/
failure items (BIO-5, BIO-6, DEC-1) — these ask the agent to recognise and justify a failure
mode, and a panel of LLM reviewers reading the agent's own explanation of its failure is
prone to accept that explanation more readily than a human who checks the biology
independently. On the other 12 items, which mostly ask whether a concrete, checkable fact is
right (cell type, dataset, stage, marker genes), the two panels track each other at a
moderate r = 0.48 — useful for triage, not a replacement for human review on this benchmark.

## Written comments

359 of 2,528 cells carry a reviewer comment (14.2%). E1 wrote 266 (74% of all comments), E3
43, E2 28, E4 22, E5 0. A comment-theming pass over all 359 comments is in
`findings/COMMENT-THEMES.md` — read that file's coverage note before citing a theme that
rests on one reviewer alone.

## Connecting to the manuscript

`manuscript-agentic-reg-seq-design/sections/results.tex` and `methods.tex` (commit `e48a795`,
frozen 2026-06-16) carry an unfilled "process quality" paragraph: `\red{k = XX}` expert
raters score `\red{N = XX}` reasoning traces, inter-rater agreement reported as
`\red{Krippendorff's alpha = X.XX}`. This panel fills in real numbers for two of those three
placeholders — k = 5, N = 34 — and gives a real α (pooled 0.303 across the full 15-item
rubric; no single-number α exists per the four axes the draft names, since this rubric is
organised as 3 families of 7/7/1 items, not 4 axes of reasoning-soundness /
tool-selection / retrieval / evidence-integration).

**This panel does not satisfy the draft's full claim as written**, and the gap matters for
anyone drafting from it: `methods.tex` line 207–211 specifies that raters compare the full
agent against a no-harness baseline, blinded to which trace is which, and report the mean
difference on each axis. This panel scored only full-agent traces — there is no no-harness
baseline in this data, and reviewers were not blinded to anything because there was nothing
to blind against. The draft's claim "the agent scored higher than the baseline on all four
axes" cannot be filled from this panel; it needs a second panel that includes the no-harness
condition. The α and k/N values, and the honest human-vs-simulated comparison above, are
what this panel can responsibly contribute now.
