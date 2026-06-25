# Mammalian celltype-resolution eval: substring vs fetch-all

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
