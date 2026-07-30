# agent-board — design

**Status:** design approved in outline, pending user sign-off on this document
**Date:** 2026-07-27
**Session:** `agent-multisession`
**Spec owner:** Yang-Joon Kim

## Provenance

Produced by a 13-agent workflow: six independent investigations (portability, signals,
collisions, hooks, rendering, storage), each followed by an adversarial verifier tasked
with *refuting* it, then one synthesis pass reconciling the six. **All six verifiers
returned `needs_revision`** (10–13 problems each). 507 tool calls, ~57 min wall,
1.74M subagent tokens. Every number below was measured on this host unless explicitly
labelled an estimate.

## Decisions locked with the user before the swarm ran

1. Tracking-first, not conflict-first. Interference is handled by making claims visible.
2. The card unit is a **thread** — one named effort owning one or more worktrees.
3. **Declared vs derived** split; derived state is never persisted.
4. Sharded storage, one file per thread, atomic write. *(→ amended, see §4.3)*
5. TUI primary, HTML secondary. *(→ amended, see §2.5E)*
6. Declared `blocked_by` + auto-detected file-overlap collisions.
7. Hooks in, skill out. *(→ scope-limited, see §7.1)*
8. Reusable across projects; nothing project-specific in code.
9. Name `agent-board`, CLI `abd`, ships in the `yangjun9095/claude-plugins` marketplace.

## Reversals of those decisions — read these first

| # | What we assumed | What was measured | Where |
|---|---|---|---|
| 4 | one writer per file ⇒ no locks needed | **5 of 6 concurrent updates silently lost**; unlocked RMW loses ~86%. Locks are required; `O_EXCL` only, `flock` forbidden because `$HOME` is `nolock,local_lock=all` | §4.3 |
| 5 | rich TUI is the primary renderer | **`rich` imports from zero of the five system interpreters.** Plain stdlib ANSI is the guaranteed path; rich is an opportunistic upgrade | §2.5E, §8.2 |
| 7 | hooks keep the board fresh | **Filesystem hooks do not fire in Claude Agent SDK sessions** — exactly where the multi-day headless agents live. Confirmed by measurement, then **partially recovered**: plugin hooks loaded via `options.plugins` *do* fire there, so SDK coverage costs one line in the launcher. Marketplace install alone does **not** cover SDK sessions | §7.1 (OQ1 closed) |
| — | a monitoring tool is read-only and therefore safe | plain `git status` takes `index.lock` and **failed 13 of 80 concurrent agent git operations**. `--no-optional-locks` on every call is mandatory | §5 |
| — | `dirty > 0` means an agent is active | 15 of 64 worktrees are dirty but **13 of those last committed 41–104 days ago**; ungated this lights up ~17 ACTIVE cards for 2 real efforts | §3.3 |
| — | docs/markdown are collision noise, ignore them | default-ignoring them drops collisions **4 → 2** and destroys the 9-file `docs/manuscript/` overlap — the exact "two agents editing the paper" case | §6.2 |
| — | `events[]` lives in the thread record | moved to per-host append-only shards; that is what lets the session-end hook write **without a lock** | §3.1, §4.5 |

---

*Synthesis of six independently verified investigations (portability, signals, collisions, hooks, render, storage). Where two areas disagreed, the conflict is called out inline as **[RECONCILED]** with the evidence that decided it. Where a verifier refuted the obvious approach, it is marked **[REVERSAL]**.*

Environment of record for every measurement below: RHEL8 login node, Claude Code **2.1.220**, git **2.43.7**, `/bin/sh → bash`. Filesystems measured with `findmnt -T`, not assumed:

| path | fstype | options that matter |
|---|---|---|
| `/hpc/projects/data.science/…` (the repo) | **lustre** | `rw,flock,user_xattr` |
| `$HOME` = `/home/<u>` | **nfs v3** | `nolock,local_lock=all` → fcntl/flock are **client-local only**; 97% full |
| `/hpc/mydata/<u>` | nfs v3 (RDMA) | `local_lock=all` |
| `/tmp` | rootfs | node-local; `$TMPDIR` is **empty** in this shell |

The "/hpc is NFS" framing that appeared in three of the six investigations was wrong. Every locking decision below follows from the real matrix.

---

## 1. Overview

`agent-board` is a self-contained Claude Code plugin that gives one human a live kanban board over several parallel coding agents, each working in its own git worktree. It solves exactly two problems: **"I lost track of my agents"** (work spans days across many worktrees, and `git worktree list` here returns 64 entries of which ~4 are alive) and **"my agents collide"** (two agents editing the same file in different worktrees, discovered only at merge time). The unit on the board is a **thread** — one named effort that *owns* one or more worktrees — opened explicitly, so dormant worktrees never render as cards. The agent declares only what cannot be computed (id, title, goal, next action, blockers, owned worktrees, issues, park/done flags); everything else — column, ahead/behind/dirty, PR state, live jobs, collisions, attention badges — is recomputed at every render and **never persisted**. It works in any git repo: nothing project-specific lives in code, there is no dependency on `agenticcre`, and it degrades cleanly with no `gh`, no scheduler, no network, a non-GitHub remote, a bare repo, or a default branch called anything at all.

---

## 2. Distribution & install

### 2.1 What ships

A **new plugin directory inside the existing `yangjun9095/claude-plugins` marketplace** (decided by the user; see §13 OQ3, resolved). That repo already ships 7 plugins (`weekly-review`, `prep-report`, `analyze-project`, `project-manager`, `paperbanana`, `generate-slides`, `figure-style`) with exactly the layout below, and its marketplace is already registered here as `yangjun9095-plugins`. Adding `agent-board` is one new directory plus one entry in `.claude-plugin/marketplace.json`. Both manifests were re-verified with `claude plugin validate --strict` (rc=0 on 2.1.220).

**[naming — decided by the user, not the swarm]** The name **`agent-board`, command `abd`, env prefix `ABD_`, config `.agent-board.json`** was chosen by the user before the swarm was launched, so the investigations did not know it and independently proposed four alternatives (`threadboard`/`tb`, `wtboard`/`wt`, `agentkanban`/`kanban`, `agentboard`/`board`) — converging most often on `threadboard`/`tb` because *thread* is the data-model noun. The user's choice governs; this document has been rewritten to it. Note the deliberate split that results: the **product** is `agent-board`, the **unit on the board** is a *thread*. Keep both nouns — renaming the unit to "board item" would make §3–§6 unreadable. Python package is `agent_board` (underscore; a hyphen is not a legal module name). Historical proposals such as `wtboard`, `.agentboard.toml` and `~/.agentkanban/` survive below only inside quoted evidence and reversal notes; they are not live names. Verified this session: `abd`, `wt`, `board`, `kanban` are all free on PATH here (one machine only; see Open Question 5).

```
claude-plugins/                               # EXISTING repo == the marketplace
├── .claude-plugin/marketplace.json           # add one entry
├── plugins/agent-board/                      # NEW == ${CLAUDE_PLUGIN_ROOT}
│   ├── .claude-plugin/plugin.json
│   ├── bin/abd                                # POSIX sh launcher, chmod +x
│   ├── hooks/hooks.json                      # SessionStart + SessionEnd ONLY
│   ├── skills/agent-board/SKILL.md
│   ├── agent_board/                          # stdlib-only, py3.8 floor
│   │   ├── __main__.py  cli.py  config.py  model.py  store.py  hookimpl.py
│   │   ├── derive/{git_.py, forge.py, jobs.py, collide.py, columns.py}
│   │   └── render/{cells.py, card.py, board.py, emit_plain.py, emit_rich.py,
│   │               palette.py, html.py}
│   ├── templates/agent-board.default.json
│   └── README.md  LICENSE  CHANGELOG.md
└── plugins/{weekly-review,prep-report,…}/   # untouched
```

Tests and CI live under `plugins/agent-board/tests/` and a repo-level `.github/workflows/agent-board.yml`, so they do not disturb the other plugins.

Nothing lands in the target project except at most two optional files: `.claude/settings.json` (`enabledPlugins`) and `.agent-board.json`. **No `.gitignore` edit is ever required** — verified that `.git/agent-board/threads/x.json` is invisible to `git status --porcelain`, `git ls-files --others --exclude-standard` and `git clean -xdn` from both the main worktree and a linked worktree, and survives `git gc --prune=now` and `git worktree prune`. This is the single biggest "drops into any repo" property; preserve it.

`plugin.json` (`author` **must** be an object — a bare string fails `--strict` with `author: Invalid input: expected object, received string`):

```json
{"name":"agent-board","version":"0.1.0",
 "description":"Live kanban board over parallel Claude Code agents working in git worktrees.",
 "author":{"name":"<Name>","url":"https://github.com/<owner>"},
 "homepage":"https://github.com/<owner>/agent-board",
 "repository":"https://github.com/<owner>/agent-board",
 "license":"MIT","keywords":["worktree","kanban","orchestration","git","tui"]}
```

`marketplace.json`:

```json
{"name":"agent-board","owner":{"name":"<Name>","github":"<owner>"},
 "metadata":{"description":"kanban over parallel agent worktrees","version":"0.1.0"},
 "plugins":[{"name":"agent-board","source":"./plugins/agent-board",
   "description":"Live kanban board over parallel Claude Code agents working in git worktrees",
   "version":"0.1.0","strict":true}]}
```

### 2.2 Install

```bash
# marketplace already registered as `yangjun9095-plugins`; if not:
#   claude plugin marketplace add yangjun9095/claude-plugins
claude plugin install agent-board@yangjun9095-plugins            # user scope
# --- RESTART Claude Code ---
cd /any/git/repo && abd thread new --title "my first effort" --worktree .
```

Three gotchas that must be **bold** in the README:
1. **Restart is required.** Plugin `bin/` dirs are appended to PATH and hooks are registered at session start. Verified: 13 enabled plugins each contribute a `bin` entry to my PATH.
2. Directory-source marketplaces **copy** into `~/.claude/plugins/cache/<mp>/<plugin>/<ver>/`; local edits need `claude plugin update`.
3. `claude plugin uninstall` **refuses** while the plugin is enabled at project scope — remove the `enabledPlugins` entry first.

**[REVERSAL — pip]** `pip install agent-board` with a console script was rejected: there is **no `python` on PATH at all**, `python3` is 3.6.8 with pip 9.0.3, and the user has 20+ conda envs, so a console script binds to whichever interpreter happened to be active and vanishes on `conda activate`. Plugin `bin/` injection gives the same `abd` with zero env coupling.

**Skills-dir escape hatch.** Whether `~/.claude/skills/<name>/` gets `hooks/hooks.json` and `bin/` on PATH is **unverified** (weak evidence: my PATH has a `bin` entry for all 13 cache plugins and none for the two skills-dir ones, but neither ships a `bin/`). Ship the pessimistic contract: *skills-dir install is skill-only; `abd install-hooks --scope {user,project,local}` is REQUIRED.* Hard rule regardless of install path: **`abd` must never read `CLAUDE_PLUGIN_DATA`** — verified it is set to an unrelated plugin's data dir (`…/plugins/data/codex-openai-codex`) in an arbitrary Bash call.

### 2.3 The launcher `bin/abd`

**[RECONCILED — Python floor]** portability and storage argued for a 3.6-parseable core (because `/usr/bin/python3` is 3.6.8); signals, collisions and render argued for a hard `>= 3.8`. Decided: **floor 3.8.** Evidence: (a) `subprocess.run(capture_output=…)` is 3.7+ and the signals verifier hit `TypeError` on 3.6 immediately; (b) 3.8.17 / 3.9.25 / 3.11.3 / 3.12.12 are all present here and the launcher selects 3.12 anyway; (c) 3.6 gymnastics buy nothing since the plain renderer works fine on 3.8. The residual risk portability raised — *a SyntaxError traceback inside a SessionStart hook* — is killed structurally: the launcher version-gates **before** exec'ing Python and the `hook` subcommand exits **0 silently** when no adequate interpreter exists.

```sh
#!/bin/sh
set -eu
# resolve symlinks so `ln -s .../bin/abd ~/bin/abd` works
_src=$0
while [ -L "$_src" ]; do
  _dir=$(CDPATH= cd -P "$(dirname "$_src")" && pwd); _src=$(readlink "$_src")
  case $_src in /*) ;; *) _src=$_dir/$_src ;; esac
done
ABD_ROOT=$(CDPATH= cd -P "$(dirname "$_src")/.." && pwd); export ABD_ROOT

_ok() { "$1" -c 'import sys;raise SystemExit(0 if sys.version_info>=(3,8) else 1)' 2>/dev/null; }
_pick() {
  if [ -n "${ABD_PYTHON:-}" ] && [ -x "$ABD_PYTHON" ] && _ok "$ABD_PYTHON"; then printf '%s' "$ABD_PYTHON"; return 0; fi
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
  case "${1:-}" in hook) exit 0 ;; esac          # NEVER break a session
  echo "agent-board: no python >= 3.8 found (set ABD_PYTHON)" >&2; exit 127
fi
PYTHONPATH="$ABD_ROOT${PYTHONPATH:+:$PYTHONPATH}" exec "$_py" -m agent_board "$@"
```

**[REVERSAL — three launcher bugs, all measured]** (i) `exec "$(_pick_python)"` is *not* graceful when nothing is found: actual stderr was two lines, `agent-board: no python3 found on PATH` then `bin/abd: line 20: exec: : not found`, because a command substitution's non-zero status in argument position is not a `set -e` trigger. (ii) `exec "$PY" -m wtboard` fails on a bare clone (`No module named agent_board`) — hence the explicit `PYTHONPATH`. (iii) `exec "$PY" "$(dirname "$0")/prog.py"` fails when `bin/abd` is symlinked onto PATH — hence the symlink-resolution loop. Cost: ~21 ms per invocation. **Never cache the chosen interpreter to a file.** CI must run the launcher under **dash** (`/bin/sh` is bash here, so `set -eu` behaviour is untested elsewhere).

### 2.4 Config file — `.agent-board.json`

**[RECONCILED — format]** Three formats were proposed: JSON (portability), YAML (signals, `.agent-board.yml`), TOML (render `.wtboard.toml`, storage `.agentboard.toml`). Decided: **JSON.** `tomllib` is absent from `/usr/bin/python3` (3.6.8) and — decisively — **no** Python version ships a stdlib TOML *writer*, while `abd init` must write config. YAML needs PyYAML, a third-party import the core forbids. One format for config and thread files means one parser and one writer.

Precedence: `DEFAULTS` < `<config_anchor>/.agent-board.json` < `<git-common-dir>/agent-board/config.local.json` < `ABD_*` env < CLI flags. Dicts deep-merge; **lists replace** — so the only user-facing list key is the additive `collisions.ignore_globs_extra`.

