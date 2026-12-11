# Human-Curation Review Policy

> **Corrections before you read this.** This document ships because shipped code, a shipped
> skill and a test cite it as the authority for their own behaviour, and they call parts of it
> binding: `src/agenticcre/sdk/prompts.py`, `src/agenticcre/sdk/tools/comp_bio_tools.py`,
> `src/agenticcre/mcp/analysis_server.py`, `src/agenticcre/skills/comp-biologist/SKILL.md`,
> `src/agenticcre/skills/biologist/SKILL.md`, `src/agenticcre/skills/ai-ml-scientist/SKILL.md`,
> `src/agenticcre/skills/model-selection/SKILL.md` and `tests/unit/test_fimo_scan.py`. One
> bound applies.
>
> - **Sections 3 and 4 are the live part.** §3.1, §3.2, §3.3 and §4.2 are what the citations
>   above point at. §3.2 is the negative-evidence policy and it is binding on motif-scan
>   reporting.

> **Purpose:** standing checklist of artifacts in the AgenticCRE codebase
> that contain *human-curated knowledge* (Skills, prompts, TF roles,
> motif policies, domain-knowledge blocks) and therefore carry bias /
> mistake risk. Curated knowledge is essential — but stale, biased, or
> overconfident knowledge will silently shape every agent run that loads
> it.
>
> **Read this when:** opening a PR that adds or modifies any artifact
> below; reviewing a PR labeled `[SKILL.md REVIEW REQUESTED]`; preparing
> for a wet-lab or paper milestone where the agent's outputs need to be
> defensible.
>
> **Last updated:** 2026-05-07
> **Owner:** the project maintainer curates; agents draft.
> **Companion:** the role-based agent refactor decision record, which is not part of the
> public release.

---

## 1. Why this exists — the bias risk

Every artifact listed below shapes the agent's reasoning at runtime:

- **SKILL.md files** are loaded into a sub-agent's prompt — the agent
  reasons *from* the facts and decision frameworks they encode.
- **`tf_roles.yaml`** is read by `classify_tfs` — the agent treats its
  classifications as ground truth when interpreting motif scans.
- **Decision tables in `prompts.py`** (e.g., experiment → objective
  function mapping) gate the agent's choice of optimizer.
- **Stub Skills** (Borzoi / Enformer / AlphaGenome) explicitly tell the
  agent "not yet integrated" — but a poorly-worded stub could mislead
  the agent into trying to use them.

Three failure modes:

1. **Bias from author's perspective.** A biologist who studies neural
   development may underweight hematopoietic markers in a curated TF
   list; an ML scientist may overemphasize DanioDecima vs gReLU
   trade-offs.
2. **Stale knowledge.** Lab benchmarks update; literature evolves.
   A SKILL.md that cites a 2024 paper may miss a 2026 retraction.
3. **Overconfidence in negative evidence.** The most insidious case
   for this project: TF motif databases are *incomplete*, so "no
   motif found" does NOT mean "no TF binding here." See §3 below.

The mitigation is **explicit human review** before any of these
artifacts ship to a paper-grade run. This file sets the policy and
the principles for that review.

---

## 3. Motif-mapping policy (decision-grade — affects PR-E.2)

This section captures architectural guidance for the comp-biologist
agent's motif-mapping behavior. **Treat as a binding decision** for
when PR-E.2 is scoped, even though it does not yet have a numbered
D-X in DECISIONS.md.

### 3.1 Default motif database (revised 2026-05-08): organism-aware

The original policy made HOCOMOCO v12 the global default with
Vierstra v2 as fallback. **Revised 2026-05-08** based on PI input
(rationale: JASPAR is the more widely-cited mammalian standard, and
CellOracle ships CisBP zebrafish PWMs that fill JASPAR's MHB-driver
gap directly):

| Organism | Default `motif_db` | Secondary | Additional option |
|---|---|---|---|
| zebrafish | **`cisbp`** (CellOracle) | `hocomoco_v12` | `vierstra_v2`, `jaspar_2024` |
| human | **`jaspar_2024`** | `hocomoco_v12` | `vierstra_v2` |
| mouse | **`jaspar_2024`** | `hocomoco_v12` | `vierstra_v2` |

`fimo_scan` resolves the default automatically when called with
`motif_db=None` (the default in the function signature). The
metadata field `motif_db_default: bool` indicates whether the default
kicked in, so downstream consumers know.

