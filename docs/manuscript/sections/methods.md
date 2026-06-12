# Methods

**Status.** Empty stub. The corresponding `methods.tex` in the manuscript repo is also empty.

**Target length.** Brief Communication: short main Methods (~500 words) with detail in
Supplementary Methods. Standard article: full Methods.

## Outline

### Agent architecture

- Claude Agent SDK orchestration (model versions used; `claude-sonnet-4-5`, `claude-opus-4-7`).
- Master orchestrator + sub-agents (biologist, AI/ML engineer, computational
  biologist) — see `docs/architecture/sdk-architecture.md`.
- 4 in-process MCP servers wrapping ~41 tools.
- Hooks for reasoning capture and audit-trail logging.
- Source: `src/agenticcre/agent.py`, `src/agenticcre/sdk_agents.py`,
  `src/agenticcre/mcp/*`, `src/agenticcre/hooks.py`.

### Oracles

- **DanioDecima.** Zebrafish single-cell expression-from-sequence model. Checkpoint
  path in `agenticCRE/CLAUDE.md`. 524 kb input window, 304 cell types per timepoint.
- **CODA / Malinois.** Gosai et al. *Nature* 2024. K562, HepG2, SKNSH cell lines.
  200 bp window. Artifact path in `agenticCRE/CLAUDE.md`.

### Optimizers

- **In-silico mutagenesis (ISM).** Greedy single-base-change directed evolution.
  Default optimizer.
- **Similarity-weighted ISM, multi-init ISM.**
- **Ledidi (gradient editing).**
- **FastSeqProp (CODA optimization).**
- Source: `src/agenticcre/sdk/tools/`.

### Objective functions

- 9 objective modes implemented in `optimize_sequence()`: simple, similarity_weighted,
  min_gap, hybrid_ratio, two_phase, bent_min_gap, bent_mean_gap, bent_offtarget_gap,
  log_gap.
- **Default: log_gap** (selected via the 8-way benchmark in §2). Definition + math:
  see `docs/research/MHB-benchmark.md`.

### Seeds and starting sequences

- Random sequences.
- Endogenous promoters / enhancers (from atlas peaks).
- ATAC-peak-derived seeds (`docs/design/peak-seed-analysis.md`).
- Insertion-site flanking context (`MHB_default` chr4, `pIGLET14a` chr14,
  `pIGLET24b` chr24).

### Datasets

- **Zebrahub Multiome ATAC.** Paths in `agenticCRE/CLAUDE.md`. 640K peaks, 28 cell
  types × 6 timepoints.
- **Zebrahub scRNA-seq atlas.** For Decima-based predictions.
- **CisBP motif library.** For motif scanning.

### Evaluation

- **Plan-quality eval.** N=TBD biological targets; expert-gold-standard scoring on
  oracle, objective, seed-strategy axes (see `agenticCRE-manuscript/project-positioning-strategy.md`
  Eval 1).
- **Clarifying-dialogue eval.** Eval 2 in same doc.
- **Reproducibility eval.** N=10 independent runs per prompt (Eval 3).
- **Sequence-level metrics.** Specificity (target − background), log-gap, per-celltype
  expression profile, motif preservation.

### Compute

- HPC SLURM cluster (CZ Biohub). H200 GPUs for optimization runs.
- Per-run resource recommendations: see `agenticCRE/slurm-resources.md` (memory file)
  and `CLAUDE.md` SLURM resource monitoring workflow.

### Code and data availability

- **Code.** `https://github.com/royerlab/agenticCRE` (license: TBD).
- **Data.** Zebrahub atlas paths; figure regeneration scripts referenced in
  `figure-provenance.md`.

## TODOs

- [ ] Decide Methods length (Brief Comm vs. standard article).
- [ ] Pin model checkpoint hashes / dates.
- [ ] Author wet-lab section if any wet validation is included.
- [ ] Citations for every tool / dataset / package — pull from `paperpile.bib`.
