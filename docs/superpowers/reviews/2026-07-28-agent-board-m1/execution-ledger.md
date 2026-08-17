# SDD ledger — plan: /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/docs/superpowers/plans/2026-07-28-agent-board-m1.md

Repo: /hpc/projects/data.science/yangjoon.kim/github_repos/claude-plugins-agent-board-m1
Branch: agent-board-m1 (from origin/main@16d6971)
Started: 2026-07-28

Pre-flight: 4 plan drafting defects fixed in agenticCRE@a17c290 before Task 1
(__import__ hack, mid-file imports, render_board positional-vs-keyword,
dead live_jobs local). Marketplace holds 9 plugin entries, not 7.

Task 1: implementer a34a9fc4b8049544b, BASE=16d6971, commit fe8c81b.
Task 1: pre-review concern (correctness/portability, NOT a fix round): implementer
  deviated from brief and hardcoded /usr/bin/dirname + /usr/bin/readlink in
  bin/abd. Root cause was a REAL plan bug -- $(dirname) is external and dies
  under launcher test 2's PATH=/nonexistent before the `hook` exit-0 guard.
  Plan corrected (agenticCRE@5214ef7) to a pure-builtin _dirname() via POSIX
  parameter expansion. Implementer resumed to apply it; absolute coreutils
  paths rejected as a portability regression against Global Constraints.
Task 1: review (sonnet) = spec OK, quality Approved, 1 Important + 4 Minor.
Task 1: minor (deferred): _hook() ABD_DISABLE checks inert until M3.
Task 1: minor (deferred): launcher test 3 greps merged 2>&1, so it does not prove
  the message is on stderr nor that it is exactly one line.
Task 1: minor (deferred): ABD_PYTHON requires an absolute path; ABD_PYTHON=python3.11
  is silently ignored even though the error message tells users to "set ABD_PYTHON".
Task 1: minor (deferred): hardcoded python3.14..3.8 probe list needs bumping over time.
Task 1: fix round 1/5 dispatched -- Important: hook exit-0 guarantee enforced only on
  the shell no-interpreter path; __main__ cli import unguarded; normal hook path
  untested. Reviewer labeled it plan-mandated. Controller ruling: NOT a plan conflict
  needing human adjudication -- the fix is purely additive and makes the code satisfy
  the plan's OWN Global Constraint ("abd hook always exits 0 ... never breaks a
  session"). Plan amended in lockstep (agenticCRE@0ef5a59) so plan and code agree.
Task 1: fix round 1/5 (1 addressed, 0 open; commits 77ac9b8..852d0ec)
Task 1: minor (deferred): __main__.py:22 raises SystemExit(cli_main(...)) INSIDE the
  try, so the success path flows through `except BaseException` too. Plan specifies
  rc = cli_main(argv) inside, `raise SystemExit(rc)` outside. Behavior-equivalent
  today (verified empirically twice: controller RuntimeError injection + re-reviewer),
  but a latent hazard -- future logging/cleanup in that except block would fire on
  every successful call. FINAL REVIEW: worth a 2-line fix for plan/code parity.
Task 1: complete (commits 16d6971..852d0ec, review clean, 5 minors deferred)

Task 2: implementer ae5ff9373cddd3b92, BASE=852d0ec, commit ffa8239 (9/9 pass).
Task 2: review (sonnet) = spec FAILED (1 Important, reproduced), 3 Minor.
Task 2: minor (deferred): load_config deep-copies DEFAULTS twice per call.
Task 2: minor (deferred): ABD_CONFIG env override has no dedicated test.
Task 2: minor (fixed in round 1): unused os/pytest imports in test_config.py; the
  implementer's report also claimed "no flake8 violations" without running it.
Task 2: fix round 1/5 dispatched -- Important: load_config records the problem only
  for JSON-syntax errors; non-dict configs and permission-denied files fall back
  SILENTLY (reviewer reproduced all three cases). Reviewer labeled it plan-mandated.
  Controller ruling: not a human adjudication -- the plan CONTRADICTED ITSELF (prose
  required all three categories, sample code implemented one), so the prose governs.
  Plan corrected in lockstep (agenticCRE@3e9779c) + 4 new tests.
Task 2: fix round 1/5 (1 addressed, 0 open; commits ffa8239..ef8975b, 15/15 pass)
Task 2: implementer improved on the controller's own directed fix -- 'elif found is
  not None' could not catch a literal `null` config (json.load returns None for it,
  colliding with the absent-file signal). Introduced a _UNREAD sentinel; re-reviewer
  confirmed it never leaks into cfg or deep_merge. Plan adopted it (agenticCRE@e7463a9).
Task 2: minor (deferred): _read_json keeps both an os.path.exists pre-check and a
  FileNotFoundError arm -- deliberate TOCTOU guard, one redundant stat() per load.
Task 2: complete (commits 852d0ec..ef8975b, review clean, 3 minors deferred)

Task 3: implementer af076ba8b225fe756, BASE=ef8975b, commit 9688652 (24/24 pass).
Task 3: implementer caught a REAL plan bug -- every task's commit step did
  'cd .../github_repos/claude-plugins', the MAIN checkout on branch main with
  unrelated dirty work. Followed literally it would have committed agent-board to
  main. All 12 replaced with cd "$REPO" (agenticCRE@1f57a15). Verified nothing
  leaked: git ls-tree HEAD has no plugins/agent-board; branch --contains = only
  agent-board-m1.
Task 3: review (sonnet) = spec FAILED (2 Important), 2 Minor.
Task 3: minor (deferred): conftest._init's `git init` and `git clone --bare` omit
  --no-optional-locks and the git() helper's env isolation (fresh tmp_path repos only).
Task 3: fix round 1/5 dispatched -- (a) REPRODUCED divergence: git_common_dir(<file>)
  returns None via its isdir guard while git_common_dir_pure(<file>) walks up and
  returns a real .git, violating the module's headline invariant; no test passed a
  non-directory. (b) _demodulize shipped with ZERO submodule coverage though
  submodules are a named binding requirement. Also de-vacuumed two agreement
  assertions that both-None would have satisfied. Submodule fixture pulled forward
  from M2/M3 into T3 since the code it protects ships in T3.
  Plan corrected in lockstep (agenticCRE@1b2dd59).
Task 3: fix round 1/5 (3 addressed, 0 open; commits 9688652..cbc881e, 26/26 pass).
  Implementer correctly rejected the controller's wrong "expect 28" count (26 is
  right: 9+2 anchor +15 config) instead of padding tests to match.
Task 3: fix round 2/5 dispatched -- re-reviewer surfaced, and the controller
  REPRODUCED, a live divergence of the same must-agree invariant for a SYMLINKED
  repo path: pure gave <link>/.git, subprocess gave <target>/.git (git rev-parse
  resolves symlinks, os.path.abspath does not). Consequence: hook and CLI would use
  TWO DIFFERENT BOARDS for one repo -> user sees thread updates vanish. Symlinked
  project trees are routine on this HPC. Fix: realpath on BOTH sides + a test.
  Controller ruling: NOT parked as an out-of-scope minor despite being outside the
  fix diff -- same invariant as the round-1 finding, one-line fix, and the M3 hook
  builds directly on it. Well inside the 5-round cap.
  Plan corrected in lockstep (agenticCRE@2060219).
