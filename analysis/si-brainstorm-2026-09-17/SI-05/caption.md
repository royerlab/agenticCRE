# SI-5 caption

**Changing the objective moves the design, and ε is part of the objective.** All
activity values are DanioDecima predictions at the chr4 / MHB_default insertion locus,
which the frozen tables record. The construct is the legacy EBFP reporter; that
identity comes from the prior project audit, not from these tables, which carry no
column naming a reporter, and the figure says so in its footer. Log gap is ln[(T +
ε)/(B + ε)], recomputed from the stored target mean T and background mean B for every
row; ε is stated wherever a log gap appears, because ε differs between items of this
supplement and a log gap does not compare across them. (Formula, unbroken:
log gap = ln[(T + ε)/(B + ε)].) The stored `claimed_log_gap`
column is not used: 28 of its 45 populated rows hold T − B rather than a log ratio,
and `gap_definition` records which.

**a,** Predicted target activity against log gap (ε = 0.1) for the 130 chr4 /
MHB_default candidates. Seventy-seven of them come from one ISM Pareto sweep that held
the oracle, the scaffold, the search and the insertion locus fixed and varied only the
optimization objective: target only, T − B, log gap at ε = 0.01, and log gap at ε =
0.1. Each arm ran 20 random seeds, which the build confirms against the 161-row
pre-deduplication manifest. Seventeen seeds appear in every arm, and target only and
log gap at ε = 0.1 share an identical 20-seed set, so **those two arms are
seed-matched**, and the line above the plot states the outcome of pairing them. Each
of those two arm names is set in that arm's own colour, the same colour that labels
its cloud, so the statement applies to those two arms and not to the other two. On
every one of the 20 shared seeds the target-only design has the higher predicted
activity, by 2.95 to 5.39 model units, and the lower log gap, by 0.89 to 1.10.
Wilcoxon signed rank gives W = 0 and p = 1.9 × 10⁻⁶ on the activity axis and the same
on the log-gap axis, as two separate tests; that value is the floor a 20-pair
signed-rank test can reach. Treated instead as two independent samples the arms also
separate perfectly: every target-only candidate exceeds every log-gap(ε = 0.1)
candidate in activity (Mann–Whitney U = 400 of a possible 400) and every log-gap(ε =
0.1) candidate exceeds every target-only candidate in log gap (U = 0), p = 6.8 × 10⁻⁸
for both. The two arms do not overlap on either axis: target only spans 0.031–0.156 in
log gap and 4.828–7.221 in activity, log gap at ε = 0.1 spans 0.926–1.229 and
0.881–2.052. Round 4 drew those four intervals as coloured bars inside the spines; an
independent review found their meaning unreadable and their information already
carried by the two separated clouds, so they are printed here instead and the build
still fails if either pair ever comes to touch. Across all four arms as recorded in
the deduplicated table (20, 17, 20 and 20 rows), Kruskal–Wallis gives p = 6.8 × 10⁻¹⁴
on log gap and p = 4.7 × 10⁻¹⁵ on activity; the two log-gap arms differ only in ε and
still separate, p = 9.2 × 10⁻⁴ on log gap and p = 9.1 × 10⁻⁷ on activity. **Three
points wear an amber ring on a grey fill.** Three of the T − B arm's 20 runs (seeds 0,
42 and 999) produced sequences byte-identical to rows already recorded under the
earlier seed-exploration campaign, and deduplication by sequence keeps the earlier
row. Those three outputs are therefore filed under an earlier campaign's identifier
while remaining valid outputs of the tested arm, so the figure gives them the grey
fill of the table that records them and the T − B arm's colour as a ring. One of them
is pick 1 of **c**: `ISMps-simple-seed_42` and `ISM-random_seed42` are the same 200 bp
sequence. The remaining 50 chr4 candidates come from campaigns outside that sweep and are
shown in plain grey for completeness; they are not a controlled comparison and no claim
rests on them. The figure labels them *grey: 50 candidates outside the sweep*, because
the 50 counts candidate sequences and not campaigns. The 16 cross-locus candidates are
excluded here, because pIGLET14a and pIGLET24b are a different landing pad and their
absolute activity is not comparable with chr4. This is one sweep on one oracle, one scaffold and one search; it shows that
the objective is sufficient to move the outcome, not that it is the only thing that
does, and not that the effect carries to other models, scaffolds or searches.

