#!/usr/bin/env bash
# Activate the `gReLu` conda env and shadow the editable install of
# `agenticcre` with the requested worktree's `src/` directory.
#
# Usage (must be SOURCED, not executed):
#
#     source scripts/activate_grelu.sh                # shadow with current repo root
#     source scripts/activate_grelu.sh /path/to/wt    # shadow with explicit worktree path
#
# Why this exists:
#
# The gReLu env's editable install of `agenticcre` may point at a stale
# worktree (e.g., `agenticCRE-support-mammalian`) that predates new modules
# such as the mammalian MCP server, the Census disambiguation gate, or
# DanioCell V3 task-schema support. Without PYTHONPATH shadowing, the env
# imports the OLD code and new tools are silently missing.
#
# See CLAUDE.md → "DanioCell Decima — V3 task schema PYTHONPATH override"
# for the long-form gotcha.

# --- clear CLAUDECODE so launched agents don't think they're inside Claude Code ---
# This sits above all three guards below that can `return 1`. Four real
# callers source this script under `set -uo pipefail` (no `-e`): a failing
# `return 1` does not stop them, so whatever CLAUDECODE state exists at the
# point of a trip is what they run with. Clearing it first, before any guard
# has a chance to trip, means a rejected shadow can never leave CLAUDECODE=1
# behind in a caller that ignores our exit code.
unset CLAUDECODE

# --- module init (RHEL8 HPC has two possible init paths) ---
if [ -f /etc/profile.d/modules.sh ]; then
    # shellcheck disable=SC1091
    source /etc/profile.d/modules.sh
elif [ -f /usr/share/Modules/init/bash ]; then
    # shellcheck disable=SC1091
    source /usr/share/Modules/init/bash
fi

module load anaconda

# --- conda activate gReLu ---
if [ -z "${CONDA_EXE:-}" ]; then
    echo "activate_grelu.sh: conda not found after 'module load anaconda'" >&2
    return 1 2>/dev/null || exit 1
fi
# shellcheck disable=SC1091
source "$("${CONDA_EXE}" info --base)/etc/profile.d/conda.sh"
conda activate gReLu

# --- libstdc++ pin (per CLAUDE.md feedback_slurm_libstdcpp) ---
export LD_LIBRARY_PATH="${CONDA_PREFIX}/lib:${LD_LIBRARY_PATH:-}"

# --- PYTHONPATH shadow ---
# Default: the worktree containing this script (works for sourced calls
# regardless of cwd).
if [ "$#" -ge 1 ] && [ -n "$1" ]; then
    _AGENTICCRE_WORKTREE="$1"
else
    # ${BASH_SOURCE[0]} is the path of THIS script when sourced.
    _AGENTICCRE_WORKTREE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
fi

if [ ! -d "${_AGENTICCRE_WORKTREE}/src/agenticcre" ]; then
    echo "activate_grelu.sh: ${_AGENTICCRE_WORKTREE}/src/agenticcre not found — refusing to shadow." >&2
    return 1 2>/dev/null || exit 1
fi

# --- genomepy cache off lustre (sqlite cannot lock there) ---------------------
#
# genomepy builds a diskcache (sqlite) under user_cache_dir(), i.e. under
# XDG_CACHE_HOME / ~/.cache. Since ~/.cache was symlinked to lustre scratch,
# importing genomepy -- which grelu.sequence.format does at import time -- can
# fail with:
#     sqlite3.OperationalError: locking protocol
# That aborts pytest at COLLECTION, so the whole unit suite becomes unrunnable
# rather than one test failing. Lustre does not support the POSIX locking sqlite
# needs; the cache is small and regenerable, so it belongs on node-local disk.
#
# EVERY multi-GB cache that keys on XDG must be pinned to where it already
# resolves BEFORE XDG moves, or the artifacts are orphaned and silently
# re-downloaded into $TMPDIR:
#   HF_HOME             -> Decima + Borzoi checkpoints (~6 GB)
#   AGENTICCRE_DATA_DIR -> agenticcre.paths.data_dir(), i.e. the mm10 genome
#                          (2.79 GB) + GTF staged by `agenticcre fetch-data`
# Missing the second one turned every mouse mm10 test into a silent SKIP --
# green suite, coverage quietly gone. Derived, never hardcoded.
if [ -z "${HF_HOME:-}" ]; then
    export HF_HOME="${XDG_CACHE_HOME:-${HOME}/.cache}/huggingface"