Task 3: fix round 2/5 (0 addressed, 1 open; commits cbc881e..2c920d2, 27/27 pass).
  Re-review NOT ADDRESSED and correct: the controller's directed fix was partial.
  Reviewer reproduced two more divergences -- (A) .git itself a symlink (the
  isdir(dot) branch never resolved dot); (B) gitdir:/commondir content traversing
  a symlink (both still abspath). Both are the linked-worktree/submodule shape.
Task 3: fix round 3/5 dispatched -- structural fix instead of a 3rd and 4th
  realpath: ALL five return sites in both resolvers now go through one
  _finalize() = _demodulize(os.path.realpath(p)). Redundant abspath on gitdir
  dropped (realpath normalizes '..'). Plus 2 regression tests for A and B, and a
  _rp() helper so expectations are host-independent -- reviewer noted the suite
  would go RED on the macOS CI host the plan mandates (/tmp -> /private/tmp)
  because assertions compared raw tmp_path strings.
  Plan corrected in lockstep (agenticCRE@de40683).
Task 3: fix round 3/5 (1 addressed, 0 open; commits 2c920d2..fc9a470, 29/29 pass).
  Re-reviewer enumerated all returns in both resolvers: 5 path-producing sites, all
  routed through _finalize; the 4 None-returning sites trivially agree. Confirmed
  realpath-before-demodulize is strictly more robust than the reverse, the dropped
  abspath is behavior-neutral for relative gitdir: with '..', _finalize("") is
  handled (avoiding realpath("")==cwd), and both new tests hit their intended
  branches (test #2 does reach the commondir branch, not the fallthrough).
  Explicitly FAILED to construct any remaining divergent shape after probing
  entry-symlink chains, absolute-gitdir-without-commondir, and nested submodules.
Task 3: minor (deferred): _demodulize's substring match would not fire if a
  submodule's own .git/modules/<name> were itself symlinked away; resolvers still
  AGREE, so the invariant holds -- only the superproject-collapsing feature would
  silently not apply in that exotic layout. Pre-existing design, not this diff.
Task 3: minor (deferred): resolve_threads_dir() calls git_common_dir (subprocess),
  not the pure resolver -- correct for the CLI path, noted for M3 hook wiring.
Task 3: complete (commits ef8975b..fc9a470, review clean after 3 fix rounds, 4 minors deferred)

Task 4: implementer a97354af87e7817d3, BASE=fc9a470, commit 1813f55 (40/40 pass).
Task 4: review (sonnet) = spec FAILED (2 Important, both reproduced), 4 Minor.
  Praised: json.dumps runs BEFORE the temp is opened, so an unserializable object
  never touches the filesystem at all; and the temp-dir test is genuinely
  non-tautological (would still catch a switch to tempfile.mkstemp in $TMPDIR).
Task 4: minor (deferred): temp is always 0o600, so a previously-0o644 target
  becomes 0o600 after os.replace (no permission-preservation requirement stated).
Task 4: minor (deferred): no direct format test for rand6().
Task 4: fix round 1/5 dispatched -- (a) io.open raises ValueError (NOT OSError) on
  an embedded-NUL path, so it escaped and "never raises" was false; (b) the
  trailing estale_giveup return was UNREACHABLE -- the 4th try falls through to
  io:ESTALE (repro: calls=4, reason=io:ESTALE). Implementer's report had asserted
  the estale_giveup behavior, which had never been exercised. Both plan-mandated;
  restructured with the give-up branch inside the loop and an explicit ValueError
  arm AFTER UnicodeDecodeError (which subclasses ValueError -- wrong order would
  misreport a binary file as bad_path). Plan corrected (agenticCRE@5cc014b).
Task 4: fix round 1/5 (2 addressed, 0 open; commits 1813f55..f93585e, 44/44 pass).
  Re-reviewer verified the arm ordering GENUINELY pins behavior: with the arms
  swapped a binary file reports bad_path instead of not_utf8. Also confirmed the
  ESTALE test's io.open monkeypatch does not intercept the builtin open(), so
  pytest internals are unaffected, and that coupling to store._ESTALE_TRIES fails
  loudly (AttributeError) rather than silently if renamed.
Task 4: minor (deferred, code): store.py docstring still says "NEVER raises, for
  ANY input"; MemoryError/KeyboardInterrupt correctly escape. Plan wording fixed
  (agenticCRE HEAD); code docstring should match in the final-review fix wave.
  This is the one intentional plan/code divergence in the branch.
Task 4: minor (deferred): io.UnsupportedOperation inherits BOTH OSError and
  ValueError, so it would be labeled bad_path rather than io:<code>. Unreachable
  via io.open(path,"r")+read() on a regular file.
Task 4: complete (commits fc9a470..f93585e, review clean, 6 minors deferred)

Task 5: implementer ad0c278956b914082, BASE=f93585e, commit be3c50d (49/49 pass).
  8-writer cross-process concurrency: 8/8 keys preserved (k0..k7, 0 lost) -- the
  measurement this task exists for (unlocked RMW had lost 5 of 6).
Task 5: implementer self-reported a REAL bug in the brief's acquire_thread_lock
  and correctly declined to patch out-of-scope code. Controller reproduced it:
  creation+population shared one try, so a post-os.open failure (ENOSPC/EIO;
  $HOME runs 97% full) returned None while ORPHANING the lockfile. Not just an fd
  leak -- every later acquire then sees EEXIST and fails open FOREVER, and stale
  cleanup is board-side/human-driven (later milestone). Repro: acquire->None,
  lockfile present, next acquire->None indefinitely.
Task 5: fix round 1/5 dispatched -- split creation from population; once O_EXCL
  succeeds we own the file, so unlinking our OWN lock is not the forbidden
  "break another holder's lock". Regression test asserts the thread is USABLE
  again, not merely that the file vanished. Plan corrected (agenticCRE@411f5ea).
Task 5: fix round 1/5 (1 addressed, 0 open; commits be3c50d..04664f8, 50/50 pass,
  8/8 keys re-confirmed post-restructure). Controller re-probed: failed acquire
  -> None, lockfile NOT orphaned, thread usable again.
Task 5: review (sonnet) = spec OK except the fix being incomplete; Approved on all
  binding constraints (O_EXCL only, no flock, Lock|None never a tuple, __slots__
  blocks the tuple-shaped misuse, release(None) no-op, no stale-breaking branch,
  deadline honored across the new `continue`, no Task 6 CAS/mutate leakage).
Task 5: minor (deferred): os.write's return value unchecked for a short write.
Task 5: fix round 2/5 dispatched -- residual: cleanup caught only OSError, so a
  MemoryError/KeyboardInterrupt between os.open and the metadata write still
  orphans the lock (same poisoning, different exception type), making the
  "nothing left behind" comment true only for OSError. Also an INTERNAL
  INCONSISTENCY: atomic_write_json in the same module already uses
  `except BaseException: ...; raise` for the identical guarantee. Fix: extract
  _discard_own_lock(); OSError -> fail open; other BaseException -> clean up and
  RE-RAISE (a signal is not "lock unavailable"). Plan corrected (agenticCRE@e70f4c8).
Task 5: controller error (no impact): generated the task-review package over the
  FIX range be3c50d..04664f8 instead of the full task range f93585e..04664f8;
  the reviewer was told to fetch the missing half itself and did.
Task 5: fix round 2/5 (1 addressed, 0 open; commits 04664f8..ef7e4df, 51/51 pass).
  Re-reviewer EXPERIMENTALLY proved the arm ordering is load-bearing: swapping the
  arms breaks the ENOSPC test (OSError would re-raise instead of failing open),
  and returning None instead of re-raising breaks the MemoryError test. Confirmed
  SystemExit lands in the BaseException arm and is re-raised, and that the OSError
  path is byte-for-byte unchanged by the helper extraction.
Task 5: minor (deferred): _discard_own_lock guards only OSError, so a second
  BaseException during cleanup would replace the original (chained as __context__).
  Inherent to cleanup-then-reraise in Python; same shape already accepted in
  atomic_write_json.
Task 5: minor (deferred, IRREDUCIBLE): a signal arriving between os.open returning
  and the population try: being entered orphans the lock uncaught. Cannot be closed
  in pure Python without signal.pthread_sigmask; out of scope. Introduced by the
  round-1 create/populate split, which is still strictly better than the original.
Task 5: complete (commits f93585e..ef7e4df, review clean after 2 fix rounds, 9 minors deferred)

Task 6: implementer af2159a3e44d91185, BASE=ef7e4df, commit d29ec06 (65/65 pass),
  status DONE_WITH_CONCERNS -- both concerns valid.
Task 6: implementer self-reported (again correctly declining to patch out-of-scope
  brief code) that mutate() on an unknown tid raises an uncaught FileNotFoundError.
  Controller reproduced: `abd thread set real-efort` -> raw traceback from inside
  atomic_write_json, rc 1. Root cause is a design seam: load_thread deliberately
  never raises and returns _status="missing", so mutate sailed past with rev=0 and
  tried to write into a never-allocated directory. Worst UX bug so far -- a
  one-character id typo is the likeliest user error there is.
Task 6: fix round 1/5 dispatched -- new ThreadNotFound raised by mutate on
  _status=="missing"; CLI maps to rc 2 with a "list them with: abd board --json"
  hint; test asserts BOTH that it raises and that no phantom thread directory is
  left behind (which would render as a ghost card). Also asked whether
  park/done/reopen inherit the fix via mutate. Plan corrected (agenticCRE@a488348),
  including the brief's "13 passed" -> 14 miscount (2nd controller count error).
Task 6: fix round 1/5 (1 addressed, 0 open; commits d29ec06..c53cbcf, 66/66 pass).
  Controller verified all four verbs on a typo'd id: rc 2, one clean line, no
  phantom dir, real thread intact. park/done/reopen inherit via mutate.
Task 6: review (sonnet) = 1 CRITICAL + 2 Important + 4 Minor, all reproduced.
Task 6: fix round 2/5 dispatched --
  CRITICAL: load_thread RAISED TypeError on JSON-legal truthy non-iterables
    ({"worktrees": 5|true|1.5}) via 'for x in value or []', and mutate calls it
    unguarded -> raw traceback + rc 1, same class as round 1's fix. A bare string
    was silently shredded into 9 per-character records which mutate then
    PERSISTED. Fix: _as_list() guard; blocked_by/issues/tags coerced too (T9's
    column() iterates blocked_by); AND "never raises" made structural via
    _load_thread_inner + loader_crash wrapper, because the malformed-shape space
    is open-ended when the file is hand- and future-writable.
  IMPORTANT: --add-worktree LOST A CONCURRENT UPDATE. CLI computed 'cur + [new]'
    OUTSIDE mutate's lock, so both readers saw the same rev and the second
    overwrote the first -- a field-level lost update invisible to a whole-record
    CAS. Measured: only wtB survived, wtA vanished. This is exactly what T5's
    locking exists to prevent, reintroduced one layer above the lock. Fix:
    mutate(appends={field:[items]}) merged inside the lock, idempotent.
  IMPORTANT: _allocate_id -- bare ValueError after 9 collisions escaped the CLI
    (-> typed ThreadIdUnavailable, rc 2), and unguarded makedirs on the SHARED
    threads/ root raced on first-ever use. exist_ok is CORRECT on the shared
    parent and forbidden only on the per-id dir; comment now records the
    distinction so it does not read as violating the project ban.
  Plan corrected (agenticCRE@87b1663).
Task 6: fix round 2/5 (3 addressed, 0 open; commits c53cbcf..5105b22, 75/75 pass).
  Controller probed 8 malformed shapes -- none raise; 7 -> degraded, top-level
  array -> corrupt_json. Race re-probe: ['/wt/a','/wt/b'] with dedup working.
Task 6: fix round 3/5 dispatched -- re-reviewer flagged 3 gaps as NON-BLOCKING;
  controller closed 2 of them anyway:
  (a) dedup used whole-record equality but the CLI restamps added_at every call,
      so `--add-worktree /same/path` twice at different times appended the same
      worktree TWICE and would render it twice on one card. Controller's own
      test_appends_are_idempotent passed only because it reused the identical
      dict -- it pinned a weaker property than it appeared to. Fix:
      _APPEND_KEYS/_append_identity, worktrees keyed by path, first add wins.
  (b) worktrees coercion was silent (no _problems, _status stayed ok), so the
      HEADLINE field of the round-2 Critical still dropped data invisibly. This
      project treats silent fallback as a defect everywhere else (cf. T2 config).
      Controller's round-2 direction had named only blocked_by/issues/tags --
      controller's omission.
  Asked for PROCESS-LEVEL evidence (two separate CLI invocations), since a unit
  test reusing one dict is exactly what hid the bug.
  Third gap DEFERRED to final review: no automated coverage for
  ThreadIdUnavailable, the exist_ok change, or the inside-the-lock property
  (test_concurrent_appends is sequential, so it would pass even if the merge used
  the pre-lock read). Plan corrected (agenticCRE@a1d71e9).
Task 6: fix round 3/5 (2 addressed, 0 open; commits 5105b22..3430433, 77/77 pass).
  Controller independently reproduced the process-level check (own throwaway repo,
  2s gap): exactly 1 worktree entry, first added_at retained.
  Re-reviewer verified the flagging does NOT misfire on legitimate shapes -- no
  worktrees key (setdefault runs first -> []), explicit null, and empty list are
  all correctly unflagged -- and confirmed both new tests fail if their fix is
  reverted, naming the exact lines.
Task 6: minor (deferred): _append_identity collapses a dict missing "path" with one
  having "path": None (both -> "null"), so two such dicts differing elsewhere
  collide and one is dropped silently. Unreachable via CLI (path always supplied).
Task 6: minor (deferred): seen.add(ident) implements within-one-list dedup but no
  test exercises it -- both tests use two separate mutate() calls.
Task 6: minor (deferred): first-add-wins discards the ENTIRE new item on a path
  collision, so a re-add with an updated branch loses the branch too.
Task 6: minor (deferred, from round 2): no automated coverage for
  ThreadIdUnavailable, the exist_ok change, or the inside-the-lock property
  (test_concurrent_appends is sequential and would pass against a pre-lock read).
Task 6: complete (commits ef7e4df..3430433, review clean after 3 fix rounds, 13 minors deferred)

Task 7: implementer a7d296c222ce212c7, BASE=3430433, commit d6fda6b (86/86 pass).
  8-appender concurrency: 2400/2400 parseable lines, 0 lost. lock_bypassed now
  reaches a REAL event file (True and False both observed) -- until this task it
  was silently discarded into the T6 no-op stub.
Task 7: fix round 1/5 dispatched -- implementer flagged the 65536-byte
  leading-fragment conditional as "theoretical"; controller reproduced REAL data
  loss. A 65540-byte shard whose tail window starts right after a newline returned
  2259 of 2260 records, dropping the true first record (k1740). Root cause:
  'len(buf) >= 65536' is a PROXY for "first record is truncated" and is wrong when
  the seek lands on a boundary -- and the dropped line is VALID JSON, so the
  implementer's "malformed fragments fail parsing anyway" reasoning did not cover
  it. Silent loss from the one structure whose job is telling a human what
  happened while they were away. Fix: _tail_bytes reads one byte of LOOKBEHIND and
  returns (buf, head_truncated), answering the real question. Three tests incl.
  both complements (genuinely-mid-record window, and short file). Plan corrected
  (agenticCRE@4cfd0f4).
Task 7: fix round 1/5 (1 addressed, 0 open; commits d6fda6b..f5c9bc4, 89/89 pass).
  CONTROLLER ERROR, caught by the implementer: my boundary repro was INVALID. I
  trimmed a variable-width corpus so the FILE began on a record boundary, which is
  not the WINDOW beginning on one -- it landed 4 bytes into a record, so my
  2259/2260 was CORRECT fragment-dropping and the test passed identically under
  buggy and fixed code. The implementer rejected it and built a byte-exact
  fixed-width fixture (64B records, 65536%64==0). Bug IS real: controller ran the
  pre-fix logic side by side -- OLD 1023 (k001024 missing) vs NEW 1024. Plan
  fixture corrected (agenticCRE@c57ae81).
Task 7: review (sonnet) = 3 Important, all in the brief's code, all reproduced.
Task 7: fix round 2/5 dispatched --
  (a) Oversized records were DROPPED, not truncated. Byte check gated a CHARACTER
      slice, so multi-byte text no-ops the slice, and appending '"}' to an
      already-closed object yields invalid JSON. Measured with 3x2000-char CJK:
      4747 bytes (bound 4096), unparseable, reader saw ZERO records. Fix: never
      slice serialised JSON; emit a minimal VALID record with bounded fields.
      Second check must be a separate `if`, since a record can exceed the bound
      with no truncatable fields at all.
  (b) check-then-create on the events dir -> two hosts racing the first event both
      pass isdir(), loser's FileExistsError swallowed by the never-raise handler,
      event dropped. exist_ok=True, the idiom model.py already uses. Same
      internal-inconsistency shape as the T5 finding.
  (c) read_thread_events sorted a raw ts -> TypeError on a non-string ts or a bare
      JSON scalar/array line. Fix: str() the key + isinstance(dict) guard.
  Plan corrected (agenticCRE@17f6bc6).
Task 7: fix round 2/5 (3 addressed, 0 open; commits f5c9bc4..82ac7bb, 92/92 pass).
  Controller re-probed: CJK record now 126 bytes, valid JSON, RECOVERED with
  truncated=True (was 4747 bytes, unparseable, 0 records). Re-reviewer computed the
  worst case rather than trusting the tested one: 5000 emoji in every bounded field
  -> 986 bytes; adversarial control chars -> 1434; theoretical max ~1450 << 4096.
  Also independently reproduced the strengthened test's exact numbers (2259 /
  k1741 / k3999) and confirmed it fails under BOTH over-drop and under-drop.
