**Optimizing at a different insertion locus gives a different sequence and a score whose
transfer depends on the route.** Eight starting elements per target (five random, three
endogenous) were optimized by *in silico* mutagenesis at three loci — chr4 = MHB_default
(chr4:29480218), 14a = pIGLET14a (chr14:32826253), 24b = pIGLET24b (chr24:26386749) — giving
48 optimizations and, after re-scoring every endpoint at all three loci, 144 sequence–locus
pairs. The objective is log gap = ln[(T + 0.1)/(B + 0.1)], with T and B the mean predicted
activity over target and background tasks; ε = 0.1 is recorded in all 48 runs, and a log gap
at another ε is a different number.
(**a**) Endpoint log gap at the locus each element was optimized at. Each blue line is one
starting element carried across the three loci, black their mean, and the three mean values
are printed in a row above the data. The per-locus means differ by at most 0.26 log units,
while a single start swings up to 0.61.
(**b**) Pairwise position-wise identity of the 200-bp endpoints reached from one shared
start at two loci, per locus pair (eight starts per group, black the group mean; the eight
are offset horizontally only as far as a printed marker diameter requires, so each is
countable). The
plotted quantity is identity between two endpoints, not conservation across all three. The
grey dashed bar in each column is the mean of that group's eight pair-specific nulls, one
per start, not a pooled value: for a pair whose two endpoints still carry the shared start's
base at fractions r₁ and r₂ of the 200 positions, two runs that independently chose which
positions to change and drew each replacement uniformly from the other three bases would
agree at r₁r₂ + (1 − r₁)(1 − r₂)/3. The null therefore assumes that the two runs changed
positions independently and that each replacement base was drawn uniformly from the other
three. The measured identity to the shared start, which the
expectation conditions on, averages 69.6% and ranges 59.5% to 80.0% across the 48 endpoints.
The lower dashed line is the mean 25.1% identity between endpoints sharing no start (n = 168
within-locus pairs), where 200 bp of DNA lands with no shared ancestry; those 168 pairs
themselves range from 18.5% to 35.0%, so the line is a centre and not a bound, and the y
axis starts at 22% to carry it. Observed identity exceeds this retention-conditioned null by 3.0
percentage points (Wilcoxon signed-rank over the 16 starts, each the mean of its three
dependent pairs, p = 9 × 10⁻⁵, 15 of 16 positive). Black is the group mean, the grey dashed
bar that group's null. The null is a descriptive reference, and
proximity to it does not establish that the endpoints diverged no more than independent runs
would: its two assumptions, independent changed positions across runs and a uniform
replacement base, are not tested here. The panel is descriptive in the same sense. It shows
that shared starts reach substantially different sequences across loci; it does not separate
locus from the run's own optimization history, because the null conditions on how much each
run changed. Panel **c** carries the evidence that the resulting score depends on the
evaluation locus.
(**c**) Log gap of each design re-scored at a locus it was not optimized at, as a percentage
of the log gap that same design reached at its own locus (eight designs per route, black bar
the route median, dashed grey line at 100% that same design's score at its own locus). The
twelve routes are clustered in pairs by the locus each one starts from. Route medians run
from 6% (14a → chr4) to 88% (24b → 14a), so the loss is asymmetric rather than uniform;
those two medians carry their values beside their own bars. The dotted black rule across each target's six routes is that target's median over
all 48 of its transfers, labelled under the left end of the rule: 30% for the
midbrain–hindbrain boundary and
66% for adaxial cell. Each target contributes 48 transfers, six routes of eight designs, and
the build asserts that denominator. Six per cent is the weakest route's median, not a lower
limit: 3 of the 96 off-diagonal scores fall below zero, the lowest at −3.4%, where the moved
element is predicted to sit below its own background. The zero line is drawn; the count of
3 is stated here and not on the panel. All numbers are re-derived from the frozen prediction and sequence records on
every build; no oracle is loaded. T and B are plotted nowhere. The reporter construct is
unverified (below), and were it the legacy chr4/EBFP-at-TSS construct its absolute activity
would not be comparable with panels built on the current minP + mNeonGreen reporter, so no
mark on the page invites that comparison. The oracle is zebrafish Decima on the Zebrahub
task set, which has 304 heads and 10 timepoints running from 10 hpf to 10 dpf; DanioCell
also has 10 stage bins but ends at 120 hpf, so "10 timepoints" alone does not identify an
atlas. The recorded stage "16hpf" belongs to the Zebrahub vocabulary and to no DanioCell
stage group, and the two vocabularies share no stage strings, so the atlas family is derived
from the records rather than assumed. The three genomic coordinates, the 304-head figure and
the 2026-07-03 date of the reporter default change come from the agenticCRE construct
registry and skills, not from these runs.
**Unverified.** No run record names the Decima checkpoint file or
the reporter cargo. The construct is provisionally assigned as legacy chr4/EBFP-at-TSS from
the run date (2026-03-24, before the 2026-07-03 change of default), not read from the data.
The three loci are the legacy insertion sites of those 2026-03-24 runs and are not the
current reporter scaffold. Locus is recorded in 32 of the 48 raw records; the other 16, all chr4, carry it only in the
summary CSV, which the build confirms by joining each raw record to that CSV through its
endpoint sequence. These three gaps were printed on the figure as a vermillion UNVERIFIED
block until 2026-11-08; under the author's ruling that a status flag belongs in the legend,
they are stated here, and the author is asked to confirm the cargo and the checkpoint.
**Limits.** The chr4 runs are reused historical runs with their own convergence histories,
so compute is not matched across loci. Eight starts are a heterogeneous design set, not
replicates. This is the locus sensitivity of one predictor's objective, not a full-profile
expression correlation and not wet-lab transfer.
