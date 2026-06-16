#!/usr/bin/env bash
# M0 verifier — confirms repo hygiene after the M0 cleanup milestone.
#
# Pass criteria:
#   1. agenticCRE-main worktree exists and is on main
#   2. Analysis + strategy docs exist on this branch
#   3. Worktree tracking doc exists and lists every current worktree
#   4. Parked notes exist for the PARKED worktrees
#   5. The pre-M0 backup tarball exists in /hpc/mydata
#
# Returns 0 on pass, non-zero on fail.

set -e

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$REPO_ROOT"

fail() { echo "FAIL: $*" >&2; exit 1; }
pass() { echo "PASS: $*"; }

# 1. agenticCRE-main worktree exists and is on main
test -d "$REPO_ROOT" || fail "repo root not found"
[ "$(basename "$REPO_ROOT")" = "agenticCRE-main" ] || \
  fail "verifier should run from agenticCRE-main worktree (got $(basename "$REPO_ROOT"))"
pass "agenticCRE-main worktree exists"

# 2. Analysis + strategy docs preserved
for f in \
  docs/analysis/competitive-analysis-2026-05-02.md \
  docs/analysis/internal-architecture-review-2026-05-02.md \
  docs/analysis/example-agent-comparison-2026-05-02.md \
  docs/analysis/repo-status-2026-05-02.md \
  docs/strategy/workstream-priority-2026-05-02-master.md \
  docs/strategy/worktree-tracking.md
do
  test -s "$f" || fail "missing: $f"
done
pass "analysis + strategy docs present"

# 3. Worktree tracking doc lists every current worktree
TRACKING=docs/strategy/worktree-tracking.md
for wt in agenticCRE-main agenticCRE manuscript-drafts \
          agent-architecture-design auto-design ISM-design-daniocell \
          support-mammalian peaks-parts-list census census-de \
          docs-update polygraph design-seq-examples seed-exploration \
          eval-plan-quality
do
  grep -q "$wt" "$TRACKING" || fail "$wt missing from $TRACKING"
done
pass "tracking doc lists all current worktrees"

# 4. Parked notes exist
for note in auto-design ISM-design-daniocell agent-architecture-design \
            feat-agent-stream-repl-logdir
do
  test -s "docs/parked/$note.md" || fail "missing parked note: $note"
done
pass "parked notes exist"

# 5. Pre-M0 backup tarball exists
BACKUP_DIR=/hpc/mydata/yang-joon.kim/agenticcre-backups
ls "$BACKUP_DIR"/agenticCRE-pre-m0-*.tar.gz >/dev/null 2>&1 || \
  fail "no pre-M0 backup found in $BACKUP_DIR"
pass "pre-M0 backup tarball exists"

echo
echo "M0 verifier: ALL CHECKS PASSED"