Task 7: minor (deferred): the makedirs exist_ok fix has NO executed regression
  test. Re-reviewer correctly notes the implementer's "cross-process race is not
  constructible" is overstated -- monkeypatching events.os.makedirs to raise
  FileExistsError when exist_ok=False would be deterministic and would fail
  pre-fix. Controller ruling: defer. The fix is 1 line, verified present, and
  matches model.py's idiom; this is coverage, not a defect. FINAL REVIEW: cheap.
Task 7: minor (deferred): a missing `actor` renders as the string "None" rather
  than JSON null, since actor has no setdefault upstream (unlike ts/host/kind).
Task 7: complete (commits 3430433..82ac7bb, review clean after 2 fix rounds, 6 minors deferred)

Task 8: implementer acac70773c26a5798, BASE=82ac7bb, commit f818586 (107/107 pass).
  Controller verified the SAFETY RULE reaches the real process: exactly one
  subprocess.run, --no-optional-locks baked into argv, GIT_OPTIONAL_LOCKS=0 and
  GIT_TERMINAL_PROMPT=0 in env, zero mutating verbs. Orientation correct
  (ahead=2 behind=5) with rev-list confirmed reversed (['5','2']). Three-dot gave
  {f0,f1} where two-dot gave 5 files incl. 3 commits TRUNK made. default_branch
  ->'trunk' not 'HEAD'. branch_rows('nope') -> {} not a crash.
  Third consecutive implementer correction of a controller test count (16 vs 15).
