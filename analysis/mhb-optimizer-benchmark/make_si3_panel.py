#!/usr/bin/env python3
"""Render SI-3: optimizer choice is a budget and wall-clock question (MHB@16hpf, log_gap, seed42).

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


Originally titled "why greedy ISM is the default optimizer". That thesis did not survive
re-deriving the numbers: of seven arms only ISM's original value held, and three methods now
sit within 0.0125 of each other across a 137-fold wall-clock range. See the caption.

Four panels:
  a) final log_gap per optimizer -- POINTS, not bars. EVERY arm is n=1, so a bar (which
     implies a summary over a distribution) would overstate what was measured.
     Filled = the matched seed42 run; open = whatever additional measurements exist.
  b) best log_gap vs compute budget -- the matched-oracle-call ladder.
  c) convergence vs CUMULATIVE oracle calls -- the one axis that is comparable across
     the discrete methods (ISM n_steps x 600, SA x 8, AdaLead x 8, exact).
  d) target vs background at matched 60k -- equal log_gap does NOT mean equal brightness.

Compute budget throughout is *nominal oracle calls* = DanioDecima forward passes, counted
analytically per method. Not GPU-hours -- though measured wall-clock tracks it within ~1.2x.

All inputs are committed CSVs under sequences/. Legacy scaffold (chr4 + EBFP): rankings and
ratios are scaffold-independent, absolute T values are NOT.

Spec: docs/superpowers/specs/2026-08-10-si3-optimizer-choice-figure-design.md
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

# --- figure-style helpers (skill Step 1) ---
_helpers_dirs = [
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
import pandas as pd  # noqa: E402

# thin ticks for a multi-panel figure (the harness reads rcParams, not the artist)
plt.rcParams.update({
    "xtick.major.width": 0.4, "ytick.major.width": 0.4,
    "xtick.minor.width": 0.4, "ytick.minor.width": 0.4,
})

_METHOD_ORDER = ["SA (1 proposal)", "ISM", "Ledidi", "FastSeqProp-STE",
                 "SA (best-of-32)", "FastSeqProp-Gumbel", "AdaLead"]
COLORS = dict(zip(_METHOD_ORDER, get_palette(len(_METHOD_ORDER), "qual")))
_DEFAULT = "#777777"

_SHORT = {"FastSeqProp-STE": "fsp-ste", "FastSeqProp-Gumbel": "fsp-gumbel",
          "SA (1 proposal)": "sa-1prop", "SA (best-of-32)": "sa-batch32"}

_CSV_STEMS = [
    "final_scores", "budget_scores", "budget_walltime", "ism_seed_distribution",
    "gumbel_sweep_scores", "ledidi_loss_trajectory", "ledidi_cross_target",
    "reproducibility_spread", "combined_trajectories",
]

# Nominal oracle calls per method-native step. ISM scans 200 positions x 3 alt bases per
# round; SA draws 8 proposals per iteration; AdaLead evaluates a population of 8 per
# generation. Verified against the E0 budgets: 100x600=60,000 / 1001x8=8,008 / 30x8=240.
_CALLS_PER_STEP = {"ISM": 600, "SA": 8, "AdaLead": 8}
# Gradient methods are deliberately absent from the call-based panels: matching a gradient
# method by forward-pass count is apples-to-oranges (budget_sweep/README.md).
_DISCRETE = ["ISM", "SA", "AdaLead"]

CAPTION = """SI-3. Optimizer choice is a budget and wall-clock question. Seven arms on a matched target
(midbrain-hindbrain boundary @ 16 hpf; log_gap = log(T+e) - log(B+e), e = 0.1; background = mean of
all other 16 hpf cell types; identical 200 bp seed42 start; DanioDecima; legacy chr4 + EBFP cassette).
Compute budget throughout is nominal oracle calls = DanioDecima forward passes, counted analytically
per method (ISM n_steps x 200 x 3; SA max_iter x 8; AdaLead n_generations x 8) -- not GPU-hours,
though measured wall-clock tracks it within ~1.2x across the three discrete methods.
(a) Final log_gap per optimizer, each at its own configuration -- BUDGETS NOT MATCHED. Drawn as points
rather than bars because every arm is n=1: filled markers are the matched seed42 run,
open markers are the only additional measurements that exist, and ISM is now the only arm with any:
8 varied START sequences, a seed distribution rather than a matched error bar, all still improving at
round 100 so the range is a lower bound. The FastSeqProp replicates that earlier versions of this panel
drew are WITHHELD: all of them (STE's 1 re-run at 0.5318, Gumbel's 6 hyperparameter configs topping out
at 0.098) were measured with the oracle in train() mode, so plotting them against an eval-mode filled
marker would present a defect as run-to-run variance -- for STE it drew a 0.53-0.98 range that is
train-vs-eval, not noise. STE's non-bit-reproducibility is still real (0.5318 vs 0.5352 with materially
different T/B, both in train mode) and is the reason its 0.977 should be read as a single draw. Both SA
arms, AdaLead and Ledidi have no replicate anywhere.
(b) At matched budget the ordering largely dissolves: ISM 0.989 / SA 0.957 / AdaLead 0.888 at 60k
(these SA rungs are the BATCHED configuration), and at <=20k SA and AdaLead EXCEED ISM -- greedy ISM
is sample-inefficient early. ISM's rungs are
1,800 / 7,800 / 19,800 because its budget quantises in units of 600 calls, so the 20k comparison
carries a 1% budget mismatch. AdaLead's 60k point excludes offspring, so its true count likely
exceeds 60k and that point is slightly flattered.
(c) Convergence against cumulative oracle calls, the only axis comparable across methods. ISM climbs
late but steeply; SA is noisy and non-monotone (it accepts worsening moves by design); AdaLead
saturates early. The gradient methods are omitted here because a gradient step is not a forward-pass
equivalent. (d) At matched 60k, ISM and SA reach nearly the same log_gap (0.989 vs 0.957) but very
different absolute target activity (T = 1.29 vs 0.95) -- equal specificity does not mean equal
brightness, and for a lightsheet reporter readout brightness is the measurement.
OF SEVEN ARMS, ONLY ISM'S ORIGINAL NUMBER SURVIVED RE-DERIVATION (2026-08-12). Every other value in
panel (a) changed once its number was recomputed against the artifact that produced it. Ledidi
-0.017 -> 0.981: ledidi_tools decoded one-hot as A,T,C,G while gReLU encodes A,C,G,T, so 155 of 200
positions were permuted before scoring, and the log's "155 edits" was 21 real edits plus 134
permutation artifacts; three further defects were live in the same run; post-fix the final input loss
is 38.0, exactly the edit count. FastSeqProp-STE 0.535 -> 0.977 and Gumbel 0.060 -> 0.064: both were
scored through an oracle left in train() mode, with dropout active and BatchNorm mutating its running
buffers, so the hard evaluation drifted -0.020 per 40 forwards while a run does 500; both arms were
rerun with the oracle held in eval(). AdaLead 0.041 was measured at 240 oracle calls against ISM's
60,000, AND both defining mechanisms of the published method -- the greedy rollout and the adaptive
(1-kappa)*best parent threshold -- were absent from the implementation; both are now implemented and
the arm is rerunning at a matched 60,000 calls. SA's number was real but its NAME was not: see below.
SA APPEARS TWICE, UNDER TWO HONEST NAMES, because the two configurations are different methods.
"Simulated annealing" is defensible only at proposals_per_step=1, where the Metropolis test governs:
that run accepts 2,563 uphill moves in 32,000 steps (8.0%) and its acceptance of worse moves falls
from 0.494 at T=0.020 to 0.027 at T=0.0075 within a fixed delta band, so the schedule bites. The
shipped best-of-32 configuration takes the argmax of 32 draws and applies Metropolis to that maximum,
which breaks the symmetric-proposal assumption; its temperature moves the outcome by 0.039 across a
100,000-fold sweep against 0.740 at one proposal. It is labelled "batched greedy hill climbing
(Metropolis-gated, best-of-32)" and must not be called annealing. Panels (b), (c) and (d) read the
compute ladder, whose SA rungs are all the BATCHED configuration.
BUDGETS ARE NOT MATCHED IN PANEL (a) AND FOR THE GRADIENT METHODS CANNOT BE. SA at one proposal spent
~32,000 oracle calls against the batched arm's ~8,000, so 1.232 against 0.377 is not like-for-like. The
comparison that carries weight is against the ladder: batched SA reaches 0.957 at 60,000 calls, so
single-proposal SA at ~32,000 beats batched SA at 60,000 and also beats ISM at 60,000, at roughly half
ISM's budget. For Ledidi and FastSeqProp no oracle-call budget exists at all, because a gradient step
is not a forward-pass equivalent -- the same reason panel (c) omits them. Read every wall-clock figure
as "each method at its own natural operating point", never as a like-for-like speedup.
EVERY ARM IS n=1: one seed, one target, one scaffold, no replicate anywhere. So SA at one proposal
"beats ISM on this single seed", not "beats ISM". ISM, Ledidi and FastSeqProp-STE fall within 0.0125 of
each other across a 137-fold wall-clock range (133 s to 18,273 s), which supports "effectively tied"
and not "matches". FastSeqProp-STE is additionally the one arm with demonstrated run-to-run
variability -- a rerun of its published config landed at 0.5318 against 0.5352 with materially
different T/B -- so its 0.977 is a single draw from a method that is not bit-reproducible.
ABSOLUTE BRIGHTNESS IS NOT A TIE. SA at one proposal reaches T = 2.029 against ISM's 1.290, Ledidi's
1.250 and FastSeqProp-STE's 1.101. On panel (d)'s axis, the one that matters for a lightsheet reporter
readout, that is a lead rather than a tie -- again on a single seed.
See docs/reviews/optimizer-implementation-audit-2026-08-11.md.
One result that lives in text rather than a panel: AdaLead cannot exploit ISM basins -- warm-started
on 8 ISM optima it never improved on 1.1929 across 300 generations, collapsing to a monoculture.
LEGACY SCAFFOLD (chr4:29,480,218, EBFP cargo): absolute target activity is ~10x higher than the
pIGLET14a / beta-globin minP / mNeonGreen reporter used for wet-lab candidates. Rankings and ratios
are scaffold-independent; absolute T and B are not comparable to real-scaffold figures. Scores are
best-over-trajectory, not endpoints, and are aggregate log_gap only -- no per-cell-type profile
exists for any non-ISM method.
ISM is agent-callable on all five oracles (4 MCP tools); Ledidi on the Decima family only; SA,
stochastic hill climbing, AdaLead and FastSeqProp are single-oracle research implementations with no
agent-facing interface."""


def _color(method: str) -> str:
    return COLORS.get(method, _DEFAULT)


def _short(method: str) -> str:
    return _SHORT.get(method, method.lower())


def load_data(seq_dir: Path) -> dict:
    """Read every committed CSV under sequences/, keyed by file stem."""
    data = {}
    for stem in _CSV_STEMS:
        path = Path(seq_dir) / f"{stem}.csv"
        if path.exists():
            data[stem] = pd.read_csv(path)
    return data


def _extra_measurements(method: str, ism_seed_dist: pd.DataFrame, gumbel: pd.DataFrame,
                        repro: pd.DataFrame, matched: float) -> tuple:
    """Every additional measurement that genuinely exists for a method, and what varied.

    Returns (values, label). Empty for the n=1 methods -- we draw nothing rather than
    imply a distribution that was never measured.
    """
    if method == "ISM":
        return list(ism_seed_dist["final_log_gap"]), "8 varied starts"
    # The FastSeqProp replicates in reproducibility_spread.csv and
    # gumbel_sweep_scores.csv were ALL measured with the oracle in train() mode. The
    # filled markers for those two arms are now eval-mode reruns, so plotting the old
    # values as a spread would present a defect as run-to-run variance -- for STE it
    # would draw a 0.53-0.98 range that is really train-vs-eval, not noise. They are
    # withheld until eval-mode replicates exist. The caption says so.
    if method in ("FastSeqProp-Gumbel", "FastSeqProp-STE"):
        return [], ""
    return [], ""


def _panel_a_final_points(ax, final: pd.DataFrame, ism_seed_dist: pd.DataFrame,
                          gumbel: pd.DataFrame, repro: pd.DataFrame) -> None:
    """a. final log_gap per optimizer, as POINTS.

    Deliberately not a bar chart: a bar implies a summary statistic over a distribution,
    and SA / AdaLead / Ledidi are n=1. A single dot asserts a single measurement.
    """
    df = final.sort_values("final_log_gap", ascending=False).reset_index(drop=True)
    methods = list(df["method"])
    measured, single = [], []
    for i, row in df.iterrows():
        m = row["method"]
        matched = float(row["final_log_gap"])
        ax.scatter([i], [matched], s=42, color=_color(m), zorder=6)
        ax.annotate(f"{matched:.2f}", (i, matched), xytext=(7, 0),
                    textcoords="offset points", ha="left", va="center")
        extra, what = _extra_measurements(m, ism_seed_dist, gumbel, repro, matched)
        if extra:
            n = len(extra)
            xs = [i + (j - (n - 1) / 2) * 0.09 for j in range(n)]
            ax.scatter(xs, extra, s=11, facecolors="none", edgecolors=_color(m),
                       lw=0.6, zorder=5)
            lo, hi = min(extra + [matched]), max(extra + [matched])
            ax.plot([i, i], [lo, hi], color=_color(m), lw=0.6, alpha=0.6, zorder=4)
            measured.append(f"{_short(m)} {what}")
        else:
            single.append(_short(m))
    ax.axhline(0, color="k", lw=0.4)
    ax.set_xticks(range(len(df)))
    ax.set_xticklabels([_short(m) for m in methods], rotation=30, ha="right")
    ax.set_xlim(-0.6, len(df) - 0.4)
    ax.set_xlabel("optimizer")
    ax.set_ylabel("final log_gap = log(t+ε) − log(b+ε), ε=0.1")
    ax.set_title("a. final log_gap at each method's own configuration\n(budgets NOT matched — see panel b and the caption)")
    ax.set_ylim(-0.12, 1.30)
    ax.annotate(
        "filled = matched seed42 run\nopen = the only other measurements that exist:\n"
        + "\n".join(f"   {t}" for t in measured)
        + f"\n{' · '.join(single)} — n=1, no replicate exists",
        xy=(0.98, 0.97), xycoords="axes fraction", ha="right", va="top")


def _panel_b_budget_ladder(ax, budget: pd.DataFrame) -> None:
    """b. best log_gap vs compute budget. At matched budget the E0 ordering dissolves."""
    for method in _DISCRETE:
        g = budget[budget["method"] == method].sort_values("budget_calls")
        if not len(g):
            continue
        ax.plot(g["budget_calls"], g["log_gap"], color=_color(method), lw=1.1,
                marker="o", markersize=3.5, markeredgecolor="white",
                markeredgewidth=0.4, label=_short(method))
    ax.set_xscale("log")
    ax.axhline(0, color="k", lw=0.3)
    ax.set_xlabel("compute budget (oracle calls = daniodecima forward passes, log scale)")
    ax.set_ylabel("best log_gap = log(t+ε) − log(b+ε), ε=0.1")
    ax.set_title("b. crossover — sa/adalead beat ism below ~20k calls")
    ax.legend(frameon=False, loc="lower right")


def _panel_c_convergence(ax, combined: pd.DataFrame) -> None:
    """c. convergence vs CUMULATIVE oracle calls -- the comparable axis.

    Method-native steps are not comparable (an ISM round is 600 calls, an SA iteration 8),
    and plotting against them flatters ISM. Converting to cumulative calls fixes that.
    Gradient methods are omitted: a gradient step is not a forward-pass equivalent.
    """
    for method in _DISCRETE:
        g = combined[combined["method"] == method].sort_values("step")
        if not len(g):
            continue
        calls = g["step"] * _CALLS_PER_STEP[method]
        ax.plot(calls, g["log_gap"], color=_color(method), lw=1.0, label=_short(method))
    ax.set_xscale("log")
    ax.axhline(0, color="k", lw=0.3)
    ax.set_xlabel("cumulative oracle calls (daniodecima forward passes, log scale)")
    ax.set_ylabel("log_gap = log(t+ε) − log(b+ε), ε=0.1")
    ax.set_title("c. convergence on a comparable compute axis")
    ax.annotate("ism climbs late but steeply · sa is non-monotone by design\n"
                "gradient methods omitted — a gradient step is not a forward pass",
                xy=(0.03, 0.97), xycoords="axes fraction", ha="left", va="top")
    ax.legend(frameon=False, loc="lower right")


def _panel_d_target_vs_background(ax, budget: pd.DataFrame) -> None:
    """d. target vs background at matched 60k -- equal log_gap != equal brightness.

    This is the one thing panel b cannot show: log_gap is a composite, so ISM and SA land
    at nearly the same specificity with very different absolute target activity.
    """
    at60 = budget[budget["budget_calls"] == 60000]
    offsets = {"ISM": (9, 0), "AdaLead": (9, 6), "SA": (9, -8)}
    for _, row in at60.iterrows():
        ax.scatter(row["background_mean"], row["target_mean"], s=48,
                   color=_color(row["method"]), zorder=5)
        ax.annotate(f"{_short(row['method'])}  t={row['target_mean']:.2f}, "
                    f"log_gap {row['log_gap']:.2f}",
                    (row["background_mean"], row["target_mean"]),
                    xytext=offsets.get(row["method"], (9, 0)),
                    textcoords="offset points", ha="left", va="center")
    lim = max(at60["target_mean"].max(), at60["background_mean"].max()) * 1.12 + 1e-6
    ax.plot([0, lim], [0, lim], ls=":", color="k", lw=0.6)
    ax.set_xlim(0, lim)
    ax.set_ylim(0, lim)
    ax.set_xlabel("background mean activity (b)")
    ax.set_ylabel("target mean activity (t)")
    ax.set_title("d. equal log_gap ≠ equal brightness (at matched 60k calls)")
    ax.annotate("ism and sa differ by 0.03 in log_gap\nbut by 36% in target activity",
                xy=(0.97, 0.06), xycoords="axes fraction", ha="right", va="bottom")


def render(data: dict, out_png: Path, halt_on_fail: bool = True, svg: bool = True) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(9.5, 7.6), constrained_layout=True)
    (axA, axB), (axC, axD) = axes
    for ax in axes.flat:
        ax.tick_params(which="both", width=0.4, length=2.5)

    _panel_a_final_points(axA, data["final_scores"], data["ism_seed_distribution"],
                          data["gumbel_sweep_scores"], data["reproducibility_spread"])
    _panel_b_budget_ladder(axB, data["budget_scores"])
    _panel_c_convergence(axC, data["combined_trajectories"])
    _panel_d_target_vs_background(axD, data["budget_scores"])

    fig.suptitle(
        "mhb @ 16hpf · log_gap (ε=0.1) · seed42 · legacy scaffold (chr4 + ebfp cargo)",
        fontsize=8,
    )
    if svg:
        # save_figure emits PNG + PDF; add SVG for downstream vector editing
        fig.savefig(str(Path(out_png).with_suffix(".svg")), format="svg", bbox_inches="tight")
    save_figure(fig, str(out_png), dpi=300, halt_on_fail=halt_on_fail)
    plt.close(fig)


def main(argv=None) -> int:
    here = Path(__file__).parent
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--seq-dir", default=str(here / "sequences"))
    ap.add_argument("--out-png", default=str(here / "figures" / "si3_optimizer_choice.png"))
    ap.add_argument("--no-halt", action="store_true",
                    help="do not abort on a figure-style harness violation")
    ap.add_argument("--no-svg", action="store_true", help="skip the .svg output")
    ap.add_argument("--print-caption", action="store_true", help="print the caption and exit")
    args = ap.parse_args(argv)
    if args.print_caption:
        print(CAPTION)
        return 0
    data = load_data(Path(args.seq_dir))
    render(data, Path(args.out_png), halt_on_fail=not args.no_halt, svg=not args.no_svg)
    suffixes = "(+ .pdf" + ("" if args.no_svg else " + .svg") + ")"
    print(f"wrote {args.out_png} {suffixes}")
    return 0


if __name__ == "__main__":
    import sys as _sys
    print(
        "WARNING: this figure is RETIRED and superseded by si3_replication "
        "(make_si3_replication_figure.py). It is n=1 on the legacy chr4/EBFP "
        "scaffold. Do not cite its ordering. See the module docstring.",
        file=_sys.stderr,
    )
    raise SystemExit(main())
