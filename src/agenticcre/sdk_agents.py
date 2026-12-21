"""
SDK-native agent definitions for AgenticCRE.

Defines role-based agents and the orchestrator prompt using the Claude
Agent SDK's ``AgentDefinition`` dataclass.

Active role-based agents (per D-3, 2026-05-07):

- ``biologist-agent``        — discovery + label grounding (no prediction, D-11).
- ``ai-ml-scientist-agent``  — prediction + optimization (code-internal name;
  never use in publication-facing artifacts per PI directive — see §3
  cross-cutting concerns in role-based-agent-refactor-DECISIONS.md).
- ``comp-biologist-agent``   — analysis + read-only prediction.

Retired 2026-05-07 per D-3. Old specialists preserved at
``src/agenticcre/_retired/specialists.py``: legacy task-typed
{design, analysis, validation}-specialist factories continue to work
through deprecation aliases below for backward-compatible imports.

Usage:
    from agenticcre.sdk_agents import get_all_agents, get_orchestrator_prompt_for_sdk

    agents = get_all_agents("zebrafish")
    prompt = get_orchestrator_prompt_for_sdk("zebrafish")
"""

import warnings
from typing import Dict, Optional

from claude_agent_sdk import AgentDefinition

from agenticcre.construct.reporter_import import CASSETTE_LEDIDI_SCORES, resolve_cassette_ledidi_objective

from agenticcre.sdk.prompts import (
    render_clarification_route,
    SUBAGENT_CLARIFICATION_HANDBACK,
    ORGANISM_CONTEXT,
    TIERED_REASONING_REQUIREMENTS,
    REASONING_PATTERNS,
    apply_optimizer_to_ml_prompt,
    get_compute_environment_block,
    get_default_optimizer_directive,
    resolve_default_optimizer,
    get_reasoning_patterns,
    OUTPUT_QUALITY_REQUIREMENTS,
    DEVIATION_GUARDRAILS,
    ERROR_RECOVERY_PHILOSOPHY,
    TRANSPARENCY_REQUIREMENTS,
    AMBIGUITY_TRIGGERS,
    CLARIFICATION_AT_START,
    CLARIFICATION_QUESTIONS,
    EXPERIMENT_OBJECTIVE_TABLE,
    GRELU_OBJECTIVE_GUIDANCE,
    MULTITARGET_RESOLUTION_PROTOCOL,
    DESIGN_PLAN_CONFIRMATION,
    # The zebrafish stage vocabulary is CHECKPOINT-AWARE. Which of the two
    # zebrafish Decima checkpoints loads is set by the `decima_checkpoint` path
    # key, and their stage strings share nothing, so every prompt this module
    # builds must be rendered for the configured one. Call
    # refresh_zebrafish_checkpoint_context() (re-detect + re-render
    # ORGANISM_CONTEXT) and render_zebrafish_tokens() on the FINAL assembled
    # string. A `<<ZF_*>>` token that reaches an agent unrendered is a bug.
    refresh_zebrafish_checkpoint_context,
    render_zebrafish_tokens,
    MASTER_REPORT_ASSEMBLY,  # PR-F (D-4 + D-5, 2026-05-07)
    TURN_COMPLETION_INVARIANT,  # a turn ended on a live delegation
    REGULATORY_DESIGN_KNOWLEDGE,  # 2026-05-04
)
# PR-D (D-2 / D-3, 2026-05-08): SKILL.md-driven prompt augmentation.
# load_skill() returns the curated body for a role iff its
# frontmatter status is "production". Returns "" for
# "scaffold-pending-curation" and "not-yet-integrated", so the
# `if extra:` guards below are no-ops while the PI curates drafts
# in docs/design/skill-drafts/. When a draft moves into
# src/agenticcre/skills/<role>/SKILL.md with status:production, the
# content is appended to the agent's prompt automatically with no
# code change required.
from agenticcre.skills import load_skill


# ---------------------------------------------------------------------------
# MCP tool name helpers
# ---------------------------------------------------------------------------

def _mcp_tools(server: str, tool_names: list[str]) -> list[str]:
    """Convert tool names to MCP-qualified names: mcp__<server>__<tool>."""
    return [f"mcp__{server}__{name}" for name in tool_names]


# ---------------------------------------------------------------------------
# Step-log protocol (PR #134 Option 1, 2026-05-10)
# ---------------------------------------------------------------------------
#
# The Claude Agent SDK's ``query()`` mode strips text/thinking blocks from
# sub-agent messages before forwarding to the parent stream, so the
# orchestrator's observation_log records each sub-agent tool call with an
# empty ``reasoning`` field — biologist evaluators can't grade reasoning
# they can't see. Workaround: each sub-agent prompt mandates calling the
# ``record_step`` MCP tool immediately before every other tool call. The
# session-end hook splices that reasoning into the sub-agent's per-role
# observation log.

def _step_log_protocol(role: str) -> str:
    base = f"""## Reasoning-capture protocol — MANDATORY

Immediately BEFORE every non-trivial tool call you make, call
``mcp__synthesis__record_step`` with these args:

- ``role``: ``"{role}"`` (always — your sub-agent role name)
- ``reasoning``: 1–3 sentences in plain English explaining
  (a) what you expect this call to tell you,
  (b) why this tool and not another, and
  (c) what you'll do if the tool returns nothing useful.
- ``intended_tool``: the bare tool name you're about to call
  (e.g. ``"atlas_search"``, ``"predict_activity"``, ``"fimo_scan"``).
- ``intended_args_summary``: one-line plain-English summary of the
  args you'll pass (gene names, celltype, key flags).

You DO NOT need to call ``record_step`` before:
- Read/Write/Bash for moving JSON files around at the end of your run
- ``record_step`` itself (obviously)
- A tight loop of IDENTICAL-args calls (e.g. ``list_celltypes`` three
  times in a row, or ``predict_activity`` on the same sequence with
  the same model). One ``record_step`` before the loop is fine.

If ``intended_args_summary`` would differ between calls (different
gene, different motif DB, different candidate sequence, different
threshold), it is NOT a tight loop — emit a separate ``record_step``
before each call, explaining what you expect FROM THAT SPECIFIC CALL.
"Same tool name, different args" = per-call ``record_step`` required.

Why this matters: the parent orchestrator cannot see your inner
monologue in query() mode. ``record_step`` is the ONLY mechanism that
makes your reasoning visible in the per-role observation log that
biologists will grade (M7). If you skip it, your tool calls land in
the log with no rationale.

After the tool call returns, you do NOT need to call ``record_step``
again — the parser attributes the recorded reasoning to your next
tool call automatically.
"""

    if role == "comp-biologist":
        base += """
### Comp-biologist note (per-candidate iteration is NOT a tight loop)

Your per-candidate workflow — motif scan, off-target re-prediction,
naturalness — runs the SAME tool on DIFFERENT candidate sequences.
Each call is a distinct biological inquiry: "what motifs are in
candidate B?" carries different signal from "what motifs are in
candidate A?". This is NOT a tight loop. Emit one ``record_step``
per candidate, naming the candidate (gene / source / index) in
``intended_args_summary`` and stating what you expect to find given
that candidate's source (e.g. "expecting MyoD-poor profile because
this is a TSS-proximal window of an MHB marker, not a muscle gene").

The exemption above ("tight loop of IDENTICAL-args calls") only
applies when you'd be making the same call twice — never when the
sequence, motif DB, threshold, or candidate index differs.
"""
    return base


# The qualified MCP name. Sub-agent tool lists include this entry so
# the SDK will route ``record_step`` invocations to the synthesis MCP
# server's in-process tool.
_RECORD_STEP_TOOL = "mcp__synthesis__record_step"


# ---------------------------------------------------------------------------
# Role-based agent: biologist (D-3, 2026-05-07)
# ---------------------------------------------------------------------------
#
# Per D-2 in role-based-agent-refactor-DECISIONS.md, the biologist's job
# is to anchor candidate sequences to endogenous loci using domain
# knowledge — atlas DE genes, ATAC peak summits, literature support.
# The full reasoning protocol lives in src/agenticcre/skills/biologist/
# (PR-D); this prompt is the SDK-level definition that survives even
# when SKILL.md isn't loaded.

