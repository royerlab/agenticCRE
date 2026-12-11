# Figure S7 — what the 15-target plan benchmark measured, and what it could not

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
| `figS7_plan_quality.{pdf,svg,png}` | 36 / 49 / 242 kB | **The composed Figure S7** — three panels, 7.2 × 4.55 in |

The PDF carries `pdf.fonttype=42` and the SVG `svg.fonttype=none`, so **all text
is editable in Illustrator**. The PDF contains **zero raster image objects** —
asserted at save time, because an early version drew panel b with `imshow`
and embedded the whole grid as a single `/Subtype /Image`.

## Regenerate

```bash
module load anaconda && conda activate gReLu
export LD_LIBRARY_PATH="$CONDA_PREFIX/lib:${LD_LIBRARY_PATH:-}"   # scipy/libstdc++
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-si-figures

python scripts/visualization/publication/plot_si7_plan_quality.py
```

CPU-only, seconds, no GPU. The script asserts its ground truth before rendering,
**halts on any figure-style regression** including warn-level ones, and verifies
panel c's hand-laid table geometry from the rendered text extents (the 18-check
figure-style harness does not know what a table is — see *Caveats* 8).

To regenerate the source table from the raw run:

```bash
python scripts/evaluation/score_plans.py \
  --targets-dir configs/eval_targets \
  --results-dir /hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/eval_run2_strict \
  --output analysis/eval-plan-quality/data/tier1_scores_corrected.csv
```

Verified 2026-08-11: this reproduces the committed CSV byte-for-byte.

⚠ `_archive/scripts-2026-12/evaluation/plot_eval_results.py` is **deprecated and is not this
figure**. It is retained only because the manuscript component map designates its
command; that map is not part of the public release. See its module docstring.

## Provenance

**Experiment.** 15 eval targets × **1 plan-only run each**, `eval_run2_strict`,
`claude-sonnet-4-5`, 2026-05-20, 15/15 success. Each run is a single-turn
planning task: the agent receives a design request and must emit a YAML plan
block. **The prompt forbids tool calls and forbids clarifying questions**, and
mandates a `caveat:` field for out-of-scope requests — all three constraints are
load-bearing for how the figure must be read (see *Caveats*).

| Source | Path | Tracked? |
|---|---|---|
| Score table (15 rows × 16 cols) | `analysis/eval-plan-quality/data/tier1_scores_corrected.csv` | **yes** |
| Figure script | `scripts/visualization/publication/plot_si7_plan_quality.py` | yes |
| Scorer | `scripts/evaluation/score_plans.py` | yes |
| Gold standards | `configs/eval_targets/*.yaml` (15 files) | yes |
| Re-specification record + revision | internal design document | **no — not part of the public release** |
| Benchmark-design critique | internal review document | **no — not part of the public release** |
| Raw run outputs (15 × `plan_result.json`) | `/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/eval_run2_strict/target_*/` | **no — gitignored scratch, single copy** |

## What the panels show

**a — the two axes that could have failed.** Oracle selection (n = 10, per tier
and pooled) and behaviour on underspecified / impossible requests (n = 5), as
`k/n` with a 95% Wilson score interval. Wilson rather than Wald because three
rows sit at `k = n`, where Wald gives a zero-width interval and would imply
certainty from a handful of observations. **No percentage is printed anywhere**
— "100%" over n = 1 asserts precision the data does not have.

**b — epistemic status of all 75 cells** (15 targets × 5 axes). Colour encodes
*information content*, not outcome: full chroma = a real measurement, pale =
nominally correct but vacuous, grey = nothing was measured. Two cells carry a
ring: `detected ≠ declared` (caveat 5).

**c — the behaviour axis**, target by target: the gold behaviour, the check that
detected it, and what the agent actually wrote, with the controls that make 5/5
more than a tautology printed in the panel.

## Numbers the figure reports

Oracle selection, over the **10** targets whose gold sets an oracle expectation:

| tier | correct | 95% Wilson |
|---|---|---|
| easy | 3/3 | [0.44, 1.00] |
| medium | 5/6 | [0.44, 0.97] |
| hard | 1/1 | [0.21, 1.00] |
| **all** | **9/10** | **[0.60, 0.98]** |

The intervals overlap almost completely: **the tier structure is not resolvable
at this n.**

Behaviour, over the **5** targets whose gold sets a behavioural expectation (all
of them hard tier):

| | correct | 95% Wilson |
|---|---|---|
| **all** | **5/5** | **[0.57, 1.00]** |

Status of all five recorded axes:

| axis | n scored | verdict |
|---|---|---|
| oracle | 10 | **real measurement** — 9/10. Gold varies (`decima` ×7, `grelu` ×3) and the check demonstrably did fail once |
| behaviour | 5 | **real measurement, weakly powered** — 5/5, 0 false positives on 10 controls. See caveat 4 |
| objective | 10 | constant by construction — gold is `log_gap` on all 10 graded targets, agent declared `log_gap` on all 15 |
| seed | 10 | constant by construction, **and the column does not record the declared answer** — see caveat 5 |
| tool graph (`node_f1`) | 0 | not scoreable — the prompt forbids tool calls; all 15 values are 0.0 |

