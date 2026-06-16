# GPT-5.5-Pro review of merged SKILL.md state on current `main`

**Review date:** 2026-05-07  
**Reviewed branch/worktree:** `review/gpt55-skill-curation` at `origin/main` = `b4473b6`  
**Scope:** current merged SKILL material in both:

- Runtime / production path: `src/agenticcre/skills/**/SKILL.md`
- Draft / curation path: `docs/design/skill-drafts/**/*.md`

**Important framing:** after the open PRs were merged, `main` now contains *two* SKILL layers with different runtime behavior. The runtime loader intentionally returns `""` for role skills with `status: scaffold-pending-curation`, while draft files under `docs/design/skill-drafts/` are not loaded directly but are still referenced as curation sources.

---

## Executive summary

The current `main` is safer than the earlier PR-by-PR state in one important way: the runtime role SKILL files under `src/agenticcre/skills/` are still marked `scaffold-pending-curation`, so the stale draft reasoning is **not currently injected into agents**. The production model cards are loaded, and they are generally coherent.

However, there are several issues that warrant PI review before promoting role skills to `status: production`:

1. **The old draft files are stale relative to revised D-13.** They still teach endogenous warm-start ISM (`top 3–5 + 2 random`) even though current D-13 says forward-score biologist candidates only + 1–3 separate random-seed ISM runs. Because production scaffolds cite these drafts as `curation_source`, this is the highest-risk documentation inconsistency.
2. **Runtime role skills are scaffolds and currently load empty.** This is safe if intentional, but means the rich role reasoning is not active yet. If the team believes the merged SKILL drafts are already affecting agent behavior, they are not.
3. **`ai-ml-scientist/SKILL.md` has a schema mismatch.** It tells the AI/ML scientist to write `has_blocking_issues` / `blocking_issues` into `MLPredictionReport`, but those fields exist on `InterpretationReport`, not `MLPredictionReport`.
4. **`biologist/SKILL.md` frontmatter says “discovery + read-only prediction work,”** which conflicts with D-11 / D-14 role boundaries. The biologist should not run prediction / pre-screening.
5. **CATlas model-card input semantics need a careful check.** Runtime code and draft docs say CATlas/MPRA-Gosai work on ~200 bp directly; production `grelu-catlas/SKILL.md` says ~1 kb design slot and construct-registry flanking.

No bwrap hazards were found.

---

## P0 — Fix before promoting role SKILLs to production

### P0.1 — Do not promote `docs/design/skill-drafts` as-is; they are stale vs revised D-13

**Files / line anchors:**

- `docs/design/skill-drafts/biologist.md:25-44`
- `docs/design/skill-drafts/ai-ml-scientist.md:9,46-52,131-148,204-209,315-342,407-427`
- `docs/design/skill-drafts/comp-biologist.md:19,282-333,402,436-438`
- `docs/design/skill-drafts/ai-ml-scientist/decima.md:146-147`

**Issue:** these draft files still encode old D-13:

> Top 3–5 endogenous candidates by predicted activity + 2 random controls; run ISM on the endogenous candidates as warm-starts.

Current `docs/design/role-based-agent-refactor-DECISIONS.md` D-13 says the opposite:

> Forward-pass biologist candidates for reporting only; run 1–3 separate random-seed ISM jobs; no warm-start coupling.

**Why this matters:** the production scaffolds under `src/agenticcre/skills/` still point to the draft files as `curation_source`. A future curation pass could accidentally copy old D-13 behavior into runtime skills.

**Suggested action:** either:

1. update the draft files to revised D-13 before using them as curation sources, or
2. move/archive them under an explicitly stale path and point runtime scaffolds to a new curated source.

Minimum text change for all role drafts:

```md
Biologist candidates are forward-scored by the ML scientist but are not
used as ISM warm-starts in the current v1 workflow. ISM runs are a
separate evidence stream: 1–3 random 200 bp seeds, no biological anchor.
```

---

### P0.2 — Runtime role skills are scaffolded and load empty

**Files / line anchors:**

- `src/agenticcre/skills/biologist/SKILL.md:4`
- `src/agenticcre/skills/ai-ml-scientist/SKILL.md:4`
- `src/agenticcre/skills/comp-biologist/SKILL.md:4`
- `src/agenticcre/skills/model-selection/SKILL.md:4`
- `src/agenticcre/skills/__init__.py:9`
- `tests/unit/test_skills_loader.py:119-141`

**Current behavior:** `load_skill(role)` returns `""` unless `status: production`. Tests explicitly assert that the four role/cross-cutting skills are scaffolds and load empty.

**Assessment:** this is not a bug if intentional. It is actually protective while curation is ongoing. But it is important operationally: the role agents are currently governed by base prompts in `sdk_agents.py`, not by the rich role SKILL content.

**PI check:** confirm whether this is desired for the next runs. If the goal is to activate role SKILL reasoning, the next PR should:

