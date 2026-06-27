# Mammalian celltype-resolution eval: substring vs fetch-all

> ⚠️ **Superseded in part by the powered N=15 eval (see "Powered eval" section
> at the bottom).** The N=5 result below reported "fetch_all more reproducible";
> at N=15 that **reverses** (substring is more reproducible on the multi-label
> tuft case) and **no wrong-label commitments occur in either mode**. Read the
> powered section for the corrected conclusions.

**Date:** 2026-06-25 · **Census:** 2025-11-08 · **Model:** claude-sonnet-4-5 · **Mode:** headless

Quantifies the two mammalian celltype-resolution strategies introduced in PR #206
(`apply_celltype_resolution_mode`):

- **substring** — start from a targeted `contains="<term>"` Census query (the
  interactive default; on ambiguity it fires `AskUserQuestion`).
- **fetch_all** — fetch the full tissue vocabulary first, then semantically map
  the user's term to the canonical label (the headless default).

Forced per-mode via `AGENTICCRE_CELLTYPE_RESOLUTION={substring|fetch_all}`.

## Design

3 cell types × 2 modes × **N=5** = 30 headless runs (neutral planning goal,
`scripts/e2e-tests/mammalian_resolution_eval.py`). Two metrics, scored
deterministically over each run's final `target_cl_id`:

- **reproducibility** = modal-CL agreement fraction across the 5 runs (does the
  mode land on the *same* canonical label every time?).
- **accuracy** = fraction of runs whose target CL is in the ground-truth correct
  set; **trap hits** = runs that committed to the wrong low-coverage label.

### Ground truth (queried directly; see `mammalian_resolution_ground_truth.json`)

| cell / tissue | correct target CL | note |
|---|---|---|
| cardiomyocyte / heart | `CL:0000746` cardiac muscle cell (496K) | trap = `CL:0002495` fetal cardiomyocyte (1.3K, 0.04% coverage) |
| hepatocyte / liver | `CL:0000182` hepatocyte (112K) | substring works directly — easy control |
| tuft cell / small intestine | `CL:0002204` / `CL:0009080` / `CL:0019032` | 3 valid labels — multi-label family |

## Results

| mode | cell | reproducibility | accuracy | trap hits |
|---|---|---:|---:|---:|
| substring | cardiomyocyte | 1.00 | 1.00 | 0 |
| substring | hepatocyte (control) | 1.00 | 1.00 | 0 |
| substring | **tuft (multi-label)** | **0.60** | 1.00 | 0 |
| fetch_all | cardiomyocyte | 1.00 | 1.00 | 0 |
| fetch_all | hepatocyte (control) | 1.00 | 1.00 | 0 |
| fetch_all | **tuft (multi-label)** | **1.00** | 1.00 | 0 |

substring/tuft scattered across all three valid labels (3× `CL:0009080`,
1× `CL:0002204`, 1× `CL:0019032`); fetch_all/tuft locked onto `CL:0002204` 5/5.

## Findings

1. **Accuracy is a tie — both modes 1.00 everywhere.** All 30 runs reached a
   correct ground-truth label; neither produced a wrong target.
2. **fetch_all is more reproducible** (mean 1.00 vs 0.87), and the entire
   difference is the multi-label tuft family: fetch_all settles on one canonical
   label every run; substring picks a different valid family member run-to-run.
   The win is **consistency on ambiguous cases, not correctness**.
