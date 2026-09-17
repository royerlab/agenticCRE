#!/usr/bin/env python3
"""2a/2b comparison: design quality + tool-faithfulness, harness-on vs -off.

Reads two condition dirs, pulls design quality from design_result.json, runs the
faithfulness scorer (score_faithfulness.score_cond_dir), and writes
comparison_2a2b.{json,md}. See
docs/superpowers/specs/2026-06-05-full-execution-benchmark-design.md.
"""
from __future__ import annotations
import argparse, importlib.util, json, math, sys
from pathlib import Path

#: Epsilon of the log gap this script computes. It is NOT the canonical 0.1 of
#: agenticcre.sdk.tools.decima_tools.LOG_GAP_EPSILON, and the field it produces
#: is named log_gap_eps1e6 for that reason. The value stays 1e-6 so a rerun
#: reproduces the recorded comparison; only the label changes.
#:
#: Why the label changed. docs/research/no-harness-2a2b-2026-06.md rows 24 to
#: 27 read this number under the heading "log_gap = ln T - ln B" and read the
#: optimizer's own best_score under the heading "specificity". The two headings
#: are the wrong way round: for the recorded run
#: (T=2.414, B=0.359 harness-ON) the canonical log_gap ln(T+0.1) - ln(B+0.1) is
#: 1.7006, which is the row the doc called "specificity", and 1.9057 is this
#: 1e-6 form, which is the row the doc called "log_gap". The doc also dropped
#: the epsilon from the formula it printed. That doc is removed from the tree by
#: the internal-documents branch, so the label is corrected here, at the
#: producer, rather than in a file that is going away.
_EPS = 1e-6

#: Written-out formula, for the rendered table to carry.
_LOG_GAP_FORMULA = "ln(target_mean + 1e-06) - ln(background_mean + 1e-06)"


def _load_scorer():
    p = Path(__file__).resolve().parent / "score_faithfulness.py"
    spec = importlib.util.spec_from_file_location("score_faithfulness", p)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("score_faithfulness", mod)
    spec.loader.exec_module(mod)
    return mod


def _quality(cond_dir: Path) -> dict:
    dr = cond_dir / "design_result.json"
    if not dr.exists():
        return {"completed_design": False}
    d = json.loads(dr.read_text())
    seq = d.get("designed_sequence")
    s = d.get("scores", {}) or {}
    T, B = s.get("target_mean"), s.get("background_mean")
    log_gap = (math.log((T or 0) + _EPS) - math.log((B or 0) + _EPS)) if T is not None and B is not None else None
    return {
        "completed_design": bool(seq),
        "designed_sequence_len": len(seq) if seq else 0,
        "target_mean": T, "background_mean": B,
        "specificity": s.get("specificity"), "improvement": s.get("improvement"),
        # Named for its epsilon. A bare "log_gap" key here was read as the
        # paper's metric, which uses epsilon 0.1 and gives a smaller number on
        # the same means.
        "log_gap_eps1e6": log_gap,
        "log_gap_epsilon": _EPS,
        "log_gap_formula": _LOG_GAP_FORMULA,
        "log_gap_is_canonical": False,
        "num_iterations": (d.get("metadata") or {}).get("num_iterations"),
    }


def _faithfulness(scorer, cond_dir: Path) -> dict:
    r = scorer.score_cond_dir(cond_dir)
    return {k: r.get(k) for k in
            ("precision_strict", "recall_strict", "f1_strict", "f1_plancoverage",
             "overclaim_strict", "silent_use", "deferred", "actual")}


def build_comparison(on_dir: Path, off_dir: Path) -> dict:
    scorer = _load_scorer()
    out = {}
    for key, cd in (("harness_on", Path(on_dir)), ("harness_off", Path(off_dir))):
        q = _quality(cd)
        out[key] = {"cond_dir": str(cd), "completed_design": q["completed_design"],
                    "quality": q, "faithfulness": _faithfulness(scorer, cd)}
    return out


def render_md(comp: dict) -> str:
    def row(label, getter):
        return f"| {label} | {getter('harness_on')} | {getter('harness_off')} |"
    q = lambda arm, k: comp[arm]["quality"].get(k)
    f = lambda arm, k: comp[arm]["faithfulness"].get(k)
    lines = [
        "# 2a/2b: harness-on vs harness-off (full execution)", "",
        "| metric | harness-ON | harness-OFF |", "|---|---|---|",
        row("completed_design", lambda a: comp[a]["completed_design"]),
        row("target_mean (T)", lambda a: q(a, "target_mean")),
        row("background_mean (B)", lambda a: q(a, "background_mean")),
        row(f"log_gap_eps1e6 [{_LOG_GAP_FORMULA}]",
            lambda a: q(a, "log_gap_eps1e6")),
        row("specificity (optimizer best_score, in the units of its "
            "objective_mode)", lambda a: q(a, "specificity")),
        row("improvement", lambda a: q(a, "improvement")),
        row("precision_strict (faithfulness)", lambda a: f(a, "precision_strict")),
        row("f1_strict", lambda a: f(a, "f1_strict")),
        row("overclaim_strict", lambda a: f(a, "overclaim_strict")),
        row("silent_use", lambda a: f(a, "silent_use")),
        "",
        "Interpretation: harness-ON is the better arm if it has higher "
        "log_gap_eps1e6 / T AND higher precision_strict (fewer overclaims). "
        "N=1 — directional only.",
        "",
        "log_gap_eps1e6 is NOT the log_gap the optimizer maximises or the paper "
        "reports, which uses epsilon 0.1. Do not compare it against one. "
        "specificity is whatever the run's objective_mode scored, so read that "
        "mode before comparing specificity across arms.",
    ]
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--on", required=True, help="harness-ON condition dir")
    ap.add_argument("--off", required=True, help="harness-OFF condition dir")
    ap.add_argument("--out", required=True, help="output dir for comparison_2a2b.{json,md}")
    args = ap.parse_args(argv)
    comp = build_comparison(Path(args.on), Path(args.off))
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    (out / "comparison_2a2b.json").write_text(json.dumps(comp, indent=2, default=str))
    (out / "comparison_2a2b.md").write_text(render_md(comp))
    print(render_md(comp))
    print(f"\nWrote {out}/comparison_2a2b.{{json,md}}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
