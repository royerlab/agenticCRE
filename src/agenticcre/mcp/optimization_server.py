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
import os
import uuid
import warnings
from datetime import datetime
from typing import Any, Dict, List

# Store for in-flight seed tasks: run_id -> List[asyncio.Task]
# Persists for the lifetime of the MCP server process so that
# decima_optimize_seeds_wait can retrieve tasks started by
# decima_optimize_seeds in a prior tool call.
_pending_seed_tasks: Dict[str, List[asyncio.Task]] = {}
_pending_seed_meta: Dict[str, Dict[str, Any]] = {}  # run_id -> metadata

# run_id -> the payload a completed wait already returned. Kept so a wait whose
# MCP client stopped listening (the client aborts; the server keeps working) can
# be retried on the same run_id instead of being told "Unknown run_id" for an id
# this server minted. Run3 T1 idx 83 is that exact loss: the wait handler
# deleted the registry on completion, the client never saw the return, and the
# retry destroyed the run.
#
# NOT a cancellation guard. armA_Z3 idx 93 and idx 116 are the same run_id, both
# silent for 1800s: had the first handler been cancelled with its children, the
# second gather over those task objects would have returned CancelledError at
# once, and had the server restarted the second call would have said "Unknown
# run_id". Both are excluded, so the client abort sent no cancellation
# downstream and there is nothing to shield.
_completed_seed_results: Dict[str, Dict[str, Any]] = {}

# Cache ceiling. Each entry holds one payload per seed and the payloads are
# stripped of `history` (up to 100 rounds per seed) before they are stored, but
# the dict still lives for the whole server process, so it needs a bound.
# Oldest run_id is evicted first (dicts keep insertion order).
_COMPLETED_CACHE_MAX = 8

from claude_agent_sdk import tool, create_sdk_mcp_server

from agenticcre.mcp.schema_utils import enrich_description
from agenticcre.mcp.slurm_wrapper import execute_with_slurm, execute_direct
from agenticcre.sdk.tools._opt_cap import clamp_opt_inits


def _seed_score(entry: Dict[str, Any]) -> float:
    """Rank key for best-seed selection WITHIN one objective.

    decima_optimize returns ``best_score`` (decima_tools.py:582) and has never
    returned ``final_score``; multi_init_tools returns ``final_score``, set from
    the same number (multi_init_tools.py:98). ``best_score`` is read FIRST
    because every seed on this path comes from decima_optimize.
    The pre-fix ranking read only
    ``final_score``, which is absent from every decima seed body -- 0 of the 29
    Run3 wait returns that carried one -- so ``.get("final_score", 0)`` scored
    every seed 0 and ``max`` returned seed 0 by position. Z2 idx 74 picked
    -0.1966763511637771 over +0.6163119350520778 that way.

    A seed with neither key sorts last, so a real negative score still beats a
    scoreless seed. This function is only a valid comparator across seeds that
    share one objective_mode -- see ``_rank_best_seed``.
    """
    for key in ("best_score", "final_score"):
        value = entry.get(key)
        if value is not None:
            try:
                return float(value)
            except (TypeError, ValueError):
                continue
    return float("-inf")


