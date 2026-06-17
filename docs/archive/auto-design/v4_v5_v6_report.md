# AutoDesign V4 / V5 / V6 — Comprehensive Report

**Target**: Synthetic 200bp MHB promoter @ 16hpf, zebrafish
**Model**: DanioDecima (single-cell RNA-seq–trained sequence model)
**Task**: Maximize target-cell specificity for lightsheet imaging
**Date**: 2026-03-24

---

## Quick Reference: Results Summary

| Version | Best result | log_specificity | T | B | T/B | How |
|---------|-------------|-----------------|---|---|-----|-----|
| ISM baseline (pre-V4) | seed=42, log_gap ε=0.01, 100 steps | — | 1.68 | — | 3.82× | Single hand-tuned run |
| **V4** | pax2a→ε=0.1→ε=0.01→hybrid_ratio | **1.847** | 3.447 | 1.600 | **6.3×** | 8 experiments (LLM loop) |
| **V5** | gbx2 endogenous (only new basin) | **0.938** best new; warm plateau = 1.847 | 2.18 | 1.25 | 2.6× | 27 experiments |
| **V6** | warm + motif injection (1 experiment) | **1.839** (no improvement yet) | 3.27 | 1.43 | 6.3× | Phase 2 = 1.78, Phase 1 best kept |

**Current best sequence**: V4 exp_20260323_132413 (log_specificity=1.847, T=3.447, T/B=6.3×)

---

## Background: V1–V3 (Brief)

| Run | What was done | Best log_gap | Key learning |
|-----|---------------|-------------|--------------|
| V1 | Single seed (137), `min_gap` objective, 45 steps | 0.288 | Too few steps; wrong objective |
| V2 | 16 agents, all converged to seed=314, ε=0.01 | 0.339 | LLM always converges to same strategy when reasoning blind |
| V3 | 8 seeds (flock-diversified), all `log_gap` ε=0.1, 100 steps | 0.972 (seed=73) | **4× spread from seed alone** > spread across objectives |

**Key V1–V3 lessons** (carried into V4):
1. **Seed basin dominates**: same objective, different seeds = 4× quality spread; larger than any objective difference
2. **ε=0.01 >> ε=0.1**: seed=42 went from 0.251 (ε=0.1, V3) to 1.324 (ε=0.01, baseline) — **5× ε effect**
3. **LLM cannot self-diversify**: agents always rationalize the same "safe" answer; must override externally
4. **100 steps necessary**: 35 steps insufficient; ISM plateau typically at round 70–80

---

## V4: Finding the Basin (8 experiments, loop ran 26 iters total)

### What V4 changed from V3
- **LLM observes prior results**: agent reads `results.tsv` before each proposal → can reason from data rather than guessing blind
- **Endogenous starts enabled**: TSS region of known MHB markers as biologically primed seeds
- **Three infrastructure bugs fixed** (silent failures in earlier runs):
  1. `samtools` not in PATH on GPU nodes → used full path
  2. Failed experiments not logged → duplicates re-proposed endlessly
  3. Wrong RNG: `random.Random(seed)` ≠ grelu's `generate_random_sequences()` → 10× lower starting T

### Infrastructure bug impact
Experiments 1–4 were all killed by early stopping due to low T caused by the wrong RNG:

| Exp | Start | ε | log_gap@stop | T | What happened |
|-----|-------|---|-------------|---|---------------|
| 1 | random seed=73 | 0.01 | 0.090 | 0.049 | Wrong RNG + T-based early stop |
| 2 | random seed=42 | 0.01 | 0.161 | 0.040 | Same |
| 3 | random seed=42 (grelu fix) | 0.01 | 0.230 | 0.084 | Fixed RNG, but T-check still killed it |
| 4 | endogenous pax2a | 0.01 | 0.450 | 0.053 | samtools fixed; T-check still killed (T low at ε=0.01) |

**Key insight from exp 4**: With ε=0.01, ISM aggressively suppresses background (B drops quickly) but T stays low at first, because the strong specificity penalty also penalizes absolute brightness. T-based checkpoints killed runs that were actually making progress on log_gap.

**Fix**: Changed early stopping to check `log_gap` improvement, not absolute T.

### Successful experiments (5–8)

