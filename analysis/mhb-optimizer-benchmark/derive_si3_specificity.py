#!/usr/bin/env python3
"""Re-derive every SI-3 arm from its own run artifact and write one table with provenance.

Independent re-derivation of PR #244. No value is hand-typed here: each arm's score,
activity and timing is read out of the file the run wrote, and the file path travels with
the row in the `source_file` column. `make_si3_specificity.py` draws only from the CSV this
script emits, so the figure cannot drift from the artifacts.

Two artifact roots are needed because the runs live in the worktrees that produced them:
  --refresh-root  agenticCRE-si3-refresh/.../outputs   (SA 1-proposal, AdaLead 60k, both FSP)
  --ledidi-root   agenticCRE-ledidi-fix/.../outputs    (Ledidi post-encoding-fix)
PR #244 also committed copies of three of these JSONs under sequences/; this script prefers
the raw run directory and falls back to the committed copy, which lets the fallback act as a
transcription check (`--check-committed` asserts the two agree).

ISM, batched SA and the compute ladder have no re-run: they come from the committed CSVs.

Every arm is n=1 -- one seed (42), one target (MHB @ 16 hpf), one scaffold (legacy chr4 +
EBFP cargo, no minimal promoter). The table carries no error bars because none were measured.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

# Wall-clock is reported two ways per arm and they are NOT interchangeable. `time_to_best_s`
# is when the reported score was first reached; `wall_total_s` is the whole run. Quoting a
# score from one operating point beside a wall-clock from the other is the confound that
# produced the retracted "55x slower" claim, so both columns exist and the figure labels
# which one it plots.
_BUDGET_FORWARD = "forward_pass"   # discrete search: budget counts oracle forward passes
_BUDGET_GRADIENT = "gradient_step"  # gradient methods: NO forward-pass-equivalent budget


_REPO_ROOT = Path(__file__).resolve().parents[2]


def _rel(p: Path) -> str:
    """Record provenance relative to the repo root, never machine-absolute.

    An absolute ``/hpc/.../github_repos/agenticCRE-<x>/...`` string pins this CSV to
    one machine AND to sibling worktrees that get pruned. Two rows already cited
    ``agenticCRE-figsi3``, which no longer holds the data. A path inside the repo
    becomes plainly repo-relative; a path in a sibling worktree becomes
    ``../agenticCRE-<x>/...``, which still names the worktree without the machine
    prefix. Every arm also has a committed copy under ``sequences/``, so a pruned
    worktree costs provenance detail, not the number.
    """
    p = Path(p).resolve()
    try:
        return str(p.relative_to(_REPO_ROOT))
    except ValueError:
        pass
    try:
        return str(Path("..") / p.relative_to(_REPO_ROOT.parent))
    except ValueError:
        return str(p)


def _load_json(primary: Path, fallback: Path, check: bool) -> dict:
    """Read the raw run JSON, falling back to PR #244's committed copy."""
    if primary.exists():
        payload = json.loads(primary.read_text())
        if check and fallback.exists():
            committed = json.loads(fallback.read_text())
            if committed != payload:
                raise SystemExit(
                    f"committed copy disagrees with the run artifact:\n  {fallback}\n  {primary}"
                )
        return payload
    if fallback.exists():
        print(f"note: raw run missing, using committed copy {fallback}", file=sys.stderr)
        return json.loads(fallback.read_text())
    raise SystemExit(f"artifact not found at {primary} nor {fallback}")


def _time_to_best(traj: Path, score_col: str, time_col: str = "time_elapsed") -> float:
    """Wall-clock at the first row that reaches the run's best score.

    The ISM producer writes the unmutated seed as round 0
    (zebrafish_decima_tools.optimize_sequence), with time_elapsed 0.0. On a
    declining trajectory that row holds the maximum, so an unguarded max over
    the score column reports a time-to-best of zero seconds for the ISM arm,
    and this table feeds an SI figure. SA, stochastic hill-climbing and
    AdaLead start at round 1, and a `step`-column producer such as FastSeqProp
    has no `round` column, so the filter is a no-op for both.
    """
    frame = pd.read_csv(traj)
    if "round" in frame.columns:
        frame = frame[pd.to_numeric(frame["round"], errors="coerce") != 0]
    best = frame[score_col].max()
    return float(frame.loc[frame[score_col] >= best, time_col].iloc[0])


