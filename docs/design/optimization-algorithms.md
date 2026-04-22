# Optimization Algorithms for CRE Design

**Last updated**: 2026-04-02
**Context**: AutoDesign V9, DanioDecima model (zebrafish single-cell RNA-seq)

---

## Overview

CRE sequence optimization finds a 200bp DNA sequence that maximizes cell-type-specific
expression predicted by DanioDecima. The landscape is high-dimensional (4^200 possible
sequences) and non-convex. We have implemented three optimization strategies, each with
different exploration-exploitation tradeoffs.

## Available Algorithms

### 1. ISM (In Silico Mutagenesis) — Greedy Single-Base

**How it works**: Each round, score all 200 positions × 3 alternative bases = 600 mutations.
Pick the single best edit. Apply it. Repeat.

**Implementation**: `ZebrafishDecimaTools.optimize_sequence()` in `zebrafish_decima_tools.py`

**Performance**:
- ~160s per round on H200 (600 predictions, GPU-batched by gReLu internally)
- 100 rounds = ~1.5h per experiment
- Deterministic given a starting sequence

**Strengths**:
- Proven: V4→V9 all used ISM. Current record log_spec=2.347 (V9 seed_008).
- Reliable: greedy ascent always improves or stays flat (no worsening moves).
- The multi-cycle A→C ratchet (alternating log_gap ε=0.1 and hybrid_ratio) is the
  key innovation that makes ISM competitive — each cycle explores a different slice
  of the landscape and monotonically improves log_spec.

**Weaknesses**:
- Can only reach optima accessible via single-base edit paths (connected by Hamming-1 moves).
- Multi-base interactions (epistasis) are invisible: if 2 bases need to change simultaneously
  to improve, ISM will never find it.
- Plateaus are hard to escape — confirmed in V7 (exp_172556 stuck at 2.073 after 6+ retries).

**When to use**: Default for all Phase 2 exploitation. The A→C ratchet pattern works.

---

### 2. Simulated Annealing (SA) — Stochastic with Temperature

**How it works**: Each step, generate 32 proposals (each mutates k=3 random positions).
Batch-score all 32 in one GPU forward pass. Pick the best proposal. Accept it if it
improves the score; if it worsens, accept with probability exp(-delta/T) where T anneals.

**Implementation**: `ZebrafishDecimaTools.optimize_sequence_sa()` in `zebrafish_decima_tools.py`

**Key parameters**:
- `mutations_per_step`: bases to mutate per proposal (default: 3)
- `proposals_per_step`: batch size for GPU (default: 32)
- `temp_init`: initial temperature (default: 1.0)
- `temp_exponent`: cooling rate, T = T_init / (1 + step^exponent) (default: 0.5)
- `max_iterations`: steps (default: 1000)

