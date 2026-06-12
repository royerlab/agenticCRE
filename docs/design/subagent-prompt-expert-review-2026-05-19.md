# Expert review of role-based subagent prompts and SKILL instructions

**Date:** 2026-05-19  
**Reviewer mode:** role-specific expert review

- Biologist prompt reviewed as a seasoned developmental / regulatory biologist.
- AI/ML scientist prompt reviewed as a senior ML research scientist for sequence-to-function modeling and optimization.
- Comp-biologist prompt reviewed as a staff computational biologist specializing in single-cell genomics, motif analysis, and regulatory genomics.

**Reviewed commit:** `origin/main` = `c475e4e`  
**Reviewed files:**

- `src/agenticcre/sdk_agents.py` — active subagent system prompts and tool lists
- `src/agenticcre/skills/{biologist,ai-ml-scientist,comp-biologist,model-selection}/SKILL.md` — runtime role SKILL scaffolds
- `docs/design/skill-drafts/{biologist,ai-ml-scientist,comp-biologist}.md` — substantive draft Skills used as curation sources
- `docs/design/role-based-agent-refactor-DECISIONS.md`
- `docs/status/human-curation-review.md`
- `src/agenticcre/sdk/result.py`

---

## Executive summary

The role split is conceptually strong, but the current prompt stack is internally inconsistent in a few places that will matter for real agent behavior.

The most important finding is that **the active runtime prompts in `sdk_agents.py`, not the richer `src/agenticcre/skills/*/SKILL.md` role files, currently govern the role agents**. The role SKILL files are still `status: scaffold-pending-curation`, and `load_skill()` returns empty for those statuses. Therefore, if you manually review only the SKILL files, you will miss the actual text the subagents currently see.

### Highest-priority fixes

1. **Biologist role boundary is violated in the active prompt/tool list.** D-11 says the biologist must not pre-screen with `predict_activity`, but `BIOLOGIST_AGENT_TOOLS` includes prediction tools and comments explicitly say “read-only prediction for pre-screening candidates before handoff.” The orchestrator also advertises biologist “read-only prediction.” This should be removed or reframed.
2. **Orchestrator still teaches old D-13.** It says AI/ML scientist runs ISM on “3–5 warm-starts plus 2 random-seed controls,” contradicting revised D-13. The AI/ML subagent prompt itself is updated, but orchestrator delegation can still inject the wrong task.
3. **Comp-biologist active prompt uses stale motif DB policy.** It says HOCOMOCO v12 preferred over JASPAR and `jaspar_scan` first. Current policy is organism-aware: zebrafish → CisBP, human/mouse → JASPAR2024, HOCOMOCO secondary.
4. **Comp-biologist prompt’s data model is behind revised D-13.** It says receives “optimized sequences” and focuses on ML-designed sequences, but revised D-13 says it receives two streams: candidate forward predictions plus random-seed ISM designs. It should audit both.
5. **Role SKILL scaffolds are not production and contain TODOs.** That is safe if intentional, but it means the high-quality curated role Skills are not active. The `curation_source` draft files are stale and should not be copied wholesale into production.

---

## Cross-cutting review: active vs scaffold vs draft

### Finding X1 — Role SKILL files are not active

Runtime role SKILL statuses:

- `src/agenticcre/skills/biologist/SKILL.md`: `scaffold-pending-curation`
- `src/agenticcre/skills/ai-ml-scientist/SKILL.md`: `scaffold-pending-curation`
- `src/agenticcre/skills/comp-biologist/SKILL.md`: `scaffold-pending-curation`
- `src/agenticcre/skills/model-selection/SKILL.md`: `scaffold-pending-curation`

Because `load_skill()` only appends `status: production`, these files do not currently shape agent behavior. The active prompt text is in `src/agenticcre/sdk_agents.py`.

**Recommendation:** when manually reviewing, review in this order:

1. `src/agenticcre/sdk_agents.py` active prompt for each role
2. the corresponding `src/agenticcre/skills/<role>/SKILL.md` scaffold
3. `docs/design/skill-drafts/<role>.md` only as a draft source, not as runtime truth

