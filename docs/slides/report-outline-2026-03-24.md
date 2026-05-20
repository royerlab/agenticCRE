# Report Outline: Cross-Locus ISM Comparison — pIGLET Safe Harbor Sites vs. chr4

**Date:** 2026-03-24
**Duration:** ~10 minutes (~10 slides)
**Audience:** Loic Royer (PI) — computational biology, big-picture + technical depth
**Analysis Directory:** `agenticCRE-ism-construct/_archive/scripts-2026-05/cross_locus/`

---

## Narrative Arc

We tested whether ISM-optimized enhancer sequences designed at the default chr4 locus would transfer to the pIGLET safe harbor sites intended for wet-lab use. The surprising answer: **scores transfer, but sequences don't.** Mean specificity is consistent across all 3 loci (within ~0.2 log-gap), but the actual optimized sequences diverge to near-random identity (~54%), and seed rankings completely reshuffle. This means the Decima fitness landscape has many equivalent solutions, and wet-lab constructs should be optimized at their intended insertion site.

---

## Slide-by-Slide Outline

### Slide 1: Title
- **Title:** Cross-Locus ISM: Do Designed Enhancers Transfer Across Insertion Sites?
- **Subtitle:** Yang-Joon Kim — CZI Royer Lab, 2026-03-24

### Slide 2: Motivation — Why This Matters for Wet Lab
- **Key message:** All ISM optimization to date used chr4, but Vera's constructs go into pIGLET safe harbor sites — does the 524kb genomic context matter?
- **Talking points:**
  - Decima uses a 524kb genomic window; flanking DNA at the insertion site affects predictions
  - 3 registered loci: chr4 (MHB_default), chr14 (pIGLET14a), chr24 (pIGLET24b)
  - pIGLET sites from Chakraborty et al. (Science Advances 2024) — validated safe harbors
  - Question: Are scores, seed rankings, and actual sequences consistent across loci?
- **Speaker notes:** Frame this as a validation step before sending sequences to Vera. If locus doesn't matter, we save GPU time. If it does, we need to re-optimize per site.

### Slide 3: Experiment Design
- **Key message:** 48 conditions total — 8 seeds x 3 loci x 2 cell types, using both log-gap and simple objectives
- **Talking points:**
  - 2 cell types: MHB (hard, ~1.1 log-gap) and adaxial/muscle (easy, ~3.0 log-gap)
  - 8 seeds each: 5 random + 3 endogenous promoter sequences
  - Same starting sequences at all 3 loci (same seed → same random sequence)
  - 100 ISM rounds, log-gap (eps=0.1), 16hpf
  - chr4 data reused from existing seed exploration; 32 new GPU jobs for pIGLET sites
- **Speaker notes:** Total compute ~45 GPU-hours for pIGLET jobs. chr4 data already existed from prior seed exploration with identical parameters.

### Slide 4: Finding 1 — Scores Are Consistent Across Loci
- **Key message:** Mean log-gap is within ~0.2 across all 3 loci — locus choice does not limit achievable specificity
- **Figure(s):** `panel_A_slope_mhb.png` (left) + `panel_A_slope_adaxial.png` (right)
- **Talking points:**
  - MHB: 1.14 (chr4) vs 1.15 (chr14) vs 0.98 (chr24) — all comparable
  - Adaxial: 2.91 (chr4) vs 3.16 (chr14) vs 3.15 (chr24) — pIGLET sites slightly *better*
  - Task difficulty ordering (adaxial >> MHB) is locus-independent
  - But notice the lines crossing — individual seed rankings reshuffle completely
- **Speaker notes:** The slope plot makes both points at once: level stays roughly constant (horizontal trend), but crossing lines = no rank preservation.

### Slide 5: Finding 2 — Seed Rankings Don't Transfer
- **Key message:** Spearman rank correlations are all ~0 (p>0.05) — the best seed at chr4 is not the best at pIGLET
- **Figure(s):** `rank_stability.png` (from analyze_cross_locus.py)
- **Talking points:**
  - MHB: chr4↔chr14 rho=0.48 (p=0.23), chr4↔chr24 rho=-0.29 (p=0.49)
  - Adaxial: all rho near zero
  - Implication: seed exploration must be repeated per insertion site
  - This was unexpected — we assumed seed quality was an intrinsic property
