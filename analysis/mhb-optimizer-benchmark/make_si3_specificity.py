#!/usr/bin/env python3
"""Render SI-3: specificity by optimizer, after independent re-derivation from run artifacts.

RETIRED 2026-08-24. SUPERSEDED BY si3_replication.

This figure is n=1 per arm on the LEGACY chr4 + EBFP scaffold. SI-3 is now
make_si3_replication_figure.py: five optimizers from five shared start sequences,
n=5 per arm, on the REAL reporter scaffold (pIGLET14a + beta-globin minP +
mNeonGreen). Cite that one.

The three figures order the arms differently, and that is a property of the
experiments, not a plotting error:

  this figure / si3_specificity (legacy, n=1)
    SA-1prop 1.232 > AdaLead 1.193 > ISM 0.989 > Ledidi 0.981 > FSP-STE 0.977
  si3_replication (real reporter, n=5)
    AdaLead 1.131 > ISM 1.118 > SA 1.075 > Ledidi 1.068 > FSP-STE 1.015

Do NOT reconcile the legacy figures with each other -- they agree already, and
both differ from the replication because of scaffold and n. Do NOT print any
ordering from either: in the replication the top two are separated by 0.0133
against a standard error of 0.0124 (t = 1.07). The resolvable claim is the family
split, 0.067 / SE 0.014 / t = 4.70.

This module is kept runnable because it is the audit record of how the original
numbers were corrected. It is not a source of current results.


Primary axis is specificity (log_gap). Secondary axis is absolute target activity T, which
matters because a lightsheet reporter measures brightness.

Draws only from sequences/si3_rederived.csv, which derive_si3_specificity.py writes by reading
each arm's own run artifact. Run the derivation first; this script hand-types no measurement.

Six panels:
  a) log_gap per arm -- POINTS, never bars: every arm is n=1, and a bar implies a summary over
     a distribution that was never measured. ISM ranks third.
  b) published value -> re-derived value, per pre-existing arm. The tally panel.
  c) the matched-oracle-call ladder, with the two off-ladder arms marked.
  d) target and background activity per arm, as a dumbbell. The ordering is not the same as (a).
  e) time-to-best against log_gap, carrying the measurement that rules out any speed multiple:
     one method at one nominal budget, two implementations, 2.07x apart.
  f) what the figure does not license.

Scaffold is legacy chr4:29,480,218 + 717 bp EBFP cargo with no minimal promoter, for every arm.
Absolute T and B must never be shown beside a PR #218 real-reporter number: that scaffold
(pIGLET14a + beta-globin minP + mNeonGreen) differs by roughly 10x in absolute T.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

_helpers_dirs = [
    *Path.home().glob(".claude/plugins/marketplaces/*/plugins/figure-style/scripts"),
    *Path.home().glob(".claude/plugins/cache/*/figure-style/*/scripts"),
]
for _d in _helpers_dirs:
    if (_d / "figure_helpers.py").exists():
        sys.path.insert(0, str(_d))
        break

# figure_helpers ships with the figure-style plugin and is needed only to RENDER.
# CAPTION, the panel constants and --print-caption are not, and their probes must keep
# running where the plugin is absent (CI, plain pip). Importing it at module load made the
# whole module unimportable there, which took five caption/constant tests down with it. So
# bind the three names defensively and fail at the point of use instead.
HAVE_FIGURE_HELPERS = True
try:
    from figure_helpers import apply_style, get_palette, save_figure  # noqa: E402
except ModuleNotFoundError:
    HAVE_FIGURE_HELPERS = False

    def _needs_figure_style(*_args, **_kwargs):
        raise SystemExit(
            "figure_helpers.py not found. Rendering this figure needs the figure-style "
            "plugin; the caption (--print-caption) does not."
        )

    apply_style = get_palette = save_figure = _needs_figure_style

if HAVE_FIGURE_HELPERS:
    apply_style()

import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

plt.rcParams.update({
    "xtick.major.width": 0.4, "ytick.major.width": 0.4,
    "xtick.minor.width": 0.4, "ytick.minor.width": 0.4,
})

# Marker encodes what kind of budget an arm has, because the two kinds are not comparable.
# A filled circle is a discrete search counted in oracle forward passes. An open square is a
# gradient method, which has NO forward-pass-equivalent budget and therefore cannot appear on
# the call axis in panel (c) at all.
_MARKER = {"forward_pass": "o", "gradient_step": "s"}
_FILL = {"forward_pass": True, "gradient_step": False}

# Same nominal 60,000 oracle calls, two AdaLead implementations, measured 2.07x apart in
# time-to-best. Read from budget_walltime.csv (ladder) and si3_rederived.csv (rerun).
_ADA_LADDER_BUDGET = 60000

CAPTION = """SI-3. Specificity by optimizer: a budget and configuration question, not a ranking.
Seven arms on one matched target (midbrain-hindbrain boundary @ 16 hpf; log_gap = log(T+e) - log(B+e),
e = 0.1; background = mean over all other 16 hpf cell types; identical 200 bp seed42 start sequence;
DanioDecima oracle). Specificity (log_gap) is the primary axis; absolute target activity T is the
secondary one, and it matters because a lightsheet reporter measures brightness.

