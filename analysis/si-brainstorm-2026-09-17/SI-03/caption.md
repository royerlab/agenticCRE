**Supplementary Figure 3. Optimizer choice on the real pIGLET reporter.** Five optimizers
each ran from the same five random 200 bp starting sequences, giving 25 runs. Every value
is a prediction from the DanioDecima oracle (Zebrahub checkpoint, 304 heads), not a
wet-lab measurement. The target T is the midbrain–hindbrain boundary head at 16 hpf and
the background B is the mean of the other 24 heads at that same timepoint, so 25 of the
304 heads are used. The objective is the log gap, ln[(T + ε)/(B + ε)], with **ε = 0.1 for
every value in this figure**; a log gap computed at a different ε is a different quantity
and these numbers cannot be read against an SI panel that uses ε = 0 or ε = 0.01. The
reporter is the real wet-lab construct: the 200 bp CRE upstream of the 129 bp mouse
β-globin minimal promoter, driving mNeonGreen and an SV40 polyA signal, integrated at the
pIGLET14a attP site (GRCz11 chr14:32,826,253). Each endpoint is the hard-sequence
prediction recorded in the run's `best` field, which is the sequence that optimizer
returned; it is not a global optimum. One colour and one marker shape identify each
optimizer throughout: panel **a**, which names every method on its x axis, is the key.

**(a)** The five method means span 0.1164 log gap. Each column carries the five
individual endpoints, a bar at the mean and a whisker at the descriptive 95% Student-t
interval over those five shared starts (df = 4). Mean ± sample SD: AdaLead
1.1310 ± 0.0075, ISM 1.1177 ± 0.0266, SA 1.0748 ± 0.0256, Ledidi 1.0680 ± 0.0250,
FastSeqProp-STE 1.0145 ± 0.0239. Methods ran at their own selected settings, so this is
not an equal-compute comparison.

**(b)** Within-start differences against ISM. AdaLead minus ISM is +0.0133 with a 95%
interval of [−0.0238, +0.0504], so these five starts do not resolve AdaLead's advantage
over ISM. Failure to resolve a difference is not evidence of equivalence. The other three
contrasts are SA −0.0429 [−0.0945, +0.0086], Ledidi −0.0497 [−0.0600, −0.0393] and
FastSeqProp-STE −0.1032 [−0.1589, −0.0474]. All intervals are descriptive Student-t
intervals on five start-level differences (df = 4), unadjusted for multiple comparisons.
They do not sample targets, reporters or biological replicates.

**(c)** Best-so-far log gap against the measured number of input rows passed through the
model's forward method. ISM, AdaLead and SA were each given 60,000 forward rows and spent
60,000, 59,994–60,000 and 60,001; their trajectories are recorded at four rungs, 1,800,
7,800, 19,800 and 60,000. Each run carries its method's marker shape on every recorded
rung, so the markers are the meter's readings and the line between two of them is drawn.
Ledidi and FastSeqProp-STE stop on their own at 839–1,004 and
551 rows, which is 60–72× and 109× fewer forward rows than the 60,000-row arms, and they
have no trajectory, for two separate reasons: the oracle meter does not observe either
optimizer, and both finish below the first rung. The table in the panel's top band sets
these three figures against one reference arm, AdaLead, the best of the 60,000-row arms,
and names both of that arm's quantities in its head line, *vs AdaLead: 60,000 rows, mean
1.13*: the 60,000 forward rows that the first two columns are measured against, and the
mean endpoint of 1.131 that the third is. The columns are *Forward rows* spent, *Fold
fewer* against 60,000, and *Mean deficit* against 1.131. Ledidi ends 0.063 lower and
FastSeqProp-STE 0.116 lower.
Because both gradient arms ran from the same five starts as AdaLead, that difference of
means is also the mean paired difference, so the column has a single reading. A dashed
guide labelled *Ledidi median 1.07* marks Ledidi's median endpoint of 1.0741 across the
panel. After 19,800 forward rows, about twenty times Ledidi's whole spend, all five ISM
runs (0.852–1.035) and all five SA runs (0.980–0.998) are still below that guide, while
all five AdaLead runs (1.084–1.109) are above it. Forward rows count model input rows
only. The gradient arms also run backward passes, which are not counted, so no two arms
in this figure are at equal total compute, and runs were spread over five GPU models, so
no wall-clock or speed ranking is supported.

**(d)** T against B for the same 25 endpoints. The two ringed runs are both
FastSeqProp-STE, from different starts. They differ by 0.0008 in log gap and by a factor
of 1.36 in predicted target activity (T = 1.119 against T = 1.526), so a fixed log gap
constrains (T + 0.1)/(B + 0.1) and does not fix T. The ratio is written along the dotted
connector that joins those two runs, set on the emptiest stretch of the middle of that
line, so it belongs to the pair and to nothing else on the panel. The two grey curves are
the loci of constant log gap at 1.00 and 1.15; they bracket the point cloud, and each
carries its value on the outside of the pair, so no reference label is written into the
band where the data is. On this real reporter T runs 0.84–1.53 across all 25
endpoints. Two runs from different optimizers land on the same point of this panel:
AdaLead start 1 at (B = 0.3173, T = 1.1970) and ISM start 2 at (B = 0.3174, T = 1.1976),
whose log gaps differ by 0.0002. No marker size separates two points that close, so the
ISM square is drawn open around the filled AdaLead circle and both are named beside the
glyph. This is a second, run-level view of panel **b**: the two methods those five starts
cannot separate also produce one pair of predictions that agrees to three decimals.

Limits. Five random starts, one target, one timepoint, one checkpoint and one reporter.
This is not biological replication and not a general optimizer benchmark. The Ledidi arm
uses the corrected specificity setpoint 5.0 with a 1,000-iteration cap (2026-08-24 rerun),
which replaces the capped setpoint-1.0 result of 0.9928 still printed in the benchmark
README's 2026-08-20 summary. No legacy chr4 + EBFP value is combined with this experiment.

Open item for the author, printed on the figure. The SI-X3 source README states that the
legacy chr4 + EBFP scaffold runs about ten times hotter in absolute T, at T ≈ 10.4. That
ratio could not be reproduced from the sibling items' own frozen data: SI-1 records
T = 1.57 ± 0.34 and SI-2 records T = 1.34–1.72 for log-gap ε = 0.1 designs on the legacy
scaffold, against T = 0.84–1.53 here. The scaffolds are genuinely different and T must
never be compared across them, but the stated factor needs reconciling before submission.