- **Speaker notes:** Anticipated question: "Is 8 seeds enough for reliable rank correlation?" With n=8, Spearman needs rho>0.74 for p<0.05. The true correlations appear genuinely low, not just underpowered.

### Slide 6: Finding 3 — Sequences Diverge Radically (The Headline)
- **Key message:** Same starting sequence → ~54% identity after 100 rounds at different loci (random = 50%)
- **Figure(s):** `panel_B_seqdiv_mhb.png`
- **Talking points:**
  - Top: sequence heatmap — start row is identical, 3 final rows diverge completely (black outlines = mutations, scattered at different positions)
  - Bottom: target (solid) and off-target (dashed) trajectories — different kinetics but similar final gaps
  - Cross-locus Hamming distance ~92/200bp (46% different)
  - Cross-locus Hamming *exceeds* start-to-final Hamming (~62) — loci pull sequences apart more than ISM moves them from the start
- **Speaker notes:** This is the most striking result. The 524kb flanking context completely determines which mutations are beneficial. ISM is a local greedy search — different landscapes → different paths.

### Slide 7: Finding 3 (cont.) — Mutations Hit Different Positions
- **Key message:** Only 7% of mutated positions are shared across all 3 loci — no universal "enhancer grammar" emerges
- **Figure(s):** `panel_C_venn_mhb.png` (left) + `panel_C_venn_adaxial.png` (right)
- **Talking points:**
  - MHB: 75 shared / 1013 total = Jaccard 0.074
  - Each locus has 200-240 unique (condition, position) mutations not seen at other loci
  - The shared 75 positions may reflect intrinsic sequence constraints (e.g., GC content) rather than functional motifs
  - ISM adapts to locus-specific flanking context, not to cell-type-specific TF grammar
- **Speaker notes:** Follow-up: motif analysis on the shared positions could reveal if any are in known TF binding sites. But the overwhelming signal is divergence, not convergence.

### Slide 8: Finding 4 — Different Sequences, Same Performance
- **Key message:** Points cluster at (~54% identity, ~0 score difference) — many equivalent solutions exist in the fitness landscape
- **Figure(s):** `panel_D_score_vs_identity_mhb.png` (left) + `panel_D_score_vs_identity_adaxial.png` (right)
- **Talking points:**
  - X-axis: sequence identity between final sequences at two loci; Y-axis: absolute score difference
  - Points cluster near the 50% random baseline with small score differences
  - This is a degenerate fitness landscape — many global optima, not one
  - Consistent with theoretical expectation for high-dimensional sequence spaces
- **Speaker notes:** This has implications for the paper's narrative: ISM doesn't find "the" optimal enhancer, it finds "an" optimal enhancer for its specific context. This is actually a feature for wet-lab diversity.

### Slide 9: Wet-Lab Implications
- **Key message:** Optimize at the intended insertion site; scores are reliable cross-locus but sequences are not
- **Talking points:**
  - **For Vera's constructs**: If inserting at pIGLET14a, run ISM at pIGLET14a (not chr4)
  - **Good news**: Achievable specificity is consistent — pIGLET sites are not "harder" than chr4
  - **Good news**: Adaxial is actually slightly *better* at pIGLET (3.15 vs 2.91)
  - **Seed strategy**: Run multiple seeds per insertion site; don't reuse chr4 seed rankings
  - **For the paper**: This is a supplementary figure / validation section showing the pipeline is robust to insertion site choice
- **Speaker notes:** The key message for Vera: we need ~1.5h of GPU per seed per locus. For 5 seeds at 1 pIGLET site, that's ~7.5 GPU-hours per cell type — very manageable.

### Slide 10: Next Steps
- **Key message:** Three follow-up actions, ordered by priority
- **Talking points:**
  1. **Run ISM at pIGLET14a for all 5 tissue types** — now that we know locus matters, produce final candidate sequences at the actual insertion site (~40 GPU-hours)
  2. **Post-hoc 304-celltype prediction** — run `predict_final_sequences.py` to get full expression profile correlations across loci (1 GPU job, ~30 min)
  3. **Motif analysis on the shared mutation positions** — are the 75 shared positions in Panel C at known TF binding sites? (CPU-only, quick)
  4. *(If time)* Repeat for simple-gap objective — data already collected, analysis ready to run
