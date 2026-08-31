#!/usr/bin/env python3
"""POST-HOC analyses. Everything here was decided AFTER the results were seen.

PLAN.md was committed before any arm ran and its rules are evaluated by
collect.py. This file is separate on purpose: none of it is pre-registered, and
it must not be read as if it were. Each block says what question it answers and
why the pre-registered rule did not answer it.

    posthoc.py [--runs DIR] [--out DIR]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
LADDER = ["1", "2", "4", "6", "10", "20", "hard"]
LEVELS = ["easy", "moderate", "hard"]
# Two-sided 95% critical values for a paired t on n starts (df = n-1).
T_CRIT = {2: 12.706, 3: 4.303, 4: 3.182, 5: 2.776}


def mechanism_gate_all_levels(t: pd.DataFrame) -> dict:
    """PLAN.md 4.2 applied to EASY and MODERATE as well as HARD.

    The pre-registered gate is HARD-only, because HARD is where the targets
    conflict and where a rescue is the point. Running it on the other two levels
    is a post-hoc extension, reported as one.
    """
    out = {}
    for level in LEVELS:
        g = t[(t.level == level) & (t.start_index == 0)].set_index("beta_label")
        if not {"1", "6"} <= set(g.index):
            out[level] = {"reason": "missing arms"}
            continue
        t1 = json.loads(g.loc["1", "per_target_T"])
        t6 = json.loads(g.loc["6", "per_target_T"])
        weak = min(t1, key=t1.get)
        rise = t6[weak] - t1[weak]
        d_bal = float(g.loc["6", "balance"]) - float(g.loc["1", "balance"])
        out[level] = {
            "weak_target_at_beta1": weak,
            "T_weak_beta1": t1[weak], "T_weak_beta6": t6[weak],
            "rise": rise, "G1_rise_over_0.05": bool(rise > 0.05),
            "balance_beta1": float(g.loc["1", "balance"]),
            "balance_beta6": float(g.loc["6", "balance"]),
            "dBalance": d_bal, "G2_balance_rose": bool(d_bal > 0),
            "admitted": bool(rise > 0.05 and d_bal > 0),
            "per_target_T_beta1": t1, "per_target_T_beta6": t6,
        }
    return out


def weak_target_identity_flip(t: pd.DataFrame, probe_json: Path) -> dict:
    """Which target is the weak one, at the start and after optimizing?

    The soft-min exists to stop the optimizer abandoning a hard target. If the
    weak target at the END is a DIFFERENT one from the weak target at the START,
    the optimizer went tall in the initially-hard target and left the
    initially-easy one behind -- the failure mode, with the roles swapped. No
    pre-registered rule looks for this; it was visible in the results.
    """
    probe = json.loads(probe_json.read_text()) if probe_json.exists() else {}
    out = {}
    for level in LEVELS:
        start_T = (probe.get("softmin_check", {}).get(level, {})
                   .get("start_per_target_T"))
        if not start_T:
            continue
        start_weak = min(start_T, key=start_T.get)
        per_beta = {}
        g = t[(t.level == level) & (t.start_index == 0)].set_index("beta_label")
        for b in LADDER:
            if b not in g.index:
                continue
            end_T = json.loads(g.loc[b, "per_target_T"])
            end_weak = min(end_T, key=end_T.get)
            per_beta[b] = {
                "end_weak": end_weak,
                "flipped": end_weak != start_weak,
                "T": {k: round(v, 4) for k, v in end_T.items()},
            }
        out[level] = {
            "start_per_target_T": {k: round(v, 4) for k, v in start_T.items()},
            "start_weak": start_weak,
            "by_beta": per_beta,
            "n_flipped": sum(1 for v in per_beta.values() if v["flipped"]),
            "n_arms": len(per_beta),
        }
    return out


def paired_across_starts(t: pd.DataFrame) -> dict:
    """Paired comparison of the replicated betas on HARD, over starts s0/s1/s2.

    Why this and not the pre-registered rule: PLAN.md 4.5 compares the ladder's
    RANGE against the across-start SD. That answers "does anything vary with
    beta", not "is the argmax located reliably", and the plateau rule needs the
    argmax. Pairing by start removes the start-to-start level differences and is
    the more powerful test of a specific beta-vs-beta contrast. Only betas
    1, 6 and hard were replicated, so only those contrasts exist.

    n=3, so the t interval is wide and reported as such rather than rounded to a
    verdict.
    """
    rep = t[(t.level == "hard") & (t.beta_label.isin(["1", "6", "hard"]))]
    by_beta = {}
    for b in ["1", "6", "hard"]:
        s = rep[rep.beta_label == b].set_index("start_index")["min_T"]
        by_beta[b] = {int(k): float(v) for k, v in s.items()}
    starts = sorted(set.intersection(*[set(v) for v in by_beta.values()]))
    out = {"starts": starts, "min_T_by_beta_and_start": by_beta, "contrasts": {}}
    for a, c in (("6", "1"), ("hard", "1"), ("hard", "6")):
        d = np.array([by_beta[a][s] - by_beta[c][s] for s in starts])
        n = len(d)
        mean = float(d.mean())
        sd = float(d.std(ddof=1)) if n > 1 else float("nan")
        se = sd / np.sqrt(n) if n > 1 else float("nan")
        tcrit = T_CRIT.get(n, float("nan"))
        out["contrasts"][f"{a}_minus_{c}"] = {
            "per_start_diff": [round(float(x), 4) for x in d],
            "mean_diff": mean,
            "sd": sd,
            "se": se,
            "ci95": [mean - tcrit * se, mean + tcrit * se] if n > 1 else None,
            "t": mean / se if n > 1 and se > 0 else None,
            "same_sign_on_all_starts": bool(np.all(d > 0) or np.all(d < 0)),
            "n_starts": n,
            # Starts per arm for 80% power at alpha=0.05 to detect THIS
            # contrast's observed effect, given its observed SD. PLAN.md 4.5
            # computes one number from the ladder RANGE; that answers a
            # different question and is far too optimistic for the specific
            # contrast that decides whether beta can be raised above 6.
            "n_starts_for_80pct_power": (
                int(np.ceil(16.0 * sd ** 2 / mean ** 2))
                if n > 1 and mean != 0 else None
            ),
        }
    return out


def difficulty_axis_start0_only(runs_dir: Path) -> dict:
    """Re-run the axis correlation on start 0 ONLY.

    collect.py pools every arm at a level, which gives HARD 13 runs across three
    start sequences against 7 single-start runs for the other two levels. Level
    differences between starts add a shared component to the pooled correlation,
    so the pooled numbers are not comparable between levels. This restricts all
    three levels to the 7 start-0 arms.
    """
    out = {}
    for level in LEVELS:
        a_all, b_all, n = [], [], 0
        names: list[str] = []
        for beta in LADDER:
            f = runs_dir / f"{level}_beta{beta}_s0" / "per_round_targets.csv"
            if not f.exists():
                continue
            d = pd.read_csv(f)
            cols = [c for c in d.columns if c.startswith("T[")]
            if len(cols) != 2:
                continue
            names = cols
            a_all += d[cols[0]].tolist()
            b_all += d[cols[1]].tolist()
            n += 1
        if n == 0:
            continue
        out[level] = {
            "n_runs": n, "n_points": len(a_all), "targets": names,
            "pearson_r": float(np.corrcoef(a_all, b_all)[0, 1]),
        }
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--runs", default=str(HERE / "outputs" / "runs"))
    ap.add_argument("--out", default=str(HERE / "outputs"))
    args = ap.parse_args(argv)

    outdir = Path(args.out)
    t = pd.read_csv(outdir / "results.csv")

    res = {
        "NOTE": (
            "POST-HOC. None of this was pre-registered; PLAN.md's rules are in "
            "verdict.json. Read these as analyses chosen after seeing the data."
        ),
        "mechanism_gate_all_levels": mechanism_gate_all_levels(t),
        "weak_target_identity_flip": weak_target_identity_flip(
            t, outdir / "probe" / "probe.json"
        ),
        "paired_across_starts_hard": paired_across_starts(t),
        "difficulty_axis_start0_only": difficulty_axis_start0_only(Path(args.runs)),
    }
    (outdir / "posthoc.json").write_text(json.dumps(res, indent=2, default=str))
    print(json.dumps(res, indent=2, default=str))
    print(f"\nwrote {outdir/'posthoc.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