fi
if [ -z "${AGENTICCRE_DATA_DIR:-}" ]; then
    export AGENTICCRE_DATA_DIR="${XDG_CACHE_HOME:-${HOME}/.cache}/agenticcre"
fi
export XDG_CACHE_HOME="${TMPDIR:-/tmp}/agenticcre-cache-${USER:-$(id -un)}"
mkdir -p "${XDG_CACHE_HOME}"

# The XDG block above must stay BEFORE the import check below. That check
# runs `python -c 'import agenticcre'`, which pulls in grelu -> genomepy ->
# a sqlite diskcache under XDG_CACHE_HOME. With XDG still pointing at lustre
# that import raises `sqlite3.OperationalError: locking protocol`, and the
# guard would abort a perfectly good activation.
# Resolve the worktree's src/ to an absolute, symlink-free path BEFORE using it
# for anything. `${_AGENTICCRE_WORKTREE}` may be relative (e.g. the "." that
# three call sites in this repo prescribe); exporting that raw value makes the
# shadow cwd-dependent, so a subprocess launched from a different cwd (an MCP
# server, a tool call) loses it and silently falls back to the gReLu env's
# editable install of `agenticcre`, which may point at an unrelated worktree.
# This was exactly D24's failure mode once a build was pinned via `.`.
_AGENTICCRE_SRC="$(cd "${_AGENTICCRE_WORKTREE}/src" && pwd -P)"
# Saved so a failed shadow attempt below can put PYTHONPATH back exactly as it
# was, instead of leaving a half-applied, rejected value exported into the
# caller's environment.
_AGENTICCRE_PREV_PYTHONPATH="${PYTHONPATH:-}"
export PYTHONPATH="${_AGENTICCRE_SRC}${PYTHONPATH:+:${PYTHONPATH}}"

# --- verify the shadow, and record which build it selected ---
# Exporting PYTHONPATH is not proof that `import agenticcre` actually resolves
# there — an isolated interpreter or a subprocess that scrubs the environment
# ignores it, and it falls back to the editable install.
_AGENTICCRE_BUILD="$(python -c 'import agenticcre, os, sys; sys.stdout.write(os.path.realpath(agenticcre.__file__))' 2>/dev/null || true)"
if [ -z "${_AGENTICCRE_BUILD}" ]; then
    echo "activate_grelu.sh: 'import agenticcre' failed after shadowing with ${_AGENTICCRE_SRC}." >&2
    echo "  Is python on PATH, and does ${_AGENTICCRE_SRC}/agenticcre/__init__.py exist?" >&2
    export PYTHONPATH="${_AGENTICCRE_PREV_PYTHONPATH}"
    unset _AGENTICCRE_WORKTREE _AGENTICCRE_SRC _AGENTICCRE_BUILD _AGENTICCRE_PREV_PYTHONPATH
    return 1 2>/dev/null || exit 1
