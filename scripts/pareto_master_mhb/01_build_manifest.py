#!/usr/bin/env python3
"""Build a master candidate manifest for the MHB @ 16hpf Pareto scatter.

Aggregates final candidate CRE sequences across three design schemes:

  AutoDesign  - V9 phase1 summaries, V9 exploit/exploit2 trajectories,
                V5/V6/V7 best_sequence.fasta (only when T/B parseable)
  ISM         - plain seed-exploration trajectories at chr4 MHB_default
  ISM-locus   - cross-locus ISM at pIGLET14a / pIGLET24b
                (chr4 cross-locus rows would duplicate ISM, so skipped)

Writes analysis/pareto_master_mhb/manifest.csv with one row per candidate.

Run from the worktree root.
"""

from __future__ import annotations

import csv
import json
import os
import re
import sys
from pathlib import Path
from typing import Iterator

# -- Source paths ------------------------------------------------------------
# Inputs come from upstream design runs that may live in sibling worktrees or
# on scratch. Each is overridable by an environment variable so a public clone
# can point them at wherever the upstream artifacts were materialised; the
# defaults assume everything was produced under this repo's results/ tree.
# Every consumer below guards with `.is_dir()`, so missing inputs are skipped.

REPO_ROOT = Path(os.environ.get("AGENTICCRE_REPO_ROOT", Path(__file__).resolve().parents[2]))
AUTO_DESIGN_ROOT = Path(
    os.environ.get("AGENTICCRE_AUTODESIGN_DIR", REPO_ROOT / "results" / "auto_design")
)
SEED_EXPLORATION_RESULTS = Path(
    os.environ.get("AGENTICCRE_SEED_EXPLORATION_DIR", REPO_ROOT / "results")
)

V9_PHASE1 = AUTO_DESIGN_ROOT / "v9" / "phase1"
V9_EXPLOIT = AUTO_DESIGN_ROOT / "v9" / "exploit"
V9_EXPLOIT2 = AUTO_DESIGN_ROOT / "v9" / "exploit2"
ISM_SEED_DIR = REPO_ROOT / "results" / "seed-exploration-mhb"
PARETO_SWEEP_DIR = (
    SEED_EXPLORATION_RESULTS / "pareto-sweep-midbrain_hindbrain_boundary"
)
CROSS_LOCUS_DIR = Path(
    os.environ.get(
        "AGENTICCRE_CROSS_LOCUS_DIR",
        REPO_ROOT / "results" / "ism-constructs-piglet"
        / "cross-locus" / "midbrain_hindbrain_boundary",
    )
)

OUT_PATH = Path("analysis/pareto_master_mhb/manifest.csv")


COLUMNS = [
    "seq_id", "scheme", "sub_source", "run_label", "sequence",
    "native_locus", "target_mean", "background_mean",
    "claimed_log_gap", "source_path",
]


def emit(row: dict) -> dict:
    return {c: row.get(c, "") for c in COLUMNS}


# -- AutoDesign V9 phase1 ----------------------------------------------------

def iter_v9_phase1() -> Iterator[dict]:
    if not V9_PHASE1.is_dir():
        return
    for sub in sorted(V9_PHASE1.iterdir()):
        summary = sub / "summary.json"
        if not summary.is_file():
            continue
        with summary.open() as f:
            d = json.load(f)
        seq = d.get("best_sequence", "")
        if not seq:
            continue
        yield emit({
            "seq_id": f"AD-V9p1-{sub.name}",
            "scheme": "AutoDesign",
            "sub_source": "V9 phase1",
            "run_label": sub.name,
            "sequence": seq,
            "native_locus": "MHB_default",
            "target_mean": d.get("T"),
            "background_mean": d.get("B"),
            "claimed_log_gap": d.get("log_specificity"),
            "source_path": str(summary),
        })


# -- AutoDesign V9 exploit / exploit2 ----------------------------------------

