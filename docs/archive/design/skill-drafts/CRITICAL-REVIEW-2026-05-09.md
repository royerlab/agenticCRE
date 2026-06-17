# Critical Review of SKILL.md Drafts (PR #114, #120, #121, #122, #124, #125)

**Reviewer:** Independent senior-reviewer pass (acting as PI proxy with role-specific domain context)
**Date:** 2026-05-09
**Source-of-truth references consulted:**
- `docs/design/role-based-agent-refactor-DECISIONS.md` (D-1 to D-15)
- `docs/status/human-curation-review.md` (motif policy revision 2026-05-08)
- `src/agenticcre/sdk/result.py` (BiologistReport / MLPredictionReport / InterpretationReport schemas, lines 753–1150)
- `src/agenticcre/sdk/tools/comp_bio_tools.py` (DEFAULT_MOTIF_DB_BY_ORGANISM, lines 87–104)
- `src/agenticcre/sdk/tools/decima_tools.py` (signatures + EBFP cargo)
- `src/agenticcre/tools/zebrafish_decima_tools.py` (`ratio_epsilon` default)
- `configs/constructs.yaml` (insertion-site coordinates)

---

## TL;DR

Three **structural defects** propagate across the batch and must be fixed
before PR-D wires these into production:

1. **D-13 contradiction (HIGH; affects PRs #114, #120, #121).**
   The drafts describe top-3-to-5 endogenous warm-start ISM + 2 random
   controls. The **revised D-13 (2026-05-07)** in DECISIONS.md and the
   merged `MLPredictionReport` schema explicitly say *no warm-start
   coupling*: candidates get forward-pass-only reporting and 1–3 random
   ISM runs are independent. The Skill-level reasoning frameworks
   currently teach the agent the wrong protocol.

2. **Motif-policy drift (HIGH; affects PR #120).**
   `human-curation-review.md` was revised on 2026-05-08 to make CisBP the
   zebrafish default and JASPAR2024 the human/mouse default, demoting
   Vierstra v2. The merged `fimo_scan` tool already implements that
   policy. `comp-biologist.md` is written entirely against the older
   "HOCOMOCO v12 default / Vierstra v2 fallback / JASPAR for benchmarking
   only" policy — including the worked example, the pitfalls, and the
   domain-knowledge facts.

3. **Schema mismatch in MLPredictionReport example (MEDIUM; PR #121).**
   The example JSON in `ai-ml-scientist.md` (lines 388–429) does not
   match the actual dataclass docstring in `result.py:933–998`:
   - Uses `candidate_id` (string) where schema uses `candidate_index`
     (int into `BiologistReport.candidates`).
   - `seed_source` shown as a structured dict
     `{"type": "endogenous_warm_start", ...}`; schema specifies a string
     and v1 must be `"random_seed"`.
   - Missing schema-required `top_off_targets` field.
   - Includes `gap`, `per_celltype_scores`, `wall_time_seconds`,
     `iterations` — none in the schema's documented inner-dict shape.

These three are the load-bearing issues. The remaining findings are
phrasing and citation specifics, organized per-PR below.

---

## How to read this review

- **Severity tags:** `HIGH` = wrong protocol or wrong fact that would
  mis-shape every run; `MED` = inconsistency or missing nuance that
  reviewers should fix before merge; `LOW` = polish; `NIT` = style.
- All line references are against the version of each draft on `main`
  as of 2026-05-09 (commit b4473b6).
- The review goes PR-by-PR in the recommended-merge-order from
  REVIEW-HANDOFF.md §3.

---

## PR #114 — `biologist.md` (the pattern reference)

The pattern this Skill establishes (decision questions → reasoning trace →
worked example) is good and worth preserving. The structural defect is
the D-13 contradiction; the rest is largely solid with some specific
citation/phrasing concerns.

### HIGH — H1. D-13 contradiction (line 44)

> "Random-seed controls are the ML scientist's responsibility — they
> will add 2 random seeds **alongside your top candidates for ISM**."

This phrasing implies biologist candidates get warm-start ISM. The
revised D-13 says ISM uses **independent random seeds with no warm-start
coupling**; biologist candidates are forward-pass-only. The agent will
read this sentence and conclude the wrong workflow contract.

**Fix:** "Random-seed controls and ISM optimization are exclusively the
ML scientist's domain. Your candidates will be **scored** by the ML
scientist (forward-pass predictions reported back), not used as ISM
warm-starts. Per the revised D-13 contract, ISM runs from independent
random seeds; this is by design (per AutoDesign V9, random seeds can
match endogenous basins)."

### MED — H2. Atlas curation language is overconfident on cell-count threshold (Q1, line 70)

> "Cell counts under ~50 mean noisy DE — flag this in your final report
> as a confidence concern."

The 50 number is presented without source. `human-curation-review.md`
does not anchor it; `peak-seed-analysis.md` does not anchor it; the
Zebrahub atlas paper does not specify a universal threshold. Either
cite a source ("per the lab's <doc/PMID>") or weaken to "low cell
counts → flag uncertainty." Otherwise the agent treats 50 as a
hard rule.

### MED — H3. Composite ranking weights are presented as decided, but the decision rationale is missing (Q4, lines 137–141)

The 0.5 / 0.3 / 0.2 weights from D-12 are stated as fact, but neither
DECISIONS.md nor any benchmark doc shows how they were calibrated. Per
§4.2 of the handoff ("Citations to lab benchmarks"), this should either
cite the doc that justified the weights, or be honest: "These weights
are an initial choice (D-12); they are reviewable and should be
sensitivity-tested in v2."

### MED — H4. Worked example coordinate (line 329)

> `coords="chr16:25,134,500-25,135,500"` for `pax2a`

`pax2a` in zebrafish is on **chromosome 13** (GRCz11), not 16. Two
options:
- If this is meant to be illustrative only (synthesized), label it
  "(coords illustrative)" so a reader doesn't propagate the error.
- If meant to be real, replace with the correct coordinate. A senior
  zebrafish biologist will catch this and lose trust in the rest of
  the worked example.

### MED — H5. The MHB driver TF list (Domain knowledge, lines 180–185)

> "OTX1/2, EN1/2, GBX1/2, LMX1B, PAX2/5/8, DMBX1, IRX1/2/3"

Two omissions worth considering: `wnt1` and `fgf8a` are MHB-organizer
genes that show up as DE markers but are signaling ligands, not TFs —
correctly excluded from the TF list, but the wording elsewhere ("MHB
drivers") blurs them. In the worked example (line 250) both `wnt1` and
`tcf7l2` are kept as anchors, but they are framed in the TF list above
as signaling/effector. Consider clarifying: "The TFs listed below are
direct DNA-binding regulators. Signaling ligands (`wnt1`, `fgf8a`) and
downstream effectors (`tcf7l2`) are valid anchors but bind DNA via
their TF partners, not directly."

### LOW — H6. "Empty or templated reasoning makes your output unevaluable" (line 58) is on point but undercut

Repeated three times across the Skill (lines 58, 89 of comp-bio, 68 of
ML-scientist) — and in each case, the very next line is "Reason in
short paragraphs, not bullet lists." The agent will pattern-match
"short" and produce three-word reasoning. Suggest adding one concrete
example of "good reasoning" vs "templated" reasoning per Skill so the
agent has an exemplar.

### LOW — H7. Cross-locus claim is well-cited but slightly overconfident (lines 175–178)

> "Sequences optimized at chr4 do NOT generalize to pIGLET14a (Spearman
> ρ ≈ 0)."

Memory.md is more nuanced: scores are consistent (~0.2 spread) but
sequences diverge to ~54% identity. The agent reading "do NOT
generalize" + "Spearman ρ ≈ 0" may interpret this as "predictions are
useless across loci," when the actual finding is "**rankings** don't
transfer; **scores** do." Soften: "Cross-locus *rankings* don't
transfer (Spearman ρ ≈ 0); the scores stay in-distribution but the
specific sequence that wins at chr4 won't be the winner at pIGLET14a."

### NIT — H8. Pitfall on locus mismatch is missing

The "Pitfalls" list (lines 196–211) covers DE / ATAC / provenance /
randoms / pre-screening — but not locus mismatch. Given H7 above, add:
"Pulling ATAC peaks from chr4 when the user wants pIGLET14a — locus
matters more than people think; verify intended locus before extraction."

---

## PR #120 — `comp-biologist.md` (motif policy)

This is the **highest-stakes Skill in the batch** (per REVIEW-HANDOFF
§5.2) and it has the **most policy drift**. The negative-evidence rule
itself is well-framed and load-bearing — keep it. But the database
strategy taught throughout the Skill is the *old* policy that the
codebase has already moved past.

### HIGH — C1. The motif-database default is now CisBP for zebrafish, JASPAR2024 for human/mouse (revised 2026-05-08)

This is policy drift. `human-curation-review.md` §3.1 (revised
2026-05-08) and `comp_bio_tools.py:90` (`DEFAULT_MOTIF_DB_BY_ORGANISM`)
both encode:

| Organism | Default | Secondary |
|---|---|---|
| zebrafish | **`cisbp`** (CellOracle, 5298 PWMs) | `hocomoco_v12` |
| human | **`jaspar_2024`** | `hocomoco_v12` |
| mouse | **`jaspar_2024`** | `hocomoco_v12` |

Vierstra v2 is **demoted** to "additional option."

The Skill currently teaches:
- Q1 (lines 99–118): "HOCOMOCO v12 is the default" — wrong
- Pitfalls (line 257): "Always cross-check with HOCOMOCO v12 (and
  Vierstra v2 if needed)" — wrong default
- Domain knowledge (lines 224–225): "Vierstra v2 is the broadest and
  is the right fallback" — Vierstra is now demoted
- Worked example (Step B, lines 295–302): demonstrates HOCOMOCO-first
  scan for an MHB design — wrong default for zebrafish (should be
  CisBP)

**This is the most important fix in the batch.** The Skill's
worked-example reasoning trace is the single most-modeled section
(per §4.3 of REVIEW-HANDOFF), and it currently teaches the agent the
wrong default for the headline paper target.

**Fix:**
- Q1: rewrite around the organism-aware policy table.
- Domain knowledge §1: replace "HOCOMOCO covers most of the gap
  families" with "CisBP via CellOracle has 5298 zebrafish PWMs
  including the OTX/EN/GBX/LMX/DMBX/IRX MHB drivers explicitly —
  zebrafish JASPAR coverage gap is closed by CisBP, not by Vierstra."
- Pitfalls: add "Trusting HOCOMOCO v12 alone for zebrafish — CisBP is
  the right default for OTX/EN/GBX/LMX/DMBX/IRX coverage."
- Worked example Step B: rewrite so the senior comp-biologist's
  reasoning starts with CisBP (organism-default) and explicitly
  inspects the CisBP results before deciding whether to cross-check
  HOCOMOCO/Vierstra.
- Update §3.1 trail-of-evidence to keep the JASPAR2024 benchmarking
  carve-out (PR #110 consistency runs) but make it the *exception*,
  not the *rule*.

### MED — C2. Negative-evidence rule conflates two distinct rationales (lines 32–58)

Three reasons given for "absence ≠ absence of binding":
1. Database incompleteness
2. Threshold sensitivity
3. Sequence context (flanking, methylation, chromatin)

Reason 3 is qualitatively different from the first two. (1) and (2)
are PWM/database limitations. (3) is "the in vivo system has factors
the *sequence-only* model can't see" — that's a wider epistemic point
about FIMO as a sequence-only oracle. Suggest splitting:

> "Negative-evidence rule applies on **two axes**:
> - *Database/threshold*: 'no [DB] hit at p<X' could mean the PWM is
>   missing or the threshold is too strict.
> - *Sequence-only oracle*: even a perfect FIMO hit can fail to bind
>   in vivo due to flanking sequence, methylation, or chromatin
>   state — and the converse: a near-miss in FIMO can still be a
>   real in vivo binding site for these reasons.
>
> Phrase findings as 'no [DB] hit at p<X' OR 'sequence-only scan
> finds no candidate motif' — never 'TF X does not bind.'"

### MED — C3. Q5 revise-loop trigger is structurally fine but conflicts with the "be conservative" framing (lines 195–207)

Three blocking conditions are listed (off-target > target, missing
driver TFs across all DBs, naturalness < 0.2). Then:

> "be conservative about blocking. Set has_blocking_issues=True only
> when re-running ISM has a real chance of fixing the problem."

The "missing driver TFs across all DBs" trigger may not be ISM-fixable
either — if HOCOMOCO + Vierstra (or CisBP + JASPAR) all return nothing,
that may be a real signal but it's at least as likely to be database
coverage AND ISM can't fix database coverage. The condition contradicts
its own conservatism rule. Either remove this trigger or reframe it as
a *warning* with a note ("flag for human review; another ISM round is
unlikely to help if all DBs are blind").

### MED — C4. Worked example off-target threshold (Step E, line 327)

> "pax2a-seed has elevated *adaxial cell* activity (~55% of MHB)"

The Skill earlier (Q3, line 156) defines blocking off-target as:

> "off-target activity is 'blocking' when it exceeds the target activity
> OR when an off-target celltype is functionally close to the target"

55% of MHB is below target (so not "exceeds target"). Adaxial is
"functionally close"? No — adaxial is paraxial mesoderm. The worked
example's reasoning calls this "not blocking — adaxial is biologically
distant from MHB" (line 328) which is correct, but contradicts its own
"functionally close" definition unless the Skill clarifies that
"functionally close" means "lineage-adjacent" (telencephalon, hindbrain
proper, neural tube), not "closely-named." Add this distinction
explicitly in Q3.

### MED — C5. The "JASPAR2024 deprecation" framing is unintentional (line 109)

> "JASPAR2024 is only for comparison/benchmarking"

Under the new policy this is *wrong* for human/mouse — JASPAR2024
is the *default*. The Skill paints JASPAR globally negative when the
gap is specifically a *zebrafish* gap. Senior reviewers will read this
and (rightly) push back: "you say JASPAR is bad and we just made it the
human/mouse default."

### LOW — C6. Polygraph + Decima training-data overlap (lines 237–241)

> "Polygraph and Decima share training data."

Verify this — Polygraph naturalness scoring uses its own background
distribution that's not necessarily Decima's training set. If this
claim doesn't trace to a specific document, weaken to "Polygraph
naturalness for Decima-derived sequences may be less informative
than for sequences from external models, since both reflect similar
regulatory grammars." The current phrasing is too strong.

### LOW — C7. `tf_roles.yaml` coverage description (line 245)

> "Coverage is top-50 per organism (zebrafish + human + mouse)"

D-7 in DECISIONS.md says **top-150 across zf+hu+mo**. Either fix the
number to match D-7 (150) or check whether the schema actually changed
since D-7. Current number (50) does not match the spec source.

### LOW — C8. Worked example uses HOCOMOCO + Vierstra for an MHB design (Steps B–C, lines 295–313)

This is a downstream consequence of C1 — fixing C1 fixes this. Noted
separately because future curation may forget to update the worked
example after editing the policy section.

### NIT — C9. The "interpreter, not oracle" framing (line 14) is excellent

This is the kind of role-defining phrase that should be more
prominent. Consider promoting "You are an *interpreter*, not an
*oracle*" to the role frontmatter line so it's the first thing the
agent reads.

---

## PR #121 — `ai-ml-scientist.md` + `model-selection.md`

Two coupled drafts. The model-selection decision tree is solid; the
ai-ml-scientist Skill has the most concrete policy drift after the
comp-biologist.

### HIGH — A1. D-13 contradiction throughout (Q3 + worked example)

The most consequential issue. Q3 (lines 128–149) prescribes:

> "Top 3-5 by predicted target activity. Read your forward-inference
> results from Q2; rank by `target_mean - background_mean`... Take the
> top 3-5. Plus 2 random-seed controls."

This is the *old* D-13 (warm-start ISM from biologist candidates +
2 random controls). The revised D-13 (DECISIONS.md, locked-in
2026-05-07) and the schema docstring (`result.py:933–998`) both say:

> "candidate_predictions — forward-inference scores for each
> endogenous candidate. Report only — these candidates are NOT used
> as warm-starts for ISM. ism_designs — 1–3 separate random-seed ISM
> runs. Each starts from a random 200 bp seed (no biological anchor)."

The worked example (Step E, lines 319–325) explicitly uses
`pax2a-anchored`, `en2a-anchored`, `her5-anchored` as `start_sequence`
arguments to `optimize_sequence` — encoding the wrong contract.

**Fix:**
- Q3: rewrite as "Forward-inference all 10–20 candidates and *report*
  the predictions. Then run 1–3 random-seed ISM jobs (configurable via
  the orchestrator's task brief based on time budget). The two paths
  are orthogonal — no warm-start coupling between biologist candidates
  and ISM seeds."
- Worked example Step E: delete the warm-start runs; replace with 1–3
  random-seed ISM runs. The "compare random-seed ISM to forward-pass
  predictions" framing is what justifies D-13's decoupling — make it
  the *purpose* of the example, not an afterthought.
- Pitfalls: "Warm-starting ISM from biologist candidates — that's the
  *old* D-13; D-13 was revised 2026-05-07 to keep ISM and biology as
  orthogonal evidence streams (avoids basin bias)."

### HIGH — A2. MLPredictionReport example doesn't match the schema (lines 388–429)

The example dict in the Skill teaches the agent the wrong shape.
Discrepancies vs `result.py:933–998`:

| Field shown in Skill | Schema docstring says |
|---|---|
| `candidate_id: "pax2a-anchored"` (str) | `candidate_index: int` (index into BiologistReport.candidates) |
| `seed_source: {"type": "endogenous_warm_start", ...}` (dict) | `seed_source: str` ("random_seed" exclusively in v1) |
| `gap`, `per_celltype_scores`, `wall_time_seconds`, `iterations`, `final_target_mean`, `final_background_mean` | not in schema's documented inner-dict |
| (missing) `top_off_targets: List[Tuple[str, float]]` | required |

The schema is intentionally permissive (`Dict[str, Any]`), so the agent
will succeed in writing this report — but its output will diverge from
what consumers (orchestrator, comp-biologist) expect. Fix:
- Replace the example with the schema-documented inner-dict shape.
- If the Skill author wants to *propose* extending the schema with
  `gap` / `per_celltype_scores`, that's a `result.py` PR — not a Skill
  draft.

### MED — A3. ε=0.01 is presented as the lab default but the code default is 0.1

Skill line 67 (`decima.md`) and line 161 (`ai-ml-scientist.md`'s
worked-example invocation) say:

> "ratio_epsilon: 0.01 — ε=0.01 vs ε=0.1 gives a 5× difference in final
> log_gap for the same seed. ε=0.01 is the lab default."

Code (`zebrafish_decima_tools.py:411`):

```python
def optimize_sequence(..., ratio_epsilon: float = 0.1, ...):
```

The MEMORY.md AutoDesign V9 entries explicitly note ε=0.1 was used in
V3 runs and ε=0.01 was the *next experiment*. The 5× quality difference
the Skill cites means this matters a lot — the agent reading "0.01 is
the default" will pass `ratio_epsilon=0.01` and get a 5× score
difference vs an unmodified call.

**Fix options:**
- Change `decima_tools.py` defaults to 0.01 (the right fix if the lab
  has decided 0.01 is the production default).
- Or: change the Skill to "ε=0.1 is the current code default; ε=0.01
  is the recommended setting for paper-grade runs (5× quality
  improvement) — pass explicitly via `ratio_epsilon=0.01`."

This is the kind of fact that needs *one* source of truth, not two
that disagree.

### MED — A4. Random-seed control wording is now wrong number (Q3, line 142)

> "Plus **2** random-seed controls"

The revised D-13 says **1–3** random ISM runs (configurable). The "2"
number is the *old* spec. Fix: "1–3 random-seed ISM runs (number
configurable by the orchestrator based on time budget)."

### MED — A5. Decima cold-start citation appears precise but its precision drifts (lines 213–217)

> "DanioDecima cold-start is ~28-55 seconds. Subsequent calls are
> ~0.03-0.1 sec... Plan accordingly when batching 20 candidates."

The 50-sec cold-start claim contradicts Q2's earlier statement (line
115) of "~50 seconds per call (cold start) plus ~0.1 s/call once
cached." The mathematical model "50 + 19×0.1 ≈ 52 seconds total" for
20 candidates also contradicts the claim that it's 28-55 seconds (the
50 is mid-range; the wider range 28-55 isn't reflected in the math).
Pick one (28-55 cold + 0.03-0.1 warm) and use it consistently.

### MED — A6. Q4's experiment-vs-objective table conflicts with `prompts.py` source-of-truth (lines 158–166)

The Skill repeats the table but per cross-cutting concern §3 in
DECISIONS.md (review MINOR-3), this table should live in `prompts.py`
as a single source of truth and the Skill should *reference* it, not
duplicate it. Otherwise a future change to the table propagates
incorrectly. Fix: "Per the orchestrator's task brief — the
experiment→objective mapping is in
`src/agenticcre/sdk/prompts.py::EXPERIMENT_OBJECTIVE_MAP` (or wherever
the constant lives). Do not re-decide here."

### LOW — A7. Cross-locus rankings phrasing (lines 218–223)

Same issue as biologist H7. Phrase as "rankings don't transfer; scores
stay in distribution."

### LOW — A8. M4 QC framework hard-fails reference is forward-looking (lines 244–247)

> "Trust the M4 QC framework hard-fails. GC outside [0.30, 0.70],
> homopolymer >10bp, log_gap <0..."

`src/agenticcre/sdk/qc.py` is referenced — check if it actually exists
in the current codebase and whether the thresholds are correct. (The
codebase reference may be aspirational from M4 design; verify before
shipping.)

### LOW — A9. Borzoi vs Decima ISM walltime claim (line 144 in `grelu-borzoi.md`, also referenced here)

"Borzoi ~30-40 min vs Decima ~30 min" — this is a benchmarking claim
that should cite the run that established it. Otherwise the agent
treats it as fact when it may be drifty.

### model-selection.md (lines 1–237)

This is the strongest-written draft in the batch. Two minor concerns:

### MED — M1. Tier 2 routing for "open chromatin / ATAC accessibility" (line 56)

> "User says 'open chromatin' / 'accessibility' → catlas"

CATlas is **human-only**. If the user says "open chromatin" without
specifying organism, the agent will route to CATlas regardless. The
heuristic should be conditional on organism="human" (and the table
already captures this — but the standalone heuristic on line 60–63
should match). Fix: "User says 'open chromatin' / 'accessibility' (and
organism is human) → catlas; (organism is mouse) → use Borzoi-mouse's
ATAC tracks."

### LOW — M2. The `pip install decima` pitfall (lines 167–171) is excellent

This kind of concrete env-level pitfall is exactly what should be in a
Skill. Other Skills could learn from this — most don't have any
infra-level pitfalls.

### LOW — M3. Future model integrations table (lines 184–191) is honest but the AlphaGenome paper citation is "TBD"

Either commit to the citation now (DeepMind preprint exists) or be
specific about *why* it's TBD ("paper not yet released; using
preprint-only references currently"). "TBD" is too vague for a
production Skill.

---

## PR #122 — `decima.md`

Solid per-model production reference. Most issues are factual
inheritances from `ai-ml-scientist.md` (epsilon default, cross-locus
phrasing).

### HIGH — D1. ε=0.01 default contradiction (line 67)

Same as A3 above. The code default is 0.1; the Skill says 0.01 is
"the lab default." The 5× quality difference makes this a real
correctness issue. Pick one and propagate everywhere.

### MED — D2. "Comparable across designs in the same atlas" (line 56) is overstated

> "Units are model-trained activations (not RNA-seq counts directly).
> Comparable across designs in the same atlas; not comparable to gReLU
> or CODA outputs."

"Comparable across designs in the same atlas" is true *with the same
insertion site*, but cross-locus comparison is exactly what the Skill
says doesn't transfer (lines 96–110). Fix: "Comparable across designs
**at the same insertion site**; cross-locus comparisons require
re-prediction at the new locus."

### MED — D3. "DanioDecima checkpoint" naming is correct but the path is fragile (lines 113–116)

> `/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/...`

The path lives in *Mathias's* scratch directory, not a shared/lab path.
Scratch can disappear; this isn't a stable production reference. Either
move the model to a shared path or document the migration plan ("when
Mathias's scratch is cleaned, the canonical path will move to
`/hpc/projects/.../decima_checkpoints/daniodecima_v1/`").

### MED — D4. Atlas size: "304 celltypes × developmental timepoints" (line 30)

The 304 number is presented without source. Verify against the Decima
tasks DataFrame (`zebrafish_decima_tools.py` or the checkpoint's tasks
metadata). If 304 = 304 *(celltype × timepoint)* tuples, say so
explicitly; if 304 is the count of unique celltypes (with the timepoint
axis multiplied in), the math should be transparent. Reviewers will
ask.

### LOW — D5. Pre-PR-C/post-PR-C tool-name confusion (lines 75–94)

The Skill shows both legacy and post-PR-C names, with a "These emit
DeprecationWarning post PR-C" note. PR-C hasn't merged. The Skill
will be confusing during the transition window — the agent may try
`predict_activity(model="decima")` when only `decima_predict` exists.
Fix: add a frontmatter field `requires_pr_merged: PR-C` and a line in
the worked invocation: "**Until PR-C merges, use the `decima_*` legacy
names — `predict_activity` does not yet exist.**"

### LOW — D6. EBFP cargo claim "EBFP cargo is hard-coded" (line 132)

Code shows `cargo_seq` and `fp_name` are user-configurable. "Hard-coded"
is the wrong word; "default but overridable" is accurate. The
constraint is that *DanioDecima was trained on EBFP*, so non-EBFP
cargos may give different predictions — phrase that way.

---

## PR #124 — 3 × gReLU production

These are well-structured per-model references. Findings here are
mostly factual checks against the gReLU integration code.

### MED — G1. Borzoi human track count: 7,611 (`grelu-borzoi.md` line 30)

Verify against `gReLU` 's actual tasks DataFrame. The literature for
Borzoi (Linder et al. 2024) reports ~7,611 human and ~2,608 mouse
tracks for the *production checkpoint*, but gReLU may host a subset.
This is the kind of number a reviewer with gReLU context will check
in 30 seconds — get it right.

### MED — G2. CATlas 204 cell types (`grelu-catlas.md` line 17, 50)

Verify against the gReLU CATlas tasks DataFrame. The Zhang et al.
underlying chromatin atlas (cited at line 161) reports 222 cell types
— if gReLU subsetted to 204, the Skill should note the subsetting
("204 cell types selected for the gReLU integration; full atlas is
222"). Otherwise the discrepancy will surface during a wet-lab
discussion.

### MED — G3. MPRA-Gosai "Smaller training corpus than Borzoi" (`grelu-mpra-gosai.md` line 132–135)

> "MPRA assays cover specific cell-line x condition combinations;
> predictions for out-of-distribution sequences may be less reliable."

This is true but understated. The Gosai et al. MPRA used ~700K
sequences (a lot, but cell-line-specific). Predictions on
out-of-distribution sequences (e.g., zebrafish endogenous regions
re-scored on MPRA-Gosai) are essentially extrapolation. Strengthen:
"Predictions on sequences that don't resemble the K562/HepG2/SKNSH
MPRA training distribution are best treated as exploratory — the model
hasn't seen out-of-distribution regulatory grammars."

### MED — G4. CODA deprecation date mismatch (`grelu-mpra-gosai.md` line 102)

> "Pre-2026-04-23, this functionality lived in coda_tools.py."

Verify the actual deprecation date — `MEMORY.md` says "April 2026" but
not the precise day. If 2026-04-23 is correct, leave it; if guessed,
weaken to "2026-Q2" until verified.

### LOW — G5. Borzoi ISM wall time "30-40 min" (`grelu-borzoi.md` line 73)

Cite the actual benchmark run (date + GPU) so this number is anchored.

### LOW — G6. CATlas "binary-ish output" (`grelu-catlas.md` lines 52, 116)

"Binary-ish" is informal. Either it's binary (per-track sigmoid >
0.5 → accessible) or it's continuous (per-track logit). Pick one
based on what the gReLU CATlas wrapper actually returns.

### LOW — G7. Worked invocation `target_celltype` typing (`grelu-borzoi.md` line 170)

> `target_celltype=["hepatocyte_track_label_1", "hepatocyte_track_label_2"]`

The placeholder track labels are fine for an example, but a senior
reviewer will want to see *real* track names from the gReLU human
Borzoi tasks DataFrame. Replace with two real labels (e.g., the actual
hepatocyte CAGE track names).

---

## PR #125 — 3 × stub Skills

Light-touch review. Stubs are honest about being not-yet-integrated
and appropriately defer to substitutes.

### LOW — S1. `borzoi-standalone.md` substitute logic is right but redundant

Lines 88–92: "Use grelu-borzoi instead." This is the same advice in
the frontmatter (`substitute:` field), the title block, the
"Substitute until integrated" section, AND the references. Five
mentions for one substitution. Trim to two — frontmatter + the
"Substitute" section.

### LOW — S2. `enformer.md`: "Borzoi is the successor" (line 41)

This is conventional wisdom but worth being precise about. Borzoi is
*architecturally similar* to Enformer with longer context and broader
tracks; calling it a "successor" is fine but be aware that some
users will expect the same model from the same lab — Borzoi is from
Calico, Enformer was DeepMind. If the Skill's audience includes
researchers from those communities, adjust framing.

### LOW — S3. `alphagenome.md` honesty is correct (lines 102–104)

> "If the user's task specifically requires variant-effect scoring...
> the answer right now is 'we don't have a great tool for that...'"

This is exactly the "honest framing over confidence" principle in
action. Other Skills could learn from this — most overclaim.

### LOW — S4. "Status: not-yet-integrated" frontmatter

Per D-3 (DECISIONS.md line 20): "Each skill must include a
`status: not-yet-integrated` frontmatter field." All three stubs
have this — good. Verify the production Skills (decima, grelu-*) have
`status: production` for symmetry. They do.

### NIT — S5. `alphagenome.md` paper citation: "TBD"

Same as M3. Either commit to a preprint citation or remove the
`paper:` frontmatter field for now.

---

## Cross-cutting findings (apply to multiple PRs)

These didn't fit neatly into a single PR review.

### X1. The "${SESSION_DIR}" vs "${AGENTICCRE_SLURM_OUTPUT_DIR}" confusion

`biologist.md:312` writes to `${AGENTICCRE_SLURM_OUTPUT_DIR}`.
`comp-biologist.md:74` and `:393` write to
`${AGENTICCRE_SLURM_OUTPUT_DIR}`.
`ai-ml-scientist.md:40, :346, :383` use `${AGENTICCRE_SLURM_OUTPUT_DIR}`
in some places and `${SESSION_DIR}` in worked-example narration.

CLAUDE.md establishes `AGENTICCRE_SLURM_OUTPUT_DIR` as the env var.
DECISIONS.md §5 (Definition of done) says `session_dir/` consistently.
The Skill drafts mix both. The agent will likely figure it out, but
clean this up: pick `${AGENTICCRE_SLURM_OUTPUT_DIR}` everywhere and
use the term "session dir" colloquially.

### X2. Reasoning-protocol section duplicated verbatim across three Skills

`biologist.md:49–59`, `comp-biologist.md:79–91`, `ai-ml-scientist.md:60–76`
all have nearly identical "Reasoning protocol" sections. This is a
candidate for a single shared `reasoning-protocol.md` Skill that the
others reference, vs three copies that drift. (Same for the
"This is guidance, not a recipe" closing block — duplicated 4 times
verbatim.) Extracting the shared text to one place reduces
edit-friction and keeps the message consistent under future revisions.

### X3. The role of `predict_activity` in the biologist Skill

Biologist Skill repeatedly says "no `predict_activity` calls" (D-11
contract). But the *tools that help* lists in Q1–Q4 don't include any
restriction tooling — the agent technically has access to
`predict_activity` via the MCP servers. If the agent decides to call
it anyway despite the prose, nothing prevents it. Consider:
- Hooks-level: PreToolUse hook that blocks `predict_activity` calls
  from the biologist sub-agent.
- Skill-level: explicit "if you find yourself wanting to call
  `predict_activity`, that's a signal to escalate to the orchestrator
  — the ML scientist should do it."

This is more of a defense-in-depth concern than a Skill-content fix,
but worth raising.

### X4. AutoDesign V9 reference is the load-bearing citation for D-13/D-14

The "random seeds beat endogenous" finding (cited 4 times: biologist
H/D-knowledge, ai-ml-scientist H/D-knowledge, decima H/D-knowledge,
DECISIONS.md D-13) is the single most-leveraged piece of evidence in
this batch. It's cited as "MEMORY.md AutoDesign V9 Phase 1 results."
For a paper-grade artifact, this should anchor to a more durable
location — at minimum a `docs/` file that captures the V9 finding in
a citeable form (current MEMORY.md only has a one-line summary).
Otherwise reviewers will ask "show me the data" and the chain ends at
a memory note.

### X5. The "Confidence asymmetry across models" pitfall (model-selection.md lines 207–211)

This is one of the best meta-pitfalls in the batch. Consider
generalizing to a `meta-pitfalls.md` Skill that captures these
domain-independent reasoning hazards (anchoring, confirmation bias,
default-equals-correct, etc.) for the orchestrator and all sub-agents
to consult. Currently it lives only in model-selection where only the
ML scientist sees it.

---

## Recommendations for curation order

If I were doing this curation as a single owner over the next 3–4
hours, I would:

1. **First (60 min):** Fix the three structural defects (D-13
   contradiction across PRs #114/#120/#121; motif-policy drift in
   PR #120; schema mismatch in PR #121). These are the load-bearing
   issues; everything else compounds wrong if these are wrong.

2. **Second (45 min):** Fix the ε=0.01-vs-0.1 disagreement at the
   *code* level (decide whether 0.1 stays as code default or 0.01
   becomes it), then propagate the decision to all three Skills that
   reference it.

3. **Third (30 min):** PR #114 — fix the H2/H3/H4 citation and
   coordinate accuracy items.

4. **Fourth (30 min):** PR #120 — propagate the C1 motif-policy fix
   into the worked example (Step B/C). This is largely mechanical
   once C1 is decided.

5. **Fifth (45 min):** PR #122/#124 — verify track counts (G1/G2),
   atlas size (D4), and walltime claims.

6. **Sixth (15 min):** PR #125 stubs — minor polish only.

The cross-cutting items (X1–X5) can roll into a single CLAUDE.md
update or a follow-up PR.

---

## Final note

The pattern these Skills establish (decision questions → reasoning
trace → worked example → pitfalls → output schema) is the right
shape for a reasoning-substrate document. The drafts are good drafts.
The issues above are mostly the inevitable consequences of *fast-moving
spec changes* (D-13 was revised mid-drafting; motif policy was revised
the day after most drafts were written) catching up with documents
that haven't yet caught up. Fixing these is mechanical curation, not
structural rework.

The single most important Skill in the batch is the comp-biologist's —
it carries the negative-evidence rule, which is the most consequential
piece of guardrail content. The negative-evidence rule itself is well-
written and load-bearing; preserve it. Just bring the surrounding
database policy in line with the codebase.

---

## Suggested actions

Concrete next steps, ordered so that upstream decisions unblock
downstream curation. The first three items are **PI decisions** that
no drafter can make alone — they're invariants the Skills then encode.

### Phase 0 — Decisions that must be made before any drafter can act

**A0.1. Lock `ratio_epsilon` default at the code level** *(unblocks A3, D1)*

- Decision: is the production `ratio_epsilon` default **0.1** (current
  code) or **0.01** (what three Skills currently teach)?
- Per `MEMORY.md` AutoDesign V9, ε=0.01 yields 5× quality improvement
  for paper-grade runs. If 0.01 is the answer:
  - Open a small PR changing `zebrafish_decima_tools.py:411` and any
    other call sites where `ratio_epsilon=0.1` is hard-coded.
  - Add a regression test that the default is 0.01 and that calling
    with no `ratio_epsilon` produces ε=0.01 in the trajectory CSV
    metadata.
  - Then update the three Skills (decima.md:67, ai-ml-scientist.md:161
    worked invocation, biologist.md as needed) to drop "ε=0.01 is the
    lab default" and just show the ε=0.01 example without contradicting
    the code.
- If 0.1 stays the code default: change the Skill text to "ε=0.1 is
  the current code default; **explicitly pass `ratio_epsilon=0.01`
  for paper-grade runs** (5× quality improvement per AutoDesign V9)."

**A0.2. Confirm the revised D-13 is locked** *(unblocks H1, A1, A4)*

- Decision: is the **revised D-13 (2026-05-07)** the binding contract,
  i.e., forward-pass-only on biologist candidates + 1–3 independent
  random-seed ISM runs with no warm-start coupling?
- The schema (`result.py:933–998`) and DECISIONS.md both encode this.
  The Skill drafts encode the *old* D-13.
- If revised D-13 stands: proceed with Phase 2 fixes below.
- If the lab now wants warm-start ISM as a *configurable option*
  (e.g., for a comparison experiment): that's a schema change too,
  not just a Skill change — open a separate PR to extend
  `MLPredictionReport.ism_designs[].seed_source` enum to allow
  `"endogenous_warm_start"` and document when each variant is used.

**A0.3. Confirm the revised motif policy is binding** *(unblocks C1, C5, C8)*

- Decision: is the **2026-05-08 revised motif policy** (CisBP for
  zebrafish, JASPAR2024 for human/mouse, Vierstra demoted) the
  binding production policy?
- The tool `fimo_scan` (`comp_bio_tools.py:90`) already implements
  this, so divergence is already cost.
- If yes: PR #120 needs a major rewrite of Q1, Domain knowledge,
  Pitfalls, and the worked example (specific text below).
- If the lab wants to revisit (e.g., reinstate HOCOMOCO as a stronger
  primary): change the policy doc and the tool together, not the
  Skill.

### Phase 1 — Per-PR fixes (apply after Phase 0 decisions)

**A1.1. PR #114 — biologist.md** (~30 min once decisions are made)

| Action | Where | What to change |
|---|---|---|
| Fix D-13 contract phrasing | line 44 | Replace "they will add 2 random seeds alongside your top candidates for ISM" with "Per the revised D-13 contract, the ML scientist runs 1–3 independent random-seed ISM jobs *and* forward-pass-scores all your candidates separately. Your candidates are not used as ISM warm-starts. This is by design — random-seed ISM is uncorrelated with biological grounding, giving the comp-biologist orthogonal evidence streams." |
| Cite the cell-count threshold | Q1 lines 67–71 | Either anchor "~50" to a doc/PMID or weaken to "low cell counts (rare or under-represented celltypes) → flag uncertainty in the report." |
| Anchor or weaken the composite ranking weights | Q4 lines 137–141 | Add: "These weights (0.5/0.3/0.2) are an initial choice from D-12; sensitivity analysis is open work. They are recorded per-candidate in `provenance` so the comp-biologist can re-rank." |
| Fix or label the pax2a coordinate | line 329 | Pax2a is on chr13 in GRCz11, not chr16. Either correct the example or label "(coords illustrative; verify before use)." |
| Add locus-mismatch pitfall | line 211 | Append: "❌ **Pulling ATAC peaks from a locus that doesn't match the user's downstream construct.** Locus matters more than people think (see cross-locus rule above); verify the intended insertion site before extracting peaks." |
| Soften cross-locus claim | lines 175–178 | Replace "do NOT generalize" with "Cross-locus *rankings* don't transfer (Spearman ρ ≈ 0); scores stay in distribution but the specific sequence that wins at chr4 won't be the winner at pIGLET14a." |
| Add a "good vs templated reasoning" example | after line 59 | One-paragraph contrast so the agent has an exemplar (not a recipe). |

**A1.2. PR #120 — comp-biologist.md** (~75 min — biggest fix)

| Action | Where | What to change |
|---|---|---|
| Rewrite Q1 around organism-aware policy | lines 99–118 | Replace the HOCOMOCO-first framing with the revised table: zebrafish→`cisbp`; human/mouse→`jaspar_2024`; HOCOMOCO/Vierstra explicitly selectable as secondaries. Reference `human-curation-review.md` §3.1 (revised 2026-05-08) and `comp_bio_tools.py:DEFAULT_MOTIF_DB_BY_ORGANISM`. |
| Update the JASPAR2024 framing | line 109, line 215 | Remove "JASPAR2024 is only for comparison/benchmarking" — that's wrong for human/mouse. Replace with "JASPAR2024 is the default for human and mouse (broad mammalian coverage); for zebrafish, the JASPAR coverage gap on MHB drivers is closed by CisBP, not by Vierstra." |
| Promote CisBP in domain knowledge | lines 215–225 | Replace the Vierstra-as-fallback paragraph with: "CisBP via CellOracle ships 5298 zebrafish PWMs including the OTX/EN/GBX/LMX/DMBX/IRX MHB drivers explicitly — this closes the JASPAR coverage gap for zebrafish anterior-neural designs. HOCOMOCO v12 remains a useful secondary scan for cell-line-specific contexts." |
| Update pitfalls list | lines 257, 272 | Replace "Always cross-check with HOCOMOCO v12 (and Vierstra v2 if needed)" with "For zebrafish: trust CisBP first (default); cross-check HOCOMOCO/Vierstra/JASPAR as secondaries when CisBP returns ambiguous hits or when benchmarking." |
| Rewrite worked example Step B | lines 295–302 | Senior comp-biologist starts with `fimo_scan(... motif_db="cisbp", ...)` for the zebrafish MHB design (the default). Vierstra/HOCOMOCO appears as a *secondary* cross-check, not the primary. Step C cross-check becomes: "CisBP found OTX2/PAX2/EN/GBX/LMX/IRX hits across the 5 sequences — confirms MHB drivers are present. Cross-check with HOCOMOCO v12 to see if any cell-line-specific TFs surface that CisBP missed." |
| Split negative-evidence rule into two axes | lines 32–58 | Reorganize per C2 above: (1) database/threshold limitations, (2) FIMO is sequence-only and ignores in-vivo factors. Two distinct epistemic warnings. |
| Tighten Q5 revise-loop conservatism | lines 195–207 | Remove or reframe "Expected celltype-specific TFs are missing across all sequences AND across all motif databases" as a *warning*, not a blocker — ISM cannot fix a database coverage gap. |
| Reconcile worked example off-target reasoning | line 327 + Q3 line 156 | In Q3 add: "*Functionally close* means lineage-adjacent (e.g., for MHB: hindbrain proper, neural tube, telencephalon), not similarly-named." That makes the worked example's "adaxial is biologically distant" call internally consistent. |
| Soften Polygraph/Decima training-data overlap claim | lines 237–241 | "Polygraph and Decima share training data" → "Polygraph naturalness for Decima-derived sequences may be less informative than for sequences from external models, since both reflect similar regulatory grammars (verify training-set overlap before citing in the manuscript)." |
| Fix tf_roles.yaml coverage number | line 245 | "top-50" → "top-150 across zebrafish + human + mouse" per D-7 (or update D-7 if 50 was the actual final scope). |

**A1.3. PR #121 — ai-ml-scientist.md + model-selection.md** (~60 min)

| Action | Where | What to change |
|---|---|---|
| Rewrite Q3 around revised D-13 | lines 128–149 | Replace warm-start ISM framing with: "Forward-inference all 10–20 candidates and *report* the predictions (no ISM warm-start). Run **1–3 independent random-seed ISM jobs** (configurable via the orchestrator's task brief based on time budget). Per AutoDesign V9 finding (`random_seed_008` matched/beat `en2a` for MHB), the two paths are kept orthogonal so the comp-biologist sees uncoupled evidence streams." |
| Update worked-example Step E | lines 319–325 | Delete the warm-start runs. Replace with 1–3 random-seed ISM runs. The compare-to-forward-predictions framing in Step F should be the *example's purpose*: "the comp-biologist will be able to compare random-seed ISM scores to the biologist's candidate scores and assess whether warm-starting would have helped." |
| Add a pitfall on warm-starting | lines 250–273 | "❌ **Warm-starting ISM from biologist candidates.** That's the *old* D-13. The revised D-13 (2026-05-07) keeps biological grounding (forward-pass scoring) and design-space exploration (random-seed ISM) as orthogonal evidence streams. Don't couple them." |
| Replace MLPredictionReport example with schema-true shape | lines 388–429 | Match `result.py:933–998` exactly. `candidate_id`→`candidate_index` (int); `seed_source` as string (`"random_seed"`); add `top_off_targets`; drop `gap`/`per_celltype_scores`/`wall_time_seconds`/`iterations` unless the schema is being extended (separate PR). |
| Update random-count from "2" to "1–3" | line 142, line 257 | Match revised D-13. |
| Reconcile Decima cold-start numbers | lines 115, 213 | Pick one range. Suggest: "cold start ~28–55 sec on H200; subsequent calls ~0.03–0.1 sec when warm." Update worked example math accordingly. |
| Make experiment→objective table reference instead of duplicate | lines 158–166 | Remove the table; replace with one sentence: "The orchestrator supplies the objective per the experiment→objective mapping in `src/agenticcre/sdk/prompts.py` (single source of truth — do not re-decide here)." |
| Soften cross-locus phrasing | lines 218–223 | Same as biologist H7 — "rankings don't transfer; scores stay in distribution." |
| Verify M4 QC framework reference | lines 244–247 | Confirm `src/agenticcre/sdk/qc.py` exists and the thresholds (GC, homopolymer, log_gap) match what's there. If not yet implemented, label as "M4 framework, not yet wired into the agent loop." |
| Conditionalize Tier 2 ATAC heuristic on organism | model-selection.md line 56 + 60 | Make CATlas-routing conditional on `organism="human"`. Add explicit mouse fallback to Borzoi-mouse ATAC tracks. |

**A1.4. PR #122 — decima.md** (~30 min, mostly inherits from A1.3)

| Action | Where | What to change |
|---|---|---|
| Apply the ε=0.01/0.1 decision from Phase 0 A0.1 | line 67 | Update Skill text to match the code default. |
| Tighten "comparable across designs" | line 56 | "Comparable across designs **at the same insertion site**." |
| Document checkpoint-path migration plan | lines 113–116 | Add a one-line note: "Currently in Mathias's scratch; planned move to `/hpc/projects/.../decima_checkpoints/daniodecima_v1/`. Track in issue #TBD." |
| Verify atlas size 304 | line 30 | Cross-check against the Decima tasks DataFrame. If 304 = celltype × timepoint count, say so explicitly: "304 (celltype × timepoint) tasks across N celltypes × M timepoints." |
| Add transition-window note for tool names | lines 75–94 | Add a callout: "**Until PR-C merges, use the `decima_*` legacy names.** `predict_activity(model="decima")` will not exist until PR-C ships." |
| Replace "hard-coded" with "default but overridable" | line 132 | EBFP is the trained-on cargo; the parameter is overridable. The constraint is reproducibility, not API rigidity. |

**A1.5. PR #124 — gReLU production trio** (~45 min — verification work)

| Action | Where | What to change |
|---|---|---|
| Verify track counts | grelu-borzoi.md line 30 | Cross-check 7611/2608 against the gReLU tasks DataFrame as it exists today. Anchor to a checkpoint hash or release tag. |
| Verify CATlas cell-type count | grelu-catlas.md line 17, 50 | 204 vs Zhang et al. paper's 222 — if subsetted, note the subsetting. |
| Strengthen MPRA OOD warning | grelu-mpra-gosai.md lines 132–135 | "Predictions on out-of-distribution sequences (e.g., zebrafish endogenous regions re-scored on MPRA-Gosai) are essentially extrapolation. Treat as exploratory." |
| Verify CODA deprecation date | grelu-mpra-gosai.md line 102 | Confirm 2026-04-23 against `coda_tools.py` header. |
| Replace placeholder track labels | grelu-borzoi.md line 170 | Use real gReLU human Borzoi track names. |
| Anchor walltime claims | grelu-borzoi.md line 73, grelu-catlas.md line 65 | Cite the run (date + GPU) that established the number, or label "rough estimate, not benchmarked." |
| Pick "binary" or "continuous" for CATlas output | grelu-catlas.md lines 52, 116 | Match what the gReLU CATlas wrapper actually returns. |

**A1.6. PR #125 — stub Skills** (~20 min)

| Action | Where | What to change |
|---|---|---|
| Trim redundant "use grelu-borzoi" mentions | borzoi-standalone.md lines 18–19, 64–75, 88–92, 99 | Frontmatter + "Substitute" section is enough; drop the in-text repetitions. |
| Loosen "Borzoi is the successor" framing | enformer.md line 41 | "Borzoi has broader track coverage and active maintenance via gReLU; we treat it as the de-facto Enformer replacement for AgenticCRE designs." |
| Commit to or remove "TBD" paper citations | alphagenome.md frontmatter, model-selection.md line 187 | Cite the DeepMind preprint or remove the field. |

### Phase 2 — Cross-cutting cleanups (after Phase 1 lands)

**A2.1. Pick one env-var name for session output** *(addresses X1)*

`${SESSION_DIR}` and `${AGENTICCRE_SLURM_OUTPUT_DIR}` appear
inconsistently across all three role Skills. Pick the canonical one
(CLAUDE.md uses `AGENTICCRE_SLURM_OUTPUT_DIR`) and grep-replace
across all Skills.

**A2.2. Extract shared sections to shared Skill files** *(addresses X2)*

The Reasoning protocol and "This is guidance, not a recipe" closing
block are duplicated near-verbatim 3× and 4× respectively. Either:
- Extract to `shared/reasoning-protocol.md` + `shared/anti-recipe.md`
  and have each role Skill import / reference them.
- Or keep duplicated but add a single source-of-truth comment so
  future drafters know they should be kept synchronized.

**A2.3. Add hooks-level enforcement of D-11 (no `predict_activity` from biologist)** *(addresses X3)*

Defense in depth — relying on prose alone won't stop a confused
agent. PreToolUse hook in the biologist sub-agent loop that blocks
calls to `predict_activity` (or returns a redirecting error message
that suggests escalating to the orchestrator).

**A2.4. Promote AutoDesign V9 finding to a citable doc** *(addresses X4)*

The "random seeds beat endogenous" claim is cited 4× and is the
load-bearing rationale for D-13 and D-14. `MEMORY.md`'s one-line
summary is fragile. Create
`docs/research/autodesign-v9-random-vs-endogenous.md` summarizing the
V9 Phase 1 results with the actual log_gap numbers, the seed indices,
and a link to the SLURM job logs. Then update all 4 citations to
point at this doc.

**A2.5. Generalize meta-pitfalls** *(addresses X5)*

The "Confidence asymmetry across models" pitfall in
`model-selection.md` is the kind of meta-reasoning hazard that all
roles should see. Consider extracting to `shared/meta-pitfalls.md`
covering: confidence asymmetry, default-equals-correct,
recency/anchoring bias, citation-density bias.

### Phase 3 — Pre-merge verification (final pass)

Before any PR merges:

- [ ] Run `grep -n '^!\`' docs/design/skill-drafts/**/*.md` — must
  return 0 (bwrap-safety per `feedback_skill_bwrap.md`).
- [ ] Validate frontmatter parses on every Skill (a CI check would be
  better; manual `python -c "import yaml; ..."` is the minimum).
- [ ] Round-trip the example JSON in each Skill through the
  corresponding dataclass (`BiologistReport.from_json`,
  `MLPredictionReport.from_json`, etc.) — should not raise.
- [ ] grep for hard-coded `decima_predict` / `decima_optimize` in
  Skills and label as "pre-PR-C legacy name" or replace with
  post-PR-C names + transition note.
- [ ] Read each Skill's worked example end-to-end and ask: "would a
  senior practitioner in this role nod along?" If not, rewrite that
  section.

### Optional Phase 4 — Stretch goals (post-paper)

- [ ] Sensitivity analysis on D-12 composite weights (0.5/0.3/0.2)
  — does the ranking change materially with 0.4/0.4/0.2?
- [ ] Add a per-Skill `last_curated: YYYY-MM-DD` frontmatter field
  so reviewers can spot stale Skills.
- [ ] Add a `cross_references:` frontmatter field listing other
  Skills that depend on this one (per the §4 cross-skill awareness
  proposal in CLAUDE.md P1 Tasks).

---

### Estimated effort to complete curation

Phase 0 decisions: **~30 min of PI thinking** (mostly to confirm what's
already locked).
Phase 1 fixes: **~4 hours of drafting** (PI or delegated drafter,
working from the table-form action items above).
Phase 2 cross-cuts: **~2 hours**, can roll into a follow-up PR.
Phase 3 verification: **~30 min**.
**Total: ~7 hours, compatible with PI's 3–4 hour estimate in §9 of
the handoff if Phase 0 + Phase 1 are prioritized first.**

— end of review —