### Finding X2 — Draft Skills remain stale and should be treated as archive/curation inputs, not source of truth

The draft files still contain old D-13 and old motif-policy language:

- `docs/design/skill-drafts/biologist.md`: says ML scientist runs “forward inference + ISM optimization” on candidates and adds “2 random seeds alongside your top candidates.”
- `docs/design/skill-drafts/ai-ml-scientist.md`: extensive top-3–5 endogenous warm-start + 2 random control protocol.
- `docs/design/skill-drafts/comp-biologist.md`: extensive HOCOMOCO-first / Vierstra fallback protocol and warm-start sequence examples.

**Recommendation:** before promoting any role SKILL to `status: production`, either update these drafts or explicitly mark them stale. Do not copy them into runtime Skills as-is.

---

# 1. Biologist-agent review — seasoned biologist perspective

Reviewed as: a developmental/regulatory biologist responsible for biologically grounded candidate selection and auditability.

## What is strong

- The active prompt cleanly states the core biological job: propose 10–20 endogenous candidate regions, anchored to marker genes / ATAC / promoter regions, with provenance.
- The four decision questions are sensible: atlas → marker genes → regulatory anchors → composite ranking.
- The prompt correctly warns that ATAC accessibility is not Decima expression specificity.
- It correctly excludes random seeds from `BiologistReport`.
- It requires disk-persisted `BiologistReport`, matching D-5.

## Critical issues

### B1 — D-11 violation: active prompt and tools give biologist prediction capability and pre-screening language

**Where:**

- `src/agenticcre/sdk_agents.py` docstring line ~9: `biologist-agent — discovery + read-only prediction`
- `BIOLOGIST_AGENT_TOOLS` includes `predict_activity`, `filter_celltypes`, `list_celltypes`
- comment above these tools: “Read-only prediction for pre-screening candidates before handoff”
- `get_biologist_agent()` docstring and description: “Discovery + read-only prediction”
- orchestrator prompt: “biologist-agent: Discovery + read-only prediction” and “read-only `predict_activity` for pre-screening”
- `src/agenticcre/skills/biologist/SKILL.md` frontmatter: `discovery + read-only prediction work`

**Why this is a serious biologist-review issue:** D-11 explicitly removed biologist `predict_activity` pre-screening. A biologist subagent should not decide which biological candidates are worth ML evaluation based on model outputs. That creates model leakage into the biological evidence stream and undercuts the role split.

**Recommended fix:** remove prediction tools from `BIOLOGIST_AGENT_TOOLS`, remove “read-only prediction” from the active prompt / orchestrator description, and add D-11 as an explicit role boundary.

Suggested wording:

```text
The biologist sub-agent performs biological candidate discovery and provenance assessment only. It does not call predict_activity, filter_celltypes, or list_celltypes for model scoring. All model-based forward inference belongs to the AI/ML scientist.
```

If you want the biologist to call `list_celltypes` only for taxonomy validation, keep only a discovery/atlas taxonomy tool, not prediction scoring tools.

### B2 — Active prompt lacks explicit candidate length policy from D-9/D-10

The draft biologist file has the D-9/D-10 rules, but the active prompt is less precise:

- ATAC → `atac_peaks_near_tss(gene, window=100kb)`
- no ATAC → `extract_promoters(gene, length=1000)`

It does not explicitly say “ATAC summit ±500 bp = 1000 bp candidate.” The active prompt can therefore produce non-standard ATAC windows if `atac_peaks_near_tss` returns whole peaks or other intervals.

**Recommended fix:** add:

```text
For ATAC-derived candidates, extract exactly summit ±500 bp (1000 bp total) unless you explicitly justify a different window in notes. For no-ATAC fallback, extract 1000 bp upstream of TSS. Never default to 200 bp candidate windows; 200 bp is the ISM design slot, not the biologist candidate input.
```

### B3 — The prompt under-specifies biological quality control of marker genes