```jsonc
{
  "config_version": 1,
  "project":    { "name": null, "default_branch": null },
  "storage":    { "mode": "git-common-dir", "threads_dir": null, "fsync": true },
  "forge":      { "cli": "auto", "remote": "origin", "cache_ttl_seconds": 300 },
  "jobs":       { "scheduler": "auto", "cache_ttl_seconds": 60 },
  "thresholds": { "active_commit_days": 3, "parked_idle_days": 7,
                  "needs_attention_idle_hours": 24 },
  "collisions": { "enabled": true, "ignore_globs_extra": [] },
  "render":     { "engine": "auto" },
  "scan":       { "workers": 8 }
}
```

18 leaf keys, **all optional**; a repo with no config file works. **No `*.enabled` key may exist in the schema** — `forge` and `jobs` enablement is purely *derived* and printed by `abd doctor`. That is the structural fix for two self-reported detection bugs (forge stayed enabled in a repo with no `origin`; an explicit `jobs.scheduler:"none"` left jobs enabled because the auto-branch only fired on the literal `"auto"`).

Env overrides: `ABD_CONFIG`, `ABD_THREADS_DIR`, `ABD_DEFAULT_BRANCH`, `ABD_FORGE_CLI`, `ABD_SCHEDULER`, `ABD_RENDER_ENGINE`, `ABD_ASCII`, `ABD_PYTHON`, `ABD_THREAD`, `ABD_ALLOW_NETWORK=1`, `ABD_DEBUG=1`, `ABD_DISABLE`, `NO_COLOR`, `CLICOLOR_FORCE`.

### 2.5 Zero-config auto-detection

Everything project-specific is detected, never coded. Measured end to end at 0.34–0.62 s, dominated by one 0.314 s `gh auth status` (cached; never called from a hook).

**A. Repo anchor — must handle bare repos.**
```
common  = git -C <cwd> rev-parse --path-format=absolute --git-common-dir
          (git<2.31 fallback: --git-common-dir, join onto --show-toplevel if relative)
is_bare = git -C <cwd> rev-parse --is-bare-repository
if is_bare: main_worktree = None
            config_anchor = first non-bare entry of `git worktree list --porcelain`
            project.name  = basename(common) minus a trailing ".git"
else:       main_worktree = config_anchor = dirname(common)
            project.name  = basename(main_worktree)
```
**[REVERSAL]** `main_worktree = dirname(common)` is false for a bare repo with linked worktrees — the canonical layout for this tool's audience. Verified: bare repo `/S/bare.git` + worktree `/S/wt-feat` → `dirname(common)` = `/S`, the parent directory, which is neither a worktree nor a repo; `git rev-parse --show-toplevel` inside a bare dir fatals. Always run `git worktree list --porcelain` from **cwd**, never from a computed main worktree. `--path-format=absolute` is mandatory: the plain form returns relative `.git` from the main worktree and absolute from linked ones.

**B. `project.default_branch` — probe REMOTE refs before local.** Let `R = forge.remote` (never the literal `origin`).
```
1. config project.default_branch                                        (if the ref exists)
2. git symbolic-ref --quiet refs/remotes/<R>/HEAD   -> strip prefix
3. for c in [main, master, trunk, develop, default]:
       git rev-parse --verify --quiet refs/remotes/<R>/<c>   -> c        # REMOTE FIRST
4. git config --get init.defaultBranch                                   (if the ref exists)
5. for c in [main, master, trunk, develop, default]:
       git rev-parse --verify --quiet refs/heads/<c>         -> c
       (if a remote exists, abd doctor warns "guessed from a local ref")
6. main-worktree HEAD branch, if not detached
7. None  -> banner "set project.default_branch"; degrade to dirty-only
```
**[REVERSAL, two defects]** (i) `refs/remotes/origin/HEAD` is frequently **absent** — `git clone` of a local bare repo → rc=1; `git init` + `git remote add` + `git fetch` → rc=1. It exists in agenticCRE only by luck of how that clone was made. (ii) With the naive "local refs first" order, a repo whose local branch is `master` and whose remote default is `trunk` silently resolves to `master`, poisoning every ahead/behind number and every collision merge-base. Reproduced exactly. **And never return the literal `"HEAD"` as a base** — verified that `merge-base HEAD HEAD` per worktree makes every committed changed-set `{}` and the board reports "no collisions" while completely blind.

**C. forge.** slug/host from `git remote get-url <R>` (both `git@host:owner/repo.git` and `https://…`). `cli`: `which(gh)` → gh; `which(glab)` → glab; else none. Enablement is proven by **running the real command** once (`gh pr list … --json …`, timeout 10) — `gh auth status` rc=0 only proves credentials exist, not that the repo has a resolvable GitHub remote. Derived `forge.enabled = cli != none AND the probe returned parseable JSON`. Cached to `cache/forge.json`, TTL 300 s.

**D. jobs.** `which(squeue)` → slurm, `which(qstat)` → pbs, `which(bjobs)` → lsf, else none. **[RECONCILED]** collisions proposed `squeue --json` (needs Slurm ≥ 20.11 plus the JSON plugin, and `job_state` changed from string to list at 23.02); signals measured the plain format string at 0.021 s with WorkDir available as `%Z`. Decided: **format string, not `--json`** — it works on every Slurm, is 2× faster, and eliminates the version-compat branch entirely.

**E. render.engine.** `auto` → rich if importable, else plain. **Verified: `rich` is importable from ZERO of the five system interpreters.** Locked decision #5 is therefore restated: **plain stdlib ANSI is the guaranteed renderer; rich is an opportunistic upgrade.** `abd doctor`'s remediation must be interpreter-aware — `/usr/bin/python3.12 -m pip` reports `No module named pip` (and 3.12 is exactly what the launcher picks), `/usr/bin/python3`'s pip is 9.0.3 (too old for modern rich), and only 3.9 and 3.11 have usable pip (3.11's lives under an R module's site-packages). So `abd doctor` probes each candidate for `import rich` **and** `import pip` and prints a remediation naming an interpreter that actually has one, else `python3.12 -m ensurepip --user && …` (verified `ensurepip` imports on 3.12), else `ABD_PYTHON=<conda python> abd board`.

---

## 3. Data model

### 3.1 Thread JSON — complete schema, `schema_version: 1`

One file per thread at `<threads_dir>/threads/<id>/thread.json`.

```jsonc
{
  "schema_version": 1,
  "rev": 7,                                   // CAS token; see §4.3
  "id": "mhb-agent-demo",
  "title": "MHB 16 hpf agent-native demo",
  "goal": "4-step MHB@16hpf demo: pareto_rank + MasterReport 1.1 + final_sequences.fasta",
  "next_action": "rerun step 3 once job 35061 lands",
  "blocked_by": ["artifact-backfill"],
  "worktrees": [
    {"path": "/abs/path/agenticCRE-mhb-agent-demo",
     "branch": "mhb-agent-demo",
     "added_at": "2026-07-14T09:12:03Z"}
  ],
  "issues": [221, 228],
  "job_name_prefix": "mhb-",
  "tags": ["paper"],
  "parked": false,
  "parked_reason": null,
  "done": false,
  "done_at": null,
  "created_at": "2026-07-14T09:12:03Z",
  "updated_at": "2026-07-27T11:41:55Z",
  "created_by": "skill",                      // skill | cli | hook
  "notes": null
}
```

Rules: timestamps are **UTC, `Z`-suffixed**, `time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())` — **[REVERSAL]** `%z` emits a colon-free local offset that Python 3.6 cannot parse back and that sorts wrongly across timezones. A bare string in `worktrees[]` is accepted on read and upgraded in memory. Unknown fields are always preserved on rewrite. `schema_version < CURRENT` → migrate **in memory only** (never write-on-read — that creates writers you did not enumerate) and mark `degraded`. `schema_version > CURRENT` → `rejected`, render read-only, **never write**.

