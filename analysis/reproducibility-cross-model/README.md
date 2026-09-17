# Cross-model plan reproducibility — Sonnet 4.5 vs Opus 4.7

Evidence base for the reproducibility / portability panel. Promoted off scratch so the
numbers are verifiable and script-reproducible from committed data.

Source run: 2026-05-20, `scripts/evaluation/run_reproducibility_eval.py`. The internal
write-up of that run is not part of the public release.

## Scope — read this before captioning any figure

**3 targets, not 15.** The run covers 3 eval targets × 10 repeats × 2 models = 60 runs.
`configs/eval_targets/` defines 15 targets; expanding to all 15 was listed as future work and
never done.

A denominator of 15 in this analysis counts **axis-instances** (3 targets × 5 decision axes),
not targets. A panel captioned "15 targets" would be false. The three targets are:

| id | `target_description`, verbatim |
|---|---|
| 01 | Design an enhancer specific to midbrain-hindbrain boundary at 16hpf |
| 06 | Design an enhancer specific to neurons at 24hpf |
| 10 | Deliberately underspecified muscle enhancer request |

**This measures plan determinism, not pipeline reproducibility.** The eval ran in strict mode,
YAML-only, with no tools: the agent emitted a design plan and nothing was predicted or
optimised. `target_mean` appears in zero files across both sets, which confirms it
independently. Do not present this as evidence that the design pipeline reproduces.

## Numbers

Regenerate with `python derive_reproducibility_table.py`:

```
model                   axes 100% agree  runs fully agree
claude-sonnet-4-5           12 / 15           26 / 30
claude-opus-4-7             15 / 15           30 / 30
```

Two units, and they are easy to confuse:

- **Axes** — 3 targets × 5 axes = 15 axis-instances. An axis counts as perfect when all 10
  repeats chose the modal value. Sonnet 12/15, Opus 15/15.
- **Runs** — 3 targets × 10 repeats = 30. A run counts as agreeing when all five of its axes
  match the modal value for that target. Sonnet 26/30, Opus 30/30.

### The five scored axes, and why the other keys are excluded

**This list is load-bearing. Recomputing without it gives different numbers.**

```
oracle   objective_function   seed_strategy   insertion_site   optimizer
```

Canonical source: `scripts/evaluation/run_reproducibility_eval.py:218-219`. The `axis` column of
the committed CSV contains exactly these five values and nothing else.

Each run's `decisions` dict holds three further keys that are **not** decision axes and must not
be scored: `n_seeds` (a numeric parameter), `rationale` (free text), and `caveat` (free text).
Score all eight and the numbers bear no relation to the published figures:

| | scored axes (correct) | all eight keys (wrong) |
|---|---|---|
| Sonnet | 12 of 15 axis-instances pure, 26/30 runs agree | 14 of 24 pure, only 2/30 runs agree |
| Opus | 15 of 15 pure, 30/30 runs agree | 17 of 24 pure, only 1/30 runs agree |

`rationale` alone differs from its modal value in 27 of 30 runs for both models, which is what
free text does, and it alone destroys the run-level metric. If your recomputation gives a
run-level figure near zero, you included the non-axis keys.

One further convention, which accounts for a real disagreement between two independent
recomputations of the right-hand column. This script holds the denominator fixed at
8 keys × 3 targets = 24 and treats a key absent from all ten runs of a target as one distinct
value, so it counts as pure. Building the key set per target from keys actually present instead
gives 12 of 22 for Sonnet and 16 of 23 for Opus — the same data, shifted by the 2 and 1
all-absent instances (12+2 = 14, 22+2 = 24). A fixed denominator is preferred here because a
total that moves between models would undercut a table whose purpose is to warn. The run-level
figures are identical under both conventions.

### Opus determinism is scoped to the five axes

The archived doc line 59 says "Opus shows zero variance — same answer every time". The first half
is right and the second is an overstatement. On the five scored axes Opus deviates in **0 of 30**
runs. On the full `decisions` record it does not:

- `n_seeds` differs from modal in **5 of 30** runs (chose 8 where the mode is 5).
- `caveat` differs in **9 of 30** runs.

So state it as "zero variance on the five scored decision axes", never as "same answer every
time". Sonnet for comparison: `n_seeds` differs in 8 of 30, `caveat` in 1 of 30.

### Correction: the run-level figure is 26/30, not 27/30

The internal write-up of this run stated 27/30 for Sonnet and described "the 3 variance
points". It is not part of the public release, so the figure it published cannot be reread
here; this correction is the surviving record of it. The script finds **four** deviations in
four distinct runs:

| target | run_idx | axis | chose | modal |
|---|---|---|---|---|
| 01 | 4 | `seed_strategy` | `endogenous` | `random` |
| 01 | 9 | `insertion_site` | `pIGLET14a` | `MHB_default` |
| 06 | 0 | `seed_strategy` | `endogenous` | `random` |
| 06 | 9 | `seed_strategy` | `endogenous` | `random` |

No run deviates on two axes, so four deviations means four deviating runs and 26 agree. The
undercount looks like it came from the doc's own prose, "variance in seed_strategy (1-2/10
endogenous) and insertion_site (1/10 pIGLET14a)" — read as 2 + 1 = 3 rather than
(1 in target 01) + (2 in target 06) + (1 insertion_site) = 4.

The axis-level figures are unaffected: 12/15 and 15/15 both reproduce exactly. **The v1 plan
quotes the axis figures, so no paper-facing number changes.** Only the archived doc's headline
needs the correction.

`compbio-v1` reproduced 26/30 independently and pinned the mechanism: target 06 carries two
deviations on the **same** axis, so four deviating runs collapse to three impure axes. The doc
counted the three impure axes correctly, then subtracted 3 from 30 — mixing the two units inside
one sentence. That is the error the axes-versus-runs distinction exists to prevent.

The archived doc is left as-is. It is a historical record in `docs/archive/`, and a corrected
derivation living beside it is better than a silent edit. **Its lines 10 and 70 report 27/30; the
correct figure is 26/30.**

Sonnet's four deviations all fall inside the gold-standard acceptable alternatives — random vs
endogenous seeds, and `MHB_default` vs `pIGLET14a` — so they are valid alternative choices
rather than wrong ones.

## Files

Committed here:

- `reproducibility_summary.sonnet.json` (42 KB), `reproducibility_summary.opus.json` (42 KB) —
  per-target aggregates plus the full per-run decision records under `all_results[target].runs`.
  These are the complete input; the script needs nothing else.
- `derive_reproducibility_table.py` — reads only the two files above.
- `reproducibility_by_run_axis.csv` — 300 rows, one per model × target × run × axis, with the
  modal value and an `agrees_with_mode` flag.

Deliberately **not** committed — the 60 raw `plan_result.json`, gitignored on scratch:

```
/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/reproducibility_v2      (Sonnet, 30 files, 660 KB)
/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/reproducibility_opus    (Opus,   30 files, 660 KB)
```

Each carries `reasoning_trace` and `tool_calls`, which the public-repo rule excludes by name.
The two summaries already contain every per-run decision the analysis uses, so nothing is lost.

## Reproduce

```bash
cd analysis/reproducibility-cross-model
python derive_reproducibility_table.py      # rewrites the CSV, prints both metrics
```

Regenerating the raw run from scratch needs `scripts/evaluation/run_reproducibility_eval.py`
and API access; it is not required to reproduce anything in this directory.

## Contamination status: clean

The run predates the 2026-07-23 polygraph fail-closed fix (PR #228), so it was checked.
`polygraph` or `naturalness` appears in two Sonnet files and zero Opus files, and both hits are
plan prose — the agent stating it would use the tool. No computed naturalness or OOD value
exists in either set, and no predictions ran at all. These files need no contamination
annotation.
