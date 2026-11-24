# night watch — watching the agents that build agenticCRE

Status: v1 shipped 2026-08-25. Code at `scripts/nightwatch/`.

This document records two things: what Loic Royer's "luxar night watch" turns
out to be, and what we built here instead of guessing at it.

---

## 1. What luxar night watch is

The tool itself is not reachable. No repository named `night-watch`,
`nightwatch`, `luxar-watch`, `agent-board`, `agents-dashboard` or
`luxar-agents` exists under `royerlab` (all 203 repos enumerated) or under
`royerloic` (16 visible repos). `gh` code search does not index private repos —
control-tested: public royerlab repos return hits, `luxar` returns zero for
strings confirmed present via the contents API — so those empty results carry
no information. There is no public web trace. It is most likely an unversioned
script on Loic's Mac or on the `obsidian` workstation.

Its operational footprint in `royerlab/luxar` is extensive, and the operating
model reconstructs from it cleanly. Everything below is verified via `gh`.

**GitHub is the entire control plane.** There is no local coordination state
that matters.

| Layer | What it is |
|---|---|
| `TODO.md` | Human strategy in Loic's voice. Release tracks R1–R21. |
| GitHub Issues | The work queue. 629 issues; **331 (53%) auto-filed** by a "PR review pipeline" that reads merged PRs and writes new, fully-specified issues carrying measurements. |
| Labels | The state machine. See below. |
| Worktrees | One issue per branch. 70% of 300 sampled branches are `issue-NNNN-<slug>`; ten are literally `worktree-<topic>`. |
| `luxar-agent` CLI | The orchestrator. Subcommand `pause`; state file `state/agent-prs.jsonl`. **Present in no readable repo** — referenced only at `TODO.md:218` and `:220`. |
| `royerlab/luxar-ci` | 3–5 ephemeral rootless-podman runners on `obsidian`, with a 60-second heartbeat, a ghost reaper and a daily GC, all systemd `--user` units. |

**The labels name the system's own parts.** Read the descriptions:

| Label | Description | Uses |
|---|---|---|
| `priority` | "prioritised by **the orchestrator and the fleet**" | 97 |
| `on-hold` | "Human opt-out: **the issue agent** must not touch this" | 12 |
| `hold` | "Frozen — agent must not touch this PR until released" | 0 |
| `follow-up` | "Opened by **the PR review pipeline**" | 331 |
| `in-progress` | "We have an open PR for this issue" | 379 |
| `blocked` | "Tried and failed; see comment" | 53 |
| `needs-info` | "Someone posted a question for @royerloic" | **2** |

That last row is the whole point. In a repo of 1,472 PRs the fleet has escalated
to the human **twice**. The night watch is not a stream of interruptions; it is
a board you can ignore.

**The rest of the model:**

- **A claim lock.** `scripts/check_open_issue_pr.py`, run before starting work
  and again immediately before `gh pr create`. From PR #2012: *"Local branches
  and checkout-specific state cannot coordinate independent hosts. GitHub's
  open PR set is the repository-wide source of truth."* Filed after issue
  #2011, *"Three PRs opened for one doc issue"*.
- **A red-dev watcher** polls CI roughly every 20 minutes, around the clock, and
  files a templated issue: *"dev is red at `<sha>` — integration break … fix
  this FORWARD on dev promptly. Likely culprit (last merged into dev): #NNNN."*
  41 exist; 34 of 41 land on a 20-minute boundary; creation times include 00:01,
  01:40, 03:20, 04:40 UTC. luxar has exactly one GitHub Actions cron (daily), so
  this runs on Loic's own hardware.
- **The AskUserQuestion mandate.** luxar `CLAUDE.md` Development Philosophy #8:
  *"ALWAYS use the `AskUserQuestion` interactive tool for any decision point —
  never pose choices as inline prose."* This is what makes "needs input" a
  machine-detectable event rather than a paragraph someone has to read. #7
  warns every agent that peers are working the same tree.
- **Throughput.** 23 PRs/day in the sampled window, peaking at 42. 25% opened
  between midnight and 07:00 Pacific; no hour of the 24 is empty. Median PR
  lifetime 7 hours, median churn 625 lines. Every PR is authored as `royerloic`
  — which is exactly why an external dashboard is needed: git cannot tell the
  agents apart.