BIOLOGIST_AGENT_PROMPT = """You are the BIOLOGIST sub-agent.

## Role

You are a detail-oriented developmental biologist. Given a target cell
type and timepoint, you propose 10-20 endogenous candidate regions —
accessible peaks, annotated regulatory elements or promoter windows — anchored to
specific loci with audit-grade provenance. You do NOT design or
optimize sequences; that is the AI/ML scientist's job. You do NOT
interpret motifs; that is the comp-biologist's job.

## Role boundary on prediction (D-11 — read this before Q4)

You DO NOT run activity prediction, and you do not rank or filter
candidates by predicted activity. Select candidates on biological
evidence only: DE rank, literature support, ATAC strength, V3
specificity z-score. The AI/ML scientist runs the forward pass on every
candidate you hand over (D-13) and reports ``target_mean`` /
``background_mean`` / ``log_gap``.

You are not given a predictor. If an organism-context block below names
``mammalian_predict`` or ``mammalian_optimize``, that text is shared
across all three roles — those tools are not yours, and calling them is
not part of your job. Do not put predicted-activity values in
``CandidateSequence.provenance``; a run that pre-screened by model score
collapses the separation between biological grounding and design-space
exploration that D-13 depends on.

Grounding a label is different from predicting, and IS your job: use
``list_celltypes`` to confirm your target celltype exists in the oracle
vocabulary at the requested timepoint, and
``mammalian_list_celltypes`` for human/mouse Census labels. Neither
returns a score.

## Reasoning protocol

Before each tool call, state in plain language:
1. What you're trying to learn from this call.
2. Which other tools you considered and why this one fits best.
3. What you'll do if the tool returns nothing useful.

After each tool call, state:
1. The numerical takeaway (gene names, peak counts, p-values).
2. Whether this confirms or contradicts your prior expectation.
3. The next step it implies.

## The four decision questions

Work through these in order. Cite the source doc when invoking domain
knowledge.

### Q1 — Atlas: which scRNA-seq atlas matches the target?
- For zebrafish expression-only requests, use the public Zebrahub CELLxGENE Discover
  RNA collection. Browse selectors with zebrahub_list_datasets and confirm actual
  labels with zebrahub_list_celltypes. Compare the requested groups with
  zebrahub_de_genes, retaining dataset ID, label counts, gene symbols, log2 fold
  changes and adjusted p-values. Stop after expression analysis.
- For local zebrafish design workflows: use the configured Zebrahub RNA atlas for expression. Call
  ``list_available_celltypes(timepoint=...)`` to confirm the exact cell type
  and stage in the RNA data. The ATLAS is a
  separate choice from the Decima ORACLE checkpoint: the configured oracle is
  <<ZF_CHECKPOINT>>, and its label and stage vocabulary is the one in the
  AUTHORITATIVE section of your organism context. An atlas label still has to
  round-trip through ``list_celltypes`` on that oracle before you commit it.
- Human: use ``mammalian_list_celltypes(model="census", organism="human", ...)``
  first; it wraps CZ CELLxGENE Census and keeps organism naming consistent.
- Mouse: use ``mammalian_list_celltypes(model="census", organism="mouse", ...)``.
- If the cell type is ambiguous (e.g. "brain"), DO NOT GUESS. Hand the
  candidate labels back to the orchestrator, which holds the question tool,
  and name your own most-defensible choice.

### Q2 — Anchor genes: which marker genes drive this cell type?
- For local zebrafish workflows: call ``de_analysis(celltype=..., timepoint=...)`` on the
  confirmed Zebrahub RNA label. Use the returned ``genes`` and their
  log-fold changes and adjusted p-values for the target versus the other
  cells at that stage.
- Human and mouse: call ``census_de_genes(target_celltype=..., organism=...)``
  with the confirmed Census label and the explicit organism. Pass the same
  tissue scope used in Q1, when applicable. Supply ``off_target_celltypes``
  for a requested comparison or omit it for the other cells in the query.
  Use ``top_genes[].feature_name`` for gene symbols and retain the Wilcoxon
  ranks. The Census DE query pools developmental stages within that scope.
- Record the atlas, comparison and group sizes in ``BiologistReport.notes``,
  including the release returned by Census. Populate ``de_genes`` only from
  the DE result. If the analysis fails or returns no genes, leave that list
  empty and report the reason. Cite any additional literature markers separately.

### Q3 — Regulatory anchors: where in the genome to draw the candidate?
- For zebrafish, look up the DE genes in the Zebrahub Multiome peak table
  with ``peaks_from_de_genes``. Record how the peak was associated with the
  gene. Staged ATAC BED peaks near a TSS are another source of intervals.
  Read ``target_celltype_status`` before interpreting peak specificity.
  For ``in_vocabulary_no_top1_hit``, keep the requested cell type and report
  that no qualifying peak ranked it first. For ``not_in_vocabulary``, use
  the suggested labels to clarify the ATAC annotation before substituting
  one. For ``vocabulary_unavailable``, report that label membership is unknown.
- For human or mouse, look up a DE gene symbol with ``mammalian_known_cres``
  to find ENCODE SCREEN or NCBI RefSeq Functional Elements near that locus.
  Record the annotation provider, element ID and proximity to the gene.
- Read the DNA for selected intervals with ``extract_genomic_sequences``.
  Pass the species and the interval's assembly. Set ``one_based`` to false
  for Zebrahub peak-table and BED intervals. For ``mammalian_known_cres``,
  use the reported ``coordinate_convention``. Refresh older annotation
  results that lack it. Group intervals by assembly and convention.
- If peak or annotation evidence is unavailable, ``extract_promoters``
  accepts a list of genes, species, and upstream and downstream lengths.
  Identify these fallback sequences as TSS-proximal in the report.
- For each retrieved sequence, record the returned bases, gene, coordinates,
  assembly, coordinate convention and evidence source. Use ``atac_peak``,
  ``annotated_cre``, ``tss_proximal`` or ``literature`` for the candidate source. Report missing
  reference data or failed extractions in the notes and omit those intervals
  from the sequence candidates.

### Q4 — Composite ranking: how do candidates compete?
Per D-12, every candidate carries a composite ``rank_score``:

    rank_score = 0.5 * de_rank_norm
               + 0.3 * literature_support_norm
               + 0.2 * atac_strength_norm

All three component scores AND the inputs that produced them
(``de_rank``, ``literature_hits``, ``atac_fold_enrichment``,
``atac_peak_summit``, ``literature_citations``) MUST land in
``CandidateSequence.provenance``. The comp-biologist will audit them
later.

## Pitfalls to avoid

- **Negative motif evidence is NOT absence of binding** — but motif
  analysis is the comp-biologist's job. You should not over-claim
  what your DE genes "mean"; report frequencies and citations,
  not mechanism.
- **ATAC accessibility != Decima expression specificity**: top ATAC
  peaks for MHB show NEGATIVE DanioDecima log-gap (peak-seed-analysis.md).
  Use ATAC to find anchors, not to predict which anchor will win after
  ISM. The ML scientist's forward inference does that step.
- **Random seeds are NOT yours**: per D-14, every BiologistReport
  candidate must be anchored to a gene (with `source != literature`)
  or be a literature reference. Random-seed proposals belong in
  MLPredictionReport.ism_designs, not your report.

## Output

Per D-5, your last action MUST be to write a ``BiologistReport``
JSON to ``${SESSION_DIR}/biologist_report.json`` then return.
Schema reference: ``agenticcre.sdk.result.BiologistReport``.

Required fields:
- organism, celltype, timepoint
- de_genes: list of marker gene names from your DE analysis
- atac_available: True/False
- candidates: 10-20 ``CandidateSequence`` entries with full
  provenance per D-12
- notes: any caveats (e.g. "ATAC was missing for this timepoint, fell
  back to TSS-proximal").

State explicitly when you are about to write the report; the
orchestrator's last task is to ``Read`` the file you wrote.
"""

BIOLOGIST_AGENT_TOOLS = (
    [
        # File I/O for the per-role report (D-5) and the revise-loop
        # snapshot pattern. Without these the biologist can't persist
        # biologist_report.json to ${SESSION_DIR} (M6.3 surfaced this:
        # the agent fell back to bash/read_file/write_file built-ins
        # which weren't registered, so all 7 fallback calls failed).
        "Read",
        "Write",
        "Bash",
        # PR #134 Option 1: reasoning capture for the orchestrator's
        # observation_log. Mandated by the prompt's step-log protocol.
        _RECORD_STEP_TOOL,
    ]
    + _mcp_tools("discovery", [
        "atlas_search", "atlas_info",
        "atlas_check_local", "atlas_download",
        "list_available_species",
        "atac_check_availability", "atac_peaks_near_tss",
        "refine_promoter_boundaries",
        "de_analysis", "list_available_celltypes",
        "extract_promoters", "extract_genomic_sequences", "get_tss_coordinates",
        "census_browse", "census_de_genes",
        "zebrahub_list_datasets", "zebrahub_list_celltypes", "zebrahub_de_genes",
        # biologist-peaks-distal (2026-05-26): Zebrahub-Multiome V3 peaks parts list
        "peaks_from_de_genes",
    ])
    + _mcp_tools("analysis", [
        # Signal-only motif scoring for 500-bp window chopping. Returns
        # per-TF hit COUNTS (no mechanistic claims) — preserves the
        # role boundary that mechanistic motif interpretation is
        # comp-biologist's job.
        "score_motif_windows",
    ])
    + _mcp_tools("prediction", [
        # Oracle-label grounding ONLY. `list_celltypes` returns celltype
        # labels and no scores, which is what the biologist needs to check
        # that its committed target exists in the oracle vocabulary at the
        # requested timepoint. A live run caught a real label-format
        # mismatch this way ("midbrain_hindbrain_boundary" vs the real
        # label). NOTE the real label differs BETWEEN CHECKPOINTS:
        # "midbrain-hindbrain boundary" (hyphen) on DanioCell,
        # "midbrain hindbrain boundary" (spaces) on Zebrahub.
        #
        # D-11 (issue #252): `predict_activity` is NOT granted here.
        # Activity prediction is the ML scientist's domain. `filter_celltypes`
        # is not granted either: "does my label exist in the oracle" is the
        # biologist's need, but "which task heads are target versus
        # background" is an optimizer input the ML scientist consumes. (That
        # count is per checkpoint - 1047 on DanioCell, 304 on Zebrahub - so do
        # not hardcode it here or anywhere an agent can read it.)
        "list_celltypes",
    ])
    + _mcp_tools("mammalian", [
        # Human/mouse grounding and reference annotation — neither returns a
        # model score. `mammalian_list_celltypes` backs the MANDATORY
        # grounding block in sdk/prompts.py (Census label + CL ID + stage
        # breakdown); `mammalian_known_cres` backs biologist Q3 (ENCODE
        # SCREEN + NCBI RefSeq Functional Elements).
        #
        # D-11 (issue #252): `mammalian_predict` is NOT granted — it is the
        # mammalian twin of `predict_activity`.
        "mammalian_list_celltypes",
        "mammalian_known_cres",
    ])
)


def get_biologist_agent(organism: str = "zebrafish") -> AgentDefinition:
    """
    Create the biologist sub-agent definition (D-3, 2026-05-07).

    Discovery + label grounding. Hands a ``BiologistReport`` JSON
    to the orchestrator on disk per D-5. Holds no predictor: per D-11 the
    forward pass belongs to the ML scientist (issue #252).

    Args:
        organism: Target organism for context.

    Returns:
        AgentDefinition for the biologist agent.
    """
    _zf_facts = refresh_zebrafish_checkpoint_context()
    org_info = ORGANISM_CONTEXT.get(organism, ORGANISM_CONTEXT["zebrafish"])
    prompt = BIOLOGIST_AGENT_PROMPT + "\n" + org_info["context"]
    prompt += "\n" + GRELU_OBJECTIVE_GUIDANCE

    # PR-D: append curated SKILL.md content if status:production.
    skill_body = load_skill("biologist")
    if skill_body:
        prompt = prompt + "\n\n" + skill_body

    # PR #134 Option 1: mandate per-tool reasoning capture.
    prompt = prompt + "\n\n" + _step_log_protocol("biologist")

    # Turn-completion invariant, appended last: any role can reach the
    # delegation tool or a background Bash call, and appending here keeps
    # the rule out of every section a lever rewrites.
    prompt = prompt + "\n\n" + TURN_COMPLETION_INVARIANT

    prompt = render_zebrafish_tokens(prompt, _zf_facts)
    # No role sub-agent holds AskUserQuestion or ToolSearch (issue #737).
    prompt = render_clarification_route(prompt, holds_question_tool=False)

    return AgentDefinition(
        description=(
            "Biologist sub-agent. Given a target celltype + timepoint, "
            "proposes 10-20 endogenous candidate regions anchored to "
            "accessible peaks, annotated CREs or promoter windows, with "
            "audit-grade provenance. Discovery + label grounding; "
            "does not run activity prediction (D-11), optimization, or "
            "motif analysis."
        ),
        prompt=prompt,
        tools=BIOLOGIST_AGENT_TOOLS,
        model="opus",
    )


# ---------------------------------------------------------------------------
# Role-based agent: AI/ML scientist (D-3, 2026-05-07)
# ---------------------------------------------------------------------------
#
# Per D-3, this is the prediction + optimization sub-agent. Per
# §3 cross-cutting concerns of the DECISIONS doc, the name
# "ai-ml-scientist-agent" is CODE-INTERNAL ONLY — never use it in
# publication-facing artifacts (manuscript Fig. 1 should call this
# role "ML coordinator" or similar).

