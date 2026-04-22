# AutoDesign: Retrospective & Improvement Plan

**Target**: Synthetic 200bp MHB promoter @ 16hpf, zebrafish
**Model**: DanioDecima (single-cell RNA-seq–trained sequence model)
**Task**: Maximize MHB-specific expression for lightsheet imaging
**Date**: 2026-03-24

---

## Part 1: What Was Tried (V4 → V5 → V6)

### Background: V1–V3

| Run | Seeds | Objective | ε | Steps | Best log_gap | Key learning |
|-----|-------|-----------|---|-------|-------------|--------------|
| V1 | 137 | min_gap | — | 45 | 0.288 | Wrong objective, too few steps |
| V2 | 314 (converged) | log_gap | 0.01 | 35 | 0.339 | LLM always picks same strategy when blind |
| V3 | 7,42,73,108,256,314,512,999 | log_gap | 0.1 | 100 | **0.972** (seed=73) | 4× basin spread > any objective difference |

**V3 conclusions carried into V4:**
1. Seed basin is the dominant variable — 4× spread from seed alone, larger than any objective difference
2. ε=0.01 >> ε=0.1: seed=42 went from 0.251 (V3, ε=0.1) to 1.324 (baseline, ε=0.01) — **5× ε effect**
3. LLM cannot self-diversify when reasoning blind — must be shown data to make non-trivial choices
4. 100 steps necessary; ISM doesn't plateau until round 70–80

---

### V4: Finding the Basin (8 productive experiments, loop ran 26 iters total)

**What V4 added over V3:**
- LLM reads `results.tsv` before each proposal → can reason from data, not just priors
- Endogenous starts: 200bp TSS windows from known MHB marker genes as biologically-primed seeds
- Three infrastructure bugs fixed (samtools PATH, failed-run logging, wrong RNG for random seeds)
- Early stopping switched from T-based to log_gap-based checkpoints

**Experiment timeline:**

| Exp | Start | Objective | ε | log_spec | T | T/B | Status | Why this was tried |
|-----|-------|-----------|---|----------|---|-----|--------|--------------------|
| 1 | random seed=73 | log_gap | 0.01 | — | 0.049 | 1.10× | stopped_early | Best V3 seed; try tight ε |
| 2 | random seed=42 | log_gap | 0.01 | — | 0.040 | 1.17× | stopped_early | Best baseline seed |
| 3 | random seed=42 (grelu) | log_gap | 0.01 | — | 0.084 | 1.26× | stopped_early | Agent noticed RNG bug → retried |
| 4 | endogenous pax2a | log_gap | 0.01 | — | 0.053 | 1.57× | stopped_early | Biology-primed start; samtools now fixed |
| **5** | **endogenous pax2a** | **log_gap** | **0.1** | — | **0.963** | **2.79×** | **ok** | Loose ε to let T grow; first full run |
| **6** | warm (from exp5) | log_gap | 0.01 | — | 0.549 | 3.05× | ok | Agent proposed two-phase: tighten ε |
| 7 | warm (from exp6) | log_gap | 0.1 | — | 0.889 | 2.90× | ok | Re-loosen to recover dropped T |
| **8** | warm (from exp6) | **hybrid_ratio** | 0.01 | **1.847** | **3.447** | **6.3×** | **ok** | hybrid_ratio balances T + specificity |

**Key V4 findings:**

1. **pax2a endogenous start is the winning basin.** Random seeds start at T~0.04 and never recover. The pax2a TSS contains active MHB regulatory grammar that DanioDecima recognizes — it's already in the right neighborhood of regulatory space. ISM can make incremental improvements because intermediate sequences are biologically feasible.

2. **The two-phase ε strategy was discovered autonomously.** Without being prompted, the agent invented:
   ```
   endogenous pax2a, ε=0.1  →  log_gap=1.025, T=0.963   [loose: find the basin, let T grow]
              ↓ warm start
   ε=0.01                   →  log_gap=1.117, T=0.549   [tight: sharpen specificity ratio]
              ↓ warm start
   hybrid_ratio              →  log_spec=1.847, T=3.265  [expression recovery]
   ```
   **Why ε shapes the landscape**: ε controls the "gravity" of the objective. ε=0.1 floors both T and B, so absolute differences matter less → allows T to grow. ε=0.01 makes the log-ratio very sensitive to small B values → forces maximum separation but suppresses absolute brightness.

3. **Early stopping must check improvement, not absolute T.** With ε=0.01, T stays deliberately low while log_gap climbs (experiments 1–4 were all killed incorrectly). Improvement-from-start thresholds are ε-independent.

4. **Metric correction post-hoc:** V4 used `log_gap = log(T+ε) - log(B+ε)` as both metric and objective. Since T and B are already log(1+count), log_gap is a double-log with no physical meaning. The corrected `log_specificity = T - B` was computed post-hoc; exp_132413 scores 1.847 (fold-change 6.3×).

---

### V5: Exploring the Plateau (27 experiments, loop hit max at 20 iters)

**What V5 changed from V4:**

| Change | V4 | V5 | Why |
|--------|----|----|-----|
| Primary metric | `log_gap = log(T+ε) - log(B+ε)` | `log_specificity = T - B` | Double-log has no physical meaning; T-B is true log count fold-change |
| Recommended objective | `log_gap` | `simple` (= T - B) | Objective should match evaluation metric; no ε hyperparameter |
| Early stopping | Absolute log_gap thresholds | Improvement-from-start thresholds | ε-independent; kills only non-improving runs |
| Starting point | V3 random seeds | V4 best (log_spec=1.847) | Continue from best known sequence |

**All V5 experiments:**

