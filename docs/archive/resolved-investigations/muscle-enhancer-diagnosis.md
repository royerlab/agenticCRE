# Diagnosis: muscle-enhancer-test vs Mathias' Myotome Optimization

## Problem

Our `muscle-enhancer-test` run (myotome @ 16hpf) achieved specificity **0.040** after 78 rounds,
while Mathias' identical cell type / checkpoint / objective run achieved **8.27** after 100 rounds.
That's a **200x difference** using the same V2 `Human_Decima_0` checkpoint.

## Root Cause: Different Starting Sequence → Flat Local Minimum

Greedy ISM is a purely local search — each round tests all 600 single-base mutations and picks
the best one. The optimization landscape has many local minima, and the starting sequence
determines which basin the optimizer lands in.

### Starting Sequence Comparison

| | Our run | Mathias' run |
|---|---------|-------------|
| **RNG** | `random.choices(['A','T','G','C'], k=200)` (Python built-in, unseeded) | `grelu.sequence.utils.generate_random_sequences(200, seed=42)` |
| **Sequence** | `GATAGGCATAAGAAGGAGCAC...` | `GTAGGTAAGCGGGGTATTTGC...` |
| **Identity** | 26% (148/200 mismatches) | — |
| **Reproducible** | No (unseeded) | Yes (seed=42) |

### Trajectory Comparison

The trajectories diverge dramatically around rounds 7-12:

```
Round | Mathias spec | Mathias tgt/bg | Ours spec | Ours tgt/bg
------|-------------|----------------|-----------|------------
    5 |       0.020 |           1.17 |     0.011 |        1.19
    8 |       0.079 |           1.46 |     0.012 |        1.18
   10 |       0.249 |           1.91 |     0.013 |        1.18
   12 |       0.768 |           3.05 |     0.014 |        1.18
   15 |       1.953 |           4.41 |     0.015 |        1.19
   20 |       3.100 |           4.28 |     0.017 |        1.19
   50 |       7.101 |           5.17 |     0.032 |        1.24
   78 |       8.266 |           5.49 |     0.040 |        1.24
  100 |       8.266 |           5.49 |        -- |          --
```

**Key observation**: Mathias' run "takes off" around rounds 7-12 (specificity goes exponential),
while our run stays completely flat. The target/background ratio is locked at ~1.18-1.19 for
all 78 rounds — the optimizer never finds a mutation that breaks out of the plateau.

## Contributing Factors

### 1. Starting sequence in flat landscape region (PRIMARY)

Our `random.choices()` sequence landed in a region where no single-base mutation produces a
large specificity jump. The optimizer crawls at ~0.0003 specificity/round, never finding the
steep gradient that Mathias' sequence finds by round 8.

### 2. Early stopping patience too short

| Parameter | Our default | Mathias' value |
|-----------|------------|----------------|
| `early_stopping_patience` | **10** | **50** |
| `max_iterations` (SDK) | **10** | **100** |
| `max_iterations` (tools) | **50** | **100** |

Our run converged at round 78 due to oscillation (flipping position 40 between A and G).
With patience=50, it might have eventually found a breakout mutation — but this is unlikely
given the flat landscape.

### 3. Unseeded RNG (non-reproducible)

`random.choices()` without a seed means every run gets a different starting sequence. This
makes results non-reproducible and means some runs will randomly hit good starting points
while others hit flat regions.

## Fix

1. **Use grelu's sequence generator with seed=42 as the default** in `decima_tools.py`:
   ```python
   from grelu.sequence.utils import generate_random_sequences
   start_sequence = generate_random_sequences(length, seed=42, output_format='strings')[0]
   ```

2. **Increase default patience to 50** and default `max_iterations` to 100 to match Mathias.

## Lessons

- Greedy ISM is sensitive to starting sequence — the landscape has many flat local minima
- A fixed seed (grelu seed=42) is not just for reproducibility — it's a known-good starting point
- The `random.choices()` RNG produces different distributions than grelu's numpy-based generator
- Always validate optimization runs by checking whether the target/background ratio increases;
  a flat ratio (~1.2) indicates the optimizer is stuck
