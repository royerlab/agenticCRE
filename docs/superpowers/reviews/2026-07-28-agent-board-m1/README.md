# agent-board M1 — execution record

The record of building [the M1 plan](../../plans/2026-07-28-agent-board-m1.md) from
[the design spec](../../specs/2026-07-27-agent-board-design.md), via
`superpowers:subagent-driven-development`: 12 tasks, one fresh implementer subagent each,
a spec-and-quality review after every task, and one broad whole-branch review at the end.

**The code is not in this repo.** `agent-board` is a Claude Code plugin; it lives in
`yangjun9095/claude-plugins` on branch `agent-board-m1` (38 commits from base `16d6971`).
Only the design record and this execution record land here, because the plan and spec do.

These four documents were written into a git-ignored scratch workspace
(`.superpowers/sdd/2026-07-28-agent-board-m1/`) that any `git clean -fdx` would erase.
They are promoted here verbatim — copied, not moved; the originals remain in the worktree.

## Why keep this

Not as a build log. Two things in it outlive the plugin:

1. **A calibration on what a green test suite is worth.** All seven merge blockers found
   by the final review were invisible to all 237 tests passing at that moment, and five of
   the seven sat in code that a task-scoped review had already signed off as clean.
2. **A measured failure profile of subagent-driven development itself** — including where
   the controller (me) was wrong, and how the implementers caught it.

## What happened

Every one of the 12 tasks failed its first review. Twenty-one fix rounds ran across them
(three on Task 3, the resolver; one or two elsewhere), and 24 Important-or-worse findings
were caught during execution. **All 24 were defects in the plan or spec — the controller's
own work — not in an implementer's code.** Nine were caught by implementers declining to
follow an instruction they judged wrong, including one where the plan's own text
contradicted itself. Twenty-three Minor findings were triaged and deferred with reasons.

The final whole-branch review then found seven blockers (F1–F7) that the per-task reviews
had missed, among them arbitrary code execution during a plain `abd board` (git would honour
a `core.fsmonitor` payload from a repo the tool merely *looked at*), silent destruction of a
torn-write record on a normal `abd thread set`, and a path-traversal write primitive via an
absolute thread id. All seven were fixed and independently re-verified; the suite went
237 → 311 → 320 tests as the fixes landed with their own regression coverage.

The reviewer's structural diagnosis, from §7 of the decision doc:

> The unifying diagnosis is that this project reviewed each part exhaustively and the seams
> not at all, which is exactly what the twelve-task decomposition would predict.

Each blocker lived at a *join*: two functions with disjoint key spaces, a scrupulously
fail-soft producer feeding a type-assuming consumer, a status enum with six values behind a
guard covering two, a git invocation audited for what it does and never for *whose
repository it does it in*.

## Where the controller was wrong

Worth stating plainly, because it is the part a build log usually omits. My own verification
failed five times, and four of the five were the **same** failure: a measurement that passed
for the wrong reason — a fixture whose short strings hid an overflow, a mutation-test harness
whose working directory shadowed the mutated copy, an asserted ASCII-purity property that had
never been a requirement, and a test I believed exercised a branch that was unreachable.
The final review round produced three more instances of that identical pattern, and four of
its six review dimensions were rated `needs_revision` by their adversarial verifiers — in
every case the verifier was right.

The generalisable rule: **a verification that confirms what you expected is not evidence
until you know it could have failed.** Three of six dimensions certified the width invariant
using the same function as its own oracle, and reported clean on inputs that visibly break
the frame.

## The four documents

| File | What it answers |
|---|---|
| [`execution-ledger.md`](execution-ledger.md) | What happened, in order — every dispatch, review verdict, fix round, deferred minor, and ruling. 764 lines, append-only, flat. Grep it (`^Task 7:`, `minor (deferred)`, `fix round`); do not read it front to back. Written as a recovery map for surviving context compaction, which is also what makes it a complete audit trail. |
| [`final-review-decision.md`](final-review-decision.md) | The merge decision. §2 is the seven blockers with reproductions; §3 fix-before-M2; §4 what is genuinely fine to defer; §5 the invariants re-measured under attack; §6 coverage gaps; **§7 the assessment of the process itself, and the most useful section in this directory.** |
| [`final-fix-wave-report.md`](final-fix-wave-report.md) | How F1–F7 were fixed, with before/after evidence per blocker, plus every deviation from the fix instructions flagged rather than silently resolved. |
| [`f3-residual-report.md`](f3-residual-report.md) | F3's residual: two nested malformed shapes still took the board down after the first fix. Traced crash sites, TDD failing-output-first, the model-layer-only fix, and a sibling sweep for the same shape elsewhere. |

## Not promoted

Left git-ignored in `.superpowers/sdd/2026-07-28-agent-board-m1/` on the
`claude-plugins-agent-board-m1` worktree, per the repo's rule that committed docs are
summaries rather than raw logs:

- **24 `review-<base>..<head>.diff` files** (~400 KB) — review packages, fully regenerable:
  `git diff -U10 <base>..<head>` in the plugin repo. The ledger names the exact range for
  every task.
- **24 `task-N-{brief,report}.md`** — per-task dispatch briefs (extracts of the plan, via
  `scripts/task-brief`) and implementer reports. The ledger already carries each task's
  outcome, findings, and rulings; these are the underlying detail.

## Provenance

Promoted 2026-07-30. Original workspace:
`github_repos/claude-plugins-agent-board-m1/.superpowers/sdd/2026-07-28-agent-board-m1/`
(`progress.md` is this directory's `execution-ledger.md`; the other three keep their names).
