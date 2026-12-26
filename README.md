# AgenticCRE

[![CI](https://github.com/royerlab/agenticCRE/actions/workflows/CI.yaml/badge.svg?branch=main)](https://github.com/royerlab/agenticCRE/actions/workflows/CI.yaml?query=branch%3Amain)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10 | 3.11 | 3.12](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12-blue)](https://www.python.org/downloads/)

**AgenticCRE designs synthetic regulatory DNA (enhancers and promoters) for a target cell type and developmental timepoint.**

Claude orchestrates the run, reasons about the biology, selects tools, and delegates to
role-based specialist sub-agents for design, prediction, and interpretation. A run produces a
designed sequence, its scores, a reasoning trace and, when the role reports persist, a
MasterReport. The Royer Group at Chan
Zuckerberg Biohub San Francisco maintains this agentic toolkit for data-driven cis-regulatory
element design. AgenticCRE is in active development, and the first invited beta is being
qualified on Linux.

The design has three main ideas:

- **Role agents divide the work.** The Biologist retrieves candidate regulatory DNA, the AI/ML
  Scientist scores and optimizes sequences, and the Computational Biologist analyzes the designs.
- **Each choice has a named owner.** Runtime configuration selects the scoring oracle, the user
  or the orchestrator names the objective function, and the CLI selects the optimizer.
- **A run records what it did.** Hooks write an audit trail, and the session log records the
  optimizer call and the objective mode of each ISM run.

[Start here](#start-here) · [Status and scope](#status-and-scope) · [Architecture](#architecture) · [Security](#security-what-a-live-run-grants) · [Model weights](#model-weights-and-access) · [Where each part runs](#where-each-part-runs) · [Quick Start](#quick-start) · [References](#references) · [Documentation](#documentation) · [Contributing](#contributing) · [Community and security](#community-and-security) · [Acknowledgments](#acknowledgments) · [Citation](#citation) · [License](#license)

---

## Start here

If you have an AgenticCRE wheel (a file ending in `.whl`), you can try the CLI and
recorded demos without cloning the repository. Choose the source install if you want
to edit the code or run the test suite. For the base CLI on Linux or macOS,
see [Install the beta wheel with pip](#install-the-beta-wheel-with-pip).

### What you need

- **A terminal on an Apple Silicon Mac.** For Linux, CZ Biohub HPC, conda or Windows,
  see [Other machines](#other-machines).
- **`uv` and internet access** to download Python 3.12 and any missing packages.
  Only the source install needs Git.
- **Apple's command line tools** (`xcode-select --install`). The install compiles
  pyBigWig, which has no macOS wheel on PyPI.
- **About 2 GB of disk space** for the environment and demos without the `ledidi` extra,
  plus space for the download cache. On Linux x86_64 with a CPU PyTorch build, the extra
  added about 0.8 GB. Nobody measured its size on a Mac. The wheel itself is about 1 MB.
  A source checkout adds about 250 MB.
- **A Claude login or an API key** for live conversations and design requests only.
  Installation, startup checks and [recorded demos](#your-first-run) require no credentials.

Both routes install the CLI, bundled recordings and required Python packages,
including PyTorch. **The default local design workflow requires both gReLU and
Ledidi.** The install commands below add both packages through the `ledidi` extra.
The install with that extra and its import check ran on Linux x86_64 only, not on a Mac.
An install without that extra omits both packages and does not prompt for them.
Model checkpoints and reference genomes are separate downloads. A successful
`uv pip check` verifies the declared dependencies of the installed packages.
It cannot tell you whether local design is available.

The Zebrahub DanioDecima checkpoint alone is 2.06 GB and has
[separate non-commercial terms](THIRD_PARTY_NOTICES.md). The GRCz11 genome expands
from a 400 MB download to more than a gigabyte on disk. Allow about 6 GB total for
the checkout, environment and these two files. Other models have their own
[storage and access requirements](#model-weights-and-access). The processed zebrafish
ATAC peak BED and linked-peak table are unpublished and have no public download.
[External data setup](docs/reference/external-data-setup.md) ·
[Status and scope](#status-and-scope)

### Install (macOS, Apple Silicon)

Check for `uv`, the Python environment and package manager.

```bash
uv --version
```

If that prints a version, choose one install route below. If you see
`command not found`, install `uv` and add it to the current terminal's search path.

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
export PATH="$HOME/.local/bin:$PATH"
uv --version
```

#### Install a local wheel

Put the wheel in an empty folder and open Terminal there. Use the filename you
received if it differs from the one below. If the sender provided a SHA-256
checksum, compare it with the output of
`shasum -a 256 agenticcre-0.1.0b1-py3-none-any.whl` before installing.

The last command below has a `[ledidi]` suffix. The suffix selects the `ledidi` extra,
which adds gReLU and Ledidi. A design run on a laptop needs both packages. The recorded
demos need neither. If that command fails while it compiles pyBigWig, install the wheel
without the suffix. You can add the extra later, as
[A real design run](#a-real-design-run) describes.

```bash
uv venv --python 3.12 .venv
source .venv/bin/activate
uv pip install './agenticcre-0.1.0b1-py3-none-any.whl[ledidi]'
```

Continue to [Check the install](#check-the-install).

#### Install from source

The editable install includes development and test tools. It also includes the
`ledidi` extra, which adds gReLU and Ledidi for a design run on a laptop. On a new Mac,
Git may prompt you to install Apple's command line tools. Complete that step and retry
the clone if needed.

```bash
git clone --depth 1 --branch main https://github.com/royerlab/agenticCRE.git
cd agenticCRE
```

You can [let your coding agent do it](#let-your-coding-agent-do-it) from here or
finish the setup yourself.

```bash
uv venv --python 3.12 .venv
source .venv/bin/activate
uv pip install --python .venv/bin/python -e '.[dev,ledidi]'
```

#### Check the install

Run these checks in the same terminal for either route.

```bash
uv pip check
command -v agenticcre
agenticcre --version
agenticcre --help
agenticcre
python -m agenticcre
```

Expect compatible packages, an executable inside `.venv/bin`, the installed version
(`AgenticCRE v0.1.0b1` for the wheel above) and the CLI help. The last two commands
should print the same welcome screen. At 61 columns or wider, the terminal shows
the seven-row **AGENTIC CRE** wordmark with violet **CRE**. Use `agenticcre --quiet`
for the one-line version. Narrow terminals and redirected output use it automatically.

If you installed the `ledidi` extra, also check the two imports that a design run on a
laptop needs. The command below must print nothing. The first import took 10 to 30 seconds
in the Linux test runs.

```bash
python -c "import ledidi, grelu.sequence.format"
```

If the welcome screen warns about your environment or a missing recording, run
`agenticcre version`. It shows the Python executable, package location and recording
files visible to this installation. These details can include your username, so
remove personal paths before sharing the output. The shorter `agenticcre --version`
prints only the version number and product name.

In a new terminal, return to the folder containing `.venv` and run
`source .venv/bin/activate` again.

[Your first run](#your-first-run) walks through a recorded demo. All three recordings
(`agenticcre design --demo`, `agenticcre ism-demo` and `agenticcre seeds-demo`) run
offline. Commands that depend on external data, such as `agenticcre list-celltypes`,
can still report missing files on a healthy install.

#### Verify a source checkout

If you installed from source, you can also run the unit tests.

```bash
env TEST_MODE=fast .venv/bin/python -m pytest tests/unit -q
```

It takes a few minutes. What you want at the end is a line reporting passes with no
failures and no errors. Some tests report `skipped` along the way: that is
the expected result on a laptop with no lab filesystem, not a warning, and
[Reading the skips](#reading-the-skips) explains each reason. `make doctor` is a second,
cheaper check: it detects the install route — the `uv` venv created above, or conda — and
probes that route, so on a healthy `uv` setup it reports `venv/uv` and prints no conda rows.
The API key row only shows whether the variable is set. A browser login works without it.
Use `agenticcre auth status` to check which credential a live run would use.

### Let your coding agent do it

If you already use a coding agent that can run commands — Claude Code, Codex, or another
one — you do not have to type any of this yourself. It can install the project, check
your sign-in status and run the first demo for you. An agent you start this way runs
commands under your own account and not under AgenticCRE's restrictions, so read
[Security: what a live run grants](#security-what-a-live-run-grants) first.

Then start it inside the `agenticCRE` directory you cloned (`claude`, or `codex`):

```bash
claude
```

and ask, in your own words:

> Set up AgenticCRE on this machine, following `docs/setup-with-your-agent.md` and the
> Start here section of the README, then run the ISM demo.

[`docs/setup-with-your-agent.md`](docs/setup-with-your-agent.md) is the written setup
procedure the agent follows: which environment to build, where the credential lives, what
to run to prove it worked. When the agent says it is done, check its work in your own
terminal. The agent built the environment but did not activate it in your shell, so
activate it first — otherwise `agenticcre` is not a command and a good install looks
broken:

```bash
source .venv/bin/activate
agenticcre --version
```

That should print `AgenticCRE v0.1.0b1`.

### Sign in

Live prompts need a credential. [Your first run](#your-first-run) does not, so you can
skip this section, see the tool work, and come back.

Sign in through the browser. With the environment activated:

```bash
agenticcre auth login
```

It opens the sign-in page; there is nothing to copy or paste. That signs you in on your
Claude subscription, and the login is kept outside the project and survives new terminals.

You do not need Claude Code installed for this. AgenticCRE talks to Claude through the
copy of the CLI that ships inside the installed SDK, and `agenticcre auth login` signs in
to that same executable. The two read one credential store, so if you already ran
`claude auth login` with a globally installed `claude`, you are signed in here too.

Then check which credential a run will bill. This sends no request and costs nothing:

```bash
agenticcre auth status
```

Signed in, with no key in your environment, it prints the CLI it will use and one sentence
naming the credential:

```
Claude CLI: <path to the bundled claude>
This run bills your claude.ai login. For metered billing, set ANTHROPIC_API_KEY and pass --auth api-key.
```

It exits `0` when a credential resolves and `1` when none does. `agenticcre design` and
`agenticcre stream` print that same sentence to the terminal before they send anything.

That is the whole setup. Two things cost money and are easy to miss:

**An exported `ANTHROPIC_API_KEY` no longer decides the run.** AgenticCRE prefers the
stored login and withdraws the key from the Claude CLI process for that run. With both
present, `agenticcre auth status` reports:

```
This run bills your claude.ai login. ANTHROPIC_API_KEY is set; this run withdraws it from the Claude CLI process. Use --auth api-key to bill it instead.
```

followed by a line naming what the Claude CLI reports on its own — because
`claude auth status --text` answers for the bare CLI, which can still name the key, and
AgenticCRE is what takes it back out for the run. To bill the key instead you have to ask
for it: see [Advanced: API keys and gateways](#advanced-api-keys-and-gateways).

**`--dry-run` is not a free rehearsal.** `agenticcre design --dry-run` mocks the
*scientific* tools, not the language model: it makes live calls and bills them. It also
takes an older code path that bills a key or token from your environment rather than the
stored login, which is why `--auth login` is refused there.

For metered or batch billing, HPC jobs, or a non-Claude provider, see
[Advanced: API keys and gateways](#advanced-api-keys-and-gateways).

### Your first run

Run `agenticcre replay` to watch an eight-second recording from the installed
package. It works offline and needs no login. The display shows the recorded
scores and sequence, with a mutation log alongside them at 100 columns or wider.
Use `agenticcre --layout calm replay` for just the scores. Redirected output
prints the final frame immediately.

Run `agenticcre` for a welcome screen, `agenticcre --help` for a quick guide,
or `agenticcre --help-all` for the full command list. A saved session with an
`observation_log.jsonl` file still plays with `agenticcre replay SESSION_DIR`.
Replace `SESSION_DIR` with the path to that folder.

To try the question screens without a login, run `agenticcre design --demo --interactive`.
Choose a recording, then a speed. Enter `1` at both prompts for a short replay in
the terminal. Press Enter on an empty line to cancel. For immediate playback,
use `agenticcre design --demo`. The recording is fixed and ignores any goal you
supply. Add `--demo-plots` to open a separate plot window.

### Watch a detailed replay

This free replay reads no credentials, sends no requests and loads no model. Run it
from a fresh checkout or an empty directory to see the bundled recording.

```bash
agenticcre ism-demo --speed 200
```

If your working directory already has local runs under `results/`, the command can
pick one of those first. From the checkout root, use
`agenticcre ism-demo --csv data/demo/mhb/trajectory.csv --speed 200` to select the
bundled recording explicitly.

You get the wordmark, a live 200 bp sequence panel with the mutated position marked,
a metrics panel with a specificity sparkline, a mutation log, and a summary with the
final sequence as JSON.

**What you are watching is a recording, not a new design.** `data/demo/mhb/trajectory.csv`
is a trajectory from an optimization run against the midbrain–hindbrain boundary that was
computed earlier and committed to the repository. The command replays its 100 rounds; it
does not design anything. `--speed 200` plays it in a couple of seconds; without the flag
each round takes half a second, so the same recording runs for about fifty seconds. That
is playback speed, not how long the original optimization took.

A second recording, of adaxial cells, ships alongside it. This replays both at once:

```bash
agenticcre seeds-demo --speed 200
```

That view is there to show the display, not to rank two designs. The two seeds are
different targets, and the specificity in each panel is recomputed by the viewer while the
ranking at the end uses the score stored in the CSV — so the two numbers shown for one
seed differ, and the `LEAD` marker does not mean one design beat the other.

Both CSVs ship inside the wheel, under `agenticcre/_resources/data/demo/`. Installed from a
built wheel into an empty environment, with no git checkout present, all three recorded
demos exit 0.

### A real design run

A design run is the point of the tool. Read this before you start one.

**It spends money from the first turn.** `agenticcre design` and `agenticcre stream` send
live requests to Claude for the length of the run, billed to whichever credential
`agenticcre auth status` names. There is no offline mode and no free rehearsal:
`--dry-run` mocks the *scientific* tools, not the language model, so it makes live calls
and costs too — and it takes an older code path, which bills a key or token from your
environment rather than the stored browser login.

**On a laptop, check the optimizer first.** With no GPU reachable, `--optimizer auto`
selects Ledidi, a gradient method that runs on CPU. The install commands under
[Install](#install-macos-apple-silicon) add Ledidi and gReLU through the `ledidi` extra.
A source checkout installed from `.[dev]` alone has neither package. Add them there:

```bash
uv pip install --python .venv/bin/python -e '.[ledidi]'
```

That pulls gReLU 1.1.0, which supplies the second import the optimizer needs. Measured on
a clean clone, it resolved in 37 seconds. Check it:

```bash
python -c "import ledidi, grelu.sequence.format"
```

That line must exit silently. Without the extra, the optimizer returns `Ledidi package not
found` *after* the model spend has happened: the run recorded in
[#629](https://github.com/royerlab/agenticCRE/issues/629) hit that error at $3.83. A design
run now checks both imports before it spends and prints the install command if either is
missing.

A wheel installed with no `[ledidi]` suffix also has neither package, and the command
above needs a source checkout. Without one, install the extra by name:

```bash
uv pip install --python .venv/bin/python 'agenticcre[ledidi]'
```

On a Mac, both commands compile pyBigWig, a gReLU dependency that has no macOS wheel on
PyPI. The compile needs a C compiler. Apple's command line tools provide one
(`xcode-select --install`).

**Set the iteration budget yourself.** `ledidi_optimize` defaults to `max_iter=500`. At the
measured cost of about 105 seconds per iteration on 8 CPU threads, that is roughly 14 hours.
Nothing enforces a smaller number on its own: the 50-step CPU recommendation (about 85
minutes) reaches the agent as advice, not as a ceiling. Export the ceiling before you start:

```bash
export AGENTICCRE_MAX_OPT_ITERS=50
```

No CPU run has been taken to convergence, so treat any budget as a time box rather than a
convergence point. [#679](https://github.com/royerlab/agenticCRE/issues/679) tracks making
the recommendation bind.

**It needs data you have to stage first.** Both of these are safe to run — they download
nothing and only report:

```bash
agenticcre fetch-data --list
agenticcre fetch-data --dry-run -a daniodecima_checkpoint -a zebrafish_grcz11_fasta -a zebrafish_grcz11_gtf
```

`--list` prints every artifact with its status and, once staged, where it went:
`needs-download` with an empty `where` is the expected state before you stage anything.
`--dry-run` names exactly what a staging command would fetch before anything is
downloaded. Both tables wrap artifact names unless the terminal is very wide; the
`Would download: [...]` line that `--dry-run` prints underneath carries the names intact.

Those three artifacts are not the whole prerequisite list. The staging commands, the
checksum check and the zebrafish checkpoint rules are in
[Model weights and access](#model-weights-and-access); the full desktop procedure,
including the DanioDecima source tree the checkpoint loader also needs, is in
[desktop install](docs/reference/desktop-install.md) and
[model runtime availability](docs/reference/model-runtime-availability.md).

Read [Security: what a live run grants](#security-what-a-live-run-grants) before the first
live command. With the data staged and a GPU host or an HPC allocation to run on, a design
looks like this:

```bash
agenticcre design "Design a muscle-specific enhancer at 16hpf" -O results/myotome/
```

The optimization step of that command is verified on CPU. With the data staged and the
`.[ledidi]` extra installed, a 5-iteration run on a 200 bp element loaded the checkpoint,
made 46 edits and raised the specificity score from 0.062 to 0.535 in 522 seconds, with no
GPU and no SLURM.

The complete agentic loop is not verified. No `agenticcre design` run has been observed
through to a finished sequence on this setup, and the optimization pilot that would qualify
it is still a release gate. What is proven today is the optimizer, not the whole run.
[Status and scope](#status-and-scope) says what is qualified.

### Other machines

| Your machine | Where to go |
|---|---|
| Linux, and you do not want a source checkout | [Install the package](#install-the-package) |
| CZ Biohub HPC | [Environment setup](#environment-setup) — `make env-hpc` |
| Any machine where you want a conda env | [Environment setup](#environment-setup) — `make env-laptop`, which needs conda and exits if it is absent |
| Windows | Native setup is undocumented. Use WSL2 and follow the Linux steps. |

### Advanced: API keys and gateways

Skip this unless you want metered or batch billing, you are submitting cluster jobs, or
you want to try a model that is not Claude. The browser login in [Sign in](#sign-in)
covers ordinary use, including on a laptop.

**An Anthropic API key, for metered billing.** Create one in the
[Claude Console](https://platform.claude.com/settings/keys), then enter it at a hidden
prompt so it stays out of your shell history, in the terminal where you will run
AgenticCRE:

```bash
printf 'Anthropic API key (input hidden): ' >&2
IFS= read -rs ANTHROPIC_API_KEY
printf '\n' >&2
export ANTHROPIC_API_KEY
```

That key lasts for that shell session only. Exporting it is not enough to spend it: with a
stored login present, the login still wins. Pin the key for one run with `--auth api-key`
on `agenticcre design` or `agenticcre stream`, or set `AGENTICCRE_AUTH=api-key` for the
shell. `--auth login` pins the other direction and fails rather than fall back; it is
refused with `--dry-run` and `--engine legacy`, which only ever bill a key or token from
the environment. The default, `--auth auto`, takes a configured gateway first, then a
bearer token in `ANTHROPIC_AUTH_TOKEN` or `CLAUDE_CODE_OAUTH_TOKEN`, then a stored
claude.ai or Console login, then `ANTHROPIC_API_KEY`. `agenticcre auth status` reports
whichever of those wins.

A credential helper in your Claude settings (`apiKeyHelper`, `awsAuthRefresh`, `gcpAuthRefresh`
or `proxyAuthHelper`) does not reach a run. The run loads no settings file, and
`agenticcre auth status` loads none either. Use a stored login or `ANTHROPIC_API_KEY`.

`agenticcre auth login --console` signs in to an Anthropic Console account instead, billed
by usage rather than against a subscription; `--sso` and `--email` are there for
organizations that need them.

**Batch and HPC.** The SLURM scripts in `scripts/` run
`python -m agenticcre.cli auth status` before they launch anything. They accept either a
stored login or an exported key, log which one the job will bill, and fail the job without
spending when neither resolves. A stored login works in batch; nothing here requires a
key. The auth behaviour on this page was checked on macOS — the cluster paths are
unverified.

**OpenAI or Gemini.** A personal OpenAI or Gemini key alone does **not** work. Those
models reach this harness only through a gateway that speaks the Anthropic Messages API
and serves the model alias you want; the gateway authenticates to the upstream provider,
and your laptop has to be able to reach it. Ask your administrator for the URL, the
aliases, and whether the gateway needs its own token. On both `agenticcre design` and
`agenticcre stream`: `--base-url` for the gateway URL (or export `ANTHROPIC_BASE_URL`),
`--model` for the alias, `--auth-token` if it requires one, `--small-fast-model` and
`--role-agent-model` to route small tasks and role agents separately, and
`--no-prompt-cache` for a gateway that rejects short cached prompts. A configured gateway
outranks every Anthropic credential: the run withdraws them from the Claude CLI process,
and `--auth api-key` is refused rather than silently ignored. Tested aliases and a
one-tool check are in
[docs/reference/llm-provider-compatibility.md](docs/reference/llm-provider-compatibility.md).

---

## Status and scope

**First-release scope:** DanioDecima and CZ CELLxGENE Census access.
MPRA-Gosai inference is out of scope. The broader model registry below describes
available adapters, not release-qualified runtimes. The corrected Danio checkpoint
is published under Genentech's non-commercial terms. [Zenodo version 23699899](https://zenodo.org/records/23699899) · [Runtime and data licenses](THIRD_PARTY_NOTICES.md)
The [installed optimization pilot](docs/reference/danio-optimization-pilot.md) remains a release gate;
Census human/mouse access does not provide zebrafish discovery data. See the
[v1 launch checklist](https://github.com/royerlab/agenticCRE/issues/571) and
[executed installation evidence](docs/reference/installation-validation.md).

**Read this first.** AgenticCRE's base install does not include the optional gReLU runtime used
by Borzoi, ATAC-CATlas and MPRA-Gosai (`src/agenticcre/tools/grelu_tools.py:135`). From an
AgenticCRE checkout, install it with `python -m pip install '.[grelu]'` in an environment with
a suitable PyTorch build. For a published release that includes the extra, use
`python -m pip install 'agenticcre[grelu]'`. The extra pins gReLU 1.1.0 but does not lock its full native
environment; a successful install does not establish that model loading or inference works.
`make env-laptop` installs development extras only. On CZ Biohub HPC, `make env-hpc` checks the
existing `gReLu` environment and refreshes the editable package. For a new environment,
follow the [tested HPC wheel installation](docs/validation/hpc-install-2026-12-02/README.md#rebuilding-the-environment).
See [runtime and data availability](docs/reference/model-runtime-availability.md) for limits and DanioDecima setup status.

The public `catlas` and `mpra-gosai` checkpoints are downloaded from Hugging Face on first use,
and neither model reads a reference genome. These are model data sources, not evidence that a
particular gReLU/PyTorch environment has been validated. Borzoi (human and mouse) builds a
524,288 bp genomic context, so it also needs a genome FASTA:

```bash
agenticcre fetch-data -a human_grch38_fasta   # human Borzoi
agenticcre fetch-data -a mouse_mm10_fasta     # mouse Borzoi, the only mouse oracle
```

Human Decima runs in its own conda env, which `make env-decima-hf` creates, and reads its own
hg38 FASTA. The zebrafish manifest pins the corrected public checkpoint and its
publisher checksum. Verify the staged file before inference.
Read [Model weights and access](#model-weights-and-access) before you decide whether this tool
fits your work.

For an installed HPC terminal check, follow the
[interactive control procedure](docs/reference/interactive-hpc-validation.md).
It tests clarification, refusal, and cancellation before a scientific design run.

## Architecture

The Biologist identifies differentially expressed genes in the target cell type using
Zebrahub RNA for zebrafish and CZ CELLxGENE Census for human and mouse. It retrieves
reference DNA from gene-linked or nearby regulatory regions, including accessible peaks,
annotated regulatory elements, and promoter windows. Literature-supported markers can
supplement the DE results. [Zebrahub atlas](https://doi.org/10.1016/j.cell.2024.09.047) · [CELLxGENE Census](https://cellxgene-census.readthedocs.io/)

For expression-only questions, the orchestrator can query human and mouse cells
through Census and Zebrahub through CELLxGENE Discover. Zebrahub supports the full
atlas, stage-specific datasets, and lineage-specific datasets. DanioCell is available
as a separate reference. [RNA expression sources and access](docs/reference/external-data-setup.md#rna-expression-sources)

In live human and mouse heart comparisons, the delegated Biologist fetched Census
expression data and ran differential expression. For the same standalone human question,
the orchestrator called the Census DE tool directly. [Recorded calls and results](docs/validation/biologist-census-de-2026-11-21.json)

The Zebrahub expression evaluation runs 12 developmental contrasts through the
orchestrator, with paired prompts to test how biological priors affect the Biologist’s
interpretation. Each session records who ran DE, how many cells were used, and the
ranked genes alongside the public answers. [Run and review the evaluation](scripts/biologist_eval/README.md)

The Biologist retrieval tests cover human, mouse and zebrafish data. They check the
requested population, measured counts, data provenance and scientific answer while
allowing different routes through the tools. [Retrieval tests and release criteria](scripts/biologist_eval/retrieval.md)

The ML coordinator scores these endogenous sequences as enhancer candidates, and the
Computational Biologist analyzes them alongside optimized designs. A design plan can
also select a retrieved sequence as an optimization seed. The zebrafish midbrain–hindbrain
boundary example records predictions for 12 endogenous candidates and uses one of them,
an `en2b` promoter, as a starting sequence. [Example run](examples/mhb_16hpf_demo_run/README.md)

```
User: "Design a muscle-specific enhancer at 16hpf"
    |
    v
AgenticCREAgent (Claude Agent SDK)
    |
    +-- Orchestrator (Claude Opus, default claude-opus-4-7)
    |       Uses AskUserQuestion to clarify goals
    |       Delegates to role agents via the Task tool, then assembles a MasterReport
    |
    +-- biologist-agent        --> discovery + cell-type label lookup    (BiologistReport)
    +-- ai-ml-scientist-agent  --> prediction + optimization             (MLPredictionReport)
    +-- comp-biologist-agent   --> analysis + (read-only) prediction     (InterpretationReport)
    |
    +-- 6 MCP servers (68 registered tools)
    |   +-- prediction (9):    decima_predict, grelu_predict, predict_activity, list_celltypes
    |   +-- optimization (13): optimize_sequence, decima_optimize, grelu_optimize, ledidi_optimize
    |   +-- analysis (17):     fimo_scan, jaspar_scan, tfmodisco_discover, compute_qc_score
    |   +-- discovery (20):    census_browse, de_analysis, peaks_from_de_genes, extract_promoters
    |   +-- synthesis (5):     report_subagent, verification_subagent, record_step, scoped report I/O
    |   +-- mammalian (4):     mammalian_predict, mammalian_optimize, mammalian_list_celltypes,
    |                          mammalian_known_cres
    |
    +-- Hooks: ReasoningCaptureHooks + FileLoggingHooks (audit trail)
    |
    v
DesignResult
    +-- designed_sequence: "ATCGATCG..."
    +-- scores: {specificity: 0.72, target_mean: 0.85, ...}
    +-- reasoning: ReasoningTrace (publication-ready methods)
    +-- master_report: MasterReport assembled from the three per-role JSON reports
                       (biologist_report.json / ml_prediction_report.json /
                        interpretation_report.json) persisted to the session dir
```

Each server’s live `tools/list` handler reports the registrations above. The
[HPC installation results](docs/validation/hpc-install-2026-12-02/README.md) record which tools were called. To list the registrations, run

```bash
python - <<'PY'
import asyncio, sys
from mcp import ClientSession, StdioServerParameters, stdio_client

SERVERS = ["prediction", "optimization", "analysis", "discovery", "synthesis", "mammalian"]

async def count(name):
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "agenticcre.mcp.server_runner", name],
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            return len((await session.list_tools()).tools)

async def main():
    total = 0
    for name in SERVERS:
        n = await count(name)
        print(f"{name:14s} {n}")
        total += n
    print(f"{'total':14s} {total}")

asyncio.run(main())
PY
```

Run on `mcp` 2.3.0 (macOS, Python 3.12, a `uv` venv at `d0998893`), this prints

```
prediction     9
optimization   13
analysis       17
discovery      20
synthesis      5
mammalian      4
total          68
```

The snippet speaks the protocol over stdio through the public `mcp` client API, so it exercises the
same path a third-party harness uses, and it reads the inventory the servers actually serve rather
than any in-process handler table. Recount rather than quoting these numbers: they drift as tools
are added.

Counting `^@tool(` across the server files and `session_reports.py` gives the same total. This
inventory check does not exercise each tool's scientific behavior.

### Who chooses the dataset, oracle, objective, and optimizer?

“Design a 200-bp synthetic enhancer for zebrafish notochord at 16 hpf” specifies the
length, organism, cell type, and stage. In the SDK workflow, the remaining choices have
different owners.

| Decision | Who chooses and who executes |
|---|---|
| Discovery dataset | The zebrafish design workflow specifies the configured Zebrahub RNA atlas. The **Biologist** checks the notochord label at 16 hpf, identifies marker genes, and retrieves candidate regulatory DNA. |
| Scoring oracle | **Runtime configuration** selects the zebrafish Decima checkpoint before the run. The Biologist checks target coverage and the **AI/ML Scientist** scores sequences. Zebrahub Decima has a notochord output at 16 hpf. DanioCell Decima scores the broader 14–21 hpf bin. |
| Objective function | The **user** can name an objective. Otherwise the **orchestrator** uses the downstream experiment to choose one and passes it to the AI/ML Scientist. For zebrafish ISM, the reporter default is `log_gap`. An interactive run asks about the experiment and off-target tolerance. With clarification disabled, this prompt defaults to a transgenic reporter and balanced tolerance. [Experiment-to-objective table](src/agenticcre/sdk/prompts.py#L659) |
| Optimizer | The **CLI** honors an explicit `--optimizer ism` or `--optimizer ledidi`. In auto mode it uses `AGENTICCRE_DEFAULT_OPTIMIZER` if set, then the hardware recommendation (ISM for CUDA or SLURM, Ledidi otherwise). The user can change the choice interactively. The **AI/ML Scientist** calls the tool. The high-level Ledidi tool uses its own specificity loss. [CLI policy](src/agenticcre/cli/compute_policy.py) |

For single-stage ISM, let **T** be predicted notochord activity and **B** the mean
prediction for other cell types at the same stage. `target_only` maximizes **T**,
`simple` maximizes **T − B**, and `log_gap` maximizes **ln(T + ε) − ln(B + ε)**
(default ε = 0.1). Suppressing activity at other stages requires a temporal objective.
The backend implements each named formula. Adding a new one requires a code change. To
compare existing objectives, name them in the brief. The AI/ML Scientist runs each
objective from the same starts, so the resulting designs can be compared on common
metrics. [Objective definitions](docs/reference/objective-harness.md#2-single-target-objectives) · [Objective sweep PR #183](https://github.com/royerlab/agenticCRE/pull/183) · [Recorded sweep and Pareto ranking](examples/mhb_16hpf_demo_run/README.md)

To check **what actually ran**, find the AI/ML Scientist’s optimizer call in the session’s
`observation_log.jsonl` and read the `objective_mode` for each ISM run. In the archived notochord run, the **Computational
Biologist** flagged excessive off-target activity after a first round using `log_gap`.
The next round used `min_gap` to penalize the strongest off-target. The final report
also lists `log_gap` as an evaluation metric for those revised designs.
[Notochord run and trace](analysis/notochord-16hpf/README.md) · [Final report](analysis/notochord-16hpf/master_report.md)

## Security: what a live run grants

SDK runs now default to the `tool-only` execution profile. The SDK receives an explicit
built-in tool inventory (`Task`, `AskUserQuestion`, and `ToolSearch`); generic shell,
file editing, file reading, and web browsing tools are excluded and denied. Role agents
receive scientific MCP tools and scoped JSON report tools. The three role reports are
read and written only under their canonical names in the run's private workspace.
Changed ML and interpretation reports retain up to two revision snapshots automatically;
identical retries are idempotent. The generic synthesis report writers, which accept
caller-selected directories, are denied in this profile.
The restriction still applies when SDK hooks are disabled for batch operation.

This controls the tools available to the language model. It is **not an OS sandbox**:
registered scientific tools execute trusted Python code, read configured data, download
models, write scientific artifacts, and may submit SLURM jobs according to the selected
compute mode. Review the registered tools and run them under an appropriate account.
`--execution` selects compute routing; it does not select model tool permissions.

For research workflows that require arbitrary shell/file operations, opt in explicitly:

```bash
agenticcre design "Your goal" --execution-profile trusted-shell
agenticcre stream "Your goal" --execution-profile trusted-shell
```

The Python API exposes the same option as `AgenticCREAgent(execution_profile="trusted-shell")`
and `AgenticCREAgent.run(..., execution_profile="trusted-shell")`. This profile restores
the unrestricted built-in tool inventory and role shell access. In interactive mode,
clarifications and design-plan approval use the terminal callback. This does not
promise approval before every shell command; explicitly allowed tools can run directly.
Batch trusted-shell mode uses `bypassPermissions`. Commands retain your account's
filesystem, credential, and network access. The default is `tool-only`; unknown
profile names fail before execution.
The profile applies to the SDK engine; the explicit legacy engine retains its existing
registered-tool workflow.

See [SECURITY.md](SECURITY.md) for vulnerability reporting and credential handling, and
[docs/responsible-use.md](docs/responsible-use.md) for scientific scope and limitations.

## Model weights and access

Checked against `src/agenticcre/data/data_manifest.yaml`, the loaders that fetch each
checkpoint, and the `(model, organism)` validation in
`src/agenticcre/sdk/tools/mammalian_tools.py`. Where the manifest and a loader disagree, the
table follows the loader, because that is what runs.

| Organism | Model (`model=`) | Weights | Source | Capability |
|---|---|---|---|---|
| Human | Borzoi (`borzoi`) | Public | `Genentech/borzoi-model` (`human_rep0.ckpt`) | predict + optimize |
| Human | ATAC-CATlas (`catlas`) | Public | `Genentech/human-atac-catlas-model` | predict + optimize |
| Human | MPRA-Gosai (`mpra-gosai`) | Public | `Genentech/human-mpra-gosai-2024-model` | predict + optimize |
| Human | HF Decima (`decima`) | Public | `Genentech/decima-model` (`rep0.safetensors`) | predict only |
| Mouse | Borzoi (`borzoi`) | Public | `Genentech/borzoi-model` (`mouse_rep0.ckpt`) | predict + optimize |
| Zebrafish | DanioDecima | Public | [Zenodo version 23699899](https://zenodo.org/records/23699899), pinned checksum | predict + greedy ISM; installed design pilot pending |

The optional mammalian loaders acquire their own checkpoints. gReLU downloads four on demand: the two Borzoi
replicates, ATAC-CATlas and MPRA-Gosai are the four entries of `MODEL_REGISTRY` in
`src/agenticcre/tools/grelu_tools.py`. Register another gReLU checkpoint, a local `.ckpt` or an
adapted PyTorch module in `configs/custom_models.yaml`; see
[custom models](docs/reference/custom-models.md). Decima is the fifth built-in and does not go through gReLU.
`MammalianDecimaLoader._download_checkpoint` calls `huggingface_hub.hf_hub_download` itself
(`src/agenticcre/oracles/mammalian_decima.py:312`), from the separate `gReLu-decima-hf` env. Its
default filename is `rep0.safetensors`, not the `rep0.ckpt` that `data_manifest.yaml` names,
because `load_from_checkpoint` on the `.ckpt` raises `UnpicklingError` under torch 2.6 and later
(`mammalian_decima.py:19`). Installing gReLU is a separate matter, covered in the opening.
Staging reference data is another; see the genome FASTA paragraph below.
`mammalian_optimize` raises `NotImplementedError` for `model="decima"`, which is why that row
reads prediction-only. `catlas`, `mpra-gosai` and `decima` reject `organism="mouse"`; Borzoi is
the only mouse oracle.

The `daniodecima_checkpoint` manifest pins Zenodo version `23699899` and MD5
`c15bb5c184ac8685253dde9b1fc01388` for the best-validation epoch-5 checkpoint.
The previous version used the same filename for different bytes. Use
`agenticcre fetch-data -a daniodecima_checkpoint` and then
`agenticcre fetch-data --check -a daniodecima_checkpoint`. Use `--force` to replace
an old cached copy after a failed checksum check. Verify source revision and task metadata before the
[Danio pilot](docs/reference/danio-optimization-pilot.md). A prior staged-checkpoint
smoke does not validate the corrected public download. The Biologist can query
public Zebrahub RNA through CELLxGENE Discover. Immutable public downloads for the
derived ATAC peak BED and the V3 peak cache remain open in [#349](https://github.com/royerlab/agenticCRE/issues/349).
See [data access](docs/reference/DATA.md) and [checkpoint details](docs/reference/decima-checkpoints.md).

Reference genomes are public, and two of the four mammalian models read one. Borzoi builds a
524,288 bp genomic context around the element (`BORZOI_CONTEXT_LENGTH`,
`src/agenticcre/construct/borzoi_context.py:23`), so it needs a genome FASTA: GRCh38 from
GENCODE for human, mm10 from UCSC for mouse. Stage one with `agenticcre fetch-data -a
human_grch38_fasta` or `-a mouse_mm10_fasta`. Without it, `resolve_borzoi_fasta_path` raises
`FileNotFoundError` and names the artifact to fetch.

Human Decima reads an hg38 FASTA through `resolve_hg38_fasta`
(`src/agenticcre/oracles/mammalian_decima.py:214`). That function does not read the data
manifest. It calls `agenticcre.data.paths.resolve("hg38_fasta")`, which reads the
`AGENTICCRE_HG38_FASTA` environment variable, then `configs/paths.yaml`, then the shared config
(`src/agenticcre/data/paths.py:51`). With none of those set it tries
`~/.local/share/genomes/hg38/hg38.fa`, then passes the literal string `hg38` to genomepy.
Staging `human_grch38_fasta` therefore does not serve Decima, because that artifact resolves
through a different module, `agenticcre.paths`. Set `AGENTICCRE_HG38_FASTA` to reuse a FASTA you
already hold, or let genomepy download one. `catlas` and `mpra-gosai` score the element sequence
alone and read no genome.

## Where each part runs

| Hardware | What works |
|---|---|
| CPU host | Planning, data discovery, motif scans, and other CPU tools, with their required data and dependencies. Historical Linux DanioDecima and Mac/Linux MPRA-Gosai CPU inference receipts exist. Model loading still needs compatible optional runtimes, weights, and sufficient memory. These receipts do not qualify every model or a complete design workflow. |
| GPU host | Model calls can use a compatible CUDA/PyTorch environment and sufficient device memory. GPU presence alone does not establish a qualified model or optimizer. |
| SLURM cluster | the eight tools in `SLURM_ELIGIBLE_TOOLS` (`decima_predict`, `decima_optimize`, `multi_init_optimize`, `similarity_optimize`, `grelu_optimize`, `ledidi_edit`, `ledidi_optimize`, `ledidi_compare_to_ism`). From a login node the router submits these to SLURM on its own. |

The router decides by looking for `sbatch` on `PATH` and by classifying the node. On a host
without `sbatch` every tool runs in process.

`sdk/execution.py` also defines `LOCAL_ONLY_TOOLS`, nine names that read as a CPU-only pin. They
pin nothing. `should_use_slurm_for_tool` returns False for every tool outside
`SLURM_ELIGIBLE_TOOLS`, and the two sets do not overlap, so emptying `LOCAL_ONLY_TOOLS` would
change no routing decision. `SLURM_ELIGIBLE_TOOLS` is the list that decides where a tool runs.

### Hardware benchmarks

For measured install times, memory/swap usage, GPU VRAM, optimizer throughput, and capped
end-to-end demo runtimes across Apple Silicon Macs, Linux CPU hosts, and HPC GPUs — plus the
one-command script to benchmark your own machine — see
[docs/reference/hardware-benchmarks.md](docs/reference/hardware-benchmarks.md).

<!-- BEGIN GENERATED HARDWARE SUMMARY -->

Pending measurements. Run `scripts/env_benchmark/run_env_benchmark.py` on target hardware and
regenerate with `scripts/env_benchmark/build_hardware_table.py --update-readme README.md`.

<!-- END GENERATED HARDWARE SUMMARY -->

## Quick Start

Read [Security](#security-what-a-live-run-grants) before the first live command.

### Install the beta wheel with pip

The PyPI release is in preparation. If you have the wheel, use Python 3.12
in the directory containing it. These steps install the base CLI and recordings
without Git, conda or a login. The optional `ledidi` extra is separate. See
[Install a local wheel](#install-a-local-wheel) for the Mac route with that extra.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
```

On **CPU-only Linux x86-64**, run this first to avoid installing CUDA libraries.
Skip it on Apple Silicon.

```bash
python -m pip install --index-url https://download.pytorch.org/whl/cpu 'torch==2.6.0+cpu'
```

Install the wheel while online. The three checks that follow run offline.

```bash
python -m pip install ./agenticcre-0.1.0b1-py3-none-any.whl
python -m pip check
python -m agenticcre --version
agenticcre --help
```

Expect `AgenticCRE v0.1.0b1`. In a new terminal, return to this directory and
run `source .venv/bin/activate`. **After publication** the install command becomes
`python -m pip install 'agenticcre==0.1.0b1'`. See the
[release checklist](docs/reference/pypi-release.md) for the current status.

### Install the package

**On a Mac, use [Start here](#start-here) instead.** This section is the Linux route for a
user who wants to run designs without a source checkout. You need Git and Python 3.10,
3.11 or 3.12 with `venv`. Choose the interpreter explicitly because `python3` can point
to an older version. Substitute `python3.10` or `python3.11` below if needed.

```bash
python3.12 -m venv ~/agenticcre-env
. ~/agenticcre-env/bin/activate
python -m pip install --upgrade pip
python -m pip install "git+https://github.com/royerlab/agenticCRE.git@main"
```

Check the install, and ask what data your machine already resolves:

```bash
agenticcre --version
agenticcre fetch-data --list      # prints the status of each artifact and downloads nothing
```

Measured on 2026-12-05 in a container with no lab filesystem and no source checkout: the wheel
installed, `agenticcre --version` printed, and `agenticcre fetch-data` staged the DanioDecima
checkpoint, the GRCz11 genome and the GTF from their public sources. The wheel carries the
construct registry, the data manifest and the skill documents, so those need no checkout.

The package includes the command line, the Python API and the six MCP servers. It excludes
the unpublished zebrafish discovery data and the optional gReLU runtime.
The recorded demos ship inside the wheel at `agenticcre/_resources/data/demo/`, and
`ism-demo`, `seeds-demo` and `design --demo` each exit 0 from an installed package with no
checkout present.

The `ledidi` extra installs gReLU and Ledidi. A design run needs both packages on a host with
no CUDA GPU and no SLURM. Install a PyTorch build for your machine before the extra. The
extra pins gReLU and bounds PyTorch to the validated 2.6 line. It chooses no build for you:

```bash
python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.6.0   # CPU host
python -m pip install "agenticcre[ledidi] @ git+https://github.com/royerlab/agenticCRE.git@main"
```

From a source checkout, add `-c requirements/validation/grelu-bootstrap.txt` to the second
command. The file pins the three versions that the cross-platform inference check used.
If you installed the beta wheel, replace the second command with
`python -m pip install './agenticcre-0.1.0b1-py3-none-any.whl[ledidi]'`
from the directory containing that file.
[Runtime and data availability](docs/reference/model-runtime-availability.md)

Next, [set up access to the language model](#set-up-access-to-the-language-model). The sections
after that describe the source checkout, which you need for development, for the HPC environment
and for the tests.

### Environment setup

**Both targets below need conda.** On a Mac, use the `uv` steps in
[Install](#install-macos-apple-silicon); they need no conda, and `make env-laptop` exits
with `conda not found` without one.

`make doctor` reports what your machine has and never aborts. It prints the install route it
detected and probes that route: on a `uv` setup it reports `venv/uv (<path>)` and omits the
conda rows, and it uses the conda env named by `ENV` when that env exists. An active
`VIRTUAL_ENV` from another project wins over this repo's `.venv`, so deactivate it before
trusting the `agenticcre` line.

Model implementations and unpublished discovery data have separate availability
requirements; see [runtime and data availability](docs/reference/model-runtime-availability.md)
for the optional gReLU installation and remaining zebrafish release blockers.

```bash
make doctor

# --- On CZ Biohub HPC (zebrafish + human/mouse) ---
# module load + conda activate gReLu + LD_LIBRARY_PATH + PYTHONPATH shadow
source scripts/activate_grelu.sh
make env-hpc            # verify the shared gReLu env, then reinstall the editable package

# ...or the manual equivalent:
module load anaconda && module load data.science
conda activate gReLu
pip install -e .'[dev]'

# --- On a laptop (CPU), with conda; not the macOS route ---
make env-laptop         # creates the 'agenticcre-local' conda env + dev extras + pre-commit

```

For a fresh, dependency-complete Linux wheel check outside the checkout, use the
[clean-install acceptance script](docs/reference/clean-install-acceptance.md).

### Set up access to the language model

`agenticcre design` and `agenticcre stream` use Claude through the Claude Agent SDK
by default. [Sign in](#sign-in) is the ordinary path: `agenticcre auth login` for the
browser login, which survives new terminals, and `agenticcre auth status` to see which
credential a run will bill. Metered keys, batch billing and gateways are in
[Advanced: API keys and gateways](#advanced-api-keys-and-gateways).
[Agent SDK authentication](https://code.claude.com/docs/en/agent-sdk/quickstart#authenticate)

The SDK includes the Claude CLI. An explicit `AGENTICCRE_CLAUDE_BIN` overrides the
bundled executable. With their default Claude model, `design --dry-run` and
`design --engine legacy` also make live API calls and use the Anthropic key.
Local commands such as `agenticcre --version`, `review`, and `replay` work without LLM credentials.

**Trying OpenAI or Gemini.** The provider compatibility check uses a gateway that
implements Anthropic Messages. Ask your administrator for the gateway URL, its model
aliases, and a gateway credential if required. The gateway handles upstream provider
authentication. A personal OpenAI or Gemini key alone does not configure the SDK's
transport. See the [one-tool check, commands and tested routes](docs/reference/llm-provider-compatibility.md).

> The mammalian native HF Decima checkpoint uses a separate conda env, created with
> `make env-decima-hf` (`gReLu-decima-hf`). See
> [docs/envs/grelu-decima-hf.md](docs/envs/grelu-decima-hf.md) and
> [docs/reference/mammalian-caveats.md](docs/reference/mammalian-caveats.md).

Stage external data and check what your machine already resolves:

```bash
agenticcre fetch-data --list                     # per-artifact resolution status, downloads nothing
agenticcre fetch-data --dry-run -a mouse_mm10_fasta -a mouse_mm10_gtf   # show what a stage would do
agenticcre fetch-data -a mouse_mm10_fasta -a mouse_mm10_gtf             # ~900 MB compressed
```

Select the artifacts you need with `-a`. The genome and GTF records have
Ensembl, GENCODE or UCSC downloads. The manifest identifies locally staged
atlas derivatives, embeddings and the zebrafish consensus motif CSV as
`unpublished`. The three external motif database records link to their
providers for manual setup. [Zebrafish discovery data and requirements](docs/reference/external-data-setup.md#discovery-availability-before-planning)

There are two zebrafish Decima checkpoints and they share no stage strings, so a call that omits
`timepoint` has to know which one will load. It is read from the checkpoint's `hparams.yaml`, or
from the manifest record for a staged artifact when `fetch-data` left no `hparams.yaml` behind.
Name it yourself with `export AGENTICCRE_ZEBRAFISH_CHECKPOINT=zebrahub` (or `daniocell`) when
neither is readable. See
[external data & model setup](docs/reference/external-data-setup.md#naming-the-zebrafish-checkpoint-agenticcre_zebrafish_checkpoint).

#### macOS (Apple Silicon) with `uv`, no conda

See [Install](#install-macos-apple-silicon) for both the wheel and source options.
Use `uv pip` in these environments because `uv venv` omits the `pip` module by
default. These steps set up a CPU environment. Model and optimizer qualification depends on the
selected runtime and device, and CUDA execution requires a compatible GPU host.

> Native Windows setup is undocumented. Use WSL2 and follow the Linux steps.

### Python API

```python
import asyncio
from agenticcre.agent import AgenticCREAgent

result = asyncio.run(AgenticCREAgent.run(
    "Design a muscle-specific enhancer at 16hpf",
    organism="zebrafish",
    model="claude-opus-4-7",   # the default; omit to use it
    log_dir="logs/",
))

print(result.designed_sequence)
print(result.scores)
print(result.reasoning.generate_methods_summary())  # for papers
if result.master_report is not None:
    print(result.master_report.summary_markdown)    # requires a persisted role-report session
```

`claude-opus-4-7` is the default for `AgenticCREAgent`, for `AgenticCREAgent.run` and for
`agenticcre design --engine sdk`. The legacy engine behind `--engine legacy` and `--dry-run`
defaults to `claude-opus-4-6` because it sends a raw `temperature`, which `cli/main.py:207`
records as rejected by newer models. The SDK-native path sends no raw `temperature`.

### Command-line interface

Run `agenticcre` or `python -m agenticcre` to see where to start. Use
`agenticcre design --demo` for offline playback. For live prompts, check
`agenticcre auth status` first. Each turn can incur charges.

| To do this | Use |
|---|---|
| Enter a goal, then ask follow-up questions | `agenticcre stream` |
| Finish after one task, allowing clarification questions | `agenticcre stream --once "Say hello"` |
| Run one task without interactive input | `agenticcre stream --batch "Say hello"` |

At the first goal or follow-up prompt, press Enter or type `quit` to leave.
During a conversation the CLI shows one question at a time. Type a number or
an answer, or enter comma-separated choices when prompted. A blank answer
cancels the question and stops the run.

The default local `design` command stops before contacting the model if the
startup check detects a missing optimizer runtime. The check covers local
packages only. It cannot confirm that external data or remote workers are ready.

`agenticcre design` and `agenticcre stream` return exit code `0` for success, `1` for a failed
task, `2` for invalid arguments, `3` for a design that produced a sequence and failed its own QC
gate, or `130` for cancellation. Other subcommands do not share this contract: `agenticcre auth
login` passes the bundled CLI's own exit code through unchanged. Code `3` reports a result to read, not a run to repeat: the sequence exists and
missed its setpoint.

```bash
# Primary entry: the full role-based design pipeline
agenticcre design "Design a muscle-specific enhancer at 16hpf" -O results/myotome/

# Mock scientific tools and live LLM calls. This path executes directly.
agenticcre design --dry-run "Design an eye enhancer at 24hpf"

# Predict and browse cell types. Both need the configured zebrafish checkpoint.
# The model places the element in a fixed 524,288 bp window, so a short
# sequence is a valid input. Replace it with your own.
SEQUENCE=GGAATTCCACGTGATTAACCGGTTAACCGGTTAATTCCGGAATTCCACGTGATTAACCGGT

agenticcre predict "$SEQUENCE"        # routes to SLURM from a login node
agenticcre list-celltypes --timepoint 24hpf

# Stream the SDK-native agent with the full terminal UI (reasoning, tool calls, ISM viewer)
agenticcre stream "Design a muscle-specific enhancer at 16hpf"
```

`--dry-run` is not a free rehearsal, despite the name. It uses mock scientific tools and
forces direct execution, including on HPC login nodes, and it does not submit scheduler
jobs — but it still makes live LLM requests and incurs API costs. A dry run does not
validate checkpoint loading or model predictions. The command that costs nothing is
[`ism-demo` on the recordings in the checkout](#your-first-run).

#### Optimize an interval in your zebrafish reporter

Supply a single-record FASTA or GenBank map to `agenticcre design`. For a linear
reporter cassette whose editable enhancer spans bases 51 through 250, run

```bash
agenticcre design "Optimize my reporter for zebrafish notochord at 16 hpf" \
  --cassette-file my_reporter.fasta --editable-interval 51-250 \
  --cassette-site pIGLET14a --output results/my_reporter
```

Both intervals use **1-based inclusive coordinates in the original record**.
For a plasmid, also pass `--cassette-interval START-END` to identify the integrated
reporter. The importer recognizes registry parts and preserves their intervening
sequence. The editable interval must lie upstream of the minimal promoter. The
cassette must run forward without crossing the record origin. [Supported reporter layouts and an archived map example](docs/construct-provenance.md#importing-a-reporter-map)

The interactive CLI shows component coordinates and asks for missing settings. The
orchestrator then uses `AskUserQuestion` to confirm the design plan, and the
terminal displays the parsed bounds and site for approval. For batch runs, add
`--no-ui` and supply the editable interval and site explicitly. ISM and Ledidi
both use the same fixed cassette and genomic site for optimization and rescoring.
For a verified design with a selected sequence, `--output` writes
`optimized_cassette.fasta` containing the modeled cassette with the edit.

Internal cassette tests currently select Ledidi. Its default objective is
`simple` (target activity minus mean background). Add `--optimizer ledidi
--cassette-ledidi-objective log_gap` to train on
`ln(target + 0.1) − ln(background + 0.1)`. The approval screen names the score.
Ledidi trains toward a specificity setpoint and applies a penalty for edits.
[Matched P1 and L2 results](docs/validation/ledidi-cassette-objectives-2026-12-02/README.md)

Before launch, switch the internal test back to ISM and verify the optimizer
call and exported FASTA again. [Run the agent dry-run](docs/construct-provenance.md#internal-agent-dry-run-and-launch-check)

The viewers below read files that an earlier run wrote. The paths are examples; this repository
ships no `results/` or `logs/` directory. It does ship two recorded ISM trajectories under
`data/demo/`, which is what [Your first run](#your-first-run) replays.
Point `agenticcre watch` at a file that does not exist and it exits 1 at once with
`File not found: <path>`. To watch for a file an optimization has not written yet, pass
`--wait`: it then prints the path and a panel reading `Waiting for optimization data...`,
polls every 1.5 s, and gives up after five minutes. The two timeouts are 300 s before the
first row arrives and 60 s after the last one. Neither is on the command line; `watch`
exposes `--wait`, `--poll-interval` and `--metric`.

```bash
# Point these at output that an earlier run produced.
ISM_CSV=results/myotome/optimization_history.csv
SEED_DIR=results/myotome/seed-exploration
SESSION_DIR=logs/session_20260911_120000

agenticcre watch "$ISM_CSV"
agenticcre ism-demo --csv "$ISM_CSV" --speed 5
agenticcre seeds-demo "$SEED_DIR" --speed 10 --metric log_gap
agenticcre review "$SESSION_DIR"
agenticcre replay "$SESSION_DIR" --length-seconds 300
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for the terminal UI reference.

Skill documents under `src/agenticcre/skills/` are status-gated prompt content. `load_skill`
(`src/agenticcre/skills/__init__.py:77`) returns a body only when the file's frontmatter reads
`status: production`, and returns `""` otherwise. On this tree no skill body reaches any prompt.
The four names the code asks for are `biologist`, `ai-ml-scientist`, `comp-biologist` and
`model-selection` (`sdk_agents.py:366`, `:600`, `:917`), and all four are
`scaffold-pending-curation`, so `load_skill` returns `""` for each. The 5 of 13 skills that do
read `status: production` are all model skills (`decima`, `daniodecima`, `grelu-borzoi`,
`grelu-catlas`, `grelu-mpra-gosai`), and no call site asks for them. Every agent therefore runs on
the prompt constants in `sdk/prompts.py` and `sdk_agents.py` alone. Skills are not slash commands.

### Use the tools from your own agent harness

Planned, and not qualified yet. The goal is that you keep your own harness, such as Claude Code
or the Codex CLI, point it at an installed AgenticCRE, and call the scientific tools from the
agent you already use. No receipt exists for that configuration.

AgenticCRE serves its tools over the Model Context Protocol. Each of the six servers runs on
stdio as its own process:

```bash
python -m agenticcre.mcp.server_runner prediction
# prediction | optimization | analysis | discovery | synthesis | mammalian
```

That command works. Measured on 2026-12-06 on an HPC login node: an MCP `initialize` over stdio
returned the server `prediction` version 1.0.0, and `tools/list` returned its 9 tools.

A harness that reads an MCP server list starts that command itself. The registration below is
untested; no third-party harness has driven these servers yet. In Claude Code it reads:

```bash
claude mcp add agenticcre-prediction -- ~/agenticcre-env/bin/python -m agenticcre.mcp.server_runner prediction
```

The Codex CLI reads the same kind of entry from `~/.codex/config.toml`. Both need the environment
that the tools need: an interpreter that can import `agenticcre`, the staged data, and a GPU host
for the model calls. `get_stdio_mcp_configs` in `src/agenticcre/mcp/server_runner.py:30` builds
this list for AgenticCRE's own agent and is the reference for the arguments and the environment.

Read
[Security: what a live run grants](#security-what-a-live-run-grants) before you connect one.

### Running tests

```bash
make test-fast            # fast unit tests, test-specific mocks
make test                 # pre-commit sweep, excludes e2e and slow
make test-e2e             # full GPU E2E, submitted as a SLURM job (HPC only)
```

A PR shows the checks for its last tested revision. To check the code after a merge, see the [CI runs on `main`](https://github.com/royerlab/agenticCRE/actions/workflows/CI.yaml?query=branch%3Amain+event%3Apush).

#### Reading the skips

A skip is how the suite reports that your machine lacks an optional package or a staged dataset.
It is the expected outcome on a correct install, not a warning. Hundreds of tests skip on a laptop
with no lab filesystem and no gReLU, and that is fine. The `ledidi` extra installs gReLU, so
fewer tests skip with it. On a Linux cluster host that resolves part of the lab data, a run
on 2026-12-17 had 34 skips with the extra and 156 without it.

Do not compare your skip total against a number written down here. The total moves with every
sprint and with whatever you happen to have installed, so it cannot tell you whether anything is
wrong. Read the reasons instead:

```bash
env TEST_MODE=fast pytest tests/unit -q -rs
```

`-rs` prints one line per skipped test carrying the reason that test gave. Every benign skip falls
into one of four families:

| The reason reads like | What it means | What to do |
|---|---|---|
| `compares the stand-in against the gReLU package, which is not installed here`, `gReLU + pyjaspar not importable`, `could not import 'polygraph'` / `'modiscolite'` / `'ledidi'`, `figure_helpers not installed` | an optional analysis package is absent. `.[dev]` alone installs none of them. The `ledidi` extra installs gReLU, ledidi, modiscolite and pyjaspar | nothing, unless you need that tool. `pip install -e '.[ledidi]'` adds the four packages above; the others you install individually. |
| `not available on this filesystem`, `not mounted on this host`, `not present on this host`, `not staged on this machine`, `absent from this checkout`, `env not activatable on this host` | a reference genome, a checkpoint or a lab dataset does not resolve | `agenticcre fetch-data --list` prints the status of each artifact and downloads nothing. Stage only what your work needs. |
| `watchdog requires Linux /proc` | the test is Linux-only | nothing on macOS. |
| `Slow tests skipped in current TEST_MODE` | `TEST_MODE=fast` skips the `slow`, `gpu` and `e2e` markers by design | nothing. Drop `TEST_MODE=fast` to run them. |

A skip whose reason is not one of those four is the one worth reading. So is any failure: on a
correct install the suite is not meant to fail.

Measured on 2026-12-08 at commit `d0998893`, on macOS 27.2.1 arm64 with Python 3.12.13 in a `uv`
venv, `pip install -e '.[dev]'`, no staged data and no gReLU runtime:

| Command | Skips | Optional package | Unresolved data | Linux-only | `slow` marker |
|---|---|---|---|---|---|
| `env TEST_MODE=fast pytest tests/unit -q -rs` | 200 | 145 | 47 | 4 | 4 |
| `env TEST_MODE=fast pytest tests/ -m 'not e2e and not slow' -q -rs` | 199 | 148 | 47 | 4 | deselected |

Those totals describe that one machine on that one day. The shape is the durable part: every skip
carried one of the four reasons above, and none carried anything else. That is what should also
hold on your machine.

#### The mouse-reference skips

Seven tests skip whenever mm10 does not resolve — six in
`tests/unit/test_promoter_reference_paths.py` and one in `tests/unit/test_construct_registry.py`.
They are the clearest example of a data-driven skip, and they show why the reason text matters more
than the count.

On a host where mm10 *does* resolve, such as a CZ Biohub login node after
`source scripts/activate_grelu.sh`, pointing `AGENTICCRE_DATA_DIR` at an empty directory makes
those seven appear, and the skip total rises by seven. On a machine with no lab filesystem they are
already skipping before you set anything, so the same trick changes nothing: on 2026-12-08 at
`d0998893` the macOS run above gave 200 skips both with and without `AGENTICCRE_DATA_DIR` set to an
empty directory, with identical skip lists. Both machines are healthy. Only the reasons distinguish
them.

Wall time is not a stable figure either. The unit command took 80 s and the broader command 123 s
on the macOS machine above; two runs on one shared CZ Biohub login node took 214 s and 322 s for
the same result. Time the run on your own host before you budget for it.

Until recently a run on macOS also reported a few failures in the sandbox, subprocess and
packaging tests. Those are fixed — [#624](https://github.com/royerlab/agenticCRE/issues/624),
[#625](https://github.com/royerlab/agenticCRE/issues/625),
[#626](https://github.com/royerlab/agenticCRE/issues/626) and
[#627](https://github.com/royerlab/agenticCRE/issues/627) are closed — and a fresh clone of `main`
on an Apple Silicon Mac now ends the fast unit command with no failures. If yours does fail,
that is worth reporting rather than expected.

## References

- **DanioDecima**: zebrafish regulatory activity prediction from scRNA-seq.
- **MPRA-Gosai (via gReLU)**: Gosai et al., "Machine-guided design of cell-type-targeting
  cis-regulatory elements." *Nature* 634, 1211–1220 (2024).
- **gReLU**: sequence design toolkit
  ([bioRxiv](https://www.biorxiv.org/content/10.1101/2024.09.18.613778v1)).
- **Claude Agent SDK**: [docs.claude.com](https://docs.claude.com/en/agent-sdk/overview).

## Documentation

- [docs/](docs/README.md): documentation index
- [docs/responsible-use.md](docs/responsible-use.md): what the software is for, the oracles'
  domain of validity, what the tool refuses, and what its output does not show
- [docs/reference/DATA.md](docs/reference/DATA.md): external data and model paths
- [SECURITY.md](SECURITY.md): credential handling and vulnerability reporting
- [CONTRIBUTING.md](CONTRIBUTING.md): developer guide (project structure, tools, CLI, testing)

## Contributing

[CONTRIBUTING.md](CONTRIBUTING.md) is the developer guide: project structure, tools, CLI,
testing, and the terminal UI reference. Report a bug or request a feature with the forms
under [.github/ISSUE_TEMPLATE/](.github/ISSUE_TEMPLATE/). [CHANGELOG.md](CHANGELOG.md) records
the changes. No release is tagged yet.

## Community and security

The project's code of conduct is the Contributor Covenant. It applies to participation
in issues, pull requests, and other project spaces. [Contributor Covenant and conduct reporting](CODE_OF_CONDUCT.md) · [Contribution guide](CONTRIBUTING.md)

Email security@biohub.org privately to report a suspected vulnerability.
[Security reporting instructions](SECURITY.md#reporting-a-vulnerability)

## Acknowledgments

[ACKNOWLEDGMENTS.md](ACKNOWLEDGMENTS.md) credits the models, software and data that AgenticCRE
builds on. [AUTHORS](AUTHORS) lists the contributors. [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)
holds the inventory of third-party runtimes, checkpoints, datasets and published outputs.

## Citation

Cite the software with the metadata in [CITATION.cff](CITATION.cff), which GitHub shows under
"Cite this repository". A preprint is in preparation, and this section will carry its DOI once
it is posted. If a result depends on the zebrafish oracle, also cite the DanioDecima checkpoint
deposit, DOI [10.5281/zenodo.23699899](https://doi.org/10.5281/zenodo.23699899).

## License

The MIT license covers AgenticCRE’s original software. gReLU 1.1.0 also uses MIT.
The zebrafish integration includes material attributed to DanioDecima. Its software
and checkpoint terms restrict commercial use. The distribution retains the earlier
BSD-3-Clause contributor notice and the upstream license texts. See the inventory
for the terms of individual runtimes, checkpoints, datasets and published outputs.
[Software license](LICENSE.md) · [Third-party notices and data attribution](THIRD_PARTY_NOTICES.md)
