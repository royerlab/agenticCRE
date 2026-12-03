# Legend draft: the simulated-panel SI figure

Draft for the author. It is not in the manuscript. The author applies it to
`sections/supplementary.tex` in the paper repository; nothing here edits a `.tex` file.

- Figure: `../figures/FigureSI_simulated.pdf`, 170.0 x 100.7 mm, built by `panel_si_sim.py`
  and composed by `assemble.py --only figSIsim`.
- Every numeral in the caption below is checked against the build by `test_si_sim.py`.
- Issue #592.

## Caption

```latex
% ---------------------------------------------------------------- (SI-SIMPANEL) simulated panel vs experts
\begin{figure}[htbp]
\centering
\makebox[\textwidth][c]{\includegraphics{supp_figures/Fig2_evaluation/FigS_simulated_eval/FigS_simulated_eval}}
\caption{\textbf{Simulated reviewers grade the same traces more leniently than the experts.}
\textbf{a},~Two panels scored the 34 CRE-DesignBench traces on the same 15 rubric items. Five experts made 2,550 marks. Ten simulated reviewers made 5,100 marks; each one is a language-model persona that ran on Haiku (2 personas), Sonnet (4) or Opus (4).
\textbf{b},~Pass rate, yes/(yes + no), of the experts (black circles) and of the simulated reviewers (amber squares) on each rubric item, on the rows and the scale of Fig.~\ref{fig:evaluation}c. Diamonds give the pooled rate over all 15 items and over each family of the rubric, and the dashed lines carry the two overall rates through the items. The experts passed 85.4\% of 1,988 judged marks and the simulated reviewers passed 93.5\% of 3,814. Open marks are the six items that apply only to some runs.
\textbf{c},~Pass rate of the simulated reviewers minus pass rate of the experts, in percentage points, on the rows of \textbf{b}. Black marks use the rule of \textbf{b}, the judged rule. Grey dots use the brief rule, which also counts a mark of `not applicable, the agent did not do it' as a fail. The simulated reviewers were more lenient on 11 of 15 items and stricter on 4. The three largest differences (37.4, 35.6 and 33.8 points) are on items that apply only to some runs. Under the brief rule these three fall to 9.0, 18.2 and 26.7 points, and the difference on `impossibility reasonable' rises from 11.0 to 43.4 points.
Lines show 95\% percentile bootstrap intervals from resampling of the 34 traces; in \textbf{c} each resample is applied to both panels. The simulated marks include 120 marks on 12 trace--item pairs whose rubric hint names the trace; without them the overall simulated rate is 93.6\%. Seniority and model tier change together across the ten personas, so the figure pools the personas and shows no effect of either.}
\label{fig:si-simulated-eval}
\end{figure}
```

Where it goes: after the `\end{figure}` that follows `\label{fig:si-reproducibility}`
(`sections/supplementary.tex:298` in the paper repository at `30a774f`), before the
`Table S1` comment line.

The include line prints the figure at its built width of 170.0 mm, the way
`supplementary.tex:308` prints the 170 mm Table S1. The text width is 165.9 mm. The other
choice is `\includegraphics[width=\textwidth]{...}`: it prints the 6 pt labels at 5.86 pt,
which is the scale at which Fig. 2 prints. Neither line was compiled.

## What the caption leaves to Methods

- The number of bootstrap resamples. The experts' per-item intervals are the ones
  `stats.json` stores (2,000 resamples); every other interval uses 4,000. Seed 20261005.
- The reasoning effort of each persona. The harness roster
  (`analysis/simulated-reviewer-panel/harness/v2/panel_v2.wf.js`, lines 19 to 28) sets
  R1 Haiku low, R2 Haiku medium, R3 Sonnet low, R4 Sonnet medium, R5 and R6 Sonnet high,
  R7 and R8 Opus medium, R9 Opus high, R10 Opus extra-high.
- Agreement inside each panel (Krippendorff's alpha, Gwet's AC1) and the shares of
  not-applicable marks. They are in `FigureSI_simulated_source_data.csv`, per row.