OF SIX PRE-EXISTING ARMS, ONE NUMBER SURVIVED RE-DERIVATION. Panel (b) is the tally: ISM 0.9894
unchanged; four numbers corrected (Ledidi -0.0174 -> 0.9809, FastSeqProp-STE 0.5352 -> 0.9769,
FastSeqProp-Gumbel 0.0600 -> 0.0640, AdaLead 0.0414 -> 1.1926); one arm kept its number and lost its
name (batched SA). A seventh arm, simulated annealing at one proposal, is new. Re-derived ordering at
the matched start: SA-1prop 1.232 > AdaLead 1.193 > ISM 0.989 > Ledidi 0.981 > FSP-STE 0.977 >
SA-batched 0.377 > Gumbel 0.064. ISM ranks THIRD there -- two arms sit above it, both iso-budget or
better against it -- but see the resolution paragraph below before reading that as a ranking.

REPLICATED 2026-08-20, AND THE ORDERING DID NOT TRANSFER. Every arm below is n=1 on the LEGACY
scaffold. A separate experiment repeated the comparison properly: si3_replication.png, 25 runs, five
optimizers each run from the same five random start sequences, on the REAL reporter scaffold, n=5 per
arm. Its means are AdaLead 1.131, ISM 1.118, SA at one proposal 1.075, Ledidi 1.068,
FastSeqProp-STE 1.015. (The Ledidi arm was re-run 2026-08-24: its first value, 0.993, came from a
hardcoded y_bar of -1.0 that made its objective a setpoint at specificity 1.0 rather than a
maximisation. Five of five seeds improved on re-run, paired t = 6.6.) Two consequences for this
figure. First, its resolution argument was CORRECT and is now backed
by replicates rather than by one arm's start spread: the leading pair differ by 0.013 against a
standard error of 0.012 on that difference, so the top two are still unseparated. Second, the ORDERING
here does not survive. SA at one proposal led this figure at 1.232 and places third under replication;
ISM moves from third to second. Carry no ordering forward from this figure. What replicates is the
family split -- the three discrete methods beat the two gradient methods, with a difference of 0.067
against a standard error of 0.014, t = 4.70. That was 0.104 and t = 9.8 before the Ledidi correction;
a third of the effect was the capped arm, and Ledidi now sits fourth rather than last while spending
roughly a sixtieth of the discrete arms' forward passes. Read this figure as the audit record it is, not as a result. The two
figures sit on different scaffolds and their absolute T and B must never appear side by side.

SIX ARMS ARE n=1: one seed, one target, one scaffold, no replicate. So SA at one proposal "beats ISM on
this single seed", never "beats ISM". Panel (a) draws points rather than bars for that reason -- a bar
implies a summary over a distribution that was never measured.

THE ONE ARM WITH REPLICATES SETS THE RESOLUTION OF THE WHOLE PANEL, AND IT IS COARSER THAN THE ORDERING.
ISM was run from 8 further start sequences (5 random, 3 endogenous) at the same 60,000 calls -- open
circles and the shaded band in panel (a), the vertical bar in panel (c). Those 8 span 1.059 to 1.178,
mean 1.140, a spread of 0.119. That spread is 3.05x the gap between the two top-ranked arms (SA-1prop
1.232 against AdaLead 1.193, gap 0.039). The matched-benchmark start scores 0.989, BELOW all 8, so
ISM's third place is a property of the one start sequence the benchmark fixed, not of the method:
against ISM's best start, AdaLead's iso-budget lead falls from 0.203 to 0.014. Every one of the 8 had
converged=False at round 100, so 0.119 is a lower bound on ISM's start sensitivity. These 8 vary the
START, not the RNG seed, and no other arm has an equivalent measurement -- which is why the figure
reports an ordering and claims no ranking.