| Start | Objective | ε | log_spec | T | Status | Agent reasoning |
|-------|-----------|---|----------|---|--------|-----------------|
| warm × 7 | simple | 0.01 | 1.8386–1.8465 | 3.27–3.45 | plateau | "Direct metric objective should escape plateau" |
| en2a | simple | 0.01 | 0.040 | 0.091 | stopped_early | "Core MHB marker, new basin" |
| **gbx2** | **simple** | **0.01** | **0.938** | **2.18** | **ok** | "Hindbrain side of boundary, different grammar" |
| gbx2 | log_gap | 0.01 | 0.011 | 0.082 | stopped_early | "Try tighter ε on gbx2 basin" |
| gbx2 | hybrid_ratio | 0.01 | 0.938 | 2.18 | ok | "Different objective on gbx2" |
| gbx2 | log_gap | 0.1 | 0.014 | 0.093 | stopped_early | "Looser ε on gbx2" |
| gbx2 × 4 | two_phase | 0.01 | — | — | **FAILED** | "Two-phase objective on gbx2" |
| pax2a | simple | 0.01 | 0.010 | 0.058 | stopped_early | "pax2a with correct objective" |
| otx2b | simple | 0.01 | 0.021 | 0.079 | stopped_early | "Anterior MHB boundary" |
| pax5 | simple | 0.01 | 0.008 | 0.052 | stopped_early | "MHB marker" |
| fgf8a | simple | 0.01 | 0.041 | 0.090 | stopped_early | "MHB organizer" |
| warm | log_gap | 0.01 | 0.508 | 0.740 | stopped_early | "ε=0.01 gradient may escape plateau" |
| warm | log_gap | 0.1 | 1.058 | 1.601 | stopped_early | "Loose ε on warm" |
| warm | log_gap | 0.1 | 1.058 | 1.601 | stopped_early | (repeat) |
| warm | hybrid_ratio | 0.01 | 1.847 | 3.447 | stopped_early | "Only objective not tried on warm" |
| warm | log_gap | 0.05 | 0.824 | 1.213 | stopped_early | "Intermediate ε" |
| random seed=73 | simple | 0.01 | 0.005 | 0.041 | stopped_early | "Best V3 seed, correct objective" |
| random seed=137 | simple | 0.01 | 0.031 | 0.129 | stopped_early | "New random seed" |

**Key V5 findings:**

1. **The plateau at 1.847 is objective-independent.** warm+simple, warm+log_gap(0.01), warm+log_gap(0.1), warm+hybrid_ratio — all converge to the same result. Changing the objective does not escape a local optimum; the landscape around it is flat in all gradient directions.

2. **gbx2 is the only new viable basin** — T=2.18, log_spec=0.938 — representing the hindbrain side of the MHB boundary. But it's 50% below the plateau (6.3× vs 2.6× fold-change).

3. **Endogenous starts are bimodal.** Either a gene's TSS contains strong MHB grammar (pax2a → T climbs to 3.27; gbx2 → T=2.18) or it doesn't (en2a, otx2b, pax5, fgf8a → T stays at 0.04–0.09). Not all MHB markers are equivalent starting points.

4. **two_phase objective fails silently × 4.** No error logged — the run crashes before result reporting. Likely a code bug in the interaction between endogenous starts and the two_phase objective handler.

5. **Random seeds fail with `simple`.** `simple` provides no gradient signal when T~0.04; the run is stopped_early before any meaningful ISM can happen. Random seeds require a softer objective (ε=0.1 or hybrid_ratio) to bootstrap T above the noise floor.

6. **Agent reasoning degraded late.** After exhausting endogenous starts, the agent reverted to warm+objective enumeration — trying every ε value on a sequence already confirmed to be at a local optimum. This is exhaustive enumeration, not diagnosis.

---

### V6: Motif Injection (1 experiment to date)

**What V6 adds:** Two-phase ISM with a motif injection step at plateau — inject 12bp TSS windows from donor genes at "frozen positions" (positions ISM never edited), then run Phase 2 ISM from the injected sequence.

**V6 experiment 1 (exp_20260324_011350):**

| Phase | log_spec | T | B | Notes |
|-------|----------|---|---|-------|
| Phase 1 best | 1.8386 | 3.27 | 1.43 | Plateau detected at round 15 (spread=0.008) |
| Best injection (fgf8a@90) | 0.4446 | — | — | Best of 80 candidates; only 12 frozen positions |
| Phase 2, round 3 | 0.943 | — | — | Rapidly escaping injected baseline |
| Phase 2, round 8 | 1.578 | — | — | Still climbing fast |
| Phase 2 final | 1.777 | — | — | Converged slightly below Phase 1 best |
| **Reported final** | **1.8386** | 3.27 | 1.43 | Code correctly kept Phase 1 best |

**Key observation:** Phase 2 *did* genuinely explore new territory — climbing from 0.44 → 1.58 in 8 rounds. The injection mechanism works. But Phase 2 converged at 1.78, 0.06 below Phase 1 (1.84). No net improvement yet.

**Bug found:** The injection baseline score (0.2251) was computed against the last oscillating frame of the Phase 1 trajectory, not the Phase 1 global best (1.8386). This means the injection was scored vs. the wrong sequence. Fix needed before next experiment.

**Why the warm start is a hard case for injection:** After 100 rounds of ISM, only 12 positions were "frozen" — the rest of the sequence is already near-optimal. Few frozen positions = narrow injection search = unlikely to find a genuinely new motif combination.

---

### Full Results Table