**b,** The same quantity under two values of ε, for all 146 candidates. The panel
rescores a fixed set of sequences and reruns no search. Adding ε = 0.1 to the numerator
and denominator lowers the reported log gap of every candidate, by a median factor of
1.11. Both coordinates of a point come from that candidate's own stored T and B, so each
point is a comparison of one candidate with itself and the two loci may be drawn
together. **A rank order may not.** ε is an additive constant, so what it does to a log
ratio depends on the scale T and B are measured on: multiplying both by a constant leaves
the ε = 0 ratio unchanged and changes the ε = 0.1 ratio. The 16 pIGLET candidates sit in a
different landing pad from the 130 chr4 ones, and this figure declines to compare activity
across them. Every rank on the panel is therefore computed inside the 130 matched-locus
candidates and the annotation names that denominator; open rings mark the 16, labelled
*unranked*. The largest reordering is ISMps-log_gap_eps001-seed_108, ringed: rank 6 of 130
at ε = 0 and rank 44 at ε = 0.1, down 38 places. Rank order is otherwise largely
preserved, with Spearman ρ = 0.967 within the 130. Pooled over all 146 the same candidate
falls from rank 11 to rank 56, down 45, with ρ = 0.968; that pooled figure is a numerical
audit and is not shown on the figure, because its reading as comparable specificity is not
established. The median shrink factor is quoted over all 146 and the build proves that is
harmless rather than assuming it: recomputed inside the 130 it is 1.1122 against 1.1122
pooled, and the build fails if the two ever differ by more than 0.005. The largest **fold**
reduction is AD-V9p1-seed_005 at 2.12×, from a log gap of 0.495 at ε = 0 to 0.234 at
ε = 0.1. Its vermillion span between two end ticks **locates that candidate; the length of
the span is the absolute difference, 0.261, and not the fold reduction the label quotes.**
A different candidate, ISMps-log_gap_eps001-seed_7, carries the largest absolute difference
at 0.458, which is why the label prints both endpoint values and why the span is drawn
beneath the observations rather than over them. ε is therefore a parameter of the objective
and of the reported result, not a display convention.

**c,** The three recorded picks, with background mean (open ring) and target mean
(filled) and with each pick's log gap at ε = 0, 0.01 and 0.1 in three columns under three
ε heads. The figure labels the rows **pick 1**, **pick 2** and **pick 3** in that order;
their sequence identifiers are given here, because three long identifiers beside nine
three-decimal numbers took more horizontal space on the page than the activity marks they
annotate. In order: ISM-random_seed42 (T =
4.940, B = 2.343; 0.746 / 0.744 / 0.724), ISMps-simple-seed_888 (T = 3.116, B = 1.448;
0.767 / 0.763 / 0.731) and AD-exploit-her5_c1_C (T = 2.851, B = 1.033; 1.015 / 1.009 /
0.957). All three join the master metrics table by exact sequence identifier and by
exact 200 bp sequence. These are selections that were recorded at the time. They are
not the three highest log gaps, not the three highest grammar scores, and not a claim
of optimality; the highest log gap in the set belongs to
ISMloc-pIGLET14a-endogenous_sox19a at a different locus.