1. replace scaffold TODOs with curated content,
2. update `status: production`,
3. verify `load_skill("biologist")`, `load_skill("ai-ml-scientist")`, `load_skill("comp-biologist")`, and `load_skill("model-selection")` return non-empty bodies,
4. run a small agent test showing the role prompt includes the skill body.

---

### P0.3 — `ai-ml-scientist/SKILL.md` tells the agent to write fields not in `MLPredictionReport`

**File / line anchor:** `src/agenticcre/skills/ai-ml-scientist/SKILL.md:115-120`

Current text:

```md
If the biologist report is malformed ... It writes an `MLPredictionReport`
with `has_blocking_issues = True` and a descriptive `blocking_issues` entry.
```

**Schema reality:** `MLPredictionReport` has:

- `model_used`
- `objective_function`
- `candidate_predictions`
- `ism_designs`
- `notes`

`has_blocking_issues` and `blocking_issues` are fields on `InterpretationReport`, not `MLPredictionReport`.

**Suggested fix:** choose one of:

A. Keep `MLPredictionReport` schema unchanged and instruct the AI/ML scientist to write a report with empty lists + detailed `notes`, e.g.

```md
If the biologist report is malformed, do not run prediction/ISM. Write an
`MLPredictionReport` with empty `candidate_predictions` and `ism_designs`,
and put a structured error description in `notes`. The orchestrator, not
this schema, decides whether to re-delegate.
```

B. Add explicit error fields to `MLPredictionReport` if the orchestrator truly needs machine-readable ML-stage blocking. This would require schema/test changes.

I recommend A unless the orchestrator already expects ML-stage blockers.

---

### P0.4 — `biologist/SKILL.md` frontmatter implies prediction work

**File / line anchor:** `src/agenticcre/skills/biologist/SKILL.md:2`

Current frontmatter:

```yaml
loaded_when: "biologist-agent is delegated discovery + read-only prediction work for an endogenous-anchored candidate set"
```

This conflicts with D-11 and with the intended role split: biologist selects endogenous-anchored candidates; ML scientist handles prediction.

**Suggested fix:**

```yaml
loaded_when: "biologist-agent is delegated endogenous-anchored candidate discovery and biological provenance assessment"
```

Also consider adding D-11 to `spec_anchors`.

---

## P1 — High-value PI/domain checks

### P1.1 — Biologist domain content still needs curation before production

**File:** `src/agenticcre/skills/biologist/SKILL.md` is intentionally a scaffold; the richer material is still in `docs/design/skill-drafts/biologist.md`.

If you curate/promote the draft, I recommend checking the following carefully:

- MHB driver list: OTX/EN/GBX/LMX/DMBX/PAX family names and zebrafish paralog specificity.
- Whether the worked example should use `otx2`, `otx2a`, or `otx2b`; whether `tcf7l2` should be high-confidence or lower-confidence.
- ATAC language: avoid saying ATAC “dramatically improves candidate quality” given the negative ATAC peak-seed result. Prefer “ATAC is an accessibility/provenance signal, not expression specificity.”
- Locus language: avoid implying that pIGLET14a insertion means candidate source loci should be near pIGLET14a. The key is prediction/optimization context, not choosing anchor genes near safe-harbor loci.
- Replace “project memory” / `CLAUDE.md` source refs with durable docs/configs, e.g. `docs/analysis/pareto_master_mhb.md`, `configs/constructs.yaml`, `src/agenticcre/construct/registry.py`.

---

### P1.2 — Motif database policy is updated in runtime comp-biologist; stale drafts/handoff may still imply older HOCOMOCO-first policy

**Runtime file:** `src/agenticcre/skills/comp-biologist/SKILL.md:8,66-72,90-96,157-164`

Runtime comp-biologist now correctly reflects the revised 2026-05-08 policy:

- zebrafish → `cisbp` default
- human/mouse → `jaspar_2024` default
- HOCOMOCO v12 secondary
- Vierstra v2 additional option

This matches current `docs/status/human-curation-review.md` §3.1.

**PI check:** ensure all draft/handoff text is harmonized to this organism-aware policy. The old draft PR text had HOCOMOCO v12 as global default, which is now obsolete.

---

### P1.3 — CATlas input semantics conflict between production Skill and code/draft docs

**Production file:** `src/agenticcre/skills/grelu-catlas/SKILL.md:18-21,49,84-87`

Production Skill says:

- CATlas has a `~1 kb design slot`
- for 200 bp elements, construct registry handles short flanking
- default `flank_construct = AAVS1_human`

But dispatcher/tool docs say CATlas/MPRA-Gosai take the element itself, ~200 bp, and only Borzoi requires flanking:

- `src/agenticcre/sdk/tools/grelu_tools.py:63-65,234-235`
- `src/agenticcre/mcp/prediction_server.py:187,376`
- old draft `docs/design/skill-drafts/ai-ml-scientist/grelu-catlas.md:34-42,99-104`

**Suggested PI/implementer check:** decide the true API contract. If code is correct, revise the production CATlas Skill to say:

```md
CATlas works on the element itself (~200 bp) in the current dispatcher.
No construct-registry wrapping is required for prediction/optimization.
The model's output/bin resolution may be ~1 kb, so interpret scores as
regional accessibility, not base-pair-specific activity.
```

---

### P1.4 — Log-gap formula in model cards omits epsilon

**Files / line anchors:**

- `src/agenticcre/skills/decima/SKILL.md:52`
- `src/agenticcre/skills/grelu-borzoi/SKILL.md:49`

Current wording:

```md
log_gap = log(target_mean / background_mean)
```

But elsewhere the project consistently defines log-gap as:

```text
log(target_mean + ε) - log(background_mean + ε)
```

with ε usually 0.01.

**Suggested fix:** use the epsilon form everywhere. This matters because ε=0.01 vs ε=0.1 is a documented major effect.

---

### P1.5 — `grelu-mpra-gosai/SKILL.md` cites `CLAUDE.md` for conserved TF mappings

**File / line anchor:** `src/agenticcre/skills/grelu-mpra-gosai/SKILL.md:41-45`

The cross-species mapping is useful, but `CLAUDE.md` is not a durable source-of-truth for runtime Skill content. Prefer a docs path or config:

- `scripts/cross-species/` docs if present
- a dedicated `docs/design/cross-species-transfer.md`
- a small YAML mapping file if the agent uses it programmatically

---

### P1.6 — `daniodecima/SKILL.md` cites `CLAUDE.md` for owner/construct registry

**File / line anchors:**

- `src/agenticcre/skills/daniodecima/SKILL.md:44`
- `src/agenticcre/skills/daniodecima/SKILL.md:53`

Replace or supplement with durable sources:

- checkpoint path: the actual path is fine, but owner/provenance could cite the training-run README if one exists
- construct registry: `configs/constructs.yaml` and `src/agenticcre/construct/registry.py`

---

## P2 — Lower-priority clarity / consistency issues

### P2.1 — `human-curation-review.md` queue is stale after merges

Current queue still says many SKILL files are “NOT YET DRAFTED” / PRs awaiting curation, even though `src/agenticcre/skills/` now exists and `docs/design/skill-drafts/` are merged.

**Suggested action:** update the queue statuses to distinguish:

- `docs/design/skill-drafts/*` — merged draft, stale pending revised-D13 cleanup
- `src/agenticcre/skills/{role}/SKILL.md` — scaffold-pending-curation, loader returns empty
- `src/agenticcre/skills/{model}/SKILL.md` — production, loader returns body
- stubs — not-yet-integrated, loader returns empty

### P2.2 — Production model cards are loaded but have no worked examples

Mechanical lint found no `Worked example` sections in production model cards except role scaffolds. This may be fine for compact runtime skills, but the handoff’s universal review principle said worked examples are important. If model cards are intended to be loaded at runtime, examples may improve tool-use reliability.

### P2.3 — Stubs are good, but model IDs should stay unambiguous

The stub skills are generally clear and safe. `borzoi/SKILL.md` explicitly warns that `model="borzoi"` is rejected and active integration is `grelu-borzoi`; good. Keep this distinction consistent if low-level gReLU wrappers still accept `model="borzoi"` internally.

---

## What looks good

- **No bwrap hazards** in either production skills or draft skills.
- Runtime loader behavior is protective: scaffold and stub skills load empty.
- Revised D-13 is correctly encoded in production `ai-ml-scientist/SKILL.md` and `comp-biologist/SKILL.md`.
- Comp-biologist runtime Skill strongly encodes the negative-evidence rule and revised organism-aware motif policy.
- Report paths in production role skills consistently use `${SESSION_DIR}/{role}_report.json`, matching D-5.
- Production gReLU model names use the disambiguated `grelu-*` names at the MCP layer.

---

## Recommended next PR shape

I recommend a small “curation cleanup” PR before any role Skill is promoted:

1. **Mark stale draft files clearly or update them to revised D-13.** Do not leave old D-13 examples as the curation source.
2. **Fix production scaffold nits:** biologist frontmatter, AI/ML malformed-report schema mismatch, CATlas semantics, log-gap formula.
3. **Update `human-curation-review.md` queue** to reflect current merged state.
4. Then decide whether to:
   - keep role skills scaffolded and rely on `sdk_agents.py` prompts for now, or
   - promote curated role skills to `status: production` and update tests accordingly.

My recommendation: keep role skills scaffolded until the D-13 stale drafts are cleaned up, then promote one role at a time (`biologist` first, then `ai-ml-scientist`, then `comp-biologist`, then `model-selection`).
