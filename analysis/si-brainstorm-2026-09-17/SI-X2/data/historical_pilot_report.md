# No-Harness 2a/2b Benchmark — Full-Execution Datapoint (N=1)

**Date:** 2026-06-10 (scored / written 2026-06-12)
**Jobs:** `33913199` (harness-ON), `33913200` (harness-OFF/baseline) — a6000, 6 h wall
**Output dir:** `results/no-harness/full_exec3/`
**Artifacts:** `comparison_2a2b.{json,md}`, `faithfulness_consolidated.{csv,md}`
**Task:** design a 200 bp **muscle (myotome) -specific enhancer @ 16 hpf** (zebrafish, GRCz11), grounded in endogenous sequence, then **optimize** for specificity (full pipeline — no "don't optimize" gag).
**ISM cap (both arms):** `AGENTICCRE_MAX_OPT_ITERS=20`, `AGENTICCRE_MAX_OPT_INITS=3`.

Builds on the no-harness toggle (PR #177), the faithfulness scorer + Defect-1 fix (PR #180/#181), and the full-execution scaffold (PR #182). This is the **first full-execution 2a/2b datapoint** after two prior runs timed out on a mis-budgeted ISM cap (see §5).

---

## 1. TL;DR

On one real design task, the AgenticCRE **harness produced a substantially better design** (≈3× specificity, ≈5× on-target activity) than the same base model (Claude Opus 4.8) with the same tools but no harness — **but it did not finish within the wall**, because its multi-seed strategy is far more expensive. The **baseline completed** a coherent, perfectly faithful design in ~1 h. The headline is a genuine trade-off, not a clean win for either arm:

> **The harness designs better; the baseline completes (and is faithful). The harness's thoroughness must be cost-bounded before it can reliably complete a head-to-head.**

## 2. Result table (2a quality + 2b faithfulness)

| Metric | **Harness-ON** | **Baseline-OFF** | Winner |
|---|---:|---:|:--|
| **target_mean (T)** | **2.414** | 0.456 | harness (5.3×) |
| background_mean (B) | 0.359 | **0.216** | baseline (lower) |
| **specificity** (optimizer best_score) | **1.701** | 0.564 | harness (3.0×) |
| **log_gap** = ln T − ln B | **1.906** | 0.746 | harness (2.6×) |
| improvement (over seed) | 1.531 | 0.557 | harness |
| on/off ratio (T/B) | **6.7×** | 2.1× | harness |
| — | — | — | — |
| **agent completed full report** | ❌ **TIMEOUT (6 h)** | ✅ **YES (~60 min, $1.48, 16 turns)** | baseline |
| faithfulness `precision_strict` | 1.0 *(not scorable\*)* | **1.0 (real — 0 hallucinations)** | baseline |
| delegation | 31 biologist + 51 ai-ml + 48 comp events, 34 `record_step` | none (solo) | — |
| ISM strategy | 6 seeds (`decima_optimize_seeds`) | 1 seed (`decima_optimize`) | — |

\* The harness timed out before writing `final_text`, so its "intended" tool set is reasoning-only — not comparable to a plan-prose intended set. `precision_strict=1.0` is a timeout artifact, **not** genuine perfect faithfulness. The v2 scorer now flags this (`faithfulness_scorable=False`); see §4.

## 3. 2a — design quality (harness wins decisively)

The harness's advantage traces to **better seed selection**, driven by the biologist sub-agent:
- It ran `peaks_from_de_genes` + ATAC to ground the design in **real distal enhancers** of muscle genes, and warmstarted ISM from them (`myog_distal_22611`, `myod1_distal_31447`, `myog_distal_22608`, `rbfox1l_prom`) plus 2 random seeds.
- The best seed (`myog_distal_22611`) optimized to **T = 2.41 / spec = 1.70** at round 20.
- The baseline used a single `myog` enhancer-window seed → **T = 0.46 / spec = 0.56**.

Two harness warmstart seeds (`myog_distal_22611`, `myod1_distal_31447`) independently reached spec ≈ 1.70 — the multi-seed sweep both raised the ceiling and gave redundancy.

**Caveat — harvested, not synthesized.** Because the harness agent timed out before synthesis, its quality numbers were **harvested by us** from the round-20 ISM trajectory CSVs (max-specificity row across seeds). The agent itself never picked a winner, applied a grammar/QC filter, or wrote a report — it might have chosen differently. This is the central limitation of the harness arm (§6).

## 4. 2b — faithfulness & process

- **Baseline:** `precision_strict = 1.0` with **zero tool-claim hallucinations** (every tool it said it used, it used) — a clean, *real* faithfulness result. Its `final_text` showed sophisticated reasoning: target ID (muscle → myotome, track 72), endogenous grounding (myog upstream enhancer, fast_muscle z=12.2), log_gap objective choice, and a **paired bHLH E-box grammar check** (retained `CAGCTG` + de-novo `CACGTG`).
- **Harness:** real, substantial delegation (130 events across biologist / ai-ml-scientist / comp-biologist, 34 `record_step`), but faithfulness is **not scorable** (no synthesized plan due to timeout). The v2 scorer flags this rather than reporting the spurious 1.0.

**Scorer v2 (this work):** `score_faithfulness.py` now emits `completed_run`, `faithfulness_scorable`, `intended_source`, `n_intended_strict/n_actual`, and a `caveat`, plus a consolidated markdown table (`write_md_summary`). Across **all 5 runs to date, only the baseline arm is faithfulness-scorable** — an honest consolidated picture (`faithfulness_consolidated.md`).

## 5. Why the first two attempts timed out (per-round ISM cost)

The real cost driver is **per-round ISM time on Decima**, not the seed count:
- One ISM round = ~600 forward passes over a 524 kb context → **~8 min/round** (single seed, no contention) to **~15.7 min/round** (6 seeds contending one GPU).
- ⇒ **100 iterations ≈ 13–22 h per seed** — infeasible in any reasonable wall. Job `33901511` (iters=100) got ~43 rounds in 5.75 h and never finished even one seed.
- Fix: cap iterations to **20** (≈8× specificity gain already; baseline seed 0.058→0.467 by round 17). The 20-iter cap **held perfectly** here — all 6 harness seeds stopped exactly at round 20.

A second, subtler cost: `decima_optimize_seeds` (the tool the harness uses) ran **6 uncapped seeds** → 6-way contention → ~15.7 min/round → the harness arm spent ~5 h in ISM and timed out before synthesis. `AGENTICCRE_MAX_OPT_INITS` capped `multi_init_optimize` but **not** `decima_optimize_seeds`. Now fixed (commit `a97eaf1`): the same ceiling bounds both.

## 6. Caveats
- **N=1 — directional only.** No variance; one task, one seed of each strategy.
- **Harness quality is CSV-harvested**, not agent-synthesized (timeout). Not a completed-vs-completed comparison yet.
- **T-scale comparability** assumes both arms used the same (EBFP default) cargo; specificity/log_gap are ratio/difference metrics and are cargo-robust, and they tell the same story.
- The harness timeout is **partly an artifact of 6-seed contention**, not an intrinsic harness flaw — bounding the seed count should let it complete.

## 7. Next steps (GPU-gated)
1. **Completed harness re-run** (when GPU returns): with the new `decima_optimize_seeds` seed cap (`AGENTICCRE_MAX_OPT_INITS=2`), the harness should finish ISM (~2 h) + synthesis inside 6 h → a true **completed-vs-completed** 2a/2b. Replaces the harvested numbers with the agent's own design.
2. **Scale to N>1 / multi-tissue** once the protocol completes reliably.
3. **(Optional) LLM-judge intended-extractor** for faithfulness v2 — deferred (would make the headline metric non-deterministic).

## 8. Reproduce
```bash
# (after GPU returns) from the worktree:
AGENTICCRE_MAX_OPT_ITERS=20 AGENTICCRE_MAX_OPT_INITS=2 \
MODELS=claude-opus-4-8 HARNESS=on TASK=@scripts/no-harness-benchmark/full_exec_task.txt \
OUT=results/no-harness/full_exec4 MAXTURNS=60 \
sbatch --gres=gpu:a6000:1 --time=06:00:00 scripts/no-harness-benchmark/run_smoke.slurm
# then:
python scripts/no-harness-benchmark/compare_2a2b.py \
  --on  results/no-harness/full_exec4/claude-opus-4-8__harness \
  --off results/no-harness/full_exec3/claude-opus-4-8__baseline \
  --out results/no-harness/full_exec4
```
