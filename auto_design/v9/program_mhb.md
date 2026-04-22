# AutoDesign V9 Program: MHB @ 16hpf

**Target**: Pareto front of (simple-gap, target activity T)
**Record to beat**: log_spec=2.184, T=3.783 (V8, en2a basin, exp_20260326_103653)
**Budget**: 20 Phase 2 experiments maximum
**Model**: DanioDecima, 200bp synthetic sequence at MHB locus

---

## Architecture

V9 uses a two-phase pipeline:

- **Phase 1** (already completed before you start): Parallel ISM screening of 28 seeds
  (20 diverse random + 8 endogenous MHB marker genes), each run for 100 steps with
  log_gap ε=0.1. Results are in the Phase 1 Screening Results table above.

- **Phase 2** (your job): Select top-K basins from Phase 1 and exploit them using
  multi-strategy optimization. You have ISM, Simulated Annealing, and Stochastic
  Hill Climbing available.

---

## Section 1: Reading Phase 1 Results

The Phase 1 table shows all seeds ranked by log_specificity. Your first task is to
classify each seed:

| T at round 100 | Classification | Action |
|-----------------|---------------|--------|
| T > 0.5 | **Viable basin** | Advance to Phase 2 exploitation |
| 0.1 < T < 0.5 | **Marginal** | Consider if no viable basins exist |
| T < 0.1 | **Structural failure** | Do not retry |

Select the top 3-5 viable basins for exploitation.

---

## Section 2: Phase 2 Exploitation Strategies

For each selected basin, apply one of these strategies. Start with ISM multi-cycle
(the V8-proven pattern) and use SA/SHC if ISM plateaus.

### Strategy A: Multi-cycle A→C Ratchet (ISM, proven in V8)

Alternate log_gap ε=0.1 and hybrid_ratio. Each cycle pushes log_spec higher.

```json
{"start_type": "warm", "warm_start_id": "<phase1_seed_id>",
 "objective_mode": "log_gap", "epsilon": 0.1, "n_steps": 100,
 "optimizer": "ism"}
```
Then:
```json
{"start_type": "warm", "warm_start_id": "<previous_exp_id>",
 "objective_mode": "hybrid_ratio", "epsilon": null, "n_steps": 100,
 "optimizer": "ism"}
```
Repeat until 2+ consecutive cycles return within ±0.001.

### Strategy B: Simulated Annealing (escape local optima)

Use when ISM plateaus (2+ identical returns). SA allows temporary worsening to
escape ridges that ISM's greedy single-base edits cannot cross.

```json
{"start_type": "warm", "warm_start_id": "<plateaued_exp_id>",
 "objective_mode": "log_gap", "epsilon": 0.1, "n_steps": 1000,
 "optimizer": "sa", "mutations_per_step": 3,
 "temp_init": 1.0, "temp_exponent": 0.5}
```

SA runs 1000 steps but each step is ~60× cheaper than an ISM round (1 prediction
vs 600), so wall time is comparable to 15-20 ISM rounds.

### Strategy C: Stochastic Hill Climbing (multi-base exploration)

Use when you suspect the basin has multi-base improvements that ISM misses
(ISM only tests single-base edits). SHC mutates ~2 bases simultaneously.

```json
{"start_type": "warm", "warm_start_id": "<exp_id>",
 "objective_mode": "log_gap", "epsilon": 0.1, "n_steps": 1000,
 "optimizer": "stochastic_hc", "mutation_rate": 0.01}
```

### When to use which:

| Situation | Strategy |
|-----------|----------|
| Basin is rising (Phase 1 T still climbing at round 100) | A (ISM multi-cycle) |
| ISM plateaued (2+ identical log_spec from warm starts) | B (SA) |
| ISM stuck but SA didn't help | C (SHC with higher mutation_rate=0.02) |
| Need to sharpen specificity after T recovery | A (log_gap ε=0.01 step) |

---

## Section 3: Hard Rules

**Local optimum rule** (most important):
If a warm start returns log_spec within ±0.001 of the sequence it warmed from,
mark it EXHAUSTED. Do not propose another warm start from it. Switch to SA or SHC,
or move to the next basin.

**No re-screening structural failures**:
Seeds with T < 0.1 at round 100 in Phase 1 are structural failures. Do not retry.

**warm_start_id must be exact**:
Always specify warm_start_id as the full experiment ID or Phase 1 seed ID.
Example: `"warm_start_id": "seed_003"` or `"warm_start_id": "exp_20260327_143000"`.

**Objective constraint for SA/SHC**:
SA and Stochastic HC only support log_gap, simple, and hybrid_ratio objectives.
Do not use bent_min_gap or min_gap with these optimizers.

---

## Section 4: Strategy Selection Logic

Follow this decision tree for each basin:

1. **First experiment**: warm from Phase 1 best → ISM log_gap ε=0.1, 100 steps
2. **If T > 1.0**: apply hybrid_ratio (Stage C) → check if log_spec > 1.5
3. **If log_spec > 1.5**: continue A→C cycling until ±0.001 plateau
4. **If plateau reached**: try SA (1000 steps, mutations_per_step=3)
5. **If SA improves**: return to step 1 from SA's best
6. **If SA doesn't improve**: try SHC (1000 steps, mutation_rate=0.02)
7. **If nothing helps**: mark basin EXHAUSTED, move to next basin

---

## Section 5: Stopping Criteria

**Success**: log_spec ≥ 2.2 AND T ≥ 3.5 (exceeds V8 record)

**Abandon basin**: 2+ consecutive identical log_spec from warm starts (±0.001)

**Experiment budget**: 20 experiments max across all basins

**After budget exhaustion**: report top-3 sequences with full trajectory references
for Tier 2 per-celltype profiling.
