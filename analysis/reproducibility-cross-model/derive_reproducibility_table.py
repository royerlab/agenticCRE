#!/usr/bin/env python3
"""Derive the cross-model reproducibility numbers from the committed summaries.

Reads only the two `reproducibility_summary.json` files committed beside this
script. The 60 raw `plan_result.json` files stay gitignored on scratch: they
carry `reasoning_trace` and `tool_calls`, which the public-repo rule excludes.

Emits one row per model x target x run x axis and prints the two headline
metrics, so both are script-reproducible rather than doc-asserted.

Usage:
    python derive_reproducibility_table.py [--outdir DIR]
"""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path

# The five scored decision axes, verbatim from the eval that produced the summaries:
# scripts/evaluation/run_reproducibility_eval.py:218-219.
#
# `decisions` also holds n_seeds, rationale and caveat. Those are NOT axes and scoring them
# changes every number: Sonnet becomes 14 of 24 pure instances and 2 of 30 agreeing runs,
# instead of 12/15 and 26/30. `rationale` is free text and differs from its modal value in
# 27 of 30 runs on its own, which alone collapses the run-level metric.
AXES = ["oracle", "objective_function", "seed_strategy", "insertion_site", "optimizer"]
SUMMARIES = {
    "claude-sonnet-4-5": "reproducibility_summary.sonnet.json",
    "claude-opus-4-7": "reproducibility_summary.opus.json",
}


def load(here):
    out = {}
    for model, fname in SUMMARIES.items():
        path = here / fname
        if not path.exists():
            raise SystemExit(f"missing {path}")
        out[model] = json.loads(path.read_text())
    return out


def rows_for(model, doc) :
    rows = []
    for target_id, block in sorted(doc["all_results"].items()):
        runs = block["runs"]
        for axis in AXES:
            values = [r["decisions"].get(axis) for r in runs]
            modal = Counter(v for v in values if v is not None).most_common(1)[0][0]
            for run in runs:
                value = run["decisions"].get(axis)
                rows.append(
                    {
                        "model": model,
                        "target_id": target_id,
                        "target_description": block["target_description"],
                        "run_idx": run["run_idx"],
                        "status": run["status"],
                        "axis": axis,
                        "value": value,
                        "modal_value": modal,
                        "agrees_with_mode": int(value == modal),
                    }
                )
    return rows


def metrics(rows):
    axes = {}
    runs = {}
    for r in rows:
        axes.setdefault((r["target_id"], r["axis"]), []).append(r["agrees_with_mode"])
        key = (r["target_id"], r["run_idx"])
        runs[key] = runs.get(key, 1) and r["agrees_with_mode"]
    return {
        "axes_perfect": sum(1 for v in axes.values() if all(v)),
        "axes_total": len(axes),
        "runs_agreeing": sum(1 for v in runs.values() if v),
        "runs_total": len(runs),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--outdir", default=None)
    args = ap.parse_args()
    here = Path(__file__).resolve().parent
    outdir = Path(args.outdir) if args.outdir else here
    outdir.mkdir(parents=True, exist_ok=True)

    docs = load(here)
    all_rows = []
    print(f"{'model':22s} {'axes 100% agree':>16s} {'runs fully agree':>17s}")
    for model, doc in docs.items():
        rows = rows_for(model, doc)
        all_rows.extend(rows)
        m = metrics(rows)
        print(
            f"{model:22s} {m['axes_perfect']:>7d} / {m['axes_total']:<6d} "
            f"{m['runs_agreeing']:>8d} / {m['runs_total']:<6d}"
        )

    out = outdir / "reproducibility_by_run_axis.csv"
    with out.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(all_rows[0].keys()))
        w.writeheader()
        w.writerows(all_rows)
    print(f"\nwrote {out} ({len(all_rows)} rows)")
    n_targets = len({r["target_id"] for r in all_rows})
    print(f"scope: {n_targets} targets x 10 repeats x 2 models. NOT 15 targets.")


if __name__ == "__main__":
    main()
