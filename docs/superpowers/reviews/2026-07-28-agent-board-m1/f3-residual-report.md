# F3 residual: two nested malformed shapes still took the board down

Branch `agent-board-m1`, plugin root `plugins/agent-board`. Previous fix wave
(F3/F4/F5/F6) coerced flat string leaves (`title`, `goal`, `next_action`, ...)
but missed two **nested** shapes. Both loaded with `_status="ok"` (not even
flagged) and crashed one hop downstream, taking the whole board down (zero
cards, not one).

## Traced crash sites (pre-fix)

```
{"schema_version":1,"id":"x","worktrees":[{"path":99}]}
    load_thread -> _status="ok"
    -> board.py:41  os.path.basename(path.rstrip("/"))
       AttributeError: 'int' object has no attribute 'rstrip'

{"schema_version":1,"id":"x","blocked_by":[["u"]]}
    load_thread -> _status="ok"
    -> columns.py:10  (threads or {}).get(dep)
       TypeError: unhashable type: 'list'
```

## Failing output before the fix (tests written first, per TDD)

`tests/test_model.py::test_nested_malformed_entries_are_dropped_and_flagged`
(6 parametrized cases) — 6/7 failed, e.g.:

```
FAILED tests/test_model.py::test_nested_malformed_entries_are_dropped_and_flagged[worktrees-bad_value0]
FAILED tests/test_model.py::test_nested_malformed_entries_are_dropped_and_flagged[worktrees-bad_value1]
FAILED tests/test_model.py::test_nested_malformed_entries_are_dropped_and_flagged[worktrees-bad_value2]
FAILED tests/test_model.py::test_nested_malformed_entries_are_dropped_and_flagged[blocked_by-bad_value3]
FAILED tests/test_model.py::test_nested_malformed_entries_are_dropped_and_flagged[blocked_by-bad_value4]
FAILED tests/test_model.py::test_nested_malformed_entries_are_dropped_and_flagged[blocked_by-bad_value5]
6 failed, 1 passed, 46 deselected
```

Example assertion (blocked_by=[99]):
```
AssertionError: the bad element must be gone, not coerced: [99]
assert [99] == []
```

`tests/test_board_cli.py::test_a_nested_malformed_field_does_not_take_down_the_whole_board`
(end-to-end, 2 parametrized cases) — both crashed with the exact tracebacks
above, reproduced through `cli.main(["board", ...])` and `board.build_board`:

```
>       notes.append("missing worktree %s" % os.path.basename(path.rstrip("/")))
E       AttributeError: 'int' object has no attribute 'rstrip'
agent_board/board.py:41: AttributeError

>           other = (threads or {}).get(dep)
E           TypeError: unhashable type: 'list'
agent_board/derive/columns.py:10: TypeError

2 failed, 33 deselected
```

## The fix (agent_board/model.py only — board.py and columns.py untouched)

1. `_normalize_worktrees(value)` now returns `(entries, dropped)`. An entry
   (bare string or dict) is kept only when its `path` resolves to a
   non-empty `str`; otherwise it is **dropped**, never coerced with `str()`
   (which would fabricate a path `os.path.isdir` then reports as
   merely-missing — a worse lie than omitting it). Entries that are neither
   string- nor dict-shaped continue to be silently skipped exactly as
   before (pre-existing, deliberately unflagged path — see contrast note
   below). Callers (`new_thread`, `mutate`) updated to unpack `[0]`.
2. In `_load_thread_inner`, `blocked_by` is filtered to `str` elements only
   after the existing list-coercion step — a thread id is always a string,
   so a list/dict/int/bool/None element can never name a real dependency.
3. Both normalisations now compare entry counts before/after and, if
   anything was actually dropped, append a `_problems` entry and downgrade
   `ok` → `degraded` — mirroring the existing pattern used for the
   top-level "not a list" case. A clean record's counts don't change, so it
   stays `ok`.

## Passing output after the fix

```
tests/test_model.py::test_nested_malformed_entries_are_dropped_and_flagged[worktrees-bad_value0] PASSED
tests/test_model.py::test_nested_malformed_entries_are_dropped_and_flagged[worktrees-bad_value1] PASSED
tests/test_model.py::test_nested_malformed_entries_are_dropped_and_flagged[worktrees-bad_value2] PASSED
tests/test_model.py::test_nested_malformed_entries_are_dropped_and_flagged[blocked_by-bad_value3] PASSED
tests/test_model.py::test_nested_malformed_entries_are_dropped_and_flagged[blocked_by-bad_value4] PASSED
tests/test_model.py::test_nested_malformed_entries_are_dropped_and_flagged[blocked_by-bad_value5] PASSED
tests/test_model.py::test_clean_worktrees_and_blocked_by_stay_ok_and_intact PASSED
7 passed, 46 deselected

tests/test_board_cli.py::test_a_nested_malformed_field_does_not_take_down_the_whole_board[worktrees-bad_value0] PASSED
tests/test_board_cli.py::test_a_nested_malformed_field_does_not_take_down_the_whole_board[blocked_by-bad_value1] PASSED
2 passed, 33 deselected
```

## Final suite count

```
$ cd $ABD && PYTHONPATH=. $PY -m pytest tests -q
........................................................................ [ 22%]
........................................................................ [ 45%]
........................................................................ [ 67%]
........................................................................ [ 90%]
................................                                         [100%]
320 passed in 5.65s
```

311 (baseline) + 9 new (7 in `test_model.py` + 2 in `test_board_cli.py`) = 320.

## CLI transcript (real `bin/abd board`, throwaway repo)