The active prompt says run DE and cross-check marker lists, but does not explicitly force filtering of housekeeping/cell-cycle/ribosomal genes. This appears in the draft, but the draft is not loaded.

As a biologist, I would want the prompt to say:

```text
Filter out housekeeping/ribosomal/translation and cell-cycle genes unless the target biology explicitly warrants them. A high DE rank alone is insufficient for an anchor gene.
```

Also consider requiring provenance for rejected top DE genes, e.g. “top DE included rpl/eef1/pcna; excluded as nonspecific.”

### B4 — Literature scoring needs bias caveat

The D-12 composite ranking includes literature support. The prompt asks for PMIDs but does not warn that PubMed hit counts are biased toward heavily studied genes.

**Recommended fix:** add a small caveat:

```text
Literature hit count is a support signal, not truth. Highly studied genes are biased upward; rare developmental regulators may have few citations despite relevance. Preserve this uncertainty in provenance/notes.
```

### B5 — Candidate source field / schema edge case needs precision

`CandidateSequence.source` allows `literature`, and schema allows `gene=None` only for literature. But the prompt says every candidate must be anchored to a gene or be a literature reference. This is okay, but a seasoned reviewer would prefer:

- `literature` candidates still need coordinates if possible.
- If no coordinates are known, the candidate should be marked low-confidence and probably not submitted to ML without sequence extraction.

### B6 — Draft curation concerns before promotion

If promoting draft content into runtime, fix these first:

- stale D-13 language (`forward inference + ISM optimization`; “2 random seeds alongside your top candidates”)
- pIGLET14a wording that implies choosing candidates from the safe-harbor locus rather than evaluating in the safe-harbor insertion context
- ATAC “gold standard” / “dramatically improves” wording, which overstates evidence after the ATAC negative result
- `project memory` / `CLAUDE.md` references; replace with durable docs/config
- example `pax2a` coordinate on `chr16`; likely wrong or illustrative and should be labeled
- output path should be `${SESSION_DIR}/biologist_report.json`, not `${AGENTICCRE_SLURM_OUTPUT_DIR}`

## Biologist verdict

**Do not promote biologist SKILL to production yet.** The active prompt also needs a role-boundary fix now because D-11 is contradicted by tools and descriptions. After removing prediction/pre-screening from biologist and adding precise D-9/D-10 language, the base prompt will be much safer.

---

# 2. AI/ML scientist-agent review — senior ML research scientist perspective

Reviewed as: an ML scientist responsible for sequence-to-function model selection, prediction, optimization, reproducibility, and clean experiment design.

## What is strong

- The active prompt correctly reflects revised D-13 internally: forward-pass all biologist candidates, then run 1–3 independent random-seed ISM runs.
- The two-evidence-stream framing is excellent. It avoids overfitting ISM to endogenous candidate basins and preserves biological evidence separately from design-space exploration.
- The prompt emphasizes same-model consistency between prediction and optimization.
- It requires reporting `candidate_predictions` and `ism_designs` in `MLPredictionReport`, matching the schema.
- It explicitly disallows motif interpretation.

## Critical issues

### M1 — Orchestrator delegation contradicts the AI/ML prompt

The AI/ML prompt is updated, but the orchestrator still says:

```text
runs forward inference on every candidate, then ISM on 3-5 warm-starts plus 2 random-seed controls
```

This is old D-13 and can contaminate the task brief sent to the subagent. A strong subagent prompt may resist this, but conflicting instructions increase the chance of wrong behavior.

**Recommended fix:** update orchestrator text to:

```text
runs forward inference on every biologist candidate for reporting only, then runs 1–3 independent random-seed ISM optimizations with no endogenous warm-start coupling.
```

### M2 — AI/ML has no model-selection SKILL active, despite model-selection being central

`model-selection/SKILL.md` is scaffold-pending-curation and not loaded. The AI/ML prompt has quick model references but lacks the full model-decision tree at runtime.

Given human/mouse/gReLU complexity, this increases risk of model mismatch, especially:

- human ATAC vs RNA vs MPRA
- mouse ATAC-like requests
- Borzoi flanking requirements
- CATlas vs Borzoi expression/accessibility ambiguity

