> **2026-10-25 rebuild.** The figure was rebuilt to the manuscript's one locked style
> (`agenticCRE/analysis/manuscript-figs/harness/agstyle.py`) and now renders to
> `manuscript-agentic-reg-seq-design/figures/SI/SI-07.{png,pdf,svg}`, not into this folder.
> It has four panels, not three. The composition section below describes the September draft
> and is kept as the record of that draft; `caption.md`, `metadata.json` and
> `harness/briefs/si07.txt` describe the current figure.
>
> What changed in substance, not only in style:
>
> 1. The September draft led with "oracle 9/10, behaviour 5/5". The rebuild leads with the
>    fact that **zero tool calls were executed**, so every "detected" value is a string parsed
>    out of plan text. That is now panel a.
> 2. The prompt's own fill-in template is parsed at build time. Its menus begin `decima`,
>    `log_gap`, `random`, `ism`, and the scorer recorded `log_gap` and `random` on 15 of 15.
>    Two of the three graded plan fields are therefore constant as scored, at the menu's first
>    word, and a plan that copied the template scores the same 10/10 twice. That is panel b.
> 3. Panel c now carries an explicit `on menu?` column, so the 9/10 confound is a pattern a
>    reader reads off the page (no, no, yes against correct, correct, wrong) instead of a
>    sentence. 7 of the 10 graded oracle rows are zebrafish plans that returned the menu's
>    first word, so the variance lives in 3 human rows.
> 4. The response paraphrases are gone. Panel d prints the detector signal found in each
>    text, which is re-derived at build time; a paraphrase is editorial.
> 5. Wilson intervals are gone. They described counts, not a population, and the figure now
>    says so by showing the counts.
> 6. The build measures the rendered page: every string at least 6 pt, inside the margins,
>    non-overlapping, settable in the licensed face, and under a 540-word budget.

# SI-07 audit — 2026-09-17

**Status: REAL_DATA. All three draft panels are backed by surviving raw runs. No fake plots needed.**

The Aug 4 SI plan is superseded for this item by the Aug 11 scoring repair and figure re-specification. The corrected result is oracle **9/10**, behavior **5/5**. The earlier proposed 10/15 oracle/plan number pools unlike expectations. The deprecated `plot_eval_results.py` was not used.

## Exact evidence and tracked state

Worktree root (`W`): `<WORKTREES>/agenticCRE/.worktrees/si-brainstorm-2026-09-17`.
Source HEAD: `6ceb266edf707e4be27a51208d9f4f07f1a412be`.

| Material | Original location | State verified now | Frozen here |
|---|---|---|---|
| Corrected 15-row score table | `W/analysis/eval-plan-quality/data/tier1_scores_corrected.csv` | Git tracked | `sources/analysis/eval-plan-quality/data/tier1_scores_corrected.csv` |
| Current figure code | `W/scripts/visualization/publication/plot_si7_plan_quality.py` | Git tracked; requires external figure-style plugin | `sources/scripts/visualization/publication/plot_si7_plan_quality.py` |
| Current figure interpretation | `W/analysis/eval-plan-quality/figures/si7-plan-quality/README.md` | Git tracked | Same relative path under `sources/` |
| Scorer | `W/scripts/evaluation/score_plans.py` | Git tracked; code is repaired, some docstrings remain stale | Same relative path under `sources/` |
| Golds | `W/configs/eval_targets/*.yaml` | All 15 Git tracked | Same relative paths under `sources/` |
| Revision record | `W/docs/superpowers/specs/2026-08-11-si7-respec-design.md` | Git tracked; §11 supersedes parts of §§1–10 | Same relative path under `sources/` |
| Benchmark critique | `W/docs/archive/evaluation/hard-benchmark-design-2026-05-28.md` | Git tracked | Same relative path under `sources/` |
| Raw run + original prompts | `<SCRATCH>/agenticCRE/results/eval_run2_strict/target_01` through `target_15/plan_result.json`, plus `eval_summary.json` | Present, outside Git; previously vulnerable single-copy inputs | All 16 files copied to `sources/raw_run/` |
| Existing Aug 11 figure | `<WORKTREES>/agenticCRE-si-figures/analysis/eval-plan-quality/figures/si7-plan-quality/figS7_plan_quality.{pdf,png,svg}` | All three present; deliberately Git ignored | Not duplicated; current draft independently regenerated |

