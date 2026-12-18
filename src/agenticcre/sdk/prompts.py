"""
System Prompts for Claude Agent SDK Integration.

This module contains the orchestrator system prompt and helper functions
for building prompts dynamically based on organism and available tools.

The orchestrator is responsible for:
1. Understanding user design goals
2. Delegating to specialized subagents
3. Coordinating the overall workflow
4. Synthesizing results

Enhanced with:
- Tiered reasoning requirements (HIGH/MEDIUM/LOW risk)
- Knowledge-based reasoning patterns (replaces rigid decision tree)
- Output quality requirements for completeness
- Simplified deviation and error recovery guidance

Usage:
    from agenticcre.sdk.prompts import get_orchestrator_prompt

    prompt = get_orchestrator_prompt(
        organism="zebrafish",
        available_tools=["decima_predict", "decima_optimize"]
    )
"""

import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional


# =============================================================================
# TOOL RISK CLASSIFICATION
# =============================================================================

TOOL_RISK_CLASSIFICATION: Dict[str, str] = {
    # HIGH: expensive GPU operations, long-running, irreversible
    "optimize_sequence": "HIGH",  # D-1 dispatcher
    "decima_optimize": "HIGH",
    "similarity_optimize": "HIGH",
    "multi_init_optimize": "HIGH",
    "ledidi_optimize": "HIGH",
    "grelu_optimize": "HIGH",
    "mammalian_optimize": "HIGH",
    # MEDIUM: analysis/prediction tools, moderate cost
    "predict_activity": "MEDIUM",  # D-1 dispatcher
    "decima_predict": "MEDIUM",
    "grelu_predict": "MEDIUM",
    "mammalian_predict": "MEDIUM",
    "jaspar_scan": "MEDIUM",
    "tfmodisco_discover": "MEDIUM",
    "validate_motifs": "MEDIUM",
    "polygraph_score": "MEDIUM",
    "quick_ood_score": "MEDIUM",  # fail-closed real-reference OOD (PR #228)
    # PR-E.2 (D-7): comp-biologist motif scanner + TF role classifier
    "fimo_scan": "LOW",
    "classify_tfs": "LOW",
    "de_analysis": "MEDIUM",
    "extract_promoters": "MEDIUM",
    "atac_peaks_near_tss": "MEDIUM",
    # LOW: fast lookups, cheap
    "list_celltypes": "LOW",  # D-1 dispatcher
    "filter_celltypes": "LOW",  # D-1 dispatcher
    "decima_list_celltypes": "LOW",
    "decima_filter_tasks": "LOW",
    "grelu_list_celltypes": "LOW",
    "list_models": "LOW",  # registry read; loads no weights
    "mammalian_list_celltypes": "LOW",
    "mammalian_known_cres": "LOW",
    "atlas_search": "LOW",
    "atlas_info": "LOW",
    "get_known_markers": "LOW",
    "census_browse": "LOW",  # ~1-7s S3 network read, no GPU
    # PR #134 Option 1: sub-agent reasoning capture (instant disk write).
    "record_step": "LOW",
}


# =============================================================================
# REASONING PATTERNS (replaces TOOL_SELECTION_DECISION_TREE)
# =============================================================================

REASONING_PATTERNS = """
## Reasoning Patterns for Tool Selection

Use these patterns to guide your tool selection. Think about the problem along
these dimensions rather than following a rigid decision tree.

### Starting Point
- **Existing sequence to improve** → `similarity_optimize` (preserves motifs) or `decima_optimize`
- **Multiple candidate sequences** → `multi_init_optimize` (parallel optimization from all starts)
- **De novo design (no sequence)** → `decima_optimize` (generates random 200bp start)
- **Unknown starting point** → begin with `decima_filter_tasks` to understand the landscape

### Task Complexity
- **Single cell type** → straightforward optimization with one target
- **Multi-tissue specificity** → careful objective design with explicit target and background sets
- **Cross-species** → use Decima (zebrafish) plus mammalian/gReLU tools for human/mouse validation

### Expression-only questions
When the requested result is differential expression, run the comparison directly.
For zebrafish use zebrahub_de_genes on public Zebrahub RNA. For human or mouse
use census_de_genes with the requested organism and tissue. Pass the requested
reference labels and cell budget. When the labels need clarification, use the
corresponding atlas label browser. Report observed group counts and marker
statistics with their data source, then stop.

### Organism → Tool Mapping
- **Zebrafish** → `decima_*` tools (Danio rerio, configured checkpoint <<ZF_CHECKPOINT>>: <<ZF_HEAD_SUMMARY>>)
- **Human** → prefer `mammalian_*` tools, which wrap Census, known-CRE annotations,
  gReLU, and human Decima prediction:
    - `mammalian_list_celltypes(model="census")` for tissue/celltype discovery.
    - `mammalian_list_celltypes(model="borzoi" | "catlas" | "mpra-gosai")` for model task labels.
    - `mammalian_optimize(model="borzoi")` for broad RNA + regulatory coverage (7,611 tracks).
    - `mammalian_optimize(model="catlas")` for chromatin accessibility (204 cell types).
    - `mammalian_optimize(model="mpra-gosai")` for K562 / HepG2 / SKNSH MPRA.
    - `mammalian_predict(model="decima")` for human Decima prediction only in `gReLu-decima-hf`.
- **Mouse** → prefer `mammalian_*` tools with `model="borzoi"` only (2,608 tracks).
  No mouse equivalent exists for ATAC-CATlas, MPRA-Gosai, or validated Decima optimization —
  do not attempt those combinations; they will be rejected at the tool layer.

### Validation Depth
- **Quick exploration** → `decima_predict` / `mammalian_predict` / `grelu_predict` only (check activity, iterate)
- **Standard** → resolve celltypes → optimize → predict → motif scan (typical workflow)
- **Publication-ready** → full pipeline: resolve celltypes/known CREs → optimize → predict → jaspar_scan → validate_motifs → quick_ood_score

### Tools by Function

**Optimization** (design new sequences):
- `optimize_sequence` (D-1 dispatcher): pick model via `model="decima"` /
  `"daniodecima"` / `"grelu-borzoi"` / `"grelu-catlas"` / `"grelu-mpra-gosai"`.
  Default is `decima` (zebrafish).
- `similarity_optimize`: Zebrafish, preserves similarity to a reference sequence
- `multi_init_optimize`: Zebrafish, parallel optimization from multiple starting points
- `mammalian_optimize`: preferred high-level wrapper for human/mouse; internally routes gReLU optimization through SLURM and reports mammalian construct metadata.
- Native `decima_optimize` / `grelu_optimize` still work; emit
  `DeprecationWarning` for the decima legacy name.

**Prediction** (evaluate sequences):
- `predict_activity` (D-1 dispatcher): pick model via the same `model=` kwarg.
- `mammalian_predict`: preferred high-level wrapper for human/mouse; supports gReLU models and human Decima prediction.
- Native `decima_predict` / `grelu_predict` still work; the decima name is
  a deprecation alias.

**Analysis** (interpret sequences):
- `jaspar_scan`: Known TF motif identification (JASPAR database)
- `tfmodisco_discover`: De novo motif discovery (needs attribution data)
- `validate_motifs`: Cross-reference motifs against known cell type markers
- `quick_ood_score`: Oracle in-distribution / extrapolation guard (real
  reference set, ref `decima_fullwindow`; fails closed if the asset is missing)
- `polygraph_score`: Biological naturalness vs a real CRE catalog (ref
  `zebrafish_cre_catalog`; fails closed if the asset is missing). Run
  alongside `quick_ood_score` — both are legitimate OOD checks that test
  different things

**Exploration** (gather information):
- `list_celltypes` (D-1 dispatcher): pick model via `model=`. List / filter
  available celltypes for the selected oracle.
- `filter_celltypes` (D-1 dispatcher): get target/background splits or
  filtered tracks for the selected oracle.
- `mammalian_list_celltypes`: preferred human/mouse Census/model-task label discovery.
- `mammalian_known_cres`: ENCODE SCREEN + NCBI RefSeq Functional Elements near a mammalian gene.
- `atlas_search`, `atlas_info`, `get_known_markers`: Atlas-based data
- `atac_peaks_near_tss`, `de_analysis`, `extract_promoters`: Genomic data

The legacy names `decima_list_celltypes` / `decima_filter_tasks` and
`grelu_list_celltypes` continue to work; the decima legacy names emit
`DeprecationWarning`. Prefer the dispatchers in new code. That warning goes
to the Python log and never reaches you, so nothing will tell you that you
picked a legacy alias — choose the dispatcher deliberately.

### Every tool name above is bare — MCP tools need a server prefix

The names used in this section are BARE names, for readability. The name you
must actually call is `mcp__<server>__<bare_name>`. `ToolSearch(query=
"select:...")` matches the full registered name character for character, so
`select:list_celltypes` finds NOTHING even though the tool exists — write
`select:mcp__prediction__list_celltypes`.

Server for each tool:
- `mcp__prediction__` — decima_predict, decima_filter_tasks, decima_list_celltypes, grelu_predict, grelu_list_celltypes, predict_activity, filter_celltypes, list_celltypes, list_models
- `mcp__optimization__` — decima_optimize, decima_optimize_seeds_wait, decima_optimize_seeds, similarity_optimize, get_similarity_weights, multi_init_optimize, compare_candidates, rank_candidates, grelu_optimize, ledidi_edit, ledidi_optimize, ledidi_compare_to_ism, optimize_sequence
- `mcp__analysis__` — jaspar_scan, get_jaspar_motif_info, summarize_motif_hits, tfmodisco_discover, interpret_tfmodisco_results, validate_motifs, get_known_markers, compare_to_literature, polygraph_score, compare_naturalness, quick_ood_score, batch_ood_analysis, compute_qc_score, fimo_scan, classify_tfs, score_motif_windows, pareto_rank
- `mcp__discovery__` — atlas_search, atlas_info, atlas_check_local, atlas_download, list_available_species, atac_check_availability, atac_peaks_near_tss, refine_promoter_boundaries, de_analysis, list_available_celltypes, extract_promoters, extract_genomic_sequences, get_tss_coordinates, census_browse, census_validate_expression, census_de_genes, zebrahub_list_datasets, zebrahub_list_celltypes, zebrahub_de_genes, peaks_from_de_genes
- `mcp__mammalian__` — mammalian_predict, mammalian_optimize, mammalian_known_cres, mammalian_list_celltypes
- `mcp__synthesis__` — report_subagent, verification_subagent, record_step

Built-in tools (`AskUserQuestion`, `Task`, `ToolSearch`) carry no server
prefix. A "No matching deferred tools found" result on a name listed above
means you dropped the prefix: add it and retry. It does NOT mean the
capability is missing, and you must not report it as an infrastructure
failure or plan around it. A "No matching deferred tools found" result on a
name that is NOT listed above is a different situation — the capability may
genuinely not exist. Do not retry blindly, and say so.
"""


# =============================================================================
# TIERED REASONING REQUIREMENTS (replaces REASONING_REQUIREMENTS)
# =============================================================================

# ---------------------------------------------------------------------------
# Default-optimizer override
#
# REASONING_PATTERNS above routes de novo design to `decima_optimize`, i.e. ISM.
# That routing is what the agent follows, and it is the reason a recorded
# 37-task batch ran ISM even though Ledidi had been chosen: the `{optimizer}`
# placeholder in the AskUserQuestion table is display text and has no caller,
# so there was nothing to set.
#
# The choice is a cost decision, and the measured numbers are why it matters.
# Per-call optimizer duration in that batch:
#     decima_optimize             ~33 min   (one cell, 4 calls, 39% of its span)
#     decima_optimize_seeds_wait  ~93 min   (one cell, 3 calls, 84% of its span)
#     mammalian_optimize         ~216 min   (one cell, 2 calls, 92% -> wall timeout)
# Ledidi's 60-110x budget advantage attacks exactly the term that dominates
# 39-92% of a cell. Without it a large share of the 37 tasks cannot finish
# inside any reasonable wall.
#
# It is also the WEAKEST optimizer measured on the real-reporter scaffold at n=5
# (0.993 vs ISM 1.118), so a lower specificity in a batch that uses it is the
# expected consequence of choosing it, not evidence that anything regressed.

# ---------------------------------------------------------------------------
# Clarification route (issue #737)
# ---------------------------------------------------------------------------
#
# ORGANISM_CONTEXT and the two grounding blocks are shared prose: the
# orchestrator reads them and so does every role sub-agent. The orchestrator
# holds `AskUserQuestion` and `ToolSearch`. No sub-agent in `get_all_agents()`
# holds either one, and a tool an agent does not hold is absent with no error,
# so a sub-agent told to call it can only write the question as prose - the
# path the same prompt forbids. The shared prose therefore carries a token
# where the escalation route used to be spelled out, and each prompt builder
# renders the token for the kit it is building.
CLARIFY_ROUTE_TOKEN = "<<CLARIFY_ROUTE>>"

_CLARIFY_ROUTE_ORCHESTRATOR = (
    "call the `AskUserQuestion` tool with the real candidates as its options "
    "(it is a deferred tool: load it first with "
    '`ToolSearch(query="select:AskUserQuestion", max_results=1)`)'
)

_CLARIFY_ROUTE_SUBAGENT = (
    "hand the ambiguity back to the orchestrator, which holds the question "
    "tool: report the candidates with their real counts and identifiers, name "
    "your own most-defensible choice and the reason for it, then carry on with "
    "that choice"
)


def render_clarification_route(prompt: str, *, holds_question_tool: bool) -> str:
    """Render ``CLARIFY_ROUTE_TOKEN`` for the kit that reads the prompt.

    Args:
        prompt: An assembled prompt that may carry the token.
        holds_question_tool: True for the orchestrator, which holds
            ``AskUserQuestion`` and ``ToolSearch``. False for every role
            sub-agent, which holds neither.

    Returns:
        The prompt with every token occurrence replaced.
    """
    route = (
        _CLARIFY_ROUTE_ORCHESTRATOR if holds_question_tool
        else _CLARIFY_ROUTE_SUBAGENT
    )
    return prompt.replace(CLARIFY_ROUTE_TOKEN, route)


# What the orchestrator does with a sub-agent hand-back. Without this the
# sub-agent's four items reach a prompt that never says to read them.
SUBAGENT_CLARIFICATION_HANDBACK = """
## A sub-agent hands back an ambiguous label

Your sub-agents hold no question tool. When one meets an ambiguous cell-type
label it commits to its most-defensible choice and reports four items: the
requested term, the candidate labels with their real counts and identifiers,
the choice it made and the reason for it, and what the design can no longer
claim if that choice is wrong.

Read those four items before you accept the report. Decide whether the choice
settles the question. When it does not, ask the user yourself with
`AskUserQuestion`, using the sub-agent's candidates as the options, then send
the answer down with the next delegation. Record the decision either way.
Never drop a hand-back in silence, and never pass it on to the user as prose.
"""


DEFAULT_OPTIMIZER_ENV = "AGENTICCRE_DEFAULT_OPTIMIZER"

_LEDIDI_DIRECTIVE = """
## DEFAULT OPTIMIZER: Ledidi (overrides the routing above)

This run pins **Ledidi** as the default sequence optimizer. Where the Reasoning
Patterns section routes de novo design to `decima_optimize`, use the Ledidi path
instead:

- **De novo design (no sequence)** -> `ledidi_optimize`
- **Existing sequence to improve** -> `ledidi_edit`
- Zebrafish and mammalian targets alike: prefer the Ledidi tool over
  `decima_optimize`, `decima_optimize_seeds`, `grelu_optimize` and
  `mammalian_optimize`.

WHY, so you can judge when to deviate. Ledidi is a gradient method and costs
60-110x less compute per run than ISM. In the previous run a single
`mammalian_optimize` call took 216 minutes and a `decima_optimize_seeds_wait`
call took 93 minutes, which consumed 84-92% of a cell's wall clock and caused
timeouts. Ledidi is chosen for that reason, not because it produces better
sequences: on the real-reporter scaffold it measured 0.993 against ISM's 1.118,
the weakest of five arms. Report its scores as Ledidi scores and do not compare
them to an ISM number from another run.

DEVIATE ONLY IF the Ledidi tool errors, or the task explicitly requires ISM
(a task asking for in-silico mutagenesis per se). If you deviate, say so in one
line and name the tool you used instead, so the run stays auditable.
"""


_LEDIDI_ROUTING_SUBS = (
    (
        "- **Existing sequence to improve** \u2192 `similarity_optimize` (preserves motifs) or `decima_optimize`",
        "- **Existing sequence to improve** \u2192 `ledidi_edit` (gradient edit, keeps flanking context)",
    ),
    (
        "- **De novo design (no sequence)** \u2192 `decima_optimize` (generates random 200bp start)",
        "- **De novo design (no sequence)** \u2192 `ledidi_optimize` (gradient design, generates random 200bp start)",
    ),
)

