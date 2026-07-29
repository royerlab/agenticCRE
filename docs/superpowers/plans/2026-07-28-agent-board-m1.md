# agent-board (abd) — M1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship a working terminal kanban board over parallel Claude Code agent worktrees — declared threads, derived git state, derived columns, plain-ANSI renderer — installable as a plugin in any git repo.

**Architecture:** A stdlib-only Python package (`agent_board/`) behind a POSIX `sh` launcher (`bin/abd`), shipped as a Claude Code plugin. Declared state lives in one JSON file per thread under `<git-common-dir>/agent-board/threads/<id>/`; **all** display state (columns, ahead/behind, dirty, activity) is recomputed at render and never persisted. One layout engine computes all geometry; emit backends only colour it.

**Tech Stack:** Python ≥ 3.8 stdlib only (no third-party imports in `agent_board/`; `rich` is an optional runtime upgrade behind `try/except ImportError`). POSIX `sh` for the launcher. `git` ≥ 2.36 CLI. pytest for tests.

**Spec:** `docs/superpowers/specs/2026-07-27-agent-board-design.md` (in the `agenticCRE` repo). Section references below (§N) point there. **Read §1–§5 before Task 1.**

**Repo:** All paths in this plan are relative to `/hpc/projects/data.science/yangjoon.kim/github_repos/claude-plugins/` — the existing marketplace repo. Work on a branch: `git -C /hpc/projects/data.science/yangjoon.kim/github_repos/claude-plugins checkout -b agent-board-m1`.

## Global Constraints

Every task's requirements implicitly include this section. Values are copied verbatim from the spec.

- **Python floor is 3.8.** `subprocess.run(capture_output=…)` is 3.7+; `/usr/bin/python3` here is 3.6.8 and must never be used. (§2.3)
- **`agent_board/` imports stdlib only.** The single permitted exception is `import rich` inside `try/except ImportError` in `render/emit_rich.py` (M3). No `PyYAML`, no `tomllib` — config is JSON because no Python ships a stdlib TOML *writer*. (§2.4)
- **`--no-optional-locks` and `GIT_OPTIONAL_LOCKS=0` on EVERY git invocation.** Plain `git status` rewrites the index and took `index.lock`, failing **13 of 80** concurrent agent git operations; with the flag, 0/80. This is the single most important safety rule. (§5)
- **The tool is strictly read-only toward repos.** Never `cd`; never run `init`, `fetch`, `reset`, `commit`, `worktree add`, `gc`; never write inside any worktree. (§5)
- **Timestamps are UTC, `Z`-suffixed**, produced by exactly `time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())`. Never `%z`. (§3.1)
- **`O_CREAT|O_EXCL` is the only permitted locking primitive. `flock`/`fcntl` are FORBIDDEN** — `$HOME` is mounted `nolock,local_lock=all`, making them client-local and useless across nodes. (§4.3)
- **Atomic write only**: tempfile in `os.path.dirname(target)` (never `$TMPDIR` — it is empty on this host and would be a cross-device `EXDEV`), `fsync`, `os.replace`, then `fsync` the directory. Never rewrite in place: in-place `O_TRUNC` produced torn reads **21.05%** (lustre) / **53.65%** (NFS) of the time. (§4.2)
- **Every entry point calls `sys.stdout.reconfigure(encoding="utf-8", errors="replace")` before any output.** Under `LC_ALL=C`, printing `é` raises `UnicodeEncodeError` and exits 1. (§7.6)
- **`abd hook …` always exits 0**, prints nothing on any failure, and never breaks a session. (§7.6)
- **Threads dir** is `<git-common-dir>/agent-board/`. Verified invisible to `git status --porcelain`, `git ls-files --others --exclude-standard`, and `git clean -xdn`, and survives `git gc`/`git worktree prune`. **Never edit `.gitignore`.** (§2.1, §4.1)
- **No `forge.enabled` or `jobs.enabled` config key may exist** — capability enablement is *derived* and reported by `abd doctor`. Note the deliberate exception: `collisions.enabled` **is** legitimate, because it is a user preference (turn the feature off), not a capability probe. (§2.4)
- **Config lists REPLACE on merge, dicts deep-merge.** Therefore the only user-facing list key is the additive `collisions.ignore_globs_extra`; a replaceable `collisions.ignore_globs` must not exist, or one added pattern silently drops all 30 defaults. (§2.4, §6.2)
- **Platform: Linux, macOS, WSL.** Windows is not supported in M1.
- **Commit in the feature worktree, never in the main checkout.** `…/github_repos/claude-plugins` is the **`main`** checkout and carries unrelated uncommitted work; committing there would put agent-board on `main`. All work happens in the `agent-board-m1` worktree. Every commit step below uses `cd "$REPO"`.
- **Test interpreter.** Only the conda env has pytest here. Export once per shell:
  ```bash
  export REPO=/hpc/projects/data.science/yangjoon.kim/github_repos/claude-plugins-agent-board-m1
  export ABD=$REPO/plugins/agent-board
  export PY=/home/yang-joon.kim/.conda/envs/gReLu/bin/python   # py3.10, pytest 9.0.2
  export PYTHONPATH=$ABD${PYTHONPATH:+:$PYTHONPATH}
  ```
  `$REPO` is the worktree root; re-point it if the worktree is ever recreated elsewhere.
  All `Run:` commands below use `$PY -m pytest`. `/usr/bin/python3.{9,11,12}` have **no** pytest.
- **Never `cd` in a test or fixture.** During spec verification a `cd $TMPDIR/x` silently failed (empty `$TMPDIR`) and a following `git init` re-initialised **inside the real repo**, landing two commits on `main`. Use `git -C` exclusively and `tmp_path` for scratch. (§11.1)

---

## File Structure

```
plugins/agent-board/
├── .claude-plugin/plugin.json      T1  manifest (author MUST be an object)
├── README.md                       T1  install + the three gotchas
├── bin/abd                         T1  sh launcher: resolve symlinks, pick python ≥3.8, exec
├── agent_board/
│   ├── __init__.py                 T1  __version__
│   ├── __main__.py                 T1  entry; stdout reconfigure; dispatch to cli.main
│   ├── cli.py                      T1/T6/T12  argparse subcommands
│   ├── timeutil.py                 T2  utcnow_z()
│   ├── config.py                   T2  DEFAULTS, load_config, deep_merge, env overrides
│   ├── anchor.py                   T3  git_common_dir (pure-python + subprocess), threads dir
│   ├── store.py                    T4/T5/T7  atomic write, resilient read, locks, event shards
│   ├── model.py                    T6  slugify, thread record, load_thread/_status, mutate
│   ├── derive/
│   │   ├── __init__.py             T8
│   │   ├── git_.py                 T8  _git, worktrees, default branch, ahead/behind, status
│   │   └── columns.py              T9  column(), needs_attention(), stale_blocks()
│   └── render/
│       ├── __init__.py             T10
│       ├── glyphs.py               T10 GLYPH/ASCII tables + import-time assertions
│       ├── palette.py              T10 dark/light palettes
│       ├── layout.py               T11 Span, cw/clip/pad, col_widths, render_board
│       └── emit_plain.py           T11 emit_plain
└── tests/
    ├── conftest.py                 T3  tmp_repo fixtures (never cd)
    ├── test_config.py              T2
    ├── test_anchor.py              T3
    ├── test_store_write.py         T4
    ├── test_store_lock.py          T5
    ├── test_model.py               T6
    ├── test_events.py              T7
    ├── test_git.py                 T8
    ├── test_columns.py             T9
    ├── test_glyphs.py              T10
    └── test_render.py              T11/T12
```

Responsibility boundaries: `store.py` knows bytes and locks but nothing about threads; `model.py` knows the thread record but never runs git; `derive/` runs git but never writes; `render/` is pure and never touches the filesystem. Any import that crosses those lines backwards is a bug.

---

## Task 1: Plugin scaffold and launcher

**Files:**
- Create: `plugins/agent-board/.claude-plugin/plugin.json`
- Create: `plugins/agent-board/bin/abd`
- Create: `plugins/agent-board/agent_board/__init__.py`
- Create: `plugins/agent-board/agent_board/__main__.py`
- Create: `plugins/agent-board/agent_board/cli.py`
- Create: `plugins/agent-board/README.md`
- Modify: `.claude-plugin/marketplace.json` (add one entry to the existing `plugins` array)
- Test: `plugins/agent-board/tests/test_launcher.sh`

**Interfaces:**
- Consumes: nothing.
- Produces: `agent_board.__version__: str`; `agent_board.cli.main(argv: list) -> int`; the executable `bin/abd` accepting `--version` and `hook`.

- [ ] **Step 1: Write the failing launcher test**

Create `plugins/agent-board/tests/test_launcher.sh`:

```sh
#!/bin/sh
# Launcher contract tests. Run under BOTH dash and bash.
set -eu
ABD_BIN="$(dirname "$0")/../bin/abd"
fail() { echo "FAIL: $1" >&2; exit 1; }

# 1. --version prints a version and exits 0
out=$("$ABD_BIN" --version) || fail "--version exited non-zero"
echo "$out" | grep -qE '^agent-board [0-9]+\.[0-9]+\.[0-9]+$' || fail "bad --version: $out"

# 2. hook subcommand exits 0 even with NO usable interpreter
out=$(ABD_PYTHON=/nonexistent/python PATH=/nonexistent "$ABD_BIN" hook session-start </dev/null 2>&1) \
  || fail "hook must exit 0 with no interpreter"
[ -z "$out" ] || fail "hook must print nothing when disabled, got: $out"

# 3. non-hook subcommand with no interpreter exits 127 with one stderr line
set +e
out=$(ABD_PYTHON=/nonexistent/python PATH=/nonexistent "$ABD_BIN" board 2>&1); rc=$?
set -e
[ "$rc" = "127" ] || fail "expected rc=127 with no interpreter, got $rc"
echo "$out" | grep -q 'no python' || fail "expected a 'no python' message, got: $out"

# 4. works when symlinked onto PATH (resolves its own root)
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
ln -s "$(cd "$(dirname "$ABD_BIN")" && pwd)/abd" "$tmp/abd"
env -i PATH="$tmp:/usr/bin:/bin" "$tmp/abd" --version >/dev/null || fail "symlink install broken"

# 5. hook is silent and exits 0 on the NORMAL path (working interpreter).
#    Cases 2 and 3 only exercise the shell-level no-interpreter fallback, so
#    without this the production hook path is untested.
out=$("$ABD_BIN" hook session-start </dev/null 2>&1) || fail "hook must exit 0 with a working interpreter"
[ -z "$out" ] || fail "hook must print nothing on the normal path, got: $out"

echo "PASS"
```

```bash
chmod +x plugins/agent-board/tests/test_launcher.sh
```

- [ ] **Step 2: Run it to verify it fails**

Run: `sh $ABD/tests/test_launcher.sh`
Expected: FAIL — `bin/abd` does not exist yet (`sh: .../bin/abd: No such file or directory`).

- [ ] **Step 3: Write the launcher and the minimal package**

Create `plugins/agent-board/bin/abd` (then `chmod +x`). Three bugs this shape exists to avoid, all measured (§2.3): a bare `exec "$(_pick)"` prints `exec: : not found` because a command substitution's non-zero status in argument position does **not** trigger `set -e`; `-m agent_board` fails without an explicit `PYTHONPATH`; and `$(dirname "$0")` breaks when `abd` is symlinked onto `PATH`.

**`dirname` must NOT be used.** It is an external command, so launcher test 2
(`PATH=/nonexistent ... abd hook`) kills the script at the first command
substitution — under `set -e`, before it ever reaches the `hook` guard that is
supposed to exit 0. Hardcoding `/usr/bin/dirname` "fixes" the test while breaking
the portability the whole tool rests on. Use POSIX parameter expansion, which
needs no external command at all. `readlink` has no builtin equivalent and stays
external, but it is only reached when `abd` really is a symlink — a case where
`PATH` is sane.

```sh
#!/bin/sh
set -eu

# Pure-builtin dirname: no PATH, no fork. "/abd" -> "/", "abd" -> "."
_dirname() {
  case $1 in
    */*) _d=${1%/*}; printf '%s' "${_d:-/}" ;;
    *)   printf '.' ;;
  esac
}

_src=$0
while [ -L "$_src" ]; do
  _dir=$(CDPATH= cd -P "$(_dirname "$_src")" && pwd); _src=$(readlink "$_src")
  case $_src in /*) ;; *) _src=$_dir/$_src ;; esac
done
ABD_ROOT=$(CDPATH= cd -P "$(_dirname "$_src")/.." && pwd); export ABD_ROOT

_ok() { "$1" -c 'import sys;raise SystemExit(0 if sys.version_info>=(3,8) else 1)' 2>/dev/null; }
_pick() {
  if [ -n "${ABD_PYTHON:-}" ] && [ -x "${ABD_PYTHON:-}" ] && _ok "$ABD_PYTHON"; then
    printf '%s' "$ABD_PYTHON"; return 0
  fi
  _best=''
  for v in python3.14 python3.13 python3.12 python3.11 python3.10 python3.9 python3.8 python3; do
    _p=$(command -v "$v" 2>/dev/null || true)
    [ -n "$_p" ] || continue
    _ok "$_p" || continue
    [ -z "$_best" ] && _best=$_p
    if "$_p" -c 'import rich' 2>/dev/null; then printf '%s' "$_p"; return 0; fi
  done
  printf '%s' "$_best"
}
_py=$(_pick) || _py=''
if [ -z "$_py" ]; then
  case "${1:-}" in hook) exit 0 ;; esac
  echo "agent-board: no python >= 3.8 found (set ABD_PYTHON)" >&2; exit 127
fi
PYTHONPATH="$ABD_ROOT${PYTHONPATH:+:$PYTHONPATH}" exec "$_py" -m agent_board "$@"
```

Create `plugins/agent-board/agent_board/__init__.py`:

```python
"""agent-board — a kanban board over parallel agent worktrees."""
__version__ = "0.1.0"
```

Create `plugins/agent-board/agent_board/__main__.py`:

```python
import sys


def _reconfigure_stdout():
    # Mandatory: under LC_ALL=C, printing non-ASCII raises UnicodeEncodeError.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def main():
    # The fail-open guard lives HERE, at the process boundary, and must decide
    # "is this a hook?" BEFORE importing cli -- otherwise an import error in
    # cli (or anything it pulls in later) tracebacks out of a hook and breaks
    # the session it was supposed to be invisible to.
    _reconfigure_stdout()
    argv = sys.argv[1:]
    is_hook = bool(argv) and argv[0] == "hook"
    try:
        from agent_board.cli import main as cli_main
        rc = cli_main(argv)
    except BaseException:
        if is_hook:
            raise SystemExit(0)      # never break a coding session
        raise
    raise SystemExit(rc)


if __name__ == "__main__":
    main()
```

Create `plugins/agent-board/agent_board/cli.py`:

```python
import os
import sys

from agent_board import __version__


def _hook(argv):
    """Hook entry. Fails open: prints nothing, always returns 0."""
    try:
        for truthy in ("1", "true", "TRUE", "yes", "YES"):
            if os.environ.get("ABD_DISABLE") == truthy:
                return 0
        if os.path.exists(os.path.expanduser("~/.agent-board-DISABLED")):
            return 0
        return 0  # real behaviour lands in M3
    except BaseException:
        return 0


def main(argv):
    if not argv:
        sys.stdout.write("usage: abd {board,thread,show,hook,init,doctor} ...\n")
        return 2
    cmd = argv[0]
    if cmd in ("--version", "-V"):
        sys.stdout.write("agent-board %s\n" % __version__)
        return 0
    if cmd == "hook":
        return _hook(argv[1:])
    sys.stderr.write("abd: unknown command %r\n" % cmd)
    return 2
```

Note `ABD_DISABLE` matches an explicit allow-list, never `[ -n "$ABD_DISABLE" ]`: the natural way to re-enable is `ABD_DISABLE=0`, which a non-empty test would silently treat as *disabled* (§7.6).

Create `plugins/agent-board/.claude-plugin/plugin.json`. `author` **must** be an object — a bare string fails `claude plugin validate --strict` with `author: Invalid input: expected object, received string` (§2.1):

```json
{
  "name": "agent-board",
  "version": "0.1.0",
  "description": "Live kanban board over parallel Claude Code agents working in git worktrees.",
  "author": {"name": "Yang Joon Kim", "url": "https://github.com/yangjun9095"},
  "homepage": "https://github.com/yangjun9095/claude-plugins",
  "repository": "https://github.com/yangjun9095/claude-plugins",
  "license": "MIT",
  "keywords": ["worktree", "kanban", "orchestration", "git", "tui"]
}
```

Add to the existing `plugins` array in `.claude-plugin/marketplace.json`. As of `origin/main@16d6971` that array holds **9** entries (`weekly-review`, `prep-report`, `analyze-project`, `project-manager`, `paperbanana`, `generate-slides`, `figure-style`, `meeting-distill`, `codeql-quality-review`) — append a tenth and leave all nine byte-identical:

```json
    {
      "name": "agent-board",
      "source": "./plugins/agent-board",
      "description": "Live kanban board over parallel Claude Code agents working in git worktrees",
      "version": "0.1.0"
    }
```

Create `plugins/agent-board/README.md` documenting install and the three verified gotchas (§2.2): **restart Claude Code** after install (plugin `bin/` dirs join `PATH` and hooks register at session start); directory-source marketplaces **copy** into `~/.claude/plugins/cache/`, so local edits need `claude plugin update`; and `claude plugin uninstall` **refuses** while the plugin is enabled at project scope.

- [ ] **Step 4: Run the tests to verify they pass**

Run:
```bash
chmod +x $ABD/bin/abd
sh $ABD/tests/test_launcher.sh
dash $ABD/tests/test_launcher.sh   # if dash is available; CI runs both
claude plugin validate $ABD
```
Expected: `PASS` from the script (both shells) and `✔ Validation passed` from the validator.

- [ ] **Step 5: Commit**

```bash
cd "$REPO"
git add plugins/agent-board .claude-plugin/marketplace.json
git diff --cached --name-only          # verify all 7 files are staged
git commit -m "feat(agent-board): plugin scaffold, sh launcher, version command"
```

---

## Task 2: Timestamps and configuration

**Files:**
- Create: `plugins/agent-board/agent_board/timeutil.py`
- Create: `plugins/agent-board/agent_board/config.py`
- Test: `plugins/agent-board/tests/test_config.py`

**Interfaces:**
- Consumes: nothing.
- Produces: `timeutil.utcnow_z() -> str`; `config.DEFAULTS: dict`; `config.deep_merge(base: dict, over: dict) -> dict`; `config.load_config(start: str) -> dict`; `config.ENV_MAP: dict`.

- [ ] **Step 1: Write the failing tests**

Create `plugins/agent-board/tests/test_config.py`:

```python
import json
import os
import re

import pytest

from agent_board import config, timeutil


def test_utcnow_z_format():
    ts = timeutil.utcnow_z()
    assert re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$", ts), ts


def test_defaults_have_exactly_the_documented_leaf_keys():
    leaves = set()

    def walk(d, prefix=""):
        for k, v in d.items():
            path = "%s%s" % (prefix, k)
            if isinstance(v, dict):
                walk(v, path + ".")
            else:
                leaves.add(path)

    walk(config.DEFAULTS)
    assert leaves == {
        "config_version",
        "project.name", "project.default_branch",
        "storage.mode", "storage.threads_dir", "storage.fsync",
        "forge.cli", "forge.remote", "forge.cache_ttl_seconds",
        "jobs.scheduler", "jobs.cache_ttl_seconds",
        "thresholds.active_commit_days", "thresholds.parked_idle_days",
        "thresholds.needs_attention_idle_hours",
        "collisions.enabled", "collisions.ignore_globs_extra",
        "render.engine",
        "scan.workers",
    }


def test_no_derived_enablement_keys():
    # forge/jobs enablement is DERIVED, never configured -- it caused two real
    # detection bugs. collisions.enabled is a legitimate user preference.
    assert "enabled" not in config.DEFAULTS["forge"]
    assert "enabled" not in config.DEFAULTS["jobs"]
    assert config.DEFAULTS["collisions"]["enabled"] is True


def test_no_replaceable_ignore_globs_key():
    # A replaceable list would silently drop all 30 defaults when a user adds one.
    assert "ignore_globs" not in config.DEFAULTS["collisions"]
    assert config.DEFAULTS["collisions"]["ignore_globs_extra"] == []


def test_deep_merge_merges_dicts_but_replaces_lists():
    base = {"a": {"x": 1, "y": 2}, "l": [1, 2, 3]}
    over = {"a": {"y": 9}, "l": [7]}
    out = config.deep_merge(base, over)
    assert out == {"a": {"x": 1, "y": 9}, "l": [7]}
    assert base == {"a": {"x": 1, "y": 2}, "l": [1, 2, 3]}  # not mutated


def test_missing_config_file_yields_defaults(tmp_path):
    cfg = config.load_config(str(tmp_path))
    assert cfg["thresholds"]["active_commit_days"] == 3
    assert cfg["scan"]["workers"] == 8


def test_project_config_file_overrides_defaults(tmp_path):
    (tmp_path / ".agent-board.json").write_text(
        json.dumps({"thresholds": {"active_commit_days": 10}}))
    cfg = config.load_config(str(tmp_path))
    assert cfg["thresholds"]["active_commit_days"] == 10
    assert cfg["thresholds"]["parked_idle_days"] == 7  # sibling default survives


def test_env_overrides_beat_config_file(tmp_path, monkeypatch):
    (tmp_path / ".agent-board.json").write_text(
        json.dumps({"project": {"default_branch": "from-file"}}))
    monkeypatch.setenv("ABD_DEFAULT_BRANCH", "from-env")
    cfg = config.load_config(str(tmp_path))
    assert cfg["project"]["default_branch"] == "from-env"


def test_corrupt_config_file_falls_back_to_defaults_without_raising(tmp_path):
    (tmp_path / ".agent-board.json").write_text("{not json")
    cfg = config.load_config(str(tmp_path))
    assert cfg["scan"]["workers"] == 8
    assert cfg["_problems"], "a corrupt config must be reported, not silently ignored"


@pytest.mark.parametrize("body", ["[1, 2, 3]", '"a string"', "null", "42"])
def test_valid_json_that_is_not_an_object_is_reported(tmp_path, body):
    """Falling back to defaults is right; doing it silently is not."""
    (tmp_path / ".agent-board.json").write_text(body)
    cfg = config.load_config(str(tmp_path))
    assert cfg["scan"]["workers"] == 8
    assert cfg["_problems"], "a non-dict config must be reported"


def test_unreadable_config_file_is_reported(tmp_path):
    if os.getuid() == 0:
        pytest.skip("root bypasses file permissions")
    p = tmp_path / ".agent-board.json"
    p.write_text('{"scan": {"workers": 2}}')
    p.chmod(0o000)
    try:
        cfg = config.load_config(str(tmp_path))
    finally:
        p.chmod(0o600)          # so tmp_path cleanup cannot fail
    assert cfg["scan"]["workers"] == 8, "must not inherit the unreadable value"
    assert cfg["_problems"], "an unreadable config must be reported"


def test_absent_config_file_reports_no_problem(tmp_path):
    """The contrast that makes the two tests above meaningful: a missing file is
    the normal case and must stay silent."""
    assert config.load_config(str(tmp_path))["_problems"] == []
```

`os` and `pytest` are both genuinely used by these tests (`os.getuid`, `pytest.skip`, `pytest.mark.parametrize`) — do not drop those imports.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `$PY -m pytest $ABD/tests/test_config.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'agent_board'` (until `PYTHONPATH` is set) then `AttributeError` for the missing functions.