def iter_v9_exploit(root: Path, sub_label: str) -> Iterator[dict]:
    if not root.is_dir():
        return
    for traj in sorted(root.rglob("trajectory.csv")):
        # Path layout: <root>/<basin>/<run_id>/trajectory.csv
        run_dir = traj.parent
        basin = run_dir.parent.name
        run_label = run_dir.name
        # Take the row with maximum (target_mean - background_mean).
        best = None
        try:
            with traj.open() as f:
                reader = csv.DictReader(f)
                for r in reader:
                    try:
                        t = float(r["target_mean"])
                        b = float(r["background_mean"])
                    except (KeyError, ValueError):
                        continue
                    spec = t - b
                    if best is None or spec > best["spec"]:
                        best = {
                            "spec": spec,
                            "T": t,
                            "B": b,
                            "seq": r.get("sequence", ""),
                        }
        except OSError:
            continue
        if best is None or not best["seq"]:
            continue
        yield emit({
            "seq_id": f"AD-{sub_label}-{run_label}",
            "scheme": "AutoDesign",
            "sub_source": f"V9 {sub_label}",
            "run_label": f"{basin}/{run_label}",
            "sequence": best["seq"],
            "native_locus": "MHB_default",
            "target_mean": best["T"],
            "background_mean": best["B"],
            "claimed_log_gap": "",   # not stored per-row in trajectory
            "source_path": str(traj),
        })


# -- AutoDesign V5 / V6 / V7 root fasta --------------------------------------

_HEADER_FLOAT_RE = re.compile(r"(\w+)=([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)")


def parse_fasta_header(line: str) -> dict:
    """Pull `key=value` pairs (numeric values only) from a FASTA header."""
    out = {}
    for m in _HEADER_FLOAT_RE.finditer(line):
        try:
            out[m.group(1)] = float(m.group(2))
        except ValueError:
            continue
    return out


def iter_auto_design_versions() -> Iterator[dict]:
    for ver in ("v5", "v6", "v7"):
        fa = AUTO_DESIGN_ROOT / ver / "best_sequence.fasta"
        if not fa.is_file():
            continue
        with fa.open() as f:
            header = f.readline().strip()
            seq = "".join(line.strip() for line in f if not line.startswith(">"))
        if not header.startswith(">") or not seq:
            continue
        meta = parse_fasta_header(header)
        T = meta.get("T")
        B = meta.get("B")
        if T is None or B is None:
            # Need both to plot a dot - skip silently otherwise.
            print(f"  [skip] {fa}: header missing T/B", file=sys.stderr)
            continue
        run_id = header.split()[0].lstrip(">")
        yield emit({
            "seq_id": f"AD-{ver.upper()}-{run_id}",
            "scheme": "AutoDesign",
            "sub_source": ver.upper(),
            "run_label": run_id,
            "sequence": seq,
            "native_locus": "MHB_default",
            "target_mean": T,
            "background_mean": B,
            "claimed_log_gap": meta.get("log_specificity") or meta.get("log_gap"),
            "source_path": str(fa),
        })


# -- ISM seed-exploration ----------------------------------------------------

def iter_ism_seed_exploration() -> Iterator[dict]:
    if not ISM_SEED_DIR.is_dir():
        return
    for sub in sorted(ISM_SEED_DIR.iterdir()):
        if not sub.is_dir() or sub.name in {"figures", "logs"}:
            continue
        csvs = list(sub.glob("*.csv"))
        if not csvs:
            continue
        traj = csvs[0]
        best = None
        try:
            with traj.open() as f:
                reader = csv.DictReader(f)
                for r in reader:
                    try:
                        t = float(r["Target_Mean"])
                        b = float(r["Background_Mean"])
                    except (KeyError, ValueError):
                        continue
                    spec = t - b
                    if best is None or spec > best["spec"]:
                        best = {
                            "spec": spec,
                            "T": t,
                            "B": b,
                            "seq": r.get("Current_Element", ""),
                        }
        except OSError:
            continue
        if best is None or not best["seq"]:
            continue
        yield emit({
            "seq_id": f"ISM-{sub.name}",
            "scheme": "ISM",
            "sub_source": "seed-exploration",
            "run_label": sub.name,
            "sequence": best["seq"],
            "native_locus": "MHB_default",
            "target_mean": best["T"],
            "background_mean": best["B"],
            "claimed_log_gap": "",
            "source_path": str(traj),
        })


