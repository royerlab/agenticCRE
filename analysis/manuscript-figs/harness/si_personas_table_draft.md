# Table draft: the ten simulated reviewers

Draft for the author. It is not in the manuscript. The author applies it to
`sections/supplementary.tex` in the paper repository; nothing here edits a `.tex` file.

- `table_si_personas.py` writes this file. Do not edit it by hand: run the script.
- `tests/unit/test_si_persona_table.py` holds every cell of the table as a literal and
  fails when this file differs from a new build.
- Issue #597.

## Table

```latex
\begin{table}[h]
\centering
\small
\caption{\textbf{The ten simulated reviewers.}
Each simulated reviewer is a language-model persona with a written profile of
a role in a zebrafish laboratory. Seniority, model tier and reasoning effort
change together across the personas, so this table cannot separate their
effects. Each persona made 510 marks, one for each of the 15 rubric items on
each of the 34 traces. ``Judged'' is the number of Yes and No marks, and
``Pass'' is Yes over Yes-plus-No (the ``judged'' rule; Methods). The number of
judged marks differs between personas because a persona can mark an item not
applicable or abstain. For each persona the marks include 12 on
trace--item pairs whose rubric hint names the trace.}
\label{tab:si-personas}
\begin{tabular}{@{}llp{5.3cm}llrr@{}}
\hline
Persona & Seniority & Role in the profile & Model & Effort & Judged & Pass (\%)\\
\hline
R1 & junior & Rotation student / junior research assistant, 1 year & Haiku & low & 353 & 97.2\\
R2 & junior & Research associate, 3 years & Haiku & medium & 354 & 96.3\\
R3 & mid & Senior research associate / lab manager, 6 years & Sonnet & low & 326 & 100.0\\
R4 & mid & PhD student, year 2 & Sonnet & medium & 344 & 94.8\\
R5 & senior-mid & PhD student, year 5 & Sonnet & high & 396 & 96.0\\
R6 & senior-mid & Postdoc, year 2 & Sonnet & high & 401 & 95.5\\
R7 & senior & Postdoc, year 4 & Opus & medium & 415 & 92.0\\
R8 & senior & Staff scientist, 10 years & Opus & medium & 394 & 94.7\\
R9 & principal & Senior staff scientist, 15 years & Opus & high & 413 & 83.3\\
R10 & principal & Senior staff scientist / group leader, 20 years & Opus & extra-high & 418 & 88.3\\
\hline
All &  &  &  &  & 3,814 & 93.5\\
\hline
\end{tabular}
\end{table}
```

Where it goes: after the `\end{table}` of the rubric table, the one that holds
`\label{tab:si-rubric}`.

To cite it: in the "Simulated panel" paragraph of `sections/methods.tex`, add
`(Supp.~Table~\ref{tab:si-personas})` after "the senior level used Opus".

## What the table cannot show

- Which of seniority, model tier and reasoning effort moves the pass rate. They change
  together, and each seniority band holds two personas.
- A pass rate on one set of marks. Each persona decided which items applied, so the
  judged marks of two personas are different sets, from 326 to 418 marks.
- The titles as the panel read them. The panel read a scratch copy of `personas.json`
  that no longer exists. The mark file confirms the model and the seniority band of every
  persona, and the repository copy agrees with the roster on model and effort.
