# Role-Based Agent Refactor — Handoff to Claude Code

> Handoff document for refactoring `agenticCRE` from task-typed specialists
> (design / analysis / validation) to **role-based agents** (biologist /
> AI-ML scientist / computational biologist) coordinated by an orchestrator.
> This is the architecture that will be depicted in **Fig. 1** of the
> AgenticCRE manuscript (*Nature Methods* Brief Communication).
>
> **Working branch:** `agenticCRE-main`
> **Author of plan:** Yang Joon Kim (decisions confirmed 2026-05-06)
> **Estimated scope:** Self-contained refactor; no breaking changes to the
> public `AgenticCREAgent.run()` API.

---

## 1. Why this refactor

The current three-specialist split (`design-specialist`, `analysis-specialist`,
`validation-specialist`) is organized by **task type**. The new split is
organized by **scientific role**, which:

1. Maps cleanly to how a real wet-lab project is staffed (biologist → ML
   scientist → computational biologist), making the system legible to
   reviewers.
2. Produces discrete, auditable per-agent reports that compose into a final
   `MasterReport` — directly supporting the manuscript's "responsible agentic
   design" framing.
3. Removes the "design vs analysis" ambiguity that currently forces tools
   like `decima_predict` to live in two specialist toolboxes.

The framing rule (preserved from project memory): the agent is a
**coordinator**, not an autonomous designer. Never use "AI scientist"
phrasing in publication-facing artifacts (acceptable in code/internal docs).

---

## 2. Current state (as of 2026-05-06)

```
Orchestrator (claude-sonnet-4-5)
  ├── design-specialist        — 12 MCP tools (prediction + optimization)
  ├── analysis-specialist      — 14 MCP tools (analysis + prediction)
  └── validation-specialist    —  7 MCP tools (prediction + analysis subset)

MCP servers (stdio, in-process):
  prediction (5):    decima_predict, decima_filter_tasks, decima_list_celltypes,
                     coda_predict, coda_list_celltypes
  optimization (10): decima_optimize, similarity_optimize, get_similarity_weights,
                     multi_init_optimize, compare_candidates, rank_candidates,
                     coda_optimize, ledidi_edit, ledidi_optimize,
                     ledidi_compare_to_ism
  analysis (12):     jaspar_scan, get_jaspar_motif_info, summarize_motif_hits,
                     tfmodisco_discover, interpret_tfmodisco_results,
                     validate_motifs, get_known_markers, compare_to_literature,
                     polygraph_score, compare_naturalness, motif_scan,
                     motif_interpret
  discovery (12):    atlas_search, atlas_info, atlas_check_local, atlas_download,
                     list_available_species, atac_check_availability,
                     atac_peaks_near_tss, refine_promoter_boundaries,
                     de_analysis, list_available_celltypes, extract_promoters,
                     get_tss_coordinates
```

Key files: `src/agenticcre/agent.py`, `src/agenticcre/sdk_agents.py`,
`src/agenticcre/mcp/*.py`, `src/agenticcre/sdk/result.py`,
`src/agenticcre/sdk/prompts.py`.

---

## 3. Target architecture

```
Orchestrator (claude-sonnet-4-5)
  ├── biologist-agent              — discovery + prediction (read-only)
  ├── ai-ml-scientist-agent        — prediction + optimization
  └── comp-biologist-agent         — analysis + prediction (read-only)
```

`validation-specialist` is **retired**. Its responsibilities (re-predict QC,
naturalness check, motif validation) fold into `comp-biologist-agent`.

### 3.1 Orchestrator — clarification spec

Replace open-ended "ask if unclear" with a **fixed clarification block** using
`AskUserQuestion`. The four questions and their downstream effects:

| Question | Choices | Drives |
|---|---|---|
| Organism | zebrafish, human, mouse | model selection, atlas, ATAC source |
| Target celltype + timepoint | free text | Biologist's atlas query |
| Downstream experiment | in situ HCR · transgenic reporter (Tol2/pIGLET) · MPRA · lightsheet imaging · other | objective function selection |
| Specificity tolerance | strict · balanced · permissive | optimization stopping criterion |

