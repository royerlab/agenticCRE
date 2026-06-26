# Artifact Index — the central map of efforts → outputs

**Purpose.** One place to find *where each effort's outputs live*, without physically duplicating them. Per the CLAUDE.md "Artifact centralization & public-repo hygiene" rule, **committed** artifacts are summaries only (HTML/`.md`/figures/`final_sequences.fasta`/small CSVs/`master_report.json`); **heavy/regenerable** data (raw run logs, npz/h5ad, large CSVs, SLURM logs) stays **gitignored on the HPC filesystem**. This doc is the map between the two. It is a **living index** — update it when you promote a worktree (`/finish-worktree`) or finish an effort.

Related maps: [`docs/manuscript-figure-index.md`](manuscript-figure-index.md) (cross-worktree figure catalog). Per-effort detail also lives in the assistant memory topic files.

## Where the heavy (gitignored) data lives

| Location | What | Gitignored by |
|---|---|---|
| `analysis/<theme>/outputs/` *(in the theme's source worktree)* | per-theme raw run outputs (trajectory CSVs, npz, scan tables) | `analysis/*/outputs/` |
| `results/` *(repo worktrees, on disk)* | older / direct-tool run dirs (designs, promoter scans, eval runs) | `results/` |
| `logs/`, `logs/agent_sessions/` | agent session logs | `logs/` |
| `/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/` | shared-NFS run roots (agent demos, eval, polygraph, reproducibility) | not in repo |

Each `analysis/<theme>/README.md` records the regen command for its `outputs/`.

## Committed analysis themes (`analysis/<theme>/`)

Each is a promoted effort: `README.md` + curated `figures/` (committed); heavy raw under that theme's `outputs/` (gitignored, in the source worktree). "✓seq" = committed `sequences/` bundle.

| Theme | What it is | Committed | Source worktree / heavy outputs |
|---|---|---|---|
| `autodesign-mhb` | AutoDesign V3–V9 (LLM-outer + ISM-inner) MHB designs | README, figures, ✓seq | `agenticCRE-auto-design` (`wip/v9-archive`); `auto_design/`, `results/` |
| `biologist-peaks-distal` | `peaks_from_de_genes` + `score_motif_windows`; pax2a recovery | README, figures | `agenticCRE-biologist-peaks-distal`; `analysis/biologist-peaks-distal/outputs/` |
| `crested` | CREsted DeepZebraFish accessibility oracle (gated, Phase-2) | README, ✓seq | `agenticCRE-crested`; `results/` |
| `design-seq-examples` | LPM/drl, notochord/tbxta, hematopoietic designs (paper tissues) | README, figures, ✓seq | `agenticCRE-design-seq-examples`; `results/` |
| `directed-evo-celltypes` | directed-evolution celltype designs @16hpf | README, figures | `results/directed_evo_celltypes_16hpf/` |
| `endogenous-promoter-baseline` | endogenous promoter baseline (paper baseline #68) | README, figures | `results/all_promoters_*_analysis/` |
| `eye-enhancer-neuron` | eye/neuron enhancer designs @24hpf (paper tissue #65) | README, figures, ✓seq | `results/eye_enhancer_24hpf*/` (several versions) |
| `fastseqprop-optimization` | FastSeqProp (STE/Gumbel) vs ISM | README, figures | main worktree; `results/fastseqprop_*` |
| `ledidi-vs-ism` | Ledidi vs ISM optimizer comparison | README, figures | `agenticCRE-optimizer-deep-dive` / benchmark worktrees |
| `mhb-motif-scan` | MHB TF-grammar motif scan (SOX/HMX/TCF-LEF) | README, figures | `mhb-motif-scan` outputs |
| `mhb-optimizer-benchmark` | unified 6-method optimizer head-to-head (PR #197) | README, figures, ✓seq | `agenticCRE-mhb-optimizer-benchmark` / `optimizer-deep-dive` |
| `mhb-pareto-landscape` | MHB Pareto landscape (146-candidate master) | README, figures | `agenticCRE-pareto-mhb` (`pareto-master-mhb`) |
| `mhb-seed-exploration` | MHB seed study (16 conditions) | README, figures | `agenticCRE-seed-exploration` |
| `pareto_master_mhb` | original master-Pareto pipeline + 3 wet-lab picks | (legacy, no README) | `agenticCRE-pareto-mhb`; `analysis/pareto_master_mhb/` |
| `peaks-parts-list` | V3 motif-centered 200bp × 7 tissues × 2 checkpoints | README, figures, ✓seq | `agenticCRE-peaks-parts-list` |
| `seed-exploration` | seed-exploration Pareto sweep (20 seeds × 4 obj) | README, figures | `agenticCRE-seed-exploration` (`seed-exploration-pareto`) |

## Committed example demos (`examples/<demo>/`)

End-to-end agent demos — summaries only (HTML + `.md` + small CSVs + `master_report.json`); raw logs gitignored on HPC (their scratch run dirs).

| Demo | What | Key committed files | Raw run dir (HPC) |
|---|---|---|---|
| `mhb_16hpf_demo_run` | run-2 full pipeline (biologist→sweep→comp-bio→Pareto) | `run2_full_pipeline_trace.html`, `README.md`, `master_report.{json,md}`, `ranked_candidates.csv`, `ism_*.csv` | `scratch:…/mhb_16hpf_demo/20260609_222328_bd405893/` |
| `mhb_16hpf_biologist_pre_ism` | biologist discovery (DE genes + chosen peaks), pre-ISM | `biologist_reasoning_trace.html`, `master_report.{json,md}` | `logs/zebrafish_mhb_16hpf_pre_ism/` (main) |
| `canonical_mhb_3seeds` | M6 canonical MHB agent demo (job 32058696) | reports + transcript | `scratch:…` / `agenticCRE-m6.3-bundle` |
| `canonical_mhb_role_based_smoke` | role-based pipeline smoke (all 4 roles) | reports | run scratch |
| `drl`, `tbxta`, `hematopoietic_vasculature_promoter` | LPM/drl, notochord, hematopoietic design walkthroughs | `.py` + `.md` + outputs | `results/` (design-seq-examples) |

## Worktrees (efforts) — pointer

~50 worktrees exist (sibling dirs `agenticCRE-<name>`). Most map to a theme above by name (`agenticCRE-<theme>`). Active/parked status and per-effort detail are tracked in the assistant memory topic files and via the `worktree-status` skill. Worktrees are **never deleted** (they retain CSVs/logs past PR lifecycle) — so a worktree's own `analysis/<theme>/outputs/`, `results/`, and `logs/` are the canonical heavy-data home until promoted or regenerated.

## Maintenance

- Promote a finished worktree with **`/finish-worktree`** (`scripts/sync_worktree_artifacts.py`) → curated artifacts land in `analysis/<theme>/` on `main`; then add/refresh its row above.
- Keep heavy raw data gitignored; this doc points at it, never copies it.
- When adding an example demo, commit summaries only (HTML/`.md`/small CSV/`master_report.json`) — see `.gitignore` `examples/**/*.json|*.jsonl` rule.
