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
export PYTHONPATH="${_AGENTICCRE_WORKTREE}/src${PYTHONPATH:+:${PYTHONPATH}}"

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

# --- clear CLAUDECODE so launched agents don't think they're inside Claude Code ---
unset CLAUDECODE

unset _AGENTICCRE_WORKTREE

echo "gReLu env active"
echo "  CONDA_DEFAULT_ENV=${CONDA_DEFAULT_ENV}"
echo "  python: $(command -v python)"
echo "  PYTHONPATH shadow: ${PYTHONPATH%%:*}"
echo "  XDG_CACHE_HOME: ${XDG_CACHE_HOME}  (genomepy sqlite off lustre)"
echo "  HF_HOME: ${HF_HOME}"
echo "  AGENTICCRE_DATA_DIR: ${AGENTICCRE_DATA_DIR}"