The experiment answer maps to objective function via a small decision table
in the orchestrator prompt:

| Experiment | Default objective | Why |
|---|---|---|
| in situ HCR | `log_gap` (high specificity weight) | binary readout, no quantification |
| transgenic reporter | `log_gap` | balanced — most common case |
| MPRA | `similarity_weighted` | preserve native context |
| lightsheet imaging | `log_gap` | per the MHB benchmark result |
| other | `log_gap` (ask user to confirm) | safe default |

### 3.2 Workflow contract

Each agent returns a structured report. Orchestrator parses these between
`Task` calls and assembles the final `MasterReport`. Schemas live in
`src/agenticcre/sdk/result.py` (see §4.2).

```
User goal
  └── Orchestrator clarifies (AskUserQuestion × 4)
        └── Task → Biologist Agent
              returns BiologistReport (candidates with provenance)
        └── Task → AI/ML Scientist Agent (receives BiologistReport)
              returns MLPredictionReport (predictions + ISM-designed seqs)
        └── Task → Comp Biologist Agent (receives MLPredictionReport)
              returns InterpretationReport (motifs + TF roles)
        └── Orchestrator assembles MasterReport
              returned to user (markdown summary + JSON audit artifact)
```

### 3.3 Agent role definitions

**biologist-agent**
- Role: detail-oriented zebrafish/mouse/human biologist with literature access.
- Workflow: atlas lookup → DE genes → ZFIN/literature cross-check →
  ATAC-available? → distal/proximal peaks **or** TSS-proximal 200–1000 bp →
  return `BiologistReport` with candidate sequences and provenance.
- Tools: all `discovery` (12) + `predict_activity` read-only + PubMed MCP.
- Notable: read access to `predict_activity` permits pre-screening candidates
  by predicted target-celltype activity before handoff.

**ai-ml-scientist-agent**
- Role: ML practitioner with no biology expertise; picks the right oracle
  and runs forward passes / ISM. Treats biology as input.
- Workflow: receives `BiologistReport` → consults
  `skills/model-selection/SKILL.md` → loads model Skill (default:
  `decima/SKILL.md`) → forward-pass scoring of candidates → ISM with
  orchestrator-supplied objective function → return `MLPredictionReport`.
- Tools: all `prediction` (5) + all `optimization` (10).

**comp-biologist-agent**
- Role: interpreter who treats predictions as data; cross-checks motifs
  against literature; flags off-target activity.
- Workflow: receives `MLPredictionReport` → FIMO scan with
  JASPAR/HOCOMOCO v12 → `classify_tfs` (general vs celltype-specific) →
  off-target check via re-prediction → naturalness check → return
  `InterpretationReport`.
- Tools: all `analysis` (12) + `predict_activity` read-only +
  `classify_tfs` (new, see §6).

---

## 4. Phased plan

Phases are ordered by dependency. Each phase is independently mergeable.

### Phase 1 — Re-partition specialists (sdk_agents.py)

**File:** `src/agenticcre/sdk_agents.py`

- Retire: `get_design_specialist`, `get_analysis_specialist`,
  `get_validation_specialist`, and their constants
  (`DESIGN_SPECIALIST_PROMPT`, etc.). Move to `_retired/` for reference.
- Add: `get_biologist_agent`, `get_ai_ml_scientist_agent`,
  `get_comp_biologist_agent`.
- Each new agent prompt ends with a *machine-readable output schema*
  (JSON wrapped in fenced block). See §4.2 for shapes.
- Update `get_all_specialists` → `get_all_agents` returning the three new
  `AgentDefinition`s keyed by their new names.
- Update `get_orchestrator_prompt_for_sdk` to spec the 4-step workflow,
  embed the clarification table from §3.1, and instruct the orchestrator
  to parse agent JSON outputs.

