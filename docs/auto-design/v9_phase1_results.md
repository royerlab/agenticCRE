# AutoDesign V9 — Phase 1 Screening Results

**Date**: 2026-03-31
**Seeds**: 20 diverse random (min pairwise Hamming=135) + 8 endogenous MHB markers
**Optimizer**: ISM, 100 steps, log_gap ε=0.1
**SLURM jobs**: 29585590 (random seeds), 29616277 (retry: seed_008 + endogenous)

---

## Full Results (ranked by log_specificity)

| Rank | Seed | Source | log_spec | T | B | Viable? |
|------|------|--------|---------|---|---|---------|
| 1 | **seed_008** | random | **1.038** | **1.506** | 0.468 | YES |
| 2 | **her5** | endogenous | **0.902** | **1.360** | 0.457 | YES |
| 3 | seed_000 | random | 0.781 | 1.189 | 0.408 | YES |
| 4 | en2a | endogenous | 0.691 | 1.070 | 0.379 | YES |
| 5 | pax2a | endogenous | 0.671 | 1.052 | 0.381 | YES |
| 6 | fgf8a | endogenous | 0.594 | 0.880 | 0.286 | YES |
| 7 | seed_009 | random | 0.559 | 0.861 | 0.302 | YES |
| 8 | seed_003 | random | 0.490 | 0.756 | 0.266 | YES |
| 9 | seed_018 | random | 0.479 | 0.756 | 0.277 | YES |
| 10 | seed_017 | random | 0.412 | 0.647 | 0.235 | YES |
| 11 | seed_013 | random | 0.307 | 0.494 | 0.187 | no |
| 12 | gbx2 | endogenous | 0.292 | 0.743 | 0.452 | YES |
| 13 | seed_012 | random | 0.284 | 0.558 | 0.274 | YES |
| 14 | otx2b | endogenous | 0.233 | 0.455 | 0.222 | no |
| 15 | seed_006 | random | 0.185 | 0.317 | 0.132 | no |
| 16 | pax5 | endogenous | 0.176 | 0.314 | 0.138 | no |
| 17 | seed_004 | random | 0.088 | 0.217 | 0.129 | no |
| 18 | seed_001 | random | 0.079 | 0.234 | 0.155 | no |
| 19 | seed_002 | random | 0.077 | 0.156 | 0.079 | no |
| 20 | seed_019 | random | 0.070 | 0.171 | 0.101 | no |
| 21 | seed_014 | random | 0.065 | 0.172 | 0.107 | no |
| 22 | seed_010 | random | 0.054 | 0.140 | 0.086 | no |
| 23 | seed_015 | random | 0.050 | 0.145 | 0.095 | no |
| 24 | seed_011 | random | 0.050 | 0.147 | 0.097 | no |
| 25 | seed_007 | random | 0.046 | 0.127 | 0.080 | no |
| 26 | seed_016 | random | 0.045 | 0.123 | 0.078 | no |
| 27 | seed_005 | random | 0.045 | 0.115 | 0.070 | no |
| 28 | wnt1 | endogenous | 0.038 | 0.138 | 0.100 | no |

---

## Summary Statistics

- **28 seeds screened** (20 random + 8 endogenous)
- **12 viable basins** (T > 0.5) = 43% hit rate
- **0 structural failures** (T < 0.1) — all seeds got some signal with 100-step ε=0.1
- **Best Phase 1 score**: seed_008 (random), log_spec=1.038, T=1.506

## Key Findings

### 1. Random seeds can outperform endogenous starts

seed_008 (random) is the Phase 1 champion at log_spec=1.038 — higher than any endogenous
seed including en2a (0.691) and pax2a (0.671), which were the V4/V8 winners. This validates
the V9 decision to broaden the seed search space with diverse random initialization.

### 2. her5 is a strong new endogenous basin

her5 (hairy/enhancer of split 5) was never tested in V4-V8. It ranks #2 at log_spec=0.902,
T=1.360 — stronger than both en2a and pax2a. her5 is a known MHB boundary marker gene
(HES family transcription factor expressed at the isthmus organizer). Its TSS contains
strong MHB regulatory grammar that DanioDecima recognizes.

### 3. fgf8a was falsely classified as a structural failure in V7

V7 killed fgf8a at 40 steps with T=0.09 and classified it as a structural failure. With
100 steps and ε=0.1, fgf8a reaches T=0.88, log_spec=0.594 — viable and rank #6. This
confirms the V7 lesson: 40-step screening is too aggressive for cold starts.

### 4. The 100-step ε=0.1 protocol produces zero structural failures

All 28 seeds got some signal (minimum T=0.115 for seed_005). Compare to V7 where 40-step
screens produced T<0.05 for multiple seeds. The longer screening window and softer ε allow
even weak basins to develop measurable signal.

### 5. Diversity-checked random seeds give ~30% viable hit rate

6/20 random seeds (30%) are viable (T > 0.5). The Hamming distance threshold of 60bp was
conservative (actual min pairwise distance was 135bp — random 200bp sequences are inherently
diverse). For future runs, the threshold matters more when mixing with endogenous seeds.

---

## Phase 2 Candidates (Top 5 for exploitation)

| Priority | Seed | log_spec | T | Rationale |
|----------|------|---------|---|-----------|
| P0 | seed_008 | 1.038 | 1.506 | Best Phase 1 score; T already > 1.5 — prime for hybrid_ratio |
| P1 | her5 | 0.902 | 1.360 | New endogenous basin; strong MHB grammar, never exploited |
| P2 | seed_000 | 0.781 | 1.189 | Strong random basin; independent from P0/P1 |
| P3 | en2a | 0.691 | 1.070 | V8 record holder — known to respond to A→C cycling |
| P4 | pax2a | 0.671 | 1.052 | V4 record holder — known three-stage template works |

All 5 candidates have T > 1.0, meaning hybrid_ratio (Stage C) can be applied immediately
without needing a Stage A bootstrap. This is a better starting position than V8 Phase 1
(en2a T=0.970 required A→C cycling to reach 2.184).

---

## Infrastructure Notes

- **seed_008 timeout**: Initially hit the 4h SLURM time limit at round 89/100 (GPU was
  ~163s/round vs typical ~95s). Retry with 6h limit succeeded.
- **Endogenous seeds needed `module load samtools`**: First submission failed because
  `samtools faidx` wasn't available. Fixed in retry batch.
- **Preempted partition unavailable**: `ReqNodeNotAvail` for all nodes — likely maintenance
  reservation. Fell back to gpu partition.
- **Collector job** (`collect_phase1.py`): dependency-based collector didn't fire (original
  array job had failures). Ran manually.