**Performance**:
- ~50s per step with batch_size=32 (one GPU forward pass for 32 sequences)
- 1000 steps × 32 proposals = 32,000 candidates in ~14h unbatched → **~30 min batched**
- Total exploration: 32K candidates (comparable to ISM's 60K per 100 rounds)

**Strengths**:
- Tests multi-base mutations (3 positions simultaneously) — can find epistatic improvements
  that ISM misses.
- Temperature schedule allows temporary worsening, potentially escaping local optima that
  ISM's greedy search cannot cross.
- Batch scoring amortizes the ~50s DanioDecima overhead across 32 proposals.

**Weaknesses**:
- Unproven on DanioDecima — no successful completed run yet (V9 Phase 2b was cancelled
  before batching fix; Phase 2c hit target before SA was tried).
- 32 proposals per step is much less thorough than ISM's exhaustive 600 mutations per round.
  SA explores broadly (random multi-base edits) but shallowly per step.
- Metropolis-Hastings acceptance on the *best* of 32 proposals is a hybrid — not pure SA
  (which would evaluate a single proposal). This biases toward exploitation.

**When to use**: After ISM plateau is confirmed (2+ identical log_spec from warm starts).
The hypothesis is that SA can cross ridges that require simultaneous multi-base changes.

**Open question**: Does SA actually help for DanioDecima? The model's 524kb context
window means each prediction is expensive even batched. Needs benchmarking.

---

### 3. Stochastic Hill Climbing (SHC) — Multi-Base Accept-If-Better

**How it works**: Each step, generate 32 proposals (each position mutated independently
with probability p=0.01, so ~2 bases per proposal). Batch-score all 32. Accept the
best proposal only if it improves the score; reject otherwise.

**Implementation**: `ZebrafishDecimaTools.optimize_sequence_stochastic()` in `zebrafish_decima_tools.py`

**Key parameters**:
- `mutation_rate`: per-base probability (default: 0.01 ≈ 2 mutations per 200bp proposal)
- `proposals_per_step`: batch size (default: 32)
- `max_iterations`: steps (default: 1000)

**Performance**: Same as SA (~50s per batched step, 32K total candidates in ~30 min).

**Strengths**:
- Multi-base exploration (like SA) but no worsening moves (like ISM).
- Simpler than SA — no temperature schedule to tune.
- Each step evaluates 32 random multi-base perturbations — broader per-step exploration
  than ISM's single-base exhaustive search, but narrower than SA's temperature-mediated
  acceptance.

**Weaknesses**:
- Same as SA: unproven on DanioDecima, less thorough per-step than ISM.
- Never accepts worsening moves, so it cannot cross true energy barriers. It can only
  find improvements accessible via random multi-base jumps from the current sequence.

**When to use**: Alternative to SA when you want multi-base exploration but don't want
the risk of temperature-mediated worsening.

---

### 4. AdaLead (Evolutionary) — Not Yet Implemented

**How it would work** (from CODA paper, Gosai et al. Nature 2024):
- Maintain a population of 20 sequences.
- Each generation: recombine top sequences (crossover), mutate, select top performers.
- 30 generations, mu=1, recomb_rate=0.1.
- Key advantage: can combine good motifs from different sequences via recombination.

**Why not implemented yet**:
- Population-based methods need batch prediction (now available via `predict_activity_batch`).
- Recombination logic (crossover of two 200bp sequences) needs careful design — which
  crossover points? Random? Motif-aware?
- CODA used AdaLead with the Malinois model (600bp input, fast predictions). DanioDecima's
  524kb context makes each prediction ~50s — even batched, a population of 20 × 30 generations
  = 600 predictions per generation × 30 = 18,000 total, which is ~10h with batch_size=32.

**Implementation plan** (if SA benchmark shows stochastic methods help):
1. Add `optimize_sequence_adalead()` to `zebrafish_decima_tools.py`
2. Population initialization: top-K Phase 1 sequences (diverse starting pool)
3. Crossover: single-point or two-point random crossover
4. Selection: top-N by log_specificity per generation
5. Batch all 20 population members per generation via `predict_activity_batch()`

---

## Comparison: What We Know

### Theoretical Tradeoffs

| Property | ISM | SA | SHC | AdaLead |
|----------|-----|-----|-----|---------|
| Mutations per step | 1 (exhaustive over all 600) | k=3 (random) | ~2 (random) | 1 + crossover |
| Accepts worsening | Never | Yes (temp-dependent) | Never | Via selection pressure |
| Escapes local optima | Only via objective switching (A→C) | Yes (temperature) | Only via lucky multi-base jumps | Yes (recombination) |
| Candidates per experiment | 60,000 (100 rounds × 600) | 32,000 (1000 × 32 batched) | 32,000 | ~18,000 (30 gen × 20 pop × 30 offspring) |
| Wall time per experiment | ~1.5h | ~30 min (batched) | ~30 min (batched) | ~10h (estimate) |
| Proven on DanioDecima? | Yes (V4-V9) | No | No | No |

### Empirical Results (what we have)

| Algorithm | Best result | Basin | How |
|-----------|------------|-------|-----|
| **ISM + A→C ratchet** | **log_spec=2.347** | seed_008 | 3 A→C cycles (V9 Phase 2) |
| ISM + A→C ratchet | 2.184 | en2a | 4 A→C cycles (V8) |
| ISM + A→B→C | 1.847 | pax2a | Single 3-stage pass (V4) |
| SA | — | — | Never completed (cancelled/timed out) |
| SHC | — | — | Never completed |
| AdaLead | — | — | Not implemented |

### CODA Paper Results (Malinois model, human MPRA — different model/organism)

From Gosai et al. Nature 2024:
- FastSeqProp (gradient) > SA > AdaLead by ~0.4-0.6 MinGap units
- All three produced 94% experimental specificity
- FastSeqProp was most consistent; AdaLead had highest diversity
- Key difference: Malinois predictions are ~100× faster than DanioDecima (600bp vs 524kb input)

---

## Benchmark Plan: ISM vs SA Head-to-Head

**Status**: Planned (not yet run)

### Design

Run ISM and SA from the same Phase 1 starting sequences on 2-3 basins:

```
Basin: seed_008 (Phase 1 log_spec=1.038)
  ├── ISM: A→C ratchet × 3 cycles from Phase 1 best     → log_spec = ?
  └── SA:  1000 steps × 32 proposals from Phase 1 best   → log_spec = ?

Basin: her5 (Phase 1 log_spec=0.902)
  ├── ISM: A→C ratchet × 3 cycles from Phase 1 best     → log_spec = ?
  └── SA:  1000 steps × 32 proposals from Phase 1 best   → log_spec = ?
```

Also test SA as a plateau-escape mechanism:
```
Basin: seed_008 ISM plateau (log_spec=2.073)
  └── SA:  1000 steps × 32 proposals from plateau seq    → log_spec = ? (beats 2.073?)
```

### What would "SA helps" look like?

- SA from Phase 1 reaches higher log_spec than ISM (first A step) from same start
- SA from ISM plateau exceeds the plateau value (escape confirmed)
- Either result would justify adding SA to the LLM's Phase 2 strategy set

### What would "SA doesn't help" look like?

- SA from Phase 1 reaches lower log_spec than ISM's first A step
- SA from ISM plateau stays at or below plateau value
- This would mean DanioDecima's landscape is smooth enough that ISM's exhaustive
  single-base search outperforms SA's random multi-base exploration — i.e., epistatic
  effects are weak in this model.

---

## Integration Strategy

**Current** (V9): ISM only for exploitation. SA/SHC available but unused.

**After benchmark** (if SA helps):
1. Add `"optimizer"` field to V10 program file as an adaptive choice
2. LLM uses ISM for rising basins, switches to SA when plateau detected
3. Decision tree: ISM A→C ratchet → plateau? → SA from plateau → improved? → back to ISM A→C

**After benchmark** (if SA doesn't help):
1. Keep ISM as sole optimizer
2. Document negative result for paper (Methods: "We tested SA and SHC...")
3. Focus on Phase 3 motif diversification instead

---

## Key Performance Insight: Batching is Mandatory

DanioDecima takes ~50s per single sequence prediction (524kb genomic context, full model
forward pass). Without batching:
- ISM: 100 rounds × 600 predictions × 0.27s each = 1.5h (internally batched by gReLu)
- SA: 1000 steps × 1 prediction × 50s each = 14h (unacceptable)

With `predict_activity_batch()`:
- SA: 1000 steps × 1 batch of 32 × ~50s per batch = ~14h/32 ≈ 30 min

**Rule**: Never call `predict_activity()` in a loop for SA/SHC. Always use
`predict_activity_batch()` with proposals_per_step ≥ 16.

---

## References

- Gosai, S.J. et al. "Machine-guided design of cell-type-targeting cis-regulatory elements."
  Nature 634, 1211-1220 (2024). — CODA pipeline: FastSeqProp, SA, AdaLead comparison.
- Sinai, S. et al. "AdaLead: A simple and robust adaptive greedy search algorithm for
  sequence design." arXiv:2010.02141 (2020). — AdaLead algorithm.
