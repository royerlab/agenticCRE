#!/usr/bin/env bash
# Submit one round. Run this instead of calling sbatch by hand.
#
#   ./scripts/hpc_loop/launch.sh <round_number> [git_sha]
#
# Four of the first five rounds died in the submit line rather than in the
# code under test: a goal path read after a cd, a checkpoint variable the
# shell had dropped, a --chdir that does not set SLURM_SUBMIT_DIR, and a
# missing --export. Every one of those is a property of how sbatch was
# called. This script fixes all four in one place.
set -uo pipefail

ROUND=${1:?usage: launch.sh <round_number> [git_sha]}
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
SCRATCH=/hpc/scratch/group.data.science/$USER/agenticcre-hpc-loop

# The commit under test. Default to whatever origin/main is right now, so a
# round always records a real sha rather than inheriting a stale one.
if [ -n "${2:-}" ]; then
    SHA=$2
else
    SHA=$(git -C "$HERE" rev-parse origin/main) || exit 1
fi

ROUND_DIR="$SCRATCH/round-$(printf '%02d' "$ROUND")"
if [ -e "$ROUND_DIR" ]; then
    echo "refusing: $ROUND_DIR exists. This loop never overwrites a round." >&2
    echo "pick the next free number." >&2
    exit 2
fi

# sbatch must be INVOKED from the loop checkout: SLURM_SUBMIT_DIR is the
# invocation directory, and --chdir does not set it.
cd "$HERE" || exit 1

# Cap the optimizer budget by default. Round 7 showed the cap works: its ISM
# seeds finished inside it. Override by exporting either name before calling.
export AGENTICCRE_MAX_OPT_ITERS=${AGENTICCRE_MAX_OPT_ITERS:-20}
export AGENTICCRE_MAX_OPT_INITS=${AGENTICCRE_MAX_OPT_INITS:-1}

echo "round     $ROUND"
echo "caps      iters=$AGENTICCRE_MAX_OPT_ITERS inits=$AGENTICCRE_MAX_OPT_INITS"
echo "sha       $SHA"
echo "round_dir $ROUND_DIR"
exec sbatch \
    --export=ALL,AGENTICCRE_MAX_OPT_ITERS=$AGENTICCRE_MAX_OPT_ITERS,AGENTICCRE_MAX_OPT_INITS=$AGENTICCRE_MAX_OPT_INITS,AGENTICCRE_LOOP_REPO=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE \
    scripts/hpc_loop/round.sbatch \
    "$ROUND_DIR" \
    "$SHA" \
    "$HERE/scripts/hpc_loop/goal_notochord_24hpf.txt"
