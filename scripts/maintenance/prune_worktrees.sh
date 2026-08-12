#!/usr/bin/env bash
#
# prune_worktrees.sh — remove worktrees that the 2026-08-11 disposition review
# cleared as SUNSET, with every guard re-checked at run time.
#
# Decision record: docs/reviews/worktree-disposition-2026-08-11.md
#
# WHAT THIS DOES NOT DO
#   - It never deletes, renames, or force-updates a branch. Worktree removal only.
#     Branch deletion remains an uncleared list in the disposition report.
#   - It never passes --force to `git worktree remove`. A worktree holding dirty or
#     untracked files therefore refuses to be removed, which is the intended
#     behaviour: that target needs a human decision, not a flag.
#   - It removes nothing at all unless you pass --execute.
#
# GUARDS, all re-measured on each run rather than read from the review
#   1. PROTECTED list      hard-coded names that can never be removed.
#   2. SLURM              `squeue -u $USER` is re-read and every queued job's
#                          WorkDir is compared against the target. A job at or
#                          under the target aborts the run.
#   3. Gitignored data    `du -sk` on results/, logs/ and analysis/*/outputs/.
#                          Non-zero refuses unless you name that path in
#                          --ack-data. Promotion cannot save this data: the
#                          promotion tooling copies committed-artifact classes
#                          only, so the alternative to keeping it is a GPU rerun.
#   4. Branch containment  the target's HEAD must be an ancestor of origin/main
#                          where the review said it was. Targets whose branch is
#                          knowingly ahead are marked expect_contained=no and are
#                          checked against that expectation instead.
#   5. Cleanliness        dirty or untracked files are reported before git is
#                          asked to remove anything.
#
# USAGE
#   ./prune_worktrees.sh                       # dry run, full report, no changes
#   ./prune_worktrees.sh --batch 1             # dry run, batch 1 only
#   ./prune_worktrees.sh --execute             # remove, stopping at the first refusal
#   ./prune_worktrees.sh --execute --batch 1
#   ./prune_worktrees.sh --execute --ack-data agenticCRE-mammalian
#   ./prune_worktrees.sh --no-fetch            # skip `git fetch origin`
#
# Dry run reports every target so you see the whole picture. --execute stops at
# the first refusal so a surprise never gets stepped over.
#
# AFTER PRUNING: configs/paths.yaml is gitignored. A newly created worktree
# cannot run GPU jobs until that file is copied into it from an existing
# worktree. If you remove and later recreate a worktree, copy it across:
#   cp <old-or-root-worktree>/configs/paths.yaml <new-worktree>/configs/
#
set -uo pipefail

REPO_PARENT="/hpc/projects/data.science/yangjoon.kim/github_repos"
ROOT_WT="$REPO_PARENT/agenticCRE"

# ---------------------------------------------------------------- PROTECTED ---
# Never removable, whatever the batch lists say. Names are worktree directory
# basenames under $REPO_PARENT.
PROTECTED=(
  agenticCRE                      # root, main-tracking worktree
  agenticCRE-cre-designbench      # CRE-DesignBench evidence, Fig 2a
  agenticCRE-ISM-design-daniocell # live PYTHONPATH dependency, see CLAUDE.md
  agenticCRE-si3-optimizer-figure # mlopt-audit hold
  agenticCRE-optimizer-deep-dive  # mlopt-audit hold, 7.9 MB only copy
  agenticCRE-mhb-optimizer-benchmark
  agenticCRE-full-exec-benchmark  # mlopt-audit hold, 1.2 MB only copy
  agenticCRE-auto-design          # harmonize.py:98 reads this by absolute path
  agenticCRE-crested              # only second-oracle implementation
  agenticCRE-pareto-mhb           # held by both reviewers
  agenticCRE-notochord-design
  agenticCRE-biologist-peaks-distal
  agenticCRE-peaks-parts-list
  agenticCRE-seed-exploration
  agenticCRE-no-harness-baseline
  agenticCRE-mlscientist-scaffold
  agenticCRE-eval-run
  agenticCRE-eval-reasoning-traces
  agenticCRE-eval-v2
  agenticCRE-polygraph
  agenticCRE-polygraph-failclose
  agenticCRE-polygraph-followups
  agenticCRE-polygraph-references
  agenticCRE-mhb-agent-demo
  agenticCRE-si-figures           # branch moved on after #233 merged
  # KEEP — unverified published number (see the review)
  agenticCRE-headless-grounding
  agenticCRE-faithfulness
  agenticCRE-code-review-2026-05-30
  agenticCRE-m6.3-canonical
  agenticCRE-census-clarification
  # created during the 2026-08-11 session, all active
  agenticCRE-notochord-land
  agenticCRE-reviews-land
  agenticCRE-ledidi-fix
  agenticCRE-designbench-scorer
  agenticCRE-repro-promote
  agenticCRE-prune-script         # this script's own worktree
)