Set the path for the remainder of the session:
```bash
export PYTHONPATH=$ABD${PYTHONPATH:+:$PYTHONPATH}
```

- [ ] **Step 3: Write the implementation**

Create `plugins/agent-board/agent_board/timeutil.py`:

```python
import time


def utcnow_z():
    """UTC, Z-suffixed, second precision. Never use %z: it emits a colon-free
    local offset that 3.6 cannot parse back and that sorts wrongly."""
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
```

Create `plugins/agent-board/agent_board/config.py`:

```python
import copy
import io
import json
import os

CONFIG_NAME = ".agent-board.json"

DEFAULTS = {
    "config_version": 1,
    "project":    {"name": None, "default_branch": None},
    "storage":    {"mode": "git-common-dir", "threads_dir": None, "fsync": True},
    "forge":      {"cli": "auto", "remote": "origin", "cache_ttl_seconds": 300},
    "jobs":       {"scheduler": "auto", "cache_ttl_seconds": 60},
    "thresholds": {"active_commit_days": 3, "parked_idle_days": 7,
                   "needs_attention_idle_hours": 24},
    "collisions": {"enabled": True, "ignore_globs_extra": []},
    "render":     {"engine": "auto"},
    "scan":       {"workers": 8},
}

# env var -> dotted config path
ENV_MAP = {
    "ABD_THREADS_DIR":   "storage.threads_dir",
    "ABD_DEFAULT_BRANCH": "project.default_branch",
    "ABD_FORGE_CLI":     "forge.cli",
    "ABD_SCHEDULER":     "jobs.scheduler",
    "ABD_RENDER_ENGINE": "render.engine",
}


def deep_merge(base, over):
    """Dicts merge recursively; every other type (notably lists) REPLACES."""
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def _set_path(cfg, dotted, value):
    parts = dotted.split(".")
    node = cfg
    for p in parts[:-1]:
        node = node.setdefault(p, {})
    node[parts[-1]] = value


_UNREAD = object()      # "nothing to merge" -- distinct from a parsed JSON null


def _read_json(path, problems):
    """Return the parsed object, or the `_UNREAD` sentinel. Records every failure
    EXCEPT a simply absent file.

    Two traps, both load-bearing:
    (1) `None` cannot be the "nothing here" return value, because `json.load`
        returns `None` for a file containing literal `null` -- so a sentinel is
        required or a `null` config is silently indistinguishable from no config.
    (2) `FileNotFoundError` must be caught before the generic `OSError` arm (it
        is a subclass). Otherwise "no config file" collapses into "config file
        exists but is unreadable", and a permission error silently reverts the
        user to defaults with no explanation.
    """
    if not os.path.exists(path):
        return _UNREAD                               # the normal, silent case
    try:
        with io.open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        return _UNREAD                # deleted between exists() and open()
    except (IOError, OSError) as exc:
        problems.append("%s: unreadable: %s" % (path, exc))
        return _UNREAD
    except (ValueError, UnicodeDecodeError) as exc:
        problems.append("%s: %s" % (path, exc))
        return _UNREAD


def load_config(start=None):
    """DEFAULTS < <start>/.agent-board.json < ABD_* env. Never raises."""
    start = start or os.getcwd()
    problems = []
    cfg = copy.deepcopy(DEFAULTS)

    override = os.environ.get("ABD_CONFIG")
    path = override if override else os.path.join(start, CONFIG_NAME)
    found = _read_json(path, problems)
    if isinstance(found, dict):
        cfg = deep_merge(cfg, found)
    elif found is not _UNREAD:
        # valid JSON but not an object (a list, string, number, or `null`):
        # fall back to defaults, but never silently. Compare against the
        # sentinel, NOT None -- `null` must reach this branch.
        problems.append("%s: top level is %s, expected an object"
                        % (path, type(found).__name__))

    for env, dotted in ENV_MAP.items():
        val = os.environ.get(env)
        if val:
            _set_path(cfg, dotted, val)

    cfg["_problems"] = problems
    return cfg
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `$PY -m pytest $ABD/tests/test_config.py -v`
Expected: 9 passed.

- [ ] **Step 5: Commit**

```bash
cd "$REPO"
git add plugins/agent-board/agent_board/timeutil.py \
        plugins/agent-board/agent_board/config.py \
        plugins/agent-board/tests/test_config.py
git commit -m "feat(agent-board): UTC timestamps and JSON config with env precedence"
```

---

## Task 3: Repo anchor and threads-dir resolution

**Files:**
- Create: `plugins/agent-board/agent_board/anchor.py`
- Create: `plugins/agent-board/tests/conftest.py`
- Test: `plugins/agent-board/tests/test_anchor.py`

**Interfaces:**
- Consumes: `config.load_config`.
- Produces: `anchor.git_common_dir_pure(start: str) -> str|None`; `anchor.git_common_dir(start: str) -> str|None`; `anchor.project_name(common: str) -> str`; `anchor.resolve_threads_dir(start: str) -> str|None`.

`git_common_dir_pure` exists because the SessionStart hook must not spawn a subprocess (§4.1); `git_common_dir` is the subprocess version used everywhere else. They must agree — that equality is the headline test.

- [ ] **Step 1: Write the failing tests**

Create `plugins/agent-board/tests/conftest.py`. **Never `cd`** (§11.1):

```python
import subprocess

import pytest


def git(cwd, *args):
    return subprocess.run(
        ["git", "--no-optional-locks", "-C", str(cwd), *args],
        capture_output=True, text=True, check=True,
        env={"GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0",
             "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null",
             "HOME": str(cwd), "PATH": "/usr/bin:/bin"},
    ).stdout


def _init(path, branch="trunk"):
    path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q", "-b", branch, str(path)], check=True,
                   capture_output=True)
    git(path, "config", "user.email", "t@t.invalid")
    git(path, "config", "user.name", "t")
    return path


def commit(path, name, text="x"):
    (path / name).write_text(text)
    git(path, "add", "-A")
    git(path, "commit", "-qm", "add %s" % name)


@pytest.fixture
def repo_with_worktrees(tmp_path):
    """Fixture 1: main worktree + 2 linked worktrees, default branch `trunk`,
    no remote. Returns (main_path, [wt_a, wt_b])."""
    main = _init(tmp_path / "main", branch="trunk")
    commit(main, "base.txt")
    wts = []
    for name in ("wt-a", "wt-b"):
        p = tmp_path / name
        git(main, "worktree", "add", "-q", "-b", name, str(p))
        wts.append(p)
    return main, wts


@pytest.fixture
def repo_with_submodule(tmp_path):
    """Fixture 8: a superproject with a submodule. Returns (outer, sub_path).

    Required in THIS task because `_demodulize` ships here: a real submodule's
    `.git` file holds a RELATIVE `gitdir:` pointing into
    `<outer>/.git/modules/<name>`, which is exactly the path shape that must be
    truncated back to the superproject.
    """
    inner = _init(tmp_path / "inner", branch="trunk")
    commit(inner, "inner.txt")
    outer = _init(tmp_path / "outer", branch="trunk")
    commit(outer, "outer.txt")
    subprocess.run(["git", "-C", str(outer), "-c", "protocol.file.allow=always",
                    "submodule", "add", "-q", str(inner), "sub"],
                   check=True, capture_output=True)
    git(outer, "commit", "-qm", "add submodule")
    return outer, outer / "sub"


@pytest.fixture
def bare_repo_with_worktree(tmp_path):
    """Fixture 2: bare repo + 1 linked worktree. Kills `dirname(common)`."""
    seed = _init(tmp_path / "seed", branch="trunk")
    commit(seed, "base.txt")
    bare = tmp_path / "proj.git"
    subprocess.run(["git", "clone", "-q", "--bare", str(seed), str(bare)],
                   check=True, capture_output=True)
    wt = tmp_path / "wt-feat"
    git(bare, "worktree", "add", "-q", "-b", "feat", str(wt))
    return bare, wt
```

Create `plugins/agent-board/tests/test_anchor.py`:

```python
import os

from agent_board import anchor
from tests.conftest import git


def _rp(p):
    """Expected values must be realpath'd: git reports physically-resolved
    paths, and CI runs on macOS where /tmp -> /private/tmp. Comparing against a
    raw tmp_path would make this suite red there for the wrong reason."""
    return os.path.realpath(str(p))


def test_pure_and_subprocess_agree_from_main_worktree(repo_with_worktrees):
    main, _ = repo_with_worktrees
    assert anchor.git_common_dir_pure(str(main)) == anchor.git_common_dir(str(main))
    assert anchor.git_common_dir(str(main)) == os.path.join(_rp(main), ".git")


def test_pure_and_subprocess_agree_from_linked_worktree(repo_with_worktrees):
    main, wts = repo_with_worktrees
    for wt in wts:
        assert anchor.git_common_dir_pure(str(wt)) == anchor.git_common_dir(str(wt))
        # a linked worktree resolves to the MAIN repo's .git -- one shared board
        assert anchor.git_common_dir(str(wt)) == os.path.join(_rp(main), ".git")


def test_agree_from_subdirectory_of_a_worktree(repo_with_worktrees):
    main, wts = repo_with_worktrees
    sub = wts[0] / "deep" / "nested"
    sub.mkdir(parents=True)
    got = anchor.git_common_dir_pure(str(sub))
    assert got == anchor.git_common_dir(str(sub))
    # pin the value too -- otherwise both returning None would pass vacuously
    assert got == os.path.join(_rp(main), ".git")


def test_bare_repo_common_dir_is_the_bare_dir_itself(bare_repo_with_worktree):
    bare, wt = bare_repo_with_worktree
    assert anchor.git_common_dir(str(bare)) == _rp(bare)
    assert anchor.git_common_dir_pure(str(bare)) == _rp(bare)
    got = anchor.git_common_dir_pure(str(wt))
    assert got == anchor.git_common_dir(str(wt))
    assert got == _rp(bare)                       # not vacuous


def test_both_resolvers_reject_a_non_directory_start(repo_with_worktrees):
    """The invariant is agreement on EVERY input. The subprocess resolver guards
    with isdir; without the same guard the pure one walks up from the file's
    parent and returns a real .git."""
    main, _ = repo_with_worktrees
    f = main / "base.txt"
    assert f.is_file()
    assert anchor.git_common_dir(str(f)) is None
    assert anchor.git_common_dir_pure(str(f)) is None


def test_both_resolvers_agree_through_a_symlinked_repo_path(repo_with_worktrees, tmp_path):
    """`git rev-parse` resolves symlinks; an abspath-based pure resolver does not.
    The hook uses the pure resolver and the CLI uses the subprocess one, so a
    disagreement here means two different boards for one repo."""
    main, _ = repo_with_worktrees
    link = tmp_path / "linked"
    os.symlink(str(main), str(link))
    got = anchor.git_common_dir_pure(str(link))
    assert got == anchor.git_common_dir(str(link))
    assert got == os.path.join(_rp(main), ".git")
    assert anchor.resolve_threads_dir(str(link)) == os.path.join(got, "agent-board")


def test_resolvers_agree_when_dot_git_is_itself_a_symlink(repo_with_worktrees, tmp_path):
    """A relocated-and-symlinked .git is a normal setup. The pure resolver
    returned the literal <repo>/.git while git returned the link target."""
    main, _ = repo_with_worktrees
    moved = tmp_path / "moved_gitdir"
    dot = os.path.join(str(main), ".git")
    os.rename(dot, str(moved))
    os.symlink(str(moved), dot)
    got = anchor.git_common_dir_pure(str(main))
    assert got == anchor.git_common_dir(str(main))
    assert got == _rp(moved)


def test_resolvers_agree_when_gitdir_pointer_traverses_a_symlink(
        repo_with_worktrees, tmp_path):
    """A linked worktree's .git FILE records a path; if any component of that
    recorded path is a symlink, an abspath-based resolver keeps the link while
    git resolves it. This is the linked-worktree/submodule shape."""
    main, wts = repo_with_worktrees
    wt = wts[0]
    real_common = os.path.join(_rp(main), ".git")
    link_root = tmp_path / "link_to_main"
    os.symlink(str(main), str(link_root))
    via_link = os.path.join(str(link_root), ".git", "worktrees",
                            os.path.basename(str(wt)))
    with open(os.path.join(str(wt), ".git"), "w") as fh:
        fh.write("gitdir: %s\n" % via_link)
    got = anchor.git_common_dir_pure(str(wt))
    assert got == anchor.git_common_dir(str(wt))
    assert got == real_common


def test_submodule_resolves_to_the_superproject(repo_with_submodule):
    """A session inside a submodule must land on the SUPERPROJECT board. Without
    _demodulize it lands on .git/modules/<name>, a different and empty board."""
    outer, sub = repo_with_submodule
    expected = os.path.join(_rp(outer), ".git")
    assert anchor.git_common_dir(str(sub)) == expected
    assert anchor.git_common_dir_pure(str(sub)) == expected
    assert anchor.resolve_threads_dir(str(sub)) == os.path.join(expected, "agent-board")


def test_project_name_strips_dot_git_and_never_returns_the_parent():
    # /srv/x/proj.git must be "proj", not "x"
    assert anchor.project_name("/srv/x/proj.git") == "proj"
    # /srv/x/proj/.git must be "proj"
    assert anchor.project_name("/srv/x/proj/.git") == "proj"


def test_threads_dir_is_inside_the_common_dir(repo_with_worktrees):
    main, wts = repo_with_worktrees
    expected = os.path.join(_rp(main), ".git", "agent-board")
    assert anchor.resolve_threads_dir(str(main)) == expected
    # every linked worktree resolves to the SAME board
    assert anchor.resolve_threads_dir(str(wts[1])) == expected


def test_env_override_wins(repo_with_worktrees, tmp_path, monkeypatch):
    main, _ = repo_with_worktrees
    monkeypatch.setenv("ABD_THREADS_DIR", str(tmp_path / "elsewhere"))
    assert anchor.resolve_threads_dir(str(main)) == str(tmp_path / "elsewhere")


def test_not_a_repo_returns_none(tmp_path):
    assert anchor.git_common_dir(str(tmp_path)) is None
    assert anchor.resolve_threads_dir(str(tmp_path)) is None


def test_threads_dir_is_invisible_to_git(repo_with_worktrees):
    """The single most important portability property: no .gitignore edit ever."""
    main, _ = repo_with_worktrees
    d = anchor.resolve_threads_dir(str(main))
    os.makedirs(os.path.join(d, "threads", "demo"))
    with open(os.path.join(d, "threads", "demo", "thread.json"), "w") as fh:
        fh.write("{}")
    assert git(main, "status", "--porcelain").strip() == ""
    assert git(main, "clean", "-xdn").strip() == ""
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `$PY -m pytest $ABD/tests/test_anchor.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'agent_board.anchor'`.

- [ ] **Step 3: Write the implementation**

Create `plugins/agent-board/agent_board/anchor.py`:

```python
import io
import os
import subprocess

from agent_board.config import load_config


def _read_first_line(path):
    try:
        with io.open(path, "r", encoding="utf-8", errors="replace") as fh:
            return fh.readline().strip()
    except (IOError, OSError):
        return None


def git_common_dir_pure(start=None):
    """Resolve the git common dir WITHOUT spawning git. Used by the SessionStart
    hook, whose budget forbids a subprocess. Must agree with git_common_dir()
    on EVERY input, including inputs neither is expected to see.
    """
    # realpath, NOT abspath: `git rev-parse` resolves symlinks, so an abspath
    # here makes the two resolvers disagree for a symlinked repo path -- and
    # since the hook uses the pure resolver while the CLI uses the subprocess
    # one, that means TWO DIFFERENT BOARDS for one repo. Measured: pure gave
    # `<link>/.git`, subprocess gave `<target>/.git`.
    cur = os.path.realpath(start or os.getcwd())
    # The isdir guard is required for parity, not defensiveness: git_common_dir()
    # returns None for a non-directory, and without this the pure resolver would
    # happily walk up from a FILE's parent and return a real .git -- a
    # demonstrated divergence in the one invariant this module exists to hold.
    if not os.path.isdir(cur):
        return None
    while True:
        dot = os.path.join(cur, ".git")
        if os.path.isdir(dot):
            return _finalize(dot)
        if os.path.isfile(dot):
            line = _read_first_line(dot) or ""
            if line.startswith("gitdir:"):
                gitdir = line[len("gitdir:"):].strip()
                if not os.path.isabs(gitdir):
                    gitdir = os.path.join(cur, gitdir)
                commondir = _read_first_line(os.path.join(gitdir, "commondir"))
                if commondir:
                    if not os.path.isabs(commondir):
                        commondir = os.path.join(gitdir, commondir)
                    return _finalize(commondir)
                return _finalize(gitdir)
            return None
        # a bare repo: HEAD + objects + refs directly in this dir
        if all(os.path.exists(os.path.join(cur, n)) for n in ("HEAD", "objects", "refs")):
            return _finalize(cur)
        parent = os.path.dirname(cur)
        if parent == cur:
            return None
        cur = parent


def _demodulize(path):
    """A session inside a submodule must land on the SUPERPROJECT board, not a
    separate empty one. Truncate at the /.git/modules/ boundary."""
    marker = os.sep + ".git" + os.sep + "modules" + os.sep
    idx = path.find(marker)
    if idx != -1:
        return path[:idx + len(os.sep + ".git")]
    return path


def _finalize(path):
    """The single exit point for BOTH resolvers.

    Parity is enforced structurally here rather than by remembering to call
    realpath at each of the five return sites. `git rev-parse` reports a
    physically-resolved path, so every return must be realpath'd or the two
    resolvers disagree -- and because the hook uses the pure resolver while the
    CLI uses the subprocess one, disagreement means TWO DIFFERENT BOARDS for one
    repo. Three distinct symlink placements were each measured to diverge when
    only some sites were normalized: a symlinked ancestor of the repo, a `.git`
    entry that is itself a symlink, and a `gitdir:`/`commondir` value whose path
    traverses a symlink. realpath BEFORE demodulize, matching git's own output.
    """
    if not path:
        return None
    return _demodulize(os.path.realpath(path))


def git_common_dir(start=None):
    """Subprocess resolution. --path-format=absolute is mandatory: the plain form
    returns a relative `.git` from the main worktree and absolute from linked ones."""
    cwd = os.path.abspath(start or os.getcwd())
    if not os.path.isdir(cwd):
        return None
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")
    try:
        proc = subprocess.run(
            ["git", "--no-optional-locks", "-C", cwd, "rev-parse",
             "--path-format=absolute", "--git-common-dir"],
            capture_output=True, text=True, timeout=30, env=env)
    except (subprocess.TimeoutExpired, OSError):
        return None
    if proc.returncode != 0:
        return None
    out = proc.stdout.strip()
    # realpath on both sides so the two resolvers cannot disagree no matter how
    # git chooses to report the path.
    return _finalize(out)


def project_name(common):
    """Display name. basename(common)=='.git' -> the parent dir's name;
    otherwise strip a trailing '.git' so /srv/x/proj.git is 'proj', not 'x'."""
    common = os.path.abspath(common).rstrip(os.sep)
    base = os.path.basename(common)
    if base == ".git":
        return os.path.basename(os.path.dirname(common))
    if base.endswith(".git"):
        return base[:-len(".git")]
    return base


def resolve_threads_dir(start=None):
    start = start or os.getcwd()
    env = os.environ.get("ABD_THREADS_DIR")
    if env:
        return os.path.abspath(os.path.expanduser(os.path.expandvars(env)))
    cfg = load_config(start)
    storage = cfg.get("storage") or {}
    if storage.get("mode") == "explicit" and storage.get("threads_dir"):
        return os.path.abspath(os.path.expanduser(
            os.path.expandvars(storage["threads_dir"])))
    common = git_common_dir(start)
    if not common:
        return None
    return os.path.join(common, "agent-board")
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `$PY -m pytest $ABD/tests/test_anchor.py -v`
Expected: 9 passed. If `test_threads_dir_is_invisible_to_git` fails, stop — the whole zero-config install story depends on it.

- [ ] **Step 5: Commit**

```bash
cd "$REPO"
git add plugins/agent-board/agent_board/anchor.py \
        plugins/agent-board/tests/conftest.py \
        plugins/agent-board/tests/test_anchor.py
git commit -m "feat(agent-board): resolve git common dir (pure + subprocess) and threads dir"
```

---

## Task 4: Atomic write and fail-soft read

**Files:**
- Create: `plugins/agent-board/agent_board/store.py`
- Test: `plugins/agent-board/tests/test_store_write.py`

**Interfaces:**
- Consumes: nothing.
- Produces: `store.atomic_write_json(path: str, obj, fsync: bool=True) -> None`; `store.read_text_resilient(path: str) -> tuple[str|None, str|None]`; `store.refresh_dir(d: str) -> None`; `store.rand6() -> str`.

- [ ] **Step 1: Write the failing tests**

Create `plugins/agent-board/tests/test_store_write.py`:

```python
import errno
import glob
import io
import json
import os

import pytest

from agent_board import store


def test_atomic_write_creates_parseable_json(tmp_path):
    p = tmp_path / "t.json"
    store.atomic_write_json(str(p), {"a": 1})
    assert json.loads(p.read_text()) == {"a": 1}


def test_atomic_write_leaves_no_temp_files(tmp_path):
    p = tmp_path / "t.json"
    store.atomic_write_json(str(p), {"a": 1})
    assert glob.glob(str(tmp_path / ".*tmp")) == []


def test_atomic_write_output_is_stable_and_newline_terminated(tmp_path):
    p = tmp_path / "t.json"
    store.atomic_write_json(str(p), {"b": 1, "a": 2})
    text = p.read_text()
    assert text.endswith("\n")
    assert text.index('"a"') < text.index('"b"'), "keys must be sorted for stable diffs"


def test_temp_file_is_created_in_the_target_directory(tmp_path, monkeypatch):
    """rename(2) is atomic only within one filesystem, and $TMPDIR here is a
    node-local /tmp -> EXDEV. Capture the temp path to prove it stays put."""
    seen = []
    real_open = os.open

    def spy(path, flags, mode=0o777, *a, **kw):
        if str(path).endswith(".tmp"):
            seen.append(str(path))
        return real_open(path, flags, mode, *a, **kw)

    monkeypatch.setattr(os, "open", spy)
    p = tmp_path / "sub" / "t.json"
    p.parent.mkdir()
    store.atomic_write_json(str(p), {"a": 1})
    assert seen, "no temp file was opened"
    assert os.path.dirname(seen[0]) == str(p.parent)


def test_write_over_an_existing_file_replaces_it(tmp_path):
    p = tmp_path / "t.json"
    store.atomic_write_json(str(p), {"v": 1})
    store.atomic_write_json(str(p), {"v": 2})
    assert json.loads(p.read_text()) == {"v": 2}


def test_failed_serialization_leaves_target_and_dir_clean(tmp_path):
    p = tmp_path / "t.json"
    store.atomic_write_json(str(p), {"v": 1})

    class Unserializable:
        pass

    with pytest.raises(TypeError):
        store.atomic_write_json(str(p), {"bad": Unserializable()})
    assert json.loads(p.read_text()) == {"v": 1}, "target must be untouched"
    assert glob.glob(str(tmp_path / ".*tmp")) == [], "temp must be cleaned up"


def test_read_text_resilient_ok(tmp_path):
    p = tmp_path / "a.txt"
    p.write_text("hello")
    assert store.read_text_resilient(str(p)) == ("hello", None)


def test_read_text_resilient_missing(tmp_path):
    text, err = store.read_text_resilient(str(tmp_path / "nope.txt"))
    assert text is None and err == "missing"


def test_read_text_resilient_not_utf8(tmp_path):
    p = tmp_path / "bad.bin"
    p.write_bytes(b"\xff\xfe\x00garbage")
    text, err = store.read_text_resilient(str(p))
    assert text is None and err == "not_utf8"


