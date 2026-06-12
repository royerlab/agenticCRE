---
name: finish-worktree
description: >
  Promote a feature worktree's durable artifacts (figures, docs, design bundles, results)
  into main via the feature branch. Use when wrapping up a worktree, opening a PR, or when
  the user wants to centralize/promote/save a worktree's figures, analyses, or results into
  main so they survive and stay greppable.
allowed-tools:
  - Bash(git *)
  - Bash(gh *)
  - Bash(python *)
  - Read
  - Edit
  - Write
  - AskUserQuestion
---

# finish-worktree

At PR wrap-up, promote a feature worktree's **durable knowledge** (analysis docs, curated
headline figures, small design bundles) into `main`'s git. Promotion happens **on the feature
branch** so the normal PR carries it into `main`. Heavy regenerable data stays gitignored under
the theme's `outputs/` and is recorded as a pointer row in the theme README.

Mechanism: `scripts/sync_worktree_artifacts.py` (pure stdlib; copies, never moves/deletes;
idempotent by content hash). Full design: `docs/superpowers/specs/2026-06-11-worktree-artifact-promotion-design.md`.

## Hard constraints (read first)

- **Do NOT use the `` !`backtick` `` pre-fetch pattern ANYWHERE in this skill.** On RHEL8 HPC it
  runs in a separate `bwrap` sandbox that ignores `sandbox.enabled: false` and fails silently with
  `bwrap: pivot_root: Invalid argument`. Gather all context with explicit Bash calls in **Step 0**.
- **Sandbox bwrap retry:** if any Bash call fails with `bwrap: pivot_root: Invalid argument`,
  immediately retry the **same** command with the sandbox disabled (`dangerouslyDisableSandbox=true`).
- **NEVER delete worktrees or branches.** The worktree is **RETAINED** after promotion. No
  `git worktree remove`, no `git branch -D`. This is a hard rule.
- **Ask before moving docs / `.md` / `.pptx`.** Present the promotion plan and have the user
  confirm exactly which figures (and which docs/bundles) to promote **before** applying anything.

## Routing policy (taxonomy -> destination)

| Category | Examples | Destination |
|---|---|---|
| **A. Docs** (`.md`) | experiment writeup; reusable lesson/methods | theme `README.md` (local) **or** `docs/<subtree>/` for cross-cutting lessons — committed |
| **B. Curated figures** (<= ~15, PDF/vector preferred) | headline Pareto / trajectory / motif plots | `analysis/<theme>/figures/` — committed |
| **D. Design bundles** (small text) | `final_sequences.fasta`, `master_report.{json,md}`, `ranked_candidates.csv`, `manifest.csv` | `analysis/<theme>/sequences/` — committed |
| **C. Heavy regenerable** | `.npz`, `.h5ad`, multi-MB CSV, SLURM `.out/.err` | stays gitignored under `analysis/<theme>/outputs/`; a README row records path + regen command |

Figure curation is **human-driven** — the script cannot tell "headline" from "diagnostic". Show
candidates, let the user pick, then promote the explicit include-list.

## Steps

> **Prerequisite:** the `python` calls below need the project env. If `python` is not on
> PATH, run `source scripts/activate_grelu.sh` first (module load + conda activate gReLu).

### Step 0: Gather context (explicit Bash — no backtick pre-fetch)

Run these directly with the Bash tool (retry with sandbox disabled on `bwrap` failure):

```bash
git rev-parse --show-toplevel              # worktree path  -> <wt>
git rev-parse --abbrev-ref HEAD            # current branch -> <branch>
gh pr view --json url,state 2>/dev/null || echo none   # open PR (or "none")
```

If `gh pr view` returns `none`, confirm with the user whether to open the PR now
(`gh pr create`) or promote first and open it after.

### Step 1: Pick the analysis theme slug

Kebab-case, filesystem-safe (e.g. `seed-exploration`, `ism-adalead-mhb`, `fastseqprop-sweep`),
mirroring the existing `analysis/pareto_master_mhb/`. Default: derive from `<branch>`
(lowercase, non-alphanumerics -> `-`). Confirm the slug with the user.

### Step 2: Plan (no writes)

```bash
python scripts/sync_worktree_artifacts.py --source <wt> --theme <slug> --plan
```

Show the printed table (source -> category -> destination) and the heavy-data summary (files that
will only get a README manifest row). `--plan` never writes.

### Step 3: Ask the user what to promote (honors "ask before moving docs")

Present the plan and ask the user **which figures** to promote (the explicit include globs) and to
**confirm the docs and design bundles**. Restate the routing so it's clear what lands where:

- Docs -> theme `README.md` (local), with cross-cutting lessons going to the `docs/` tree.
- Figures -> `analysis/<theme>/figures/`.
- Bundles -> `analysis/<theme>/sequences/`.
- Heavy data -> stays gitignored under `analysis/<theme>/outputs/`, recorded as a README row.

Do not apply anything until the user confirms.

### Step 4: Apply on the feature branch

Promote on the **feature branch** (dest defaults to the same worktree as source):

```bash
python scripts/sync_worktree_artifacts.py --source <wt> --theme <slug> --apply --include <chosen globs>
```

This copies A/B/D into `analysis/<theme>/{,figures,sequences}`, creates/updates the theme
`README.md`, and `git add`s the committed files (it does **not** commit). Then review:

```bash
git -C <wt> status
git -C <wt> diff --cached --stat
```

### Step 5: Fill placeholders + place cross-cutting lessons

- Edit `analysis/<slug>/README.md`: fill the regen-command placeholders for each heavy-data row
  (the exact command that reproduces those outputs).
- Move any cross-cutting / reusable lesson out of the local README into the appropriate `docs/`
  subtree (`docs/research`, `docs/lessons`, or `docs/design`); link to it from the README rather
  than duplicating.

### Step 6: Commit on the feature branch

**Before committing, verify the staged set:**

```bash
git -C <wt> diff --cached --name-only
```

Confirm it matches every file the commit message describes (Edit-tool changes are NOT auto-staged).
Then commit on the feature branch with a clear message. The open PR carries this into `main` on merge.

### Step 7: Knowledge hygiene

Fold any worktree-unique gotchas into `main` before they're stranded:

```bash
diff <wt>/CLAUDE.md <main-worktree>/CLAUDE.md
```

Also diff this worktree's `.claude` / project memory against `main`. Fold unique gotchas into
`main`'s `CLAUDE.md` and the project memory file.

### Step 8: Update the catalog

Add the new theme's committed location to `docs/manuscript-figure-index.md` (the global discovery
catalog) so the promoted figures/docs are findable.

### Step 9: Closing note

State explicitly to the user:

> The PR carries these artifacts into `main` on merge. The worktree is **RETAINED** — never deleted.
