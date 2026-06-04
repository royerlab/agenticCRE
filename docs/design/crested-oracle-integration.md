# CREsted (DeepZebraFish) Oracle Integration — Design

> **STATUS: OPTIONAL · PHASE 2 · ISOLATED.**
> This work is a *post-preprint* exploration. It lives only on the `crested` branch /
> `agenticCRE-crested` worktree and is **gated off by default** (`AGENTICCRE_ENABLE_CRESTED`
> unset → zero behavioral change to `main`, no new dependencies in the default `gReLu` env,
> no agent sees the tools). `main` is expected to go through many rounds of refactoring; this
> branch is intentionally decoupled so it survives that churn and can be wired in later as one
> deliberate step. **Do not wire CREsted into any agent's tool list or flip the skill status
> until the PI explicitly graduates it.**

- **Date:** 2026-05-31
- **Branch / worktree:** `crested` / `agenticCRE-crested`
- **Author/driver:** Yang-Joon Kim (design dialogue with Claude Code)
- **Base commit:** `60d19a9` (main, post-#175)

---

## 1. Motivation

Decima (and DanioDecima) predict **gene expression** from sequence and serve as the current
"oracle" for synthetic CRE design. We want an *alternative* oracle:
[**CREsted**](https://github.com/aertslab/crested), which predicts **chromatin accessibility**
(scATAC) from sequence at nucleotide resolution.

Accessibility is one causal step upstream of expression, so CREsted may be a
*complementary* signal for designing synthetic regulatory elements — or it may diverge from
expression in informative ways. Either outcome is scientifically useful. We already have prior
evidence that **ATAC specificity ≠ Decima expression specificity** (see
`docs/design/peak-seed-analysis.md` / the `atac-peak-seeds` negative result), so a head-to-head
*sequence-model* comparison (CREsted accessibility vs Decima expression on the same sequences)
is the natural question — but it is explicitly **Phase 2**, after the predict+design path works.

### Why this is low-priority / isolated
The user's framing: useful for **Phase 2, after the preprint**. The integration must be
**isolated from `main` as much as possible** until fully ready, because `main` will be
refactored/redesigned repeatedly. The design below minimizes the coupling surface to a single
feature-flag-guarded block.

---

## 2. What CREsted / DeepZebraFish actually is (research summary)

| Aspect | Finding |
|---|---|
| Task | Predicts **cell-type-specific chromatin accessibility** from DNA sequence (peak regression), nucleotide resolution. **Not** gene expression. |
| Framework | **Keras 3.0** with **TensorFlow *or* PyTorch backend**, **Python 3.11+**. Different stack from gReLU / PyTorch-Lightning Decima → **needs its own conda env**. |
| Package | `crested` (PyPI). `crested[motif]` adds tfmodisco-lite + TOMTOM. |
| Predict API | `crested.get_model(name)` → `(model_path, output_class_names)`; `crested.utils.load_model(path)`; `crested.tl.predict(sequence, model)`. |
| Design API | `crested.tl.enhancer_design_in_silico_evolution(...)`, `crested.tl.enhancer_design_motif_insertion(...)`. |
| Interpretability | `crested.tl.contribution_scores`, `contribution_scores_specific`; `crested.tl.modisco.tfmodisco(...)` + TOMTOM. |
| Utils | `crested.utils.one_hot_encode_sequence`, `hot_encoding_to_sequence`, `fetch_sequences`, `reverse_complement`. |
| Genome | `crested.Genome(fasta, chrom.sizes)` + `crested.register_genome(...)` — needed for **coordinate-based** fetching (benchmark phase), **not** for scoring/designing a bare sequence string. |
| License | Open-source (confirm exact license at vendoring time). |

### DeepZebraFish (the checkpoint we will wrap)
From the CREsted paper ([bioRxiv 2025.04.02.646812](https://www.biorxiv.org/content/10.1101/2025.04.02.646812v1.full)):

- Peak-regression model trained on **developing zebrafish embryo scATAC-seq**.
- **20 developmental stages**, **639 cell-type × timepoint combinations** as separate output classes.
- Trained on **793,273 consensus peaks**, fine-tuned on **89,637 cell-type-timepoint-specific peaks**.
- Validation: of 54 validated enhancers, **76%** of cell-type-specific enhancers scored high &
  specifically for the correct class. Paper calls it "the first model predicting cell-type-specific
  accessibility across an entire organism."
- Fetched via `crested.get_model("DeepZebraFish")`. Peak-regression input length is **~2114 bp**
  (confirm at load time via `model.input_shape`).
- **Genome assembly (GRCz11 vs danRer11) must be confirmed at implementation time** so coordinates
  align with Decima/DanioDecima.

**No training is required** — DeepZebraFish already exists. (An earlier assumption that no
zebrafish checkpoint existed was wrong; `crested.get_model` lists `DeepZebraFish` alongside
`DeepHumanBrain`, `DeepMouseBrain1-3`, `DeepFlyBrain`, `DeepChickenBrain1/2`, Enformer/Borzoi
wrappers, etc.)

---

## 3. Design decisions (resolved in brainstorming)

| # | Decision | Choice | Rationale |
|---|---|---|---|
| D-1 | Model source | **Wrap the existing `DeepZebraFish` checkpoint** | No training needed; 639 ct×timepoint classes align with the temporal Zebrahub/DanioDecima taxonomy. |
| D-2 | Isolation level | **Built but gated** | Build the full oracle + SDK tools + dedicated MCP server + skill, register the server **behind a feature flag**, but **do not** add to any agent's tool list and keep the skill `not-yet-integrated`. |
| D-3 | First capability | **Predict + design first**, benchmark second | Phase 1 = wrap prediction + in-silico evolution design. Phase 2 = CREsted-accessibility vs Decima-expression benchmark. |
| D-4 | Env | **Separate `crested` conda env** (Keras 3 + PyTorch backend) | CUDA consistency with the rest of the stack; no Keras dep added to default `gReLu` env. |
| D-5 | 2114 bp embed helper | **Defer to Phase 2 (benchmark)** | Phase 1 predict/design operate at CREsted's native 2114 bp; embedding a short external element into a flanked window is only needed for cross-model scoring. |

---

## 4. Architecture & layout

Mirror the existing oracle layout (so graduation later is a no-op move), but make every entry
point **dormant unless `AGENTICCRE_ENABLE_CRESTED=1`**:

```
src/agenticcre/oracles/crested.py            # CREstedLoader: load / predict / design / contribution_scores
src/agenticcre/sdk/tools/crested_tools.py    # crested_predict / crested_design / crested_list_celltypes
                                             #   + CRESTED_TOOL_SCHEMAS + handle_tool_call dispatcher
src/agenticcre/mcp/crested_server.py         # dedicated MCP server (async wrappers)
src/agenticcre/skills/crested/SKILL.md       # status: not-yet-integrated (inert)
scripts/envs/create_crested.sh               # separate conda env
scripts/crested/                             # standalone CLI + eval/design scripts (+ README)
docs/design/crested-oracle-integration.md    # this doc (lives on the crested branch only)
tests/unit/test_crested_*.py                 # fast-mode mocked tests (no env / GPU needed)
```

### Existing patterns we follow (from the codebase architecture map)
- **Oracle:** no formal base class; `MammalianDecimaLoader` is the template — a lazy dataclass
  loader with `load()` (download/cache/eval) and `predict(sequences, celltypes=None, **kwargs)`.
- **Env guard:** `DecimaEnvUnavailable` + `_ensure_decima_env()` checking `CONDA_DEFAULT_ENV`.
  We mirror with `CREstedEnvUnavailable` + `_ensure_crested_env()`.
- **SDK tools:** sync functions + a `*_TOOL_SCHEMAS` list + `handle_tool_call` dispatcher; outputs
  passed through a `_json_safe()`-style normalizer.
- **MCP server:** `create_sdk_mcp_server("crested", ...)`, async `@tool(...)` wrappers that
  `await asyncio.to_thread(sync_fn, **args)`. Tool names become `mcp__crested__<tool>`.
- **Skill:** `SKILL.md` with YAML frontmatter; `status` field gates `load_skill()` (only
  `production` is returned to the agent; `not-yet-integrated` returns `""`).

### Gating mechanism (the one concession to "built but gated")
- `create_all_servers()` in `mcp/__init__.py` registers the CREsted server **only** inside
  `if os.environ.get("AGENTICCRE_ENABLE_CRESTED") == "1":`. Same guard in `mcp/server_runner.py`.
- When the flag is unset (the default everywhere, including `main`): the server is never built,
  `oracles/crested.py` and Keras are **never imported**, no agent sees the tools.
- **`oracles/__init__.py` and `sdk/tools/__init__.py` are NOT edited.** Consumers import
  `from agenticcre.oracles.crested import CREstedLoader` directly (lazy), so the default-env
  import graph is 100% untouched. The *only* shared files touched are the two flag-guarded
  registration blocks (~6 lines each) — trivial to re-apply after any `main` refactor.

---

## 5. Component interfaces

### `CREstedLoader` (oracles/crested.py)
```python
@dataclass
class CREstedLoader:
    model_name: str = "DeepZebraFish"
    device: Any = "cuda"
    backend: str = "torch"          # KERAS_BACKEND
    cache_dir: Optional[str] = None
    _model: Any = field(default=None, init=False, repr=False)
    _classes: Optional[list[str]] = field(default=None, init=False, repr=False)

    def load(self) -> Any: ...                       # _ensure_crested_env(); get_model + load_model; cache classes + seq_len
    def predict(self, sequences, celltypes=None, **kw) -> Any: ...   # crested.tl.predict; filter to requested classes
    def design(self, target_celltype, n_sequences=1, **kw) -> Any: ...  # enhancer_design_in_silico_evolution
    def contribution_scores(self, sequences, celltypes=None, **kw) -> Any: ...
```

### SDK tools (sdk/tools/crested_tools.py)
- `crested_predict(sequence, celltypes=None, model_name="DeepZebraFish") -> dict`
- `crested_design(target_celltype, n_sequences=1, n_mutations=10) -> dict` (Phase 1 method is in-silico evolution only; a `mode=` selector is deferred to Phase 2)
- `crested_list_celltypes(contains=None) -> dict` — 639 classes is large; this is the filter
  helper (analogous to `decima_filter_tasks`).
- `CRESTED_TOOL_SCHEMAS` + `handle_tool_call(name, input)`.

### MCP server (mcp/crested_server.py)
`create_crested_server()` exposing `crested_predict`, `crested_design`, `crested_list_celltypes`
as `mcp__crested__*`. **Not** added to any agent tool list.

### Skill (skills/crested/SKILL.md)
Frontmatter `status: not-yet-integrated` (returns `""` from `load_skill`). Body documents the
2114 bp window, the **accessibility ≠ expression** caveat, the 639-class taxonomy, design knobs,
and citation.

---

## 6. Phasing

### Phase 1 — predict + design (first deliverable)
1. `create_crested.sh` env (Keras 3 + torch backend, `crested[motif]`).
2. `CREstedLoader` (load/predict/design/contribution_scores) + mocked unit tests.
3. SDK tools + schemas + dispatcher + tests.
4. MCP server + flag-gated registration + tests (absent when flag unset, present when set).
5. `SKILL.md` (`not-yet-integrated`).
6. Standalone CLI in `scripts/crested/` proving predict + in-silico evolution end-to-end on a GPU
   node in the `crested` env — **no agent involvement**.

### Phase 2 — CREsted-vs-Decima benchmark
7. **Cell-type taxonomy crosswalk**: DeepZebraFish's 639 ct×timepoint classes ↔ Decima/DanioDecima
   taxonomy. (Non-trivial; the central enabling artifact of the benchmark.)
8. **2114 bp embed helper**: place a short (~200 bp) element into a flanked 2114 bp window
   (GRCz11 flanks around the insertion site; flank source is a documented knob) so the *same*
   element can be scored by both models. Requires `crested.Genome` registration.
9. **Benchmark harness**: score the same sequences (endogenous enhancers + existing MHB/tissue
   candidates) with CREsted-accessibility and Decima-expression; report correlation / specificity
   / agreement.
10. Results writeup (stays on this branch unless promoted).

---

## 7. Key interface decisions / open knobs

- **Input length mismatch.** DeepZebraFish peak-regression input ≈ **2114 bp**; synthetic design
  slots are short (~200 bp) inside a construct. Phase 1 operates natively at 2114 bp; Phase 2 adds
  the embed helper for cross-model comparison.
- **Construct framing differs from Decima** (insertion-site + FP cargo). CREsted scores the
  *regulatory window only*. The benchmark scores the **element**, not the full construct — stated
  explicitly so results aren't misread.
- **Genome assembly** (GRCz11 vs danRer11) confirmed at implementation time.
- **Keras backend.** Default `torch` for CUDA consistency; `tensorflow` is the documented
  fallback if torch-backend ops misbehave on this HPC.

---

## 8. Testing & isolation guarantees

**Testing.** `TEST_MODE=fast` mocks the Keras model entirely (no `crested` env, no GPU) so the
fast suite stays green without new deps. A `full`/GPU smoke test loads DeepZebraFish for real.
Add an explicit test asserting the CREsted MCP server is **absent** from `create_all_servers()`
when `AGENTICCRE_ENABLE_CRESTED` is unset.

**Isolation guarantees.**
1. Flag-off by default → server never built, Keras never imported.
2. No agent tool-list edits.
3. Skill inert via `status: not-yet-integrated`.
4. `oracles/__init__.py` / `sdk/tools/__init__.py` untouched → default-env import graph unchanged.
5. No new deps in the default `gReLu` env (separate `crested` env).
6. Separate worktree/branch; only ~6-line flag-guarded blocks touch shared `mcp/` files.

---

## 9. Sorted commit plan

Bottom-up so each commit leaves the repo green and isolation intact. Conventional-commit style;
`crested` scope throughout. Each commit is independently reviewable.

| # | Commit | Contents | Notes |
|---|---|---|---|
| C1 | `docs(crested): DeepZebraFish oracle integration design + isolation banner` | This doc; `scripts/crested/README.md` (OPTIONAL/Phase-2/isolated banner + how to enable the flag); a short "CREsted (optional, gated)" note appended to the worktree's `CLAUDE.md`. | Establishes the isolation contract before any code. |
| C2 | `chore(crested): add separate conda env script` | `scripts/envs/create_crested.sh` (Python 3.11+, Keras 3 + `KERAS_BACKEND=torch`, `crested[motif]`, gReLU-style `LD_LIBRARY_PATH` fix); `docs/envs/crested.md` note. | Env first so later code is smoke-testable. No repo deps change. |
| C3 | `feat(crested): CREstedLoader oracle module` | `oracles/crested.py` (`CREstedLoader`, `CREstedEnvUnavailable`, `_ensure_crested_env`); `tests/unit/test_crested_loader.py` (mocked Keras). | **No edit** to `oracles/__init__.py` (keep import graph clean). |
| C4 | `feat(crested): SDK tools (predict/design/list_celltypes)` | `sdk/tools/crested_tools.py` + `CRESTED_TOOL_SCHEMAS` + `handle_tool_call`; `tests/unit/test_crested_tools.py`. | **No edit** to `sdk/tools/__init__.py`. |
| C5 | `feat(crested): flag-gated MCP server` | `mcp/crested_server.py`; flag-guarded registration in `mcp/__init__.py` + `mcp/server_runner.py`; test asserting absent-when-unset / present-when-`AGENTICCRE_ENABLE_CRESTED=1`. | The **only** shared-file edits in the whole effort. |
| C6 | `feat(crested): inert skill doc` | `skills/crested/SKILL.md` (`status: not-yet-integrated`). | No agent wiring. |
| C7 | `feat(crested): standalone predict+design CLI` | `scripts/crested/crested_cli.py` + SLURM submit script; runs predict + `enhancer_design_in_silico_evolution` end-to-end in the `crested` env. | **End of Phase 1.** Demonstrable without the agent. |
| C8 | `feat(crested): celltype taxonomy crosswalk` | DeepZebraFish 639-class ↔ Decima taxonomy mapping + tests. | Start of Phase 2. |
| C9 | `feat(crested): 2114bp embed helper + genome registration` | flank-embedding util; `crested.Genome` registration for GRCz11. | |
| C10 | `feat(crested): CREsted-vs-Decima benchmark harness` | scoring harness + eval script over shared sequences. | |
| C11 | `docs(crested): benchmark results` | results writeup. | Promote to `main` only if/when graduated. |

**Graduation (out of scope here, documented for later):** flip skill `status` → `production`,
add `mcp__crested__*` to the `ai-ml-scientist` (and optionally read-only `biologist`) tool lists
in `sdk_agents.py`, and update root `CLAUDE.md`. One small, deliberate PR — done only after the
benchmark validates the oracle and after `main`'s refactoring settles.

---

## 9b. Optional future feature — accessibility→expression cascade (opt-in only)

> **Status: IDEA / OPTIONAL. Not to be built into the main Agent by default.** Captured here so it
> isn't lost; implement only if a user explicitly opts in.

**Framing (validated with the user):** treat CREsted **chromatin accessibility** as a *precedent for*
expression. Use CREsted to design/optimize the best cell-type-*specific* accessible 2114 bp element
(via the `simple_gap`/`log_gap` objectives), then hand that element to an **expression oracle**
(DanioDecima, or others) to predict the gene/reporter **expression** it would drive — by building a
synthetic construct (element → reporter e.g. BFP → inserted at a chosen locus/insertion site, with the
genomic flanks needed to fill the expression model's window) and reading out per-cell-type expression.

**Why a cascade, not a swap:** the two models answer different questions and take different inputs —
CREsted scores a 2 kb local window for accessibility; DanioDecima predicts a gene's expression from a
~500 kb context around a TSS. So the element must be *embedded into a construct at a locus*, not passed
as a bare sequence. Accessibility is necessary-but-not-sufficient for expression (cf. the
ATAC≠expression specificity result), so this is a *cross-model filter/validation*, not ground truth.

**What it would require (all already-planned Phase-2 pieces + orchestration):**
- the 2114 bp → construct embed helper (insertion site + reporter cargo + flanks) — §6/C9;
- the DeepZebraFish-639 ↔ DanioDecima celltype crosswalk — §6/C8;
- a thin "cascade" step: `crested_design(objective=...)` → embed → `decima_predict(...)` → ranked report.

**Where it would live (if graduated):** an *optional* mode on the ai-ml-scientist agent — e.g. a
"design with CREsted accessibility, then score expression with DanioDecima" strategy the user can
request — gated behind the same `AGENTICCRE_ENABLE_CRESTED` flag and only after the §6 benchmark shows
the two oracles agree usefully. **Deliberately left out of the default Agent** to keep `main` lean.

---

## 10. References
- CREsted repo: https://github.com/aertslab/crested
- CREsted docs / tutorials: https://crested.readthedocs.io/en/stable/tutorials/index.html
- `crested.get_model` API (model list incl. `DeepZebraFish`): https://crested.readthedocs.io/en/stable/api/_autosummary/crested.get_model.html
- CREsted paper: https://www.biorxiv.org/content/10.1101/2025.04.02.646812v1.full
- Prior related negative result (ATAC ≠ expression specificity): `docs/design/peak-seed-analysis.md`
