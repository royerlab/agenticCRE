# Pareto Front Analysis: MHB Seed Exploration

**Date**: Mar 2026
**Branch**: `seed-exploration-pareto`
**PR**: #73

## Question

Do ISM-designed sequences exhibit Pareto optimality trade-offs between target expression and specificity? If we sample more seeds and use different objective functions, does a clear Pareto front emerge?

## Data Sources

- **Existing seed exploration**: 16 MHB conditions (13 random seeds + 3 endogenous), 8 adaxial conditions
- **Pareto sweep** (SLURM job 29042932 + 29065606): 20 seeds × 4 objectives = 80 tasks, MHB @ 16hpf
- **AlphaGenome-ft cross-prediction**: 50 sequences from AlphaGenome-ft evaluated by DanioDecima

## Key Findings

### 1. The trade-off depends on the specificity metric

| Metric | Correlation with Target | Pareto structure? |
|--------|------------------------|-------------------|
| Gap (T - B) | r = 0.905 | **No** — target expression dominates |
| Log-gap (log T/B) | r = 0.528 | **Yes** — genuine 2D landscape |
| Ratio (T/B) | r = 0.524 | **Yes** — similar to log-gap |

**Conclusion**: Additive specificity (gap) is essentially 1D — higher target always means higher specificity. Multiplicative metrics (log-gap, ratio) reveal a real Pareto front where different seeds find different strategies.

### 2. Pareto front scaling with more seeds

Bootstrap extrapolation from 16 existing conditions:

| N seeds | % Pareto-optimal (gap) | % Pareto-optimal (log-gap) |
|---------|------------------------|---------------------------|
| 16 | 6% (~1 pt) | 25% (~4 pts) |
| 50 | ~2% (~1 pt) | ~16% (~8 pts) |
| 100 | ~1% (~1 pt) | ~12% (~12 pts) |

Power law exponents: gap = -1.07 (collapses to 1D), log-gap = -0.44 (genuinely 2D).

### 3. Two optimization strategies in the MHB landscape

The Pareto front spans two distinct strategies:

- **"Bright but leaky"**: seed=42 (Target=4.94, Background=2.34, gap=2.60, log-gap=0.75)
- **"Dim but specific"**: sox19a (Target=3.72, Background=1.57, gap=2.15, log-gap=0.86)

The trajectory angle analysis shows endogenous seeds suppress background in late rounds (negative angle), while random seeds continue increasing both target and background.

### 4. Task difficulty determines Pareto structure

- **MHB (hard)**: 50% of designs are Pareto-optimal in Target × Background space. Wide spread in final values.
- **Adaxial (easy)**: No meaningful Pareto — background stays flat at ~1.0 regardless of target. r = 0.999 for gap.

### 5. AlphaGenome-ft × DanioDecima cross-model disagreement

50 AlphaGenome-ft MHB-optimized sequences evaluated by DanioDecima:

| Metric | AlphaGenome-ft | DanioDecima |
|--------|---------------|-------------|
| Target expression | 50–220 (a.u.) | 0.03–0.25 |
| Specificity | log-gap 1.2–2.7 | **Negative** (−0.09 ± 0.09) |
| Cross-model r (target) | — | **0.132** (no correlation) |
| Cross-model r (log-gap) | — | **−0.198** (anti-correlated) |

DanioDecima assigns near-zero or negative specificity to all AlphaGenome-ft sequences. The two models have learned fundamentally different sequence→expression mappings for MHB. This motivates model-specific optimization and potentially signals AlphaGenome fine-tuning issues.

### 6. Motif enrichment in top DanioDecima MHB sequences

Top 8 MHB sequences (by gap) scanned for consensus TF motifs vs 100 random sequences:

| Motif | Fold Enrichment | MHB-relevant? | Notes |
|-------|----------------|---------------|-------|
| **Sox** (SOX2/3) | **20.8×** | Yes | Neural/MHB identity TFs |
| **TCF/LEF** (Wnt) | **7.5×** | Yes | Wnt1 pathway = canonical MHB signal |
| **TATA-box** | **4.8×** | Promoter | Core promoter element |
| E-box (bHLH) | 1.7× | General neural | |
| ETS | 1.3× | Yes (FGF targets) | Ubiquitous, present in all sequences |