**Recommended fix:** either promote a curated `model-selection` Skill to production or inline a compact organism × readout table in `AI_ML_SCIENTIST_AGENT_PROMPT`.

### M3 — Objective parameter naming may drift across tools

The AI/ML prompt says pass `objective`, while model docs and dispatchers vary between `objective`, `objective_mode`, and `objective_function`. The MCP `optimize_sequence` API should be the canonical language.

**Recommended fix:** in the active prompt, say:

```text
Use the optimize_sequence MCP schema exactly. The report field is objective_function; the tool argument is whatever optimize_sequence exposes (currently objective_mode/objective depending wrapper). Do not invent synonyms.
```

Better: make the prompt cite the exact `optimize_sequence` argument names.

### M4 — Missing explicit reproducibility requirements for random seeds

The prompt says “different RNG seed for each run,” but does not require saving RNG seed / seed identifier in `ism_designs` beyond schema mention.

For reproducible ML experiments, this should be stronger:

```text
For every ISM run, record `seed_index_or_id`, RNG seed, start sequence or hash of start sequence, objective, max_iterations, insertion_site, model checkpoint/version, and trajectory_csv.
```

### M5 — Candidate forward predictions should preserve link to BiologistReport candidates

Schema expects `candidate_index`, but active prompt just says per-candidate results. A model scientist would want a stable key:

- `candidate_index`
- `candidate_id` if available
- gene/source/coords copied from BiologistReport provenance

**Recommended fix:** require `candidate_index` explicitly because the schema says so.

### M6 — AI/ML scaffold has a schema mismatch for malformed biologist report

In `src/agenticcre/skills/ai-ml-scientist/SKILL.md`, ambiguity protocol says write `MLPredictionReport` with `has_blocking_issues=True` / `blocking_issues`. Those fields do not exist on `MLPredictionReport`.

Even though scaffold is not loaded, fix before promotion.

Recommended wording:

```text
If the biologist report is malformed, do not run prediction/ISM. Write an MLPredictionReport with empty candidate_predictions and ism_designs and a structured error in notes, or return control to the orchestrator if the implementation supports that. Do not add has_blocking_issues to MLPredictionReport; that field belongs to InterpretationReport.
```

### M7 — Tool list includes many legacy/advanced optimizers that conflict with the simplified role protocol

AI/ML tools include:

- `decima_optimize`, `grelu_optimize` legacy aliases
- `similarity_optimize`, `multi_init_optimize`, `compare_candidates`, `rank_candidates`
- Ledidi tools

The prompt says use revised D-13 random-seed ISM via `optimize_sequence`, but the broad tool list invites deviations. This may be fine for future capability, but for paper-grade workflows it weakens control.

**Recommendation:** either restrict tools for the role-based workflow, or add a stronger tool-use rule:

```text
For the standard role-based workflow, use predict_activity/filter_celltypes/list_celltypes and optimize_sequence only. Legacy aliases and alternative optimizers are for explicitly requested ablations or debugging; document deviations in MLPredictionReport.notes.
```

## AI/ML verdict

**The active AI/ML prompt is mostly aligned with revised D-13 and is close to usable.** The biggest problem is not inside the AI/ML prompt; it is the orchestrator’s stale D-13 delegation text. Fix that first, then tighten reproducibility and schema language.

---

# 3. Comp-biologist-agent review — staff computational biologist perspective

Reviewed as: a senior computational biologist with deep single-cell genomics, motif analysis, and regulatory interpretation expertise.

## What is strong

- The prompt clearly defines the role as interpretation + revise signal, not design.
- It includes a strong negative-evidence caveat: no motif hit is not absence of binding.
- It requires re-prediction rather than trusting trajectory CSVs.
- It includes a deterministic revise-loop gate, which is useful for orchestrator behavior.
- The runtime `comp-biologist/SKILL.md` scaffold has the updated organism-aware motif policy, even though not loaded.

## Critical issues

### C1 — Active comp-biologist prompt uses stale motif database policy