| Exp | Start | Obj | ε | log_gap | log_specificity | T | T/B | What happened |
|-----|-------|-----|---|---------|-----------------|---|-----|---------------|
| 5 | endogenous pax2a | log_gap | **0.1** | 1.025 | — | 0.963 | 2.79× | First full run; loose ε lets T climb |
| 6 | warm (→pax2a ε=0.1) | log_gap | **0.01** | 1.117 | — | 0.549 | 3.05× | Sharpen specificity, T drops |
| 7 | warm (→ε=0.01) | log_gap | **0.1** | 1.065 | — | 0.889 | 2.90× | Re-loosen to recover T |
| **8** | warm (→ε=0.01) | **hybrid_ratio** | 0.01 | 0.824 | **1.847** | **3.265** | **6.3×** | **Jumps T to 3.27; specificity excellent** |

### Why pax2a worked and random seeds didn't
The 200bp TSS window around pax2a encodes functional MHB regulatory grammar:
- T starts at ~0.04 for random seeds vs ~0.08–0.1 for pax2a
- More importantly, pax2a TSS already contains TF binding sites for MHB-expressed TFs
- DanioDecima recognizes this — the sequence is already "in the right neighborhood" of regulatory space
- ISM can make incremental improvements because intermediate sequences are biologically feasible

### The two-phase ε strategy (agent discovered autonomously)
The agent invented this without being prompted:
```
pax2a endogenous + ε=0.1  → log_gap=1.025, T=0.963  (loose: find the basin, allow T to grow)
         ↓ warm start
ε=0.01                     → log_gap=1.117, T=0.549  (tight: sharpen specificity, T drops)
         ↓ warm start
hybrid_ratio               → log_gap=0.824, log_spec=1.847, T=3.27  (expression recovery)
```

**Why this works**: ε controls the "gravity" toward high specificity vs. high expression.
- ε=0.1: `log(T+0.1) - log(B+0.1)` — large ε "floors" both T and B, so small absolute differences matter less. Allows T to grow.
- ε=0.01: `log(T+0.01) - log(B+0.01)` — tiny ε means the log-ratio is very sensitive to small B values. Forces maximum separation but suppresses absolute brightness.
- hybrid_ratio: combines ratio penalty with absolute expression term — recovers T while maintaining the specificity basin.

### V4 metric note: log_gap vs log_specificity
V4 used **log_gap** (`log(T+ε) - log(B+ε)`) as both objective and metric. This is a double-log (T and B are already log-normalized) with no physical interpretation. The numbers in the V4 log_gap column are not directly comparable across ε values. The corrected metric `log_specificity = T - B` was computed post-hoc and shows exp_132413 at **1.847** (= fold-change of 6.3×).

---

## V5: Exploring the Basin (27 experiments, loop maxed at 20 iters)

### What V5 changed from V4

**Three things changed**:

| Change | V4 | V5 | Why |
|--------|----|----|-----|
| Primary metric | `log_gap = log(T+ε) - log(B+ε)` | `log_specificity = T - B` | Double-log has no physical meaning; T-B is true log count fold-change |
| Recommended objective | `log_gap` | `simple` (= T - B directly) | `simple` objective = evaluation metric → aligned optimization |
| Early stopping | Absolute log_gap thresholds `[[20,-0.5],[40,0.0]]` | Improvement-from-start thresholds `[[20,0.05],[40,0.15]]` | Absolute thresholds are confounded by ε; improvement-based is ε-independent |

The metric and objective correction is important: V4's `log_gap` objective was computing `log(log(1+count))` — the DanioDecima output is already log-normalized. The `simple` objective (`T - B`) directly maximizes the physically meaningful quantity.

### What the agent tried in V5

**Phase 1: Warm + simple (7 experiments) → local optimum confirmed**

The agent's first move: try `simple` objective on the V4 best sequence.

| Experiment | Hypothesis | Result |
|------------|-----------|--------|
| warm + simple (×7) | Direct objective = metric should push past 1.84 | **1.8386 every time** — exact same result |

This confirmed the V4 best is a **local optimum for the `simple` objective**. ISM cannot escape by changing only the objective, because the problem is the landscape, not the objective formulation. The agent correctly updated its reasoning after iteration 4: "The warm start is exhausted. Basin diversity is the key variable."

**Phase 2: Endogenous starts**