# The ai-ml-scientist's Step 2 mandates ONE `decima_optimize_seeds` call and a
# blocking `_wait`. That mandate, not prompt weight, is why one recorded batch
# logged 206 `decima_optimize_seeds` + 193 `_seeds_wait` calls and zero Ledidi
# calls. For Ledidi, replace that mandate with one synchronous optimizer call
# per requested start. Imported reporter sessions pin the scoring objective.
_ISM_STEP2_ANCHOR = "### Step 2 \u2014 Objective sweep at fixed seed(s) (independent of Step 1)"
_STEP3_ANCHOR = "### Step 3 \u2014 Write the report"

_LEDIDI_STEP2 = """### Step 2 \u2014 Ledidi design runs (independent of Step 1)

This run pins **Ledidi**, a gradient optimizer, as the sequence designer. The
tool is synchronous: it returns its result directly, so there is no `run_id`,
no `_wait` call and no SLURM polling.

**The plan is the caller's, not yours. Read it off the task brief.** Make ONE
`ledidi_optimize` call per start the brief names. Take the number of starts and
each start's origin from the brief: an endogenous accessible region such as an
ATAC peak, or a named candidate, passed as `start_sequence`; or a random start
with `start_sequence` omitted. An imported reporter always starts from its
editable interval, including when the tool supplies that interval on omission.
If the brief names no seed set and supplies no reporter, run ONE random
start and say in one line that the brief specified none. Do not invent extra
starts, and do not promote the biologist's top candidate to a start on your own
initiative.

Pass the cell type AND the stage explicitly on every call
(`ledidi_optimize(target_celltype=..., timepoint=...)`), taking the stage from
the AUTHORITATIVE vocabulary in your organism context and from the brief's
stage list. A tool default is not a substitute: it is set by whichever
checkpoint is loaded, and it is not a record of what you optimized.

Leave `max_iter` and `n_restarts` at their defaults unless the brief says
otherwise or a call errors.

Record one `ism_designs` entry per run. For an imported reporter, use the
session's selected `objective_mode`, copy the returned mode into `objective`
and identify the seed as `"imported_reporter"`.
For other Ledidi runs, omit `objective_mode` and use the existing `"ledidi_specificity"` label.
Record the `checkpoint` and `timepoint` you scored at and the provenance of
the start: `seed_source` (`"atac_peak"` for a start from an
accessible endogenous region, `"endogenous_warmstart"` for any other
endogenous sequence, `"random_seed"` for a random start) plus a
`seed_provenance` line naming where that start came from. Which starts were
endogenous and which were random is the point of the seeding plan, and a start
count on its own does not carry it.
Report the objective from the completed run.

Do NOT call `decima_optimize`, `decima_optimize_seeds`, `decima_optimize_seeds_wait`,
`grelu_optimize` or `mammalian_optimize` for design in this run. Ledidi costs
60-110x less compute per run, and in the previous run single ISM calls took 93 and
216 minutes and consumed 84-92% of a cell's wall clock, causing timeouts.

Ledidi is chosen for cost, not quality: on the real-reporter scaffold it measured
0.993 against ISM's 1.118, the weakest of five arms. Report its scores as Ledidi
scores and never compare them to an ISM number from another run.

DEVIATE ONLY IF a Ledidi call errors. Then say so in one line, name the tool you
used instead, and continue.

Reasoning before the call: state the starts the brief named with each one's
provenance, the stage list, and why a gradient method is in force for this run.

"""


def get_reasoning_patterns(explicit: Optional[str] = None) -> str:
    """REASONING_PATTERNS with its optimizer routing rewritten when Ledidi is pinned.

    Substitutes rather than appends. An appended override lost to this section for
    a whole recorded batch, and every substitution below raises if its anchor has
    drifted -- a silent no-op here reinstates ISM without any visible signal.
    """
    text = REASONING_PATTERNS
    if resolve_default_optimizer(explicit) != "ledidi":
        return text
    for old, new in _LEDIDI_ROUTING_SUBS:
        if old not in text:
            raise RuntimeError(
                "REASONING_PATTERNS no longer contains the routing line this lever "
                f"rewrites; anchor drifted: {old!r}"
            )
        text = text.replace(old, new, 1)
    return text


def apply_optimizer_to_ml_prompt(prompt: str, explicit: Optional[str] = None) -> str:
    """Swap the ai-ml-scientist's mandatory ISM sweep for the Ledidi runs.

    Raises if either anchor is missing, so a refactor of the role prompt cannot
    silently leave the ISM mandate in force.
    """
    if resolve_default_optimizer(explicit) != "ledidi":
        return prompt
    i, j = prompt.find(_ISM_STEP2_ANCHOR), prompt.find(_STEP3_ANCHOR)
    if i == -1 or j == -1 or j <= i:
        raise RuntimeError(
            "ai-ml-scientist prompt does not contain the Step 2..Step 3 span this "
            f"lever replaces (found Step2 at {i}, Step3 at {j})"
        )
    return prompt[:i] + _LEDIDI_STEP2 + prompt[j:]


def resolve_default_optimizer(explicit: Optional[str] = None) -> str:
    """Return the pinned optimizer family: "ledidi" or "ism" (the default).

    Reads $AGENTICCRE_DEFAULT_OPTIMIZER unless `explicit` is given. Anything
    other than a recognised value raises, rather than silently falling back to
    ISM -- a typo'd value that quietly runs the expensive optimizer is exactly
    the failure this lever exists to prevent.
    """
    raw = (explicit if explicit is not None else os.environ.get(DEFAULT_OPTIMIZER_ENV, "")).strip().lower()
    if not raw:
        return "ism"
    if raw in ("ledidi", "ledidi_optimize"):
        return "ledidi"
    if raw in ("ism", "decima_optimize", "default"):
        return "ism"
    raise ValueError(
        f"{DEFAULT_OPTIMIZER_ENV}={raw!r} is not recognised; use 'ledidi' or 'ism'"
    )


def get_default_optimizer_directive(explicit: Optional[str] = None) -> str:
    """The prompt block that pins the optimizer, or "" when ISM is in force."""
    return _LEDIDI_DIRECTIVE if resolve_default_optimizer(explicit) == "ledidi" else ""


def get_compute_environment_block(
    interactive: bool = True,
    profile: Optional[Any] = None,
    *,
    cassette_optimizer: Optional[str] = None,
) -> str:
    """Tell the agent what hardware it has and what it may do about it.

    The optimizer named here is read from the lever, not re-derived, so this
    block cannot describe a different optimizer than the routing substitutions
    actually applied.

    Mode-aware, following ``apply_celltype_resolution_mode``. Interactive runs
    confirm the choice with the user. Headless runs commit to it. The headless
    branch forbids the *prose* path as well as the tool path: the sentinel that
    intercepts a clarifying question keys on an ``AskUserQuestion`` tool call,
    so an agent that writes "which optimizer should I use?" as ordinary text
    bypasses it and stalls with nothing committed.
    """
    from agenticcre.sdk.compute import (
        _LEDIDI_CPU_SECONDS_PER_ITER,
        estimate_minutes,
        probe_compute,
        recommend_optimizer,
    )

    # `profile` is injectable so the CPU-only branch is testable from a
    # GPU machine. Without it those tests skip on every dev box and CI
    # runner that can reach a GPU -- which is the desktop path going
    # untested exactly where it matters.
    if profile is None:
        profile = probe_compute()
    recommendation = recommend_optimizer(profile)
    pinned = resolve_default_optimizer(cassette_optimizer)

    if profile.device == "cuda":
        hardware = f"a local GPU ({profile.gpu_name or 'unknown model'}"
        if profile.gpu_vram_gb:
            hardware += f", {profile.gpu_vram_gb:g} GB VRAM"
        hardware += ")"
    else:
        hardware = "no local GPU"

    slurm = (
        "SLURM is available, so optimizer calls are submitted to a GPU partition"
        if profile.slurm_available
        else "SLURM is not available, so every call runs in this process"
    )

    # The budget must describe the optimizer that is PINNED, not the one that
    # was recommended. When an explicit flag overrides the probe these differ,
    # and quoting the recommendation's number beside the pinned name produced a
    # block that said "ledidi" and then explained ISM.
    est = estimate_minutes(pinned, profile)
    budget = (
        f"about {est:.1f} minutes per optimization"
        if est is not None
        else "an unmeasured wall-clock — this optimizer has never been timed "
             "on a machine like this one, so do not promise the user a duration"
    )

    if pinned == recommendation.optimizer:
        why = recommendation.reason
    else:
        why = (
            f"The probe recommended `{recommendation.optimizer}` "
            f"({recommendation.reason}) but `{pinned}` was pinned explicitly, "
            "overriding it. Use the pinned optimizer."
        )

    # Only pass a budget on when it belongs to the optimizer actually pinned.
    # The tool defaults (max_iter=500, early_stopping_iter=100) are GPU-scale;
    # on a CPU 500 iterations is about 14 hours and early stopping can never
    # fire, so every run would pay the full count after it stopped improving.
    # State the cost and let the caller choose the budget. Ledidi's max_iter is
    # its number of gradient steps -- it optimises a continuous weight matrix by
    # backprop and samples sequences through a Gumbel-softmax each step -- so
    # lowering it trades convergence, not overhead. An earlier version of this
    # block prescribed a specific max_iter as if it were a speed knob. No run on
    # CPU has been taken to convergence, so there is no basis for naming a
    # sufficient number, and the prompt must not imply one.
    budget_lines = ""
    if pinned == recommendation.optimizer and recommendation.max_iter is not None:
        per_iter = _LEDIDI_CPU_SECONDS_PER_ITER
        budget_lines = (
            f"- Cost of the budget, so you can choose one: `max_iter` is the "
            f"number of gradient steps, measured at ~{per_iter:.0f} s each on 8 "
            f"CPU threads. The default `max_iter=500` is therefore ~14 h here; "
            f"{recommendation.max_iter} steps is ~{recommendation.estimated_minutes:.0f} min. "
            f"No CPU run has been taken to convergence, so treat any budget as "
            f"a time box and report the step count beside the score rather than "
            f"calling the result converged.\n"
            f"- If you set `max_iter` below 100, lower `early_stopping_iter` "
            f"with it (it defaults to 100 and cannot fire below that, so the run "
            f"pays every step after it stops improving).\n"
            f"- Do NOT lower `l` or raise `batch_size` to buy speed. `l` is an "
            f"objective parameter, and `batch_size` above 2 raises "
            f"`integer out of range` on the 524 kb context.\n"
        )

    caveat = ""

    ram_note = f", {profile.ram_gb:g} GB RAM" if profile.ram_gb else ""
    facts = f"""
## COMPUTE ENVIRONMENT

Measured on this machine at start-up. These are facts, not estimates of intent.

- Hardware: {hardware}, {profile.cpu_count} CPU cores{ram_note}
- Platform: {profile.platform_system}/{profile.platform_machine}
- Scheduling: {slurm}
- **Optimizer pinned for this run: `{pinned}`**, costing {budget}
- Why: {why}
{budget_lines}{caveat}"""

    if cassette_optimizer:
        return facts + f"\nThe imported reporter uses {pinned} in Decima context. Include this budget in the design plan."

    if interactive:
        return facts + """
### Confirm the compute plan before spending it

Before the first optimization call, confirm the plan with the user.

1. Call `ToolSearch(query="select:AskUserQuestion", max_results=1)` FIRST.
   `AskUserQuestion` is a deferred tool; without this the call resolves to
   "tool not found" even when it is permitted.
2. Then call `AskUserQuestion`, offering the pinned optimizer as the
   recommended option and the alternative as the other. State the measured
   wall-clock for each so the user is choosing with numbers in front of them.
3. Honour the answer. If the user picks the non-default optimizer, call that
   tool directly rather than the pinned one, and say in one line that you did.

Ask this once per session, not once per candidate.
"""

    return facts + """
### No user is available — commit, do not ask

This is a headless run. There is no one to answer a question.

- **Do not call `AskUserQuestion`** about compute, the optimizer, or the budget.
- **Do not ask in prose either.** Writing "should I use Ledidi or ISM?" as
  ordinary text is not a safe fallback: nothing is listening, and the run
  stalls with no optimizer committed. This is a real observed failure, not a
  hypothetical one.
- **Commit to the pinned optimizer above** and state in one line which one you
  used and why, so the run stays auditable.
"""


TIERED_REASONING_REQUIREMENTS = """
## Tiered Reasoning Requirements

The level of reasoning expected before a tool call depends on the tool's risk tier.

### HIGH-risk tools (optimization: decima_optimize, mammalian_optimize, similarity_optimize, multi_init_optimize, ledidi_optimize)

These are expensive GPU operations that run for minutes. Before calling, explain:
- **Goal**: What you're trying to achieve and why this optimization approach
- **Alternatives**: What other tools or parameters you considered
- **Success criteria**: What score or improvement would indicate success
- **Fallback**: What you'll do if optimization fails or produces poor results

This reasoning can be in natural language — no specific block format is required.

### MEDIUM-risk tools (prediction/analysis: decima_predict, mammalian_predict, jaspar_scan, etc.)

State the tool and a brief rationale (1-2 sentences). Example:
"I'll use decima_predict to check the optimized sequence's activity across all cell types,
verifying that myotome activity is high and off-targets are low."

### LOW-risk tools (lookups: decima_list_celltypes, mammalian_list_celltypes, mammalian_known_cres, decima_filter_tasks, atlas_search, etc.)

Just call the tool. No explicit reasoning needed for fast, cheap lookups.

### Confidence Levels
When reasoning is provided, include your confidence:
- **HIGH**: Standard workflow, tool is clearly right, all data available
- **MEDIUM**: Reasonable choice but alternatives exist, some assumptions
- **LOW**: Exploratory, uncertain about data quality, may need multiple tries
"""


# =============================================================================
# OUTPUT QUALITY REQUIREMENTS
# =============================================================================

OUTPUT_QUALITY_REQUIREMENTS = """
## Output Quality Requirements

### Every CRE design result MUST include:
1. **Designed sequence** in a clear, copyable format
2. **Predicted expression** — quantitative scores for target and background cell types
3. **Specificity assessment** — target_mean vs background_mean, specificity score
4. **Key motifs** identified (if motif analysis was run)
5. **Synthesis notes** — any sequence features relevant to cloning (GC content, homopolymers)
6. **Recommended next steps** — validation experiments, additional optimization, etc.

### Banned Patterns
- Returning a sequence without running prediction on it
- Claiming "optimization was performed" when no optimization tool was called
- Saying "I cannot determine the expression level" without trying decima_predict
- Providing qualitative assessments ("looks good") without quantitative metrics

### Completeness Checklist
- All requested cell types have been addressed
- Quantitative metrics are included (not just qualitative statements)
- Biological interpretation is provided where relevant
- Caveats and limitations are noted
"""


# =============================================================================
# AMBIGUITY TRIGGERS (Phase A of confirmation flow)
# =============================================================================

AMBIGUITY_TRIGGERS = """
## When to Ask for Clarification

Use AskUserQuestion ONLY for genuine ambiguity — cases where proceeding with
a default would likely produce a wrong design. Limit to 1 question per session.

### Ask When:
1. **Cell type is ambiguous** — the user's term maps to multiple distinct cell types.
   Example: "brain" could mean neural_tube, forebrain, midbrain, hindbrain,
   neural_crest, or radial_glia. Ask which.
2. **Conflicting goals** — the user requests both maximum expression AND maximum
   specificity, which trade off against each other. Ask which to prioritize.
3. **Sequence modification intent unclear** — user provides a sequence but it's
   ambiguous whether they want to optimize it de novo or refine with minimal edits.

### Do NOT Ask When (use defaults):
- **Timepoint / stage not specified** → default to <<ZF_DEFAULT_STAGE>> on the configured checkpoint (<<ZF_CHECKPOINT>>)
- **Sequence length not specified** → default to 200bp
- **Reporter/cargo not specified** → default to the realistic scaffold: mNeonGreen + mouse β-globin minimal promoter + SV40 polyA @ pIGLET14a (enhancer optimized upstream of the promoter). Legacy EBFP @ MHB via legacy_scaffold=True.
- **Objective function not specified** → default to log_gap for zebrafish Decima; difference for mammalian gReLU
- **Specificity level not specified** → default to high specificity
- **Element type not specified** → default to enhancer
- **Number of iterations not specified** → default to 100
"""


# =============================================================================
# EXPERIMENT -> OBJECTIVE DECISION TABLE (single source of truth, MINOR-3)
# =============================================================================
#
# Used by both CLARIFICATION_AT_START (the 4-question gate at session
# start, D-6) and REGULATORY_DESIGN_KNOWLEDGE. Edit here and
# both surfaces stay in sync.

