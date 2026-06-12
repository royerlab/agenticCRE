"""Benchmark guardrails: clamp optimization cost via env ceilings.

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
"""
import os


def clamp_opt_iterations(requested: int) -> int:
    ceil = os.environ.get("AGENTICCRE_MAX_OPT_ITERS")
    if ceil is None or str(ceil).strip() == "":
        return int(requested)
    return min(int(requested), int(ceil))


def clamp_opt_inits(requested: int) -> int:
    """Cap the number of starting sequences/initializations for multi-init
    optimizers. Returns the (possibly reduced) count to keep; callers slice
    their seed list to this length. No env set = passthrough."""
    ceil = os.environ.get("AGENTICCRE_MAX_OPT_INITS")
    if ceil is None or str(ceil).strip() == "":
        return int(requested)
    return min(int(requested), int(ceil))