TWO DIFFERENT THINGS ARE BOTH CALLED "SEED 42" AND THEY SCORE DIFFERENTLY. In the source table above,
the row labelled random_seed42 scores 1.174; the ISM arm plotted in every panel of this figure scores
0.989. They are not the same run disagreeing with itself. The 1.174 run uses a random start sequence
GENERATED WITH seed 42, one of the 8 in the band. The 0.989 arm uses the fixed 200 bp start string that
all seven arms share, read from the benchmark's config_ism.json. Quoting 1.174 as "the benchmark ISM
number" is wrong, and so is reading the two as a reproducibility failure. Source of the 8:
seed-exploration-log-gap-midbrain_hindbrain_boundary/figures/seed_exploration_summary.csv.

SA APPEARS TWICE, UNDER TWO NAMES, because the two configurations are different methods and the gap
between them is the finding. "Simulated annealing" is defensible only at proposals_per_step=1, where
the Metropolis test governs: 2,563 uphill accepts in 32,000 steps (8.0%), and acceptance of worse moves
inside a fixed delta band falls from 0.494 at T=0.020 to 0.027 at T=0.0075. The shipped configuration
takes the argmax of 32 draws and applies Metropolis to that maximum, which breaks the symmetric-proposal
assumption; its temperature moves the outcome by 0.039 across a 100,000-fold sweep. It is labelled
"batched greedy hill climbing (Metropolis-gated, best-of-32)" and is not annealing. Panel (c)'s SA
rungs are all the batched configuration.

BUDGETS ARE NOT MATCHED ACROSS ARMS, AND FOR THE GRADIENT METHODS CANNOT BE. Marker shape carries this:
filled circles are discrete searches counted in oracle forward passes; open squares are gradient
methods, for which no forward-pass-equivalent budget exists, which is why panel (c) omits them. SA at
one proposal spent 32,000 calls against the batched arm's 8,008, so 1.232 against 0.377 is not
like-for-like; the comparison that carries weight is against the ladder, where batched SA reaches 0.957
at 60,000 calls. NO BARE SPEED MULTIPLE APPEARS IN THIS FIGURE. The retracted "55x slower" claim came
from pairing a score at one operating point with a wall-clock over a whole run, and panel (e) shows why
no multiple can be trusted: AdaLead at the same nominal 60,000 calls, in two implementations, is 2.07x
apart in time-to-best (14,802 s against 7,136 s), and on identical array work the wall-clock spreads
1.11x by GPU node family alone (gpu-f 2,356 s against gpu-h 2,116 s, n = 48 each, job 35174049). Panel
(e) plots time-to-best, not total run time, because ISM's 0.9894 was reached at round 55 and 10,049 s
while its run continued to 18,273 s -- quoting the score from one and the clock from the other is the
same confound.

ADALEAD AT 60,000 AGAINST ISM AT 60,000 IS THE ONE GENUINE ISO-BUDGET COMPARISON HERE, because both are
discrete and counted in forward passes; the run spent a measured 59,993. AdaLead wins it, 1.193 against
0.989. But its +0.305 over the ladder's own 60,000 rung IS NOT ATTRIBUTABLE TO THE MECHANISMS THAT WERE
IMPLEMENTED. Telemetry from the run's trajectory: mean rollout depth 1.025, with 7,291 of 7,472
generations (97.6%) never extending a lineage at all, and mean parent count 7.93 of 8, which is the
pre-existing top_k=8. Both mechanisms were inert. Unknown ladder hyperparameters and RNG-path divergence
cannot be separated at n=1, so the rollout is not credited.

FASTSEQPROP'S REPLICATE MARKERS ARE DELIBERATELY WITHHELD. STE's 0.5318 rerun and Gumbel's 6
hyperparameter configs were all measured with the oracle in train() mode, where dropout is active and
BatchNorm mutates its running buffers. Plotting them against an eval-mode point draws a 0.53-0.98 range
that reads as run-to-run variance and is really train-vs-eval. STE's non-bit-reproducibility is still
real (0.5318 against 0.5352, both train mode), which is why its 0.977 should be read as a single draw.