| Exp | Gene | Objective | ε | log_specificity | T | Status | Why tried |
|-----|------|-----------|---|-----------------|---|--------|-----------|
| en2a | en2a | simple | 0.01 | 0.040 | 0.091 | stopped_early | MHB marker; core engrailed2a gene |
| **gbx2** | **gbx2** | **simple** | **0.01** | **0.938** | **2.18** | **ok** | Hindbrain MHB boundary gene; complementary to pax2a |
| gbx2 | gbx2 | log_gap | 0.01 | 0.011 | 0.082 | stopped_early | Try tighter ε on gbx2 basin |
| gbx2 | gbx2 | hybrid_ratio | 0.01 | 0.938 | 2.18 | ok | Same result — basin plateau |
| gbx2 | gbx2 | log_gap | 0.1 | 0.014 | 0.093 | stopped_early | Looser ε on gbx2 |
| gbx2×4 | gbx2 | **two_phase** | 0.01 | — | — | **FAILED** | Two-phase objective |
| pax2a | pax2a | simple | 0.01 | 0.010 | 0.058 | stopped_early | pax2a with correct objective |
| otx2b | otx2b | simple | 0.01 | 0.021 | 0.079 | stopped_early | Anterior MHB boundary |
| pax5 | pax5 | simple | 0.01 | 0.008 | 0.052 | stopped_early | MHB marker |
| fgf8a | fgf8a | simple | 0.01 | 0.041 | 0.090 | stopped_early | MHB organizer |

**Phase 3: Warm starts with different objectives**

| Exp | Objective | ε | log_specificity | T | Status |
|-----|-----------|---|-----------------|---|--------|
| warm + log_gap | 0.01 | 0.508 | 0.740 | stopped_early | ε=0.01 degrades the warm sequence |
| warm + log_gap | 0.1 | 1.058 | 1.601 | stopped_early | Moderate — doesn't beat plateau |
| warm + log_gap | 0.1 | 1.058 | 1.601 | stopped_early | Same |
| warm + hybrid_ratio | 0.01 | 1.847 | 3.447 | stopped_early | No improvement on warm |
| warm + log_gap | 0.05 | 0.824 | 1.213 | stopped_early | Intermediate ε, worse |

**Phase 4: Random seeds**

| Seed | Objective | log_specificity | T | Status |
|------|-----------|-----------------|---|--------|
| 73 | simple | 0.005 | 0.041 | stopped_early |
| 137 | simple | 0.031 | 0.129 | stopped_early |

Random seeds with `simple` produce very low starting T — ISM never gets traction.

### V5 key findings

1. **The local optimum is objective-independent**: warm+simple, warm+hybrid_ratio, warm+log_gap all converge to the same plateau (1.847). The problem is the **sequence landscape**, not the objective function.

2. **gbx2 is the only new basin found**: T=2.18 is real signal (not stopped_early), but log_specificity=0.938 is only 50% of the V4 best. gbx2 represents a different regulatory grammar (hindbrain-side of MHB) that DanioDecima recognizes.

3. **Endogenous starts are bimodal**: either the gene's TSS contains strong MHB grammar (pax2a at V4, gbx2 modestly here) or it doesn't (en2a, otx2b, pax5, fgf8a all stopped_early). pax2a is special — not all MHB markers work equally.

