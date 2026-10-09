"""Benchmark guardrails: clamp optimization cost via env ceilings, and SAY SO.

Two independent clamps, applied at the optimizer entry points so the caps are
enforced regardless of what the agent requests, identically across
harness-on/off arms. No env set = no clamp (production default behavior).

- AGENTICCRE_MAX_OPT_ITERS  caps iterations PER seed (clamp_opt_iterations)
- AGENTICCRE_MAX_OPT_INITS  caps the NUMBER of seeds a multi-init optimizer
                            runs (clamp_opt_inits). Total ISM cost for a
                            multi-init run is (#seeds x iters); the iters
                            clamp alone leaves #seeds unbounded, which is what
                            let job 33901511 run ~15 seeds x 100 iters (~1500
                            rounds, ~5.75h) into the 6h wall. This clamp bounds
                            the seed multiplier.

WHY THIS MODULE REPORTS AND DOES NOT ONLY CLAMP
===============================================

The arithmetic was never the bug. The silence was.

Measured on this tree, 2026-09-18, with AGENTICCRE_MAX_OPT_ITERS=20:

    clamp_opt_iterations(100) -> 20
    stdout ''   stderr ''   logging records []

`sdk_agents.py` tells the agent that `max_iterations` comes "from the brief.
100 is the usual production value, 25 a quick test". All twelve rendered
dry-run briefs for this batch were grepped for "max_iter", "iteration" and
"iters" on 2026-09-18: ZERO hits in 1,842 lines. The brief names neither a
budget nor a fallback, so the agent asks for the production 100, twenty run,
and the count the agent writes into its report is the one it ASKED for. The
returned bare int carried no way to tell those two runs apart.

The start ceiling fails in the mirror-image way. Both call sites warn only
inside `if _kept < len(...)` (`mcp/optimization_server.py`,
`sdk/tools/multi_init_tools.py`, the latter also behind `verbose`), so a
request BELOW the ceiling is silent. This batch requires four starts per task;
a cell that ran two looks exactly like a compliant one. That is the `shortfall`
flag below, and it is deliberately separate from `clipped`: one says the cap
bit, the other says the caller never reached it.

So every clamp call now produces a ClampRecord carrying the requested value,
the effective value, the ceiling in force, and both flags -- on EVERY call,
clipped or not. Two consumers:

  1. The entry points (`decima_tools.py`, `multi_init_tools.py`,
     `similarity_optimize_tools.py`, `mammalian_tools.py`,
     `mcp/optimization_server.py`) keep calling `clamp_opt_iterations` /
     `clamp_opt_inits` and keep receiving a plain int. They were NOT edited;
     they record for free, because the recording happens in here.
  2. `opt_cap_records()` / `opt_cap_summary()` hand the whole decision log to
     whatever writes run_meta.json, so the run can echo what actually ran
     instead of what was asked for.

The records live in module-level state. Inside the MCP server subprocess that
is the same process the optimizer runs in, which is the only place the numbers
exist. A reader in a DIFFERENT process gets an empty list, and an empty list
means "no optimizer ran in this process", never "nothing was clipped" -- read
`n_decisions` before reading `any_clipped`.
"""
import json
import logging
import os
import threading
from typing import Any, Dict, List, NamedTuple, Optional

logger = logging.getLogger(__name__)

ITERS_ENV = "AGENTICCRE_MAX_OPT_ITERS"
INITS_ENV = "AGENTICCRE_MAX_OPT_INITS"

ITERS_NAME = "max_opt_iters"
INITS_NAME = "max_opt_inits"


class ClampRecord(NamedTuple):
    """One clamp decision, in full. Both flags are always present.

    clipped    the ceiling reduced the request. The effective value is NOT the
               one the caller asked for, so any count the caller reports later
               is wrong unless it re-reads `effective`.
    shortfall  a ceiling was in force and the caller asked for LESS than it.
               The clamp did nothing; that is the point. For the start count
               this is the four-starts-per-task rule going unmet in silence.
    """

    name: str
    env_var: str
    requested: int
    effective: int
    ceiling: Optional[int]
    clipped: bool
    shortfall: bool

    def as_dict(self) -> Dict[str, Any]:
        return dict(self._asdict())


_records: List[ClampRecord] = []
_records_lock = threading.Lock()


