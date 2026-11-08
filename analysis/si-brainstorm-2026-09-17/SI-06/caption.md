# Figure SI-6. Accessibility rank tracks predicted specificity between tissues, not within them

**DISCUSSION DRAFT.** Every plotted value is a model prediction from a recorded run. No
synthetic placeholders are used.

Twenty top-ranked, motif-supported, non-promoter and non-exonic ATAC peaks were selected
for each of seven zebrafish tissues by V3 accessibility z-score, and a 200 bp
motif-centred window was cut from each. The resulting 140 distinct candidate windows were
scored by two DanioDecima checkpoints, giving 280 observations. The x value is
byte-identical between the two checkpoints, so panels **a** and **b** differ only in y and
share one y scale.

Predicted specificity is the log gap ln(T + ε) − ln(B + ε) with **ε = 0.01**, where T is
the single target head and B is the mean of the background heads. Across this supplement ε
takes the values 0, 0.01 and 0.1, so a log gap from this figure is not comparable with one
from another figure. The figure prints the epsilon in panel **a**'s y-axis label and in the
lower block, and reports the sensitivity of the statistic it argues from: at ε = 0.1 the
pooled DanioCell ρ moves from +0.425 to +0.453. The plotted range moves further than the
statistic does. At ε = 0.1 the same DanioCell predictions span −0.65 to +1.89 rather than
−1.86 to +2.15, and the Zebrahub predictions −0.58 to +0.89 rather than −0.91 to +1.00.

**The background denominator is not constant.** B is the mean of 24 other Zebrahub heads
at 16 hpf, 26 at 19 hpf, or 73 DanioCell heads pooled over a 14–21 hpf stage bin. Every
panel names its own denominator: **a** and **b** under their titles, **c** in its note.
The checkpoints carry 304 and 1,047 heads in total: Zebrahub over 10 discrete timepoints
from 10 hpf to 10 dpf, DanioCell over 14 pooled stage bins from 3 to 120 hpf, which is
5 dpf. Panel **c** therefore sets discrete Zebrahub timepoints beside a pooled DanioCell
stage range, which is a different background construction, and the panel note says so and
gives all three counts. Both head counts and both stage counts are derived at build time
from the checkpoints' own task tables and reconciled against the run metadata: the number
of heads at a stage, less the one target head, equals the recorded background count in all
three cells.

The construct is **pIGLET14a + EBFP, a 717 bp cargo placed at the transcription start site
with no minimal promoter.** This is a third scaffold, distinct from the mNeonGreen reporter
with a 129 bp β-globin minimal promoter used in Fig. SI-3 and from the chr4 + EBFP legacy
used in Fig. SI-1, SI-2 and SI-4. Absolute predicted target activity T is never plotted and
is not comparable across those figures. The scaffold is established rather than assumed:
the predictions are dated 2026-04-30 and the realistic β-globin minimal promoter entered
the prediction SDK on 2026-07-03, so the module this run called carries no minimal-promoter
parameter at all. Both the module and its call site are frozen beside the figure, and the
build asserts on every run that the module defines no minimal promoter, that its cargo
default is the 717 bp EBFP sequence, and that the call site forwards only `return_full` and
`insertion_site`, leaving every other argument at its default.

**(a) Zebrahub checkpoint.** Accessibility against predicted specificity for all 140
candidates. The pooled Spearman correlation is ρ = +0.02184 (two-sided p = 0.798, n = 140;
95% interval −0.145 to +0.187). The panel title reports where that estimate sits rather than
asserting an absence, which p = 0.798 at n = 140 does not establish. Small marks are the
140 individual peaks, in a light tint of the checkpoint's own hue. Large marks are the
seven tissue means, each named in place by a leader line; the panel carries no legend. The
name is set in the body ink and the leader in a neutral grey, neither in the checkpoint hue,
so a leader is never the same colour as the points it crosses. Open marks are the two
tissues Zebrahub scores at 19 hpf rather than 16 hpf, epidermis and hindbrain, whose
background is 26 heads rather than 24. The x axis is logarithmic, which changes nothing a
rank statistic measures; the ticks carry untransformed accessibility scores and the axis
label names the transform.

**(b) DanioCell checkpoint,** the same 140 candidates at the same x values. The pooled
correlation is ρ = +0.42517 (p = 1.64 × 10⁻⁷, n = 140; 95% interval +0.272 to +0.557). The
association is carried by the separation between the tissue means, not by the clouds around
them. The seven means are not a monotone sequence in accessibility: optic cup's mean sits
below several means to its left, and hatching gland's below hemangioblasts'. The panel title
therefore reports the rank statistic and claims nothing about the shape of the seven points.

