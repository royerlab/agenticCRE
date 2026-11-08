**Predicted notochord preference weakens from 60 hpf on a checkpoint that did not produce
the designs. Across 48–58 → 60–70 hpf ln(T/B) falls from 1.70–2.04 to 0.75–1.07 at ε = 0,
and it stays above zero in all thirty rows, so the preference weakens rather than
disappearing.**
(**a**) The construct the agent optimised: a 200-bp CRE and a mouse β-globin minimal promoter
upstream of the transcription start site, with a 6-bp leader, mNeonGreen and an SV40 polyA
downstream, integrated at pIGLET14a (chr14:32,826,253). ISM, *in silico* mutagenesis,
mutates the CRE only, which is why that one segment carries the accent and the label. The
strip is symbolic: its four segments are drawn equal and the parts are 200, 129, 711 and
135 bp. Those lengths, and the choice of each part, are read at build time from
`configs/constructs.yaml` and `data/*.fa`. The three designs — `NOTO_v2_ISM_random_seed_42` (seed_42),
`NOTO_v2_ISM_NOTO16_C02_noto_v2` (noto_v2) and `NOTO_v2_ISM_NOTO16_C03_foxa2` (foxa2) — were
optimised at 16 hpf on Zebrahub-Decima (304 cell-type heads, 10 timepoints to 10 dpf) and
then scored, without retraining, on DanioCell-Decima (1047 heads, 14 stage bins to
120 hpf = 5 dpf). The two checkpoints share no stage name; 16 hpf falls inside the
DanioCell 14–21 bin, which the build asserts.
(**b**) Predicted target activity (blue) and background mean (grey) per DanioCell stage bin,
one line style per design, on a log axis. Target is the mean over every DanioCell track
labelled *notochord* in that bin; background is the mean over the other cell types, each
averaged first. The dashed rule marks 0.1, the ε the pipeline's own log-gap definition adds.
It is a reference level: the predictions cross below it, and in the 7–9 and 10–12 bins both
target and background lie below it, where the two ε definitions diverge most. The filled
triangle marks the bin that contains the single stage the designs were optimised at; the
open triangles mark 24 and 48 hpf, which the temporal check was additionally asked to
report. Every design's background rises at each step to 108–118 hpf and falls at 120.
(**c**) Where the lost ln(T/B) came from, one bar per design. Across 48–58 → 60–70 hpf the
target falls to 0.38–0.49× and the background rises to 1.23–1.27×; because
ln(T/B) = ln(T) − ln(B) the two moves add exactly, and the target supplies 75–81% of a total
loss of 0.95–1.21 natural-log units, at ε = 0.
(**d**) Off-target burden, the percentage of the cell types available in a bin whose
predicted activity exceeds half of **that bin's own** target. The threshold therefore moves
with the target in **b**, and part of the rise from 60 hpf is that movement. From 60 hpf the
worst off-target is a pigment lineage in all 12 of those rows: retinal pigmented epithelium
in 8, xanthoblasts in 2, melanocytes in 1 and melanoblasts/melanocytes in 1. Open markers
mark the two bins with fewer than 15 cell types available.
(**e**) The denominator of **d**, 12 to 111 cell types. Its 6.1× jump at 14–21 hpf coincides
with the fall in **d**, so the burdens either side of that jump are fractions of different
populations; a changed population makes the two fractions incomparable and does not show
that specificity improved. Across the 60 hpf transition the count is 105 then 104. Equal
counts are no evidence that the same cell types are present, because this table records no
membership.

The stage axis under **e** is categorical: its bins are unequal and the spacing carries no
time. A line that spans an unscored bin keeps its design's line style and is drawn pale, as
the key beside the stage-axis name shows; a pale stroke carries no measurement.
Ten of DanioCell's fourteen canonical stage bins were scored; 3–4, 5–6, 72–82
and 96–106 were not, and are drawn as empty slots marked *not run* so the ten are not
mistaken for the whole axis. All values are model predictions, n = 1 per design per bin; no interval is drawn
because none exists. The source table's `log_gap` is ln(T/B) at ε = 0, which differs from the
pipeline default ln((T+0.1)/(B+0.1)) by up to 0.92 natural-log units over these 30 rows, so a
log-gap from this figure cannot be compared with one from an item built at ε = 0.01 or
ε = 0.1. Activity is on the pIGLET14a construct used in wet-lab experiments, and must not be
compared with SI items on the legacy chr4+EBFP scaffold. Methods records that the two
scaffolds differ about tenfold in absolute activity and asserts no direction and no
mechanism for that difference. The factor comes from other items and is not derived here.
The background in **b**, the grey segment in **c** and the burden in **d** each average over
whatever cell types a bin holds, and the membership is not recoverable from the frozen
inputs, so the decomposition in **c** is exact for the recorded aggregates but not for
matched cell types. No naturalness score, composite QC score or recommended lead appears
here, and the campaign's QC provenance remains unresolved. Source:
`noto_temporal_daniocell.csv`, 30 rows, frozen under `SI-X3/data/`; the definitions of
target, background and threshold are re-read and asserted on every build from
`analysis/scaffold-campaigns/noto_temporal_daniocell.py`, the script that produced that
table. Built by `SI-X3/build.py`.
