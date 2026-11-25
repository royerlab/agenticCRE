**SI Fig. 4. Marker-anchored discovery returns regions that overlap both hand-curated
fragments at *pax2a*, with window boundaries tens of base pairs off them, and that overlap
does not guarantee predicted activity above mean background.**

Blue marks one thing throughout: the *pax2a* material the marker-anchored search returned.
One identifier names one sequence in all three panels, so `enh_008` in **a** is the blue
window in **b** and the row `pax2a enh_008` in **c**.

**a, Marker-anchored search at *pax2a*.** Every ATAC peak the search saw is drawn, one
square each, in three rows set by what the filter did with it; each row runs in groups of
ten so its count can be checked by eye. Of 33 peaks within 50 kb of the *pax2a*
transcription start site (TSS), 28 were dropped as downstream of the TSS and 1 as neither
intergenic nor promoter, leaving 4 regions. The distance and peak-z filters fired zero
times, which is reported rather than omitted. The four returned regions are drawn below at
their real widths (835, 896, 960 and 1128 bp) against a 500-bp scale bar, with their
distance to the TSS, their top-ranked cell type and that cell type's z-score (headed "top
cell type, z"), and, under "curated overlap", the identifier of the window inside them that
overlaps a hand-curated fragment, where one exists. Two carry such a window and two do not:
2 of 4 returned regions overlap 2 of 2 curated fragments. Neither figure is a precision:
the frozen inputs establish agreement with a curated reference set, not that the two
unmatched regions are false positives. This legend says "overlap" rather than "recover"
because, as **b** shows, no returned window carries a curated fragment's exact
boundaries.

The two unmatched regions top out on neural posterior (z 3.08) and neural crest (z 2.73)
rather than on the midbrain-hindbrain boundary (MHB). They were returned because the
peak-z filter ranks a peak by its maximum z over 31 cell types rather than by an
MHB-specific z. Peak accessibility and the z-scores come from the Zebrahub-Multiome v3
peaks cache. That cache stores only each peak's best three cell types, so where MHB is not
among them its z is unread and only an upper bound exists: at most 1.69 for the distal
unmatched region and at most 2.05 for the proximal one. The second bound sits just above
the z ≥ 2.0 threshold the *pax2a* search used, so that region is not strictly excluded by a
z cut.

**b, Fragment recovery at *pax2a*.** One lane per hand-curated fragment, all marks on one
bp scale: the ATAC peak, the 500-bp window the search ranked first within it, and the
hand-curated 500-bp fragment. All coordinates are danRer11 chr13. The window is
29,766,310-29,766,810 against the curated 29,766,363-29,766,863 in the distal lane, and
29,768,582-29,769,082 against 29,768,602-29,769,102 in the proximal one; the panel prints
the offsets rather than the coordinates, because the offset is what a reader uses. The
window is ranked by MHB-weighted motif count (78 for the distal region, 107 for the
proximal one, cisBP v2 *Danio rerio* motifs). The picked window starts 53 bp before the
distal fragment and 20 bp before the proximal one. Window and fragment are both exactly 500
bp, so the offset alone fixes the Jaccard overlap: 447/553 = 0.808 and 480/520 = 0.923.
Neither returned window carries the curated fragment's exact coordinates, and the lane is
scaled so the two offsets can be seen as well as read: 53 bp is about 3.2 mm in print and
20 bp about 1.2 mm. This is a coordinate-recovery check at one marker gene, not a
tissue-wide sensitivity estimate and not functional validation.

**c, Independent prediction of 14 marker-anchored candidates.** One row per candidate
design, from 7 anchor genes, sorted by log-gap, so a row's rank is its position: the two
windows from **b** are 3rd (`pax2a enh_009`, +0.0189) and 13th (`pax2a enh_008`, −0.1750)
of 14. Left, the log-gap, ln(*T* + ε) − ln(*B* + ε) with ε = 0.01 and a natural log, where
*T* is the predicted MHB activity and *B* is the mean over the 24 background heads. Right,
*T* on a linear scale, because a log-gap of +0.0187 at *T* = 0.049 is not the same result
as +0.0789 at *T* = 0.203. Only the two windows from **b** print their value on the
panel. The four designs above zero are `wnt1 prom_010` (+0.0789, *T* = 0.2034),
`pax5 enh_006` (+0.0280, *T* = 0.0608), `pax2a enh_009` (+0.0189, *T* = 0.1414) and
`wnt1 enh_011` (+0.0187, *T* = 0.0493); the full table of all 14 is in `verification.json`.
Four of 14 designs sit above the mean background, and 3 of 14 do against the 17 non-neural
heads alone. That comparison establishes the sign of one contrast and is
not a specificity test, since a design above the mean could still be stronger in an
individual background head. One of the two windows from **b** is above the mean and one is
below. The values in this panel are model predictions, not measurements.