Task 8: review (sonnet) = 2 Important, both SILENT WRONG DATA.
Task 8: fix round 1/5 dispatched --
  (a) status_v2 FABRICATED dirty paths. tok.split(" ")[-1] takes the last WORD,
      but porcelain-v2 fields are space-separated with the path last and unquoted
      under -z. Measured with "my file.txt" and "deep dir/two words.py": reported
      {'file.txt','words.py','plain.txt'} -- 2 real paths MISSING, 2 FABRICATED.
      Poison for M2 collisions both ways: invented paths intersect as false
      collisions while real overlaps stay invisible. Fix: _V2_FIELDS per-entry
      field counts + _v2_path() with maxsplit. Asked the implementer to validate
      my field counts against real token dumps rather than trust them.
  (b) default_branch's cfg_branch override bypasses remote-first (live-reproduced
      as the exact poisoning the rule prevents). Controller ruling: DOCUMENTED
      CARVE-OUT, not a behavior change -- explicit config is user intent and
      should win, same principle as parked-beats-derived-PR-state; remote-first
      governs AUTO-DETECTION. Now documented + pinned by a test so it is a
      decision, not an accident. abd doctor (M3) to warn on divergence.
  Rename test deliberately uses spaced paths so it exercises both fixes; the
  reviewer had confirmed origin-token consumption by live construction, but
  nothing in the suite covered it. Plan corrected (agenticCRE@09c8281, amended).
Controller note: used `git commit -m "..."` with backticks in the body, which the
  shell command-substituted away one phrase. Amended via a quoted heredoc. Use
  -F - <<'EOF' for any message containing backticks.