def test_read_text_resilient_retries_estale_then_succeeds(tmp_path, monkeypatch):
    p = tmp_path / "a.txt"
    p.write_text("ok")
    calls = {"n": 0}
    real = io.open

    def flaky(*a, **kw):
        calls["n"] += 1
        if calls["n"] == 1:
            raise IOError(errno.ESTALE, "Stale file handle")
        return real(*a, **kw)

    monkeypatch.setattr(io, "open", flaky)
    assert store.read_text_resilient(str(p)) == ("ok", None)
    assert calls["n"] == 2


def test_read_text_resilient_never_raises_on_a_nul_byte_path():
    """`io.open` raises ValueError -- NOT OSError -- for an embedded NUL, so an
    OSError-only guard lets it escape and 'never raises' becomes false."""
    text, err = store.read_text_resilient("/tmp/bad\x00path")
    assert text is None and err == "bad_path"


def test_read_text_resilient_reports_estale_giveup_after_exhausting_retries(
        tmp_path, monkeypatch):
    """Persistent ESTALE must be distinguishable from a one-off I/O error, or a
    pathological site is invisible in the counts."""
    p = tmp_path / "a.txt"
    p.write_text("ok")
    calls = {"n": 0}

    def always_estale(*a, **kw):
        calls["n"] += 1
        raise IOError(errno.ESTALE, "Stale file handle")

    monkeypatch.setattr(io, "open", always_estale)
    monkeypatch.setattr(store.time, "sleep", lambda s: None)   # keep it fast
    text, err = store.read_text_resilient(str(p))
    assert text is None
    assert err == "estale_giveup", "got %r -- the give-up branch is unreachable" % err
    assert calls["n"] == store._ESTALE_TRIES


def test_not_utf8_is_not_misreported_as_bad_path(tmp_path):
    """UnicodeDecodeError subclasses ValueError; if the arms are ordered wrong a
    binary file is reported as bad_path."""
    p = tmp_path / "bad.bin"
    p.write_bytes(b"\xff\xfe\x00garbage")
    assert store.read_text_resilient(str(p)) == (None, "not_utf8")


def test_refresh_dir_never_raises_on_a_missing_dir(tmp_path):
    store.refresh_dir(str(tmp_path / "does-not-exist"))  # must not raise


def test_refresh_dir_on_an_existing_dir_is_a_noop(tmp_path):
    (tmp_path / "f").write_text("x")
    store.refresh_dir(str(tmp_path))
    assert (tmp_path / "f").read_text() == "x"
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `$PY -m pytest $ABD/tests/test_store_write.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'agent_board.store'`.

- [ ] **Step 3: Write the implementation**

Create `plugins/agent-board/agent_board/store.py`:

```python
import binascii
import errno
import io
import json
import os
import time

_ESTALE_TRIES = 4


def rand6():
    return binascii.hexlify(os.urandom(3)).decode("ascii")


def refresh_dir(d):
    """One listdir to defeat NFS negative-dentry caching: a file created on
    another node was invisible to a peer for 29.55 s without this, 0.003 s with.
    ~1 ms on lustre; ship it unconditionally. Never fatal."""
    try:
        os.listdir(d)
    except OSError:
        pass


def atomic_write_json(path, obj, fsync=True):
    """Write via tempfile-in-the-same-directory + os.replace.

    The temp MUST live in dirname(target): rename(2) is atomic only within one
    filesystem, and $TMPDIR here is a node-local /tmp (EXDEV). Never rewrite in
    place -- in-place O_TRUNC produced torn reads 21% (lustre) / 54% (NFS).
    """
    d = os.path.dirname(os.path.abspath(path))
    tmp = os.path.join(d, ".%s.%d.%s.tmp" % (os.path.basename(path), os.getpid(), rand6()))
    data = json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with io.open(fd, "w", encoding="utf-8") as fh:
            fh.write(data)
            fh.flush()
            if fsync:
                os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    if fsync:  # make the dirent itself durable
        try:
            dfd = os.open(d, os.O_RDONLY)
            try:
                os.fsync(dfd)
            finally:
                os.close(dfd)
        except OSError:
            pass


def read_text_resilient(path):
    """Return (text, None) or (None, reason). Never raises for any *filesystem*
    input: no path, permission, encoding or staleness condition escapes.

    `MemoryError` and `KeyboardInterrupt` are deliberately NOT caught -- they
    signal a compromised process or a user interrupt, and swallowing them in a
    fail-soft read would hide the first and ignore the second.

    Three ordering/structure traps, each measured:

    1. `UnicodeDecodeError` IS a subclass of `ValueError`, so its arm must come
       FIRST or a `not_utf8` file is misreported as `bad_path`.
    2. `io.open` raises **ValueError** (not OSError) for a path containing a NUL
       byte, so an OSError-only guard lets it escape and the "never raises"
       contract is false.
    3. The give-up branch must be inside the loop. With the retry expressed as
       `if errno == ESTALE and k < TRIES-1: continue`, the final iteration falls
       through to the generic arm and reports `io:ESTALE`, making a trailing
       `return None, "estale_giveup"` after the loop unreachable dead code.
       `estale_giveup` must be distinguishable from a one-off I/O error so a
       pathological site is visible in the counts.

    `IOError` is an alias of `OSError` in Python 3; catching both is noise.
    """
    for k in range(_ESTALE_TRIES):
        try:
            with io.open(path, "r", encoding="utf-8") as fh:
                return fh.read(), None
        except UnicodeDecodeError:            # MUST precede ValueError
            return None, "not_utf8"
        except ValueError:                    # embedded NUL byte in the path
            return None, "bad_path"
        except OSError as exc:
            if exc.errno == errno.ESTALE:
                if k < _ESTALE_TRIES - 1:
                    time.sleep(0.01 * (k + 1))
                    continue
                return None, "estale_giveup"  # reachable, unlike a post-loop return
            if exc.errno == errno.ENOENT:
                return None, "missing"
            return None, "io:%s" % errno.errorcode.get(exc.errno, exc.errno)
    return None, "estale_giveup"              # defensive; loop always returns
```

Note the exception order: `UnicodeDecodeError` is **not** an `OSError`, but it must be caught before the generic handler for clarity, and `json.dumps` raising `TypeError` must propagate (the test asserts it) while still cleaning the temp.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `$PY -m pytest $ABD/tests/test_store_write.py -v`
Expected: 11 passed.

- [ ] **Step 5: Commit**

```bash
cd "$REPO"
git add plugins/agent-board/agent_board/store.py \
        plugins/agent-board/tests/test_store_write.py
git commit -m "feat(agent-board): atomic JSON write and fail-soft resilient read"
```

---

## Task 5: Locking and compare-and-set

This task exists because the spec's original "one writer per file ⇒ no locks" assumption was **measured false**: 6 concurrent read-modify-write cycles left 5 of 6 updates lost (§4.3). A thread owns multiple worktrees, so two agents genuinely share one file.

**Files:**
- Modify: `plugins/agent-board/agent_board/store.py` (append)
- Test: `plugins/agent-board/tests/test_store_lock.py`

**Interfaces:**
- Consumes: `store.atomic_write_json`, `store.read_text_resilient`.
- Produces: `store.LOCK_TIMEOUT_S: float`; `store.Lock` (attrs `fd: int`, `path: str`); `store.acquire_thread_lock(thread_dir: str) -> Lock|None`; `store.release_thread_lock(lk: Lock|None) -> None`; `store.HOST: str`.

`acquire_thread_lock` returns `None` to mean **failed open** — deliberately not a tuple. A `(fd, bypassed)` tuple made an unconditional `finally: os.close(fd); os.unlink(p)` writable, which raised `TypeError` inside the `finally` (masking the real error) and then **deleted the live holder's lockfile**, letting a third writer in concurrently. Returning `None` makes that call site unwriteable (§4.3).

- [ ] **Step 1: Write the failing tests**

Create `plugins/agent-board/tests/test_store_lock.py`:

```python
import json
import os
import subprocess
import sys
import textwrap

from agent_board import store


def test_acquire_then_release_roundtrip(tmp_path):
    lk = store.acquire_thread_lock(str(tmp_path))
    assert lk is not None
    assert os.path.exists(os.path.join(str(tmp_path), ".lock"))
    store.release_thread_lock(lk)
    assert not os.path.exists(os.path.join(str(tmp_path), ".lock"))


def test_release_none_is_a_noop(tmp_path):
    """Regression: an unconditional finally on a None lock deleted the LIVE
    holder's lockfile and admitted a third writer."""
    lk = store.acquire_thread_lock(str(tmp_path))
    store.release_thread_lock(None)          # must not raise, must not unlink
    assert os.path.exists(os.path.join(str(tmp_path), ".lock")), \
        "release(None) must never touch another holder's lock"
    store.release_thread_lock(lk)


def test_second_acquire_fails_open_after_timeout(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "LOCK_TIMEOUT_S", 0.2)
    held = store.acquire_thread_lock(str(tmp_path))
    assert held is not None
    assert store.acquire_thread_lock(str(tmp_path)) is None, "must fail open, not wedge"
    store.release_thread_lock(held)


def test_lockfile_records_holder_identity(tmp_path):
    lk = store.acquire_thread_lock(str(tmp_path))
    meta = json.loads(open(lk.path).read())
    assert meta["pid"] == os.getpid()
    assert meta["host"] == store.HOST
    assert isinstance(meta["ts"], float)
    store.release_thread_lock(lk)


def test_failure_after_open_leaves_no_orphan_lockfile(tmp_path, monkeypatch):
    """A failure between O_EXCL succeeding and the metadata being written must
    remove the file we just created. Otherwise the orphan poisons the thread
    permanently: every later acquire sees EEXIST and fails open forever, and
    stale cleanup is board-side and human-driven. ENOSPC is the realistic
    trigger -- $HOME on this cluster runs 97% full."""
    def enospc(fd, data):
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(os, "write", enospc)
    assert store.acquire_thread_lock(str(tmp_path)) is None
    monkeypatch.undo()
    assert not os.path.exists(os.path.join(str(tmp_path), ".lock")), \
        "orphan lockfile would poison this thread forever"
    # and the thread is still usable afterwards
    lk = store.acquire_thread_lock(str(tmp_path))
    assert lk is not None
    store.release_thread_lock(lk)


def test_non_oserror_in_the_open_window_also_cleans_up_and_propagates(
        tmp_path, monkeypatch):
    """MemoryError/KeyboardInterrupt in the same window orphans the lock just as
    ENOSPC did. Cleanup must cover BaseException -- but the exception must
    propagate, not be downgraded to a 'lock unavailable' None."""
    def boom(fd, data):
        raise MemoryError("simulated heap exhaustion")

    monkeypatch.setattr(os, "write", boom)
    with pytest.raises(MemoryError):
        store.acquire_thread_lock(str(tmp_path))
    monkeypatch.undo()
    assert not os.path.exists(os.path.join(str(tmp_path), ".lock"))
    lk = store.acquire_thread_lock(str(tmp_path))
    assert lk is not None
    store.release_thread_lock(lk)


def test_eight_concurrent_writers_preserve_all_eight_mutations(tmp_path):
    """The measurement that overturned the no-lock design: unlocked RMW lost
    5 of 6 updates. With the O_EXCL lock all 8 must survive."""
    target = tmp_path / "thread.json"
    store.atomic_write_json(str(target), {"id": "t"})
    script = textwrap.dedent(
        """
        import json, sys, time
        sys.path.insert(0, %r)
        from agent_board import store
        d, key = sys.argv[1], sys.argv[2]
        p = d + "/thread.json"
        for _ in range(40):
            lk = store.acquire_thread_lock(d)
            if lk is None:
                time.sleep(0.01); continue
            try:
                obj = json.loads(open(p).read())
                obj[key] = 1
                store.atomic_write_json(p, obj)
            finally:
                store.release_thread_lock(lk)
            break
        """
    ) % (os.path.dirname(os.path.dirname(os.path.abspath(store.__file__))),)
    runner = tmp_path / "w.py"
    runner.write_text(script)
    procs = [subprocess.Popen([sys.executable, str(runner), str(tmp_path), "k%d" % i])
             for i in range(8)]
    for p in procs:
        assert p.wait(timeout=60) == 0
    obj = json.loads(target.read_text())
    missing = [("k%d" % i) for i in range(8) if ("k%d" % i) not in obj]
    assert not missing, "lost updates: %s" % missing
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `$PY -m pytest $ABD/tests/test_store_lock.py -v`
Expected: FAIL — `AttributeError: module 'agent_board.store' has no attribute 'acquire_thread_lock'`.

- [ ] **Step 3: Write the implementation**

Append to `plugins/agent-board/agent_board/store.py`. **Add `random` and `socket` to the existing import block at the top of the file** — do not introduce a second import block mid-file:

```python
# --- add to the top-of-file imports: import random, import socket ---

HOST = socket.gethostname().split(".")[0].lower()
LOCK_TIMEOUT_S = 5.0


class Lock(object):
    __slots__ = ("fd", "path")

    def __init__(self, fd, path):
        self.fd = fd
        self.path = path


def _discard_own_lock(fd, path):
    """Close and remove a lockfile THIS process just created with O_EXCL.

    Not the forbidden "break another holder's lock" -- O_EXCL succeeding proves
    ownership. Both operations are individually guarded so a failing close
    cannot prevent the unlink, which is the one that matters: a surviving file
    poisons the thread permanently.
    """
    try:
        os.close(fd)
    except OSError:
        pass
    try:
        os.unlink(path)
    except OSError:
        pass


def acquire_thread_lock(thread_dir):
    """Return a Lock, or None meaning FAILED OPEN.

    O_CREAT|O_EXCL is the ONLY permitted primitive: $HOME is mounted
    nolock,local_lock=all, so flock/fcntl are client-local and give no
    cross-node exclusion. Never blocks unboundedly. NEVER breaks another
    holder's lock -- an mtime-based 'break if older than T' branch is the
    classic unlink race and was demonstrated to put two writers in the
    critical section. Stale cleanup is the board's job, not an agent's.

    Creation and population are separate try blocks on purpose. Folding them
    into one means a failure AFTER `os.open` succeeds (ENOSPC and EIO are the
    realistic ones -- $HOME on this cluster runs 97% full) returns None while
    leaving the lockfile behind. That does not merely leak an fd: the orphan
    permanently poisons the thread, because every later acquire then sees
    EEXIST and fails open forever, and stale cleanup is board-side and
    human-driven. Measured on the folded version: acquire -> None, lockfile
    present, next acquire -> None, indefinitely.
    """
    p = os.path.join(thread_dir, ".lock")
    deadline = time.time() + LOCK_TIMEOUT_S
    while True:
        try:
            fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except OSError as exc:
            if exc.errno != errno.EEXIST:
                return None                       # fail open
            if time.time() > deadline:
                return None                       # fail open, never wedge
            time.sleep(0.01 + random.random() * 0.02)
            continue
        # O_EXCL succeeded, so this process owns the file. Any failure from here
        # MUST remove it -- unlinking our OWN just-created lock is not the
        # forbidden "break another holder's lock".
        try:
            os.write(fd, json.dumps(
                {"host": HOST, "pid": os.getpid(), "ts": time.time()}).encode("utf-8"))
            os.fsync(fd)
        except OSError:
            _discard_own_lock(fd, p)
            return None                           # fail open, nothing left behind
        except BaseException:
            # Cleanup must cover MORE than OSError. A MemoryError or a
            # KeyboardInterrupt in this window would otherwise orphan the lock
            # and poison the thread exactly as ENOSPC did -- same failure,
            # different exception type. Mirrors atomic_write_json's own
            # `except BaseException: ...; raise` in this module. Re-raise rather
            # than returning None: a signal or an exhausted heap is not a
            # "lock unavailable" condition and must not be silently downgraded.
            _discard_own_lock(fd, p)
            raise
        return Lock(fd, p)


def release_thread_lock(lk):
    if lk is None:
        return                                    # REQUIRED GUARD -- see the test
    try:
        os.close(lk.fd)
    except OSError:
        pass
    try:
        os.unlink(lk.path)
    except OSError:
        pass
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `$PY -m pytest $ABD/tests/test_store_lock.py -v`
Expected: 5 passed. The 8-writer test takes ~1 s.

- [ ] **Step 5: Commit**

```bash
cd "$REPO"
git add plugins/agent-board/agent_board/store.py \
        plugins/agent-board/tests/test_store_lock.py
git commit -m "feat(agent-board): O_EXCL thread lock that fails open and never breaks a holder"
```

---

## Task 6: Thread model, CRUD, and the `thread` subcommands

**Files:**
- Create: `plugins/agent-board/agent_board/model.py`
- Modify: `plugins/agent-board/agent_board/cli.py`
- Test: `plugins/agent-board/tests/test_model.py`

**Interfaces:**
- Consumes: `store.*`, `timeutil.utcnow_z`, `anchor.resolve_threads_dir`.
- Produces: `model.SCHEMA_VERSION: int = 1`; `model.slugify(title: str) -> str`; `model.new_thread(threads_dir, title, **kw) -> dict`; `model.load_thread(threads_dir, tid) -> dict` (always carries `_status` and `_problems`); `model.load_all(threads_dir) -> dict[str, dict]`; `model.mutate(threads_dir, tid, changes: dict, actor: str) -> dict`; `model.thread_dir(threads_dir, tid) -> str`.

`_status ∈ {ok, degraded, missing, empty, corrupt_json, not_utf8, unreadable, rejected}`.

- [ ] **Step 1: Write the failing tests**

Create `plugins/agent-board/tests/test_model.py`:

```python
import json
import os

import pytest

from agent_board import model, store


@pytest.fixture
def tdir(tmp_path):
    d = tmp_path / "agent-board"
    (d / "threads").mkdir(parents=True)
    return str(d)


def test_slugify_charset_and_length():
    assert model.slugify("MHB 16 hpf agent-native demo") == "mhb-16-hpf-agent-native-demo"
    assert model.slugify("Café  ---  Déjà vu!!") == "cafe-deja-vu"
    long = model.slugify("word " * 40)
    assert len(long) <= 48 and not long.endswith("-")
    assert all(c.isalnum() or c == "-" for c in long)


def test_slugify_never_returns_empty():
    assert model.slugify("!!!") != ""


def test_new_thread_writes_the_documented_schema(tdir):
    t = model.new_thread(tdir, "My Effort", goal="do a thing")
    assert t["id"] == "my-effort"
    assert t["schema_version"] == model.SCHEMA_VERSION
    assert t["rev"] == 1
    assert t["title"] == "My Effort" and t["goal"] == "do a thing"
    assert t["blocked_by"] == [] and t["worktrees"] == [] and t["issues"] == []
    assert t["parked"] is False and t["done"] is False
    assert t["created_at"].endswith("Z") and t["updated_at"].endswith("Z")
    on_disk = json.loads(open(os.path.join(tdir, "threads", "my-effort", "thread.json")).read())
    assert on_disk["id"] == "my-effort"


def test_new_thread_id_collision_gets_a_numeric_suffix(tdir):
    model.new_thread(tdir, "Same Name")
    second = model.new_thread(tdir, "Same Name")
    assert second["id"] == "same-name-2"


def test_reserved_ids_are_suffixed(tdir):
    for reserved in ("archive", "config", "cache", "threads"):
        t = model.new_thread(tdir, reserved)
        assert t["id"] == reserved + "-thread"


def test_mutate_bumps_rev_and_updated_at(tdir):
    t = model.new_thread(tdir, "E")
    before = t["updated_at"]
    out = model.mutate(tdir, "e", {"next_action": "step 2"}, actor="cli")
    assert out["rev"] == 2
    assert out["next_action"] == "step 2"
    assert out["updated_at"] >= before


def test_mutate_preserves_unknown_fields(tdir):
    model.new_thread(tdir, "E")
    p = os.path.join(tdir, "threads", "e", "thread.json")
    obj = json.loads(open(p).read())
    obj["future_field"] = {"keep": "me"}
    store.atomic_write_json(p, obj)
    out = model.mutate(tdir, "e", {"goal": "g"}, actor="cli")
    assert out["future_field"] == {"keep": "me"}


def test_worktree_string_is_upgraded_to_a_record_on_read(tdir):
    model.new_thread(tdir, "E")
    p = os.path.join(tdir, "threads", "e", "thread.json")
    obj = json.loads(open(p).read())
    obj["worktrees"] = ["/abs/path/wt"]
    store.atomic_write_json(p, obj)
    t = model.load_thread(tdir, "e")
    assert t["worktrees"] == [{"path": "/abs/path/wt", "branch": None, "added_at": None}]


@pytest.mark.parametrize("body,expected", [
    ("", "empty"),
    ("{not json", "corrupt_json"),
    ('{"schema_version": 99, "id": "x"}', "rejected"),
])
def test_corrupt_files_are_reported_not_raised(tdir, body, expected):
    d = os.path.join(tdir, "threads", "x")
    os.makedirs(d)
    with open(os.path.join(d, "thread.json"), "w") as fh:
        fh.write(body)
    t = model.load_thread(tdir, "x")
    assert t["_status"] == expected
    assert t["id"] == "x", "a broken thread must still be renderable"


def test_not_utf8_is_reported(tdir):
    d = os.path.join(tdir, "threads", "x")
    os.makedirs(d)
    with open(os.path.join(d, "thread.json"), "wb") as fh:
        fh.write(b"\xff\xfe\x00")
    assert model.load_thread(tdir, "x")["_status"] == "not_utf8"


def test_load_all_skips_dotfiles_and_isolates_failures(tdir):
    model.new_thread(tdir, "Good One")
    bad = os.path.join(tdir, "threads", "bad")
    os.makedirs(bad)
    with open(os.path.join(bad, "thread.json"), "w") as fh:
        fh.write("{broken")
    os.makedirs(os.path.join(tdir, "threads", ".hidden"))
    all_t = model.load_all(tdir)
    assert set(all_t) == {"good-one", "bad"}
    assert all_t["good-one"]["_status"] == "ok"
    assert all_t["bad"]["_status"] == "corrupt_json"


@pytest.mark.parametrize("body", [
    '{"worktrees": 5}', '{"worktrees": true}', '{"worktrees": 1.5}',
    '{"blocked_by": 7}', '{"issues": "nope"}', '{"tags": {"a": 1}}',
])
def test_load_thread_never_raises_on_a_non_list_field(tdir, body):
    """A truthy non-iterable raised TypeError out of load_thread, and mutate
    called it unguarded -- so `abd thread set` crashed with a raw traceback."""
    d = os.path.join(tdir, "threads", "x")
    os.makedirs(d)
    with open(os.path.join(d, "thread.json"), "w") as fh:
        fh.write(body)
    t = model.load_thread(tdir, "x")
    assert t["_status"] in ("degraded", "ok", "loader_crash")
    assert isinstance(t["worktrees"], list)
    assert isinstance(t["blocked_by"], list)


def test_a_bare_string_worktrees_is_not_shredded(tdir):
    """`for x in "/abs/path"` yielded 9 per-character records, and mutate then
    PERSISTED them."""
    d = os.path.join(tdir, "threads", "x")
    os.makedirs(d)
    with open(os.path.join(d, "thread.json"), "w") as fh:
        fh.write('{"schema_version": 1, "id": "x", "worktrees": "/abs/path"}')
    assert model.load_thread(tdir, "x")["worktrees"] == []


def test_concurrent_appends_do_not_lose_a_worktree(tdir):
    """The lost update the whole locking design exists to prevent. Both callers
    read the same base; the append must still be merged inside the lock."""
    model.new_thread(tdir, "Race Test")
    a = {"path": "/wt/a", "branch": None, "added_at": None}
    b = {"path": "/wt/b", "branch": None, "added_at": None}
    model.mutate(tdir, "race-test", {}, actor="cli", appends={"worktrees": [a]})
    model.mutate(tdir, "race-test", {}, actor="cli", appends={"worktrees": [b]})
    paths = [w["path"] for w in model.load_thread(tdir, "race-test")["worktrees"]]
    assert paths == ["/wt/a", "/wt/b"], "lost update: %s" % paths


def test_appends_are_idempotent(tdir):
    model.new_thread(tdir, "Dedup Test")
    a = {"path": "/wt/a", "branch": None, "added_at": None}
    model.mutate(tdir, "dedup-test", {}, actor="cli", appends={"worktrees": [a]})
    model.mutate(tdir, "dedup-test", {}, actor="cli", appends={"worktrees": [a]})
    assert len(model.load_thread(tdir, "dedup-test")["worktrees"]) == 1


def test_appends_dedup_by_path_not_whole_record(tdir):
    """The CLI stamps a fresh added_at every invocation, so whole-record equality
    would let `--add-worktree /same/path` run twice append the same worktree
    twice and render it twice on one card. Identity is the path."""
    model.new_thread(tdir, "Restamp Test")
    for stamp in ("2026-07-28T10:00:00Z", "2026-07-28T11:00:00Z"):
        model.mutate(tdir, "restamp-test", {}, actor="cli", appends={
            "worktrees": [{"path": "/wt/same", "branch": None, "added_at": stamp}]})
    wts = model.load_thread(tdir, "restamp-test")["worktrees"]
    assert [w["path"] for w in wts] == ["/wt/same"], wts
    assert wts[0]["added_at"] == "2026-07-28T10:00:00Z", "first add wins"


def test_malformed_worktrees_is_flagged_not_silently_dropped(tdir):
    """Un-crashing is not enough: the user must be told data was discarded."""
    d = os.path.join(tdir, "threads", "x")
    os.makedirs(d)
    with open(os.path.join(d, "thread.json"), "w") as fh:
        fh.write('{"schema_version": 1, "id": "x", "worktrees": "/abs/path"}')
    t = model.load_thread(tdir, "x")
    assert t["worktrees"] == []
    assert t["_status"] == "degraded"
    assert any("worktrees" in p for p in t["_problems"]), t["_problems"]


def test_mutate_on_an_unknown_id_raises_cleanly(tdir):
    """A typo'd id must not reach the write path -- it failed there with a raw
    FileNotFoundError traceback and rc 1."""
    model.new_thread(tdir, "Real Effort")
    with pytest.raises(model.ThreadNotFound):
        model.mutate(tdir, "real-efort", {"goal": "typo"}, actor="cli")
    assert not os.path.exists(os.path.join(tdir, "threads", "real-efort")), \
        "a failed mutate must not create the thread directory"


def test_rejected_thread_is_never_written(tdir):
    d = os.path.join(tdir, "threads", "x")
    os.makedirs(d)
    with open(os.path.join(d, "thread.json"), "w") as fh:
        fh.write('{"schema_version": 99, "id": "x"}')
    with pytest.raises(model.ThreadRejected):
        model.mutate(tdir, "x", {"goal": "g"}, actor="cli")
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `$PY -m pytest $ABD/tests/test_model.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'agent_board.model'`.

- [ ] **Step 3: Write the implementation**

Create `plugins/agent-board/agent_board/model.py`:

```python
import json
import os
import re
import unicodedata

