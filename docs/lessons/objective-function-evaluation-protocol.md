# Objective Function Evaluation Protocol

**Status**: MANDATORY for all CRE design objective function evaluations
**Established**: 2026-03-03, based on MHB 8-way benchmark

---

## Core Rule

> **Never evaluate an objective function using only aggregate metrics (gap, ratio, score). Always run per-celltype profile analysis.**

Aggregate metrics can be deeply misleading. A large gap does not mean good specificity if specific off-targets exceed the target.

---

## The Protocol

After ANY optimization run completes:

### Step 1: Run per-celltype predictions

Forward-pass the optimized sequence through the model and extract predictions for **all celltypes** at the target timepoint.

Script: `scripts/run-ISM/analyze_celltype_profiles.py`

```bash
# Submit as SLURM job (requires GPU for model inference)
sbatch scripts/run-ISM/submit_celltype_profile.sh
```

### Step 2: Report these metrics

For each objective being evaluated, report:

| Metric | What it tells you |
|--------|-------------------|
| Target prediction | Absolute expression level |
| Off-target mean | Average background |
| Off-target max + identity | Worst offender — is it biologically expected? |
| # off-targets > 50% of target | How many tissues would be "bright" under microscope |
| # off-targets > 25% of target | How many tissues would be "visible" |
| Whether any off-target exceeds target | **Fatal flaw** — disqualifies the objective |

### Step 3: Examine the distribution

Sort all celltypes by predicted activity. The shape of the distribution matters:

- **Good**: Target at top, sharp drop-off, most off-targets near zero
- **Acceptable**: Target at top, a few biologically related off-targets bright, rest dark
- **Bad**: Target high but many off-targets also high (general enhancer)
- **Fatal**: Any off-target exceeds target

---

## Why This Matters: The Bent Mean-Gap Example

From the MHB benchmark (Mar 2026):

| Metric | bent_mean_gap | log_gap |
|--------|---------------|---------|
| Target | 3.97 | 1.68 |
| BG mean | 2.04 | 0.44 |
| Gap | **1.93** | 1.24 |
| Ratio | 1.94x | **3.74x** |
| >50% of target | **10/24** | **4/24** |
| Off-target exceeds target? | **YES** (neural tube: 4.23) | No |

By aggregate gap alone, bent_mean_gap wins (1.93 vs 1.24). But per-celltype analysis reveals it's strictly worse:
- Neural tube is **brighter than MHB** (4.23 > 3.97)
- 10/24 off-targets would be visually bright
- ALL 24 off-targets above 25% of target

Log-gap has a smaller gap but a **far cleaner profile**: only 4 neural off-targets are bright, and none exceeds the target.

---

## Lessons from 8-Objective MHB Benchmark

### 1. CODA bending functions don't transfer to many-offtarget settings

CODA (Gosai et al., Nature 2024) achieved 94.1% success with `g(x) = x - e^{-x} + 1` on **3 cell types**. With 24 off-targets:
- `bent_min_gap`: collapsed to target=0.007 (worse than unbent)
- `bent_offtarget_gap`: collapsed to target=0.002
- `bent_mean_gap`: didn't collapse but poor specificity profile

**Rule**: When porting objectives from low-offtarget (2-3) to high-offtarget (20+) settings, use mean-based aggregation, never strict max.

### 2. Log-gap is robust and imaging-appropriate

`log(T+ε) - log(B+ε)` balances expression magnitude and fold-enrichment naturally. It converges stably (no oscillation) and produces the cleanest per-celltype profile.

### 3. The imaging readout determines what "good" means

For lightsheet microscopy (DaXi):
- Fold-enrichment matters more than raw gap for figure panels
- The whole embryo is visible — bright off-targets destroy the visual
- A few biologically expected off-targets (neural neighbors for a neural target) are acceptable

### 4. Objective function ranking (MHB @ 16hpf)

| Rank | Objective | >50% target | Key issue |
|------|-----------|-------------|-----------|
| 1 | **log_gap** | 4/24 | Best imaging profile |
| 2 | two_phase | 6/24 | Good but oscillates |
| 3 | simple | 8/24 | Best raw gap, high background |
| 4 | bent_mean_gap | 10/24 | Neural tube exceeds target |
| 5 | hybrid_ratio | — | Low-expression trap |
| 6 | similarity_weighted | 16/24 | Neural neighbors free |
| 7 | min_gap | 24/24 | Collapsed |
| 8 | bent_min_gap | — | Collapsed (worst) |

---

## Cross-References

- Full benchmark: `docs/design/MHB_objective_function_benchmark.md`
- Literature review: `docs/design/objective-function-lit-search.md`
- Analysis script: `scripts/run-ISM/analyze_celltype_profiles.py`
- Profile data: `results/celltype_profile_comparison/`