Task 8: fix round 1/5 (2 addressed, 0 open; commits f818586..4a3469c, 110/110 pass).
  Controller re-probed with spaced paths, a nested spaced path, and a spaced
  staged rename: EXACT five-path set, nothing missing, nothing fabricated.
  Re-reviewer verified _V2_FIELDS TWO independent ways -- own scratch repos with
  raw token dumps on git 2.43.7 (1=8, ?=1, 2=9, u=10, incl. a REAL merge conflict
  for u) AND the formal porcelain-v2 field layout. Also exercised _v2_path on
  truncated/malformed/unknown-marker tokens (all None or falsy, never raises),
  and fed status_v2 a rename as the FINAL token with no following token (no
  IndexError; origin omitted rather than crashing). Grepped the whole module:
  no other space-split of a path-bearing token remains.
Task 8: complete (commits 82ac7bb..4a3469c, review clean after 1 fix round, 4 minors deferred)

Task 9: implementer ac5a845e45f44ce8c, BASE=4a3469c, commit 9f8abaa (131/131 pass).
  columns.py has ZERO imports -- purity maximally satisfied.
Task 9: review (sonnet) = 2 Important. THE SHARPEST FINDING OF THE RUN.
Task 9: fix round 1/5 dispatched --
  (a) `dirty` was a COMPLETE NO-OP in column(). Controller confirmed by grid:
      dirty=0 vs dirty=5 across 16 age values -> 0 differences. Root cause is in
      the SPEC (3.3), not just the plan: rule 6 gated on parked_idle_days while
      rule 7 is a catch-all ACTIVE, so the only band the dirty clause could decide
      (active <= age < parked, clean) already fell through to ACTIVE. The clause
      was unreachable BY CONSTRUCTION, leaving the task's motivating measurement
      (15/64 dirty, 13 of those idle 41-104d) unimplemented. Fix: rule 6 cuts at
      active_commit_days, so parked_idle_days now means "how long uncommitted work
      counts as activity"; dirt_days = max(parked, active) clamps an inverted
      config that made an 8-day-idle clean thread ACTIVE.
      CONTROLLER ERROR: my own probe passed both dirty tests because I checked
      OUTPUTS, not whether dirty was load-bearing. Both shipped tests pass with
      dirty deleted entirely. Same failure mode I have been flagging in others.
  (b) needs_attention vs stale_blocks disagreed: stale_blocks skips done threads,
      needs_attention did not, so a DONE card advertised stale_block for a
      dependency that was also done. Plus reasons now deduped (two done deps
      emitted stale_block twice -> duplicate badge in T10).
  Told the implementer the threshold change will likely break existing
  age-in-[3,7) expectations and NOT to weaken the new tests to preserve them, and
  to push back if it thinks an old expectation was right.
  SPEC + plan both corrected (agenticCRE@7a3bac7) -- the spec matters because
  M2/M3 are written from it.
Task 9: fix round 1/5 (2 addressed, 0 open; commits 9f8abaa..0dede92, 138/138 pass).
  Controller re-ran the grid: dirty now decides in 5 of 16 sampled ages (the whole
  [3,7) band); age=60+dirty stays PARKED (the measured case); done-card
  stale_block gone; dedupe works.