**(c) Within-tissue correlations.** Spearman ρ with 95% intervals for each tissue and
checkpoint, ordered by descending tissue mean accessibility, which is also the left-to-right
order of the centroids in **a** and **b**. Below a rule sit two summary rows. Each carries,
left-flush beneath its name, what the row is and then the DanioCell estimate, interval and
p value together on one line. Ranked within tissue, the DanioCell estimate attenuates from
+0.425 (95% interval +0.272 to +0.557, p = 1.64 × 10⁻⁷) to +0.079 (−0.093 to +0.246,
p = 0.356); the Zebrahub estimate moves from +0.022 to −0.097 (−0.264 to +0.075, p = 0.253)
and is drawn but not printed. One of the fourteen tissue comparisons reaches nominal
p < 0.05 (optic cup, DanioCell: ρ = +0.4526, p = 0.0451). None passes Benjamini–Hochberg
correction across the fourteen tests; the minimum adjusted q is 0.4424. Open amber marks
carry the same meaning as in panel **a**, and the amber rows are scored against a single
timepoint while the blue rows are scored against a pooled 14–21 hpf bin of 73 heads. The
panel carries no y-axis spine: its vertical axis is a list of tissue names, not a scale.

The within-tissue statistic uses the whole sample. Accessibility and specificity are ranked
inside each tissue and the ranks are pooled across all 140 candidates. Every tissue
contributes the identical rank distribution, so the statistic carries no between-tissue
term, and it equals the arithmetic mean of the seven tissue estimates exactly; the build
asserts that identity on every run. Its interval is Fisher z with the Bonett–Wright
standard error for Spearman ρ, √((1 + ρ²/2)/(n − 3)), evaluated at the statistic's own
degrees of freedom, n = 140 − 7 = 133, and its p value is the two-sided asymptotic Spearman
test on the same 140 ranked observations, so interval and p answer one question. Treating
the statistic instead as the mean of seven independent estimates gives a two-sided t
interval over those seven (df = 6) of −0.190 to +0.348; that alternative is not drawn. The
tissue and pooled rows use the same Fisher-z construction at n = 20 and n = 140, and the
figure's own statistics line names the Bonett–Wright standard error and all three n. These
intervals are new in this revision: the frozen audit for this figure deliberately carried
none, so they are descriptive and were not prespecified. All p values use the two-sided
asymptotic calculation in `scipy.stats.spearmanr` and are exploratory for this selected
panel.

The pooled DanioCell association is positive and must not be reported as a negative result.
What the figure shows is that the pooled estimate answers a different question from the
within-tissue one, and that the within-tissue question is unresolved here. Twenty peaks per
tissue, over a score range restricted by selecting only the top 20 eligible peaks, give
limited power either to establish or to exclude a within-tissue association; the line under
the within-tissue estimate says so on the page. The figure does not establish a mechanism
for the between-tissue offsets, does not report measured reporter activity, does not measure
genome-wide predictive performance, and does not compare ATAC seeds against *in silico*
mutagenesis. The V3 accessibility score is taken as given; neither its construction nor the
underlying assay is validated here. Target cell labels and developmental windows differ
between the checkpoints and are not strictly matched timepoints.

**One thing is flagged for the author**, and it is no longer flagged on the page: the
2026-11-08 restyle sends every flag to the legend. The ε and construct values this item
quotes for *other* supplementary items are taken from the supplement's record and cannot
be reached from this item's frozen inputs; everything else is re-derived at build time.
The conclusions that rest on them hold either way, because absolute target activity is
never plotted. The two statements a previous revision flagged as unverified, the absence
of a minimal promoter and the time coverage of each checkpoint, are both derived in this
build and are no longer flagged.

**The stage-bin conflict is settled, and this file no longer raises it.** It used to say
that DanioCell's task table resolves to 14 stage bins where 10 is quoted elsewhere in this
supplement, and that the two should be reconciled before submission. Manuscript `main` at
bf4f163 reconciles them: `methods.tex:30` gives DanioCell 14 stage bins from 3–4 to
120 hpf, `supplementary.tex:172` says it "carries 14 bins of which 10 were run", and
`supplementary.tex:177` says four of the 14 canonical bins were not scored. The 14 this
build derives is the canonical count and the 10 is the run count.

**One claim in the manuscript caption no longer matches the figure.** At bf4f163,
`supplementary.tex:99` says the within-tissue estimate "cannot exclude an association, and
the panel says so". The restyle moved that sentence off the panel and into the legend, so
either the caption drops the clause "and the panel says so", or the line goes back on the
figure. The author decides; this build does nothing about it.

**One limit of the drawing, not of the data.** In panel **a** the seven tissue means fall
inside a band narrower than a tissue name is wide, so no placement exists in which every
name sits nearer its own mean than any other. The build proves that rather than assuming
it, and bounds what it cannot remove: no name comes within 5 pt of a mean it does not
name, and no name sits more than 1.5 pt further from its own mean than from the nearest
other one. The leader settles the remaining cases, and the measured worst binding is
0.5 pt in panel **a**; in panel **b** every name is nearest the mean it names. Every
attachment in both panels was checked by eye against the rendered page.
