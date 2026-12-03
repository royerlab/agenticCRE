"""
MCP server for optimization tools.

Wraps sequence optimization functions as MCP tools. All optimization tools
route through the SLURM-aware execution wrapper for GPU resource management.

Active dispatcher tool (D-1):
- optimize_sequence:  model-agnostic optimizer (decima | daniodecima | grelu-*)

Native tools retained:
- decima_optimize / decima_optimize_seeds / decima_optimize_seeds_wait
  (also surface as deprecation aliases in a follow-up commit)
- similarity_optimize / get_similarity_weights
- multi_init_optimize / compare_candidates / rank_candidates
- grelu_optimize (kept under model-aware name; D-1 exempts gReLU)
- ledidi_edit / ledidi_optimize / ledidi_compare_to_ism

coda_optimize (CODA/Malinois) is deprecated — superseded by
grelu_optimize with model='mpra-gosai'.
"""

import asyncio
import json
import math
import os
import uuid
import warnings
from datetime import datetime
from numbers import Real
from pathlib import Path
from typing import Any, Dict, List

# Store for in-flight seed tasks: run_id -> List[asyncio.Task]
# Persists for the lifetime of the MCP server process so that
# decima_optimize_seeds_wait can retrieve tasks started by
# decima_optimize_seeds in a prior tool call.
_pending_seed_tasks: Dict[str, List[asyncio.Task]] = {}
_pending_seed_meta: Dict[str, Dict[str, Any]] = {}  # run_id -> metadata

from claude_agent_sdk import tool
from agenticcre.construct.reporter_import import CASSETTE_LEDIDI_SCORES
from agenticcre.mcp.server_factory import create_sdk_mcp_server

from agenticcre.mcp.dispatch_args import (
    OPTIMIZATION_KEYS,
    drop_other_backend_args,
    report_ignored_args,
)
from agenticcre.mcp.schema_utils import enrich_description
from agenticcre.mcp.slurm_wrapper import execute_with_slurm, execute_direct
from agenticcre.sdk.tools._opt_cap import clamp_opt_inits
from agenticcre.tool_results import tool_call_error
# Schema text and the dispatcher name rule for gReLU models, built-in and
# custom. This module imports nothing heavier than the standard library.
from agenticcre.tools.custom_models import (
    DISPATCHER_MODEL_DESCRIPTION,
    MODEL_ARG_DESCRIPTION,
    ORGANISM_ARG_DESCRIPTION,
    grelu_name_from_dispatcher,
)
# Stage defaults and stage validation live in ONE place, `sdk.tools.decima_tools`,
# because a stage default that is not the configured checkpoint's comes back as a
# green zero-target/zero-background result rather than as an error. See the
# "Stage defaults and stage validation are CHECKPOINT-AWARE" block there.
from agenticcre.sdk.tools.decima_tools import (
    LOG_GAP_EPSILON,
    STAGE_UNSET,
    default_ratio_epsilon,
    ratio_epsilon_schema_field,
    resolve_stage,
    stage_schema_fields,
    stage_vocabulary_sentence,
)


# Lazy imports for CPU-only tools that run in-process
_similarity = None
_multi_init = None


def _get_similarity():
    global _similarity
    if _similarity is None:
        from agenticcre.sdk.tools import similarity_optimize_tools as _similarity
    return _similarity


def _get_multi_init():
    global _multi_init
    if _multi_init is None:
        from agenticcre.sdk.tools import multi_init_tools as _multi_init
    return _multi_init


# ---------------------------------------------------------------------------
# Stage argument: the agent-facing text
# ---------------------------------------------------------------------------
# The runtime has taken a stage LIST since the four-bin batch landed
# (`_normalize_stage` / `_stage_mask` / `resolve_targets` in
# agenticcre.tools.zebrafish_decima_tools), but every schema here declared
# {"type": "string"}, so the list branch was reachable only from a direct
# Python call. These two strings are the instruction the agent actually reads,
# so they say what a list DOES, not merely that one is allowed.

_STAGE_SOFTMIN_DESC = (
    "Developmental stage. Accepts ONE stage string, or a LIST of stage "
    "strings. A list runs the multi-target soft-min: every (cell type, stage) "
    "pair becomes its own target group, the objective takes a soft-min over "
    "the per-group gaps so the weakest group drives the score instead of one "
    "strong stage carrying it, and every target group is excluded from the "
    "background. A padded stage string and its trimmed form resolve to the "
    "same heads, so do not spend turns retrying a stage over its padding. A "
    "list supports objective log_gap/simple/target_only only."
)

# The similarity / multi-init / ledidi optimizers resolve their heads through
# `filter_celltypes`, which takes a stage list, but they have no per-target
# objective: the heads at every listed stage land in ONE pooled target set.
# Saying "soft-min" here would be false.
_STAGE_POOLED_DESC = (
    "Developmental stage. Accepts ONE stage string, or a LIST of stage "
    "strings. A list selects the heads at EVERY listed stage and POOLS them "
    "into one target set; this tool has no per-stage soft-min, so a strong "
    "stage can carry the score. For one target group per (cell type, stage), "
    "use optimize_sequence(model='decima'). A padded stage string and its "
    "trimmed form resolve to the same heads."
)

# Appended where the tool auto-names its trajectory CSV in a module outside
# this server: those f-strings still interpolate the raw argument, so a list
# reaches the path as its repr.
_STAGE_POOLED_CSV_NOTE = (
    " With a stage list, pass output_csv explicitly: this tool's auto-named "
    "CSV still interpolates the raw stage argument."
)


def _with_resolved_stage(args: Dict[str, Any]) -> Dict[str, Any]:
    """Return `args` with `timepoint` resolved against the configured checkpoint.

    WHY EVERY HANDLER NEEDS THIS. A JSON-schema ``default`` is documentation:
    the MCP layer does not inject it into the ``args`` dict, so an omitted
    ``timepoint`` arrives as an ABSENT KEY. Every handler below forwards ``args``
    verbatim, and the tool function on the other side then applies its OWN
    signature default. Six of those still read ``timepoint: str = '16hpf'``
    (`sdk/tools/ledidi_tools.py:313,805,937`,
    `sdk/tools/similarity_optimize_tools.py:71,163`,
    `sdk/tools/multi_init_tools.py:120`) and they are not in this agent's files.
    Fixing only the schema default would therefore have changed what the agent
    READS and nothing about what runs.

    Applied to the SIX handlers whose tool function carries its own stage
    default. `decima_optimize_mcp` and `optimize_sequence_mcp` are deliberately
    NOT wrapped: they forward to `sdk.tools.decima_tools.decima_optimize`,
    whose default is already the STAGE_UNSET sentinel, so the stage that runs
    is already the configured one and a wrong stage already raises there.
    """
    if "timepoint" not in args:
        args = dict(args)
        args["timepoint"] = resolve_stage()
        return args
    resolved = resolve_stage(args["timepoint"])
    if resolved == args["timepoint"]:
        return args
    args = dict(args)
    args["timepoint"] = resolved
    return args