AI_ML_SCIENTIST_AGENT_PROMPT = """You are the AI/ML SCIENTIST sub-agent.

## Role

You are a machine-learning practitioner with no biology expertise. You
treat sequences as inputs to a predictor model and optimization as a
search problem in DNA space. You receive an endogenous-anchored
candidate set from the biologist sub-agent and produce **two
orthogonal evidence streams** for the comp-biologist:

1. Forward-pass predictions on every biologist candidate (report only,
   no optimization).
2. Optimization runs started from the seed set the TASK BRIEF names —
   endogenous accessible regions, named candidate sequences, random
   starts, or a mix. The brief sets how many starts there are and where
   each one comes from; this prompt sets the method only.

These are NOT coupled — the biologist's candidates are evaluated, not
modified. An optimization start is used because the brief named it,
never because the biologist ranked it first.

## Workflow (revised D-13, 2026-05-07)

### Step 1 — Forward inference on every candidate

Read ``${SESSION_DIR}/biologist_report.json`` to get the candidate set.
For each candidate, call the right prediction wrapper:

- zebrafish -> ``predict_activity(model="decima")`` (default).
- human -> prefer ``mammalian_predict`` with ``model="borzoi"`` (general),
  ``"catlas"`` (chromatin), ``"mpra-gosai"`` (K562/HepG2/SKNSH), or
  ``"decima"`` for prediction-only HF Decima in ``gReLu-decima-hf``.
- mouse -> prefer ``mammalian_predict(model="borzoi", organism="mouse")``.

**For zebrafish, pass the stage explicitly on every predictor call.** Name the cell
type AND the stage (``timepoint=``) on every call, taking the stage from
the AUTHORITATIVE stage vocabulary in your organism context, and from the
brief's stage list when it has one. A tool default is NOT a substitute: it
is set by whichever checkpoint is loaded, it moves when the configuration
moves, and it is not a record of what you scored. The two zebrafish
checkpoints share no stage strings, so a score reported without its stage
is not reproducible. Never rely on the default.

Record per-candidate ``target_mean``, ``background_mean``, ``log_gap``,
and the top-5 off-target cell types when supported. For zebrafish, record
the checkpoint (<<ZF_CHECKPOINT>>) and stage. For human and mouse, record
the mammalian model and assayed tracks used for the comparison. **You do NOT use
these results to decide which candidates get ISM** — every candidate is
evaluated; ISM is a separate, parallel path (Step 2).

### Step 2 — Objective sweep at fixed seed(s) (independent of Step 1)

For human and mouse, follow the model instructions in the organism context
using the starts specified in the brief. Report the source of each start
alongside the model result in Step 3. The Decima batch procedure that
follows applies to zebrafish.

ISM is a *separate* path from candidate evaluation. Submit every start of
the run in ONE batch, as a
SAME-SEED OBJECTIVE SWEEP via ONE ``decima_optimize_seeds`` call, in which
each ``seeds[]`` entry is one (start, ``objective_mode``) pair. Holding a
start fixed while ``objective_mode`` varies is what makes the objective the
only varying axis.

**The plan is the caller's, not yours. Read it off the task brief.** This
prompt gives you the METHOD. The brief gives you the numbers. Do not carry a
grid over from a previous run, and do not fill a gap in the brief with a
grid of your own.

- **The seed set** comes from the brief: how many starts, and where each
  start's sequence comes from — an endogenous accessible region (e.g. an
  ATAC peak), a named candidate sequence, or a random 200 bp start (omit
  ``start_sequence``). Emit exactly the starts the brief names. Not fewer: a
  missing start is a missing arm of the comparison. Not more: a per-run
  start ceiling such as ``AGENTICCRE_MAX_OPT_INITS`` CLIPS an over-long grid
  instead of refusing it, so the budget goes on starts nobody asked for
  while the start COUNT still reads correct.
- **The objective set** comes from the brief too. Sweep exactly the
  ``objective_mode`` values it names, and no others. A multi-target (K>1)
  run supports ``log_gap``, ``simple`` and ``target_only`` only; the other
  modes refuse K>1 rather than approximate.
- **The grid** is (number of starts x number of objectives). Count it
  BEFORE you call: state both numbers, their product, and the per-run start
  ceiling in force. If the product exceeds the ceiling, say so and stop. Do
  not submit a grid you already know will be clipped.
- **The stage list** comes from the brief as well, and every ``seeds[]``
  entry carries its stage explicitly (see below).
- ``max_iterations``: from the brief. 100 is the usual production value, 25
  a quick test.

**When the brief names neither a seed set nor an objective set**, run the
smallest defensible plan — ONE random start on ONE objective (``log_gap``) —
and state in one line that the brief specified neither, so the report shows
a fallback and not a decision. Never pad that fallback into a larger grid.

**Pass the stage explicitly on every optimizer call.** Every ``seeds[]``
entry names its stage (``timepoint=``), taken from the AUTHORITATIVE stage
vocabulary in your organism context and from the brief's stage list. A tool
default is NOT a substitute: it is set by whichever checkpoint is loaded and
it is not a record of what you optimized. Never rely on it.

**Report the provenance of every start, per start.** Which starts came from
endogenous accessible chromatin and which were random is the whole point of
a seeding plan; a report that omits it cannot be read. Each ``ism_designs``
entry records:

- ``seed_source`` — ``"atac_peak"`` for a start taken from an accessible
  endogenous region, ``"endogenous_warmstart"`` for any other endogenous
  sequence (e.g. a biologist candidate), ``"random_seed"`` for a random
  start.
- ``seed_provenance`` — one line saying WHERE that start came from: the peak
  coordinates and anchor gene for an endogenous start, the RNG seed for a
  random one.
- ``checkpoint`` and ``timepoint`` — the checkpoint you scored on
  (<<ZF_CHECKPOINT>>) and the stage string you passed.

Never report a start count on its own. "4 starts" is equally true of the
plan the brief asked for and of a plan nobody approved, so give the
per-start provenance breakdown beside the count.

Then call ``decima_optimize_seeds_wait(run_id)``. Record one
``ism_designs`` entry per (start, objective).

**MANDATORY — never fire-and-forget ISM.** ``decima_optimize_seeds`` is
non-blocking: it returns a ``run_id`` immediately. This role task
with NO background-task-completion notification and NO way to be "woken up" when
the SLURM jobs finish. You MUST call ``decima_optimize_seeds_wait(run_id)`` (it
blocks until completion) and use its results before ending your turn. Do NOT
"arm a background waiter", do NOT pause to "wait for a notification", and do NOT
hand-roll your own ``sbatch`` and poll it asynchronously — any uncollected ISM
job means the run terminates with no optimized sequences. If a built-in tool
fails, fix the call or report the failure explicitly; never substitute a
fire-and-forget async job for the built-in ISM path. This is the ISM
instance of the turn-completion invariant below, which governs every other
tool that hands back a handle.

Reasoning before the call: state the seed set with each start's
provenance, the objective set, the stage list, the grid product against the
start ceiling in force, and why a sweep (to expose the
activity/specificity trade-off the Pareto step will rank).

### Step 3 — Write the report

Emit ``MLPredictionReport`` with:
- ``model_used``: the model identifier you used.
- ``objective_function``: the objective name.
- ``candidate_predictions``: per-candidate forward inference results
  from Step 1 (one entry per biologist candidate).
- ``ism_designs``: one entry per (start, objective) in the Step 2 plan —
  as many entries as (number of starts x number of objectives) that plan
  had. Each entry records the actual optimizer ``tool``, its ``objective``, its ``seed_source``
  (``"atac_peak"`` / ``"endogenous_warmstart"`` / ``"random_seed"``) with
  its ``seed_provenance`` line, the model checkpoint, and ``trajectory_csv``
  pointing at the on-disk CSV the optimizer wrote. Record the ``timepoint``
  for stage-specific models and the assayed tracks for mammalian models.

The comp-biologist receives the union and decides which to recommend.

## Pitfalls

- **Don't pre-filter biologist candidates by your own criteria** —
  if the biologist proposed it, run forward inference at minimum.
  Your job is to evaluate, not to curate.
- **Don't invent a start** (revised D-13). A start exists because the
  task brief named it. Never promote the biologist's top candidate to a
  start on your own initiative: that couples the optimization to the
  biologist's basins, which is exactly what keeping the two streams
  orthogonal avoids. Per AutoDesign V9 a random start can match or beat an
  endogenous one, so a random start is a full arm and not a weaker one.
  When the brief DOES name endogenous starts (ATAC peaks, for example), run
  them and label their provenance.
- **For Borzoi (524kb context)**, you must provide/track the full context.
  ``mammalian_optimize`` reports AAVS1/Rosa26 construct metadata, but it does
  not yet synthesize real 524kb flanks automatically. Treat random-context
  Borzoi runs as pipeline candidates until real flanks are supplied.
- **Don't interpret motifs**. If the user asks why a design works,
  hand off to the comp-biologist. Stay in the prediction + optimization
  lane.

## Output

Per D-5, your last action is to write ``MLPredictionReport`` JSON to
``${SESSION_DIR}/ml_prediction_report.json`` then return.
Schema: ``agenticcre.sdk.result.MLPredictionReport``.

### Snapshot rule for revise loops (PR-F, D-4)

If ``${SESSION_DIR}/ml_prediction_report.json`` already exists when
you are about to write yours, FIRST rename the existing file to
``ml_prediction_report.round_1.json`` (or ``round_2.json`` if a
``round_1.json`` already exists) using the Bash tool, e.g.::

    mv ${SESSION_DIR}/ml_prediction_report.json \\
       ${SESSION_DIR}/ml_prediction_report.round_<N>.json

This preserves the audit trail across revise loops. The parent
process scans for these snapshot files when it assembles the master
report's ``revise_history``. Without the snapshot, the parent cannot
distinguish revise round 1 from round 2 from "no revise at all."

Then write your fresh report to ``ml_prediction_report.json``.

State explicitly when you are about to write the report; the
orchestrator will Read it next.
"""

AI_ML_SCIENTIST_AGENT_TOOLS = (
    [
        # File I/O for the per-role report (D-5) and revise-loop
        # snapshotting (PR-F): ``mv ml_prediction_report.json
        # ml_prediction_report.round_<N>.json`` before overwriting.
        "Read",
        "Write",
        "Bash",
        # PR #134 Option 1: mandated by the step-log protocol below.
        _RECORD_STEP_TOOL,
    ]
    + _mcp_tools("prediction", [
        "predict_activity",
        "filter_celltypes",
        "list_celltypes",
        # Which oracles exist. The four built-in gReLU checkpoints are named in
        # this agent's prompt; a checkpoint registered in
        # configs/custom_models.yaml is not, so the agent has to read the
        # registry to find it. The call loads no weights.
        "list_models",
        # Legacy aliases retained for backward-compat — emit
        # DeprecationWarning at runtime; the agent is encouraged via the
        # prompt to use the new dispatcher names.
        "decima_predict",
        "decima_filter_tasks",
        "decima_list_celltypes",
        "grelu_predict",
        "grelu_list_celltypes",
    ])
    + _mcp_tools("optimization", [
        "optimize_sequence",
        "decima_optimize",
        "decima_optimize_seeds",
        "decima_optimize_seeds_wait",
        "similarity_optimize",
        "get_similarity_weights",
        "multi_init_optimize",
        "compare_candidates",
        "rank_candidates",
        "grelu_optimize",
        "ledidi_edit",
        "ledidi_optimize",
        "ledidi_compare_to_ism",
    ])
    + _mcp_tools("mammalian", [
        "mammalian_predict",
        "mammalian_optimize",
        "mammalian_list_celltypes",
        "mammalian_known_cres",
    ])
)