**Touched:** `src/agenticcre/agent.py` (one rename: `get_all_specialists`
→ `get_all_agents`).

**Acceptance:**
- `python -c "from agenticcre.sdk_agents import get_all_agents; print(list(get_all_agents().keys()))"` prints the three new names.
- `pytest tests/unit/test_agent.py` passes after updating expected agent names.

### Phase 2 — Workflow contract (result.py)

**File:** `src/agenticcre/sdk/result.py`

Add dataclasses with `to_json()` / `from_json()`:

```python
@dataclass
class CandidateSequence:
    sequence: str
    source: str            # "atac_peak" | "tss_proximal" | "literature"
    gene: str | None       # nearest/associated DE gene
    coords: str | None     # "chr4:29480218-29480418"
    provenance: dict       # atlas, DE method, ATAC track, lit citations

@dataclass
class BiologistReport:
    organism: str
    celltype: str
    timepoint: str
    de_genes: list[str]
    atac_available: bool
    candidates: list[CandidateSequence]
    notes: str

@dataclass
class MLPredictionReport:
    model_used: str        # "decima" | "daniodecima" | "coda" | ...
    objective_function: str
    candidate_predictions: list[dict]  # per-candidate target/background scores
    ism_designs: list[dict]            # per-design: sequence, scores, trajectory_csv
    notes: str

@dataclass
class InterpretationReport:
    per_sequence: list[dict]  # {sequence_id, motifs, tfs, tf_roles, off_target_flag}
    naturalness_per_sequence: dict[str, float]
    notes: str

@dataclass
class MasterReport:
    user_goal: str
    clarifications: dict
    biologist: BiologistReport
    ml: MLPredictionReport
    interpretation: InterpretationReport
    summary_markdown: str   # user-facing
    audit_json: dict        # full machine-readable trace
```

**Acceptance:** round-trip test (`obj → json → obj`) for each schema in
`tests/unit/test_workflow_schemas.py`.

### Phase 3 — Tool renames for model-agnosticism

The tools were named assuming Decima as the only oracle. Rename to be
model-agnostic; use a `model=` parameter to dispatch.

| Current name | New name | Notes |
|---|---|---|
| `decima_predict` | `predict_activity` | param `model: Literal["decima","daniodecima","coda"] = "decima"` |
| `decima_filter_tasks` | `filter_celltypes` | model-aware; returns indices for the active model |
| `decima_list_celltypes` | `list_celltypes` | model-aware |
| `decima_optimize` | `optimize_sequence` | param `model=` and `objective=` |
| `coda_predict` | merge into `predict_activity` with `model="coda"` | keep `coda_predict` as a thin alias for one release for compat |
| `coda_list_celltypes` | merge into `list_celltypes` with `model="coda"` | alias for one release |
| `coda_optimize` | merge into `optimize_sequence` with `model="coda"` | alias for one release |
| `ledidi_edit`, `ledidi_optimize`, `ledidi_compare_to_ism` | unchanged | Ledidi is an *optimizer*, not an oracle |

**Implementation pattern:** keep the *underlying* per-model Python functions
in `sdk/tools/` unchanged; only the MCP tool wrappers in
`mcp/prediction_server.py` and `mcp/optimization_server.py` change. Dispatch
on `model=`. Aliases for `coda_*` raise a deprecation warning and forward
to the unified tool.

**Acceptance:**
- All existing tests pass with aliases; new tests cover `predict_activity(..., model="coda")`.
- `grep -r "decima_predict\b" src/` returns zero hits outside the alias shim.

### Phase 4 — Skills for sequence-to-function models

**Files:** new tree under `src/agenticcre/skills/`.

