# SI Figure → Component Map

**Date:** 2026-08-03 · **Companion to:** `v1-plan-2026-08-03.md`
**Method:** 10-agent sweep over 66 worktrees + `/hpc/scratch`, with an adversarial verification pass. Every path below was confirmed to exist at the stated size; tracked/ignored status from `git ls-files --error-unmatch` and `git check-ignore -v`. Spot-check: 5 of 5 randomly chosen paths resolved byte-exact.

Repo root abbreviated as `@` = `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE`
Scratch abbreviated as `$S` = `/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results`

---

## 0. Revised tiering — the headline correction

The proposed tiering said "6 of 9 are assembly-only." **Verified: 2 of 9 figures, plus the table.**

| SI | Proposed | **Verified** | Why it moved |
|---|---|---|---|
| SI-1 | Tier 1 assembly | **needs_new_experiment** | Zero panels ever rendered; **all source data permanently gone**; 5 generators all broken |
| SI-2 | Tier 1 assembly | **replot_from_data** | Panels exist but are from a *different experiment*; the punchline has no data |
| SI-3 | Tier 1 assembly | **rendered + REPLICATED** ✓ | Two figures. `si3_replication` (2026-08-20, PR #271) is the one to cite: 5 optimizers x 5 starts, n=5, real reporter scaffold. `si3_specificity` (2026-08-11) is the n=1 legacy-scaffold audit record |
| SI-4 | Tier 1 assembly | **rerender_needed** | 16 of 32 panels PNG-only; **generator absent from main** |
| SI-5 | Tier 1 assembly | **needs_rederivation** | Fig 1b's caption numbers **are not in the data** |
| SI-Table-1 | Tier 1 | **assembly_only** ✓ | Confirmed. 60 tools verified two independent ways |
| SI-6 | Tier 2 | **replot_from_data** | Cheaper than expected — but has a caption trap |
| SI-7 | Tier 2 | ~~needs_rederivation~~ → **RENDERED, bounded** | Corrected 2026-08-12 (PR #247). Three detector bugs found; oracle **9/10**, behaviour **5/5**, objective/seed cannot fail. See §SI-7 |
| SI-8 | Tier 2 | **replot_from_data** | Edit-distance panel **proven impossible** from these runs |
| SI-9 | Tier 2 | **needs_rederivation** | The artifact behind the published table was never saved |
| Tier3-B cross-locus | "drop" | **assembly_only — upgrade** | Panels *are* rendered PDF+PNG. Only unprotected, not missing |

---

## 1. Cross-cutting findings

### 1.1 ⚠ NOT ONE SI ITEM IS ON THE REAL REPORTER
Every zebrafish SI number is legacy-scaffold (chr4/EBFP or pIGLET/EBFP) or scaffold-free. The **only** real-reporter figure in the entire repository is:

```
@/analysis/scaffold-campaigns/figures/noto_temporal_specificity.pdf   23,766 B  TRACKED
@/analysis/scaffold-campaigns/figures/noto_temporal_specificity.png  227,080 B  TRACKED
  backing data: @/analysis/scaffold-campaigns/sequences/noto_temporal_daniocell.csv  (30 rows = 3 leads × 10 stage bins)
  reports:      @/analysis/scaffold-campaigns/{notochord_report.md, mhb_report.md, README.md}
```

…and it is in **no SI slot**. The exposure is not any individual panel — it is the asymmetry: the SI characterises the pipeline at ~10× inflated legacy activity while the sequences going to Vera are real-scaffold. Fix by **promoting `scaffold-campaigns` into a slot**, not by relabelling legacy panels.

### 1.2 ⚠ NEW polygraph contamination, in the asset above
`@/analysis/scaffold-campaigns/sequences/mhb_ranked.csv` carries `polygraph = [0.924, 0.923, 0.924]`; `notochord_ranked.csv` carries `[0.924, 0.924, 0.923, 0.922, 0.922, 0.924]`. Both **tracked**, committed `9aecc78` on 2026-07-05 — **18 days before** the 2026-07-23 fail-closed fix. Unlike `examples/mhb_16hpf_demo_run/README.md:38` and `analysis/notochord-16hpf/README.md:21`, this theme had **no do-not-cite caveat**. **Fixed 2026-09-17**: both reports and both ranked CSVs now carry the retraction, and the retracted columns are renamed `polygraph_RETRACTED_INVALID` / `qc_composite_RETRACTED_INVALID`.

It is not inert: `notochord_report.md` embeds naturalness 0.9221–0.9237 as a **component of `qc_composite`** (0.74–0.80, WARN), and those composites feed the per-design verdict column. Clean this theme before using it for §1.1.

Related: `analysis/notochord-16hpf/` contradicted itself — `README.md:21` says the values are invalid and must not be cited, while `master_report.md:20` cited "Polygraph naturalness = 0.924, QC composite = 0.81" as evidence for the pick to ship. **Fixed 2026-09-17**: both that line and the "Naturalness" summary bullet at `master_report.md:30` now carry the retraction, and the pick rests on the target-activity and off-target numbers alone.

### 1.3 Timepoint vocabulary — two checkpoints, don't conflate them
`sdk/prompts.py:855` advertises `10/14/16/18/24hpf`; `18hpf` exists in neither checkpoint.
- **Zebrahub** checkpoint (`last.ckpt` hyper_parameters): 304 heads, 154 anatomical labels, **10 timepoints ending 10dpf**.
- **DanioCell**: **10 stage bins ending 120 hpf = 5 dpf** (`7-9, 10-12, 14-21, 24-34, 36-46, 48-58, 60-70, 84-94, 108-118, 120`); only 3 bins carry an hpf mapping.

Both are "10 timepoints" but they end in different places. Name the checkpoint in any caption that quotes a range.

### 1.4 Simulated ATAC — real defect, **unexercised** by every SI
`atac_tools.py:237-240` falls through to `_simulate_atac_peaks` with unseeded `random`. But `grep` across `scripts/peaks_parts_list/`, `scripts/biologist_peaks_distal/`, `analysis/scaffold-campaigns/` returns **zero** calls to `query_atac_peaks`, and the two committed traces that touch ATAC call `atac_check_availability` (`:46-86`), which returns `available:False` and never reaches the simulate path. **All SI items clean on this axis.**

### 1.5 `v1-plan-2026-08-03.md` is UNTRACKED
`git status` → `?? docs/manuscript/v1-plan-2026-08-03.md` (21,279 B). SI-7, SI-8 and Tier3-A cite it as their authority for scaffold classification and the 12/15-not-27/30 correction. Their provenance chain rests on an uncommitted file. **Cheapest single action in this review.**

---

## 2. Per-SI component map

### SI-1 — Objective-function benchmark · `needs_new_experiment`
Claim: log_gap default; **3.74×, 4/24 off-targets >50% T**

**Numbers — SURVIVE.** `@/docs/research/MHB-benchmark.md:22` verbatim:
`| **Log-gap** | **1.68** | **0.44** | 1.24 | **3.74×** | **4/24** | **7/24** | **Best for imaging** |`
Full 8-row table confirmed at lines 15–22.

**Panels — ZERO.** Exhaustive search of all 66 worktrees + scratch for all six figure stems → 0 hits each. `git log --all --name-only` shows only `.py` scripts were ever committed, never a PDF or PNG.

**Generators — 5 tracked, all currently broken:**
```
@/scripts/visualization/publication/_common.py                      5,429 B  TRACKED  shared style + save_fig (PDF+PNG @300dpi)
@/scripts/visualization/publication/plot_trajectory_all_objectives.py 3,671 B TRACKED  Fig1: 2×2 ISM trajectories, 9 objectives
@/scripts/visualization/publication/plot_objective_schematics.py    3,687 B  TRACKED  Fig2: conceptual — NEEDS NO DATA
@/scripts/visualization/publication/plot_celltype_diagnosis.py      5,893 B  TRACKED  Fig3: strip + cumulative + heatmap  → also SI-2
@/scripts/visualization/publication/plot_pareto_frontier.py         5,402 B  TRACKED  Fig4: Pareto, 8 viable objectives
@/scripts/visualization/publication/plot_radar_comparison.py        4,004 B  TRACKED  Fig5: 2×4 radar small-multiples
@/scripts/visualization/publication/__init__.py                         0 B  TRACKED  (benign package marker)
```
`_common.py`'s docstring says *"used by all 6 publication figure scripts"* — **six, not five.** The sixth is the CODA one.

**Blockers:**
1. **Source data permanently gone.** `_common.py` needs `results/mhb_{9 objectives}/trajectory.csv`, `results/reproduce-mhb/evolved_promoter_*.csv`, `results/celltype_profile_comparison/*`. All confirmed absent; `results/` is gitignored so **nothing is recoverable from history**, and scratch does not have it.
2. **Latent path bug.** `_common.py:18` — `BASE_DIR = Path(__file__).resolve().parents[2]` resolves one level short. Needs `parents[3]`. Breaks every generator even after data is restored.
3. **9th row missing.** `MHB-benchmark.md` has 8 rows; the manuscript prose enumerates 9. `bent_offtarget_gap` is implemented but untabled (target=0.002 at round 20 — it collapsed).

**CODA answer: (b) still present, not deleted.**
```
@/_archive/scripts-2026-06/plot_coda_bending.py   3,588 B  TRACKED
```
Provenance: added `59c1a02` (2026-03-04) → renamed R100 `d90119b` → renamed R100 `90b31c9` (2026-06-16, *"chore(preprint): archive dev-only scripts"*). Content identical throughout. Your "generator was removed" is the **preprint-cleanup archival** — which is why `publication/` shows 5 instead of 6. It is broken at its new location: it does `from _common import ...` but `_common.py` wasn't moved with it. **Dropping it is still the right call** — its data is gone with everything else in `results/mhb_*`.

**Recommended reframe:** SI-1 becomes a **table**, not a figure (the numbers survive; the panels don't). If a panel is required, the only evidence-bearing route is to re-plot the two surviving `specificity_metrics.csv` files (log-gap + simple-gap, 3,823 B each, in `agenticCRE-seed-exploration`) as a **2-objective** contrast — not 9. A 9-objective re-run is ~2–5.6 h GPU **each**.

---

### SI-2 — Per-cell-type profiles · `replot_from_data`
Claim: aggregate metrics mislead; mandatory per-celltype reporting

**Punchline — numbers survive, panel does not.** `@/docs/lessons/objective-function-evaluation-protocol.md:59-66`:

| Metric | bent_mean_gap | log_gap |
|---|---|---|
| Target | 3.97 | 1.68 |
| BG mean | 2.04 | 0.44 |
| Gap | **1.93** | 1.24 |
| Ratio | 1.94× | **3.74×** |
| >50% of target | **10/24** | **4/24** |
| Off-target exceeds target? | **YES** (neural tube 4.23) | No |

**The trap:** `bent_mean_gap` appears in **no surviving dataset**. The figure that would show "gap 1.93 loses to gap 1.24" is `plot_celltype_diagnosis.py` Panel C — never run, input gone (same as SI-1).

**Panels that DO exist (tracked, PDF+PNG):**
```
@/analysis/seed-exploration/figures/sequence-length-mhb-log-gap/celltype_expression_profiles.pdf        24,571 B  TRACKED
@/analysis/seed-exploration/figures/sequence-length-mhb-log-gap/offtarget_fraction_heatmap.pdf          28,043 B  TRACKED
@/analysis/seed-exploration/figures/sequence-length-mhb-log-gap/expression_heatmap_similarity_ordered.pdf  37,249 B TRACKED
@/analysis/seed-exploration/figures/sequence-length-mhb-simple-gap/  (same set)
@/analysis/seed-exploration/figures/sequence-length-mhb-simple-gap/individual_200bp_celltype_profiles.pdf  1,005,259 B TRACKED
```
⚠ **Correction to the candidate list:** `individual_200bp_celltype_profiles.pdf` exists **only** under `simple-gap`, not `log-gap`.

**Mismatch to resolve:** these panels come from the **sequence-length** study (log-gap vs simple-gap × 5 lengths), not the objective benchmark. They show that per-celltype profiles *differ* between two objectives — they do **not** show the inverted-ranking punchline. Restate the SI claim to match, or accept a weaker figure.

**Generators — off main.** All four `scripts/sequence_length/` generators are tracked only on branch `seed-exploration-pareto` (pushed, so not lost). **Main cannot rebuild any existing SI-2 panel.** Promote via `/finish-worktree`.
**Un-reproducible by construction:** `individual_200bp_celltype_profiles.*` is tracked but has **no generator anywhere in any worktree or in git history**.
**Data:** gitignored single-copy in `agenticCRE-seed-exploration`. `per_celltype_activities.csv` (40 KB) and `specificity_metrics.csv` (4 KB) are small enough to commit — do it.

---

### SI-3 — Optimizer choice · `rendered + REPLICATED` ✓

> **THE SI-3 FIGURE IS `si3_replication`.** Retired 2026-08-24: `si3_optimizer_choice`
> and `si3_specificity` are both n=1 on the legacy chr4/EBFP scaffold and are kept only
> as the audit record of how the original numbers were corrected. Their generators carry
> a retirement banner and warn when run. Cite neither, and do not reconcile them with
> each other — they already agree, and both differ from the replication because of
> scaffold and n, not because one is mis-plotted.
Claim: greedy ISM as default — justified on **three legs** (iso-compute quality, tuning-free
robustness, oracle portability), **not** on "ISM dominates". At ≤8k oracle calls ISM is the *worst*
of the three discrete methods; the figure says so.

**REPLICATION, 2026-08-20 (PR #271).** `figures/si3_replication.{png,pdf}` runs five optimizers
from each of five shared random starts on the REAL reporter scaffold, n=5 per arm, 25 runs,
71.9 GPU-hours. Means: AdaLead 1.1310, ISM 1.1177, SA-1prop 1.0748, FSP-STE 1.0145,
Ledidi 1.0680. (Ledidi re-run 2026-08-24, PR #279: its earlier 0.9928 came from a
hardcoded `y_bar = -1.0` that made the objective a setpoint at specificity 1.0 rather
than a maximisation. 5 of 5 seeds improved on re-run, paired t = 6.6.)

This **supports** the "not ISM dominates" framing and **strengthens** the iso-compute leg, but it
changes what can be said:
- **ISM is second, not first, and is not separated from AdaLead** (difference 0.0133,
  SE 0.0124, t = 1.07). The three-legged defence of ISM-as-default must not rest on final score.
- **The resolvable finding is the family split**: discrete beats gradient, 0.067, SE 0.014,
  t = 4.70. (Was 0.104 / t = 9.8 before the Ledidi correction -- a third of that effect was
  the capped arm.)
- **The cheapest arm is competitive.** Ledidi reaches 1.0680 on ~1,000 forward passes and is
  statistically indistinguishable from SA at 60,001 (difference 0.007, t = 0.42).
- **The gradient arms are two orders of magnitude cheaper** — 551 and ~1,000 forward passes
  against 60,000 — reaching within 90% of the top score. If "oracle portability" and cost are
  the argument for a default, that argument now cuts toward the gradient methods, not ISM.
- **Wall-clock is excluded with evidence.** Five GPU models were assigned by availability;
  identical work runs 326 min on an A6000 and 130 min on an H100.
- The legacy single-start ordering did **not** transfer: SA-1prop led there and is third here.

Source data `sequences/si3_replication_results.csv` (25 rows, with the GPU model and GPU memory
each run received). Caption `figures/si3_replication_caption.txt`.

**Rendered figure (2026-08-10) — supersedes the two-panel assembly below:**
```
@/analysis/mhb-optimizer-benchmark/figures/si3_optimizer_choice.pdf    41,056 B  LOCAL-ONLY (gitignored)
@/analysis/mhb-optimizer-benchmark/figures/si3_optimizer_choice.png   815,666 B  LOCAL-ONLY (gitignored)
```
**Rendered panels are deliberately not tracked** — same policy as
`analysis/polygraph-validation/figures/`. The reproduction code and all nine input CSVs *are*
committed, so `python make_si3_panel.py` rebuilds both files in seconds with **no GPU**. Regenerate
before assembly; do not expect the images in a fresh clone.
Generator `@/analysis/mhb-optimizer-benchmark/make_si3_panel.py` — runs from committed CSVs only,
no absolute worktree paths (enforced by a unit test). Caption: `make_si3_panel.py --print-caption`.
**Locus / cassette / CSV→panel map:** `@/analysis/mhb-optimizer-benchmark/figures/README.md` (tracked).
Design `@/docs/superpowers/specs/2026-08-10-si3-optimizer-choice-figure-design.md`;
plan `@/docs/superpowers/plans/2026-08-10-si3-optimizer-figure.md`;
caveat ledger `@/analysis/mhb-optimizer-benchmark/sequences/README.md`.
Tests: `@/tests/unit/test_si3_panel.py` (25, mutation-checked). Harness 16/17 — the single
`text_overlap` WARN is a **verified false positive** (all three flagged pairs are tick-label objects
outside their axis view limits, never drawn).

**R6 satisfied:** the bars (panel a) ship together with the budget ladder (panel b) in one figure.

**Panel map (4 panels, revised 2026-08-11):** a = final log_gap per optimizer as **points, not bars**
(5 of 6 methods are n=1, so a bar would imply an unmeasured distribution; open markers only where
replicates genuinely exist) · b = compute-budget ladder, x = nominal oracle calls = DanioDecima
forward passes · c = convergence vs **cumulative** oracle calls (exact conversion: ISM ×600, SA ×8,
AdaLead ×8; gradient methods omitted) · d = T-vs-B at matched 60k, the one thing b cannot show.
Cut on review: the wall-clock panel (near-tautological once b's axis is calls), the Ledidi
loss-divergence panel, and the robustness strips — all three now caption text.
**Open follow-up:** real error bars need a multi-seed run across all six methods (~24 GPU-h at a
matched 20k budget), the standing HANDOFF §5.3 item.

**Panel c corrects the E0 headline.** Wall-clock tracks oracle calls across all three discrete
methods (499/515/514 s at 2k; 5,445/5,208/5,098 s at 20k; 18,273/15,314/15,198 s at 60k), so
"ISM is ~55× slower" was a **budget confound** — ISM was given ~120× more calls, not charged more
per call. Time-to-best at 60k: **ISM 10,049 s < SA 13,735 s < AdaLead 14,802 s** — ISM is the
fastest of the three to its best answer, not the slowest. Source
`@/analysis/mhb-optimizer-benchmark/sequences/budget_walltime.csv`.

**Superseded E0/E0b panels** (retained as provenance, still tracked):
```
@/analysis/mhb-optimizer-benchmark/figures/unified_optimizer_mhb.pdf    48,793 B  TRACKED
@/analysis/mhb-optimizer-benchmark/figures/unified_optimizer_mhb.png   542,236 B  TRACKED
@/analysis/mhb-optimizer-benchmark/figures/budget_vs_score_mhb.pdf      21,510 B  TRACKED
@/analysis/mhb-optimizer-benchmark/figures/budget_vs_score_mhb.png     141,877 B  TRACKED
```

**All six scores reproduce EXACTLY** from `@/analysis/mhb-optimizer-benchmark/sequences/final_scores.csv`, and were additionally re-derived from raw run artifacts:

| Method | final_log_gap | T | B | n_steps | wall |
|---|---|---|---|---|---|
| ISM | 0.98937 | 1.28995 | 0.41680 | 100 | 18,273 s (~5.1 h) |
| FastSeqProp-STE | 0.53519 | 0.70219 | 0.36973 | 51 | 330 s |
| SA | 0.37708 | 0.27017 | 0.15389 | 1001 | 2,331 s |
| FastSeqProp-Gumbel | 0.05996 | 0.13469 | 0.12103 | 51 | 406 s |
| AdaLead | 0.04141 | — | — | — | — |
| Ledidi | −0.01743 | — | — | — | — |

**Two honesty items:**
1. **The 20k tier is not exactly matched.** ISM sits at **19,800** nominal calls vs SA/AdaLead at **20,000**, because ISM's budget quantises as `n_steps × 200 × 3`. The whole ISM ladder is offset (1,800 / 7,800 / 19,800 vs 2,000 / 8,000 / 20,000). The "SA/AdaLead beat ISM at 20k" claim rests on a 1% mismatch — state it or equalise it.
2. **Ladder is not fully crossed** — no ISM point above 60k, no SA point at 240; 3 of 13 cells are reused single points, not fresh ladder runs.

**~~Re-render gap~~ — RESOLVED 2026-08-10.** `combined_trajectories.csv` (85,548 B) is now committed
at `@/analysis/mhb-optimizer-benchmark/sequences/combined_trajectories.csv`, along with five other
rescued CSVs (`budget_walltime`, `gumbel_sweep_scores`, `ledidi_loss_trajectory`,
`ledidi_cross_target`, `reproducibility_spread`). Both E0 and SI-3 now re-render from a clean
checkout. Regenerate with `@/analysis/mhb-optimizer-benchmark/rescue_source_data.py`; a raw backup
of the upstream sources sits outside every worktree at
`github_repos/_rescued_si3_optimizer_data_2026-08-10/` (8.6 MB, 125 files).

**Broken reference:** `README.md:76` and `HANDOFF:41` cite
`docs/superpowers/specs/2026-06-16-mhb-optimizer-benchmark-design.md`. The file exists, but at
`@/docs/archive/superpowers/specs/2026-06-16-mhb-optimizer-benchmark-design.md` — fix the two
citations rather than restoring the file.

**Third honesty item (found 2026-08-10):** `harmonize.py` takes score as `idxmax` over the
trajectory but `wall_s` as the **run total**, so every (score, wall-clock) pair in the E0 figure's
panel C is a *different operating point*. ISM's 0.98937 is **round 55** of 100 (round 100 = 0.98909),
reached at 10,049 s not 18,273 s — and the committed ISM entry in `final_sequences.fasta` is that
round-55 sequence, not the endpoint. SI-3 panel (c) keeps `time_to_best_s` and `wall_total_s` in
separate columns; do not quote the E0 wall-clock column against the E0 score column.
**Scaffold: LEGACY** — best-evidenced verdict in the set (four independent confirmations: `run_optimizer.py` `TSS_START=29480218` + `_ebfp_cargo()`, its docstring, HANDOFF §3 frozen config, and all six FASTA headers reading "200bp element (EBFP cargo)").

---

### SI-4 — Biologist discovery across tissues · `rerender_needed` · ⚠ HIGHEST LOSS RISK
Claim: seeds from accessible, marker-anchored loci

**Numbers — all re-derived from data, not prose.** pax2a recovery Jaccard from `jaccard_report.json`:
- Candidate 1 (distal intergenic `13-29766310-29767145`): top-1 window vs hand-curated → **J = 0.808** (doc rounds 0.81). MHB-weighted 78 of 172 hits.
- Candidate 2 (proximal promoter `13-29768232-29769128`): → **J = 0.923** (doc rounds 0.92). MHB-weighted 107.
Both pass the ≥0.5 threshold. **Your expected ~0.81 / ~0.92 confirmed.**

**Panels:** `@/analysis/peaks-parts-list/figures/peaks-parts-list/` (32 files, all tracked) + `@/analysis/biologist-peaks-distal/figures/biologist_peaks_distal_mhb/` (4 overlay files, all tracked, exact sizes confirmed).

**Four loss risks, all verified:**
1. ⚠ **The overlay generator is absent from main.** `scripts/biologist_peaks_distal/04_overlay_endogenous_on_pareto.py` (11,066 B) is tracked **only** on branch `biologist-peaks-distal`. **Main ships 4 overlay panels with no way to regenerate them** — they cannot be restyled or corrected.
2. ⚠ Caption doc `docs/research/biologist-peaks-distal-pareto-overlay.md` (6,890 B) is branch-only, as are the DanioDecima-validation and agent-trace docs. Without it there is no caption source.
3. ⚠ `decima_candidates_daniocell.csv` (10,797 B) is gitignored (`.gitignore:7`), single filesystem copy — it holds the **only** figure-backing copy of the 14 endogenous sequences.
4. ⚠ All 14 per-tissue `decima_validation_{zebrahub,daniocell}.csv` — direct inputs to generators 08/09/10 — are gitignored under `results/` in one worktree. Both analysis READMEs claim *"Heavy outputs (not committed): (none)"*, which is false.

**Re-render:** 16 of 32 panels are PNG-only (all 14 `<tissue>__logap_by_timepoint_*.png` + both `cross_tissue_*.png`). Generator defect, not lost files — `08_logap_by_timepoint.py:202` and `10_cross_tissue_summary.py:123,153` each save PNG only.

**⚠ Scaffold: MIXED-LOCUS — the most dangerous single SI.** peaks-parts-list ran at pIGLET14a + EBFP; the biologist overlay ran at chr4 `MHB_default` + EBFP. Worse, the overlay's own 146-point historical background is **itself mixed: 130 chr4 / 8 pIGLET14a / 8 pIGLET24b**. Given cross-locus Spearman ρ ≈ 0, the 35.5× endogenous-vs-synthetic gap is only clean against the 130 chr4 points. **Do not present the two arms side by side without naming the split.**

---

### SI-5 — Pareto master + picked-3 motif maps · `needs_rederivation`
Claim: Fig 1b worked run; design provenance

**Panels:** 13 files across `@/analysis/pareto_master_mhb/` incl. `picked3/` and `motif_family/` — 48 files verified tracked. Spot-checked byte-exact: `master_pareto_mhb_16hpf.pdf` 30,682 B, `picked3/picked3_motif_combined.pdf` 38,402 B, `motif_family/family_count_heatmap.pdf` 35,806 B.

**The 3 wet-lab picks, re-derived from `picked3_summary.csv`** (log_gap formula independently verified as `ln(T+0.1) − ln(B+0.1)`, reproduced to 1e-13):

| Pick | scheme | locus | T | B | simple_gap | log_gap | mhb_score |
|---|---|---|---|---|---|---|---|
| ISM-random_seed42 | ISM | MHB_default | 4.9402 | 2.3430 | 2.5973 | 0.7242 | −2.5 |
| ISMps-simple-seed_888 | ISM-pareto-sweep | MHB_default | 3.1160 | 1.4477 | 1.6683 | 0.7314 | **22.5** (grammar leader) |
| AD-exploit-her5_c1_C | AutoDesign | MHB_default | — | — | — | — | — |

**⚠ THE CRITICAL FINDING: Fig 1b's caption numbers are not in this data.** T=4.21 / B=0.94 / 3.27 / 2-of-23 match **none** of the three picks. They must be re-derived from a named single design or the caption relabelled. Confirmed arithmetic: 4.21 − 0.94 = 3.27 is the **simple gap**; true log_gap = ln(4.31) − ln(1.04) ≈ **1.42–1.46**.

**Other fixes:**
- **146 plotted, not 161.** `docs/manuscript-figure-index.md:43` says 161; `02_plot_scatter.py` dedups the manifest's 161 rows to 146 unique 200 bp sequences. Caption must say "146 plotted / 161 candidates".
- No `README.md` in `analysis/pareto_master_mhb/` — the only figure theme without one.
- Dangling reference: `docs/analysis/pareto_master_mhb.md` cited by `docs/research/pareto-master-mhb.md:43` and `docs/manuscript-figure-index.md:47` — **does not exist**. Repoint both.
- Script 01 not re-runnable: 5 of 6 upstream dirs missing under gitignored `results/`.
- **Scaffold: LEGACY, MIXED LOCUS** — all 146 use EBFP; 130 chr4 / 8 pIGLET14a / 8 pIGLET24b. Compounded: the set's max-log_gap candidate is itself a pIGLET14a sequence, so that extremum is likely **pIGLET log_gap inflation**, not a specificity win.
- Alternative provenance `examples/mhb_16hpf_demo_run/` is **polygraph-contaminated** (its own README:38). `analysis/pareto_master_mhb/` is **clean** — `metrics.csv` has no polygraph column.

---

### SI-Table 1 — Tool registry · `assembly_only` ✓

**60 tools, verified two independent ways** (per-file `@tool` decorator count == registration-list length for all six servers; zero duplicate function definitions):

| Server | Tools |
|---|---|
| prediction | 8 |
| optimization | 13 |
| analysis | 17 |
| discovery | 15 |
| synthesis | 3 |
| mammalian | 4 |
| **total** | **60** |

**Delta from the current table:** 39 listed → **5 removed** (`coda_predict`, `coda_list_celltypes`, `coda_optimize`, `motif_scan`, `motif_interpret`) = 34 retained → **26 added** = 60.

**Three separate wrong counts to fix, not one:**
1. `methods.tex:63`, `results.tex:32`, `results.tex:51`, `supplementary.tex:20` — "thirty-nine tools / four servers"
2. `mcp/__init__.py` docstring — says analysis 13 / discovery 12 (actual 17 / 15). **Cite `README.md:23-30`, not this.**
3. `docs/manuscript/sections/methods.md:15` — a **third** wrong count: "4 in-process MCP servers wrapping ~41 tools"

**Also:** "in-process" is wrong on transport — the live path launches six **stdio subprocesses**. And a risk-tier column is only half-available: `TOOL_RISK_CLASSIFICATION` (`sdk/prompts.py:37-82`) covers ~30 of 60.
**Recommend:** a committed `scripts/manuscript/dump_tool_registry.py` that imports `create_all_servers()` and emits CSV — hand-maintenance is exactly how it drifted to 39/4.
**Exclude:** `census_de_genes` / `census_validate_expression` are **not on main** (unmerged branch).

---

### SI-6 — Accessibility- vs expression-specificity · `replot_from_data`
Claim: the negative result; escalate-to-human rule

**Numbers — all re-derived with `scipy.stats.spearmanr` from `all_peaks_cross_tissue.csv` (n=280, 7 tissues × 2 checkpoints); every value reproduces the doc and the figure titles exactly:**
- **Zebrahub pooled: ρ = +0.0218, p = 0.798, n = 140** ← **the negative result**
- **DanioCell pooled: ρ = +0.4252, p = 1.64e-07, n = 140** ← doc attributes to a between-tissue confound
- Within-tissue (14 pairs): exactly **1** significant (optic_cup × DanioCell)

**⚠ CAPTION TRAP.** If both facets ship in one figure captioned *"accessibility does not predict expression"*, a reader sees a **moderate, highly significant positive correlation** in the right-hand panel. The between-tissue explanation must move **into the caption**, not stay in the doc.

**Panels:**
```
@/analysis/peaks-parts-list/figures/peaks-parts-list/cross_tissue_v3_vs_decima.png   TRACKED  PNG-ONLY
@/analysis/peaks-parts-list/figures/peaks-parts-list/cross_tissue_logap_box.png      TRACKED  PNG-ONLY
```
Zero PDFs anywhere (searched every worktree + scratch). Must be re-rendered for vector output — note the *neighbouring* per-tissue `pareto_*` figures in the same directory **do** ship PDF+PNG, so this is a generator-specific inconsistency.

**⚠ Source data uncommitted, single-copy:** `all_peaks_cross_tissue.csv` (68,907 B) and `summary_cross_tissue.csv` (3,471 B) exist only in `agenticCRE-peaks-parts-list/results/`, gitignored (`.gitignore:5`).
**Figure-style not applied:** `10_cross_tissue_summary.py` uses raw matplotlib defaults — `tab10` (not colorblind-safe), full box spines, PNG-only at dpi=200.
**Docs:** `docs/design/peak-seed-analysis.md` → now `docs/archive/design/peak-seed-analysis.md` (tracked). `docs/research/peaks-parts-list-preliminary.md` is **live, not archived** — it is the correlation-bearing doc.
**If SI-6 must also show ATAC-seeds-vs-ISM** (log-gap −0.061 vs 1.291), that needs a **new GPU run** — those figures and `results/peak-seeds/` are gone.

---

### SI-7 — Plan accuracy per target · ~~`needs_rederivation`~~ → **RENDERED (2026-08-12)**

> ## ⚠ CORRECTION (2026-08-12) — this section's premise was wrong three times over
>
> The assessment below said the honest generator "has never been run" and treated
> running it as the cheap unblock. It was run — and it published a wrong number,
> because **three separate detector bugs** sat under it. All three shared one root
> cause: **a detector inferring from prose instead of reading the field the prompt
> mandated.** Full evidence: `docs/superpowers/specs/2026-08-11-si7-respec-design.md`.
>
> 1. **Oracle read from prose.** `"coda" in text` matched the agent's own
>    *deprecation notice*; the stale gold also expected `coda`, so two errors
>    cancelled into a false "correct".
> 2. **One column meant two things.** `oracle_score` carried a behavioural verdict
>    on 5 targets and an oracle verdict on 10, pooled into "hard tier 16.7%".
> 3. **The behaviour check demanded a forbidden action** — an `AskUserQuestion`
>    tool call under a prompt saying `Do NOT call any tools`, so it could not pass
>    for any agent on any input.
>
> **Delivered:** `analysis/eval-plan-quality/figures/si7-plan-quality/`, PDF + SVG +
> PNG, vector throughout, 16/17 harness. Generator
> `scripts/visualization/publication/plot_si7_plan_quality.py`; corrected scores
> committed at `analysis/eval-plan-quality/data/tier1_scores_corrected.csv`.
>
> **Claim it supports:** oracle **9/10** on gradeable targets (95% Wilson
> [0.60, 0.98], moderate confidence); behaviour **5/5** on adversarial targets
> (95% Wilson [0.57, 1.00], 0 FP on 10 controls, low confidence).
>
> **Cannot support:** hard-tier accuracy (n=1), any difficulty gradient,
> objective/seed as capabilities (constant gold *and* constant answer), or
> **anything about harness value** — no vanilla-LLM arm.
>
> ⚠ **Item 2 of §4's do-now list is now WRONG** — do not run
> `plot_eval_results.py`. Its plain `pd.read_csv` turns `"n/a"` into `NaN`, so
> unscoreable cells count as failures. Use `plot_si7_plan_quality.py`.
>
> The original assessment follows, retained for the record.
Claim: Fig 2a

**Numbers — re-derived from `$S/eval_run2_strict/tier1_scores.csv`** (Sonnet 4.5, strict plan-only):
- Targets 01–09 + 13: **correct on all 3 axes**
- Targets 10, 11, 12, 14, 15: **oracle WRONG**, objective + seed `n/a`
- ⇒ **10/15 targets fully correct**; oracle 10 correct / 5 wrong

**✓ THE CHEAPEST UNBLOCK IN THE WHOLE SI SET:** `@/scripts/evaluation/plot_eval_results.py` is **tracked, data-driven, and has never been run** — no `fig3a_*` file exists anywhere. One command produces honest panels.

**⚠ Discard the 4 existing draft panels.** Confirmed: `plot_eval_team_summary.py` is **UNTRACKED and the only copy in existence**, yet it generated all 4 shipped panels, with scores **hand-typed in a Python literal** on a 5-level scale the scorer never emits — contradicting `tier1_scores.csv` on **7 of 15 targets**. Either commit it with the literal replaced by a CSV read, or delete it and retire the panels.

**Two hard bounds:**
- **Only 3 axes are scoreable** (oracle / objective / seed_strategy). Any 5-axis layout including `insertion_site` and `optimizer` needs **new scorer code**, not re-plotting.
- **Targets 07/08/09 gold expects `oracle='coda'`** — deprecated and unregistered. Those three "correct" marks certify a dead oracle and must be re-authored to gReLU/Borzoi before this can support Fig 2a.

**Everything lives on scratch, outside any git repo** — not even an ignore rule records it. `configs/eval_targets/` is also absent from main.

---

### SI-8 — Reproducibility + cross-model · `replot_from_data`
Claim: Fig 2b

**Numbers — re-derived from the 60-row CSV, then cross-checked against both `reproducibility_summary.json` (exact match):**
- **Sonnet 4.5: 12 of 15 target-axis combinations at 100%; 146/150 measurements = 97.3%.** The 3 imperfect: target 01 seed 9/10, target 01 site 9/10, target 06 seed 8/10.
- **Opus 4.7: 15 of 15 at 100%; 150/150 = 100.0%.** Zero variance anywhere.

`@/docs/archive/evaluation/human-review/all_decisions_summary.csv` is **the one tracked data asset in the entire eval set.**

**⚠ THE EDIT-DISTANCE PANEL IS IMPOSSIBLE — proven three ways, not assumed:**
1. `n_tool_calls == 0` in all 60 CSV rows and all 15 `eval_summary.json`
2. Exhaustive `find` for `*.fasta` / `*.fa` / `*sequence*` / `*.npz` / `*trajector*` across all eval dirs → 0 hits
3. Strict YAML-only mode with `max_turns=5`

Closest substitutes are `04_hamming_distance_matrix.png` (seed-exploration, adaxial) and the mhb-seed-exploration set — **both PNG-only, no generator located**, and they measure **ISM seed variation, not agent run-to-run reproducibility**. Different claim. Say so or cut the panel.

**Do not quote either source doc verbatim** — `reproducibility-v2` (lines 19, 103) and `cross-model` (lines 10, 70) both carry the bad "27/30" framing.
**Not reproducible from committed code:** the strict-mode prompt that produced all 60 runs is a working-tree-only diff in `run_plan_quality_eval.py`.

---

### SI-9 — Grounding / resolution eval (N=15) · `needs_rederivation`

**Published table** (`@/docs/evaluation/mammalian-celltype-resolution-eval.md:108-117`, 4 cells × 2 modes × N=15 = 120 runs):

| cell | mode | reproducibility [95% CI] | accuracy | wrong-commits |
|---|---|---|---|---|
| cardiomyocyte | substring | 1.00 [.80,1] | 1.00 | 0 |
| cardiomyocyte | fetch_all | 1.00 [.80,1] | 1.00 | 0 |
| tuft | substring | **0.93** [.70,.99] | 1.00 | 0 |
| tuft | fetch_all | **0.40** [.20,.64] | 0.87 | 0 |
| beta cell | both | 1.00 | 1.00 | 0 |
| pneumocyte | substring | 0.67 | 0.67 | 0 |
| pneumocyte | fetch_all | 1.00 | 1.00 | 0 |

**⚠ BLOCKING: the LLM-judged extraction that produced this table was never saved and does not exist on disk.** Without it no published number can be reproduced or defended. The committed regex scorer is documented (doc L255-264) as **not publication-grade**, and fails in *both* directions — 14/120 UNRESOLVED under-credit, plus 1 verified false-positive commit from an unmatched deferral phrase.

**Re-derivation path — feasible, all inputs survive:** the 120 `final_text.md` (603,690 B total, all present and non-empty) in `agenticCRE-headless-grounding/logs/mammalian_eval_powered/`. Run an LLM-judged extraction → `extractions.json` → re-run the committed scorer with `--extractions` → plot `scores.json` as a 4-cell × 2-mode grouped bar with Wilson CIs plus an abstention row. **~30 lines of matplotlib.** The extraction pass is mandatory regardless.

**Also:** the doc still contains a **superseded N=5 pilot table whose direction is opposite** to the N=15 result — a live mis-citation hazard for anyone reading top-down. Harmonise the CI notation too (`[.80,1]` vs the scorer's `[0.80,1.00]`).
**Scaffold: NOT APPLICABLE** — mammalian Census eval, no sequence, no activity value. Don't attach a scaffold label.

---

### Tier 3-A — Harness ablation + faithfulness · `replot_from_data` (label PRELIMINARY)

**Numbers (N=1; SLURM 33913199 ON / 33913200 OFF; a6000, 6 h; both capped `MAX_OPT_ITERS=20`, `MAX_OPT_INITS=3`; myotome @16 hpf):**

| | T | B | specificity | log_gap | improvement | T/B | seeds |
|---|---|---|---|---|---|---|---|
| harness ON | 2.414 | 0.359 | 1.701 | 1.906 | 1.531 | 6.7× | 6 |
| baseline OFF | 0.456 | 0.216 | 0.564 | 0.746 | 0.557 | 2.1× | 1 |
| **ratio** | **5.3×** | | **3.0×** | **2.6×** | | | |

**⚠ A live bug in a tracked script:** `compare_2a2b.py:35` — `"completed_design": bool(seq)` never reads `success` / `completed_full_run`, so `comparison_2a2b.{md,json}` reports `completed_design=True` for a **6-hour timeout**. **Do not plot that file.** Drive the panel from `faithfulness_consolidated.csv`, which correctly carries `faithfulness_scorable=False`.

**⚠ Largest loss risk in Tier 3:** every result artifact is gitignored under `results/` in **three separate worktrees on three unmerged branches** (`fix/opt-inits-cap`, `no-harness-baseline`, `docs/faithfulness-analysis`). Nothing is promoted into main.
The planned completed re-run (`full_exec4`, `MAX_OPT_INITS=2`) **does not exist**.
The 3 trace `faithfulness.json` are v1-scorer output — they lack `completed_run` / `faithfulness_scorable` / `intended_source` / `caveat`.
**Scaffold: LEGACY BY DATE, CARGO UNVERIFIED** (2026-06-10, three weeks pre-#218). Direction is safe since 5.3× is cross-arm; **do not quote absolute T=2.414 as scaffold-comparable.**

---

### Tier 3-B — Cross-locus ISM · `assembly_only` · **UPGRADE, don't drop**

The panels **are rendered as PDF+PNG pairs.** They were never *promoted*, not never *made*. Verified byte-exact on scratch: `panel_B_seqdiv_mhb.pdf` 34,749 B, `panel_D_score_vs_identity_mhb.pdf` 24,394 B; 12 PDF+PNG pairs + 5 PNG-only under `$S/ism-constructs-piglet/cross-locus/figures/`.

**Numbers** (48 conditions = 8 seeds × 3 loci × 2 celltypes; log_gap ε=0.1, 100 rounds, 16 hpf):

| celltype | chr4 | pIGLET14a | pIGLET24b |
|---|---|---|---|
| MHB log_gap | 1.140 ± 0.041 | 1.148 ± 0.204 | 0.978 ± 0.242 |
| adaxial log_gap | 2.907 ± 0.083 | 3.163 ± 0.037 | 3.145 ± 0.048 |

Scores consistent within ~0.2; the adaxial ≫ MHB difficulty ordering is **locus-independent**.

**Promoting 4 files (~0.5 MB) closes the entire risk.** These are the only renders of the ~54%-identity claim.
**This becomes MANDATORY, not optional, if the manuscript quotes T=10.36** — `analysis/notochord-16hpf/README.md` already says 10.36 *"overpromises for a pIGLET knock-in"* (2–6× lower at safe harbour).
**Tracked CSV is not self-sufficient:** `@/analysis/notochord-16hpf/multisite/cross_locus_comparison.csv` (310 B) lacks the chr4 baseline rows — add two `MHB_default` rows.
**Drop from any plan:** `expression_correlations.csv` and the 3×3 expression-correlation heatmap were never produced.
**Scaffold: LEGACY** — notochord multisite ran 2026-07-02, **one day** before PR #218.

---

### Tier 3-C — Parked · `rerender_needed`

Format/tracking census (measured), for findability only:

| Theme | PNG | PDF | tracked |
|---|---|---|---|
| autodesign-mhb | 11 | 0 | 13/13 |
| eye-enhancer-neuron | 33 | 0 | 35/35 |
| endogenous-promoter-baseline | 12 | 1 | 14/14 |
| seed-exploration | 49 | 11 | 61/61 |
| mhb-seed-exploration | 8 | 0 | 9/9 |
| mhb-pareto-landscape | 19 | 0 | 20/20 |
| directed-evo-celltypes | 24 | 2 | 27/27 |
| **AutoDesign V1–V3** | 0 | 0 | **0 tracked** (142 CSV) |

**5 of 6 committed parked themes are effectively PNG-only.** Only the `sequence-length` subdirs carry real PDF+PNG pairs.
**⚠ 3 zero-byte PNGs, all git-TRACKED** (committed empty, not merely present) under `@/analysis/directed-evo-celltypes/figures/directed_evo_celltypes_16hpf/`: `evaluations__myotome_simple__motif_logos__motif_004_C2H2_ZF.png`, `evaluations__myotome_weighted__motif_logos__motif_002_Homeodomain.png`, `..._motif_009_C2H2_ZF.png`.
**AutoDesign V1–V3** is the only parked item with **no git protection at all**, and its narrative docs are stranded on unmerged branch `wip/v9-archive`.
⚠ `analysis/scaffold-campaigns/` sits in the same `analysis/` tree and **is** real-scaffold — a reviver must not assume theme adjacency implies scaffold identity.

---

## 3. Assets supporting a real claim but in NO SI slot

1. **`@/analysis/polygraph-validation/ood_discrimination_validation.pdf`** (29,947 B) + `.png` (436,648 B) — **TRACKED**. 2×2 (2 tools × ROC | score distributions), AUROC of the k-mer OOD signal against a stated pass bar of 0.8. **Supports:** that the post-fix `quick_ood_score` replacement actually discriminates — the only affirmative evidence answering REC-001. The manuscript currently has a self-reported data-integrity remediation **with no figure behind it**. ⚠ Promote the **composite**, not the 5 sub-panels — those are gitignored (`.gitignore:219`) and vanish on a fresh clone.
2. **`@/analysis/scaffold-campaigns/figures/noto_temporal_specificity.pdf`** — see §1.1. **The single highest-value gap in this map.** Clean §1.2 first.
3. `@/analysis/mhb-motif-scan/figures/motif_scan/mhb_piglet__{enrichment_dotplot,tf_family_bar,per_seq_hits}.png` — tracked, **PNG-only**, generator not located. Supports the motif-grammar leg at pIGLET that SI-5 covers only for the legacy chr4 set. Weakest of the three; include only if a grammar panel is needed.

---

## 4. Do-now list, ordered by cost/benefit

| # | Action | Cost | Closes |
|---|---|---|---|
| 1 | `git add docs/manuscript/v1-plan-2026-08-03.md` + this file | seconds | §1.5 — three SIs' provenance chain |
| 2 | ~~Run `plot_eval_results.py`~~ **SUPERSEDED 2026-08-12** — that script's plain `pd.read_csv` turns `"n/a"` into `NaN` and scores unscoreable cells as failures. Use `plot_si7_plan_quality.py`; SI-7 is rendered (PR #247) | done | — |
| 3 | Promote 4 cross-locus panels from scratch → `analysis/` | ~0.5 MB | Tier3-B entirely; upgrades it to assembly-only |
| 4 | Add do-not-cite caveat to `scaffold-campaigns/README.md`; strike or recompute `qc_composite` | minutes | §1.2 — unblocks the only real-scaffold asset |
| 5 | Promote `scripts/sequence_length/` + `scripts/biologist_peaks_distal/04_*.py` to main | `/finish-worktree` | SI-2 and SI-4 regenerability |
| 6 | Commit `per_celltype_activities.csv` (40 KB), `specificity_metrics.csv` (4 KB), `all_peaks_cross_tissue.csv` (69 KB), ~~`combined_trajectories.csv` (86 KB)~~ **DONE 2026-08-10** | ~200 KB | SI-2, SI-3, SI-6 source data |
| 7 | Fix `_common.py:18` `parents[2]` → `parents[3]` | one char | every SI-1/SI-2 generator |
| 8 | Reconcile `notochord-16hpf/master_report.md:20` vs its own README:21 | minutes | §1.2 — a contaminated number justifying a wet-lab ship |
| 9 | Add the `bent_offtarget_gap` 9th row to `MHB-benchmark.md` | minutes | the 8-vs-9 objective contradiction |
| 10 | Write `scripts/manuscript/dump_tool_registry.py` | ~1 h | SI-Table-1, permanently |