The ISM-optimized sequences are enriched for biologically correct MHB motifs — Sox (neural identity), TCF/LEF (Wnt signaling, the canonical MHB patterning pathway), and ETS (FGF signaling downstream). This is done with simple consensus matching; full JASPAR PWM scanning would give finer resolution.

## Experiment: Multi-Objective Pareto Sweep

**Status**: Running (SLURM job 29065606, preempted partition, 10hr time limit)

### Design

| Parameter | Value |
|-----------|-------|
| Seeds | 20 (0, 1, 7, 13, 37, 42, 73, 77, 108, 123, 256, 314, 333, 444, 512, 666, 777, 888, 999, 2024) |
| Objectives | 4: simple (T−B), log_gap ε=0.1, log_gap ε=0.01, target_only |
| Total tasks | 80 |
| Rounds | 100 per task |
| Cell type | MHB @ 16hpf |
| Insertion site | chr4:29480218 (MHB default) |

### Hypothesis

Different objectives push seeds to different regions of the Pareto front:
- `simple` → high target, moderate log-gap
- `log_gap` → moderate target, high log-gap
- `target_only` → max target, low specificity (positive control for "bright but leaky")

### Scripts

| Script | Purpose |
|--------|---------|
| `06_pareto_analysis.py` | Final-round Pareto front analysis |
| `07_pareto_landscape.py` | Dense landscape from all trajectory points |
| `08_submit_pareto_sweep.sh` | SLURM array job (gpu partition) |
| `09_analyze_pareto_sweep.py` | Post-hoc analysis of sweep results |
| `10_submit_pareto_preempt.sh` | Preemptible version with --resume |
| `11_predict_alphagen_sequences.py` | Cross-model prediction |
| `13_motif_analysis_mhb.py` | Consensus motif enrichment |

### Key code changes

- `02_evolve_with_start_sequence.py`: Added `--objective` (simple/log_gap/target_only), `--ratio_epsilon`, and `--resume` flags
- New `compute_score()` function for pluggable objective functions
- CSV now records both gap (backward-compat `Specificity` column) and `Objective_Score`

## Figures

All in `results/` (gitignored, local only):

| Directory | Contents |
|-----------|----------|
| `results/pareto-analysis/` | 10 plots from script 06 (5 per celltype) |
| `results/pareto-landscape/` | 10 plots from script 07 (5 per celltype) |
| `results/alphagen-decima-predict/` | Cross-model predictions + 4-panel Pareto plot |
| `results/motif-analysis-mhb/` | Enrichment table + per-sequence hits |
| `results/pareto-sweep-midbrain_hindbrain_boundary/figures/` | Sweep analysis (pending completion) |

### Key figure descriptions

- **`pareto-landscape/01_dense_landscape_mhb.png`**: 1600 trajectory points in Target × {gap, log-gap, ratio} space. Shows Pareto envelope peaking at Target ~3.5–4.0 then curving down for log-gap.
- **`pareto-landscape/03_pareto_evolution_mhb.png`**: Pareto front at rounds 5, 10, 20, 50, 75, 100. Shows the negative-slope boundary emerging over time.
- **`pareto-landscape/05_pareto_extrapolation_mhb.png`**: Bootstrap analysis predicting ~12% Pareto-optimal at N=100 seeds for log-gap.
- **`alphagen-decima-predict/pareto_alphagen_vs_decima.png`**: 4-panel cross-model comparison showing near-zero correlation.

## SLURM Resource Notes

| Job type | Actual usage | Recommendation |
|----------|-------------|----------------|
| AlphaGenome predict (50 seqs) | 1 GB RAM, 43s | `--mem=4G --time=00:05:00` |
| ISM evolution (100 rounds) | ~1.3 GB RAM, ~1.5hr (H100) or ~9hr (A6000) | `--mem=4G --time=10:00:00` for preempted |
| Motif analysis (CPU) | <1 GB, <1 min | No SLURM needed |

## Sampling Exhaustiveness

### Total ISM-optimized sequences

| Dataset | Cell type | Sequences | Objective(s) | Status |
|---------|-----------|-----------|--------------|--------|
| Seed exploration (original) | MHB | 16 (13 random + 3 endogenous) | simple (gap) | Complete |
| Seed exploration | Adaxial | 8 (5 random + 3 endogenous) | simple (gap) | Complete |
| **Pareto sweep** | **MHB** | **80** (20 seeds × 4 obj) | simple, log_gap×2, target_only | **74/80 at 100 rounds, 6 at 93–98** |
| AlphaGenome-ft (cross-model) | MHB | 50 | Evaluated by DanioDecima only (no ISM) | Complete |

