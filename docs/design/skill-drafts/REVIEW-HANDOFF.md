# SKILL.md Review Handoff

**Created:** 2026-05-07
**For:** Lab colleagues (PI, biologists) + GPT-5.5-Pro reviewer agent
**Purpose:** review and curate the 12 SKILL.md drafts that shape the role-based agents' reasoning
**Branch convention:** all drafts on PR branches in the `royerlab/agenticCRE` repo
**Source of truth:** `docs/design/role-based-agent-refactor-DECISIONS.md` (D-1 through D-15)

---

## TL;DR

Six PRs (#114, #120, #121, #122, #124, #125) introduce 12 SKILL.md
drafts totalling ~2,590 lines. These files become the **reasoning
substrate** for the role-based agents — the agent loads them as context
when invoked and reasons *from* the decision questions, domain
knowledge, and worked examples we put in them.

**Curated knowledge has high leverage:** every agent run loads these
files. A biased fact, a stale citation, or a poorly-framed worked
example silently shapes thousands of downstream decisions. That's why
review matters and why every PR carries the
`[SKILL.md REVIEW REQUESTED]` label.

This document tells you what to review, in what order, and what to
look for.

---

## 1. What you are reviewing

| Layer | What it is | Where it lives |
|---|---|---|
| **Code agent definitions** (already merged in PR #123) | Python objects that define each role's name, tools, and base prompt | `src/agenticcre/sdk_agents.py` |
| **SKILL.md files** (THIS REVIEW) | Markdown documents loaded into the agent's context to provide reasoning frameworks, domain knowledge, and worked examples | `docs/design/skill-drafts/` (will move to `src/agenticcre/skills/` in PR-D) |
| **MCP tools** (separate PRs) | The actual functions the agent can call | `src/agenticcre/mcp/` |
| **Schemas** (PR #118, merged) | Dataclasses for the reports each role produces | `src/agenticcre/sdk/result.py` |

You are reviewing the **SKILL.md layer**. The code definitions are
already in `main`; the MCP tools are being built in parallel sessions;
the schemas are merged. Your review shapes the *reasoning quality* of
each role.

---

## 2. The 6 PRs at a glance

| PR | Files | Lines | Type | Review priority |
|---|---|---:|---|---|
| [#114](https://github.com/royerlab/agenticCRE/pull/114) | `biologist.md` | 366 | role | **HIGH — pattern reference** for all other Skills |
| [#120](https://github.com/royerlab/agenticCRE/pull/120) | `comp-biologist.md` | 469 | role | **HIGH — motif policy is decision-grade** (HOCOMOCO v12 default, negative-evidence rule) |
| [#121](https://github.com/royerlab/agenticCRE/pull/121) | `ai-ml-scientist.md`, `model-selection.md` | 682 | role + cross-cutting | **HIGH — pipeline middle**; covers ISM strategy + model decision tree |
| [#122](https://github.com/royerlab/agenticCRE/pull/122) | `decima.md` | 207 | per-model production (zebrafish) | MEDIUM — most-used model in MVP |
| [#124](https://github.com/royerlab/agenticCRE/pull/124) | `grelu-borzoi.md`, `grelu-catlas.md`, `grelu-mpra-gosai.md` | 557 | per-model production (human/mouse) | MEDIUM — batch review across 3 |
| [#125](https://github.com/royerlab/agenticCRE/pull/125) | `borzoi-standalone.md`, `enformer.md`, `alphagenome.md` | 309 | stubs (`status: not-yet-integrated`) | LOW — quick pass; mostly TODOs |

---

## 3. Recommended review order

The drafts compound — fixing the biologist pattern early lets us
apply the same fix to the others. **Curate in dependency order**:

```
1. PR #114 (biologist)
       │
       │  applies pattern feedback to:
       ▼
2. PR #120 (comp-biologist)            [+ motif policy critical]
       │
       │  applies pattern feedback to:
       ▼
3. PR #121 (ai-ml-scientist + model-selection)
       │
       │  applies pattern feedback to:
       ▼
4. PR #122 (decima)
       │
       │  applies pattern feedback to:
       ▼
5. PR #124 (3 × gReLU production)
       │
       │  applies pattern feedback to:
       ▼
6. PR #125 (3 × stubs — quickest)
```

If multiple reviewers work in parallel, **assign one reviewer per
PR** rather than splitting one PR across reviewers. Skills are
internally self-consistent; splitting one mid-curation creates
contradictions.

---

## 4. Universal review principles (apply to every Skill)

These are the things every Skill must satisfy, regardless of role.
The full set lives in `docs/status/human-curation-review.md` §4. The
load-bearing items:

### 4.1 Decision questions, not numbered steps

A recipe says *"Step 1: call atlas_search; Step 2: call de_analysis."*
A reasoning substrate says *"Q: Is this celltype well-characterized?
→ here's how to think about it → here are the tools that help."* The
agent reads the questions, *thinks aloud in its observation_log
reasoning field*, then acts.

**Look for:** sections framed as Q-and-considerations, not
numbered procedures. If a Skill devolves into "Step 1, Step 2, Step
3", that's a defect — the agent will pattern-match the steps and
the reasoning trace will be empty.

### 4.2 Citations to lab benchmarks (or PMIDs)

Every domain-knowledge claim must trace to a paper, lab benchmark
doc, or curated marker list. *"Domain knowledge"* without citations
is a vibe and creates author-bias risk.

**Look for:** every fact in the "Domain knowledge" section either
links a `docs/...` file or cites a PMID. Hallucinated citations are
worse than empty `citations: []`.

### 4.3 Worked example as gold-standard reasoning

This is the single most important section in any Skill — the agent
will model its reasoning on it. Should look like a senior practitioner
walking through the case, not a checklist of outputs.

**Look for:** Step A, Step B, Step C reasoning that *thinks aloud*
about decisions, not just lists tool calls. The example should be
realistic (drawn from real lab cases like MHB @ 16hpf when possible).

### 4.4 Anti-recipe disclaimer

Every SKILL.md ends with the M1-domain framing: "These decision
frameworks and curated facts inform your reasoning. They are NOT a
fixed sequence of tool calls. Deviate when the data warrants — and
**say so in your reasoning notes** so reviewers can follow your
logic."

**Look for:** this exact framing (or equivalent) at the bottom of
every Skill.

### 4.5 Pitfalls capture real anti-patterns

The Pitfalls list documents anti-patterns from past lab runs. These
are usually the most useful guardrails — what NOT to do is more
informative than what to do.

**Look for:** anti-patterns specific to your domain. If you've seen
the agent (or a colleague) fail in a way that's not yet listed,
that's a pitfall to add.

### 4.6 bwrap/RHEL8 safety

Per `feedback_skill_bwrap.md`: SKILL.md files containing
`` !`backtick` `` patterns fail on RHEL8 due to bwrap.

**Verify:** `grep -c '^!\`' <file>` returns 0. (CI will guard this in
PR-D.)

### 4.7 Honest framing over confidence

Per `docs/status/human-curation-review.md` §6: prefer making the
agent's reasoning visible over making it "clean." A SKILL that says
*"I'm not sure whether this TF is celltype-specific in zebrafish at
16hpf — proceed with caution and report uncertainty"* is more useful
than one that says *"TF X is a celltype-specific marker"* (which may
be wrong).

**Look for:** language that flags uncertainty rather than overclaims.
The negative-evidence rule (PR #120 §"CRITICAL") is the load-bearing
example.

---

## 5. Per-PR curation guides

### 5.1 PR #114 — `biologist.md` (the pattern reference)

**Focus areas (~30 min):**
- **Reasoning protocol** (lines 38-49): is the "think before every tool call" framing forceful enough?
- **4 decision questions Q1-Q4** (lines 53-128): are these the right questions? Anything missing?
- **Domain knowledge facts** (lines 132-159): all 5 anchored to lab benchmarks. Citations correct? Especially the cross-locus and ATAC-vs-Decima claims.
- **Pitfalls list** (lines 163-176): comprehensive enough for what biologists actually do wrong?
- **Worked example: MHB @ 16hpf** (lines 180-237): does the senior-biologist reasoning trace look right? **This is the gold standard the rest will be modelled on.**
- **Output schema example** (lines 256-292): provenance fields complete?

**Specifically check:**
- D-9 (ATAC summit ±500bp = 1000bp window) — applied correctly?
- D-10 (no ATAC → 1000bp upstream of TSS, not 200bp) — applied correctly?
- D-11 (no `predict_activity` pre-screening) — preserved?
- D-12 (composite ranking 0.5 DE + 0.3 literature + 0.2 ATAC) — formula correct?
- D-14 (no random-seed candidates from biologist) — preserved?

### 5.2 PR #120 — `comp-biologist.md` (motif policy critical)

**Most important review surface in the entire batch.** The motif
policy from `docs/status/human-curation-review.md` §3 must propagate
correctly into role description, decision questions, pitfalls, AND
worked example.

**Focus areas (~45 min):**
- **CRITICAL: negative-evidence rule** (lines 28-50): is the framing forceful enough? This is the most-cited section.
- **Decision question Q1** (lines 89-112): HOCOMOCO v12 default; Vierstra v2 fallback; JASPAR2024 for benchmarking only. Database choice correctly framed?
- **Decision question Q5** (lines 159-173): the revise-loop trigger. Is the guidance about *what* counts as blocking vs warning correct?
- **Domain knowledge** (lines 178-211): especially the "JASPAR2024 has gaps for OTX/EN/GBX/LMX/DMBX/IRX" claim.
- **Worked example: MHB interpretation across 5 sequences** (lines 241-330): does Step C (Vierstra fallback when HOCOMOCO missed OTX/GBX/LMX) look right? Step G (conservative blocking decision) is the precedent for the revise-loop trigger.
- **Output schema** (lines 359-401): TF hits include `database` + `p_threshold` + `position`; `tf_roles` allows `unknown` (never fabricated).

**Specifically check:**
- The "phrasing requirement" (line 50): never *"TF X does not bind"* — always *"no [DB] motif hit at p<X for TF X."* Does this framing land?
- Is the JASPAR2024 deprecation framed correctly (gap-aware, not "JASPAR is bad")?

### 5.3 PR #121 — `ai-ml-scientist.md` + `model-selection.md` (pipeline middle)

**Two coupled drafts — the role + the cross-cutting decision tree it
consults at Q1.**

**ai-ml-scientist.md focus (~30 min):**
- **Decision question Q3** (revised D-13): all biologist candidates should receive forward-pass prediction/reporting only; ISM should run as 1–3 separate random-seed jobs with no endogenous warm-start coupling.
- **Decision question Q4** (objective from orchestrator, not chosen here): correctly framed?
- **Domain knowledge** (lines 183-228): especially the EBFP-cargo reproducibility claim and the `random-seed-can-beat-endogenous` reference (AutoDesign V9).
- **Pitfalls** (lines 232-256): "Don't switch models mid-run" and "Don't pre-screen with biology judgment" are load-bearing.
- **Worked example: 12-candidate MHB run** (lines 260-340): full reasoning from forward inference on endogenous candidates plus separate random-seed ISM runs.

**model-selection.md focus (~15 min):**
- **Three-tier decision** (lines 26-63): organism → readout (human only) → per-model config. Routing right?
- **Three worked examples** (lines 67-128): zebrafish MHB / human HepG2 MPRA / mouse cardiac.
- **Pitfalls** (lines 132-159): "no mouse for catlas/mpra-gosai", "don't skip insertion site for Borzoi", "don't pip install decima in gReLu env".
- **Future-models paragraph** (lines 163-180): Borzoi-standalone / Enformer / AlphaGenome status accurate?
- **Meta-level pitfalls** (lines 188-205): confidence asymmetry across models, default ≠ correct.

### 5.4 PR #122 — `decima.md` (production zebrafish)

**Focus areas (~20 min):**
- **Inputs/Outputs tables** (lines 24-58): defaults right? EBFP-cargo + ε=0.01 for log_gap.
- **Default ISM parameters** (lines 62-77): `max_iterations=100` paper-grade is the load-bearing claim.
- **Insertion-site table** (lines 100-117): coordinates correct? `MHB_default` chr4:29480218; pIGLET14a/24b match construct registry.
- **Known limits** (lines 124-152): cargo-cargo interaction note + random-seed-beats-endogenous reference.
- **Worked invocation** (lines 156-186): syntactically correct against current API?

### 5.5 PR #124 — 3 × gReLU production (batch review)

**Batch this; ~15 min each = 45 min total.**

**grelu-borzoi.md (lines 196):**
- Track counts: 7611 human / 2608 mouse — match gReLU tasks DataFrame?
- 524kb input requirement is load-bearing (agent will fail predictions if it tries to pass 200bp directly).
- Insertion-site coordinates: AAVS1_human (chr19), Rosa26_mouse (chr6).

**grelu-catlas.md (lines 162):**
- Human-only enforcement (3 places).
- 204 cell types: matches gReLU CATlas tasks?
- 200bp direct (no insertion-site wrapping; different from Borzoi).

**grelu-mpra-gosai.md (lines 199):**
- CODA deprecation migration table (lines 99-110) — each legacy → replacement mapping correct?
- 3 cell types only (K562/HepG2/SKNSH); matches Gosai et al. 2024.
- "MPRA log2FC ≠ RNA expression" caveat (lines 130-133) is essential for wet-lab interpretation.

### 5.6 PR #125 — 3 × stub Skills (quick review, ~10 min each = 30 min total)

**borzoi-standalone.md, enformer.md, alphagenome.md.** Mostly TODOs.

For each: confirm
- Substitute model recommendation is reasonable.
- "Why not integrated" rationale stands up to scrutiny.
- Use cases when the stub model would matter (post-integration) are accurate.
- Honest framing on AlphaGenome (line 87-89): *"we don't have a great tool for variant-effect scoring yet"* — is this the right level of caution?

---

## 6. How to give feedback

### 6.1 In-PR comments (preferred for inline edits)

For specific phrasing or factual corrections:
- Open the PR on GitHub.
- Click the file in the "Files changed" tab.
- Click the line number to leave an inline comment.
- Submit as part of a review.

**Example use:** correcting a citation, replacing a domain-knowledge
claim, suggesting alternative wording for a pitfall.

### 6.2 PR-level review comment (for structural concerns)

If a section is structurally wrong (e.g., "this decision question is
the wrong question"):
- Open the PR.
- Go to "Files changed" → "Review changes" → "Request changes".
- Write a single review comment summarising the structural concern;
  reference specific line ranges.

**Example use:** "Q3 should ask about insertion-site choice before
ATAC peak selection, not after — see cross-locus-ism-comparison.md."

### 6.3 Direct edits to the draft (for full rewrites)

If a section needs a full rewrite:
- Check out the PR's branch locally.
- Edit the draft.
- Commit on the same branch (the PR will update automatically).
- Or fork the PR's branch into a `pr-X-curation` branch and open a
  follow-up PR.

**Example use:** rewriting the worked example from scratch with real
lab data.

### 6.4 For GPT-5.5-Pro reviewer

The agent should:
1. Read this handoff first.
2. Read `docs/design/role-based-agent-refactor-DECISIONS.md` for the
   D-X decisions that drove the drafts.
3. Read `docs/status/human-curation-review.md` §3 (motif policy) and
   §4 (review principles).
4. Read `docs/design/skill-drafts/biologist.md` as the pattern
   reference.
5. Then proceed through PRs in the recommended order (§3 above).
6. Leave per-PR review comments via `gh pr review <number> --comment
   --body "..."` or directly on GitHub.
7. Flag structural concerns (Skills that don't match the universal
   review principles in §4) to the PI before suggesting line-level
   edits.

---

## 7. What happens after curation

Each PR can land independently once you approve it. The flow is:

1. Reviewer approves PR (or marks it "request changes" with feedback).
2. If changes requested: drafter (Claude session in `agent-reasoning-skills` branch, or another session) applies the feedback and re-pushes.
3. Once approved, PR merges to main. The draft is now in
   `docs/design/skill-drafts/` permanently.
4. **PR-D** (separate, in another session): when ready, takes the
   final curated drafts and moves them into
   `src/agenticcre/skills/{role}/SKILL.md`. PR-D is the production
   wiring step. Each role's `AgentDefinition` gets a
   `skills` field added that points to its corresponding SKILL.md.

The agent doesn't load these files until PR-D ships, so curation can
take its time without affecting current M6 runs.

---

## 8. Source-of-truth references

| Document | Purpose |
|---|---|
| `docs/design/role-based-agent-refactor-DECISIONS.md` | The D-1 to D-15 decisions that drove the drafts. **Read first.** |
| `docs/status/human-curation-review.md` | Standing review queue + motif policy + curation principles. **Read second.** |
| `docs/design/role-based-agent-refactor.md` | Original handoff (verbatim, for history) |
| `docs/design/role-based-agent-refactor-REVIEW.md` | Critical review of the original handoff with severity-tagged concerns |
| `docs/design/skill-drafts/biologist.md` | The pattern reference — what every other Skill is modelled on |
| `docs/architecture/hook-propagation.md` | (PR #116) How sub-agent reasoning traces are captured |
| `src/agenticcre/sdk_agents.py` | Code-level role definitions (already merged via PR #123) |
| `src/agenticcre/sdk/result.py` | Schema for BiologistReport / MLPredictionReport / InterpretationReport / MasterReport |

---

## 9. Common questions (anticipated)

**Q: How long should curating one PR take?**
- Pattern PR (#114): ~30 min.
- Substantive role PRs (#120, #121): ~45-60 min each (motif policy in
  #120 needs careful read).
- Per-model production PRs (#122, #124): ~20 min for #122, ~45 min
  for batched #124.
- Stub PR (#125): ~30 min total for all three.
- **Total estimated curation time: 3-4 hours across 6 PRs.**

**Q: Can I batch-merge once everything's curated?**
- Yes. PRs are independent. The drafts compound but don't depend on
  each other for syntactic correctness.

**Q: What if I find a structural problem with the role split itself?**
- Then it's a DECISIONS.md change, not a SKILL.md change.
- Open an issue or comment on the relevant PR, but flag that the
  blocker is upstream.
- The role split (D-2, D-3) is locked and is the substrate for these
  Skills. If the role split is wrong, we have a much bigger problem
  than this curation.

**Q: How do I propose a new pitfall or domain-knowledge entry?**
- In-PR comment with the proposed addition + citation.
- The drafter (Claude session or PI directly) integrates and pushes.

**Q: Should the worked example use real lab data or synthesized data?**
- **Real, when possible.** The biologist's MHB @ 16hpf example draws
  from real benchmarks. Synthesized examples drift toward the
  drafter's biases. If you have real data from a recent design that
  fits the worked example, please flag it.

**Q: Can stubs become production by adding content?**
- No — stubs (PR #125) are explicitly placeholders. Promotion to
  production requires (a) the underlying model integration, (b) a new
  Skill draft following the production template, (c) a separate PR.

**Q: How do I know if my edit broke the bwrap-safe property?**
- Run `grep -c '^!\`' docs/design/skill-drafts/<file>.md` — output
  must be 0.

---

## 10. Action items for reviewers

- [ ] Reviewer assigned per PR.
- [ ] Each reviewer reads §3 (recommended order), §4 (universal
      principles), and the per-PR guide in §5.
- [ ] Each reviewer completes review on assigned PR(s) with inline +
      PR-level comments.
- [ ] PI consolidates feedback if multiple reviewers conflict on a
      Skill.
- [ ] Drafter applies feedback and re-pushes (or PI accepts as-is).
- [ ] PR merges; CLAUDE.md "Recently Completed" updated with the
      Skill that landed.
- [ ] After all 6 PRs are merged: PR-D drafter takes the curated
      drafts and wires them into `src/agenticcre/skills/`.

---

**Questions about this handoff itself?** Open an issue or comment on
any of the 6 PRs.

The drafts are in your hands. Their reasoning quality determines the
agent's reasoning quality.
