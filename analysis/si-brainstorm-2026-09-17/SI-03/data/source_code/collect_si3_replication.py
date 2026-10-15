#!/usr/bin/env python
"""Collect the 25-cell SI-3 replication into one source-data CSV.

Reads each cell's summary.json for the science, and sacct for the hardware the
cell actually landed on. The card model is recorded because wall-clock is NOT
portable across cards -- the same 60,000-call budget takes 2.0 h on an H100 and
5.4 h on an A6000, so any wall-clock comparison must stratify by card.

Writes sequences/si3_replication_results.csv.
"""
from __future__ import annotations

import glob
import json
import os
import re
import subprocess
from pathlib import Path

import pandas as pd

BENCH = Path(__file__).resolve().parent
OUT = BENCH / "sequences" / "si3_replication_results.csv"

# Feature string -> card model. scontrol lists the model as an ActiveFeature.
_CARDS = ("h200", "h100", "a100", "a6000", "l40s")


def node_card(node: str, _cache: dict = {}) -> str:
    """Card model for a node, from scontrol ActiveFeatures."""
    if node in _cache:
        return _cache[node]
    try:
        txt = subprocess.run(["scontrol", "show", "node", node],
                             capture_output=True, text=True, timeout=30).stdout
        feats = re.search(r"ActiveFeatures=(\S+)", txt)
        found = next((c for c in _CARDS if feats and c in feats.group(1)), "unknown")
    except Exception:
        found = "unknown"
    _cache[node] = found
    return found


def job_hardware(outdir: Path) -> dict:
    """Node, card and GPU memory for the job that wrote this cell.

    The job id is in the slurm_<id>.out filename. If several exist the cell was
    retried; take the newest, which is the one that produced summary.json.
    """
    logs = sorted(outdir.glob("slurm_*.out"), key=lambda p: p.stat().st_mtime)
    if not logs:
        return {"job_id": None, "node": None, "card": None, "gpu_mem_mb": None}
    job_id = logs[-1].stem.split("_")[-1]
    try:
        txt = subprocess.run(
            ["sacct", "-j", job_id, "--format=NodeList%20,TRESUsageInTot%200", "-n"],
            capture_output=True, text=True, timeout=30).stdout
    except Exception:
        txt = ""
    node = mem = None
    for line in txt.splitlines():
        if "gres/gpumem" in line:
            node = line.split()[0]
            m = re.search(r"gres/gpumem=(\d+)M", line)
            mem = int(m.group(1)) if m else None
            break
    return {"job_id": job_id, "node": node,
            "card": node_card(node) if node else None, "gpu_mem_mb": mem}


def forward_passes(summary: dict) -> int | None:
    """Network evaluations this run actually spent -- the ONE portable cost axis.

    Discrete arms route every scored sequence through predict_activity, so the
    harness meter equals the budget. The gradient arms do not: FastSeqProp's
    gradient steps bypass predict_activity, and Ledidi resolves its own tools
    instance so the harness meters read 0. Both record their own count instead.
    Taking the max reads whichever counter observed the work.
    """
    oc = summary.get("oracle_calls") or {}
    counts = [oc.get("model_forward_rows"), oc.get("optimizer_forward_rows")]
    counts = [c for c in counts if isinstance(c, int)]
    return max(counts) if counts else None


rows = []
for f in sorted(glob.glob(str(BENCH / "outputs" / "*" / "summary.json"))):
    outdir = Path(f).parent
    name = outdir.name
    if "dryrun" in name or "probe" in name:
        continue
    s = json.load(open(f))
    best = s.get("best") or {}
    ci = s.get("construct_identity") or {}
    hp = s.get("hparams") or {}
    hw = job_hardware(outdir)
    # Ledidi's objective is (achieved - target_specificity)^2, so the setpoint is
    # part of the result's meaning: a run aimed at 1.0 stops near 1.0. Runs made
    # before the setpoint was parameterised carry no field and were all aimed at
    # 1.0, so that is the correct backfill -- not a guess.
    target_spec = hp.get("target_specificity")
    if target_spec is None and s.get("method") == "ledidi":
        target_spec = 1.0
    rows.append({
        "target_specificity": target_spec,
        "max_iter": hp.get("max_iter"),
        "tag": s.get("tag"),
        "method": s.get("method"),
        "seed_index": s.get("start", {}).get("index"),
        "log_gap": best.get("log_gap"),
        "target_mean": best.get("target_mean"),
        "background_mean": best.get("background_mean"),
        "forward_passes": forward_passes(s),
        "oracle_meter": (s.get("oracle_calls") or {}).get("measured_meter"),
        "elapsed_s": s.get("elapsed_s"),
        "num_edits": s.get("num_edits"),
        "scaffold": (s.get("scaffold") or {}).get("insertion_site"),
        "objective_mode": s.get("objective_mode"),
        "ratio_epsilon": s.get("ratio_epsilon"),
        "element_start_identical": ci.get("element_start_identical"),
        "constructs_identical": ci.get("constructs_identical"),
        **hw,
    })

df_all = pd.DataFrame(rows).sort_values(["method", "seed_index"]).reset_index(drop=True)

# The outputs directory now holds three generations of Ledidi run: the original
# capped cells (setpoint 1.0), the 400-iteration setpoint sweep, and the
# corrected production cells. Keep them all on disk, but the matrix is exactly
# one cell per (method, seed): production budget, highest setpoint.
PRODUCTION_ITERS = {"ledidi": 1000}
mask = df_all.apply(
    lambda r: r["max_iter"] >= PRODUCTION_ITERS.get(r["method"], 0)
    if pd.notna(r["max_iter"]) else True, axis=1)
df = (df_all[mask]
      .sort_values(["method", "seed_index", "target_specificity"],
                   na_position="first")
      .groupby(["method", "seed_index"], as_index=False)
      .last()
      .reset_index(drop=True))
assert len(df) == 25, (
    f"expected 25 matrix cells after selection, got {len(df)}:\n"
    f"{df[['method', 'seed_index', 'target_specificity', 'max_iter']]}")
df_all.to_csv(OUT.with_name("si3_replication_all_runs.csv"), index=False)
OUT.parent.mkdir(parents=True, exist_ok=True)
df.to_csv(OUT, index=False)

print(df.to_string(index=False))
print(f"\nwrote {OUT}  ({len(df)} cells)")
print(f"wrote {OUT.with_name('si3_replication_all_runs.csv')}  "
      f"({len(df_all)} runs, including superseded and sweep)")
led = df[df.method == "ledidi"]
print(f"\nledidi setpoint in the matrix: {sorted(led.target_specificity.unique())}")
print("\nper-method wall-clock spread by card (why wall-clock is not an axis):")
print(df.groupby(["method", "card"])["elapsed_s"]
        .agg(["count", "mean"]).assign(mean_min=lambda d: d["mean"] / 60)
        .drop(columns="mean").to_string())
