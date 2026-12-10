#!/usr/bin/env bash
#
# Assert that `agenticcre` resolves inside THIS worktree, and exit non-zero if not.
#
# Run this as a SEPARATE command, after activating, and before believing any test
# result:
#
#     cd <your worktree>
#     source ./scripts/activate_grelu.sh
#     ./scripts/assert_agenticcre_tree.sh || echo "do not trust test output"
#     TEST_MODE=fast python -m pytest tests/unit -q
#
# WHY THIS IS A SEPARATE SCRIPT, and not a check inside activate_grelu.sh.
# activate_grelu.sh runs in whatever shell sources it. If that source line is
# PIPED or wrapped in $( ), it runs in a subshell: the exports die there, and a
# check inside the script reports success from inside that same subshell while
# the parent shell has neither PYTHONPATH nor python. The check has to run in the
# shell that will actually run the tests, which means a separate command.
#
# Both failure modes this catches:
#   * `source /other/worktree/scripts/activate_grelu.sh` — the shadow defaults to
#     the worktree containing the script, so another tree's source is tested.
#     A wrong PYTHONPATH reproduces the same failures every time, so a repeat
#     run does not show the error.
#   * `source ./scripts/activate_grelu.sh | tail -3`, and
#     `r=$(source ./scripts/activate_grelu.sh; python -m pytest ...)` — exports
#     lost to a subshell, editable install wins silently.
#
set -uo pipefail

want="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"

if ! command -v python >/dev/null 2>&1; then
    echo "FAIL: no 'python' on PATH." >&2
    echo "      activate_grelu.sh was not sourced in THIS shell. If you piped or" >&2
    echo "      wrapped the source line in \$( ), its exports died in a subshell." >&2
    exit 1
fi

got="$(python -c 'import agenticcre,sys; sys.stdout.write(agenticcre.__file__)' 2>/dev/null || true)"

if [ -z "$got" ]; then
    echo "FAIL: python cannot import agenticcre (PYTHONPATH=${PYTHONPATH:-<empty>})." >&2
    exit 1
fi

case "$got" in
    "$want"/src/agenticcre/__init__.py)
        echo "OK: agenticcre -> $got"
        exit 0 ;;
    *)
        echo "FAIL: agenticcre resolves OUTSIDE this worktree." >&2
        echo "      this worktree: $want" >&2
        echo "      resolves to:   $got" >&2
        echo "      Every test result from this shell describes the WRONG tree." >&2
        echo "      Fix: cd '$want' && source ./scripts/activate_grelu.sh" >&2
        exit 1 ;;
esac
