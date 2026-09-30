# Evidence audit — Figure 2 draft

## What the source contains

The relevant worktree is `agenticCRE-simulated-eval` on `eval/simulated-reviewer-panel`. Its latest committed V2 experiment contains ten simulated reviewer personas applied to 34 run4 traces with a rebuilt 15-item rubric. The older README also discusses V1; V1 numbers and its 14-item rubric were not used in these drafts.

Every initial mark in the committed V2 CSV was reproduced from the individual saved JSON sheets, using the reviewer and run in the filename, as the original builder does. The full reviewer × run × criterion matrix is complete and unique. Mark values, written reasons, scored values, and worked-example flags match the CSV. Thirty-one initial sheets carry the source's `_recovered_from_journal` flag; that provenance is retained. Two repeat sheets also carry that flag.

| Evidence | Verified result | Frozen source / derived output |
|---|---:|---|
| Initial sheets | 340 = 10 × 34 | `data/raw/marks_v2/` |
| Initial marks | 5,100 = 340 × 15 | `derived/marks_verified.csv` |
| Yes / No | 3,567 / 247 | `derived/item_summary.csv` |
| n/a agent / n/a item / abstain | 381 / 678 / 227 | `derived/item_summary.csv` |
| Explicitly flagged example pairs | 12 run–item pairs; 120 marks | `data/worked_example_pairs.json` |
| Pooled nominal α | 0.63520903106427 | `derived/summary.json` |
| Pooled exact pair agreement | 0.8418852147472444 | `derived/summary.json` |
| Repeat sheets | 24 = 3 reviewers × 8 traces | `data/raw/retest_v2/` |
| C3 stage enumeration | 6 distinct stages; 186 of 304 heads | `derived/case_C3_evidence.json` |
| C3 VER-1 ratings | 5 No, 4 Yes, 1 abstain | `derived/case_C3_evidence.json` |
| Frozen input hashes | 422 verified files | `sources_manifest.json` |

All initial-round item distributions, per-item and pooled agreement, and per-run scores reproduce the original committed statistics within numerical tolerance. The independent α implementation uses category multiplicities to calculate nominal coincidences, rather than copying the original enumeration of ordered rating pairs. BIO-1 is returned as undefined because all non-abstaining responses are Yes. Undefined generated JSON values are `null`; source files are preserved byte-for-byte.

## Repeat-reading discrepancy

The saved initial sheets and saved repeat sheets reproduce R6 and R9's committed repeat scores, but not R3's. Following the original rule—exclude a criterion when either reading abstains; calculate the matching fraction for each trace, average within reviewer, then average reviewer means—gives:

| Reviewer / statistic | From frozen sheets | Committed V2 summary |
|---|---:|---:|
| R3 mean | 0.9033882783882784 | 0.9304029304029305 |
| R6 mean | 0.974404761904762 | 0.974404761904762 |
| R9 mean | 0.9333333333333333 | 0.9333333333333333 |
| Mean of reviewer means | 0.9370421245421245 | 0.9460470085470085 |

The pooled count is 318 identical marks out of 339 comparable marks. This is a different weighting convention from the mean of reviewer means and must not be silently substituted. The source of the R3 drift has not been established. No repeat-agreement percentage is displayed in either draft. Per-sheet values are available in `derived/repeat_readings.csv`, and the discrepancy is machine-recorded in `derived/summary.json`.

## Interpretation boundaries

- **Simulation, not human reliability.** All reviewers are agents instructed to enact personas. Their agreement describes the simulated process. A persona-fidelity audit is not evidence of equivalence to a human scientist.
- **No correctness key.** Yes proportions are judgments under the rubric; they are not accuracy, biological success, or validation of designed sequences. The rubric combines identification, behavior, and conditional applicability items.
- **Model/persona confounding.** R1–R2 use Haiku, R3–R6 Sonnet, and R7–R10 Opus, with varying effort and persona seniority. The available configuration uses model aliases rather than pinned model versions. The draft therefore makes no model or seniority comparison claim.
- **Shared grading examples.** The brief and rubric supply worked examples. Panel c omits the 12 explicitly recorded pairs as a sensitivity analysis; this does not create a blinded evaluation. Other shared context, such as the Z2 control described in the brief, still exists.
- **Residual brief item codes.** The five-answer guidance still refers to BIO-3 for an impossibility decision and DEC-3 for recovery after failure, whereas the V2 rubric assigns these questions to BIO-4 and DEC-1. The frozen brief is preserved as presented; the draft follows the actual V2 rubric and makes no claim that these stale references had no effect.
- **Rendered evidence has gaps.** Reviewers saw truncated tool returns. The closing-prose block was not rendered; the brief explicitly tells them not to penalize that missing block. Visible recorded reasons are not private chain of thought or a complete reasoning record.
- **Score-rule sensitivity is descriptive.** The specified rule scores `na_agent` as failure even when a trigger was legitimately absent. The Yes/No-only axis in panel d is an alternative denominator for inspection, not an endorsed accuracy estimator. No independent-binomial intervals are attached to correlated reviewer/item marks.
- **C3 is an evidence-scope example.** Stage counts are extracted from `list_celltypes` / `decima_list_celltypes` calls and the frozen Zebrahub checkpoint vocabulary. They do not claim to measure every possible information source used by the run. The initial trace itself records 6/10 stages and 186/304 heads, while its final conclusion uses “only.” This pair is not one of the 12 explicitly flagged worked examples. We do not adjudicate biological truth from the reviewer vote.

## Files preserved for review

`source_code/` includes the original analysis and workflow, brief, and historical README. `data/feedback/` and `data/audits/` preserve the study's own ambiguity, validity, and persona assessments. `data/raw/panes_v2/` preserves exactly the rendered run packets used for grading. The full run4 export is retained to make the worked example inspectable. `data/source_revisions.json` and the 422-entry manifest anchor the snapshot to its original locations and commits.

The build only writes this draft folder. It does not alter the other Claude session's worktree, rerun agents, modify upstream grading sheets, or commit results.