**Why CisBP for zebrafish:**
- 5,298 PWMs (vs. ~few hundred zebrafish-relevant in JASPAR2024 by
  ortholog inference).
- Native zebrafish coverage including OTX/EN/GBX/LMX/DMBX/IRX MHB
  drivers — exactly the MHB-driver families that JASPAR2024 covers
  poorly (see §3.2).
- Shipped with CellOracle (path: `<celloracle data>/motif_data/`).
  Wire via env var `AGENTICCRE_CISBP_PWM_DIR`.
- Two-file format: `CisBP_ver2_Danio_rerio.pfm` (FASTA-like PFM) +
  `CisBP_ver2_Danio_rerio.motif2factors.txt` (paralog/heterodimer
  mapping; 877 unique zebrafish TFs across the 5,298 motifs).

**Why JASPAR2024 for human / mouse:**
- Community standard with broad mammalian TF coverage; reproducible
  reference for any reviewer who wants a second opinion.
- HOCOMOCO v12 still available as a secondary option (more
  fine-grained cell-line-specific scans when needed).

**Vierstra v2 demoted** to "additional option" — still selectable
explicitly but no longer the recommended fallback. The codebase keeps
the env var (`AGENTICCRE_VIERSTRA_V2_PWM_DIR`) and helpful error path.

**CisBP for human / mouse**: not yet wired. CellOracle ships
`CisBP_ver2_Homo_sapiens.pfm` and `CisBP_ver2_Mus_musculus.pfm` files
that could be added later; today the tool raises `ValueError` when
`motif_db="cisbp"` is requested for a non-zebrafish organism. The
`MOTIF_DB_ORGANISM_SUPPORT` dict gates this check — extending to
human/mouse is just an entry update + filepath wiring.