| Version | Start | Objective | ε | log_spec | T | B | T/B | Status |
|---------|-------|-----------|---|----------|---|---|-----|--------|
| V4 | random seed=73 | log_gap | 0.01 | — | 0.049 | — | 1.10× | stopped_early |
| V4 | random seed=42 | log_gap | 0.01 | — | 0.040 | — | 1.17× | stopped_early |
| V4 | random seed=42 (grelu) | log_gap | 0.01 | — | 0.084 | — | 1.26× | stopped_early |
| V4 | endogenous pax2a | log_gap | 0.01 | — | 0.053 | — | 1.57× | stopped_early |
| V4 | endogenous pax2a | log_gap | 0.1 | — | 0.963 | 0.339 | 2.79× | ok |
| V4 | warm → pax2a | log_gap | 0.01 | — | 0.549 | 0.173 | 3.05× | ok |
| V4 | warm | log_gap | 0.1 | — | 0.889 | 0.300 | 2.90× | ok |
| **V4** | **warm** | **hybrid_ratio** | **0.01** | **1.847** | **3.447** | **1.600** | **6.3×** | **ok** |
| V5 | warm × 7 | simple | 0.01 | 1.839–1.847 | 3.27–3.45 | 1.43–1.60 | 6.3× | plateau |
| V5 | en2a | simple | 0.01 | 0.040 | 0.091 | 0.050 | 1.04× | stopped_early |
| **V5** | **gbx2** | **simple** | **0.01** | **0.938** | **2.18** | **1.25** | **2.6×** | **ok** |
| V5 | gbx2 | log_gap | 0.01 | 0.011 | 0.082 | 0.071 | 1.01× | stopped_early |
| V5 | gbx2 | hybrid_ratio | 0.01 | 0.938 | 2.18 | 1.25 | 2.6× | ok |
| V5 | gbx2 | log_gap | 0.1 | 0.014 | 0.093 | 0.079 | 1.01× | stopped_early |
| V5 | gbx2 × 4 | two_phase | 0.01 | — | — | — | — | FAILED |
| V5 | pax2a | simple | 0.01 | 0.010 | 0.058 | 0.048 | 1.01× | stopped_early |
| V5 | otx2b | simple | 0.01 | 0.021 | 0.079 | 0.058 | 1.02× | stopped_early |
| V5 | pax5 | simple | 0.01 | 0.008 | 0.052 | 0.044 | 1.01× | stopped_early |
| V5 | fgf8a | simple | 0.01 | 0.041 | 0.090 | 0.049 | 1.04× | stopped_early |
| V5 | warm | log_gap | 0.01 | 0.508 | 0.740 | 0.231 | 1.66× | stopped_early |
| V5 | warm | log_gap | 0.1 | 1.058 | 1.601 | 0.543 | 2.88× | stopped_early |
| V5 | warm | hybrid_ratio | 0.01 | 1.847 | 3.447 | 1.600 | 6.3× | stopped_early |
| V5 | warm | log_gap | 0.05 | 0.824 | 1.213 | 0.389 | 2.28× | stopped_early |
| V5 | random seed=73 | simple | 0.01 | 0.005 | 0.041 | 0.037 | 1.00× | stopped_early |
| V5 | random seed=137 | simple | 0.01 | 0.031 | 0.129 | 0.098 | 1.03× | stopped_early |
| V6 | warm + inject [pax2a, fgf8a] | simple | 0.01 | 1.839 | 3.265 | 1.427 | 6.3× | plateau |

---

---

## Part 2: Key Lessons & What a Real Orchestrator Would Do Differently

> **Central insight: optimize first, select second.**
> Use a tractable proxy (log_specificity) to drive ISM. Apply richer biological
> criteria only at selection time, where compute is cheap. This separates two
> concerns that V4/V5 conflated: what ISM can maximize efficiently vs. what
> actually determines imaging quality.

### Lesson 0: The optimization metric ≠ the selection metric

`log_specificity = T - B_mean` is a good optimization proxy but **not the true
biological goal**. It conflates two separate requirements and hides a key failure mode.

**What log_specificity measures:**
```
log_specificity = T - mean_i[ log(1 + count_i) ]
                = log(count_MHB / geometric_mean_background)
```
This is the fold-change between MHB and the *geometric mean* of all ~24 background
cell types. The mean dilutes any single bright off-target: one cell type at B=2.5
with 23 at B=0.05 gives B_mean ≈ 0.2 — log_specificity looks great, the microscope
image looks bad.

**What lightsheet imaging actually requires:**

| What you see in the microscope | Metric that captures it |
|---|---|
| MHB cells bright enough to detect | T > 1.5 |
| No single cell type competes with MHB | max_OT < T × 0.5 |
| Adjacent structures (midbrain, hindbrain) dark | per-celltype B < 1.0 for neighbors |
| Overall clean background | n_bright ≤ 3 |

**The two-tier solution:**

- **Tier 1 — Optimization**: use `log_specificity` (smooth, stable, ISM-friendly).
  Drive it as high as possible with the three-phase template.
- **Tier 2 — Selection**: after the run, pull per-celltype profiles for all survivors
  and apply the imaging criteria above. Pick the sequence that passes all filters,
  not just the one with the highest aggregate score.

This separation works because Tier 1 (ISM, GPU) is expensive, Tier 2 (DanioDecima
forward pass per celltype) is cheap. Run Tier 1 broadly; apply Tier 2 selectively.

---

### Lesson 1: The exploration-exploitation split is backwards

In V4/V5, the agent committed **100 steps** before learning whether a basin was worth pursuing. That's expensive. The data shows viability is detectable by round 20:

- Runs destined for `stopped_early` show T < 0.15 and delta_log_spec < 0.05 at round 40
- Runs that find good basins show clear signal by round 40 (pax2a ε=0.1 had T~0.3 by round 30–40)
- Caution: ISM ramps up dramatically between rounds 20–30; cutting off at round 20 is too early and produces false negatives

