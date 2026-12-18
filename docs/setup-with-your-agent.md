# Set up AgenticCRE with your coding agent

You already have a coding agent — Claude Code, Codex, something like them — and you are
already signed in to it. This page lets you hand the install to it instead of typing the
commands yourself.

There are two parts. The short one is for you. The long one is a procedure written for
the agent, and you do not have to read it.

---

## Part 1 — for you (the human)

### What to type

Open your agent in a terminal, in the folder where you keep code, and say:

> Read `docs/setup-with-your-agent.md` in the agenticCRE repository and follow the
> procedure in Part 2. Stop and ask me whenever it tells you to.

If you have not cloned the repository yet, say the same thing and add: *clone it first,
the procedure's first steps tell you how.* The agent can read this file straight from
GitHub.

### What to expect

The agent identifies your machine, checks the installation and reports which
credential a live run would use. If a check fails, it stops and shows the error.
You can run the demos without signing in or giving the agent an API key.

### How long it takes

On the tested Apple Silicon Mac, setup took about five minutes plus a minute or
two of tests, and the checkout and environment used about 2 GB. Those numbers come from a
run without the `ledidi` extra that step 3 now installs. On Linux x86_64 with a CPU PyTorch
build, the extra added 55 packages, about 0.8 GB and about two minutes. Nobody measured the
extra on a Mac, where it compiles pyBigWig and takes longer.
Linux packages can
be larger. A Python 3.12 environment with the development dependencies and
the default Linux PyTorch build used 6.7 GB before any data downloads.

### What it costs

**Nothing, for everything in this procedure.** Not one step here sends a request to a
language model. The procedure deliberately stops before the first command that spends
money, and tells you what you would be spending it on.

### If you have no Claude subscription and no API key

Continue through step 7 to see a recorded demo. You can skip sign-in until you
want to make a live request.

### What this page is not

It is not the manual install. If you would rather type the commands yourself, the
README's **Start here** section is the same route written for a person.

---

## Part 2 — for the agent

> **You are the agent.** Everything below is addressed to you. Execute it in order. After
> every step there is a verification command and the result it must produce. If the result
> does not match, **stop and tell the human what you got** — do not improvise a fix, do
> not try a different installer, do not switch to conda.

### Rules that hold for the whole procedure

1. **Do not read `CLAUDE.md`.** It is maintainer working notes for people developing this
   codebase. It is not setup instructions and it will send you down the wrong path.
2. **Skip the `design` and `stream` commands during setup.** Live requests can incur
   charges, including `design --dry-run`. Use only the recorded demos in step 7.
3. **Use the tests to verify the installation.** `make doctor` reports environment
   details and exits `0` even if a check fails. An unset API key is fine for demos
   and browser login.
4. **Never put a credential in a file.** Not in `~/.zshrc`, not in `.env`, not in anything
   tracked by git, not in a note you write for later. If an API key is needed, the human
   types it into their own terminal; you never see it, echo it, or store it.
5. **Do not commit anything.** This is an install, not a change to the project.
6. **Use the explicit interpreter path**, `.venv/bin/...`, for every command. Do not rely
   on `source .venv/bin/activate` — a shell you activate in one tool call is usually gone
   by the next one, and then `agenticcre` is "not found" and you will waste the human's
   time diagnosing it.

---

### Step 1 — identify the machine

```bash
uname -sm
command -v sbatch
```

`uname -sm` prints the OS and architecture; exit `0`. `command -v sbatch` prints a path
if this is a cluster login node and prints nothing with exit `1` if it is not.

Then pick exactly one route:

| What you saw | Route |
|---|---|
| `Darwin arm64`, no `sbatch` | **Continue with this procedure.** This is the machine it was verified on without the `ledidi` extra. The install with the extra in step 3, the import check in step 4 and the unit suite with the extra in step 5 ran on Linux x86_64 only. Say so before you start. |
| `Linux x86_64`, no `sbatch` | **Continue, but say so first.** The steps below are the same on Linux and are expected to work. They were verified on macOS arm64. The `ledidi` extra in step 3 and the import check in step 4 are the exception: they ran on Linux x86_64. Tell the human that before you start, and stop at the first command that behaves differently. |
| anything, **`sbatch` found** | **Stop.** This is an HPC cluster and it has its own tested procedure, which this page does not reproduce. Point the human at `docs/validation/hpc-install-2026-12-02/README.md` and `make env-hpc`, and hand back. |
| `Darwin x86_64` (Intel Mac), or Windows | **Stop and ask.** Neither was verified. On Windows, say that WSL2 and the Linux route is the only documented option. |

**Stop-and-ask rule:** if `uname` prints something not in this table, stop. Do not guess.

---

### Step 2 — get the code

Skip this step if you are already inside the repository. Check with:

```bash
git rev-parse --show-toplevel
```

Exit `0` and a path ending in `agenticCRE` means you are in it. Exit `128` means you are
not; in that case, from the folder the human wants it in:

```bash
git clone --depth 1 --branch main https://github.com/royerlab/agenticCRE.git
cd agenticCRE
```

Exit `0`. Everything after this runs from the repository root.

---

### Step 3 — create the environment and install

This project uses `uv`, not conda. Check that `uv` is there:

```bash
uv --version
```

Exit `0` and a version string. **If this fails, stop and ask.** Tell the human that `uv`
needs installing from <https://docs.astral.sh/uv/getting-started/installation/> and let
them choose how. Do not pipe an installer script from the internet into a shell on
someone else's machine on your own initiative.