from agent_board import store
from agent_board.timeutil import utcnow_z

SCHEMA_VERSION = 1
ID_MAX = 48
RESERVED = ("archive", "config", "cache", "threads")

DECLARED_DEFAULTS = {
    "title": None, "goal": None, "next_action": None,
    "blocked_by": [], "worktrees": [], "issues": [], "tags": [],
    "job_name_prefix": None,
    "parked": False, "parked_reason": None,
    "done": False, "done_at": None,
    "notes": None,
}


class ThreadRejected(Exception):
    """schema_version is newer than we understand: render read-only, never write."""


class ThreadIdUnavailable(Exception):
    """All numeric suffixes for this slug are taken. Must reach the user as one
    line and rc 2, not a bare ValueError traceback."""


class ThreadNotFound(Exception):
    """No such thread id. A typo is the most likely user error, so it must
    produce a one-line message and rc 2 -- never a traceback, and never an
    attempt to write a record into a directory that was never allocated."""


def slugify(title):
    s = unicodedata.normalize("NFKD", title or "")
    s = s.encode("ascii", "ignore").decode("ascii").lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    if len(s) > ID_MAX:
        s = s[:ID_MAX].rsplit("-", 1)[0] if "-" in s[:ID_MAX] else s[:ID_MAX]
        s = s.strip("-")
    if s in RESERVED:
        s = s + "-thread"
    return s or "thread"


def thread_dir(threads_dir, tid):
    return os.path.join(threads_dir, "threads", tid)


def _thread_path(threads_dir, tid):
    return os.path.join(thread_dir(threads_dir, tid), "thread.json")


# Which field of an appended record establishes identity. Whole-record equality
# is WRONG for worktrees: the CLI stamps a fresh `added_at` on every invocation,
# so `--add-worktree /same/path` twice at different times would append the same
# worktree twice and render it twice on one card.
_APPEND_KEYS = {"worktrees": "path"}


def _append_identity(field, item):
    key = _APPEND_KEYS.get(field)
    if key and isinstance(item, dict):
        return json.dumps(item.get(key), sort_keys=True)
    return json.dumps(item, sort_keys=True)


def _as_list(value):
    """Persisted JSON is user- and future-writable, so a field declared as a list
    can legally arrive as anything. `for x in value or []` raises TypeError on a
    truthy non-iterable (5, true, 1.5) and silently SHREDS a bare string into
    per-character entries -- which mutate then writes back, persisting the
    corruption. Measured: {"worktrees": "/abs/path"} produced 9 garbage records.
    """
    return list(value) if isinstance(value, (list, tuple)) else []


def _normalize_worktrees(value):
    out = []
    for entry in _as_list(value):
        if isinstance(entry, str):
            out.append({"path": entry, "branch": None, "added_at": None})
        elif isinstance(entry, dict):
            out.append({"path": entry.get("path"),
                        "branch": entry.get("branch"),
                        "added_at": entry.get("added_at")})
    return out


def _skeleton(tid, status, problems):
    t = {"id": tid, "schema_version": SCHEMA_VERSION, "rev": 0}
    t.update({k: (list(v) if isinstance(v, list) else v)
              for k, v in DECLARED_DEFAULTS.items()})
    t["title"] = tid
    t["_status"] = status
    t["_problems"] = problems
    return t


def load_thread(threads_dir, tid):
    """Never raises. Always returns something renderable carrying _status.

    The guarantee is structural: _load_thread_inner does the work and ANY
    escaping exception becomes a loader_crash record. Enumerating field types
    is not sufficient on its own -- persisted JSON is future- and
    hand-writable, so the set of malformed shapes is open-ended.
    """
    try:
        return _load_thread_inner(threads_dir, tid)
    except BaseException as exc:
        return _skeleton(tid, "loader_crash", [repr(exc)])


def _load_thread_inner(threads_dir, tid):
    path = _thread_path(threads_dir, tid)
    store.refresh_dir(os.path.dirname(path))
    text, err = store.read_text_resilient(path)
    if err == "missing":
        return _skeleton(tid, "missing", ["thread.json not found"])
    if err == "not_utf8":
        return _skeleton(tid, "not_utf8", ["file is not valid UTF-8"])
    if err:
        return _skeleton(tid, "unreadable", [err])
    if not (text or "").strip():
        return _skeleton(tid, "empty", ["file is empty"])
    try:
        obj = json.loads(text)
    except ValueError as exc:
        return _skeleton(tid, "corrupt_json", [str(exc)])
    if not isinstance(obj, dict):
        return _skeleton(tid, "corrupt_json", ["top level is not an object"])

    problems = []
    ver = obj.get("schema_version")
    if not isinstance(ver, int):
        status, problems = "degraded", ["schema_version missing"]
        ver = SCHEMA_VERSION
    elif ver > SCHEMA_VERSION:
        status = "rejected"
        problems = ["schema_version %s is newer than %s" % (ver, SCHEMA_VERSION)]
    elif ver < SCHEMA_VERSION:
        status = "degraded"          # migrate IN MEMORY ONLY, never write on read
        problems = ["migrated in memory from schema_version %s" % ver]
    else:
        status = "ok"

    out = dict(obj)                  # preserve every unknown field
    for k, default in DECLARED_DEFAULTS.items():
        out.setdefault(k, list(default) if isinstance(default, list) else default)
    out["id"] = obj.get("id") or tid
    out["rev"] = obj.get("rev") if isinstance(obj.get("rev"), int) else 0
    raw_worktrees = out.get("worktrees")
    out["worktrees"] = _normalize_worktrees(raw_worktrees)
    if raw_worktrees is not None and not isinstance(raw_worktrees, (list, tuple)):
        # Coercing without flagging would leave the headline field of this very
        # bug silently dropping data -- un-crashed but still invisible.
        problems.append("worktrees was not a list; ignored")
        if status == "ok":
            status = "degraded"
    # Every declared list field must be a real list before anything downstream
    # iterates it -- derive/columns.py walks blocked_by on every render.
    for key in ("blocked_by", "issues", "tags"):
        coerced = _as_list(out.get(key))
        if coerced != out.get(key):
            problems.append("%s was not a list; ignored" % key)
            if status == "ok":
                status = "degraded"
        out[key] = coerced
    out["_status"] = status
    out["_problems"] = problems
    return out


def load_all(threads_dir):
    root = os.path.join(threads_dir, "threads")
    store.refresh_dir(root)
    try:
        names = sorted(os.listdir(root))
    except OSError:
        return {}
    out = {}
    for name in names:
        if name.startswith("."):
            continue
        if not os.path.isdir(os.path.join(root, name)):
            continue
        try:
            out[name] = load_thread(threads_dir, name)
        except BaseException as exc:      # a loader crash must not kill the board
            out[name] = _skeleton(name, "loader_crash", [repr(exc)])
    return out


def _allocate_id(threads_dir, base):
    root = os.path.join(threads_dir, "threads")
    # exist_ok on the SHARED parent is correct and required: two first-ever
    # `abd thread new` calls race here and the loser got an uncaught
    # FileExistsError. The prohibition on exist_ok applies to the PER-ID
    # directory below, where it would let two nodes adopt one id.
    os.makedirs(root, 0o700, exist_ok=True)
    for suffix in [""] + ["-%d" % n for n in range(2, 10)]:
        tid = base + suffix
        try:
            # bare mkdir, NOT makedirs(exist_ok=True): EEXIST is how the race is
            # decided across nodes. exist_ok would let two nodes adopt one id.
            os.mkdir(os.path.join(root, tid), 0o700)
            return tid
        except OSError:
            continue
    raise ThreadIdUnavailable(
        "could not allocate an id for %r; use a different title" % base)


def new_thread(threads_dir, title, **kw):
    tid = _allocate_id(threads_dir, slugify(title))
    now = utcnow_z()
    t = {"schema_version": SCHEMA_VERSION, "rev": 1, "id": tid,
         "created_at": now, "updated_at": now,
         "created_by": kw.pop("created_by", "cli")}
    for k, default in DECLARED_DEFAULTS.items():
        t[k] = list(default) if isinstance(default, list) else default
    t["title"] = title
    for k, v in kw.items():
        if k in DECLARED_DEFAULTS:
            t[k] = v
    t["worktrees"] = _normalize_worktrees(t.get("worktrees"))
    store.atomic_write_json(_thread_path(threads_dir, tid), t)
    return dict(t, _status="ok", _problems=[])


def mutate(threads_dir, tid, changes, actor="cli", appends=None):
    """Locked read-modify-write with a rev CAS. Retries 3x on a rev mismatch.

    `changes` replaces fields wholesale. `appends` is `{field: [items]}` and is
    applied to the record read INSIDE the lock -- that distinction is the whole
    point. Computing an appended list in the caller and passing it via `changes`
    reintroduces a lost update that the CAS cannot detect, because the rev
    matches (the loser read the same rev) while the field content is stale.
    Measured on the caller-computed version: two concurrent --add-worktree calls
    left only the second worktree; the first vanished.
    """
    d = thread_dir(threads_dir, tid)
    path = _thread_path(threads_dir, tid)
    for _ in range(3):
        current = load_thread(threads_dir, tid)
        if current["_status"] == "missing":
            # Without this, the write path fails deep inside atomic_write_json
            # with a raw FileNotFoundError traceback and rc 1 -- measured on a
            # one-character id typo, which is the likeliest user error there is.
            raise ThreadNotFound(tid)
        if current["_status"] == "rejected":
            raise ThreadRejected(current["_problems"][0])
        expected_rev = current["rev"]
        lk = store.acquire_thread_lock(d)
        bypassed = lk is None
        try:
            fresh = load_thread(threads_dir, tid)
            if fresh["rev"] != expected_rev:
                continue                              # CAS miss: re-read, re-apply
            out = {k: v for k, v in fresh.items() if not k.startswith("_")}
            for k, v in (changes or {}).items():
                out[k] = v
            for k, items in (appends or {}).items():
                base = _as_list(out.get(k))
                seen = {_append_identity(k, x) for x in base}
                for item in items:
                    ident = _append_identity(k, item)
                    if ident not in seen:
                        base.append(item)
                        seen.add(ident)
                out[k] = base
            out["worktrees"] = _normalize_worktrees(out.get("worktrees"))
            out["rev"] = expected_rev + 1
            out["updated_at"] = utcnow_z()
            store.atomic_write_json(path, out)
        finally:
            store.release_thread_lock(lk)
        append_event(threads_dir, tid, {
            "kind": "set", "actor": actor,
            "fields": sorted((changes or {}).keys()),
            "lock_bypassed": bypassed,
        })
        return dict(out, _status="ok", _problems=[])
    raise RuntimeError("thread busy, retry")          # surfaced as rc 75 by the CLI
```

`append_event` is defined in Task 7; import order is fine because it is called at runtime, not import time. Add `from agent_board.events import append_event` at the top of `model.py` once Task 7 lands — until then, stub it in `model.py` as `def append_event(*a, **kw): pass` and **delete the stub in Task 7 Step 3**.

Extend `cli.py` `main()` with the `thread` verb group:

```python
def _cmd_thread(argv):
    import argparse

    from agent_board import anchor, model
    from agent_board.timeutil import utcnow_z

    ap = argparse.ArgumentParser(prog="abd thread")
    sub = ap.add_subparsers(dest="verb", required=True)
    p_new = sub.add_parser("new")
    p_new.add_argument("--title", required=True)
    p_new.add_argument("--goal")
    p_new.add_argument("--worktree", action="append", default=[])
    p_new.add_argument("--issue", action="append", type=int, default=[])
    p_new.add_argument("--job-prefix", dest="job_name_prefix")
    p_set = sub.add_parser("set")
    p_set.add_argument("id")
    p_set.add_argument("--title")
    p_set.add_argument("--goal")
    p_set.add_argument("--next-action", dest="next_action")
    p_set.add_argument("--blocked-by", dest="blocked_by", action="append")
    p_set.add_argument("--add-worktree", dest="add_worktree")
    for verb in ("park", "done", "reopen"):
        pv = sub.add_parser(verb)
        pv.add_argument("id")
        if verb == "park":
            pv.add_argument("--reason")
    args = ap.parse_args(argv)

    threads_dir = anchor.resolve_threads_dir(os.getcwd())
    if not threads_dir:
        sys.stderr.write("abd: not in a git repository; set ABD_THREADS_DIR\n")
        return 2

    try:
        if args.verb == "new":
            wts = [{"path": os.path.abspath(w), "branch": None,
                    "added_at": None} for w in args.worktree]
            t = model.new_thread(threads_dir, args.title, goal=args.goal,
                                 worktrees=wts, issues=args.issue,
                                 job_name_prefix=args.job_name_prefix)
            sys.stdout.write("%s\n" % t["id"])
            return 0
        if args.verb == "set":
            changes = {}
            for field in ("title", "goal", "next_action", "blocked_by"):
                val = getattr(args, field, None)
                if val is not None:
                    changes[field] = val
            appends = None
            if args.add_worktree:
                # Pass it as an APPEND so the merge happens inside mutate's lock.
                # Precomputing `cur + [new]` here loses a concurrent add: the CAS
                # sees a matching rev and overwrites the other writer's entry.
                appends = {"worktrees": [
                    {"path": os.path.abspath(args.add_worktree),
                     "branch": None, "added_at": utcnow_z()}]}
            model.mutate(threads_dir, args.id, changes, actor="cli",
                         appends=appends)
            return 0
        if args.verb == "park":
            model.mutate(threads_dir, args.id,
                         {"parked": True, "parked_reason": args.reason}, actor="cli")
            return 0
        if args.verb == "done":
            model.mutate(threads_dir, args.id,
                         {"done": True, "done_at": utcnow_z()}, actor="cli")
            return 0
        if args.verb == "reopen":
            model.mutate(threads_dir, args.id,
                         {"done": False, "done_at": None, "parked": False}, actor="cli")
            return 0
    except model.ThreadIdUnavailable as exc:
        sys.stderr.write("abd: %s\n" % exc)
        return 2
    except model.ThreadNotFound as exc:
        sys.stderr.write("abd: no thread %r (list them with: abd board --json)\n"
                         % str(exc))
        return 2
    except model.ThreadRejected as exc:
        sys.stderr.write("abd: %s\n" % exc)
        return 2
    except RuntimeError as exc:
        sys.stderr.write("abd: %s\n" % exc)
        return 75
    return 2
```

and register it in `main()` before the unknown-command fallthrough:

```python
    if cmd == "thread":
        return _cmd_thread(argv[1:])
```

- [ ] **Step 4: Run the tests to verify they pass**

Run:
```bash
$PY -m pytest $ABD/tests/test_model.py -v
# end-to-end smoke in a throwaway repo -- note: never cd into a real repo
D=$(mktemp -d) && git init -q -b trunk $D && git -C $D commit -q --allow-empty -m init
(cd $D && ABD_PYTHON=$PY $ABD/bin/abd thread new --title "Demo Effort" --goal "try it")
(cd $D && ABD_PYTHON=$PY $ABD/bin/abd thread set demo-effort --next-action "step 2")
cat $D/.git/agent-board/threads/demo-effort/thread.json
```
Expected: 14 passed; the smoke prints `demo-effort` and the JSON shows `"rev": 2` with `"next_action": "step 2"`.

- [ ] **Step 5: Commit**

```bash
cd "$REPO"
git add plugins/agent-board/agent_board/model.py \
        plugins/agent-board/agent_board/cli.py \
        plugins/agent-board/tests/test_model.py
git commit -m "feat(agent-board): thread record, fail-soft loader, locked CAS mutate, thread verbs"
```

---

## Task 7: Event shards and the tolerant tail reader

**Files:**
- Create: `plugins/agent-board/agent_board/events.py`
- Modify: `plugins/agent-board/agent_board/model.py` (delete the `append_event` stub; import the real one)
- Test: `plugins/agent-board/tests/test_events.py`

**Interfaces:**
- Consumes: `store.HOST`, `timeutil.utcnow_z`.
- Produces: `events.shard_name() -> str`; `events.append_event(threads_dir, tid, record: dict) -> None`; `events.read_events_tail(path: str, n: int) -> list[dict]`; `events.read_thread_events(threads_dir, tid, n: int) -> list[dict]`.

Per-host shards, never locked. Cross-node append to **one** shared file loses 73–74% on NFS (each client computes the offset from its own cached size); per-host shards lose 0. Guarantee is bounded and must stay true: single-node `O_APPEND`, one `os.write()` per line, lines < 4 KiB (§4.5).

- [ ] **Step 1: Write the failing tests**

Create `plugins/agent-board/tests/test_events.py`:

```python
import json
import os
import subprocess
import sys
import textwrap

from agent_board import events, model


def _tdir(tmp_path):
    d = tmp_path / "agent-board"
    (d / "threads" / "t").mkdir(parents=True)
    return str(d)


def test_shard_name_is_filesystem_safe(monkeypatch):
    monkeypatch.setattr(events.store, "HOST", "login-02.cluster/weird")
    assert "/" not in events.shard_name()
    assert events.shard_name().endswith(".jsonl")


def test_append_then_read_roundtrip(tmp_path):
    d = _tdir(tmp_path)
    events.append_event(d, "t", {"kind": "note", "actor": "cli", "text": "hello"})
    got = events.read_thread_events(d, "t", 10)
    assert len(got) == 1
    assert got[0]["kind"] == "note" and got[0]["text"] == "hello"
    assert got[0]["ts"].endswith("Z") and got[0]["host"]


def test_records_are_one_line_each(tmp_path):
    d = _tdir(tmp_path)
    for i in range(3):
        events.append_event(d, "t", {"kind": "note", "text": "line %d" % i})
    path = os.path.join(d, "threads", "t", "events", events.shard_name())
    assert len(open(path).read().strip().split("\n")) == 3


def test_oversized_record_is_truncated_not_rejected(tmp_path):
    d = _tdir(tmp_path)
    events.append_event(d, "t", {"kind": "note", "text": "x" * 10000})
    got = events.read_thread_events(d, "t", 10)
    assert len(got) == 1
    path = os.path.join(d, "threads", "t", "events", events.shard_name())
    assert max(len(l) for l in open(path).read().splitlines()) <= 4096


def test_tail_drops_an_in_flight_partial_final_line(tmp_path):
    """Measured: a reader tailing a live shard saw 5.0% unparseable lines, and a
    killed writer leaves a permanently truncated final line forever."""
    p = tmp_path / "h.jsonl"
    p.write_text('{"kind":"a","ts":"t"}\n{"kind":"b","ts":"t"}\n{"kind":"trunc"')
    got = events.read_events_tail(str(p), 10)
    assert [r["kind"] for r in got] == ["a", "b"]


def test_tail_skips_a_garbage_line_in_the_middle(tmp_path):
    p = tmp_path / "h.jsonl"
    p.write_text('{"kind":"a"}\nNOT JSON\n{"kind":"c"}\n')
    assert [r["kind"] for r in events.read_events_tail(str(p), 10)] == ["a", "c"]


def test_tail_returns_only_the_last_n(tmp_path):
    p = tmp_path / "h.jsonl"
    p.write_text("".join('{"kind":"k%d"}\n' % i for i in range(50)))
    got = events.read_events_tail(str(p), 3)
    assert [r["kind"] for r in got] == ["k47", "k48", "k49"]


