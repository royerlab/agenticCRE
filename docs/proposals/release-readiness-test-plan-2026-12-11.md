# Release-readiness test plan — "clone it, launch it, run it" (2026-12-11)

**Target of the test: a fresh clone of `origin/main`** (not this `cre-designbench` worktree,
which is 895 commits behind main and 95 ahead on benchmark work only).

Two claims to prove:

1. **Launchable.** Fresh clone installs, `agenticcre stream` opens, the user types a prompt,
   the video-demo terminal UI appears.
2. **Runnable end-to-end.** Fresh clone runs zebrafish CRE-DesignBench prompts to completion
   with **ledidi** as the optimizer, across several LLM providers (OpenAI-family, Claude
   Opus/Sonnet/Haiku, Gemini if reachable).

Decisions taken (2026-12-11): runs happen **on this Mac** (laptop-only); non-Claude models go
through a **LiteLLM proxy I stand up**; model IDs are **read off the gateway**; the clone comes
from **main**.

---

## What main actually looks like (audited, not assumed)

| # | Fact | File |
|---|---|---|
| F1 | **DanioDecima is published.** Zenodo record 23699899, DOI 10.5281/zenodo.23699899, 2,062,750,524 B, publisher MD5 `c15bb5c184ac8685253dde9b1fc01388`, staged to `models/daniodecima/version_0/checkpoints/epoch-daniodecima.ckpt` (the basename must contain `epoch`). | `data/data_manifest.yaml:25-76` |
| F2 | **`--optimizer auto` picks ledidi when no GPU is reachable.** ISM needs a GPU; ledidi "runs without one". So the user's chosen optimizer is already the Mac default — and `--optimizer ledidi` pins it explicitly, overriding both the probe and `$AGENTICCRE_DEFAULT_OPTIMIZER`. | `cli/main.py` (design `--optimizer`), `cli/compute_policy.py` |
| F3 | GRCz11 FASTA (~400 MB) and GTF (18 MB) are public Ensembl URLs in the manifest; `agenticcre fetch-data -a <name>` stages them. | `data/data_manifest.yaml:154-175` |
| F4 | **Every Zebrahub discovery artifact is `source: {type: unpublished}`** — RNA master, rna-for-decima, multiome, ATAC h5ad, ATAC peaks BED, V3 peak cache (77 MB), promoter/enhancer embeddings. Each has only an `/hpc/...` `legacy_default` and "Obtain from the data owner". | `data/data_manifest.yaml:246-330` |
| F5 | README is explicit: "Census human/mouse access does not provide zebrafish discovery data", and the beta "is being qualified on Linux". | `README.md` |
| F6 | **Native macOS Danio checkpoint loading and inference are recorded as PENDING.** The validated Mac lane (2026-10-08, arm64, **Python 3.11.9**) covers base wheel + MCP smoke + MPRA-Gosai CPU only. Danio CPU inference was validated on Linux x86-64 / Python 3.11.13, with staged weights. | `docs/reference/installation-validation.md` |
| F7 | **The Danio optimization pilot is "prepared, not executed"** — an optimization-only acceptance run (notochord 16hpf, 200 bp random start, pIGLET14a scaffold), listed as a release gate. It needs `DECIMA_SRC_DIR` (source commit `4fdf4eee…`), `DECIMA_CHECKPOINT_DIR`, `AGENTICCRE_GRCZ11_FASTA`, and warns that successful CPU *inference* does not establish that CPU *optimization* finishes in time. | `docs/reference/danio-optimization-pilot.md` |
| F8 | Cross-provider routing exists only as `AgenticCREAgent(base_url=, auth_token=, small_fast_model=, role_agent_model=)` → injected as `ANTHROPIC_BASE_URL/_AUTH_TOKEN/_SMALL_FAST_MODEL` for the spawned `claude` CLI. Non-Claude models therefore require an Anthropic-compatible proxy; there is no native OpenAI/Gemini path. | `agent.py` (verify line numbers on main) |

### Audit A1 result (against `main` @ 8519f4dc) — the zebrafish ledidi path is 4 resolutions wide

Only four external resolutions exist on the whole zebrafish predict+optimize path:
`ledidi_repo` (`ledidi_tools.py:66`), `decima_checkpoint` (`decima_tools.py:867`),
`zebrafish_fasta` (`zebrafish_decima_tools.py:103/118`) and `decima_src`
(`zebrafish_decima_tools.py:651`). **Nothing on that path resolves only to an `/hpc` default.**
CUDA and SLURM are both soft: `detect_node_type()` returns `UNKNOWN` on a Mac and
`is_slurm_available()` shells `which sbatch` → False, so `ledidi_optimize` runs **in process**;
`sbatch` is never reached. MPS is not used anywhere — the 524 kb model runs on CPU cores.