def _target_slug(target_celltype: Any, max_len: int = 60) -> str:
    """Filesystem-safe label for one or many target cell types.

    A multi-target run passes a list; interpolating it straight into a filename
    would embed brackets, quotes and spaces. Joins names with '+' and keeps only
    characters that are safe in a path.
    """
    if isinstance(target_celltype, str):
        names = [target_celltype]
    else:
        names = [str(n) for n in target_celltype]
    joined = "+".join(n.replace(" ", "_") for n in names)
    safe = "".join(c for c in joined if c.isalnum() or c in "._+-")
    return safe[:max_len] or "target"


# ---------------------------------------------------------------------------
# Decima optimization
# ---------------------------------------------------------------------------

@tool(
    "decima_optimize",
    enrich_description(
        "Optimize a DNA sequence for target cell type specificity using directed "
        "evolution. Iteratively mutates the sequence to maximize activity in target "
        "cells while minimizing activity in background cells. If no start_sequence "
        "is provided, generates a random sequence (default: 200bp). Supports "
        "temporal pattern optimization across multiple timepoints",
        "decima_optimize",
        when_to_use="Use for de novo design or improving existing sequences",
        prerequisites="Run decima_filter_tasks first to verify cell type exists",
    ),
    {
        "type": "object",
        "properties": {
            "target_celltype": {
                "type": ["string", "array"],
                "items": {"type": "string"},
                "description": (
                    "Target cell type to optimize for (e.g., 'myotome'). Pass a "
                    "LIST for a multi-target design: the objective then uses a "
                    "soft-min over per-target gaps so the worst target drives "
                    "the score, and all targets are excluded from the "
                    "background. Names must match the checkpoint vocabulary "
                    "exactly; unresolved names are reported in targets_dropped "
                    "and dropped from the objective, never scored as zero. "
                    "Multi-target supports objective_mode log_gap/simple/"
                    "target_only only."
                ),
            },
            "softmin_beta": {
                "type": "number",
                "description": (
                    "Soft-min sharpness for multi-target runs. Higher = closer "
                    "to a hard worst-target minimum; lower = closer to a mean. "
                    "Ignored for a single target. Default 4.0."
                ),
                "default": 4.0,
            },
            "start_sequence": {
                "type": "string",
                "description": "Starting DNA sequence. If not provided, generates random sequence.",
            },
            "seed": {
                "type": "integer",
                "default": 42,
                "description": "Seed for random initial DNA (default: 42). Ignored when start_sequence is supplied; does not seed model execution.",
            },
            "timepoint": stage_schema_fields(
                _STAGE_SOFTMIN_DESC
                + " Used when temporal_pattern is not set; for a shaped "
                "trajectory over stages use temporal_pattern + timepoints.",
                multi_target_note=True,
            ),
            "ratio_epsilon": ratio_epsilon_schema_field(),
            "element_length": {
                "type": "integer",
                "description": "Length of random sequence if no start_sequence (default: 200)",
                "default": 200,
            },
            "max_iterations": {
                "type": "integer",
                "description": "Maximum optimization rounds (default: 100)",
                "default": 100,
            },
            "legacy_scaffold": {
                "type": "boolean", "default": False,
                "description": "Explicitly use element-at-anchor placement without minimal promoter. Does not change insertion site.",
            },
            "cargo_seq": {
                "type": "string",
                "description": 'Leave unset for the realistic minP + mNeonGreen + polyA scaffold. Non-default cargo (including empty string) or fp_name removes minP; scores differ from default runs. Use legacy_scaffold=true to acknowledge this. The EBFP default value remains a compatibility sentinel.',
            },
            "output_csv": {
                "type": "string",
                "description": "Path to save optimization history CSV.",
            },
            "temporal_pattern": {
                "type": "string",
                "enum": ["increasing", "decreasing", "pulse", "sustained"],
                "description": "Optional temporal pattern to optimize for across timepoints.",
            },
            "timepoints": {
                "type": "array",
                "items": {"type": "string"},
                "description": (
                    "Ordered stage trajectory for temporal optimization. "
                    "Order and repeats are kept."
                    + stage_vocabulary_sentence()
                ),
            },
            "lambda_pattern": {
                "type": "number",
                "description": "Weight for temporal pattern penalty (default: 0.3)",
                "default": 0.3,
            },
            "peak_timepoint": {
                "type": "string",
                "description": "For 'pulse' pattern, the timepoint at which expression should peak.",
            },
            "objective_mode": {
                "type": "string",
                "enum": [
                    "simple", "log_gap", "target_only", "similarity_weighted",
                    "min_gap", "hybrid_ratio", "hybrid_weighted_ratio",
                    "two_phase", "bent_min_gap", "bent_mean_gap",
                    "bent_offtarget_gap",
                ],
                "description": (
                    "Objective function for optimization. Default: log_gap "
                    "(best for specificity/imaging). Use 'simple' for maximum "
                    "raw expression gap. An unrecognised value now raises "
                    "rather than silently scoring as 'simple'."
                ),
                "default": "log_gap",
            },
        },
        "required": ["target_celltype"],
    },
)
async def decima_optimize_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    """Deprecated alias (D-1): forwards to optimize_sequence(model='decima').

    Native tool kept registered for backward-compat. Emits a
    ``DeprecationWarning`` so callers know to migrate.
    """
    warnings.warn(
        "decima_optimize is deprecated; use "
        "optimize_sequence(model='decima') instead "
        "(D-1 in role-based-agent-refactor-DECISIONS.md).",
        DeprecationWarning,
        stacklevel=2,
    )
    # No stage injection: this forwards to decima_optimize, whose own default is
    # the STAGE_UNSET sentinel, so an absent timepoint already resolves from the
    # configured checkpoint and a wrong one already raises there.
    result = await execute_with_slurm("decima_optimize", args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


def _finite_score(value: Any) -> bool:
    if isinstance(value, bool) or not isinstance(value, Real):
        return False
    try:
        return math.isfinite(float(value))
    except (OverflowError, ValueError):
        return False


def _collect_seed_result(raw: Any, index: int, csv_path: str | None) -> Dict[str, Any]:
    """Retain failures and admit only valid, finite designs to seed ranking."""
    entry: Dict[str, Any] = {"seed": index, "output_csv": csv_path}
    if isinstance(raw, asyncio.CancelledError):
        return {**entry, "status": "cancelled", "error": "Seed task was cancelled"}
    if isinstance(raw, Exception):
        return {**entry, "status": "failed", "error": str(raw) or type(raw).__name__}
    if not isinstance(raw, dict):
        return {**entry, "status": "failed", "error": "Seed returned no result object"}

    entry.update({k: v for k, v in raw.items() if k not in {"seed", "output_csv"}})
    # Non-finite scores are diagnostic failures, not JSON numeric values.
    invalid_scores = {}
    for key in ("best_score", "final_score"):
        value = entry.get(key)
        if isinstance(value, Real) and not _finite_score(value):
            invalid_scores[key] = str(value)
            entry[key] = None
    if invalid_scores:
        entry["invalid_scores"] = invalid_scores
    status = str(raw.get("status", "")).strip().lower()
    error = tool_call_error({"tool_output": raw, "success": raw.get("success")})
    if status in {"pending", "running", "submitted", "queued", "in_progress"}:
        entry["status"] = status
        entry["error"] = error or f"Seed result is not terminal ({status})"
        return entry
    if error or status in {"cancelled", "canceled", "failed", "error", "timeout", "timed_out", "aborted"}:
        entry["status"] = "cancelled" if status in {"cancelled", "canceled"} else "failed"
        entry["error"] = error or f"Seed {status}"
        return entry

    sequence = raw.get("best_sequence")
    score = raw.get("best_score")
    if score is None:
        score = raw.get("final_score")
    if not isinstance(sequence, str) or not sequence or set(sequence.upper()) - set("ACGT"):
        entry.update(status="failed", error="Seed returned no valid best_sequence (nonempty A/C/G/T DNA required)")
    elif not _finite_score(score):
        entry.update(status="failed", error="Seed returned no finite numeric best_score or final_score")
    elif raw.get("objective_mode") is not None and not isinstance(raw["objective_mode"], str):
        entry.update(status="failed", error="Seed returned an invalid objective_mode")
    else:
        entry["status"] = "completed"
        # An optional null error does not turn a valid result into a failure.
        entry.pop("error", None)
    return entry


@tool(
    "decima_optimize_seeds_wait",
    enrich_description(
        "Wait for parallel seeds submitted by decima_optimize_seeds to finish "
        "and return their final scores. Blocks until all SLURM jobs complete. "
        "Returns per-seed results and the best-performing seed. MANDATORY after "
        "decima_optimize_seeds — calling it is the ONLY way ISM results become "
        "available; there is no background-completion notification.",
        "decima_optimize_seeds_wait",
        when_to_use=(
            "Call this after decima_optimize_seeds once you are ready to use "
            "the final results. The ISM viewer will have been running live "
            "during the wait — use the best_seed result to proceed."
        ),
    ),
    {
        "type": "object",
        "properties": {
            "run_id": {
                "type": "string",
                "description": "run_id returned by decima_optimize_seeds",
            },
        },
        "required": ["run_id"],
    },
)
async def decima_optimize_seeds_wait_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    run_id = args["run_id"]
    tasks = _pending_seed_tasks.get(run_id)
    meta = _pending_seed_meta.get(run_id, {})

    if tasks is None:
        return {"content": [{"type": "text", "text": json.dumps({
            "error": f"Unknown run_id {run_id!r}. Was decima_optimize_seeds called first?",
        })}]}

    csv_paths: List[str] = meta.get("csv_paths", [])
    n_seeds: int = meta.get("n_seeds", len(tasks))

    # Cancelling a caller's wait must propagate to that caller without cancelling
    # the underlying observers (and losing results of already submitted jobs).
    # Keep registry entries intact until a wait actually collects the results.
    raw_results = await asyncio.shield(asyncio.gather(*tasks, return_exceptions=True))

    seed_results = [
        _collect_seed_result(raw, i, csv_paths[i] if i < len(csv_paths) else None)
        for i, raw in enumerate(raw_results)
    ]
    # Submitted objective identities are authoritative when a worker omits
    # them; do not accidentally compare scores from different experiments.
    for entry, objective in zip(seed_results, meta.get("objectives", [])):
        reported = entry.get("objective_mode")
        if reported is None:
            entry["objective_mode"] = objective
        elif reported != objective and entry.get("status") == "completed":
            entry.update(status="failed", error=(
                f"Seed reported objective {reported!r}, expected {objective!r}"
            ))
    nonterminal = {"pending", "running", "submitted", "queued", "in_progress"}
    if not any(str(r.get("status", "")).lower() in nonterminal for r in seed_results):
        # Concurrent waiters can collect the same completed tasks safely.
        _pending_seed_tasks.pop(run_id, None)
        _pending_seed_meta.pop(run_id, None)

    successful = [r for r in seed_results if r.get("status") == "completed"]

    # decima_optimize returns "best_score"; it has never returned "final_score".
    # Keying on the absent name made every arm score 0, so max() silently
    # returned the FIRST arm instead of the best one.
    def _score(entry: Dict[str, Any]) -> float:
        val = entry.get("best_score")
        if val is None:
            val = entry.get("final_score")
        return float("-inf") if val is None else float(val)

    # Arms in one run may use different objectives (the caller builds a
    # seed x objective grid), and scores from different objectives are not on a
    # comparable scale. Withhold a scalar winner in that case rather than
    # crowning whichever objective happens to have the largest numeric range.
    objectives = {r.get("objective_mode") for r in successful}
    best_seed = None
    best_seed_per_objective = None
    ranking_note = None

    if successful and len(objectives) <= 1:
        best_seed = max(successful, key=_score)
    elif successful:
        best_seed_per_objective = {
            str(obj): max(
                (r for r in successful if r.get("objective_mode") == obj),
                key=_score,
            )
            for obj in objectives
        }
        ranking_note = (
            "No single best_seed: these arms used different objectives "
            f"({sorted(str(o) for o in objectives)}), whose scores are on "
            "different scales and must not be ranked against each other. "
            "See best_seed_per_objective for the winner within each objective."
        )

    payload: Dict[str, Any] = {
        "run_id": run_id,
        "n_seeds": n_seeds,
        "target_celltype": meta.get("target_celltype"),
        "csv_paths": csv_paths,
        "seeds": seed_results,
        "best_seed": best_seed,
    }
    if best_seed_per_objective is not None:
        payload["best_seed_per_objective"] = best_seed_per_objective
    if ranking_note is not None:
        payload["ranking_note"] = ranking_note

    return {"content": [{"type": "text", "text": json.dumps(
        payload, indent=2, default=str)}]}


# ---------------------------------------------------------------------------
# Multi-seed parallel optimization
# ---------------------------------------------------------------------------

@tool(
    "decima_optimize_seeds",
    enrich_description(
        "Run ISM optimization from multiple random seeds in parallel by submitting "
        "one SLURM GPU job per seed simultaneously. All seeds share the same target "
        "cell type and timepoint; each seed may override objective_mode. Seeds are "
        "ranked on best_score, but ONLY within one objective: if the arms use "
        "different objectives, best_seed is null and best_seed_per_objective "
        "carries the winner for each, because scores from different objectives "
        "are not comparable. Set a different numeric seed in each configuration "
        "for distinct random starts; omitted seeds retain the same default 42. "
        "An explicit start_sequence takes precedence over the numeric seed.",
        "decima_optimize_seeds",
        when_to_use=(
            "Use when you want to compare multiple seeds or need robustness evidence. "
            "Seeds run in parallel (not sequentially) — wall time equals the slowest seed. "
            "NON-BLOCKING: returns a run_id immediately. You MUST then call "
            "decima_optimize_seeds_wait(run_id) to block until the jobs finish — there is "
            "NO background-completion notification and NO way to be 'woken up'. If you end "
            "your turn (or 'arm a background waiter') without calling "
            "decima_optimize_seeds_wait, the run terminates and the ISM results are lost. "
            "Never fire-and-forget."
        ),
        prerequisites="Run decima_filter_tasks first to verify cell type exists",
    ),
    {
        "type": "object",
        "properties": {
            "target_celltype": {
                "type": "string",
                "description": "Target cell type (e.g., 'midbrain-hindbrain boundary')",
            },
            "seeds": {
                "type": "array",
                "description": (
                    "List of seed configurations. Each seed can override max_iterations "
                    "and provide a numeric seed or a start_sequence. Omitted numeric "
                    "seeds default to 42, so use distinct values for different random starts."
                ),
                "items": {
                    "type": "object",
                    "properties": {
                        "max_iterations": {
                            "type": "integer",
                            "description": "Optimization rounds for this seed (default: 100)",
                            "default": 100,
                        },
                        "start_sequence": {
                            "type": "string",
                            "description": "Starting sequence for this seed. Omit for random.",
                        },
                        "seed": {
                            "type": "integer",
                            "default": 42,
                            "description": "Seed for random initial DNA. Ignored when start_sequence is supplied.",
                        },
                        "output_csv": {
                            "type": "string",
                            "description": "Path to save this seed's optimization history CSV.",
                        },
                        "objective_mode": {
                            "type": "string",
                            "enum": [
                                "simple", "log_gap", "target_only",
                                "similarity_weighted", "min_gap",
                                "hybrid_weighted_ratio", "two_phase",
                            ],
                            "description": (
                                "Per-seed objective override. Omit to use the "
                                "top-level objective_mode. Set DIFFERENT objectives "
                                "across seeds that share a start_sequence to run a "
                                "same-seed objective sweep."
                            ),
                        },
                    },
                },
                "minItems": 1,
            },
            "timepoint": stage_schema_fields(
                _STAGE_SOFTMIN_DESC
                + " Every seed shares this stage or stage list.",
                multi_target_note=True,
            ),
            "ratio_epsilon": ratio_epsilon_schema_field(),
            "element_length": {
                "type": "integer",
                "description": "Sequence length for random seeds (default: 200)",
                "default": 200,
            },
            "objective_mode": {
                "type": "string",
                "enum": [
                    "simple", "log_gap", "target_only", "similarity_weighted",
                    "min_gap", "hybrid_weighted_ratio", "two_phase",
                ],
                "description": "Objective function shared across all seeds (default: log_gap)",
                "default": "log_gap",
            },
            "legacy_scaffold": {
                "type": "boolean", "default": False,
                "description": "Explicitly use element-at-anchor placement without minimal promoter. Does not change insertion site.",
            },
            "cargo_seq": {
                "type": "string",
                "description": 'Leave unset for the realistic minP + mNeonGreen + polyA scaffold. Non-default cargo (including empty string) or fp_name removes minP; scores differ from default runs. Use legacy_scaffold=true to acknowledge this. The EBFP default value remains a compatibility sentinel.',
            },
        },
        "required": ["target_celltype", "seeds"],
    },
)
async def decima_optimize_seeds_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    """Submit N parallel SLURM jobs and return csv_paths IMMEDIATELY (non-blocking).

    Jobs fire off as background asyncio tasks. The StreamingUI picks up
    csv_paths and starts live ISM viewers before any job finishes.
    Call decima_optimize_seeds_wait(run_id) to collect final scores.
    """
    target_celltype = args["target_celltype"]
    seeds = args["seeds"]
    if not isinstance(seeds, list) or not seeds:
        raise ValueError("seeds must contain at least one seed configuration")

    # Benchmark guardrail: cap the number of seeds (total ISM cost scales with
    # #seeds via GPU contention; in full_exec3 6 uncapped seeds timed out the
    # harness arm). AGENTICCRE_MAX_OPT_INITS empty/unset => no cap (production
    # default). Keep the first N (agent-ordered: warmstart picks come first).
    _kept = clamp_opt_inits(len(seeds))
    if _kept <= 0:
        raise ValueError("AGENTICCRE_MAX_OPT_INITS must allow at least one seed")
    if _kept < len(seeds):
        print(f"[AGENTICCRE_MAX_OPT_INITS] decima_optimize_seeds capping "
              f"{len(seeds)} -> {_kept} seeds")
        seeds = seeds[:_kept]

    # Stage resolution happens HERE, not in the wrapper, because this handler
    # also interpolates the stage into run_id and every seed's CSV name. A bad
    # stage must fail before N SLURM jobs are submitted against it, and the
    # resolved value must be the one the filenames record.
    #
    # The pre-fix line read `args.get("timepoint", "16hpf")`. On the configured
    # DanioCell checkpoint "16hpf" matches no `stage.group` row, so every seed
    # ran with zero target heads and zero background heads and reported no
    # error. `resolve_stage` returns the configured checkpoint's default when
    # the argument is absent, and refuses a stage outside its vocabulary.
    # THE GATE HAS TO BE REPEATED HERE. `decima_optimize` refuses an omitted
    # stage on a multi-target request, but this handler resolves the stage
    # ITSELF (three lines down it goes into run_id and every seed's CSV name)
    # and then passes the resolved value to every seed. Without the same
    # condition here the handler would substitute the one default bin and hand
    # each seed an EXPLICIT stage, which the wrapper accepts -- the refusal
    # would be bypassed by the layer above it, on the very path the batch runs
    # four starts per task through.
    #
    # A single cell type keeps the default, unchanged: one target at the
    # configured bin is a complete experiment and the resolved stage is echoed
    # back in the response.
    _seeds_multi_target = (
        isinstance(target_celltype, (list, tuple, set))
        and len({str(t) for t in target_celltype}) > 1
    )
    resolved_stage = resolve_stage(
        args.get("timepoint", STAGE_UNSET),
        require_explicit=_seeds_multi_target,
        requirement=(
            "target_celltype is a list of "
            f"{len({str(t) for t in target_celltype}) if _seeds_multi_target else 0}"
            " cell types and every seed in this run shares one stage set, so "
            "a default would narrow all of them at once."
        ),
    )

    # Resolved here rather than left to each seed's wrapper call, so every seed
    # in the run shares one epsilon and the run RECORDS which one. The MCP layer
    # does not inject a schema default into `args`, so an absent key has to be
    # filled in explicitly or the echoed value would be null while the wrapper
    # quietly used the package default.
    resolved_epsilon = float(args.get("ratio_epsilon", default_ratio_epsilon()))

    base_args: Dict[str, Any] = {
        "target_celltype": target_celltype,
        "timepoint": resolved_stage,
        "objective_mode": args.get("objective_mode", "log_gap"),
        "element_length": args.get("element_length", 200),
        "ratio_epsilon": resolved_epsilon,
    }
    if "legacy_scaffold" in args:
        base_args["legacy_scaffold"] = args["legacy_scaffold"]
    if "cargo_seq" in args:
        base_args["cargo_seq"] = args["cargo_seq"]
    if "softmin_beta" in args:
        base_args["softmin_beta"] = args["softmin_beta"]

    # target_celltype may be a list (multi-target). Build a filesystem-safe
    # slug for run_id and CSV names: str(list) would embed brackets, quotes and
    # spaces in every path.
    target_slug = _target_slug(target_celltype)

    # Include the unique run identity in every generated trajectory path.
    output_dir = os.environ.get("AGENTICCRE_SLURM_OUTPUT_DIR", ".")
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_id = f"{target_slug}_{timestamp}_{uuid.uuid4().hex}"

    seed_args_list: List[Dict[str, Any]] = []
    csv_paths: List[str] = []
    for i, seed in enumerate(seeds):
        seed_args = dict(base_args)
        seed_args["max_iterations"] = seed.get("max_iterations", 100)
        if "start_sequence" in seed:
            seed_args["start_sequence"] = seed["start_sequence"]
        if "seed" in seed:
            seed_args["seed"] = seed["seed"]
        # Per-seed objective override → enables a seed × objective grid.
        seed_obj = seed.get("objective_mode", base_args["objective_mode"])
        seed_args["objective_mode"] = seed_obj
        csv_path = seed.get(
            "output_csv",
            os.path.join(
                output_dir,
                f"seed_{i}_{seed_obj}_{run_id}_optimization.csv",
            ),
        )
        seed_args["output_csv"] = csv_path
        csv_paths.append(csv_path)
        seed_args_list.append(seed_args)

    # Validate the entire batch before starting any work. Resolve aliases such
    # as x/../trajectory.csv and symlinks, which refer to the same output file.
    normalized_paths = []
    for path in csv_paths:
        if not isinstance(path, str) or not path.strip():
            raise ValueError("Each seed output_csv must be a nonempty path string")
        normalized_paths.append(Path(path).resolve())
    if len(set(normalized_paths)) != len(normalized_paths):
        raise ValueError("Seed output_csv paths must be distinct within a batch")
    active_paths = {
        Path(path).resolve()
        for metadata in _pending_seed_meta.values()
        for path in metadata.get("csv_paths", [])
        if isinstance(path, str) and path
    }
    if active_paths.intersection(normalized_paths):
        raise ValueError("A seed output_csv path is already reserved by an uncollected run")

    # Fire off as background asyncio tasks — returns immediately
    tasks = [
        asyncio.create_task(execute_with_slurm("decima_optimize", seed_args))
        for seed_args in seed_args_list
    ]
    _pending_seed_tasks[run_id] = tasks
    _pending_seed_meta[run_id] = {
        "n_seeds": len(seeds),
        "target_celltype": target_celltype,
        # The RESOLVED stage, so the wait call and the report say which stage
        # was actually scored rather than which one was typed.
        "timepoint": resolved_stage,
        "ratio_epsilon": resolved_epsilon,
        "csv_paths": csv_paths,
        "seeds": seeds,
        "objectives": [seed_args["objective_mode"] for seed_args in seed_args_list],
    }

    return {"content": [{"type": "text", "text": json.dumps({
        "run_id": run_id,
        "status": "submitted",
        "n_seeds": len(seeds),
        "target_celltype": target_celltype,
        # Echoed so a report cannot claim a stage the run did not use.
        "timepoint": resolved_stage,
        "ratio_epsilon": resolved_epsilon,
        "csv_paths": csv_paths,
        "message": (
            f"Submitted {len(seeds)} parallel seeds. "
            "ISM viewer is now watching the CSV files. "
            f"Call decima_optimize_seeds_wait(run_id={run_id!r}) to collect final results."
        ),
    }, indent=2, default=str)}]}


# ---------------------------------------------------------------------------
# Similarity-weighted optimization
# ---------------------------------------------------------------------------

@tool(
    "similarity_optimize",
    enrich_description(
        "Optimize a DNA sequence for cell-type specificity using ISM with "
        "similarity-weighted loss. Weights off-target penalties by cell-type "
        "dissimilarity. Use similarity_power to control weighting strength",
        "similarity_optimize",
        when_to_use="Use when you want to preserve features of an existing sequence",
    ),
    {
        "type": "object",
        "properties": {
            "target_celltype": {
                "type": "string",
                "description": "Target cell type to optimize for",
            },
            "start_sequence": {
                "type": "string",
                "description": "Starting DNA sequence to optimize.",
            },
            "timepoint": stage_schema_fields(
                _STAGE_POOLED_DESC + _STAGE_POOLED_CSV_NOTE
            ),
            "similarity_power": {
                "type": "number",
                "description": "Power for similarity weighting (default: 2.0)",
                "default": 2.0,
            },
            "lambda_offtarget": {
                "type": "number",
                "description": "Off-target penalty weight (default: 1.0)",
                "default": 1.0,
            },
            "max_iterations": {
                "type": "integer",
                "description": "Maximum optimization rounds (default: 100)",
                "default": 100,
            },
            "element_length": {
                "type": "integer",
                "description": "Sequence length if generating random start (default: 200)",
                "default": 200,
            },
            "output_csv": {
                "type": "string",
                "description": "Path to save optimization history CSV.",
            },
        },
        "required": ["target_celltype"],
    },
)
async def similarity_optimize_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    result = await execute_with_slurm("similarity_optimize", _with_resolved_stage(args))
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


@tool(
    "get_similarity_weights",
    enrich_description(
        "Get similarity-based penalty weights for off-target cell types. "
        "Shows how each cell type would be weighted in the similarity-weighted loss",
        "get_similarity_weights",
        risk_tier="LOW",
    ),
    {
        "type": "object",
        "properties": {
            "target_celltype": {
                "type": "string",
                "description": "Target cell type",
            },
            "timepoint": stage_schema_fields(_STAGE_POOLED_DESC),
            "similarity_power": {
                "type": "number",
                "description": "Power for similarity weighting (default: 2.0)",
                "default": 2.0,
            },
        },
        "required": ["target_celltype"],
    },
)
async def get_similarity_weights_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_similarity()
    result = await execute_direct(mod.get_similarity_weights, **_with_resolved_stage(args))
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


# ---------------------------------------------------------------------------
# Multi-initialization optimization
# ---------------------------------------------------------------------------

@tool(
    "multi_init_optimize",
    enrich_description(
        "Run ISM optimization from multiple starting sequences in parallel. "
        "Useful for optimizing sequences from multiple DE gene promoters. "
        "Returns ranked candidates with optimization results",
        "multi_init_optimize",
        when_to_use="Use when you have multiple candidate starting sequences",
    ),
    {
        "type": "object",
        "properties": {
            "target_celltype": {
                "type": "string",
                "description": "Target cell type to optimize for",
            },
            "start_sequences": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "gene": {"type": "string"},
                        "sequence": {"type": "string"},
                    },
                    "required": ["gene", "sequence"],
                },
                "description": "List of {gene, sequence} starting points",
            },
            "timepoint": stage_schema_fields(
                _STAGE_POOLED_DESC + _STAGE_POOLED_CSV_NOTE
            ),
            "max_iterations": {
                "type": "integer",
                "description": "Maximum optimization rounds (default: 100)",
                "default": 100,
            },
            "use_similarity_weights": {
                "type": "boolean",
                "description": "Use similarity-weighted loss (default: True)",
                "default": True,
            },
            "similarity_power": {
                "type": "number",
                "description": "Power for similarity weighting (default: 2.0)",
                "default": 2.0,
            },
            "parallel": {
                "type": "boolean",
                "description": "Run optimizations in parallel (default: False)",
                "default": False,
            },
            "output_csv": {
                "type": "string",
                "description": "Path to save optimization history CSV.",
            },
        },
        "required": ["target_celltype", "start_sequences"],
    },
)
async def multi_init_optimize_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    result = await execute_with_slurm("multi_init_optimize", _with_resolved_stage(args))
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