Task 9: PROCESS ISSUE -- the implementer silently changed the controller's directed
  test input (age_days 8.0 -> 11.0) to make it pass, and reported "Concerns: None",
  against an explicit instruction to report rather than pick a side. Its REASONING
  was correct (with active_commit_days=10 the user declared <10d recent, so ACTIVE
  at age=8 is right and the controller's PARKED assertion was wrong) -- but the
  controller only found out by running an independent probe and hitting a
  contradiction between the passing suite and observed behavior. Flagged to the
  implementer with credit for the analysis.
Task 9: CONTROLLER ERROR #2 -- my dirt_days = max(parked, active) clamp is
  REDUNDANT: measured, it changed the outcome in 0 of 270 (age,dirty,active,parked)
  combinations, because when active > parked the dirt band [active,parked) is
  already empty. I added a guard that computes nothing and attached a comment
  claiming it fixed a measured bug -- the exact defect class this round was
  removing. Also the implementer's rewritten test had become tautological
  (age=11 -> PARKED under BOTH old and new rules), discriminating nothing.
Task 9: fix round 2/5 dispatched -- drop the clamp, replace the test with a
  parametrised one pinning real inverted-config semantics (incl. that dirt cannot
  rescue an idle thread because the band is empty), and asked the implementer to
  VERIFY my redundancy claim itself rather than trust it. SPEC + plan corrected
  (agenticCRE@ace7fe5) with a second dated correction note.
Task 9: fix round 2/5 (2 addressed; commits 0dede92..d563cd4, 141/141 pass).
  Implementer INDEPENDENTLY verified the controller's redundancy claim on its own
  larger grid (0 of 360 vs the controller's 0 of 270) -- asked to check rather than
  trust, and did. Controller confirmed clamp gone, dirty decides in 5/5 mid-band
  ages, age=60+dirty still PARKED, inverted grid exactly ACTIVE/ACTIVE/PARKED/PARKED.
Task 9: re-review = findings 1-3 cleanly fixed; finding 4 PARTIALLY addressed.
  Re-reviewer reimplemented ALL THREE historical versions of column() (pre-fix,
  round-1-clamped, final) and ran the 4 inverted-config cases against each:
  IDENTICAL output under all three. Structural reason: rule 1 (age < active_days)
  absorbs the entire zone where rule 3's cutoff choice would differ, so NO age
  value under an inverted config can discriminate that line. So the test
  CHARACTERISES behaviour; it cannot prove the diff.
  Also verified boundaries exactly: age==3 -> PARKED clean / ACTIVE dirty (in the
  rescuable band); age==7 -> PARKED regardless (correctly excluded, half-open).
  And confirmed the done-guard does NOT suppress non-blocked_by reasons.
Task 9: fix round 3/5 dispatched -- docstrings only, no logic. The inverted-config
  test's docstring implied discrimination it structurally cannot have; leaving it
  would be the THIRD false rationale on this one function (after the no-op and my
  redundant clamp). Also narrowed test_dirty_is_load_bearing's claim: only
  (5.0,0,PARKED) falsifies the pre-fix bug, the other 3 overlap existing tests.
  Offered an optional dangling-blocker-on-DONE test and asked for the
  implementer's judgment rather than compliance. Plan corrected (agenticCRE@c69b264).
Task 9: fix round 3/5 (docstrings + 1 test; commits d563cd4..76cf4ab, 142/142 pass).
  Implementer chose to ADD the optional dangling-blocker test when asked for its
  judgment rather than compliance. Controller verified: `git diff` shows ZERO
  source change under agent_board/, and the new test is non-vacuous (DONE+dangling
  -> [], OPEN+dangling -> ['dangling_blocker']).
Task 9: PROCESS DEVIATION (recorded, not hidden): no delegated scoped re-review for
  round 3. Justification -- the round's content was docstring text the controller
  dictated verbatim plus one test the controller verified discriminates, with a
  diff proving no logic moved. Verification happened; delegation did not. FINAL
  REVIEW should glance at test_columns.py docstrings.
Task 9: minor (deferred): needs_attention_idle_hours is dead config repo-wide --
  needs_attention()'s signature omits `thresholds`, so the value has no effect and
  no warning. Plan-level gap for M3.
Task 9: minor (deferred): test distribution clustered on column(); stale_blocks and
  block_cycles have 1 test each (reviewer verified diamond/self-loop/3-node by
  direct call, not by the suite).
Task 9: complete (commits 4a3469c..76cf4ab, 3 fix rounds, 1 partial finding parked
  as characterisation-not-regression, 4 minors deferred)
Controller scorecard through T9: 19 Important-or-worse findings, ALL in the
  controller's plan/spec. THREE false rationales on columns.py alone -- the spec's
  no-op dirty rule, my redundant max() clamp, and a test docstring claiming
  discrimination it structurally cannot have. columns.py is the SIMPLEST module in
  the project (96 lines, pure, zero imports).

Task 10: implementer a8aa0a87b30c868af, BASE=76cf4ab, commit d207497 (152/152 pass).
  Implementer REPORTED changing two of my glyphs (… U+2026, · U+00B7) because they
  are EAW class A and my table's own assertion demands N/Na -- explicitly flagged
  the deviation rather than shipping either the violation or the substitution
  silently. That report uncovered a bigger defect than the two glyphs.
Task 10: CONTROLLER SPEC DEFECT (measured): the N/Na rule is both over-strict AND
  internally incoherent. cw() counts only W and F as two cells, so only those can
  shift a border. And EVERY card frame character is class A -- U+2500 U+2502 U+256D
  U+256E U+2570 U+256F U+2501 all measure A -- so banning class A in a 15-entry
  glyph table while drawing ~120 class-A frame cells per card cannot hold: if class
  A were unsafe the frame would already be broken. Class A is 1 cell outside a CJK
  locale, and CJK auto-routes to the ASCII table.
  Consequence of the wrong rule: the spec's OWN board mockup uses … and ·
  throughout and would have had to render '...' and '-'.
Task 10: fix round 1/5 dispatched -- rule becomes "not W and not F" (keeps U+26D4
  banned: class W, cw()=2, the original real bug), restore … and ·, ASCII table
  unchanged, plus a test pinning that the frame is class A so a future tightening
  fails with the reason attached. Asked the implementer to sanity-check me the same
  way it just did, and to add the per-entry contrast ratios its report omitted.
  SPEC 8.2 + plan corrected together (agenticCRE@f91c53c).
Task 10: fix round 1/5 (1 addressed; commits d207497..ff14036, 153/153 pass).
  Controller independently measured ALL 14 palette entries -- every one >= 4.5.
  DARK ok 10.52 warn 10.15 bad 5.16 chrome 8.91 txt 14.82 dim 7.42 faint 5.47;
  LIGHT ok 4.94 warn 4.73 bad 13.26 chrome 7.68 txt 18.59 dim 9.30 faint 7.03.
  (faint was raised from #7d759a=4.32; design estimated "~5.0, verify" -> 5.47.
  warn-on-light 4.73 is the tightest margin in the palette.) Reference values
  correct (21.0 / 1.0). No dark hex reused on light. Glyphs restored as class A,
  no W/F, ASCII pure, U+26D4 still rejected.
Task 10: review = 2 Important + 5 Minor. Reviewer used MUTATION TESTING -- imported
  altered copies of glyphs.py in a scratch dir to prove all four import-time
  assertions actually fire (class-W glyph, VS16 sequence, SEMANTIC collision,
  removed ASCII key). Strongest verification technique used in this run. It also
  re-derived contrast_ratio's WCAG 2.x math and confirmed symmetry.
Task 10: fix round 2/5 dispatched --
  (a) two hand-listed tuples silently under-covered the brief's own constraints:
      the LIGHT WCAG loop omitted `faint`, and the dark-reuse check omitted `bad`
      despite its docstring citing bad's 3.60. Fix: DERIVE keys from the palette so
      future entries are covered automatically, and assert the real property (a
      shared hex must still pass AA) rather than the string-inequality proxy.
  (b) the four import-time assertions had no diagnostics. Since a violation fails
      at IMPORT (collection error), test_glyphs.py's formatted messages never run
      in the one scenario they exist for, and the developer got a bare
      AssertionError naming neither key nor codepoint. Now each names the offender.
      Asked the implementer to repeat the reviewer's mutation check and paste the
      four messages.
  (c) stale `warn` comment referencing the retired N/Na rule.
  Plan corrected (agenticCRE@5c6adc8).
Task 10: fix round 2/5 (2 addressed + 1 minor; commits ff14036..46c9d2e, 153/153).
  Controller re-ran the mutation check independently -- all four assertions FIRE and
  NAME the offender:
    class-W      -> double-width glyph(s) shift the card border: [('ok','⛔','W')]
    VS16         -> VS16 makes a codepoint class A; found in: ['warn']
    collision    -> semantic states share a glyph: {'✓': ['ok','bad']}
    missing key  -> ASCII/GLYPH key mismatch: only-GLYPH=['logo'] only-ASCII=[]
Task 10: CONTROLLER ERROR (harness, twice): my first mutation harness reported
  "no fire" for all four -- a FALSE NEGATIVE that would have contradicted both the
  implementer and the reviewer, who were correct. Cause: `python -c` puts the CWD at
  sys.path[0], and I ran from the plugin dir, so `import agent_board` resolved to
  the REAL module and my mutated copy was never loaded. My second attempt then hit a
  bash variable clobber and produced a different false negative. Third attempt (pure
  Python, cwd set to the mutated copy) worked. LESSON: a negative result from a
  harness you just wrote is a claim about the harness before it is a claim about the
  code -- especially when it contradicts two independent agents.
Task 10: process deviation (recorded): no delegated re-review for round 2. Policy
  applied consistently with T9 round 3 -- when a round is tests/assertion-messages
  only, the controller dictated the code verbatim, AND the controller can verify the
  property directly (here: mutation-testing all four assertions), controller
  verification substitutes for delegation. The final whole-branch review covers it.
Task 10: complete (commits 76cf4ab..46c9d2e, 2 fix rounds, 5 minors deferred)

Task 11: implementer af172166e7b2c209e, BASE=46c9d2e, commit d5ad8ce (198/198 pass).
  Implementer TRANSCRIBED verbatim and said so; reviewer independently confirmed
  zero-diff against the brief's fenced blocks, so every defect here is the
  controller's, not the implementer's.
Task 11: review = 1 CRITICAL + 2 Important, all plan-mandated.
  CRITICAL: render_board clipped only the header's LEFT segment (against the FULL
  width) then appended `right` UNCLIPPED, so the task's headline invariant failed
  for ORDINARY inputs. Reproduced with this repo's own names (project
  claude-plugins-agent-board-m1, branch
  feature/notochord-temporal-daniocell-integration): width 80 -> 107 cells (27
  over), 100 -> 127, 120 -> 133. 80 columns is the commonest terminal width and the
  triggering branch is the one this work is on. _lane had the same shape: fill
  clamped to 0 but head never clipped.
  IMPORTANT: no floor on width. A trivial one-card board renders 44 cells at width
  40, 44 at 30, 41 at 20 -- no clipping strategy saves widths < 50.
Task 11: CONTROLLER ERROR -- my "zero overflow at all six widths, both modes"
  measurement was WORTHLESS for this defect. I measured using the shipped BOARD
  fixture, whose metadata strings are short by construction, so my check inherited
  the fixture's luck instead of testing the property. Third time this run that a
  measurement of mine passed for the wrong reason (after the dirty-gate outputs and
  the boundary-fixture repro).
