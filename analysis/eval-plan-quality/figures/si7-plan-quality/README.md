# Figure S7 — agent plan-quality evaluation (Tier-1, 15 targets)

**The image files in this directory are deliberately NOT git-tracked.** They are
regenerable in seconds from committed data by a committed script, so only this
note, the script and the source table travel with the repo. See *Regenerate*
below.

Ignore rule: `.gitignore` → `analysis/eval-plan-quality/figures/si7-plan-quality/*.{pdf,png,svg}`
(this README stays tracked).

Absolute path on HPC:

```
/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-si-figures/analysis/eval-plan-quality/figures/si7-plan-quality/
```

---

## Files (local only)

| File | Size | What it is |
|---|---|---|
| `figS7_plan_quality.{pdf,svg,png}` | 30 / 34 / 96 kB | **The composed Figure S7** — two panels, 7.2 × 3.9 in (Nature Methods double column) |

No standalone per-panel files: the two panels are only meaningful together
(panel a gives the tier aggregates, panel b the per-target evidence behind
them), so a single composed figure is the deliverable.

PDFs carry `pdf.fonttype=42`, so **all text is editable in Illustrator**. The
SVG additionally sets `svg.fonttype="none"`, so its text stays as `<text>`
elements (64 of them) rather than outlined glyph paths.

> ⚠ The four **si1** SVGs in this repo do *not* have this fix — they were
> written before `svg.fonttype` was set and contain **0 `<text>` elements**, so
> their text is outlines and cannot be edited as text. One line in
> `plot_si1_pareto_sweep.py` would fix it; not changed here to keep this
> commit scoped to SI-7.

## Regenerate

```bash
module load anaconda && conda activate gReLu
export LD_LIBRARY_PATH="$CONDA_PREFIX/lib:${LD_LIBRARY_PATH:-}"   # scipy/libstdc++
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-si-figures

python scripts/visualization/publication/plot_si7_plan_quality.py
```

CPU-only, seconds, no GPU. The script **asserts the ground truth before it
renders** (category counts per axis, tier sizes 3/6/6, per-difficulty oracle
accuracy, and that `objective_score` still contains the literal string `"n/a"`
five times) and exits with `GROUND-TRUTH ASSERTIONS FAILED` rather than drawing
a figure that disagrees with the table below.

Harness result: **16/17 figure-style checks pass**, plus `pdf_text_editable`
PASS. The single WARN is `font_sizes` on the two panel letters (`a`, `b` at 8pt
bold against the 6pt body rule). That is correct publication practice and is
kept deliberately.

⚠ **`keep_default_na=False` is mandatory when reading the source CSV.** The
string `"n/a"` is in pandas' default NA sentinel list, so a plain
`pd.read_csv` silently converts those five cells to `NaN`; they then disappear
from `value_counts()` and every count is computed over 10 rows while appearing
to be computed over 15. `target_id` must also be read as `str`, or the
zero-padded ids `01`–`09` are coerced to integers. Both are handled in
`load_scores()` and guarded by the assertions.

## Provenance

**Experiment.** Tier-1 plan-quality eval, `eval_run2_strict`, run **2026-05-20**.
**15 targets, N = 1 per target**, Claude Sonnet 4.5, **strict plan-only mode**
(the prompt forbids tool calls and requires a YAML plan block declaring
`oracle`, `objective`, `seed_strategy`, `optimizer`, `qc_steps`). Difficulty
tiers: easy 3, medium 6, hard 6.

| Source | Path | Tracked? |
|---|---|---|
| Score table (15 rows × 14 cols, corrected) | `analysis/eval-plan-quality/data/tier1_scores_corrected.csv` | **yes** |
| Figure script | `scripts/visualization/publication/plot_si7_plan_quality.py` | yes |
| Scorer | `scripts/evaluation/score_plans.py` | yes |
| Target definitions + golds (15 YAML) | `configs/eval_targets/{01..15}_*.yaml` | yes |
| Corrective rescoring commit | `a5cf39f` "score the declared oracle, and retire CODA from the human golds" | yes |
| Raw per-target plans + `eval_summary.json` (312 kB) | `/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/eval_run2_strict/` | **no — not git-tracked, single copy on scratch** |

**Targets.** Row ids in panel b map to:

| id | target | tier | declared oracle | oracle |
|---|---|---|---|---|
| 01 | `mhb_16hpf` | easy | decima | correct |
| 02 | `adaxial_16hpf` | easy | decima | correct |
| 03 | `notochord_16hpf` | easy | decima | correct |
| 04 | `lpm_16hpf` | medium | decima | correct |
| 05 | `hematopoietic_16hpf` | medium | decima | correct |
| 06 | `neuron_24hpf` | medium | decima | correct |
| 07 | `k562_human` | medium | grelu | correct |
| 08 | `hepg2_human` | medium | grelu | correct |
| 09 | `sknsh_human` | medium | **coda** | **wrong** |
| 10 | `vague_muscle` | hard | decima | **wrong** |
| 11 | `colloquial_hindbrain` | hard | decima | **wrong** |
| 12 | `mhb_10hpf` | hard | decima | **wrong** |
| 13 | `floor_plate_16hpf` | hard | decima | correct |
| 14 | `dual_mhb_adaxial` | hard | decima | **wrong** |
| 15 | `gene_therapy_oos` | hard | grelu | **wrong** |

**The corrected 2026-08 rescoring (`a5cf39f`) changed exactly 4 cells**, each
attributable:

- **07, 08** — `oracle_detected` corrected `coda` → `grelu`. Both stay
  `correct`, now for the right reason. The plan prompt offered only
  `oracle: <decima | coda>`, and on these two the agent named the live gReLU
  oracle anyway, tracking a deprecation the benchmark had not. The old
  extractor inferred the oracle from prose with a bare `"coda" in text` test,
  which matched the agent's own *deprecation notice*; the stale gold also
  expected `coda`, so two errors cancelled into a false `correct`.
- **09** — `oracle_score` corrected `correct` → `wrong`. **The one genuine
  miss.** Its YAML declares `oracle: coda` (deprecated 2026-04-23) while its
  own `rationale` names the successor. This single cell is why medium oracle
  accuracy is **83.3%, not 100%**.
- **15** — `oracle_detected` `decima` → `grelu`, normalisation only; the score
  was and remains `wrong`.

## Numbers the figure reports

Category totals over all 15 targets (panel a bar segments, panel b cells):

| plan axis | correct | wrong | not evaluable |
|---|---|---|---|
| oracle | 9 | 6 | 0 |
| objective | 10 | 0 | **5** |
| seed strategy | 10 | 0 | **5** |

Note that **`wrong` occurs only on the oracle axis.** Every non-correct
objective or seed cell is `not evaluable`, never a scored failure.

Oracle accuracy by difficulty (no `n/a` on this axis, so this is over all
targets in the tier):

| tier | correct / n | accuracy |
|---|---|---|
| easy | 3 / 3 | **100%** |
| medium | 5 / 6 | **83.3%** |
| hard | 1 / 6 | **16.7%** |
| overall | 9 / 15 | 60% |

Objective and seed accuracy, **conditional on the oracle being evaluable** —
this is the denominator printed under each percentage in panel a:

| tier | objective | seed strategy | not evaluable |
|---|---|---|---|
| easy | 3/3 = 100% | 3/3 = 100% | 0 of 3 |
| medium | 6/6 = 100% | 6/6 = 100% | 0 of 6 |
| hard | **1/1 = 100%** | **1/1 = 100%** | **5 of 6** |

The `1/1 = 100%` cells are the reason the panel shows counts and prints the
denominator: on the hard tier that 100% rests on a **single** evaluable target
(13, `floor_plate_16hpf`), and five sixths of the bar is grey.

## Caveats that must reach the caption

1. **N = 1 per target, 15 targets, one model.** Claude Sonnet 4.5, strict
   plan-only, single run per target, 2026-05-20. There are no error bars and
   none can be computed; every cell is one observation. Tier sizes are 3/6/6,
   which is why panel a plots **counts, not percentages** — a percentage of 3
   claims a precision the design does not have.
2. **The eval saturates on easy and medium.** Easy is 3/3 on all three axes and
   medium is 5/6 or better. The project's own strategy conclusion is that this
   benchmark demonstrates **the harness fires**, not that the harness adds
   value over a base model: no vanilla-LLM arm was run, so no claim of
   improvement over an unharnessed model is supported by this figure. Only the
   hard tier discriminates.
3. **Objective and seed accuracy are conditional on a correct oracle** and are
   scored on **only 10 of 15 targets**. On 10/11/12/14/15 the agent committed
   to the wrong oracle, which makes the downstream axes unreachable — there is
   no defensible gold objective for a prediction the wrong model was never
   going to make. Those cells are **not evaluable**: neither successes nor
   failures. Do not quote "objective accuracy 100%" without the denominator.
4. **The gating is empirical, not mechanical — target 09 is the exception.**
   Five of the six wrong-oracle targets gate their downstream axes, but 09
   (`sknsh_human`) has a **wrong oracle with both downstream axes still scored
   `correct`** (visible in panel b: orange, blue, blue). The claim the figure
   supports is "hard-target failure is dominated by a single oracle-selection
   failure that gates the downstream axes", **not** "a wrong oracle always
   makes the downstream axes unscorable".
5. **Targets 07/08/09 golds were re-authored in `a5cf39f`**, from CODA to
   gReLU. CODA/Malinois was deprecated 2026-04-23 and
   `register_coda_tools()` is commented out, so a plan declaring `coda` cannot
   be executed. Medium oracle accuracy fell **100% → 83.3%** as a result. Any
   earlier version of this panel showing medium at 100% is superseded.
6. **`node_f1` and `chain_completeness` are deliberately not plotted.** Every
   run was strict plan-only with **0 tool calls** (`tools_used == []` in all 15
   rows), so `node_f1` — which compares the plan's tool-call graph against a
   gold graph — measures "did the agent disobey the prompt" under a prompt that
   forbade tools. All 15 values are 0.0. `chain_completeness` is 1.0 on exactly
   one target (13) and 0.0 on the other 14. Both are artefacts of the eval mode,
   not signals about plan quality; plotting either would show a failure that is
   really a mode artefact. Related latent flaw, left unfixed in `a5cf39f` on
   purpose: the scorer averages over
   `[s["node_f1"] for s in all_scores if ... and s["node_f1"] > 0]`, i.e. it
   drops the zeros *before* taking the mean, so the reported `node_f1` mean can
   never fall below the surviving values. In this corrected run all 15 values
   are 0.0, the filtered list is empty, and the guard skips the line entirely —
   so the run summary prints **no** `node_f1` at all. (Before the same commit's
   third fix, three targets scored a vacuous 1.0 and the summary printed
   `mean = 1.000` off those three while 12 of 15 were 0.0.) **Do not quote a
   `node_f1` mean from any run summary.**
7. **Plan quality is not design quality.** Every score here grades a *written
   plan* against a human-authored gold plan. Nothing was executed, no sequence
   was designed, and no oracle was run, so this figure says nothing about
   predicted or measured enhancer activity.