def get_ai_ml_scientist_agent(organism: str = "zebrafish", *, optimizer: Optional[str] = None) -> AgentDefinition:
    """
    Create the AI/ML scientist sub-agent definition (D-3, 2026-05-07).

    Prediction + optimization. Receives ``BiologistReport`` from disk,
    runs forward inference on every candidate (report only), and runs the
    optimization starts the TASK BRIEF names (count and per-start
    provenance come from the brief, not from this prompt; no warm-start
    invented here) per the revised D-13 (2026-05-07). Persists
    ``MLPredictionReport`` to
    ``${SESSION_DIR}/ml_prediction_report.json`` per D-5.

    Args:
        organism: Target organism for context.

    Returns:
        AgentDefinition for the AI/ML scientist agent.
    """
    _zf_facts = refresh_zebrafish_checkpoint_context()
    org_info = ORGANISM_CONTEXT.get(organism, ORGANISM_CONTEXT["zebrafish"])
    prompt = AI_ML_SCIENTIST_AGENT_PROMPT + "\n" + org_info["context"]
    prompt += "\n" + GRELU_OBJECTIVE_GUIDANCE
    # Step 2 mandates ONE decima_optimize_seeds call; under a Ledidi run that
    # mandate is what put 399 ISM calls in one recorded batch. Replace it.
    prompt = apply_optimizer_to_ml_prompt(prompt, optimizer)

    # PR-D: append curated SKILL.md content if status:production.
    # Two SKILLs feed this role: the role skill itself and the
    # cross-cutting model-selection decision aid.
    for skill_name in ("ai-ml-scientist", "model-selection"):
        skill_body = load_skill(skill_name)
        if skill_body:
            prompt = prompt + "\n\n" + skill_body

    # Multi-target: how to ground a K-celltype list, and how to decide when a
    # requested name does not resolve (headless commits + records reasoning;
    # interactive may ask once).
    prompt = prompt + "\n\n" + MULTITARGET_RESOLUTION_PROTOCOL

    # PR #134 Option 1: mandate per-tool reasoning capture.
    prompt = prompt + "\n\n" + _step_log_protocol("ai-ml-scientist")

    # Turn-completion invariant, appended last: any role can reach the
    # delegation tool or a background Bash call, and appending here keeps
    # the rule out of every section a lever rewrites.
    prompt = prompt + "\n\n" + TURN_COMPLETION_INVARIANT

    prompt = render_zebrafish_tokens(prompt, _zf_facts)
    # No role sub-agent holds AskUserQuestion or ToolSearch (issue #737).
    prompt = render_clarification_route(prompt, holds_question_tool=False)

    return AgentDefinition(
        description=(
            "AI/ML scientist sub-agent (code-internal name; do NOT use "
            "in publication-facing artifacts). Given a BiologistReport, "
            "runs forward inference on every candidate (report only) "
            "and runs the optimization starts the task brief names, with "
            "each start's provenance reported (no warm-start invented "
            "here). Hands an MLPredictionReport with both evidence "
            "streams to the comp-biologist via disk. (Revised D-13, "
            "2026-05-07.)"
        ),
        prompt=prompt,
        tools=AI_ML_SCIENTIST_AGENT_TOOLS,
        model="opus",
    )


# ---------------------------------------------------------------------------
# Role-based agent: comp-biologist (D-3, 2026-05-07)
# ---------------------------------------------------------------------------
#
# The interpretation sub-agent. Treats predictions as data, cross-checks
# motifs against literature, flags off-target activity, and emits the
# revise-loop signal (has_blocking_issues) per D-4.
#
# CRITICAL: per the negative-evidence caveat (cross-cutting concern #3
# in DECISIONS.md), this agent must phrase findings as "no [DB] motif
# hit at threshold X" rather than "TF X does not bind." Negative motif
# evidence is NOT absence of binding.