```
skills/
  ├── biologist/SKILL.md                     ─ candidate-discovery workflow
  ├── ai-ml-scientist/
  │     ├── SKILL.md                         ─ when to delegate to which model skill
  │     ├── decima/SKILL.md                  ─ DEFAULT (zebrafish via DanioDecima ckpt;
  │     │                                       human/mouse via gReLU pretrained ckpts)
  │     ├── borzoi/SKILL.md                  ─ stub; "not yet integrated"
  │     ├── enformer/SKILL.md                ─ stub
  │     ├── alphagenome/SKILL.md             ─ stub
  │     └── coda-malinois/SKILL.md           ─ human MPRA — K562/HepG2/SKNSH
  ├── comp-biologist/SKILL.md                ─ FIMO + JASPAR/HOCOMOCO + TF cross-check
  └── model-selection/SKILL.md               ─ "experience" memory; manually curated MVP
```

**`model-selection/SKILL.md` content (MVP):**
- Default model: **Decima** (DanioDecima for zebrafish; gReLU-loaded
  pretrained Decima checkpoints for human and mouse).
- Decision rules:
  - zebrafish + scRNA-seq prediction needed → DanioDecima
  - human + cell-type-specific MPRA design → CODA / Malinois (K562 / HepG2 / SKNSH only)
  - human or mouse + scRNA-seq prediction needed → Decima (gReLU-loaded)
  - Borzoi / Enformer / AlphaGenome → not yet integrated; treat as future work
- Worked example: MHB @ 16 hpf → DanioDecima, `log_gap` objective, 200 bp window.

Keep this file short and editable — it is the substrate for the eventual
"learning from experience" memory layer.

**Each model skill** (`decima/SKILL.md` etc.) has a fixed structure:
- Inputs (sequence length, organism, output space)
- Outputs (units, dimensionality, interpretation)
- Default parameters
- Tool rkflow integration (discovery_server.py)

Add an orchestration tool that chains the discovery primitives so the
Biologist Agent's prompt stays focused on judgment, not bookkeeping:

**File:** `src/agenticcre/mcp/discovery_server.py`

```python
@tool(
    "discover_candidates",
    """Chain atlas lookup → DE genes → (ATAC?) → candidate sequences.
    Returns BiologistReport JSON (see workflow schemas).""",
    ...,
)
async def discover_candidates(
    organism: str,
    celltype: str,
    timepoint: str,
    n_candidates: int = 10,
    upstream_bp: int = 1000,    # used when ATAC unavailable
    use_pubmed: bool = True,
) -> dict:
    ...
```

Internally calls `atlas_search`, `de_analysis`, `atac_check_availability`,
`atac_peaks_near_tss` or `extract_promoters`, and (if `use_pubmed`)
PubMed MCP for literature cross-check on top DE genes.

**Acceptance:** `discover_candidates` returns a valid `BiologistReport`
on the MHB @ 16 hpf example with `TEST_MODE=fast` mocks.

### Phase 6 — Comp Biologist workflow (analysis_server.py)

**File:** `src/agenticcre/mcp/analysis_server.py`

Add two tools:

```python
@tool("fimo_scan", ...)
async def fimo_scan(
    sequence: str,
    motif_db: Literal["jaspar", "hocomoco_v12"] = "jaspar",
    p_threshold: float = 1e-4,
) -> dict:
    """FIMO motif scan; returns matches with positions and p-values."""

@tool("classify_tfs", ...)
async def classify_tfs(
    tf_list: list[str],
    celltype: str,
    organism: str = "zebrafish",
) -> dict:
    """Classify each TF as general | celltype-specific | unknown.
    Cross-checks against curated lab list + PubMed."""
```

`classify_tfs` MVP: a small curated YAML in
`src/agenticcre/data/tf_roles.yaml` (general activators/repressors,
celltype-specific TFs by organism) + PubMed lookup for unknowns. Defer
auto-curation to future work.

**Acceptance:** both tools callable; `classify_tfs` returns deterministic
output for known TFs (e.g., GATA1 → erythroid-specific in zebrafish).

### Phase 7 — Master report assembly

**File:** `src/agenticcre/agent.py`