**Total unique ISM-optimized sequences: ~98** (MHB: 16 + 74 = 90, Adaxial: 8)
**Total DanioDecima forward passes: ~5.9M** (98 runs × 60K evaluations/run)

### How well have we sampled the landscape?

- **Sequence space**: 4^200 ≈ 10^120 — impossibly large. ISM is greedy hill-climbing, not exhaustive search.
- **Per-run exploration**: 200 positions × 3 alt bases × 100 rounds ≈ 60K evaluations. Each run traces one path to one local optimum.
- **Basin diversity**: From the 16-seed exploration, final sequences are ~54% identical (Hamming ~90/200bp), near random. This confirms ISM from different seeds finds **distinct basins**, not the same solution.
- **Seed CV by difficulty**: MHB (hard): CV=21% — seed choice matters a lot. Adaxial (easy): CV=8.4% — most seeds converge to similar quality.
- **Pareto sweep adds objective diversity**: 4 objectives push seeds to different regions of the (Target, Specificity) space. This is more informative than 80 runs with the same objective.

### Diminishing returns?

From the bootstrap extrapolation (script 07):
- At N=16 seeds (current): ~25% are Pareto-optimal for log-gap
- At N=50: ~16% (~8 Pareto points)
- At N=100: ~12% (~12 Pareto points)

Power law exponent = -0.44 — the Pareto front keeps growing but slowly. **20 seeds × 4 objectives likely captures the major Pareto structure**, but finer resolution would need 50–100 seeds.

### Incomplete tasks (6/80)

Six tasks completed their SLURM allocation but reached only 93–98 rounds (not 100). Root cause: these resumed from partial CSVs (11 rounds from the earlier 45-min run) and the total ISM time for ~90 rounds at ~3 min/round on slower GPUs (gpu-sm01/sm02 nodes) was ~4.5 hours, slightly exceeding the effective compute time. Not preempted — just ran out of rounds-per-hour. Resubmitted (job 29494885, 1hr) to finish the remaining 2–7 rounds each.

## Sweep Results: Objective Function Comparison (80 conditions, all complete)

Per-celltype DanioDecima predictions on all 80 final sequences (20 seeds × 4 objectives).

### Quantitative summary

| Objective | Target Expr | Gap (T−B) | Log-gap | % Leaky off-targets | Max off-target |
|-----------|------------|-----------|---------|---------------------|----------------|
| **Gap (T−B)** | 4.15 ± 0.51 | **2.11 ± 0.48** | 0.69 ± 0.13 | 37% ± 19% | 4.21 ± 0.53 |
| **Log-gap (ε=0.1)** | 1.57 ± 0.34 | 1.13 ± 0.26 | **1.11 ± 0.09** | **18% ± 3%** | 1.38 ± 0.24 |
| **Log-gap (ε=0.01)** | 0.75 ± 0.32 | 0.53 ± 0.24 | 0.96 ± 0.21 | 22% ± 19% | 0.70 ± 0.28 |
| **Target only** | **5.81 ± 0.53** | 0.50 ± 0.21 | 0.09 ± 0.04 | 100% ± 1% | 6.11 ± 0.51 |

### Key conclusions

1. **The four objectives land in completely separate regions of the Pareto landscape.** This confirms that objective function choice, not just seed, is the primary determinant of where a design lands in (Target, Specificity) space.

2. **Target-only is a strong positive control for "bright but leaky."** It achieves the highest target expression (5.81) but essentially zero specificity — 100% of off-target cell types exceed 50% of target activity. The max off-target (6.11) actually exceeds the target, confirming that maximizing target expression alone drives up everything.

3. **Simple gap (T−B) produces the highest absolute specificity (gap=2.11) but with significant leakage.** On average, 37% of off-target cell types still exceed 50% of target expression. The gap objective tolerates high off-target expression as long as the target is even higher — a "rising tide lifts all boats" strategy.

4. **Log-gap ε=0.1 is the best objective for clean, specific expression.** It achieves the highest log-gap (1.11) with the tightest variance (±0.09), only 18% leaky off-targets (±3%), and the lowest max off-target relative to target. The trade-off: target expression is ~2.5× lower than gap-optimized sequences (1.57 vs 4.15).

