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

### What the agent will ask you

Three things, and nothing else:

1. **Which machine this is** — if it cannot tell on its own. It will usually be able to.
2. **Which credential to bill** — it checks what you are already signed in with before it
   asks for anything. If you have a Claude subscription and are signed in, the answer is
   *that one*, and there is nothing for you to paste.
3. **Permission to stop** — any time a command does not do what this page says it does.
   That is a feature. A setup that quietly drifts from the tested path is how people end
   up two hours in and nowhere.

It will **not** ask you for an API key unless you have no Claude sign-in at all, and even
then it will tell you that you can skip it and still see the demo.

### How long it takes

About five minutes of the agent working, plus a minute or two of test runs. It downloads
roughly 1.8 GB of Python packages. The checkout and the environment together come to
about 2 GB on disk.

### What it costs

**Nothing, for everything in this procedure.** Not one step here sends a request to a
language model. The procedure deliberately stops before the first command that spends
money, and tells you what you would be spending it on.

### If you have no Claude subscription and no API key

You can still do all of this, and you will still get a real result on screen at step 7.
Stop there. Do not go and create an API key because a setup page told you to — at the
time of writing, a full design run on a laptop does not finish anyway (see
[#629](https://github.com/royerlab/agenticCRE/issues/629)), so a key would buy you a
failed run. Come back when that is closed.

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
2. **Never run `agenticcre design`, never run `agenticcre stream` with a goal, and never
   run anything with `--dry-run` on a design command.** All three send live, billed
   requests to a language model. `--dry-run` mocks the *scientific* tools, not the model,
   so it costs real money despite its name. None of them is part of setup.
3. **Do not use `make doctor` as the check that setup worked.** It detects the install
   route and probes it, so on the install this procedure produces it reports `venv/uv` and
   prints no conda rows — but it still prints `FAIL` for an API key the human has not
   exported, and it exits `0` whatever it finds, so you cannot use its exit code. The test
   run is the check. If the human runs it and asks about it, explain this.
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
| `Darwin arm64`, no `sbatch` | **Continue with this procedure.** This is the machine it was verified on. |
| `Linux x86_64`, no `sbatch` | **Continue, but say so first.** The steps below are the same on Linux and are expected to work, but they were verified on macOS arm64. Tell the human that before you start, and stop at the first command that behaves differently. |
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
uv pip install --python .venv/bin/python -e '.[dev]'
```

The first prints `Using CPython 3.12.x` and `Creating virtual environment at: .venv`;
exit `0`. The second resolves and installs a few hundred packages and exits `0`. On a
cold cache it takes a minute or two; on a warm one, seconds.

**Stop-and-ask rule:** if `uv venv` cannot find a 3.12 interpreter, stop and say so.
`uv` can download one itself, but that is the human's call to make, not yours. Do not
fall back to the system Python and do not fall back to conda.

---

### Step 4 — check that the install took

```bash
.venv/bin/agenticcre --version
.venv/bin/agenticcre --help
```

The first prints `AgenticCRE v0.1.0`; exit `0`. The second prints a table of eleven
commands — `design`, `predict`, `list-celltypes`, `watch`, `ism-demo`, `stream`,
`seeds-demo`, `review`, `replay`, `version`, `fetch-data`; exit `0`.

**Stop-and-ask rule:** anything other than `AgenticCRE v0.1.0` and a clean exit means the
install did not land. Report the output verbatim and stop.

---

### Step 5 — run the fast unit suite

This is the real confirmation, and it is worth the two minutes.

```bash
env TEST_MODE=fast .venv/bin/python -m pytest tests/unit -q
```

Exit `0`, ending in a line of the form `4250 passed, 181 skipped, 20 warnings in 75s`.
The counts move as the project changes; what matters is **`0 failed` and exit `0`**.

**The skips are expected and are not a problem.** They are tests that need a GPU, a
cluster filesystem, or unpublished data. On a laptop they are supposed to skip. Do not
investigate them and do not report them to the human as a failure.

**Stop-and-ask rule:** one or more failures means stop. Do not re-run with `-p no:randomly`,
do not deselect the failing tests, do not "fix" the code. Report which tests failed.

---

### Step 6 — credentials: find out what is already signed in, before asking for anything

**Check first, ask second.** Most people running this already have a working credential
and do not know it.

Find the Claude CLI that AgenticCRE actually talks to. It ships inside the installed SDK:

```bash
.venv/bin/python -c "import claude_agent_sdk, pathlib; p = pathlib.Path(claude_agent_sdk.__file__).parent / '_bundled' / 'claude'; print(p if p.exists() else 'MISSING')"
```

Exit `0` and an absolute path ending in `_bundled/claude`. If it prints `MISSING`, stop —
step 3 did not complete.

Ask it who is signed in, using that path:

```bash
"<path from above>" auth status --text
```

Exit `0`. Two outcomes, and they mean different things:

- **`Login method: ...` with an account or organization** — a browser sign-in exists.
  This is the credential a run will use, and it bills that account's subscription. There
  is nothing to ask the human for. Tell them which account it is and move on.
- **`Auth token: claude.ai · not in use` / `API key: ANTHROPIC_API_KEY`** — an API key is
  exported in this shell and it wins **for the bare CLI**. It no longer wins for an
  `agenticcre` run: a stored login is preferred and the key is withdrawn from the Claude
  CLI process for that run. Do not report this outcome as "the key will be billed" — ask
  the repository itself, which answers for the run and sends nothing:

```bash
agenticcre auth status
```

Exit `0` when a credential resolves, `1` when none does. Its sentence is the answer; it
names the credential, and says when an exported key is being withdrawn. `--dry-run` and
`--engine legacy` are the exception: they take an older code path that bills a key or
token from the environment.

The bundled CLI and a globally installed `claude` share one credential store, so if the
human already signed in with `claude`, the bundled one is signed in too. You can confirm
with the global binary if it exists (`claude auth status --text`, exit `0`); it reports
the same login.

If the second outcome appeared, find out whether the exported key is permanent:

```bash
test -n "${ANTHROPIC_API_KEY-}" && echo "ANTHROPIC_API_KEY: set" || echo "ANTHROPIC_API_KEY: unset"
for f in "$HOME/.zshrc" "$HOME/.zprofile" "$HOME/.bashrc" "$HOME/.bash_profile" "$HOME/.profile"; do
  [ -f "$f" ] || continue
  grep -q ANTHROPIC_API_KEY "$f" && echo "sets ANTHROPIC_API_KEY: $f"
done; echo "scan complete"
```

Exit `0`. The first line tells you whether a key is live in this shell. The loop names any
shell startup file that sets one — never its value, and you must not read the value out of
those files either. If a startup file sets it, every future terminal starts with that key
exported — which still decides `--dry-run` and `--engine legacy`, and still bills if
anyone passes `--auth api-key` — and the human should know that. **Report it. Do not edit
the file.**

**Then tell the human, in one plain sentence, which credential a run on this machine would
bill.** Not "credentials are configured". Use the sentence `agenticcre auth status`
printed, which already names the winner when both exist.

**If `auth status` shows no login and no key:** do not ask for an API key. Tell the human
they can do everything in step 7 for free, that a laptop design run does not currently
finish for an unrelated reason ([#629](https://github.com/royerlab/agenticCRE/issues/629)),
and that creating a key today would buy them a failed run. If they want a key anyway,
they create it at <https://platform.claude.com/settings/keys> and export it in **their own**
terminal. You do not receive it, and nothing gets written to a file.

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

Two things that will confuse them, so say them first:

- `ism-demo --help` claims "No demo bundle ships with the package; supply a CSV from your
  own run." The CSVs under `data/demo/` are in the git checkout but not in the installed
  package, so the help text is right about a `pip install` and wrong about this checkout.
- `seeds-demo` prints two specificity numbers per seed (one in the per-seed panel, one in
  the final list) and labels neither. They are computed differently. Do not invent an
  explanation; say they are unlabelled.

---

### Step 8 — report what is and is not possible here, before anything costs money

Run this one safe, read-only inventory. It downloads nothing:

```bash
COLUMNS=200 .venv/bin/agenticcre fetch-data --list
```

Exit `0`. It prints every external artifact with a tier, a source, a status and where it
would go. Widen the terminal first or the artifact names wrap.

Then give the human a short, honest report with these four things in it. Do not soften
them, and do not bury them under what worked.

1. **A design run does not finish on this laptop.** With no GPU reachable the optimizer
   falls to Ledidi, and Ledidi is in no dependency set — not `.[dev]`, not `.[grelu]`,
   nothing in this install provides it. Confirm it yourself if you like:

   ```bash
   .venv/bin/python -c "import ledidi"
   ```

   Exit `1`, `ModuleNotFoundError: No module named 'ledidi'`. The run fails at the
   optimization step — *after* the full language-model spend has already happened. Open as
   [#629](https://github.com/royerlab/agenticCRE/issues/629).

2. **The zebrafish discovery data is unpublished and cannot be downloaded.** In the
   `fetch-data --list` output, every row with status `unavailable-source` is one of these:
   `zebrahub_rna_master`, `zebrahub_multiome`, `zebrahub_atac_h5ad`, `peak_metadata_cache_v3`
   and the rest. From outside the lab there is no route to them. This is why
   `list-celltypes` returns nothing for zebrafish (see item 4) — it is missing data, not an
   empty biological result.

3. **A complete setup is roughly 5 GB.** About 2 GB for what you just installed (checkout
   plus the 1.8 GB environment), plus about 2.06 GB for the `daniodecima_checkpoint`
   artifact and about 400 MB for the GRCz11 genome if the human later stages those. Say the
   number before they start a download, not during.

4. **Two commands fail in ways that look like science and are not.** Mention both so the
   human does not spend an afternoon on them:
   - `agenticcre design --demo` exits `1` with `Failed to load demo data` on any fresh
     clone. The directory it replays is gitignored. The command whose name promises safety
     is the one that is broken.
   - `agenticcre list-celltypes --timepoint 24hpf` exits `1` with `No cell types found`.
     That is item 2 — missing unpublished data — not a finding about zebrafish.

Then **stop.** The next thing after this is a command that spends money, and it is the
human's decision, not yours. If they ask for it, point them at the README's *A real
design run* section and at `docs/reference/model-runtime-availability.md`; do not start
one on your own initiative.

---

## What this procedure deliberately does not do

- **It does not install `ledidi`.** Pinning a dependency the project has not chosen is a
  change to the project, not a setup step. [#629](https://github.com/royerlab/agenticCRE/issues/629)
  is where that gets decided.
- **It does not stage any data.** No multi-gigabyte download happens without the human
  saying yes to a named size.
- **It does not create, request, or store an API key**, and it does not edit shell
  startup files — not even the one it may find an override in.
- **It does not run `make doctor`, `make env-laptop`, or anything conda.** They exist and
  they are not this path.
- **It does not run a design.** Not with `--dry-run`, not with `--demo`, not at all.