**Four gaps make "fresh clone + `fetch-data`" insufficient today. Three are one-line fixes and
belong in this work, not around it:**

| G | Gap | Evidence | Fix |
|---|---|---|---|
| G1 | **`DECIMA_SRC_DIR` cannot be staged.** `decima_src` is absent from `MANIFEST_BRIDGE` (`data/paths.py:92-103`) and from the manifest entirely, yet `require_daniodecima_class()` hard-requires `<source>/lightning.py`. Without it the run raises `ModelRuntimeUnavailable` — cleanly, before the checkpoint is read. The source is public and pinned (`czbiohub-sf/DanioDecima@4fdf4eee`). | `model_runtime.py:59-117`, `model_runtime.py:65-71` | Add a manifest record + bridge entry so `fetch-data` stages it; until then, a documented `git sparse-checkout`. **This is the single thing standing between a clean Mac and a zebrafish run.** |
| G2 | **`ledidi` is undeclared.** It appears nowhere in `pyproject.toml` — not in `dependencies`, not in the `grelu` extra — and arrives only as a transitive of the optional `grelu==1.1.0`. A plain `pip install agenticcre` leaves `ledidi_edit` returning `{"error": "Ledidi package not found..."}`: a soft dead end, not a loud one. | `ledidi_tools.py:670-674`, `pyproject.toml:67` | Declare `ledidi==2.2.0` in the extra that claims to provide it. |
| G3 | **`fetch-data --tier 1` and `--tier 2` both exit 1**, because the 9 `unpublished` and 5 `external` records land in `failed` and the command raises `typer.Exit(1)`. The documented bulk entry point fails for every user. | `fetch_data.py:123-136`, `527-529` | Treat "no public source" as skipped-with-notice, not failure. |
| G4 | **The optimizer ceilings do not reach ledidi.** `AGENTICCRE_MAX_OPT_ITERS` / `_MAX_OPT_INITS` clamp ISM, gReLU, mammalian, similarity and multi-init entry points — `grep` for `_opt_cap` in `ledidi_tools.py` returns nothing. The CPU budget exists **only as prompt text the agent may ignore**. | `sdk/prompts.py:474-491`; call sites in `decima_tools.py:1648` etc. | Either clamp ledidi too, or pass `max_iter` explicitly on every call and verify it in the tool log. |

**The number that sets the whole schedule:** `sdk/compute.py` measures **102.3 s per ledidi
iteration on 8 CPU threads**. `recommend_optimizer()` on this Mac returns ledidi with
`max_iter=50` → **~85 min per optimization**, and marks the estimate extrapolated. The shipped
default is `max_iter=500` → **~14 hours per call** (`ledidi_tools.py:1198-1212`). With G4 unfixed,
nothing in the code stops the agent from taking that default. `batch_size=2` is load-bearing, not
tuning: `bs=16` dies with `RuntimeError: integer out of range` on the 524 kb context.

**Honesty caveat to carry into the write-up:** the December 2 ledidi validation "supplied a small
differentiable scorer in place of the scientific model", and native Danio checkpoint inference is
still listed as pending. **No recorded run has yet put the real DanioDecima checkpoint through
ledidi on macOS.** Each piece is validated; the composition is not. That is precisely what this
plan would establish first.

### The consequence that shapes everything

On a Mac fresh clone of main you can obtain **the zebrafish oracle** (F1) and **the genome**
(F3), but **not the zebrafish discovery data** (F4). CRE-DesignBench zebrafish prompts
("label the MHB, the pronephros and the otic vesicle at 24 hpf") are discovery-heavy: they
expect DE over the Zebrahub atlas and peaks from the ATAC/V3 cache. So laptop-only E2E splits
into two different experiments, and the plan runs both rather than blurring them:

- **E1 — optimization-only (clean-room).** Exactly what an outside reader can reproduce today:
  seeded/random start + ledidi against DanioDecima heads. This *is* the pending pilot of F7,
  so running it clears a release gate as a side effect.
- **E2 — full CRE-DesignBench prompts.** Requires staging the unpublished Zebrahub files from
  HPC onto the Mac (your own lab data — a copy, not a publication). Without them the Biologist
  degrades; with them the run is real but is *not* externally reproducible, and the write-up
  must say so.

---

## Phase 1 — Audits (running now, read-only, parallel, ~free)