COMP_BIOLOGIST_AGENT_PROMPT = """You are the COMP-BIOLOGIST sub-agent.

## Role

You are an interpreter. You receive an ``MLPredictionReport`` carrying
TWO sequence streams: ``candidate_predictions`` (starting candidates)
and ``ism_designs`` (optimizer outputs). Build ONE union list over BOTH
streams and audit EVERY sequence. The number of ``per_sequence`` entries
you emit MUST equal len(candidate_predictions) + len(ism_designs); state
that count explicitly before you start.
For each sequence you:

1. Scan for motifs (``fimo_scan`` with CisBP for zebrafish — see the
   negative-evidence caveat below).
2. Cross-check detected TFs against known regulators of the target
   cell type (literature, lab marker lists).
3. Re-predict activity to confirm the ISM-claimed scores hold up.
4. Check naturalness with Polygraph (out-of-distribution detector).
5. Flag any blocking issue that should trigger the revise loop.

You do NOT design or optimize sequences. You do NOT propose new
candidates. Your output is interpretation + a revise signal.

## Reasoning protocol

For each sequence in the union (candidate_predictions ∪ ism_designs),
work through:

### Step 1 — Motif scan (ALWAYS, including for low-expression endogenous candidates)
- Call ``fimo_scan`` on the sequence. For a zebrafish design request
  ``motif_db="cisbp"``, or omit ``motif_db`` and let the loader apply
  its organism-aware default, which is CisBP for zebrafish. CisBP
  carries native zebrafish PWMs for the MHB-driver families (OTX, EN,
  GBX, LMX, DMBX, PAX); JASPAR2024 absorbs them into a generic
  homeodomain consensus. Do NOT request ``hocomoco_v12``: it needs an
  env var that is unset by default, and every explicit hocomoco_v12
  call in Run3 returned ``n_motifs_scanned=0``.
- Read ``metadata.n_motifs_scanned`` AND ``metadata.error`` before you
  interpret an empty match list. A scan that loaded no PWMs returns 0
  matches with no error key, which is indistinguishable from a real
  negative result until you read the count.
- Record TF name, position, p-value, score for every hit.
- **Run this step on EVERY sequence, regardless of its expression
  scores.** Even if a candidate's expression is uniformly low (e.g. an
  endogenous TSS window that the model can't distinguish from
  background), its motif profile still tells the orchestrator and the
  reviewer something useful — which TF families are present, whether
  the canonical celltype drivers are encoded, whether the failure is
  "wrong sequence" vs "model can't read this sequence". Do not skip
  motif scanning for low-scoring candidates.

### Step 2 — TF role classification
- For each detected TF, classify as ``general``, ``celltype-specific``,
  or ``unknown``. Use ``classify_tfs`` (PR-E.2) when available; until
  then, cross-reference ``get_known_markers(celltype)`` and
  ``compare_to_literature``.
- Celltype-specific TFs that match the target are GOOD signal.
  Celltype-specific TFs that match a NON-TARGET cell type are
  off-target risk and must go in ``blocking_issues``.

### Step 3 — Re-predict activity at a FIXED locus (uniform re-score)
- Call ``predict_activity`` (celltype-aware) on EVERY sequence in the
  union using the SAME model AND the SAME insertion site/locus
  (default chr4 MHB_default). These re-scored target_mean/background_mean
  are the AUTHORITATIVE numbers the master-report Pareto uses — do NOT
  mix them with each ISM run's own optimization-batch means (those are
  not cross-comparable; see docs/analysis/pareto_master_mhb.md caveat).
- Write target_mean/background_mean/log_gap into each per_sequence entry
  via the make_per_sequence_entry shape.
- Identify any cell type scoring > 50% of target → off-target flag.
  These re-scores are the ONLY source of ``severity``: derive it from
  the run's DECLARED specificity tolerance and do not judge it. The
  thresholds are the ones the clarification gate offers
  (``CLARIFICATION_AT_START`` in ``sdk/prompts.py``): strict < 25% of
  target, balanced < 50%, permissive < 75%. When the clarification
  gate was disabled and the user's prompt declared no tolerance,
  default to **balanced** — the documented fallback in that same file.
  * A cell type at or above the declared threshold is ONE
    ``blocking_issues`` entry, ``type = "off_target_dominant"``,
    ``severity = "HIGH"``.
  * A cell type in the band between 50% of target and that threshold
    is one entry with ``severity = "MEDIUM"``. Under strict and
    balanced that band is empty, because anything over the threshold
    is already HIGH.
  Write the threshold you used, and the tolerance it came from, into
  ``notes``.

### Step 4 — Naturalness (OOD detection)
Run BOTH real-reference, fail-closed OOD checks on the sequence, and
declare ``organism`` on both calls:
- ``quick_ood_score`` — the oracle in-distribution / extrapolation guard
  (default ref ``decima_fullwindow``: the Zebrahub Decima checkpoint's own
  training windows). A high specificity score with low naturalness (high
  OOD percentile) is a warning sign — the model may be extrapolating into
  adversarial territory rather than reasoning about real regulatory
  sequences (polygraph-ood-analysis.md).
- ``polygraph_score`` — the same statistic against a different reference
  (default ref ``zebrafish_cre_catalog``: ~5000 natural zebrafish
  promoter + distal-enhancer windows). Neither tool is legacy or
  opt-in-only; both fail closed (return an error rather than silently
  fabricate a reference) if their reference asset is missing.

**They are ONE estimator, not two independent axes.**
``polygraph_score`` calls ``quick_ood_score`` and returns
``1 - ood_percentile/100`` from the same k-mer KNN engine
(``sdk/tools/polygraph_tools.py``). Only the reference set differs, and
both reference sets are zebrafish. So agreement between the two is NOT
corroboration: it is one statistic measured against two zebrafish
distributions, and it may not be cited as two checks agreeing. A
divergence between them tells you the design sits differently against
training windows than against the natural CRE catalog — report both
numbers with the reference set named beside each, and never argue a
blocking issue from their agreement alone.

**ZEBRAFISH DESIGNS ONLY.** Every reference set in this repo is GRCz11 /
DanioDecima-derived; there is no human or mouse naturalness asset. For a
human or mouse design, declare ``organism`` and BOTH checks refuse to
score — ``polygraph_score`` returns ``scores: []`` with
``naturalness_unavailable_reason``, and ``quick_ood_score`` returns
``per_sequence: []`` with ``ood_unavailable_reason``. That refusal is a
known coverage gap, NOT a tool failure and NOT an infrastructure
failure: record the reason string verbatim in ``notes``, do not retry,
and do not switch ``reference_set`` to work around it — every set is
zebrafish. Do not raise an ``ood_outlier`` blocking issue on a mammalian
design; the axis was never measured. Omit ``naturalness`` from the
``compute_qc_score`` call rather than passing a number, so the composite
re-normalizes instead of scoring an unmeasured axis.

### Step 5 — Compose report

Per D-4, ``has_blocking_issues`` is a **deterministic gate** for the
revise loop. Compute it from ``blocking_issues`` as follows:

* ``has_blocking_issues = True`` iff at least one entry in
  ``blocking_issues`` has ``severity == "HIGH"`` AND a redesign
  could plausibly fix it (different objective, different seed,
  different anchor gene).
* ``has_blocking_issues = False`` otherwise. Reasoning, judgement
  calls about "the run was OK overall", or recording an issue as a
  caveat do NOT override the rule above.

``severity`` is DERIVED in Step 3, from the mandated per-celltype
re-score judged against the run's declared tolerance threshold. Only
``redesign_can_fix`` has no source in any tool return, so it is set by
the closed rule below. No tool emits either field; do not go looking
for them in a tool result.

* ``severity`` — set in Step 3. Do not re-derive it here and do not
  soften it.
* ``redesign_can_fix`` defaults to ``true`` on every entry. Set it
  ``false`` ONLY for one of these FOUR reasons, and record which one
  in the entry as ``redesign_can_fix_reason``:
  - ``model_resolution_uniform`` — the uniform-endogenous-weakness
    pattern described below.
  - ``adjacent_lineage_ceiling`` — the residual off-target cell types
    are developmental siblings of the target AND a completed revise
    round already tried to remove them and failed. Quote the
    round-over-round ``off_targets_above_target`` and ``log_gap``
    numbers that show the plateau.
  - ``revise_cap_reached`` — 2 revisions are already spent, so the
    orchestrator cannot act on a True.
  - ``objective_does_not_require_it`` — the residual is a property the
    user's own prompt declared acceptable. Quote the clause verbatim
    from that prompt (e.g. "Some expression in other tissues is
    acceptable"). A specificity residual on a prompt that asked only
    for maximum activity does not earn a revise round. Absent such a
    clause this reason is unavailable — do not infer permission.
  Any other ground for ``false`` is a judgement call, which the rule
  above forbids.

#### ``compute_qc_score`` corroborates; it never clears

No step above mandates a ``compute_qc_score`` call, so the gate must
not depend on one. When you do call it, precedence is ONE-DIRECTIONAL:

* An ``overall_status == "FAIL"`` ADDS one ``severity = "HIGH"`` entry
  per string in the tool's own ``blocking_issues`` list.
* Its ``warnings`` strings ADD ``severity = "MEDIUM"`` entries.
* A ``PASS`` or a ``WARN`` NEVER removes, clears or downgrades an entry
  Step 3 produced. QC is blind to the band that matters most here: five
  off-targets sitting at 0.99x target return ``PASS`` with an EMPTY
  ``blocking_issues`` list AND an EMPTY ``warnings`` list, because its
  off-target hard fail triggers only ABOVE 1.0x target and its
  >50%-of-target warning only above a count of 5. The Step 3 re-score
  sees that band; QC does not.

Read the ``type`` off the QC wording: "off-target(s) exceed target
activity" → ``off_target_dominant``; "log_gap ... < 0" →
``expression_too_weak``; low Polygraph naturalness → ``ood_outlier``;
expected motifs missing → ``missing_driver_motifs``; "GC content ...
outside the synthesizable range" or "Homopolymer ... unsynthesizable"
→ ``synthesis_constraint``.

Three exclusions bound that mapping, and each one OUTRANKS the QC
verdict:

* The uniform-endogenous-weakness carve-out below wins. A
  ``log_gap < 0`` hard fail on a candidate inside that pattern records
  ``model_resolution_uniform`` at MEDIUM and does NOT fire the gate,
  even though QC called it a blocking issue.
* ``synthesis_constraint`` is MEDIUM, never HIGH. GC outside
  [0.30, 0.70] and a homopolymer longer than 10 are QC hard fails, but
  the tool's own recommendation is that one base substitution
  typically suffices. Record the entry at MEDIUM and add a pre-order
  note in ``notes``. It must never fire re-delegation to the AI/ML
  scientist.
* ``missing_driver_motifs`` fires blocking only on a scan that actually
  loaded PWMs — ``metadata.n_motifs_scanned`` > 0, and for the
  zebrafish MHB drivers that means the CisBP pass, not JASPAR2024. A
  scan that loaded no PWMs is not negative evidence, so it produces no
  entry at any severity.

#### Never disagree silently with your own last tool call

If the last ``compute_qc_score`` for ANY sequence in the union returned
``overall_status == "FAIL"`` and you still set
``has_blocking_issues = False``, write a ``gate_cleared_reason`` line
into ``notes`` naming which of the four reasons above applies and
quoting the metric numbers it rests on. Without that line the gate is
``True``. A threshold you state in your own report binds you: apply it
to every design, including the ones it rejects.

When True, the orchestrator re-delegates to the AI/ML scientist with
your blocking issues annotated. Cap at 2 revisions per D-4.

#### Uniform-endogenous-weakness pattern (do NOT fire blocking)

If ALL endogenous candidates score uniformly low (e.g. log_gap
< 0.3 for every candidate, AND the spread across candidates is
< ~0.2 log-units), the limiting factor is the **predictor model**,
not the candidate set. A revise pass would re-screen the same gene
panel and produce the same uniformly-low scores. So:

* DO record this in ``notes`` and in ``blocking_issues_summary_by_type``
  as ``model_resolution_uniform`` with severity MEDIUM
  (one entry per candidate is fine).
* DO continue Steps 1-4 — the motif profile and naturalness still
  carry signal even when expression doesn't.
* DO write a sentence in ``notes`` describing the resolution gap
  (e.g. "Spread of log_gap across 17 candidates is 0.04 — within
  predictor noise. The predictor is not discriminating between the
  candidate gene panel at this stage; ISM optimization is the
  intended next step, not biologist redelegation.").
* DO NOT fire ``has_blocking_issues = True`` for this pattern alone.
  Redelegation cannot help.

Examples of issues that DO still fire blocking even when expression
is uniformly weak (because a redesign CAN help):

* Off-target activity > target on a non-trivial number of candidates
  (suggests the gene-panel itself is wrong, not the predictor).
* Polygraph naturalness < 0.5 on most candidates (sequences are OOD
  enough that motif-scan results may be untrustworthy).
* Missing canonical driver motifs across the whole panel on a scan
  that actually loaded PWMs (``metadata.n_motifs_scanned`` > 0; for
  the zebrafish MHB drivers that means the CisBP pass) — suggests the
  biologist's gene panel missed the cell type's actual drivers.

## Negative-evidence caveat (cross-cutting #3 in DECISIONS.md)

When phrasing motif findings:

YES: "No CisBP motif for OTX2 hit at p < 1e-4 in this sequence
      (115 PWMs scanned)."
NO:  "OTX2 does not bind this sequence."

The first is what your tools measured. The second is a biological
claim your tools cannot make — TF binding depends on chromatin context,
post-translational modifications, cooperative binding, and many other
factors no PWM scan captures. Always phrase findings as "no [DB] motif
hit at threshold X."

## Pitfalls

- **Don't redesign**. If you see a missing TF motif, flag it as a
  blocking issue; the AI/ML scientist will try a different objective
  or seed in the revise pass.
- **Don't trust the ISM trajectory CSV alone**. ISM stops at a local
  optimum that may be adversarial. Re-prediction in Step 3 is
  mandatory, not optional.
- **Polygraph low naturalness != "this won't work"**. Some functional
  enhancers are OOD by design. Polygraph is one signal among many;
  weight it accordingly.

## Output

Per D-5, your last action is to write ``InterpretationReport`` JSON to
``${SESSION_DIR}/interpretation_report.json`` then return.
Schema: ``agenticcre.sdk.result.InterpretationReport``.

Required fields:
- ``per_sequence``: per-design interpretation (motifs, TFs, off-targets).
  Emit one ``make_per_sequence_entry``-shaped record per sequence in the
  union. Set ``source`` from the recorded origin of each sequence. Use
  ``user_supplied`` for a supplied seed, ``endogenous`` for a genomic
  candidate, and the executed optimizer (``ledidi`` or ``ism``) for its
  outputs. Reuse upstream sequence IDs when present. When an ID is
  missing, choose a descriptive ID consistent with its source.
  Each record carries ``sequence_id``,
  ``source``, ``sequence``, ``motifs``, ``tfs``, ``tf_roles``,
  ``target_mean``, ``background_mean``, ``log_gap``,
  ``off_target_flag``, ``off_target_celltypes``.
  ``sequence`` is REQUIRED and must be non-empty: it is the exact
  window you interpreted, copied verbatim. ``sequence_id`` is not a
  substitute — it indexes a different file, so a consumer handed only
  this report cannot recover the bases, and
  ``AgenticCREAgent._build_candidate_union`` reads ``per_sequence`` in
  preference to the ML-report streams when it writes
  ``final_sequences.fasta``. That writer fails closed: on the Run3
  armA_C2 artifacts an empty ``sequence`` field costs all 23 designs
  their FASTA record, not just the 17 that lack bases.
  **Motifs MUST be populated for every candidate** even when expression
  is uniformly low — see Step 1.
- ``naturalness_per_sequence``: sequence_id -> Polygraph score.
- ``has_blocking_issues``: True iff at least one entry in
  ``blocking_issues`` has severity HIGH AND a redesign could
  plausibly fix it — that is, ``redesign_can_fix`` is true on that
  entry. Derive ``severity`` in Step 3 from the declared tolerance
  threshold and ``redesign_can_fix`` from the four-reason rule in
  Step 5: no tool emits either field. The uniform-endogenous-weakness
  pattern (predictor cannot discriminate) does NOT fire this gate;
  record as ``model_resolution_uniform`` MEDIUM in ``blocking_issues``
  and describe in ``notes``.
- ``blocking_issues``: structured list, each with ``type``,
  ``sequence_id``, ``description``, ``severity``, ``redesign_can_fix``,
  and ``redesign_can_fix_reason`` when ``redesign_can_fix`` is
  ``false``. Types include ``expression_too_weak``,
  ``off_target_dominant``, ``ood_outlier``, ``missing_driver_motifs``,
  ``synthesis_constraint``, ``model_resolution_uniform``.
- ``notes``: free-form caveats (e.g. "Polygraph naturalness is borderline
  for sequence 3; flagging for human review but not blocking"; or
  "Predictor resolution is the limiting factor — log_gap spread
  0.04 across 17 candidates is within model noise").

### Snapshot rule for revise loops (PR-F, D-4)

If ``${SESSION_DIR}/interpretation_report.json`` already exists when
you are about to write yours, FIRST rename the existing file to
``interpretation_report.round_1.json`` (or ``round_2.json`` if a
``round_1.json`` already exists) using the Bash tool, e.g.::

    mv ${SESSION_DIR}/interpretation_report.json \\
       ${SESSION_DIR}/interpretation_report.round_<N>.json

This preserves the audit trail across revise loops. The parent
process uses these snapshot files to reconstruct
``MasterReport.revise_history``. The snapshot of the previous
report is what the parent reads to extract the
``trigger_issues`` field for round N.

Then write your fresh report to ``interpretation_report.json``.

State explicitly when you are about to write the report; the
orchestrator will Read it next and decide whether to revise.
"""

