# night watch

One board over every Claude Code agent building agenticCRE. It answers three
questions at a glance:

- Which agent is blocked on **you**?
- What is each of the others doing right now?
- How do you get in front of the one that needs you?

It watches the *building* of agenticCRE — the `claude` sessions in your tmux
windows that write the code — not the scientific runs the pipeline performs.

```
night watch · 11 sessions · login-02  ▲ 1 agent is waiting on you
─────────────────────────────────────────────────────────────────

NEEDS YOU  (1)
  notochord-design-v1                              19h19
    asked  the ledidi cap - does this mean our ledidi can optimize for higher…
    screen the same result, which is close to the opposite of the story I sent
    where  main · agenticCRE · agent-notochord
    tmux switch-client -t agent-notochord \; select-pane -t agent-notochord:@58.%58

WORKING  (2)
  agenticcre-71                                    10m
  …
```

## Run it

```bash
cd scripts/nightwatch

./bin/nightwatch doctor          # which signals are live on this machine
./bin/nightwatch board           # print the board once
./bin/nightwatch watch           # repaint it in this terminal
./bin/nightwatch serve           # serve it for a browser
./bin/nightwatch attach mhb      # jump into one agent's pane
./bin/nightwatch pipeline        # the issue -> PR -> review board
```

The launcher picks python 3.10+ itself. The login node's system python is
3.6.8, which is too old; override with `NIGHTWATCH_PYTHON` if you need to.
There are no third-party dependencies.

### In a browser

```bash
# on the login node
./bin/nightwatch serve --port 8787

# on your laptop
ssh -N -L 8787:127.0.0.1:8787 you@login-02
# then open http://127.0.0.1:8787
```

The page carries its own CSS, refreshes itself, and puts the alarm count in the
tab title, so a minimised window still reads `(1) night watch`.

**A loopback bind is not access control here.** 17 distinct users were logged
into login-02 when this was written, and every one of them can reach
`127.0.0.1:8787` on that host. The page renders prompt text and tmux pane
contents. So the server puts a random token in the path, prints it once at
startup, and requires it on every request (compared with
`hmac.compare_digest`). `/healthz` is deliberately open — it leaks only
liveness. `--token ''` disables the check; don't, on a shared node.

The bind address is fixed at `127.0.0.1` and is not configurable.

**jump in** asks the server to point one of your attached tmux clients at that
agent. With several terminals attached it redirects the one idle longest, so it
does not steal the window you are reading; pin one with
`--attach-client /dev/pts/N`. If no other client is attached, the button copies
the `tmux` command to your clipboard instead. `--no-attach` serves read-only.

## Two axes

There are two questions, and they need different rows.

`board` has **one row per live session**: what is each agent doing right now,
and which one is blocked on you. That is the axis this tool was built for.

`pipeline` has **one row per work item**: where is each piece of work in the
issue -> PR -> review loop, and which session is driving it. That is the axis
Loic Royer's luxar board appears to be built around, where GitHub is the
control plane and labels are the state machine. Six stages: NEEDS REVIEW,
IN FLIGHT, CLAIMED, QUEUED, LANDED, DROPPED. A human hold (`on-hold`, `hold`,
`blocked`) is an annotation on whichever stage the item is in, never a stage of
its own, so held work stays visible in the column it actually occupies.

The join between them is free. The harness already writes a `pr-link` record
into a transcript whenever a session opens a PR:

```json
{"type":"pr-link","sessionId":"3b23082a-...","prNumber":264,
 "prRepository":"royerlab/agenticCRE","timestamp":"2026-08-25T18:10:33Z"}
```

That is luxar's unreachable `state/agent-prs.jsonl`, except nobody has to build
it. Measured on this machine: 977 such records for `royerlab/agenticCRE`,
covering PRs #215-#280 across 10 sessions.

`pipeline` also lists the agent teams on disk (`~/.claude/teams/<team>/config.json`)
with each member's type, backend and **unread inbox count**, so a hand-off that
nobody picked up is visible.

### The loop has to exist before a board over it means anything

`pipeline` ends with three coverage numbers, and they are the point:

```
  of 40 PRs sampled (#238-#280, the newest):
    declare a closing issue      2  (5%)   luxar: 71%
    carry a review               0  (0%)
    attributed to a session     40  (100%)   pr-link covers #215-#280, 55 PRs total
```

Measured 2026-08-25: luxar declares a closing issue on **178 of 250** sampled
PRs (71%); agenticCRE on **3 of 249** (1%), and **no agenticCRE PR has ever
carried a `reviewDecision`**. So QUEUED and CLAIMED render nearly empty here,
and a reader would take that for "no work" rather than "no instrumentation".
The coverage block says which.

Read the attribution percentage against its window. `gh pr list --limit N`
returns the N *newest* PRs, and the harness only started writing `pr-link`
partway through this repo's life, so a recent sample reads 100% where the
repo-wide figure is 22%. Both numbers are printed for that reason.

## The lanes

| Lane | Meaning |
|---|---|
| **NEEDS YOU** | Blocked on you. Nothing moves until you answer. |
| **STALLED** | Wedged on a message from another agent, not on you. |
| **WORKING** | Claude is mid-turn right now. |
| **ON COMPUTE** | Idle at the prompt, but a SLURM job it launched is still on the cluster. |
| **IDLE** | Finished its turn recently. Yours to pick up. |
| **PARKED** | Alive, but nobody has spoken to it in over an hour. |
| **GONE** | The process is dead. Resume it or close the window. |

The rules live in one pure function, `nightwatch/rules.py::lane()`. It is
ordered and first-match-wins, so every rule is an if-and-only-if. It takes a
plain dataclass and no I/O, which is why `tests/test_rules.py` can pin all six
lanes with no live agent.