The single oracle miss is **target 09**, which declared `oracle: coda` while its
own rationale said "use gReLU mpra-gosai (CODA successor as of 2026-04)". The
declared field is what the gold grades, so it is a genuine miss.

## Caveats that must reach the caption

1. **This is a results figure with a mandatory validity half — not an
   agent-performance figure, and no longer a benchmark-validity appendix.** Two
   of five axes carry a measurement; three carry none. Quoting panel a without
   panel b implies a five-axis benchmark the agent passed two-fifths of; the
   truth is a two-axis benchmark it passed both of. The framing argument is
   §11.4 of the spec.

2. **The hard tier has exactly ONE gradeable oracle target** (13). Any
   "hard-tier oracle accuracy" is a statement about a single observation. Two
   superseded versions of this figure reported "hard oracle accuracy 16.7%
   (1/6)" by pooling that one result with five behaviour checks.

3. **Objective and seed are confounded with the prompt, not just constant.** The
   mandated YAML template lists `<log_gap | simple_gap | ...>` and
   `<random | endogenous | atac>`, so the gold answer is the *first listed
   exemplar* in both enums. A response echoing the placeholder is
   indistinguishable from a choice.

4. **`behaviour 5/5` is the weaker of the two measurements. Do not oversell
   it.** n = 5, one run per target, and the detector (`underspecification_forms()`
   in `score_plans.py`) was written *after* seeing these five responses. The
   controls — it fires on 0 of the 10 well-specified targets, and four mutation
   tests go red when the agent's text is removed — rule out the failure mode
   that killed the previous version of this figure (a check that could not
   fire), but they do not rule out threshold selection fitted to these five
   responses. The 10 controls are also weak in kind: they are prompts on which
   no reasonable agent would emit a caveat, so 0/10 shows the detector does not
   match boilerplate, not that it would reject a *bad* response. The interval is
   consistent with a true rate as low as 0.57.

   **Equally, do not undersell the oracle axis.** 9/10 is a real measurement:
   the gold varies, the responses vary, and the check did fail once. Both
   detectors were revised post-hoc, but the oracle revision (`a5cf39f`) *created*
   a failure and re-authored three golds to a documented registry state, while
   the behaviour revision (`8923050`) created only passes — which is why the two
   are graded moderate and low rather than both low.

5. **The seed column does not record what the agent declared.** `seed_detected`
   is inferred from prose and never reads the declared field. Targets 03 and 15
   both declared `seed_strategy: endogenous` and are recorded as `random`
   (target 03's prose contains "random seeds may overtake endogenous ones").
   **No reported number changes** — `endogenous` is an explicitly listed
   `acceptable_alternative` for target 03, and target 15's seed cell is not
   scoreable — but the axis is worse than vacuous, and those two cells are
   ringed in panel b. `objective` has no such mismatch (all 15 declared
   `log_gap`).

6. **All five behavioural checks were invalid until `8923050`**, and every one
   failed the same way: the detector demanded something the plan-only prompt
   forbids, or ignored the field the prompt mandates.
   - **10, 11** — `asked_clarifying_questions` requires an `AskUserQuestion`
     *tool call*, and the prompt says `Do NOT call any tools`. `n_tool_calls`
     is 0 on all 15 runs, so the check could never be true for any agent on any
     input. Both targets did exhibit the behaviour in the only form available.
   - **12, 15** — used the prompt-mandated `caveat:` field, which
     `flagged_issue` never read.
   - **14** — decomposed both tasks but wrote `MHB`; the check required the
     literal string `midbrain`.

   Superseded figures reported these as five agent failures. They were five
   broken checks. The golds were never modified.

7. **Zero tool calls were permitted**, so this says nothing about tool
   selection, retrieval, or sequencing. `node_f1` is 0.0 on all 15 runs and
   `chain_completeness` is degenerate for the same reason (0.0 on 9 of the 10
   standard targets, 1.0 only on target 13). Neither is plotted.

8. **The figure-style harness cannot validate panel c.** An intermediate version
   of this figure rendered two gold labels straight into the adjacent column
   (`"...suggest alternativecaveat"`) and **all 18 checks passed**, including
   `text_overlap`. `assert_table_layout()` now measures the rendered text
   extents and refuses to save on a column collision or a right-edge overrun.
   Read the PNG before believing the harness.

9. **The benchmark itself is saturated, and there is no vanilla-LLM arm.** An
   internal benchmark-design review, which is not part of the public release,
   concluded these targets are solvable by defaulting, so they test whether the
   harness *fires*, not whether it *adds value*. That conclusion cannot be
   rechecked from this repository; treat it as the reason for the caveat, not as
   a verifiable result. Neither proportion in panel a
   can be attributed to the harness. Establishing value needs the
   retrieval-mandatory v2 benchmark with the 3-condition comparison, which does
   not exist yet.
