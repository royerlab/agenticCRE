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
#
# Requirements: an HPC with environment modules ('module load anaconda') and a
# conda env named gReLu.

# --- clear CLAUDECODE so launched agents don't think they're inside Claude Code ---
# This sits ABOVE every guard below that can `return 1`. Real callers source
# this script under `set -uo pipefail` (no `-e`): a failing `return 1` does not
# stop them, so whatever CLAUDECODE state exists at the point of a trip is what
# they run with. Clearing it first means a rejected shadow can never leave
# CLAUDECODE=1 behind in a caller that ignores our exit code.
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

# --- libstdc++ pin: the env's libstdc++ must load before the system one ---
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

# The PYTHONPATH export now happens AFTER the XDG block below. See the note
# there: the import check needs XDG already pointed off lustre.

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

# --- PYTHONPATH shadow, normalized, then verified -----------------------------
#
# The XDG block above must stay BEFORE the import check below. That check runs
# `python -c 'import agenticcre'`. With XDG still pointing at lustre, any
# import that reaches genomepy's sqlite diskcache raises
# `sqlite3.OperationalError: locking protocol`, and the guard would abort a
# good activation.
#
# Resolve the worktree's src/ to an absolute, symlink-free path BEFORE using
# it. `${_AGENTICCRE_WORKTREE}` may be relative (the "." that several call
# sites prescribe); exporting that raw value makes the shadow cwd-dependent, so
# a subprocess launched from a different cwd (an MCP server, a tool call) loses
# it and silently falls back to the gReLu env's editable install of
# `agenticcre`, which may point at an unrelated worktree.
_AGENTICCRE_SRC="$(cd "${_AGENTICCRE_WORKTREE}/src" && pwd -P)"
# Saved so a failed shadow attempt can put PYTHONPATH back exactly as it was,
# instead of leaving a half-applied, rejected value in the caller's env.
_AGENTICCRE_PREV_PYTHONPATH="${PYTHONPATH:-}"
export PYTHONPATH="${_AGENTICCRE_SRC}${PYTHONPATH:+:${PYTHONPATH}}"

# Exporting PYTHONPATH is not proof that `import agenticcre` resolves there.
# agenticcre/__init__.py is deliberately lazy — it imports nothing heavy — so
# this check cannot fail for a missing optional dependency. It fails only when
# the shadow did not take effect, which is the condition it exists for.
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

# The commit of the shadowed worktree. A shadow can point at the right tree and
# still be weeks stale, so the path alone is not enough: record both.
_AGENTICCRE_SHA="$(git -C "${_AGENTICCRE_WORKTREE}" rev-parse --short HEAD 2>/dev/null || true)"
[ -n "${_AGENTICCRE_SHA}" ] || _AGENTICCRE_SHA="unknown"
# -uno keeps this fast on worktrees holding large untracked results/ trees.
if [ -n "$(git -C "${_AGENTICCRE_WORKTREE}" status --porcelain -uno 2>/dev/null)" ]; then
    _AGENTICCRE_SHA="${_AGENTICCRE_SHA}-dirty"
fi
# Exported for a consumer: scripts/cre-designbench/bench_schema.py reads
# AGENTICCRE_BUILD_PATH into run_metadata.build_path. Its harness_commit field
# already records the intended tree's commit; this is the other half, the
# package path `import agenticcre` actually resolved to.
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

# --- you-are-in-another-tree warning ------------------------------------------
#
# The guard above proves the shadow TOOK EFFECT. It does not prove the shadow is
# the tree you are standing in. Sourcing ANOTHER worktree's copy by absolute
# path shadows that worktree, by design, so `source /other/wt/scripts/
# activate_grelu.sh` makes your tests exercise its source while you sit in your
# own tree. That produces test failures that come from the other tree's source.
#
# This is a WARNING, not a refusal: shadowing another tree on purpose is a valid
# thing to do. It also only helps once every worktree carries it, because the
# copy being sourced is the one that runs. That is why
# scripts/assert_agenticcre_tree.sh exists as a separate command: this script
# runs in whatever shell sources it, and if that source line is piped or wrapped
# in $( ), its exports die in a subshell while this banner still prints from
# inside it.
_AG_HERE="$(git rev-parse --show-toplevel 2>/dev/null || true)"
if [ -n "${_AG_HERE}" ] && [ "${PYTHONPATH%%:*}" != "${_AG_HERE}/src" ]; then
    echo "  !! WARNING: shadow is ${PYTHONPATH%%:*}" >&2
    echo "  !!          but you are in  ${_AG_HERE}" >&2
    echo "  !! Tests here will run against the OTHER tree's source." >&2
    echo "  !! Source this repo's own copy instead:  source ./scripts/activate_grelu.sh" >&2
fi
unset _AG_HERE
