# Final fix wave — execution report

Branch `agent-board-m1`, plugin root `plugins/agent-board`. All seven blocking
items from `final-review-decision.md` applied. Every fix has a test that was
verified to fail before the fix and pass after — direction confirmed
explicitly for each item, not assumed. Final suite: **311 passed** (237
baseline + 74 new tests), `PYTHONPATH=. python -m pytest tests -q` from
`$ABD`.

Commits (`git log --oneline -4` on top of baseline `36b858d`):

```
10d42c0 fix(agent-board): add MIT LICENSE text (F7)
7ae386f fix(agent-board): stop one bad record/branch-name/config/control-char from bricking the board (F3, F4, F5, F6)
f55d49d fix(agent-board): close code-execution, data-destruction and traversal holes (F1, F2)
36b858d fix(agent-board): SIGPIPE test needs a real pipe-filling board, ...  <- baseline
```

Grouped as instructed: security (F1, F2) → robustness (F3, F4, F5, F6) →
licence (F7) alone. `git diff --cached --name-only` was run and inspected
before every commit; no `git add -A` was used anywhere.

---

## F2 — `abd board` executes arbitrary code from repos it does not own

**Fix, exactly as specified:** (a) `git_.py:_git()` now inserts
`-c core.fsmonitor=false -c core.hooksPath=/dev/null -c diff.external=`
immediately after `--no-optional-locks`. (b) `board.py:derive_thread` treats
any worktree path absent from `wt_index` (this repo's own `git worktree
list`) exactly like a missing worktree — appends a note, sets
`missing_worktree`, and `continue`s **without** calling `status_v2`.

**Test:** `test_board_does_not_execute_a_foreign_repos_fsmonitor_payload` in
`tests/test_board_cli.py` — an unrelated repo's `core.fsmonitor` points at a
script that touches a marker file in `tmp_path`; that repo is recorded as a
thread's worktree; asserts `abd board` returns 0 and the marker does not exist.

**Before** (pre-fix, both mitigations absent):
```
AssertionError: abd board executed a foreign repo's fsmonitor payload
assert not True
 +  where True = exists()
 +    where exists = PosixPath('.../pwned.marker').exists
```
Board output before the assertion showed the card rendered normally
(`▸ (detached)  +? -? *0  never`) while the payload had already run.

**After:**
```
.                                                                        [100%]
1 passed, 17 deselected in 0.21s
```

**Also verified end-to-end via the real `bin/abd` script** (not just the
internal API): registered an unrelated repo with a `core.fsmonitor` payload
as a thread's worktree, ran `abd board` — rc 0, card shows
`not a worktree of this repo: unrelated`, marker file never created.

---

## F1 — `mutate` destroys a corrupt record; absolute id writes outside the store

**(a) Data destruction.** Added `ThreadCorrupt(Exception)`. `mutate` now
raises it for any `_status` other than `ok`/`degraded` (the other four:
`not_utf8`, `unreadable`, `empty`, `corrupt_json`, `loader_crash`), instead of
falling through to `atomic_write_json`. `degraded` stays writable (deliberate
in-memory schema migration). `cli.py`'s `_cmd_thread` maps it to rc 2 with the
file path and status named.

**(b) Absolute-id traversal.** Added a guard in `thread_dir()`:
`^[a-z0-9][a-z0-9-]{0,49}$` — see deviation note below on the `{0,49}` bound.
`events._shard_path` now routes through `model.thread_dir` (lazy import to
avoid the model↔events circular import) so it gets the same protection.

**Tests** (all in `tests/test_model.py`):
1. `test_mutate_refuses_a_torn_write_record` + CLI-level
   `test_cli_thread_set_on_a_torn_record_is_rc2_and_leaves_it_untouched` —
   truncate a real thread.json mid-object, assert `ThreadCorrupt`/rc 2 and
   byte-for-byte-unchanged file.
2. `test_absolute_id_does_not_escape_the_store` + CLI-level
   `test_cli_thread_set_with_an_absolute_id_is_rejected` +
   `test_cli_thread_verbs_all_reject_an_absolute_id` (parametrized over
   set/park/done/reopen) — an absolute path outside the store, pre-populated
   with `"IMPORTANT USER DATA"`, must survive untouched with rc 2 and no
   `events/` dir created.
3. `test_thread_dir_accepts_every_slugify_output` (parametrized) +
   `test_thread_dir_accepts_a_suffixed_id_at_the_length_boundary` — every id
   `slugify` can emit, including the boundary case, must still be accepted.
4. `test_degraded_records_are_still_writable_by_mutate` — the one non-`ok`
   status that must NOT be blocked.

**Before** (pre-fix; reverted just `model.py`/`cli.py`/`events.py` via
`git stash` to confirm, then restored):
```
FAILED test_mutate_refuses_a_torn_write_record - AttributeError: ...
FAILED test_cli_thread_set_on_a_torn_record_is_rc2_and_leaves_it_untouched
FAILED test_absolute_id_does_not_escape_the_store - Failed: DID NOT RAISE
FAILED test_cli_thread_set_with_an_absolute_id_is_rejected
FAILED test_cli_thread_verbs_all_reject_an_absolute_id[set-extra0]
FAILED test_cli_thread_verbs_all_reject_an_absolute_id[park-extra1]
FAILED test_cli_thread_verbs_all_reject_an_absolute_id[done-extra2]
FAILED test_cli_thread_verbs_all_reject_an_absolute_id[reopen-extra3]
8 failed, 38 passed in 0.20s
```
(all 8 CLI-level absolute-id cases returned rc 0 pre-fix — matching the
decision doc's measured "rc 0, victim clobbered")

**After:**
```
..............................................                           [100%]
46 passed in 0.10s
```

**Verified end-to-end via `bin/abd`:** `abd thread set /abs/path/victim
--goal pwned` → `abd: no thread '/abs/path/victim' (list them with: abd
board --json)`, rc 2, victim file's original content unchanged.

### Deviation from your instructions (flagging per your request)

Your literal regex was `^[a-z0-9][a-z0-9-]{0,47}$` (total length ≤ `ID_MAX`=48).
I measured this against `_allocate_id`: a title that slugifies to exactly
`ID_MAX` (48) characters, reused so the second thread collides and gets a
numeric suffix (`-2`..`-9`, 2 chars) appended **after** slugify's own
truncation — the allocated id can be **50** characters. Your literal bound
rejected this with `ThreadNotFound` on every subsequent `abd thread set` on
that thread — i.e., an ordinary id collision (not an attack) would have
started permanently failing. Reproduced directly:
```
agent_board.model.ThreadNotFound: xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx-2
```
I widened the bound by the widest suffix width (`_MAX_SUFFIX_LEN = len("-9") = 2`,
giving `{0,49}`) so your own stated guarantee — "no legitimately allocated id
is newly rejected" — actually holds, confirmed by
`test_thread_dir_accepts_a_suffixed_id_at_the_length_boundary` and by the full
suite. This does not reopen the traversal/absolute-path holes: both still
contain `/` or exceed even the widened bound.

---

## F3 — one wrong-typed leaf takes the whole board down

**Fix, exactly as specified:** `_load_thread_inner` now coerces
`title`/`goal`/`next_action`/`notes`/`parked_reason`/`created_at`/`done_at`/
`created_by`/`job_name_prefix` to `str(value)` when present, non-`None`, and
not already a string — never dropped — appending a problem and downgrading
`ok`→`degraded`. Nothing changed in `layout.py`.

**Test:** `test_a_wrong_typed_leaf_does_not_take_down_the_whole_board` in
`tests/test_board_cli.py`, parametrized over `title`/`goal`/`next_action` ×
`12345`/`True`/`["a","b"]`/`{"k": 1}` (12 cases) — asserts `abd board` rc 0,
both the healthy and malformed thread render, and the malformed thread's
`_problems` names the field.

**Before:**
```
12 failed, 18 deselected in 1.62s
 4 x AssertionError: assert 'ok' == 'degraded'     (next_action -- %s formatting never crashed, but was never flagged either)
 1 x TypeError: can only concatenate str (not "bool") to str
 1 x TypeError: can only concatenate str (not "dict") to str
 1 x TypeError: can only concatenate str (not "int") to str
 1 x TypeError: can only concatenate str (not "list") to str
 1 x TypeError: 'bool' object is not iterable
 1 x TypeError: 'int' object is not iterable
 1 x TypeError: can only concatenate list (not "str") to list
 1 x TypeError: unsupported operand type(s) for +: 'dict' and 'str'
```

**After:**
```
............                                                             [100%]
12 passed, 18 deselected in 1.57s
```

### Scope note (not a disagreement, just a disclosure)

Your F3 instructions scoped the fix to exactly those 9 string leaf keys. The
decision document's own measured table also listed two other crash shapes:
`{"worktrees":[{"path":123}]}` (`AttributeError` in `board.py`'s
`path.rstrip("/")`) and `{"blocked_by":[["x"]]}` (`TypeError: unhashable
type: 'list'` in `columns.py`'s dict lookup). I verified both **remain
broken** after this fix wave — they're outside the 9-field scope you gave me,
so I did not silently expand into them:
```
worktrees_path_int CRASHED: AttributeError("'int' object has no attribute 'rstrip'")
blocked_by_nested_list CRASHED: TypeError("unhashable type: 'list'")
```
I followed your literal, narrower instruction rather than the decision doc's
broader one (per your own precedent of the F1 correction), but flagging this
residual gap since it's still a live way to falsify invariant 6.

---

## F5 — hierarchical branch names lose data / substitute another branch's numbers

**Fix, exactly as specified:** `FMT` now uses `%(refname)` (full ref) instead
of `%(refname:short)`. `list_worktrees` keeps the full, unmodified
`refs/heads/...` value as a new `branch_ref` identity field, and a
prefix-stripped (never basename'd) `branch` field for display only.
`board.py:derive_thread` looks up `rows.get(branch_ref)` for identity while
still displaying `branch`. Audited `default_branch`'s remote-HEAD
`rsplit("/", 1)[-1]` for the same bug class — **confirmed it had it**
(`refs/remotes/origin/release/2.0` → `2.0` instead of `release/2.0`,
reproduced directly with real git before fixing) — and fixed it by stripping
the known `refs/remotes/<remote>/` prefix instead.

**Tests:**
- `test_derive_thread_picks_the_hierarchical_branch_not_a_flat_namesake` and
  `test_derive_thread_reports_real_numbers_for_a_solo_hierarchical_branch` in
  `tests/test_board_cli.py` (call `derive_thread` directly).
- `test_branch_rows_keys_a_hierarchical_name_by_its_full_ref` and
  `test_default_branch_strips_a_hierarchical_remote_head_by_prefix_not_rsplit`
  in `tests/test_git.py` (git_ layer directly).
- Updated 2 pre-existing tests (`test_ahead_behind_orientation`,
  `test_branch_rows_maps_branch_to_worktree_path`) to key on the full ref —
  necessary because `branch_rows`' return contract legitimately changed; both
  were asserting the exact buggy short-key contract this fix corrects.

**Before** (board_cli level):
```
AssertionError: {'age_days': ..., 'ahead': 0, 'behind': 0, 'dirty': 0, ...}
assert (0 == 1)
2 failed, 30 deselected in 0.27s
```
(`feature/auth` case reported the flat `auth` sibling's 0/0 instead of
`feature/auth`'s 1/0; solo `feature/solo` case reported `age_days: None`)

**After:**
```
..                                                                       [100%]
2 passed, 30 deselected in 0.24s
```
Full suite after fixing + updating the 2 pre-existing tests: 274 passed (was
270 before F5, +4 new tests, 2 existing tests updated in place).

---

## F6 — control characters break the frame and inject terminal escapes

**Fix, exactly as specified:** added `layout.sanitize(s, ascii_mode)` —
strips recognised ANSI SGR sequences via the existing (relocated-by-import,
not duplicated) `emit_plain.strip_ansi`, then replaces any remaining C0
control character (`\n`, `\t`, a bare `ESC` not part of a recognised SGR run)
and `DEL` with a visible placeholder (`U+FFFD`, or `?` in ascii mode).
`cw()` is untouched. Wired into `row()` inside `_card_lines`, the DONE-footer
line, and both collisions one-liners (severity line + per-file line) — the
three places instructed.

**Test:** `test_control_characters_do_not_split_the_reported_line_count` in
`tests/test_render.py`, parametrized over all 6 widths × both ascii modes — a
title containing `\n`, `\t`, `\x1b[41;97m`, `\x7f`; asserts the joined,
printed text's physical line count equals `len(render_board(...))`, no
`\x1b`/`\x7f` in output, and max width still equals the clamped target.

**Before:**
```
AssertionError: render_board's contract is 'returns a list of lines' -- an embedded
control character must not silently add a physical line: got 25 physical
lines for 24 reported lines
assert 25 == 24
12 failed, 67 deselected in 0.14s
```

**After:**
```
............                                                             [100%]
12 passed, 67 deselected in 0.05s
```

---

## F4 — a malformed config section tracebacks every verb

**Fix, exactly as specified:** after the existing top-level-non-dict check,
`load_config` walks `DEFAULTS` and coerces any dict-shaped section that came
back as a non-dict (string/int/list) to that section's default, appending a
problem — same shape as the pre-existing non-dict-top-level handling.

**Tests:**
- `test_a_malformed_config_section_falls_back_to_defaults` in
  `tests/test_config.py`, parametrized over the 8 dict-shaped sections
  (`project`, `storage`, `forge`, `jobs`, `thresholds`, `collisions`,
  `render`, `scan`) × 3 bad values (`"oops"`, `5`, `[1,2,3]`) = 24 cases.
- Bonus end-to-end `test_board_survives_a_malformed_config_section` in
  `tests/test_board_cli.py`, reproducing the actual reported `abd board`
  traceback via `{"thresholds": 5}`.

**Before:**
```
24 failed (config-level) + TypeError: 'int' object is not subscriptable
    at agent_board/derive/columns.py:24 (board-level, exact match to the
    decision doc's measured `{"thresholds":5}` crash)
25 failed, 47 deselected in 0.31s
```

**After:**
```
........................                                                 [100%]
24 passed, 15 deselected in 0.05s   (config-level)
```
Full suite: 311 passed (includes the 25th, board-level test).

---

## F7 — plugin.json declares MIT with no LICENSE text

Added `plugins/agent-board/LICENSE` — standard MIT text, copyright
"Yang Joon Kim", 2026 (matches `plugin.json`'s `author.name`). Confirmed:
```
$ claude plugin validate <plugin-root>
Validating plugin manifest: .../plugins/agent-board/.claude-plugin/plugin.json
✔ Validation passed
```
No test needed/added, per your instructions (this is a static file, not
behavior).

Scope note: your instructions for F7 named only the plugin-root LICENSE file.
The decision doc separately mentioned a repo-root LICENSE and a CHANGELOG.md
(`spec:86`); I did not add either since your final instructions didn't ask
for them — flagging in case that was an intentional narrowing or an
omission.

---

## Final verification

```
$ cd $ABD && PYTHONPATH=. python -m pytest tests -q
........................................................................ [ 23%]
........................................................................ [ 46%]
........................................................................ [ 69%]
........................................................................ [ 92%]
.......................                                                  [100%]
311 passed in 5.12s
```

`git status --short` clean after the 3 commits. No duplicate top-level
`def`/`class` introduced in any modified file (checked via
`grep -n "^def \|^class "... | sort | uniq -d`). `flake8` shows zero NEW
findings versus the pre-fix baseline (the only findings present, E741
ambiguous `l` / one pre-existing unused import in `test_events.py`, all
existed in `36b858d` before this wave, verified by diffing flake8 output
against the baseline files).

End-to-end manual verification via the real `bin/abd` script (not just the
internal API), in a throwaway repo:
- Normal workflow (`thread new` → `thread set` → `board`) renders correctly,
  rc 0 throughout.
- F1b: `abd thread set /abs/path/victim --goal pwned` → rc 2, victim file
  byte-identical to before.
- F2: an unrelated repo with a `core.fsmonitor` payload, registered as a
  thread's worktree → `abd board` rc 0, card reads `not a worktree of this
  repo: unrelated`, marker file never created.

## Summary of deviations from the instructions (all flagged above, repeated here for visibility)

1. **F1**: widened the id-shape regex from `{0,47}` to `{0,49}` (i.e. `ID_MAX`
   + widest numeric collision suffix) — the literal bound given would reject
   a legitimately-allocated suffixed id. Verified by direct measurement.
2. **F3**: implemented exactly the 9-field scope given; two other crash
   shapes from the decision doc's own table (non-string `worktrees[].path`,
   non-hashable `blocked_by` element) remain open — confirmed still crashing,
   flagged rather than silently expanding scope.
3. **F7**: added only the plugin-root LICENSE, per your literal instruction;
   did not add a repo-root LICENSE or CHANGELOG.md mentioned in the decision
   doc.

Everything else was implemented exactly as specified.
