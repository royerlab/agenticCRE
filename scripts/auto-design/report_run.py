#!/usr/bin/env python3
"""
report_run.py — Post-run eval: compare AutoDesign agents vs ISM baselines.

Reads a completed fanout run log directory, computes final metrics for every
agent trajectory, compares against the best-known ISM baselines from the
agenticCRE-obj-functions benchmark, and writes a markdown report.

Usage:
    python scripts/auto-design/report_run.py --log-dir logs/auto-design/run_YYYYMMDD_HHMMSS
    python scripts/auto-design/report_run.py --log-dir logs/auto-design/run_YYYYMMDD_HHMMSS --output report.md
"""

import argparse
import csv
import json
import math
import os
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional


# ── Baseline paths ─────────────────────────────────────────────────────────────
# Relative to the repo root (agenticCRE-auto-design).
# The obj-functions repo is a sibling worktree at ../agenticCRE-obj-functions.
_BASELINE_PATHS = {
    "log_gap (seed42, ε=0.01)":    "../agenticCRE-obj-functions/results/mhb_log_gap/trajectory.csv",
    "hybrid_ratio (ε=0.1)":        "../agenticCRE-obj-functions/results/mhb_hybrid_ratio/trajectory.csv",
    "two_phase":                    "../agenticCRE-obj-functions/results/mhb_two_phase/trajectory.csv",
    "min_gap (top_k=1)":           "../agenticCRE-obj-functions/results/mhb_min_gap/trajectory.csv",
    "bent_mean_gap":                "../agenticCRE-obj-functions/results/mhb_bent_mean_gap/trajectory.csv",
    "bent_min_gap":                 "../agenticCRE-obj-functions/results/mhb_bent_min_gap/trajectory.csv",
}

EPSILON = 0.01  # log_gap epsilon (must match score_trajectory.py)


# ── Helpers ───────────────────────────────────────────────────────────────────

def sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def read_trajectory(path: Path) -> List[Dict]:
    """Read a trajectory CSV; return list of row dicts."""
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def get_col(row: Dict, *keys: str, default: float = 0.0) -> float:
    """Try multiple column name variants (handles PascalCase / lowercase)."""
    for k in keys:
        if k in row:
            try:
                return float(row[k])
            except (ValueError, TypeError):
                pass
    return default


def final_metrics(rows: List[Dict]) -> Dict:
    """Compute final T, B, log_gap, expression score from last trajectory row."""
    if not rows:
        return {"rounds": 0, "T": 0.0, "B": 0.0, "tb_ratio": 0.0,
                "log_gap": 0.0, "specificity_score": 0.0, "expression_score": 0.0,
                "final_sequence": ""}
    last = rows[-1]
    t = get_col(last, "target_mean", "Target_Mean", "target", "Target")
    b = get_col(last, "background_mean", "Background_Mean", "background", "Background")
    lg = math.log(t + EPSILON) - math.log(b + EPSILON)
    seq = last.get("sequence", last.get("Current_Element", ""))
    return {
        "rounds": len(rows),
        "T": t,
        "B": b,
        "tb_ratio": t / b if b > 0 else 0.0,
        "log_gap": lg,
        "specificity_score": sigmoid(lg),
        "expression_score": sigmoid(t - 1.0),
        "final_sequence": seq,
    }


def load_strategy(path: Path) -> dict:
    """Load a strategy JSON file; return empty dict on failure."""
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return {}


def parse_run_id(stdout_log: Path) -> Optional[str]:
    """Extract fanout run ID from stdout.log (line: 'Run ID: <hex>d99f best=...')"""
    try:
        with open(stdout_log) as f:
            for line in f:
                m = re.search(r"Run ID:\s+([0-9a-f]+)", line)
                if m:
                    return m.group(1)
    except Exception:
        pass
    return None


def parse_job_id(stdout_log: Path) -> Optional[str]:
    """Extract SLURM job ID from stdout.log."""
    try:
        with open(stdout_log) as f:
            for line in f:
                m = re.search(r"Job ID:\s+(\d+)", line)
                if m:
                    return m.group(1)
    except Exception:
        pass
    return None


