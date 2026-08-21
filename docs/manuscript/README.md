# AgenticCRE Manuscript — Drafting Workspace

This directory is the **prose-evolution layer** for the AgenticCRE paper. Compile-ready
LaTeX lives in the separate `agenticCRE-manuscript` repo (which is git-synced to Overleaf).

> ## Drafting does not happen here (2026-08-17)
>
> **Prose drafting moved to Claude Cowork plus Overleaf.** Do not start writing manuscript
> text into this directory. It stays for the machine-readable and provenance material that
> the code produces and that the paper cites — the CRE-DesignBench scoring spec, the
> figure provenance, the code audit, the V1 plan.
>
> The `manuscript-drafts` branch was deleted on 2026-08-17. It was 0 commits ahead of
> `main`, had no remote, and its worktree was already gone, so nothing was lost; its
> content is on `main`.
>
> **Which repo holds the LaTeX.** The live source is
> `github_repos/manuscript-agentic-reg-seq-design` (remote `royerlab/manuscript-agentic-reg-seq-design`).
> `github_repos/agenticCRE-manuscript` is a **stale May-2026 Overleaf clone** whose sections
> are roughly a fifth the size, and whose Overleaf remote returns 401 from HPC. Several
> pointer docs below still name the stale one; a session that follows them edits a
> near-empty manuscript. Both repositories' full git history is bundled locally at
> `analysis/manuscript-history-bundles/` (gitignored, see its README).

## What lives here

- `v1-plan-2026-08-03.md` — **open this first.** Locked V1 decisions, the defect ledger, the
  quotable-evidence table, MUST-DO and NOT-TO-DO-NOW. Supersedes `paper-plan.md`.
- `v1-triage-2026-08-19.md` — the 16-day delta on top of that plan: the five open PI decisions,
  the must-not-print register, and the 12-day schedule to the 2026-08-31 draft.
- `paper-plan.md` — **superseded** (2026-05-03; still names CODA and calls Methods an "empty
  stub"). Kept for history; read the V1 plan instead.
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
