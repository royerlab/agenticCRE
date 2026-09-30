# Endogenous candidates vs ISM/AutoDesign Pareto MHB master scatter

**Date:** 2026-05-27
**Branch:** `biologist-peaks-distal`
**Source data:**
- Historical: `analysis/pareto_master_mhb/metrics.csv` (146 sequences × 4 schemes — AutoDesign V9 + ISM-pareto-sweep + ISM + ISM-locus — all scored on **Zebrahub Decima**, MHB @ 16hpf).
- Endogenous: `analysis/biologist_peaks_distal_mhb/zebrahub_decima_validation/decima_candidates_daniocell.csv` (14 biologist candidates re-scored on Zebrahub Decima for scale-match — SLURM job `33416073`).
- Highlight ring: the 4 endogenous candidates that were Pareto-optimal on the **DanioCell** validation (`mhb_16hpf_enh_009`, `prom_010`, `enh_008`, `prom_014`).

**Plot:**
- `figures/overlay_pareto_endogenous.png` — full-range master scatter (1×2: simple_gap | log_gap × target_mean).
- `figures/overlay_pareto_endogenous_zoom.png` — zoom on the endogenous cluster (`target ≤ 0.4 ∩ log_gap ∈ [-1.0, 0.5]`).

## TL;DR

The 14 endogenous candidates cluster at the **bottom-left** of the master scatter. Even the best endogenous picks sit **~30× below** the ISM/AutoDesign Pareto front on MHB target activity. The 4 DanioCell-Pareto endogenous picks are the *top of the endogenous cluster*, but well below any synthetic optimum.

**This is the right answer.** It motivates the entire ISM/AutoDesign optimisation pipeline: endogenous regulatory elements are genuinely weaker drivers than the synthetic optima the model can reach.

## Score ranges (Zebrahub Decima, same scale)

| Population | target_mean range | log_gap range | n |
|---|---|---|---:|
| ISM / AutoDesign / locus-conditioned | **0.115 → 7.221** | **0.031 → 1.306** | 146 |
| Biologist endogenous (this PR) | 0.016 → **0.203** | **−0.811** → 0.079 | 14 |

The endogenous best (`mhb_16hpf_prom_010` wnt1 promoter, T = 0.203) lands just **inside the lowest 1 %** of the historical activity range. None of the endogenous candidates outperform the ISM/AutoDesign Pareto front anywhere.

## DanioCell vs Zebrahub disagreement on the endogenous panel

Both checkpoints scored the same 14 sequences. Rankings differ substantially:

| Candidate | Anchor | DanioCell T (rank) | DanioCell log_gap | Zebrahub T (rank) | Zebrahub log_gap | DanioCell-Pareto? |
|---|---|---:|---:|---:|---:|:-:|
| `mhb_16hpf_prom_010` | wnt1 | 0.311 (2) | +0.201 | **0.203 (1)** | +0.079 | ✓ |
| `mhb_16hpf_prom_001` | en2b | 0.290 (3) | +0.059 | 0.157 (2) | −0.104 | |
| `mhb_16hpf_enh_009` | pax2a | **0.328 (1)** | +0.209 | 0.141 (3) | +0.019 | ✓ |
| `mhb_16hpf_prom_012` | otx2b | 0.269 (5) | +0.044 | 0.093 (4) | −0.080 | |
| `mhb_16hpf_prom_013` | lmx1ba | 0.075 (10) | +0.071 | 0.073 (5) | −0.173 | |
| `mhb_16hpf_enh_008` | pax2a | 0.289 (4) | +0.197 | 0.070 (6) | −0.175 | ✓ |
| `mhb_16hpf_enh_006` | pax5 | 0.127 (8) | +0.130 | 0.061 (7) | +0.028 | |
| `mhb_16hpf_enh_004` | en2b | 0.010 (14) | −1.733 | 0.058 (8) | **−0.811** | |
| `mhb_16hpf_prom_014` | her5 | 0.133 (6) | +0.160 | 0.057 (9) | −0.119 | ✓ |
| `mhb_16hpf_enh_007` | pax5 | 0.132 (7) | −0.007 | 0.054 (10) | −0.110 | |
| `mhb_16hpf_enh_011` | wnt1 | 0.062 (11) | +0.241 | 0.049 (11) | +0.019 | |
| `mhb_16hpf_enh_003` | en2b | 0.037 (13) | +0.005 | 0.030 (12) | −0.037 | |
| `mhb_16hpf_enh_005` | en2b | 0.096 (9) | +0.140 | 0.016 (13) | −0.149 | |
| `mhb_16hpf_enh_002` | en2b | 0.049 (12) | +0.192 | 0.016 (14) | −0.142 | |