def find_workspace_dir(repo_root: Path, run_id: str) -> Optional[Path]:
    """Find .fanout/workspace/{run_id_prefix}/ — fanout may store only first 8 chars."""
    ws_root = repo_root / ".fanout" / "workspace"
    if not ws_root.exists():
        return None
    # Exact match first
    for d in ws_root.iterdir():
        if d.is_dir() and d.name.startswith(run_id[:8]):
            return d
    return None


def _build_results_index(repo_root: Path) -> Dict[str, Dict]:
    """
    Index all results/auto-design/run_* dirs by their final trajectory sequence.
    Returns {final_sequence: strategy_dict} for fast lookup when the workspace
    strategy.json is missing (runs before the eval_strategy.sh copy fix).
    """
    index = {}
    results_root = repo_root / "results" / "auto-design"
    if not results_root.exists():
        return index
    for run_dir in results_root.iterdir():
        if not run_dir.is_dir():
            continue
        traj = run_dir / "trajectory.csv"
        seeded = run_dir / "strategy_seeded.json"
        plain = run_dir / "strategy.json"
        strategy_path = seeded if seeded.exists() else plain
        if traj.exists() and strategy_path.exists():
            try:
                rows = read_trajectory(traj)
                if rows:
                    seq = rows[-1].get("sequence", rows[-1].get("Current_Element", ""))
                    s = load_strategy(strategy_path)
                    if seq and s:
                        index[seq] = s
            except Exception:
                pass
    return index


def load_agents(workspace: Path, repo_root: Optional[Path] = None) -> List[Dict]:
    """
    Load all agent entries from a fanout workspace directory.
    Each entry: {sol_id, strategy, strategy_original, metrics, has_trajectory}
    Falls back to results/auto-design/ index when workspace strategy.json is absent.
    """
    results_index = _build_results_index(repo_root) if repo_root else {}

    agents = []
    for sol_dir in sorted(workspace.iterdir()):
        if not sol_dir.is_dir():
            continue
        traj_path = sol_dir / "trajectory.csv"
        strategy_path = sol_dir / "strategy.json"
        orig_path = sol_dir / "strategy_original.json"
        # output.json = raw fanout-materialised agent proposal (always present)
        output_path = sol_dir / "output.json"

        if traj_path.exists():
            rows = read_trajectory(traj_path)
            metrics = final_metrics(rows)
            has_traj = True
            # Try workspace strategy.json first (written by eval_strategy.sh after fix),
            # then results index (matched by final sequence), then fall back to output.json
            final_seq = rows[-1].get("sequence", rows[-1].get("Current_Element", "")) if rows else ""
            strategy = (load_strategy(strategy_path)
                        or results_index.get(final_seq)
                        or load_strategy(output_path))
        else:
            metrics = final_metrics([])
            has_traj = False
            strategy = load_strategy(strategy_path) or load_strategy(output_path)

        original = load_strategy(orig_path) or load_strategy(output_path)

        agents.append({
            "sol_id": sol_dir.name,
            "strategy": strategy,
            "strategy_original": original,
            "metrics": metrics,
            "has_trajectory": has_traj,
        })

    # Sort by log_gap descending
    agents.sort(key=lambda a: a["metrics"]["log_gap"], reverse=True)
    return agents


def load_baselines(repo_root: Path) -> List[Dict]:
    """Load all MHB baseline trajectories from agenticCRE-obj-functions."""
    baselines = []
    for label, rel_path in _BASELINE_PATHS.items():
        path = repo_root / rel_path
        if path.exists():
            rows = read_trajectory(path)
            m = final_metrics(rows)
            baselines.append({"label": label, "path": str(path), **m})
        else:
            baselines.append({"label": label, "path": str(path),
                               "rounds": 0, "T": 0.0, "B": 0.0, "tb_ratio": 0.0,
                               "log_gap": 0.0, "error": "file not found"})
    baselines.sort(key=lambda b: b["log_gap"], reverse=True)
    return baselines


# ── Report generation ─────────────────────────────────────────────────────────

