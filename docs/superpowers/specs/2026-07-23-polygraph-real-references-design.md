# Polygraph Real-Reference OOD — Design Spec

- **Date:** 2026-07-23
- **Status:** Approved (brainstorm) → ready for implementation plan
- **Branch:** `feat/polygraph-real-references` (based on `fix/polygraph-fail-closed` / PR #228)
- **Related:** REC-001 (audit), PR #228 (fail-closed foundation), `polygraph_failclose_rec001` memory, `docs/archive/design/polygraph-ood-analysis.md`

## 1. Background & problem

The audit (REC-001) found `polygraph_score` silently fabricated an **unseeded random reference** when its `.pkl` assets were missing, returning a normal-looking `~0.92` naturalness. PR #228 stopped the fabrication (fail-closed) and cut the comp-biologist role over to `quick_ood_score`. This spec restores a *real* naturalness signal and hardens the OOD subsystem.

Recon (2026-07-23) established the load-bearing fact: **there are two OOD engines using the same k-mer method.**

| | Legacy `sdk/tools/polygraph_tools.py` | New `agenticcre/polygraph/` |
|---|---|---|
| Method | k-mer freq (4096-dim), Euclidean kNN | **same** |
| Reference | precomputed `.pkl` (never built) | live from committed TSVs |
| Status | `.pkl` + build script **never existed**; holds `_generate_synthetic_reference` (contamination root) | works today; backs `quick_ood_score` |

The k-mer embedding itself comes from the **third-party `polygraph` PyPI package** (`import polygraph.sequence as pgseq`; used at `scoring.py:37/90`, `analysis.py:83`), not an agenticcre-owned module.

## 2. Decisions (from brainstorm)

1. **Scope:** give `polygraph_score` a real reference + validate the OOD signal + remediate the 4 contaminated artifacts. Keep *both* tools.
2. **What "naturalness" means:** biological resemblance → a **Natural CRE catalog**. The catalog has **two classes**, mapped from the Zebrahub `peak_type` column (values `{promoter, intergenic, intronic, exonic}`): **`promoter`** ← `peak_type=promoter`, **`distal_enhancer`** ← `peak_type=intergenic`. There is **no `proximal_enhancer`** value in the annotation, so proximal-promoter regions live in the `promoter` class; `intronic`/`exonic` peaks are **excluded** (candidate future extension via `distance_to_tss`).
3. **Engine:** **unify on the new `agenticcre.polygraph` engine**; retire the legacy `.pkl`/synthetic scoring path. Differentiate the two tools by **reference**, not method.
4. **Enhancer reference:** rebuild from the full Zebrahub-Multiome peak catalog (`all_peaks_annotated.csv`), **distal-enriched by construction** (intergenic peaks vastly outnumber promoter peaks, so preserving natural class proportions yields a distal-dominant catalog).
5. **Window length:** **200 bp centered on the peak center** (`(start+end)//2`; the CSV has no summit column, and this matches the archived `build_reference_set.py`). Matched to the current 200 bp design length — a mismatch would make every design look artificially OOD (k-mer distance is only valid at equal length).
6. **`quick_ood_score` reference:** move off `zebrafish_atac` → the **Decima training-window** distribution, registry key **`decima_fullwindow`** (chosen now; `decima_systematic` is not selected). This makes the two tools complementary.

**Resulting split:**
- `polygraph_score` → **Natural CRE catalog** (`zebrafish_cre_catalog`) → *"does this resemble real regulatory DNA?"*
- `quick_ood_score` → **Decima training windows** (`decima_fullwindow`) → *"is this inside the manifold Decima was trained on?"* (catches oracle extrapolation).

## 3. Goals / non-goals

**Goals**
- `polygraph_score` returns a real, reproducible naturalness score against the Natural CRE catalog, via the unified engine, **preserving its existing MCP return contract** (see §4.3).
- `quick_ood_score` scores against the `decima_fullwindow` reference.
- The legacy `.pkl` load + `_generate_synthetic_reference` are removed from the `polygraph_score` path (contamination root gone).
- The OOD signal is *empirically validated* to discriminate real, in-distribution sequences from adversarial/degenerate ones (AUROC), per tool.
- The 4 committed contaminated artifacts are remediated (repo hygiene).

**Non-goals (explicitly deferred)**
- Moving designs to 1000 bp (a design-pipeline change; separate initiative).
- Per-celltype / timepoint-matched references (documented limitation).
- GPU embeddings (DNABERT / Nucleotide Transformer).
- Mammalian (human/mouse) OOD references.
- Hard QC gating on naturalness — it stays **advisory** (`qc.py` weight 0.15).
- A "nearest natural class" report field in scoring output (class labels are kept in the reference **metadata** for provenance/validation only; no consumer needs per-query class, so we don't add it to the engine).
- Refactoring `compare_naturalness` onto the engine (kept as-is; see §4.3).

## 4. Design

### Workstream 1 — real reference + engine unification (§4.1–4.4)

### 4.1 Reference sets

**Natural CRE catalog** (new, for `polygraph_score`, registry key `zebrafish_cre_catalog`):
- Source: full Zebrahub-Multiome `all_peaks_annotated.csv` (path via `agenticcre.data.paths`).
- Class map: `peak_type=promoter → promoter`, `peak_type=intergenic → distal_enhancer`; `intronic`/`exonic` excluded.
- Window: **200 bp centered on peak center** (`(start+end)//2 ± 100`); valid ACGT / no-N; chroms 1–25.
- Sampling: chromosome-stratified, seed 42, **~5,000 total**, **preserving natural class proportions** (distal-dominant → distal-enriched), with a **minimum promoter floor** (e.g. ≥20%) so the promoter class isn't swamped. (N≈5k saturates k-mer OOD per the Apr-2026 validation in `docs/archive/design/polygraph-ood-analysis.md`.)
- **Reserve a held-out split** (10%, seed 42) NOT written into the reference TSV, emitted separately for §4.5 validation positives.
- TSV stays the engine's **2-column** format (`Sequence`, `Group`) so `reference.py::load_reference_sequences` is unchanged; the **class label + held-out flag** live in the sibling `_metadata.csv` keyed by row index.
- Registered in `agenticcre/polygraph/reference.py::REFERENCE_SETS`.

**Decima training-window reference** (existing, re-assigned to `quick_ood_score`): registry key **`decima_fullwindow`** (already registered, `reference.py:32`; TSV committed).

### 4.2 Build script

- New `scripts/build_cre_catalog_reference.py` (adapt archived `_archive/scripts-2026-05/polygraph/build_reference_set.py`, whose `extract_central_sequence()` already takes the central 200 bp of the peak region): reads the Zebrahub peak CSV + GRCz11 genome, applies the §4.1 class map + peak-center window + stratified sample + held-out split, and emits:
  - `data/references/zebrafish_cre_catalog_reference.tsv` (2-col)
  - `data/references/zebrafish_cre_catalog_reference_metadata.csv` (row-indexed: `peak_id, chrom, start, end, class, heldout`)
- Commit the small TSV + metadata (~5k × 200 bp). Document the regen command; note the **HPC-absolute source paths** (portability caveat for public release — same limitation as existing reference builds). Embeddings are computed **live and cached** by the engine (no `.pkl`).

### 4.3 Engine unification & interfaces

- **Reuse the existing engine k-mer embedding** — `polygraph.sequence.kmer_frequencies` (third-party `polygraph` package) — for the `polygraph_score` scoring path; do **not** resurrect the legacy `.pkl` embeddings.
- **`polygraph_score` becomes a thin adapter** to the engine with default `reference_set=zebrafish_cre_catalog`. PR #228's fail-closed behavior is preserved (missing asset → error dict, never fabricate).
- **BLOCKER-fix — return contract.** Three live consumers read the legacy shape `output["scores"][0]["naturalness"]` (`agent.py:1152-1154`, `client.py:1216-1219`, `cli/orchestrator.py:348-350`; plus the `naturalness` field in `synthesis_server.py:235`). The engine returns `{"per_sequence":[{"ood_percentile","kmer_knn_distance",...}], "summary":...}` — no `scores`/`naturalness`. The adapter **maps engine output back onto the legacy contract** so consumers stay untouched:
  - `naturalness := 1 − ood_percentile/100` (higher = more natural)
  - `synthetic_distance := kmer_knn_distance`; carry `nearest_ref_distance`
  - populate `scores[]`, `mean_naturalness`, `reference_available=True`, `simulated_reference=False`
  - Document this transform in code + spec so the QC-weight-0.15 path and `DesignResult.scores["naturalness"]` stay meaningful.
- **BLOCKER-fix — MCP schema.** `analysis_server.py` (~lines 409-413) constrains `polygraph_score`'s `reference_set` to enum `['zebrafish_promoters','zebrafish_enhancers']` default `'zebrafish_promoters'`. Update the enum to `['zebrafish_cre_catalog']`, default `'zebrafish_cre_catalog'`, and refresh the description. The retired `zebrafish_promoters`/`zebrafish_enhancers` names are **removed** (not aliased).
- **Remove** from `polygraph_tools.py`: `_generate_synthetic_reference` and the `.pkl` `load_reference_embeddings` path (only reachable from `polygraph_score`). **Keep** `compute_sequence_embedding`/`_compute_kmer_embedding` as the private helper for `compare_naturalness` (below), so the `POLYGRAPH_TOOL_FUNCTIONS` dispatcher entry and `hooks.py` risk list stay valid.
- **`compare_naturalness` is kept as-is (out of scope):** it takes caller-supplied `designed_sequences` + `reference_sequences` with no fabrication (`polygraph_tools.py:387`), so it is safe. It keeps using the local `compute_sequence_embedding` helper; we do **not** refactor it onto the engine in this work.

### 4.4 Role prompts

- Re-promote `polygraph_score` (PR #228 demoted it to "opt-in comparison" because it was broken). Comp-biologist **Step 4** runs **both**: `quick_ood_score` (oracle-extrapolation guard) **and** `polygraph_score` (biological-realism check); report both signals. Update `sdk_agents.py` + legacy `prompts.py`/`agent_definitions.py` wording consistently.

### 4.5 Validation (workstream 2)

1. **Determinism fix (prerequisite).** `scoring.py:95` creates one `RandomState(42)`, consumed for null-distribution sampling (`:96`, before the per-sequence loop) **and then re-consumed inside the loop** for edit-distance sampling (`:145`). `ood_percentile` is therefore *deterministic* (drawn once); the corrupted metric is **`edit_distance_to_nearest`** (order- and set-dependent, only when the optional `editdistance` import succeeds). Fix: independent, per-call-seeded RNGs. This is in the **shared engine**, so it affects both tools once unified; determinism unit tests cover both.
2. **Unit tests** (none exist today): identical-to-reference → `ood_percentile ≈ 0`; random → high; `edit_distance_to_nearest` determinism (same set, any order → same output); fail-closed on missing reference.
3. **Discrimination experiment — per tool, tool-appropriate positives:**
   - **`polygraph_score` (CRE catalog):** positives = the **held-out CRE split** from §4.1 (excluded from the reference; seed 42); negatives = degenerate generators.
   - **`quick_ood_score` (`decima_fullwindow`):** positives = **held-out Decima training-window samples** (fresh draw from the training-window distribution, seed 42, excluded from the loaded reference); negatives = the same degenerate generators.
   - **Degenerate negatives (shared, params fixed in the plan):** GC-matched random, dinucleotide-shuffled real sequences, motif-scrambled, homopolymer runs — equal N to positives.
   - **Query-of-interest (reported, not labeled):** a pinned set of real ISM/AutoDesign outputs (exact artifact path pinned in the implementation plan) — report their score distribution against each reference.
   - **Metric:** AUROC of `ood_percentile` (and `kmer_knn_distance`) separating positives from negatives, per tool. Fix counts + seeds in the plan for reproducibility.
   - Output: a short validation report + figure (`figure-style:figure-style`) under `analysis/polygraph-validation/`.
4. **Advisory only** — report a suggested cutoff from the AUROC curve; do not hard-gate. `qc.py` weight/caveat unchanged.

### 4.6 Remediation (workstream 3) — 4 files, manuscript confirmed unaffected

- **Raw logs** `examples/mhb_16hpf_demo_run/session_.../reasoning_grading.csv` and `.../comp-biologist_reasoning_review.md`: `git rm --cached` (copies remain on HPC) + **close the `.gitignore` gap** (`examples/**/reasoning_grading.csv`, `**/*_reasoning_review.md`, `**/transcript.md`, and `analysis/**` equivalents).
- **Browsable HTML traces** `analysis/notochord-16hpf/reasoning_trace.html`, `examples/mhb_16hpf_demo_run/run2_full_pipeline_trace.html`: **annotate in place** (README caveat + inline banner: naturalness values came from the pre-fix synthetic fallback and are invalid). **Do not regenerate.**
- Scope = these 4 files. The broader pre-hygiene bundle-slim remains a separate pre-existing TODO.

## 5. Testing strategy

- Run the **full non-e2e suite** (`pytest tests/ -m "not e2e and not slow"`), not a targeted subset — a targeted subset is exactly what let `test_reasoning.py::test_risk_classification_coverage` slip past PR #228's local checks.
- New/updated tests: reference-build smoke test; OOD determinism + discrimination unit tests; update `test_phase2_tools.py` (PR #228 made it assert fail-closed for the missing legacy `.pkl`; it now asserts real scores against the catalog and the mapped return contract); risk-classification/allowlist coverage stays green.
- flake8 `--max-line-length 120` clean before every push.

## 6. Rollout & milestones (small, digestible commits)

Builds on PR #228. Land #228 first, then rebase this onto `main`. Each milestone = its own commit:

1. **Spec** (this doc).
2. **Reference build:** `build_cre_catalog_reference.py` + committed catalog TSV/metadata (with held-out split); register `zebrafish_cre_catalog` in `reference.py`.
3. **quick_ood reference switch + determinism fix + OOD unit tests.** Switch the default to `decima_fullwindow` at **every** site (grep-verified): `scoring.py` default, `analysis_server.py` MCP schema default + description (~:491/:529), `registry.py:297`, and docstrings in `__init__.py`/`analysis.py`. Fix the shared-RNG determinism bug; add the §4.5.2 unit tests.
4. **polygraph_score → engine adapter:** route to the engine with the §4.3 **return-contract mapping**; update the **MCP schema enum/default**; remove the `.pkl`/synthetic internals; update `test_phase2_tools.py`.
5. **Role prompts:** re-promote `polygraph_score`; Step-4 runs both tools.
6. **Validation experiment:** per-tool discrimination AUROC + report/figure (validates the `decima_fullwindow` + catalog choices discriminate; flags if inadequate).
7. **Remediation:** rm raw logs + `.gitignore`; annotate the 2 HTML traces.
8. **Full-suite green + PR.**

## 7. Risks & open items

- **Determinism bug** is in the shared `scoring.py` engine; its symptom is scoped to `edit_distance_to_nearest`. Fix it *before* the validation experiment (M3 before M6) or edit-distance results are order-dependent.
- **k-mer captures composition, not grammar** (acknowledged limitation; ties to `mhb_grammar_score_decoupling`). Naturalness stays advisory.
- **Return-contract mapping** (`naturalness := 1 − ood_percentile/100`) is a semantic bridge, not a like-for-like metric — document it so downstream readers know the number's provenance.
- **Reference portability:** build sources are HPC-absolute paths; committed TSVs are the portable artifact, regen is HPC-only (documented, matches existing reference builds).
- **Public-repo hygiene:** the new catalog TSV is small and durable → committed; no raw logs added.
- **Stacking:** this branch is based on `fix/polygraph-fail-closed`; if #228 changes during review, rebase.