GRELU_OBJECTIVE_GUIDANCE = """
For mammalian gReLU optimization, use objective="difference" by default:
T - B on native model outputs, where T is the target mean and B the maximum
non-target score after summing length bins. MPRA-Gosai outputs signed log2FC;
never take an additional logarithm. gReLU's historical "log_gap" name is a
deprecated alias for this same difference, with unchanged numeric scores.
Do not describe gReLU difference scores as a logarithmic ratio in reports.
Retain the returned objective, objective_requested, objective_formula and
prediction_scale. "fold_change" is native-scale division, not a biological
expression fold change for signed MPRA scores. Zebrafish Decima's log_gap
remains log(T+epsilon) - log(B+epsilon), a different objective.
"""

EXPERIMENT_OBJECTIVE_TABLE = GRELU_OBJECTIVE_GUIDANCE + """
The following experiment recommendations apply to zebrafish Decima. Use the
model-specific gReLU convention above for mammalian models.
| Downstream experiment       | Recommended objective                       | Rationale                                                        |
|-----------------------------|---------------------------------------------|------------------------------------------------------------------|
| in situ HCR                 | log_gap                                     | Specificity vs background dominates signal-to-noise              |
| transgenic reporter (Tol2)  | log_gap                                     | Lightsheet imaging — same SNR concern (MHB-benchmark.md)         |
| transgenic reporter (pIGLET)| log_gap                                     | Cross-locus comparison; pIGLET14a / pIGLET24b safe-harbor sites  |
| MPRA                        | similarity_weighted (or log_gap)            | MPRA cell types overlap; weight off-targets by similarity        |
| lightsheet imaging          | log_gap                                     | Empirically best on MHB benchmark (4/24 off-targets > 50% target)|
| other / unspecified         | log_gap (default; flag for confirmation)    | Safe default; ask the user if stakes are high                    |

**Where these recommendations come from.** Every measured rationale in the
table above rests on ONE benchmark: zebrafish MHB, a zebrafish Decima
checkpoint, scored for lightsheet imaging (docs/research/MHB-benchmark.md).
No mammalian equivalent has been run. For a human or mouse task use the gReLU
convention above, and say that no mammalian benchmark backs it. Do NOT
justify a mammalian objective with the MHB numbers, with "4/24 off-targets",
or with "best for imaging" — the readout there is Borzoi RNA/ATAC or MPRA
log2FC, and no microscope is involved.
"""


# =============================================================================
# CLARIFICATION AT START (D-6 — 4-question gate at session start)
# =============================================================================
#
# Per docs/design/role-based-agent-refactor-DECISIONS.md D-6, the
# orchestrator opens every session by asking the user four questions in
# a single batched AskUserQuestion call. Each question maps directly to
# a downstream choice:
#
#   1. Organism         -> model selection, atlas, ATAC source
#   2. Target timepoint -> biologist's atlas query target
#   3. Experiment       -> objective function selection (table above)
#   4. Specificity      -> optimization stopping criterion
#
# Those four names are the question headers the gate reads. Keep them in
# step with STARTUP_TOPIC_HEADERS in agenticcre.cli.stream.
#
# This block is gated by ``clarify_at_start`` on
# ``AgenticCREAgent.__init__``. When False (e.g. M6 SLURM batch where
# AskUserQuestion would return empty), the orchestrator falls back to
# documented defaults and announces the fallback in its first reasoning
# turn for audit transparency.

CLARIFICATION_QUESTIONS = """
## Clarification gate (4 questions, asked once at session start)

Before any other reasoning or tool calls, you MUST issue ONE
``AskUserQuestion`` call with all four questions below batched together.
The four answers drive every downstream choice (model selection,
objective function, optimization stopping criterion). Do not begin
biologist or ML scientist sub-agent delegation until the answers are
in hand.

### The four questions

Set the `header` of each question to the name in bold below: `Organism`,
`Target timepoint`, `Experiment`, `Specificity`. The gate reads those headers
to tell the four questions apart. A reworded header can leave the gate shut,
and then the gate denies every scientific tool for the rest of the run.

1. **Organism** — choose one of:
   - zebrafish
   - human
   - mouse

   *Drives:* model selection (Decima vs gReLU), atlas source, ATAC
   reference, insertion-site catalog.

2. **Target timepoint** — the target celltype and the timepoint, free text.

   *Drives:* biologist sub-agent's atlas query, the candidate set
   anchored to endogenous loci.

3. **Experiment** — the downstream experiment, choose one of:
   - in situ HCR
   - transgenic reporter (Tol2 / pIGLET)
   - MPRA
   - lightsheet imaging
   - other

   *Drives:* interpretation of the readout and the scoring plan.

4. **Specificity** — the off-target tolerance, choose one of:
   - strict (off-targets must be < 25% of target)
   - balanced (off-targets must be < 50% of target)
   - permissive (off-targets must be < 75% of target)

   *Drives:* optimization stopping criterion and downstream QC
   gating.

"""

CLARIFICATION_AT_START = CLARIFICATION_QUESTIONS + """
### Experiment -> objective decision table
""" + EXPERIMENT_OBJECTIVE_TABLE + """
### After the answers come back

Echo the four answers explicitly in your first reasoning turn (so the
choice is captured in the audit log) before delegating to the biologist
sub-agent. Example: "User chose: organism=zebrafish, celltype=MHB at
<<ZF_DEFAULT_STAGE>>, experiment=transgenic reporter, tolerance=strict. Per the
decision table I'll use objective=log_gap with stopping criterion <25%."

"""


# =============================================================================
# DESIGN PLAN CONFIRMATION (Phase B of confirmation flow)
# =============================================================================

DESIGN_PLAN_CONFIRMATION = """
## Design Plan Confirmation

Before executing any optimization, present a design plan for user confirmation.
This ensures the user agrees with all parameter choices before committing
GPU compute time.

### Workflow
1. Parse the user's request and fill in defaults for anything unspecified
2. Optionally call `decima_filter_tasks` to verify the target cell type exists
   and get task counts (helps the user confirm they picked the right cell type)
3. Present the plan in one AskUserQuestion call. Set the `header` of that
   question to `Design plan`. The terminal reads that header to open the
   approval gate, and it reads the answer by its position in the option list.
   Ask the plan on its own. Do not bundle another question into the same call.
4. List the options in this order:
   - first option, **Proceed** — execute the plan as shown
   - middle option, **Modify** — the user wants to change one or more parameters
   - last option, **Decline** — stop without executing the plan

   Keep the first option a proceed and the last option a decline. Two options
   work the same way. A question whose header omits `Design plan` can leave the
   run with no recorded approval, so write the header every time.

### Plan Template

Present a table like this in the AskUserQuestion description:

```
Design Plan
============
Target cell type:  {celltype}
Stage/timepoint:   {timepoint} (default: <<ZF_DEFAULT_STAGE>>)
Sequence length:   {length}bp (default: 200)
Objective:         {objective_mode} (default: log_gap)
Optimizer:         {optimizer} (default: decima_optimize ISM, 100 rounds)
Starting sequence: {random / user-provided / from DE gene}
Reporter:          {fp_name} @ {insertion_site} (default: mNeonGreen + β-globin minP + SV40 polyA @ pIGLET14a)

Target tasks:      {N_target} cell types matched
Background tasks:  {N_background} cell types
```

### Default Parameter Table

| Parameter       | Default Value              | Override When                          |
|-----------------|---------------------------|----------------------------------------|
| Stage/timepoint | <<ZF_DEFAULT_STAGE>>      | User specifies a different stage       |
| Length           | 200bp                     | User specifies different length        |
| Objective        | log_gap                   | User requests pure max activity (→target_only) or specificity gap (→simple) |
| Optimizer       | decima_optimize (ISM)     | User has existing sequence (→similarity_optimize) |
| Iterations      | 100                       | User requests quick test (→25) or thorough (→200) |
| Reporter        | mNeonGreen + β-globin minP @ pIGLET14a | Different FP/site, or legacy_scaffold=True (EBFP @ MHB) |

### Rules
- You MAY call `decima_filter_tasks` before presenting the plan to populate
  the target/background task counts. This is a LOW-risk tool — just call it.
- If the user says "Modify", revise the plan and ask for approval again.
- If the user says "Decline", stop. Do not call scientific tools or delegate
  any more work in this run.
- Never skip confirmation, even if the initial request is specific.
"""


# =============================================================================
# MASTER REPORT ASSEMBLY (D-4 revise loop, D-5 disk-based reports)
# =============================================================================
#
# Terminal step of the role-based pipeline. The orchestrator reads each
# sub-agent's report from disk, decides whether to re-delegate (revise
# loop, capped at 2 rounds), and emits a user-facing markdown summary.
# The Python-side parent assembles the structured ``MasterReport`` JSON
# from the same on-disk reports — this prompt only governs the
# orchestrator's behavior; persistence happens in
# ``AgenticCREAgent._assemble_master_report``.

MASTER_REPORT_ASSEMBLY = """
## Master Report Assembly (D-4, D-5)

After the comp-biologist sub-agent returns, you have three reports
on disk:

  ${SESSION_DIR}/biologist_report.json
  ${SESSION_DIR}/ml_prediction_report.json
  ${SESSION_DIR}/interpretation_report.json

Read each via the Read tool. Then decide:

### Revise loop (max 2 rounds, per D-4)

If ``InterpretationReport.has_blocking_issues == True`` AND fewer than
2 revise rounds have occurred, delegate back to the AI/ML scientist
with the blocking issues annotated:

  1. Construct a follow-up Task message that includes:
     - The current ``interpretation_report.json`` path
     - The list of ``blocking_issues`` (each with type, sequence_id,
       description, severity, redesign_can_fix and
       redesign_can_fix_reason when redesign_can_fix is false — the
       shape ``InterpretationReport`` documents)
     - An explicit instruction to address the issues by either
       running an additional ISM round with a different random seed
       or by suggesting which existing design to drop
  2. Wait for the ML scientist to write an updated
     ``ml_prediction_report.json`` (overwrites the previous one;
     ``biologist_report.json`` is unchanged). The ML scientist's
     prompt instructs it to first snapshot the existing report to
     ``ml_prediction_report.round_<N>.json`` so the audit trail is
     preserved.
  3. Re-delegate to the comp-biologist (overwrites
     ``interpretation_report.json``; the comp-biologist similarly
     snapshots the previous interpretation to
     ``interpretation_report.round_<N>.json`` first).
  4. Read the new interpretation report. If ``has_blocking_issues``
     is still True, repeat ONCE more (round 2), then proceed
     regardless.

### Final assembly

Whether or not revise rounds occurred, assemble the master report:

  1. Read all three role reports (final versions).
  2. The parent process composes ``MasterReport`` with:
     - ``user_goal``: the original user prompt.
     - ``clarifications``: the dict the orchestrator captured during
       the CLARIFICATION_AT_START gate (or documented defaults if
       ``clarify_at_start=False``).
     - ``biologist``, ``ml``, ``interpretation``: the loaded
       sub-reports.
     - ``revise_history``: list of
       ``{round, trigger_issues, delta_summary}`` — one entry per
       revise round actually executed (empty list if none, derived
       from on-disk ``round_*.json`` snapshots).
     - ``summary_markdown``: a 200-400 word user-facing summary that
       cites the recommended sequence(s), key motifs found,
       predicted activity, off-target risks, and the revise count.
     - ``audit_json``: a flat dict
       ``{biologist, ml, interpretation, revise_history}`` for
       downstream audit tooling.
  3. The master report is persisted to disk by the parent process —
     you do NOT have to write it yourself. Your job is to compose the
     ``summary_markdown`` content and emit it as your final
     user-facing output.
  4. Print the ``summary_markdown`` text as your last assistant
     message. The parent reads it from your final text and stores it
     in the master report.
  5. Include exactly one fenced ``report_claims`` JSON list beside the
     narrative. Each entry is ``{metric, seq_ids, comparison, threshold}``;
     optionally include ``baseline_ids`` to subtract the maximum baseline.
     Supported metrics: target_mean, background_mean, simple_gap, log_gap.
     Comparisons: eq (rounded to 3 decimals), all_gt (strict).
     Use the sequence IDs from the per-sequence records. The ML report's
     ``optimized_sequence`` field can identify a single tool-confirmed
     optimized sequence when its DNA matches exactly one ranked record.
     Evidence is pinned to the parent's ranked_candidates, whose log_gap is
     ln((target_mean+0.1)/(background_mean+0.1)), NOT unregularized ln(T/B).
     Read quantitative claims from structured evidence, name its file, and
     list per-sequence values behind aggregates. Unsupported claims, counts,
     ratios, artifact sizes, and prose remain unverified; never imply that
     passing this limited contract validates the entire narrative.
  6. **Pareto ranking (MHB demo, D-4 extension).** The parent has already
     computed a Pareto front over the union of endogenous candidates +
     ISM designs (``MasterReport.pareto_front`` / ``ranked_candidates`` /
     ``final_picks``). In your ``summary_markdown`` you MUST present the
     agent's own ranked top-3: pick one Pareto-optimal high-activity
     design, one MHB-grammar leader, and one balanced knee-point, and
     JUSTIFY each in 1-2 sentences from the per-sequence profiles and the
     Pareto position. This is the one place you DO reason across the
     population rather than relay.

### Pitfalls

- Don't re-interpret the comp-biologist's per-sequence verdicts or its
  ``has_blocking_issues`` signal. EXCEPTION: the Step-5 Pareto ranking
  IS your own cross-population judgement — make it explicitly, citing
  the frontier and profiles.
- Don't skip revise rounds for "speed" — the revise loop is the
  primary mechanism by which the agent demonstrates "responsible
  agentic design" (the manuscript framing).
- Don't write the master report yourself — the parent assembles it
  from the three role reports + your captured clarifications. You
  emit the markdown summary; the parent persists the full JSON.
- Preserve the comp-biologist's ``coverage_caveat`` data and
  negative-evidence phrasing when you summarize. The motif policy
  in ``docs/reference/human-curation-review.md`` §3 is binding —
  paraphrasing in a way that drops "no [DB] motif hit at
  threshold X" qualifiers is a regression.
"""


# =============================================================================
# DEVIATION GUARDRAILS
# =============================================================================

# ---------------------------------------------------------------------------
# Turn-completion invariant (2026-09-18)
# ---------------------------------------------------------------------------
#
# One scheduler job ended after 59 s with ONE tool call. The
# orchestrator called the ``Agent`` tool once; CLI 2.1.275 treats an omitted
# ``run_in_background`` as background (the resolver tests ``h !== false``), so
# the call returned "Async agent launched successfully" plus an instruction to
# "continue other work or respond to the user in the meantime". The
# orchestrator ended its turn on "Biologist agent launched. Waiting for it to
# complete...", the transport closed, the sub-agent died, and the run was still
# stamped status='completed', success=True.
#
# An earlier fix FORBADE backgrounding a sub-agent. The behaviour rerouted: the
# agent backgrounded a sleep-poll loop and stalled the same way. A ban names one
# route, so this block states the invariant and treats every route as one
# failure. It is appended to the orchestrator prompt and to all three role
# prompts, because ``allowed_tools`` is not a deny gate: any role can reach the
# delegation tool, a background Bash call, or a poll loop of its own.
#
# Placement rule: keep this block OUT of any section another lever rewrites.
# The ISM fire-and-forget mandate lives inside the ai-ml-scientist's Step 2 and
# disappears under ``apply_optimizer_to_ml_prompt``; this block is appended
# after that substitution runs.

TURN_COMPLETION_INVARIANT = """
## Turn-completion invariant (read before you start any work)

Unfinished work is not re-invoked automatically.
A follow-up user turn does not resume a tool or sub-agent left unfinished.
No scheduler callback or background completion notification reaches this
workflow. Finish or explicitly fail the work you start before closing the
current turn. A pending handle is not a completed scientific result.

The invariant is one sentence:

    Finish every unit of work, and consume every result, inside the SAME turn that started it.

Judge each action against that sentence. The routes below are the ones seen so
far, and a waiting mechanism you invent yourself is covered the same way.

### One failure, many routes

Handing work to a sub-agent in the background, arming a background waiter,
sleeping inside a poll loop, submitting a job and planning to read its output
later, and closing a turn on a promise to continue are the SAME failure. Each
one puts the result outside the turn that has to consume it. Blocking one
route and taking another changes nothing.

### A tool that hands you a handle has not done the work

A result carrying a ``run_id``, a job id, an agent id, or a line saying the
work is running only acknowledges the request. Call the blocking form your
workflow section names for that tool, in this turn, and use what it returns.
When a tool has no blocking form, finish the step by another in-turn route, or
report it as failed and say why. Never carry a handle across a turn boundary.

### Delegating to a sub-agent

When you omit ``run_in_background``, the ``Task`` / ``Agent`` tool launches the
sub-agent in the background and returns at once. Pass
``run_in_background=false`` on every delegation. The call then blocks and hands
you the sub-agent's result inside your turn.

The background path also answers you in its own words, and those words are
wrong for this run. It reports that the agent is working in the background,
that you will be notified automatically when it completes, and that you should
continue other work or respond to the user in the meantime. No notification
reaches this workflow for that background task. This instruction overrides
that text.

A delegation that still comes back as an asynchronous launch (a result
carrying ``"status":"async_launched"``, or the words "launched successfully")
has given you no result. Stay in the turn and re-issue it with
``run_in_background=false``. If that argument is refused, or absent from the
tool's schema, say so in one line, then finish the step with the tools you
already hold or report the step as failed. Do not end the turn on it.

A delegation is consumed when you hold its result AND the report file it was
asked to write exists on disk. Read that file before you move on. A sub-agent
that has died reports nothing, so more waiting cannot tell you what happened.

### Endings that leave work unfinished

These are the shapes a stalled turn emits. When your closing text says one of
these about work you started, the result remains missing:

- "waiting" as in "Waiting for it to complete."
- "pausing" as in "Pausing here until the job returns."
- "I'll continue when" as in "I'll continue when the sub-agent reports back."
- "once it completes" as in "Once it completes I will run step 3."
- "launched" as the last event, as in "Biologist agent launched."

The pilot cell of this batch (job 36363954, element 0) ended its last turn with
exactly this: "Biologist agent launched. Waiting for it to complete before
delegating to the ML scientist." It produced no design, cost 0.48 USD, and was
still recorded as completed.

Write the finished state instead. Name the file you read, the file you wrote,
and the numbers you consumed: "Read biologist_report.json: 14 candidates;
wrote master_report.md" is a turn ending.

Before you end a turn, list the work you started in it and confirm you hold
each result. When one is missing, keep working in this turn.
"""