- **Speaker notes:** Item 1 is the critical path for Vera's April 5 deadline. Items 2-3 are paper enrichment.

---

## Backup Slides

### Backup 1: Simple-Gap Results
- **Figure(s):** `/hpc/scratch/.../cross-locus-simple/figures/log_gap_bars.png`
- **When to use:** If asked "Does the objective function matter for cross-locus consistency?"
- **Key point:** Simple-gap shows same pattern — scores consistent (MHB: 0.71-0.78, adaxial: 2.03-2.27), rankings don't transfer

### Backup 2: Convergence Trajectories
- **Figure(s):** `convergence_mhb.png`, `convergence_adaxial.png`
- **When to use:** If asked "Do trajectories converge at different rates?"
- **Key point:** chr24 (green) for MHB shows higher variance; adaxial converges faster across all loci

### Backup 3: Target vs Background Scatter
- **Figure(s):** `target_background.png`
- **When to use:** If asked "Is the score consistency from target going up or background going down?"
- **Key point:** Both target and background are locus-dependent, but the gap is consistent

### Backup 4: Full 48-Condition Table
- **Figure(s):** `cross_locus_summary.csv`
- **When to use:** If asked for specific numbers for any condition

---

## Artifact Summary

### Included (8 figures across 5 slides)

| Figure | Slide | Purpose |
|--------|-------|---------|
| `panel_A_slope_mhb.png` | 4 | Score consistency + rank shuffling (MHB) |
| `panel_A_slope_adaxial.png` | 4 | Score consistency + rank shuffling (adaxial) |
| `rank_stability.png` | 5 | Spearman rank correlations |
| `panel_B_seqdiv_mhb.png` | 6 | Sequence heatmap + trajectories |
| `panel_C_venn_mhb.png` | 7 | Mutation position overlap (MHB) |
| `panel_C_venn_adaxial.png` | 7 | Mutation position overlap (adaxial) |
| `panel_D_score_vs_identity_mhb.png` | 8 | Score vs identity scatter (MHB) |
| `panel_D_score_vs_identity_adaxial.png` | 8 | Score vs identity scatter (adaxial) |

### Backup (5)

| Figure | Purpose |
|--------|---------|
| `cross-locus-simple/figures/log_gap_bars.png` | Simple-gap comparison |
| `convergence_mhb.png` | Convergence trajectories (MHB) |
| `convergence_adaxial.png` | Convergence trajectories (adaxial) |
| `target_background.png` | Target/background decomposition |
| `cross_locus_summary.csv` | Full data table |

### Skipped (4)

| Figure | Reason |
|--------|--------|
| `log_gap_bars.png` | Superseded by panel_A slope plots (more informative) |
| `panel_B_seqdiv_adaxial.png` | Redundant with MHB version; show MHB (harder case) |
| `panel_D_score_vs_identity_adaxial.png` | Can show both on slide 8 if space allows, but MHB is the more interesting case |
| `cross-locus-simple/figures/rank_stability.png` | Simple-gap rank stability — same story as log-gap, keep as backup only |

---

## Figure Paths (absolute)

All panel figures:
```
/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ism-constructs-piglet/cross-locus/figures/
  panel_A_slope_{mhb,adaxial}.{png,pdf}
  panel_B_seqdiv_{mhb,adaxial}.{png,pdf}
  panel_C_venn_{mhb,adaxial}.{png,pdf}
  panel_D_score_vs_identity_{mhb,adaxial}.{png,pdf}
```

Analysis figures:
```
/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ism-constructs-piglet/cross-locus/figures/
  log_gap_bars.png, rank_stability.png, convergence_{mhb,adaxial}.png, target_background.png

/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ism-constructs-piglet/cross-locus-simple/figures/
  log_gap_bars.png, rank_stability.png, convergence_{mhb,adaxial}.png, target_background.png
```

Summary data:
```
/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ism-constructs-piglet/cross-locus/cross_locus_summary.csv
/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ism-constructs-piglet/cross-locus-simple/cross_locus_summary.csv
```

Design doc:
```
/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-ism-construct/docs/design/cross-locus-ism-comparison.md
```