The margin for `pax2a enh_009` is +0.0189, about 0.4 mm from the zero rule at print size.
The printed signed value, not the dot's position, is what carries its sign; the zero rule
is drawn above the markers so that it cuts rather than covers the dot, and the build
asserts that crossing. The scale is not expanded, because the margin is genuinely that
small. The epsilon is stated here because it differs between supplementary items: 0 in
SI-X3, 0.01 here and in SI-06, and 0.1 in SI-02, SI-03, SI-X1 and SI-X2. SI-01 and SI-05
each print more than one epsilon, because each compares objective settings against one
another. A log-gap here is therefore not comparable with one in another item. The panel
prints the two signed values and the axis name; every definition is in this legend.
Re-read against manuscript main at bf4f163 on 2026-11-08; the earlier wording, which put
SI-01 and SI-05 at 0.1 alone, did not hold there.

**Which candidates panel c scores, and what is not known about it.** Panel **c** comes from
a separate prediction run and scores 2 of the 4 *pax2a* regions in **a**. No frozen input
records how the 14-design cohort was selected: the candidate table carries a
`v3_top1_celltype` column and it is empty for all 14 rows. What the inputs do show is an
association. The 2 scored regions are exactly the 2 whose top-ranked cell type is MHB
(z 3.78 and 2.55), which panel **a** prints for all four regions, while MHB is outside the
stored top-3 for both excluded regions. Those same 2 regions are also exactly the 2 with a
hand-curated counterpart, so at *pax2a* the two possible rules pick the same regions and
these inputs cannot say which one applied. Curated overlap is at least not required for
membership of the cohort, because 12 of the 14 designs come from 6 anchor genes (*en2b*,
*pax5*, *wnt1*, *otx2b*, *lmx1ba*, *her5*) for which no curated fragment exists; that rules
out a requirement, not a preference. The cohort was not built by panel **a**'s filter
either: `her5 prom_014` has v3 z = 1.759, below the z ≥ 2.0 threshold the *pax2a* search
used.

**Oracle and scaffold.** Predictions come from the Zebrahub Decima checkpoint, 304 heads
over 10 timepoints from 10 hpf to 10 dpf. This is not DanioCell, whose 10 stage bins end at
120 hpf = 5 dpf; the frozen files carry `daniocell` in their names and Zebrahub in their
contents, so the checkpoint cannot be cited from the file names. One MHB target head and 24
background heads, all at 16 hpf; 7 of the 24 are neural (brain, neural tube, telencephalon,
spinal cord neural tube, optic vesicle, floor plate, neural crest). Those 7 heads predict
*lower* activity than the other 17 for 12 of the 14 candidates, so including them lowers
*B* and raises the log-gap rather than making the background conservative, which is why the
count falls from 4 to 3 when they are dropped. All 14 sequences were scored in the legacy
chr4 reporter context (TSS 4:29,480,218) with EBFP cargo, not the pIGLET14a reporter used
elsewhere in the SI; absolute activity is scaffold-dependent and must not be compared
across those panels. "Endogenous" describes the genomic origin of a sequence, not its
prediction insertion site. Points are candidate designs, not biological replicates; no
interval is claimed, and the values are model outputs rather than measured expression.

**Open for author check.** The chr4 + EBFP scaffold is inferred: the saved run summary
records `insertion_site: null`, which resolves to the frozen wrapper's default TSS with
EBFP cargo, and no frozen input writes chr4 down. The selection of the 14-design cohort is
UNVERIFIED, because no frozen input records the rule that chose it. Both limits were
printed on the figure until 2026-11-08, when the author ruled that an SI figure carries
letters, axis labels, direct labels, keys and headline numbers only. They are here instead,
and the build asserts that each of them is. Neither limit is resolved by the move.

Every number in this figure is re-derived from the frozen inputs on each build and
asserted; see `verification.json`. Regenerate with
`/home/yang-joon.kim/.conda/envs/litemind_env/bin/python build.py`.