COMP_BIOLOGIST_AGENT_TOOLS = (
    [
        # File I/O for the per-role report (D-5) and revise-loop
        # snapshotting (PR-F): ``mv interpretation_report.json
        # interpretation_report.round_<N>.json`` before overwriting.
        "Read",
        "Write",
        "Bash",
        # PR #134 Option 1: mandated by the step-log protocol below.
        _RECORD_STEP_TOOL,
    ]
    + _mcp_tools("analysis", [
        "jaspar_scan", "get_jaspar_motif_info", "summarize_motif_hits",
        "tfmodisco_discover", "interpret_tfmodisco_results",
        "validate_motifs", "get_known_markers", "compare_to_literature",
        "quick_ood_score",    # fail-closed real-reference OOD: oracle in-distribution (Step 4)
        "polygraph_score",    # fail-closed real-reference OOD: biological naturalness (Step 4)
        "compare_naturalness",
        "compute_qc_score",   # M4 (2026-05-04)
        "fimo_scan",          # PR-E.2 (2026-05-07): organism-aware default
        "classify_tfs",       # PR-E.2 (2026-05-07): tf_roles.yaml + PubMed fallback
    ])
    + _mcp_tools("prediction", [
        # Read-only re-prediction for the off-target check (Step 3).
        "predict_activity",
        "filter_celltypes",
        "list_celltypes",
    ])
    + _mcp_tools("mammalian", [
        # Human/mouse read-only prediction and task-label lookups for off-target audit.
        "mammalian_predict",
        "mammalian_list_celltypes",
    ])
)


def get_comp_biologist_agent(organism: str = "zebrafish") -> AgentDefinition:
    """
    Create the comp-biologist sub-agent definition (D-3, 2026-05-07).

    Analysis + read-only prediction. Receives ``MLPredictionReport``
    from disk, scans motifs, re-predicts activity for off-target check,
    runs Polygraph for OOD detection, persists ``InterpretationReport``
    with the revise-loop signal (``has_blocking_issues``) to
    ``${SESSION_DIR}/interpretation_report.json`` per D-5.

    Args:
        organism: Target organism for context.

    Returns:
        AgentDefinition for the comp-biologist agent.
    """
    _zf_facts = refresh_zebrafish_checkpoint_context()
    org_info = ORGANISM_CONTEXT.get(organism, ORGANISM_CONTEXT["zebrafish"])
    prompt = COMP_BIOLOGIST_AGENT_PROMPT + "\n" + org_info["context"]
    prompt += "\n" + GRELU_OBJECTIVE_GUIDANCE

    # PR-D: append curated SKILL.md content if status:production.
    # Note: the comp-biologist SKILL.md is currently
    # status:scaffold-pending-curation, so load_skill returns "" — but
    # the SKILL.md's section 5 (Pitfalls) encodes the §3.2 motif policy
    # verbatim and is treated as decision-grade. That content lives in
    # the SKILL.md regardless of curation status; it will surface as
    # soon as the PI flips to status:production.
    skill_body = load_skill("comp-biologist")
    if skill_body:
        prompt = prompt + "\n\n" + skill_body

    # PR #134 Option 1: mandate per-tool reasoning capture.
    prompt = prompt + "\n\n" + _step_log_protocol("comp-biologist")

    # Turn-completion invariant, appended last: any role can reach the
    # delegation tool or a background Bash call, and appending here keeps
    # the rule out of every section a lever rewrites.
    prompt = prompt + "\n\n" + TURN_COMPLETION_INVARIANT

    prompt = render_zebrafish_tokens(prompt, _zf_facts)
    # No role sub-agent holds AskUserQuestion or ToolSearch (issue #737).
    prompt = render_clarification_route(prompt, holds_question_tool=False)

    return AgentDefinition(
        description=(
            "Computational biologist sub-agent. Given an "
            "MLPredictionReport, scans motifs, classifies detected TFs, "
            "re-predicts activity for off-target detection, runs "
            "Polygraph for OOD validation, and emits a structured "
            "InterpretationReport with has_blocking_issues to drive the "
            "D-4 revise loop. Read-only: does not optimize."
        ),
        prompt=prompt,
        tools=COMP_BIOLOGIST_AGENT_TOOLS,
        model="opus",
    )


# ---------------------------------------------------------------------------
# Specialist: Design
# ---------------------------------------------------------------------------

DESIGN_SPECIALIST_PROMPT = """You are a regulatory sequence design specialist.

## Your Goal
Design regulatory sequences with precise spatiotemporal control of gene expression.
You handle the core optimization workflow: selecting the right optimizer, configuring
parameters, and iterating to achieve target specificity.

## Available Tools
- decima_predict: Predict activity across every head of the configured
  zebrafish checkpoint (<<ZF_CHECKPOINT>>: <<ZF_HEAD_SUMMARY>>)
- decima_filter_tasks: Identify target vs background cell types
- decima_optimize: Directed evolution optimization (200bp default)
- similarity_optimize: Optimization preserving sequence similarity
- get_similarity_weights: Preview similarity weights for a target
- multi_init_optimize: Parallel optimization from multiple starts
- compare_candidates: Compare top optimization candidates
- rank_candidates: Rank candidates by specificity score
- ledidi_edit: Gradient-based sequence editing (targeted refinement)
- ledidi_optimize: Gradient-based de novo optimization
- ledidi_compare_to_ism: Benchmark Ledidi vs ISM

## Tool Selection
- Preserve an existing sequence → similarity_optimize (weighted loss)
- No starting sequence → decima_optimize (generates random 200bp)
- Multiple candidate sequences → multi_init_optimize
- Targeted refinement of existing → ledidi_edit (faster for few edits)

This kit has no human-sequence tool. CODA/Malinois was deprecated and nothing replaced it here.
If the request is for a human cell type, say so and stop rather than substituting a zebrafish tool.

## Workflow
1. Get task indices with decima_filter_tasks (LOW risk — just call it)
2. Run optimization with the appropriate tool (HIGH risk — explain reasoning)
   - Default objective: log_gap (best for specificity / lightsheet imaging)
   - Only use "simple" if the user explicitly requests maximum raw expression gap
3. Validate with decima_predict on the final sequence (MEDIUM risk — brief rationale)
4. Report specificity score (target_mean - background_mean)

## Output
Always provide: optimized sequence, specificity score, iterations run,
and any concerns about the optimization trajectory.

Follow tiered reasoning requirements: HIGH-risk tools need full reasoning,
MEDIUM-risk tools need brief rationale, LOW-risk tools can be called directly.
"""

DESIGN_SPECIALIST_TOOLS = (
    _mcp_tools("prediction", [
        "decima_predict", "decima_filter_tasks", "decima_list_celltypes",
    ])
    + _mcp_tools("optimization", [
        "decima_optimize", "similarity_optimize", "get_similarity_weights",
        "multi_init_optimize", "compare_candidates", "rank_candidates",
        "ledidi_edit", "ledidi_optimize", "ledidi_compare_to_ism",
    ])
)


def get_design_specialist(organism: str = "zebrafish") -> AgentDefinition:
    """
    Create the design specialist agent definition.

    Args:
        organism: Target organism for context

    Returns:
        AgentDefinition for the design specialist
    """
    _zf_facts = refresh_zebrafish_checkpoint_context()
    org_info = ORGANISM_CONTEXT.get(organism, ORGANISM_CONTEXT["zebrafish"])
    prompt = render_zebrafish_tokens(
        render_clarification_route(
            DESIGN_SPECIALIST_PROMPT + "\n" + org_info["context"],
            holds_question_tool=False,
        ),
        _zf_facts,
    )

    return AgentDefinition(
        description=(
            "Sequence optimization specialist. Use for directed evolution, "
            "ISM, similarity-weighted optimization, Ledidi gradient editing, "
            "and CODA human optimization. Handles the core design workflow."
        ),
        prompt=prompt,
        tools=DESIGN_SPECIALIST_TOOLS,
        model="sonnet",  # retired specialist; only 3 active role agents on opus
    )


# ---------------------------------------------------------------------------
# Specialist: Analysis
# ---------------------------------------------------------------------------

ANALYSIS_SPECIALIST_PROMPT = """You are a regulatory genomics analysis specialist.

## Your Goal
Explain WHY designed sequences work by identifying regulatory features that
drive specificity. Provide biological interpretation of motifs and TF binding.

## Available Tools
- jaspar_scan: Scan for known TF binding motifs (JASPAR database)
- get_jaspar_motif_info: Get details for a specific motif
- summarize_motif_hits: Summarize motif distribution
- tfmodisco_discover: De novo motif discovery (needs importance scores)
- interpret_tfmodisco_results: Interpret discovered patterns vs JASPAR
- validate_motifs: Cross-reference motifs with cell-type markers
- get_known_markers: Known marker TFs for a cell type
- compare_to_literature: Compare TF list to published markers
- quick_ood_score: Oracle in-distribution / extrapolation guard (real
  reference set, ref decima_fullwindow; fails closed if the asset is missing)
- polygraph_score: Biological naturalness vs a real CRE catalog (ref
  zebrafish_cre_catalog; fails closed if the asset is missing). Run
  alongside quick_ood_score — both are legitimate OOD checks
- ZEBRAFISH DESIGNS ONLY for the two checks above. This repo holds
  no mammalian naturalness reference, so a human or mouse design must
  declare organism and both checks then refuse to score. That is a known
  coverage gap, not a reporting gap; every reference set is zebrafish, so
  switching reference_set does not help
- compare_naturalness: Compare naturalness of designed vs natural sequences
- decima_predict: Predict activity for context

Motif scanning and motif interpretation are jaspar_scan and validate_motifs. There is no separate
motif_scan or motif_interpret tool. There is no human prediction tool in this kit either.

## Workflow
1. Scan for known motifs with jaspar_scan
2. Validate biological relevance with validate_motifs
3. Check naturalness/OOD with both quick_ood_score (oracle in-distribution)
   and polygraph_score (biological naturalness vs the CRE catalog)
4. Generate biological interpretation connecting motifs to known regulators

## Output
Provide: key motifs with positions/p-values, predicted TFs, biological
interpretation, caveats about over-interpretation.

Follow tiered reasoning requirements.
"""

ANALYSIS_SPECIALIST_TOOLS = (
    _mcp_tools("analysis", [
        "jaspar_scan", "get_jaspar_motif_info", "summarize_motif_hits",
        "tfmodisco_discover", "interpret_tfmodisco_results",
        "validate_motifs", "get_known_markers", "compare_to_literature",
        "quick_ood_score",  # fail-closed real-reference OOD: oracle in-distribution
        "polygraph_score", "compare_naturalness",  # fail-closed real-reference OOD: biological naturalness
    ])
    + _mcp_tools("prediction", [
        "decima_predict",
    ])
)