def _read_ceiling(env_var: str) -> Optional[int]:
    """Parse a ceiling from the environment. Unset, blank or junk = no cap.

    Junk is tolerated rather than raised because these caps are a cost
    guardrail, not a correctness gate: a typo in a submit script must not
    abort a design run eight hours in. It is logged at WARNING so the typo is
    not itself silent.
    """
    raw = os.environ.get(env_var)
    if raw is None or str(raw).strip() == "":
        return None
    try:
        return int(str(raw).strip())
    except (TypeError, ValueError):
        # RAISE, do not warn-and-continue. These ceilings exist to stop an
        # expensive run, so a typo'd value that is quietly ignored produces
        # exactly the uncapped run the lever was set to prevent -- and the
        # warning goes to a log nobody reads while the job burns GPU hours.
        # `tests/unit/test_grelu_iteration_cap.py` pins this: an unparseable
        # ceiling must fail BEFORE the model loads.
        raise ValueError(
            "%s=%r is not an integer. Set it to a non-negative integer or "
            "unset it; it is refused rather than ignored because an ignored "
            "ceiling runs the optimizer uncapped." % (env_var, raw)
        )


def _decide(name: str, env_var: str, requested: int) -> ClampRecord:
    requested = int(requested)
    ceiling = _read_ceiling(env_var)

    if ceiling is None:
        effective, clipped, shortfall = requested, False, False
    else:
        effective = min(requested, ceiling)
        clipped = effective < requested
        shortfall = requested < ceiling

    record = ClampRecord(
        name=name,
        env_var=env_var,
        requested=requested,
        effective=effective,
        ceiling=ceiling,
        clipped=clipped,
        shortfall=shortfall,
    )

    with _records_lock:
        _records.append(record)

    # Two different warnings, because they mean opposite things and the
    # operator reading the .out has to tell them apart. Neither fires when no
    # ceiling is set: a warning on every call would carry no information.
    if clipped:
        logger.warning(
            "[%s] CLIPPED: requested %d, running %d (ceiling %d). The "
            "effective count is %d -- report that, not the request.",
            env_var, requested, effective, ceiling, effective,
        )
    elif shortfall:
        logger.warning(
            "[%s] SHORTFALL: requested %d, below the ceiling of %d. The cap "
            "did not bite; the caller asked for less than the budget allows.",
            env_var, requested, ceiling,
        )

    return record


def clamp_opt_iterations_report(requested: int) -> ClampRecord:
    """Clamp iterations PER seed and return the full decision."""
    return _decide(ITERS_NAME, ITERS_ENV, requested)


def clamp_opt_inits_report(requested: int) -> ClampRecord:
    """Clamp the number of starts/seeds and return the full decision."""
    return _decide(INITS_NAME, INITS_ENV, requested)


def clamp_opt_iterations(requested: int) -> int:
    """Back-compatible int form. Records the decision as a side effect.

    Kept so the four optimizer entry points keep working unedited; they are
    owned by other files and all read `max_iterations = clamp_opt_iterations(
    max_iterations)`.
    """
    return clamp_opt_iterations_report(requested).effective


def clamp_opt_inits(requested: int) -> int:
    """Cap the number of starting sequences/initializations for multi-init
    optimizers. Returns the (possibly reduced) count to keep; callers slice
    their seed list to this length. No env set = passthrough. Records the
    decision as a side effect."""
    return clamp_opt_inits_report(requested).effective


def opt_cap_records() -> List[Dict[str, Any]]:
    """Every clamp decision this process made, oldest first, JSON-ready."""
    with _records_lock:
        return [r.as_dict() for r in _records]


def opt_cap_summary() -> Dict[str, Any]:
    """Run-level view for run_meta.json.

    `max_opt_iters` and `max_opt_inits` hold the LAST decision for each cap, or
    None when that cap was never consulted. Both keys are always present: a
    summary that drops a quiet cap cannot distinguish "never called" from "ran
    uncapped", and `n_decisions` is there to separate those two.

    `any_clipped` is a run-level fact, not the last call's flag. One clip
    anywhere makes every iteration count in the run suspect, even if the final
    optimizer call fitted inside the ceiling.
    """
    with _records_lock:
        snapshot = list(_records)

    latest: Dict[str, Optional[Dict[str, Any]]] = {
        ITERS_NAME: None,
        INITS_NAME: None,
    }
    for record in snapshot:
        latest[record.name] = record.as_dict()

    return {
        "n_decisions": len(snapshot),
        "any_clipped": any(r.clipped for r in snapshot),
        "any_shortfall": any(r.shortfall for r in snapshot),
        ITERS_NAME: latest[ITERS_NAME],
        INITS_NAME: latest[INITS_NAME],
        "env": {
            ITERS_ENV: os.environ.get(ITERS_ENV),
            INITS_ENV: os.environ.get(INITS_ENV),
        },
    }


def opt_cap_summary_json() -> str:
    """The summary as a JSON string, for a caller that only has a log line."""
    return json.dumps(opt_cap_summary(), sort_keys=True)


def reset_opt_cap_records() -> None:
    """Drop the decision log. For tests, and for a harness reusing a process."""
    with _records_lock:
        _records.clear()