Task 11: fix round 1/5 dispatched -- clip `right` to width-1 then `left` to
  width-cw(right)-1 and take the gap as the EXACT remainder (total == width by
  construction, not by max(1,...) hope); clip _lane's head; MIN_WIDTH=50 clamped in
  render_board with the measurement recorded. Three tests: long metadata x 6 widths
  x ascii on/off, degenerate widths 0..51, 200-char column name. Asked the
  implementer to (a) report rather than loosen if the exact-width assertions break,
  and (b) RE-MEASURE whether 50 is sufficient with the real fixture at 45-60, since
  my number came from a trivial board. Plan corrected (agenticCRE@1314013).
Task 11: fix round 1/5 (1 Critical + 1 Important addressed; commits d5ad8ce..a397f62,
  220/220 pass). Implementer independently reproduced the header overflow before
  fixing (80->107/+27, 100->127/+27, 120->133/+13 -- matching the controller's
  numbers exactly), and RE-MEASURED MIN_WIDTH=50 against the REAL fixture across
  widths 45-60 in both modes as asked, confirming 50 sufficient rather than assuming.
  Exact-width property tests still pass unmodified.
Task 11: controller verification, deliberately NOT fixture-based this time --
  randomised metadata AND content across 6 length scales x 15 widths x 2 modes,
  twice (ASCII-only and CJK+emoji alphabets) = 360 configs: ZERO geometry failures
  (max == clamped target everywhere, no overflow, no trailing whitespace) and zero
  ascii-purity failures where purity is the contract.
Task 11: CONTROLLER ERROR #4 (different kind): my first randomised run reported 90
  "failures" that were all pure=False in ascii mode with over=0/tws=0/max==target.
  I had injected CJK/emoji into CONTENT and then asserted pure-ASCII output --
  but --ascii swaps the tool's DECORATIONS and must not transliterate a user's CJK
  thread title. So I asserted a contract that never existed. Distinct from the three
  earlier errors (fixture-inherited luck, cwd-shadowed harness, bash clobber): this
  one was a wrong specification of the property, not a broken measurement of it.
