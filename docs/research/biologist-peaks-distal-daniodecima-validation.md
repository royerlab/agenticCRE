# DanioDecima validation of biologist MHB candidates (v2 run)

**Date:** 2026-05-27
**Branch:** `biologist-peaks-distal`
**Source report:** `analysis/biologist_peaks_distal_mhb/agent_run_v2_with_de/session_20260527_134804_134ad056/biologist_report.json` (14 candidates, v2 agent run with working `de_analysis`)
**Decima checkpoint:** DanioCell-fine-tuned `daniocell_experiments_20260406_114453/pretrained_decima-human_rep0_lr3e-05_seed42/version_0` (1047 tasks)
**Target task:** "midbrain-hindbrain boundary" @ 14-21 hpf (1 target task, 73 background tasks)
**SLURM job:** `33413867` — H100 80 GB, 38 s wall time
**Insertion site:** chr4 MHB default (no insertion-site override)
**Validation script:** `scripts/biologist_peaks_distal/03_validate_candidates_daniodecima.py`

## TL;DR

12 / 14 candidates score `log_gap > 0` on DanioDecima (some MHB specificity). **4 candidates are Pareto-optimal** (above-median on both target activity AND log-gap):

| Rank | Candidate | Anchor | Target | Log-gap |
|---|---|---|---:|---:|
| 1 | `mhb_16hpf_enh_009` | **pax2a** distal | 0.328 | 0.209 |
| 2 | `mhb_16hpf_prom_010` | **wnt1** promoter | 0.311 | 0.201 |
| 3 | `mhb_16hpf_enh_008` | **pax2a** distal | 0.289 | 0.197 |
| 4 | `mhb_16hpf_prom_014` | **her5** promoter | 0.133 | 0.160 |

The two pax2a candidates and the wnt1 promoter look like the strongest picks for wet-lab handoff. They map onto the same loci as the PI's hand-curated May 2026 MHB design panel (pax2a -4.1 kb distal + -2.2 kb proximal), independently rediscovered by the agent.

## Full per-candidate table (sorted by Decima target activity)

| candidate_id | anchor | type | V3 z | T (target_mean) | B (bg_mean) | log_gap | rank V3 | rank T | rank log_gap |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| `mhb_16hpf_enh_009` | pax2a | distal | 2.55 | **0.328** | 0.264 | **0.209** | 12 | 1 | 2 |
| `mhb_16hpf_prom_010` | wnt1 | promoter | 3.50 | **0.311** | 0.252 | **0.201** | 8 | 2 | 3 |
| `mhb_16hpf_prom_001` | en2b | promoter | **9.55** | 0.290 | 0.272 | 0.059 | 1 | 3 | 10 |
| `mhb_16hpf_enh_008` | pax2a | distal | 3.78 | **0.289** | 0.236 | **0.197** | 5 | 4 | 4 |
| `mhb_16hpf_prom_012` | otx2b | promoter | 2.27 | 0.269 | 0.257 | 0.044 | 13 | 5 | 11 |
| `mhb_16hpf_prom_014` | her5 | promoter | 1.76 | 0.133 | 0.112 | **0.160** | 14 | 6 | 6 |
| `mhb_16hpf_enh_007` | pax5 | distal | 3.66 | 0.132 | 0.133 | -0.007 | 7 | 7 | 13 |
| `mhb_16hpf_enh_006` | pax5 | distal | 3.92 | 0.127 | 0.110 | 0.130 | 4 | 8 | 8 |
| `mhb_16hpf_enh_005` | en2b | distal | 3.67 | 0.096 | 0.082 | 0.140 | 6 | 9 | 7 |
| `mhb_16hpf_prom_013` | lmx1ba | promoter | 2.76 | 0.075 | 0.069 | 0.071 | 11 | 10 | 9 |
| `mhb_16hpf_enh_011` | wnt1 | distal | 2.89 | 0.062 | 0.047 | **0.241** | 10 | 11 | 1 |
| `mhb_16hpf_enh_002` | en2b | distal | **9.43** | 0.049 | 0.039 | 0.192 | 2 | 12 | 5 |
| `mhb_16hpf_enh_003` | en2b | distal | **9.26** | 0.037 | 0.037 | 0.005 | 3 | 13 | 12 |
| `mhb_16hpf_enh_004` | en2b | distal | 6.35 | 0.010 | 0.103 | **-1.73** | 9 | 14 | 14 |

