# Handoff — install and launch, 11–15 December 2026

Fourteen pull requests landed on `main` in four days. This records what changed, what
is now true of a fresh clone, what is still **not** verified, and what the next person
should pick up. Written at `3c7d5202`.

The goal driving all of it: **a wet-lab biologist who is not fluent at a terminal should
be able to install AgenticCRE and see it do something** — the shape of installing Claude
Code, signing in through a browser, and typing.

---

## The method, because it is the part worth reusing

Every change came out of the same loop:

1. Clone `main` into an empty directory and follow the README exactly as written.
2. Record each step as works / confusing / broken, from a newcomer's position.
3. File a GitHub issue for each defect, with the literal command, exit code and output.
4. One model writes the fix in its own git worktree; **a different model reviews it**.
5. Merge only on a clean verdict *and* green CI.
6. Re-clone and run the loop again.

Two rules did most of the work.

**The reviewer is never the author's own model.** This caught things tests did not: a fix
gated on a constructor argument while the documented procedure used an environment
variable, so the documented path bypassed it entirely; a credential still reaching the
`claude` command line through `--mcp-config`; a `#` comment inside a copyable block that
breaks in interactive zsh.

**Acceptance tests are behavioural, not unit.** "On a machine where `import ledidi`
fails, the user is warned before any spend" is checked by building that machine and
running the command, not by reading the code. Several changes passed their unit tests
while leaving the user-visible behaviour wrong.

---

## What landed

| PR | What it fixes |
|---|---|
| #682 | `fetch-data --tier N` reported failure after downloading everything it could |
| #683 | `agenticcre stream` silently ran `claude-sonnet-4-5` while everything else defaulted to Opus |
| #684 | Ledidi ignored `AGENTICCRE_MAX_OPT_ITERS` / `_INITS`; its default was ~14 h on a laptop |
| #685 | A gateway run kept its three role agents on Claude via the `opus` alias |
| #686 | The DanioDecima checkpoint was obtainable; the source tree that loads it was not |
| #687 | README: one install path, a free first run, costs stated before they are spent |
| #688 | `docs/setup-with-your-agent.md` — hand the install to a coding agent |
| #692 | The optimizer probe named Ledidi on machines that could not import it (#629) |
| #693 | `design --demo` failed on every clone; demo data vanished in a pip install |
| #695 | `list-celltypes` reported missing data as an empty scientific result; `make doctor` called a healthy `uv` install broken |
| #696 | MCP servers received the whole environment, putting credentials on the command line (#661) |
| #697 | Keeps the release-readiness plan in the repository |
| #698 | The browser login is the preferred credential everywhere; the run names what it bills |
| #699 | Restores `main` after #696 and #685 disagreed about the same dictionary entry |

## What is true of a fresh clone now

Verified on `main` at `3c7d5202`, macOS arm64, clean clone, `uv venv --python 3.12` plus
`uv pip install -e '.[dev]'`:

- the install completes, exit 0, about a minute and 1.8 GB;
- `agenticcre --version` and `--help` work;
- **the free path works with no credentials at all** — `ism-demo` and `seeds-demo`
  against the trajectories that now ship in the package;
- `fetch-data --list` and `--tier N --dry-run` report honestly and exit 0;
- a signed-in user runs on their Claude account, and the run says so before it spends.

The install is no longer the wall. What remains is everything after it.

---

## What is NOT verified — read this before claiming anything

**Nothing in #698 has run on HPC.** The credential work was exercised on one Mac. The
SLURM gate rewrites in `submit_bench.slurm`, `submit_task.slurm` and `submit_m6.sh` were
read from the gate code and run locally. Before trusting a cluster run, confirm:

1. whether a login written to `$HOME/.claude` on a login node is visible from compute nodes;
2. whether `CLAUDE_CONFIG_DIR` has to be set there for the bundled CLI to find it;
3. whether a long benchmark sweep on a subscription hits plan limits where a metered key
   would not — `--auth api-key` exists for exactly that, and is the honest answer if it does.

**No zebrafish design has ever run to completion on a laptop.** `docs/reference/danio-optimization-pilot.md`
has been a release gate since November and is still unexecuted. Budget roughly 85 minutes
of CPU per optimization (`sdk/compute.py` measures 102.3 s per Ledidi iteration on 8
threads). Until somebody runs it once, any estimate of that work is a guess.