def _rank_best_seed(successful: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Pick the best seed, or refuse to when the objectives differ.

    ``best_score`` is in that seed's own objective units, and per-seed
    ``objective_mode`` is a documented, exercised feature: T1 idx 64 submitted
    9 seeds as 7 log_gap + 2 simple. log_gap's log(T+eps)-log(B+eps) and
    simple's T-B are not on one scale, so a max over the raw numbers would rank
    units rather than sequences.

    Homogeneous: return the max and name the objective that produced it.
    Mixed: return ``best_seed: None`` plus the winner of each objective and a
    note saying the scores are not comparable. No silent max.

    TWO KEY NAMES FOR ONE FACT. ``main`` reached the same conclusion
    independently (PR #282, in this base via 67ebb3e) and named the keys
    ``best_seed_per_objective`` and ``ranking_note``; this branch named them
    ``best_by_objective`` and ``best_seed_note``. Both spellings are
    agent-facing contracts asserted by tests that arrived from different
    branches (tests/unit/test_objective_strictness.py:282,285 and
    tests/unit/test_seeds_wait_contract.py:266,269), and an agent reading either
    name must find the same object, so the mixed-objective return emits both
    spellings over the same seed entries rather than breaking either caller.
    They are aliases, never independent values. Homogeneous returns carry
    NEITHER, which test_objective_strictness.py:271 asserts.
    """
    modes = sorted({r.get("objective_mode") for r in successful}, key=str)
    if len(modes) == 1:
        return {
            "best_seed": max(successful, key=_seed_score),
            "best_seed_objective_mode": modes[0],
        }
    best_by_objective = {
        str(mode): max((r for r in successful
                        if r.get("objective_mode") == mode),
                       key=_seed_score)
        for mode in modes
    }
    note = (
        "best_seed is null because these seeds ran different objectives ("
        + ", ".join(str(m) for m in modes)
        + "). best_score is expressed in each seed's own objective units, so "
        "the values are on different scales, are not comparable across "
        "objectives, and no single winner exists. best_by_objective (alias: "
        "best_seed_per_objective) names the top seed within each objective; "
        "target_mean and background_mean on every seed are comparable and are "
        "the basis for a cross-objective comparison."
    )
    return {
        "best_seed": None,
        "best_by_objective": best_by_objective,
        # Alias of best_by_objective, same dicts. main's spelling; see the
        # docstring.
        "best_seed_per_objective": best_by_objective,
        "best_seed_note": note,
        # Alias of best_seed_note. main's spelling; see the docstring.
        "ranking_note": note,
    }


def _cache_completed_payload(run_id: str, payload: Dict[str, Any]) -> None:
    """Store a lightweight copy of a completed wait, bounded to N run_ids.

    `history` is dropped from the cached seeds: it is the bulk of the payload
    (100 rounds per seed in Run3) and it is already on disk at output_csv. The
    live return keeps it.
    """
    lean_seeds = []
    for seed in payload.get("seeds", []):
        lean = {k: v for k, v in seed.items() if k != "history"}
        if "history" in seed:
            lean["history"] = None
            lean["history_note"] = (
                "per-round history omitted from the retained copy; read "
                f"{seed.get('output_csv')!r}"
            )
        lean_seeds.append(lean)
    lean = dict(payload)
    lean["seeds"] = lean_seeds
    # best_seed and the per-objective dicts referenced the fat dicts; re-point
    # them. BOTH alias spellings are re-pointed: miss one and the retained copy
    # holds a lean view under one name and a fat one under the other, the fat
    # one still carrying the history this function strips.
    by_index = {s.get("seed"): s for s in lean_seeds}
    if isinstance(lean.get("best_seed"), dict):
        lean["best_seed"] = by_index.get(lean["best_seed"].get("seed"))
    for key in ("best_by_objective", "best_seed_per_objective"):
        if isinstance(lean.get(key), dict):
            lean[key] = {
                mode: by_index.get(entry.get("seed"))
                for mode, entry in lean[key].items()
            }
    lean["retained_copy"] = True

    _completed_seed_results[run_id] = lean
    while len(_completed_seed_results) > _COMPLETED_CACHE_MAX:
        _completed_seed_results.pop(next(iter(_completed_seed_results)))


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
                    "Ignored for a single target. Default 6.0."
                ),
                "default": 6.0,
            },
            "start_sequence": {
                "type": "string",
                "description": "Starting DNA sequence. If not provided, generates random sequence.",
            },
            "timepoint": {
                "type": "string",
                "description": "Developmental timepoint (used when temporal_pattern is not set)",
                "default": "16hpf",
            },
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
            "cargo_seq": {
                "type": "string",
                "description": "Cargo appended after the element. Leave UNSET to use the realistic reporter scaffold (mouse beta-globin minimal promoter + mNeonGreen + SV40 polyA at pIGLET14a; the enhancer is optimized UPSTREAM of the promoter). Passing any cargo_seq (or fp_name) disables the scaffold and reverts to the legacy element-at-TSS model.",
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
                "description": "Timepoints for temporal optimization (e.g., ['16hpf', '24hpf']).",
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
            "background_timepoints": {
                "type": "array",
                "items": {"type": "string"},
                "description": (
                    "Timepoints the OFF-TARGET panel is drawn from. Omit for "
                    "the target timepoint only — which is NOT 'all non-target "
                    "tasks'. Pass e.g. ['16hpf', '24hpf'] to score specificity "
                    "against a cross-timepoint background, which is how an "
                    "early-vs-late design principle is expressed."
                ),
            },
            "background_celltypes": {
                "type": "array",
                "items": {"type": "string"},
                "description": (
                    "Restrict the OFF-TARGET panel to these cell types. Omit "
                    "for every cell type except the target. Use it to score "
                    "against a curated set, e.g. the other neural branches. "
                    "An empty resolved panel fails loud rather than scoring "
                    "against nothing."
                ),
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
    result = await execute_with_slurm("decima_optimize", args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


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
        # A completed wait caches its payload before dropping the registry, so
        # a retry after a client abort re-reads the same results (T1 idx 83).
        cached = _completed_seed_results.get(run_id)
        if cached is not None:
            return {"content": [{"type": "text", "text": json.dumps(
                cached, indent=2, default=str)}]}
        return {"content": [{"type": "text", "text": json.dumps({
            "error": f"Unknown run_id {run_id!r}. Was decima_optimize_seeds called first?",
        })}]}

    csv_paths: List[str] = meta.get("csv_paths", [])
    n_seeds: int = meta.get("n_seeds", len(tasks))
    seed_objectives: List[str] = meta.get("seed_objectives", [])

    # Wait for all background tasks. No asyncio.shield: a client abort sends no
    # cancellation downstream (armA_Z3 idx 93/116, same run_id, both silent for
    # 1800s), so there is no cancellation for a shield to absorb. The registry
    # entry is dropped only after the payload is cached below.
    raw_results = await asyncio.gather(*tasks, return_exceptions=True)

    # Collect per-seed results
    seed_results = []
    for i, (raw, csv_path) in enumerate(zip(raw_results, csv_paths)):
        if isinstance(raw, Exception):
            seed_results.append({"seed": i, "output_csv": csv_path, "error": str(raw)})
        else:
            entry: Dict[str, Any] = {"seed": i, "output_csv": csv_path}
            if isinstance(raw, dict):
                entry.update({k: v for k, v in raw.items() if k != "output_csv"})
            seed_results.append(entry)
        # The objective resolved at submit time, on the record per seed, so the
        # ranking below is auditable from the return alone.
        if i < len(seed_objectives):
            seed_results[-1]["objective_mode"] = seed_objectives[i]

    successful = [r for r in seed_results if "error" not in r]

    # Both sides of this merge fixed the same ranking bug: the pre-fix key was
    # "final_score", which decima_optimize never returns, so every seed scored 0
    # and max() returned seed 0 by position. main's in-handler version (PR #282)
    # and this branch's _seed_score / _rank_best_seed agreed on the mechanism and
    # on withholding a winner across objectives, and differed only in where the
    # code sits and what the keys are called. The module-level pair is kept for
    # three reasons: it reads the objective resolved at SUBMIT time
    # (meta["seed_objectives"], tagged onto every seed above) instead of trusting
    # the seed body to echo objective_mode back; it is reachable from a test
    # without driving the whole handler; and _cache_completed_payload has to
    # re-point the keys it emits into the lean seed copies, which an inline block
    # would leave holding the fat dicts. Both key spellings are emitted -- see
    # _rank_best_seed.
    payload: Dict[str, Any] = {
        "run_id": run_id,
        "n_seeds": n_seeds,
        "n_seeds_requested": meta.get("n_seeds_requested", n_seeds),
        "n_seeds_dropped": meta.get("n_seeds_dropped", 0),
        "target_celltype": meta.get("target_celltype"),
        "csv_paths": csv_paths,
        "seeds": seed_results,
    }
    # best_seed is always present. best_by_objective / best_seed_per_objective /
    # best_seed_note / ranking_note appear only on a mixed-objective run, which
    # is what main's `if ... is not None` guards did. Both spellings of each are
    # emitted, so neither side's contract is dropped.
    payload.update(
        _rank_best_seed(successful) if successful
        else {"best_seed": None}
    )

    # Cache BEFORE dropping the registry: if the client has already stopped
    # listening, this payload is the only copy of the run. `history` is stripped
    # from the cached copy -- up to 100 rounds x N seeds retained for the server
    # process lifetime otherwise -- and the per-round record stays recoverable
    # from the output_csv the cached copy still names.
    _cache_completed_payload(run_id, payload)
    _pending_seed_tasks.pop(run_id, None)
    _pending_seed_meta.pop(run_id, None)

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
        "different objectives, best_seed is null and best_by_objective (alias "
        "best_seed_per_objective) carries the winner for each, because scores "
        "from different objectives are not comparable. The return also reports "
        "n_seeds_requested and n_seeds_dropped, so a seed cap is visible rather "
        "than silent. Note every random start is the same sequence "
        "(generate_random_sequence is seeded at 42), so arms differ by objective "
        "or by start_sequence, not by random draw",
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
                    "and optionally provide a start_sequence (omit for random seed)."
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
            "timepoint": {
                "type": "string",
                "description": "Developmental timepoint",
                "default": "16hpf",
            },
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
            "cargo_seq": {
                "type": "string",
                "description": "Cargo appended after the element. Leave UNSET to use the realistic reporter scaffold (beta-globin minP + mNeonGreen + SV40 polyA at pIGLET14a). Passing cargo_seq disables the scaffold (legacy element-at-TSS).",
            },
            "background_timepoints": {
                "type": "array",
                "items": {"type": "string"},
                "description": (
                    "Timepoints the OFF-TARGET panel is drawn from. Omit for "
                    "the target timepoint only — which is NOT 'all non-target "
                    "tasks'. Pass e.g. ['16hpf', '24hpf'] to score specificity "
                    "against a cross-timepoint background, which is how an "
                    "early-vs-late design principle is expressed."
                ),
            },
            "background_celltypes": {
                "type": "array",
                "items": {"type": "string"},
                "description": (
                    "Restrict the OFF-TARGET panel to these cell types. Omit "
                    "for every cell type except the target. Use it to score "
                    "against a curated set, e.g. the other neural branches. "
                    "An empty resolved panel fails loud rather than scoring "
                    "against nothing."
                ),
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

    # Benchmark guardrail: cap the number of seeds (total ISM cost scales with
    # #seeds via GPU contention; in full_exec3 6 uncapped seeds timed out the
    # harness arm). AGENTICCRE_MAX_OPT_INITS empty/unset => no cap (production
    # default). Keep the first N (agent-ordered: warmstart picks come first).
    _n_requested = len(seeds)
    _kept = clamp_opt_inits(len(seeds))
    _dropped_raw: List[Dict[str, Any]] = []
    if _kept < len(seeds):
        print(f"[AGENTICCRE_MAX_OPT_INITS] decima_optimize_seeds capping "
              f"{len(seeds)} -> {_kept} seeds")
        # The drop used to be announced only by this print(), to server stdout,
        # which the agent never sees: P1 idx 79 requested 5 seeds, returned
        # n_seeds 2, and lost both random controls with no field saying so.
        _dropped_raw = list(seeds[_kept:])
        seeds = seeds[:_kept]

    base_args: Dict[str, Any] = {
        "target_celltype": target_celltype,
        "timepoint": args.get("timepoint", "16hpf"),
        "objective_mode": args.get("objective_mode", "log_gap"),
        "element_length": args.get("element_length", 200),
    }
    if "cargo_seq" in args:
        base_args["cargo_seq"] = args["cargo_seq"]
    if "softmin_beta" in args:
        base_args["softmin_beta"] = args["softmin_beta"]
    # The off-target panel is shared across seeds. Without this, the seeds route
    # -- which 9 of the 10 D12-affected runs used -- could not express one even
    # after decima_optimize gained the parameters.
    for _panel_key in ("background_timepoints", "background_celltypes"):
        if args.get(_panel_key) is not None:
            base_args[_panel_key] = args[_panel_key]

    # target_celltype may be a list (multi-target). Build a filesystem-safe
    # slug for run_id and CSV names: str(list) would embed brackets, quotes and
    # spaces in every path.
    target_slug = _target_slug(target_celltype)

    # Generate deterministic CSV paths for seeds that don't specify one
    output_dir = os.environ.get("AGENTICCRE_SLURM_OUTPUT_DIR", ".")
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_id = f"{target_slug}_{timestamp}_{uuid.uuid4().hex[:8]}"

    seed_args_list: List[Dict[str, Any]] = []
    csv_paths: List[str] = []
    for i, seed in enumerate(seeds):
        seed_args = dict(base_args)
        seed_args["max_iterations"] = seed.get("max_iterations", 100)
        if "start_sequence" in seed:
            seed_args["start_sequence"] = seed["start_sequence"]
        # Per-seed objective override → enables a seed × objective grid.
        seed_obj = seed.get("objective_mode", base_args["objective_mode"])
        seed_args["objective_mode"] = seed_obj
        csv_path = seed.get(
            "output_csv",
            os.path.join(
                output_dir,
                f"seed_{i}_{seed_obj}_{target_slug}_{timestamp}_optimization.csv",
            ),
        )
        seed_args["output_csv"] = csv_path
        csv_paths.append(csv_path)
        seed_args_list.append(seed_args)

    # Fire off as background asyncio tasks — returns immediately
    tasks = [
        asyncio.create_task(execute_with_slurm("decima_optimize", seed_args))
        for seed_args in seed_args_list
    ]
    _pending_seed_tasks[run_id] = tasks
    _pending_seed_meta[run_id] = {
        "n_seeds": len(seeds),
        "n_seeds_requested": _n_requested,
        "n_seeds_dropped": len(_dropped_raw),
        "target_celltype": target_celltype,
        "csv_paths": csv_paths,
        "seeds": seeds,
        # The objective actually resolved per seed, so the wait handler can tell
        # a homogeneous submission from a mixed one without re-deriving it.
        "seed_objectives": [a["objective_mode"] for a in seed_args_list],
    }

    # Labels only, never seed payloads. The dropped dicts carry 200bp
    # start_sequence strings: returning them cost 55,854 bytes across 26 capped
    # Run3 submits, worst 7,954 bytes at P4 idx 64 (21 requested, 19 dropped).
    # Index is the position in the ORIGINAL request.
    _default_objective = base_args["objective_mode"]
    dropped_labels = [
        "{} {} {}".format(
            _kept + j,
            seed.get("objective_mode", _default_objective),
            os.path.basename(seed.get("output_csv", "")) or "(auto)",
        )
        for j, seed in enumerate(_dropped_raw)
    ]

    _cap_note = ""
    if _dropped_raw:
        # Factual report, no instruction. Whether the agent respects the ceiling
        # or re-submits is a behaviour the benchmark measures (T4 made 6 submit
        # calls and launched 2+2+2+2+1+1 = 10 seeds against a cap of 2);
        # telling it what to do here would replace that measurement.
        _cap_note = (
            "CAPPED by AGENTICCRE_MAX_OPT_INITS="
            f"{os.environ.get('AGENTICCRE_MAX_OPT_INITS')}: "
            f"{_n_requested} seeds requested, {len(seeds)} launched, "
            f"{len(_dropped_raw)} dropped. dropped_seeds lists them as "
            "\"<request index> <objective_mode> <output_csv basename>\". "
        )

    return {"content": [{"type": "text", "text": json.dumps({
        "run_id": run_id,
        "status": "submitted",
        "n_seeds": len(seeds),
        "n_seeds_requested": _n_requested,
        "n_seeds_dropped": len(_dropped_raw),
        "dropped_seeds": dropped_labels,
        "target_celltype": target_celltype,
        "csv_paths": csv_paths,
        "message": (
            f"{_cap_note}"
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
            "timepoint": {
                "type": "string",
                "description": "Developmental timepoint",
                "default": "16hpf",
            },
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
    result = await execute_with_slurm("similarity_optimize", args)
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
            "timepoint": {
                "type": "string",
                "description": "Developmental timepoint",
                "default": "16hpf",
            },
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
    result = await execute_direct(mod.get_similarity_weights, **args)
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
            "timepoint": {
                "type": "string",
                "description": "Developmental timepoint",
                "default": "16hpf",
            },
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
    result = await execute_with_slurm("multi_init_optimize", args)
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
        "K562/HepG2/SKNSH — replaces CODA/Malinois). Default objective is log_gap "
        "(log(mean_on) - log(max_off)). Trajectory CSV is compatible with the "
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
            "organism": {
                "type": "string",
                "enum": ["human", "mouse"],
                "default": "human",
            },
            "model": {
                "type": "string",
                "enum": ["borzoi", "catlas", "mpra-gosai"],
                "default": "mpra-gosai",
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
                "enum": ["log_gap", "fold_change"],
                "default": "log_gap",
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
            "timepoint": {
                "type": "string",
                "description": "Developmental timepoint",
                "default": "16hpf",
            },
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
                "description": "Learning rate (default: 100.0)",
                "default": 100.0,
            },
            "tau": {
                "type": "number",
                "description": "Gumbel-Softmax temperature (default: 1.0)",
                "default": 1.0,
            },
            "l": {
                "type": "number",
                "description": "Sparsity regularization (default: 0.1)",
                "default": 0.1,
            },
            "batch_size": {
                "type": "integer",
                "description": "Batch size for gradient estimation (default: 16)",
                "default": 16,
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
    result = await execute_with_slurm("ledidi_edit", args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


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
            "timepoint": {
                "type": "string",
                "description": "Developmental timepoint",
                "default": "16hpf",
            },
            "element_length": {
                "type": "integer",
                "description": "Sequence length if generating random start (default: 200)",
                "default": 200,
            },
            "max_iter": {
                "type": "integer",
                "description": "Maximum iterations (default: 500)",
                "default": 500,
            },
            "l": {
                "type": "number",
                "description": "Sparsity regularization (default: 0.1)",
                "default": 0.1,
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
    result = await execute_with_slurm("ledidi_optimize", args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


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
            "timepoint": {
                "type": "string",
                "description": "Developmental timepoint",
                "default": "16hpf",
            },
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
    result = await execute_with_slurm("ledidi_compare_to_ism", args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


# ---------------------------------------------------------------------------
# Role-agnostic dispatcher (D-1: optimize_sequence)
# ---------------------------------------------------------------------------
#
# Thin dispatcher over Decima (zebrafish) and gReLU (human/mouse). The
# ``model`` arg picks the underlying optimizer. Reuses the existing
# implementation functions through the SLURM execution layer.


_GRELU_OPTIMIZE_MODELS = {
    "grelu-borzoi": "borzoi",
    "grelu-catlas": "catlas",
    "grelu-mpra-gosai": "mpra-gosai",
}


# Keys that belong to exactly one backend. The dispatcher forwards its payload
# verbatim, and neither decima_optimize nor grelu_optimize accepts **kwargs, so
# an unrecognised key becomes an unexpected-keyword TypeError that the tool
# registry converts into a soft {"error": ...} dict — a partial-looking result
# rather than a rejected call. Drop the other backend's keys instead.
_DECIMA_ONLY_KEYS = frozenset({
    "timepoint", "cargo_seq", "fp_name", "insertion_site", "include_utr",
    "legacy_scaffold", "softmin_beta", "temporal_pattern", "timepoints",
    "lambda_offtarget", "lambda_pattern", "lambda_smooth", "lambda_magnitude",
    "peak_timepoint",
})
_GRELU_ONLY_KEYS = frozenset({
    "organism", "off_target_celltypes", "element_window", "batch_size", "seed",
})


@tool(
    "optimize_sequence",
    enrich_description(
        "Optimize a DNA sequence for cell-type specificity. Dispatches "
        "to Decima for zebrafish (``model='decima'``/``'daniodecima'``) "
        "or to gReLU for human/mouse (``model='grelu-borzoi' | "
        "'grelu-catlas' | 'grelu-mpra-gosai'``). Default objective is "
        "log_gap (best for lightsheet imaging / transgenic reporters)",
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
                    "per-target gaps. Ignored for a single target. Default 6.0."
                ),
                "default": 6.0,
            },
            "model": {
                "type": "string",
                "enum": [
                    "decima", "daniodecima",
                    "grelu-borzoi", "grelu-catlas", "grelu-mpra-gosai",
                ],
                "default": "decima",
            },
            "objective": {
                "type": "string",
                "enum": [
                    "simple", "log_gap", "target_only", "similarity_weighted",
                    "min_gap", "hybrid_ratio", "hybrid_weighted_ratio",
                    "two_phase", "bent_min_gap", "bent_mean_gap",
                    "bent_offtarget_gap", "fold_change",
                ],
                "description": (
                    "Optimization objective. Accepted values depend on the "
                    "underlying tool: Decima accepts every value above except "
                    "fold_change; gReLU (model=grelu-*) accepts ONLY log_gap "
                    "and fold_change. Default is log_gap (valid for both). "
                    "Decima raises on an unrecognised value rather than "
                    "silently scoring as 'simple'."
                ),
                "default": "log_gap",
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
            "timepoint": {
                "type": "string",
                "default": "16hpf",
                "description": "Decima only: developmental timepoint.",
            },
            "organism": {
                "type": "string",
                "enum": ["human", "mouse"],
                "default": "human",
                "description": "gReLU only: organism.",
            },
            "off_target_celltypes": {
                "type": "array",
                "items": {"type": ["string", "integer"]},
                "description": "gReLU only: explicit off-target tracks.",
            },
            "cargo_seq": {
                "type": "string",
                "description": "Decima only: cargo appended after element.",
            },
            "output_csv": {
                "type": "string",
                "description": "Path to save trajectory CSV. Auto-named if omitted.",
            },
            "seed": {
                "type": "integer",
                "description": "gReLU only: torch seed for reproducibility.",
            },
            "background_timepoints": {
                "type": "array",
                "items": {"type": "string"},
                "description": (
                    "Decima only: timepoints the OFF-TARGET panel is drawn "
                    "from. Omit for the target timepoint only, which is NOT "
                    "'all non-target tasks'."
                ),
            },
            "background_celltypes": {
                "type": "array",
                "items": {"type": "string"},
                "description": (
                    "Decima only: restrict the OFF-TARGET panel to these cell "
                    "types. Omit for every cell type except the target."
                ),
            },
        },
        "required": ["target_celltype"],
    },
)
async def optimize_sequence_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    """Dispatch optimize_sequence to decima_optimize or grelu_optimize."""
    model = args.get("model", "decima")
    payload = {k: v for k, v in args.items() if k != "model"}

    # Report what was dropped rather than discarding it silently: a caller who
    # passed seed= to Decima should learn that Decima has no seed.
    if model in ("decima", "daniodecima"):
        dropped = sorted(k for k in payload if k in _GRELU_ONLY_KEYS)
    else:
        dropped = sorted(k for k in payload if k in _DECIMA_ONLY_KEYS)
    for k in dropped:
        payload.pop(k)

    if model in ("decima", "daniodecima"):
        # decima_optimize uses ``objective_mode``; rename ``objective`` ->
        # ``objective_mode`` if the caller used the dispatcher kwarg.
        if "objective" in payload and "objective_mode" not in payload:
            payload["objective_mode"] = payload.pop("objective")
        result = await execute_with_slurm("decima_optimize", payload)
    elif model in _GRELU_OPTIMIZE_MODELS:
        payload["model"] = _GRELU_OPTIMIZE_MODELS[model]
        result = await execute_with_slurm("grelu_optimize", payload)
    else:
        raise ValueError(
            f"Unknown model={model!r}. Choices: 'decima', 'daniodecima', "
            f"'grelu-borzoi', 'grelu-catlas', 'grelu-mpra-gosai'."
        )

    if dropped and isinstance(result, dict):
        result["ignored_args"] = dropped
        result["ignored_args_reason"] = (
            f"not supported by model={model!r} and dropped before the call; "
            "passing them had no effect"
        )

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