def build_table(refresh_root: Path, ledidi_root: Path, seq_dir: Path,
                check_committed: bool) -> pd.DataFrame:
    final = pd.read_csv(seq_dir / "final_scores.csv").set_index("method")
    walltime = pd.read_csv(seq_dir / "budget_walltime.csv")
    rows = []

    def ladder_time(method: str, budget: int) -> float:
        hit = walltime[(walltime["method"] == method) & (walltime["budget_calls"] == budget)]
        return float(hit["time_to_best_s"].iloc[0])

    # --- SA at proposals_per_step=1 -------------------------------------------------
    # A NEW arm, not a correction: this configuration was never run before the audit.
    # Its 32,000 oracle calls are about half ISM's 60,000, so it is not iso-budget.
    sa1 = _load_json(refresh_root / "sa_single_proposal/sa_single_proposal.json",
                     seq_dir / "sa_single_proposal.json", check_committed)
    rows.append(dict(
        arm="simulated annealing (1 proposal)",
        short="SA (1 proposal)",
        log_gap=sa1["score"]["best_log_gap"],
        target_mean=sa1["score"]["target_mean"],
        background_mean=sa1["score"]["background_mean"],
        oracle_calls=sa1["config"]["max_iterations"] * sa1["config"]["proposals_per_step"],
        budget_kind=_BUDGET_FORWARD,
        time_to_best_s=_time_to_best(refresh_root / "sa_single_proposal/trajectory.csv",
                                    "best_score"),
        wall_total_s=float(final.loc["SA (1 proposal)", "wall_s"]),
        status="new arm",
        prior_log_gap=float("nan"),
        prior_target_mean=float("nan"),
        source_file=_rel(refresh_root / "sa_single_proposal/sa_single_proposal.json"),
    ))

    # --- AdaLead rerun at a matched 60k --------------------------------------------
    # The one genuine iso-budget comparison against ISM: both are discrete and counted in
    # forward passes. oracle_calls is READ from the run (59,993), not assumed to be 60,000.
    ada = _load_json(refresh_root / "adalead_60k/adalead_60k.json",
                     seq_dir / "adalead_60k.json", check_committed)
    rows.append(dict(
        arm="AdaLead (60k calls)",
        short="AdaLead 60k",
        log_gap=ada["result"]["best_log_gap"],
        target_mean=ada["result"]["target_mean"],
        background_mean=ada["result"]["background_mean"],
        oracle_calls=ada["result"]["oracle_calls"],
        budget_kind=_BUDGET_FORWARD,
        time_to_best_s=_time_to_best(refresh_root / "adalead_60k/trajectory.csv", "best_score"),
        wall_total_s=float(final.loc["AdaLead", "wall_s"]),
        status="corrected",
        prior_log_gap=0.0414060345800857,      # 2c33fd3^1 final_scores.csv, at 240 calls
        prior_target_mean=0.039342366,
        source_file=_rel(refresh_root / "adalead_60k/adalead_60k.json"),
    ))

    # --- ISM (unchanged; no rerun) --------------------------------------------------
    rows.append(dict(
        arm="greedy ISM",
        short="ISM",
        log_gap=float(final.loc["ISM", "final_log_gap"]),
        target_mean=float(final.loc["ISM", "target_mean"]),
        background_mean=float(final.loc["ISM", "background_mean"]),
        oracle_calls=60000,
        budget_kind=_BUDGET_FORWARD,
        time_to_best_s=ladder_time("ISM", 60000),
        wall_total_s=float(final.loc["ISM", "wall_s"]),
        status="unchanged",
        prior_log_gap=float(final.loc["ISM", "final_log_gap"]),
        prior_target_mean=float(final.loc["ISM", "target_mean"]),
        source_file=_rel(seq_dir / "final_scores.csv"),
    ))

    # --- Ledidi post-encoding-fix ---------------------------------------------------
    # No oracle-call budget exists: a gradient step is not a forward-pass equivalent, so
    # Ledidi cannot be placed on the budget axis at all. `num_edits` is the edit count, not
    # a step count -- final_scores.csv stores it in an `n_steps` column, which is why the
    # step count here is read from the history file instead.
    led = _load_json(ledidi_root / "ledidi_fixed/summary.json",
                     seq_dir / "ledidi_fixed_summary.json", check_committed)
    led_hist = ledidi_root / "ledidi_fixed/ledidi_history.csv"
    rows.append(dict(
        arm="Ledidi (encoding fixed)",
        short="Ledidi",
        log_gap=led["best_score"],
        target_mean=led["target_mean"],
        background_mean=led["background_mean"],
        oracle_calls=float("nan"),
        budget_kind=_BUDGET_GRADIENT,
        time_to_best_s=float("nan"),  # the history file logs no per-iteration wall-clock
        wall_total_s=led["elapsed_s"],
        status="corrected",
        prior_log_gap=-0.01743053138178996,    # 2c33fd3^1 final_scores.csv
        prior_target_mean=0.04516664892435074,
        source_file=_rel(ledidi_root / "ledidi_fixed/summary.json"),
        n_gradient_steps=int(pd.read_csv(led_hist)["iteration"].max()) + 1,
    ))

    # --- FastSeqProp, both variants, eval-mode reruns -------------------------------
    for tag, short, arm, prior, prior_t in [
        ("fastseqprop_ste_eval", "FSP-STE", "FastSeqProp-STE (eval mode)",
         0.5351862481501108, 0.702191948890686),
        ("fastseqprop_gumbel_eval", "FSP-Gumbel", "FastSeqProp-Gumbel (eval mode)",
         0.0599611451680686, 0.1346895098686218),
    ]:
        summary = _load_json(refresh_root / tag / "summary.json", Path("/nonexistent"), False)
        rows.append(dict(
            arm=arm,
            short=short,
            log_gap=summary["best_score"],
            target_mean=summary["target_mean"],
            background_mean=summary["background_mean"],
            oracle_calls=float("nan"),
            budget_kind=_BUDGET_GRADIENT,
            time_to_best_s=_time_to_best(refresh_root / tag / "trajectory.csv", "hard_score"),
            wall_total_s=summary["elapsed_s"],
            status="corrected",
            prior_log_gap=prior,
            prior_target_mean=prior_t,
            source_file=_rel(refresh_root / tag / "summary.json"),
            n_gradient_steps=summary["hparams"]["max_iterations"],
        ))

    # --- batched SA: number real, name was not --------------------------------------
    # Shipped as "SA". proposals_per_step=32 takes the argmax of 32 draws and applies the
    # Metropolis test to that maximum, so the symmetric-proposal assumption does not hold.
    # It stays a separate arm from SA (1 proposal); collapsing the two hides the finding.
    rows.append(dict(
        arm="batched greedy hill climbing (Metropolis-gated, best-of-32)",
        short="SA (best-of-32)",
        log_gap=float(final.loc["SA (best-of-32)", "final_log_gap"]),
        target_mean=float(final.loc["SA (best-of-32)", "target_mean"]),
        background_mean=float(final.loc["SA (best-of-32)", "background_mean"]),
        oracle_calls=8008,
        budget_kind=_BUDGET_FORWARD,
        time_to_best_s=ladder_time("SA", 8000),
        wall_total_s=float(final.loc["SA (best-of-32)", "wall_s"]),
        status="renamed (number unchanged)",
        prior_log_gap=float(final.loc["SA (best-of-32)", "final_log_gap"]),
        prior_target_mean=float(final.loc["SA (best-of-32)", "target_mean"]),
        source_file=_rel(seq_dir / "final_scores.csv"),
    ))

    table = pd.DataFrame(rows).sort_values("log_gap", ascending=False).reset_index(drop=True)
    table.insert(0, "rank", table.index + 1)
    return table