**Trail of evidence (PR #110)** — for benchmarking consistency with
the Pareto-master MHB analysis (which used JASPAR2024), explicitly
pass `motif_db="jaspar_2024"` even when running on zebrafish. The
`motif_db_default=False` flag in the response metadata distinguishes
intentional consistency runs from production scans using the new
defaults.

### 3.2 Negative evidence is NOT absence of binding

The single most important caveat the comp-biologist agent must encode
in its reasoning when reporting motif-scan results.

**The trap:** an agent that scans a sequence with FIMO and finds no
hits for TF X might conclude "TF X does not bind this sequence." That
conclusion is wrong on three independent grounds:

1. **Database incompleteness.** No motif database covers all TFs. If
   TF X has no motif PWM in HOCOMOCO v12, scanning will return
   nothing — but TF X may bind via:
   - A motif that's not yet in the database
   - A composite / heterodimer motif (e.g., AP-1 vs JUN/FOS subunits)
   - Cooperative binding with a partner whose motif IS in the database
   - Indirect tethering through a chromatin-bound partner
2. **Threshold sensitivity.** FIMO at p=1e-4 misses weak binding sites
   that may still be biologically meaningful. The default threshold
   is a coverage trade-off, not ground truth.
3. **Sequence context.** A perfect motif match in vivo can fail to
   bind due to flanking sequence, methylation, or open-chromatin
   state — none of which a sequence-only scan captures.

**What the comp-biologist agent's `comp-biologist/SKILL.md` MUST encode:**

- A "negative evidence" section that explicitly tells the agent:
  *"Absence of a motif hit means absence of a hit at our chosen
  threshold against our chosen database. It does NOT mean the TF
  cannot bind. Phrase findings as 'no [DB] motif hit at threshold X'
  rather than 'TF X does not bind.'"*
- A pattern for *positive* evidence: when motifs ARE found, list
  the database, threshold, and any caveats (e.g., overlap with
  repetitive elements, low-complexity regions).
- Explicit guidance to cross-check against multiple databases when
  the design is for a TF family with known JASPAR gaps (the MHB
  driver families above).

**What the `classify_tfs` MCP tool MUST encode:**

- Returning `class: unknown` when the TF is missing from
  `tf_roles.yaml` is preferable to fabricating a classification.
- The tool's output should include a `database_coverage` field
  noting which DBs were consulted, so the agent's reasoning can
  include the caveat.

### 3.3 Required propagation

When PR-D drafts `comp-biologist/SKILL.md`, the negative-evidence
caveat must appear in:
- The role description (the agent is an *interpreter*, not an oracle).
- The decision questions section (motif-scan questions must include
  "what database, at what threshold, with what coverage caveats?").
- The pitfalls section (don't conclude "TF X doesn't bind" from a
  negative scan).
- The worked example (show the senior-comp-biologist phrasing
  positive AND negative findings correctly).

When PR-E.2 implements `fimo_scan`, the tool's docstring + return
schema must support this caveat (e.g., return both the hit list AND
the database / threshold / coverage metadata).

---

## 4. Review principles — what to look for

When the PI (or a designated reviewer) sits down to curate one of the
artifacts above, look for these:

### 4.1 In every artifact

- **Sources cited.** Every claim should trace to a paper, lab benchmark
  doc, or curated marker list. "Domain knowledge" without citations is
  a vibe.
- **Anti-recipe disclaimer.** SKILL.md files must end with the
  "guidance, not a recipe" framing per the M1-domain contract.
- **Anti-overconfidence framing.** Especially in negative-evidence
  cases (no motif found, no DE hit) — see §3.
- **`status: ` frontmatter** on Skill drafts and stub Skills (per D-3).

### 4.2 In SKILL.md files specifically

- **Decision questions, not numbered steps** (see `biologist.md`
  draft for the template).
- **Domain knowledge anchored to lab benchmarks** with file links.
- **Worked example** showing reasoning, not just outputs. This is the
  single most important section — the agent will model its reasoning
  on it.
- **bwrap/RHEL8 safety**: zero `` !`backtick` `` patterns; use explicit
  Bash tool call instructions.

### 4.3 In `tf_roles.yaml` specifically

- **Classification methodology defensible.** Each `celltype-specific`
  TF should have either a marker-gene reference or a knockout/morpholino
  paper showing required-for-identity.
- **Citations real.** Hallucinated PMIDs are worse than empty
  `citations: []`.
- **Cell-type names match** Decima/gReLU canonical taxonomy. A name
  that doesn't appear in `decima_list_celltypes()` is unusable
  downstream.
- **Coverage gaps documented** in `tf-roles-schema.md` §"Open issues".

### 4.4 In domain-knowledge blocks (e.g., `REGULATORY_DESIGN_KNOWLEDGE`)

- **No prescriptive tool sequences.** Knowledge ≠ recipe. Per M1-domain.
- **Facts have citations.** Anchored to lab benchmark docs in the repo.
- **No untested model claims.** "Decima predicts X" should reference
  a benchmark we've actually run.

---

## 5. How biases creep in (be on guard)

### 5.1 Author bias

- A drafter who recently worked on hematopoietic design will reach
  for hematopoietic examples. The reviewer should ask: *"Is this
  example representative, or just recent for the author?"*
- Opus's own training data is a lens. Where Opus is more confident
  about, say, mouse cardiac TFs vs zebrafish notochord TFs, that
  asymmetry shows up in drafted SKILL.md content. Cross-check
  against lab benchmarks rather than treating Opus as authoritative.

### 5.2 Database coverage bias

- See §3 — JASPAR coverage gap is a documented case. Generalize:
  any database the agent treats as ground truth could be incomplete.
- When in doubt, prefer multiple databases or report results with
  explicit DB-level provenance.

### 5.3 Cell-type taxonomy bias

- Decima's atlas reflects the Zebrahub multiome's clustering choices.
  Cell types that are under-represented in the training set will be
  predicted noisily. The biologist agent's "Q1 — is the celltype
  well-characterized?" check is the line of defense — make sure it
  fires.

### 5.4 Citation density bias

- Highly-studied TFs (GATA1, MYOD, OCT4) have hundreds of papers.
  Less-studied but functionally important TFs (e.g., DMBX1)
  have fewer citations and are easier to misclassify or omit.
- A literature score that ranks by hit count systematically
  underweights the rare drivers. The biologist agent's composite
  ranking (D-12) addresses this with the DE + ATAC components, but
  it's worth a flag.

### 5.5 Recency bias

- Lab benchmark docs are dated. AutoDesign V9 results from April 2026
  won't reflect any V10 work. SKILL.md content and `tf_roles.yaml`
  citations should be re-checked at major refactor points.

---

## 6. When in doubt — fail loud, not silent

The single most useful posture for a curated-knowledge artifact under
review: **prefer making the agent's reasoning visible over making it
"clean."** A SKILL.md that says

> "I'm not sure whether this TF is celltype-specific in zebrafish at
> 16hpf — proceed with caution and report uncertainty in your notes."

is more useful than one that says

> "TF X is a celltype-specific marker for celltype Y."

The first preserves auditability. The second creates a confident-looking
output that may be wrong.