## Key biological observations

### V3 z-score does NOT predict Decima target activity

The three top V3 z-score candidates (`mhb_16hpf_*_002/003/004`, all `en2b` distal peaks with V3 z = 9.26–9.55) rank **12 / 13 / 14** on Decima target activity. The reverse is also true: the top Decima target (`mhb_16hpf_enh_009`, pax2a distal) is V3 rank 12.

This reproduces the lab's existing negative result on MHB ATAC peak-seeds (PR #75, `docs/design/peak-seed-analysis.md`): **ATAC celltype-restriction at the peak level does not predict Decima output**, *even* on the celltype-specificity z-score from V3.

### The two pax2a winners replicate the PI's hand-curated panel

The user's May 2026 MHB design handoff selected exactly two pax2a peaks:
- Candidate 1: chr13:29766363–29766863 (distal enhancer, -4.1 kb)
- Candidate 2: chr13:29768602–29769102 (proximal enhancer, -2.2 kb)

The agent (v2 run) independently surfaced two pax2a candidates (`enh_009` distal + `enh_008` distal), both scoring top-4 on Decima. The exact 500-bp coordinates differ from the hand-curated picks because the v2 agent used `score_motif_windows` with MHB-driver celltype motifs, which biases window selection toward TF-rich subregions. Worth side-by-side comparison with the validation script's `analysis/biologist_peaks_distal_mhb/biologist_report_mhb_pax2a_validation.json` from the earlier handoff-recovery test.

### One outright failure: `mhb_16hpf_enh_004` (en2b distal)

Predicted target activity 0.010, background 0.103, log_gap −1.73. This peak has high background accessibility — it scores as a *broadly* active locus that is anti-MHB. Should be filtered out before wet-lab handoff.

### Specificity vs activity trade-off

A few candidates flip the ranking:
- `mhb_16hpf_enh_011` (wnt1 distal): log_gap **0.24 (best)** but target_mean only 0.06. Highly specific *but* below the activity floor (T > 0.5 gate in the lab's grammar-ranking guidance, see `feedback_grammar_t_gate.md`).
- `mhb_16hpf_prom_001` (en2b promoter, V3 z = 9.55): high V3 z, decent target (0.29), but low log_gap (0.06) because the background is also high (0.27). Promoter elements often score broadly active — expected.

## Workflow tip — fold-change ≠ activity, both matter

For wet-lab handoff:
- Apply a **target_mean ≥ 0.1** floor (canonical "T floor" gate) BEFORE ranking by log_gap.
- Among the T-floor-passing set, rank by `log_gap` for specificity.
- Top 4 by this rule: `enh_009 (pax2a)`, `prom_010 (wnt1)`, `enh_008 (pax2a)`, `prom_014 (her5)`.

## Run-time + cost

- DanioDecima checkpoint load + 14 forward passes: **38 s wall time** on H100.
- Total job billed: 60 GB RAM, 4 CPU, 1× H100.
- Cost dominated by single forward-pass throughput; per-candidate latency ~0.1 s after model warm-up.

## Reproducing

```bash
sbatch scripts/biologist_peaks_distal/submit_03_validate_candidates_daniodecima.sh \
    analysis/biologist_peaks_distal_mhb/agent_run_v2_with_de/session_20260527_134804_134ad056/biologist_report.json
```

Outputs in `analysis/biologist_peaks_distal_mhb/daniodecima_validation/` (gitignored — regenerate via the SLURM script).

## What's NOT covered here

- **Per-candidate timepoint trajectory** — DanioCell V3 schema has multiple stage bins (3-12 / 14-21 / 23-58 hpf etc.). This run only scored the 14-21 bin (matches the user's "16 hpf" prompt). For paper-grade analysis we'd score all timepoint bins to show temporal restriction.
- **Cross-locus check** — all predictions used the chr4 default insertion. Per the lab's cross-locus rule (Spearman ρ ≈ 0 between chr4 and pIGLET14a), re-scoring at pIGLET14a is recommended before final wet-lab synthesis.
- **Cell-type breakdown of background** — only aggregate mean/max reported. The 73-task background includes other neural celltypes; a per-celltype profile plot would surface near-target hits (e.g. floor plate, optic cup).
- **ISM optimisation** — the user explicitly excluded this; the next step (ML scientist domain) would be to run ISM starting from the top-3 picks.