# ------------------------------------------------------------------ BATCHES ---
# "name|expect_contained" — expect_contained is yes when the review found the
# branch already inside origin/main, no when it is knowingly ahead.

BATCH1=(  # cleared by the comp-biologist reviewer; 0 bytes; nothing unique
  "agenticCRE-pr-b-schemas|yes"
  "agenticCRE-pr-c-rename|yes"
  "agenticCRE-pr-e1-tf-yaml|yes"
  "agenticCRE-pr-e2-comp-bio|yes"
  "agenticCRE-pr-f-master-report|yes"
  "agenticCRE-docs-agent-board|yes"
  "agenticCRE-docs-claudemd-pr166|yes"
  "agenticCRE-docs-update|yes"
  "agenticCRE-fix-kwargs|yes"
  "agenticCRE-fix-stale-tests|yes"
  "agenticCRE-ci-fix|yes"
  "agenticCRE-main|yes"
  "agenticCRE-design-seq-examples|yes"
  "agenticCRE-eval-plan-quality|no"     # 1 ahead: duplicate lit review
  "agenticCRE-mhb-demo-followup|no"     # 1 ahead: raw-log commit, abandon it
)

BATCH2=(  # cleared, but each holds a stray file, so git will refuse without --force
  "agenticCRE-pr-d-skills-tree|yes"
  "agenticCRE-skill-review-gpt55|yes"
)

BATCH3=(  # engineering-clear: merged or superseded, nothing unique
  "agenticCRE-artifact-backfill|no"     # 4 ahead: pre-flatten duplicates of #196
  "agenticCRE-artifact-promotion|yes"
  "agenticCRE-census|yes"
  "agenticCRE-census-de|no"             # 1 ahead: pre-squash original of #92
  "agenticCRE-agent-architecture-design|yes"
  "agenticCRE-agent-eval-lit|yes"
  "agenticCRE-agent-replay|yes"
  "agenticCRE-curation-review|yes"
  "agenticCRE-m6.3-bundle|yes"
  "agenticCRE-mammalian|yes"
  "agenticCRE-manuscript-drafts|yes"
  "agenticCRE-motif-db-priority|yes"
  "agenticCRE-slim-examples|yes"
  "agenticCRE-strategy-simplify|yes"
  "agenticCRE-subagent-prompt-review|yes"
  "agenticCRE-subagent-reasoning|yes"
)

BATCH4=(  # extract first — see "Extract before removing" in the review
  "agenticCRE-ui-redesign|yes"          # copy analysis/mhb-biologist-session first
  "agenticCRE-support-mammalian|yes"    # editable install now points at root; verified
)

# -------------------------------------------------------------------- FLAGS ---
EXECUTE=0
DO_FETCH=1
ONLY_BATCH=""
declare -a ACK_DATA=()
declare -a EXCLUDE=()

while [ $# -gt 0 ]; do
  case "$1" in
    --execute)   EXECUTE=1 ;;
    --dry-run)   EXECUTE=0 ;;
    --no-fetch)  DO_FETCH=0 ;;
    --batch)     shift; ONLY_BATCH="${1:-}" ;;
    --ack-data)  shift; ACK_DATA+=("${1:-}") ;;
    --exclude)   shift; EXCLUDE+=("${1:-}") ;;
    -h|--help)   sed -n '2,50p' "$0"; exit 0 ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
  shift
done

REFUSALS=0
REMOVED=0
SKIPPED=0

say()  { printf '%s\n' "$*"; }
ok()   { printf '  ok      %s\n' "$*"; }
warn() { printf '  SKIP    %s\n' "$*"; }
deny() { printf '  REFUSE  %s\n' "$*"; REFUSALS=$((REFUSALS + 1)); }

# A target named with --exclude is never touched, whatever the guards say.
# The length test keeps this safe under `set -u` when nothing was excluded.
is_excluded() {
  local n="$1" x
  [ "${#EXCLUDE[@]}" -eq 0 ] && return 1
  for x in "${EXCLUDE[@]}"; do [ "$x" = "$n" ] && return 0; done
  return 1
}