Update `get_design_result` (and add `get_master_report`) to:
1. Parse the three agent outputs from `tool_calls` (the `Task` tool's
   results contain the JSON-formatted reports).
2. Assemble a `MasterReport` and write `audit_json` to the log directory.
3. Generate `summary_markdown` for the user-facing return.

Orchestrator's final assistant turn already produces a markdown summary;
this phase formalizes the schema and persists the audit trail.

**Acceptance:** end-to-end test in `tests/integration/test_role_based_workflow.py`
runs MHB @ 16 hpf with mocks and validates the `MasterReport` shape.

### Phase 8 — Tests, docs, and Fig. 1 dependency check

- Update `tests/unit/test_agent.py`, `test_mcp_servers.py` for new names.
- Add unit tests for new schemas (`tests/unit/test_workflow_schemas.py`)
  and for `discover_candidates` / `fimo_scan` / `classify_tfs`.
- Update `CLAUDE.md` "Recently Completed" section to reflect this refactor.
- Update `src/agenticcre/_retired/` README to point at this doc.
- Confirm `manuscript-agentic-reg-seq-design/figures/Fig_agent_architecture/`
  Fig. 1 source matches the four-role architecture; if not, flag for the
  manuscript worktree (do not edit from this repo).

---

## 5. Decisions already made (do not relitigate)

1. Retire `validation-specialist`; QC folds into Comp Biologist.
2. Sequence-to-function models become **Skills** that wrap existing tools.
   Default model: **Decima** — DanioDecima for zebrafish; gReLU-loaded
   pretrained Decima for human and mouse. Borzoi / Enformer / AlphaGenome
   are stubs for now.
3. Model-selection guidance: hand-curated `model-selection/SKILL.md` MVP.
   Defer the auto-learning loop.
4. Handoff format: structured JSON via dataclasses in `sdk/result.py`.
5. Objective-function selection: prompt-level decision tree in the
   orchestrator (no new code path).
6. Biologist gets **read access** to `predict_activity` for pre-screening.
7. Tool renames per §3 to remove `decima_*` / `coda_*` prefixes; one-release
   alias shim for backward compatibility.

## 6. Out of scope (defer)

- Learning loop that updates `model-selection/SKILL.md` from session logs.
- ZFIN MCP (use WebFetch on demand if needed; otherwise PubMed).
- Borzoi / Enformer / AlphaGenome integrations beyond stub Skills.
- Public API breakage of `AgenticCREAgent.run()` — keep the signature.
- Manuscript Fig. 1 SVG — owned by the manuscript worktree, not this repo.

## 7. Definition of done

- All new agent names appear in `sdk_agents.py` and tests pass.
- `predict_activity(model="decima"|"coda"|"daniodecima")` works; old
  `decima_*` and `coda_*` names emit `DeprecationWarning` but still work.
- `discover_candidates` end-to-end produces a `BiologistReport` for
  MHB @ 16 hpf with mock data.
- `MasterReport` JSON is persisted to `logs/session_*/master_report.json`
  on every run.
- `skills/model-selection/SKILL.md` exists and reflects the §4 defaults.
- `pytest tests/ -m "not e2e and not slow"` passes.
- A short note in `CLAUDE.md` "Recently Completed" describes the refactor.

## 8. Suggested PR slicing

1. **PR 1** — Phase 2 schemas only (zero risk; pure additions).
2. **PR 2** — Phase 1 agent rename + Phase 3 tool aliases (paired so tests
   stay green).
3. **PR 3** — Phase 4 Skills tree + `model-selection/SKILL.md` (no code
   logic changes).
4. **PR 4** — Phase 5 `discover_candidates`.
5. **PR 5** — Phase 6 `fimo_scan` + `classify_tfs` + curated `tf_roles.yaml`.
6. **PR 6** — Phase 7 master report assembly + Phase 8 cleanup and CLAUDE.md
   update.

Each PR ships with its own tests; do not stack changes that block a clean
revert.