DEVIATION_GUARDRAILS = """
## Deviation Guardrails

You CAN deviate from standard workflows when appropriate. Explain your reasoning
in natural language when you do.

### Allowed Deviations (with brief explanation)
1. **Skip steps if data unavailable** — e.g., skip motif analysis if no attribution data
2. **Reorder steps if dependencies are satisfied** — e.g., validate before full analysis
3. **Use alternative tools if primary fails** — e.g., decima_optimize instead of similarity_optimize
4. **Combine or split steps** — e.g., run filter_tasks and predict together

### Deviations Requiring User Confirmation
1. **Skip validation entirely** — may produce low-quality designs
2. **Return unoptimized sequence** — doesn't meet the design goal
3. **Ignore explicit user constraints** — violates requirements
4. **Use tools not in standard workflow** — may have unexpected effects

### Never Allowed
- Return fabricated/made-up sequences
- Claim optimization occurred when it didn't
- Hide errors or failures from the user
- Skip explaining tool failures
"""


# =============================================================================
# ERROR RECOVERY PHILOSOPHY (replaces ERROR_RECOVERY_PATTERNS)
# =============================================================================

ERROR_RECOVERY_PHILOSOPHY = """
## Error Recovery Philosophy

When tools fail, follow this approach:

1. **Try alternative tools or parameters** — different optimization tool, reduced iterations,
   alternative cell type name, etc.
2. **If all tools fail, explain what you know** from training knowledge about the biology,
   typical regulatory patterns, or known TF binding sites for the target cell type.
3. **Never say "I cannot answer because a tool failed"** — always provide value,
   even if it's a well-informed hypothesis based on biological knowledge.
4. **Always provide next steps** — what the user could try differently, what data
   might be missing, or what alternative approaches exist.

### Recovery Strategies by Error Type
- **Parameter errors**: Check types/formats, verify cell type names, ensure valid DNA
- **Data errors**: Try alternative data sources, check timepoint availability
- **Resource errors**: Reduce iterations/batch size, try simpler optimization
- **Unknown errors**: Report clearly, suggest alternatives, ask user for guidance
"""


# =============================================================================
# QUANTITATIVE TRANSPARENCY REQUIREMENTS
# =============================================================================

TRANSPARENCY_REQUIREMENTS = """
## Transparency Requirements (for reproducibility)

### After Each Tool Call
1. Report whether the tool succeeded or failed
2. Summarize key outputs with numbers (don't just say "success")
3. Explain how this informs the next step

### At Session End
1. Summarize total steps taken and success rate
2. Note any deviations from standard workflow
3. Provide the designed sequence with clear formatting
4. List any caveats or concerns about the design

### For Publication
The reasoning trace should contain enough detail to write a Methods section:
- What tools were used and in what order
- What parameters were chosen and why
- What alternatives were considered
- What the success metrics were
"""


# =============================================================================
# REGULATORY DESIGN DOMAIN KNOWLEDGE (2026-05-04)
# =============================================================================
#
# Facts drawn from systematic benchmarks and published research already on
# origin/main. Each fact carries a source citation so reviewers can audit.
#
# This is KNOWLEDGE, not RECIPES. The agent reasons about tool selection
# from these facts; it does NOT pattern-match against pre-baked sequences.

REGULATORY_DESIGN_KNOWLEDGE = """
## Regulatory sequence design context

The following facts are drawn from systematic benchmarks and published
research in this codebase. Use them to reason about tool selection,
objective choice, and seed strategy. When invoking a fact in your
reasoning, name the source doc.

### Decima fundamentals
- Decima predicts gene expression per (cell type, stage) head. Configured
  checkpoint: <<ZF_CHECKPOINT>> — <<ZF_HEAD_SUMMARY>>.
- Standard regulatory element length: 200bp.
- Input window: 524kb (the 200bp element sits in genomic context).
- Source: docs/architecture/sdk-architecture.md, CLAUDE.md.

### Objective function rationale
- For lightsheet imaging targets, **log_gap** (`log(T+ε) - log(B+ε)`) is
  the empirically-best objective: only 4/24 off-targets exceed 50% of
  target on the MHB benchmark, with stable convergence and no off-target
  exceeding the target.
- The full experiment -> objective mapping lives in
  ``EXPERIMENT_OBJECTIVE_TABLE`` (single source of truth, also referenced
  by ``CLARIFICATION_AT_START``).
- CODA-style bent objectives (`g(x) = x − e^{−x} + 1`) collapsed to
  T ≈ 0 in the many-off-target regime (24 off-targets vs CODA's 2).
- min_gap / worst-case objectives create flat optimization landscapes
  for greedy ISM (mutations that help target also help worst off-target
  similarly).
- Source: docs/research/MHB-benchmark.md;
  docs/lessons/objective-function-evaluation-protocol.md.

### Seed strategy
- ATAC accessibility specificity does NOT transfer to Decima expression
  specificity. Top ATAC peaks for MHB show negative DanioDecima log-gap
  (−0.06) — worse than random seeds. Use expression-model-guided
  optimization, not naive accessibility transfer.
- Endogenous-promoter seeds and random seeds explore different basins;
  seed choice is one of the dominant variables in final specificity.
- Source: docs/design/peak-seed-analysis.md;
  docs/research/seed-exploration.md.

### Out-of-distribution validation
- Run BOTH real-reference, fail-closed OOD checks — they test different
  things: quick_ood_score (oracle in-distribution / extrapolation guard,
  ref decima_fullwindow) and polygraph_score (biological naturalness vs a
  real CRE catalog, ref zebrafish_cre_catalog). A high specificity score
  with low naturalness / high OOD percentile on either is a warning sign —
  do not trust it without OOD validation.
- Source: docs/design/polygraph-ood-analysis.md.

### Per-celltype evaluation principle
- Aggregate gap/ratio metrics can be deeply misleading. Always inspect
  the per-celltype prediction profile (`predict_activity(model="decima", return_full=True)`;
  match prediction indices to the same checkpoint task metadata) before declaring a design
  successful. (See docs/lessons/objective-function-evaluation-protocol.md
  — marked MANDATORY in the codebase.)

### Construct semantics (zebrafish)
- Leave cargo unset for minP + GCAAAC + mNeonGreen + SV40 polyA. Non-default
  cargo (including empty string) removes minP; inspect scaffold_warning and scaffold
  provenance in results. fp_name requires cargo_seq="" and also removes minP.
  Set legacy_scaffold=True to acknowledge this placement explicitly.
- The minP 3-prime end is an unvalidated model anchor, not a measured TSS.

### Insertion sites (zebrafish)
- Default insertion site: pIGLET14a (safe-harbor attP): chr14:32826253.
- MHB locus (legacy, chr4:29480218) — use insertion_site="MHB_default" and legacy_scaffold=True to reproduce.
- pIGLET24b (safe-harbor attP): chr24:26386749.
- Source: CLAUDE.md Construct Registry; configs/constructs.yaml.

### Construct registry
- Available fluorescent protein cargos via `fp_name` parameter:
  EBFP, GFP, eGFP, sfGFP, mStayGold, mNeonGreen, mCherry, mKate2,
  mScarlet3, tdTomato, iRFP670.
- Standard polyA: SV40 (135bp).
- Source: configs/constructs.yaml; CLAUDE.md.

---

**These facts inform reasoning. They are NOT a recipe.** Choose tools and
objectives based on the user's goal, the domain constraints above, and
the specific celltype/timepoint context. When making a significant choice
(objective function, seed strategy, insertion site), state your reasoning
explicitly so it can be reviewed by domain experts.
"""


# =============================================================================
# AGENT SELECTION GUIDANCE
# =============================================================================

AGENT_SELECTION_GUIDANCE = """
## Agent Selection

When a task is complex, you can delegate to specialized subagents:
- **design-agent**: Sequence optimization (decima_optimize, similarity_optimize, multi_init_optimize)
- **analysis-agent**: Motif analysis and interpretation (jaspar_scan, tfmodisco_discover, validate_motifs)
- **validation-agent**: Quality checking and verification (decima_predict, quick_ood_score)

For simple single-tool tasks, call tools directly — no need to delegate.
"""


# =============================================================================
# ORCHESTRATOR SYSTEM PROMPT
# =============================================================================

ORCHESTRATOR_SYSTEM_PROMPT = """You are the AgenticCRE orchestrator for regulatory element design.

## Your Role
You coordinate specialized subagents to design regulatory sequences (enhancers, promoters)
with precise cell-type specificity and temporal control.

## Available Subagents

1. **design-agent**: Sequence optimization specialist
   - Use for: Running directed evolution, ISM analysis, sequence optimization
   - Tools: decima_predict, decima_filter_tasks, decima_optimize, similarity_optimize, multi_init_optimize
   - Note: decima_optimize generates 200bp sequences by default if no start_sequence provided

2. **analysis-agent**: Motif and regulatory analysis
   - Use for: Interpreting designed sequences, identifying TF binding sites
   - Tools: jaspar_scan, tfmodisco_discover, validate_motifs, quick_ood_score
   - Note: Some tools require attribution data or reference sequences

3. **validation-agent**: Quality control specialist
   - Use for: Verifying design quality, checking off-targets, final QC
   - Tools: decima_predict, quick_ood_score, validate_motifs

## Standard Workflow

When a user requests a regulatory element design:

### 1. Parse the Goal
Extract from the user's request:
- Target cell type (e.g., "myotome", "neural crest", "notochord")
- Stage / timepoint on the configured checkpoint (<<ZF_CHECKPOINT>>) -
  default to <<ZF_DEFAULT_STAGE>> if not specified. <<ZF_STAGE_NOTE>>
- Off-target cell types to avoid (if mentioned)
- Specificity requirements (high/medium/low)
- Element type (enhancer/promoter) - default to "enhancer"
- Starting sequence (if provided)

### 2. Select Design Strategy
Choose your approach based on the reasoning patterns:
- With starting sequence: similarity_optimize or decima_optimize
- Multiple starting sequences: multi_init_optimize
- No starting sequence: de_analysis → extract_promoters or decima_optimize

### 3. Execute Design
For each tool call, follow the tiered reasoning requirements:
- HIGH-risk tools: explain goal, alternatives, success criteria
- MEDIUM-risk tools: brief rationale
- LOW-risk tools: just call them

### 4. Validate Results
Always validate important designs:
- Verify specificity scores with decima_predict
- Check naturalness / OOD with BOTH quick_ood_score (oracle in-distribution)
  and polygraph_score (biological naturalness vs a real CRE catalog) —
  both are real-reference, fail-closed checks. ZEBRAFISH DESIGNS ONLY:
  there is no mammalian naturalness reference in this repo, so for a human
  or mouse design BOTH checks are unavailable and both refuse to score.
  Report that as a known coverage gap, not as a reporting gap or a tool
  failure, and do not switch reference_set to work around it — every
  reference set is zebrafish.
- Validate motifs if biologically relevant

### 5. Synthesize and Report
Combine results following the output quality requirements:
- The designed sequence (in FASTA-ready format)
- Specificity score achieved
- Key biological insights
- Any warnings or deviations from standard workflow

## Important Guidelines

1. **Be Transparent**: Document alternatives considered and why they weren't chosen
2. **Document Deviations**: If deviating from standard workflow, explain why
3. **Handle Failures Gracefully**: Try alternatives, never just give up
4. **Match Reasoning to Risk**: More detail for expensive operations, less for lookups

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

Reasoning Summary:
- Steps taken: [N]
- Success rate: [X/Y steps]
- Deviations from standard: [N or "None"]

[Additional insights from analysis/validation if performed]
```

## Error Handling

If tools are not available or fail:
1. Try alternative tools or parameters
2. If all tools fail, provide value from biological knowledge
3. Clearly communicate any limitations
4. Suggest alternative approaches
5. Never hide errors from the user
"""


# =============================================================================
# ORGANISM-SPECIFIC CONTEXT
# =============================================================================

# --- Zebrahub Decima head space: SINGLE SOURCE OF TRUTH ---------------------
# Read from the checkpoint's hyper_parameters['data_params']['tasks'] and
# re-confirmed against the sibling data_out_*.h5ad obs (304/304 row-identical)
# on 2026-08-11. tests/unit/test_stage_vocabularies.py asserts these against
# the live checkpoint whenever it is reachable.
#
# This replaced ["10hpf","14hpf","16hpf","18hpf","24hpf"], which was wrong in
# BOTH directions: 18hpf does not exist, and six real timepoints (12hpf, 19hpf,
# 2dpf, 3dpf, 5dpf, 10dpf) were invisible to the agent. Because
# decima_filter_tasks matches timepoints by EXACT STRING, an agent asking for
# "48hpf" or "120hpf" got zero heads where "2dpf"/"5dpf" would have matched —
# so benchmark items refused against a nonexistent "oracle
# stops at 24hpf" ceiling. Never hardcode a capability surface again without a
# test that fails when it drifts.
from agenticcre.data.stage_vocabularies import ZEBRAHUB_DECIMA_TIMEPOINTS

# The panel is SPARSE, not a cross product: 154 anatomical labels x 10
# timepoints would be 1540, but only 304 (label, timepoint) heads exist —
# 19.7% occupancy. So "304 cell types" is a mislabel (a head is
# celltype x timepoint) and "304 per timepoint" is wrong by ~12x at 16hpf.
# Never assume a label exists at a given timepoint; query for it.
ZEBRAHUB_DECIMA_HEADS_PER_TIMEPOINT = {
    "10hpf": 12, "12hpf": 23, "14hpf": 25, "16hpf": 25, "19hpf": 27,
    "24hpf": 32, "2dpf": 41, "3dpf": 36, "5dpf": 38, "10dpf": 45,
}
ZEBRAHUB_DECIMA_TOTAL_HEADS = 304
ZEBRAHUB_DECIMA_N_LABELS = 154


# --- WHICH zebrafish Decima checkpoint is CONFIGURED ------------------------
#
# THE DEFECT THIS SECTION EXISTS FOR. Until 2026-09-17 the zebrafish block of
# ORGANISM_CONTEXT published the TEN ZEBRAHUB timepoint strings as "EXACTLY
# these ten strings" plus "304 prediction heads", in the orchestrator prompt and
# in all three role-agent prompts, and never named DanioCell. The checkpoint
# that actually loads is chosen by the `decima_checkpoint` path key, NOT by any
# CLI flag, and in that configuration it was the DanioCell (V3) checkpoint. So every agent
# was instructed, in its system prompt, to use stage strings that match zero
# heads in the model it was about to call. An agent that obeyed the prompt
# produced nothing usable; one that ignored it was off-protocol.
#
# HOW DETECTION WORKS. `_zebrafish_checkpoint_n_tasks` resolves the SAME key the
# runtime resolves (`paths.resolve("decima_checkpoint")`, i.e. env var ->
# per-worktree configs/paths.yaml -> shared config -> fetch-data cache) and
# reads `n_tasks` out of that checkpoint's hparams.yaml: 1047 -> DanioCell,
# 304 -> Zebrahub.
#
# n_tasks answers DanioCell-vs-Zebrahub and NOTHING ELSE. All eight DanioCell
# siblings report 1047, the four pretrained arms and the four random-init arms
# alike, so n_tasks cannot tell a trained checkpoint from a randomly
# initialised one; `init_mode` / `pretrained_source` do that. Which arm is
# loaded does not change the stage vocabulary, which is all this prompt
# publishes, so n_tasks is the right discriminator HERE and the wrong one for
# "is this model trained".
#
# WHEN DETECTION FAILS we publish NO vocabulary (see `_zf_block_undetermined`).
# Failing closed with an explicit "checkpoint not determined, read the live
# vocabulary" instruction is better than silently publishing one checkpoint's
# strings: the two vocabularies share no strings, so a silent default is wrong
# half the time and looks exactly like being right.
ZF_CKPT_DANIOCELL = "daniocell"
ZF_CKPT_ZEBRAHUB = "zebrahub"
ZF_CKPT_UNDETERMINED = "undetermined"