is_protected() {
  local n="$1" p
  for p in "${PROTECTED[@]}"; do [ "$n" = "$p" ] && return 0; done
  return 1
}

is_acked() {
  local n="$1" a
  [ "${#ACK_DATA[@]}" -eq 0 ] && return 1   # empty array + set -u is fatal in bash < 4.4
  for a in "${ACK_DATA[@]}"; do
    if [ "$n" = "$a" ] || [ "$n" = "$(basename "$a")" ]; then return 0; fi
  done
  return 1
}

# Registered worktree paths, captured once. Do NOT re-derive this per target with
# a `... | grep -q` pipeline: `grep -q` exits on its first match, and under
# `set -o pipefail` the producer's SIGPIPE makes the whole pipeline report
# failure. The result is position-dependent — an early match in the list looks
# like "not a worktree" while a late one succeeds. That silently skipped 22 of 35
# valid targets when this script was first written. Capture, then match.
WT_LIST=""

load_worktrees() {
  WT_LIST=$(git -C "$ROOT_WT" worktree list --porcelain 2>/dev/null | awk '/^worktree /{print $2}')
  [ -n "$WT_LIST" ]
}

registered() {  # is this path a worktree git knows about?
  local target="$1" line
  while IFS= read -r line; do
    [ "$line" = "$target" ] && return 0
  done <<< "$WT_LIST"
  return 1
}

# Queued-job WorkDirs, re-read on every call so a job that starts mid-run is seen.
queued_workdirs() {
  squeue -u "$USER" -r -h -o "%Z" 2>/dev/null | sed '/^$/d'
}