def write_report(log_dir: Path, repo_root: Path, output_path: Path) -> None:
    stdout_log = log_dir / "stdout.log"
    run_id = parse_run_id(stdout_log) or "unknown"
    job_id = parse_job_id(stdout_log) or "unknown"

    # Load workspace data
    workspace = find_workspace_dir(repo_root, run_id)
    if workspace is None:
        print(f"[report] ERROR: workspace not found for run_id={run_id}", file=sys.stderr)
        agents = []
    else:
        agents = load_agents(workspace, repo_root=repo_root)

    baselines = load_baselines(repo_root)
    best_baseline = baselines[0] if baselines else None

    lines = []

    # ── Header ────────────────────────────────────────────────────────────────
    lines += [
        f"# AutoDesign Run Report: MHB Fanout Evaluation",
        f"",
        f"**Run ID:** `{run_id}`  ",
        f"**SLURM Job:** {job_id}  ",
        f"**Log dir:** `{log_dir}`  ",
        f"",
    ]

    # ── Agent strategies ──────────────────────────────────────────────────────
    lines += [
        "## Agent Strategies",
        "",
        "Seed values shown are the **externally assigned** seeds (overriding the LLM's proposal).",
        "The `seed_original` column shows what the LLM proposed.",
        "",
        "| # | Objective | ε / top_k / β | seed_type | seed | n_steps | priority |",
        "|---|-----------|--------------|-----------|------|---------|----------|",
    ]
    for i, a in enumerate(agents):
        s = a["strategy"]
        so = a["strategy_original"]
        obj = s.get("objective", "?")
        hp = (
            f"ε={s['ratio_epsilon']}" if s.get("ratio_epsilon") is not None else
            f"top_k={s['min_gap_top_k']}" if s.get("min_gap_top_k") is not None else
            f"β={s['bending_factor']}" if s.get("bending_factor") is not None else
            "—"
        )
        seed_type = s.get("seed_type", "?")
        seed = s.get("seed_value", "?")
        seed_orig = so.get("seed_value", "?")
        seed_cell = f"{seed}" if seed == seed_orig else f"{seed} _(LLM proposed {seed_orig})_"
        n = s.get("n_steps", "?")
        pri = s.get("priority", "?")
        lines.append(f"| {i+1} | `{obj}` | {hp} | {seed_type} | {seed_cell} | {n} | {pri} |")

    lines.append("")

    # ── Final metrics ─────────────────────────────────────────────────────────
    lines += [
        "## Final Metrics",
        "",
    ]
    if best_baseline:
        b_lg = best_baseline["log_gap"]
        b_tb = best_baseline["tb_ratio"]
        lines += [
            f"Best ISM baseline: **{best_baseline['label']}** — "
            f"log_gap={b_lg:.3f}, T/B={b_tb:.2f}×",
            "",
        ]

    lines += [
        "| # | Objective | seed | Rounds | T | B | T/B | log_gap | vs baseline |",
        "|---|-----------|------|--------|---|---|-----|---------|-------------|",
    ]
    for i, a in enumerate(agents):
        m = a["metrics"]
        s = a["strategy"]
        obj = s.get("objective", "?")
        seed = s.get("seed_value", "?")
        rounds = m["rounds"]
        T = m["T"]
        B = m["B"]
        tb = m["tb_ratio"]
        lg = m["log_gap"]
        if best_baseline and b_lg > 0:
            pct = (lg / b_lg) * 100
            vs = f"{pct:.0f}%"
            marker = " ✓ NEW BEST" if lg > b_lg else ""
        else:
            vs = "—"
            marker = ""
        traj_note = "" if a["has_trajectory"] else " _(no traj)_"
        lines.append(
            f"| {i+1} | `{obj}` | {seed} | {rounds}{traj_note} "
            f"| {T:.3f} | {B:.3f} | {tb:.2f}× | {lg:.3f} | {vs}{marker} |"
        )
    lines.append("")

    # ── ISM baseline comparison table ─────────────────────────────────────────
    lines += [
        "## ISM Baseline Comparison",
        "",
        "All baselines: 100 steps, seed=42, from `agenticCRE-obj-functions`.",
        "",
        "| Objective | Rounds | T | B | T/B | log_gap | spec. score |",
        "|-----------|--------|---|---|-----|---------|-------------|",
    ]
    for b in baselines:
        err = b.get("error", "")
        if err:
            lines.append(f"| {b['label']} | — | — | — | — | — | _{err}_ |")
        else:
            lines.append(
                f"| {b['label']} | {b['rounds']} "
                f"| {b['T']:.3f} | {b['B']:.3f} | {b['tb_ratio']:.2f}× "
                f"| {b['log_gap']:.3f} | {b['specificity_score']:.3f} |"
            )
    lines.append("")

    # ── Pareto analysis ───────────────────────────────────────────────────────
    lines += [
        "## Pareto Analysis (Specificity vs Expression)",
        "",
        "| # | Objective | seed | log_gap | target_mean | spec. score | expr. score |",
        "|---|-----------|------|---------|-------------|-------------|-------------|",
    ]
    for i, a in enumerate(agents):
        m = a["metrics"]
        s = a["strategy"]
        lines.append(
            f"| {i+1} | `{s.get('objective','?')}` | {s.get('seed_value','?')} "
            f"| {m['log_gap']:.3f} | {m['T']:.3f} "
            f"| {m['specificity_score']:.3f} | {m['expression_score']:.3f} |"
        )
    lines.append("")

    # ── Top sequences ─────────────────────────────────────────────────────────
    lines += [
        "## Top Sequences",
        "",
    ]
    top = [a for a in agents if a["has_trajectory"]][:3]
    for i, a in enumerate(top):
        m = a["metrics"]
        s = a["strategy"]
        seq = m.get("final_sequence", "")
        lines += [
            f"### Rank {i+1}: `{s.get('objective','?')}` seed={s.get('seed_value','?')}",
            f"log_gap={m['log_gap']:.3f}, T={m['T']:.3f}, B={m['B']:.3f}, T/B={m['tb_ratio']:.2f}×",
            "",
            f"```",
            f"{seq}",
            f"```",
            "",
        ]

    # ── Key findings ──────────────────────────────────────────────────────────
    if agents and best_baseline:
        best_agent = agents[0]
        bm = best_agent["metrics"]
        bs = best_agent["strategy"]
        beat = bm["log_gap"] > best_baseline["log_gap"]
        gap_pct = (bm["log_gap"] / best_baseline["log_gap"] * 100) if best_baseline["log_gap"] > 0 else 0

        lines += [
            "## Key Findings",
            "",
        ]
        if beat:
            lines += [
                f"**AutoDesign found a new best sequence.** "
                f"Agent #{1} (`{bs.get('objective')}`, seed={bs.get('seed_value')}) "
                f"achieved log_gap={bm['log_gap']:.3f} vs baseline {best_baseline['log_gap']:.3f} "
                f"({gap_pct:.0f}% of baseline).",
                "",
            ]
        else:
            lines += [
                f"**No agent beat the best ISM baseline** "
                f"(log_gap={best_baseline['log_gap']:.3f}, {best_baseline['label']}).  ",
                f"Best agent: `{bs.get('objective')}` seed={bs.get('seed_value')} — "
                f"log_gap={bm['log_gap']:.3f} ({gap_pct:.0f}% of baseline).",
                "",
            ]

        # Check diversity
        objectives = [a["strategy"].get("objective", "?") for a in agents if a["has_trajectory"]]
        seeds = [a["strategy"].get("seed_value", "?") for a in agents if a["has_trajectory"]]
        unique_obj = len(set(objectives))
        unique_seeds = len(set(seeds))
        lines += [
            f"**Diversity:** {unique_obj} unique objective(s), {unique_seeds} unique seed(s) "
            f"across {len([a for a in agents if a['has_trajectory']])} evaluated agents.",
            "",
        ]

    output_path.write_text("\n".join(lines))
    print(f"[report] Written to {output_path}")


# ── CLI ───────────────────────────────────────────────────────────────────────

def main():
    p = argparse.ArgumentParser(description="Generate AutoDesign post-run report")
    p.add_argument("--log-dir", required=True,
                   help="Path to the run log directory (contains stdout.log)")
    p.add_argument("--output", default=None,
                   help="Output markdown file (default: <log-dir>/report.md)")
    args = p.parse_args()

    log_dir = Path(args.log_dir).resolve()
    if not log_dir.exists():
        print(f"ERROR: log-dir not found: {log_dir}", file=sys.stderr)
        sys.exit(1)

    repo_root = Path(__file__).resolve().parents[2]
    output_path = Path(args.output) if args.output else log_dir / "report.md"

    write_report(log_dir, repo_root, output_path)


if __name__ == "__main__":
    main()