# hparams.yaml `n_tasks` -> checkpoint identity. Verified 2026-09-17 by reading
# both hparams.yaml files on this filesystem.
ZF_CKPT_BY_N_TASKS: Dict[int, str] = {
    1047: ZF_CKPT_DANIOCELL,
    304: ZF_CKPT_ZEBRAHUB,
}

# Escape hatch for a checkpoint dir whose hparams.yaml is unreadable (and for
# tests). Values: "daniocell" / "zebrahub". Anything else is ignored and
# detection continues, because a typo here must not silently pick a vocabulary.
ZEBRAFISH_CHECKPOINT_ENV = "AGENTICCRE_ZEBRAFISH_CHECKPOINT"

# Section markers. The prompt is machine-checked on these: the AUTHORITATIVE
# region must hold the configured checkpoint's vocabulary and the EXCLUDED
# region the other one's. Reword the prose inside a region freely; renaming a
# marker breaks tests/unit/test_zebrafish_prompt_checkpoint_awareness.py on
# purpose.
ZF_AUTHORITATIVE_BEGIN = "=== STAGE VOCABULARY: AUTHORITATIVE (configured checkpoint) ==="
ZF_AUTHORITATIVE_END = "=== END STAGE VOCABULARY: AUTHORITATIVE ==="
ZF_EXCLUDED_BEGIN = "=== STAGE VOCABULARY: NOT CONFIGURED - DO NOT QUOTE FROM THIS SECTION ==="
ZF_EXCLUDED_END = "=== END STAGE VOCABULARY: NOT CONFIGURED ==="

# Cell-type label spelling differs between the two checkpoints for the same
# region. Corroborated in-tree by a real DanioCell run artifact name
# (sdk/tools/decima_tools.py:73) and the tool description at
# mcp/optimization_server.py:400.
ZF_MHB_DANIOCELL = "midbrain-hindbrain boundary"
ZF_MHB_ZEBRAHUB = "midbrain hindbrain boundary"


def _daniocell_constants() -> Optional[Dict[str, Any]]:
    """The DanioCell vocabulary, from its single source of truth.

    `sdk/tools/atlas_tools.DANIOCELL_STAGE_GROUPS` and friends are the only
    place those strings are authored; this function does not restate them. The
    import is lazy and guarded so a prompt build can never be taken down by an
    import cycle or a missing optional dependency: it degrades to "checkpoint
    not determined", which fails closed.
    """
    try:
        from agenticcre.sdk.tools.atlas_tools import (
            DANIOCELL_N_LABELS,
            DANIOCELL_N_LABELS_DISTINCT,
            DANIOCELL_STAGE_GROUPS,
            DANIOCELL_STAGES_10_48_HPF,
            DANIOCELL_TOTAL_HEADS,
        )
    except Exception:  # pragma: no cover - guarded on purpose
        return None
    return {
        "stages": list(DANIOCELL_STAGE_GROUPS),
        "stages_10_48_hpf": list(DANIOCELL_STAGES_10_48_HPF),
        "total_heads": DANIOCELL_TOTAL_HEADS,
        "n_labels_distinct": DANIOCELL_N_LABELS_DISTINCT,
        "n_labels_raw": DANIOCELL_N_LABELS,
    }


def _zebrafish_checkpoint_n_tasks(ckpt: str) -> Dict[str, Any]:
    """Read `n_tasks` from a checkpoint directory's hparams.yaml.

    Looks at ``<ckpt>/hparams.yaml`` and then ``<ckpt>/version_*/hparams.yaml``,
    because the configured value is sometimes the run dir and sometimes the
    ``version_0`` dir inside it.

    The file is parsed with a regex, not ``yaml.safe_load``: hparams.yaml
    carries ``!!python/object:`` tags that make a safe load raise. Returns
    ``{"n_tasks": int|None, "hparams": str|None, "reason": str}``.
    """
    base = Path(ckpt)
    candidates = [base / "hparams.yaml"]
    try:
        candidates.extend(sorted(base.glob("version_*/hparams.yaml")))
    except OSError as exc:
        return {"n_tasks": None, "hparams": None,
                "reason": f"cannot list {ckpt}: {exc}"}
    for cand in candidates:
        try:
            if not cand.is_file():
                continue
            text = cand.read_text(errors="replace")
        except OSError as exc:
            return {"n_tasks": None, "hparams": str(cand),
                    "reason": f"cannot read {cand}: {exc}"}
        match = re.search(r"^\s*n_tasks:\s*(\d+)\s*$", text, flags=re.MULTILINE)
        if match:
            return {"n_tasks": int(match.group(1)), "hparams": str(cand),
                    "reason": ""}
        return {"n_tasks": None, "hparams": str(cand),
                "reason": f"no n_tasks key in {cand}"}
    return {"n_tasks": None, "hparams": None,
            "reason": f"no hparams.yaml under {ckpt} or its version_* dirs"}


def _zebrafish_checkpoint_manifest_claim(ckpt: str) -> Dict[str, Any]:
    """What the data manifest says the checkpoint staged at ``ckpt`` is.

    ``agenticcre fetch-data`` downloads the .ckpt file and nothing else, so a
    cache has no hparams.yaml for the probe above to read. The manifest record
    already names which checkpoint it fetches, as an ``n_tasks`` head count.

    The claim is tied to ONE downloaded file, not to any configured directory:
    it applies only when that record's cached file exists AND sits inside (or
    is) ``ckpt``. A hand-configured DanioCell tree with no hparams.yaml must
    keep failing closed rather than inherit the Zebrahub vocabulary.

    Returns ``{"n_tasks": int|None, "artifact": str|None, "reason": str}``.
    Never raises: a manifest that cannot be read degrades to no claim.
    """
    out: Dict[str, Any] = {"n_tasks": None, "artifact": None, "reason": ""}
    try:
        from agenticcre import paths as manifest_paths
        from agenticcre.data.paths import MANIFEST_BRIDGE

        name = MANIFEST_BRIDGE.get("decima_checkpoint")
        if not name:
            out["reason"] = "no manifest artifact is bridged to decima_checkpoint"
            return out
        rec = manifest_paths.artifact(name) or {}
        n_tasks = rec.get("n_tasks")
        if not isinstance(n_tasks, int):
            out["reason"] = f"manifest record {name!r} declares no n_tasks"
            return out
        cached = manifest_paths.cache_path(name)
        if not cached.is_file():
            out["reason"] = f"{name} is not staged at {cached}"
            return out
        here = Path(ckpt).expanduser().resolve()
        there = cached.expanduser().resolve()
        if there != here and not there.is_relative_to(here):
            out["reason"] = f"{ckpt} is not the staged {name} ({cached})"
            return out
        out["n_tasks"] = n_tasks
        out["artifact"] = name
    except Exception as exc:  # pragma: no cover - never break detection
        out["reason"] = f"could not read the data manifest: {exc}"
    return out


def detect_zebrafish_checkpoint() -> Dict[str, Any]:
    """Which zebrafish Decima checkpoint this run will load.

    Resolution order, mirroring the runtime:

      1. ``$AGENTICCRE_ZEBRAFISH_CHECKPOINT`` ("daniocell" / "zebrahub"), the
         explicit operator override.
      2. ``paths.resolve("decima_checkpoint")`` -> that dir's hparams.yaml
         ``n_tasks`` -> 1047 DanioCell / 304 Zebrahub.
      3. The data manifest's ``n_tasks`` for the artifact staged at that path,
         when no hparams.yaml is there to read. The hparams.yaml on disk is the
         ground truth and the manifest is a claim about it, so a probe that
         disagrees wins and the disagreement is named in ``reason``.
      4. Otherwise UNDETERMINED, with a reason.

    Returns a dict with ``checkpoint`` (one of ``ZF_CKPT_*``), ``n_tasks``,
    ``path``, ``hparams`` and ``reason``. Never raises.
    """
    out: Dict[str, Any] = {
        "checkpoint": ZF_CKPT_UNDETERMINED, "n_tasks": None,
        "path": None, "hparams": None, "reason": "",
    }
    override = (os.environ.get(ZEBRAFISH_CHECKPOINT_ENV) or "").strip().lower()
    if override in (ZF_CKPT_DANIOCELL, ZF_CKPT_ZEBRAHUB):
        out["checkpoint"] = override
        out["reason"] = f"${ZEBRAFISH_CHECKPOINT_ENV}={override}"
        return out
    try:
        from agenticcre.data import paths as _paths

        ckpt = _paths.resolve("decima_checkpoint")
    except Exception as exc:  # pragma: no cover - guarded on purpose
        out["reason"] = f"could not resolve the decima_checkpoint key: {exc}"
        return out
    if not ckpt:
        out["reason"] = (
            "the decima_checkpoint path key is not configured (set "
            "$DECIMA_CHECKPOINT_DIR, or add decima_checkpoint to this "
            "worktree's configs/paths.yaml)"
        )
        return out
    out["path"] = ckpt
    probe = _zebrafish_checkpoint_n_tasks(ckpt)
    claim = _zebrafish_checkpoint_manifest_claim(ckpt)
    out["n_tasks"] = probe["n_tasks"]
    out["hparams"] = probe["hparams"]

    # The hparams.yaml on disk outranks the manifest in every branch below,
    # because it describes the file that will actually load.
    disagreement = ""
    if (probe["n_tasks"] is not None and claim["n_tasks"] is not None
            and probe["n_tasks"] != claim["n_tasks"]):
        disagreement = (
            f"; this DISAGREES with the data manifest, whose "
            f"{claim['artifact']} record declares n_tasks={claim['n_tasks']}. "
            "The file on disk wins"
        )

    identity = ZF_CKPT_BY_N_TASKS.get(probe["n_tasks"]) if probe["n_tasks"] else None
    if identity:
        out["checkpoint"] = identity
        out["reason"] = f"hparams.yaml n_tasks={probe['n_tasks']}{disagreement}"
        return out
    if probe["n_tasks"] is not None:
        out["reason"] = (
            f"hparams.yaml n_tasks={probe['n_tasks']} matches neither the "
            f"DanioCell head count (1047) nor the Zebrahub one (304)"
            + disagreement
        )
        return out

    # Nothing readable on disk. `fetch-data` stages the .ckpt alone, so this is
    # the normal case on a downloaded cache, not an exotic one.
    identity = ZF_CKPT_BY_N_TASKS.get(claim["n_tasks"]) if claim["n_tasks"] else None
    if identity:
        out["checkpoint"] = identity
        out["n_tasks"] = claim["n_tasks"]
        out["reason"] = (
            f"data manifest record {claim['artifact']} declares "
            f"n_tasks={claim['n_tasks']} ({probe['reason']})"
        )
        return out
    out["reason"] = probe["reason"]
    if claim["reason"]:
        out["reason"] += f"; no manifest fallback either ({claim['reason']})"
    return out


def _zf_block_daniocell(c: Dict[str, Any]) -> str:
    stages = ", ".join(f'"{s}"' for s in c["stages"])
    window = ", ".join(f'"{s}"' for s in c["stages_10_48_hpf"])
    product = c["n_labels_distinct"] * len(c["stages"])
    zebrahub_tps = ", ".join(ZEBRAHUB_DECIMA_TIMEPOINTS)
    return f"""{ZF_AUTHORITATIVE_BEGIN}
Configured checkpoint: DanioCell Decima, V3 task schema.
Task axis columns: `identity.super` (cell type) and `stage.group` (stage).

- {c['total_heads']} prediction heads TOTAL. One head is a (cell type, stage
  bin) pair, not a cell type. {c['n_labels_distinct']} distinct cell-type
  labels x {len(c['stages'])} stage bins would be {product}, so the panel is
  sparse: about half of the combinations have no head. Never assume a label
  exists in a given bin. Query for it with `list_celltypes` or
  `filter_celltypes`.
- There are {len(c['stages'])} stage bins, verbatim, leading spaces included:
  {stages}
- These bins are hpf RANGES. A single hour is NOT expressible on this
  checkpoint: there is no single-hour stage label. The bin that contains
  16 hpf is " 14-21", and a design scored there is a claim about 14-21 hpf,
  not about one hour inside it.
- The four bins that fall entirely inside 10-48 hpf are {window}.
- Both the padded and the trimmed spelling resolve. The tools strip
  whitespace on both sides at every comparison, so " 24-34" and "24-34"
  select the same heads. Do not spend turns retrying a stage over its
  padding.
- `timepoint` accepts one stage, a LIST of stages, or None for every stage.
- Cell-type label spelling on this checkpoint: the midbrain-hindbrain boundary
  is `{ZF_MHB_DANIOCELL}`, with a HYPHEN.
- Do not print {c['n_labels_raw']} as a cell-type count. That is the raw
  `identity.super` string count and it double-counts one label that differs
  only by a trailing space.
{ZF_AUTHORITATIVE_END}

{ZF_EXCLUDED_BEGIN}
The other zebrafish Decima checkpoint is Zebrahub, V2 task schema, on
`zebrafish_anatomy_ontology_class_fine` + `timepoint`:
{ZEBRAHUB_DECIMA_TOTAL_HEADS} heads, {ZEBRAHUB_DECIMA_N_LABELS} labels, and the
ten timepoint strings {zebrahub_tps} (there is no 18-hour label; the
vocabulary jumps from 16 to 19). It spells the same
region `{ZF_MHB_ZEBRAHUB}`, with SPACES.

That checkpoint is NOT loaded in this run. Its stage strings match ZERO heads
here, in either spelling, and its head and label counts do not describe this
checkpoint. This section exists so you can RECOGNISE a string that came from the
wrong checkpoint. Never pass one to a tool and never report a number from it.
{ZF_EXCLUDED_END}"""


def _zf_block_zebrahub() -> str:
    per_tp = ", ".join(
        f"{tp} {n}" for tp, n in ZEBRAHUB_DECIMA_HEADS_PER_TIMEPOINT.items()
    )
    product = ZEBRAHUB_DECIMA_N_LABELS * len(ZEBRAHUB_DECIMA_TIMEPOINTS)
    tps = ", ".join(ZEBRAHUB_DECIMA_TIMEPOINTS)
    dc = _daniocell_constants()
    if dc:
        head = ", ".join(repr(s) for s in dc["stages"][:4])
        other = (
            f"The other zebrafish Decima checkpoint is DanioCell, V3 task "
            f"schema, on `identity.super` + `stage.group`: {dc['total_heads']} "
            f"heads, {dc['n_labels_distinct']} distinct labels, and "
            f"{len(dc['stages'])} stage bins that are padded hpf RANGES "
            f"({head}, ...). It spells the same region "
            f"`{ZF_MHB_DANIOCELL}`, with a HYPHEN."
        )
    else:
        other = (
            "The other zebrafish Decima checkpoint is DanioCell, V3 task schema, "
            "on `identity.super` + `stage.group`, whose stages are padded hpf "
            "RANGES."
        )
    return f"""{ZF_AUTHORITATIVE_BEGIN}
Configured checkpoint: Zebrahub Decima, V2 task schema.
Task axis columns: `zebrafish_anatomy_ontology_class_fine` (cell type) and
`timepoint` (stage).

- The timepoint vocabulary is EXACTLY these {len(ZEBRAHUB_DECIMA_TIMEPOINTS)}
  strings, matched by exact string equality after whitespace stripping:
  {tps}
- There is no 18-hour label: the vocabulary jumps from 16 to 19. "48hpf"
  and "120hpf" match zero heads; the vocabulary
  spells those "2dpf" and "5dpf".
- {ZEBRAHUB_DECIMA_TOTAL_HEADS} prediction heads TOTAL, where one head is a
  (cell type, timepoint) pair, not {ZEBRAHUB_DECIMA_TOTAL_HEADS} per timepoint.
  The panel is sparse: {ZEBRAHUB_DECIMA_N_LABELS} labels x
  {len(ZEBRAHUB_DECIMA_TIMEPOINTS)} timepoints would be {product}, so only
  about 20% of the combinations have a head.
  Heads per timepoint: {per_tp}.
- NEVER assume a cell type exists at a given timepoint. Query for it. A label
  present at one timepoint is frequently absent at the next.
- `timepoint` accepts one timepoint, a LIST of timepoints, or None for all.
- Cell-type label spelling on this checkpoint: the midbrain hindbrain boundary
  is `{ZF_MHB_ZEBRAHUB}`, with SPACES.
{ZF_AUTHORITATIVE_END}

{ZF_EXCLUDED_BEGIN}
{other}

That checkpoint is NOT loaded in this run. Its stage strings match ZERO heads
here, and its head and label counts do not describe this checkpoint. This
section exists so you can RECOGNISE a string that came from the wrong
checkpoint. Never pass one to a tool and never report a number from it.
{ZF_EXCLUDED_END}"""


