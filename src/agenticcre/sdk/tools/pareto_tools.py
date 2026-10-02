"""Cross-sequence Pareto ranking + MHB-grammar scoring.

Ported from the standalone scripts/pareto_master_mhb/{02_plot_scatter,
05_mhb_grammar_scan}.py so the agent can compute the frontier + ranked
picks itself (Step 4 of the MHB demo) instead of relying on offline scripts.
"""
from __future__ import annotations

import math
import re
from typing import Any, Dict, List
from collections.abc import Mapping

from agenticcre.sdk.tools._ranking_validation import _FINISHED, finite_real

#: Epsilon of the log_gap this module ranks on. Equal to
#: ``agenticcre.sdk.tools.decima_tools.LOG_GAP_EPSILON``, which is asserted by
#: tests/regression/test_log_gap_canonical.py so the two cannot drift apart.
#: Not imported from there, to keep this module free of that import.
EPS = 0.1

# -- MHB-grammar pattern dictionary (from 05_mhb_grammar_scan.py) --------------
MHB_POSITIVE = [
    ("PAX",        re.compile(r"^PAX|^NPAS_PAX|^PAX_PHOX2", re.I), 3.0),
    ("MEIS_PKNOX", re.compile(r"^MEIS|^PKNOX",              re.I), 2.0),
    ("HES_BHLH",   re.compile(r"^HES|^BHLHE|^HEY|^NEUROD",  re.I), 2.0),
    ("LEF_TCF",    re.compile(r"^LEF|^TCF",                 re.I), 1.5),
    ("BARHL",      re.compile(r"^BARH",                     re.I), 1.5),
    ("LHX_ISL",    re.compile(r"^LHX|^ISL",                 re.I), 1.0),
    ("POU",        re.compile(r"^POU",                      re.I), 1.0),
    ("SOX",        re.compile(r"^SOX|^DMRT_SOX",            re.I), 1.0),
    ("IRX",        re.compile(r"^IRX",                      re.I), 1.0),
]
MHB_ANTI = [
    ("HOX",        re.compile(r"^HOX|^CDX|HOX[A-D]",        re.I), 2.0),
    ("GATA",       re.compile(r"^GATA",                     re.I), 1.5),
    ("RHOX_GFI",   re.compile(r"^RHOX|^GFI",                re.I), 1.0),
    ("IRF_NFKB",   re.compile(r"^IRF|^NFK|^REL",            re.I), 1.0),
]


def _classify_hit(tf_name: Any) -> float:
    if not isinstance(tf_name, str):
        return 0.0
    for _, pat, w in MHB_POSITIVE:
        if pat.search(tf_name):
            return +w
    for _, pat, w in MHB_ANTI:
        if pat.search(tf_name):
            return -w
    return 0.0


def mhb_grammar_score(motif_hits: List[Dict[str, Any]]) -> Dict[str, Any]:
    """mhb_score = sum(signed weights) over motif hits (tf_name keyed)."""
    weights = [_classify_hit(h.get("tf_name")) for h in (motif_hits or [])]
    return {
        "mhb_score": float(sum(weights)),
        "n_positive": int(sum(1 for w in weights if w > 0)),
        "n_anti": int(sum(1 for w in weights if w < 0)),
        "n_total": len(weights),
    }


def _pareto_front(points: List[tuple]) -> List[int]:
    """Indices not dominated on both axes (larger x AND larger y). Ported from
    02_plot_scatter.py::pareto_indices (no numpy dependency)."""
    keep = []
    for i, (xi, yi) in enumerate(points):
        dominated = any(xj > xi and yj > yi for j, (xj, yj) in enumerate(points) if j != i)
        if not dominated:
            keep.append(i)
    return keep


