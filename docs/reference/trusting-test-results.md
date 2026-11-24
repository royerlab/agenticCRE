# Before you believe a test result

A wrong `PYTHONPATH` does not look like an error. It looks like a test suite with
failures in it. On 2026-08-31 roughly **450 failures were reported as real
regressions across six branches**, twice each with identical counts, and every
one was an artifact of running the suite against a different worktree's source.
Reproducibility proved nothing, because the same wrong path was wrong the same
way every time. The true numbers were 0 to 3 failures per branch against a base
of 0.

## The rule

```bash
cd <your worktree>
source ./scripts/activate_grelu.sh        # relative path, no pipe, no redirect
./scripts/assert_agenticcre_tree.sh       # exits 1 if the tree is wrong
TEST_MODE=fast python -m pytest tests/unit -q
```

Run the assertion as its own command, and do not report a test result from a
shell where it did not pass.

## The three ways to get this wrong

**Sourcing another worktree's copy by absolute path.** `activate_grelu.sh`
shadows `PYTHONPATH` with the worktree *containing the script*, by design. So
`source /other/wt/scripts/activate_grelu.sh` shadows `/other/wt` while you sit in
your own tree, and your tests exercise its source. This is the one that produced
the 450 failures, and it entered through instructions handed to a fleet of 37
agents, so it reached every one of them at once. One agent caught it, ignored the
instruction, and was right to.

**Piping or redirecting the source line.** `source ./scripts/activate_grelu.sh |
tail -3` and `r=$(source ./scripts/activate_grelu.sh; python -m pytest ...)` both
run the script in a **subshell**. Every export dies with that subshell, the
editable install wins in the parent, and the script's own success banner still
prints cheerfully from inside the subshell. A check *inside* `activate_grelu.sh`
cannot detect this, which is why the assertion is a separate command.

**Measuring against a stale or wrong ref.** The same class of error, one level
up. A baseline is only a baseline if you check what it is: `git rev-parse HEAD`,
and `git rev-list --count HEAD..origin/<base>`. A local branch name can sit 160
commits behind its remote, or be a different branch entirely — one "baseline"
here turned out to be a divergent feature branch, which invented five phantom
inherited failures.

## How to tell an artifact from a regression

An artifact has a signature worth memorising:

- The failure count is **large** — dozens to hundreds, not one or two.
- Failures span **unrelated modules**, including files the change never touched.
- Many are **collection errors** rather than assertion failures. A tail line
  reports both as "failed", and they are not the same thing.
- It **reproduces exactly**, because the cause is deterministic.

A real regression from a scoped change is usually a handful of failures in the
code path that changed.

## The general form

Every instance here shares one shape: a measurement was trusted without checking
what it measured. The cheap defence is to ask, before reading any number, *what
would this look like if everything were fine?* If the answer matches what you are
looking at, the measurement is not telling you anything.

See also `scripts/assert_agenticcre_tree.sh` and
`tests/unit/test_tree_resolution_guard.py`, which fails if the guard ever stops
detecting the wrong tree.