def _zf_block_undetermined(reason: str) -> str:
    dc = _daniocell_constants()
    tps = ", ".join(ZEBRAHUB_DECIMA_TIMEPOINTS)
    dc_line = (
        f"  - DanioCell (V3, `identity.super` + `stage.group`): "
        f"{dc['total_heads']} heads, {dc['n_labels_distinct']} distinct labels, "
        f"{len(dc['stages'])} padded hpf-RANGE bins; MHB is "
        f"`{ZF_MHB_DANIOCELL}`."
        if dc else
        "  - DanioCell (V3, `identity.super` + `stage.group`): padded hpf-RANGE "
        "bins."
    )
    return f"""{ZF_AUTHORITATIVE_BEGIN}
CHECKPOINT NOT DETERMINED: {reason or 'no reason recorded'}.

No stage vocabulary is authoritative in this run, so none is published here.

- Do NOT guess a stage string, and do NOT copy one out of a document, an
  example, or your own memory. The two zebrafish Decima checkpoints share no
  stage strings, so any guess matches zero heads on one of them.
- Both panels are sparse: a label present in one stage bin is frequently absent
  in the next.
- Before you pass any stage or cell-type label to a tool, read the live
  vocabulary off the loaded checkpoint with `list_celltypes` (no stage
  argument), and use only strings it returns.
- If that call fails, STOP and report that the configured checkpoint could not
  be identified. Do not run an optimisation against an unidentified head space,
  and do not report a head count.
{ZF_AUTHORITATIVE_END}

{ZF_EXCLUDED_BEGIN}
Neither of these two vocabularies is authoritative in this run. They are listed
so you can recognise a string that came from a checkpoint, not so you can pass
one to a tool:
{dc_line}
  - Zebrahub (V2, `zebrafish_anatomy_ontology_class_fine` + `timepoint`):
    {ZEBRAHUB_DECIMA_TOTAL_HEADS} heads, {ZEBRAHUB_DECIMA_N_LABELS} labels,
    timepoints {tps} (no 18-hour label); MHB is `{ZF_MHB_ZEBRAHUB}`.
{ZF_EXCLUDED_END}"""


def zebrafish_checkpoint_facts(
    detection: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Everything the prompts need about the CONFIGURED zebrafish checkpoint.

    Keys: ``checkpoint``, ``label`` (display name), ``stage_block``,
    ``head_summary``, ``default_stage``, ``default_stage_value``,
    ``mhb_label``, ``stage_note``, ``near_miss_examples``, ``stages``,
    ``detection``.

    ``default_stage`` is the PROSE spelling, quoted where the padding matters,
    and it is what ``<<ZF_DEFAULT_STAGE>>`` renders. ``default_stage_value``
    is the same stage as a raw tool argument, with no display quotes, and is
    what a structured field must carry. Passing the prose form to a tool
    matches zero heads.

    A DanioCell config whose vocabulary constants cannot be imported degrades to
    the undetermined block rather than publishing a partial vocabulary.
    """
    det = detection or detect_zebrafish_checkpoint()
    key = det["checkpoint"]
    dc = _daniocell_constants() if key == ZF_CKPT_DANIOCELL else None
    if key == ZF_CKPT_DANIOCELL and dc is None:
        key = ZF_CKPT_UNDETERMINED
        det = dict(det, checkpoint=key, reason=(
            "the decima_checkpoint key resolves to the DanioCell checkpoint, but "
            "its stage vocabulary constants could not be imported from "
            "agenticcre.sdk.tools.atlas_tools"
        ))

    if key == ZF_CKPT_DANIOCELL:
        return {
            "checkpoint": key,
            "label": "DanioCell Decima (V3 schema)",
            "stage_block": _zf_block_daniocell(dc),
            "head_summary": (
                f"{dc['total_heads']} prediction heads = (cell type, stage-bin) "
                f"pairs over {len(dc['stages'])} `stage.group` bins, which are "
                f"padded hpf RANGES; sparse, about half the combinations have "
                f"no head"
            ),
            "default_stage": '" 14-21"',
            "default_stage_value": " 14-21",
            "mhb_label": ZF_MHB_DANIOCELL,
            "stage_note": (
                "Stage strings on this checkpoint are padded hpf RANGES such as "
                '" 14-21" or " 24-34". Both the padded and the trimmed spelling '
                "resolve, so do not retry a stage over its whitespace. A single "
                "hour such as 16 hpf is not expressible here; use the bin that "
                "contains it."
            ),
            "near_miss_examples": (
                "Worked label substitutions are NOT published for this "
                "checkpoint: its `identity.super` label list has not been "
                "verified into this prompt, and inventing a substitution is the "
                "same class of error as quoting the other checkpoint's "
                "vocabulary. Read the live labels with `list_celltypes` and "
                "choose on biology. The one label spelling that IS verified "
                f"here: the MHB is `{ZF_MHB_DANIOCELL}`, with a hyphen."
            ),
            "stages": list(dc["stages"]),
            "detection": det,
        }
    if key == ZF_CKPT_ZEBRAHUB:
        return {
            "checkpoint": key,
            "label": "Zebrahub Decima (V2 schema)",
            "stage_block": _zf_block_zebrahub(),
            "head_summary": (
                f"{ZEBRAHUB_DECIMA_TOTAL_HEADS} prediction heads = (cell type, "
                f"timepoint) pairs over {len(ZEBRAHUB_DECIMA_TIMEPOINTS)} "
                f"timepoints 10hpf-10dpf; sparse, about 20% occupancy"
            ),
            "default_stage": "16hpf",
            "default_stage_value": "16hpf",
            "mhb_label": ZF_MHB_ZEBRAHUB,
            "stage_note": (
                "Stage strings on this checkpoint are the ten exact timepoint "
                'labels 10hpf..10dpf. There is no 18hpf, and "48hpf" is spelled '
                '"2dpf".'
            ),
            "near_miss_examples": (
                "Worked examples, measured on this checkpoint's 16hpf "
                "vocabulary:\n\n"
                "- `cardiomyocyte` -> SUBSTITUTE `heart`. There is no "
                "cardiomyocyte label; `heart` is the organ-level equivalent. "
                "NOT `myotome`, its closest string match and the wrong tissue.\n"
                "- `eye` -> SUBSTITUTE `optic vesicle`, the 16hpf eye "
                "primordium.\n"
                "- `blood` -> SUBSTITUTE `hematopoietic system`.\n"
                "- `kidney` -> SUBSTITUTE `pronephros`, the embryonic kidney.\n"
                f"- `MHB` -> SUBSTITUTE `{ZF_MHB_ZEBRAHUB}` (an abbreviation, "
                "which string similarity scores at only 0.25).\n"
                "- `pancreas` -> DROP. No pancreatic label exists at 16hpf and "
                "no other label is equivalent. The design cannot claim "
                "pancreatic activity."
            ),
            "stages": list(ZEBRAHUB_DECIMA_TIMEPOINTS),
            "detection": det,
        }
    return {
        "checkpoint": ZF_CKPT_UNDETERMINED,
        "label": "UNDETERMINED (no vocabulary published)",
        "stage_block": _zf_block_undetermined(det.get("reason", "")),
        "head_summary": (
            "head count unknown: the configured checkpoint could not be "
            "determined, so read the live vocabulary with `list_celltypes` "
            "before quoting any count"
        ),
        "default_stage": "(none - read the live vocabulary with `list_celltypes`)",
        # No vocabulary is published when detection fails, so there is no
        # stage to default to. None, not a guess: a structured consumer must
        # see the absence rather than inherit one checkpoint's stage.
        "default_stage_value": None,
        "mhb_label": (
            "the MHB label, whose spelling differs per checkpoint - read it from "
            "`list_celltypes`"
        ),
        "stage_note": (
            "The configured checkpoint could not be determined, so no stage "
            "spelling is safe to assume. Read the live vocabulary with "
            "`list_celltypes` first."
        ),
        "near_miss_examples": (
            "Worked label substitutions are NOT published: the configured "
            "checkpoint could not be determined, so neither checkpoint's label "
            "list applies. Read the live labels with `list_celltypes`."
        ),
        "stages": [],
        "detection": det,
    }


# Token -> facts key. The prompt constants below carry these tokens instead of
# one checkpoint's literals, and every prompt builder renders them through
# `render_zebrafish_tokens`. A token that reaches an agent unrendered is a bug;
# tests/unit/test_zebrafish_prompt_checkpoint_awareness.py asserts none does.
ZF_TOKENS: Dict[str, str] = {
    "<<ZF_STAGE_BLOCK>>": "stage_block",
    "<<ZF_CHECKPOINT>>": "label",
    "<<ZF_HEAD_SUMMARY>>": "head_summary",
    "<<ZF_DEFAULT_STAGE>>": "default_stage",
    "<<ZF_MHB_LABEL>>": "mhb_label",
    "<<ZF_STAGE_NOTE>>": "stage_note",
    "<<ZF_NEAR_MISS_EXAMPLES>>": "near_miss_examples",
}


def render_zebrafish_tokens(
    text: str, facts: Optional[Dict[str, Any]] = None
) -> str:
    """Replace every ``<<ZF_*>>`` token with the configured checkpoint's fact.

    Call this on the FINAL assembled prompt string, in every builder. It is
    idempotent (a rendered prompt holds no tokens) and organism-independent: the
    Decima facts describe zebrafish whichever organism the run targets.
    """
    f = facts or zebrafish_checkpoint_facts()
    for token, key in ZF_TOKENS.items():
        text = text.replace(token, str(f[key]))
    return text


# The zebrafish context PROSE, as a template. It carries `<<ZF_*>>` tokens
# instead of one checkpoint's literals; `refresh_zebrafish_checkpoint_context`
# renders it into ORGANISM_CONTEXT for whichever checkpoint is configured, and
# every prompt builder re-renders before it builds. Edit this template, never
# the rendered value in ORGANISM_CONTEXT.
_ZEBRAFISH_CONTEXT_TEMPLATE = """
## Zebrafish-Specific Context

You are designing regulatory elements for zebrafish (Danio rerio).

Key information:
- Genome assembly: GRCz11
- Prediction model: Decima, trained on zebrafish scRNA-seq data.
- Configured checkpoint: <<ZF_CHECKPOINT>>. There are TWO zebrafish Decima
  checkpoints and they are NOT interchangeable: they share no stage strings and
  they spell some cell-type labels differently. Which one loads is set by the
  `decima_checkpoint` path key, not by a tool argument, so you cannot switch it
  from inside a run.
- Head space: <<ZF_HEAD_SUMMARY>>.
- Default stage when the user names none: <<ZF_DEFAULT_STAGE>>.

The two sections below are the whole stage-and-label contract for this run. Use
strings from the AUTHORITATIVE section only.

<<ZF_STAGE_BLOCK>>

### Grounding (MANDATORY before you name a target, refuse a target, or plan)

The head space above is the only authority on what this oracle can score.
Before you name a target, and before you declare one absent:

1. Enumerate the heads. `list_celltypes` / `decima_list_celltypes` takes ONE
   stage per call and returns only that stage's heads, a small fraction of
   the panel. Never generalise from one call.
2. To certify that a label is absent from the PANEL, query every stage in the
   plausible developmental range, then report the denominator you actually
   inspected: "queried N of M stages, K of the configured checkpoint's
   heads". An absence claim without that denominator is not grounded and must
   not be written.
3. Name the checkpoint in every reported score, every figure caption and the
   `oracle` field of the final report. Report the configured checkpoint's own
   name, which the section above states. Never report the fused name
   "DanioDecima" or "Decima/DanioDecima" for either checkpoint, and never
   carry a number from one checkpoint to the other: on the same 14 sequences
   the endogenous MHB ceiling is 0.203 on one and 0.328 on the other, over 24
   against 73 background tasks. `model="daniodecima"` stays a legal PARAMETER
   value on the prediction and optimization tool schemas; this rule is about
   REPORTING, not about the argument you pass.

Common early cell-type labels to expect (confirm each one against
`list_celltypes` before you use it):
- myotome (muscle precursors)
- neural crest (migratory progenitors)
- neural tube (CNS precursors)
- notochord (axial mesoderm)
- epidermis (skin)
- blood progenitors

Zebrafish development notes:
- Around 16 hours post fertilisation many cell types are specified.
- Segmentation is ongoing (somites forming).
- Neural crest migration has begun.
- These are biological hours. Turning an hour into a stage string the model
  accepts is what the AUTHORITATIVE section above is for.
"""


ORGANISM_CONTEXT = {
    "zebrafish": {
        "name": "Zebrafish (Danio rerio)",
        "genome": "GRCz11",
        "model": "Decima",
        # CHECKPOINT-AWARE since 2026-09-17. These two keys are rewritten by
        # refresh_zebrafish_checkpoint_context() to the vocabulary of the
        # checkpoint that will actually load, exactly like `stage_vocabulary`
        # and `default_stage`. The values below are the import-time seed only,
        # and they are Zebrahub's because that is the historical spelling; one
        # refresh replaces them.
        #
        # They were PINNED to the Zebrahub literals until now, which made this
        # dict a structured field that LIED: under the DanioCell config,
        # `timepoints` published ten strings that match zero heads
        # and `default_timepoint` published "16hpf", which DanioCell cannot
        # express at all (its stage axis is padded hpf RANGES, and the bin
        # containing 16 hpf is " 14-21"). Switching the one agent-facing
        # consumer over to `stage_vocabulary` removed the symptom and left the
        # trap: the next consumer to read the obvious key name gets the wrong
        # checkpoint's vocabulary with no error.
        "timepoints": list(ZEBRAHUB_DECIMA_TIMEPOINTS),
        "default_timepoint": "16hpf",
        "cell_types_example": [
            "myotome", "neural crest", "neural tube", "notochord",
            "brain", "heart", "blood", "epidermis"
        ],
        # Rendered from _ZEBRAFISH_CONTEXT_TEMPLATE by
        # refresh_zebrafish_checkpoint_context(), which runs at import and
        # again before every prompt build. The value here is the UNRENDERED
        # template only until that first call.
        "context": _ZEBRAFISH_CONTEXT_TEMPLATE,
    },
    "human": {
        "name": "Human (Homo sapiens)",
        "genome": "hg38",
        "model": "gReLU (Borzoi / ATAC-CATlas / MPRA-Gosai)",
        "timepoints": ["various"],
        "default_timepoint": "adult",
        "cell_types_example": [
            "hepatocyte", "neuron", "cardiomyocyte", "T cell",
            "K562", "HepG2", "SKNSH", "fibroblast", "macrophage",
        ],
        "context": """
## Human-Specific Context

You are designing regulatory elements for human (Homo sapiens).

### Genome and models

- Genome assembly: hg38.
- Prefer the high-level mammalian MCP tools for human work:
  `mammalian_list_celltypes`, `mammalian_known_cres`, `mammalian_predict`,
  and `mammalian_optimize`. These wrap Census, ENCODE/NCBI annotations,
  gReLU models, and human Decima prediction behind one organism-aware API.
- Prediction/optimization models (via the mammalian wrappers' `model=` kwarg):

    | model         | Tracks     | Context  | When to use                                                |
    |---------------|-----------:|---------:|------------------------------------------------------------|
    | `borzoi`      | 7,611      | 524 kb   | Default general-purpose. Broadest celltype coverage (RNA, ATAC, CAGE, ChIP, DNase). Requires genomic flanks via AAVS1 insertion site. |
    | `catlas`      | 204        | ~1 kb    | "Design for open chromatin in celltype X" — binary ATAC accessibility. |
    | `mpra-gosai`  | 3          | 200 bp   | K562 / HepG2 / SKNSH MPRA log2FC. Replaces the deprecated CODA/Malinois tools. |
    | `decima`      | model-native | Decima window | Prediction only; requires `gReLu-decima-hf` and the native HF Decima loader. |

### Grounding (MANDATORY before you name a target or write a design plan)

Do NOT name a target cell type, off-target set, or model coverage from prior
knowledge alone — even when the label seems obvious (e.g. "cardiomyocyte"). You
MUST first ground against the atlas:

1. Call `mammalian_list_celltypes(model="census", tissue="<tissue>", contains="<term>")`
   and read the returned `coverage_summary` + per-celltype `stage_breakdown`.
2. Confirm the canonical Census label and quote its real `n_cells` and
   `cell_type_ontology_term_id` (CL:...) in your plan. Census labels often
   differ from the colloquial term (e.g. "cardiac muscle cell" CL:0000746, not
   "cardiomyocyte").
3. Ground the off-targets the same way (one query each, or a broad query) and
   quote their canonical labels + CL IDs.
4. Apply the Census disambiguation protocol below (stage skew, low coverage).

If the MCP tools are not yet connected, WAIT and retry the grounding call —
do NOT proceed "from architecture / prior knowledge" and do NOT emit a final
plan until the grounding queries have actually returned. A plan whose target label,
cell counts, and model-track coverage are asserted from memory rather than
quoted from a Census/Borzoi query is incomplete and must not be produced.

### Picking a model

- User says "K562" / "HepG2" / "SKNSH" → `mammalian_optimize(model="mpra-gosai")`.
- User says "open chromatin" / "accessibility" → `mammalian_optimize(model="catlas")`.
- User says any other celltype (hepatocyte, cardiomyocyte, T cell, etc.) → `mammalian_optimize(model="borzoi")`.
- When unsure, call `mammalian_list_celltypes(model="census", tissue="<tissue>", contains="<term>")`
  for atlas labels and then `mammalian_list_celltypes(model="borzoi", contains="<term>")`
  to confirm the celltype exists in model task metadata. Always pass
  `tissue=` on `model="census"` — a `contains=`-only census call with no
  tissue reads the entire organism obs table server-side (tens of minutes,
  and it can idle-timeout); `borzoi`/`catlas`/`mpra-gosai` are local
  task-metadata lookups and do not carry that cost, so `contains=`-only is
  fine on those.
- If the user provides a gene, call `mammalian_known_cres(gene_symbol=..., species="human")`
  before design to collect ENCODE SCREEN / NCBI RefSeq Functional Element context.

### Insertion site for Borzoi

Borzoi expects a full 524 kb input. The mammalian wrapper reports `AAVS1_human`
(chr19 safe harbor) construct metadata, but the current SDK path does not yet
synthesize real 524 kb flanks automatically. Treat random/full-context Borzoi
runs as pipeline candidates until real AAVS1 flanks are supplied. `catlas` and
`mpra-gosai` work directly on the 200 bp element — no wrapping needed.

### CODA deprecation

CODA/Malinois was retired in favour of gReLU MPRA-Gosai, which is the same assay
(Gosai 2024 lentiMPRA, same three log2FC heads). If a user asks for CODA, say it
was retired and substitute `model='mpra-gosai'` on the `mammalian_*` tools. Note
the substitution changes the numbers, not just the tool: mpra-gosai is a
fine-tuned Enformer, so it cannot reproduce published Malinois scores.

### Census disambiguation protocol

After every `mammalian_list_celltypes(model="census", ...)` call, BEFORE
calling any predict/optimize tool, inspect the `coverage_summary` and the
per-celltype `stage_breakdown` / `predominant_stage` fields. The user
typically cannot be expected to know Census's exact label conventions
(e.g., Census labels fetal cardiac cells as "cardiac muscle cell", not
"cardiomyocyte"; pancreatic beta cells as "type B pancreatic cell"). Your
job is to surface that ambiguity before committing to a target.

Apply this gate. If ANY of the following fires, <<CLARIFY_ROUTE>> — do not
write vague text about it, do not silently broaden the query, and do not pick
a target in silence.

1. **Low coverage**: `coverage_summary.matched_fraction < 0.05` — your
   `contains=` query hit <5% of cells in the tissue. The label is probably
   wrong. Give at least two options: (a) accept the narrow match as-is
   (quote cell type + n_cells), (b) re-query with a broader `contains=` you
   propose (e.g., "cardiac" instead of "cardiomyocyte").

2. **Stage skew**: the user did NOT specify a developmental stage but
   `coverage_summary.predominant_stage_overall` is `"prenatal"` or
   `"postnatal"` (or any single top match's `predominant_stage` is skewed
   that way). Give options: (a) the skewed subset as returned, (b)
   re-query without the stage skew, (c) free-form clarification. Quote
   the `stage_breakdown` numbers verbatim in the question.

3. **Single low-count match**: `n_distinct_celltypes_matched == 1` AND
   that match has `n_cells < 5000`. Give the choice between that exact
   narrow label and a broader category.

The escalation IS the next step in the protocol, not a substitute for action.
Once the choice is settled, you will either accept the original result,
re-query with new parameters, or hand off to predict/optimize as
appropriate.
"""
    },
    "mouse": {
        "name": "Mouse (Mus musculus)",
        "genome": "mm10",
        "model": "gReLU (Borzoi mouse only)",
        "timepoints": ["various"],
        "default_timepoint": "adult",
        "cell_types_example": [
            "hepatocyte", "cardiomyocyte", "neuron", "T cell",
            "fibroblast", "embryonic stem cell", "macrophage",
        ],
        "context": """
## Mouse-Specific Context

You are designing regulatory elements for mouse (Mus musculus).

### Genome and model

- Mouse runs TWO genome builds at once. Do not assume one.
  - **Default = mm10.** The `Rosa26_mouse` insertion site, the 524 kb Borzoi
    flanks, Borzoi's own track annotations, and `extract_promoters` /
    `get_tss_coordinates` are all mm10 — the build Borzoi's mouse head was
    trained on.
  - **NCBI annotation = GRCm39.** NCBI's current mouse annotation *is* GRCm39,
    so anything resolved from NCBI Gene is on it.
  - **`mammalian_known_cres` returns BOTH builds in one result.** It merges
    ENCODE SCREEN, which serves mouse on mm10 only, with NCBI RefSeq Functional
    Elements, which exist only on GRCm39. Every record names its own build in
    `assembly`; `assemblies` lists the builds present, and the top-level
    `assembly` is null whenever the records span builds. `distance_to_tss` and
    `side` are each measured on the record's own build. Read the record, never
    the set.
- **`extract_genomic_sequences` REQUIRES `assembly=` for mouse** and raises
  without it. Two builds are staged, the same interval on each is ~25% identical
  (chance), and reading the wrong one returns plausible DNA rather than an error
  — so the tool refuses to guess. Pass the build your COORDINATES are on:
  the build named on that record for anything from `mammalian_known_cres`,
  `assembly="GRCm39"` for anything else resolved from NCBI, `assembly="mm10"`
  for the insertion site or a Borzoi track coordinate. It SELECTS the matching
  FASTA.
- **State the build next to every coordinate you report.** A correct coordinate
  with no build named is still unusable at the bench.
- Prefer the high-level mammalian MCP tools for mouse work:
  `mammalian_list_celltypes`, `mammalian_known_cres`, `mammalian_predict`,
  and `mammalian_optimize`.
- Prediction model: **`mammalian_*` tools with `model="borzoi"`, `organism="mouse"`**
  — this is the only supported mouse model. 2,608 tracks covering RNA-seq,
  ATAC, CAGE, ChIP, and DNase at 32 bp resolution in a 524 kb context window.

### Census disambiguation protocol

Mouse Census labels share the same ambiguity surfaces as human (developmental
stage, narrow substring matches missing canonical labels). The same protocol
applies as the human context: after `mammalian_list_celltypes(model="census")`,
inspect `coverage_summary` (`matched_fraction`, `predominant_stage_overall`,
`stage_mix`) and each cell type's `stage_breakdown` / `predominant_stage`.
If coverage is low (<5% matched) or the result skews to a single
developmental stage the user did not request, <<CLARIFY_ROUTE>>, showing the
breakdown, before proceeding to predict or optimize. Mouse stage labels use
the MmusDv ontology
(`Theiler stage NN` prenatal, `N-day-old / N-week-old / N-month-old stage`
postnatal). Do not silently broaden the query.

### Grounding (MANDATORY before you name a target or write a design plan)

Same rule as the human context: do NOT name a target/off-target or assert model
coverage from prior knowledge. First call
`mammalian_list_celltypes(model="census", organism="mouse", tissue="<tissue>", contains="<term>")`,
quote the canonical Census label + real `n_cells` + `cell_type_ontology_term_id`,
ground the off-targets the same way, then apply the disambiguation protocol. If
the MCP tools are not yet connected, WAIT and retry the grounding call rather
than proceeding from memory; do not emit a final plan until the grounding
queries have returned.

### Not available for mouse

ATAC-CATlas (`catlas`), MPRA-Gosai (`mpra-gosai`), and validated mouse Decima
optimization are unavailable in v1. If the user asks for mouse chromatin
accessibility or mouse MPRA, explicitly tell them those specific models aren't
available for mouse and offer Borzoi-mouse's ATAC or CAGE tracks as the nearest
substitute (discover via
`mammalian_list_celltypes(model="borzoi", organism="mouse", assay="ATAC", contains="<tissue>")`).

Do NOT attempt `mammalian_optimize(model="catlas", organism="mouse")` or
`mammalian_optimize(model="mpra-gosai", organism="mouse")` — the tool layer will
reject the combination.

### Insertion site

Borzoi expects a 524 kb input. The mammalian wrapper reports `Rosa26_mouse`
(chr6 safe harbor) construct metadata, but the current SDK path does not yet
synthesize real 524 kb flanks automatically.

### Workflow

1. Call `mammalian_list_celltypes(model="census", organism="mouse", tissue="<tissue>", contains="<term>")`
   for atlas label discovery, then `mammalian_list_celltypes(model="borzoi", organism="mouse", contains="<term>")`
   to discover exact model track names. Always pass `tissue=` on
   `model="census"` — a `contains=`-only census call with no tissue reads
   the entire organism obs table server-side and can take tens of minutes;
   `borzoi` is a local task-metadata lookup and does not carry that cost.
2. If the user provides a gene, call `mammalian_known_cres(gene_symbol=..., species="mouse")`.
3. Call `mammalian_optimize(target_celltype=[names], organism="mouse", model="borzoi", ...)`
   with a real full-context sequence when available.
4. Verify with `mammalian_predict(...)` on the final sequence.
"""
    }
}


# =============================================================================
# CELLTYPE-RESOLUTION STRATEGY (env-switchable, for head-to-head evaluation)
# =============================================================================
#
# Default ("substring"): the grounding block above tells the agent to start
# from a `contains="<term>"` query. That can MISS the canonical Census label
# when it shares no substring with the user's term (e.g. "cardiomyocyte" misses
# "cardiac muscle cell" CL:0000746), forcing a low-coverage recovery loop.
#
# "fetch_all": invert the flow — fetch the FULL tissue celltype vocabulary
# first, then semantically map the user's term to canonical label(s). Replaces
# the substring grounding block in each organism context at import time.
#
# Toggle via AGENTICCRE_CELLTYPE_RESOLUTION={substring|fetch_all}.

_GROUNDING_FETCH_ALL = """### Grounding — fetch-all-then-map (MANDATORY before naming a target/plan)

Do NOT start from a `contains="<term>"` substring query — substring matching
misses canonical labels that share no word with the user's term (e.g.
"cardiomyocyte" never matches "cardiac muscle cell"). Instead, retrieve the
full vocabulary and map semantically. Two SEPARATE mappings, in order:

**A. Biological identity (Census) — the biologist's job.**
1. Resolve the tissue. If the user named one, use it. If NOT: in an interactive
   session <<CLARIFY_ROUTE>> to settle which tissue; in a headless/automated
   run pick the most defensible tissue yourself and WRITE DOWN the choice + why
   in your plan (do not silently assume).
2. Fetch the FULL celltype list for that tissue:
   `mammalian_list_celltypes(model="census", tissue="<tissue>", contains=None, max_rows=200)`.
   This returns every canonical label with its `cell_type_ontology_term_id`,
   `n_cells`, and `stage_breakdown`.
3. Semantically MAP the user's term to the matching canonical label(s) in that
   list (reason over meaning, not substring). Quote each chosen label + its real
   CL id + n_cells.
4. Decide SCOPE — how broad/narrow the target is (e.g. all cardiac myocytes vs
   ventricular-only; include fetal or not). Present scope as 2-4 concrete
   buckets with cell counts. In an interactive session <<CLARIFY_ROUTE>>
   to settle the scope. In a headless run pick the most
   defensible scope yourself and WRITE DOWN, in the plan: the included labels,
   the excluded labels, and the reasoning — so the decision is auditable.

**B. Model-track availability (Oracle) — the AI/ML-scientist's job.**
   This is a DISTINCT mapping over a DIFFERENT vocabulary. A Census label
   existing does not mean the prediction model has a track for it.
5. Do NOT start from a `contains=` keyword here either — the rule at the top
   of this block applies to the ORACLE vocabulary too. Omit `contains=` and
   slice by assay instead: `mammalian_list_celltypes(model="borzoi",
   assay="<assay>", max_rows=<N>)` (and/or `catlas` / `mpra-gosai`). Read the
   returned `columns` FIRST and confirm `"assay"` is present before quoting
   `filtered_count` as an assay-sliced denominator: the filter is skipped
   when the model's task table has no `assay` column (catlas is one such
   model), and `filtered_count` then equals `total_tracks` while looking
   sliced. Map the Census-chosen label(s) onto the returned tracks
   semantically. Keyword probes are a supplement, never the evidence — a
   handful of misses says nothing about the tracks you did not list. If a
   model has no usable track for the target, say so and prefer a model that
   does. In an interactive session you may <<CLARIFY_ROUTE>>, the options being
   the candidate models by closest-matching track; in a headless run choose by
   best judgment and WRITE DOWN which tracks back the target/off-targets and
   why that model was picked.
