# Mammalian (human + mouse) — caveats and known limitations

Status: v1 as of 2026-05-28 (after PRs #150–#164).

This document exists because the mammalian path looks like a lot of new code,
but most of it is **thin wrappers around external libraries and APIs**, not
reimplementations. Read this before assuming anything about behavior — there
are a handful of asymmetries between organisms and a couple of known-incomplete
pieces that the agent's prompt already mentions but that aren't obvious from
the tool signatures.

---

## 1. What is wrapped (and therefore NOT reinvented)

| Capability | Wrapper module | Underlying library / API |
|---|---|---|
| Borzoi human (hg38) | `src/agenticcre/tools/grelu_tools.py` + SDK wrapper | [`gReLU`](https://github.com/Genentech/gReLU) → `Genentech/borzoi-model` on HF Hub |
| Borzoi mouse (mm10) | same | same, `mouse_rep0.ckpt` |
| ATAC-CATlas (human) | same | `Genentech/human-atac-catlas-model` |
| MPRA-Gosai (human) | same | `Genentech/human-mpra-gosai-2024-model` |
| Decima human (prediction only) | `src/agenticcre/oracles/mammalian_decima.py` | [`Genentech/decima-model`](https://huggingface.co/Genentech/decima-model) on HF Hub, loaded via gReLU's native checkpoint recipe |
| Cell-type / tissue discovery | `src/agenticcre/data/mammalian_atlases.py` + `sdk/tools/census_tools.py` | [`cellxgene-census`](https://github.com/chanzuckerberg/cellxgene-census) (CZ CELLxGENE Census, LTS `2025-11-08`) |
| Differential expression (markers) | `sdk/tools/census_tools.py` | `census_de_genes` — wraps a Wilcoxon top-N markers call on Census |
| Expression validation | `sdk/tools/census_tools.py` | `census_validate_expression` — mean/var for gene lists from Census |
| Known CREs — candidate regulatory elements | `src/agenticcre/annotations/encode_screen.py` | [ENCODE SCREEN v13](https://screen-v13.api.wenglab.org) REST API (cCRE registry) with fallback to ENCODE project API |
| Known CREs — curated regulatory elements | `src/agenticcre/annotations/ncbi_rfe.py` | NCBI E-utilities (`esearch gene` → `efetch nuccore` → parse `regulatory` features in GenBank) |
| Gene → genomic window resolution | `src/agenticcre/annotations/gene_coords.py` | Internal helper that hits Ensembl REST for gene coordinates (shared by ENCODE and NCBI lookups) |
| Construct registry (FPs + insertion sites) | `src/agenticcre/construct/registry.py` | YAML/FASTA-driven; species/assembly are first-class fields |

**Bottom line**: you ARE using gReLU + Census + ENCODE + NCBI. The
`mammalian_*` tools are a thin orchestration layer over them.

---

## 2. Preferred tool surface

Use **`mammalian_*`** wrappers — not the raw `grelu_*` / `census_*` /
annotation tools — for any human or mouse work.

| `mammalian_*` tool | Wraps |
|---|---|
| `mammalian_predict(model=..., organism=..., ...)` | Routes to `grelu_predict` (borzoi/catlas/mpra-gosai) or `MammalianDecimaLoader.predict` (decima) |
| `mammalian_optimize(model=..., organism=..., ...)` | Routes to `grelu_optimize` with mammalian construct metadata |
| `mammalian_list_celltypes(model=..., organism=..., ...)` | `model="census"` → `census_browse`; else `grelu_list_celltypes` |
| `mammalian_known_cres(gene_symbol=..., species=..., ...)` | Dispatches to `encode_screen.fetch_encode_ccres` + `ncbi_rfe.fetch_refseq_functional_elements` |

The raw `grelu_*` / `census_*` tools still exist and still work; the wrappers
are preferred because (a) they handle the organism-string asymmetry (§7),
(b) they unify discovery + annotation + prediction + optimization under one
naming pattern, and (c) the agent's system prompt instructs every role-based
agent to reach for them first.

---

## 3. Model availability matrix

|              | borzoi | catlas | mpra-gosai | decima |
|--------------|:------:|:------:|:----------:|:------:|
| **human**    | ✓ (predict + optimize) | ✓ | ✓ | ✓ (predict only, separate env — §4) |
| **mouse**    | ✓ (predict + optimize) | ✗ | ✗ | ✗ |
| **zebrafish**| ✗ (use Decima)        | ✗ | ✗ | use the zebrafish/DanioCell Decima checkpoints — separate path |

The tool layer **rejects** `mouse + catlas`, `mouse + mpra-gosai`, and
`mouse + decima` combinations. Don't paper over this in user-facing UI — say
"not supported in v1" and offer the borzoi-mouse ATAC/CAGE tracks as the
nearest substitute (the agent's system prompt already does this).

---

## 4. Decima human requires a separate conda env

The default `gReLu` env pins gReLU ≤ 1.0.10, which breaks loading from the
HuggingFace zoo (the path used by `Genentech/decima-model`). A second env,
**`gReLu-decima-hf`**, has gReLU unpinned + `huggingface_hub ≥ 0.23`.

- Borzoi / ATAC-CATlas / MPRA-Gosai run fine in the default `gReLu` env.
- `mammalian_predict(model="decima", organism="human", ...)` no longer requires
  you to be *in* `gReLu-decima-hf`. It bridges: the forward pass runs in a
  subprocess under that env via `conda run`, so the tool works when called from
  the `gReLu`-hosted MCP server. If `decima` is importable in the current
  interpreter it runs in-process instead. `MammalianDecimaLoader.load()` still
  raises `DecimaEnvUnavailable` — that IS the in-process path — but `predict()`
  and `list_celltypes()` route through the bridge.
- Decima's 201 cell-type labels are its **own** vocabulary, not Census/CL.
  Neither `cardiomyocyte` nor `cardiac muscle cell` exists in it. Browse the real
  labels with `mammalian_list_celltypes(model="decima")` before passing
  `celltypes=`.
- See [`docs/envs/grelu-decima-hf.md`](../envs/grelu-decima-hf.md) for the
  recipe and activation steps.
- Decima for **mouse** is unavailable in v1 (the public `Genentech/decima-model`
  is human-only).

---

## 5. Borzoi 524 kb context — flank synthesis is incomplete

Borzoi expects a **524 kb input window**. The mammalian wrapper:

- Knows about the `AAVS1_human` (chr19, hg38) and `Rosa26_mouse`
  (chr6, mm10) safe-harbor insertion sites in the construct registry.
- Emits construct metadata describing what the flanks *should* be.
- **Does NOT yet automatically synthesize the real 524 kb genomic flanks**
  around the 200 bp designed element.

What this means in practice:

- `mammalian_predict(model="borzoi", ...)` and `mammalian_optimize(model="borzoi", ...)`
  currently run against random/uncontrolled full-context sequences for the
  flanking regions.
- Treat Borzoi-based mammalian designs as **pipeline candidates**, not
  publication-ready outputs, until real AAVS1 / Rosa26 flanks are wired in.
- This caveat is already in the agent's system prompt (`sdk/prompts.py` in
  both HUMAN_CONTEXT and MOUSE_CONTEXT), so the agent will not over-claim,
  but downstream consumers (wet lab, paper figures) should be aware.

`catlas` (~1 kb) and `mpra-gosai` (200 bp) operate directly on the designed
element and are **not affected** by this caveat.

---

## 6. Cell-type nomenclature — free-form Census labels

We chose free-form Census labels (e.g., `"cardiomyocyte"`, `"hepatocyte"`)
as the canonical identifier rather than Cell Ontology IDs (`CL:0000746`).
This mirrors the zebrafish convention and keeps the agent's UX consistent
across organisms.

Implications:

- Ambiguous labels (e.g., `"neuron"` matches dozens of Census cell types)
  must be disambiguated via `mammalian_list_celltypes(model="census",
  contains="neuron", ...)`. The biologist agent is instructed to ask the
  orchestrator via `AskUserQuestion` rather than guess.
- If you ever need to cross-reference to ENCODE biosamples or other
  CL-indexed resources, you'll need to add an ontology mapping layer.
  Out of scope for v1.

---

## 7. Organism-string asymmetry (handled, but worth knowing)

Three layers use different organism strings:

| Layer | Human | Mouse |
|---|---|---|
| `gReLU` tool layer | `"human"` | `"mouse"` |
| CZ CELLxGENE Census | `"homo_sapiens"` | `"mus_musculus"` |
| Construct registry / YAML | `"human"` | `"mouse"` |

`src/agenticcre/data/mammalian_atlases.py` owns the translation — callers
of `mammalian_*` tools always pass `"human"` or `"mouse"` and never see the
discrepancy.

Census version is pinned to LTS `2025-11-08`; override via
`AGENTICCRE_CENSUS_VERSION`.

---

## 8. External CRE annotation — what's covered and what isn't

`mammalian_known_cres` queries **two** sources:

1. **ENCODE SCREEN cCREs** (≈ 1M human, ≈ 340 K mouse candidate regulatory
   elements). Provides distance-to-TSS + biosample-specific activity class
   (PLS / pELS / dELS / CTCF-only).
2. **NCBI RefSeq Functional Elements** — manually curated regulatory regions
   tied to RefSeq gene records.

Sources **NOT** included in v1 (explicit decision):

- **ENCODE-rE2G** enhancer→gene predictions (cell-type-specific probabilistic
  links). Higher predictive value but coverage limited to ENCODE-profiled
  biosamples. Defer to v2 if needed.
- **UCSC GeneHancer / FANTOM5 CAGE-defined enhancers.** Broader coverage,
  lower per-locus confidence.
- **JASPAR / HOCOMOCO / Vierstra motif scans on the candidate** — these are
  separate from "known CREs" and live in the analysis server
  (`jaspar_scan`, motif validation tools).

---

## 9. Test coverage and integration smoke tests

| Mode | Behavior |
|---|---|
| `TEST_MODE=fast` (default) | All `tests/unit/mammalian/` runs with mocked HTTP (ENCODE / NCBI / Ensembl) + mocked `grelu_*` + mocked `census_*`. No GPU, no network. |
| `TEST_MODE=standard` | Same as fast (Decima still skipped). |
| `TEST_MODE=full` | Enables `tests/integration/test_mammalian_decima_smoke.py`. Decima checks require the `gReLu-decima-hf` env to exist (reached via the subprocess bridge), not to be the active env. |

Unit tests under `tests/unit/mammalian/`:
`test_phase1_imports.py`, `test_encode_screen.py`, `test_ncbi_rfe.py`,
`test_gene_coords.py`, `test_known_cres.py`, `test_mammalian_atlases.py`,
`test_mammalian_tools.py`, `test_mammalian_decima_loader.py`,
`test_mammalian_server.py`, `test_mammalian_skill_docs.py`.

Fixtures: `tests/fixtures/mammalian/encode_screen_sox2.json`,
`tests/fixtures/mammalian/ncbi_rfe_sox2.gb`.

---

## 10. Where to look in the code

| If you want to… | Read this |
|---|---|
| Add a new gReLU model | `src/agenticcre/tools/grelu_tools.py` (registry near the top) |
| Change Decima-human loading behavior | `src/agenticcre/oracles/mammalian_decima.py` |
| Add an ENCODE/NCBI alternative annotation source | `src/agenticcre/annotations/__init__.py` + a new sibling module |
| Add a new human/mouse insertion site | `configs/constructs.yaml` (set `species:` and `assembly:`) |
| Tweak how mammalian tools route by `model=` | `src/agenticcre/sdk/tools/mammalian_tools.py` |
| Add a mammalian MCP tool | `src/agenticcre/mcp/mammalian_server.py` + register in `mcp/__init__.py` |
| Adjust how the agent picks tools per organism | `src/agenticcre/sdk/prompts.py` HUMAN_CONTEXT / MOUSE_CONTEXT blocks and `src/agenticcre/sdk_agents.py` |
| Reference docs | `docs/reference/grelu-doc.md`, `docs/reference/census-doc.md`, `docs/envs/grelu-decima-hf.md` |

---

## 11. Outstanding follow-ups (v2 candidates)

These are explicitly out of scope for v1 but worth tracking:

- **Synthesize real 524 kb AAVS1 / Rosa26 flanks** for Borzoi inputs (§5).
- **Decima mouse**: would require either a community checkpoint or fine-tuning. No Genentech-released mouse Decima as of writing.
- **ENCODE-rE2G** integration for cell-type-specific enhancer→gene links.
- **Cell Ontology IDs** as an alternative identifier layer (§6) — only if a downstream consumer needs it.
- **Decima env unification** — eliminating the separate `gReLu-decima-hf` env will require gReLU upstream to support the HF Decima checkpoint without breaking the existing pinned-version users (§4).