## How it knows

| Fact | Source |
|---|---|
| every live session, and its status | `~/.claude/sessions/<pid>.json` |
| is it really alive | `/proc/<pid>` — `status` in the registry never expires |
| what is on its screen | `tmux capture-pane` |
| what you asked it | the pane's last typed prompt, else `~/.claude/history.jsonl` |
| the exact question it asked | the `AskUserQuestion` hook spine (opt-in, see below) |
| a question it asked in **prose** | the last ~25 non-chrome lines of its pane |
| whether it is wedged on a peer agent | unmatched `queue-operation` enqueues in its transcript tail |
| GPU work it launched | `squeue` |
| branch, dirt, PR | `git` and `gh` (PR only with `--pr`) |

The board reads the registry **file**, never `claude agents --json`. The JSON
output returns 8 fields; the file has 19, and the three it drops — `tmux`,
`messagingSocketPath`, `statusUpdatedAt` — are the ones this tool needs most.

### The detector that does not work, and why it is not here

The obvious design is to scan a session transcript for an `AskUserQuestion`
tool_use block with no matching tool_result. It does not work.

Measured on login-02 on 2026-08-24: **111 `AskUserQuestion` tool_use blocks
across 22 transcripts, 0 of them unmatched**, while a dialog was visibly on
screen in a pane whose transcript had not been appended to for 35 minutes. The
harness writes the transcript when a question is **answered**, not when it is
**asked**. A detector built on it passes every test you write for it and never
fires at 3am. The rejection is recorded in a comment at the top of `rules.py`
so nobody rebuilds it.

The two detectors that do work:

1. **The registry's own `status`.** The harness sets it to `waiting` with
   `waitingFor: "input needed"`. This is the same signal the built-in
   `claude agents` board renders in its *Needs input* column. It works
   retroactively, on questions asked before this tool existed, but it is
   session-level: it cannot tell you *which subagent* asked or *what* it asked.
2. **A `PreToolUse:AskUserQuestion` hook.** This fires at ask time and carries
   `agent_id`, `agent_type` and the question text. It only sees questions asked
   after you install it.

The board uses the registry as the floor and the hook to add the question text
and the subagent attribution.

### Two ways the registry alone gets it wrong

Both were found by an adversarial review of the first version of this tool, and
both are pinned by a test that goes red when the guard is removed.

**False positive — a peer stall reads exactly like a human question.**
`status == "waiting"` has more than one cause. Measured 2026-08-24: of eleven
live sessions the *only* one reporting `waiting` was wedged on a cross-session
message from another of the user's own agents — one `queue-operation` enqueue
with no matching dequeue, written 3.6 s before the flag flipped, while its last
answer to an actual human had landed 37 s earlier. Every other session had
enqueue and dequeue counts equal. The board would have said "1 agent is waiting
on you" for 19 hours over a queue stall. `collect.read_peer_queue()` now reads
the transcript tail, and that state lands in **STALLED**, which is not an alarm
lane.

**False negative — an agent that asks in prose is invisible.** It ends its turn
and goes `status=idle`, exactly like one that finished cleanly. No tool event
fires. Measured: three of the seven sessions the first version filed under
PARKED had written an explicit blocking ask, while the board reported nobody
needed anything. Two of the three asked mid-message, so a
last-line-ends-with-`?` test catches only one — `read_pane()` scans a window of
the last 25 non-chrome lines. This is the same failure mode this project
already recorded for its own agents: a sentinel keyed on a tool call is
bypassed when the agent asks in prose.

## Installing the hook (optional)

```bash
./bin/nightwatch install            # print the snippet
./bin/nightwatch install --write    # merge it into ~/.claude/settings.json (backs up first)
```

Three entries — `PreToolUse`, `PostToolUse` and `PostToolUseFailure` — all
matched on `AskUserQuestion`, all `async` with a 5-second timeout.
`PostToolUseFailure` matters: pressing ESC on a dialog fires *that*, not
`PostToolUse`, so without it a cancelled question never clears and pins the
session in NEEDS YOU forever. Open asks also expire after 12 hours, and the
newest is shown, not the oldest — a single leaked record would otherwise
shadow every live question that session ever asks again. The hook appends one short line per event
to `~/.claude/nightwatch/asks.jsonl` and always exits 0 — it runs inside every
Claude session on the machine, so it must never block or alter one.

Without the hook the board still works; `doctor` will say the spine is absent.

## What it does not cover

- **Headless runs.** Every row in `~/.claude/sessions` is `kind: interactive`.
  A `claude -p` run or an `AgenticCREAgent` SDK run does not appear at all.
- **A second login node.** `~/.claude/sessions` sits on NFS home and is keyed
  by bare PID with no hostname field, so two login nodes would alias into one
  roster. The collector stamps `host` on every row it reads, but nothing
  reconciles a collision yet.
- **Cross-host anything.** The unix sockets are on `/run/user/$UID`, which is
  tmpfs and local to the node.

## Layout

```
nightwatch/
  model.py    the dataclasses; plain data, no behaviour
  rules.py    lane(), tempo(), badges(), attach_command() — pure, unit-tested
  collect.py  every read of the machine, each one bounded and fail-soft
  board.py    one sweep; the only module that calls the others
  render.py   the self-contained HTML page
  serve.py    loopback HTTP + the tmux redirect
  hook.py     the AskUserQuestion hook entry point
  cli.py      board / watch / serve / attach / install / doctor
tests/
  test_rules.py   25 golden cases, every fixture measured on this machine
```

```bash
/hpc/mydata/yang-joon.kim/.conda/envs/gReLu/bin/python -m pytest tests/ -q
```