**[AMENDMENT to locked decision #2]** `events[]` is **removed from the thread record** and lives in append-only shards (§4.5). This is deliberate and load-bearing: it is what lets the SessionEnd hook write without taking a lock, which is what makes the hook safe. **[ADDITION]** `job_name_prefix` joins the declared set — measured, it is the *only* reliable job-attribution mechanism (§5).

Event record, one JSON object per line, ≤ 4 KiB:
```jsonc
{"ts":"2026-07-27T11:41:55Z","kind":"session_snapshot","actor":"hook",
 "session_id":"…","host":"login-02","worktree":"/abs/path","branch":"mhb-agent-demo",
 "reason":"prompt_input_exit","head":"427c34d","text":null,
 "fields":null,"lock_bypassed":false}
```
`kind ∈ {opened, set, session_snapshot, note, parked, done, reopened}`.

### 3.2 Declared vs derived

| Field | Declared | Derived (recomputed every render, never persisted) |
|---|---|---|
| `id`, `title`, `goal`, `next_action` | ✔ | |
| `blocked_by[]`, `worktrees[]`, `issues[]`, `tags[]`, `job_name_prefix` | ✔ | |
| `parked`, `parked_reason`, `done`, `done_at` | ✔ | |
| `schema_version`, `rev`, `created_at`, `updated_at`, `created_by`, `notes` | ✔ | |
| events (append-only shards) | ✔ (append) | |
| `column`, `status` | | ✔ |
| `branch`, `ahead`, `behind`, `dirty`, `last_commit_at`, `age_days` | | ✔ |
| `pr{number,state,isDraft,reviewDecision,mergeable}`, `landed` | | ✔ |
| `live_jobs[]`, `job_states` | | ✔ |
| `collisions[]`, `severity`, `demoted_files` | | ✔ |
| `needs_attention` + `attention_reasons[]` | | ✔ |
| `missing_worktree`, `dangling_blocker`, `base_unresolved`, `lock_stale` | | ✔ |

**[REVERSAL]** An early hooks design persisted `branch`, `dirty_files`, `ahead`, `behind` into an event. Cut: it violates locked decision #2, the stored copy can only ever disagree with the live board, and `git status --porcelain` (measured **173 ms** on this repo) was the sole reason the hook needed the whole default-branch fallback ladder. Removing it took SessionEnd from 5 git calls to 1 and from ~187 ms to ~40 ms.

### 3.3 Column rules — if-and-only-if

Ordered, first match wins. Each rule is an iff because it implicitly negates all earlier ones. `T` = threads by id.

1. **DONE** iff `t.done` is true.
2. **BLOCKED** iff not DONE **and** `∃ b ∈ t.blocked_by` such that `T.get(b)` exists and `T[b].done` is false. A **missing** id does *not* block; it raises the `dangling_blocker` badge. `T.get(b)`, never `T[b]` — **[REVERSAL]** a dangling id raised `KeyError` and took the whole board down; declared state is user-authored and a thread file can be deleted while another still references it.
3. **PARKED** iff not DONE, not BLOCKED, **and** `t.parked` is true. **[REVERSAL of locked decision #3's ordering]** Explicit user intent must beat derived PR state; the original order left an explicitly-parked thread rendering as IN REVIEW.
4. **IN REVIEW** iff none of the above **and** some owned worktree's branch has an open, non-draft PR.
5. **ACTIVE** iff none of the above **and** ( `live_jobs ≠ ∅` **or** `age_days < active_days` **or** ( `dirty > 0` **and** `age_days < dirt_days` ) ).
6. **PARKED** (derived) iff none of the above **and** `age_days >= active_days`.
7. **ACTIVE** otherwise (i.e. `age_days` is unknown).

where `active_days = thresholds.active_commit_days` and
`dirt_days = thresholds.parked_idle_days`.

**[CORRECTION 2026-07-28]** Rule 6 previously used `parked_idle_days`. With rule
7 as a catch-all, the only band rule 5's dirty clause could decide
(`active <= age < parked`, clean) already fell through to ACTIVE, so **`dirty`
was a complete no-op** — measured during T9 review, it changed the column in
**0 of 16** age values, leaving the task's entire motivating measurement
unimplemented. Rule 6 now cuts at `active_days`, which makes `parked_idle_days`
mean *how long uncommitted work still counts as activity* and makes `dirty`
load-bearing. The `max()` clamp exists because nothing validates config
ordering: with `active_commit_days > parked_idle_days` an 8-day-idle clean
thread returned ACTIVE.

**[CORRECTION 2 — same day]** That first correction also added a
`max(parked_idle_days, active_commit_days)` clamp, justified as fixing the
inverted-config case. **It fixed nothing**: measured, the clamp changed the
outcome in **0 of 270** `(age, dirty, active, parked)` combinations, because when
`active > parked` rule 5's dirty band `[active, parked)` is already empty. The
clamp was dead defensiveness carrying a false rationale — the same defect class
as the no-op it was added alongside. Removed. The real semantics, now tested:
under an inverted config `active_commit_days` alone decides and dirt cannot
rescue an idle thread, which is coherent rather than a bug.

**[REVERSAL — measured miscalibration]** The obvious rule `dirty > 0 → ACTIVE` was refuted on the real repo: 15 of 64 worktrees are dirty, but **13 of those 15 last committed 41–104 days ago**, and only **2 of 64** committed within 3 days. Ungated, the board would light up ~17 ACTIVE cards for a repo with 2 live efforts — reproducing the exact "lost track" failure the tool exists to fix. Dirt is *stale-junk* evidence unless it is recent; old dirt renders as a `▪` badge on a PARKED card.

### 3.4 `needs_attention` — a BADGE, never a column

`needs_attention` is true iff **at least one** of these holds (each contributes one `attention_reasons[]` entry):

- `pr.reviewDecision == "CHANGES_REQUESTED"`
- `pr.mergeable == "CONFLICTING"`
- `ahead > 0` and `age_days > 1` (unpushed work sitting)
- a HIGH-severity collision (§6)
- `missing_worktree` — an owned path is gone or `prunable`
- `dangling_blocker` — `blocked_by` names an unknown thread
- `stale_block` — a `blocked_by` target is DONE ("you are unblocked")
- `lock_stale` — a lockfile older than 120 s whose holder is confirmed dead
- an open PR is **merged** while the thread is not DONE (suggest `abd thread done`)

`reviewDecision` is `'' | 'APPROVED' | 'CHANGES_REQUESTED' | 'REVIEW_REQUIRED'` — verified it is the **empty string**, not `null`, when there is no decision. Treat falsy as "no decision".

---

## 4. Storage layer

### 4.1 Location

**[RECONCILED]** Three locations were proposed: `<git-common-dir>/agent-board/` (portability), `<git-common-dir>/agent-threads/` (storage), and `~/.agentkanban/boards/<slug>/` (hooks). Decided: **`<git-common-dir>/agent-board/`.** Two areas independently verified the git-common-dir property; the `$HOME` variant needs a slug scheme, lands on a mount that is **97% full** with `local_lock=all`, and duplicates work git already does for free. What survives from the hooks design is its **pure-Python resolver** (no subprocess) for the SessionStart hot path.

```python
def resolve_threads_dir(start=None):
    start = start or os.getcwd()
    v = os.environ.get("ABD_THREADS_DIR")
    if v: return os.path.abspath(os.path.expanduser(os.path.expandvars(v)))
    cfg = load_config(start)
    if cfg["storage"]["mode"] == "explicit" and cfg["storage"]["threads_dir"]:
        return os.path.abspath(os.path.expanduser(os.path.expandvars(
            cfg["storage"]["threads_dir"])))
    return os.path.join(git_common_dir(start), "agent-board")
```

The hook path must not spawn git, so it reads the files directly: read `<root>/.git`; if a directory, that is the common dir; if a file, parse `gitdir: <path>` then read `<path>/commondir` and resolve relative. **Verified to match `git rev-parse --path-format=absolute --git-common-dir` exactly** for a main repo, a linked worktree, a subdir of a worktree, and a submodule. Two fixes found by the submodule test: (i) if the resolved path contains `/.git/modules/`, **truncate at that boundary** and return the superproject `.git` — otherwise a session inside a submodule silently lands on a different, empty board; (ii) derive the display basename as `basename(dirname(cgd))` when `basename(cgd) == ".git"`, else strip a trailing `.git` — otherwise a bare repo `/srv/x/proj.git` is labelled `x`.

Layout:
```
<git-common-dir>/agent-board/
├── config.local.json
├── active-thread                       # one line: thread id, written by `abd thread use`
├── threads/<id>/
│   ├── thread.json                     # 0600
│   ├── .lock                           # transient, O_EXCL
│   ├── .thread.json.<pid>.<rand>.tmp   # transient
│   └── events/<host>.jsonl             # ONE PER HOST, never locked
├── archive/<id>/                       # moved by os.rename
└── cache/{forge.json, jobs.json, collisions.json, capabilities.json}
```
Directory mode `0o700`, files `0o600`, **applied only on the creation path**. **[REVERSAL]** Unconditional `chmod` on every run stomps a user who deliberately widened the dir, and `chmod 0700` also clears the inherited **setgid** bit — verified the parent here is `drwxrwsr-x` with group `group.data.science`, so this silently changes group-inheritance for everything created afterwards. If the dir already exists with wider modes, leave it and note it on the board.

**Scope, stated out loud:** this makes the board **one per repository**. That is right for v1 because the board records absolute worktree paths and machine-local job state. See Open Question 4.

### 4.2 Atomic write

```python
def atomic_write_json(path, obj, fsync=True):
    d   = os.path.dirname(os.path.abspath(path))
    tmp = os.path.join(d, ".%s.%d.%s.tmp" % (os.path.basename(path), os.getpid(), rand6()))
    data = json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with io.open(fd, "w", encoding="utf-8") as fh:
            fh.write(data); fh.flush()
            if fsync: os.fsync(fh.fileno())
        os.replace(tmp, path)                       # atomic within one directory
    except BaseException:
        try: os.unlink(tmp)
        except OSError: pass
        raise
    if fsync:                                       # make the dirent durable
        try:
            dfd = os.open(d, os.O_RDONLY)
            try: os.fsync(dfd)
            finally: os.close(dfd)
        except OSError: pass                        # best effort, never fatal
```

The tempfile **must** be in `os.path.dirname(target)` — `rename(2)` is atomic only within one filesystem, and `$TMPDIR` is node-local `/tmp` here (EXDEV). Leading dot so the board scan skips in-flight temps. `O_EXCL` so two writers cannot collide on one temp name.

| hazard | lustre | NFSv3 | mitigation |
|---|---|---|---|
| torn read, atomic replace | **0 / 237,435** | **0 / 327,347** | none needed |
| torn read, in-place `O_TRUNC` | 21.05% | 53.65% | never rewrite in place |
| ESTALE after cross-node rename | 0 | 0.02% – 10.8% (run-dependent) | 4-try retry, 10/20/30 ms |
| new file invisible to a peer node | 0.003 – 0.21 s | **29.55 s** | one `os.listdir(parent)` → 0.003 s |

`refresh_dir(d)` = one `os.listdir(d)` before any path-based open you did not just enumerate. Verified in the **single-shot** form the hook actually uses (seed a negative dentry, wait 5 s inside the 30 s `acdirmin` window, exactly one listdir then one open → success on both NFS home and lustre). ~1 ms on lustre; ship it unconditionally. Quote ESTALE as a **range**, not the 10.8% headline — the final probe's replace arm saw 70/327,347 = 0.02%. Count give-ups so a pathological site is visible.

### 4.3 Concurrency — locks ARE needed; this is the biggest reversal in the design

**[REVERSAL of locked decision #4]** "One file per thread; one writer per file ⇒ no locks" is **measured false**. Six concurrent read-modify-write cycles against one thread JSON using exactly the `mkstemp` + `fsync` + `os.replace` recipe left `{"id":"t","k3":1}` — **5 of 6 updates silently lost**. `os.replace` gives *write* atomicity, not *read-modify-write* atomicity, and "one writer per file" had no enforcing mechanism: two agents in two worktrees of the same thread, or `abd thread set` racing the hook, silently drop `next_action`/`blocked_by`/`worktrees`. Unlocked RMW on a shared file loses ~86% of updates (lustre 3200→441, NFS 2400→320).

**`O_CREAT|O_EXCL` is the only permitted locking primitive. `flock`/`fcntl` are FORBIDDEN.** **[RECONCILED]** The hooks investigation verified flock with 20 concurrent writers on `$HOME` — but every writer was on the same client, so the kernel serialised them; `$HOME` is mounted `nolock,local_lock=all`, which makes fcntl/flock client-local and provides **no cross-node exclusion**. O_EXCL was verified cross-node: 8 concurrent writers → **8/8 mutations preserved**, 0.61 s wall, on both lustre and the nolock NFS home.

```python
LOCK_TIMEOUT_S = 5.0

class Lock:
    __slots__ = ("fd", "path")

def acquire_thread_lock(thread_dir):
    """Return a Lock, or None meaning FAILED OPEN. Never blocks unboundedly.
       NEVER breaks another holder's lock — stale cleanup is the board's job."""
    p = os.path.join(thread_dir, ".lock")
    deadline = time.time() + LOCK_TIMEOUT_S
    while True:
        try:
            fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            os.write(fd, json.dumps({"host": HOST, "pid": os.getpid(),
                                     "ts": time.time()}).encode())
            os.fsync(fd)
            lk = Lock(); lk.fd, lk.path = fd, p
            return lk
        except OSError as exc:
            if exc.errno != errno.EEXIST: return None          # fail open
            if time.time() > deadline:    return None          # fail open, never wedge
            time.sleep(0.01 + random.random() * 0.02)

def release_thread_lock(lk):
    if lk is None: return                       # <-- REQUIRED GUARD
    try: os.close(lk.fd)
    except OSError: pass
    try: os.unlink(lk.path)
    except OSError: pass
```

**[REVERSAL — the guard is not cosmetic]** With an acquire returning `(None, True)` on bypass and an unconditional `finally: os.close(fd); os.unlink(p)`, `os.close(None)` raises `TypeError` *inside a finally*, masking the real exception, and then `os.unlink(p)` deletes the **live holder's** lockfile — after which a third writer acquired concurrently. Demonstrated end to end. Returning `None` instead of a tuple makes the buggy call site unwriteable.

**[REVERSAL — no agent-side stale-breaking]** An mtime-based "break locks older than 60 s" branch in the acquire loop is the classic unlink race: A legitimately holds for >T (slow NFS write, suspended process), B judges it stale and unlinks, C creates it, and A and C are both in the critical section. Agents therefore **fail open** after 5 s and record `lock_bypassed: true`. Stale cleanup belongs to the board, which is human-driven and effectively single-instance: it flags a lock older than 120 s, re-reads it to confirm the identical `host`+`pid`+`ts` it first saw, and for a same-host holder uses the exact test `os.kill(pid, 0)` instead of a timeout. The card shows `⚠ stale lock (held 14 min by cpu-b-1 pid 12345) [L to clear]`.

**`rev` — the last line of defence.** **[RECONCILED]** portability mandated `rev`; storage cut it as "documented as unused". Decided: **keep it and make it load-bearing.** Inside the lock: read → assert on-disk `rev` equals the value read at the start of the RMW → `rev += 1` → write. On mismatch, re-read and re-apply; after 3 mismatches, abort with rc 75 `thread busy, retry`. This is exactly what catches the fail-open path, so it is not diagnostics.

**Every mutation also appends a `set` event** carrying the changed field names and `lock_bypassed`. **[REVERSAL]** The `prev`-snapshot / `abd repair` / replay-engine / unreplayed-events-badge subsystem is **cut**: it recovers a failure whose measured rate is zero (0 real overlaps in 12,937 cross-node acquires), replaying a stale delta over a newer value can itself resurrect old state, and it serves neither user problem. The timeline alone is enough to fix a lost update by hand.

**Reader safety is proven:** 6735 concurrent reads across 400 `os.replace` cycles of a 50 KB file on lustre → **0 torn reads**.

### 4.4 Fail-soft reads

`load_thread()` never raises; it returns something renderable carrying `_status ∈ {ok, degraded, missing, empty, corrupt_json, not_utf8, unreadable, rejected, loader_crash}` plus `_problems[]`. Verified against a 14-thread corruption corpus: 6/14 renderable, 8 flagged, **0 exceptions**. `load_board()` wraps each thread in its own try/except. Readers skip `.`-prefixed entries and anything that is not `thread.json`.

```python
_ESTALE_TRIES = 4
def read_text_resilient(path):
    for k in range(_ESTALE_TRIES):
        try:
            with io.open(path, "r", encoding="utf-8") as fh: return fh.read(), None
        except (IOError, OSError) as exc:
            if exc.errno == errno.ESTALE and k < _ESTALE_TRIES - 1:
                time.sleep(0.01 * (k + 1)); continue
            if exc.errno == errno.ENOENT: return None, "missing"
            return None, "io:%s" % errno.errorcode.get(exc.errno, exc.errno)
        except UnicodeDecodeError: return None, "not_utf8"
    return None, "estale_giveup"
```

### 4.5 Events — per-host shards, never locked, defensive reader

Cross-node append to **one shared file** loses **73–74%** on NFS (each client computes the offset from its own cached size); 0 on lustre. Per-host shards lose 0 everywhere: 8 concurrent appenders × 300 lines → 2400/2400, 0 corrupt, on both filesystems. Guarantee is bounded and must be stated: *single-node `O_APPEND`, one `os.write()` per line, lines < 4 KiB.* Compute-node writers go through `abd event add`, which takes the O_EXCL lock.

Shard filename = sanitised short hostname: `re.sub(r"[^a-z0-9._-]", "-", socket.gethostname().split(".")[0].lower())` — a hostname with a slash would otherwise be a path-traversal or an unopenable file.

**The reader must tolerate partial lines — this is the normal case, not an edge case.** Measured: a reader tailing a shard while a writer appends saw **34/681 = 5.0% unparseable lines**, and a killed writer leaves a permanently truncated final line (1 of 3 tail lines bad, on every render, forever).

```python
def read_events_tail(path, n):
    buf = tail_bytes(path, 65536)
    if not buf.endswith(b"\n"):
        buf = buf.rpartition(b"\n")[0]      # drop the in-flight fragment
    out = []
    for l in buf.split(b"\n")[1:]:          # drop the block-boundary fragment
        if not l.strip(): continue
        try: out.append(json.loads(l.decode("utf-8")))
        except Exception: continue          # complete on the next render
    return out[-n:]
```
Count skips; surface only if a line stays unparseable across several renders (the crashed-writer case).

**Bounding — measured, not guessed.** **[REVERSAL]** The 5 MB rotation rule, the `.archived` shard class and the `(path, mtime, size)` cache are **cut**. On lustre, 30 threads × 3 shards × 1500 events = 135,000 events / 39.8 MB: reading **every shard in full** took **0.082 s**; `tail_lines` took 0.049 s (saves 33 ms); loading 30 `thread.json` took 0.011 s. One `git status --porcelain` costs 0.17 s — more than reading the entire event corpus twice. Keep `tail_lines` purely as a **memory** bound. Add a size guard (`abd doctor` warns above 50 MB/shard). Display budget: card = last 3 events, `abd show` = last 50, SessionStart injects last 10, hard-capped at ~2 KB.

### 4.6 Ids and lifecycle

`slugify(title)`: NFKD → ASCII → lowercase → non-alphanumeric runs to `-` → collapse → trim to **48** chars on a `-` boundary. Charset `[a-z0-9-]`. `--id` overrides. Reserved: only the names the layout uses — `archive`, `config`, `cache`, `threads` — suffixed `-thread`. Collisions: `-2`…`-9`, then ask the user for a different title.

The collision check is directory-existence based and racy across nodes; the winner is decided by bare `os.mkdir` raising `EEXIST`. **Never replace it with `makedirs(exist_ok=True)` on the creation path** — two nodes would silently adopt one id. Code comment plus a unit test.

`abd thread done` sets `done` + `done_at`; DONE collapses to a one-line footer. `abd thread archive <id>` is a single `os.rename` into `archive/` (same filesystem, atomic, reversible with `mv` — so no `unarchive` verb). Never auto-archive, never auto-delete: the board suggests, the user acts.

**Moved worktrees** (worktrees are never deleted — hard rule): at derive time only, annotate a vanished path `_missing: true` **in memory**; disk is untouched. Reconcile by matching the dead entry's `branch` against `git worktree list --porcelain`; on a unique match offer `worktree moved: <old> → <new> [r to relink]`. Suggest, never auto-apply.

**Never auto-commit the threads dir.** Measured: 6 concurrent `git add -A && git commit` → **5 failed** with `fatal: Unable to create .../index.lock: File exists`, 1 landed. git's index.lock is fail-fast, not a queue. Only an explicit `abd snapshot` verb, all git failures swallowed and logged.

---

## 5. Signal layer

All fields recomputed per render. **The tool is strictly read-only: it never changes process cwd, never runs a mutating git command (`init`/`fetch`/`reset`/`commit`/`worktree add`), and never writes inside any worktree.** Every git invocation goes through one helper:

```python
def _git(cwd, *args, timeout=30):
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")
    try:
        p = subprocess.run(["git", "--no-optional-locks", "-C", cwd, *args],
                           capture_output=True, text=True, timeout=timeout, env=env)
    except (subprocess.TimeoutExpired, OSError):
        return None
    return p.stdout if p.returncode == 0 else None      # non-zero rc -> None, always
```

**Rule zero: `--no-optional-locks` on every call.** This is the single most important safety rule in the design and it is not a detail. Plain `git status` refreshes and **rewrites** the index when the stat cache is stale, taking `.git/worktrees/<wt>/index.lock`. Measured in a controlled scratch repo (400-file tree, a poller doing 200 `status` calls concurrent with 40 agent add+commit cycles):

| poller mode | agent git operations failed |
|---|---|
| `git status` | **13 / 80** — `fatal: Unable to create '.../index.lock': File exists.` |
| `git --no-optional-locks status` | **0 / 80** |

Index-write proof after touching tracked files: plain status moved the index mtime `1785183222 → 1785183236`; `--no-optional-locks` left it unchanged. Cost is nil (64 worktrees @16 workers: 1.35 s vs 1.41 s). Requires git ≥ 2.15. **A monitoring tool that breaks the agents it monitors is worse than no tool.** Verified again this session: `git --no-optional-locks -C <repo> status --porcelain=v2 -b -z` → rc=0.

### 5.1 Signal table

| # | Signal | Exact invocation | Parse | Fallback | Cost (measured) |
|---|---|---|---|---|---|
| G1 | worktree discovery | `git --no-optional-locks -C REPO worktree list --porcelain -z` | blank-record split; keys `worktree/HEAD/branch/detached/bare/locked/prunable`. **`locked` and `prunable` carry a reason STRING, not a bare flag.** | rc≠0 → not a repo, abort; git<2.36 → newline form | 0.12–0.14 s / 64 |
| G2 | default branch | chain of §2.5B | strip ref prefix | `None` → banner, dirty-only | 0.006–0.010 s |
| G3 | ahead/behind + last commit + branch→worktree, **all branches in one process** | `git --no-optional-locks -C REPO for-each-ref --format=<FMT> refs/heads` | 5-field TAB split; `%(ahead-behind)` = `"<ahead> <behind>"` | **bad base ref → exit 128 with ZERO rows, the whole listing dies.** `ref_exists()` precheck is mandatory | 0.417 s cold / **0.116 s warm** |
| G4 | PR state | `gh pr list --state open --limit 200 --json number,headRefName,title,isDraft,mergeable,reviewDecision,url -R <owner>/<repo>` with `cwd=REPO` | index by `headRefName` | rc≠0 (4 distinct stderrs) → `pr_state="unknown"`, serve stale cache | **0.591–0.742 s** |
| G4b | merged PRs (LANDED) | same call, `--state merged --limit 100` | `headRefName` set | absent → `landed` unknown | shares G4's cache |
| G5 | live jobs | `squeue -u <user> -h -o '%i\|%j\|%T\|%M\|%P\|%Z'` | pipe-split 6; `%Z` = WorkDir | `which` miss → rc 127 in 0.001 s → no scheduler; timeout 3 s → `job probe timed out` | **0.021–0.024 s** |
| P1 | dirty + upstream ahead/behind | `git --no-optional-locks -C WT status --porcelain=v2 -z -b -uall` | `# branch.head`, `# branch.upstream`, `# branch.ab +A -B`; non-`#` = dirty | pre-filtered (§5.3); residual rc≠0 → `broken` badge | 0.17 s/wt |
| P2 | merge-base | `git --no-optional-locks -C WT merge-base BASE HEAD` | sha or empty | empty (orphan/shallow) → `base_unresolved`, dirty-only | ~20 ms |
| P3 | committed changed set | `git --no-optional-locks -C WT diff --name-only --no-renames -z MB HEAD` | NUL split | no MB → `{}` | see §6 |
| P4 | fetch freshness | `mtime(<common>/FETCH_HEAD)` | age | absent → omit | free |

`FMT = "%(refname:short)%09%(ahead-behind:<BASE>)%09%(committerdate:unix)%09%(worktreepath)%09%(subject)"`. Validated over all 123 real branches: 0 field-count anomalies, 0 parse anomalies.

**The reversed-API footgun — implement in exactly ONE helper, unit-tested on an asymmetric branch:**

| branch | `for-each-ref %(ahead-behind:X)` | `rev-list --left-right --count X...HEAD` |
|---|---|---|
| crested | `17 223` (ahead behind) | `223⇥17` (behind ahead) |
| census-integration | `0 490` | `490 0` |
| ISM-design-daniocell | `1 515` | `515 1` |

Mnemonic: `<` = left = behind, `>` = right = ahead. Verified again this session on the main worktree: `# branch.ab +0 -25` = 0 ahead, 25 behind.

**Staleness caveat:** ahead/behind is against local `refs/remotes/*`, only as fresh as the user's last `git fetch`. **The tool must not fetch** (mutates state, costs network, can race the user's own git). Surface `fetched <N>d ago` from `FETCH_HEAD` mtime in the board header instead.

**[REVERSAL — git < 2.41 fallback is UNVERIFIED]** No old git exists on this host to test against. Do **not** loop 123 branches with `rev-list`. Compute ahead/behind only for branches attached to a declared thread (typically < 10) and render `?` elsewhere. Detect once with `git version`, cache in `cache/capabilities.json`.

### 5.2 Job attribution — declared prefix primary

**[REVERSAL — WorkDir cannot carry attribution]** Over 30 days, **53 of 728 sacct jobs (7.3%)** had a WorkDir equal to or under *any* of the 64 worktrees. The other 92.7% run from `/hpc/scratch/…/campaigns_scaffold/…` and `…/results/mhb_16hpf/…` — trees no worktree prefix will ever match.

```python
def attribute(job, threads):
    for t in sorted(threads, key=lambda t: -len(t.job_name_prefix or "")):
        if t.job_name_prefix and job.name.startswith(t.job_name_prefix):
            return t.id, "name"                            # PRIMARY
    wd = os.path.realpath(job.workdir)
    cands = sorted(((os.path.realpath(w), t.id) for t in threads for w in t.worktree_paths),
                   key=lambda p: -len(p[0]))               # LONGEST prefix wins
    for w, tid in cands:
        if wd == w or wd.startswith(w + os.sep):
            return tid, "workdir"
    return None, "unattributed"
```
Longest-prefix is required, not a nicety: `/…/agenticCRE` is a genuine prefix of `/…/agenticCRE-ui-redesign`, and Claude Code's own `EnterWorktree` creates **nested** worktrees at `<repo>/.claude/worktrees/<name>` — a real observed WorkDir. First-match with unordered iteration attributes the nested job to the parent repo.

`user = os.environ.get("USER") or os.environ.get("LOGNAME") or getpass.getuser()` — verified `squeue -u ""` returns 0 rows while 316 jobs were queued, i.e. an unset `USER` silently reports "no jobs".

Jobs render as a **per-thread liveness badge** (`⣿ 2 jobs: 1 RUNNING 1 PENDING`), never as a collision card. The unattributed bucket is an **on-demand view** (`abd board --unattributed`), never a default panel — at 675/728 it is noise. The board says once: *"declare `job_name_prefix` on a thread to see its jobs."*

### 5.3 Abnormal git states — the `derive/git_.py` contract

Three ordinary states break naive implementations; all reproduced:
- A worktree whose directory was deleted still appears in porcelain with `prunable gitdir file points to non-existent location`, and `git -C <that path> status` fatals `cannot change to '...': No such file or directory` (rc 128). `%(worktreepath)` still reports the stale path, so it is **not** a liveness check.
- `rev-list --left-right --count <R>/<b>...HEAD` fatals `ambiguous argument … unknown revision` whenever the remote-tracking ref is absent — normal for bare-repo worktrees and any local-only default branch.
- Exactly one of the 64 real worktrees (`agenticCRE-agent-architecture-design`) has a **git-dir basename naming a different branch** (`.git/worktrees/agenticCRE-spatialagent-inspired`). **Never key on the git-dir basename** — the porcelain `worktree` path is the identity.

Rules: skip records carrying `bare` or `prunable`; `os.path.isdir()` guard before every `git -C`; treat a missing `branch` record as `detached, branch=None` and exclude it from PR mapping (`## HEAD (no branch)` in the status header also maps to `None`); resolve the comparison base once and report ahead/behind as `null` if it does not exist. Use `-z` for `worktree list` (git ≥ 2.36) to avoid C-quoting of unusual paths. **A failed probe degrades one field, never the board.**

### 5.4 Graceful-degradation matrix

| condition | detection | behaviour |
|---|---|---|
| no `gh`/`glab` | `shutil.which` miss (0.59 ms for 5 binaries) | `pr_state="unknown"`; **IN REVIEW is simply never derived**; footer: *"PR state unavailable — severities may be understated"* |
| `gh` present, unauthenticated | real probe rc=1, stderr `HTTP 401: Bad credentials` | same as above; `abd doctor` prints `gh auth login` |
| non-GitHub remote | stderr `none of the git remotes … point to a known GitHub host` | same; try `glab`; else forge disabled |
| no remote at all | stderr `no git remotes found` | forge disabled; default branch resolves via steps 5–6; ahead/behind vs a local base |
| wrong `GH_HOST` | stderr `… correspond to the GH_HOST environment variable` | forge disabled, reason shown in `abd doctor` |
| no scheduler | `which(squeue/qstat/bjobs)` miss; `env PATH=/nonexistent squeue` → rc 127 in 0.001 s | `⣿` rows vanish; no error card |
| scheduler wedged | 3 s timeout | render `job probe timed out` — distinguishable from "no jobs" |
| no network | forge probe fails or times out (10 s) | serve stale `cache/forge.json` with a `stale` marker; git never touches the network |
| detached HEAD worktree | porcelain has `detached`, no `branch` | card renders; branch shown as `(detached)`; no PR mapping; ahead/behind vs base still works |
| bare repo | `rev-parse --is-bare-repository` | `main_worktree=None`; config from the first non-bare entry; bare/prunable records skipped |
| `rich` missing | `import rich` raises | plain ANSI renderer (the guaranteed path) |
| non-UTF-8 stdout | `sys.stdout.encoding` ≠ utf8, or `LC_*` matches `^(zh\|ja\|ko)` | auto `--ascii`; `sys.stdout.reconfigure(errors="replace")` |
| threads dir absent | `isdir` miss | hooks exit 0 silently; `abd board` prints the one-line "no threads yet" hint |

**[REVERSAL — two signals cut outright.]** (i) `pgrep -x claude` as a liveness signal: 11 processes with etimes from 2 s to **7,171,242 s (83 days)**, 8 of 11 older than 2 days, one whose `/proc/PID/cwd` points at a path that no longer exists. Zero discriminating power. (ii) **The `~/.claude/projects/<encoded>/*.jsonl` transcript-mtime probe is cut for v1.** Coverage was 6/64 worktrees (sessions launch from the main worktree and edit siblings by absolute path), 13 of 33 project dirs contain zero `.jsonl`, and the encoding `re.sub(r'[^A-Za-z0-9]','-',cwd)` is **non-injective** (`/repo/agenticCRE-crested` and `/repo/agenticCRE/crested` collide). Decisively: **the SessionEnd event supersedes it.** The hook records an exact `{worktree, session_id, head, ts}` for every session that ends normally — a precise version of what the transcript scan was approximating with a directory mtime. Also cut: `sacct` failure triage (0 rows in its window, requires SLURM, serves neither user problem).

### 5.5 Performance budget

**[RECONCILED — two "64-worktree" numbers that looked contradictory]** portability measured **8.47 s** and render **8.04 s** for `git status` across all 64 worktrees; collisions measured **1.36 s** (16 workers) / **2.50 s** (8 workers) for 64 worktrees × 4 calls. Not a contradiction: the first pair is **serial**, the second is **parallel**. Parallelism is what makes a full scan viable.

| operation | measured |
|---|---|
| `git worktree list --porcelain` (64) | 0.121 s |
| `for-each-ref` all 123 branches, warm | 0.116 s |
| per-worktree `status`+`merge-base`+`diff`+`log`, 4 worktrees, serial | 0.560 s cold / **0.564 s warm** (lustre gives no warm-cache benefit) |
| all 64 worktrees × 4 calls, serial | 20.66 s |
| all 64, **8 workers** | **2.50 s** |
| all 64, 16 workers | 1.36 s — but **44 s of system time** for 25 s wall |
| `gh pr list --json` | 0.591–0.742 s (≈90% of cold global cost) |
| `squeue` | 0.021 s |
| `bin/abd` shim | 0.021 s |
| SessionStart hook | 1.8 ms python / **28.5 ms wall** |
| **`abd board`, 5 threads, warm** | **~0.7 s** |

`scan.workers` defaults to **8**, not 16 — **[RECONCILED]** 8 costs 1.1 s more wall but 16 is syscall-antisocial on a shared login node. Always clamp `min(cfg, (os.cpu_count() or 4) * 2, len(worktrees))`. On ≥ 3 subprocess timeouts in one pass, halve the workers and mark the scan degraded. Derivation is capped to worktrees owned by non-DONE threads. `abd board --all` scans everything, prints a spinner, and is honest about ~2.5 s. Cold NFS/lustre first-run is an **estimate in the 20–55 s range** and was not reproducible (cannot drop the page cache on a shared login node); the mitigation is required regardless: persist the last derived snapshot to `cache/`, render it instantly with a staleness stamp, refresh on a worker thread. **Never compute synchronously on launch.**

---

## 6. Collision detection

### 6.1 Algorithm

```
REPO-GLOBAL PHASE (once per distinct git common dir)
 1. BASE  <- resolve_base_ref(repo, cfg.project.default_branch)     # may be None -> banner
 2. WTS   <- git worktree list --porcelain -z
             skip records with `bare` or `prunable`; skip if not os.path.isdir(path)
 3. REFS  <- for-each-ref (§5.1 G3), ref_exists(BASE) precheck first
 4. PRS   <- probe_forge()   (optional, own >=300 s cache)
 5. JOBS  <- probe_jobs()    (optional, 60 s cache)

PER-WORKTREE PHASE  (owned worktrees only; ThreadPoolExecutor(scan.workers=8))
 6a. MB        <- _git(w,"merge-base",BASE,"HEAD")            skip if BASE is None
 6b. committed <- _git(w,"diff","--name-only","--no-renames","-z",MB,"HEAD") if MB else {}
 6c. (branch, dirty) <- parse(_git(w,"status","--porcelain=v2","-z","-b","-uall"))
 6d. changed[w] <- committed | dirty

ROLLUP (pure, no I/O)
 7. F[t] = union of changed[w] over t.worktrees,  minus ignored()
    D[t] = union of dirty[w]   over t.worktrees,  minus ignored()
 8. ubiquity[p] = |{ t : p in F[t] }|
 9. considered = [t for t in threads if F[t]]
    demote_at  = max(4, int(0.5 * len(considered)) + 1)
    ubiquitous = { p : ubiquity[p] >= demote_at }

PAIRWISE  O(n^2) -- measured free: 378 pairs in 0.0001 s at n=28
10. for each unordered pair (a,b):
      OV = F[a] & F[b];  S = OV - ubiquitous;  DEM = OV & ubiquitous
      if not S: continue
      D2 = S & D[a] & D[b]          # both sides uncommitted  -> worst
      D1 = (S & (D[a] | D[b])) - D2 # one side uncommitted
      emit {a, b, files: sorted(S), demoted_files: sorted(DEM),
            both_dirty: D2, one_dirty: D1,
            severity: SEVERITY(col[a], col[b], S, D2, D1)}

BADGES
11. per-thread job liveness (§5.2)
12. stale / dangling blocked_by (§6.5)
13. write cache/collisions.json  (the SessionStart hook READS this; see §7)
```

**Three-dot, computed explicitly.** `BASE...HEAD` ≡ `merge-base BASE HEAD .. HEAD`; compute the merge-base explicitly so it can be cached and its empty case detected.

| branch | two-dot `BASE..HEAD` | three-dot | explicit `MB..HEAD` |
|---|---|---|---|
| census-integration | 1072 | **0** | 0 |
| biologist-peaks-distal | 769 | **8** | 8 |
| mhb-agent-demo | 139 | **5** | 5 |
| ui-redesign | 84 | **0** | 0 |

Two-dot answers "what differs between main's tip and this branch" — i.e. mostly *what main did* — and builds a 1633-file noise wall whose top entries are literally main's newest commits.

**`--no-renames` is mandatory, not an optimisation.** Re-measured on a 1700-file diff: `--no-renames` 1700 files / 0.168 s vs `-M` 1506 files / 1.589 s (**9.5×**, not the originally claimed 26× — that mixed a cold and a warm run). `comm`: 194 paths lost by `-M`, **0 gained** ⇒ strict superset. It is also more *correct*: if A renames `foo.py`→`bar.py` and B edits `foo.py`, `-M --name-only` reports only `bar.py` and the collision is missed. And git enables rename detection **by default** since 2.9 (verified `diff.renames` is unset here yet `-M` is the effective behaviour), so omitting the flag silently gets the slow, lossy path.

**`-uall` unconditionally.** **[RECONCILED — two measurements that looked contradictory]** render measured a **3.5×** cost (8.04 s → 2.30 s) and argued for a config knob; collisions measured **1.7%** (8.65 s vs 8.50 s) and argued the knob is worthless. Both are right about different comparisons: `-uno` is 3.5× faster than normal, `-uall` is only 1.7% slower than normal. Together they kill the knob: use `-uall` (complete dirty sets for 1.7%), never `-uno` (3.5× faster but destroys the headline feature). Heavy output dirs are gitignored and skipped either way. Per-call `timeout` is the only guard.

**Rename tokens:** in `--porcelain=v2 -z`, a renamed entry is followed by the origin path as the **next** NUL token. Consume it and add both paths. No live worktree has one, so this is format-derived — unit-test it against a fixture; a bug here desynchronises the whole token stream for that worktree.

### 6.2 Noise filtering — with the real measured numbers

Three-dot union over 64 worktrees: **28 non-empty**, **539 distinct files**, ubiquity histogram `{1: 527, 2: 12}` → **max ubiquity 2 of 28 threads (7%)**. 15 worktrees dirty. **There is no noise wall once three-dot is used.**

**[REVERSAL — the anti-result that decided the default ignore list.]** Adding the "obvious" `docs/**, analysis/**, examples/**, *.md, *.html, *.csv` drops the collision count **4 → 2** and destroys both the 9-file `docs/manuscript/` collision and the `docs/design` one — exactly the "two agents editing the paper" interference the user cares about. **Do not default-ignore docs or markdown.** The default list contains only lockfiles, binaries and build caches:

```
**/*.lock  **/package-lock.json  **/poetry.lock  **/uv.lock  **/Pipfile.lock
**/yarn.lock  **/pnpm-lock.yaml  **/Cargo.lock  **/go.sum
**/*.png  **/*.jpg  **/*.jpeg  **/*.gif  **/*.pdf  **/*.svg  **/*.ico
**/*.h5  **/*.h5ad  **/*.npz  **/*.npy  **/*.pkl  **/*.parquet  **/*.zip  **/*.pptx
**/__pycache__/**  **/node_modules/**  **/dist/**  **/build/**  **/*.egg-info/**
**/.DS_Store  **/*.pyc
```
Anything language- or layout-specific goes in `collisions.ignore_globs_extra`. **[RECONCILED]** The replaceable `collisions.ignore_globs` key is **removed from the user-facing schema** — deep-merge replaces lists, so a user adding one pattern would silently lose all 30 defaults and get a flood of false positives. Only the additive twin exists.

**Documented blind spot, stated at the config site, not buried:** `.png` is the single most common extension in the three-dot union (**204 of 539 files**) and `analysis/` the largest top-level dir (269 files), so two threads regenerating the same figure set will **not** be flagged. Deliberate — binary conflicts are not diff-resolvable.

**[REVERSAL — a silent-total-failure bug in the obvious matcher.]** `"|".join([])` is `""` and `re.compile("").match(x)` is **truthy**, so an empty sub-list makes `ignored()` return True for every path and the board silently reports zero collisions:

```python
def build_ignore_matcher(globs):
    globs = list(globs or [])
    if not globs:
        return lambda p: False
    base = [g[3:] for g in globs if g.startswith("**/") and "/" not in g[3:]]
    BR = re.compile("|".join(fnmatch.translate(g) for g in base)) if base else None
    FR = re.compile("|".join(fnmatch.translate(g) for g in globs)) if globs else None
    def ignored(p):
        if BR is not None and BR.match(os.path.basename(p)): return True
        return FR is not None and bool(FR.match(p))
    return ignored
```
Blocking unit test: `assert build_ignore_matcher([])("any/path.py") is False`. Cost: precompiled regex **28.9 ms** vs fnmatch 79.6 ms for 539 paths × 31 globs — that is ~2% of a 1.36 s scan, so use the regex but do not call it a hot path; the reason to fix it is the empty-list bug.

**Ubiquity valve — the portability net.** On this repo (28 considered) `demote_at = 15`, `ubiquitous = {}` — it correctly **never fires** and all 4 collisions survive. On a synthetic 12-thread project where every thread edits CHANGELOG/README/config it cuts colliding pairs from **66/66 to 21/66**, demoting exactly those 3 files. Both constants are therefore **unvalidated against a real noisy repo**; log `demote_at=N, demoted=K` on every render so drift is visible and they can be retuned on the first non-agenticCRE project. Demoted files render collapsed, never silently dropped.

### 6.3 Severity — deterministic, first match wins

`LIVE = {ACTIVE, BLOCKED, IN REVIEW}`.

| # | Condition | Severity |
|---|---|---|
| R0 | `S` empty | `NONE` (not emitted) |
| R1 | `col[a] == DONE` or `col[b] == DONE` | `LOW` |
| R2 | `|D2| >= 1` and both in `LIVE` | **`HIGH`** |
| R3 | `|D1| >= 1` and both in `LIVE` | `MEDIUM` |
| R4 | both in `LIVE` | `MEDIUM` |
| R5 | exactly one in `LIVE` | `LOW` |
| R6 | otherwise | `LOW` |

`|S|` never crosses a severity boundary; it orders cards **within** a band (desc `|S|`, desc `|D2|`, then alphabetical `(a,b)` for a total order). `severity()` is pure and total — it *consumes* derived status and never computes it.

**Why R2 is the top band:** the two real source collisions here are both dirty-only on one side. `src/agenticcre/agent.py` — `agent-architecture-design` (**uncommitted only**) × `async-ism-guard` (committed). `src/agenticcre/mcp/server_runner.py` — `agent-architecture-design` (**uncommitted only**) × `crested` (committed). A committed-diff-only scan finds **neither**. This is the empirical justification for the whole dirty-union model and for `-uall`.

### 6.4 Squash-merge — the residual gap, deliberately accepted

Three-dot is self-cleaning only under **merge commits** (this repo's style, hence `census-integration` 1072 → 0). Under **squash merge** — GitHub's default for many teams — the merge-base stays at the old fork point and a fully landed branch reports its complete changed set forever. Verified: after `git merge --squash` and a fetch, the branch still returns `src/mod1.py src/mod2.py`, and `merge-base --is-ancestor` reports NOT merged.

**[REVERSAL — `git cherry` is cut.]** collisions proposed a gated 5th call; signals measured `git cherry` at **2.25 s** and had already excluded it from the render path. Decided: use `gh pr list --state merged` (G4b — free, shares the already-cached forge call) to set `landed`, raise the `needs_attention` reason *"PR #<n> merged — mark this thread done"*, and let rule **R1** (`DONE → LOW`) absorb the rest. When the forge is unavailable, `landed` is simply unknown and a squash-merged thread over-reports until the user marks it done — an acceptable, visible degradation with a one-word fix, versus a 2.25 s/branch probe on the hot path.

### 6.5 Inverse signal — stale `blocked_by`

```python
def stale_blocks(threads):
    out = []
    for tid, t in threads.items():
        if t.get("done"): continue
        for dep in t.get("blocked_by", []):
            d = threads.get(dep)
            if d is None:       out.append((tid, dep, "MISSING"))
            elif d.get("done"): out.append((tid, dep, "DONE"))
    return out
```
`DONE` → badge *"unblocked: <dep> is done"*. `MISSING` → badge *"blocked_by references unknown thread <dep>"* (and does **not** block, per §3.3 rule 2). A DFS detects `BLOCK_CYCLE`, which both badges and guards transitive rendering against infinite recursion. Pure dict traversal, O(edges), no I/O — the highest value-per-line in the whole signal layer.

### 6.6 Explicitly dropped

Generic "same results directory" contention: worktrees are distinct directories, so `results/` in A is not `results/` in B — flagging it is a false positive by construction, and `find -maxdepth 2 -type l` found no symlinks to shared output trees. Also dropped: shared job-stdout-path detection (never observed firing; both live jobs wrote to `/dev/null`), GPU queue contention as a card (fixed LOW ⇒ can never demand action; it becomes the liveness badge instead), and `collisions.shared_paths` (opt-in, empty, unexercised, and the one place absolute HPC paths would leak into a project-agnostic tool).

---

## 7. Hooks

### 7.1 Coverage boundary — read this first

**RESOLVED EMPIRICALLY 2026-07-27 (OQ1 closed).** `claude_agent_sdk` unconditionally appends `--setting-sources` and passes the **empty string** when `ClaudeAgentOptions.setting_sources is None`, which is the default — re-confirmed against the **installed** SDK **0.1.45** (the version agenticCRE pins), `subprocess_cli.py`. But the same file also emits `--plugin-dir` for every entry in `options.plugins`, and **that path is not settings-gated**. Full matrix, measured with a throwaway probe plugin logging every fire, in an isolated `CLAUDE_CONFIG_DIR` (the real user config was verified uncontaminated afterwards):

| launch path | plugin via `--plugin-dir` / `options.plugins` | plugin via marketplace (`enabledPlugins`) | filesystem hook (`settings.local.json`) |
|---|---|---|---|
| `claude -p` (no flag) | ✅ fires | ✅ fires | ✅ fires |
| `claude -p --setting-sources ""` | ✅ **fires** | ❌ silent | ❌ silent |
| **SDK, default** (`setting_sources=None`) | ✅ **fires** | ❌ silent | ❌ silent |
| SDK, `setting_sources=["user","project","local"]` | ✅ fires | ✅ fires | ✅ fires |

Both `SessionStart` and `SessionEnd` fired in every ✅ cell. The CLI `init` event confirms the mechanism: a `--plugin-dir` plugin is reported as `"source":"abdtest@inline"` — enabled by the flag, not by a settings file — which is exactly why it survives `--setting-sources ""`, while a marketplace plugin (whose `enabledPlugins` entry lives in `settings.json`) does not.

**Consequences, revised.** The pessimistic reading — "hooks cannot cover SDK sessions" — is **wrong**, but so is assuming the marketplace install covers them. Precisely:

1. Interactive `claude` and `claude -p`: the marketplace install covers everything. No action.
2. **SDK-launched sessions get nothing from the marketplace install.** In this repo that is every headless sbatch run — the multi-day agents the board most needs to track.
3. The fix is **one line in the launcher**, and there are two forms. Prefer the first:
   - `plugins=[{"type":"local","path":"<plugin root>"}]` — **surgical.** Loads only `agent-board`, leaves `setting_sources` at its isolated default, and changes nothing else about the headless run.
   - `setting_sources=["user","project","local"]` — **broad.** Re-enables the user's entire settings surface (CLAUDE.md, every other hook, permissions) for a run that was deliberately isolated. Only choose this if the launcher wants that anyway.
4. `abd doctor` greps the project for `claude_agent_sdk` / `ClaudeAgentOptions`, and when it finds a launcher with neither `plugins=` nor `setting_sources=`, prints the exact `plugins=[...]` line to add, with the plugin root already resolved.
5. **Hooks remain a convenience layer, not a correctness dependency** — unchanged, and for an independent reason: hooks do not fire on SIGKILL or a dropped SSH connection either. All derived state is recomputed at render; the CLI/skill is the only guaranteed write path.

The SDK's `HookEvent` union still does not include `SessionStart`/`SessionEnd`, so in-process programmatic hooks are not an alternative — the plugin path above is the mechanism.

### 7.2 Exact `hooks/hooks.json` (plugin — the primary install)

```json
{
  "description": "agent-board: inject the active thread card at session start; snapshot at session end.",
  "hooks": {
    "SessionStart": [
      { "matcher": "startup|resume|fork|clear",
        "hooks": [ { "type": "command",
          "command": "\"${CLAUDE_PLUGIN_ROOT}/bin/abd\" hook session-start 2>/dev/null",
          "timeout": 5,
          "statusMessage": "agent-board: loading thread card" } ] }
    ],
    "SessionEnd": [
      { "matcher": "prompt_input_exit|logout|other|bypass_permissions_disabled",
        "hooks": [ { "type": "command",
          "command": "\"${CLAUDE_PLUGIN_ROOT}/bin/abd\" hook session-end 2>/dev/null",
          "timeout": 15,
          "async": true } ] }
    ]
  }
}
```

**[REVERSAL — matchers are NOT meaningless for these events.]** Verified live with three matched entries: `claude -p` (source=startup) fired only `matcher:"startup"`; `claude -c -p` (source=resume) fired only `matcher:"resume|fork"`. Alternation works. Two consequences: `compact` is deliberately **excluded** from SessionStart so a freshly-compacted context is not re-charged for the card (this answers, for free, an open question that was otherwise unresolved); and `clear`/`resume` are **excluded** from SessionEnd because they are mid-life events — an unmatched SessionEnd writes a bogus "session ended" snapshot every time the user types `/clear`. Value sets: `source ∈ {startup, resume, clear, compact, fork}`; `reason ∈ {clear, resume, logout, prompt_input_exit, bypass_permissions_disabled, other}`.

**[REVERSAL — `async: true` was missed and it makes SessionEnd free.]** Measured with a 3-second SessionEnd hook: sync 6440 ms session wallclock vs **4397 ms** with `async: true` (= the unhooked baseline), with the hook completing 3 s later in the background. Use it on **SessionEnd only** — async stdout is ignored, and SessionStart's stdout is the entire point.

**`Stop` is cut.** It fires once per assistant turn, multiplying the write rate (and therefore lost-update exposure) by ~50× for no signal `SessionEnd` does not already carry, and its exit 2 *blocks* the turn. `SessionStart`/`SessionEnd` exit 2 only prints stderr.

Hooks **merge** across managed / user / project / local / plugin scopes — this is explicitly documented for hooks, not merely inferred, so installing is purely additive. `${CLAUDE_PLUGIN_ROOT}` is verified real (32 occurrences in the 2.1.220 binary) and verified **absent** from the Bash tool environment, so it is a Claude-Code-side substitution only.

### 7.3 Fallback install — `abd install-hooks --scope local`

Writes the same two entries into `<repo>/.claude/settings.local.json` with `${CLAUDE_PLUGIN_ROOT}` replaced by the resolved absolute path. Merge only the `hooks` key, preserve existing arrays, be idempotent by detecting an existing agent-board entry. Rejected alternatives: project `settings.json` (committed — forces the tool on collaborators and ships into a public repo) and user `settings.json` (fires in every repo, opt-out).

**[REVERSAL — do not assume `settings.local.json` is gitignored, and never touch `.gitignore`.]** `git check-ignore -v` in this repo returns `/home/<u>/.config/git/ignore:1:**/.claude/settings.local.json` — it is ignored by this **user's global** file, not by anything in the repo. On a fresh clone by anyone else it is **not** ignored. And appending to `.gitignore` modifies a **tracked** file, which is precisely the unrequested diff that gets committed into a public repo. Correct remedy:

```sh
git check-ignore -q .claude/settings.local.json ||
  printf '.claude/settings.local.json\n' >> "$(git rev-parse --git-common-dir)/info/exclude"
```
`info/exclude` is repo-local, per-clone, and can never be committed. Print what was done.

### 7.4 SessionStart behaviour

```
argv[1] : "session-start"
stdin   : {"session_id","transcript_path","cwd","hook_event_name","source",…}
stdout  : {"hookSpecificOutput":{"hookEventName":"SessionStart",
           "additionalContext":"<agent-board-thread>…</agent-board-thread>"}}
exit    : ALWAYS 0
budget  : < 150 ms p95, enforced by a CI benchmark. No network, no gh, no squeue,
          no `git` subprocess at all. Cached derived state only.
```

1. `json.loads(stdin)` in a try (`{}` on garbage).
2. **A payload with no `cwd` key is a NO-OP.** Never fall back to `os.getcwd()` — implementing it that way made empty stdin emit a card, contradicting the "all no-op paths produce zero stdout" contract.
3. Resolve the common dir in **pure Python** (§4.1). No subprocess.
4. `threads/` absent → silent exit 0. This is the zero-cost path for every un-opted repo.
5. Select the thread. **[REVERSAL — longest-prefix on `cwd` alone is insufficient]**: the SessionStart `cwd` is where `claude` was *launched*, not where the agent later works, so a user launching from the main worktree while the agent operates in a linked worktree gets no card or the wrong card — silently defeating locked decision #7. Order:
   1. `ABD_THREAD` env var
   2. `<common>/agent-board/active-thread` pin (written by `abd thread use <id>`)
   3. longest-prefix match of `realpath(payload.cwd)` against each thread's `worktrees[].path`
   4. longest-prefix match against `CLAUDE_PROJECT_DIR`
   5. exactly one non-DONE thread exists → use it
   6. otherwise → inject a one-line disambiguation prompt; **never guess**
6. Build the card: title, id, DONE/PARKED banner, GOAL, NEXT ACTION, BLOCKED BY (+ "do not assume resolved"), ISSUES, HIGH-severity collisions read from `cache/collisions.json` (ignored if mtime > 24 h), last 10 events, and a closing instruction to update the thread before finishing.
7. Truncate to 4000 chars; **single** `sys.stdout.write(json.dumps(...))`. Claude sniffs the first character — a leading `{` that is not valid JSON is silently discarded (`[DEBUG] Hook output does not start with {, treating as plain text` appears 7× in the captured debug log). Never hand-roll JSON escaping; multi-line goals and embedded quotes round-trip fine through `json.dump`.

**Collisions are read from cache, never computed** — the scan costs hundreds of ms. **`abd board` owns writing `cache/collisions.json` on every render**; the SessionEnd hook does **not**. If the board is never run, HIGH collisions stop appearing after 24 h — that ownership is assigned here explicitly.

**Bug fixed:** `"…: %s" % t.get("title") or t.get("id")` parses as `("…%s" % title) or id`; the left operand is always non-empty so the fallback is dead code. Verified output against a title-less thread: the literal header `## agent-board thread: None`. Correct: `"%s" % (t.get("title") or t.get("id") or "(untitled)")`. Unit-test it.

**Nudge** (~3 lines, emitted only if: `threads/` exists AND cwd is a git worktree AND no thread owns it AND ≥ 1 thread exists AND no stamp for this worktree in 7 days). Write the stamp *before* emitting so a crash cannot nag-loop. Stamp key is `sha1(realpath(wt_root))[:16]` — **not** the last 120 chars of the mangled path, which collides for worktrees sharing a long suffix (plausible under a `.../worktrees/<name>` convention) and permanently silences one.

### 7.5 SessionEnd behaviour

Appends **one line** to `events/<host>.jsonl`. **It never takes a lock and never touches `thread.json`** — this is the whole payoff of moving events out of the thread record (§3.1). Reduced to the fields that cannot be recomputed:

```json
{"ts":"2026-07-27T20:21:03Z","kind":"session_snapshot","actor":"hook",
 "session_id":"…","host":"login-02","worktree":"/abs/realpath",
 "reason":"prompt_input_exit","head":"427c34d"}
```
One git call (`rev-parse --short HEAD`, timeout 2 s); missing or failing git simply omits `head`. `head` is a historical anchor — where the session left off. ~40 ms, and **0 ms perceived** thanks to `async: true`.

Verified: SessionEnd **does** fire on a normal interactive exit (driven through a real pty with `script -qec`, `/exit` → both hooks logged, terminal printed `Session terminated.`). It does **not** fire on SIGKILL or a dropped SSH connection; that loss is acceptable because snapshots are a timeline convenience and all derived state is recomputed at render.

### 7.6 Fail-open wrapper and kill switches

**[RECONCILED]** The hooks investigation measured the generated sh wrapper at 41 ms vs 30 ms direct python vs a 26 ms bare-interpreter floor — ~11 ms (27%) of total cost for ~4 ms of useful work — and could not justify it, since a non-zero exit cannot block these events and Claude's own `timeout` is a precise ceiling (a 4 s hook with `timeout: 1` took 5.05 s vs 8.82 s unbounded). Decided: **no separate generated wrapper.** `bin/abd` already exists, already resolves the interpreter, and already exits 0 on the `hook` subcommand when no interpreter is adequate; stderr suppression comes free from `2>/dev/null` in the command string (commands run through `/bin/sh -c`). Baked absolute paths are avoided entirely because `${CLAUDE_PLUGIN_ROOT}` is substituted at call time — which also removes the "copied settings.local.json between machines silently breaks" failure mode.

Fail-open is enforced in Python, first thing:

```python
def hook_main(argv):
    try:
        for v in ("1", "true", "TRUE", "yes", "YES"):
            if os.environ.get("ABD_DISABLE") == v: return 0
        if os.path.exists(os.path.expanduser("~/.agent-board-DISABLED")): return 0
        _reconfigure_stdout()          # utf-8 + errors="replace", BEFORE any output
        ...
    except BaseException:
        return 0                       # print nothing, never fail a session
```

**[REVERSAL — the kill-switch footgun]** `[ -n "${ABD_DISABLE:-}" ]` is true for **any** non-empty value, so `ABD_DISABLE=0` — the natural way to re-enable — silently disables the tool, and it fails silently so the user never learns why cards stopped appearing. Match an explicit allow-list instead.

**[REVERSAL — encoding is a session-breaking bug, not a file concern.]** Verified: under `LC_ALL=C`, `sys.stdout.encoding` becomes `ANSI_X3.4-1968` and printing a title containing `é` raises `UnicodeEncodeError` and exits 1 with a traceback. The SessionStart hook's entire job is printing, and the design's own examples use `→`. `sys.stdout.reconfigure(encoding="utf-8", errors="replace")` at every entry point is mandatory — and is unconditionally available given the 3.8 floor.

| kill switch | scope | cost |
|---|---|---|
| `export ABD_DISABLE=1` | shell | ~4 ms no-op |
| `touch ~/.agent-board-DISABLED` | machine-wide, no file edits | ~4 ms |
| `"disableAllHooks": true` in any settings file | all hooks, that scope down | 0 |
| remove the `enabledPlugins` entry / delete the `hooks` block | project | 0; the file watcher picks it up with no restart |
| `claude --bare` or `claude --safe-mode` | one run | 0 |

Inverse risk: an org-set `disableAllHooks` in `/etc/claude-code/managed-settings.json` (present and watched on this box) kills the tool and only managed settings can re-enable it — `abd doctor` must check for it.

**Platform support: Linux, macOS, WSL.** Windows is not supported in v1 (`#!/bin/sh` launcher); the failure would be a silent no-op, so say so.

---

## 8. Interfaces

### 8.1 CLI surface

```
abd board [FILTER...]                      one-shot board; FILTER = substring on id/title/worktree
    --watch [SECS]                        default 15, floor 15; worker-thread refresh; Ctrl-C / q exits
    --json                                derived board as JSON (scripting + golden tests)
    --html PATH                           self-contained export
    --column {ACTIVE,IN REVIEW,BLOCKED,PARKED,DONE}
    --all                                 include worktrees owned by no thread (~2.5 s at 64)
    --unattributed                        on-demand list of jobs matching no thread
    --width N  --ascii  --color / --no-color
    --root PATH  --store PATH
    --backend {auto,rich,plain}           HIDDEN: golden-test hook
    --check-width                         HIDDEN: test hook

abd show <id> [--json]                     detail: worktrees, event timeline, jobs, attention reasons

abd thread new  --title T [--id ID] [--goal G] [--worktree PATH]... [--issue N]...
                                          [--job-prefix P]
abd thread set  <id> [--title T] [--goal G] [--next-action S] [--blocked-by ID]...
                                          [--clear-blocked-by] [--add-worktree PATH]
                                          [--rm-worktree PATH] [--issue N]... [--job-prefix P]
abd thread park <id> [--reason S]
abd thread done <id>
abd thread reopen <id>
abd thread archive <id>
abd thread use <id>                        writes the active-thread pin

abd event add <id> --kind K --text S       takes the O_EXCL lock (safe from compute nodes)

abd hook {session-start|session-end}       stdin JSON; always exit 0
abd init [--force]
abd doctor [--json]
abd install-hooks --scope {user,project,local}
abd export PATH  |  abd import PATH         thread JSON + events, for a re-clone
abd --version
```

Every mutating verb takes the lock; `TbLockTimeout` → **rc 75** with `thread busy, retry`. `signal.signal(signal.SIGPIPE, signal.SIG_DFL)` guarded by `hasattr` — verified `… --width 240 | head -1` raises `BrokenPipeError` (and does not at 120 / 6251 bytes); the correct behaviour is exit 141 under `head`.

Colour resolution, implemented in exactly one function (**[REVERSAL]** — it was specified and never implemented; a grep for `NO_COLOR|CLICOLOR|isatty` returned nothing, and the implemented flag was `--color` default-OFF, the inverse of the spec):

```python
if os.environ.get("NO_COLOR") is not None:                    use_color = False  # presence-based
elif os.environ.get("CLICOLOR_FORCE") not in (None, "0"):     use_color = True
else:                                                          use_color = sys.stdout.isatty()
# --color / --no-color override
```

Width: `--width` wins; else `shutil.get_terminal_size((120, 40))`; if `not isatty()` and `--width` unset, clamp to a documented **100**. **[REVERSAL of the claim "only `get_terminal_size` is reliable"]** — in the non-tty measurement it returned `columns=120`, which was the *fallback echoed back*, not a detection. The defensible statement is: *`shutil.get_terminal_size(fallback)` is the only probe that never raises; it consults `COLUMNS` then `ioctl(TIOCGWINSZ)` and returns the fallback verbatim in a non-tty. Do not use `stty`/`tput`.*

### 8.2 TUI architecture

One layout engine, two thin emit backends:

```python
def render_board(threads, width, *, ascii_mode=False, meta=None) -> List[List[Span]]
def emit_plain(line: List[Span], pal: Dict[str, str], color: bool) -> str
def emit_rich (line: List[Span], console: Console) -> Text     # Console(width=width, …)
```
`render_board` is the **only** code that computes geometry — header, lane rules, cards, collisions, DONE footer. rich owns *only* colour downsampling, `NO_COLOR` handling and `Live`; it must never call `console.rule()` and never re-derive widths.

**[REVERSAL — backend drift is not hypothetical, it was already present.]** A byte-compare of `--backend rich` vs `--backend plain` in the prototype **differed at every width**: 80 → 66 vs 53 lines, 120 → 60 vs 47, 200 → 51 vs 38, 240 → 52 vs 39. The rich path dropped the header's right-hand metadata, dropped the DONE section, substituted `console.rule()` for the lane bars, recomputed `cardw` **without remainder distribution** (reintroducing the exact off-by-one the plain path had fixed), and **silently ignored both `--layout` and `--ascii`**. Blocking CI test from day one:

```python
for w in (80, 120, 200, 240):
    for a in (False, True):
        b = render_board(BOARD, w, ascii_mode=a)
        assert "\n".join(emit_plain(l, PAL, False) for l in b) == strip_ansi(render_via_rich(b, w))
```
Plus: every CLI flag must change the output of **both** backends or be explicitly listed as backend-agnostic.

Responsive rule (independently re-measured: no line exceeds the target and max == target at 80/100/120/160/200/240):
```python
GUT, CARD_W_PREF = 2, 58
ncols = max(1, (width + GUT) // (CARD_W_PREF + GUT))
avail = width - GUT * (ncols - 1)
cardw = avail // ncols
rem   = avail - cardw * ncols
colw  = [cardw + (1 if i < rem else 0) for i in range(ncols)]
```
Strip trailing whitespace from every emitted line.

**Horizontal lanes only. `--layout columns` is CUT.** Measured at 200 cols: `columns` = 7193 chars, **61% whitespace**, 21–24 trailing-whitespace lines; `lanes` = 4917 chars, **28% whitespace**, 0–2. Terminal height scrolls; width does not. Cutting it removes ~30 lines, one flag, one silent no-op bug and half the golden-test matrix.

**Glyphs — no East-Asian-width class W or F**, so a badge never shifts a card border.

**[CORRECTION 2026-07-28]** This rule previously read "class N or Na only", which
was both stricter than needed and internally incoherent. `cw()` counts only W and
F as two cells, and **every card frame character is class A** (U+2500 U+2502
U+256D U+256E U+2570 U+256F U+2501 — all measured A), so a table of ~120 class-A
frame cells per card cannot coexist with a ban on class A in a 15-glyph table.
Class A renders one cell outside a CJK locale, and a CJK locale auto-routes to the
ASCII table. The N/Na form wrongly rejected `…` U+2026 and `·` U+00B7 — both used
throughout the mockup below. `⛔` U+26D4 remains banned: it is class W and `cw()`
measures it at 2, which was the original real bug.

| role | glyph | U+ | ascii | | role | glyph | U+ | ascii |
|---|---|---|---|---|---|---|---|---|
| ok / merged | `✓` | 2713 | `v` | | collision | `‼` | 203C | `!!` |
| warn | `⚠` | **26A0** | `!` | | ahead / behind | `▴` `▾` | 25B4/25BE | `+` `-` |
| bad | `✕` | 2715 | `x` | | dirty | `▪` | 25AA | `*` |
| live job | `⣿` | 28FF | `*` | | logo | `⬢` | 2B22 | `#` |
| needs attention | `⚑` | 2691 | `!` | | ellipsis | `…` | 2026 | `...` |
| blocked | `⊘` | 2298 | `#` | | separator | `·` | 00B7 | ` \| ` |
| worktree | `▸` | 25B8 | `>` | | next action | `⏵` | 23F5 | `>>` |

**[REVERSAL ×2]** (i) `⛔` U+26D4 is class **W** (2 cells) — banning it was a real alignment fix. (ii) The originally-proposed `warn` glyph `▲` U+25B2 is class **A**, violating the table's own rule one row below the fix; replaced with `⚠` U+26A0, verified class N. Import-time assertions so it cannot regress:
```python
assert all(unicodedata.east_asian_width(c) in ("N","Na") for g in GLYPH.values() for c in g)
assert "\ufe0f" not in "".join(GLYPH.values())          # VS16 makes anything class A
assert len({GLYPH[k] for k in SEMANTIC}) == len(SEMANTIC)   # unique glyph per state
```
Residual risks the rule does **not** cover, labelled as unsolved: `‼`, `⏵` and `⚠` are Emoji=Yes/EPres=No, and terminals that widen emoji-capable codepoints render them 2 cells despite EAW=N (`unicodedata` cannot detect this); and leverage is poor anyway — ~2 semantic glyphs vs ~120 class-**A** frame cells (`─ │ ╭ ╮ ╰ ╯`) per card. `east_asian_width` is locale-independent (verified `LANG=ja_JP.UTF-8` still reports `─` as A), so the process cannot self-detect. The real mitigation is ASCII: auto-enable when `(LC_ALL or LC_CTYPE or LANG or "")` matches `^(zh|ja|ko)` or when `sys.stdout.encoding` is not utf-8; `ABD_ASCII=1` overrides. **Untested — no CJK locale available here.**

**`--ascii` must actually be ASCII.** **[REVERSAL]** The prototype's `--ascii` output still contained `·` U+00B7 and `…` U+2026 (a hardcoded `ell="…"` default in `clip()`), so `PYTHONIOENCODING=ascii … --ascii` raised `UnicodeEncodeError` and exited 1 — failing in exactly the scenario the flag exists for, and the documented auto-fallback would route users straight into a traceback. Ellipsis and separator come from the active glyph table. Blocking test: `assert all(ord(c) < 128 for c in board_str(w, ascii_mode=True))` for w ∈ {80,120,200,240}.

**Palette** (≤ 3 semantic hues; state is carried by glyph, never hue alone — greyscale relative luminance of `ok` .544 vs `warn` .523 is near-identical). Dark on `#14111f`: `ok #3ddc97` CR 10.52 · `warn #ffb000` 10.15 · `bad #e8563f` 5.16 · `chrome #c8a2ff` 8.91 · `txt #e8e3f5` 14.82 · `dim #a79fc2` 7.42. Light on `#ffffff`: `ok #00805F` 4.94 · `warn #9A6A00` 4.73 · `bad #5E1500` 13.26 · `chrome #5B36C0` 7.68. **Never reuse the dark hexes on white** — they score 1.77 / 1.83 / 3.60 / 2.09, all failing AA. **[REVERSAL]** The proposed `faint #7d759a` measures **CR 4.32 < 4.5** yet was used for DONE thread titles (content), so the promised startup validator would reject its own default: raise it to `#8f86ad` (≈5.0, verify before committing) or declare it decoration-only and forbid it for text. Run the WCAG+CVD checker over the **default** palette in CI, not only over user overrides.

**Refresh:** one-shot print-and-exit by default; `--watch` opt-in with a 15 s floor and a worker-thread refresh so the display never stalls. Plain-backend repaint is clear-screen (`\x1b[H\x1b[2J`), **not** cursor-up in place — line counts already vary 66/64/60/58/51/52 across widths and will vary across refreshes as jobs and dirty state change.

### 8.3 Board mockup — 120 columns, width-verified

Generated by the real layout rule and checked programmatically: **48 lines, max display width exactly 120, zero overflow.**

```
⬢ agent-board · agenticCRE · main@f361567 · fetched 3d ago                            5 open · ⣿2 live · ‼3 coll · 14:07
────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
━━ ACTIVE (3) ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
╭─ mhb-agent-demo ──────────────────────────────────── ⣿ ─╮  ╭─ agent-architecture ──────────────────────────────── ⚑ ─╮
│ MHB 16 hpf agent-native demo                            │  │ Agent architecture as-implemented audit                 │
│   4-step demo: pareto_rank + MasterReport 1.1 + fasta   │  │   reconcile docs/architecture with the SDK runtime      │
│ ⏵ rerun step 3 once job 35061 lands                     │  │ ⏵ split server_runner change out before it grows        │
│ ▸ mhb-agent-demo  ▴5 ▾12 ▪3   2h ago                    │  │ ▸ agent-architecture-design  ▴0 ▾104 ▪10  4d ago        │
│ ⣿ 2 jobs: 1 RUNNING (4h12m) 1 PENDING                   │  │ ‼ 2 collisions · async-ism-guard, crested               │
│ ‼ notochord-design · src/agenticcre/agent.py            │  │ ⚠ 10 dirty files, nothing committed in 4d               │
╰─────────────────────────────────────────────────────────╯  ╰─────────────────────────────────────────────────────────╯
╭─ artifact-backfill ─────────────────────────────────────╮
│ Backfill analysis/ artifacts for the preprint           │
│   promote figures + sequences from 6 worktrees          │
│ ⏵ coordinate docs/manuscript with manuscript-audit      │
│ ▸ artifact-backfill  ▴7 ▾31 ▪0   19h ago                │
│ ‼ manuscript-audit · 9 files docs/manuscript/           │
╰─────────────────────────────────────────────────────────╯
━━ IN REVIEW (1) ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
╭─ polygraph-failclose ─────────────────────────────── ✓ ─╮
│ PR #228 polygraph_score fail-closed (REC-001)           │
│   cut over to quick_ood_score; audit 25 runs            │
│ ⏵ waiting on review; 1 approval, mergeable              │
│ ▸ polygraph-failclose  ▴3 ▾8 ▪0   31h ago               │
│ ✓ PR #228 open · APPROVED · MERGEABLE                   │
╰─────────────────────────────────────────────────────────╯
━━ BLOCKED (1) ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
╭─ manuscript-audit ──────────────────────────────── ⊘ ⚑ ─╮
│ Manuscript <-> code audit follow-ups                    │
│   manuscript still describes the retired pre-SDK arch   │
│ ⏵ blocked: needs artifact-backfill figure paths         │
│ ▸ manuscript-drafts  ▴2 ▾86 ▪1   6d ago                 │
│ ⊘ blocked_by artifact-backfill (ACTIVE)                 │
│ ‼ artifact-backfill · 9 files docs/manuscript/          │
╰─────────────────────────────────────────────────────────╯
━━ PARKED (1) ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
╭─ notochord-design ────────────────────────────────── ⚠ ─╮
│ Notochord 16 hpf headless design run                    │
│   sbatch campaign; results/notochord_16hpf/             │
│ ⏵ resume after the demo lands                           │
│ ▸ notochord-design  ▴1 ▾515 ▪0   41d ago                │
│ ⚠ parked 2026-06-16 · no activity 41d                   │
╰─────────────────────────────────────────────────────────╯
━━ DONE (1) ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  ✓ ui-redesign · terminal UI violet theme + dashboard · closed 2026-07-02
────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
  ‼ 3 collisions · ⚑ 1 needs attention ·  r refresh  q quit  · derived 0.71s
```

At 80 columns the same engine yields one card per row at full width (max display width exactly 80, zero overflow):

```
⬢ agent-board · agenticCRE · main@f361567               5 open · ⣿2 · ‼3 · 14:07
────────────────────────────────────────────────────────────────────────────────
━━ ACTIVE (3) ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
╭─ mhb-agent-demo ───────────────────────────────────────────────────────── ⣿ ─╮
│ MHB 16 hpf agent-native demo                                                 │
│   4-step demo: pareto_rank + MasterReport 1.1 + fasta                        │
│ ⏵ rerun step 3 once job 35061 lands                                          │
│ ▸ mhb-agent-demo  ▴5 ▾12 ▪3   2h ago                                         │
│ ⣿ 2 jobs: 1 RUNNING (4h12m) 1 PENDING                                        │
│ ‼ notochord-design · src/agenticcre/agent.py                                 │
╰──────────────────────────────────────────────────────────────────────────────╯
```

### 8.4 HTML export

`abd board --html board.html` writes one self-contained file, verified at **10,765 bytes**: 0 `<script>`, 0 `src=`, 0 `<link>`, 0 `@import`, 0 `onload`/`onclick`/`javascript:`/`<iframe>`, 0 `://`; the only `url(` is the internal SVG marker `url(#ah)`; 169 start tags; the embedded SVG parses as valid XML.

**[REVERSAL — the success criterion was wrong.]** Counting `href = 0` as a win is pattern-matching: it makes PRs #220/#228 render as inert text, and an `href` runs no code, fetches no asset, and degrades to a dead link offline. Corrected invariant:

> **0 `<script>`, 0 `on*=`, 0 `javascript:`, 0 `src=`, 0 `<link>`, 0 `@import`. `href` to PR / issue / commit URLs is permitted and expected.**

Architecture: lanes as `grid-template-columns: repeat(auto-fill, minmax(320px,1fr))` (reflows to phone width with no media query); DONE collapse via native `<details><summary>`; theming via CSS custom properties + `@media (prefers-color-scheme: dark)`; `@media print { .card { break-inside: avoid } }`; the `blocked_by` graph as inline SVG with a ~60-line layered DAG (dedupe → longest-path layering bounded by `len(nodes)` for cycle safety → 4 barycenter sweeps → grid placement), cubic-Bézier edges, one shared `<marker id="ah">`, `<title>` tooltips, `.node:hover rect{stroke-width:3}`. Constants `NW,NH,HG,VG,PADX,PADY = 190,44,74,22,12,14`. No edge routing in v1 — insert Sugiyama dummy nodes before ~15 edges. No meta-refresh: the export is a shareable frozen snapshot, and auto-reloading a static file cannot show new data. The TUI equivalent of `href` is optional OSC 8 hyperlinks, gated on `isatty()`.

---

## 9. The skill

`skills/agent-board/SKILL.md`:

```yaml
---
name: agent-board
description: Open, update, park or close a agent-board thread, and show the board of parallel worktree efforts. Use at session kickoff, at wrap-up, or when the user asks "what am I working on", "show the board", "what's blocked", or wants to start/park/finish a named effort.
allowed-tools: [Bash(abd *), Bash(git *), Read, AskUserQuestion]
---
```

The Skill tool prepends `Base directory for this skill: <abs path>`, so SKILL.md hardcodes no path: *"the launcher is on PATH as `abd`; fallback `<base directory>/../../bin/abd`."* **Never** use the `` !`command` `` pre-fetch pattern — it runs in a separate `bwrap` sandbox that ignores `sandbox.enabled: false` and dies on RHEL8 with `pivot_root: Invalid argument` (reproduced again in this very session). Use an explicit "Step 0 — Gather Context" block of Bash calls.

### At kickoff — at most 2 commands

1. `abd board --json` to see whether a thread already owns this worktree. If the SessionStart card was injected, **skip this** — the context is already there.
2. If no thread owns it and the user is starting something new:
   `abd thread new --title "<8 words>" --goal "<1-2 sentences>" --worktree "$PWD"` and then `abd thread use <id>`.
3. If the card shows a `blocked_by` entry, **say so and ask before proceeding** — do not assume it resolved.

### At wrap-up — exactly 1 command

```
abd thread set <id> --next-action "<the single next concrete step, one line>"
```
Optionally add `--add-worktree`, `--issue`, `--blocked-by` **only if they actually changed**. If the effort is finished: `abd thread done <id>`. If it is going on ice: `abd thread park <id> --reason "<why>"`.

That is the entire writing burden: **one line of declared prose per session.** Everything else on the card — ahead/behind, dirty, PR, jobs, collisions, column, last activity — is derived. This minimalism is the whole point of the declared/derived split; if the skill ever grows a third mandatory write, the split has failed.

### What the skill must NOT do

- **Never** write `thread.json` directly, or with `Write`/`Edit`. Only `abd` may mutate; only `abd` takes the lock and bumps `rev`.
- **Never** record derived state — no "5 commits ahead", no "3 dirty files", no "PR is green" in `goal` or `next_action`. It is stale the moment it is written and the board already shows it.
- **Never** run `abd board` in a loop, or `--watch`, from inside an agent session.
- **Never** run a mutating git command on behalf of the board (`fetch`, `reset`, `worktree add`, `gc`).
- **Never** create a thread per worktree when one effort spans several — use `--add-worktree`.
- **Never** invent a `blocked_by` id. If unsure, list threads first; a dangling id raises a badge on someone else's card.
- **Never** mark a thread `done` because a PR merged. Merging raises a *suggestion*; the human decides.

---

## 10. Error handling & failure modes

Every row degrades. No row crashes, and no row can fail a coding session.

| Failure | Detection | Behaviour |
|---|---|---|
| no python ≥ 3.8 | launcher probe returns empty | `hook` → **exit 0, silent**; CLI → one line + rc 127 |
| `rich` absent | `import rich` raises | plain ANSI renderer (guaranteed path) |
| non-UTF-8 stdout / `LC_ALL=C` | `sys.stdout.encoding` | `reconfigure(errors="replace")` + auto `--ascii`; never a traceback |
| `SIGPIPE` under `head` | `BrokenPipeError` | `SIG_DFL` handler; exit 141 (correct CLI behaviour) |
| not a git repo | `rev-parse` non-zero | `abd`: "not in a git repository; set ABD_THREADS_DIR", rc 2. Hook: exit 0 |
| bare repo | `--is-bare-repository` | `main_worktree=None`; anchor on the common dir; bare/prunable records skipped |
| worktree directory deleted | porcelain `prunable`, or `isdir()` false | skip **before** any `git -C`; `⚠ missing worktree` badge on the card |
| detached HEAD | porcelain `detached` / `## HEAD (no branch)` | `branch=None`; no PR mapping; ahead/behind still computed vs base |
| base ref unresolvable | chain §2.5B returns `None` | banner *"set project.default_branch"*; **dirty-only** collisions; ahead/behind `?` |
| bad base ref in config | `ref_exists()` precheck | refuse to use it; fall through the chain. Without the precheck `for-each-ref` exits 128 with **zero rows** and the board goes totally blank |
| empty merge-base (orphan/shallow) | `merge-base` rc 1, empty | per-thread `base_unresolved`, dirty-only, badge. **Never** fall back to the empty-tree hash — that recreates the 1633-file noise wall |
| `gh` missing / unauthed / non-GitHub / no remote | real probe rc≠0, 4 distinct stderrs | `pr_state="unknown"`; IN REVIEW never derived; footer *"PR state unavailable — severities may be understated"* |
| `gh` hangs | timeout 10 s | serve stale cache with a `stale` marker |
| no scheduler | `which` miss (rc 127 in 0.001 s) | `⣿` rows vanish; no error card |
| scheduler wedged | timeout 3 s | `job probe timed out` — distinct from "no jobs" |
| `USER` unset | `os.environ.get` chain → `getpass.getuser()` | correct jobs instead of a silent 0-row `squeue -u ""` |
| lock held by a live writer | `O_EXCL` EEXIST, 5 s bounded wait | **fail open**, write, set `lock_bypassed:true` on the event, card warns *"last write bypassed the lock"* |
| lock leaked by a dead writer | age > 120 s + `os.kill(pid,0)` (same host) or re-confirmed identity | board shows `⚠ stale lock … [L to clear]`. **Agents never break locks** |
| `rev` changed under us | CAS check inside the lock | re-read, re-apply, retry ×3, then rc 75 `thread busy, retry` |
| corrupt / truncated `thread.json` | `load_thread` `_status` | card renders with a `⚠ corrupt` badge; other threads unaffected; **0 exceptions** across a 14-thread corruption corpus |
| partially-flushed event line | buffer does not end in `\n`, or `json.loads` fails | drop the fragment, skip the line (5.0% measured under live append); flag only if it persists across renders |
| ESTALE on NFS after rename | `errno.ESTALE` | 4 tries at 10/20/30 ms; then `estale_giveup` on that one field |
| new file invisible cross-node | — | `refresh_dir()` before every path-based open (29.55 s → 0.003 s on NFS) |
| `$TMPDIR` empty / cross-mount temp | — | temp always in `dirname(target)`; `tempfile.gettempdir()` elsewhere; **never** `os.environ['TMPDIR']` |
| `git status` would take index.lock | — | `--no-optional-locks` + `GIT_OPTIONAL_LOCKS=0` on **every** call (13/80 agent failures → 0/80) |
| 3+ subprocess timeouts in one pass | counter | halve `scan.workers`, mark the scan degraded, keep rendering |
| cold cache first render (est. 20–55 s) | elapsed | render the persisted snapshot instantly with a staleness stamp; refresh on a worker thread |
| SDK session (no hooks) | `--setting-sources ""` | no card, no snapshot. `abd doctor` warns; the CLI/skill path still works |
| hook throws anything | `except BaseException` | print nothing, `exit 0` |
| org sets `disableAllHooks` | `abd doctor` reads managed settings | report it; nothing else can re-enable |

---

## 11. Testing strategy

### 11.1 Unit-testable with a fixture repo (no network, no scheduler, no `gh`)

A `tmp_repo()` fixture builds throwaway repos with `git -C` only — **never `cd`**, and `set -euo pipefail` in any shell helper. This is not pedantry: during verification a `cd $TMPDIR/x` failed because **`$TMPDIR` is empty on this host**, so a subsequent `git init` re-initialised **inside the user's real main worktree** and landed two commits on `main` (fully repaired: `git reset --mixed`, files removed, user.name/email restored). Fixture hygiene is a safety requirement, not style.

Fixture variants to build, each of which killed a real bug:
1. main worktree + 2 linked worktrees, default branch `trunk`, no remote
2. **bare repo** + 2 linked worktrees (kills `dirname(common)`)
3. local branch `master`, remote default `trunk` (kills local-before-remote ordering)
4. a worktree whose directory has been `rm -rf`'d (`prunable`)
5. a detached-HEAD worktree
6. an orphan branch (empty merge-base)
7. a squash-merged branch
8. a submodule (kills the `/.git/modules/` slug bug)
9. a worktree nested at `<repo>/.claude/worktrees/<name>` (kills first-match job attribution)
10. a staged rename (kills the two-token `-z` parser)
11. a 14-file corruption corpus: empty, truncated, invalid UTF-8, `schema_version: 99`, unreadable mode, dangling `blocked_by`, title-less

Pure-function tests (no repo needed): `slugify`/id collisions; `build_ignore_matcher([]) → False`; ahead/behind parsed in the one helper against a known-asymmetric fixture (17/223); `severity()` truth table, all 7 rows; `column()` truth table including a dangling blocker and parked-beats-PR; `stale_blocks` on `{alpha: [beta, ghost], beta: done}` → `[(alpha,beta,DONE),(alpha,ghost,MISSING)]`; `cw()`/`clip()`/`pad()`.

Blocking invariant tests: `emit_plain == strip_ansi(emit_rich)` at 4 widths × ascii on/off; `all(ord(c) < 128)` in ascii mode; every glyph EAW ∈ {N, Na} and no VS16; WCAG AA over the **default** palette (both themes); the HTML invariant of §8.4; `release_thread_lock(None)` is a no-op (regression test for the demonstrated exclusion break); a SessionStart benchmark asserting p95 < 150 ms.

Concurrency tests, runnable on one node: 8 processes × RMW on one thread → all 8 mutations present; 8 appenders × 300 lines → 2400 lines, 0 corrupt; a reader tailing while a writer appends → 0 exceptions and 0 bad records surfaced; `atomic_write_json` interrupted → no `.tmp` left and the target still parses.

CI matrix: Ubuntu (`dash` for `bin/abd`, plus `bash`), macOS, python 3.8/3.12, `claude plugin validate --strict` on both manifests, and a **symlink install smoke test** (`ln -s bin/abd <scratch>/abd`, run under `env -i PATH=<scratch>:/usr/bin:/bin`, assert exit 0).

### 11.2 Needs the real environment (documented manual/HPC checklist)

Cross-node lock and append correctness (`--nodes=4 --ntasks-per-node=1 --cpus-per-task=1 --mem=512M --time=00:10:00`; all prior probes were I/O-bound at 7.6–11.1% CPU and < 28 MB RAM). `refresh_dir` single-shot visibility on NFS. ESTALE rate. The 64-worktree scan wall time at 8 vs 16 workers. A live `squeue` with real jobs — **the queue was empty during verification, so per-job `%Z`/state parsing is format-derived, not observed**. A repo with 50+ open PRs (unmeasured; `gh` is ~90% of cold global cost). A CJK locale (unavailable here). An old git (< 2.41) for the `%(ahead-behind:)` fallback (no old binary exists on this host).

### 11.3 Testing hooks without endangering a session

Never test against a repo you care about. Four layers, cheapest first:
1. **Pure stdin/stdout.** `echo '<payload>' | abd hook session-start` against a fixture threads dir. Assert exact stdout, exit 0. Covers every selection branch, garbage stdin, empty stdin, missing `cwd`, corrupt thread file, and the disambiguation prompt. No Claude Code involved.
2. **Adversarial stdin corpus:** `{}`, `` (empty), `not json`, `{"cwd":null}`, a payload with no `cwd` key (must be a **NO-OP with zero stdout**), a 1 MB payload, a title containing `é`/`→`/an embedded `"`, run under `LC_ALL=C` and `PYTHONIOENCODING=ascii`. Every case must exit 0 and either print nothing or print valid JSON.
3. **Throwaway repo + throwaway Claude session.** `git init` a scratch repo, `abd install-hooks --scope local`, run `claude -p "say ok"`, assert the fired-log. This is how the SDK `--setting-sources ""` finding and the matcher behaviour were established. Keep `ABD_DISABLE=1` exported in your own shell while iterating.
4. **Blast-radius rehearsal:** with a stub `abd` that `exit 1`s, that hangs 60 s, and that prints 1 MB of garbage, confirm the session still starts and ends. Then confirm each kill switch in §7.6 works from a cold start.

Enforced in CI: the SessionStart benchmark (p95 < 150 ms) and a static check that **no** `derive/forge.py`, `derive/jobs.py` or network symbol is importable from `hookimpl.py`.

---

## 12. What we deliberately CUT

The user has ~5 live threads, not 500. Every line below was proposed by one of the six investigations and removed.

| Cut | Reason |
|---|---|
| `Stop` hook | fires every turn, ~50× the write rate, zero signal over SessionEnd |
| `prev` snapshots, `abd repair`, replay engine, unreplayed-events badge | recovers a failure measured at 0 occurrences in 12,937 acquires; replay can resurrect old state |
| agent-side stale-lock breaking | classic unlink race; demonstrated to put two writers in the critical section |
| `flock` fast path | `local_lock=all` makes it node-local; a silently-broken lock is worse than none |
| `abd rename-id` + `redirect.json` tombstones | a distributed refactor for a field the user should just edit (`title`) |
| `abd unarchive` / `history` / `search` | `mv`, and the timeline is already on the card |
| Windows device names (`con`/`prn`/`aux`) + Windows support | Linux/macOS/WSL only; `#!/bin/sh` |
| id collisions `-10`…`-99` + random alphabet | designing for 99 identically-titled threads |
| `--layout columns` | measured 61% whitespace vs 28%, and silently a no-op under rich |
| `git cherry` squash detection | 2.25 s/branch; `gh --state merged` gives it free, and rule R1 absorbs the rest |
| Claude transcript-mtime activity probe | 6/64 coverage, non-injective encoding, cannot move a column — superseded by the exact SessionEnd event |
| `pgrep -x claude` | 8 of 11 processes older than 2 days, one with a nonexistent cwd; zero discriminating power |
| `sacct` recent-failure triage | 0 rows in its window; requires SLURM; serves neither user problem |
| GPU-queue contention as a collision card | fixed LOW ⇒ can never demand action; becomes a liveness badge |
| shared job-stdout-path collision (C2b) | never observed firing; both probe jobs wrote to `/dev/null` |
| `collisions.shared_paths` | the one place absolute HPC paths would leak into a project-agnostic tool |
| `--untracked` config knob | `-uall` costs 1.7% over normal; `-uno` is 3.5× faster but destroys the headline feature |
| event-shard rotation, `.archived`, `(path,mtime,size)` cache | optimising a 0.082 s line item inside a git-bound render |
| auto-commit of the threads dir | 6 concurrent commits → **5 failed** on `index.lock` |
| `storage.mode: "xdg-state"` | a third backend landing on a 97%-full nolock NFS mount; `explicit` covers it in one line |
| `forge.pr_list_cmd`, `jobs.custom_list_cmd` | two bespoke JSON-lines contracts for zero day-1 users |
| `discovery.scan_roots` / `scan_glob` / `extra_repos` | `git worktree list --porcelain` is structural and 0.121 s for 64 |
| every `*.enabled` config key | derived values in a user-config namespace; produced two real detection bugs |
| replaceable `collisions.ignore_globs` | deep-merge replaces lists → one added pattern silently drops 30 defaults |
| `abd config show\|path` | `abd doctor --json` already prints it |
| unattributed-jobs default panel | 675/728 is noise, not a feature — on-demand only |
| `--compact --lane --attention --collisions-only --sort --stale --open --html-refresh -q -v` | 9 flags serving neither user problem |
| `--no-remote` / `--no-jobs` | replaced by auto-probing |
| HTML meta-refresh, `<script type="application/json">` round-trip | a static file cannot show new data; the JSON breaks the invariant in letter |
| vendoring `rich` (~4 MB with markdown-it-py + pygments) | plain must be genuinely good anyway; it is what most users see |
| full-screen alt-buffer / keyboard-navigable TUI | forces a hard rich/textual dependency the login node cannot satisfy |
| multi-repo threads | v1 is one board per repo (§4.1); see Open Question 4 |

---

## 13. Open questions for the user

1. ~~**Do plugin hooks survive `--setting-sources ""`?**~~ **RESOLVED 2026-07-27 by direct measurement — see §7.1.** Yes, but only when the plugin is loaded via `--plugin-dir` / `options.plugins`; a marketplace-installed plugin is suppressed along with filesystem hooks. SDK coverage therefore costs one line in the launcher, and the design now prescribes the surgical `plugins=[{"type":"local","path":…}]` form over `setting_sources=[…]`. Residual follow-up, not a blocker: wire that line into `AgenticCREAgent` (agenticCRE's own SDK launcher) when agent-board is first adopted there, and have `abd doctor` verify it.

2. **Cross-machine / teammate sharing.** `<git-common-dir>/agent-board/` is machine-local and dies with the clone. v1 ships `abd export` / `abd import`. Is that enough, or do you want `refs/notes/agent-board` (syncs over `git fetch`, but materially changes the storage layer and reintroduces merge semantics)?

3. ~~**Where does it ship?**~~ **RESOLVED before the swarm ran** — a new plugin inside the existing `yangjun9095/claude-plugins` marketplace. Residual note, not a blocker: this couples a general-purpose public tool to a personal marketplace. If `agent-board` later gets outside users, split it into its own repo and leave a redirect entry in the marketplace.

4. **One board per repo, or cross-project aggregation?** v1 is per-repo, which is right because the board records absolute worktree paths and machine-local job state — but if your efforts span several repos you get N disconnected boards, which is a partial re-run of "I lost track". The shared-dir mode needs a `project` field, `<project>/<id>` namespacing, and grouping in the TUI. Worth it now, or v2?

5. **Command name `abd`.** Verified free on this machine (as are `wt`, `board`, `kanban`), but that is one host. Confirm it does not collide on your laptop / other clusters, and say whether you also want `abd install-shim` to drop a symlink into `~/.local/bin` (which *is* on PATH here) so the board works in a plain terminal outside Claude Code — at the cost of a second update surface that can drift from the plugin cache.