- **A1 (sub-agent)** — fresh-clone truth audit against the main checkout: everything a zebrafish
  ledidi run opens, what `fetch-data` can stage today, Mac-blocking runtime deps (`decima` source
  tree, gReLU on arm64), CUDA/MPS handling, and what `probe_compute`/`recommend_optimizer` decide
  on an M-series Mac with the minutes they estimate for ism vs ledidi.
- **A2 (sub-agent)** — provider routing map on main: every place a model identity is set, whether
  `design`/`stream`/`run_bench_task.py` expose routing flags, whether `effort`/`thinking` survive a
  proxy, and the silent-fallback risks.
- **A3 (Codex CLI)** — independent docs-vs-code pass: every documented command, flag, make target
  and env var checked against the code.

## Phase 2 — Fresh clone + install + claim 1 (the demo)

Clone `main` from GitHub into an empty directory — not a copy of this worktree, because the point
is to catch anything uncommitted. Use **native arm64 Python 3.11**, the version main's own
validation matrix records for the Mac lane (F6), rather than the 3.12 venv in use here.

```
agenticcre --help
agenticcre stream                 # no prompt → type one → the UI must appear
agenticcre design --dry-run "Design an eye-specific enhancer at 24hpf"
TEST_MODE=fast python -m pytest tests/unit -q
```

Capture an asciinema recording of the `stream` session — that recording *is* the evidence for
claim 1. Every deviation from the README is fixed in the repo and re-verified from a second
clean clone.

## Phase 3 — Stage data, then measure before spending

```
agenticcre fetch-data -a daniodecima_checkpoint   # 2.06 GB, verify the pinned MD5
agenticcre fetch-data -a zebrafish_grcz11_fasta   # ~400 MB
agenticcre fetch-data -a zebrafish_grcz11_gtf
```

Then two measurements that gate everything after them, because F7 says inference success does not
imply optimization success:

1. Load the checkpoint natively on macOS and run **one** prediction — this is the pending native
   Danio check of F6. Record the device actually selected (CPU vs MPS) and the head count.
2. Time **one ledidi iteration** at `AGENTICCRE_MAX_OPT_ITERS=1`, `AGENTICCRE_MAX_OPT_INITS=1`.
   Multiply out: that number sets the per-cell budget and decides whether a provider matrix is
   hours or days. If it is unworkable on CPU, the honest fallback is HPC for E2 and
   laptop-only for claim 1 — reported, not papered over.

## Phase 4 — E1, the clean-room run

One optimization-only zebrafish design, `--optimizer ledidi`, on Claude Opus first (the known-good
orchestrator) to establish the reference trace: wall time, cost, turns, artifacts. Follow the
pilot's conditions in F7 — dedicated checkpoint tree, hashed FASTA + `.fai`, recorded device.

## Phase 5 — Gateway + provider smoke (audit A2: half of this already exists)

**Main already has a validated non-Claude path**, which I had assumed did not exist:
`scripts/validation/check_llm_provider.py`, `docs/reference/llm-provider-compatibility.md` and
`docs/validation/provider-smoke-2026-12-03.json` record `openai/gpt-5`, `openai/gpt-5.4-mini` and
`gemini/gemini-2.5-flash` each calling a real MCP tool through an Anthropic-Messages gateway on
2026-12-03. The alias style (`openai/…`, `gemini/…`) is LiteLLM's, so a locally hosted LiteLLM
proxy drops straight into the documented `AGENTICCRE_GATEWAY_URL` recipe — and that recipe is
where GPT6.3-Astra / GPT6.2-Astra / Sol / Luna / Terra get pinned to real IDs, read off
`/v1/models` and shown to you before anything is spent.

Two priors worth keeping from that record: `ollama/qwen2.5-coder:32b` and `ollama/gpt-oss:20b`
**answered without ever calling the tool** — weaker models fail by confabulating, not by erroring.
And Gemini needs `DISABLE_PROMPT_CACHING=1`, because the gateway rejected a 252-token cached
prefix against a 1,024-token minimum.

**But that validation is explicitly not what you are asking for.** It ran
`use_harness: false`, `specialists: 0`, `max_turns: 3`, `execution_profile: tool-only`, and the
doc says in terms: *"Full scientific workflows and specialist delegation require separate
validation."* Goal 2 **is** that separate validation. So Phase 5 is: reproduce the one-tool check
against the new gateway (cheap, proves the plumbing), then step up to harness-on, which has never
been run on a non-Claude model.

### The code that must change before a harness-on non-Claude run means anything