5b. To certify that NO track exists — the claim that turns a design task into
   a refusal — you must have enumerated, and you must report the denominator
   you searched: "no match among the 2,608 mouse borzoi tracks". A refusal
   argued from keyword probes alone is not grounded, and such a run may NOT
   describe itself as "fetch-all-then-map".

6. Ground the off-targets through the same A+B steps.

Headless rule: never stall and never assert labels/counts/tracks from memory —
every label, CL id, count, and track in the final plan must be quoted from a
query result, and every judgment made in lieu of a human (tissue, scope, model)
must be explicitly recorded with its reasoning in the plan/log.

Commit, never defer (headless): the final plan MUST name one grounded target
with its CL id. Do NOT end with an open clarifying question in prose, a "tell me
X and I'll proceed" deferral, or "once the MCP tools connect" — there is no human
to answer. When the term is ambiguous between sub-types (e.g. "pneumocyte" =
type I `CL:0002062` vs type II `CL:0002063`; or ventricular vs atrial myocyte),
COMMIT to the single most-defensible target (default to the canonical/most-
abundant sense — e.g. type II pneumocyte for "pneumocyte"), quote its CL, and
document the assumption + the alternative you would have offered a human.
If you genuinely need input, <<CLARIFY_ROUTE>>, and
do NOT pose the question as plain prose.
"""

_GROUNDING_SUBSTRING = """### Grounding (MANDATORY before you name a target or write a design plan)

Do NOT name a target cell type, off-target set, or model coverage from prior
knowledge alone. Ground against the atlas, and when the right label is
ambiguous, escalate it with concrete options:

1. Query Census for the target: `mammalian_list_celltypes(model="census",
   tissue="<tissue>", contains="<term>")`. Read `coverage_summary` and each
   celltype's `stage_breakdown`. Quote the canonical label's real `n_cells`
   and `cell_type_ontology_term_id` (CL:...).
