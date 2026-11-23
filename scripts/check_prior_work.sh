#!/usr/bin/env bash
# check_prior_work.sh — find work that already exists before you start it again.
#
# This repo carries far more unmerged branches than open pull requests. A finished fix can sit on a
# branch for months while its issue stays open. Issue #517 did exactly that for 73 days.
#
# Usage:
#   ./scripts/check_prior_work.sh ledidi
#   ./scripts/check_prior_work.sh ledidi zero-edit restart
#
# Choose keywords that are identifiers: a function name, a file name, a tool name, a model name.
# Prose words find nothing.
#
# The decisive test is the last column. ORPHANED means the commit exists and never reached main.
# Continue from that branch instead of writing the work again.
#
# NOTE: do not add `set -o pipefail` here. Several pipes below end in `head`, which exits early and
# would turn a correct result into a SIGPIPE failure.

set -u

MAX_PER_KEYWORD=40
BASE="${PRIOR_WORK_BASE:-origin/main}"

if [ "$#" -eq 0 ]; then
    echo "usage: $0 <keyword> [keyword ...]" >&2
    exit 2
fi

if ! git rev-parse --git-dir >/dev/null 2>&1; then
    echo "error: not inside a git repository" >&2
    exit 2
fi

if ! git rev-parse --verify --quiet "$BASE" >/dev/null; then
    echo "error: base ref '$BASE' does not exist. Run 'git fetch origin' first." >&2
    exit 2
fi

echo "Searching for prior work. Base ref: $BASE"
echo "Keywords: $*"
echo

# ---------------------------------------------------------------- commits across every ref
echo "=============================================================="
echo " COMMITS on any branch (local or remote)"
echo "=============================================================="

shas_file="$(mktemp)"
trap 'rm -f "$shas_file"' EXIT

for kw in "$@"; do
    hits="$(git log --all --regexp-ignore-case --grep="$kw" --format='%H%x09%ad%x09%s' --date=short 2>/dev/null)"
    if [ -z "$hits" ]; then
        echo "  [$kw] no commit messages match"
        continue
    fi
    total="$(printf '%s\n' "$hits" | wc -l)"
    echo "  [$kw] $total matching commit(s)"
    printf '%s\n' "$hits" | head -n "$MAX_PER_KEYWORD" | cut -f1 >> "$shas_file"
    if [ "$total" -gt "$MAX_PER_KEYWORD" ]; then
        echo "  [$kw] NOTE: showing the newest $MAX_PER_KEYWORD of $total. Narrow the keyword."
    fi
done
echo

# ---------------------------------------------------------------- the decisive test
echo "=============================================================="
echo " IS IT IN MAIN?  ORPHANED = exists on a branch, never shipped"
echo "=============================================================="

orphan_count=0
if [ ! -s "$shas_file" ]; then
    echo "  no candidate commits to test"
else
    sort -u "$shas_file" | while read -r sha; do
        subject="$(git log -1 --format='%s' "$sha" 2>/dev/null | cut -c1-68)"
        date="$(git log -1 --format='%ad' --date=short "$sha" 2>/dev/null)"
        if git merge-base --is-ancestor "$sha" "$BASE" 2>/dev/null; then
            state="IN_MAIN "
        else
            state="ORPHANED"
        fi
        printf '  %s  %s  %s  %s\n' "$state" "${sha:0:8}" "$date" "$subject"
        if [ "$state" = "ORPHANED" ]; then
            carriers="$(git branch -a --contains "$sha" --format='%(refname:short)' 2>/dev/null \
                        | grep -v '^origin/HEAD' | head -n 4 | tr '\n' ' ')"
            printf '            carried by: %s\n' "$carriers"
        fi
    done

    # Recount outside the subshell so the exit summary is accurate.
    while read -r sha; do
        git merge-base --is-ancestor "$sha" "$BASE" 2>/dev/null || orphan_count=$((orphan_count + 1))
    done < <(sort -u "$shas_file")
fi
echo

# ---------------------------------------------------------------- branch names
echo "=============================================================="
echo " BRANCH NAMES"
echo "=============================================================="
for kw in "$@"; do
    found="$(git branch -a --list "*${kw}*" --format='%(refname:short)' 2>/dev/null | grep -v '^origin/HEAD')"
    if [ -z "$found" ]; then
        echo "  [$kw] no branch names match"
    else
        printf '%s\n' "$found" | sed 's/^/  /'
    fi
done
echo

# ---------------------------------------------------------------- issues and pull requests
echo "=============================================================="
echo " ISSUES AND PULL REQUESTS (open and closed)"
echo "=============================================================="
if ! command -v gh >/dev/null 2>&1; then
    echo "  gh is not installed. Check github.com by hand."
else
    for kw in "$@"; do
        echo "  [$kw] issues:"
        gh issue list --state all --search "$kw" --limit 15 \
            --json number,state,title --jq '.[] | "    #\(.number)\t\(.state)\t\(.title)"' 2>/dev/null \
            || echo "    (query failed)"
        # baseRefName is the column that matters. 28 merged PRs in this repo used
        # cre-designbench as their base, so they read MERGED and never reached main.
        echo "  [$kw] pull requests (MERGED into a base other than main did NOT reach main):"
        gh pr list --state all --search "$kw" --limit 15 \
            --json number,state,headRefName,baseRefName,title \
            --jq '.[] | "    #\(.number)\t\(.state)\t->\(.baseRefName)\t\(.headRefName)\t\(.title)"' 2>/dev/null \
            || echo "    (query failed)"
    done
fi
echo

echo "=============================================================="
if [ "$orphan_count" -gt 0 ]; then
    echo " RESULT: $orphan_count orphaned commit(s). Read them before you write anything."
else
    echo " RESULT: no orphaned commits found for these keywords."
    echo " A clean result proves only that these keywords found nothing. Try an identifier"
    echo " from the code you expect to change."
fi
echo "=============================================================="