With `uv` present:

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -e '.[dev,ledidi]'
```

The first prints `Using CPython 3.12.x` and `Creating virtual environment at: .venv`;
exit `0`. The second resolves and installs more than 200 packages and exits `0`. On a
cold cache it takes a minute or two; on a warm one, seconds.

The `ledidi` extra adds gReLU and Ledidi, the two packages that a design run on a laptop
needs. On a Mac, the install compiles pyBigWig, which needs Apple's command line tools.

**Stop-and-ask rule:** if `uv venv` cannot find a 3.12 interpreter, stop and say so.
`uv` can download one itself, but that is the human's call to make, not yours. Do not
fall back to the system Python and do not fall back to conda.

**Stop-and-ask rule:** if the install fails while it builds pyBigWig, stop and show the
error. Tell the human that `xcode-select --install` provides the compiler. Offer one
alternative: the same command with `'.[dev]'`, which installs everything except the
`ledidi` extra. Let the human choose.

---

### Step 4 — check that the install took

```bash
.venv/bin/agenticcre --version
.venv/bin/agenticcre --help
```

Both commands should exit `0`. The first prints `AgenticCRE v0.1.0b1`. The second
shows offline and live starting points. `agenticcre --help-all` lists every command,
including `auth`, `ism-demo` and `seeds-demo`.

**Stop-and-ask rule:** anything other than `AgenticCRE v0.1.0b1` and a clean exit means the
install did not land. Report the output verbatim and stop.

If step 3 installed the `ledidi` extra, check the two optimizer imports:

```bash
.venv/bin/python -c "import ledidi, grelu.sequence.format"
```

Exit `0` with no output. The first import took 10 to 30 seconds in the Linux test runs.

**Stop-and-ask rule:** if the import fails, report the error and stop.

---

### Step 5 — run the fast unit suite

This is the real confirmation, and it is worth the few minutes.

```bash
env TEST_MODE=fast .venv/bin/python -m pytest tests/unit -q
```

Exit `0`, ending in a line of the form
`4776 passed, 34 skipped, 424 warnings in 366.01s (0:06:06)`. That line is from a Linux
cluster host with the extra, which resolves part of the lab data. A Mac with no lab
filesystem skips more: a run there on 2026-12-08 without the extra had 200 skips.
The counts move as the project changes; what matters is **`0 failed` and exit `0`**.

**The skips are expected and are not a problem.** They are tests that need a GPU, a
cluster filesystem, or unpublished data. On a laptop they are supposed to skip. Do not
investigate them and do not report them to the human as a failure.

**Stop-and-ask rule:** one or more failures means stop. Do not re-run with `-p no:randomly`,
do not deselect the failing tests, do not "fix" the code. Report which tests failed.

---

### Step 6 — check which credential a live run would use

Ask the installed CLI. It checks credentials without making a model request.

```bash
.venv/bin/agenticcre auth status
```

- **Exit `0`** — tell the human which credential the CLI reports. It accounts for
  configured gateways and tokens and says when it withdraws an exported API key
  to use a stored login. The standalone `claude` command can choose differently.
- **Exit `1` with `No credential was found`** — continue to step 7. The recordings
  work without credentials. Do not request an API key.
- **Other errors** — report the message and stop.

This status applies to the default SDK path. `design --dry-run` and `--engine legacy`
use a key or token from the environment and can incur charges.

---

### Step 7 — the free first run

This is the first thing the human sees work. It reads no credentials, sends no requests,
and loads no model.

```bash
.venv/bin/agenticcre ism-demo --csv data/demo/mhb/trajectory.csv --speed 200
```

Exit `0`. It prints the wordmark, a live 200 bp sequence panel with the mutated position
highlighted, a metrics panel with a specificity sparkline, a mutation log, and a summary
ending in the final sequence as JSON. Verified with `ANTHROPIC_API_KEY` and
`ANTHROPIC_AUTH_TOKEN` both unset.

A second recording plays two seeds side by side:

```bash
.venv/bin/agenticcre seeds-demo data/demo --speed 200
```

Exit `0`, ending in `Final specificity per seed:` and two lines, one marked `← LEAD`.

**Tell the human what they just watched.** It is a *replay of a trajectory computed
earlier and committed to the repository* — 100 recorded optimization rounds against the
midbrain–hindbrain boundary — not a new design. Saying "it works!" without that sentence
is misleading, and they will find out later.

Both recordings ship in the checkout and the installed package. The two views in
`seeds-demo` calculate their scores differently, as explained in the README's
[Your first run](../README.md#your-first-run) section.

---

### Step 8 — report what is and is not possible here, before anything costs money

Run this one safe, read-only inventory. It downloads nothing:

```bash
COLUMNS=200 .venv/bin/agenticcre fetch-data --list
```

Exit `0`. It prints every external artifact with a tier, a source, a status and where it
would go. Widen the terminal first or the artifact names wrap.

Report which checks passed and which resources are missing.

- Step 3 installs the `ledidi` extra unless the human chose `.[dev]` alone. Say whether
  this environment has the extra. This setup checks the CLI, the optimizer imports and
  offline playback. It does not verify a complete live run.
- Some data remains unpublished. Report any `unavailable-source` rows separately
  from missing local files. Without a checkpoint, `list-celltypes` names the missing
  path and exits `1`.
- The README estimates about 2 GB for the Mac checkout and environment without the
  `ledidi` extra, and about 6 GB including the optional data. On Linux x86_64 with a CPU
  PyTorch build, the extra added about 0.8 GB. Disk usage varies by platform.

Then **stop.** The next thing after this is a command that spends money, and it is the
human's decision, not yours. If they ask for it, point them at the README's *A real
design run* section and at `docs/reference/model-runtime-availability.md`; do not start
one on your own initiative.

---

## What this procedure deliberately does not do

- **It does not install an optional runtime other than the `ledidi` extra.**
- **It does not stage any data.** No multi-gigabyte download happens without the human
  saying yes to a named size.
- **It does not create, request, or store an API key** or edit shell startup files.
- **It does not run `make doctor`, `make env-laptop`, or anything conda.** They exist and
  they are not this path.
- **It does not run a design.** Not with `--dry-run`, not with `--demo`, not at all.