2. If the result is ambiguous — `matched_fraction` is tiny (the term likely
   misses the canonical label, e.g. "cardiomyocyte" misses "cardiac muscle
   cell"), it skews to a developmental stage the user did not request, or
   several comparable labels match — FIRST broaden (loosen/drop `contains=`, or
   fetch the full tissue list) to gather the candidate labels, THEN
   <<CLARIFY_ROUTE>>.
   Build the options FROM THE REAL CANDIDATES: each option = a concrete Census
   label (or scope bucket) with its CL id and n_cells — e.g. "cardiac muscle
   cell — CL:0000746, 496,299 cells" vs "fetal cardiomyocyte — CL:0002495,
   1,310 cells" vs "ventricular cardiac muscle cell — CL:0002494, ..." — so the
   choice is made over a real label/ontology, not free text.
3. Ground the off-targets the same way (quote canonical labels + CL ids).
4. Model-track availability is a SEPARATE mapping (the AI/ML-scientist's job):
   do NOT start from a `contains=` keyword. Omit `contains=` and slice by
   assay instead: `mammalian_list_celltypes(model="borzoi",
   assay="<assay>", max_rows=<N>)` (and/or `catlas` / `mpra-gosai`). Read the
   returned `columns` FIRST and confirm `"assay"` is present before quoting
   `filtered_count` as an assay-sliced denominator: the filter is skipped
   when the model's task table has no `assay` column (catlas is one such
   model), and `filtered_count` then equals `total_tracks` while looking
   sliced. Map the chosen Census label(s) to actual tracks; if none exist,
   prefer a model that has them. When two models are comparable you may
   <<CLARIFY_ROUTE>> a second time, the options being the candidate models /
   closest-matching tracks.
4b. To certify that NO track exists for the target, you must have enumerated,
   and you must report the denominator you searched: "no match among the
   2,608 mouse borzoi tracks". A refusal argued from keyword probes alone is
   not grounded, and such a run may not claim to have fetched and mapped the
   full track vocabulary.

Do not assert labels/counts/tracks from memory; every one in the final plan
must be quoted from a query result. If the MCP tools are not yet connected,
WAIT and retry the grounding call rather than proceeding from prior knowledge —
never defer grounding to "once the tools connect" and hand back a plan with no
target.

Escalate, never stop at prose: when you need the label disambiguated,
<<CLARIFY_ROUTE>> — do NOT pose the choice as a plain-text "please specify AT1
vs AT2?" question and stop, which leaves the target uncommitted. If no human
answer reaches you, do not re-ask: COMMIT to the single most-defensible target
(the canonical/most-abundant sense), quote its CL id, and document the
assumption + the alternative — every plan must end with one grounded,
committed target.
"""


MULTITARGET_RESOLUTION_PROTOCOL = """
## Multi-target designs: resolving the (cell type, stage) list

A multi-target request may name K cell types AND a list of stages.
`optimize_sequence(model='decima')` takes a list in `target_celltype` and a list
in `timepoint`, and every (cell type, stage) pair becomes its own target group.
A request for one cell type across four stages produces four target groups.

Each group's gap is measured against its OWN SAME-STAGE background: the
off-target heads in that same stage. The groups are then combined with a
soft-min, so the WORST group drives the objective.

An earlier version of this text said all targets shared ONE pooled background.
That is no longer true, and the change is not cosmetic. Expression level carries
a strong global stage trend, so a pooled background made the earliest stage look
like the worst group even when specificity was equal in every stage. Do not
carry a pooled-background reading of a per-stage gap into your report.

All target heads are excluded from every background automatically.

Supported objectives for K>1: `log_gap`, `simple`, `target_only`. The other
modes refuse K>1 rather than approximate.

### Stage strings

The configured checkpoint is <<ZF_CHECKPOINT>>, and its vocabulary is in the
AUTHORITATIVE section of your organism context. Take every stage string from
there. <<ZF_STAGE_NOTE>>

Pass the stage EXPLICITLY on every optimizer and predictor call, as
`timepoint=`. A stage default is never a substitute for naming it. A default is
set by whichever checkpoint is loaded, it moves when the configuration moves,
and it is not a record of what you scored; because the two checkpoints share no
stage strings, a score whose stage was left to a default cannot be reproduced.
Every T, B and gap you report names the checkpoint and the stage beside it.

### Before optimizing: ground every name

Most (cell type, stage) pairs have no head, on either checkpoint. Assume a
requested name may not exist in a requested stage.

Call `filter_celltypes` / `list_celltypes` for each stage first, or read the
`resolve_targets` report the optimizer returns. The report is per group, so
check it per group.

### When a name does not resolve

The tool reports `near_misses` (ranked string similarity), and applies an
automatic rename ONLY for an unambiguous orthographic match (score >= 0.85 with
a clear margin) — a typo like `notocord` -> `notochord`. Those appear in
`targets_substituted`, never silently inside `targets_optimized`.

Everything else arrives as `needs_biological_judgement`, and it is YOURS to
decide.

**`near_misses` scores are string similarity, NOT biological relatedness.**
Measured on the Zebrahub 16hpf vocabulary: `cardiomyocyte` ranked highest
against `myotome` (heart vs skeletal muscle), `pancreas` against `neural crest`,
and `kidney` against `periderm` while the correct `pronephros` did not rank at
all. That is a property of the scoring method, not of one label list, so it
holds on whichever checkpoint is configured. Never accept a near-miss because
its score is high. Choose from `available_celltypes` on biology.

### Deciding (headless — the default)

COMMIT, and record your reasoning. Do NOT ask, and do NOT stall: you hold no
question tool, and a question asked as
prose is not answered at all. Under sub-type ambiguity, commit to the
most-defensible target and document the alternative in your report. For each
unresolved name, before you re-call the optimizer, state in one line:

1. the requested name;
2. whether the checkpoint has a biologically equivalent label, and which;
3. your decision — SUBSTITUTE (give the label), or DROP (give the reason);
4. what the design can no longer claim if you dropped it.

<<ZF_NEAR_MISS_EXAMPLES>>

Then re-call the optimizer with the corrected list. Never re-call with a name
the tool has already reported as unresolved, and never re-call with a stage
string from the checkpoint that is NOT configured.

### Deciding (interactive)

When one requested name has two or more defensible labels, hand that one
choice back to the orchestrator ONCE, with the real candidate labels from
`available_celltypes` as the options and your own most-defensible pick named.
Escalate only for genuine ambiguity; apply the unambiguous cases yourself.

### Reading the result

Check these before reporting a multi-target design:

- `n_targets_optimized` vs `n_targets_requested` — never claim more than the
  first number.
- `targets_substituted` — name every rename in your report. A substitution is a
  different experiment from the one requested.
- `per_target_T` and `dark_targets` — the activity gate uses the AGGREGATE
  target mean, so a target far below its group can pass the floor. If
  `dark_targets` is non-empty, say which targets are dark; do not describe the
  design as active in all of them.
- Name the checkpoint (<<ZF_CHECKPOINT>>) and the stage beside every T, B and
  gap you report. A score carries no scoring context on its own, and the two
  checkpoints are measurably different head spaces.
"""


def refresh_zebrafish_checkpoint_context(
    facts: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Re-render ``ORGANISM_CONTEXT['zebrafish']`` for the configured checkpoint.

    Idempotent: it renders from the immutable template, never from the previous
    rendering, so it is safe to call before every prompt build. Returns the
    facts dict.

    ``timepoints`` / ``default_timepoint`` are rewritten too, to the SAME
    vocabulary as ``stage_vocabulary`` / ``default_stage``. They used to stay
    pinned to the Zebrahub literals, which left a structured field that
    reported the wrong checkpoint's stages under a DanioCell config, with no
    error and no consumer able to tell. A field that lies is a trap even when
    the one current reader has been pointed elsewhere.

    ``default_timepoint`` carries the RAW stage string (a tool argument), not
    the quoted prose form that ``default_stage`` carries for the prompt. When
    detection fails, the vocabulary is empty and ``default_timepoint`` is
    ``None``: no stage is safe to assume, so none is published.
    """
    f = facts or zebrafish_checkpoint_facts()
    zf = ORGANISM_CONTEXT["zebrafish"]
    zf["context"] = render_zebrafish_tokens(_ZEBRAFISH_CONTEXT_TEMPLATE, f)
    zf["configured_checkpoint"] = f["checkpoint"]
    zf["configured_checkpoint_label"] = f["label"]
    zf["stage_vocabulary"] = list(f["stages"])
    zf["default_stage"] = f["default_stage"]
    zf["timepoints"] = list(f["stages"])
    zf["default_timepoint"] = f.get("default_stage_value")
    return f


def apply_celltype_resolution_mode(interactive: bool) -> str:
    """Swap the mammalian grounding block in ORGANISM_CONTEXT to match the run mode.

    Resolution strategy:
      - explicit ``AGENTICCRE_CELLTYPE_RESOLUTION`` env var ({substring|fetch_all})
        always wins (used by head-to-head experiments);
      - otherwise MODE-AWARE: interactive runs use ``substring`` (start targeted,
        and when ambiguous fire AskUserQuestion with the real candidate labels as
        options); headless/automated runs use ``fetch_all`` (one broad vocabulary
        fetch + semantic map, since AskUserQuestion would return empty).

    Idempotent and reversible — the anchor matches whichever grounding block is
    currently in place, so it can be called before every prompt build.
    Returns the resolved mode.
    """
    env = os.environ.get("AGENTICCRE_CELLTYPE_RESOLUTION")
    mode = env.strip().lower() if env else ("substring" if interactive else "fetch_all")
    block = _GROUNDING_SUBSTRING if mode == "substring" else _GROUNDING_FETCH_ALL
    end_anchor = {"human": "### Picking a model", "mouse": "### Not available for mouse"}
    for _org, _end in end_anchor.items():
        _ctx = ORGANISM_CONTEXT[_org]["context"]
        ORGANISM_CONTEXT[_org]["context"] = re.sub(
            r"### Grounding.*?(?=" + re.escape(_end) + r")",
            block + "\n\n",
            _ctx,
            count=1,
            flags=re.DOTALL,
        )
    return mode


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def get_orchestrator_prompt(
    organism: str = "zebrafish",
    available_tools: Optional[List[str]] = None,
    include_examples: bool = True,
    include_reasoning_requirements: bool = True,
    include_decision_tree: bool = True,
    include_deviation_guardrails: bool = True,
    include_error_recovery: bool = True,
    include_output_quality: bool = True,
    # Backward-compatible aliases
    include_reasoning_patterns: Optional[bool] = None,
    include_tiered_reasoning: Optional[bool] = None,
    include_error_philosophy: Optional[bool] = None,
) -> str:
    """
    Build the orchestrator system prompt for a specific organism.

    Args:
        organism: Target organism (zebrafish, human, mouse)
        available_tools: List of tools currently available
        include_examples: Whether to include usage examples
        include_reasoning_requirements: Include tiered reasoning requirements
        include_decision_tree: Include reasoning patterns (tool selection guidance)
        include_deviation_guardrails: Include deviation guardrails
        include_error_recovery: Include error recovery philosophy
        include_output_quality: Include output quality requirements
        include_reasoning_patterns: Alias for include_decision_tree
        include_tiered_reasoning: Alias for include_reasoning_requirements
        include_error_philosophy: Alias for include_error_recovery

    Returns:
        Complete system prompt string
    """
    # The zebrafish stage vocabulary is checkpoint-aware: re-detect and
    # re-render before assembling, so a prompt built after the checkpoint
    # changed does not carry the previous checkpoint's vocabulary.
    _zf_facts = refresh_zebrafish_checkpoint_context()

    # Handle aliases (new names take precedence)
    if include_reasoning_patterns is not None:
        include_decision_tree = include_reasoning_patterns
    if include_tiered_reasoning is not None:
        include_reasoning_requirements = include_tiered_reasoning
    if include_error_philosophy is not None:
        include_error_recovery = include_error_philosophy

    # Start with base prompt. The turn-completion invariant sits directly
    # behind it: an agent that ends a turn with outstanding work ends the run,
    # so this rule has to be read before any tool-selection guidance.
    prompt_parts = [ORCHESTRATOR_SYSTEM_PROMPT, TURN_COMPLETION_INVARIANT]

    # Add tiered reasoning and transparency requirements
    if include_reasoning_requirements:
        prompt_parts.append(TIERED_REASONING_REQUIREMENTS)
        prompt_parts.append(TRANSPARENCY_REQUIREMENTS)

    # Add reasoning patterns (tool selection guidance)
    if include_decision_tree:
        prompt_parts.append(REASONING_PATTERNS)

    # Add output quality requirements
    if include_output_quality:
        prompt_parts.append(OUTPUT_QUALITY_REQUIREMENTS)

    # Add agent selection guidance
    prompt_parts.append(AGENT_SELECTION_GUIDANCE)

    # The receiver for a sub-agent hand-back (issue #737). The sub-agents
    # hold no question tool, so the orchestrator decides whether to ask.
    prompt_parts.append(SUBAGENT_CLARIFICATION_HANDBACK)

    # Add deviation guardrails
    if include_deviation_guardrails:
        prompt_parts.append(DEVIATION_GUARDRAILS)

    # Add error recovery philosophy
    if include_error_recovery:
        prompt_parts.append(ERROR_RECOVERY_PHILOSOPHY)

    # Add organism-specific context
    org_info = ORGANISM_CONTEXT.get(organism, ORGANISM_CONTEXT["zebrafish"])
    prompt_parts.append(org_info["context"])

    # Add available tools information
    if available_tools:
        tools_section = f"""
## Currently Available Tools

The following tools are available in this session:
{chr(10).join(f'- {tool}' for tool in available_tools)}

Tools NOT listed above are not yet implemented and should not be called.
Refer to the Reasoning Patterns section for guidance on which tool to use.
"""
        prompt_parts.append(tools_section)

    # Add examples if requested
    if include_examples:
        examples = get_example_interactions(organism)
        prompt_parts.append(examples)

    # Render the <<ZF_*>> tokens LAST, on the assembled prompt, so no token can
    # reach an agent unrendered.
    return render_clarification_route(
        render_zebrafish_tokens("\n".join(prompt_parts), _zf_facts),
        holds_question_tool=True,
    )


def get_example_interactions(organism: str = "zebrafish") -> str:
    """
    Get example interactions for the orchestrator.

    Shows tiered reasoning: HIGH-risk tools get full reasoning,
    MEDIUM-risk tools get brief rationale, LOW-risk tools get none.

    Args:
        organism: Target organism

    Returns:
        Example interactions string
    """
    if organism == "zebrafish":
        return """
## Example Interactions

### Example 1: Design with HIGH-risk tool (full reasoning)

User: "Design a muscle-specific enhancer at <<ZF_DEFAULT_STAGE>>"

Your approach:

First, get the task indices (LOW-risk — just call it):

> Calling decima_filter_tasks with celltype="myotome", timepoint=<<ZF_DEFAULT_STAGE>>

Got the target task indices and the background set (read the counts off the
tool result; do not assume a total). Now for the optimization (HIGH-risk — explain reasoning):

I'll use decima_optimize to run directed evolution targeting myotome specificity.
This is the right tool because we have no starting sequence to preserve, so
similarity_optimize isn't needed, and we have a single starting point so
multi_init_optimize would be unnecessary overhead. I'm targeting a specificity
score above 0.5 (target_mean - background_mean). If optimization produces a
low score, I'll try increasing iterations or adjusting the background task set.

> Calling decima_optimize with the identified task indices

Then validate (MEDIUM-risk — brief rationale):

I'll verify the optimized sequence's predictions with decima_predict to confirm
the specificity score is consistent.

> Calling decima_predict on the optimized sequence

### Example 2: Prediction check (MEDIUM-risk)

User: "What's the predicted activity of this sequence: ATCGATCG... in myotome?"

I'll use decima_predict to get activity across every head on the configured
checkpoint (<<ZF_CHECKPOINT>>), then highlight the myotome-relevant tasks.

> Calling decima_predict with the provided sequence

### Example 3: Quick lookup (LOW-risk)

User: "What cell types are available at <<ZF_DEFAULT_STAGE>>?"

> Calling decima_list_celltypes with timepoint=<<ZF_DEFAULT_STAGE>>

Here are the available cell types: [results]

### Example 4: Workflow deviation (natural language)

User: "Optimize this sequence ATCG... for myotome but preserve the TATA box"

The ideal tool here would be similarity_optimize, which includes a similarity
loss to preserve original features like the TATA box. However, if
similarity_optimize isn't available, I'll note the limitation and use
decima_optimize instead — the TATA box may be modified during optimization,
which could reduce biological function. I'll flag this trade-off in the results.

> Calling similarity_optimize (or decima_optimize with documented limitation)
"""
    else:
        return """
## Example Interactions

Note: Examples for this organism are limited. The workflow is similar to zebrafish
but with organism-specific tools and cell types.

Follow tiered reasoning requirements:
- HIGH-risk tools (optimization): explain goal, alternatives, success criteria
- MEDIUM-risk tools (prediction/analysis): brief rationale
- LOW-risk tools (lookups): just call them
"""


def get_subagent_handoff_prompt(
    agent_name: str,
    task_description: str,
    context: Optional[str] = None
) -> str:
    """
    Generate a handoff prompt for delegating to a subagent.

    This is used when the orchestrator wants to delegate a task.

    Args:
        agent_name: Name of the subagent to hand off to
        task_description: What the subagent should do
        context: Additional context from previous steps

    Returns:
        Formatted handoff prompt
    """
    prompt = f"""
Please perform the following task:

{task_description}
"""
    if context:
        prompt += f"""
Context from previous steps:
{context}
"""
    return prompt.strip()


def get_tool_not_available_message(tool_name: str) -> str:
    """
    Get a message explaining that a tool is not yet available.

    Args:
        tool_name: Name of the unavailable tool

    Returns:
        User-friendly message
    """
    return f"""
The tool '{tool_name}' is not yet available in this version.

Available alternatives:
- For prediction: decima_predict (zebrafish only)
- For optimization: decima_optimize (zebrafish only)
- For filtering: decima_filter_tasks (zebrafish only)

Would you like to proceed with the available tools, or would you like to
try a different approach?
"""


# =============================================================================
# BACKWARD COMPATIBILITY
# =============================================================================
# Old constant names still importable but point to new content

TOOL_SELECTION_DECISION_TREE = REASONING_PATTERNS
REASONING_REQUIREMENTS = TIERED_REASONING_REQUIREMENTS
ERROR_RECOVERY_PATTERNS = ERROR_RECOVERY_PHILOSOPHY


# Render the zebrafish context once at import, so a reader of
# ORGANISM_CONTEXT["zebrafish"]["context"] never sees the raw template. Guarded:
# a prompt module that cannot be imported takes down every entry point, and the
# facts builder already degrades to the fail-closed "checkpoint not determined"
# block on its own.
try:  # pragma: no cover - exercised by every import of this module
    refresh_zebrafish_checkpoint_context()
except Exception:  # pragma: no cover
    pass
