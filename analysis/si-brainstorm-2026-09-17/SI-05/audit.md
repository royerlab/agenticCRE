# SI-5 materials and regeneration audit — 2026-09-17

The current checkout supports a genuine-data discussion draft. It does not need fake plots. The prior August plan is stale on several material points: all three picks have scored rows, the figure scripts are tracked in this checkout, and all 146 upstream source-file references currently exist.

## Scope and exact source locations

Audited checkout: `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/.worktrees/si-brainstorm-2026-09-17` (branch `si-brainstorm-2026-09-17`, inherited SI branch commit `6ceb266`). Source theme: `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/.worktrees/si-brainstorm-2026-09-17/analysis/pareto_master_mhb`. The sibling implementation also survives at `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-pareto-mhb/scripts/pareto_master_mhb/` on `pareto-master-mhb` (`ca0e247`). Current-checkout scripts are used as the reference because some now have configurable input roots.

The consumed files below are tracked and not ignored in the audited checkout:

- `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/.worktrees/si-brainstorm-2026-09-17/analysis/pareto_master_mhb/metrics.csv` — 146 deduplicated rows and source-file paths; drives panel A.
- `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/.worktrees/si-brainstorm-2026-09-17/analysis/pareto_master_mhb/manifest.csv` — 161 pre-deduplication rows; verifies sequence identities and source provenance.
- `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/.worktrees/si-brainstorm-2026-09-17/analysis/pareto_master_mhb/picked3/picked3_summary.csv` — all three selected sequences and their metrics; drives panel B.
- `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/.worktrees/si-brainstorm-2026-09-17/analysis/pareto_master_mhb/motif_family/all_seqs_mhb_score.csv` — all-candidate motif summaries; drives panel C.
- `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/.worktrees/si-brainstorm-2026-09-17/analysis/pareto_master_mhb/motif_scan_all/motif_hits_per_sequence.csv` — saved individual motif hits; 248 selected rows are frozen locally for score verification.

`data/source_provenance.json` records exact copied-file SHA-256 hashes. `data/source_asset_inventory.csv` records every file's absolute path, byte count, tracked state, and ignored state under this theme. There are 32 existing PDF/PNG panel files among 48 theme files. Existing master scatter, picked-three scatter, individual motif maps, combined motif maps, motif-family heatmap, and ranking plots remain usable as alternate layouts.

## Code and source survival

All eight scripts in `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/.worktrees/si-brainstorm-2026-09-17/scripts/pareto_master_mhb` (01_build_manifest.py through 08_master_scatter_picked3.py) are tracked and not ignored. Reference copies of 02_plot_scatter.py, 05_mhb_grammar_scan.py, and 07_picked3_export.py are preserved locally. They are provenance, not required dependencies of the new build.py.

All 146 `metrics.csv:source_path` references resolve to files as of this audit. These are row references, not necessarily distinct files. `data/upstream_availability.csv` provides the exact absolute file path, existence, nearest Git root, tracked flag, and ignored flag for each candidate. Of those references, 46 point to tracked files in agenticCRE-auto-design, 77 to ignored files in agenticCRE-seed-exploration, 7 to ignored files in the main agenticCRE worktree, and 16 to files outside any Git worktree. This corrects the earlier claim that upstream sources are gone, while retaining the preservation risk for files outside version control.

The current manifest builder defaults to results/ directories and supports AGENTICCRE_AUTODESIGN_DIR, AGENTICCRE_SEED_EXPLORATION_DIR, and AGENTICCRE_CROSS_LOCUS_DIR. Source existence does not prove a default full rebuild will reproduce the manifest: roots still need configuring, and plain-ISM inputs have a separate default location. Full upstream generation, model inference, and motif scanning were not rerun. No new experiment is needed to regenerate this discussion draft.

`docs/analysis/pareto_master_mhb.md` is still absent from this checkout but exists in the sibling pareto worktree. No theme README is present. The new audit/caption supply local context without modifying the scientific source theme.

## Numeric corrections and verification

- Manifest: 161 rows; master metrics: 146 unique sequences, with 130 MHB_default, 8 pIGLET14a, and 8 pIGLET24b rows.
- Recomputed log gap is ln[(T + 0.1)/(B + 0.1)] for every row; maximum absolute discrepancy is 4.44e-16.
- All three picks join by both exact seq_id and exact DNA sequence to master metrics and manifest. T, B, simple gap, and log gap match. Their grammar values agree with the all-candidate motif table.
- **Correction to August snapshot:** AD-exploit-her5_c1_C is scored in metrics.csv (line 50), manifest.csv (line 38), and all_seqs_mhb_score.csv (line 9): T 2.8507028; B 1.0333565; simple gap 1.8173463; log gap 0.9568597953443091; weighted motif score 19.0. It is not an unscored placeholder.
- Weighted motif scores, positive/negative hit counts, and total hit counts independently reproduce for all three picks by running score_hits_table on the frozen 248 hit rows. Totals are 77/88/83; scores are −2.5/22.5/19.0.
- The overall maximum log gap is ISMloc-pIGLET14a-endogenous_sox19a at 1.305603411951044. Its insertion locus differs from all three picks; it is not presented as a universal best design.
- The manuscript tuple T=4.21, B=0.94, gap=3.27 remains unrelated to these selected rows. It is not used in the draft.

## Figure design and remaining limitations

Panel A separates loci on shared axes and recomputes the non-dominated set within each locus, rather than reusing the pooled Pareto flags. Panel B shows both target and background predictions plus the precisely defined log gap. Panel C uses a count heatmap and labels weighted motif scores as heuristics. All three panels use real saved computational outputs. No simulated observations, fabricated error bars, invented uncertainty, or missing-data replacements are included.

Legacy EBFP scaffold classification is inherited from the prior project audit rather than reconstructed from every run in this bounded pass. Mixed loci, uneven candidate counts, heterogeneous campaign provenance, and motif-scanner/heuristic interpretation prevent causal claims. This figure supports discussion of recorded choices and evidence provenance; it is not proof of performance on the current reporter scaffold or of motif regulatory function.

## Rebuild and deliverables

From this directory run `/home/yang-joon.kim/.conda/envs/gReLu/bin/python build.py` (or a Python environment with matplotlib, pandas, and NumPy). The script reads only frozen local CSVs, checks candidate counts, locus totals, log-gap arithmetic, and exact pick matches, and writes SI-05.pdf, SI-05.png, and SI-05.svg. PDF fonts and SVG text remain editable. Generated PNG was visually inspected; one top-panel annotation spacing issue was fixed. The PDF is a single page. caption.md and metadata.json accompany the figure.