4. **two_phase objective keeps failing**: 4 failures in a row for gbx2+two_phase. This is a likely code bug (not investigated yet — see [Debug: two_phase failures](#debug-two_phase-failures)).

5. **Random seeds + simple → immediate failure**: without a functional regulatory grammar in the starting sequence, T stays at ~0.04–0.09 and the early-stop improvement threshold kills the run.

6. **Agent reasoning quality**: The agent correctly diagnosed the warm-start plateau early and switched to basin exploration. However, once it exhausted endogenous starts, it looped back to warm variations and random seeds — understandable given the program constraints, but all returned to the same plateau or failed.

### Why didn't V5 beat V4?

The fundamental problem: **ISM is a greedy single-base optimizer, and 1.847 is a local optimum in this landscape**. ISM cannot insert functional TF binding motifs — installing an 8–12bp binding site requires multiple simultaneous changes where each intermediate looks worse. V5's `simple` objective is more principled than V4's `log_gap`, but the landscape itself is the barrier.

---

## V6: Two-Phase ISM + Motif Injection (1 experiment)

### What V6 changes from V5

V6 adds a motif injection step between two ISM phases:

```
Phase 1 ISM (up to 50 rounds)
    → plateau detection (spread < 0.02 over last 15 rounds)
    → if plateau: score ~80 injection candidates
        - Extract 12bp windows from pax2a, fgf8a, gbx2 TSS
        - Inject at "frozen positions" (positions ISM never edited in Phase 1)
        - Score each with DanioDecima forward pass
        - Take best candidate (even if it looks worse than Phase 1 peak!)
Phase 2 ISM (50 rounds from injected sequence)
    → keep global best (max of Phase 1 best and Phase 2 best)
```

**Rationale**: ISM cannot insert motifs one base at a time because the intermediate sequences are suboptimal. A direct 12bp injection creates a "jump" in sequence space that ISM can then refine. The frozen positions are ideal injection sites because ISM already determined it can't improve those positions individually — injecting there risks less disruption to the already-optimized regions.

### V6 experiment 1: warm + pax2a/fgf8a injection

| Phase | log_specificity | T | B | Status |
|-------|-----------------|---|---|--------|
| Phase 1 best | **1.8386** | 3.265 | 1.427 | Plateau at ~round 15 |
| Best injection candidate | 0.4446 | — | — | fgf8a@90 (Δ=+0.22 vs injection baseline) |
| Phase 2 final | 1.7767 | — | — | Converged slightly below Phase 1 |
| **Reported final** | **1.8386** | 3.265 | 1.427 | Code correctly kept Phase 1 best |

### What the V6 log actually shows

```
[v6] Phase 1 PLATEAU: last 15 rounds spread=0.0079 < 0.02
[motif_inject] 12 frozen positions from trajectory
[motif_inject] Base sequence: T=0.6981  B=0.4729  spec=0.2251   ← BUG (see below)
[motif_inject] Top candidate: fgf8a@90  spec=0.4446  Δ=+0.2195
[v6] Injection: spec=0.4446  (Phase 1 best: 1.8386  Δ=-1.3940)
[v6] Phase 2 starting from Phase 1 best
[v6] Phase 2 round=3  spec=0.9434  Δ=+0.5159
[v6] Phase 2 round=8  spec=1.5781  Δ=+1.1506
```

Phase 2 **did escape to a new region** — it climbed from 0.44 → 0.94 → 1.58 in 8 rounds. This is genuine landscape exploration, not noise. However, Phase 2 ultimately converged at 1.7767 — 0.06 below the Phase 1 best.

### Bug identified: wrong baseline for motif scoring

The injection log says `Base sequence: spec=0.2251` but Phase 1 best is `1.8386`. This discrepancy is because `_read_trajectory_last()` returns the last row of the Phase 1 CSV — which is the oscillating sequence at the plateau (e.g., the C→T oscillation at position 15 gives alternating T values). The base sequence for scoring was the plateau oscillation endpoint, not the Phase 1 global best.

**Impact**: the injection scored candidates against the wrong sequence. The frozen positions were identified correctly (from the full trajectory), but the injection delta (Δ=+0.22) was relative to the wrong baseline sequence. The actual best injection, measured from the true Phase 1 best (1.8386), was Δ=−1.39 — a huge decrease. This is why the code fell back to Phase 1 best before starting Phase 2.

### What this means for V6

The motif injection strategy is not yet broken — but the first experiment tested it in the hardest possible case: starting from the already-optimized V4/V5 best. The 12 "frozen positions" on a sequence optimized over 100 rounds are probably already near-optimal. Better candidates for V6:

- **Start from gbx2 basin** (log_spec=0.938): fewer rounds of ISM → more frozen positions → more injection opportunity → ISM has more room to improve after injection
- **Try more injection donor genes**: otx2b (anterior boundary, may reduce background), en2a, or motifs from the gbx2 trajectory itself
- **More candidates**: increase `inject_n_candidates` from 80 to 200+ to cover more of the frozen-position × window space

---

## Cross-Version Analysis: Why Did Choices Change?

### Metric evolution: log_gap → log_specificity

| Version | Metric | Problem |
|---------|--------|---------|
| V1–V4 | `log_gap = log(T+ε) - log(B+ε)` | DanioDecima outputs log(1+count), so log_gap = log(log(1+count)) — a double-log with no physical meaning; ε-biased (different ε → non-comparable scores) |
| V5–V6 | `log_specificity = T - B` | T and B are log-normalized; their difference is the log count fold-change. Directly interpretable: log_spec=1.84 means 6.3× more counts in target than background. ε-free. |

The V4 loop used `log_gap` as both objective and metric. When we computed `T - B` post-hoc, we got the same ranking (exp_132413 was still best) but the absolute values changed: V4's log_gap=0.824 became log_specificity=1.847.

### Objective evolution: log_gap → simple

Same reasoning as the metric change. V5 switched to `simple` (= T - B directly) because:
- Objective should match the evaluation metric
- `log_gap` ε=0.01 was arguably "cheating" — it heavily penalizes small B values, giving a signal that doesn't match what we actually want (contrast ratio)
- `simple` has no hyperparameter to tune

**Result**: `simple` gives identical results to warm+log_gap at the plateau. This confirms the local optimum is objective-independent — it's not that `simple` is worse, it's that the landscape is flat there for all gradients.

### Early stopping evolution

| Version | Stopping criterion | Problem fixed |
|---------|--------------------|---------------|
| V4 early | Absolute T check: T < 0.1 at round 20 | Killed log_gap ε=0.01 runs where T stays low while log_gap climbs (experiments 1–4 all killed) |
| V4 late | Absolute log_gap check: log_gap < -0.5@20, < 0.0@40 | Still confounded by ε value |
| V5 | Improvement from start: `delta_log_spec < 0.05@20, < 0.15@40` | ε-independent; kills only runs with no improvement |

### Strategy evolution: random seeds → endogenous → warm → injection

```
V1–V3: Random seeds           [4× basin variance; best luck-dependent]
    ↓ realized: biology-primed starts should help
V4: Endogenous pax2a          [TSS contains active regulatory grammar → better starts]
    ↓ pax2a won; discovered two-phase ε strategy
V5: Warm + other objectives   [tries to escape plateau via objective change → doesn't work]
    → gbx2 endogenous          [new basin found, 50% below plateau]
    ↓ confirmed: local optimum is objective-independent
V6: Motif injection           [escapes local optimum via multi-base "jump" + ISM refinement]
```

The progression reflects a deepening understanding of **why ISM gets stuck**:
- V3: thought it was seed choice
- V4: thought it was objective choice + ε tuning
- V5: confirmed it's landscape topology (local optima) — objective changes don't help
- V6: addressing landscape topology directly via guided sequence-space jumps

---

## Open Questions / Debugging

### Debug: two_phase failures (V5, 4× in a row)

The `two_phase` objective failed 4 consecutive times on gbx2+simple. No error logged in results.tsv (status=`failed`, all metric columns empty). This is a code bug — the run crashed before logging results.

**Likely cause**: `two_phase` objective mode in `run_strategy.py` may not handle the endogenous start sequence correctly, or has an incompatibility with the new `log_specificity` metric reporting. **Should investigate** before running two_phase again.

### Debug: motif injection baseline mismatch

In `run_experiment_v6.py`, `_run_motif_injection()` reads the injection baseline via `_read_trajectory_last()`. This returns the **last CSV row**, not the global best. At plateau, the last row is an oscillating value (not the best). Should read `_read_trajectory_best()` instead.

**Fix**: change `_run_motif_injection()` to pass the global best sequence/score from Phase 1, not the last row.

### Open: Can V6 beat 1.847?

The first V6 experiment showed Phase 2 could climb rapidly from 0.44 → 1.58 in 8 rounds — genuine new-region exploration. But it converged at 1.78. This is encouraging but not conclusive. Key experiments:

1. **V6 from gbx2 basin**: start from gbx2 endogenous (1.0 log_spec), inject pax2a grammar, Phase 2 from there
2. **More candidates**: 200 candidates instead of 80 — larger search over frozen positions × window size
3. **Fix baseline bug** first, then re-run warm injection

### Open: Why does pax2a work but not en2a, otx2b, pax5, fgf8a?

All five are bona fide MHB markers. pax2a TSS window produced T~0.1 and climbed to 3.27. The others all stopped_early at T~0.04–0.09. Possible explanations:
- pax2a is expressed earlier (before 16hpf) → stronger cis-regulatory signal in TSS
- The 200bp TSS window for pax2a happens to cover a strong enhancer; others may have their regulatory elements further upstream
- DanioDecima's training data representation differs across these genes

---

## Numeric Summary Table

### All experiments across V4, V5, V6

| Version | Start | Objective | ε | log_specificity | T | B | T/B | Status |
|---------|-------|-----------|---|-----------------|---|---|-----|--------|
| V4 | random seed=73 | log_gap | 0.01 | — | 0.049 | — | 1.10× | stopped_early |
| V4 | random seed=42 | log_gap | 0.01 | — | 0.040 | — | 1.17× | stopped_early |
| V4 | random seed=42 (grelu) | log_gap | 0.01 | — | 0.084 | — | 1.26× | stopped_early |
| V4 | endogenous pax2a | log_gap | 0.01 | — | 0.053 | — | 1.57× | stopped_early |
| V4 | endogenous pax2a | log_gap | 0.1 | — | 0.963 | 0.339 | 2.79× | ok |
| V4 | warm (→pax2a) | log_gap | 0.01 | — | 0.549 | 0.173 | 3.05× | ok |
| V4 | warm | log_gap | 0.1 | — | 0.889 | 0.300 | 2.90× | ok |
| **V4** | **warm** | **hybrid_ratio** | **0.01** | **1.847** | **3.447** | **1.600** | **6.3×** | **ok** |
| V5 | warm×7 | simple | 0.01 | 1.8386–1.8465 | 3.27–3.45 | 1.43–1.60 | 6.3× | plateau |
| V5 | endogenous en2a | simple | 0.01 | 0.040 | 0.091 | 0.050 | 1.04× | stopped_early |
| **V5** | **endogenous gbx2** | **simple** | **0.01** | **0.938** | **2.18** | **1.25** | **2.6×** | **ok** |
| V5 | endogenous gbx2 | log_gap | 0.01 | 0.011 | 0.082 | 0.071 | 1.01× | stopped_early |
| V5 | endogenous gbx2 | hybrid_ratio | 0.01 | 0.938 | 2.18 | 1.25 | 2.6× | ok |
| V5 | endogenous gbx2 | log_gap | 0.1 | 0.014 | 0.093 | 0.079 | 1.01× | stopped_early |
| V5 | endogenous gbx2×4 | two_phase | 0.01 | — | — | — | — | **FAILED** |
| V5 | endogenous pax2a | simple | 0.01 | 0.010 | 0.058 | 0.048 | 1.01× | stopped_early |
| V5 | endogenous otx2b | simple | 0.01 | 0.021 | 0.079 | 0.058 | 1.02× | stopped_early |
| V5 | endogenous pax5 | simple | 0.01 | 0.008 | 0.052 | 0.044 | 1.01× | stopped_early |
| V5 | endogenous fgf8a | simple | 0.01 | 0.041 | 0.090 | 0.049 | 1.04× | stopped_early |
| V5 | warm + log_gap | 0.01 | 0.508 | 0.740 | 0.231 | 1.66× | stopped_early | |
| V5 | warm + log_gap | 0.1 | 1.058 | 1.601 | 0.543 | 2.88× | stopped_early | |
| V5 | warm + hybrid_ratio | 0.01 | 1.847 | 3.447 | 1.600 | 6.3× | stopped_early | |
| V5 | warm + log_gap | 0.05 | 0.824 | 1.213 | 0.389 | 2.28× | stopped_early | |
| V5 | random seed=73 | simple | 0.01 | 0.005 | 0.041 | 0.037 | 1.00× | stopped_early |
| V5 | random seed=137 | simple | 0.01 | 0.031 | 0.129 | 0.098 | 1.03× | stopped_early |
| V6 | warm + inject [pax2a, fgf8a] | simple | 0.01 | **1.839** | 3.265 | 1.427 | 6.3× | plateau (no improvement) |

---

## Next Steps

**Immediate (fix bugs first):**
1. Fix `_read_trajectory_last()` → `_read_trajectory_best()` in `run_experiment_v6.py` injection baseline
2. Investigate `two_phase` failures (4× on gbx2 — likely a code crash before logging)

**V6 experiments to run:**
1. warm + inject [pax2a, fgf8a, gbx2] with bug fix
2. endogenous gbx2 + inject [pax2a, en2a] — new basin with injection
3. warm + inject [en2a, otx2b, pax5] — unexplored donor genes
4. warm + inject, `inject_n_candidates=200` — broader search

**Alternative directions:**
- Gradient-based optimization (FastSeqProp) from gbx2 basin → has shown ~70% of ISM on adaxial, may complement ISM
- Warm from gbx2 result (update best_sequence.fasta to the gbx2 sequence) → different ISM landscape

---

*Report generated: 2026-03-24*
