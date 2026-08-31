#!/usr/bin/env python3
"""Collect the beta sweep and apply the PRE-REGISTERED rules from PLAN.md.

Every threshold here is transcribed from PLAN.md section 4, which was committed
before the first arm ran (commit c21305d). The rules are evaluated
mechanically so the verdict cannot drift toward whatever the data happened to
show.

Writes results.csv, verdict.json and a markdown table to stdout.

    collect.py [--runs DIR] [--out DIR]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent

# --- transcribed from PLAN.md section 4 -------------------------------------
BETA_LADDER = ["1", "2", "4", "6", "10", "20", "hard"]
GRID_LEVELS = ["easy", "moderate", "hard"]
PLATEAU_TOL_FRAC = 0.05          # 4.1: tau_d = 0.05 * M*_d
G1_MIN_RISE = 0.05               # 4.2: weak target's absolute T rise, beta 1 -> 6
COST_LOW = ["1", "2"]            # 4.3
COST_HIGH = ["10", "20", "hard"]
COST_MIN_LEVELS = 2
STALL_MIN_LEVELS = 2             # 4.4
INCONCLUSIVE_FACTOR = 2.0        # 4.5: R_HARD <= 2 * s_hard
POWER_CONST = 16.0               # 4.5: n >= 16 s^2 / delta^2 (80% power, alpha .05)
REPLICATION_BETAS = ["1", "6", "hard"]
REPLICATION_STARTS = [0, 1, 2]


def load(runs_dir: Path, arms_tsv: Path) -> tuple[pd.DataFrame, list[dict]]:
    arms = pd.read_csv(arms_tsv, sep="\t")
    rows, missing = [], []
    for r in arms.itertuples():
        d = runs_dir / f"{r.level}_beta{r.beta}_s{r.start_index}"
        f = d / "summary.json"
        if not f.exists():
            missing.append({"idx": int(r.idx), "level": r.level,
                            "beta": str(r.beta), "start_index": int(r.start_index),
                            "block": r.block, "reason": f"no summary.json in {d}"})
            continue
        s = json.loads(f.read_text())
        s["block"] = r.block
        s["arm_idx"] = int(r.idx)
        # Robustness readout. min_T above is measured on the run's PEAK-score
        # element, and the peak is selected by the arm's OWN soft-min score --
        # a different selection rule at each beta. That is the right primary
        # readout (the arm is the whole procedure, and the procedure returns its
        # peak), but the conclusion should not depend on the choice. The
        # final-round element is selected identically for every arm, so
        # min_T_final_round is the check on that.
        pr = d / "per_round_targets.csv"
        if pr.exists():
            t = pd.read_csv(pr)
            last = t.iloc[-1]
            s["min_T_final_round"] = float(last["min_T"])
            s["balance_final_round"] = float(last["balance"])
            s["max_B_final_round"] = float(last["max_B"])
            s["n_rounds_in_trajectory"] = int(len(t) - 1)
        rows.append(s)
    return pd.DataFrame(rows), missing


def tidy(df: pd.DataFrame) -> pd.DataFrame:
    keep = [
        "arm_idx", "block", "level", "beta_label", "hard_min", "start_index",
        "rounds_run", "min_T", "max_T", "balance", "max_B", "mean_B",
        "start_min_T", "start_max_T", "start_balance", "start_max_B",
        "softmin_best_score", "peak_round", "n_flat_rounds",
        "trailing_flat_rounds", "n_improving_rounds", "score_total_delta",
        "oracle_calls_design", "oracle_calls_expected", "wall_s", "s_per_round",
        "weak_target", "gpu", "peak_gpu_gb", "shipped_vs_rescore_max_abs_diff",
        "slurm_job_id", "min_T_final_round", "balance_final_round",
        "max_B_final_round", "n_rounds_in_trajectory",
    ]
    out = df[[c for c in keep if c in df.columns]].copy()
    out["per_target_T"] = df["per_target_T"].apply(json.dumps)
    out["dT_min"] = out["min_T"] - out["start_min_T"]
    out["dBalance"] = out["balance"] - out["start_balance"]
    out["beta_rank"] = out["beta_label"].map({b: i for i, b in enumerate(BETA_LADDER)})
    return out.sort_values(["level", "start_index", "beta_rank"]).reset_index(drop=True)


def _grid(df: pd.DataFrame, level: str) -> pd.DataFrame:
    """The start-0 ladder for one difficulty level, ordered by the beta ladder."""
    g = df[(df.level == level) & (df.start_index == 0)]
    return g.set_index("beta_label").reindex(
        [b for b in BETA_LADDER if b in set(g.beta_label)]
    )


def plateau(df: pd.DataFrame, col: str = "min_T") -> dict:
    """PLAN.md 4.1. Smallest beta within tau of the best min_T, with no later
    arm exceeding it by more than tau.

    ``col`` is the readout. The pre-registered rule uses ``min_T`` (peak
    element); ``min_T_final_round`` re-runs the same rule on an element selected
    identically for every arm, as a robustness check on the peak selection.
    """
    out: dict = {"per_level": {}, "beta_star": None,
                 "tolerance_frac": PLATEAU_TOL_FRAC, "readout": col}
    stars = []
    for level in GRID_LEVELS:
        g = _grid(df, level)
        if g.empty or col not in g.columns or g[col].isna().any():
            out["per_level"][level] = {"beta_star": None,
                                       "reason": "incomplete ladder"}
            continue
        M = g[col].to_dict()
        order = list(g.index)
        M_star = max(M.values())
        tau = PLATEAU_TOL_FRAC * M_star
        chosen = None
        for i, b in enumerate(order):
            if M[b] < M_star - tau:
                continue
            if any(M[b2] > M[b] + tau for b2 in order[i + 1:]):
                continue
            chosen = b
            break
        out["per_level"][level] = {
            "beta_star": chosen,
            "M_star": M_star,
            "tau": tau,
            "readout_by_beta": M,
            "range_min_T": max(M.values()) - min(M.values()),
        }
        if chosen is not None:
            stars.append(chosen)
    if stars and len(stars) == len(GRID_LEVELS):
        # beta* = the largest per-level beta*, by ladder position.
        out["beta_star"] = max(stars, key=lambda b: BETA_LADDER.index(b))
    return out


def mechanism_gate(df: pd.DataFrame) -> dict:
    """PLAN.md 4.2. G1: the weak target's own T rises 1 -> 6 by > 0.05.
    G2: balance rises. Both required for a 'rescue' claim."""
    g = _grid(df, "hard")
    res: dict = {"admitted": False, "G1": None, "G2": None}
    if not {"1", "6"} <= set(g.index):
        res["reason"] = "hard-level beta=1 or beta=6 missing"
        return res
    t1 = json.loads(g.loc["1", "per_target_T"])
    t6 = json.loads(g.loc["6", "per_target_T"])
    weak = min(t1, key=t1.get)
    rise = t6[weak] - t1[weak]
    d_bal = float(g.loc["6", "balance"]) - float(g.loc["1", "balance"])
    res.update({
        "weak_target_at_beta1": weak,
        "T_weak_beta1": t1[weak],
        "T_weak_beta6": t6[weak],
        "rise": rise,
        "threshold": G1_MIN_RISE,
        "G1": bool(rise > G1_MIN_RISE),
        "balance_beta1": float(g.loc["1", "balance"]),
        "balance_beta6": float(g.loc["6", "balance"]),
        "dBalance": d_bal,
        "G2": bool(d_bal > 0),
        "per_target_T_beta1": t1,
        "per_target_T_beta6": t6,
    })
    res["admitted"] = bool(res["G1"] and res["G2"])
    # Full weak-target trajectory across the ladder, so the gate's answer can be
    # read against the whole axis rather than one pair.
    res["T_weak_by_beta"] = {}
    for b in g.index:
        tt = json.loads(g.loc[b, "per_target_T"])
        res["T_weak_by_beta"][b] = tt.get(weak)
    return res


def cost_gate(df: pd.DataFrame) -> dict:
    """PLAN.md 4.3. max_B higher at high beta than at low beta on >= 2 levels."""
    per_level, hits = {}, 0
    for level in GRID_LEVELS:
        g = _grid(df, level)
        lo = [float(g.loc[b, "max_B"]) for b in COST_LOW if b in g.index]
        hi = [float(g.loc[b, "max_B"]) for b in COST_HIGH if b in g.index]
        if not lo or not hi:
            per_level[level] = {"verdict": None, "reason": "missing arms"}
            continue
        rose = float(np.mean(hi)) > float(np.mean(lo))
        per_level[level] = {
            "mean_max_B_low_beta": float(np.mean(lo)),
            "mean_max_B_high_beta": float(np.mean(hi)),
            "delta": float(np.mean(hi) - np.mean(lo)),
            "rose": bool(rose),
            "max_B_by_beta": {b: float(g.loc[b, "max_B"]) for b in g.index},
        }
        hits += int(rose)
    return {"admitted": hits >= COST_MIN_LEVELS, "levels_rising": hits,
            "min_levels": COST_MIN_LEVELS, "per_level": per_level}


def stall_gate(df: pd.DataFrame) -> dict:
    """PLAN.md 4.4. hard arm has strictly more flat rounds than beta=6 on >= 2 levels."""
    per_level, hits = {}, 0
    for level in GRID_LEVELS:
        g = _grid(df, level)
        if not {"hard", "6"} <= set(g.index):
            per_level[level] = {"verdict": None, "reason": "missing arms"}
            continue
        fh = int(g.loc["hard", "n_flat_rounds"])
        f6 = int(g.loc["6", "n_flat_rounds"])
        per_level[level] = {
            "flat_rounds_hard": fh,
            "flat_rounds_beta6": f6,
            "hard_stalls_more": bool(fh > f6),
            "flat_rounds_by_beta": {b: int(g.loc[b, "n_flat_rounds"]) for b in g.index},
            "trailing_flat_by_beta": {
                b: int(g.loc[b, "trailing_flat_rounds"]) for b in g.index
            },
        }
        hits += int(fh > f6)
    return {"admitted": hits >= STALL_MIN_LEVELS, "levels_stalling": hits,
            "min_levels": STALL_MIN_LEVELS, "per_level": per_level}


def inconclusiveness(df: pd.DataFrame, plateau_res: dict) -> dict:
    """PLAN.md 4.5. Across-start SD vs the beta range on the HARD level."""
    rep = df[(df.level == "hard") & (df.beta_label.isin(REPLICATION_BETAS))]
    per_beta, sds = {}, []
    for b in REPLICATION_BETAS:
        vals = rep[rep.beta_label == b].sort_values("start_index")
        got = {int(r.start_index): float(r.min_T) for r in vals.itertuples()}
        per_beta[b] = {"min_T_by_start": got, "n_starts": len(got)}
        if len(got) >= 2:
            # ddof=1: a sample SD over the starts actually run.
            sd = float(np.std(list(got.values()), ddof=1))
            per_beta[b]["sd"] = sd
            per_beta[b]["mean"] = float(np.mean(list(got.values())))
            sds.append(sd)
    if not sds:
        return {"resolvable": None, "reason": "no replicated beta has >= 2 starts",
                "per_beta": per_beta}
    # Pool as the root-mean-square of the per-beta SDs (equal n per group).
    s_hard = float(np.sqrt(np.mean(np.square(sds))))
    R_hard = plateau_res["per_level"].get("hard", {}).get("range_min_T")
    out = {
        "per_beta": per_beta,
        "s_hard_pooled": s_hard,
        "R_hard": R_hard,
        "factor": INCONCLUSIVE_FACTOR,
    }
    if R_hard is None:
        out["resolvable"] = None
        out["reason"] = "hard ladder incomplete, no R_hard"
        return out
    out["resolvable"] = bool(R_hard > INCONCLUSIVE_FACTOR * s_hard)
    out["n_starts_for_80pct_power"] = (
        None if R_hard <= 0 else
        int(np.ceil(POWER_CONST * s_hard ** 2 / R_hard ** 2))
    )
    return out


def difficulty_axis_check(runs_dir: Path, arms_tsv: Path) -> dict:
    """Validate the difficulty axis from the trajectories, not from one point.

    The design calls EASY "co-expressing" and HARD "unrelated germ layers" on
    biological grounds, and the start sequence agrees (balance 0.939 / 0.667 /
    0.542). That is one sequence. Every run also produced 41 sequences with a T
    for each target, so the across-sequence correlation between the two targets
    is available for free: strongly positive means the oracle cannot separate
    them (a design that raises one raises the other), near zero or negative
    means raising one costs the other. That is what "difficulty" has to mean for
    beta to matter at all.

    Pooled over every arm at a level, so it is not a property of one beta.
    """
    arms = pd.read_csv(arms_tsv, sep="\t")
    out: dict = {}
    for level in ["easy", "moderate", "hard"]:
        pairs: list[tuple[float, float]] = []
        n_runs = 0
        names: list[str] = []
        for r in arms[arms.level == level].itertuples():
            f = runs_dir / f"{level}_beta{r.beta}_s{r.start_index}" / \
                "per_round_targets.csv"
            if not f.exists():
                continue
            t = pd.read_csv(f)
            cols = [c for c in t.columns if c.startswith("T[")]
            if len(cols) != 2:
                continue
            names = cols
            pairs.extend(zip(t[cols[0]].tolist(), t[cols[1]].tolist()))
            n_runs += 1
        if len(pairs) < 3:
            out[level] = {"n_runs": n_runs, "reason": "too few points"}
            continue
        a = np.array([p[0] for p in pairs])
        b = np.array([p[1] for p in pairs])
        out[level] = {
            "n_runs_pooled": n_runs,
            "n_points": int(len(a)),
            "targets": names,
            "pearson_r": float(np.corrcoef(a, b)[0, 1]),
        }
    return out


def score_ordering_contrast(df: pd.DataFrame) -> dict:
    """What ranking on the swept score WOULD have said, per level.

    Recorded to show the ordering the soft-min score produces is an artifact of
    beta rather than a design result. Never used to choose beta.
    """
    out = {}
    for level in GRID_LEVELS + ["k3"]:
        g = _grid(df, level)
        if g.empty:
            continue
        out[level] = {
            "by_softmin_score": list(
                g["softmin_best_score"].sort_values(ascending=False).index
            ),
            "by_min_T": list(g["min_T"].sort_values(ascending=False).index),
            "softmin_score_by_beta": {
                b: float(g.loc[b, "softmin_best_score"]) for b in g.index
            },
        }
    return out


def markdown_table(t: pd.DataFrame) -> str:
    cols = ["level", "beta_label", "start_index", "min_T", "max_T", "balance",
            "max_B", "peak_round", "n_flat_rounds", "softmin_best_score",
            "s_per_round"]
    hdr = ["level", "beta", "start", "min(T_k)", "max(T_k)", "balance",
           "max(B)", "peak rd", "flat rds", "soft-min score", "s/round"]
    lines = ["| " + " | ".join(hdr) + " |",
             "|" + "|".join(["---"] * len(hdr)) + "|"]
    for r in t.itertuples():
        vals = []
        for c in cols:
            v = getattr(r, c)
            vals.append(f"{v:.4f}" if isinstance(v, float) else str(v))
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--runs", default=str(HERE / "outputs" / "runs"))
    ap.add_argument("--out", default=str(HERE / "outputs"))
    ap.add_argument("--arms", default=str(HERE / "arms.tsv"))
    args = ap.parse_args(argv)

    df, missing = load(Path(args.runs), Path(args.arms))
    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)

    if df.empty:
        print(f"no completed arms found under {args.runs}")
        print(f"missing: {len(missing)}")
        (outdir / "verdict.json").write_text(
            json.dumps({"n_arms_found": 0, "missing": missing}, indent=2)
        )
        return 1

    t = tidy(df)
    t.to_csv(outdir / "results.csv", index=False)

    plateau_res = plateau(t)
    verdict = {
        "n_arms_expected": len(pd.read_csv(args.arms, sep="\t")),
        "n_arms_found": int(len(t)),
        "missing_arms": missing,
        "budget_integrity": {
            "all_arms_hit_expected_oracle_calls": bool(
                (t["oracle_calls_design"] == t["oracle_calls_expected"]).all()
            ),
            "rounds_run_values": sorted(set(int(x) for x in t["rounds_run"])),
            "max_shipped_vs_rescore_diff": float(
                t["shipped_vs_rescore_max_abs_diff"].max()
            ),
            "gpus_used": sorted(set(str(x) for x in t["gpu"].dropna())),
        },
        "plateau": plateau_res,
        # Same rule, on an element selected identically for every arm. If this
        # disagrees with `plateau`, the recommendation depends on the peak
        # selection and the write-up must say so.
        "plateau_final_round_robustness": plateau(t, col="min_T_final_round"),
        "mechanism_gate": mechanism_gate(t),
        "cost_gate": cost_gate(t),
        "stall_gate": stall_gate(t),
        "inconclusiveness": inconclusiveness(t, plateau_res),
        "difficulty_axis_check": difficulty_axis_check(Path(args.runs),
                                                       Path(args.arms)),
        "score_ordering_contrast": score_ordering_contrast(t),
    }
    (outdir / "verdict.json").write_text(json.dumps(verdict, indent=2, default=str))

    print(markdown_table(t))
    print()
    print(json.dumps({k: v for k, v in verdict.items()
                      if k not in ("score_ordering_contrast",)},
                     indent=2, default=str))
    print(f"\nwrote {outdir/'results.csv'} and {outdir/'verdict.json'}")
    if missing:
        print(f"\nCOVERAGE GAP: {len(missing)} of {verdict['n_arms_expected']} "
              f"arms have no summary.json")
        for m in missing:
            print(f"  - idx {m['idx']}: {m['level']} beta={m['beta']} "
                  f"start={m['start_index']} ({m['block']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