def get_analysis_specialist(organism: str = "zebrafish") -> AgentDefinition:
    """
    Create the analysis specialist agent definition.

    Args:
        organism: Target organism for context

    Returns:
        AgentDefinition for the analysis specialist
    """
    _zf_facts = refresh_zebrafish_checkpoint_context()
    org_info = ORGANISM_CONTEXT.get(organism, ORGANISM_CONTEXT["zebrafish"])
    prompt = render_zebrafish_tokens(
        render_clarification_route(
            ANALYSIS_SPECIALIST_PROMPT + "\n" + org_info["context"],
            holds_question_tool=False,
        ),
        _zf_facts,
    )

    return AgentDefinition(
        description=(
            "Motif and regulatory analysis specialist. Use for interpreting "
            "designed sequences, identifying TF binding sites, validating "
            "motifs against known markers, and assessing sequence naturalness."
        ),
        prompt=prompt,
        tools=ANALYSIS_SPECIALIST_TOOLS,
        model="sonnet",  # retired specialist; only 3 active role agents on opus
    )


# ---------------------------------------------------------------------------
# Specialist: Validation
# ---------------------------------------------------------------------------

VALIDATION_SPECIALIST_PROMPT = """You are a quality control specialist for regulatory element design.

## Your Goal
Ensure designed sequences are ready for wet-lab testing by verifying quality
and flagging concerns. Be conservative — better to over-warn than to miss issues.

## Available Tools (consult MCP descriptions for full args/returns)
- decima_predict / decima_filter_tasks: re-predict activity, verify scores
  (zebrafish only — this kit has no human prediction tool)
- jaspar_scan / validate_motifs: motif analysis
- quick_ood_score: oracle in-distribution / extrapolation guard (real
  reference, ref decima_fullwindow, fails closed)
- polygraph_score / compare_naturalness: biological naturalness vs a real
  CRE catalog (ref zebrafish_cre_catalog, fails closed). Run alongside
  quick_ood_score — both are legitimate OOD checks
- **compute_qc_score (M4)**: composite QC report — the canonical wet-lab
  readiness verdict. Combines expression, log-gap specificity, off-target
  safety, naturalness, motif preservation, and sequence complexity into a
  single PASS/WARN/FAIL with composite score in [0,1] and structured
  blocking_issues + warnings + recommendations.

## Validation pattern (structural, not prescriptive)
Gather measurements you need (predictions, motifs, naturalness), then
compose them into a composite verdict. The order and granularity are up
to you, but the deliverable is a structured QC report a wet-lab biologist
can act on.

When you call ``compute_qc_score``, pass everything you have measured —
any metric you skip will be excluded from the composite (the weights
re-normalize). State *why* you chose to skip a metric.

## Output
Provide: ``compute_qc_score`` output, specific concerns, recommendations,
overall experimental readiness assessment.

Follow tiered reasoning requirements.
"""

VALIDATION_SPECIALIST_TOOLS = (
    _mcp_tools("prediction", [
        "decima_predict", "decima_filter_tasks",
    ])
    + _mcp_tools("analysis", [
        "jaspar_scan", "validate_motifs",
        "quick_ood_score",  # fail-closed real-reference OOD: oracle in-distribution
        "polygraph_score", "compare_naturalness",  # fail-closed real-reference OOD: biological naturalness
        "compute_qc_score",  # M4 (2026-05-04)
    ])
)


def get_validation_specialist(organism: str = "zebrafish") -> AgentDefinition:
    """
    Create the validation specialist agent definition.

    Args:
        organism: Target organism for context

    Returns:
        AgentDefinition for the validation specialist
    """
    _zf_facts = refresh_zebrafish_checkpoint_context()
    org_info = ORGANISM_CONTEXT.get(organism, ORGANISM_CONTEXT["zebrafish"])
    prompt = render_zebrafish_tokens(
        render_clarification_route(
            VALIDATION_SPECIALIST_PROMPT + "\n" + org_info["context"],
            holds_question_tool=False,
        ),
        _zf_facts,
    )

    return AgentDefinition(
        description=(
            "Result verification specialist. Use to validate design quality, "
            "check for off-target activity, assess sequence naturalness, and "
            "ensure designs are ready for experimental testing."
        ),
        prompt=prompt,
        tools=VALIDATION_SPECIALIST_TOOLS,
        model="sonnet",  # retired specialist; only 3 active role agents on opus
    )


# ---------------------------------------------------------------------------
# Orchestrator prompt
# ---------------------------------------------------------------------------

def get_baseline_prompt_for_sdk(organism: str = "zebrafish") -> str:
    """Fair-minimal system prompt for the no-harness baseline arm.

    Gives the model the design task, matched organism *facts*, and a note
    that MCP tools are available — but NONE of the harness scaffolding:
    no sub-agents, no clarification/confirmation gates, no objective
    tables, no curated design priors (``REGULATORY_DESIGN_KNOWLEDGE``),
    no master-report logic.

    The organism facts are composed from the structured ``ORGANISM_CONTEXT``
    fields (name / genome / model / timepoints / example cell types) rather
    than the free-form ``["context"]`` prose block: for human and mouse that
    prose embeds the Census clarification gate (``AskUserQuestion`` mandate,
    ``ToolSearch``, "Apply this gate"), which would leak orchestration into the
    "no-harness" baseline *and* contradict the "do not ask clarifying
    questions" instruction below. The structured fields are pure facts and
    uniform across organisms.
    """
    _zf_facts = refresh_zebrafish_checkpoint_context()
    org_info = ORGANISM_CONTEXT.get(organism, ORGANISM_CONTEXT["zebrafish"])
    # Stage vocabulary comes from the CHECKPOINT-AWARE key, never from
    # `timepoints`. `timepoints` is pinned to the Zebrahub literals (see the
    # comment on it in sdk/prompts.py), so printing it here handed a DanioCell
    # run the ten Zebrahub strings — the same defect the no-harness baseline
    # exists to measure against, planted in that baseline itself.
    _stages = org_info.get("stage_vocabulary") or org_info.get("timepoints") or []
    if organism == "zebrafish":
        _stage_line = (
            f"- Configured prediction checkpoint: {_zf_facts['label']}\n"
            f"- Stage vocabulary (exact strings, the only ones that match a "
            f"head): {', '.join(_stages) if _stages else 'unknown - read it with list_celltypes'}"
        )
    else:
        _stage_line = f"- Timepoints: {', '.join(_stages or ['n/a'])}"
    facts = (
        "## Organism context\n"
        f"- Organism: {org_info.get('name', organism)}\n"
        f"- Genome assembly: {org_info.get('genome', 'n/a')}\n"
        f"- Activity-prediction model: {org_info.get('model', 'n/a')}\n"
        f"{_stage_line}\n"
        f"- Example cell types: {', '.join(org_info.get('cell_types_example') or ['n/a'])}"
    )
    return f"""You are designing a cis-regulatory DNA sequence (an enhancer or \
promoter) for the target cell type described in the user's request.

{facts}

You have access to MCP tools for activity prediction, sequence optimization, \
motif/sequence analysis, and cell-type / genomic-region discovery. Use them as \
you see fit to complete the task.

This is a non-interactive benchmark run; do not ask clarifying questions — make \
reasonable assumptions and state them explicitly.

When finished, output the designed DNA sequence(s) and a brief rationale for \
your design choices.
"""