fi
case "${_AGENTICCRE_BUILD}" in
    "${_AGENTICCRE_SRC}"/*) ;;
    *)
        echo "activate_grelu.sh: the PYTHONPATH shadow did NOT take effect. Refusing to continue." >&2
        echo "  requested: ${_AGENTICCRE_SRC}" >&2
        echo "  resolved:  ${_AGENTICCRE_BUILD}" >&2
        export PYTHONPATH="${_AGENTICCRE_PREV_PYTHONPATH}"
        unset _AGENTICCRE_WORKTREE _AGENTICCRE_SRC _AGENTICCRE_BUILD _AGENTICCRE_PREV_PYTHONPATH
        return 1 2>/dev/null || exit 1
        ;;
esac
unset _AGENTICCRE_PREV_PYTHONPATH
_AGENTICCRE_SHA="$(git -C "${_AGENTICCRE_WORKTREE}" rev-parse --short HEAD 2>/dev/null || true)"
[ -n "${_AGENTICCRE_SHA}" ] || _AGENTICCRE_SHA="unknown"
# -uno keeps this fast on worktrees holding large untracked results/ trees.
if [ -n "$(git -C "${_AGENTICCRE_WORKTREE}" status --porcelain -uno 2>/dev/null)" ]; then
    _AGENTICCRE_SHA="${_AGENTICCRE_SHA}-dirty"
fi
# Exported for two consumers: scripts/cre-designbench/bench_schema.py reads
# AGENTICCRE_BUILD_PATH into run_metadata.build_path (its harness_commit field
# already records the intended tree's commit from `git rev-parse` on the same
# repo_root — this is the other half, the package path `import agenticcre`
# actually resolved to). A subprocess sourcing this script separately (an MCP
# server, say) gets the same two values without re-deriving them, PROVIDED it
# inherits this shell's exported environment.
export AGENTICCRE_BUILD_PATH="${_AGENTICCRE_BUILD}"
export AGENTICCRE_BUILD_SHA="${_AGENTICCRE_SHA}"

unset _AGENTICCRE_WORKTREE _AGENTICCRE_SRC _AGENTICCRE_BUILD _AGENTICCRE_SHA

echo "gReLu env active"
echo "  CONDA_DEFAULT_ENV=${CONDA_DEFAULT_ENV}"
echo "  python: $(command -v python)"
echo "  PYTHONPATH shadow: ${PYTHONPATH%%:*}"
echo "  XDG_CACHE_HOME: ${XDG_CACHE_HOME}  (genomepy sqlite off lustre)"
echo "  HF_HOME: ${HF_HOME}"
echo "  AGENTICCRE_DATA_DIR: ${AGENTICCRE_DATA_DIR}"
echo "  agenticcre build: ${AGENTICCRE_BUILD_PATH}"
echo "  agenticcre sha:   ${AGENTICCRE_BUILD_SHA}"

# --- resolution guard -------------------------------------------------------
#
# Two ways to end up testing a tree you did not mean to test. Both are silent,
# both produce large, stable, plausible failure counts, and both were hit
# repeatedly on 2026-08-31 (one of them by the instructions handed to a fleet of
# 37 agents, which is how ~450 phantom failures got reported as real).
#
#   1. Sourcing ANOTHER worktree's copy by absolute path. The shadow defaults to
#      the worktree containing THIS script, so `source /other/wt/scripts/
#      activate_grelu.sh` shadows /other/wt while you sit in your own tree, and
#      your tests run against its source.
#   2. Piping or redirecting the source line. `source ... | tail` and
#      `x=$(source ...; python ...)` run it in a SUBSHELL, so every export dies
#      with that subshell and the editable install wins. The banner above still
#      prints happily from inside the subshell, so it looks like it worked.
#
# The guard below catches both: it warns when the shadow does not match the
# current repo, and it asks Python where agenticcre actually resolves.
_AG_SHADOW="${PYTHONPATH%%:*}"
_AG_HERE="$(git rev-parse --show-toplevel 2>/dev/null || true)"
if [ -n "${_AG_HERE}" ] && [ "${_AG_SHADOW}" != "${_AG_HERE}/src" ]; then
    echo "  !! WARNING: shadow is ${_AG_SHADOW}" >&2
    echo "  !!          but you are in  ${_AG_HERE}" >&2
    echo "  !! Tests here will run against the OTHER tree's source." >&2
    echo "  !! Source this repo's own copy instead:  source ./scripts/activate_grelu.sh" >&2
fi
_AG_RESOLVED="$(python -c "import agenticcre,sys;sys.stdout.write(agenticcre.__file__)" 2>/dev/null || true)"
case "${_AG_RESOLVED}" in
    "${_AG_SHADOW}"/agenticcre/__init__.py)
        echo "  resolution OK: agenticcre -> ${_AG_RESOLVED}" ;;
    "")
        echo "  !! WARNING: python could not import agenticcre. If you PIPED or REDIRECTED" >&2
        echo "  !!          this script, its exports were lost to a subshell. Source it plainly." >&2 ;;
    *)
        echo "  !! WARNING: agenticcre resolves to ${_AG_RESOLVED}" >&2
        echo "  !!          which is NOT under the shadow ${_AG_SHADOW}." >&2
        echo "  !! Any test result from this shell is about the wrong tree. Do not trust it." >&2 ;;
esac
unset _AG_SHADOW _AG_HERE _AG_RESOLVED