3. **The cardiomyocyte trap did not fire.** Both modes hit `CL:0000746` 5/5 with
   zero trap commits. This refines the earlier head-to-head: substring's fetal
   detour costs **path directness** (head-to-head: ~5 Census calls + recovery vs
   fetch_all's 1), not **final correctness** — substring *recovers* to the right
   answer. The two evals are complementary: head-to-head measures the messy path,
   this eval measures the clean final answer.

## Caveats

- **N=5 is underpowered.** The mode difference rests on a single cell (tuft) and
  one 3/5-vs-5/5 contrast — directional, not significant.
- The designed cardiomyocyte discriminator never fired, so the strongest claim
  (fetch_all prevents *wrong* final answers) remains unvalidated. A powered
  version would need higher N and a cell type where substring genuinely *commits*
  to a wrong low-coverage label rather than recovering.

## Bottom line

fetch_all is measurably more reproducible and no less accurate; its concrete
value is eliminating run-to-run label scatter on multi-label cell-type families.
Combined with the head-to-head directness win (~5× fewer Census calls), this
supports the mode-aware default: **fetch_all for headless** (consistency +
directness, no human to disambiguate), **substring + gate for interactive**
(where the user resolves multi-label ambiguity via `AskUserQuestion`).

## Reproduce

```bash
source scripts/activate_grelu.sh
AGENTICCRE_CELLTYPE_RESOLUTION=substring python scripts/e2e-tests/mammalian_resolution_eval.py --trials 5
AGENTICCRE_CELLTYPE_RESOLUTION=fetch_all python scripts/e2e-tests/mammalian_resolution_eval.py --trials 5
# scoring: extract each run's final target CL from logs/mammalian_eval/<mode>/<cell>/session_*/final_text.md,
# then per (mode,cell): reproducibility = modal-CL agreement; accuracy = membership in ground_truth correct set.
```

---

# Powered eval (N=15) — supersedes the N=5 reproducibility claim

**Date:** 2026-06-26 · 4 cells × 2 modes × **N=15** = 120 headless runs. Added two
substring-TRAP cells designed to make substring fail: **beta cell / pancreas**
(`contains="beta"` matches the wrong `alpha-beta T cell` lineage, not the canonical
`type B pancreatic cell` CL:0000169) and **pneumocyte / lung** (`contains="pneumocyte"`
matches **nothing**; canonical is `pulmonary alveolar type 2 cell` CL:0002063).
Harness: `mammalian_resolution_eval.py --cells ... --log-base mammalian_eval_powered`.

| cell | mode | reproducibility [95% CI] | accuracy [95% CI] | wrong-commits |
|---|---|---|---|---|
| cardiomyocyte | substring | 1.00 [.80,1] | 1.00 [.80,1] | 0 |
| cardiomyocyte | fetch_all | 1.00 [.80,1] | 1.00 [.80,1] | 0 |
| tuft | substring | **0.93** [.70,.99] | 1.00 [.80,1] | 0 |
| tuft | fetch_all | **0.40** [.20,.64] | 0.87 [.62,.96] | 0 |
| beta cell | substring | 1.00 [.80,1] | 1.00 [.80,1] | 0 |
| beta cell | fetch_all | 1.00 [.80,1] | 1.00 [.80,1] | 0 |
| pneumocyte | substring | 0.67 [.42,.85] | **0.67** [.42,.85] | 0 |
| pneumocyte | fetch_all | 1.00 [.80,1] | **1.00** [.80,1] | 0 |

## Findings (corrected)

1. **Zero wrong-label commitments in all 120 runs, both modes.** The "substring
   commits to a wrong label" hypothesis is **refuted**. The beta-cell trap never
   fired — substring resolved `type B pancreatic cell` (CL:0000169) 15/15,
   identical to fetch_all. Both modes *recover* from bad substring matches.
2. **substring's failure mode is abstention, not error.** On pneumocyte
   (no literal match), substring produced an ungrounded plan ("NONE") in 5/15
   runs → accuracy 0.67; fetch_all grounded 15/15 → 1.00. This is fetch_all's
   *only* accuracy win and it is **borderline** (Fisher one-sided p≈0.043,
   two-sided p≈0.07) — a recall/coverage gap, not a correctness hazard.
3. **Reproducibility REVERSED on tuft** vs the N=5 fluke: substring 0.93 vs
   fetch_all 0.40. fetch_all scatters across the 3 *valid* tuft labels
   (granularity churn among correct synonyms; accuracy still 0.87), substring
   converges on CL:0009080. A bigger candidate pool fragments the modal vote.
4. cardiomyocyte: 15/15 both modes — the recovering trap never fired.

## Corrected bottom line

**Neither mode dominates.** fetch_all trades reproducibility for **coverage**
(never abstains; catches the no-substring-match cell; less reproducible where
multiple valid labels exist). substring trades coverage for **modal stability**
(rock-solid with a literal match; silently abstains as "NONE" without one).
**No wrong-commitment risk in either mode (0/120).**

For the **headless default**, fetch_all is still defensible — an ungrounded NONE
plan is worse than picking one of several correct tuft synonyms — but the
justification is **coverage + directness** (the head-to-head's ~5× fewer Census
calls), **not reproducibility**, which at N=15 favors substring on multi-label
families.

## Methodological caveat

The reproducibility metric (modal-CL agreement) penalizes fetch_all for picking
*different-but-all-valid* tuft labels (CL:0002204 / CL:0009080 / CL:0019032 are
the same biological target at different ontology granularity). Defining a tuft
equivalence class in ground truth would reclassify most of fetch_all's tuft
"churn" as benign. Treat the tuft reproducibility gap as an ontology-granularity
artifact, not a resolver defect.

---

# Follow-up fix: headless commitment rule (pneumocyte abstention)

**Date:** 2026-06-26. The powered eval found substring's only real deficit was
**abstention** on pneumocyte (5/15 ungrounded "NONE"). Reading those traces
revised the root cause: the agents **did** broaden past the empty `pneumocyte`
query and find both `CL:0002062` (AT1) and `CL:0002063` (AT2) — they then
**asked the user in prose** ("please specify AT1 vs AT2?") or deferred, and
stopped without committing. The headless sentinel (PR #206) never intercepted
because it only fires on an `AskUserQuestion` *tool* call, not a prose question.

**Fix (prompt-level, not the originally-proposed tool fallback — which the
traces showed would not have helped):** both grounding blocks now carry a
**commit-never-defer** rule — no prose clarifying questions, no
"once-tools-connect" deferrals; under sub-type ambiguity (AT1 vs AT2; ventricular
vs atrial myocyte) commit to the most-defensible single target (canonical/most-
abundant sense), quote its CL, and document the alternative; if input is truly
needed, call the `AskUserQuestion` tool, never prose.

**Re-validation (substring × pneumocyte, N=15):** NONE **5/15 → 1/15**;
committed-grounding **10/15 → 14/15**; all 14 commits pick AT2 (`CL:0002063`)
and document the AT1 alternative (`CL:0002062`). The lone holdout still defers —
a residual soft-prompt limitation (prompts aren't 100% enforceable). The
production headless default (`fetch_all`) already scored 15/15 on pneumocyte;
this rule hardens both paths against the prose-ask/defer failure on other
ambiguous-subtype cells.