Audit A2 found the harness has no way to express a non-Claude run correctly. These are not
nice-to-haves; without them a "GPT run" is partly Claude and the run log will not say so.

| Fix | Why | Where |
|---|---|---|
| When `base_url` is set, also write `ANTHROPIC_DEFAULT_OPUS_MODEL` / `_SONNET_MODEL` / `_HAIKU_MODEL`, and mask `ANTHROPIC_API_KEY` + `CLAUDE_CODE_OAUTH_TOKEN` | **The main silent-Claude vector.** The three role agents carry the literal alias `"opus"` (`sdk_agents.py:450/785/1247`); `agent.py:582-584` rewrites it only when `use_harness=True`. A gateway that routes `opus` upstream to real Claude yields a run that looks like GPT and isn't. The SDK inherits the entire parent env (`subprocess_cli.py:819-823`), so an inherited API key makes a silent fallback *succeed*. `check_llm_provider.py:128-139` already does exactly this — the production path does not. | `agent.py:499-504` |
| Forward `effort` and `thinking` through `AgenticCREAgent.run()` | Today they are silently dropped on the `--no-ui` path, so a run pins `effort="xhigh"` in `run_config` whether or not the gateway honoured it. `--effort`/`--thinking adaptive` are Anthropic-specific; the validated non-Claude config uses `effort: null`, `thinking: disabled`. | `agent.py:988-1001` |
| Add `--base-url`, `--auth-token`, `--small-fast-model`, `--role-agent-model`, `--effort`, `--thinking` to `design` and `stream` | No CLI flag reaches any routing arg today. | `cli/main.py`, `cli/stream.py` |
| Drop the hard-coded `model or "claude-sonnet-4-5"` fallback | `agenticcre stream` with no `--model` silently runs Sonnet while every other default is Opus. | `cli/stream.py:210` |
| Pass the agent's own env to MCP servers instead of `dict(os.environ)` | Routing is not uniform across the process tree: a stale exported `ANTHROPIC_BASE_URL` reaches MCP workers while a constructor-supplied one does not. Harmless today (no LLM calls in MCP), a trap later. | `mcp/server_runner.py:56` |

Claude arms run native with the proxy env **scrubbed** (`run_matrix.py:scrub_proxy_env`) — a
leaked `ANTHROPIC_BASE_URL` silently confounds them. Also note the stale comment at
`agent.py:786-795`, which cites SDK 0.1.45 behaviour that the pinned 0.2.165 no longer has; don't
reason from it.

## Phase 6 — The matrix

Surviving providers × 2 zebrafish prompts × 1 replicate, ledidi pinned, optimizer ceilings
exported and verified present in `run_meta.json`. E1-shaped prompts for the clean-room claim;
E2 prompts only if the Zebrahub files get staged. Score with
`scripts/cre-designbench/score_bench.py`.

## Phase 7 — Write-up

Into main's existing evidence structure (`docs/validation/…` + `docs/reference/installation-validation.md`),
not a new ad-hoc document: a provider × task matrix (completed / failure class / cost / turns /
wall), the macOS install receipt, and the native Danio inference result that F6 lists as pending.
Honest framing for the paper: non-Claude providers run **through an Anthropic-compatible proxy**,
and zebrafish *discovery* is not externally reproducible until the Zebrahub artifacts are published.

---

## Risks

- **R1 — F4.** Full CRE-DesignBench zebrafish prompts are not reproducible outside the lab. Decide
  per prompt whether to stage HPC data (real but not reproducible) or stay clean-room.
- **R2 — F7.** CPU ledidi may be too slow for a multi-provider matrix. Phase 3 measures this before
  committing.
- **R3.** The harness may not survive 40+ MCP tool turns on a non-Claude model — the only recorded
  non-Claude success is a 3-turn, one-tool, harness-off check. Gated behind the cent-scale smoke in
  Phase 5. The Ollama prior says the failure mode is **confabulation, not error**: a model that
  skips the tool and answers anyway. Scoring must therefore check that the tool was actually
  called, not just that an answer came back.
- **R3b — silent Claude.** Until the `ANTHROPIC_DEFAULT_*_MODEL` + credential-masking fix lands, a
  non-Claude run can route its three role agents — which do most of the turns — back to Claude via
  the `"opus"` alias, and `run_config` will not show it. No provider comparison is trustworthy
  before that fix.
- **R4 — proxy leakage.** Scrub proxy env for every Claude arm, always.
- **R5 — F6.** macOS is not the qualified beta platform; Mac-specific failures are expected and are
  themselves findings worth recording.