job_under() {  # does any queued job's WorkDir sit at or under $1?
  local target="$1" wd
  while IFS= read -r wd; do
    [ -z "$wd" ] && continue
    case "$wd" in "$target"|"$target"/*) printf '%s\n' "$wd"; return 0 ;; esac
  done < <(queued_workdirs)
  return 1
}

data_kb() {  # gitignored bytes under results/, logs/, analysis/*/outputs/
  local wt="$1" total=0 kb d
  for d in "$wt/results" "$wt/logs" "$wt/outputs" "$wt"/analysis/*/outputs; do
    [ -d "$d" ] || continue
    kb=$(du -sk "$d" 2>/dev/null | awk '{print $1}')
    [ -z "${kb:-}" ] && continue
    total=$((total + kb))
  done
  printf '%s\n' "$total"
}

check_target() {  # returns 0 if removable, 1 if not; prints its reasoning
  local name="$1" expect="$2"
  local wt="$REPO_PARENT/$name"

  if is_protected "$name"; then
    deny "$name — on the PROTECTED list"
    return 1
  fi

  if [ ! -d "$wt" ]; then
    warn "$name — no such directory, nothing to do"
    SKIPPED=$((SKIPPED + 1)); return 1
  fi

  if ! registered "$wt"; then
    warn "$name — directory exists but git does not track it as a worktree"
    SKIPPED=$((SKIPPED + 1)); return 1
  fi

  if [ "$wt" = "$ROOT_WT" ]; then
    deny "$name — this is the root worktree"
    return 1
  fi

  local branch
  branch=$(git -C "$wt" rev-parse --abbrev-ref HEAD 2>/dev/null || echo "?")
  if [ "$branch" = "main" ]; then
    deny "$name — checked out on main"
    return 1
  fi

  local hit
  if hit=$(job_under "$wt"); then
    deny "$name — a queued SLURM job has WorkDir $hit"
    return 1
  fi

  local kb human
  kb=$(data_kb "$wt")
  # Report the real size. Never round a non-zero measurement down to "0 MB" — a
  # refusal that prints 0 reads like a script bug and invites an override.
  if [ "$kb" -ge 1024 ]; then human="$(( (kb + 512) / 1024 )) MB"; else human="$kb KB"; fi
  if [ "$kb" -gt 0 ]; then
    if is_acked "$name"; then
      say "          (acknowledged loss of $human of gitignored data)"
    else
      deny "$name — holds $human of gitignored data; pass --ack-data $name to accept losing it"
      return 1
    fi
  fi

  local contained="no"
  git -C "$wt" merge-base --is-ancestor HEAD origin/main 2>/dev/null && contained="yes"
  if [ "$contained" != "$expect" ]; then
    deny "$name — branch $branch containment is '$contained', review expected '$expect'; re-check before removing"
    return 1
  fi

  local dirty untracked
  dirty=$(git -C "$wt" status --porcelain --untracked-files=no 2>/dev/null | wc -l | tr -d ' ')
  untracked=$(git -C "$wt" status --porcelain --untracked-files=all 2>/dev/null | grep -c '^??' | tr -d ' ')
  if [ "$dirty" -gt 0 ] || [ "$untracked" -gt 0 ]; then
    deny "$name — $dirty modified, $untracked untracked; git refuses without --force and this script never passes it"
    return 1
  fi

  ok "$name — branch $branch, contained=$contained, $human, clean"
  return 0
}

run_batch() {
  local label="$1"; shift
  local -a entries=("$@")
  say ""
  say "=== Batch $label — ${#entries[@]} target(s) ==="
  local e name expect
  for e in "${entries[@]}"; do
    name="${e%%|*}"; expect="${e##*|}"
    if is_excluded "$name"; then
      warn "$name — excluded on the command line; not evaluated, not removed"
      SKIPPED=$((SKIPPED + 1))
      continue
    fi
    if check_target "$name" "$expect"; then
      if [ "$EXECUTE" -eq 1 ]; then
        if git -C "$ROOT_WT" worktree remove "$REPO_PARENT/$name" 2>&1 | sed 's/^/          /'; then
          say "          removed"
          REMOVED=$((REMOVED + 1))
          load_worktrees || true   # the cached list is now stale
        else
          deny "$name — git worktree remove failed, see the message above"
          return 1
        fi
      fi
    else
      # Dry run reports everything; execute stops at the first refusal.
      if [ "$EXECUTE" -eq 1 ] && [ "$REFUSALS" -gt 0 ]; then return 1; fi
    fi
  done
  return 0
}

# --------------------------------------------------------------------- MAIN ---
say "prune_worktrees.sh — $( [ "$EXECUTE" -eq 1 ] && echo 'EXECUTE' || echo 'DRY RUN (no changes)' )"
say "decision record: docs/reviews/worktree-disposition-2026-08-11.md"
say ""

if [ ! -d "$ROOT_WT/.git" ] && [ ! -f "$ROOT_WT/.git" ]; then
  say "cannot find the root worktree at $ROOT_WT"; exit 1
fi

if [ "$DO_FETCH" -eq 1 ]; then
  say "fetching origin so containment checks use current origin/main..."
  git -C "$ROOT_WT" fetch origin >/dev/null 2>&1 \
    || { say "git fetch failed; rerun with --no-fetch to use the local origin/main"; exit 1; }
fi

load_worktrees || { say "could not read the worktree list from $ROOT_WT"; exit 1; }
say "live worktrees: $(printf '%s\n' "$WT_LIST" | wc -l | tr -d ' ')"
n_jobs=$(queued_workdirs | wc -l | tr -d ' ')
say "queued SLURM jobs: $n_jobs"
if [ "$n_jobs" -gt 0 ]; then
  say "  WorkDirs currently in the queue:"
  queued_workdirs | sort -u | sed 's/^/    /'
fi

rc=0
case "$ONLY_BATCH" in
  ""|1) run_batch 1 "${BATCH1[@]}" || rc=1 ;;
esac
if [ "$rc" -eq 0 ]; then case "$ONLY_BATCH" in ""|2) run_batch 2 "${BATCH2[@]}" || rc=1 ;; esac; fi
if [ "$rc" -eq 0 ]; then case "$ONLY_BATCH" in ""|3) run_batch 3 "${BATCH3[@]}" || rc=1 ;; esac; fi
if [ "$rc" -eq 0 ]; then case "$ONLY_BATCH" in ""|4) run_batch 4 "${BATCH4[@]}" || rc=1 ;; esac; fi

say ""
say "=== summary ==="
say "  removed:  $REMOVED"
say "  skipped:  $SKIPPED"
say "  refusals: $REFUSALS"
if [ "$EXECUTE" -eq 0 ]; then
  say ""
  say "Dry run. Nothing changed. Re-run with --execute to remove the 'ok' targets."
  say "Targets marked REFUSE need a human decision first — read the reason."
fi
if [ "$EXECUTE" -eq 1 ] && [ "$rc" -ne 0 ]; then
  say ""
  say "Stopped at the first refusal. Nothing after it was attempted."
fi
say ""
say "Branches were not touched. Branch deletion is a separate uncleared list in"
say "the disposition report."
exit "$rc"
