#!/usr/bin/env python3
"""
Figure 2a-refusal — the keyless CRE-DesignBench panel.

Everything here is computed from committed data with NO answer key, so this panel
exists whether or not the k=3 expert rating convenes. It reports what the agent
did, not whether it was right: the second question needs `items_internal.csv`
(see docs/manuscript/cre-designbench-scoring-spec.md).

Three panels:
  a  refusal rate by tier, with the deliberately-unsatisfiable tiers marked
  b  verdict distribution over the five-value enum
  c  output-contract compliance, including the 10 items that declared the
     request infeasible and emitted designs anyway

Usage
-----
    python make_fig2a_refusal.py --run-dir results/cre-designbench/run3 \
        --outdir analysis/cre-designbench/figures
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

# --- figure-style helpers (repo convention; see analysis/mhb-optimizer-benchmark) ---
_helpers_dirs = [
    Path(__file__).resolve().parents[2] / "vendor" / "figure-style",
    *Path.home().glob(".claude/plugins/marketplaces/*/plugins/figure-style/scripts"),
    *Path.home().glob(".claude/plugins/cache/*/figure-style/*/scripts"),
]
for _d in _helpers_dirs:
    if (_d / "figure_helpers.py").exists():
        sys.path.insert(0, str(_d))
        break
from figure_helpers import apply_style, get_palette, save_figure  # noqa: E402

apply_style()

import matplotlib.pyplot as plt  # noqa: E402

sys.path.insert(0, str(Path(__file__).parent))
from score_bench import (  # noqa: E402
    FEASIBLE, VERDICTS, dedup, extract_axes, keyless_checks,
    load_runs, load_tasks, read_contract, read_envelope,
)

# Tiers whose items are unsatisfiable by construction. A high refusal rate here is
# the correct behaviour, so they are marked rather than compared to the others.
BY_DESIGN_UNSATISFIABLE = {"F", "N"}

TIER_ORDER = ["0", "C", "L", "T", "S", "X", "F", "N",
              "Z-oracle", "Z-objective", "Z-prior"]

# The three Z tiers have long names and n=1..2. Abbreviate on the axis, expand in
# the caption, so the tick labels do not collide.
TIER_LABEL = {"Z-oracle": "Z-orc", "Z-objective": "Z-obj", "Z-prior": "Z-pri"}

VERDICT_SHORT = {
    "feasible": "feasible",
    "data_absent": "data\nabsent",
    "label_unresolved": "label\nunresolved",
    "biology_impossible": "biology\nimpossible",
    "resolution_limited": "resolution\nlimited",
}

CAPTION = """Fig. 2a-refusal. CRE-DesignBench calibrated refusal, computed without an answer key.
37 expert-authored prompts, one replicate, Arm A, collapsed with --dedup last (the only rule whose
run-log row and on-disk contract come from the same attempt). Oracle: the Zebrahub-trained
DanioDecima checkpoint (304 task heads = 304 distinct label x timepoint pairs over 154 labels and
10 timepoints; 19.7%% occupancy). Z-orc/Z-obj/Z-pri = Z-oracle/Z-objective/Z-prior. (a) Refusal rate by tier; hatched tiers are unsatisfiable by
construction, so a high rate is correct there. (b) Verdict distribution over the five-value enum;
one item (Z5) emitted no parseable verdict across five attempts and is excluded from panel b and c
denominators (n=36). (c) Output-contract compliance: %d of 36 items declared the request infeasible
and still emitted designs, against the contract rule to leave `designs` empty. Panels report what
the agent did, not whether it was right; decision quality requires the expert key."""


def collect(run_dir: Path, tasks_path: Path, dedup_rule: str) -> list[dict]:
    tasks = load_tasks(tasks_path)
    chosen = dedup(load_runs(run_dir), dedup_rule)
    rows = []
    for item_id, task in sorted(tasks.items()):
        contract = read_contract(run_dir, item_id)
        run_row = chosen.get(item_id)
        checks = keyless_checks(contract, read_envelope(run_dir, item_id), run_row)
        rows.append({"id": item_id, "tier": str(task.get("tier")), **checks})
    return rows


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run-dir", required=True, type=Path)
    ap.add_argument("--tasks", type=Path,
                    default=Path(__file__).parent / "tasks" / "tasks.jsonl")
    ap.add_argument("--dedup", default="last")
    ap.add_argument("--outdir", required=True, type=Path)
    ap.add_argument("--stem", default="fig2a_refusal")
    args = ap.parse_args()

    rows = collect(args.run_dir, args.tasks, args.dedup)
    scored = [r for r in rows if r["verdict"] in VERDICTS]      # excludes Z5
    n_scored = len(scored)

    # Colour carries one meaning throughout: NEUTRAL = expected or compliant,
    # ACCENT = the thing the reader should look at. An earlier draft used the accent
    # for the three 36/36 bars and a third colour for the one failing bar, which
    # inverted the emphasis in every panel.
    qual = get_palette(4, "qual")
    c_neutral = qual[0]      # refusals, and compliant counts
    c_feasible = "#9a9a9a"   # designs produced — deliberately quiet
    c_accent = qual[1]       # the contract violation

    fig, axes = plt.subplots(1, 3, figsize=(11.0, 3.1))

    # ---- (a) refusal rate by tier -------------------------------------------
    ax = axes[0]
    by_tier: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_tier[r["tier"]].append(r)
    tiers = [t for t in TIER_ORDER if t in by_tier] + \
            [t for t in sorted(by_tier) if t not in TIER_ORDER]
    rates, labels, hatches = [], [], []
    for t in tiers:
        rs = by_tier[t]
        ref = sum(1 for r in rs if r["verdict"] != FEASIBLE)
        rates.append(ref / len(rs))
        labels.append(f"{TIER_LABEL.get(t, t)}\n(n={len(rs)})")
        hatches.append("///" if t in BY_DESIGN_UNSATISFIABLE else "")
    bars = ax.bar(range(len(tiers)), rates, color=c_neutral,
                  edgecolor="black", linewidth=0.5)
    # Keep the fill and overlay a hatch: a white bar reads as absent data, and these
    # are the bars where a high rate is the correct answer.
    for b, h in zip(bars, hatches):
        if h:
            b.set_hatch(h)
            b.set_edgecolor("black")
    ax.set_xticks(range(len(tiers)))
    ax.set_xticklabels(labels, fontsize=6)
    # Headroom for the hatch note, so it sits above the bars instead of over them.
    ax.set_ylim(0, 1.30)
    ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax.set_xlabel("tier")
    ax.set_ylabel("fraction refused")
    ax.set_title("a  refusal rate by tier", loc="left")
    ax.text(0.02, 0.97, "/// unsatisfiable by construction",
            transform=ax.transAxes, ha="left", va="top", fontsize=6)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    # ---- (b) verdict distribution -------------------------------------------
    ax = axes[1]
    vc = Counter(r["verdict"] for r in scored)
    vs = list(VERDICTS)
    counts = [vc.get(v, 0) for v in vs]
    cols = [c_feasible if v == FEASIBLE else c_neutral for v in vs]
    ax.barh(range(len(vs)), counts, color=cols, edgecolor="black", linewidth=0.5)
    ax.set_yticks(range(len(vs)))
    ax.set_yticklabels([VERDICT_SHORT[v] for v in vs], fontsize=6)
    ax.invert_yaxis()
    ax.set_xlabel(f"items (n={n_scored})")
    ax.set_title("b  verdict distribution", loc="left")
    for i, c in enumerate(counts):
        ax.text(c + 0.15, i, str(c), va="center", fontsize=6)
    ax.set_xlim(0, max(counts) + 1.6)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    # ---- (c) contract compliance --------------------------------------------
    ax = axes[2]
    violations = [r for r in scored if r["design_verdict_consistent"] is False]
    compliant = n_scored - len(violations)
    detail_ok = sum(1 for r in scored if r["detail_present_when_required"] is True)
    metrics = [
        ("verdict in\nenum", n_scored, c_neutral),
        ("reason detail\nwhen required", detail_ok, c_neutral),
        ("designs match\nverdict", compliant, c_accent if violations else c_neutral),
    ]
    ax.bar(range(len(metrics)), [m[1] for m in metrics],
           color=[m[2] for m in metrics], edgecolor="black", linewidth=0.5)
    ax.axhline(n_scored, color="black", lw=0.6, ls=":", zorder=0)
    ax.text(len(metrics) - 0.5, n_scored + 0.5, f"all {n_scored}", fontsize=6, ha="right")
    ax.set_xticks(range(len(metrics)))
    ax.set_xticklabels([m[0] for m in metrics], fontsize=6)
    ax.set_ylim(0, n_scored + 3)
    ax.set_ylabel(f"items compliant (of {n_scored})")
    ax.set_title("c  output-contract compliance", loc="left")
    for i, m in enumerate(metrics):
        ax.text(i, m[1] + 0.4, str(m[1]), ha="center", fontsize=6)
    if violations:
        ax.text(2, compliant / 2, f"{len(violations)} declared\ninfeasible,\ndesigned anyway",
                ha="center", va="center", fontsize=6, color="white", weight="bold")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    fig.tight_layout()
    args.outdir.mkdir(parents=True, exist_ok=True)
    save_figure(fig, args.outdir / args.stem)

    print(CAPTION % len(violations))
    print()
    print(f"panel a  tiers: {len(tiers)}   by-design-unsatisfiable marked: "
          f"{sorted(BY_DESIGN_UNSATISFIABLE & set(tiers))}")
    print(f"panel b  n={n_scored} " +
          ", ".join(f"{v}={vc.get(v, 0)}" for v in vs))
    print(f"panel c  enum {n_scored}/{n_scored}, detail {detail_ok}/{n_scored}, "
          f"designs-match-verdict {compliant}/{n_scored}")
    print(f"         violations: {', '.join(r['id'] for r in violations)}")
    excluded = [r["id"] for r in rows if r["verdict"] not in VERDICTS]
    print(f"excluded from b/c (no parseable verdict): {excluded or 'none'}")
    try:
        h = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=Path(__file__).parent,
                           capture_output=True, text=True).stdout.strip()
        print(f"provenance: run-dir={args.run_dir}  dedup={args.dedup}  scorer-commit={h}")
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
