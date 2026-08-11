#!/usr/bin/env python3
"""Render SI-3: why greedy ISM is the default optimizer (MHB@16hpf, log_gap, seed42).

Six panels, three legs of the argument (spec section 1):
  leg 1 -- at iso-compute ISM is not slower and wins on target brightness   -> b, c, d
  leg 2 -- ISM needs no per-target tuning                                   -> f
  leg 3 -- gradient methods fail architecturally on masked large contexts   -> e

  a) final log_gap per optimizer, each at its OWN default budget (not iso-compute)
  b) log_gap vs oracle calls -- the matched-compute ladder, crossover annotated
  c) wall-clock vs oracle calls -- cost parity; kills the "~55x slower" framing
  d) target vs background at matched 60k -- ISM buys brightness
  e) Ledidi loss divergence -- the failure is architectural, not budget-limited
  f) spread under start sequence / hyperparameters / nothing

All inputs are committed CSVs under sequences/. Legacy scaffold (chr4 + EBFP):
rankings and ratios are scaffold-independent, absolute T values are NOT.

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

# stable colorblind-safe color per method, keyed by NAME so a bar and its
# trajectory line always match regardless of plot order
_METHOD_ORDER = ["ISM", "FastSeqProp-STE", "SA", "FastSeqProp-Gumbel", "AdaLead", "Ledidi"]
COLORS = dict(zip(_METHOD_ORDER, get_palette(len(_METHOD_ORDER), "qual")))
_DEFAULT = "#777777"

_CSV_STEMS = [
    "final_scores", "budget_scores", "budget_walltime", "ism_seed_distribution",
    "gumbel_sweep_scores", "ledidi_loss_trajectory", "ledidi_cross_target",
    "reproducibility_spread", "combined_trajectories",
]

# The three E0 operating points, for the star markers in panel b
_AS_BENCHMARKED = {"ISM": 60000, "SA": 8000, "AdaLead": 240}
_DISCRETE = ["ISM", "SA", "AdaLead"]

# short tick labels -- the full names collide at 6 bars (and the Avenir/Arial
# fallback has no glyph for star/triangle, so annotations stay ASCII)
_SHORT = {"FastSeqProp-STE": "fsp-ste", "FastSeqProp-Gumbel": "fsp-gumbel"}


def _short(method: str) -> str:
    return _SHORT.get(method, method.lower())

CAPTION = """SI-3. Greedy ISM as the default optimizer. Six optimizers compared on a matched
configuration (midbrain-hindbrain boundary @ 16 hpf; log_gap = log(T+e) - log(B+e), e = 0.1;
background = mean of all other 16 hpf cell types; identical 200 bp seed42 start; DanioDecima).
(a) Final log_gap at each method's default budget -- NOT iso-compute. Gumbel is shown at its
best-of-6-config sweep value (0.098), with its default-hyperparameter value (0.060) as an open
marker; the sweep refuted the hypothesis that Gumbel was merely mis-tuned. The ISM overlay is
n=8 VARIED STARTS -- a seed distribution, not a matched error bar; all 8 were still improving at
round 100, so the range is a lower bound. Ledidi is n=1 on this target and objective.
(b) At matched oracle budget the ordering largely dissolves: ISM 0.989 / SA 0.957 / AdaLead 0.888
at 60k, and at <=20k SA and AdaLead EXCEED ISM -- greedy ISM is sample-inefficient early. ISM's
rungs are 1,800 / 7,800 / 19,800 because its budget quantises as steps x 200 x 3, so the 20k
comparison carries a 1% budget mismatch. AdaLead's 60k point excludes offspring, so its true call
count likely exceeds 60k and that point is slightly flattered.
(c) Wall-clock tracks oracle calls across all three discrete methods, so the apparent speed gap in
(a) is a budget confound rather than a per-call cost. Open markers give time-to-best: at 60k calls
ISM reaches its best result in 10,049 s versus 13,735 s (SA) and 14,802 s (AdaLead) -- the fastest
of the three, not the slowest. (d) At matched 60k, ISM reaches 24-36% higher target activity at
comparable specificity. (e) Ledidi's edit penalty is computed over the full 524 kb context and
dominates the objective: input loss climbs 15,173 -> 39,184 while output loss falls to 0.013, so
total loss rises off its own early minimum. Restricting the penalty to the 200 bp element did not
help (0.0101 vs 0.0104), and identical scores at 200 / 300 / 315 iterations show the failure is
architectural rather than budget-limited. (f) Spread under start sequence (ISM), hyperparameters
(Gumbel), and re-running an identical config at a fixed seed (FastSeqProp-STE).
All runs use the LEGACY SCAFFOLD (chr4:29,480,218, EBFP cargo), under which absolute target
activity is ~10x higher than the pIGLET14a / beta-globin minP / mNeonGreen reporter used for
wet-lab candidates; optimizer rankings and ratios are scaffold-independent, but absolute T values
here are not comparable to real-scaffold figures. n=1 seed per method except where noted. Scores
are aggregate log_gap only: no per-cell-type profile exists for any non-ISM method.
ISM is agent-callable on all five oracles (4 MCP tools); Ledidi on the Decima family only; SA,
stochastic hill climbing, AdaLead and FastSeqProp are single-oracle research implementations with
no agent-facing interface."""


def _color(method: str) -> str:
    return COLORS.get(method, _DEFAULT)


def load_data(seq_dir: Path) -> dict:
    """Read every committed CSV under sequences/, keyed by file stem."""
    data = {}
    for stem in _CSV_STEMS:
        path = Path(seq_dir) / f"{stem}.csv"
        if path.exists():
            data[stem] = pd.read_csv(path)
    return data


def _panel_a_final_bars(ax, final: pd.DataFrame, ism_seed_dist: pd.DataFrame,
                        gumbel: pd.DataFrame) -> None:
    """a. final log_gap per optimizer, each at its OWN default budget.

    Gumbel is drawn at its best-of-sweep value: the 6-config sweep REFUTED the
    "Gumbel was merely mis-tuned" hypothesis, so 0.0976 is its ceiling on that
    grid. The default-HP 0.0600 is kept as an open marker. Ledidi stays n=1.
    """
    df = final.copy()
    default_gumbel = float(df.loc[df["method"] == "FastSeqProp-Gumbel", "final_log_gap"].iloc[0])
    sweep_best = float(gumbel.loc[gumbel["arm"] == "Gumbel", "best_hard_score"].max())
    df.loc[df["method"] == "FastSeqProp-Gumbel", "final_log_gap"] = sweep_best
    df = df.sort_values("final_log_gap", ascending=False).reset_index(drop=True)

    methods = list(df["method"])
    bars = ax.bar(range(len(df)), df["final_log_gap"], color=[_color(m) for m in methods])
    ax.set_xticks(range(len(df)))
    ax.set_xticklabels([_short(m) for m in methods], rotation=30, ha="right")
    ax.set_xlabel("optimizer")
    ax.set_ylabel("final log_gap = log(t+ε) − log(b+ε), ε=0.1")
    ax.set_title("a. final log_gap at each method's own default budget\n(not iso-compute — see panel b)")
    ax.axhline(0, color="k", lw=0.4)
    for rect, v in zip(bars, df["final_log_gap"]):
        ax.text(rect.get_x() + rect.get_width() / 2, v, f"{v:.2f}", ha="center",
                va="bottom" if v >= 0 else "top")

    gi = methods.index("FastSeqProp-Gumbel")
    ax.scatter([gi], [default_gumbel], s=18, facecolors="none", edgecolors="black",
               lw=0.6, zorder=6)
    # the caption explains this in full; the panel needs only a pointer
    ax.annotate(f"open circle = default hps ({default_gumbel:.2f});\n"
                f"bar = best of 6 tuned configs",
                xy=(0.98, 0.93), xycoords="axes fraction", ha="right", va="top")

    if len(ism_seed_dist) and "ISM" in methods:
        ix = methods.index("ISM")
        ys = ism_seed_dist["final_log_gap"].tolist()
        n = len(ys)
        xs = [ix + (i - (n - 1) / 2) * 0.05 for i in range(n)]
        ax.scatter(xs, ys, s=10, color="black", alpha=0.85, zorder=6)
        ax.plot([ix, ix], [min(ys), max(ys)], color="black", lw=0.8, zorder=5)
        ax.annotate(f"ism, n={n} varied starts\n{min(ys):.2f}–{max(ys):.2f}",
                    (ix, max(ys)), ha="left", va="bottom", xytext=(6, 0),
                    textcoords="offset points")
    ax.set_ylim(top=max(ism_seed_dist["final_log_gap"].max() * 1.22, 1.0))


def _panel_b_budget_ladder(ax, budget: pd.DataFrame) -> None:
    """b. log_gap vs oracle calls. At matched budget the E0 ordering largely dissolves."""
    for method in _DISCRETE:
        g = budget[budget["method"] == method].sort_values("budget_calls")
        if not len(g):
            continue
        ax.plot(g["budget_calls"], g["log_gap"], color=_color(method), lw=1.1,
                marker="o", markersize=3, markeredgecolor="white",
                markeredgewidth=0.4, label=_short(method))
    for method, calls in _AS_BENCHMARKED.items():
        row = budget[(budget["method"] == method) & (budget["budget_calls"] == calls)]
        if len(row):
            ax.scatter(row["budget_calls"], row["log_gap"], marker="*", s=130,
                       color=_color(method), edgecolor="black", lw=0.4, zorder=6)
    ax.set_xscale("log")
    ax.axhline(0, color="k", lw=0.3)
    ax.set_xlabel("oracle calls (compute budget, log scale)")
    ax.set_ylabel("best log_gap = log(t+ε) − log(b+ε), ε=0.1")
    ax.set_title("b. crossover — sa/adalead beat ism below ~20k calls")
    ax.annotate("stars = the operating points shown in a\n"
                "ism rungs are 1,800 / 7,800 / 19,800, so the\n"
                "20k tier carries a 1% budget mismatch",
                xy=(0.03, 0.97), xycoords="axes fraction", ha="left", va="top")
    ax.legend(frameon=False, loc="lower right")


def _panel_c_cost_parity(ax, walltime: pd.DataFrame) -> None:
    """c. wall-clock vs oracle calls -- all three discrete methods collapse onto one trend.

    "ISM is ~55x slower" is a budget confound: ISM was given ~120x more oracle
    calls, not charged more per call. Open markers give time-to-best for every
    method, which is the stronger result -- at 60k ISM is the FASTEST of the
    three to its best answer. harmonize.py conflates these two quantities.
    """
    for method in _DISCRETE:
        g = walltime[walltime["method"] == method].sort_values("budget_calls")
        if not len(g):
            continue
        ax.plot(g["budget_calls"], g["wall_total_s"], color=_color(method), lw=1.1,
                marker="o", markersize=3, markeredgecolor="white",
                markeredgewidth=0.4, label=_short(method))
        ax.scatter(g["budget_calls"], g["time_to_best_s"], marker="v", s=22,
                   facecolors="none", edgecolors=_color(method), lw=0.7, zorder=6)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("oracle calls (compute budget, log scale)")
    ax.set_ylabel("wall-clock time (s, log scale)")
    ax.set_title("c. cost tracks oracle calls — the speed gap is a confound")
    ax.annotate("filled = run total; open = time to best\n"
                "all three collapse onto one trend, so ism was\n"
                "given ~120x more calls, not charged more per call\n"
                "at 60k, time to best: ism 10,049 s < sa 13,735 s\n"
                "< adalead 14,802 s — ism is the fastest, not slowest",
                xy=(0.03, 0.97), xycoords="axes fraction", ha="left", va="top")
    ax.legend(frameon=False, loc="lower right")


def _panel_d_target_vs_background(ax, budget: pd.DataFrame) -> None:
    """d. target vs background at matched 60k -- ISM buys brightness at equal specificity."""
    at60 = budget[budget["budget_calls"] == 60000]
    # stagger the labels: adalead and sa sit close together
    offsets = {"ISM": (8, 0), "AdaLead": (8, 6), "SA": (8, -8)}
    for _, row in at60.iterrows():
        ax.scatter(row["background_mean"], row["target_mean"], s=45,
                   color=_color(row["method"]), zorder=5)
        ax.annotate(f"{_short(row['method'])}  t={row['target_mean']:.2f}, "
                    f"log_gap {row['log_gap']:.2f}",
                    (row["background_mean"], row["target_mean"]),
                    xytext=offsets.get(row["method"], (8, 0)),
                    textcoords="offset points", ha="left", va="center")
    lim = max(at60["target_mean"].max(), at60["background_mean"].max()) * 1.12 + 1e-6
    ax.plot([0, lim], [0, lim], ls=":", color="k", lw=0.6)
    ax.set_xlim(0, lim)
    ax.set_ylim(0, lim)
    ax.set_xlabel("background mean activity (b)")
    ax.set_ylabel("target mean activity (t)")
    ax.set_title("d. at matched 60k calls ism reaches the highest activity")
    ax.annotate("above the diagonal = specific",
                xy=(0.97, 0.03), xycoords="axes fraction", ha="right", va="bottom")


def _panel_e_ledidi_mechanism(ax, traj: pd.DataFrame, cross: pd.DataFrame) -> None:
    """e. why gradient editing fails: the edit penalty is counted over all 524 kb.

    input_loss climbs while output_loss collapses, so total_loss rises off its own
    early minimum -- the optimizer is pulled by the wrong term. Restricting the
    penalty to the 200 bp element made it marginally WORSE, and identical scores
    at 200 / 300 / 315 iterations show it had already plateaued.
    """
    led = _color("Ledidi")
    ax.plot(traj["iteration"], traj["input_loss"], color=led, lw=1.1,
            label="input loss (edits over 524 kb)")
    ax.set_xlabel("ledidi iteration")
    ax.set_ylabel("input loss (edits over the full 524 kb context)")
    ax.set_ylim(14000, 43000)

    ax2 = ax.twinx()
    ax2.plot(traj["iteration"], traj["output_loss"], color="k", lw=1.0, ls="--",
             label="output loss (the objective)")
    ax2.set_ylabel("output loss (the objective)")
    ax2.set_ylim(0, 1.05)
    ax2.spines["top"].set_visible(False)
    ax2.tick_params(which="both", width=0.4, length=2.5)

    ax.set_title("e. ledidi's 524 kb edit penalty dominates the objective")
    # direct labelling beats a legend at n=2 series (figure-style guidance)
    ax.annotate("input loss — rises", xy=(0.99, 0.99), xycoords="axes fraction",
                color=led, ha="right", va="top")
    ax.annotate("output loss — collapses", xy=(0.99, 0.14), xycoords="axes fraction",
                color="k", ha="right", va="bottom")
    rows = "\n".join(
        f"  {r['condition']}: {r['ledidi_score']:.4f} vs ism {r['ism_score']:.4f}"
        for _, r in cross.iterrows()
    )
    ax.annotate(
        "input loss 15,173→39,184 while output loss→0.013,\n"
        "so total loss rises off its minimum at iter 14.\n"
        "element-only penalty was worse; identical scores at\n"
        "200 / 300 / 315 iters → plateaued, not budget-limited.\n"
        "n=2 targets, 2 objectives —\n" + rows,
        xy=(0.38, 0.60), xycoords="axes fraction", ha="left", va="top")


def _panel_f_robustness(ax, ism_seed_dist: pd.DataFrame, gumbel: pd.DataFrame,
                        repro: pd.DataFrame) -> None:
    """f. spread under what you cannot control per-target.

    Three DIFFERENT kinds of variation, deliberately not reduced to a shared
    variance metric: ISM over varied starts, Gumbel over hyperparameters, and
    FastSeqProp-STE over nothing at all (same config, same seed 42).
    """
    strips = [
        ("ism\nstart varies", "ISM", ism_seed_dist["final_log_gap"].tolist()),
        ("gumbel\nhps vary", "FastSeqProp-Gumbel",
         gumbel.loc[gumbel["arm"] == "Gumbel", "best_hard_score"].tolist()),
        ("fsp-ste\nnothing varies", "FastSeqProp-STE", repro["log_gap"].tolist()),
    ]
    for i, (label, method, ys) in enumerate(strips):
        n = len(ys)
        xs = [i + (j - (n - 1) / 2) * 0.08 for j in range(n)]
        ax.scatter(xs, ys, s=14, color=_color(method), zorder=5)
        ax.plot([i, i], [min(ys), max(ys)], color=_color(method), lw=0.8, zorder=4)
        ax.annotate(f"n={n}\n{min(ys):.2f}–{max(ys):.2f}", (i, max(ys)), xytext=(0, 4),
                    textcoords="offset points", ha="center", va="bottom")
    ax.set_xticks(range(len(strips)))
    ax.set_xticklabels([s[0] for s in strips])
    ax.set_xlim(-0.6, len(strips) - 0.4)
    ax.set_ylim(-0.05, 1.45)
    ax.set_xlabel("source of variation")
    ax.set_ylabel("log_gap = log(t+ε) − log(b+ε), ε=0.1")
    ax.set_title("f. ism's varied-start spread clears every tuned alternative")
    ax.annotate("three different sources of variation —\nnot a shared variance metric",
                xy=(0.72, 0.97), xycoords="axes fraction", ha="center", va="top")


def render(data: dict, out_png: Path, halt_on_fail: bool = True) -> None:
    fig, axes = plt.subplots(2, 3, figsize=(13.5, 8.4), constrained_layout=True)
    # extra gutter so panel c's x ticks clear panel f's y ticks
    fig.get_layout_engine().set(h_pad=0.06, w_pad=0.04)
    (axA, axB, axC), (axD, axE, axF) = axes
    for ax in axes.flat:
        ax.tick_params(which="both", width=0.4, length=2.5)

    _panel_a_final_bars(axA, data["final_scores"], data["ism_seed_distribution"],
                        data["gumbel_sweep_scores"])
    _panel_b_budget_ladder(axB, data["budget_scores"])
    _panel_c_cost_parity(axC, data["budget_walltime"])
    _panel_d_target_vs_background(axD, data["budget_scores"])
    _panel_e_ledidi_mechanism(axE, data["ledidi_loss_trajectory"], data["ledidi_cross_target"])
    _panel_f_robustness(axF, data["ism_seed_distribution"], data["gumbel_sweep_scores"],
                        data["reproducibility_spread"])

    fig.suptitle(
        "mhb @ 16hpf · log_gap (ε=0.1) · seed42 · legacy scaffold (chr4 + ebfp cargo)",
        fontsize=8,
    )
    save_figure(fig, str(out_png), dpi=300, halt_on_fail=halt_on_fail)
    plt.close(fig)


def main(argv=None) -> int:
    here = Path(__file__).parent
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--seq-dir", default=str(here / "sequences"))
    ap.add_argument("--out-png", default=str(here / "figures" / "si3_optimizer_choice.png"))
    ap.add_argument("--no-halt", action="store_true",
                    help="do not abort on a figure-style harness violation")
    ap.add_argument("--print-caption", action="store_true", help="print the caption and exit")
    args = ap.parse_args(argv)
    if args.print_caption:
        print(CAPTION)
        return 0
    data = load_data(Path(args.seq_dir))
    render(data, Path(args.out_png), halt_on_fail=not args.no_halt)
    print(f"wrote {args.out_png} (+ .pdf)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
