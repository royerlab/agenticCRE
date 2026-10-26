**The k-mer out-of-distribution score separates gross degeneracy and little else.**
(**a**) Receiver operating characteristic for the `polygraph_score` k-mer OOD percentile on
the zebrafish CRE catalog reference, with label 1 = negative. Five hundred held-out
200 bp catalog sequences, which the cached reference embedding never saw, are ranked
against three 500-sequence negative sets: GC-matched random (blue), dinucleotide-shuffled
(purple) and homopolymer / low complexity (amber). Only the degenerate control separates
cleanly. The two composition-matched negatives stay near the chance diagonal, and their
curves cross, so neither one dominates the other at every cutoff.
(**b**) The same three comparisons for `quick_ood_score` on the DanioDecima full-window
reference. The AUROC ordering is the same, so the result does not depend on which reference
the score was built from.
(**c**) Area under each curve, both references per row: filled circle, CRE catalog; open
circle, DanioDecima full-window. Discrimination is near perfect against low-complexity
negatives (0.9989 and 0.9997), modest against GC-matched random negatives (0.6800 and
0.6414) and close to chance against dinucleotide-shuffled negatives (0.6143 and 0.6098).
Pooled over all three negative sets (1500 negatives) it reaches 0.7644 and 0.7503, below the
0.80 criterion the validation run set for itself and quoted from its task brief. The grey
rule rises from the 0.80 tick. Negative sets are constructed sequences scored by the
production engine, seed 42, k = 6.
All eight values are re-derived when the figure is built, by integrating the stored vector
ROC curves of that run, and each reproduces the run's own reported table to four decimals;
no sequence was re-scored, because the per-sequence scores were never exported. The pooled
value is computed as the mean of the three per-type values. That is an identity, not an
approximation: the run scores its 500 positives once per reference and ranks all three
equal-sized negative sets against that one array, so the pooled pair set is the disjoint
union of three equal blocks. The build reads that design out of the run's own frozen script
and fails if it changes. The 146 ISM and AutoDesign sequences the run also scored are not
shown: they carry no label, so they are not evidence about discrimination.
This figure supports treating the OOD percentile as an advisory gross-artifact filter. It
does not support using it alone to certify that a designed sequence is natural, and it says
nothing about enhancer function.