def test_tail_keeps_every_record_when_the_window_lands_on_a_boundary(tmp_path):
    """`len(buf) >= 65536` is not the same question as "is the first record
    truncated". When the seek lands exactly on a newline the first record is
    complete, and the proxy silently dropped it.

    The fixture must be BYTE-EXACT. An earlier version trimmed a variable-width
    corpus so the FILE started on a boundary, which is not the same as the
    WINDOW starting on one -- it landed 4 bytes into a record and returned
    2259/2260 under both the buggy and the fixed code, discriminating nothing.
    Fixed-width 64-byte records make `65536 % 64 == 0`, so `size - 65536` is
    exactly a record start. Verified: 1023 records under the proxy (k001024
    missing), 1024 after the fix.
    """
    p = tmp_path / "h.jsonl"
    width, count = 64, 2048
    recs = []
    for i in range(count):
        pad = width - 1 - len(json.dumps({"kind": "k%06d" % i, "ts": "t", "p": ""}))
        recs.append(json.dumps(
            {"kind": "k%06d" % i, "ts": "t", "p": "x" * pad}) + "\n")
    assert len({len(r) for r in recs}) == 1 and len(recs[0]) == width
    p.write_bytes("".join(recs).encode())
    size = p.stat().st_size
    assert (size - 65536) % width == 0, "window must start on a record boundary"
    got = events.read_events_tail(str(p), 10 ** 6)
    assert len(got) == 65536 // width, "lost %d record(s)" % (
        65536 // width - len(got))
    assert got[0]["kind"] == "k%06d" % (count - 65536 // width)


def test_tail_drops_only_the_truncated_leading_record(tmp_path):
    """The complement: when the window really does start mid-record, that
    fragment must be dropped rather than parsed."""
    p = tmp_path / "h.jsonl"
    recs = [json.dumps({"kind": "k%d" % i, "ts": "t"}) + "\n" for i in range(4000)]
    blob = "".join(recs).encode()
    nl = blob.rfind(b"\n", 0, len(blob) - 65536)
    p.write_bytes(blob[nl + 5:])             # start deliberately mid-record
    got = events.read_events_tail(str(p), 10 ** 6)
    assert got, "should still return the intact records"
    assert all("kind" in r for r in got)


def test_short_file_never_drops_its_first_record(tmp_path):
    p = tmp_path / "h.jsonl"
    p.write_text('{"kind":"first","ts":"t"}\n{"kind":"second","ts":"t"}\n')
    got = events.read_events_tail(str(p), 10)
    assert [r["kind"] for r in got] == ["first", "second"]


def test_multibyte_record_stays_within_the_byte_bound_and_stays_valid(tmp_path):
    """The bound is BYTES; slicing by characters is a no-op for multi-byte text,
    and appending to already-closed JSON makes the reader skip the line -- so the
    event is dropped, not truncated. Measured pre-fix: 4747 bytes, unparseable,
    reader saw 0 records."""
    d = tmp_path / "agent-board"
    (d / "threads" / "t").mkdir(parents=True)
    cjk = "\u65e5" * 2000
    events.append_event(str(d), "t", {"kind": "note", "text": cjk,
                                      "goal": cjk, "next_action": cjk})
    p = d / "threads" / "t" / "events" / events.shard_name()
    raw = p.read_bytes().rstrip(b"\n")
    assert len(raw) <= events.MAX_LINE, "%d bytes exceeds the bound" % len(raw)
    json.loads(raw.decode("utf-8"))             # must be valid JSON
    got = events.read_events_tail(str(p), 10)
    assert len(got) == 1, "the event was dropped, not truncated"
    assert got[0]["truncated"] is True


def test_a_non_dict_line_does_not_crash_the_reader(tmp_path):
    p = tmp_path / "h.jsonl"
    p.write_text('{"kind":"a","ts":"t"}\n"just a string"\n[1,2]\n{"kind":"b","ts":"t"}\n')
    got = events.read_events_tail(str(p), 10)
    assert [r["kind"] for r in got] == ["a", "b"]


def test_read_thread_events_survives_a_non_string_ts(tmp_path):
    d = tmp_path / "agent-board"
    ev = d / "threads" / "t" / "events"
    ev.mkdir(parents=True)
    (ev / "h.jsonl").write_text('{"kind":"a","ts":123}\n{"kind":"b","ts":"t"}\n')
    got = events.read_thread_events(str(d), "t", 10)
    assert {r["kind"] for r in got} == {"a", "b"}


def test_missing_shard_returns_empty(tmp_path):
    assert events.read_events_tail(str(tmp_path / "nope.jsonl"), 5) == []


def test_eight_concurrent_appenders_lose_nothing(tmp_path):
    """8 appenders x 300 lines must yield exactly 2400 parseable lines."""
    d = _tdir(tmp_path)
    script = textwrap.dedent(
        """
        import sys
        sys.path.insert(0, %r)
        from agent_board import events
        d, tag = sys.argv[1], sys.argv[2]
        for i in range(300):
            events.append_event(d, "t", {"kind": "note", "text": tag + str(i)})
        """
    ) % (os.path.dirname(os.path.dirname(os.path.abspath(events.__file__))),)
    runner = tmp_path / "a.py"
    runner.write_text(script)
    procs = [subprocess.Popen([sys.executable, str(runner), d, "w%d" % i])
             for i in range(8)]
    for p in procs:
        assert p.wait(timeout=120) == 0
    path = os.path.join(d, "threads", "t", "events", events.shard_name())
    lines = [l for l in open(path).read().splitlines() if l.strip()]
    assert len(lines) == 2400, "lost appends: got %d" % len(lines)
    for l in lines:
        json.loads(l)          # every line must be intact
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `$PY -m pytest $ABD/tests/test_events.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'agent_board.events'`.

- [ ] **Step 3: Write the implementation**

Create `plugins/agent-board/agent_board/events.py`:

```python
import io
import json
import os
import re

from agent_board import store
from agent_board.timeutil import utcnow_z

MAX_LINE = 4096
VALID_KINDS = ("opened", "set", "session_snapshot", "note", "parked", "done", "reopened")


def shard_name():
    """One shard per host. A hostname containing a slash would otherwise be a
    path traversal or an unopenable file."""
    safe = re.sub(r"[^a-z0-9._-]", "-", store.HOST)
    return "%s.jsonl" % (safe or "unknown")


def _shard_path(threads_dir, tid):
    return os.path.join(threads_dir, "threads", tid, "events", shard_name())


def append_event(threads_dir, tid, record):
    """Append ONE line with ONE os.write under O_APPEND. Never locks, never
    raises -- an event is a convenience, not a correctness dependency."""
    try:
        rec = dict(record or {})
        rec.setdefault("ts", utcnow_z())
        rec.setdefault("host", store.HOST)
        rec.setdefault("kind", "note")
        line = json.dumps(rec, ensure_ascii=False, sort_keys=True)
        if len(line.encode("utf-8")) > MAX_LINE:
            for field in ("text", "goal", "next_action"):
                if isinstance(rec.get(field), str):
                    rec[field] = rec[field][:512] + "…"
            rec["truncated"] = True
            line = json.dumps(rec, ensure_ascii=False, sort_keys=True)
        if len(line.encode("utf-8")) > MAX_LINE:
            # NEVER slice serialised JSON. Slicing by characters while the bound
            # is measured in BYTES is a no-op for multi-byte text, and appending
            # '"}' to an already-closed object yields invalid JSON that the
            # reader silently skips -- so the event is DROPPED, not truncated,
            # violating both stated invariants at once. Measured with three
            # 2000-char CJK fields: 4747 bytes, unparseable, reader saw 0
            # records. Emit a minimal VALID record instead.
            line = json.dumps({
                "ts": str(rec.get("ts"))[:32],
                "host": str(rec.get("host"))[:64],
                "kind": str(rec.get("kind"))[:64],
                "actor": str(rec.get("actor"))[:64],
                "truncated": True,
                "fields_dropped": True,
            }, ensure_ascii=False, sort_keys=True)
        path = _shard_path(threads_dir, tid)
        d = os.path.dirname(path)
        # exist_ok, not check-then-create: two hosts racing the FIRST event for a
        # thread both pass an isdir() check, and the loser's FileExistsError is
        # swallowed by the outer handler -- dropping the event entirely. The same
        # idiom is already used for the threads/ root in model.py.
        os.makedirs(d, 0o700, exist_ok=True)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            os.write(fd, (line + "\n").encode("utf-8"))
        finally:
            os.close(fd)
    except BaseException:
        return


def _tail_bytes(path, nbytes):
    """Return (buf, head_truncated).

    Reads one byte of LOOKBEHIND before the window so the caller can tell
    whether the window began at a record boundary. Using `len(buf) >= nbytes`
    as a proxy for "the first record is truncated" is WRONG: when the seek
    lands exactly on a newline the first record is complete, and dropping it
    silently loses the oldest event -- from the very timeline whose job is
    telling a human what happened while they were away. Measured on the proxy
    version: a 65540-byte shard returned 2259 of 2260 records, with the true
    first record (k1740) missing.
    """
    with io.open(path, "rb") as fh:
        fh.seek(0, os.SEEK_END)
        size = fh.tell()
        start = size - nbytes
        if start <= 0:
            fh.seek(0)
            return fh.read(), False          # whole file: nothing truncated
        fh.seek(start - 1)                   # one byte of lookbehind
        buf = fh.read()
        if buf[:1] == b"\n":
            return buf[1:], False            # window began at a record boundary
        return buf, True                     # first record really is truncated


def read_events_tail(path, n):
    """Tolerate partial lines -- that is the NORMAL case, not an edge case."""
    try:
        buf, head_truncated = _tail_bytes(path, 65536)
    except (IOError, OSError):
        return []
    if not buf.endswith(b"\n"):
        buf = buf.rpartition(b"\n")[0]          # drop the in-flight fragment
    out = []
    parts = buf.split(b"\n")
    if head_truncated and len(parts) > 1:
        parts = parts[1:]                       # drop a truncated leading record
    for raw in parts:
        if not raw.strip():
            continue
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except Exception:
            continue                            # completes on the next render
        if isinstance(parsed, dict):            # a bare scalar/array would crash
            out.append(parsed)                  # the ts sort in read_thread_events
    return out[-n:]


def read_thread_events(threads_dir, tid, n):
    d = os.path.join(threads_dir, "threads", tid, "events")
    store.refresh_dir(d)
    records = []
    try:
        shards = sorted(os.listdir(d))
    except OSError:
        return []
    for name in shards:
        if name.endswith(".jsonl"):
            records.extend(read_events_tail(os.path.join(d, name), n))
    # str(): a non-string ts from a hand-edited or future record would otherwise
    # raise TypeError out of the one function whose job is catching a human up.
    records.sort(key=lambda r: str(r.get("ts") or ""))
    return records[-n:]
```

Then in `model.py`, delete the `append_event` stub added in Task 6 and add at the top:

```python
from agent_board.events import append_event
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `$PY -m pytest $ABD/tests/test_events.py $ABD/tests/test_model.py -v`
Expected: 9 + 13 = 22 passed. The concurrency test takes ~5 s.

- [ ] **Step 5: Commit**

```bash
cd "$REPO"
git add plugins/agent-board/agent_board/events.py \
        plugins/agent-board/agent_board/model.py \
        plugins/agent-board/tests/test_events.py
git commit -m "feat(agent-board): per-host event shards with a partial-line-tolerant reader"
```

---

## Task 8: The git signal layer

**Files:**
- Create: `plugins/agent-board/agent_board/derive/__init__.py`
- Create: `plugins/agent-board/agent_board/derive/git_.py`
- Modify: `plugins/agent-board/tests/conftest.py` (add fixtures 3–6, 10)
- Test: `plugins/agent-board/tests/test_git.py`

**Interfaces:**
- Consumes: nothing in `agent_board` (leaf module).
- Produces: `git_._git(cwd, *args, timeout=30) -> str|None`; `git_.list_worktrees(repo) -> list[dict]`; `git_.ref_exists(repo, ref) -> bool`; `git_.default_branch(repo, cfg_branch=None, remote="origin") -> str|None`; `git_.branch_rows(repo, base) -> dict[str, dict]`; `git_.status_v2(wt) -> dict`; `git_.merge_base(wt, base) -> str|None`; `git_.changed_files(wt, base) -> set[str]`.

`branch_rows` values: `{"ahead": int|None, "behind": int|None, "committed_at": int|None, "worktree": str|None, "subject": str}`. `status_v2` returns `{"branch": str|None, "detached": bool, "dirty": set[str], "ahead": int|None, "behind": int|None}`.

- [ ] **Step 1: Write the failing tests**

Append to `plugins/agent-board/tests/conftest.py`:

```python
@pytest.fixture
def repo_local_master_remote_trunk(tmp_path):
    """Fixture 3: local branch `master`, remote default `trunk`. With a naive
    'local refs first' order this silently resolves to master, poisoning every
    ahead/behind number and every collision merge-base."""
    upstream = _init(tmp_path / "up", branch="trunk")
    commit(upstream, "base.txt")
    clone = tmp_path / "clone"
    subprocess.run(["git", "clone", "-q", str(upstream), str(clone)],
                   check=True, capture_output=True)
    git(clone, "config", "user.email", "t@t.invalid")
    git(clone, "config", "user.name", "t")
    git(clone, "checkout", "-q", "-b", "master")
    return clone


@pytest.fixture
def repo_with_prunable_worktree(tmp_path):
    """Fixture 4: a worktree whose directory was deleted. It still appears in
    porcelain with `prunable`, and `git -C <path> status` fatals rc 128."""
    import shutil
    main = _init(tmp_path / "main", branch="trunk")
    commit(main, "base.txt")
    gone = tmp_path / "gone"
    git(main, "worktree", "add", "-q", "-b", "gone", str(gone))
    shutil.rmtree(str(gone))
    return main, gone


@pytest.fixture
def repo_with_detached_worktree(tmp_path):
    """Fixture 5: a detached-HEAD worktree."""
    main = _init(tmp_path / "main", branch="trunk")
    commit(main, "base.txt")
    sha = git(main, "rev-parse", "HEAD").strip()
    det = tmp_path / "det"
    git(main, "worktree", "add", "-q", "--detach", str(det), sha)
    return main, det


@pytest.fixture
def repo_with_orphan_branch(tmp_path):
    """Fixture 6: an orphan branch -- merge-base is empty."""
    main = _init(tmp_path / "main", branch="trunk")
    commit(main, "base.txt")
    git(main, "checkout", "-q", "--orphan", "orphan")
    (main / "only.txt").write_text("x")
    git(main, "add", "-A")
    git(main, "commit", "-qm", "orphan root")
    git(main, "checkout", "-q", "trunk")
    return main


@pytest.fixture
def repo_with_ahead_behind(tmp_path):
    """A branch that is asymmetric, to pin the reversed-API footgun."""
    main = _init(tmp_path / "main", branch="trunk")
    commit(main, "base.txt")
    git(main, "checkout", "-q", "-b", "feat")
    for i in range(2):
        commit(main, "feat%d.txt" % i)
    git(main, "checkout", "-q", "trunk")
    for i in range(5):
        commit(main, "trunk%d.txt" % i)
    return main
```

Create `plugins/agent-board/tests/test_git.py`:

```python
import os

from agent_board.derive import git_
from tests.conftest import commit, git


def test_git_helper_always_passes_no_optional_locks(repo_with_worktrees, monkeypatch):
    """A monitoring tool that breaks the agents it monitors is worse than none:
    plain `git status` took index.lock and failed 13/80 agent operations."""
    main, _ = repo_with_worktrees
    seen = {}
    import subprocess as sp
    real = sp.run

    def spy(cmd, **kw):
        seen["cmd"] = cmd
        seen["env"] = kw.get("env") or {}
        return real(cmd, **kw)

    monkeypatch.setattr(sp, "run", spy)
    git_._git(str(main), "status", "--porcelain")
    assert "--no-optional-locks" in seen["cmd"]
    assert seen["env"].get("GIT_OPTIONAL_LOCKS") == "0"


def test_git_helper_returns_none_on_nonzero_rc(tmp_path):
    assert git_._git(str(tmp_path), "status") is None


def test_list_worktrees_finds_all_three(repo_with_worktrees):
    main, wts = repo_with_worktrees
    rows = git_.list_worktrees(str(main))
    paths = {os.path.realpath(r["worktree"]) for r in rows}
    assert os.path.realpath(str(main)) in paths
    for wt in wts:
        assert os.path.realpath(str(wt)) in paths
    by_path = {os.path.realpath(r["worktree"]): r for r in rows}
    assert by_path[os.path.realpath(str(wts[0]))]["branch"] == "wt-a"


def test_prunable_worktree_is_flagged_with_a_reason_string(repo_with_prunable_worktree):
    main, gone = repo_with_prunable_worktree
    rows = git_.list_worktrees(str(main))
    row = [r for r in rows if os.path.realpath(r["worktree"]) == os.path.realpath(str(gone))]
    assert row, "a deleted worktree still appears in porcelain"
    # `prunable` carries a REASON STRING, not a bare flag
    assert isinstance(row[0]["prunable"], str) and row[0]["prunable"]


def test_detached_worktree_has_no_branch(repo_with_detached_worktree):
    main, det = repo_with_detached_worktree
    rows = git_.list_worktrees(str(main))
    row = [r for r in rows
           if os.path.realpath(r["worktree"]) == os.path.realpath(str(det))][0]
    assert row["detached"] is True and row["branch"] is None


def test_default_branch_prefers_the_remote_over_a_local_ref(repo_local_master_remote_trunk):
    """The measured defect: local-first silently resolves to `master`."""
    assert git_.default_branch(str(repo_local_master_remote_trunk)) == "trunk"


def test_default_branch_falls_back_to_a_local_ref_with_no_remote(repo_with_worktrees):
    main, _ = repo_with_worktrees
    assert git_.default_branch(str(main)) == "trunk"


def test_default_branch_never_returns_the_literal_HEAD(repo_with_worktrees):
    """merge-base HEAD HEAD makes every changed-set empty and the board reports
    'no collisions' while completely blind."""
    main, _ = repo_with_worktrees
    assert git_.default_branch(str(main)) != "HEAD"


def test_config_branch_is_ignored_when_the_ref_does_not_exist(repo_with_worktrees):
    """Without the precheck, for-each-ref exits 128 with ZERO rows and the board
    goes totally blank."""
    main, _ = repo_with_worktrees
    assert git_.default_branch(str(main), cfg_branch="no-such-branch") == "trunk"


def test_ahead_behind_orientation(repo_with_ahead_behind):
    """for-each-ref %(ahead-behind:X) is 'ahead behind'; rev-list --left-right
    --count is 'behind ahead'. Pin the orientation in ONE helper."""
    main = repo_with_ahead_behind
    rows = git_.branch_rows(str(main), "trunk")
    assert rows["feat"]["ahead"] == 2
    assert rows["feat"]["behind"] == 5


def test_branch_rows_maps_branch_to_worktree_path(repo_with_worktrees):
    main, wts = repo_with_worktrees
    rows = git_.branch_rows(str(main), "trunk")
    assert os.path.realpath(rows["wt-a"]["worktree"]) == os.path.realpath(str(wts[0]))


def test_status_v2_reports_dirty_paths(repo_with_worktrees):
    main, wts = repo_with_worktrees
    (wts[0] / "untracked.txt").write_text("u")
    (wts[0] / "base.txt").write_text("modified")
    st = git_.status_v2(str(wts[0]))
    assert st["branch"] == "wt-a"
    assert "untracked.txt" in st["dirty"], "-uall must include untracked files"
    assert "base.txt" in st["dirty"]


def test_status_v2_preserves_paths_containing_spaces(repo_with_worktrees):
    """Porcelain-v2 header fields are space-separated with the path LAST and
    unquoted under -z, so split(" ")[-1] returns only the last word. Measured
    pre-fix: {'file.txt','words.py','plain.txt'} -- two real paths missing and
    two FABRICATED ones present, which would drive M2 collision detection both
    ways at once."""
    main, wts = repo_with_worktrees
    wt = wts[0]
    (wt / "my file.txt").write_text("y")
    (wt / "deep dir").mkdir()
    (wt / "deep dir" / "two words.py").write_text("y")
    (wt / "plain.txt").write_text("y")
    git(wt, "add", "my file.txt")
    dirty = git_.status_v2(str(wt))["dirty"]
    assert "my file.txt" in dirty
    assert "deep dir/two words.py" in dirty
    assert "plain.txt" in dirty
    assert "file.txt" not in dirty, "fabricated path from a truncated split"
    assert "words.py" not in dirty, "fabricated path from a truncated split"


def test_status_v2_records_both_sides_of_a_staged_rename(repo_with_worktrees):
    """A `2 ` entry's origin path is the NEXT NUL token; failing to consume it
    desynchronises the whole token stream for that worktree."""
    main, wts = repo_with_worktrees
    wt = wts[1]
    (wt / "old name.txt").write_text("content\n")
    git(wt, "add", "old name.txt")
    git(wt, "commit", "-qm", "add old")
    git(wt, "mv", "old name.txt", "new name.txt")
    (wt / "after.txt").write_text("z")
    dirty = git_.status_v2(str(wt))["dirty"]
    assert "new name.txt" in dirty and "old name.txt" in dirty, dirty
    assert "after.txt" in dirty, "stream desynchronised after the rename entry"


def test_config_branch_is_a_deliberate_override_even_over_the_remote_default(
        repo_local_master_remote_trunk):
    """Explicit config wins over auto-detection -- the remote-first rule governs
    detection order, not user intent. Pinned so the carve-out is a tested
    decision rather than an accident."""
    repo = str(repo_local_master_remote_trunk)
    assert git_.default_branch(repo) == "trunk"
    assert git_.default_branch(repo, cfg_branch="master") == "master"


def test_status_v2_on_a_clean_worktree_is_empty(repo_with_worktrees):
    main, wts = repo_with_worktrees
    assert git_.status_v2(str(wts[1]))["dirty"] == set()


def test_merge_base_is_empty_for_an_orphan_branch(repo_with_orphan_branch):
    main = repo_with_orphan_branch
    git(main, "checkout", "-q", "orphan")
    assert git_.merge_base(str(main), "trunk") is None


def test_changed_files_uses_three_dot_semantics(repo_with_ahead_behind):
    """Two-dot answers 'what differs between base tip and this branch' -- i.e.
    mostly what BASE did -- and built a 1633-file noise wall."""
    main = repo_with_ahead_behind
    git(main, "checkout", "-q", "feat")
    changed = git_.changed_files(str(main), "trunk")
    assert changed == {"feat0.txt", "feat1.txt"}
    assert not any(f.startswith("trunk") for f in changed)
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `$PY -m pytest $ABD/tests/test_git.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'agent_board.derive'`.

- [ ] **Step 3: Write the implementation**

Create `plugins/agent-board/agent_board/derive/__init__.py` (empty) and `plugins/agent-board/agent_board/derive/git_.py`:

```python
import os
import subprocess

DEFAULT_CANDIDATES = ("main", "master", "trunk", "develop", "default")

FMT = ("%(refname:short)%09%(ahead-behind:{base})%09%(committerdate:unix)"
       "%09%(worktreepath)%09%(subject)")


def _git(cwd, *args, **kw):
    """The ONE git entry point. --no-optional-locks is mandatory on every call."""
    timeout = kw.pop("timeout", 30)
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")
    cmd = ["git", "--no-optional-locks", "-C", cwd] + list(args)
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True,
                              timeout=timeout, env=env)
    except (subprocess.TimeoutExpired, OSError):
        return None
    return proc.stdout if proc.returncode == 0 else None


def list_worktrees(repo):
    """-z avoids C-quoting of unusual paths (git >= 2.36). `locked` and
    `prunable` carry a REASON STRING, not a bare flag."""
    out = _git(repo, "worktree", "list", "--porcelain", "-z")
    if out is None:
        out = _git(repo, "worktree", "list", "--porcelain")
        if out is None:
            return []
        tokens = [l for l in out.split("\n")]
    else:
        tokens = out.split("\0")
    rows, cur = [], None
    for tok in tokens:
        if not tok:
            if cur:
                rows.append(cur)
                cur = None
            continue
        key, _, val = tok.partition(" ")
        if key == "worktree":
            if cur:
                rows.append(cur)
            cur = {"worktree": val, "HEAD": None, "branch": None,
                   "detached": False, "bare": False, "locked": None, "prunable": None}
        elif cur is None:
            continue
        elif key == "HEAD":
            cur["HEAD"] = val
        elif key == "branch":
            cur["branch"] = val.rsplit("/", 1)[-1] if val else None
        elif key == "detached":
            cur["detached"] = True
        elif key == "bare":
            cur["bare"] = True
        elif key in ("locked", "prunable"):
            cur[key] = val or key
    if cur:
        rows.append(cur)
    return rows


def ref_exists(repo, ref):
    if not ref or ref == "HEAD":
        return False
    for full in ("refs/heads/%s" % ref, "refs/remotes/%s" % ref, ref):
        if _git(repo, "rev-parse", "--verify", "--quiet", full) is not None:
            return True
    return False


def default_branch(repo, cfg_branch=None, remote="origin"):
    """Probe REMOTE refs before local. Never return the literal 'HEAD'.

    `cfg_branch` is a DELIBERATE override and is honoured first, even when it
    names a local ref that differs from the remote default. That is what
    configuration means -- the same principle as an explicitly parked thread
    beating derived PR state. The remote-before-local rule governs
    AUTO-DETECTION, not explicit user intent.

    The cost is real and accepted: a stale `project.default_branch` silently
    poisons every ahead/behind number and every merge-base. `abd doctor` (M3)
    warns when the configured branch differs from the resolved remote default.
    """
    if cfg_branch and ref_exists(repo, cfg_branch):
        return cfg_branch
    out = _git(repo, "symbolic-ref", "--quiet", "refs/remotes/%s/HEAD" % remote)
    if out:
        name = out.strip().rsplit("/", 1)[-1]
        if name and name != "HEAD":
            return name
    for cand in DEFAULT_CANDIDATES:                       # REMOTE FIRST
        if _git(repo, "rev-parse", "--verify", "--quiet",
                "refs/remotes/%s/%s" % (remote, cand)) is not None:
            return cand
    init_default = _git(repo, "config", "--get", "init.defaultBranch")
    if init_default:
        name = init_default.strip()
        if name and ref_exists(repo, name):
            return name
    for cand in DEFAULT_CANDIDATES:
        if _git(repo, "rev-parse", "--verify", "--quiet",
                "refs/heads/%s" % cand) is not None:
            return cand
    head = _git(repo, "rev-parse", "--abbrev-ref", "HEAD")
    if head:
        name = head.strip()
        if name and name != "HEAD":
            return name
    return None


def branch_rows(repo, base):
    """All branches in ONE process. A bad base ref makes for-each-ref exit 128
    with ZERO rows, so the ref_exists precheck is mandatory."""
    if not base or not ref_exists(repo, base):
        return {}
    out = _git(repo, "for-each-ref", "--format=" + FMT.format(base=base), "refs/heads")
    if out is None:
        return {}
    rows = {}
    for line in out.splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        if len(parts) < 5:
            parts = parts + [""] * (5 - len(parts))
        name, ab, cdate, wtpath, subject = parts[:5]
        ahead = behind = None
        bits = (ab or "").split()
        if len(bits) == 2:
            try:
                ahead, behind = int(bits[0]), int(bits[1])   # ahead FIRST
            except ValueError:
                ahead = behind = None
        try:
            committed_at = int(cdate)
        except ValueError:
            committed_at = None
        rows[name] = {"ahead": ahead, "behind": behind,
                      "committed_at": committed_at,
                      "worktree": wtpath or None, "subject": subject}
    return rows


# Number of SPACE-SEPARATED header fields before the path in each porcelain-v2
# entry type. Under -z the path is last and UNQUOTED, so it may contain spaces:
# `split(" ")[-1]` returns only the last WORD. Measured on a repo containing
# "my file.txt" and "deep dir/two words.py": the dirty set came back as
# {'file.txt', 'words.py', 'plain.txt'} -- two real paths missing and two
# FABRICATED ones present. For M2's collision detection that is poison in both
# directions: invented paths intersect as false collisions while real ones are
# invisible.
_V2_FIELDS = {"1": 8, "2": 9, "u": 10, "?": 1, "!": 1}


def _v2_path(tok):
    """Return the path from a porcelain-v2 -z entry, spaces intact."""
    nfields = _V2_FIELDS.get(tok[:1])
    if nfields is None:
        return None
    parts = tok.split(" ", nfields)
    return parts[nfields] if len(parts) > nfields else None


def status_v2(wt):
    """--porcelain=v2 -z -b -uall. -uall costs only 1.7% over normal and gives
    complete dirty sets; -uno is 3.5x faster but destroys the headline feature."""
    empty = {"branch": None, "detached": False, "dirty": set(),
             "ahead": None, "behind": None}
    if not os.path.isdir(wt):
        return empty
    out = _git(wt, "status", "--porcelain=v2", "-z", "-b", "-uall")
    if out is None:
        return empty
    res = {"branch": None, "detached": False, "dirty": set(),
           "ahead": None, "behind": None}
    tokens = out.split("\0")
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        i += 1
        if not tok:
            continue
        if tok.startswith("# branch.head "):
            name = tok[len("# branch.head "):].strip()
            if name == "(detached)":
                res["detached"] = True
            else:
                res["branch"] = name
        elif tok.startswith("# branch.ab "):
            bits = tok[len("# branch.ab "):].split()
            try:
                res["ahead"] = int(bits[0].lstrip("+"))
                res["behind"] = int(bits[1].lstrip("-"))
            except (IndexError, ValueError):
                pass
        elif tok.startswith("#"):
            continue
        elif tok[:1] in ("1", "?", "u"):
            path = _v2_path(tok)
            if path:
                res["dirty"].add(path)
        elif tok[:1] == "2":
            # a rename: the ORIGIN path is the NEXT NUL token. Consume it, add both.
            path = _v2_path(tok)
            if path:
                res["dirty"].add(path)
            if i < len(tokens):
                if tokens[i]:
                    res["dirty"].add(tokens[i])
                i += 1
    return res


def merge_base(wt, base):
    if not base:
        return None
    out = _git(wt, "merge-base", base, "HEAD")
    return (out or "").strip() or None


def changed_files(wt, base):
    """Three-dot semantics, computed explicitly so the merge-base can be cached
    and its empty case detected. --no-renames is mandatory: it is 9.5x faster
    AND a strict superset (194 paths were lost by -M, 0 gained)."""
    mb = merge_base(wt, base)
    if not mb:
        return set()
    out = _git(wt, "diff", "--name-only", "--no-renames", "-z", mb, "HEAD")
    if out is None:
        return set()
    return {p for p in out.split("\0") if p}
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `$PY -m pytest $ABD/tests/test_git.py -v`
Expected: 16 passed.

- [ ] **Step 5: Commit**

```bash
cd "$REPO"
git add plugins/agent-board/agent_board/derive plugins/agent-board/tests/test_git.py \
        plugins/agent-board/tests/conftest.py
git commit -m "feat(agent-board): read-only git signal layer with --no-optional-locks"
```

---

## Task 9: Derived columns and badges

**Files:**
- Create: `plugins/agent-board/agent_board/derive/columns.py`
- Test: `plugins/agent-board/tests/test_columns.py`

**Interfaces:**
- Consumes: `config.DEFAULTS["thresholds"]`.
- Produces: `columns.LIVE: tuple`; `columns.column(t, threads, derived, thresholds) -> str`; `columns.needs_attention(t, threads, derived) -> list[str]`; `columns.stale_blocks(threads) -> list[tuple]`; `columns.block_cycles(threads) -> list[list[str]]`.

`derived` keys consumed: `has_open_nondraft_pr: bool`, `age_days: float|None`, `dirty: int`, `live_jobs: list`, `ahead: int|None`, `pr: dict|None`, `missing_worktree: bool`, `lock_stale: bool`.

- [ ] **Step 1: Write the failing tests**

Create `plugins/agent-board/tests/test_columns.py`:

```python
import pytest

from agent_board.config import DEFAULTS
from agent_board.derive import columns

TH = DEFAULTS["thresholds"]


def T(tid, **kw):
    t = {"id": tid, "done": False, "parked": False, "blocked_by": []}
    t.update(kw)
    return t


def D(**kw):
    d = {"has_open_nondraft_pr": False, "age_days": 0.0, "dirty": 0,
         "live_jobs": [], "ahead": 0, "pr": None,
         "missing_worktree": False, "lock_stale": False}
    d.update(kw)
    return d


def test_done_wins_over_everything():
    t = T("a", done=True, parked=True, blocked_by=["b"])
    threads = {"a": t, "b": T("b")}
    assert columns.column(t, threads, D(has_open_nondraft_pr=True), TH) == "DONE"


def test_blocked_when_a_dependency_is_not_done():
    t = T("a", blocked_by=["b"])
    threads = {"a": t, "b": T("b")}
    assert columns.column(t, threads, D(), TH) == "BLOCKED"


def test_a_done_dependency_does_not_block():
    t = T("a", blocked_by=["b"])
    threads = {"a": t, "b": T("b", done=True)}
    assert columns.column(t, threads, D(), TH) != "BLOCKED"


def test_a_missing_dependency_does_not_block_and_does_not_raise():
    """A dangling id raised KeyError and took the whole board down. Declared
    state is user-authored and a thread file can be deleted at any time."""
    t = T("a", blocked_by=["ghost"])
    assert columns.column(t, {"a": t}, D(), TH) != "BLOCKED"


def test_parked_beats_an_open_pr():
    """Explicit user intent must beat derived PR state."""
    t = T("a", parked=True)
    assert columns.column(t, {"a": t}, D(has_open_nondraft_pr=True), TH) == "PARKED"


def test_in_review_with_an_open_nondraft_pr():
    t = T("a")
    assert columns.column(t, {"a": t}, D(has_open_nondraft_pr=True), TH) == "IN REVIEW"


def test_live_job_forces_active_even_when_old():
    t = T("a")
    assert columns.column(t, {"a": t}, D(age_days=99.0, live_jobs=[{"id": 1}]), TH) == "ACTIVE"


def test_recent_commit_is_active():
    t = T("a")
    assert columns.column(t, {"a": t}, D(age_days=1.0), TH) == "ACTIVE"


def test_old_and_dirty_is_PARKED_not_active():
    """The measured miscalibration: 15 of 64 worktrees are dirty but 13 of those
    last committed 41-104 days ago. Ungated, the board lights up ~17 ACTIVE
    cards for a repo with 2 live efforts."""
    t = T("a")
    assert columns.column(t, {"a": t}, D(age_days=60.0, dirty=10), TH) == "PARKED"


def test_recent_and_dirty_is_active():
    t = T("a")
    assert columns.column(t, {"a": t}, D(age_days=5.0, dirty=3), TH) == "ACTIVE"


def test_old_and_clean_is_parked():
    t = T("a")
    assert columns.column(t, {"a": t}, D(age_days=30.0), TH) == "PARKED"


def test_unknown_age_defaults_to_active():
    t = T("a")
    assert columns.column(t, {"a": t}, D(age_days=None), TH) == "ACTIVE"


@pytest.mark.parametrize("age,dirty,expected", [
    (5.0, 0, "PARKED"),    # idle 5d and clean -> not active
    (5.0, 3, "ACTIVE"),    # idle 5d but uncommitted work -> active
    (60.0, 10, "PARKED"),  # the measured case: old dirt is stale junk
    (1.0, 0, "ACTIVE"),    # recent commit wins regardless
])
def test_dirty_is_load_bearing(age, dirty, expected):
    """`dirty` must actually change the column. With the PARKED cutoff at
    parked_idle_days it changed nothing in 0 of 16 age values -- the entire
    motivating measurement for this task was unimplemented.

    Only the (5.0, 0, PARKED) case actually falsifies the pre-fix bug; the other
    three overlap existing tests and are kept for readability as a contrast set.
    Do not read the parametrisation as four independent proofs.
    """
    t = T("a")
    assert columns.column(t, {"a": t}, D(age_days=age, dirty=dirty), TH) == expected


@pytest.mark.parametrize("age,dirty,expected", [
    (8.0, 0, "ACTIVE"),    # config says <10d is recent, so 8d IS recent
    (8.0, 9, "ACTIVE"),
    (11.0, 0, "PARKED"),   # past active_commit_days -> idle
    (11.0, 9, "PARKED"),   # dirt band [10,7) is empty, so dirt cannot rescue it
])
def test_inverted_thresholds_have_defined_semantics(age, dirty, expected):
    """CHARACTERISATION test, not a regression test -- it pins behaviour, it does
    not discriminate this fix from its predecessors.

    With active_commit_days > parked_idle_days the dirt band degenerates to empty
    and active_commit_days alone decides. That is coherent, not a bug: an earlier
    version asserted PARKED for age=8, contradicting the user's own config saying
    anything under 10 days is recent.

    Structural limit, verified by reimplementing all three historical versions of
    column() and running these four cases against each: they produce IDENTICAL
    output under the pre-fix, round-1-clamped, and final logic. Rule 1
    (age < active_days) absorbs the whole zone where rule 3's cutoff choice would
    differ, so NO age value under an inverted config can discriminate that line.
    The value here is catching a future gross regression (an unconditional
    `if dirty: ACTIVE`, or a dirt_days larger than 11), not proving this diff.
    """
    t = T("a")
    bad = {"active_commit_days": 10, "parked_idle_days": 7,
           "needs_attention_idle_hours": 24}
    assert columns.column(t, {"a": t}, D(age_days=age, dirty=dirty), bad) == expected


def test_a_done_thread_does_not_advertise_a_stale_block():
    """needs_attention and stale_blocks must agree; stale_blocks skips done
    threads and needs_attention did not."""
    a = T("a", done=True, blocked_by=["b"])
    b = T("b", done=True)
    threads = {"a": a, "b": b}
    assert columns.needs_attention(a, threads, D()) == []
    assert columns.stale_blocks(threads) == []


def test_attention_reasons_are_deduplicated():
    a = T("a", blocked_by=["b", "c"])
    threads = {"a": a, "b": T("b", done=True), "c": T("c", done=True)}
    assert columns.needs_attention(a, threads, D()).count("stale_block") == 1


@pytest.mark.parametrize("derived,reason", [
    (D(pr={"reviewDecision": "CHANGES_REQUESTED"}), "changes_requested"),
    (D(pr={"mergeable": "CONFLICTING"}), "pr_conflicting"),
    (D(ahead=3, age_days=2.0), "unpushed"),
    (D(missing_worktree=True), "missing_worktree"),
    (D(lock_stale=True), "lock_stale"),
])
def test_needs_attention_reasons(derived, reason):
    t = T("a")
    assert reason in columns.needs_attention(t, {"a": t}, derived)


def test_empty_review_decision_is_not_an_attention_reason():
    """reviewDecision is the EMPTY STRING, not null, when there is no decision."""
    t = T("a")
    assert columns.needs_attention(t, {"a": t}, D(pr={"reviewDecision": ""})) == []


def test_stale_block_is_flagged_when_the_dependency_is_done():
    t = T("a", blocked_by=["b"])
    threads = {"a": t, "b": T("b", done=True)}
    assert "stale_block" in columns.needs_attention(t, threads, D())


def test_stale_blocks_reports_done_and_missing():
    threads = {"alpha": T("alpha", blocked_by=["beta", "ghost"]),
               "beta": T("beta", done=True)}
    got = set(columns.stale_blocks(threads))
    assert got == {("alpha", "beta", "DONE"), ("alpha", "ghost", "MISSING")}


def test_block_cycle_is_detected_and_does_not_recurse_forever():
    threads = {"a": T("a", blocked_by=["b"]), "b": T("b", blocked_by=["a"])}
    cycles = columns.block_cycles(threads)
    assert cycles and set(cycles[0]) == {"a", "b"}
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `$PY -m pytest $ABD/tests/test_columns.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'agent_board.derive.columns'`.

- [ ] **Step 3: Write the implementation**

Create `plugins/agent-board/agent_board/derive/columns.py`:

```python
LIVE = ("ACTIVE", "BLOCKED", "IN REVIEW")


def column(t, threads, derived, thresholds):
    """Ordered, first match wins. Each rule is an iff because it implicitly
    negates every earlier one.

    The PARKED cutoff is `active_commit_days`, NOT `parked_idle_days`. With a
    trailing catch-all of ACTIVE and PARKED gated on `parked_idle_days`, the
    only band the dirty rule could have decided (`active <= age < parked`,
    clean) already fell through to ACTIVE -- so `dirty` was a complete no-op:
    measured, it changed the column in 0 of 16 age values. `parked_idle_days`
    now means "how long uncommitted work still counts as activity", which is
    what makes `dirty` load-bearing and what the measurement asked for (15 of 64
    worktrees dirty, 13 of those idle 41-104 days).
    """
    if t.get("done"):
        return "DONE"
    for dep in t.get("blocked_by") or []:
        other = (threads or {}).get(dep)          # .get, never [] -- see the test
        if other is not None and not other.get("done"):
            return "BLOCKED"
    if t.get("parked"):
        return "PARKED"
    if derived.get("has_open_nondraft_pr"):
        return "IN REVIEW"
    age = derived.get("age_days")
    dirty = derived.get("dirty") or 0
    # active_commit_days alone decides the PARKED cutoff; parked_idle_days only
    # bounds how long uncommitted work still counts. No clamp is needed: if a
    # config inverts them (active > parked) the dirt band [active, parked) is
    # simply empty, which a max() would produce identically -- measured, max()
    # changed the outcome in 0 of 270 (age, dirty, active, parked) combinations.
    active_days = thresholds["active_commit_days"]
    dirt_days = thresholds["parked_idle_days"]
    if derived.get("live_jobs"):
        return "ACTIVE"
    if age is not None and age < active_days:
        return "ACTIVE"                       # recent commit
    if dirty > 0 and age is not None and age < dirt_days:
        return "ACTIVE"                       # uncommitted work, still fresh
    if age is not None and age >= active_days:
        return "PARKED"                       # idle AND clean
    return "ACTIVE"                           # age unknown only


def needs_attention(t, threads, derived):
    """Returns the reason list; truthiness IS needs_attention. A badge, never
    a column -- it can apply to a card in any state."""
    reasons = []
    pr = derived.get("pr") or {}
    if pr.get("reviewDecision") == "CHANGES_REQUESTED":
        reasons.append("changes_requested")
    if pr.get("mergeable") == "CONFLICTING":
        reasons.append("pr_conflicting")
    if pr.get("state") == "MERGED" and not t.get("done"):
        reasons.append("pr_merged_thread_open")
    ahead = derived.get("ahead") or 0
    age = derived.get("age_days")
    if ahead > 0 and age is not None and age > 1:
        reasons.append("unpushed")
    if derived.get("high_collision"):
        reasons.append("high_collision")
    if derived.get("missing_worktree"):
        reasons.append("missing_worktree")
    if derived.get("lock_stale"):
        reasons.append("lock_stale")
    # `not t.get("done")` mirrors stale_blocks(): a DONE card must not advertise
    # a stale_block for a dependency that is also done. Without this the two
    # deliberately-duplicated checks disagreed on the same input.
    if not t.get("done"):
        for dep in t.get("blocked_by") or []:
            other = (threads or {}).get(dep)
            if other is None:
                reasons.append("dangling_blocker")
            elif other.get("done"):
                reasons.append("stale_block")
    # dedupe: two done dependencies otherwise emit stale_block twice, which a
    # per-reason badge renderer (T10) would draw as a duplicate icon
    seen, out = set(), []
    for r in reasons:
        if r not in seen:
            seen.add(r)
            out.append(r)
    return out


def stale_blocks(threads):
    """The highest value-per-line in the whole signal layer: pure dict
    traversal, O(edges), no I/O."""
    out = []
    for tid, t in (threads or {}).items():
        if t.get("done"):
            continue
        for dep in t.get("blocked_by") or []:
            other = threads.get(dep)
            if other is None:
                out.append((tid, dep, "MISSING"))
            elif other.get("done"):
                out.append((tid, dep, "DONE"))
    return out


def block_cycles(threads):
    """Detect cycles so transitive rendering cannot recurse forever."""
    threads = threads or {}
    cycles, state = [], {}

    def visit(node, stack):
        if state.get(node) == "done":
            return
        if node in stack:
            cycles.append(stack[stack.index(node):])
            return
        stack.append(node)
        for dep in (threads.get(node) or {}).get("blocked_by") or []:
            if dep in threads:
                visit(dep, stack)
        stack.pop()
        state[node] = "done"

    for tid in sorted(threads):
        visit(tid, [])
    return cycles
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `$PY -m pytest $ABD/tests/test_columns.py -v`
Expected: 21 passed (17 named + 5 parametrized cases, minus overlap).

- [ ] **Step 5: Commit**

```bash
cd "$REPO"
git add plugins/agent-board/agent_board/derive/columns.py \
        plugins/agent-board/tests/test_columns.py
git commit -m "feat(agent-board): if-and-only-if column rules and attention badges"
```

---

## Task 10: Glyphs and palette

**Files:**
- Create: `plugins/agent-board/agent_board/render/__init__.py`
- Create: `plugins/agent-board/agent_board/render/glyphs.py`
- Create: `plugins/agent-board/agent_board/render/palette.py`
- Test: `plugins/agent-board/tests/test_glyphs.py`

**Interfaces:**
- Consumes: nothing.
- Produces: `glyphs.GLYPH: dict[str,str]`; `glyphs.ASCII: dict[str,str]`; `glyphs.SEMANTIC: tuple`; `glyphs.table(ascii_mode: bool) -> dict`; `palette.DARK: dict`; `palette.LIGHT: dict`; `palette.contrast_ratio(hex_a, hex_b) -> float`.

- [ ] **Step 1: Write the failing tests**

Create `plugins/agent-board/tests/test_glyphs.py`:

```python
import unicodedata

from agent_board.render import glyphs, palette


def test_no_glyph_is_double_width():
    """Only class W and F occupy two cells under cw(), so only those can shift a
    card border. U+26D4 (class W) was the real bug. Class A is fine: it renders
    one cell outside a CJK locale, a CJK locale auto-routes to the ASCII table,
    and every card frame character (U+2500 etc.) is itself class A."""
    for key, g in glyphs.GLYPH.items():
        for ch in g:
            eaw = unicodedata.east_asian_width(ch)
            assert eaw not in ("W", "F"), "%s (%r U+%04X) is class %s" % (
                key, ch, ord(ch), eaw)


def test_the_card_frame_is_class_A_so_the_rule_cannot_ban_class_A():
    """Pins the reason the rule is W/F rather than N/Na -- if a future edit
    tightens it back, this fails and explains why."""
    for ch in "\u2500\u2502\u256d\u256e\u2570\u256f\u2501":
        assert unicodedata.east_asian_width(ch) == "A"


def test_no_variation_selector_16():
    """VS16 makes anything class A."""
    assert "️" not in "".join(glyphs.GLYPH.values())


def test_semantic_glyphs_are_unique():
    seen = [glyphs.GLYPH[k] for k in glyphs.SEMANTIC]
    assert len(set(seen)) == len(seen), "two states share a glyph: %s" % seen


def test_ascii_table_covers_every_key_and_is_pure_ascii():
    assert set(glyphs.ASCII) == set(glyphs.GLYPH)
    for key, g in glyphs.ASCII.items():
        assert all(ord(c) < 128 for c in g), "%s -> %r is not ASCII" % (key, g)


def test_table_switches_on_ascii_mode():
    assert glyphs.table(False) is glyphs.GLYPH
    assert glyphs.table(True) is glyphs.ASCII


def test_ellipsis_and_separator_come_from_the_table():
    """--ascii output still contained U+00B7 and U+2026 from a hardcoded
    ell='...' default, so PYTHONIOENCODING=ascii --ascii raised
    UnicodeEncodeError -- failing in exactly the scenario the flag exists for."""
    assert "ellipsis" in glyphs.GLYPH and "separator" in glyphs.GLYPH
    assert glyphs.ASCII["ellipsis"] == "..."


def test_contrast_ratio_reference_values():
    assert round(palette.contrast_ratio("#ffffff", "#000000"), 1) == 21.0
    assert round(palette.contrast_ratio("#000000", "#000000"), 1) == 1.0


@pytest.mark.parametrize("theme", ["DARK", "LIGHT"])
def test_every_palette_text_colour_meets_wcag_aa(theme):
    """Keys are derived from the palette, not hand-listed. Hand-listed tuples
    silently under-covered: the LIGHT loop omitted `faint` entirely, so a future
    edit could push it below 4.5 with nothing failing."""
    pal = getattr(palette, theme)
    keys = [k for k in pal if k != "bg"]
    assert len(keys) >= 6, "palette shrank unexpectedly: %s" % keys
    for key in keys:
        cr = palette.contrast_ratio(pal[key], pal["bg"])
        assert cr >= 4.5, "%s[%s]=%s contrast %.2f < 4.5" % (
            theme, key, pal[key], cr)


def test_no_dark_hex_is_reused_on_the_light_background():
    """The four cited scores (1.77 / 1.83 / 3.60 / 2.09 on white) are DARK's
    ok/warn/bad/chrome, but the hand-listed tuple omitted `bad`. Derive the keys
    instead, and assert the real property -- that any shared hex would fail AA --
    rather than merely that the strings differ."""
    for key in [k for k in palette.DARK if k != "bg" and k in palette.LIGHT]:
        if palette.DARK[key] == palette.LIGHT[key]:
            cr = palette.contrast_ratio(palette.DARK[key], palette.LIGHT["bg"])
            assert cr >= 4.5, "%s reused as %s scores %.2f on light" % (
                key, palette.DARK[key], cr)
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `$PY -m pytest $ABD/tests/test_glyphs.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'agent_board.render'`.

- [ ] **Step 3: Write the implementation**

Create `plugins/agent-board/agent_board/render/__init__.py` (empty) and `plugins/agent-board/agent_board/render/glyphs.py`:

```python
import unicodedata

GLYPH = {
    "ok":               "✓",   # v  check
    "warn":             "⚠",   # !  U+26A0 warning sign
    "bad":              "✕",   # x  multiplication x
    "live_job":         "⣿",   # *  braille full cell
    "needs_attention":  "⚑",   # !  black flag
    "blocked":          "⊘",   # #  circled division slash
    "worktree":         "▸",   # >  small right triangle
    "collision":        "‼",   # !! double exclamation
    "ahead":            "▴",   # +  small up triangle
    "behind":           "▾",   # -  small down triangle
    "dirty":            "▪",   # *  small black square
    "logo":             "⬢",   # #  black hexagon
    "next_action":      "⏵",   # >> black right pointer
    "ellipsis":         "…",
    "separator":        "·",
}

ASCII = {
    "ok": "v", "warn": "!", "bad": "x", "live_job": "*",
    "needs_attention": "!", "blocked": "#", "worktree": ">",
    "collision": "!!", "ahead": "+", "behind": "-", "dirty": "*",
    "logo": "#", "next_action": ">>", "ellipsis": "...", "separator": " | ",
}

# States that must be distinguishable at a glance. Uniqueness is asserted on the
# UNICODE table only -- single ASCII chars cannot be unique across 15 keys, and
# in ascii mode the surrounding text carries the meaning.
SEMANTIC = ("ok", "warn", "bad", "blocked", "collision", "needs_attention")

# Import-time guards so a future edit cannot regress alignment.
#
# The rule is "not W and not F", NOT "N or Na only". Measured facts that settle it:
#   * cw() counts only W and F as two cells, so those are the only classes that
#     can shift a card border.
#   * EVERY card frame character is class A -- U+2500 U+2502 U+256D U+256E U+2570
#     U+256F U+2501 all measure A. Banning class A in a 15-entry glyph table while
#     drawing ~120 class-A frame cells per card would be incoherent: if class A
#     were unsafe the frame would already be broken.
#   * Class A renders one cell in a Western locale and two only in a CJK context,
#     and a CJK locale auto-routes to the ASCII table anyway (LC_* ^(zh|ja|ko)).
# The N/Na form of this rule wrongly rejected `…` U+2026 and `·` U+00B7, both of
# which the spec's own board mockup uses throughout. `⛔` U+26D4 stays banned --
# it is class W and cw() measures it at 2, which was the original real bug.
# Each assertion carries a diagnostic. A violation fails at IMPORT, which is a
# collection error for the whole test file -- so the nicely-formatted messages in
# test_glyphs.py never run in the one scenario they were written for, and a bare
# AssertionError would name neither the key nor the codepoint.
_wide = [(k, c, unicodedata.east_asian_width(c))
         for k, g in GLYPH.items() for c in g
         if unicodedata.east_asian_width(c) in ("W", "F")]
assert not _wide, "double-width glyph(s) shift the card border: %s" % _wide

_vs16 = [k for k, g in GLYPH.items() if "\ufe0f" in g]
assert not _vs16, "VS16 makes a codepoint class A; found in: %s" % _vs16

_dupes = {}
for _k in SEMANTIC:
    _dupes.setdefault(GLYPH[_k], []).append(_k)
_collided = {g: ks for g, ks in _dupes.items() if len(ks) > 1}
assert not _collided, "semantic states share a glyph: %s" % _collided

assert set(ASCII) == set(GLYPH), (
    "ASCII/GLYPH key mismatch: only-GLYPH=%s only-ASCII=%s"
    % (sorted(set(GLYPH) - set(ASCII)), sorted(set(ASCII) - set(GLYPH))))


def table(ascii_mode):
    return ASCII if ascii_mode else GLYPH
```

Create `plugins/agent-board/agent_board/render/palette.py`:

```python
# <= 3 semantic hues. State is carried by GLYPH, never by hue alone: the
# greyscale relative luminance of ok (.544) and warn (.523) is near-identical,
# so a colour-blind or greyscale reader must still be able to tell them apart.

DARK = {
    "bg":     "#14111f",
    "ok":     "#3ddc97",
    "warn":   "#ffb000",
    "bad":    "#e8563f",
    "chrome": "#c8a2ff",
    "txt":    "#e8e3f5",
    "dim":    "#a79fc2",
    "faint":  "#8f86ad",   # raised from #7d759a, which measured CR 4.32 < 4.5
}

LIGHT = {
    "bg":     "#ffffff",
    "ok":     "#00805f",
    "warn":   "#9a6a00",
    "bad":    "#5e1500",
    "chrome": "#5b36c0",
    "txt":    "#14111f",
    "dim":    "#4a4458",
    "faint":  "#5c5570",
}


def _channel(value):
    c = value / 255.0
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def relative_luminance(hex_color):
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _channel(r) + 0.7152 * _channel(g) + 0.0722 * _channel(b)


def contrast_ratio(hex_a, hex_b):
    la, lb = relative_luminance(hex_a), relative_luminance(hex_b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `$PY -m pytest $ABD/tests/test_glyphs.py -v`
Expected: 10 passed. If a WCAG assertion fails, adjust the hex toward the background's opposite until it clears 4.5 — do **not** relax the threshold.

- [ ] **Step 5: Commit**

```bash
cd "$REPO"
git add plugins/agent-board/agent_board/render plugins/agent-board/tests/test_glyphs.py
git commit -m "feat(agent-board): alignment-safe glyph tables and WCAG-AA palettes"
```

---

## Task 11: Layout engine and the plain emitter

**Files:**
- Create: `plugins/agent-board/agent_board/render/layout.py`
- Create: `plugins/agent-board/agent_board/render/emit_plain.py`
- Test: `plugins/agent-board/tests/test_render.py`

**Interfaces:**
- Consumes: `glyphs.table`, `palette.DARK`.
- Produces: `layout.Span` (namedtuple `text`, `style`); `layout.cw(s) -> int`; `layout.clip(s, width, ell) -> str`; `layout.col_widths(width) -> list[int]`; `layout.render_board(board, width, *, ascii_mode=False, meta=None) -> list[list[Span]]`; `emit_plain.emit_plain(line, pal, color) -> str`; `emit_plain.strip_ansi(s) -> str`.

`board` is `{"columns": {name: [card, ...]}, "collisions": [...], "meta": {...}}`; each `card` is `{"id", "title", "goal", "next_action", "badges": [(glyph_key, text)], "worktrees": [str], "notes": [str]}`.

`render_board` is the **only** code that computes geometry. Emit backends colour spans and nothing else — a prototype that let `rich` recompute widths drifted at every width tested (§8.2).

- [ ] **Step 1: Write the failing tests**

Create `plugins/agent-board/tests/test_render.py`:

```python
import pytest

from agent_board.render import palette
from agent_board.render.emit_plain import emit_plain, strip_ansi
from agent_board.render.layout import Span, clip, col_widths, cw, render_board

WIDTHS = (80, 100, 120, 160, 200, 240)

BOARD = {
    "meta": {"project": "agenticCRE", "branch": "main", "head": "f361567",
             "fetched": "3d ago", "open": 5, "live_jobs": 2, "collisions": 3,
             "clock": "14:07", "derived_s": 0.71},
    "columns": {
        "ACTIVE": [
            {"id": "mhb-agent-demo", "title": "MHB 16 hpf agent-native demo",
             "goal": "4-step demo: pareto_rank + MasterReport 1.1 + fasta",
             "next_action": "rerun step 3 once job 35061 lands",
             "badges": [("live_job", "2 jobs: 1 RUNNING 1 PENDING")],
             "worktrees": ["mhb-agent-demo  +5 -12 *3   2h ago"],
             "notes": ["notochord-design . src/agenticcre/agent.py"]},
            {"id": "artifact-backfill", "title": "Backfill analysis/ artifacts",
             "goal": "promote figures + sequences from 6 worktrees",
             "next_action": "coordinate docs/manuscript",
             "badges": [], "worktrees": ["artifact-backfill  +7 -31 *0  19h ago"],
             "notes": []},
        ],
        "BLOCKED": [
            {"id": "manuscript-audit", "title": "Manuscript <-> code audit",
             "goal": "manuscript still describes the retired pre-SDK arch",
             "next_action": "blocked: needs artifact-backfill figure paths",
             "badges": [("blocked", "blocked_by artifact-backfill")],
             "worktrees": ["manuscript-drafts  +2 -86 *1   6d ago"], "notes": []},
        ],
        "DONE": [
            {"id": "ui-redesign", "title": "terminal UI violet theme",
             "goal": None, "next_action": None, "badges": [],
             "worktrees": [], "notes": []},
        ],
    },
    "collisions": [
        {"a": "artifact-backfill", "b": "manuscript-audit",
         "files": ["docs/manuscript/fig1.md"], "severity": "HIGH"},
    ],
}


def test_cw_counts_wide_characters_as_two():
    assert cw("abc") == 3
    assert cw("你好") == 4          # CJK, class W
    assert cw("✓") == 1                # our glyphs are class N


def test_clip_never_exceeds_the_budget():
    assert cw(clip("a" * 50, 10, "…")) <= 10
    assert clip("abc", 10, "…") == "abc"


def test_clip_uses_the_supplied_ellipsis_only():
    out = clip("a" * 50, 10, "...")
    assert out.endswith("...") and all(ord(c) < 128 for c in out)


@pytest.mark.parametrize("width", WIDTHS)
def test_col_widths_exactly_fill_the_terminal(width):
    cols = col_widths(width)
    assert sum(cols) + 2 * (len(cols) - 1) == width, cols


@pytest.mark.parametrize("width", WIDTHS)
def test_col_widths_differ_by_at_most_one(width):
    cols = col_widths(width)
    assert max(cols) - min(cols) <= 1, "remainder must be distributed, not dropped"


def test_col_widths_is_one_column_at_eighty():
    assert col_widths(80) == [80]


@pytest.mark.parametrize("width", WIDTHS)
@pytest.mark.parametrize("ascii_mode", (False, True))
def test_no_rendered_line_exceeds_the_target_width(width, ascii_mode):
    lines = render_board(BOARD, width, ascii_mode=ascii_mode)
    for line in lines:
        text = emit_plain(line, palette.DARK, color=False)
        assert cw(text) <= width, "overflow at width=%d: %r (%d)" % (
            width, text, cw(text))


@pytest.mark.parametrize("width", WIDTHS)
def test_max_line_width_equals_the_target(width):
    lines = render_board(BOARD, width)
    widest = max(cw(emit_plain(l, palette.DARK, color=False)) for l in lines)
    assert widest == width, "expected exactly %d, got %d" % (width, widest)


@pytest.mark.parametrize("width", WIDTHS)
def test_ascii_mode_output_is_pure_ascii(width):
    lines = render_board(BOARD, width, ascii_mode=True)
    text = "\n".join(emit_plain(l, palette.DARK, color=False) for l in lines)
    bad = [c for c in text if ord(c) >= 128]
    assert not bad, "non-ascii in --ascii output: %r" % sorted(set(bad))


@pytest.mark.parametrize("width", WIDTHS)
@pytest.mark.parametrize("ascii_mode", (False, True))
def test_long_metadata_never_overflows_the_header(width, ascii_mode):
    """The header clipped only its LEFT segment and appended the right one
    unclipped. Measured pre-fix with this repo's own names: width 80 -> 107 cells,
    width 120 -> 133. The shipped fixture hid it because its strings are short."""
    board = copy.deepcopy(BOARD)
    board["meta"].update({
        "project": "claude-plugins-agent-board-m1",
        "branch": "feature/notochord-temporal-daniocell-integration",
        "head": "d5ad8ce12", "open": 12, "collisions": 11, "live_jobs": 4})
    for line in render_board(board, width, ascii_mode=ascii_mode):
        text = emit_plain(line, palette.DARK, color=False)
        assert cw(text) <= width, "overflow %d > %d: %r" % (cw(text), width, text)


@pytest.mark.parametrize("width", [0, 1, 10, 20, 30, 40, 49, 50, 51])
def test_narrow_widths_are_clamped_not_broken(width):
    """Below MIN_WIDTH the card frame cannot fit at all -- measured max line 44 at
    width 40 and 41 at width 20. Clamping renders wider than asked (a visible
    wrap); a broken frame is worse."""
    lines = render_board(BOARD, width)
    target = max(width, MIN_WIDTH)
    widths = [cw(emit_plain(l, palette.DARK, color=False)) for l in lines]
    assert max(widths) == target, "max %d != clamped target %d" % (max(widths), target)


def test_a_long_column_name_does_not_overflow_its_lane():
    board = {"meta": dict(BOARD["meta"]),
             "columns": {"ACTIVE": [dict(BOARD["columns"]["ACTIVE"][0])]},
             "collisions": []}
    line = _lane("A" * 200, 9999, 80, False)
    assert cw(emit_plain(line, palette.DARK, color=False)) <= 80


def test_no_trailing_whitespace_on_any_line():
    for line in render_board(BOARD, 120):
        text = emit_plain(line, palette.DARK, color=False)
        assert text == text.rstrip(), repr(text)


def test_every_column_with_cards_appears():
    text = "\n".join(emit_plain(l, palette.DARK, color=False)
                     for l in render_board(BOARD, 120))
    for name in ("ACTIVE", "BLOCKED", "DONE"):
        assert name in text
    assert "IN REVIEW" not in text, "empty columns must not render a lane"


def test_collisions_panel_renders():
    text = "\n".join(emit_plain(l, palette.DARK, color=False)
                     for l in render_board(BOARD, 120))
    assert "docs/manuscript/fig1.md" in text


def test_done_collapses_to_a_single_line():
    lines = render_board(BOARD, 120)
    texts = [emit_plain(l, palette.DARK, color=False) for l in lines]
    idx = [i for i, t in enumerate(texts) if "DONE" in t][0]
    after = [t for t in texts[idx + 1:] if t.strip()]
    assert "ui-redesign" in after[0]
    assert not any("╭" in t or "+-" in t for t in after[:2]), \
        "DONE threads must not render full cards"


def test_emit_plain_with_color_emits_ansi_that_strips_back_to_the_same_text():
    line = [Span("hello", "ok"), Span(" world", None)]
    plain = emit_plain(line, palette.DARK, color=False)
    colored = emit_plain(line, palette.DARK, color=True)
    assert plain == "hello world"
    assert "\x1b[" in colored
    assert strip_ansi(colored) == plain
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `$PY -m pytest $ABD/tests/test_render.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'agent_board.render.layout'`.

- [ ] **Step 3: Write the implementation**

Create `plugins/agent-board/agent_board/render/layout.py`:

```python
import collections
import unicodedata

from agent_board.render.glyphs import table as glyph_table

Span = collections.namedtuple("Span", "text style")

GUT = 2

# Below this the card frame's fixed characters (rounded corners, rules, padding)
# cannot fit, and every line overflows no matter how content is clipped. Measured
# on a trivial one-card board: width 40 -> max line 44, width 30 -> 44, width 20
# -> 41. 50 is the first width that fits. Rendering wider than asked is a visible
# wrap; a broken frame is worse, so clamp and say so.
MIN_WIDTH = 50
CARD_W_PREF = 58

COLUMN_ORDER = ("ACTIVE", "IN REVIEW", "BLOCKED", "PARKED", "DONE")


def cw(s):
    """Display width. Class W and F occupy two cells."""
    return sum(2 if unicodedata.east_asian_width(c) in ("W", "F") else 1 for c in s)


def clip(s, width, ell):
    s = s or ""
    if cw(s) <= width:
        return s
    budget = width - cw(ell)
    if budget <= 0:
        return ell[:width]
    out, used = [], 0
    for ch in s:
        w = cw(ch)
        if used + w > budget:
            break
        out.append(ch)
        used += w
    return "".join(out) + ell


def pad(s, width):
    return s + " " * max(0, width - cw(s))


def col_widths(width):
    ncols = max(1, (width + GUT) // (CARD_W_PREF + GUT))
    avail = width - GUT * (ncols - 1)
    cardw = avail // ncols
    rem = avail - cardw * ncols
    return [cardw + (1 if i < rem else 0) for i in range(ncols)]


def _card_lines(card, width, g, ascii_mode):
    """A card is a box of exactly `width` display cells, `n` lines tall.

    Branch on the explicit ascii_mode flag, never on a glyph's value -- an
    earlier version inferred the mode from `g["ok"] != "v"`, which silently
    breaks the moment a glyph is retuned.
    """
    tl, tr, bl, br, h, v = ("+", "+", "+", "+", "-", "|") if ascii_mode \
        else ("╭", "╮", "╰", "╯", "─", "│")
    inner = width - 2
    badge = " ".join(g[k] for k, _ in card.get("badges") or [])
    title_bar = "%s%s %s " % (tl, h, clip(card["id"], inner - 6 - cw(badge), g["ellipsis"]))
    tail = (" %s %s%s" % (badge, h, tr)) if badge else ("%s%s" % (h, tr))
    fill = max(0, width - cw(title_bar) - cw(tail))
    lines = [[Span(title_bar + h * fill + tail, "chrome")]]

    def row(text, style):
        body = clip(text, inner - 2, g["ellipsis"])
        return [Span(v, "chrome"), Span(" " + pad(body, inner - 1), style),
                Span(v, "chrome")]

    lines.append(row(card.get("title") or "", "txt"))
    if card.get("goal"):
        lines.append(row("  " + card["goal"], "dim"))
    if card.get("next_action"):
        lines.append(row("%s %s" % (g["next_action"], card["next_action"]), "txt"))
    for wt in card.get("worktrees") or []:
        lines.append(row("%s %s" % (g["worktree"], wt), "dim"))
    for key, text in card.get("badges") or []:
        lines.append(row("%s %s" % (g[key], text), "warn" if key != "ok" else "ok"))
    for note in card.get("notes") or []:
        lines.append(row("%s %s" % (g["collision"], note), "bad"))
    lines.append([Span(bl + h * (width - 2) + br, "chrome")])
    return lines


def _join_row(cards_lines, widths):
    height = max(len(c) for c in cards_lines)
    out = []
    for i in range(height):
        spans = []
        for idx, cl in enumerate(cards_lines):
            if idx:
                spans.append(Span(" " * GUT, None))
            if i < len(cl):
                spans.extend(cl[i])
            else:
                spans.append(Span(" " * widths[idx], None))
        out.append(_rstrip(spans))
    return out


def _rstrip(spans):
    while spans:
        text = spans[-1].text.rstrip()
        if text:
            spans[-1] = Span(text, spans[-1].style)
            break
        spans.pop()
    return spans


def render_board(board, width, *, ascii_mode=False, meta=None):
    """The ONLY place geometry is computed. Returns a list of lines, each a list
    of Spans. Emit backends colour spans and must never re-derive widths.

    ascii_mode and meta are keyword-only (spec 8.2) so a positional call site
    cannot silently swap them.
    """
    g = glyph_table(ascii_mode)
    width = max(width, MIN_WIDTH)                # see MIN_WIDTH
    m = dict(board.get("meta") or {})
    m.update(meta or {})
    lines = []

    sep = g["separator"]
    left = "%s %s %s %s %s %s@%s" % (g["logo"], "agent-board", sep,
                                     m.get("project", "?"), sep,
                                     m.get("branch", "?"), m.get("head", "?"))
    right = "%d open %s %s%d %s %s%d %s %s" % (
        m.get("open", 0), sep, g["live_job"], m.get("live_jobs", 0), sep,
        g["collision"], m.get("collisions", 0), sep, m.get("clock", ""))
    # Reserve space for `right` BEFORE clipping `left`, and clip `right` too.
    # The original clipped only `left` (against the FULL width) and appended
    # `right` unclipped, so any realistic metadata overflowed: with project
    # "claude-plugins-agent-board-m1" and branch
    # "feature/notochord-temporal-daniocell-integration", width 80 rendered a
    # 107-cell header -- 27 over -- and 120 rendered 133. The shipped fixture hid
    # it only because its strings are short.
    right = clip(right, max(0, width - 1), g["ellipsis"])
    left = clip(left, max(0, width - cw(right) - 1), g["ellipsis"])
    gapw = width - cw(left) - cw(right)          # >= 1 by construction
    lines.append([Span(left, "chrome"),
                  Span(" " * gapw, None), Span(right, "dim")])
    hline = "─" if not ascii_mode else "-"
    lines.append([Span(hline * width, "chrome")])

    widths = col_widths(width)
    for name in COLUMN_ORDER:
        cards = (board.get("columns") or {}).get(name) or []
        if not cards:
            continue
        lines.append(_lane(name, len(cards), width, ascii_mode))
        if name == "DONE":
            for card in cards:
                text = "  %s %s %s %s" % (g["ok"], card["id"], sep,
                                          card.get("title") or "")
                lines.append([Span(clip(text, width, g["ellipsis"]), "faint")])
            continue
        for start in range(0, len(cards), len(widths)):
            chunk = cards[start:start + len(widths)]
            cl = [_card_lines(c, widths[i], g, ascii_mode)
                  for i, c in enumerate(chunk)]
            lines.extend(_join_row(cl, widths[:len(chunk)]))

    cols = board.get("collisions") or []
    if cols:
        lines.append([Span(hline * width, "chrome")])
        for c in cols:
            text = "  %s %s %s %s %s %s" % (
                g["collision"], c["severity"], sep, c["a"], sep, c["b"])
            lines.append([Span(clip(text, width, g["ellipsis"]), "bad")])
            for f in c.get("files") or []:
                lines.append([Span(clip("      " + f, width, g["ellipsis"]), "dim")])
    return [_rstrip(list(l)) for l in lines]


def _lane(name, count, width, ascii_mode):
    """The head must be CLIPPED, not merely have its fill clamped to zero: a long
    column name or count could otherwise push the lane line past the target."""
    g = glyph_table(ascii_mode)
    bar = "━" if not ascii_mode else "="
    head = clip("%s %s (%d) " % (bar * 2, name, count), width, g["ellipsis"])
    return [Span(head + bar * max(0, width - cw(head)), "chrome")]
```

Create `plugins/agent-board/agent_board/render/emit_plain.py`:

```python
import re

_ANSI = re.compile(r"\x1b\[[0-9;]*m")


def _fg(hex_color):
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return "\x1b[38;2;%d;%d;%dm" % (r, g, b)


def emit_plain(line, pal, color):
    """Colour spans. NEVER compute or adjust geometry here."""
    out = []
    for span in line:
        if color and span.style and span.style in pal:
            out.append(_fg(pal[span.style]) + span.text + "\x1b[0m")
        else:
            out.append(span.text)
    return "".join(out)


def strip_ansi(s):
    return _ANSI.sub("", s)
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `$PY -m pytest $ABD/tests/test_render.py -v`
Expected: all passed. `test_max_line_width_equals_the_target` is the strictest — the header line is what guarantees exact-width, so if it fails, check `gapw`.

- [ ] **Step 5: Commit**

```bash
cd "$REPO"
git add plugins/agent-board/agent_board/render/layout.py \
        plugins/agent-board/agent_board/render/emit_plain.py \
        plugins/agent-board/tests/test_render.py
git commit -m "feat(agent-board): single-source layout engine and plain ANSI emitter"
```

---

## Task 12: Wire up `abd board`

**Files:**
- Create: `plugins/agent-board/agent_board/board.py`
- Modify: `plugins/agent-board/agent_board/cli.py`
- Test: `plugins/agent-board/tests/test_board_cli.py`

**Interfaces:**
- Consumes: everything above.
- Produces: `board.build_board(threads_dir, repo, cfg) -> dict`; `board.derive_thread(t, rows, wt_index, cfg) -> dict`; `cli.resolve_color(args_color) -> bool`; `cli.resolve_width(arg_width) -> int`.

- [ ] **Step 1: Write the failing tests**

Create `plugins/agent-board/tests/test_board_cli.py`:

```python
import json
import os
import subprocess
import sys

import pytest

from agent_board import board, cli, model
from tests.conftest import commit, git


def test_resolve_color_no_color_is_presence_based(monkeypatch):
    monkeypatch.setenv("NO_COLOR", "")          # empty but PRESENT -> disable
    assert cli.resolve_color(None) is False


def test_resolve_color_clicolor_force(monkeypatch):
    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.setenv("CLICOLOR_FORCE", "1")
    assert cli.resolve_color(None) is True


def test_resolve_color_clicolor_force_zero_is_not_force(monkeypatch):
    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.setenv("CLICOLOR_FORCE", "0")
    assert cli.resolve_color(None) is False      # falls through to isatty (False here)


def test_explicit_flag_overrides_env(monkeypatch):
    monkeypatch.setenv("NO_COLOR", "1")
    assert cli.resolve_color(True) is True


def test_resolve_width_explicit_wins(monkeypatch):
    assert cli.resolve_width(150) == 150


def test_resolve_width_clamps_to_100_when_not_a_tty(monkeypatch):
    monkeypatch.delenv("COLUMNS", raising=False)
    assert cli.resolve_width(None) == 100


def test_build_board_puts_a_fresh_thread_in_active(repo_with_worktrees, tmp_path):
    main, wts = repo_with_worktrees
    tdir = str(tmp_path / "tb")
    os.makedirs(os.path.join(tdir, "threads"))
    model.new_thread(tdir, "Fresh Effort",
                     worktrees=[{"path": str(wts[0]), "branch": None, "added_at": None}])
    b = board.build_board(tdir, str(main), None)
    assert [c["id"] for c in b["columns"]["ACTIVE"]] == ["fresh-effort"]


def test_build_board_puts_a_done_thread_in_done(repo_with_worktrees, tmp_path):
    main, wts = repo_with_worktrees
    tdir = str(tmp_path / "tb")
    os.makedirs(os.path.join(tdir, "threads"))
    model.new_thread(tdir, "Finished")
    model.mutate(tdir, "finished", {"done": True}, actor="cli")
    b = board.build_board(tdir, str(main), None)
    assert [c["id"] for c in b["columns"]["DONE"]] == ["finished"]


def test_build_board_marks_a_missing_worktree(repo_with_worktrees, tmp_path):
    main, _ = repo_with_worktrees
    tdir = str(tmp_path / "tb")
    os.makedirs(os.path.join(tdir, "threads"))
    model.new_thread(tdir, "Gone",
                     worktrees=[{"path": "/nonexistent/path",
                                 "branch": None, "added_at": None}])
    b = board.build_board(tdir, str(main), None)
    card = (b["columns"]["ACTIVE"] + b["columns"]["PARKED"])[0]
    assert any("missing" in n for n in card["notes"]), card


def test_build_board_survives_a_corrupt_thread(repo_with_worktrees, tmp_path):
    main, _ = repo_with_worktrees
    tdir = str(tmp_path / "tb")
    os.makedirs(os.path.join(tdir, "threads", "broken"))
    with open(os.path.join(tdir, "threads", "broken", "thread.json"), "w") as fh:
        fh.write("{not json")
    model.new_thread(tdir, "Good")
    b = board.build_board(tdir, str(main), None)
    ids = [c["id"] for cards in b["columns"].values() for c in cards]
    assert "good" in ids and "broken" in ids


def test_board_json_output_is_machine_readable(repo_with_worktrees, tmp_path, capsys):
    main, wts = repo_with_worktrees
    tdir = str(tmp_path / "tb")
    os.makedirs(os.path.join(tdir, "threads"))
    model.new_thread(tdir, "Effort One")
    rc = cli.main(["board", "--json", "--root", str(main), "--store", tdir])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert "columns" in payload and "meta" in payload


def test_board_renders_without_a_tty(repo_with_worktrees, tmp_path, capsys):
    main, _ = repo_with_worktrees
    tdir = str(tmp_path / "tb")
    os.makedirs(os.path.join(tdir, "threads"))
    model.new_thread(tdir, "Effort One", goal="a goal")
    assert cli.main(["board", "--root", str(main), "--store", tdir]) == 0
    out = capsys.readouterr().out
    assert "effort-one" in out and "ACTIVE" in out


def test_board_with_no_threads_prints_a_hint(repo_with_worktrees, tmp_path, capsys):
    main, _ = repo_with_worktrees
    tdir = str(tmp_path / "tb")
    os.makedirs(os.path.join(tdir, "threads"))
    assert cli.main(["board", "--root", str(main), "--store", tdir]) == 0
    assert "no threads yet" in capsys.readouterr().out.lower()


def test_sigpipe_under_head_exits_141(repo_with_worktrees, tmp_path):
    """`abd board --width 240 | head -1` must exit 141, not traceback.

    The board MUST be large enough to fill the pipe buffer, or nothing happens at
    all: with a single-thread fixture this test passed even with the handler
    deleted. 400 threads at width 240 clears 64 KB -- 200 measured only ~36.9k
    CHARACTERS, and the guard below counts characters because `text=True`.

    WHAT THIS TEST PROVES, precisely: that rc is 141 and no traceback reaches
    stderr. It does NOT prove the `except BrokenPipeError` branch runs -- on
    POSIX that branch is unreachable, because SIG_DFL lets the OS kill the
    process first (measured: handler never ran, rc still 141). No POSIX test can
    discriminate that handler's presence; do not add one believing it can.
    """
    main, _ = repo_with_worktrees
    tdir = str(tmp_path / "tb")
    os.makedirs(os.path.join(tdir, "threads"))
    for i in range(400):        # 200 measured only ~36.9k chars -- see docstring
        model.new_thread(tdir, "Effort number %d with a deliberately long title" % i)
    env = dict(os.environ, PYTHONPATH=os.path.dirname(
        os.path.dirname(os.path.abspath(cli.__file__))))
    size = subprocess.run(
        [sys.executable, "-m", "agent_board", "board", "--width", "240",
         "--root", str(main), "--store", tdir],
        capture_output=True, text=True, env=env)
    assert len(size.stdout) > 65536, (
        "board is only %d bytes; too small to trigger SIGPIPE, so this test "
        "would pass with no handler at all" % len(size.stdout))
    proc = subprocess.run(
        "set -o pipefail; %s -m agent_board board --width 240 --root %s "
        "--store %s | head -1" % (sys.executable, str(main), tdir),
        shell=True, capture_output=True, text=True, env=env,
        executable="/bin/bash")
    assert "Traceback" not in proc.stderr, proc.stderr
    assert proc.returncode == 141, "expected 141, got %d" % proc.returncode


def test_column_filter_does_not_claim_the_store_is_empty(
        repo_with_worktrees, tmp_path, capsys):
    """`--column DONE` on a board holding an ACTIVE thread printed "no threads
    yet", telling the user to create a thread they already have."""
    main, _ = repo_with_worktrees
    tdir = str(tmp_path / "tb")
    os.makedirs(os.path.join(tdir, "threads"))
    model.new_thread(tdir, "Effort One")
    assert cli.main(["board", "--column", "DONE", "--root", str(main),
                     "--store", tdir]) == 0
    out = capsys.readouterr().out
    assert "no threads yet" not in out, out
    assert "DONE" in out


def test_an_unknown_column_is_rejected(repo_with_worktrees, tmp_path, capsys):
    main, _ = repo_with_worktrees
    tdir = str(tmp_path / "tb")
    os.makedirs(os.path.join(tdir, "threads"))
    model.new_thread(tdir, "Effort One")
    assert cli.main(["board", "--column", "FOO", "--root", str(main),
                     "--store", tdir]) == 2
    assert "unknown column" in capsys.readouterr().err


def test_a_prunable_worktree_degrades_one_field(repo_with_worktrees, tmp_path):
    """The existing prunable fixture rmtree's the directory, so os.path.isdir is
    False and the FIRST branch fires -- the `prunable` check was never reached.
    Corrupt the inner .git pointer instead, leaving the directory in place."""
    main, wts = repo_with_worktrees
    wt = wts[0]
    # REMOVE the .git pointer, do not overwrite it: measured against real
    # `git worktree list --porcelain`, overwriting leaves the admin-side pointer's
    # target intact, so git never reports `prunable`. Only removal does.
    os.remove(os.path.join(str(wt), ".git"))
    tdir = str(tmp_path / "tb")
    os.makedirs(os.path.join(tdir, "threads"))
    model.new_thread(tdir, "Pruned", worktrees=[
        {"path": str(wt), "branch": None, "added_at": None}])
    b = board.build_board(tdir, str(main), None)
    cards = [c for cards in b["columns"].values() for c in cards]
    assert cards, "the board must still render"
    assert any("missing" in n or "prunable" in n
               for c in cards for n in c["notes"]), cards[0]["notes"]
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `$PY -m pytest $ABD/tests/test_board_cli.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'agent_board.board'`.

- [ ] **Step 3: Write the implementation**

Create `plugins/agent-board/agent_board/board.py`:

```python
import os
import time

from agent_board import model
from agent_board.config import DEFAULTS, load_config
from agent_board.derive import columns as coldef
from agent_board.derive import git_
from agent_board.render.layout import COLUMN_ORDER


def _age_days(committed_at):
    if not committed_at:
        return None
    return max(0.0, (time.time() - committed_at) / 86400.0)


def _rel(committed_at):
    age = _age_days(committed_at)
    if age is None:
        return "never"
    if age < 1 / 24.0:
        return "%dm ago" % max(1, int(age * 1440))
    if age < 1:
        return "%dh ago" % int(age * 24)
    return "%dd ago" % int(age)


def derive_thread(t, rows, wt_index, cfg):
    """Recompute every display field. Nothing here is ever persisted."""
    d = {"has_open_nondraft_pr": False, "pr": None, "live_jobs": [],
         "dirty": 0, "ahead": 0, "behind": 0, "age_days": None,
         "missing_worktree": False, "lock_stale": False, "high_collision": False}
    wt_lines, notes = [], []
    newest = None
    for entry in t.get("worktrees") or []:
        path = entry.get("path")
        if not path:
            continue
        if not os.path.isdir(path):
            d["missing_worktree"] = True
            notes.append("missing worktree %s" % os.path.basename(path.rstrip("/")))
            continue
        meta = wt_index.get(os.path.realpath(path)) or {}
        if meta.get("prunable"):
            d["missing_worktree"] = True
            notes.append("prunable worktree %s" % os.path.basename(path.rstrip("/")))
            continue
        branch = meta.get("branch")
        row = rows.get(branch) if branch else None
        status = git_.status_v2(path)
        dirty = len(status["dirty"])
        d["dirty"] += dirty
        ahead = (row or {}).get("ahead")
        behind = (row or {}).get("behind")
        d["ahead"] += ahead or 0
        d["behind"] += behind or 0
        committed_at = (row or {}).get("committed_at")
        if committed_at and (newest is None or committed_at > newest):
            newest = committed_at
        wt_lines.append("%s  +%s -%s *%d  %s" % (
            branch or "(detached)",
            "?" if ahead is None else ahead,
            "?" if behind is None else behind,
            dirty, _rel(committed_at)))
    d["age_days"] = _age_days(newest)
    return d, wt_lines, notes


def build_board(threads_dir, repo, cfg=None):
    cfg = cfg or load_config(repo)
    thresholds = cfg.get("thresholds") or DEFAULTS["thresholds"]
    threads = model.load_all(threads_dir)

    base = git_.default_branch(repo, (cfg.get("project") or {}).get("default_branch"),
                               (cfg.get("forge") or {}).get("remote") or "origin")
    rows = git_.branch_rows(repo, base) if base else {}
    wt_index = {}
    for row in git_.list_worktrees(repo):
        if row.get("bare"):
            continue
        wt_index[os.path.realpath(row["worktree"])] = row

    out = {name: [] for name in COLUMN_ORDER}
    for tid in sorted(threads):
        t = threads[tid]
        d, wt_lines, notes = derive_thread(t, rows, wt_index, cfg)
        col = coldef.column(t, threads, d, thresholds)
        reasons = coldef.needs_attention(t, threads, d)
        badges = []
        if reasons:
            badges.append(("needs_attention", ", ".join(sorted(set(reasons)))))
        if t["_status"] != "ok":
            notes = notes + ["%s: %s" % (t["_status"],
                                         "; ".join(t.get("_problems") or []))]
        out[col].append({
            "id": tid,
            "title": t.get("title") or tid,
            "goal": t.get("goal"),
            "next_action": t.get("next_action"),
            "badges": badges,
            "worktrees": wt_lines,
            "notes": notes,
        })

    return {
        "meta": {"project": os.path.basename(os.path.abspath(repo)),
                 "branch": base or "?",
                 "head": (git_._git(repo, "rev-parse", "--short", "HEAD") or "?").strip(),
                 "open": sum(len(v) for k, v in out.items() if k != "DONE"),
                 # jobs and collisions land in M2; M1 renders the zero state so
                 # the header layout is already exercised at final width.
                 "live_jobs": 0, "collisions": 0,
                 "clock": time.strftime("%H:%M", time.localtime())},
        "columns": out,
        "collisions": [],
    }
```

Extend `cli.py`:

```python
def resolve_color(flag):
    if flag is not None:
        return bool(flag)
    if os.environ.get("NO_COLOR") is not None:      # PRESENCE, not truthiness
        return False
    if os.environ.get("CLICOLOR_FORCE") not in (None, "0"):
        return True
    return sys.stdout.isatty()


def resolve_width(arg):
    import shutil
    if arg:
        return int(arg)
    size = shutil.get_terminal_size((120, 40))
    if not sys.stdout.isatty():
        return 100          # documented clamp: the fallback is echoed back, not detected
    return size.columns


def _cmd_board(argv):
    import argparse
    import json as _json
    import signal

    from agent_board import anchor, board as boardmod
    from agent_board.render import palette
    from agent_board.render.emit_plain import emit_plain
    from agent_board.render.layout import COLUMN_ORDER, render_board

    # SIG_DFL makes the OS kill us on a closed pipe, so `abd board | head -1`
    # exits 141 (128 + SIGPIPE) instead of dumping a BrokenPipeError traceback.
    #
    # CONSEQUENCE, measured: because the process dies by signal, CPython never
    # raises BrokenPipeError here, so the `except BrokenPipeError` below is
    # UNREACHABLE on every platform this plan supports (Linux, macOS, WSL).
    # Verified by deleting the handler entirely -- rc stayed 141 and the handler
    # never ran. It is kept only because it becomes live where SIGPIPE does not
    # exist (Windows, unsupported in v1). Do NOT write a test that claims to
    # exercise it on POSIX: no such test can discriminate its presence.
    if hasattr(signal, "SIGPIPE"):
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)

    ap = argparse.ArgumentParser(prog="abd board")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--width", type=int)
    ap.add_argument("--ascii", action="store_true")
    ap.add_argument("--color", dest="color", action="store_true", default=None)
    ap.add_argument("--no-color", dest="color", action="store_false")
    ap.add_argument("--column")
    ap.add_argument("--root")
    ap.add_argument("--store")
    args = ap.parse_args(argv)

    repo = args.root or os.getcwd()
    threads_dir = args.store or anchor.resolve_threads_dir(repo)
    if not threads_dir:
        sys.stderr.write("abd: not in a git repository; set ABD_THREADS_DIR\n")
        return 2

    data = boardmod.build_board(threads_dir, repo, None)
    # Decide emptiness against the UNFILTERED board. Checking after the filter
    # cannot tell "no threads at all" from "this lane is empty right now", so
    # `--column DONE` on a board with an ACTIVE thread printed "no threads yet",
    # which is actively wrong advice.
    store_is_empty = not any(data["columns"].values())
    if args.column:
        if args.column not in COLUMN_ORDER:
            sys.stderr.write("abd: unknown column %r (known: %s)\n"
                             % (args.column, ", ".join(COLUMN_ORDER)))
            return 2
        data["columns"] = {k: v for k, v in data["columns"].items()
                           if k == args.column}
    if args.json:
        sys.stdout.write(_json.dumps(data, indent=2, sort_keys=True) + "\n")
        return 0
    if store_is_empty:
        sys.stdout.write(
            "no threads yet - open one with: abd thread new --title \"...\"\n")
        return 0
    if not any(data["columns"].values()):
        sys.stdout.write("no threads in %s\n" % args.column)
        return 0

    ascii_mode = args.ascii or (os.environ.get("ABD_ASCII") == "1")
    width = resolve_width(args.width)
    color = resolve_color(args.color)
    try:
        for line in render_board(data, width, ascii_mode=ascii_mode):
            sys.stdout.write(emit_plain(line, palette.DARK, color) + "\n")
    except BrokenPipeError:
        return 141
    return 0
```

and register in `main()`:

```python
    if cmd == "board":
        return _cmd_board(argv[1:])
```

- [ ] **Step 4: Run the whole suite**

Run:
```bash
$PY -m pytest $ABD/tests -v
sh $ABD/tests/test_launcher.sh
# real board against a throwaway repo with two worktrees
D=$(mktemp -d) && git init -q -b trunk $D/main && git -C $D/main commit -q --allow-empty -m init
git -C $D/main worktree add -q -b feat $D/feat
(cd $D/main && ABD_PYTHON=$PY $ABD/bin/abd thread new --title "First Effort" \
   --goal "prove the board renders" --worktree $D/feat)
(cd $D/main && ABD_PYTHON=$PY $ABD/bin/abd thread set first-effort --next-action "ship it")
(cd $D/main && ABD_PYTHON=$PY $ABD/bin/abd board --width 120)
```
Expected: full suite green; the last command prints a header, an `ACTIVE (1)` lane, and one card showing `first-effort`, the goal, `⏵ ship it`, and a `▸ feat +0 -0 *0` worktree line.

- [ ] **Step 5: Commit**

```bash
cd "$REPO"
git add plugins/agent-board/agent_board/board.py plugins/agent-board/agent_board/cli.py \
        plugins/agent-board/tests/test_board_cli.py
git diff --cached --name-only
git commit -m "feat(agent-board): abd board -- derive, render, colour and width resolution"
```

---

## Milestones after M1

M1 ends with a board you can look at. These get their own plans, written after M1 lands so they can be checked against real code rather than guessed. Each is independently shippable.

**M2 — collisions and remote signals.** `derive/collide.py` (the §6.1 algorithm: repo-global phase, per-worktree `ThreadPoolExecutor(scan.workers=8)`, rollup, ubiquity valve at `demote_at = max(4, len(considered)//2 + 1)`, pairwise, the 7-row first-match severity table); `build_ignore_matcher` with the blocking `assert build_ignore_matcher([])("any/path.py") is False` regression test for the `re.compile("").match` truthiness bug; `derive/forge.py` (`gh pr list` with a 300 s TTL cache and the four distinct-stderr degradations); `derive/jobs.py` (`squeue -u <user> -h -o '%i|%j|%T|%M|%P|%Z'` — format string, never `--json`; `job_name_prefix` attribution primary, longest-prefix WorkDir fallback); wire `has_open_nondraft_pr`, `live_jobs` and `high_collision` into the already-written column and badge rules.

**M3 — freshness and sharing.** `hooks/hooks.json` + `hookimpl.py` (SessionStart injecting `additionalContext` under a <150 ms p95 CI-enforced budget, no subprocess, collisions read from `cache/collisions.json`; SessionEnd `async: true` appending one event); `abd install-hooks --scope local` writing to `settings.local.json` and `info/exclude` (never `.gitignore`); **the SDK launcher line from §7.1** — `plugins=[{"type":"local","path": ...}]`, since a marketplace install alone does not reach SDK sessions; `skills/agent-board/SKILL.md` (§9, one mandatory write per session, explicit Step 0 Bash block, never the `` !`cmd` `` pre-fetch pattern which dies on RHEL8 with `pivot_root: Invalid argument`); `abd doctor`; `render/emit_rich.py` behind `try/except ImportError` with the day-one byte-equality test `emit_plain == strip_ansi(emit_rich)` at 4 widths × ascii on/off; `render/html.py` (self-contained, 0 `<script>`/`on*=`/`src=`/`<link>`/`@import`, `href` to PRs **permitted**, inline-SVG `blocked_by` DAG); `abd export`/`import`.

---

## Self-Review

**Spec coverage.** M1 covers §2.1–2.5 (T1–T3), §3.1–3.4 (T6, T9), §4.1–4.6 (T3–T7), §5 rule-zero and signals G1–G3/P1–P3 (T8), §8.1–8.3 plain path (T10–T12), §10 rows reachable without forge/jobs/hooks (T4–T6, T8, T12), §11.1 fixtures 1–6 and 10 (T3, T8). Deferred with explicit owners: §6 collisions, §5.1 G4/G4b/P4, §5.2 jobs → **M2**; §7 hooks, §9 skill, §8.4 HTML, rich backend, §5.4 forge degradations → **M3**. Fixtures 8 (submodule), 9 (nested worktree) and 11 (14-file corruption corpus) are partially exercised in T3/T6 and completed in M2/M3 where the code that needs them lands.

**Known gaps I am flagging rather than hiding.** (1) `git_.status_v2`'s rename branch is format-derived — no live worktree has a staged rename, so T8 does not cover it; M2 must add fixture 10 as a blocking test before collisions rely on the dirty set. (2) `col_widths` is verified at six widths, not exhaustively. (3) M1 has no `--watch`; it is one-shot print-and-exit, which is what §8.2 prescribes by default.

**Type consistency.** `_git`/`list_worktrees`/`branch_rows`/`status_v2`/`merge_base`/`changed_files` signatures match §5.1 and are consumed with those exact names in `board.py`. `render_board(board, width, *, ascii_mode, meta)` and `emit_plain(line, pal, color)` match §8.2 verbatim. `acquire_thread_lock` returns `Lock|None` (never a tuple) everywhere. `column(t, threads, derived, thresholds)` is called with that argument order in `board.py`. `append_event(threads_dir, tid, record)` is stubbed in T6 and replaced in T7 Step 3 — **that deletion is an explicit step, not an assumption**.

---

Plan complete and saved to `docs/superpowers/plans/2026-07-28-agent-board-m1.md`. Two execution options:

**1. Subagent-Driven (recommended)** — I dispatch a fresh subagent per task, review between tasks, fast iteration.

**2. Inline Execution** — Execute tasks in this session using executing-plans, batch execution with checkpoints.

Which approach?
