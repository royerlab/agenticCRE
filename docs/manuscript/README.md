# AgenticCRE Manuscript — Drafting Workspace

This directory is the **prose-evolution layer** for the AgenticCRE paper. Compile-ready
LaTeX lives in the separate `agenticCRE-manuscript` repo (which is git-synced to Overleaf).

## What lives here

- `paper-plan.md` — single source of truth for target journal, figure list, section ↔
  source mapping, and status tracker. Open this first when resuming work.
- `figure-provenance.md` — for each manuscript figure, the source script, dataset, key
  parameters, and producing commit. Updated whenever a figure is regenerated.
- `sections/*.md` — section-by-section markdown drafts and outlines. Polished prose is
  copied into the matching `sections/*.tex` in the manuscript repo.

## What does NOT live here

- Compile-ready LaTeX (`main.tex`, `sections/*.tex`, `*.sty`, `*.bib`) → manuscript repo.
- Final figure PDFs as referenced by `\includegraphics` → manuscript repo `figures/`.
- Half-formed scratch outside the paper scope → keep in your own notes, not in
  versioned project docs.

## Why the split

The manuscript repo's `master` branch is an Overleaf leaf — every file there is visible
in the Overleaf project tree (and on the laptop's Dropbox-synced copy). Working drafts
clutter that view and risk surprising co-authors. Keeping prose evolution on the
agenticCRE side also colocates it with the data, scripts, and reports that justify
each claim.

## Workflow

1. **Draft**: edit `sections/*.md` here; reference results docs under `docs/research/`,
   `docs/design/`, and `docs/auto-design/` for source material.
2. **Refine**: when a section paragraph is ready, copy the polished prose into
   `agenticCRE-manuscript/sections/<section>.tex`.
3. **Sync**: in the manuscript repo, `git pull` before edits, `git push` after — the
   discipline lives in `agenticCRE-manuscript/CLAUDE.md`.
4. **Figure**: regenerate from a script under `scripts/` or `notebooks/`, copy the final
   PDF into `agenticCRE-manuscript/figures/<FigName>/`, and update
   `figure-provenance.md` with the script path and commit hash.

## Status

This scaffold was created on 2026-05-03. The manuscript is in early-outline stage —
introduction and results have bullet-point skeletons in the LaTeX repo; methods,
discussion, and supplementary are empty stubs.