5. **Log-gap ε=0.01 is too conservative.** It pushes target expression down to 0.75 — likely below the detection threshold for lightsheet imaging — without meaningfully improving specificity over ε=0.1.

6. **The Pareto front is real but negatively sloped.** In the Target × Gap plot (r=0.189), the front runs from high-target/low-gap (target-only) to low-target/high-gap (gap-optimized). In Target × Log-gap (r negative), the trade-off is even clearer: you cannot simultaneously maximize target expression and log-gap specificity.

7. **Main off-target leakers** (from per-celltype heatmap): **telencephalon (0.933), neural tube (0.817), spinal cord neural tube (0.741), trigeminal placode (0.677), floor plate (0.653)** — values are mean(off-target / target) across all 80 runs. These are the cell types that consistently have high predicted expression in MHB-optimized sequences across all objectives. All five are adjacent neural tissue, which is the biologically expected failure mode for an MHB target.

   > **Correction (2026-08-06).** This conclusion previously read "neural crest, somite, spinal cord neural tube." That did not reproduce. Re-ranking all 24 off-targets by mean(off-target / target) over the full 80-run table puts **neural crest 10th (0.478)** and **somite 22nd of 24 (0.371)** — i.e. among the *least* leaky cell types. Only "spinal cord neural tube" survives from the original list. Re-derived from `analysis/seed-exploration/data/pareto-sweep-mhb/sweep_predictions_percelltype.csv`; see `scripts/visualization/publication/plot_si1_pareto_sweep.py` panel c.

### Recommendation for wet-lab validation

For Vera's constructs targeting MHB:
- **Use log-gap ε=0.1 objective** — best balance of specificity and expression
- **Select top 3–5 seeds by log-gap** from the 20 log-gap ε=0.1 runs
- **Report per-celltype profiles** alongside each candidate to flag expected off-target leakers (**telencephalon, neural tube, spinal cord neural tube** — corrected 2026-08-06; the earlier "neural crest, somite" guidance was wrong, see conclusion 7)
- **Include 1 gap-optimized and 1 target-only sequence** as controls for the specificity–expression trade-off

### Diagnosis figures

All in `results/pareto-sweep-midbrain_hindbrain_boundary/figures/`:

| Figure | Description |
|--------|-------------|
| `diag_01_pareto_gap_vs_target_leakage.png` | Gap vs Target, colored by % off-targets >50% of target — shows leakage gradient |
| `diag_02_pareto_by_objective.png` | Gap & Log-gap vs Target, colored by objective — shows objective separation |
| `diag_03_celltype_heatmap_top20.png` | Top 20 sequences × 25 cell types — identifies telencephalon / neural tube / spinal cord neural tube as main leakers (corrected 2026-08-06) |
| `diag_04_offtarget_leakage.png` | % leaky and max off-target by objective — log-gap ε=0.1 cleanest |
| `diag_05_target_vs_background.png` | Background vs Target scatter by objective |
| `diag_06_objective_summary.png` | 4-panel comparison: target, gap, log-gap, % leaky |
| `sweep_predictions_percelltype.csv` | Raw data: 80 rows × **41** columns (all per-celltype predictions). Now also committed at `analysis/seed-exploration/data/pareto-sweep-mhb/`; the `results/` copy is gitignored and was single-copy. |

**Publication panels (2026-08-06).** These diagnostic PNGs are superseded for the manuscript by vector, figure-style-compliant panels in `analysis/seed-exploration/figures/si1-pareto-sweep/` (PDF + SVG + PNG), generated by `scripts/visualization/publication/plot_si1_pareto_sweep.py`. Note panel b there plots **log-gap** on x, not raw gap: on raw gap, activity and specificity look uncoupled (r = +0.189, p = 0.13, n.s.) because gap is scale-confounded, whereas on log-gap the same 80 runs show a clear trade-off (r = −0.827, Spearman −0.700, p = 4.9e-13) and log-gap tracks leakage almost perfectly (r = −0.963 vs % off-targets > 50% of target).

## Next Steps

1. **Install MOODS/pyjaspar** — full JASPAR PWM scanning (not just consensus)
2. **Cross-model investigation** — why do AlphaGenome-ft and DanioDecima disagree? Check if the genomic context/cargo setup matches.
3. **Paper figure** — overlay DanioDecima ISM + AlphaGenome-ft + endogenous sequences on same Pareto plot
4. **Wet-lab candidate selection** — pick top log-gap ε=0.1 sequences + controls for Vera
