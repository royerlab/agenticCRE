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

## Next Steps

1. **Complete Pareto sweep** — resubmit `10_submit_pareto_preempt.sh` until 80/80 done
2. **Run `09_analyze_pareto_sweep.py`** — generate definitive Pareto front figure
3. **Install MOODS/pyjaspar** — full JASPAR PWM scanning (not just consensus)
4. **Cross-model investigation** — why do AlphaGenome-ft and DanioDecima disagree? Check if the genomic context/cargo setup matches.
5. **Paper figure** — overlay DanioDecima ISM + AlphaGenome-ft + endogenous sequences on same Pareto plot