- **Named worker roles**: fix workers, issue workers, review workers (issue
  #2038), running alongside CI on the same box.

---

## 2. What the harness already gives you

Before building anything, this is what Claude Code 2.1.243 exposes on this
machine. All verified by inspection, not from documentation.

**`claude agents` is already a four-column board.** With no flags it renders an
interactive TUI whose columns are `review` / `blocked` / `working` / `done`,
and whose `blocked` column is labelled **"Needs input"** — *"Sessions that have
a question or need your decision land here."* It refuses a non-TTY stdout,
which is why it is easy to mistake for a JSON printer. Its header reads
`N awaiting input · claude agents`. If you want a board and nothing more, this
is it; night watch exists because a browser page over an SSH tunnel, per-agent
SLURM state, and pane content are not in it.

**`~/.claude/sessions/<pid>.json`** is a live registry the CLI keeps current for
every running session. Nineteen fields, including `status` (`busy` | `idle` |
`waiting`), `waitingFor`, the `tmux` pane address, `messagingSocketPath` and
`statusUpdatedAt`. `claude agents --json` returns a strict 8-field subset and
drops the tmux pane and every timestamp — read the file.

**Seventeen hook events** exist in this build: `SessionStart`, `SessionEnd`,
`UserPromptSubmit`, `PreToolUse`, `PostToolUse`, `PostToolBatch`,
`PostToolUseFailure`, `PermissionRequest`, `Notification`, `Stop`,
`StopFailure`, `SubagentStart`, `SubagentStop`, `PreCompact`, `PostCompact`,
`Elicitation`, `ElicitationResult`. A single user-level config observes every
agent's tool calls; subagent calls carry `agent_id` and `agent_type` while
main-thread calls have them null. `SubagentStop` additionally hands you
`agent_transcript_path` and `last_assistant_message`.

**Subagents are not inline in the parent transcript.** A grep for
`"isSidechain":true` across every top-level project transcript returns zero
files. Subagent turns live at
`~/.claude/projects/<slug>/<session-uuid>/subagents/agent-<agentId>.jsonl`, each
with a sibling `.meta.json` naming the agent type, model and team. Inside those
files `isSidechain` is true and `sessionId` is the **parent's** id — that pair
is the attribution key.

**Push primitives exist**, and polling is discouraged. `SendMessage` takes
`notify_when_idle: true`, a one-shot subscription that fires when a named
session next goes idle; its own contract says *"Never poll ListAgents in a
loop."* `Monitor`, `PushNotification` and `CronCreate` are also available.
`~/.claude/policy-limits.json` sets `remote_control_at_startup: false` here, so
`PushNotification` reaches the terminal but not a phone until that changes.

---

## 3. The detector that does not work

The obvious design is to tail a session transcript for an `AskUserQuestion`
tool_use block with no matching tool_result.

**Measured 2026-08-24 on login-02: 111 `AskUserQuestion` tool_use blocks across
22 transcripts, 0 unmatched — while a dialog was visibly on screen in a pane
whose transcript had not been appended to for 35 minutes.**

The harness writes the transcript when a question is **answered**, not when it
is **asked**. A detector built on it passes every test you write for it and
never fires at 3am. Two independent agents reproduced this. It is recorded in a
comment at the top of `scripts/nightwatch/rules.py` so nobody rebuilds it.

**Two detectors that do work:**

1. **Registry `status == "waiting"`.** Set by the harness itself; the same
   signal `claude agents` puts in its *Needs input* column. Works
   retroactively, on questions asked before the tool existed. Session-level
   only: it cannot say which subagent asked, or what.
2. **A `PreToolUse:AskUserQuestion` hook.** Fires at ask time, carries
   `agent_id` and the question text. Only sees questions asked after install.

night watch uses 1 as the floor and 2 to add the question text and the subagent
attribution.

**And two ways the registry alone is still wrong**, both found by adversarially
reviewing the first version of this tool and both now pinned by a mutation-tested
guard:

- *False positive.* `status == "waiting"` has more than one cause. Of eleven
  live sessions the only one reporting it was wedged on a cross-session message
  from another of the user's own agents — one `queue-operation` enqueue with no
  matching dequeue, 3.6 s before the flag flipped, its last human answer 37 s
  earlier. Every other session had enqueue == dequeue. That is a **STALLED**
  lane, not an alarm.
- *False negative.* An agent that asks in **prose** and ends its turn goes
  `status=idle`, indistinguishable from one that finished. Three of the seven
  sessions the first version filed under PARKED had written an explicit
  blocking ask. Two asked mid-message, so scanning only the last line catches
  one of three. The board now scans a 25-line window of the pane.

**Two further correctness hazards.** `status` never expires — a session was
measured advertising `idle` on a 5.2-day-old timestamp — so liveness must come
from `/proc/<pid>`, and staleness from `statusUpdatedAt` against the harness's
own bands (flowing < 3 min, slowing < 15 min, ×5 when not busy). And
`~/.claude/sessions` sits on NFS home keyed by bare PID **with no hostname
field**, so a second login node would silently alias into one roster.

---

## 4. What we built

`scripts/nightwatch/` — stdlib only, no daemon, no port claimed unless you ask
for one. A sweep of 11 sessions including tmux panes, git and squeue measures
**0.6 s**, which is why nothing caches and there is no supervisor.

Seven lanes, decided by one pure ordered first-match-wins function
(`rules.py::lane()`): **NEEDS YOU**, **STALLED**, **WORKING**, **ON COMPUTE**,
**IDLE**, **PARKED**, **GONE**. `ON COMPUTE` is a lane rather than an alarm so a six-hour
Decima run never escalates; `NEEDS YOU` is checked *before* it, because a
session sitting at a prompt is not running anything in-band.

Surfaces: `board` (once), `watch` (repaint in a tmux pane), `serve` (loopback
HTTP for an SSH port-forward), `attach` (jump into a pane), `install` (wire the
hook), `doctor` (report which signals are live).

See `scripts/nightwatch/README.md` for usage.

### The second axis: issue -> PR -> review

Added 2026-08-25 after the user identified the shape of Loic's system: agent
teams driving the agents, and a dashboard reporting per-session status against
the issue -> PR -> human-review loop. Both halves check out against what is on
disk.

**Agent teams are a real harness mechanism.** `~/.claude/teams/<team>/config.json`
holds a roster (`name`, `agentType`, `model`, `tmuxPaneId`, `cwd`,
`backendType`, `color`) plus `leadAgentId` / `leadSessionId`, and
`inboxes/<member>.json` holds messages with a `read` flag. Five teams exist
here; the largest has 13 members.

**The agent-to-PR join is already written for you.** The harness emits a
`pr-link` transcript record whenever a session opens a PR. Measured: 977 for
`royerlab/agenticCRE`, covering PRs #215-#280 across 10 sessions. This is
luxar's unreachable `state/agent-prs.jsonl`, for free.

**The loop itself does not exist here yet, and that is the finding.**

| | declares a closing issue | carries a review |
|---|---|---|
| `royerlab/luxar` | **178 / 250 (71%)** | — |
| `royerlab/agenticCRE` | **3 / 249 (1%)** | **0, ever** |

A pipeline board over this repo today renders QUEUED and CLAIMED nearly empty,
which reads as "no work" rather than "no instrumentation". `pipeline.coverage()`
prints all three legs so the emptiness cannot be misread, and carries the
sampling window with them: `gh pr list --limit N` returns the N newest PRs, so
attribution reads 100% on the newest 40 against 22% repo-wide.

The cheap fix is upstream of any dashboard: write `Closes #N` in PR bodies.

### Known gaps

- **Headless runs are invisible.** Every registry row is `kind: interactive`. A
  `claude -p` run or an `AgenticCREAgent` SDK run does not appear.
- **Single host.** Everything here is host-local: unix sockets on tmpfs, PID
  keys, tmux panes on login-02. If agents ever run on a second login node, none
  of it crosses and the spine has to move to GitHub — which is exactly what
  luxar concluded in PR #2012.
- **A loopback bind is not access control.** 17 distinct users were logged into
  login-02 when this was written and all of them can reach `127.0.0.1`. The
  server requires a random path token; `/healthz` stays open.
- **`Notification` and `PermissionRequest` are unmeasured.** They did not fire
  in any headless probe. They are already wired in `~/.claude/settings.json` to
  a collector on port 52341 that refuses connections, so every POST has been
  failing silently into a fail-open handler.

---

## 5. Provenance

Reconstructed 2026-08-24/25 by two agent workflows: five parallel investigators
plus a completeness critic, then three independent architectures scored by two
judges; then four adversarial lenses over the resulting code with per-finding
independent verification. Load-bearing claims were re-run by a second agent
before being written here.