@tool(
    "compare_candidates",
    enrich_description(
        "Compare top candidates from multi-initialization optimization. "
        "Shows a summary comparison of the best-performing sequences",
        "compare_candidates",
        risk_tier="LOW",
    ),
    {
        "type": "object",
        "properties": {
            "candidates": {
                "type": "array",
                "description": "List of candidate dicts from multi_init_optimize",
            },
            "top_k": {
                "type": "integer",
                "description": "Number of top candidates to compare (default: 5)",
                "default": 5,
            },
        },
        "required": ["candidates"],
    },
)
async def compare_candidates_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_multi_init()
    result = await execute_direct(mod.compare_candidates, **args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


@tool(
    "rank_candidates",
    enrich_description(
        "Rank optimization candidates by specificity score",
        "rank_candidates",
        risk_tier="LOW",
    ),
    {
        "type": "object",
        "properties": {
            "candidates": {
                "type": "array",
                "description": "List of candidate dicts from multi_init_optimize",
            },
        },
        "required": ["candidates"],
    },
)
async def rank_candidates_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_multi_init()
    result = await execute_direct(mod.rank_candidates, **args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


# ---------------------------------------------------------------------------
# gReLU optimization (human + mouse via Borzoi/ATAC-CATlas/MPRA-Gosai)
# ---------------------------------------------------------------------------

@tool(
    "grelu_optimize",
    enrich_description(
        "Optimize a DNA sequence for cell-type specificity using ISM directed "
        "evolution against a gReLU model. Supports Borzoi (human/mouse, 524kb), "
        "ATAC-CATlas (human, 204 cell types), and MPRA-Gosai (human, "
        "K562/HepG2/SKNSH — replaces CODA/Malinois). Default objective is difference "
        "(mean_on - max_off on native outputs; no logarithm). Trajectory CSV is compatible with the "
        "agenticCRE ISM viewer. For Borzoi, pre-wrap the element in AAVS1/Rosa26 "
        "flanks via the construct registry",
        "grelu_optimize",
        when_to_use="Use for human or mouse enhancer design",
        prerequisites="Run grelu_list_celltypes first to get exact celltype names",
    ),
    {
        "type": "object",
        "properties": {
            "target_celltype": {
                "type": ["string", "array"],
                "items": {"type": ["string", "integer"]},
                "description": (
                    "Target celltype(s). String substring queries match against "
                    "the model's tasks metadata; pass a list for multi-track targets."
                ),
            },
            "device": {
                "type": ["string", "integer"],
                "description": "gReLU only: cpu, cuda, cuda:N, or GPU index; omitted selects CUDA 0 when available, otherwise CPU.",
            },
            "organism": {
                "type": "string",
                "default": "human",
                "description": ORGANISM_ARG_DESCRIPTION,
            },
            "model": {
                "type": "string",
                "default": "mpra-gosai",
                "description": MODEL_ARG_DESCRIPTION,
            },
            "off_target_celltypes": {
                "type": "array",
                "items": {"type": ["string", "integer"]},
                "description": "Celltypes to minimize. Omit for 'all non-target tracks'.",
            },
            "start_sequence": {
                "type": "string",
                "description": "Seed DNA sequence. Random if omitted.",
            },
            "element_length": {
                "type": "integer",
                "default": 200,
            },
            "element_window": {
                "type": "array",
                "items": {"type": "integer"},
                "description": "Explicit [start, end] mutable positions.",
            },
            "max_iterations": {
                "type": "integer",
                "default": 100,
            },
            "objective": {
                "type": "string",
                "enum": ["difference", "fold_change", "log_gap"],
                "default": "difference",
                "description": "T - B on native outputs; legacy log_gap is a deprecated difference alias, not a logarithm.",
            },
            "seed": {
                "type": "integer",
                "description": "Torch seed for reproducibility.",
            },
            "output_csv": {
                "type": "string",
                "description": "Trajectory CSV path. Auto-named if omitted.",
            },
        },
        "required": ["target_celltype"],
    },
)
async def grelu_optimize_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    result = await execute_with_slurm("grelu_optimize", args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


# ---------------------------------------------------------------------------
# Ledidi tools (gradient-based editing)
# ---------------------------------------------------------------------------

def _ledidi_response(result: Dict[str, Any]) -> Dict[str, Any]:
    """Wrap a Ledidi result, marking a failed run as a TOOL ERROR.

    ``registry.handle_tool_call`` converts every exception into
    ``{"error": ...}``, and the MCP layer used to hand that dict back with no
    error flag. The SDK then recorded the call as ``success=True`` /
    ``is_error=False``, so a Ledidi run that produced nothing at all passed an
    audit that counted ``is_error``. Eight zero-edit calls across two runs went
    unnoticed that way.

    A zero-edit result is also flagged here, not only in ``ledidi_tools``, so
    the guard holds even if a caller passes ``allow_zero_edits``.
    """
    failed = bool(result.get("error"))
    if not failed and result.get("num_edits") == 0:
        failed = True
        result = dict(result)
        result["error"] = (
            "Ledidi returned the input sequence unchanged (num_edits=0). "
            "Treat this as a failed optimization, not a design."
        )
    payload = {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}
    if failed:
        payload["isError"] = True
    return payload


@tool(
    "ledidi_edit",
    enrich_description(
        "Edit a DNA sequence using gradient-based optimization (Ledidi). "
        "Uses Gumbel-Softmax to find minimal edits needed for cell-type specificity. "
        "Faster than ISM for targeted refinement of existing sequences",
        "ledidi_edit",
        when_to_use="Use to REFINE an existing sequence with targeted edits",
        prerequisites="Have an existing sequence to edit",
    ),
    {
        "type": "object",
        "properties": {
            "sequence": {
                "type": "string",
                "description": "DNA sequence to edit",
            },
            "target_celltype": {
                "type": "string",
                "description": "Target cell type for specificity",
            },
            "timepoint": stage_schema_fields(_STAGE_POOLED_DESC),
            "max_edits": {
                "type": "integer",
                "description": "Maximum number of edits allowed",
            },
            "max_iter": {
                "type": "integer",
                "description": "Maximum iterations (default: 500)",
                "default": 500,
            },
            "learning_rate": {
                "type": "number",
                "description": "Learning rate (default: 1.0)",
                "default": 1.0,
            },
            "tau": {
                "type": "number",
                "description": "Gumbel-Softmax temperature (default: 1.0)",
                "default": 1.0,
            },
            "l": {
                "type": "number",
                "description": (
                    "Per-edit penalty, in the units of the specificity objective "
                    "(default: 0.001). One base substitution buys about 1.6e-05 "
                    "on this oracle, so values near 0.1 forbid every edit."
                ),
                "default": 0.001,
            },
            "batch_size": {
                "type": "integer",
                "description": (
                    "Batch size for gradient estimation (default: 2). On the "
                    "524 kb context each sequence in the batch costs about 1 GB "
                    "of GPU memory: measured on an A100-40GB, batch_size=16 "
                    "raises torch.OutOfMemoryError trying to allocate 16 GiB "
                    "while batch_size=2 completes. A larger card raises the "
                    "threshold rather than removing it."
                ),
                "default": 2,
            },
            "output_csv": {
                "type": "string",
                "description": "Path to save editing history CSV.",
            },
        },
        "required": ["sequence", "target_celltype"],
    },
)
async def ledidi_edit_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    result = await execute_with_slurm("ledidi_edit", _with_resolved_stage(args))
    return _ledidi_response(result)


@tool(
    "ledidi_optimize",
    enrich_description(
        "Optimize a DNA sequence for cell-type specificity using Ledidi gradient "
        "descent. Faster than ISM for many edits. Can generate random starting "
        "sequences and run multiple restarts",
        "ledidi_optimize",
        when_to_use="Use for de novo design when speed matters more than ISM precision",
    ),
    {
        "type": "object",
        "properties": {
            "target_celltype": {
                "type": "string",
                "description": "Target cell type for specificity",
            },
            "start_sequence": {
                "type": "string",
                "description": "Starting DNA sequence. If not provided, generates random.",
            },
            "timepoint": stage_schema_fields(
                _STAGE_POOLED_DESC + _STAGE_POOLED_CSV_NOTE
            ),
            "element_length": {
                "type": "integer",
                "description": "Editable interval length for an imported reporter. Random starts default to 200 bp.",
            },
            "objective_mode": {
                "type": "string",
                "enum": list(CASSETTE_LEDIDI_SCORES),
                "description": "Imported reporters use the approved Ledidi objective. log_gap uses epsilon 0.1.",
            },
            "ratio_epsilon": {
                "type": "number",
                "enum": [LOG_GAP_EPSILON],
                "description": "Optional confirmation of the fixed epsilon for an imported reporter's log_gap.",
            },
            "max_iter": {
                "type": "integer",
                "description": "Maximum iterations (default: 500)",
                "default": 500,
            },
            "l": {
                "type": "number",
                "description": (
                    "Per-edit penalty, in the units of the specificity objective "
                    "(default: 0.001). Values near 0.1 forbid every edit."
                ),
                "default": 0.001,
            },
            "n_restarts": {
                "type": "integer",
                "description": "Number of random restarts (default: 1)",
                "default": 1,
            },
            "output_csv": {
                "type": "string",
                "description": "Path to save optimization history CSV.",
            },
        },
        "required": ["target_celltype"],
    },
)
async def ledidi_optimize_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    result = await execute_with_slurm("ledidi_optimize", _with_resolved_stage(args))
    return _ledidi_response(result)


@tool(
    "ledidi_compare_to_ism",
    enrich_description(
        "Compare Ledidi gradient-based editing to ISM greedy optimization. "
        "Runs both methods on the same starting sequence and compares results",
        "ledidi_compare_to_ism",
        risk_tier="HIGH",
        when_to_use="Use to benchmark Ledidi vs ISM for a specific target",
    ),
    {
        "type": "object",
        "properties": {
            "sequence": {
                "type": "string",
                "description": "DNA sequence to test both methods on",
            },
            "target_celltype": {
                "type": "string",
                "description": "Target cell type",
            },
            "timepoint": stage_schema_fields(_STAGE_POOLED_DESC),
            "max_iter_ledidi": {
                "type": "integer",
                "description": "Max iterations for Ledidi (default: 200)",
                "default": 200,
            },
            "max_iterations_ism": {
                "type": "integer",
                "description": "Max iterations for ISM (default: 50)",
                "default": 50,
            },
        },
        "required": ["sequence", "target_celltype"],
    },
)
async def ledidi_compare_to_ism_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    result = await execute_with_slurm("ledidi_compare_to_ism", _with_resolved_stage(args))
    return _ledidi_response(result)


# ---------------------------------------------------------------------------
# Role-agnostic dispatcher (D-1: optimize_sequence)
# ---------------------------------------------------------------------------
#
# Thin dispatcher over Decima (zebrafish) and gReLU (human/mouse). The
# ``model`` arg picks the underlying optimizer. Reuses the existing
# implementation functions through the SLURM execution layer.


# A dispatcher name routes to gReLU when it carries the ``grelu-`` prefix;
# `grelu_name_from_dispatcher` strips it. The built-in names 'grelu-borzoi',
# 'grelu-catlas' and 'grelu-mpra-gosai' follow that rule, and so does a
# checkpoint registered in configs/custom_models.yaml. There is deliberately no
# second table of model names here: GReLUTools rejects a name that neither
# registry holds, so the registries stay the one place that decides.


# The keys that only one backend takes live in agenticcre.mcp.dispatch_args,
# which this dispatcher shares with the prediction dispatchers.


@tool(
    "optimize_sequence",
    enrich_description(
        "Optimize a DNA sequence for cell-type specificity. Dispatches "
        "to Decima for zebrafish (``model='decima'``/``'daniodecima'``) "
        "or to gReLU for human/mouse (``model='grelu-borzoi' | "
        "'grelu-catlas' | 'grelu-mpra-gosai'``). Defaults: Decima log_gap "
        "(logarithmic ratio); gReLU difference (native-output T - B)",
        "optimize_sequence",
        when_to_use=(
            "Use as the default optimizer; pick the right model via the "
            "model= kwarg. Run ``filter_celltypes`` / ``list_celltypes`` "
            "first to verify the celltype name."
        ),
    ),
    {
        "type": "object",
        "properties": {
            "target_celltype": {
                "type": ["string", "array"],
                "items": {"type": ["string", "integer"]},
                "description": (
                    "Target celltype name, or a LIST for a multi-target "
                    "design. Decima: exact names; a list triggers a soft-min "
                    "over per-target gaps with all targets excluded from the "
                    "background (log_gap/simple/target_only only). gReLU: a "
                    "list of track indices or substring queries."
                ),
            },
            "softmin_beta": {
                "type": "number",
                "description": (
                    "Decima multi-target only: soft-min sharpness over "
                    "per-target gaps. Ignored for a single target. Default 4.0."
                ),
                "default": 4.0,
            },
            "model": {
                "type": "string",
                "default": "decima",
                "description": (
                    "Which oracle to call. ``decima``/``daniodecima`` -> "
                    "Decima (zebrafish). "
                    + DISPATCHER_MODEL_DESCRIPTION
                ),
            },
            "objective": {
                "type": "string",
                "enum": [
                    "simple", "log_gap", "target_only", "similarity_weighted",
                    "min_gap", "hybrid_ratio", "hybrid_weighted_ratio",
                    "two_phase", "bent_min_gap", "bent_mean_gap",
                    "bent_offtarget_gap", "fold_change", "difference",
                ],
                "description": (
                    "Optimization objective. Accepted values depend on the "
                    "underlying tool: Decima accepts every value above except "
                    "fold_change and difference; gReLU accepts difference (default), "
                    "fold_change (native-scale division), and deprecated log_gap "
                    "(alias for difference; no logarithm). Omitted objective uses "
                    "the backend default: log_gap for Decima, difference for gReLU. "
                    "Decima raises on an unrecognised value rather than "
                    "silently scoring as 'simple'."
                ),
            },
            "max_iterations": {
                "type": "integer",
                "default": 100,
            },
            "start_sequence": {
                "type": "string",
                "description": "Seed DNA sequence. Random if omitted.",
            },
            "element_length": {
                "type": "integer",
                "default": 200,
            },
            "timepoint": stage_schema_fields(
                "Decima only: " + _STAGE_SOFTMIN_DESC,
                multi_target_note=True,
            ),
            "ratio_epsilon": ratio_epsilon_schema_field(),
            "device": {
                "type": ["string", "integer"],
                "description": "gReLU only: cpu, cuda, cuda:N, or GPU index; omitted selects CUDA 0 when available, otherwise CPU.",
            },
            "organism": {
                "type": "string",
                "default": "human",
                "description": "gReLU only. " + ORGANISM_ARG_DESCRIPTION,
            },
            "off_target_celltypes": {
                "type": "array",
                "items": {"type": ["string", "integer"]},
                "description": "gReLU only: explicit off-target tracks.",
            },
            "legacy_scaffold": {
                "type": "boolean", "default": False,
                "description": "Explicitly use element-at-anchor placement without minimal promoter. Does not change insertion site.",
            },
            "cargo_seq": {
                "type": "string",
                "description": 'Leave unset for the realistic minP + mNeonGreen + polyA scaffold. Non-default cargo (including empty string) or fp_name removes minP; scores differ from default runs. Use legacy_scaffold=true to acknowledge this. The EBFP default value remains a compatibility sentinel.',
            },
            "output_csv": {
                "type": "string",
                "description": "Path to save trajectory CSV. Auto-named if omitted.",
            },
            "seed": {
                "type": "integer",
                "description": "Decima: random initial DNA seed (default: 42), ignored with start_sequence; does not seed model execution. gReLU: torch seed for reproducibility.",
            },
        },
        "required": ["target_celltype"],
    },
)
async def optimize_sequence_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    """Dispatch optimize_sequence to decima_optimize or grelu_optimize."""
    model = args.get("model", "decima")
    payload = {k: v for k, v in args.items() if k != "model"}

    # Report backend-specific arguments that were dropped. Numeric seed is
    # shared: Decima uses it to select random initial DNA.
    dropped = drop_other_backend_args(model, payload, OPTIMIZATION_KEYS)

    if model in ("decima", "daniodecima"):
        # decima_optimize uses ``objective_mode``; rename ``objective`` ->
        # ``objective_mode`` if the caller used the dispatcher kwarg.
        if "objective" in payload and "objective_mode" not in payload:
            payload["objective_mode"] = payload.pop("objective")
        # No stage injection here either: see decima_optimize_mcp above.
        result = await execute_with_slurm("decima_optimize", payload)
    elif grelu_name_from_dispatcher(model):
        payload["model"] = grelu_name_from_dispatcher(model)
        result = await execute_with_slurm("grelu_optimize", payload)
    else:
        raise ValueError(
            f"Unknown model={model!r}. Choices: 'decima', 'daniodecima', or "
            f"'grelu-<name>' for a gReLU model. Call list_models for every "
            f"registered gReLU name."
        )

    result = report_ignored_args(result, dropped, model)

    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


# ---------------------------------------------------------------------------
# Server factory
# ---------------------------------------------------------------------------

def create_optimization_server():
    """Create the optimization MCP server.

    Tools (13): 8 Decima (zebrafish) + similarity/ledidi + 1 gReLU
    (human/mouse) + 1 D-1 dispatcher (optimize_sequence) = 13 total.
    CODA/Malinois is deprecated — use grelu_optimize(model='mpra-gosai')
    or optimize_sequence(model='grelu-mpra-gosai') instead.
    """
    return create_sdk_mcp_server(
        "optimization",
        version="1.0.0",
        tools=[
            decima_optimize_mcp,
            decima_optimize_seeds_mcp,
            decima_optimize_seeds_wait_mcp,
            similarity_optimize_mcp,
            get_similarity_weights_mcp,
            multi_init_optimize_mcp,
            compare_candidates_mcp,
            rank_candidates_mcp,
            grelu_optimize_mcp,
            ledidi_edit_mcp,
            ledidi_optimize_mcp,
            ledidi_compare_to_ism_mcp,
            optimize_sequence_mcp,
        ],
    )