**The zebrafish discovery data is still unpublished.** The checkpoint (2.06 GB, Zenodo)
and the GRCz11 genome are public; the Zebrahub atlases, peaks and embeddings are not. A
reader outside the lab can optimize but cannot discover.

---

## Loose ends, in the order I would take them

1. **`make doctor` still tells a signed-in user to export a key.** `Makefile:97` prints
   `ANTHROPIC key : FAIL → export ANTHROPIC_API_KEY=sk-ant-...` when a browser login is
   exactly what they have, and `make api-key-check` hard-fails without a key. Both now
   contradict the default #698 established. Small, and it is the first thing a new user
   runs. File it, then fix it.

2. **`--dry-run` is the worst-named flag in the project.** It makes live API calls, and
   it needs an API key because it routes through the legacy client — so the command that
   sounds like a free rehearsal is both costly and unavailable to a subscription-only
   user. The real fix is retiring it; see the `AgenticCREClient` retirement work.

3. **PyPI.** The name `agenticcre` is free on PyPI and TestPyPI. Missing: a semantic
   version tag (the version is the literal `0.1.0` in `pyproject.toml`, and
   the repository has no `v0.1.0` tag), a trusted-publishing workflow, and a
   TestPyPI rehearsal. #693 cleared the blocker by
   packaging the demo data — without it, `pip install agenticcre` would have shipped a
   package whose only free first run did not exist. Publishing is effectively
   irreversible; do the preflight below first.

4. **One preflight that answers "will this work, and what will it cost?"** before any
   token is spent: which credential gets billed, which optimizer was selected and whether
   it imports, what data resolves, expected cost and wall time. `make doctor` wants to be
   this and is not — it is conda-shaped and only runs when someone thinks to run it.
   Making it `agenticcre doctor`, in the package, called automatically before the first
   request, would collapse most of the failure modes below into one place.

5. **Write the failure modes down**, with a test that every command printed in the README
   actually runs. The recurring shapes were: the tool knows something is missing but says
   it after the money or in the wrong language; the docs and the binary disagree; the
   environment is ambiguous and the tool guesses silently; the affordances that look safe
   are not; and mechanical copy-paste hazards. The second class is entirely preventable
   by machine.

---

## Traps that cost time this week

**A stale venv reports different credential precedence.** `claude-agent-sdk` 0.2.165
(what `pyproject.toml` pins) bundles Claude Code 2.1.294, which prefers an exported
`ANTHROPIC_API_KEY` over a stored login. Version 0.2.105 bundles 2.1.183, which prefers
the login. Both were on this machine; a verification run through the older one produced a
contradiction that looked like a bug and was not. **Check the SDK version before trusting
any credential observation**, and never pin an `authMethod` string in documentation.

**`python -I` silently discards `PYTHONPATH`.** It implies `-E`, so a test run meant for a
worktree quietly exercises the installed package instead. One reviewer caught this in its
own work by noticing the output was impossible.

**Squash-merging a stacked PR closes its child.** Merging #685 deleted the branch #694 was
based on; GitHub auto-closed #694 and refuses both reopening and a base change afterwards.
The work was recovered as #698, but the branch had to be rebased with `--onto` to avoid
replaying content the squash had already applied. Land the base first, retarget the child
*before* deleting anything, or do not delete the branch on merge.

**Two correct changes can still break `main`.** #696 asserted a key is absent from the
agent's environment; #685, merged an hour later, set that same key to the empty string on
purpose. Neither saw the other, both were right, CI went red. Squash merges hide this kind
of interaction — run the suite against the merge result, not just each branch.

---

## Where things are

- `main` at `3c7d5202`, all fourteen PRs merged, CI green.
- No open pull requests from this work. #619 predates it.
- Session worktrees and branches removed; `backup/auth-pre-rebase-1959` and
  `backup/signals-pre-rebase-2001` kept in case a rebase needs auditing.
- The release-readiness plan that started this is at
  `docs/proposals/release-readiness-test-plan-2026-12-11.md`. Several of its findings are
  now closed; it is the record of the method and the starting state, not current status.
