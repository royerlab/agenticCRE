---
name: worktree-status
description: >
  Summarize all git worktrees, their branches, divergence from main, dirty status,
  and PR state. Use when starting a session, resuming work, or checking parallel
  development progress. Helps ensure nothing falls through the cracks.
argument-hint: "[output-file]"
allowed-tools:
  - Bash(git *)
  - Bash(gh *)
  - Write
  - Read
  - Glob
  - Grep
---

# Git Worktree Status Summary

You are generating a comprehensive git worktree status report for the agenticCRE project.

## Step 0 - Gather context

Run these four commands with the Bash tool before you start the report:

1. All worktrees: `git worktree list`
2. All branches with tracking info: `git branch -vv --no-color 2>/dev/null`
3. Open PRs: `gh pr list --state open --json number,title,headRefName,state,isDraft,updatedAt --limit 50 2>/dev/null || echo "gh CLI not available or no PRs"`
4. Recently merged PRs (last 10): `gh pr list --state merged --json number,title,headRefName,mergedAt --limit 10 2>/dev/null || echo "gh CLI not available"`

## Your Task

Using the context above AND by running additional git commands for each worktree, generate a complete status report. For EACH worktree path listed above, run:

1. `git -C <worktree_path> log --oneline -3` — last 3 commits
2. `git -C <worktree_path> status --short` — dirty/clean status
3. `git -C <worktree_path> rev-list --left-right --count origin/main...HEAD 2>/dev/null` — commits behind/ahead of main

Run these commands in parallel across worktrees where possible to save time.

## Output Format

Write a markdown report to the output file (default: `docs/worktree-status.md` unless the user specified `$ARGUMENTS`). The report should have this structure:

### 1. Executive Summary (2-3 sentences)
- Total worktrees, active branches, open PRs
- Any worktrees that need attention (dirty, far behind main, stale)

### 2. Worktree Status Table

This is the primary output. One row per worktree. Columns:

```markdown
| Worktree | Branch | Behind | Ahead | Dirty | PR | Status | Last Activity |
|----------|--------|--------|-------|-------|----|--------|---------------|
```

Column definitions:
- **Worktree**: short name (e.g., `CODA-model`), not the full path
- **Branch**: git branch name checked out in that worktree
- **Behind**: commits behind `origin/main`. Bold if > 10.
- **Ahead**: commits ahead of `origin/main`.
- **Dirty**: `clean` or `N files` (with count of uncommitted changes)
- **PR**: `#N open`, `#N draft`, `#N merged`, or `—` (none)
- **Status**: one of these labels based on the rules below:
  - **Active** — committed within last 3 days
  - **Recent** — committed within last 7 days
  - **Idle** — committed within last 14 days
  - **Stale** — no commits in 14+ days
  - Append `(merged)` if all PRs for this branch are merged and 0 commits ahead
  - Append `(needs rebase)` if >20 commits behind main
  - Append `(dirty)` if there are uncommitted changes
  - Multiple tags are fine, e.g. `Stale (merged, needs rebase)`
- **Last Activity**: relative date of last commit (e.g., "2 days ago")

Sort order: Active first, then Recent, Idle, Stale. Within each group, sort by last activity (most recent first).

### 3. Attention Needed

Flag any worktrees that:
- Have **uncommitted changes** (dirty)
- Are **>10 commits behind main** (may have conflicts)
- Have **branches already merged** (can be cleaned up)
- Have been **inactive >2 weeks** (stale)
- Have **open PRs with no recent activity**

### 4. Per-Worktree Details

For each worktree (skip the main repo itself), provide:

```markdown
#### `agenticCRE-{name}` — branch: `{branch}`

**Status**: Clean/Dirty | Behind main by N | Ahead by N
**PR**: #N (open/draft/merged) or None
**Last 3 commits**:
- `abc1234` commit message 1
- `def5678` commit message 2
- `ghi9012` commit message 3
**Purpose**: (infer from branch name and commit messages)
**Recommendation**: (e.g., "Ready to PR", "Needs rebase", "Can be removed", "Active development")
```

### 5. Cleanup Suggestions

**IMPORTANT**: Do NOT recommend removing stale or idle worktrees by default. They may have future purpose. Only suggest removal if:
- The user explicitly asks for cleanup recommendations
- A worktree has dirty files that are clearly ephemeral (SLURM logs, artifacts, cache)

When the user *does* ask for cleanup, list removable worktrees with the exact commands:
```bash
git worktree remove /path/to/worktree
git branch -d branch-name
```

Otherwise, just note which worktrees need a **rebase** before resuming work.

## Important Notes

- The main repo is at `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE`
- Worktrees follow the naming convention: `agenticCRE-{name}` as sibling directories
- Always `git fetch origin` first to ensure up-to-date remote tracking
- After writing the report, **always print the full Worktree Status Table to the terminal** so the user sees it immediately without opening the file. Follow the table with a 1-2 line summary of action items.
- Include a timestamp at the top of the report: `Generated: YYYY-MM-DD HH:MM`