**What a smarter agent does:** Run **40-step screens** on many starting points, then commit 100 steps only to survivors — like a funnel, not a lottery. 20 steps is too early: ISM ramps up between rounds 20–30, so cutting off at 20 produces false negatives (viable basins that haven't hit their inflection point yet).

---

### Lesson 2: The objective shapes the basin entry, not the basin exit

The most expensive V5 mistake: trying warm+simple, warm+log_gap(0.01), warm+log_gap(0.1), warm+hybrid_ratio on an already-converged sequence. All returned to the same plateau. Changing the objective cannot escape a local optimum because the landscape around the optimum is flat in all gradient directions.

But *early* in a run (rounds 1–40), objective choice *does* shape which neighborhood gets explored:

| Objective | ε | Effect | When to use |
|-----------|---|--------|-------------|
| simple | — | Unbiased T-B gradient; needs T > 0.3 to feel specificity | Good when starting sequence already has some signal |
| log_gap | 0.1 | Allows T to grow; less specificity pressure | Phase 1: bootstrap T in a new basin |
| log_gap | 0.01 | Maximum specificity pressure; T stays low | Phase 2: sharpen ratio after basin is found |
| hybrid_ratio | 0.01 | Balances T and specificity | Phase 3: recover T without losing the specificity basin |

**What a smarter agent does:** Use objective switching as a **basin entry strategy**, not a **plateau escape strategy**. Fix the objective sequence for the run type; don't try all objectives post-hoc on a converged sequence.

---

### Lesson 3: Endogenous starts need screening, not full runs

6 MHB markers tested: only pax2a and gbx2 had any signal. en2a, otx2b, pax5, fgf8a all failed at T~0.04–0.09. The agent burned full 100-step runs on some of these.

The viability signal is not always clear at round 20 — ISM tends to ramp up dramatically between rounds 20–30, so many runs that look flat at round 20 are actually on the cusp of their inflection point. **40 steps is the empirically safe screening length.**

**What a smarter agent does:**
1. Run all candidate genes for **40 steps each** in parallel (not 20 — too early to judge)
2. Filter: keep genes where T > 0.2 AND delta_log_spec > 0.1 at round 40
3. Commit full 100-step runs only to survivors
4. **Learn from the result:** record which genes have viable TSS windows. This is cell-type-specific knowledge that should persist across experiments.

---

### Lesson 4: Distinguish structural from parametric failures

V5's agent kept retrying gbx2 with different ε values after it failed:
> "gbx2+log_gap ε=0.01 stopped_early... try log_gap ε=0.1... that failed too... try hybrid_ratio..."

But these are **structural failures** — the TSS window has no signal for this objective. No ε will fix a sequence starting in the wrong regulatory neighborhood.

| Failure type | Diagnostic signature | Right response |
|---|---|---|
| **Structural** | T < 0.1 at round 40, flat trajectory with no ramp | Abandon this start. Don't retry with different ε. |
| **Parametric** | T ok but stalling, OR stopped_early but T was growing | Retry with different ε or objective. |
| **Local optimum** | T > 1.0, log_spec plateau for 15+ rounds | Success — record it. Try a different *start*, not a different objective. |

**What a smarter agent does:** Classify the failure type before proposing the next experiment. The question is not "what haven't I tried?" but "what does this failure pattern tell me about the landscape?"

---

### Lesson 5: Track the warm-start budget separately

Warm starts are powerful for fine-tuning but useless for escaping local optima. The V4 data shows a clear phase transition:

- **Before convergence** (V4 exps 5→6→7→8): warm starts with changed objective moved T from 0.96 → 0.55 → 0.89 → 3.27 across 3 iterations
- **After convergence** (V5, warm × 7): warm starts always return to the same value regardless of objective

The transition is detectable: if a warm run returns within 0.05 log_spec of its starting point, the sequence has converged and further warm starts are futile.

**What a smarter agent does:** After **2 warm restarts without improvement**, declare warm exhausted and switch to basin discovery. Do not retry warm with a third or fourth objective variation.

---

### Lesson 6: The two-phase ε strategy is a template, not an insight

The V4 agent rediscovered loose→tight→hybrid_ratio across 3 iterations without prompting. This pattern generalizes to any ISM problem where you want both high expression and high specificity:

```
Phase 1 (loose ε=0.1 or simple, ~30 steps):   bootstrap T; find functional neighborhood
Phase 2 (tight ε=0.01, ~30 steps):             sharpen specificity ratio; T will drop
Phase 3 (hybrid_ratio, ~40 steps):             recover T without losing the specificity basin
```

A mature orchestrator should **know this template** and apply it automatically whenever a new basin survives Phase 1 screening (T > 0.3 at round 40). It should not rediscover it from first principles each time.

---

### Lesson 7: Random seeds need different handling than endogenous starts

Random seeds and endogenous starts have completely different failure modes:

| Start type | Failure mode | ε to bootstrap | When viable |
|---|---|---|---|
| Endogenous | TSS has no signal (structural failure) | ε=0.1 or simple | T > 0.2 at round 40 |
| Random | T starts near 0; any tight ε kills the run immediately | Must use ε=0.1 first | T > 0.1 at round 40 |

V5 tried random seeds with `simple` objective — immediate failure because T~0.04 provides no gradient signal. Random seeds **require** a soft objective (ε=0.1) to bootstrap T above the noise floor before any specificity optimization can happen.

**What a smarter agent does:** For random seeds, always start with ε=0.1 (or hybrid_ratio). Only switch to tighter objectives after T > 0.5 is confirmed.

---

## Part 3: Proposed AutoDesign Orchestrator Architecture

Based on the lessons above, a real orchestrator would run two nested loops:

### Loop A: Basin Discovery (broad, short)

```
Run in parallel:
  - All candidate endogenous genes × simple objective, 40 steps each
  - 3–5 random seeds × ε=0.1 objective, 40 steps each
  - (Optional) warm × 1 new unexplored objective, 40 steps

Why 40 and not 20: ISM ramps up dramatically between rounds 20–30. Many runs
that look flat at round 20 are on the cusp of their inflection point. 20 steps
produces too many false negatives (discarding viable basins too early).

Filter criteria at round 40:
  - T > 0.2 AND delta_log_spec > 0.1   →  viable basin → send to Loop B
  - T < 0.1 AND delta_log_spec < 0.05  →  structural failure → discard permanently
  - In-between                          →  borderline → run 20 more steps, re-evaluate

The orchestrator records viable vs. failed genes/seeds in a persistent registry.
This is cell-type-specific knowledge: pax2a is viable for MHB; fgf8a is not.
```

### Loop B: Basin Exploitation (narrow, full)

```
For each survivor from Loop A:
  Step 1: Full Phase 1 (50 steps, ε=0.1 or objective from Loop A screen)
  Step 2: If log_spec > 0.5: warm start → ε=0.01, 30 steps (sharpen)
  Step 3: If T < 1.0 after Step 2: warm start → hybrid_ratio, 40 steps (recover T)
  Step 4: Compare to global best
    - If new best: update best_sequence.fasta, log finding
    - If within 10% of best: warm start → simple, 100 steps (fine-tune)
    - If > 20% below best: record as secondary basin, don't warm-start further

Warm-start budget: after 2 consecutive warm runs with delta < 0.05, declare converged.
```

### What this buys vs. current design

| Current (V4/V5) | Proposed |
|-----------------|----------|
| One experiment at a time, 100 steps each | Screen many in parallel at 40 steps; only commit full runs to survivors |
| LLM enumerates unexplored (start, ε) combinations | LLM diagnoses failure type; fixed template handles exploitation |
| Objective chosen per-run by LLM | Objective sequence fixed by run type (endogenous vs random) |
| No memory of which genes are viable | Persistent basin registry (gene → viable/not, T at round 40) |
| Warm-start budget unlimited | Warm budget capped at 2 restarts without improvement |
| Failure classified as stopped_early / ok | Failure classified as structural / parametric / local-optimum |

---

---

## Part 4: V7 Design

### Quantitative Objective

V7 makes an explicit distinction between two things that V5 conflated:

**Evaluation metric** (always ε-free; used for all reporting):
```
log_specificity = T - B
```
T and B are DanioDecima outputs in log(1+count) units. Their difference is the log
count fold-change. Physically meaningful and ε-independent.

| log_specificity | T/B fold-change | Assessment |
|-----------------|-----------------|------------|
| 1.847 | 6.3× | V4/V5 best |
| 2.0 | 7.4× | V7 target |
| 2.5 | 12× | Stretch goal |

**Secondary criteria** (checked after optimization):
- T ≥ 1.5 (bright enough for lightsheet detection)
- n_bright ≤ 3 (off-target celltypes with prediction > 1.0)
- If n_bright > 5: run a final `min_gap` fine-tune stage to suppress worst off-targets

**ISM optimization objective** (separate from metric; shapes gradients during ISM):
The objective is **not freely chosen per experiment** — it follows a fixed three-stage
template validated empirically by V4. Choosing objectives freely (as in V5) wasted
runs trying different objectives on already-converged sequences.

| Stage | Objective | ε | Rationale |
|-------|-----------|---|-----------|
| Screen (rounds 1–40) | log_gap | 0.1 | Loose ε bootstraps T without suppressing it |
| Exploit A (rounds 40–80) | log_gap | 0.1 | Continue growing T; push basin ceiling |
| Exploit B (rounds 80–120) | log_gap | 0.01 | Sharpen specificity once T > 0.5; T will drop |
| Fine-tune (rounds 120–160) | hybrid_ratio | 0.01 | Recover T without losing specificity basin |

Why `log_gap ε=0.1` for early stages, not `simple`:
- When T~0.04–0.09, `simple = T - B ≈ 0` — almost no gradient signal
- `log_gap ε=0.1` at T=0.05, B=0.03: gives `log(0.15) - log(0.13) = 0.14` — meaningful signal
- `simple` only works as an objective once T > 0.3; using it earlier starves the optimizer

Why `log_gap ε=0.01` for Exploit B, not `simple`:
- `log_gap ε=0.01` is more aggressive at penalizing near-zero B values across individual celltypes
- Empirically produces fewer bright off-targets (4/24) vs other objectives (from MHB benchmark)
- `simple` on an already-optimized sequence = same result as V5 (plateau, no improvement)

---

### V7 Architecture

```
Phase 1: Parallel Screening
  Run all 10 candidates × log_gap ε=0.1 × 40 steps simultaneously
            ↓ Evaluate at round 40
  T > 0.3 AND delta_log_spec > 0.1  →  Promising  →  Phase 2
  T 0.1–0.3, upward trend           →  Borderline  →  +20 steps, re-evaluate
  T < 0.1, flat                     →  Structural failure  →  Discard

Phase 2: Three-Stage Exploitation (per surviving basin)
  Stage A: +40 steps, log_gap ε=0.1    (T grows)
  Stage B: warm + 40 steps, log_gap ε=0.01  (specificity sharpens; T drops)
  Stage C: warm + 40 steps, hybrid_ratio    (T recovers)
```

**Budget comparison:**
- V5: 27 experiments × 100 steps = 2,700 GPU steps, found 1 new basin
- V7: 10 screens × 40 steps + ~3 survivors × 3 stages × 40 steps = 760 GPU steps, systematically covers all viable candidates

---

### Candidate Pool

The key V5 mistake: candidates 3–6 were tried with `simple` objective (near-zero gradient
when T~0.04) and called "failures." We don't know if they are structural failures —
they were never given the right objective. V7 tests them all with `ε=0.1` first.

| # | Start | Gene/Seed | V5 result | Why it may not be a failure |
|---|-------|-----------|-----------|----------------------------|
| 1 | endogenous | pax2a | log_spec=1.847 ✅ | V4 winner; used as reference |
| 2 | endogenous | gbx2 | log_spec=0.938 ✅ | Only other viable basin; never got ε=0.1 |
| 3 | endogenous | fgf8a | T=0.09 (simple) ❌ | Never tried ε=0.1; may have real signal |
| 4 | endogenous | en2a | T=0.09 (simple) ❌ | Never tried ε=0.1 |
| 5 | endogenous | otx2b | T=0.08 (simple) ❌ | Never tried ε=0.1 |
| 6 | endogenous | pax5 | T=0.05 (simple) ❌ | Never tried ε=0.1 |
| 7 | random | seed=73 | log_gap=0.972 (V3) ✅ | Best V3 basin; never got two-phase template |
| 8 | random | seed=42 | log_gap=0.251 (V3) ⚠️ | Baseline; ε=0.1 alone was weak |
| 9 | random | seed=108 | log_gap=0.334 (V3) ⚠️ | Never got template |
| 10 | random | seed=256 | log_gap=0.328 (V3) ⚠️ | Never got template |

---

### New LLM Role: Diagnose, Don't Enumerate

**V4/V5 agent role**: "What (start, ε, objective) combination haven't I tried yet?"
→ Leads to exhaustive enumeration; doesn't use trajectory data.

**V7 agent role**: "What does this 40-step trajectory tell me about this basin?"
→ Read per-round T values; classify failure type; decide promising/borderline/structural.

The agent reads trajectory CSVs directly and must answer:
- Is T growing, flat, or oscillating?
- If growing: where is the inflection point? (round 10? round 30?)
- If flat: flat from start (structural) or leveled off after climbing (local optimum)?

The LLM is good at reading trajectory curves and diagnosing patterns.
It is bad at guessing which ε to use from priors. V7 plays to its strengths.

---

### V7 Targets

**Tier 1 (optimization — what ISM maximizes):**

| Metric | V4/V5 best | V7 target |
|--------|-----------|-----------|
| log_specificity | 1.847 | ≥ 2.0 |
| T (absolute expression) | 3.447 | ≥ 1.5 |
| T/B fold-change | 6.3× | ≥ 7.4× |

**Tier 2 (selection — applied after optimization, before wet-lab hand-off):**

| Criterion | Threshold | Rationale |
|-----------|-----------|-----------|
| max_OT (brightest off-target) | < T × 0.5 | No single cell type within 2× of MHB |
| n_bright (off-targets > 1.0) | ≤ 3 | Few spatially confusing signals |
| Hindbrain / midbrain off-target | < 1.0 | Spatially adjacent structures are worst case |

**Selection procedure** (run once optimization loop finishes):
1. Filter experiments: log_specificity > 1.5 AND T > 1.0
2. For each survivor: pull full per-celltype DanioDecima profile at 16hpf
3. Apply Tier 2 criteria; flag any violations
4. Rank survivors by log_specificity; report top 3 with full profiles
5. Hand off to wet lab — include any Tier 2 violations as caveats

If no candidate passes all Tier 2 criteria, report best available with explicit
notes. A sequence with log_spec=2.0 and n_bright=5 is still worth testing — the
wet lab decides the trade-off.

---

## Open Bugs (before running V6/V7)

1. **V6 injection baseline bug**: `_run_motif_injection()` reads the last trajectory row, not the Phase 1 global best. Fix: read Phase 1 best sequence/score explicitly.

2. **two_phase objective crashes silently**: 4 consecutive failures on gbx2 in V5 with no error logged. Likely a code bug in `run_strategy.py` for `two_phase` mode with endogenous starts.

3. **V5 loop stopped at max_experiments=20**: The V5 loop terminated naturally but still has promising unexplored territory (gbx2 basin, new genes). Should relaunch with updated warm start from gbx2 result.

---

---

## Part 5: V7 Post-Mortem and V8 Design

### V7 Complete Results Summary

V7 ran 40 experiments. Best result: **en2a basin, log_spec=1.546, T=2.817** (84% of V4/V5 pax2a record of 1.847).

| # | Exp ID | Start | Gene/Ref | Obj | ε | Steps | log_spec | T | Status | Notes |
|---|--------|-------|----------|-----|---|-------|---------|---|--------|-------|
|1|125221|endogenous|pax2a|log_gap|0.1|40|0.021|0.055|stopped_early|40-step kill|
|2|134606|endogenous|gbx2|log_gap|0.1|40|0.014|0.093|stopped_early|40-step kill|
|3|140430|random|73|log_gap|0.1|40|0.004|0.039|stopped_early|40-step kill|
|4|142255|endogenous|en2a|log_gap|0.1|100|0.637|0.970|**ok**|Basin found|
|5|154456|warm|V4 best|log_gap|0.01|100|0.508|0.740|stopped_early|Wrong basin|
|6|161125|warm|V4 best (repeat)|log_gap|0.01|100|0.508|0.740|stopped_early|Repeat|
|7|162851|warm|en2a r59|log_gap|0.1|100|0.646|0.984|stopped_early|Plateau|
|8|170132|warm|en2a r59|log_gap|0.01|100|0.482|0.681|stopped_early|Stage B|
|9|172556|warm|en2a r59|hybrid_ratio|—|100|**1.546**|**2.817**|**ok**|BREAKTHROUGH A→C|
|10|185055|warm|172556|log_gap|0.01|100|0.266|0.373|stopped_early|Degraded|
|11|191520|warm|172556|log_gap|0.1|100|0.866|1.335|stopped_early|Plateau|
|12|194138|warm|172556|hybrid_ratio|—|100|1.546|2.817|stopped_early|Local optimum|
|13|200755|warm|172556|hybrid_ratio|—|100|1.546|2.817|stopped_early|Repeat|
|14|202514|endogenous|fgf8a|log_gap|0.1|100|0.041|0.090|stopped_early|Structural failure|
|15|205634|endogenous|otx2b|log_gap|0.1|100|0.404|0.583|**ok**|2nd basin found|
|16–33|222004→123427|warm|172556 (bug!)|various|—|100|0.866 or 1.546|—|stopped_early|warm_start_id bug: 18 wasted experiments|
|34|133410|warm|otx2b r95|log_gap|0.1|100|0.400|0.575|stopped_early|Bug fixed: correctly used otx2b|
|35|140637|endogenous|pax5|log_gap|0.1|100|0.033|0.094|stopped_early|Structural failure|
|36|144103|warm|otx2b r95|hybrid_ratio|—|100|0.901|1.618|stopped_early|otx2b peak|
|37|152329|warm|otx2b hybrid|log_gap|0.01|100|0.349|0.486|stopped_early|Degraded|
|38|155855|warm|otx2b hybrid|log_gap|0.01|100|0.349|0.486|stopped_early|Repeat|
|39|163330|random|42|log_gap|0.1|100|0.035|0.201|stopped_early|Structural failure|
|40|(final iteration — 40 experiment budget exhausted)|

---

### V7 Post-Mortem

#### What Worked

- **en2a basin discovered** (iteration 4): A new basin not found in V4/V5. en2a required ε=0.1 to bootstrap; it had been tried with `simple` in V5 and immediately killed. Switching to the correct objective revealed a viable starting point.
- **A→C path produced 1.546** (84% of baseline): The agent skipped the intermediate Stage B result and warm-started directly from en2a Stage A (r59) using hybrid_ratio. This shortcut still produced the V7 best result.
- **otx2b basin discovered** (iteration 15): A second viable basin, peaking at log_spec=0.901 via hybrid_ratio. Demonstrates the V7 screen was finding genuinely new territory.
- **Early stopping relaxation to 100 steps**: Correctly avoided premature kills on full exploitation runs (unlike the 40-step kills that hit pax2a, gbx2, and seed=73 in iterations 1-3).

#### What Failed

1. **warm_start_id bug consumed 18/40 experiments (45% waste)**: `run_experiment.py` always read `best_sequence.fasta` for warm starts, ignoring the `warm_start_id`/`start_gene` field in the strategy JSON. When exp_172556 (hybrid_ratio, log_spec=1.546) became the new global best, experiments 16-33 all claimed to warm from different sequences but actually all warmed from exp_172556. This is the single largest source of wasted compute in V7. Bug is now fixed.

2. **Local optimum loop without detection**: No mechanism existed to detect when the agent returned the same value repeatedly. hybrid_ratio from exp_172556 appeared at least 6 times (iterations 9, 12, 13, and further in the bug window) with identical log_spec=1.546. The system had no circuit breaker.

3. **A→B→C never cleanly executed on en2a**: The correct three-stage path for en2a was:
   - Stage A (ε=0.1): exp_142255 → log_spec=0.637, T=0.970 ✓ done
   - Stage B (ε=0.01): exp_170132 → log_spec=0.482, T=0.681 ✓ done
   - Stage C (hybrid_ratio): warm from exp_170132 → **never run**
   The agent attempted this (exp_200755) but the warm_start_id bug redirected it to exp_172556 (hybrid_ratio) instead of exp_170132 (Stage B). The full A→B→C sequence on en2a remains untested.

4. **40-step early kills for pax2a, gbx2, seed=73** (iterations 1-3): All three were killed at round 40. From V4 data, pax2a requires ε=0.1 and takes 60-70+ rounds to climb above T=0.1. These may not be structural failures — they may simply need more steps than the V7 screening budget allowed.

#### Net Efficiency

- 7 useful experiments out of 40 (18%)
- 18 wasted to the warm_start_id bug
- 3 potentially premature kills (pax2a, gbx2, seed=73)
- 12 unproductive local-optimum probing or redundant runs

---

### V8 Design

#### Goal

Beat log_spec=1.847, T=3.447 (V4/V5 pax2a record). Primary path: en2a A→B→C properly executed with the warm_start_id bug fixed.

Target: **log_spec ≥ 1.9, T ≥ 3.0**.

#### Architecture Changes

1. **Explicit local-optimum detection in program (not left to agent)**: If the same log_specificity value (±0.001) appears 2+ consecutive times from warm starts on the same base sequence, the program marks it EXHAUSTED. The agent is instructed never to propose warm starts from an EXHAUSTED sequence.

2. **warm_start_id is now reliable** (bug fixed in `run_experiment.py`): The agent can reference specific experiment IDs and be confident the run will warm from that exact experiment's output, not from `best_sequence.fasta`.

3. **Screening cutoff raised to 100 steps minimum for endogenous starts**, with checkpoints at [60, 0.05] and [80, 0.15]. The V7 40-step kills on pax2a, gbx2, and seed=73 were likely premature — V4 data shows pax2a doesn't cross T=0.1 until round 60-70.

4. **Priority queue baked into program** (not left to agent to discover):
   - P0: en2a Stage B→C (2 experiments, highest expected value)
   - P1: pax2a and gbx2 re-screens at 100 steps with relaxed checkpoints
   - P2: New endogenous starts (wnt1, her5, drd1a — MHB markers not yet tried)
   - P3: Random seeds beyond {42, 73} if P0-P2 exhaust budget

#### V8 Expected Experiment Sequence

| # | Start | Warm from | Objective | ε | Steps | Expected | Rationale |
|---|-------|-----------|-----------|---|-------|----------|-----------|
|1|warm|exp_20260324_170132|hybrid_ratio|—|100|log_spec ~1.7-2.0|en2a Stage B→C: the key untested path|
|2|endogenous|pax2a|log_gap|0.1|100|log_spec >0.3|Re-screen with relaxed stops [60,0.05][80,0.15]|
|3|endogenous|gbx2|log_gap|0.1|100|log_spec >0.1|Re-screen with relaxed stops [60,0.05][80,0.15]|
|4|warm|Exp 2 result (if T>0.5)|log_gap|0.01|100|sharpened|pax2a Stage B if Exp 2 shows signal|
|5|warm|Exp 4 result|hybrid_ratio|—|100|log_spec >1.5|pax2a Stage C|
|6+|endogenous|wnt1, her5, drd1a|log_gap|0.1|100|varies|New MHB markers, never tried|

The priority is Experiment 1 above all others. If exp_20260324_170132 → hybrid_ratio reaches log_spec ≥ 1.9, V8 succeeds in 1 experiment.

#### Why en2a A→B→C Is the Best Bet

The V4 pax2a result followed exactly this path:
```
Stage A (ε=0.1):   pax2a → T=0.963, log_spec=0.637
Stage B (ε=0.01):  warm  → T=0.549, log_spec=0.508  (specificity sharpened; T dropped)
Stage C (hybrid):  warm  → T=3.447, log_spec=1.847  (T recovered; record set)
```

En2a completed Stage A and Stage B:
```
Stage A (ε=0.1):   en2a → T=0.970, log_spec=0.637   (exp_142255 — nearly identical to pax2a Stage A!)
Stage B (ε=0.01):  warm → T=0.681, log_spec=0.482   (exp_170132 — Stage B result exists)
Stage C (hybrid):  warm from exp_170132 → ???        (NEVER RUN — top priority for V8)
```

The en2a Stage A score (0.637) is essentially identical to pax2a Stage A (0.637). If the basins are structurally similar, Stage C should produce a similar result. The expected range is log_spec=1.5–2.0.

---

## Part 6: V9 Design & Running Log

### Architecture: Two-Phase Pipeline (inspired by CODA, Gosai et al. Nature 2024)

V9 separates basin *discovery* (Phase 1, no LLM) from basin *exploitation* (Phase 2, LLM-guided).
This was motivated by V4-V8 spending most experiments on discovery rather than exploitation.

**Phase 1 — Parallel Screening** (GPU array job, no LLM):
- 20 diversity-checked random seeds (min pairwise Hamming=135bp) + 8 endogenous MHB markers
- Each: ISM 100 steps, log_gap ε=0.1
- Output: `phase1_results.tsv` ranked by log_specificity

**Phase 2 — LLM-Guided Exploitation** (agent loop with Claude):
- Claude reads Phase 1 results → selects top-K basins
- Applies ISM multi-cycle A→C, Simulated Annealing, or Stochastic Hill Climbing
- Strategy JSON now includes `"optimizer"` field: `"ism"`, `"sa"`, or `"stochastic_hc"`

**Phase 3 — Motif Analysis** (deferred):
- STREME on Phase 2 winners → validate TF motifs against literature
- Motif-penalized re-optimization for diversity (CODA's key insight)

### New Optimizers

| Optimizer | How it works | Speed | When to use |
|-----------|-------------|-------|-------------|
| ISM (existing) | Test all 600 single-base edits, pick best | ~160s/round (batched) | Default; rising basins |
| **Simulated Annealing** | Mutate k bases, accept/reject via Metropolis-Hastings | ~50s/step × 32 proposals (batched) | Escape ISM plateaus |
| **Stochastic HC** | Mutate each base with prob p, accept only if improves | ~50s/step × 32 proposals (batched) | Multi-base exploration |

**Batching was critical**: DanioDecima takes ~50s per single prediction (524kb context). Without
batching, SA at 1000 steps = 14 hours. With `predict_activity_batch()` (32 proposals per GPU
forward pass), SA does 32K candidates in ~30 min.

### Phase 1 Results (2026-03-31)

Full results: `docs/auto-design/v9_phase1_results.md`

| Rank | Seed | Source | log_spec | T | Viable? |
|------|------|--------|---------|---|---------|
| 1 | **seed_008** | random | **1.038** | **1.506** | YES |
| 2 | **her5** | endogenous | **0.902** | **1.360** | YES |
| 3 | seed_000 | random | 0.781 | 1.189 | YES |
| 4 | en2a | endogenous | 0.691 | 1.070 | YES |
| 5 | pax2a | endogenous | 0.671 | 1.052 | YES |
| 6 | fgf8a | endogenous | 0.594 | 0.880 | YES |
| ... | (6 more viable) | ... | ... | ... | YES |

**28 seeds screened, 12 viable (43%), 0 structural failures.**

Key findings:
- Random seeds can outperform endogenous (seed_008 > en2a > pax2a)
- her5 (never tried in V4-V8) is rank #2 — strong MHB grammar
- fgf8a was falsely killed at 40 steps in V7; viable at 100 steps
- 100-step ε=0.1 protocol yields zero structural failures

### Phase 2 Experiments (ongoing)

**Phase 2a** (2026-03-31, job 29677718): Exploited seed_008 only.

| Exp | Start | Obj | log_spec | T | Note |
|-----|-------|-----|---------|---|------|
| 125323 | seed_008_r97 | log_gap ε=0.1 | 1.038 | 1.507 | Phase 1 baseline |
| **132652** | exp_125323 | **hybrid_ratio** | **2.052** | **3.452** | **Breakthrough** |
| 150500 | exp_132652 | log_gap ε=0.1 | 1.197 | 1.694 | Re-loosen |
| 160429 | exp_150500 | hybrid_ratio | 2.073 | 3.325 | Cycle 2 |
| 164907 | exp_150500 | hybrid_ratio | 2.073 | 3.325 | Plateau confirmed |

Then got stuck: `already_tried()` dedup didn't distinguish ISM vs SA (same objective+ε = "duplicate").
12/20 iterations wasted on false duplicate rejection. Never reached her5/seed_000/en2a/pax2a.

**Phase 2b** (2026-04-01, job 29746679): Fixed dedup to include optimizer field.
Agent proposed SA on seed_008 plateau. But SA was unbatched → 50s/prediction → 14h runtime → cancelled.

**Phase 2c** (2026-04-01, job 29746962): Batched SA/SHC + dedup fix. **Currently running.**

### Bugs Found & Fixed in V9

| Bug | Impact | Fix |
|-----|--------|-----|
| Phase 1 path mismatch | warm_start_id couldn't find Phase 1 trajectories | Symlinks: `results/.../experiments/seed_*` → `phase1/seed_*/` |
| No `best_sequence.fasta` for V9 | Fallback to random seed 42 on first experiment | Created from seed_008 Phase 1 best |
| `already_tried()` ignores optimizer | SA/ISM with same obj+ε treated as duplicate | Added `optimizer` + specific `warm_start_id` to dedup key |
| SA unbatched = 14h per run | 50s per single DanioDecima prediction | `predict_activity_batch()` — 32 proposals per GPU pass |
| Celltype "MHB" not found | DanioDecima uses "midbrain hindbrain boundary" | Fixed in `phase1_worker.py` |
| 4h SLURM limit insufficient | seed_008 timed out at round 89/100 | Bumped to 6h |
| `module load samtools` missing | Endogenous seeds failed on TSS extraction | Added to SLURM script |

### Open Questions

- Does batched SA actually escape the seed_008 plateau at log_spec=2.073?
- Can her5 (Phase 1 rank #2) match or exceed seed_008 via A→C cycling?
- Is the V8 record (2.184, en2a) beatable from a different basin?
- Should we try SA on the V8 en2a record (2.184) directly?
