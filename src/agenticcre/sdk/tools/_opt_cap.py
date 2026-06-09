"""Benchmark guardrail: clamp optimization rounds to AGENTICCRE_MAX_OPT_ITERS.

Applied at every optimizer entry point so the cap is enforced regardless of
what the agent requests, identically across harness-on/off arms. No env set =
no clamp (production default behavior).
"""
import os


def clamp_opt_iterations(requested: int) -> int:
    ceil = os.environ.get("AGENTICCRE_MAX_OPT_ITERS")
    if ceil is None or str(ceil).strip() == "":
        return int(requested)
    return min(int(requested), int(ceil))
