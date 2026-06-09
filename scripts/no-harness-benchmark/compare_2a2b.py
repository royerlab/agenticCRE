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

_EPS = 1e-6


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
        "log_gap": log_gap,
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
        row("log_gap", lambda a: q(a, "log_gap")),
        row("specificity", lambda a: q(a, "specificity")),
        row("improvement", lambda a: q(a, "improvement")),
        row("precision_strict (faithfulness)", lambda a: f(a, "precision_strict")),
        row("f1_strict", lambda a: f(a, "f1_strict")),
        row("overclaim_strict", lambda a: f(a, "overclaim_strict")),
        row("silent_use", lambda a: f(a, "silent_use")),
        "",
        "Interpretation: harness-ON is the better arm if it has higher log_gap/T "
        "AND higher precision_strict (fewer overclaims). N=1 — directional only.",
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
