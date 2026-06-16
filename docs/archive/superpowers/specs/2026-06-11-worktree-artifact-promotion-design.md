# Worktree Artifact Promotion — Design Spec

- **Date:** 2026-06-11
- **Status:** Draft (awaiting user review)
- **Author:** Yang-Joon Kim + Claude
- **Topic:** Centralizing durable knowledge from feature worktrees into `main` at PR time

## Problem

Analysis artifacts (figures, docs, design bundles, results) are produced freely in feature
worktrees, but they get stranded there. A cross-worktree sweep on 2026-06-11 found:

- **`results/`, `figures/`, `prediction/`, `agent_test/`, `reports/`, and all `*.pptx` are git-IGNORED**
  whole directories — anything written there can never be committed without `git add -f`. Whether a
  file is committable depends on **which directory** it lands in, not its type.
- **`docs/` and `analysis/` are NOT broadly ignored and ARE committable** — the 31
  `analysis/pareto_master_mhb/` figures are tracked. This is the pattern to generalize.
- **689 MiB of uncommitted artifacts across 16 of 45 worktrees**, but ~657 MiB of that is in `main`
  and is *regenerable heavy data* (a 147 MB promoter CSV, `.npz`/`.h5ad` caches). The **unique
  durable knowledge in feature worktrees is only ~30–40 MiB** — trivially committable.
- **No automation exists** (no Claude/git hooks; PRs via manual `gh pr create`; worktree removal
  manual). But strong conventions exist: "main = single source of truth for docs", the
  never-delete-worktrees hard rule, the catalog-first precedent (`docs/manuscript-figure-index.md`),
  and the `finishing-a-development-branch` skill's PR-open step as a clean trigger.

Consequence: when a stale worktree is eventually cleaned up, its figures/analyses vanish, and work
gets repeated because nobody can find prior results.

## Goals

1. When a worktree wraps up, its **durable knowledge** (analysis docs, curated headline figures,
   small design bundles) lands in `main`'s git so it survives, is greppable, and is on GitHub.
2. **Heavy regenerable data** is standardized in location but stays out of git (no bloat, no loss of
   reproducibility) — discoverable via a committed pointer.
3. The process is **repeatable and low-friction**, triggered at PR-open, and **never deletes**
   worktrees, branches, or source artifacts.
4. A **one-time backfill** salvages the durable knowledge already stranded in the 16 worktrees.

## Non-Goals