The active prompt says:

```text
FIMO with HOCOMOCO v12 preferred over JASPAR2024
Call jaspar_scan (or fimo_scan once PR-E.2 lands)
HOCOMOCO support lands, prefer it
```

But current `human-curation-review.md` says:

- zebrafish default: `cisbp`
- human/mouse default: `jaspar_2024`
- HOCOMOCO v12 secondary
- Vierstra v2 additional option

Also PR-E.2 appears to have landed: `fimo_scan` and `classify_tfs` are in the tool list.

**Recommended fix:** replace motif scan Step 1 with organism-aware policy:

```text
Call fimo_scan first with motif_db=None so the tool applies the organism-aware default: zebrafish -> cisbp; human/mouse -> jaspar_2024. Record the database actually used from response metadata. Use hocomoco_v12 as secondary when the default database has known family-level gaps; use vierstra_v2 only as an additional explicit cross-check. Use jaspar_scan only for legacy/benchmarking comparisons.
```

### C2 — Active prompt under-represents candidate_predictions stream

The active prompt says it receives an MLPredictionReport with “optimized sequences” and “for each sequence” does motif/re-prediction/naturalness. Revised D-13 says MLPredictionReport contains:

1. candidate_predictions for endogenous candidates, which may not have optimized 200 bp final sequences
2. random-seed ISM designs

A comp-biologist should audit both, but not identically. Candidate predictions may be 1000 bp candidate regions from biologist, not final 200 bp designs. ISM designs are 200 bp optimized sequences.

**Recommended fix:** explicitly separate workflows:

- For `candidate_predictions`: audit biological provenance, predicted target/background/off-targets, and optionally motifs on the relevant candidate sequence/window if sequence is available; treat as endogenous evidence, not optimized design.
- For `ism_designs`: motif scan / TF roles / naturalness / off-target audit on final optimized 200 bp sequences.

### C3 — “Motifs MUST be populated for every candidate” may be infeasible or conceptually wrong

The active prompt says motifs must be populated for every candidate even when expression is uniformly low. But `InterpretationReport` receives ML-designed sequence records; candidate forward predictions may not include sequence strings depending on schema. Also scanning 1000 bp source windows and 200 bp optimized designs produces incomparable motif densities unless normalized.

**Recommended fix:** require motif scan for every sequence that has an explicit sequence field; otherwise record `motif_scan_status="not_run_missing_sequence"` or similar. For 1000 bp candidate windows, report motif density / window length or limit scan to a defined 200 bp subwindow if available.

### C4 — Uniform-endogenous-weakness pattern conflicts with revised D-13 wording

The prompt says if all endogenous candidates score uniformly low, “ISM optimization is the intended next step, not biologist redelegation.” But revised D-13 already decouples ISM from endogenous candidates; random-seed ISM should be happening regardless. The phrasing could be updated:

```text
Uniform weakness in endogenous candidate predictions is not, by itself, a reason to re-delegate to the biologist. Compare the random-seed ISM designs as an independent evidence stream and report that the predictor did not discriminate among endogenous anchors.
```

### C5 — The active prompt uses `jaspar_scan`, but `fimo_scan` is the policy-carrying tool

`jaspar_scan` is older and by name encourages JASPAR-only scans, which contradicts organism-aware motif policy. The tool list includes both. The prompt should make `fimo_scan` the default and demote `jaspar_scan` to legacy/benchmarking.

### C6 — TF classification needs stronger single-cell/celltype taxonomy handling

As a computational biologist, I would want the prompt to explicitly require:

- carry the organism and target celltype into `classify_tfs`
- distinguish TF family vs paralog-specific claims, especially zebrafish paralogs
- avoid promoting motif family hits to specific TF claims unless the database maps to that paralog
- report `unknown` classifications without guessing
- cross-check celltype names against model/atlas taxonomy before declaring target-vs-nontarget roles

Some of this is in the scaffold, but not the active prompt.

### C7 — Off-target threshold “>50% of target” is useful but not sufficient

The active prompt uses >50% target as a trigger. A staff comp-bio reviewer would want context-aware severity:

- lineage-neighbor off-targets are worse than distant lineage off-targets
- microscopy tolerance differs from MPRA/HCR
- high absolute off-target with low absolute target can be misleading
- log_gap / ratio / target_mean should all be reported

The scaffold includes strict/balanced/permissive tolerance; active prompt should borrow that.

## Comp-biologist verdict

**Do not rely on the active comp-biologist prompt for motif policy until it is updated.** The scaffold has the right policy but is not loaded. The active prompt should be revised to make `fimo_scan(motif_db=None)` the default, separate candidate_predictions vs ism_designs, and handle motif interpretation with database/paralog caution.

---

# 4. Orchestrator review — interface between roles

Although you asked about subagents, the orchestrator prompt is currently the source of some subagent misbehavior.

## O1 — Orchestrator has stale role descriptions

It says:

- biologist-agent: discovery + read-only prediction; tools include read-only `predict_activity` for pre-screening
- AI/ML scientist: ISM on 3–5 warm-starts plus 2 random controls

Both contradict current decisions:

- D-11: no biologist prediction pre-screening
- D-13: no endogenous warm-start coupling

**Recommendation:** fix orchestrator before or together with subagent prompts. Otherwise the Task brief may conflict with the subagent’s own instructions.

---

# 5. Recommended manual review order

Given the current state, I recommend reviewing in this order:

1. **Orchestrator role descriptions in `sdk_agents.py`**  
   Fix stale D-11/D-13 delegation text first. This prevents contradictory task briefs.

2. **Biologist active prompt + tool list**  
   Remove prediction/pre-screening from role. Add D-9/D-10 exact window policy and housekeeping/cell-cycle filtering.

3. **AI/ML active prompt**  
   Mostly good. Tighten reproducibility, explicit schema keys, and standard-tool-only guidance.

4. **Comp-biologist active prompt**  
   Update motif policy to `fimo_scan(motif_db=None)` and organism-aware defaults; separate candidate_predictions vs ism_designs.

5. **Role SKILL scaffolds**  
   Decide whether to keep scaffolded or promote. If promote, do not copy stale draft content without updating D-13 and motif policy.

6. **Draft files under `docs/design/skill-drafts`**  
   Either update to current policy or label as historical drafts to avoid future copy/paste errors.

---

# 6. Minimal patch checklist

If you want a small corrective PR before deep curation, I would patch these items:

- [ ] Remove `predict_activity`, `filter_celltypes`, `list_celltypes` from `BIOLOGIST_AGENT_TOOLS`, or at least remove all “pre-screening” language if there is a non-scoring taxonomy reason to keep one tool.
- [ ] Update orchestrator `biologist-agent` description to “biological candidate discovery only.”
- [ ] Update orchestrator AI/ML description to revised D-13: forward-score candidates only + 1–3 independent random-seed ISM runs.
- [ ] Update comp-biologist active Step 1 to use `fimo_scan(motif_db=None)` and organism-aware motif defaults.
- [ ] Update comp-biologist role statement to explicitly receive both `candidate_predictions` and `ism_designs`.
- [ ] Fix `src/agenticcre/skills/biologist/SKILL.md` frontmatter from “discovery + read-only prediction” to “endogenous-anchored candidate discovery and biological provenance assessment.”
- [ ] Fix `src/agenticcre/skills/ai-ml-scientist/SKILL.md` malformed-report schema mismatch.
- [ ] Mark draft files stale or patch their D-13/motif-policy drift.

---

## Bottom line

The architecture is right, and the revised D-13 two-stream design is scientifically much cleaner than warm-start coupling. But the prompt stack is not yet fully synchronized:

- Active biologist/orchestrator text still leaks prediction into biology.
- Active orchestrator text still teaches old warm-start D-13.
- Active comp-biologist text still teaches old motif DB policy.
- Runtime role SKILL files are scaffolds, not active curated reasoning substrates.

I would fix the active `sdk_agents.py` prompts first, then promote curated role Skills only after the draft files are updated to current decisions.