**d,** The archived MHB grammar score for the same three picks, shown as two quantities
on the rows of **c**. The panel title is scoped to these three picks: 14–17% is a
property of these three scans, not of the scanner. Panels **c** and **d** carry their
titles at the body type size rather than the title size used by **a** and **b**, because
they record the outcome of the same sweep and do not carry the figure's claim. The strips at the left are a census of
the motif scan, on their own
hit scale: strip length is that pick's total FIMO hit count and the dark run is the part
the heuristic assigns any weight to, so 13 of 77, 14 of 88 and 12 of 83 hits carry weight
and the remaining 83–86% fall in an unweighted "other" bucket. The diverging bars at the
right decompose the score into signed contributions, each one a hit count multiplied by
that family's hand-set weight; families with a negative weight lie left of zero, families
with a positive weight right of it, and the net is printed in its own column. Each side of
each bar is drawn as at most two segments, so that every segment carries a name a reader
can read: the single largest family where one family is strictly largest, and one
remainder segment naming how many families it holds. The net column is headed
*12-family net* rather than *net*, because it sums the twelve families the frozen table
records and the scanner defines a thirteenth it has no column for. The full decomposition
is
ISM-random_seed42 (net −2.5): HOX −4.0, IRF/NFKB −3.0, GATA −1.5, RHOX/GFI −1.0 against
LEF/TCF +3.0, SOX +3.0 and POU +1.0; the three positive families are collapsed into one
segment because LEF/TCF and SOX tie for largest.
ISMps-simple-seed_888 (net +22.5): PAX +6.0, HES/BHLH +6.0, SOX +4.0, MEIS/PKNOX +2.0,
POU +2.0, LEF/TCF +1.5, LHX/ISL +1.0 — collapsed into one segment, PAX and HES/BHLH tie.
AD-exploit-her5_c1_C (net +19.0): HES/BHLH +12.0 named, then SOX +3.0, LEF/TCF +1.5,
BARHL +1.5 and LHX/ISL +1.0 as "4 more".
The recomputed totals reproduce the stored scores exactly: −2.5, +22.5 and +19.0.
Weights are PAX +3, MEIS/PKNOX +2, HES/BHLH +2, LEF/TCF +1.5, BARHL +1.5, LHX/ISL +1,
POU +1, SOX +1, HOX −2, GATA −1.5, RHOX/GFI −1 and IRF/NFKB −1, as recorded in
`reference_scripts/05_mhb_grammar_scan.py`. The panel's scope line calls 14–17% a floor,
and this is why: the archived scanner also defines an IRX family at weight +1 for which
the frozen score table has no column, so any IRX hit fell into "other" and 14–17% is a
floor on what the full scanner would weight. The build derives that on every run by
parsing the scanner source, and asserts the column's absence. What the frozen table
cannot say either way is whether any IRX-matching motif was present in these three scans
at all. This is a
hand-weighted name-pattern heuristic over FIMO hits, retaining both strands and
overlapping hits, so the counts are not independent binding events and neither the hits
nor the weights are evidence of regulatory function.

**Limitations.** Every value shown is a model prediction; there are no biological
replicates, no uncertainty estimates and no wet-lab validation, and every n counts
candidate sequences throughout. The frozen tables record the insertion locus and nothing about
the reporter construct, so the legacy EBFP assignment is carried over from the prior
audit rather than reconstructed from every upstream run; the figure's footer states
which of the two these tables hold. The statement made elsewhere in this supplement
that absolute activity on this scaffold runs about ten times the current pIGLET
reporter is **not reproducible from these inputs**: SI-5 is the one item that holds
both loci, and within it chr4 activity spans 0.11–7.22 against 1.07–2.39 for the 16
pIGLET candidates, with medians 1.82 and 1.64. That is not a refutation either,
because the sequences are not matched and the chr4 maximum comes from an objective
that optimized activity directly. Those two ranges are printed here rather than on the
figure: round 3 put them in the footer and an independent review found that two
absolute-activity ranges side by side invite the cross-scaffold comparison the figure
exists to prevent. The build still derives both ranges on every run and still fails if
the two medians ever come to sit a factor of ten apart. Absolute activity on this
scaffold should not be compared with any other item of this supplement. No naturalness
or out-of-distribution score appears anywhere in this figure: the 0.924-family
polygraph values were retracted on 2026-09-17, and the build asserts their absence
three ways — by column name, by requiring every undeclared numeric column of the
frozen inputs to be integer-valued, and by enumerating every value within 0.005 of
0.924 and requiring each to sit in a column the build independently recomputes from T
and B. Four such values exist and all four are log gaps. Each guard was re-tested by
injecting a violation of it, and a fourth injection removed every near-0.924 value to
confirm the third guard cannot pass by matching nothing; all four fired. Two
identifiers differ only in punctuation and must not be conflated: pick 1,
`ISM-random_seed42`, is a different 200 bp sequence from `ISM_random_seed_42` of the
notochord-16hpf campaign, which is the one that carries the retracted score. The
earlier caption values 4.21 / 0.94 / 3.27 belong to no pick shown here and conflate a
simple gap with a log gap; they are not used. They are also no longer the manuscript's:
re-read on 2026-11-08, none of the three numbers appears anywhere in `sections/` of
manuscript main at bf4f163. `audit.md` still calls them "the manuscript tuple", which was
true when that audit was written on 2026-09-17 and is stale now.