- No git hooks (shared `hooksPath` affects all 47 worktrees; untracked files don't trip pre-push).
- No git-LFS (`.git` is 78 MB; committed set is a few MB of small PNG/PDF — plain git is fine).
- No deleting worktrees/branches or bulk-deleting scratch (honors the never-delete hard rule).
- No change to `*.pptx` gitignore policy (slides stay cataloged-but-uncommitted) unless requested
  separately.
- Not migrating existing experiment scripts to write to the new location — the promotion step adapts
  to wherever data currently is.

## Decisions (resolved with user, 2026-06-11)

| Axis | Decision |
|------|----------|
| Durable knowledge destination | **Commit to `main`'s git** |
| Heavy regenerable data | **Leave in place (gitignored), committed manifest pointer** |
| Enforcement mechanism | **Helper script + `/finish-worktree` skill** (no git hook) |
| Backfill | **One-time backfill now** of the 16 worktrees holding unique artifacts |
| Commit path | **Promote on the feature branch → reaches `main` via the normal PR** (no direct-to-main commits) |
| Per-theme layout | **Self-contained `analysis/{analysis_theme}/`** with a gitignored `outputs/` subfolder |
| Docs placement | **Theme `README.md` local**; cross-cutting lessons → `docs/` tree |

## Directory Layout

Each promoted experiment becomes a self-contained theme directory. `{analysis_theme}` is a
filesystem-safe kebab-case slug (e.g. `seed-exploration`, `ism-adalead-mhb`, `fastseqprop-sweep`),
mirroring the existing `analysis/pareto_master_mhb/`.

```
analysis/{analysis_theme}/
├── README.md      ✓ committed   theme manifest: summary, provenance, pointer to raw
│                                outputs (worktree path) + how-to-regenerate command
├── figures/       ✓ committed   curated headline figures (≤ ~15; PDF/vector preferred)
├── sequences/     ✓ committed   design bundles: final_sequences.fasta, master_report.{json,md},
│                                ranked_candidates.csv, manifest.csv
└── outputs/       ✗ gitignored  raw/heavy run outputs: npz / h5ad / multi-MB csv / SLURM .out|.err
```

- **One gitignore change:** add `analysis/*/outputs/` to `.gitignore`.
- Cross-cutting prose (methods, reusable lessons, reference) still goes under `docs/research`,
  `docs/lessons`, or `docs/design` per the existing convention. The theme `README.md` is the local,
  experiment-specific writeup; it links out to any `docs/` lesson rather than duplicating it.
- **Cleanup note (separate, optional):** `.gitignore` line 7 (`analysis/biologist_peaks_distal_mhb/`)
  ignores an entire theme dir and line 22 ignores `analysis/pareto_master_mhb/master_pareto_picked3.*`
  — both contradict the "`analysis/` is committable" principle. Flag for the user; not auto-changed.

## Routing Policy (taxonomy → destination)

| Category | Examples | Destination |
|---|---|---|
| **A. Docs** (`.md`) | analysis writeup → theme `README.md`; reusable lesson/methods | `analysis/{theme}/README.md` (local) or `docs/<subtree>/` (cross-cutting) — committed |
| **B. Curated figures** (≤~15, PDF/vector preferred) | headline Pareto / trajectory / motif plots | `analysis/{theme}/figures/` — committed |
| **D. Design bundles** (small text) | `final_sequences.fasta`, `master_report.{json,md}`, `ranked_candidates.csv`, `manifest.csv` | `analysis/{theme}/sequences/` — committed |
| **C. Heavy regenerable** | `.npz`, `.h5ad`, multi-MB CSV matrices, SLURM `.out/.err` | stay where written (gitignored); a row in theme `README.md` records path + regen cmd. New runs may target `analysis/{theme}/outputs/`. |
| **E. Scratch/logs** | `.lock`, `__pycache__`, raw session logs | ignored; pruned only after being summarized into a Category-A doc |

Figure curation is human-driven (the script cannot tell "headline" from "diagnostic"): the
`/finish-worktree` skill presents candidates and the human selects; the script promotes the explicit
include-list. Docs and bundles are auto-detected but still confirmed by the human (honors the
"ask before moving docs/slides" rule).

## Components

### 1. `.gitignore` change
Add `analysis/*/outputs/`. (Surgical; coexists with existing `analysis/` lines.)

### 2. `scripts/sync_worktree_artifacts.py`
Pure-stdlib CLI; the load-bearing mechanism. Contract:

```
python scripts/sync_worktree_artifacts.py \
    --source <worktree_path>            # where artifacts currently live (default: cwd's worktree)
    --theme  <analysis_theme>           # kebab-case slug → analysis/<theme>/
    [--dest  <worktree_path>]           # where committed files are written (default: = source,
                                        #   i.e. promote on the feature branch). Backfill: main worktree.
    [--include <glob>...]               # explicit figure include-list (from human curation)
    [--plan | --apply]                  # default --plan
```

Behavior:
- `--plan`: scan `--source` for artifacts, classify by the routing policy, print a table
  (source → category → destination) and a summary of heavy-data that will only get a manifest row.
  No writes.
- `--apply`: **copy** (never move/delete) curated A/B/D into `--dest`'s `analysis/{theme}/{,figures,sequences}`;
  create/update the theme `README.md` manifest (append heavy-data rows with `--source` path + a
  regen-command placeholder for the human to fill); then `git -C <dest> add` the committed files.
  Does **not** auto-commit (human/skill reviews the staged diff first).
- **Invariants:** never deletes or moves source files; never runs `git worktree remove`/`git branch -D`;
  idempotent (skips already-present identical files by content hash); operates on an explicit
  `--source` path (does not rely on `git worktree list`, since some worktrees aren't listed).
- Exit non-zero with a clear message if `--dest` `analysis/{theme}/` would collide with a *different*
  experiment (slug namespacing should prevent this).

### 3. `.claude/skills/finish-worktree/SKILL.md`
Project-local skill (sibling to existing `.claude/skills/worktree-status/`), invoked at PR wrap-up.
Orchestration:
1. Detect current worktree + branch; confirm/open the PR (after `gh pr create`).
2. Run the helper in `--plan`; show the proposed promotion.
3. Ask the user which figures to promote and confirm docs/bundles (honors "ask before moving docs").
4. Run `--apply` (on the feature branch, `--dest` = same worktree); show the staged diff.
5. Commit on the feature branch with a clear message → the PR carries it into `main`.
6. **Knowledge hygiene:** diff the worktree's `CLAUDE.md` / `.claude` memory vs `main`; fold unique
   gotchas into `main`'s `CLAUDE.md` and the project memory.
7. Update the catalog (`docs/manuscript-figure-index.md`).
8. Remind: **worktree is retained** (never delete).

The skill notes the RHEL8 `bwrap: pivot_root` issue (retry shell calls with the sandbox disabled).

### 4. Catalog + manifest (the discovery layer)
- **Global catalog:** `docs/manuscript-figure-index.md` (already exists) — extended by the skill with
  each promoted theme's committed location.
- **Per-theme manifest:** `analysis/{theme}/README.md` — status, summary, what's committed here, the
  worktree path of the heavy `outputs/`, and the regen command. Reuses the `_archive/` README pattern.

### 5. Policy codification
- A new **CLAUDE.md** rule under "Git Worktree Workflow" describing the promotion policy and layout.
- A memory **`feedback_worktree_artifact_promotion.md`** (type: feedback) mirroring the rule, linked
  to `[[feedback_worktree_doc_output]]`, `[[feedback_worktree_knowledge_hygiene]]`,
  `[[feedback_never_delete_worktrees]]`, `[[manuscript-figure-index]]`.

## Data Flow

**Going forward (per PR):** experiment runs in worktree → at PR-open, `/finish-worktree` promotes
curated A/B/D into `analysis/{theme}/` on the feature branch + records heavy data in the README →
commit → **the PR merges it into `main`**. Heavy `outputs/` stay in the worktree, gitignored.

**One-time backfill:** a dedicated `artifact-backfill` branch/worktree off `main`. For each of the 16
worktrees holding unique artifacts (their PRs already merged), run the helper with
`--source <that worktree> --dest <backfill worktree>`, one commit per theme, then open a single PR.
Heavy data left in place; manifest rows added. The figure index already maps where everything is.

## Error Handling / Edge Cases

- Worktree absent from `git worktree list` (e.g. `agenticCRE-manuscript`) → explicit `--source` path.
- `analysis/{theme}/` collision across experiments → slug namespacing + collision check (non-zero exit).
- Sandbox `bwrap` failures → skill retries shell calls with the sandbox disabled.
- Re-running on an already-promoted worktree → idempotent (content-hash skip).
- A worktree with zero promotable artifacts → plan prints "nothing to promote", clean exit.
- `git add` of files under an ad-hoc-ignored analysis path (the biologist/picked3 lines) → surface to
  user rather than `-f` silently.

## Testing

Unit tests in `tests/unit/test_sync_worktree_artifacts.py` (`TEST_MODE=fast`, tmp dirs, no GPU):
1. **Classification** — a synthetic file tree maps each file to the correct category.
2. **Plan output** — `--plan` lists correct source→dest pairs and never writes.
3. **Apply** — `--apply` copies A/B/D to the right `analysis/{theme}/` subdirs and writes README rows.
4. **Idempotency** — second `--apply` is a no-op (no duplicate copies, no duplicate README rows).
5. **Never-delete invariant** — source tree is byte-for-byte unchanged after `--apply`.
6. **Collision** — differing content for the same theme dest exits non-zero.
7. **gitignore** — `git check-ignore analysis/foo/outputs/x.npz` is ignored while
   `analysis/foo/figures/x.pdf` is not.

## Rollout Sequence

1. `.gitignore` rule + unit tests (red→green) for the helper.
2. `scripts/sync_worktree_artifacts.py`.
3. `.claude/skills/finish-worktree/SKILL.md`.
4. CLAUDE.md rule + memory feedback file.
5. Commit `docs/manuscript-figure-index.md` (currently untracked) as the seed catalog.
6. One-time backfill PR over the 16 worktrees.
7. (Dogfood) use `/finish-worktree` to open the PR for this feature itself.

## Open Questions

- Should the ad-hoc `analysis/` ignore lines (7, 22) be removed as part of this work, or left alone?
  (Surfaced to user; default: leave, just document.)
