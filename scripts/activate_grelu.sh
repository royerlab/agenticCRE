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

# --- clear CLAUDECODE so launched agents don't think they're inside Claude Code ---
unset CLAUDECODE

unset _AGENTICCRE_WORKTREE

echo "gReLu env active"
echo "  CONDA_DEFAULT_ENV=${CONDA_DEFAULT_ENV}"
echo "  python: $(command -v python)"
echo "  PYTHONPATH shadow: ${PYTHONPATH%%:*}"