# -- ISM 4-objective pareto sweep (20 seeds x 4 objectives, MHB chr4) --------

PARETO_OBJECTIVES = ("simple", "log_gap_eps001", "log_gap_eps01", "target_only")


def iter_pareto_sweep() -> Iterator[dict]:
    if not PARETO_SWEEP_DIR.is_dir():
        return
    for obj in PARETO_OBJECTIVES:
        obj_dir = PARETO_SWEEP_DIR / obj
        if not obj_dir.is_dir():
            continue
        for seed_dir in sorted(obj_dir.iterdir()):
            if not seed_dir.is_dir() or not seed_dir.name.startswith("seed_"):
                continue
            csvs = list(seed_dir.glob("*.csv"))
            if not csvs:
                continue
            traj = csvs[0]
            # Take row with max Objective_Score - this is the row each
            # objective considered "best" by its own metric.
            best = None
            try:
                with traj.open() as f:
                    reader = csv.DictReader(f)
                    for r in reader:
                        try:
                            score = float(r["Objective_Score"])
                            t = float(r["Target_Mean"])
                            b = float(r["Background_Mean"])
                        except (KeyError, ValueError):
                            continue
                        if best is None or score > best["score"]:
                            best = {
                                "score": score,
                                "T": t,
                                "B": b,
                                "seq": r.get("Current_Element", ""),
                            }
            except OSError:
                continue
            if best is None or not best["seq"]:
                continue
            yield emit({
                "seq_id": f"ISMps-{obj}-{seed_dir.name}",
                "scheme": "ISM-pareto-sweep",
                "sub_source": f"pareto-sweep/{obj}",
                "run_label": f"{obj}/{seed_dir.name}",
                "sequence": best["seq"],
                "native_locus": "MHB_default",
                "target_mean": best["T"],
                "background_mean": best["B"],
                "claimed_log_gap": "",
                "source_path": str(traj),
            })


# -- ISM-locus cross-locus (pIGLET14a / pIGLET24b only) ----------------------

def iter_ism_locus() -> Iterator[dict]:
    if not CROSS_LOCUS_DIR.is_dir():
        return
    for locus in ("pIGLET14a", "pIGLET24b"):
        locus_dir = CROSS_LOCUS_DIR / locus
        if not locus_dir.is_dir():
            continue
        for cond in sorted(locus_dir.iterdir()):
            if not cond.is_dir() or cond.name == "logs":
                continue
            meta = cond / "metadata.json"
            if not meta.is_file():
                continue
            with meta.open() as f:
                d = json.load(f)
            seq = d.get("best_sequence", "")
            if not seq:
                continue
            yield emit({
                "seq_id": f"ISMloc-{locus}-{cond.name}",
                "scheme": "ISM-locus",
                "sub_source": f"cross-locus {locus}",
                "run_label": cond.name,
                "sequence": seq,
                "native_locus": locus,
                "target_mean": d.get("target_mean"),
                "background_mean": d.get("background_mean"),
                "claimed_log_gap": d.get("log_gap"),
                "source_path": str(meta),
            })


# -- main --------------------------------------------------------------------

def main() -> int:
    rows = []
    rows.extend(iter_v9_phase1())
    rows.extend(iter_v9_exploit(V9_EXPLOIT, "exploit"))
    rows.extend(iter_v9_exploit(V9_EXPLOIT2, "exploit2"))
    rows.extend(iter_auto_design_versions())
    rows.extend(iter_ism_seed_exploration())
    rows.extend(iter_pareto_sweep())
    rows.extend(iter_ism_locus())

    # Drop rows with missing T/B - cannot compute gaps.
    valid = [r for r in rows if r["target_mean"] != "" and r["background_mean"] != ""]
    skipped = len(rows) - len(valid)

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUT_PATH.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(valid)

    by_scheme: dict[str, int] = {}
    for r in valid:
        by_scheme[r["scheme"]] = by_scheme.get(r["scheme"], 0) + 1
    print(f"Wrote {len(valid)} rows (skipped {skipped} missing T/B) -> {OUT_PATH}")
    for k, v in sorted(by_scheme.items()):
        print(f"  {k}: {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
