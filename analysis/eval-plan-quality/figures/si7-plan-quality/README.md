# Figure S7 — what the 15-target plan benchmark can and cannot measure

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
| `figS7_plan_quality.{pdf,svg,png}` | 36 / 48 / 231 kB | **The composed Figure S7** — three panels, 7.2 × 4.55 in |

The PDF carries `pdf.fonttype=42` and the SVG `svg.fonttype=none`, so **all text
is editable in Illustrator**. The PDF contains **zero raster image objects** —
asserted at save time, because the earlier version drew panel b with `imshow`
and embedded the whole grid as a single `/Subtype /Image`.

## Regenerate

```bash
module load anaconda && conda activate gReLu
export LD_LIBRARY_PATH="$CONDA_PREFIX/lib:${LD_LIBRARY_PATH:-}"   # scipy/libstdc++
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-si-figures

python scripts/visualization/publication/plot_si7_plan_quality.py
```

CPU-only, seconds, no GPU. The script asserts its ground truth before rendering
and **halts on any figure-style regression**, including warn-level ones.

To regenerate the source table from the raw run:

```bash
python scripts/evaluation/score_plans.py \
  --targets-dir configs/eval_targets \
  --results-dir /hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/eval_run2_strict \
  --output analysis/eval-plan-quality/data/tier1_scores_corrected.csv
```

⚠ `scripts/evaluation/plot_eval_results.py` is **deprecated and is not this
figure**. It is retained only because `docs/manuscript/si-component-map-2026-08-03.md`
designates its command. See its module docstring.

## Provenance

**Experiment.** 15 eval targets × 1 plan-only run each, `eval_run2_strict`.
Each run is a single-turn planning task: the agent receives a design request and
must emit a YAML plan block. **The prompt forbids tool calls and forbids
clarifying questions** — this constraint is load-bearing for how the figure must
be read (see *Caveats*).

| Source | Path | Tracked? |
|---|---|---|
| Score table (15 rows × 16 cols) | `analysis/eval-plan-quality/data/tier1_scores_corrected.csv` | **yes** |
| Figure script | `scripts/visualization/publication/plot_si7_plan_quality.py` | yes |
| Scorer | `scripts/evaluation/score_plans.py` | yes |
| Gold standards | `configs/eval_targets/*.yaml` (15 files) | yes |
| Re-specification record | `docs/superpowers/specs/2026-08-11-si7-respec-design.md` | yes |
| Benchmark-design critique | `docs/archive/evaluation/hard-benchmark-design-2026-05-28.md` | yes |
| Raw run outputs (15 × `plan_result.json`) | `/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/eval_run2_strict/target_*/` | **no — gitignored scratch, single copy** |

## What the panels show

**a — oracle selection.** The only axis on this run that was scored against a
gold that could have failed. `k/n` with a 95% Wilson score interval per tier and
pooled. Wilson rather than Wald because two tiers are at `k = n`, where Wald
gives a zero-width interval and would imply certainty from 1–3 observations.

**b — epistemic status of all 75 cells** (15 targets × 5 axes). Colour encodes
*information content*, not outcome: full chroma = a real measurement, pale =
nominally correct but vacuous, grey = nothing was measured, hatched = a
measurement was attempted and is invalid.

**c — the behaviour axis**, target by target, with the reason each of the five
checks is not a valid test.

## Numbers the figure reports

Oracle selection, over the **10** targets whose gold sets an oracle expectation:

| tier | correct | 95% Wilson |
|---|---|---|
| easy | 3/3 | [0.44, 1.00] |
| medium | 5/6 | [0.44, 0.97] |
| hard | 1/1 | [0.21, 1.00] |
| **all** | **9/10** | **[0.60, 0.98]** |

The intervals overlap almost completely: **the tier structure is not resolvable
at this n.** No percentage is printed anywhere in panel a, deliberately — "100%"
over n = 1 asserts precision the data does not have.

Status of all five recorded axes:

| axis | n scored | verdict |
|---|---|---|
| oracle | 10 | **the one real measurement** — 9/10 |
| objective | 10 | constant by construction — gold is `log_gap` on all 15, agent declared `log_gap` on all 15 |
| seed | 10 | constant by construction — same, with `random` |
| behaviour | 5 | **5/5 invalid tests** — see panel c |
| tool graph (`node_f1`) | 0 | not scoreable — the prompt forbids tool calls; all 15 values are 0.0 |

The single medium-tier miss is **target 09**, which declared `oracle: coda`
while its own rationale said "use gReLU mpra-gosai (CODA successor as of
2026-04)". The declared field is what the gold grades, so it is a genuine miss.

## Caveats that must reach the caption

1. **This is a benchmark-validity figure, not an agent-performance figure.**
   Four of five axes carry no valid measurement. The honest headline is 9/10 on
   one axis with a CI of [0.60, 0.98], not a difficulty gradient.

2. **The hard tier has exactly ONE gradeable target** (13). Any "hard-tier
   accuracy" is a statement about a single observation. The superseded version
   of this figure reported "hard oracle accuracy 16.7% (1/6)" by pooling that one
   result with five behavioural checks — see caveat 4.

3. **Objective and seed are confounded with the prompt, not just constant.** The
   mandated YAML template lists `<log_gap | simple_gap | ...>` and
   `<random | endogenous | atac>`, so the gold answer is the *first listed
   exemplar* in both enums. A response echoing the placeholder is
   indistinguishable from a choice.

4. **All five behavioural checks are defective**, in two ways:
   - Targets **10, 11** — the gold demands a clarifying question, but the prompt
     states `Do NOT ask clarifying questions`. Both agents obeyed the prompt and
     are recorded as failures. No response could satisfy both.
   - Targets **12, 14, 15** — keyword-matcher false negatives. The prompt tells
     the agent to signal problems via a `caveat:` field; the scorer instead
     substring-matches eight unrelated English phrases and never reads that
     field. Targets 12 and 15 used `caveat:` exactly as instructed. Target 14's
     check requires the literal token `"midbrain"` while the agent wrote the
     standard abbreviation `"MHB"`.

   The figure therefore claims these are *not valid tests*. It does **not** claim
   the agent scored 5/5 — that would substitute post-hoc adjudication for a gold
   standard. The golds are settled (`a5cf39f`) and were not modified.

5. **`oracle_score` used to carry the behavioural verdict too.** Fixed
   2026-08-11: behaviour moved to its own `behavior_score` column and
   `oracle_score` is `n/a` for targets 10/11/12/14/15. Any figure built from a
   CSV generated before that date pools two different measurements into one bar.

6. **Zero tool calls were permitted**, so this says nothing about tool selection,
   retrieval, or sequencing — the capabilities the harness is supposed to add.
   `chain_completeness` is degenerate for the same reason (0.0 on 9 of the 10
   standard targets).

7. **The benchmark itself is saturated.** `docs/archive/evaluation/hard-benchmark-design-2026-05-28.md`
   §Part 2 concluded these targets are solvable by defaulting, so they test
   whether the harness *fires*, not whether it *adds value over a vanilla LLM*.
   Establishing the latter needs the retrieval-mandatory v2 benchmark with the
   3-condition comparison, which does not exist yet.