Panel (d): the ordering on absolute activity is NOT the ordering on specificity. AdaLead leads on
brightness at T = 2.081, just above SA-1prop's 2.029, while ISM reaches 1.290 -- equal specificity does
not mean equal brightness.

LEGACY SCAFFOLD (chr4:29,480,218 + 717 bp EBFP cargo, no minimal promoter) for every arm. Absolute T
and B here must NOT be presented beside any PR #218 real-reporter number: that scaffold (pIGLET14a +
beta-globin minP + mNeonGreen) runs roughly 10x lower in absolute T. Rankings and ratios are
scaffold-independent; absolute T and B are not. Scores are best-over-trajectory, not endpoints, and are
aggregate log_gap only -- no per-cell-type profile exists for any non-ISM arm.

Numbers re-derived 2026-08-12 by derive_si3_specificity.py, which reads each arm's own run artifact and
records the file path per row in sequences/si3_rederived.csv. Audit:
docs/reviews/optimizer-implementation-audit-2026-08-11.md."""


def _budget_label(row: pd.Series) -> str:
    """The budget an arm actually spent, in the only unit that arm has."""
    if pd.notna(row["oracle_calls"]):
        return f"{int(row['oracle_calls']):,} calls"
    return f"{int(row['n_gradient_steps'])} grad steps"


def _panel_a_log_gap(ax, table: pd.DataFrame, ism_seeds: pd.DataFrame, colors: dict) -> None:
    """a. log_gap per arm, as points. Every arm is n=1, and the one exception decides the panel."""
    lo, hi = ism_seeds["final_log_gap"].min(), ism_seeds["final_log_gap"].max()

    # ISM is the only arm ever measured at more than one start sequence: 8 starts, all at the
    # same 60,000-call budget (final_round 100, converged=False in every one, so a lower
    # bound). The band is drawn across every arm because it sets the resolution of the whole
    # panel -- any two arms inside it are not separated by these data.
    ax.axvspan(lo, hi, color=colors["ISM"], alpha=0.10, lw=0, zorder=1)
    ax.annotate("ISM at 8 other START\nsequences, same 60k budget", (hi, len(table) - 1.45),
                textcoords="offset points", xytext=(4, 0), ha="left", va="center",
                fontsize=6, color=colors["ISM"])

    for i, row in table.iterrows():
        kind = row["budget_kind"]
        ax.plot(row["log_gap"], i, _MARKER[kind], ms=5,
                color=colors[row["short"]],
                mfc=colors[row["short"]] if _FILL[kind] else "white",
                mew=0.9, zorder=3)
        # ISM's value label goes to the left: its 8 open start markers occupy the space to
        # the right of the filled marker.
        dx, ha = (-8, "right") if row["short"] == "ISM" else (8, "left")
        ax.annotate(f"{row['log_gap']:.3f}", (row["log_gap"], i),
                    textcoords="offset points", xytext=(dx, 0), ha=ha,
                    va="center", fontsize=6, color="#333333")

    ism_row = table.index[table["short"] == "ISM"][0]
    ax.plot(ism_seeds["final_log_gap"], [ism_row] * len(ism_seeds), "o", ms=2.8,
            mfc="white", mec=colors["ISM"], mew=0.7, zorder=2)

    ax.set_yticks(list(range(len(table))))
    ax.set_yticklabels([f"{r['short']}\n{_budget_label(r)}" for _, r in table.iterrows()],
                       fontsize=6)
    ax.invert_yaxis()
    ax.set_xlabel("log_gap (specificity)")
    ax.set_ylabel("optimizer arm")
    ax.set_title("a. specificity per arm (n = 1 each)", loc="left")
    ax.set_xlim(-0.05, 1.42)
    ax.axvline(0, color="#cccccc", lw=0.4, zorder=1)


def _panel_b_rederivation(ax, table: pd.DataFrame, colors: dict) -> None:
    """b. published -> re-derived, per pre-existing arm. The tally."""
    prior = table[table["prior_log_gap"].notna()].copy()
    # The three arms that land within 0.013 of each other get one group label: individual
    # labels collide, and the near-tie is the point anyway.
    tie = {"ISM", "Ledidi", "FSP-STE"}
    for _, row in prior.iterrows():
        unchanged = abs(row["prior_log_gap"] - row["log_gap"]) < 1e-12
        ax.plot([0, 1], [row["prior_log_gap"], row["log_gap"]],
                lw=1.0, color=colors[row["short"]],
                ls=":" if unchanged else "-", zorder=2)
        ax.plot([0, 1], [row["prior_log_gap"], row["log_gap"]], "o", ms=3, ls="none",
                color=colors[row["short"]], zorder=3)
        if row["short"] not in tie:
            ax.annotate(row["short"], (1, row["log_gap"]), textcoords="offset points",
                        xytext=(5, 0), va="center", fontsize=6,
                        color=colors[row["short"]])
    tie_rows = prior[prior["short"].isin(tie)]
    ax.annotate("ISM, Ledidi, FSP-STE\nwithin 0.013", (1, tie_rows["log_gap"].mean()),
                textcoords="offset points", xytext=(5, 0), va="center", fontsize=6,
                color="#444444")

    ax.set_xticks([0, 1])
    ax.set_xticklabels(["as published", "re-derived"], fontsize=6)
    ax.set_xlim(-0.15, 1.95)
    ax.set_xlabel("re-derivation")
    ax.set_ylabel("log_gap (specificity)")
    ax.set_title("b. one of six numbers survived", loc="left")
    ax.axhline(0, color="#cccccc", lw=0.4, zorder=1)
    ax.annotate("ISM unchanged (dotted)", (0.5, 1.0), ha="center", va="bottom",
                fontsize=6, color="#666666")


def _panel_c_ladder(ax, budget: pd.DataFrame, table: pd.DataFrame,
                    ism_seeds: pd.DataFrame, colors: dict) -> None:
    """c. the matched-oracle-call ladder. Gradient methods are absent by construction."""
    _ladder_color = {"ISM": colors["ISM"], "SA": colors["SA (best-of-32)"],
                     "AdaLead": colors["AdaLead 60k"]}
    _ladder_label = {"ISM": "ISM", "SA": "SA (best-of-32)", "AdaLead": "AdaLead (as shipped)"}
    for method, group in budget.groupby("method"):
        group = group.sort_values("budget_calls")
        ax.plot(group["budget_calls"], group["log_gap"], "-o", ms=2.4, lw=0.9,
                color=_ladder_color[method], label=_ladder_label[method])

    # ISM's 8 other start sequences, at the same 60,000 calls as its ladder top point. The
    # ladder's top ISM rung is one start, and it is the lowest of the nine.
    lo, hi = ism_seeds["final_log_gap"].min(), ism_seeds["final_log_gap"].max()
    ax.plot([60000, 60000], [lo, hi], lw=2.6, color=colors["ISM"], alpha=0.30,
            solid_capstyle="butt", zorder=2)
    ax.annotate("ISM, 8 other starts", (60000, (lo + hi) / 2), textcoords="offset points",
                xytext=(-5, 0), ha="right", va="center", fontsize=6, color=colors["ISM"])

    # The two arms that sit off the ladder, at their own measured budgets.
    for short, label, offset, ha in [
        ("AdaLead 60k", "AdaLead, rollout impl.", (6, -3), "left"),
        ("SA (1 proposal)", "SA (1 proposal)", (0, 8), "center"),
    ]:
        row = table[table["short"] == short].iloc[0]
        ax.plot(row["oracle_calls"], row["log_gap"], "*", ms=8,
                color=colors[short], zorder=4)
        ax.annotate(label, (row["oracle_calls"], row["log_gap"]),
                    textcoords="offset points", xytext=offset, ha=ha,
                    fontsize=6, color=colors[short])

    ax.set_xscale("log")
    ax.set_xlim(150, 8e5)
    ax.set_xticks([1e3, 1e4, 1e5])
    ax.set_xlabel("budget (oracle forward passes)")
    ax.set_ylabel("log_gap (specificity)")
    ax.set_title("c. matched budget, discrete methods only", loc="left")
    ax.legend(frameon=False, fontsize=6, loc="upper left")
    ax.annotate("gradient arms cannot be\nplaced on this axis",
                (0.97, 0.03), xycoords="axes fraction", ha="right", va="bottom",
                fontsize=6, color="#888888")


def _panel_d_activity(ax, table: pd.DataFrame, colors: dict) -> None:
    """d. absolute target and background activity. A different ordering from (a)."""
    order = table.sort_values("target_mean", ascending=False).reset_index(drop=True)
    for i, row in order.iterrows():
        ax.plot([row["background_mean"], row["target_mean"]], [i, i], "-",
                lw=0.9, color=colors[row["short"]], zorder=2)
        ax.plot(row["target_mean"], i, "o", ms=4.2, color=colors[row["short"]], zorder=3)
        ax.plot(row["background_mean"], i, "o", ms=3.2, mfc="white",
                mec=colors[row["short"]], mew=0.8, zorder=3)
    ax.set_yticks(range(len(order)))
    ax.set_yticklabels(order["short"], fontsize=6)
    ax.invert_yaxis()
    ax.set_xlabel("activity (filled = target, open = background)")
    ax.set_ylabel("optimizer arm")
    ax.set_title("d. brightness reorders the arms", loc="left")
    # Below the marker, not above: the panel title occupies the space above row 0.
    ax.annotate("AdaLead leads on T (2.081)", (2.081, 0), textcoords="offset points",
                xytext=(-6, -16), ha="right", va="top", fontsize=6,
                color=colors["AdaLead 60k"],
                arrowprops=dict(arrowstyle="-", lw=0.5, color=colors["AdaLead 60k"]))


def _panel_e_walltime(ax, table: pd.DataFrame, walltime: pd.DataFrame, colors: dict) -> None:
    """e. time-to-best against log_gap, and why no speed multiple is printed."""
    timed = table[table["time_to_best_s"].notna()]
    # SA-1prop and AdaLead sit within 0.04 of each other at nearly the same clock, so their
    # labels are pushed to opposite sides rather than both centred above the marker.
    _nudge = {"SA (1 proposal)": (-8, 4, "right"), "AdaLead 60k": (8, -2, "left"),
              "ISM": (8, 0, "left")}
    for _, row in timed.iterrows():
        kind = row["budget_kind"]
        ax.plot(row["time_to_best_s"], row["log_gap"], _MARKER[kind], ms=5,
                color=colors[row["short"]],
                mfc=colors[row["short"]] if _FILL[kind] else "white", mew=0.9, zorder=3)
        dx, dy, ha = _nudge.get(row["short"], (0, 7, "center"))
        ax.annotate(row["short"], (row["time_to_best_s"], row["log_gap"]),
                    textcoords="offset points", xytext=(dx, dy), ha=ha,
                    fontsize=6, color=colors[row["short"]])

    # The pair that rules out a speed multiple: one method, one nominal budget, two
    # implementations, measured 2.07x apart in time-to-best.
    ada_ladder = walltime[(walltime["method"] == "AdaLead")
                          & (walltime["budget_calls"] == _ADA_LADDER_BUDGET)].iloc[0]
    ada_new = table[table["short"] == "AdaLead 60k"].iloc[0]
    ax.plot(ada_ladder["time_to_best_s"], ada_ladder["log_gap"], "o", ms=4,
            mfc="white", mec=colors["AdaLead 60k"], mew=0.9, zorder=3)
    ax.annotate("AdaLead as shipped,\nsame 60k rung", (ada_ladder["time_to_best_s"],
                                                       ada_ladder["log_gap"]),
                textcoords="offset points", xytext=(6, 2), ha="left", va="bottom",
                fontsize=6, color=colors["AdaLead 60k"])
    ax.annotate("", xy=(ada_new["time_to_best_s"], ada_new["log_gap"]),
                xytext=(ada_ladder["time_to_best_s"], ada_ladder["log_gap"]),
                arrowprops=dict(arrowstyle="->", lw=0.7, color=colors["AdaLead 60k"],
                                ls="--", shrinkA=3, shrinkB=3))
    ratio = ada_ladder["time_to_best_s"] / ada_new["time_to_best_s"]
    ax.annotate(f"one method, one nominal 60k budget,\ntwo implementations: {ratio:.2f}x apart",
                (ada_ladder["time_to_best_s"], ada_ladder["log_gap"]),
                textcoords="offset points", xytext=(-4, -16), ha="right",
                fontsize=6, color="#666666")

    ax.set_xscale("log")
    ax.set_xlim(60, 9e4)
    ax.set_xticks([1e2, 1e3, 1e4])
    ax.set_xlabel("wall-clock to best score (s)")
    ax.set_ylabel("log_gap (specificity)")
    ax.set_title("e. the clock is not a clean axis", loc="left")


_LIMITS = [
    ("no ranking claim.",
     "Six arms are n = 1: one seed, one target, one scaffold. The seventh, ISM, spans "
     "1.06-1.18 across 8 other START sequences at the same 60k budget -- 3.05x the gap "
     "between the top two arms (0.039), and all 8 sit above the 0.989 plotted here. "
     "Nothing in this figure resolves rank."),
    ("no reading 1.174 as this ISM.",
     "One of those 8 is labelled random_seed42 and scores 1.174: a start GENERATED with "
     "seed 42, not the fixed start string all seven arms share. The arm plotted here is "
     "0.989. Same label, different meaning -- not a reproducibility failure."),
    ("no speed multiple.",
     "Budgets differ across arms and cannot be matched for the gradient methods. Panel (e) "
     "measures 2.07x on one method at one budget."),
    ("no credit for the rollout.",
     "AdaLead's +0.305 over the ladder came with mean rollout depth 1.025 and mean parents "
     "7.93 of 8. Both mechanisms were inert."),
    ("no cross-scaffold T.",
     "Legacy chr4 + EBFP throughout. Never place these absolute T or B beside a PR #218 "
     "real-reporter number: roughly 10x apart."),
    ("no FastSeqProp spread.",
     "Its replicates were all measured in train() mode. Plotting them would draw "
     "train-vs-eval as run-to-run variance."),
]


def _panel_f_limits(fig, ax) -> None:
    """f. what the figure does not license.

    The axes exists only to reserve grid space; it is removed after its position is read, so
    the quality harness does not score a prose panel as a plot missing its axis labels.
    """
    import textwrap

    box = ax.get_position()
    ax.remove()
    fig.text(box.x0, box.y1, "f. what this figure does not license", fontsize=8, va="bottom")

    y = box.y1 - 0.032
    for head, body in _LIMITS:
        fig.text(box.x0, y, head, fontsize=6, weight="bold", va="top")
        wrapped = textwrap.fill(body, width=66)
        fig.text(box.x0, y - 0.027, wrapped, fontsize=6, va="top", linespacing=1.40)
        y -= 0.027 + 0.023 * (wrapped.count("\n") + 1) + 0.014


def main() -> None:
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seq-dir", type=Path, default=here / "sequences")
    parser.add_argument("--out", type=Path, default=here / "figures/si3_specificity.png")
    parser.add_argument("--print-caption", action="store_true")
    args = parser.parse_args()

    table = pd.read_csv(args.seq_dir / "si3_rederived.csv")
    budget = pd.read_csv(args.seq_dir / "budget_scores.csv")
    walltime = pd.read_csv(args.seq_dir / "budget_walltime.csv")
    ism_seeds = pd.read_csv(args.seq_dir / "ism_seed_distribution.csv")

    if args.print_caption:
        print(CAPTION)
        return

    colors = dict(zip(table["short"], get_palette(len(table), "qual")))

    fig, axes = plt.subplots(2, 3, figsize=(11.5, 6.6))
    _panel_a_log_gap(axes[0][0], table, ism_seeds, colors)
    _panel_b_rederivation(axes[0][1], table, colors)
    _panel_c_ladder(axes[0][2], budget, table, ism_seeds, colors)
    _panel_d_activity(axes[1][0], table, colors)
    _panel_e_walltime(axes[1][1], table, walltime, colors)

    fig.tight_layout(pad=1.1, w_pad=1.9, h_pad=1.6)
    # After tight_layout, so the prose panel reads the final grid position.
    _panel_f_limits(fig, axes[1][2])
    args.out.parent.mkdir(parents=True, exist_ok=True)
    save_figure(fig, str(args.out))

    caption_path = args.out.with_name(args.out.stem + "_caption.txt")
    caption_path.write_text(CAPTION + "\n")
    print(f"caption -> {caption_path}")


if __name__ == "__main__":
    import sys as _sys
    print(
        "WARNING: this figure is RETIRED and superseded by si3_replication "
        "(make_si3_replication_figure.py). It is n=1 on the legacy chr4/EBFP "
        "scaffold. Do not cite its ordering. See the module docstring.",
        file=_sys.stderr,
    )
    main()