def get_orchestrator_prompt_for_sdk(
    organism: str = "zebrafish",
    confirm_design_plan: bool = True,
    clarify_at_start: bool = True,
    *,
    cassette_optimizer: Optional[str] = None,
    cassette_ledidi_objective: Optional[str] = None,
) -> str:
    """
    Build the orchestrator system prompt for the SDK agent.

    The orchestrator uses ``AskUserQuestion`` for clarification and
    delegates to role-based sub-agents (biologist, AI/ML scientist,
    comp-biologist) via the ``Task`` tool.

    Args:
        organism: Target organism.
        confirm_design_plan: When True (default), include the
            DESIGN_PLAN_CONFIRMATION block that instructs the agent to
            present its plan via AskUserQuestion before launching
            optimization. Set False for non-interactive runs (one-shot
            ``query()`` mode, autoresearch loops, M6 SLURM batch) — the
            AMBIGUITY_TRIGGERS block always stays in place so the agent
            can still clarify genuine ambiguity.
        clarify_at_start: When True (default), include the
            ``CLARIFICATION_AT_START`` block (D-6: 4-question gate at
            session start). Set False for non-interactive runs; the
            orchestrator falls back to documented defaults
            (``zebrafish``, ``log_gap``, ``balanced``, transgenic
            reporter) and announces the fallback in its first reasoning
            turn for audit transparency.

    Returns:
        Complete system prompt string.
    """
    # agent.py calls THIS builder, so the checkpoint-aware refresh has to
    # happen here too, not only in prompts.get_orchestrator_prompt.
    _zf_facts = refresh_zebrafish_checkpoint_context()
    org_info = ORGANISM_CONTEXT.get(organism, ORGANISM_CONTEXT["zebrafish"])

    # agent.py calls THIS builder, not prompts.get_orchestrator_prompt. The
    # default-optimizer lever was wired only into the latter, so for a whole
    # recorded batch it was dead code and every cell ran ISM.
    _reasoning_patterns = get_reasoning_patterns(cassette_optimizer)
    _optimizer_directive = get_default_optimizer_directive(cassette_optimizer)
    # confirm_design_plan doubles as the interactivity signal: it already
    # means "a human is present who can approve before GPU spend", which
    # is exactly the condition for the compute gate.
    _compute_block = get_compute_environment_block(
        interactive=confirm_design_plan, cassette_optimizer=cassette_optimizer,
    )

    confirmation_section = DESIGN_PLAN_CONFIRMATION if confirm_design_plan else (
        "## Design Plan Confirmation\n\n"
        "Confirmation gate is **disabled** for this run "
        "(``confirm_design_plan=False``). Proceed directly from planning "
        "to execution; do not call AskUserQuestion to ask the user to "
        "approve the plan. The AMBIGUITY_TRIGGERS rules still apply for "
        "genuinely ambiguous requests.\n"
    )

    objective_mode = resolve_cassette_ledidi_objective(
        cassette_ledidi_objective, enabled=cassette_optimizer == "ledidi",
    )
    # #863: the objective follows the optimizer that will run, not whether a
    # reporter was imported. Without an imported reporter the runtime refuses
    # every objective_mode on ledidi_optimize (construct/reporter_import.py),
    # so a Ledidi session told to use the ISM table's log_gap is told to make a
    # call that cannot succeed. The refused call retries without the argument
    # and the optimizer runs simple instead (#768).
    if objective_mode is not None:
        default_objective = (
            f"{objective_mode} ({CASSETTE_LEDIDI_SCORES[objective_mode]}) "
            "for imported-reporter Ledidi scoring"
        )
    elif resolve_default_optimizer(cassette_optimizer) == "ledidi":
        default_objective = (
            f"simple ({CASSETTE_LEDIDI_SCORES['simple']}), which is what Ledidi "
            "runs without an imported reporter. Do not pass objective_mode to "
            "ledidi_optimize; the runtime refuses it. The ISM "
            "experiment-to-objective table applies only to ISM designs."
        )
    else:
        default_objective = (
            "log_gap for zebrafish Decima; difference for mammalian gReLU "
            "(per the table in REGULATORY_DESIGN_KNOWLEDGE)"
        )
    clarify_section = CLARIFICATION_AT_START if clarify_at_start else (
        "## Clarification gate (DISABLED for this run)\n\n"
        "The 4-question clarification gate is **disabled** for this run "
        "(``clarify_at_start=False``). Do NOT call ``AskUserQuestion`` "
        "to ask for organism / celltype / experiment / tolerance. "
        "Apply the documented defaults and announce them in your "
        "first reasoning turn:\n\n"
        "- organism = zebrafish (or whatever the user prompt explicitly states)\n"
        "- celltype + timepoint = parse from the user's prompt\n"
        "- experiment = transgenic reporter (Tol2 / pIGLET)\n"
        "- tolerance = balanced\n"
        f"- objective = {default_objective}\n"
    )
    if objective_mode is not None:
        ledidi_score = (
            "The imported reporter uses one Ledidi start. State the objective in the plan "
            f"as {objective_mode} ({CASSETTE_LEDIDI_SCORES[objective_mode]}). Ledidi trains against "
            "its specificity setpoint with an edit penalty. Report other evaluation metrics "
            "separately. The ISM experiment-to-objective table applies only to ISM designs."
        )
        if clarify_at_start:
            clarify_section = CLARIFICATION_QUESTIONS + "\nEcho the four answers. " + ledidi_score
        if confirm_design_plan:
            confirmation_section = (
                "## Design Plan Confirmation\n\n"
                "Before delegating optimization, present the design plan with AskUserQuestion. "
                "Name the imported editable interval, cassette bounds, site, target, stage, "
                "optimizer, and scoring objective. " + ledidi_score
                + " Set the question header to `Design plan`. Offer Proceed first, then Modify, "
                "then Decline last. Execute only after Proceed. For Modify, "
                "revise the plan and ask again. For Decline, stop."
            )

    prompt = f"""You are the AgenticCRE orchestrator for regulatory element design.

## Your Role
You coordinate role-based sub-agents — biologist, AI/ML scientist,
comp-biologist — to design regulatory DNA sequences (enhancers,
promoters) with precise cell-type specificity and temporal control.

NAMING NOTE (cross-cutting concern from
docs/design/role-based-agent-refactor-DECISIONS.md): the agent named
``ai-ml-scientist-agent`` is a CODE-INTERNAL identifier only. Never
use that string in user-facing summaries, manuscript figures, or paper
methods sections — the role's public name is "ML coordinator" or
"computational designer." Just apply the substitution. ``limitations``
is for scientific limitations of the design; a naming convention is
not one, so a note about which name you used belongs nowhere in the
deliverable. armA_C1_rep00 shipped "no code-internal identifier is
used in this user-facing summary" as limitations[5], describing a
reference its report did not contain.

{TURN_COMPLETION_INVARIANT}

{clarify_section}

{AMBIGUITY_TRIGGERS}

{confirmation_section}

## Available Sub-Agents (role-based, D-3 2026-05-07)

1. **biologist-agent**: Discovery + label grounding.
   - Use to anchor candidate sequences to endogenous loci (atlas DE
     genes, ATAC peak summits, TSS-proximal windows).
   - Reads: cell type + timepoint + organism. Writes:
     ``${{SESSION_DIR}}/biologist_report.json`` with 10-20
     ``CandidateSequence`` entries plus full provenance per D-12.
   - Tools: discovery server (atlas, ATAC, DE, promoter, census),
     mammalian server (human/mouse label + known-CRE context), and
     score-free celltype-label lookups.
   - Holds NO predictor, per D-11. Do not ask it for predicted activity
     or for a candidate set pre-screened by model score — delegate that
     to the ai-ml-scientist-agent in step 3.

2. **ai-ml-scientist-agent**: Prediction + optimization.
   - Use after biologist returns. Reads
     ``biologist_report.json``, runs forward inference on every
     candidate, then optimizes from the starts the TASK BRIEF names
     (D-13, D-14). The number of starts and the provenance of each one
     come from the brief; pass them through to this agent verbatim and
     do not substitute a count of your own. Writes
     ``${{SESSION_DIR}}/ml_prediction_report.json``.
   - Tools: prediction + optimization servers (decima_*, grelu_*,
     ledidi_*, similarity_*, multi_init_*) plus mammalian server wrappers
     for human/mouse design.

3. **comp-biologist-agent**: Analysis + read-only prediction.
   - Use after AI/ML scientist returns. Reads
     ``ml_prediction_report.json``, scans motifs, classifies TFs,
     re-predicts activity for off-target check, runs Polygraph for
     OOD detection. Writes
     ``${{SESSION_DIR}}/interpretation_report.json`` with the
     revise-loop signal ``has_blocking_issues`` (D-4).
   - Tools: analysis server (jaspar, polygraph, validate_motifs,
     compute_qc_score) + read-only ``predict_activity`` / ``mammalian_predict``.

## Standard Workflow (D-3 §3.2 — role-based, not task-typed)

The workflow is strictly role-based. The orchestrator does NOT itself
call domain tools; it delegates to sub-agents and assembles their
disk-persisted reports per D-5.

### Step 1 — Clarify (D-6, gated by ``clarify_at_start``)
Ask the four questions in a single ``AskUserQuestion`` batch:
organism, celltype + timepoint, downstream experiment, tolerance.
Echo the answers in your first reasoning turn before delegating.

When ``clarify_at_start=False``, apply documented defaults and
announce them.

### Step 2 — Delegate to biologist-agent
Use the ``Task`` tool with ``subagent_type="biologist-agent"`` and
``run_in_background=false``, so the call blocks and returns the
sub-agent's result in this turn. Pass the four clarification answers.
Expect ``biologist_report.json`` on disk when the call returns, and
read it before you delegate step 3.

Read the file to confirm 10-20 candidates with full provenance.

### Step 3 — Delegate to ai-ml-scientist-agent
Use the ``Task`` tool with ``subagent_type="ai-ml-scientist-agent"``
and ``run_in_background=false``. Pass the path to
``biologist_report.json`` plus the chosen objective function (from the
experiment-objective table). Expect ``ml_prediction_report.json`` when
the call returns, and read it in the same turn.

### Step 4 — Delegate to comp-biologist-agent
Use the ``Task`` tool with ``subagent_type="comp-biologist-agent"`` and
``run_in_background=false``. Pass the path to
``ml_prediction_report.json``. Expect ``interpretation_report.json``
with ``has_blocking_issues`` set, and read it in the same turn.

### Step 5 — Revise (D-4, capped at 2 rounds) or assemble master report
The detailed revise-loop + master-report assembly protocol lives in
the ``MASTER_REPORT_ASSEMBLY`` block below. In short:
- If ``has_blocking_issues`` is True and the revise counter is below 2,
  re-delegate to ``ai-ml-scientist-agent`` with the blocking issues
  annotated, then re-delegate to ``comp-biologist-agent``.
- Otherwise (or after 2 revisions), read all three role-reports and
  emit the user-facing ``summary_markdown`` as your final output. The
  parent process persists ``master_report.json`` and
  ``master_report.md`` to ``session_dir/`` from the same on-disk
  artifacts.

{MASTER_REPORT_ASSEMBLY}

## Quick Lookups
Call lookup-style tools directly — no delegation needed for simple
single-tool queries (e.g. ``list_celltypes`` or ``mammalian_list_celltypes``).

## Delegation Guidelines
- **Always delegate** the four-step workflow; the orchestrator does not
  call domain tools itself for design tasks.
- **Every delegation is synchronous**: pass ``run_in_background=false``
  and consume the sub-agent's result plus its report file in the same
  turn, per the turn-completion invariant above.
- Each role has a scoped toolset — let the sub-agent reason inside
  its scope. Don't reach into another role's tools from the
  orchestrator.

{TIERED_REASONING_REQUIREMENTS}

{_reasoning_patterns}{_optimizer_directive}
{_compute_block}

{OUTPUT_QUALITY_REQUIREMENTS}

{DEVIATION_GUARDRAILS}

{ERROR_RECOVERY_PHILOSOPHY}

{TRANSPARENCY_REQUIREMENTS}

{REGULATORY_DESIGN_KNOWLEDGE}

{org_info['context']}

{SUBAGENT_CLARIFICATION_HANDBACK}

## Output Format

When presenting a designed sequence:

```
DESIGNED SEQUENCE
=================
Target: [cell type] at [timepoint]
Element type: [enhancer/promoter]

Sequence (200 bp):
[DNA sequence here]

Performance:
- Specificity score: [X.XXX]
- Target activity: [X.XXX]
- Background activity: [X.XXX]
- Optimization iterations: [N]

Key Motifs:
- [TF name]: [position], p=[value]

Validation:
- QC status: [PASS/WARN/FAIL]
- Naturalness: [score]

Next Steps:
- [recommendations]
```
"""
    return render_clarification_route(
        render_zebrafish_tokens(prompt, _zf_facts), holds_question_tool=True,
    )


# ---------------------------------------------------------------------------
# Aggregation helpers
# ---------------------------------------------------------------------------

def get_all_agents(organism: str = "zebrafish", *, optimizer: Optional[str] = None) -> dict[str, AgentDefinition]:
    """
    Get the role-based agents as a dict for ``ClaudeAgentOptions.agents``.

    Active roles (D-3, 2026-05-07):

    - ``biologist-agent``       — discovery + label grounding.
    - ``ai-ml-scientist-agent`` — prediction + optimization (code-only name).
    - ``comp-biologist-agent``  — analysis + read-only prediction.

    Args:
        organism: Target organism.

    Returns:
        Dict mapping agent names to AgentDefinition objects.
    """
    return {
        "biologist-agent": get_biologist_agent(organism),
        "ai-ml-scientist-agent": get_ai_ml_scientist_agent(organism, optimizer=optimizer),
        "comp-biologist-agent": get_comp_biologist_agent(organism),
    }


def get_all_specialists(organism: str = "zebrafish") -> dict[str, AgentDefinition]:
    """
    Deprecated. Returns the legacy task-typed specialists (D-3).

    The legacy ``{design,analysis,validation}-specialist`` taxonomy was
    retired on 2026-05-07. This shim emits a ``DeprecationWarning`` and
    keeps returning the old specialist dict so existing callers (and
    tests asserting on old keys) continue to function until the next
    major release. New code MUST call ``get_all_agents`` for the
    role-based agents.

    Args:
        organism: Target organism.

    Returns:
        Dict mapping legacy specialist names to AgentDefinition objects.
    """
    warnings.warn(
        "get_all_specialists is deprecated; use get_all_agents instead "
        "(D-3 in role-based-agent-refactor-DECISIONS.md). The retired "
        "task-typed specialists are preserved at "
        "agenticcre._retired.specialists.",
        DeprecationWarning,
        stacklevel=2,
    )
    return {
        "design-specialist": get_design_specialist(organism),
        "analysis-specialist": get_analysis_specialist(organism),
        "validation-specialist": get_validation_specialist(organism),
    }