`sources_manifest.json` records all 37 preserved inputs with exact absolute origin, relative copy path, source tracked state, byte count, and SHA-256. New copies and draft products are uncommitted; no commits were made.

## Composition

- **A — Fractions with Wilson intervals:** oracle per tier and pooled, separately from behavior. Avoids percentages over tiny n and emphasizes the hard oracle tier has only one gradeable observation.
- **B — Target × axis information audit:** real correct/wrong observations, constant gold/default axes, and not-scoreable cells. Preserves two seed declaration/detection discrepancy markers.
- **C — Behavioral evidence:** five response paraphrases with gold expectations and verdicts. Explicit post-hoc-detector caveat and absence of a baseline arm remain visible in the figure.

All measurements, target assignments, prompt restrictions, and two seed mismatches are derived from the frozen corrected table, raw outputs, and scorer. Response descriptions are editorial paraphrases of observed text, not invented outcomes. The paraphrases do not endorse biological claims made in those responses.

## Verification performed

`build.py` verifies SHA-256 for every frozen input, invokes the frozen scorer on all 15 preserved raw runs with the 15 preserved golds, and reproduces the corrected source CSV byte-for-byte. It checks counts, actual zero tool calls, prohibited-tool/no-question prompt text, constant objective declarations, seed mismatches at 03/15, and the original `decima | coda` oracle enum. A response-removal check changes all five behavioral passes to wrong. The underspecification detector fires on 0/10 well-specified controls. Results are written to `verification.json`.

The PNG was visually inspected at readable resolution. PDF/SVG are vector with editable text; the PDF contains zero raster image objects. `build.py` uses standard Matplotlib, NumPy, pandas, and PyYAML and does not depend on `figure_helpers`, an installed skill, scratch paths, or GPU access.

## Remaining scientific limitations and editorial decisions

1. One plan per heterogeneous target; no repeated-run precision or baseline comparison. Wilson intervals describe the target counts and do not establish a population success rate.
2. Corrected golds and detectors are retrospective; behavior detector repair occurred after seeing the five responses. The easy negative controls and response-removal tests do not demonstrate out-of-sample validity.
3. **Prompt/gold context:** the preserved prompt literally offers `oracle: <decima | coda>`, although revised mammalian golds expect gReLU. Target 09's declared field is a mismatch under that gold, but is not clean evidence of spontaneous wrong-oracle selection. This caveat is now visible in the draft and caption.
4. Objective/seed decisions are confounded with constant gold/default prompt exemplars. Seed detection is based on prose rather than declared YAML and misrecords targets 03/15. No reported score changes under a declared-field interpretation.
5. No tools were allowed; this experiment cannot support retrieval, tool choice, execution, or sequence-design claims. No genome or scaffold label applies.
6. Current scorer comments still assert all behavior checks are invalid; that text contradicts the repaired code. The Aug 11 re-specification §11 explicitly documents this stale text. It is preserved faithfully in this package, not treated as the current result.
7. The raw prompt previously lived in a working-tree-only runner change, but each preserved raw `plan_result.json` embeds the exact prompt. The figure is now reproducible without that external runner diff.

To establish harness value requires a new, preregistered comparison with challenging targets and a vanilla-LLM arm. No new model or GPU experiment was run here.

## Regenerate

From this folder: `python build.py`.

Verified environment: `<HOME>/.conda/envs/gReLu/bin/python build.py`.

Outputs: `SI-07.pdf`, `SI-07.png`, `SI-07.svg`, `verification.json`.