def rank_pareto(population: List[Dict[str, Any]], target_floor: float = 0.5,
                ratio_epsilon: float = EPS) -> Dict[str, Any]:
    """Compute simple_gap/log_gap, Pareto-front membership on both planes, and
    highlight picks. Applies a hard target_mean floor BEFORE ranking
    (feedback_grammar_t_gate). Each population item needs seq_id, target_mean,
    background_mean; optional sequence/source/objective/motif_hits."""
    floor = float(finite_real(target_floor, "target_floor", nonnegative=True))
    ratio_epsilon = float(finite_real(ratio_epsilon, "ratio_epsilon", positive=True))
    # Validate the whole population before calculating any picks.
    checked = []
    for i, p in enumerate(population):
        if not isinstance(p, Mapping):
            raise ValueError(f"population[{i}] must be an object")
        if "seq_id" not in p or not isinstance(p["seq_id"], str) or not p["seq_id"]:
            raise ValueError(f"population[{i}].seq_id must be a nonempty string")
        for flag in ("success", "is_error", "isError"):
            if flag in p and not isinstance(p[flag], bool):
                raise ValueError(f"population[{i}].{flag} must be a boolean")
        if p.get("success") is False or p.get("is_error") is True or p.get("isError") is True:
            raise ValueError(f"population[{i}] is marked unsuccessful")
        if p.get("error") not in (None, ""):
            raise ValueError(f"population[{i}] has error: {p['error']}")
        if "status" in p and (not isinstance(p["status"], str) or
                              p["status"].strip().lower() not in
                              _FINISHED):
            raise ValueError(f"population[{i}] is not completed")
        if "target_mean" not in p or "background_mean" not in p:
            raise ValueError(f"population[{i}] needs target_mean and background_mean")
        t = float(finite_real(p["target_mean"], f"population[{i}].target_mean", nonnegative=True))
        b = float(finite_real(p["background_mean"], f"population[{i}].background_mean", nonnegative=True))
        if not math.isfinite(t + ratio_epsilon) or not math.isfinite(b + ratio_epsilon):
            raise ValueError(f"population[{i}] activity plus ratio_epsilon exceeds finite range")
        per_target = p.get("per_target_T")
        if per_target is not None:
            if not isinstance(per_target, Mapping):
                raise ValueError(f"population[{i}].per_target_T must be an object")
            for name, value in per_target.items():
                finite_real(value, f"population[{i}].per_target_T[{name!r}]", nonnegative=True)
        checked.append((p, t, b))

    ranked = []
    for p, t, b in checked:
        row = dict(p)
        row["simple_gap"] = t - b
        row["log_gap"] = math.log(t + ratio_epsilon) - math.log(b + ratio_epsilon)
        # The blocking gate is the AGGREGATE target_mean, by design: the
        # multi-target case that motivates this is closely-related cell types
        # (e.g. neural tube / spinal cord neural tube) which co-express, so
        # requiring every target to clear the floor would reject designs for no
        # biological reason. See docs/reference/objective-harness.md.
        row["below_floor"] = t < floor

        # An aggregate hides zeros, so when per-target activity is supplied,
        # report it and flag any target far below the group. NON-BLOCKING: it
        # does not change below_floor or Pareto membership, it only makes the
        # 0.95/0.10 case impossible to miss.
        per_target_T = p.get("per_target_T")
        if per_target_T:
            vals = [float(v) for v in per_target_T.values()]
            mean_t = sum(v / len(vals) for v in vals)
            cutoff = max(0.5 * mean_t, 0.2)
            row["min_target_mean"] = min(vals)
            row["max_target_mean"] = max(vals)
            row["dark_targets"] = sorted(
                k for k, v in per_target_T.items() if float(v) < cutoff
            )
            row["dark_target_cutoff"] = cutoff
            row["has_dark_target"] = bool(row["dark_targets"])

        if "motif_hits" in p:
            row.update(mhb_grammar_score(p["motif_hits"]))
        ranked.append(row)

    eligible = [r for r in ranked if not r["below_floor"]]
    for r in ranked:
        r["on_pareto_simple"] = False
        r["on_pareto_log"] = False
    for plane, flag in (("simple_gap", "on_pareto_simple"), ("log_gap", "on_pareto_log")):
        pts = [(r[plane], r["target_mean"]) for r in eligible]
        for idx in _pareto_front(pts):
            eligible[idx][flag] = True

    def _best(key):
        return max(eligible, key=lambda r: r[key])["seq_id"] if eligible else None

    picks = {
        "max_activity": _best("target_mean"),
        "max_log_gap": _best("log_gap"),
        "max_simple_gap": _best("simple_gap"),
    }
    if any("mhb_score" in r for r in eligible):
        picks["max_mhb_grammar"] = max(
            (r for r in eligible if "mhb_score" in r),
            key=lambda r: r["mhb_score"], default={"seq_id": None},
        )["seq_id"]

    # Name the log_gap this ranking sorts on. Every row's log_gap is
    # ln(t + ratio_epsilon) - ln(b + ratio_epsilon), so a consumer comparing a
    # ranked row against a number from elsewhere can check first whether the
    # two are the same quantity. Merged from decima_tools so one function
    # defines the block.
    from agenticcre.sdk.tools.decima_tools import log_gap_provenance

    out = {"ranked": ranked, "picks": picks,
           "n_total": len(ranked), "n_above_floor": len(eligible)}
    out.update(log_gap_provenance(ratio_epsilon))
    return out