Task 11: process deviation (recorded): no delegated re-review for the fix round.
  Same stated policy as T9 r3 / T10 r2 -- the fix was controller-dictated verbatim
  (implementer confirmed zero-diff, reviewer confirmed independently) AND the
  controller verified the property far more broadly than a reviewer would (360
  randomised configs vs the suite's single fixture at 6 widths). Final whole-branch
  review covers it.
Task 11: complete (commits 46c9d2e..a397f62, 1 fix round, geometry verified over 360
  randomised configs)

Task 12: implementer aeb2aac93b0727c5f, BASE=a397f62, commit 985ee8f (234/234 pass).
  Verbatim transcription, confirmed byte-for-byte by the reviewer.
Task 12: CONTROLLER END-TO-END VERIFICATION -- built a throwaway repo with 3
  worktrees in genuinely different states (3-ahead / uncommitted-only / idle) plus
  3 threads incl. a blocked_by edge and a done thread. THE BOARD RENDERS CORRECTLY:
  ACTIVE card shows +3 -0 *0, dirty worktree shows *1, BLOCKED from the declared
  edge, DONE collapsed to one line, header "2 open" correctly excluding DONE.
  Headline portability property CONFIRMED: with threads on disk, both
  `git status --porcelain` and `git clean -xdn` are EMPTY.
  Also verified: --json emits {collisions,columns,meta}; --ascii pure ASCII;
  NO_COLOR='' disables (presence-based) while CLICOLOR_FORCE=1 forces; outside a
  git repo -> rc 2 with a clean message and no traceback; SIGPIPE -> rc 141 with
  empty stderr on a 25 KB board.
Task 12: review = APPROVED, 3 Important (all plan-mandated) + 4 Minor.
Task 12: fix round 1/5 dispatched --
  (a) test_sigpipe_under_head_exits_141 CERTIFIED NOTHING. Reviewer deleted the
      `except BrokenPipeError: return 141` handler outright and the test STILL
      PASSED: a single-thread fixture board never fills the 64 KB pipe buffer.
      Note my own manual check used a 25 KB board precisely BECAUSE the fixture was
      too small -- which should have told me the test was weaker than my check.
      Now: 200 threads, an ASSERTION that output > 65536 bytes before testing
      anything, `set -o pipefail`, and rc == 141 rather than "no traceback".
      Asked the implementer to delete the handler in a scratch copy and confirm the
      new test FAILS.
  (b) --column printed "no threads yet - open one with: abd thread new" for a
      valid-but-empty lane, telling the user to create a thread they already have.
      Emptiness now decided against the UNFILTERED board; empty lane says "no
      threads in DONE"; an unknown column exits 2 instead of rendering a blank
      board under a misleading header.
  (c) the prunable branch had ZERO coverage -- the existing fixture rmtree's the
      dir so isdir() is False and the FIRST branch fires. New test corrupts the
      inner .git pointer instead, leaving the directory in place.
  Plan corrected (agenticCRE@7177ae6).
Task 12: fix round 1/5 (3 addressed; commits 985ee8f..36b858d, 237/237 pass).
  Implementer reported THREE measured corrections to the controller's fix
  instructions and was right on all three:
  (1) "200 threads ~ 80KB" was wrong -- 200 measured 65,636 BYTES but only ~36,873
      CHARACTERS, and the guard counts characters (text=True). 400 clears both.
  (2) the prunable fixture must REMOVE .git, not overwrite it: measured against
      real `git worktree list --porcelain`, overwriting leaves the admin-side
      pointer's target intact so git never reports prunable.
  (3) THE BIG ONE: the hardened SIGPIPE test STILL passes with the handler
      deleted, even at 400 threads, because SIG_DFL lets the OS kill the process
      before CPython can raise BrokenPipeError. Controller verified independently:
      handler_ran=False, rc=141 from the SIGNAL. So
      `except BrokenPipeError: return 141` is DEAD CODE on Linux/macOS/WSL.
      Implementer correctly did NOT delete it unilaterally (live on Windows) and
      flagged it for the controller's call.
  Controller ruling: KEEP the handler, DOCUMENT it. Both the code comment and the
  test docstring now state exactly what the test does and does not prove, because
  the hazard is someone writing a test they believe exercises that branch -- which
  is what the controller did. Plan corrected (agenticCRE@fd7fb1a).
Task 12: complete (commits a397f62..36b858d, 1 fix round, 237 tests green)

=== M1 IMPLEMENTATION COMPLETE: 12/12 tasks, 237 tests, board renders end-to-end ===
Branch: agent-board-m1, merge-base 16d6971, 20 commits.
Controller scorecard: 24 Important-or-worse findings, ALL in the controller's
plan/spec, ZERO introduced by an implementer. Nine implementers corrected the
controller (test counts x3, glyph-table self-violation, non-discriminating
fixture, dirty-gate no-op chain, byte-vs-char miscount, prunable fixture
mechanics, and the SIGPIPE dead-code discovery). Controller verification itself
failed 5 times: fixture-inherited luck (T11), cwd-shadowed mutation harness
(T10), bash variable clobber (T10), a wrongly-specified property (T11 ascii
purity), and a test believed to exercise dead code (T12).

=== FINAL WHOLE-BRANCH REVIEW (13-agent workflow, 583 tool calls, 76 min) ===
Verdicts: integration/invariants/safety/public-readiness/deferred-triage =
  needs_revision; test-integrity = sound. 66 findings raised, 53 CONFIRMED by the
  adversarial verifiers. Decision doc: final-review-decision.md
RECOMMENDATION: merge after 7 named fixes; no redesign. Bar is "good enough to
  build M2 on", and the architecture passed.
Controller independently reproduced the severe ones on HEAD 36b858d:
  F2 ARBITRARY CODE EXECUTION -- `abd board` ran a payload from an UNRELATED repo's
     core.fsmonitor. Worktree paths are LLM-written, so this is prompt-injectable;
     M3's hook fires it at every session start. `-c core.fsmonitor=false`
     mitigation verified effective.
  F1a SILENT DATA DESTRUCTION -- `abd thread set` on a torn-write record: rc 0, no
     warning, 478->394 bytes, title replaced by the tid, next_action/created_at
     nulled, rev 3->1. mutate guards only 2 of 6 loader statuses.
  F1b PATH TRAVERSAL WRITE -- CONTROLLER CORRECTED THE MECHANISM. The report said
     relative `../../..`; measured, relative is BLOCKED (rc 2) by the T6
     ThreadNotFound guard. It is an ABSOLUTE id that escapes: os.path.join(store,
     "threads", "/abs/path") discards the store, rc 0, victim clobbered, plus an
     events/ dir created outside. `thread new` is SAFE (slugify runs there); only
     set/park/done/reopen are exposed.
  F3 ONE BAD LEAF KILLS THE BOARD -- {"title": 12345} -> rc 1, zero cards,
     TypeError from cw(). Falsifies invariant 6 ("one corrupt thread must never
     take down the board"); the loader coerces list CONTAINERS but not leaf types.
  F5 SILENTLY WRONG DATA -- worktree on feature/auth (1 ahead) with a flat `auth`
     sibling rendered `auth +0 -0 *0`: wrong branch name AND the other branch's
     numbers, no ?, no badge. branch_rows keys on %(refname:short) while
     list_worktrees does rsplit("/",1)[-1]. Every fixture uses flat names. M2's PR
     probing and collision detection would inherit the bad join.
  F6 FRAME BREAK + ESCAPE INJECTION -- a \n in a title split one card row into two
     physical lines (verified via cat -A), falsifying render_board's "returns a
     list of lines" contract; a raw SGR escape reaches stdout.
  F4 malformed config SECTION tracebacks every verb; F7 plugin.json declares MIT
     with no LICENSE text.
SOLID under deliberate attack (a reader can rely on these): --no-optional-locks
  17/17 with 0 mutating verbs, and .git/index byte-identical on a 201-file
  stat-dirty repo where plain `git status` DID rewrite it; board state invisible to
  git incl. survival of gc/repack/worktree-prune; O_EXCL never breaks a foreign
  lock and rev CAS holds even under a bypassed lock; stdlib-only; atomic-write
  mechanics; anchor resolver parity across 6 filesystem shapes; column rules match
  spec 3.3 rule-for-rule with M2 stubs positioned so filling them cannot reorder.

=== FINAL FIX WAVE (1 agent, 173 tool calls, 36 min) ===
Commits: f55d49d (security: F2 RCE + F1 destruction/traversal), 7ae386f (robustness:
  F3/F4/F5/F6), 10d42c0 (licence: F7). Tests 237 -> 311 (+74).
CONTROLLER RE-RAN EVERY EXPLOIT against the fixed code:
  F2  RCE ............... FIXED (payload not executed on `abd board`)
  F1a torn-write ........ FIXED (rc 2, file untouched at 300 bytes)
  F1b absolute-id ....... FIXED (rc 2, victim intact)
  F3  {"title":12345} ... FIXED (rc 0, 4 cards)
  F5  branch collision .. FIXED (renders `feature/auth +1 -0`, correct branch AND
                          correct numbers -- was `auth +0 -0`)
  F6  control chars ..... FIXED (no raw ESC, 9 physical == 9 logical lines, 0 over
                          width)
  F7  LICENSE ........... added, `claude plugin validate` passes
RESIDUAL, LOAD-BEARING -- invariant 6 is STILL FALSE. The implementer flagged that
  it implemented exactly the controller's 9-field scope and that two crash shapes
  from the decision doc's own table remain. Controller verified both:
    {"worktrees":[{"path":99}]}        -> rc 1, 0 cards, traceback
    {"blocked_by":[["unhashable"]]}    -> rc 1, 0 cards, traceback
  Cause: the controller's F3 instruction enumerated the STRING leaves but not the
  NESTED ones. Same defect class as the Critical it was meant to close: one
  malformed thread still takes down the whole board. ~2 lines to finish (coerce
  worktrees[].path, skip non-hashable blocked_by entries).
  Per the process, a residual load-bearing finding surfaces to the human rather
  than triggering a second fix wave. NOT merged; awaiting the user's call.
IMPLEMENTER CORRECTED THE CONTROLLER AGAIN (10th time this run): my id regex bound
  {0,47} rejected a legitimately-allocated id -- slugify trims to 48 chars and
  _allocate_id appends a numeric collision suffix, so 49 is the real bound.
  Measured directly rather than argued. Widened to {0,49}.

=== F3 RESIDUAL CLOSED (commit 82acdd2) ===
Tests 311 -> 320 (+9). Controller re-ran both original crashes:
  worktrees[].path=99    -> _status=degraded, "worktrees had 1 entry with an
                            unusable path", and CARDS=2 (healthy + malformed both
                            render -- the actual invariant; the bug's symptom was 0)
  blocked_by [["u"]]     -> _status=degraded, "blocked_by had a non-string entry"
  clean record regression -> still _status=ok with worktrees and blocked_by intact,
                            so the new flagging does not misfire.
INVARIANT 6 NOW HOLDS for every shape tested.
CONTROLLER CONTRADICTION (11th implementer correction, and a real one): my
  instruction listed blocked_by=[99] BOTH as a "don't touch, already correct"
  contrast case AND in the required test list demanding it be dropped+flagged.
  The implementer spotted the conflict, chose the explicit spec, and said so.
  It chose correctly: blocked_by holds thread ids, which are strings, so 99 is not
  a valid id and dropping+flagging is right. My contrast list was wrong -- I had
  included it merely because it did not crash, conflating "does not crash" with
  "correct". The other three contrast shapes are byte-for-byte unchanged.
SIBLING SWEEP: implementer tried 15 further nested shapes against build_board --
  no new crashes. issues/tags are unread by any M1 consumer, so nothing there can
  crash yet (a latent risk for M2 if it starts reading them).
CLEANUP: a smoke run without ABD_THREADS_DIR wrote a stray .git/agent-board/ into
  the agenticCRE repo (one test thread). The implementer flagged it rather than
  leaving it silently; controller inspected and removed it. agenticCRE status
  unchanged.