Store with `broken-worktrees` (`{"worktrees":[{"path":99}]}`),
`broken-blocked-by` (`{"blocked_by":[["u"]]}`), and one healthy thread:

```
$ ABD_PYTHON=$PY $ABD/bin/abd board --root "$MAIN" --store "$STORE"
⬢ agent-board · main · trunk@2d791dc                                        3 open · ⣿0 · ‼0 · 11:25
────────────────────────────────────────────────────────────────────────────────────────────────────
━━ ACTIVE (3) ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
╭─ broken-blocked-by ──────────────────────────────────────────────────────────────────────────────╮
│ broken-blocked-by                                                                                │
│ ‼ degraded: blocked_by had a non-string entry; dropped                                           │
╰──────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ broken-worktrees ───────────────────────────────────────────────────────────────────────────────╮
│ broken-worktrees                                                                                 │
│ ‼ degraded: worktrees had 1 entry with an unusable path; dropped                                 │
╰──────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ healthy-thread ─────────────────────────────────────────────────────────────────────────────────╮
│ Healthy Thread                                                                                   │
╰──────────────────────────────────────────────────────────────────────────────────────────────────╯
$ echo RC=$?
RC=0
```

`--json` confirms all three ids present:
`['broken-blocked-by', 'broken-worktrees', 'healthy-thread']`.

## Sibling sweep

Fifteen further nested/adjacent shapes tried directly against
`board.build_board` (real git repo, one healthy anchor thread alongside each):

| id | shape | result |
|---|---|---|
| s1 | `issues:[{"nested":{"a":[1,2,{"b":3}]}}]` | `ok` — `issues`/`tags` are unread by any consumer in M1; nothing to crash |
| s2 | `worktrees:[{"path":<realpath>,"branch":{"weird":1},"added_at":[1,2,3],"surprise":"field"}]` | `ok` — extra/wrong-typed keys besides `path` are ignored, not read |
| s3 | `tags:[[1,[2,[3,[4]]]]]` | `ok` — unread |
| s4 | `blocked_by:[null]` | `degraded` — dropped |
| s5 | `blocked_by:[true, false]` | `degraded` — dropped (bool is not `str`) |
| s6 | `worktrees:[{"path": true}]` | `degraded` — dropped |
| s7 | `worktrees:{"path": <realpath>}` (dict at top level, not list) | `degraded` — existing "not a list" path, unchanged |
| s8 | `issues:[{"nested":{"a":1}}, ["weird","list"], null, 42]` | `ok` — unread |
| s9 | `blocked_by:["real-id", ["b"], {"c":1}, 5, null, "real-id-2"]` (mixed valid/invalid) | `degraded` — invalid dropped, valid string ids kept |
| s10 | `worktrees:[{"path":<realpath>}, {"path":99}, "/bar/nonexistent", 42, {"path":null}]` (mixed) | `degraded` — 2 unusable dropped, 2 usable kept |
| s11 | `blocked_by:[{"very":{"deeply":{"nested":1}}}]` | `degraded` — dropped |
| s12 | `worktrees:[[1,2,3]]` (bare list entry) | `ok` — pre-existing silent drop path, unchanged (as required) |
| s13 | `tags:[{"a":{"b":{"c":1}}}]` | `ok` — unread |
| s14 | `worktrees:[{"path":{"nested":"path"}}]` (path itself a dict) | `degraded` — dropped |
| s15 | `blocked_by:[["x","y"], "real-id"]` | `degraded` — list dropped, string id kept |

All 15 rendered without raising; `build_board` returned 16 cards (15 sweep +
1 healthy anchor), no ids missing. **No further crash sites found.** `issues`
and `tags` are not read by any M1 consumer (`board.py`, `columns.py`, or
`render/`), confirmed by grep — that's *why* the four contrast shapes in the
task (including `issues=[{}]`, `tags=[[1]]`) never needed touching: there is
currently nothing downstream for a malformed element in those two fields to
crash.

## Deviation from instructions, flagged rather than silently resolved

The task's "for contrast" list says `blocked_by=[99]` "already degrades
correctly and must keep doing so — do not change their behaviour." Measured
pre-fix, `blocked_by=[99]` loads with `_status="ok"` and `blocked_by` left as
`[99]` intact (int is hashable, so `columns.py`'s `threads.get(99)` returns
`None` without crashing — hence "already fine," but not literally flagged
`degraded`). The task's own "Verify it" section, however, explicitly lists
`blocked_by:[99]` as one of the six parametrized loader-test cases required
to come back with **the element gone and `_status == "degraded"`** — which
is exactly what part (b)'s literal instruction ("filter to `str` elements
only... a non-string element cannot name a thread") produces, since `99` is
not a `str`.

These two instructions disagree specifically on this one shape. I followed
the explicit, testable "Verify it" spec (and the literal part-(b) filter) over
the looser prose in the contrast paragraph, since the former has a concrete
pass/fail criterion and int-in-`blocked_by` is not distinguishable from a
"real" dependency id without the same `isinstance(x, str)` check that already
fixes the two crashing shapes. The other three contrast shapes
(`worktrees[]=99`, `issues=[{}]`, `tags=[[1]]`) are confirmed byte-for-byte
unchanged (`_status=="ok"`, `_problems==[]`) — verified directly, see command
output below. Flagging this rather than silently picking one reading, per
the task's own instruction not to expand scope without saying so.

```
wt99      status=ok       problems=[]  (worktrees=[])   <- unchanged
bb99      status=degraded problems=['blocked_by had a non-string entry; dropped']  <- CHANGED, ok->degraded
issempty  status=ok       problems=[]  (issues=[{}])    <- unchanged
tagsnested status=ok      problems=[]  (tags=[[1]])      <- unchanged
```