def main() -> None:
    here = Path(__file__).resolve().parent
    # Both roots default to this theme's own gitignored outputs/ directory. They used
    # to point at the agenticCRE-si3-refresh and agenticCRE-ledidi-fix worktrees, which
    # were scratch and have since been removed; the raw artifacts were copied here
    # first, hash-verified. Pass --refresh-root / --ledidi-root to read elsewhere.
    default_refresh = here / "outputs"
    default_ledidi = here / "outputs"

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh-root", type=Path, default=default_refresh)
    parser.add_argument("--ledidi-root", type=Path, default=default_ledidi)
    parser.add_argument("--seq-dir", type=Path, default=here / "sequences")
    parser.add_argument("--out", type=Path, default=here / "sequences/si3_rederived.csv")
    parser.add_argument("--check-committed", action="store_true",
                        help="assert PR #244's committed JSON copies match the run artifacts")
    args = parser.parse_args()

    table = build_table(args.refresh_root, args.ledidi_root, args.seq_dir,
                        args.check_committed)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(args.out, index=False)

    cols = ["rank", "short", "log_gap", "target_mean", "background_mean",
            "oracle_calls", "budget_kind", "time_to_best_s", "wall_total_s", "status"]
    print(table[cols].to_string(index=False))
    print(f"\nwrote {args.out}")
    changed = (table["status"] != "unchanged").sum()
    print(f"arms: {len(table)}   not carried over unchanged: {changed}")


if __name__ == "__main__":
    main()