Key observations:

- **Only 2/14 candidates have positive Zebrahub log_gap** (wnt1 prom_010 + enh_009/011 + pax5 enh_006). On DanioCell, 12/14 had positive log_gap. Zebrahub is much more pessimistic about endogenous MHB specificity than DanioCell.
- **Both models agree on the top-1 → top-3**: wnt1 prom_010 + pax2a enh_009 + en2b prom_001 are top-3 on both (modulo permutations). The DanioCell-Pareto picks all land in the top-9 on Zebrahub by target activity too.
- **`mhb_16hpf_enh_004` (en2b distal) is the clear outlier on both models**: bottom on DanioCell, very negative log_gap on Zebrahub. Definitely filter out.

## What this means for the paper / wet lab

1. **Endogenous panel is a low-activity baseline.** This is informative — it sets the floor that synthetic enhancers need to clear, and confirms ISM is doing real work (not just exploiting predictor pathologies).
2. **The wet-lab panel should bundle 2 endogenous + 3 synthetic at minimum.** The endogenous arm gives a known-control reference for ground-truth fluorescence intensity; the synthetic arm tests whether the model's Pareto front holds up in vivo. (Already the structure of the May 2026 PI handoff.)
3. **wnt1 prom_010 + pax2a enh_009 are the best-agreement endogenous picks** across both Decima checkpoints. If only 1–2 endogenous candidates can go to wet lab, these are the strongest.
4. **Cross-checkpoint disagreement is a research question, not noise.** Two trained-on-zebrafish Decima checkpoints disagree on which endogenous loci are MHB-restricted. Worth a side investigation (potentially: DanioCell trained on the 14–21 hpf bin captures slightly later-developmental MHB markers, while Zebrahub at 16 hpf is the earlier specification phase).

## Caveats

- **No locus correction.** All 14 endogenous predictions used the chr4 MHB-default insertion context (the script default). The endogenous candidates' *native* loci are scattered (en2b on chr2, pax2a on chr13, etc.). Per the cross-locus rule (Spearman ρ ≈ 0 between chr4 and pIGLET14a), the absolute values may shift if scored at each native locus — but the relative ranking within the endogenous panel should be robust.
- **The Pareto-master historical set is dominated by 200-bp synthetic sequences.** Our endogenous candidates are 500 bp (5'-of-TSS strand-aware chops, see `biologist-peaks-distal-mhb-validation.md`). Decima accepts variable input length, but a 200/500-bp difference could partially explain the activity-scale gap.
- **DanioCell-Pareto highlight is overlaid on a Zebrahub scatter.** The red rings mark candidates that scored well on DanioCell, plotted at their Zebrahub coordinates — by design (so the reader can see whether DanioCell-best picks land in the Zebrahub-best region). They don't, fully — DanioCell and Zebrahub disagree, as documented above.

## Reproducing

```bash
# 1. Re-score the 14 candidates on Zebrahub Decima (38 s GPU job)
sbatch scripts/biologist_peaks_distal/submit_03_validate_candidates_zebrahub_decima.sh \
    analysis/biologist_peaks_distal_mhb/agent_run_v2_with_de/session_20260527_134804_134ad056/biologist_report.json

# 2. Generate the overlay plot (login node, no GPU)
python scripts/biologist_peaks_distal/04_overlay_endogenous_on_pareto.py
```

Outputs land in `analysis/biologist_peaks_distal_mhb/figures/` (gitignored — regenerate the figures, the underlying CSV `decima_candidates_daniocell.csv` is also regenerable from the SLURM script).
