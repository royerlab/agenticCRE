# Cartoon guide: the parts list for the author's hand-assembled Figure 1

Written 2026-10-24 from a forensic read of one file:

```
/hpc/projects/data.science/yangjoon.kim/github_repos/manuscript-agentic-reg-seq-design/figures/Fig_agent_architecture/Fig_agent_architecture.pdf
```

One page, 510.236 x 680.315 pt, Adobe Illustrator 30.8, 5,494,798 bytes. Content box
5.63, 4.28, 505.71, 677.99. Four Avenir subsets, all embedded. 33 image objects.

Every statement about the art below comes from a render I produced and read. Every file
path below exists. Where I could not determine something, I say so.

Parts live in two directories:

```
.../agenticCRE/analysis/manuscript-figs/assets/cartoons/      53 glyph PDFs + PNG previews + manifest.json
.../agenticCRE/analysis/manuscript-figs/assets/micrographs/   6 lossless micrograph PNGs + manifest.json
```

**Read this first.** Every glyph PDF is trimmed to its own ink with zero margin. Add your
own padding when you place one. Place the `.pdf`, not the `.png`; the PNG is a 300 dpi
preview for eyeballing.

The old figure uses three panels. I refer to them as **old panel a** (the three-persona
workflow band, y 0 to 252 pt), **old panel b** (the agent architecture, y 252 to 462 pt)
and **old panel c** (the worked run, y 465 to 677 pt). I assume the new figure's panel b
is built from old panel a's cartoons and the new figure's panel c from old panel c. Say so
if that assumption is wrong.

---

## If you are building panel b

The design workflow, left to right. Place these in order:

| # | Glyph file | What the reader takes from it |
|---|---|---|
| 1 | `endog_enhancer_block.pdf` **(redraw, see section 4)** | Pull candidate regulatory windows out of the genome |
| 2 | `seq2func_full.pdf` | Score a sequence with the oracle, read per-cell-type output |
| 3 | `ism_loop_full.pdf` | Mutate every base, keep the best, iterate |
| 4 | `motif_scan_addsub_assembly.pdf` | Explain the design by its TF motifs |
| 5 | `wetlab_block_full.pdf` | Build a reporter, test specificity in the animal |

Arrows between them. The original uses two kinds, and they mean different things:

- **A short solid black arrow** (`seq2func_arrow_right.pdf`, 6.3 x 2.0 pt) means "feeds
  into". It joins stages inside one cartoon, as between the one-hot grid, the network and
  the tracks.
- **A grey dashed wedge** means "zoom in on this span". Two of them exist in the original.
  One opens the grey upstream block into the TF-motif slab. The other opens the red block
  into the ISM heatmap. A wedge is not a process step. It is a magnification.
- **A long right-angle black arrow returning leftward** means "iterate". Only the ISM loop
  uses one, and it carries the rotated label "next round".

The three stage headings sit inside `seq2func_full.pdf` already: "Input DNA", "Deep
Learning Model", "Functional Genomics Tracks". `seq2func_titled.pdf` adds the "AI/ML
Scientist" persona line above them; drop that version if the new figure has no persona
columns.

If you need the pieces of step 2 separately, use `dna_input_onehot.pdf`, `neural_net.pdf`,
`rnaseq_tracks.pdf` and `gene_model_tss.pdf`.

---

## If you are building panel c

Old panel c carries **three** validation read-outs, not two. Keep all three. From left to
right under the run strip:

| # | Glyph file | Which validation this is |
|---|---|---|
| 1 | `pareto_scatter.pdf` | *In silico*: where the designs land against the best endogenous windows, on activity and specificity |
| 2 | `shipped_list.pdf` | The selection decision: which three sequences were ordered, with their T, log_gap and GC, and which one was kept as a control |
| 3 | rebuild from `../micrographs/`, **not** from `micrograph_grid.pdf` | *In vivo*: the zebrafish read-out for the control and two designs, brightfield merge beside mNeonGreen alone |

`micrograph_grid.pdf` is a faithful crop, so it carries the original's label collision
baked in. Use it as a layout reference only. Build the grid you ship from the six lossless
PNGs in `../micrographs/` and give each row label its own gutter. Section 6 has the
measurements.

Above them sits the run strip, `run_strip_4cards.pdf`, or the four cards separately as
`runcard_1.pdf` through `runcard_4.pdf`.

Arrows in the run strip. Three solid black arrows join card 1 to card 2 to card 3 to card
4. They mean "then", in wall-clock order. They do not mean data flow; each card already
names what it returns. The turn counts on the cards (44, 61, 162, 62) carry the real
message, which is that the AI/ML agent did most of the work.

A thin vertical grey rule separates the shipped list from the micrographs in the original.
It is not in any crop. Redraw it if you want it.

**Three caveats before you place these.**

1. `pareto_scatter.pdf` has seven markers and the original labels only two of them. All
   seven are now identified against `notochord_ranked.csv`. Section 5 gives the mapping,
   and a rebuilt panel must print a key.
2. `micrograph_grid.pdf` reproduces a label collision from the original, and its row
   labels number the two designs the opposite way round from the shipped list beside them.
   Section 6 resolves both.
3. The original panel label is misspelled: "examle workflow".

---

## 1. The sequence-to-function cartoon, element by element

**Files.** `seq2func_full.pdf` (187.0 x 83.0 pt, pure vector, 25,717 bytes) is the whole
thing in one piece. `seq2func_titled.pdf` adds the persona line.

**What it depicts.** A deep-learning model that reads a DNA sequence and predicts
RNA-seq coverage for several cell types at once.

**What step it stands for.** The oracle. This is the function being optimised against.

**The input.** The text `ACGTACGT` sits above a horizontal ruler carrying 9 tick marks. A
black down-arrow leads from the ruler to the one-hot grid.

**The one-hot grid.** 4 rows by 8 columns. I counted 32 cell interiors by connected
components on a 1400 dpi render. Each cell is a white rounded square with a black
hairline. Square brackets enclose the grid left and right. Row labels A, C, G, T sit
outside to the left. Eight cells are filled, on the ACGTACGT diagonal: row A at columns 1
and 5, row C at 2 and 6, row G at 3 and 7, row T at 4 and 8. Fills are A `#90c0b8` teal, C
`#9090b8` periwinkle, G `#b890c0` orchid, T `#e89080` salmon.

**The network.** 5 layers of 6, 9, 10, 8 and 5 nodes, 38 nodes in all. I counted them by
connected components on a 1200 dpi render. Adjacent layers are fully connected, which
gives 264 edges. Node fill is `#d8e0f0` pale blue with a dark navy stroke. Edges are black
hairlines. The layer sizes rise then fall, so the glyph reads as an encoder followed by a
decoder, not as a convolutional tower.

**The output tracks.** Three stacked filled coverage traces sharing one x axis, labelled
"Cell Type 1", "Cell Type 2", "Cell Type 3" from top to bottom. One rotated label "RNA-seq
coverage" serves all three. The x axis runs 0, 5, 10, 15, 20 and is labelled "genomic
coordinate (kb)". Track 1 is teal `#b0d8d0` and nearly flat, with one low bump near 10.
Track 2 is purple `#b8a8d0` with a peak at 10 and a shoulder near 15 to 18. Track 3 is
salmon `#f0a098` with a tall peak at 9 to 11 and two secondary peaks near 15 and 18. The
three cell types differ in amplitude at the same locus, which is the point: this is a
specificity read-out, not an expression read-out.

**The gene model.** Yes, it is drawn under the tracks. Four navy exon blocks on a thin
intron line, with a bent TSS arrow at the left. Widths are wide, wide, narrow, medium.
Exon fill `#7880b0`, stroke `#303868`. Available separately as `gene_model_tss.pdf`
(41.15 x 5.68 pt, pure vector).

**Vector or raster.** Pure vector. Zero embedded rasters. No print ceiling.

**Staged crops that cover it.** `seq2func_full.pdf` and `seq2func_titled.pdf` cover it
whole. `dna_input_onehot.pdf`, `neural_net.pdf`, `rnaseq_tracks.pdf`,
`rnaseq_tracks_titled.pdf`, `gene_model_tss.pdf` and `dna_sequence_ruler.pdf` cover the
parts. Nothing is missing.

**A cleaner master exists.**
`figures/Fig_agent_ concept/cartoons/seq2func_DL_schematic.pdf`, 720 x 504 pt, 50,124
bytes, zero rasters. I rendered and read it. It holds the same art drawn larger and
labelled better in four ways: the sequence is set as `A C G T A C G T` with the letters
spaced to line up with the one-hot columns; each track carries its own "RNA-seq" label;
the gene model is labelled "Gene A"; the TSS arrow is labelled "TSS". **Avenir-Light is
not embedded in that file**, and `pdffonts` reports `emb no`. Section 2a says exactly what
that costs you and what it does not.

---

## 2. The ISM optimisation, element by element

**Files.** `ism_loop_full.pdf` (148.5 x 129.5 pt, pure vector, 18,555 bytes) is the whole
loop in one piece. I rendered and read it; it is complete and nothing is clipped.

**What it depicts.** A greedy single-base optimiser. Score every possible substitution at
every position with the oracle, keep the one that helps most, and repeat.

**What step it stands for.** The optimiser.

**The starting sequence.** A two-segment bar: grey upstream block joined to a red block,
with a bent TSS arrow rising at the junction and turning right. Available alone as
`ism_construct_bar.pdf` (45.7 x 9.7 pt).

**The zoom.** A grey dashed wedge opens downward from the **red** block into the heatmap.
I measured the wedge legs at 1600 dpi: they spring from the TSS junction and from the red
block's right end.

**The heatmap.** 4 rows by **40** columns. The staged manifest said 24; that was wrong and
I have corrected it. I measured the cell pitch at 32.3 px on a 900 dpi render, and 124 of
131 constant-colour runs were 32 to 33 px long, giving 1295 / 32.3 = 40.1 columns. Rows
are labelled A, C, G, T outside the box on the left. The colour map is diverging
blue-white-red. A black box marks one cell at **row G, column 32 of 40**. The box is drawn
about 1.6 cells wide and 1.3 rows tall, so it rings the chosen base rather than filling it.

**The colour key.** Below the heatmap: the word "lower", a blue-white-red gradient bar
with a hairline outline, the word "higher". Available alone as `ism_colour_key.pdf`
(76.2 x 6.0 pt).

**The caption.** Two lines: "in silico mutagenesis: score every single-base variant / with
the model above, keep the best substitution".

**The iterate arrow.** A long right-angle black path leaves the highlighted heatmap cell,
runs right, turns up, turns left, and ends in a solid arrowhead on the right end of the
construct bar. The rotated label "next round" sits along the vertical leg. Available alone
as `ism_next_round_arrow.pdf`, but that crop carries only the elbow; the arrowhead sits 60
pt to the left, so use `ism_loop_full.pdf` when you need the whole path.

**The target-versus-off-target curve.** Two-spine axes with no ticks and no numbers.
Rotated y label "expression", x label "iteration". An inline legend at the upper left: a
thick navy `#4048a0` line labelled "target" and a thick tan `#c8a880` line labelled
"off-target". The navy trace sits low, dips, then rises as a sigmoid from about 30 per
cent across and plateaus by about 75 per cent. The tan trace shows one early bump and then
stays flat with gentle ripples across the full width. Available alone as
`ism_target_offtarget_curve.pdf` (110.9 x 44.3 pt).

**Vector or raster.** Pure vector throughout. No print ceiling.

**Staged crops that cover it.** `ism_loop_full.pdf` covers everything.
`ism_construct_bar.pdf`, `ism_heatmap.pdf`, `ism_heatmap_with_key.pdf`,
`ism_colour_key.pdf`, `ism_next_round_arrow.pdf` and `ism_target_offtarget_curve.pdf`
cover the parts. `ism_heatmap.pdf` carries a 1 to 2 px sliver of the zoom wedge at its
top-right corner and a 2 pt stub of the feedback arrow at its right edge; both attach to
the heatmap box and no rectangle removes them.

**A richer master exists, and it is a different cartoon.**
`figures/Fig_agent_ concept/cartoons/ism_directed_evolution_schematic.pdf`, 720 x 310 pt,
33,663 bytes, zero rasters. I rendered and read it. It lays the loop out as four named
stages and adds a great deal the figure version drops:

- **Starting Sequence.** A horizontal multicolour base-composition bar labelled "random
  200 bp", with a colour key reading `A C G T` in teal, periwinkle, orchid, salmon.
- **every single-base mutant (3 per position).** Four stacked copies of that bar, each
  with a black box marking a different mutated position, with a vertical ellipsis between
  the third and fourth.
- **Oracle Model.** A smaller network, captioned "sequence-to-function model, frozen;
  scores every variant".
- **In Silico Mutagenesis.** The heatmap with a real x axis: "Position in sequence (bp)",
  1 to 200 with a tick at 100. A leader line labels the black box "largest predicted
  gain". The colour key is captioned "Change in predicted expression".
- **Select and Iterate.** The sequence bar carrying the best mutation, labelled "sequence
  carrying the best mutation", plus a "Predicted expression against Round" curve with five
  salmon markers for rounds 1 to 5.
- A closed feedback arrow along the bottom labelled "next round: apply the best mutation
  and repeat".

Two things to weigh. This master is the better teaching cartoon, and it is already
vector. It does **not** carry the target-versus-off-target pair; it plots a single
predicted-expression curve. The off-target trace exists only in the old Figure 1, as
`ism_target_offtarget_curve.pdf`. **Avenir-Light is not embedded** in the master, same as
the sequence-to-function one. Section 2a says what that costs.

---

## 2a. The unembedded font in the two masters: what it does and does not cost

Short answer: it does not threaten the submission PDF, and it does change the type weight.
Both halves are measured.

**It does not reach the output.** If the placement path renders a glyph PDF with
`pdftoppm` and draws the result as pixels, the text is resolved here, where fonts exist,
and what lands in the figure is an image. No unembedded font reference survives into the
final PDF. Nothing needs fixing for submission on that path. The only path that would
carry the problem through is placing one of these two masters as vector, by
`\includegraphics` of the PDF itself or by an SVG conversion that keeps live text.

**It does change which face you get.** I ran a four-way render of
`seq2func_DL_schematic.pdf` at 600 dpi under four font environments and measured the ink
fraction of the heading band:

| environment | ink fraction | face used |
|---|---|---|
| normal, both Avenir cuts installed | 0.03230 | Avenir **Roman** |
| only `AvenirLight.ttf` visible | 0.01691 | generic fallback |
| only `Avenir-Roman.ttf` visible | 0.03230 | Avenir Roman |
| no Avenir at all | 0.01691 | generic fallback |

Rows 1 and 3 are identical, and rows 2 and 4 are identical. The cause is name matching:
the PDF asks for the PostScript name `Avenir-Light`, and `fc-match Avenir-Light` on this
machine returns `Avenir-Roman.ttf` with family "Avenir". So a normal render of these two
masters comes out in **Avenir Roman, one weight heavier than Avenir Light**, which is what
`agstyle.FONT_CHAIN` puts first. Placed beside harness-drawn text the mismatch is visible.

If you use either master, set the type yourself rather than accepting the substitution, or
accept a one-weight difference and say so.

**This does not affect anything in `cartoons/`.** Every glyph cut from
`Fig_agent_architecture.pdf` embeds its own Avenir-Light subset. I rendered
`seq2func_full.pdf`, `ism_heatmap.pdf` and `shipped_list.pdf` at 600 dpi with the system
Avenir visible and again with it hidden: all three are pixel-identical, maximum absolute
difference 0. The staged glyphs are font-independent.

---

## 3. The rest of old panel a

### `celltype_blob_row.pdf` and `celltype_blob_row_labeled.pdf`

Four cell-type blobs in a row: pink round with a dark nucleus and speckled cytoplasm, mint
spiky star, periwinkle stellate with long processes, orchid lobed with internal organelle
texture. A grey dashed ring encircles the first. The labelled variant adds the caption
"celltype of interest".

Stands for: the atlas, and the one cell type the design targets.

Construction: 4 embedded rasters at 536x560, 527x532, 564x568 and 576x518 px, placed at
1913 ppi, plus one vector dashed ring and one caption. Enlarge up to 6.4 times before any
raster drops below 300 dpi.

Caveat: `celltype_blob_row_labeled.pdf` catches a 1 pt vertical tick from the
"differential gene expression" arrow below it.

### `de_arrow_labeled.pdf`

A down arrow with the label "differential gene expression". Stands for the step from atlas
to ranked DE gene list. Reports 2 embedded rasters, which are slivers of two small volcano
blobs overlapping the arrow's footprint.

### `volcano_plot_annotated.pdf`

Grey, blue and red scatter on two-spine axes. x "log2 FC" with ticks at -5, 0, 5; y
"-log10(p value)" with ticks at 0, 10, 20. Grey points fill the middle, blue the upper
left, red the upper right. Three small blobs (mint, periwinkle, orchid) float over the
blue cloud and the pink blob floats over the red cloud, which encodes the direction of the
contrast. A grey dashed ring on the red cloud carries a leader to "identify top DE genes".

Caveat, carried from the earlier catalogue and confirmed: no rectangle isolates the plot
from its callout. The callout text starts at x 106.4 pt and the plot's own points run to x
116 pt. A box that drops the text also clips red points. A box that drops the blobs cuts
the y-axis top tick. This glyph is the whole assembly or nothing.

### `comp_biologist_panel.pdf` and its parts

The lavender container holds the "scan then edit" sub-assembly. A grey dashed wedge opens
the **grey** block of the third ranked track into a motif slab. The slab is a grey
sequence bar carrying coloured motif rectangles on two staggered rows: brown `#885020`,
green `#78a870` and blue `#7088c0` on the upper row, purple `#a880a8` and pale yellow
`#f0d8a8` on the lower. A down arrow labelled "add or subtract TF binding motifs" leads to
a second slab, and a second wedge returns to an output construct bar.

**Measured finding, and it contradicts the caption.** I counted motifs by colour fraction
on both slabs. The scan slab carries 5 motifs. The revised slab carries 7. Two boxes are
added, a pale-blue `#c8d0e8` box on the upper row and a second green `#78a870` box on the
lower row. **Nothing is removed.** The caption says "add or subtract" but the art only
shows addition. Either redraw one motif as removed, or change the caption.

Parts: `motif_scan_track.pdf`, `motif_addsubtract_track.pdf`,
`motif_scan_addsub_assembly.pdf`, `enhancer_rank_bars_comp.pdf`,
`designed_construct_bar.pdf`. All five carry the pale lavender panel fill `#fafaff`,
because the container's fill lies under the art. `comp_biologist_panel.pdf` is the whole
container and does not.

### `wetlab_block_full.pdf`

Heading "Wet lab validation", the reporter construct beside it, a down arrow with "create
a reporter constructs / test in the lab", and a second copy of the four-blob row. In this
second copy the three non-target blobs are drawn at reduced opacity and only the
dashed-ringed pink blob is at full opacity.

That opacity contrast is the specificity claim. Do not normalise it.

Caveat: carries a thin lavender arc at the top, the bottom-right rounded corner of the
Computational Biologist container.

Parts: `wetlab_cell_row.pdf`, `wetlab_reporter_construct.pdf`.

### An inconsistency you should resolve before reusing the construct bar

The two-segment bar (grey block, TSS arrow, red block) appears at least nine times across
old panel a, and the two zoom wedges disagree about which block is the designed sequence.

- In the Computational Biologist panel the wedge opens the **grey** block into the motif
  slab, so grey is the regulatory sequence and red is the gene downstream of the TSS.
- In the ISM block the wedge opens the **red** block into the heatmap, so red is the
  sequence being mutated.

I measured both at 1100 and 1600 dpi. Both readings are correct about the art; the art
itself is inconsistent. Pick one convention and apply it everywhere in the new figure.

---

## 4. The endogenous-loci cartoon: what it shows, and how to recompose it

### What it shows now

File: `endog_enhancer_block.pdf` (131 x 46 pt, pure vector). Bars alone:
`enhancer_rank_bars_biologist.pdf` (45.6 x 37.2 pt).

The caption reads "take endogenous enhancers from the top DE genes". Under it sit three
horizontal two-segment tracks. Each is a grey block joined to a red block with a bent TSS
arrow at the junction, the arrow pointing right into the red block. The three rows are
**geometrically identical**. They differ only in saturation, which fades downward:

| row | grey | red |
|---|---|---|
| 1 | `#b0b0b0` | `#d06850` |
| 2 | `#c8c8c8` | `#e8b098` |
| 3 | `#d0d0d0` | `#f0d0c8` |

Saturation encodes rank, not identity. There are no gene names, no gene models, no
base-pair scale and no genomic coordinates. That is why the cartoon reads as three windows
around one gene: nothing in the drawing says the rows are different loci.

### What to build instead

Several different genes, each with its own gene model, and a window of 200 to 500 bp taken
upstream of each gene's transcription start site.

Primitives already staged:

| Role | File | Size | Notes |
|---|---|---|---|
| gene model | `gene_model_tss.pdf` | 41.15 x 5.68 pt | 4 navy exon blocks on a thin intron line, with its own bent TSS arrow at the left. Pure vector. |
| TSS arrow alone | `tss_arrow.pdf` | 7.42 x 4.91 pt | The bent arrow isolated from any bar. Use it if you place the gene model without its own arrow. |
| extracted window bar | `upstream_window_bar.pdf` | 24.88 x 4.72 pt | The plain grey slab, no stroke, no red block. |
| one complete locus unit | `enhancer_window_pair.pdf` | 45.60 x 10.08 pt | Grey block, TSS arrow, red block. Grey:red length ratio measured at 56:44. |

Compose one row per gene as: `upstream_window_bar.pdf` to the left, then
`gene_model_tss.pdf` to the right, with the gene model's own TSS arrow sitting at the
boundary between them. Repeat the row three or four times, changing the exon pattern
between rows so the genes read as different genes. Put the gene name at the left of each
row.

**What has to be drawn, because no primitive exists.**

1. **A base-pair span marker.** Nothing in the figure brands a window as 200 to 500 bp.
   You need a bracket or a double-headed arrow under the grey block with a "-500 bp to
   TSS" style label. There is no such element anywhere in the source PDF.
2. **Gene name labels.** The old bars carry no text at all.
3. **Exon-pattern variants.** `gene_model_tss.pdf` is one fixed four-exon pattern. Drawing
   three different genes needs two more patterns, or a horizontal rescale of the same one,
   which is cheaper but reads as the same gene stretched.
4. **A strand indicator**, if any of your genes runs right to left. The bent TSS arrow
   only points right.

**What to keep.** Keep the saturation ramp only if the new rows are still ranked. If the
rows are different genes rather than ranked candidates, draw them all at full saturation,
or the reader will read the fade as rank again.

---

## 5. Old panel c, catalogued

File for the whole panel: `panelC_full.pdf` (498.4 x 205.7 pt).

### The run strip

`run_strip_4cards.pdf` (484.2 x 85.7 pt), or the cards separately.

Above it sits the configuration line: "zebrafish . notochord @16 hpf . pIGLET14a + minP +
mNeonGreen . objective log_gap . Claude Opus 4.7 . SLURM 34667012".

| File | Title and turn count | Body |
|---|---|---|
| `runcard_1.pdf` | User -> Orchestrator, 44 turns | The quoted request, then organism zebrafish (GRCz11), cell type notochord, timepoint 16 hpf, reporter Tol2 / pIGLET14a, objective log_gap (eps 0.1) |
| `runcard_2.pdf` | Biologist Agent, 61 turns | 15 TSS +/-100 bp windows from the reference cache; markers tbxta, noto, foxa2, col2a1b, sox9a, chrd, shha, col9a1a; 3 warm starts by rank_score |
| `runcard_3.pdf` | AI/ML Scientist Agent, 162 turns | greedy exhaustive ISM, 200 positions by 3 bases, about 600 forward passes per round, 100 rounds, about 60k passes per seed; 3 endogenous and 3 random starts; revise 1: poly-T repair, 13 to 5 |
| `runcard_4.pdf` | Comp Biologist Agent, 62 turns | off-target audit under the 50 per cent rule, 5/6 pass, worst off-target floor plate at 0.368 T; CisBP_v2 scan, 70 hits across 15 TFs; drivers sox19b (SOX), foxo4 (Forkhead), no T-box |

### The Pareto scatter

`pareto_scatter.pdf` (157.5 x 93.2 pt). Carries the "MasterReport" label above the axes.

x axis "T (target activity)", ticks 0, 0.4, 0.8, 1.2. y axis "specificity (log_gap)",
ticks 0, 0.6, 1.2, 1.8. Two-spine axes.

I calibrated the axes from the tick pixels on a 900 dpi render (x: 1300 px per unit T, 0 at
px 343; y: 378.33 px per unit, 0 at px 932), then located every marker centre by connected
components and converted it to data coordinates. **All seven markers match a row of
`analysis/scaffold-campaigns/sequences/notochord_ranked.csv` to within 0.0006.**

| marker | measured (T, log_gap) | is | CSV (T, log_gap) |
|---|---|---|---|
| salmon filled | 1.1186, 1.7245 | `ISM_random_seed_42` | 1.1187, 1.7247 |
| salmon filled | 1.0587, 1.7161 | `ISM_NOTO16_C02_noto_v2` | 1.0583, 1.7164 |
| salmon filled | 1.0313, 1.5590 | `ISM_NOTO16_C03_foxa2` | 1.0309, 1.5592 |
| salmon **open** | 0.9052, 1.3720 | `ISM_random_seed_1337` | 0.9047, 1.3725 |
| grey **open circle** | 0.8008, 1.5417 | `ISM_NOTO16_C01_tbxta` | 0.8004, 1.5422 |
| grey open square | 0.3185, 0.7216 | an endogenous window | not in this CSV |
| grey open square | 0.5377, 0.2273 | an endogenous window | not in this CSV |

So the encoding is: **salmon means an ISM design, grey means not a design, filled means
shipped, open means not shipped.** The grey open circle is the tbxta control, which is the
one row in the CSV with `passes_50pct = False`. The salmon open circle is
`ISM_random_seed_1337`, which passed but was not shipped.

**One CSV row is not plotted.** `ISM_random_seed_777` sits at (1.1182, 1.7247), which is
0.0005 in T from `ISM_random_seed_42`, or 0.65 px at this scale. It is either omitted or
exactly coincident with seed_42, and I cannot tell which from the render.

A rebuilt panel must print a key. The original labels only the squares and puts one leader
on "random start", so five of its seven markers are unexplained on the page.

### The shipped-sequence list

`shipped_list.pdf` (152.8 x 69.8 pt). Heading "shipped to the wet lab", then:

```
1 . ISM_random_seed_42      random start      T 1.119 . log_gap 1.725 . GC 51.5%
2 . ISM_NOTO16_C02_noto_v2  noto warm start   T 1.058 . log_gap 1.716 . GC 50.0%
3 . ISM_NOTO16_C03_foxa2    foxa2 warm start  T 1.031 . log_gap 1.559 . GC 46.0%
ISM_NOTO16_C01_tbxta kept as a control: fails the 50% rule
```

A thin vertical grey rule separates this list from the micrographs. It is not in the crop.

**The list agrees with the CSV.** Every T and log_gap matches
`analysis/scaffold-campaigns/sequences/notochord_ranked.csv` to 3 decimal places, the rank
order is the CSV's log_gap order, and the footnote matches the one row with
`passes_50pct = False`. The CSV holds 6 designs; the list ships the top 3 by log_gap after
dropping the near-duplicate `ISM_random_seed_777` and the lower `ISM_random_seed_1337`.
The "5/6 pass" on run card 4 is the CSV's 5 passing rows out of 6.

---

## 6. The micrographs, and a cross-check against the manifest

`micrograph_grid.pdf` (107.7 x 93.0 pt) holds the grid with its labels and scale bar. The
six images themselves are extracted losslessly in `../micrographs/`. Prefer those if you
re-lay-out the grid.

**Confirmed from the PDF: three constructs in a 3-row by 2-column arrangement, six images.**
I parsed the page and read it at 800 dpi. Column 1 is brightfield with mNeonGreen merged.
Column 2 is mNeonGreen alone on black. Each image is 748 x 391 px RGB, placed at 1117 ppi.

Placement, in points from the page top-left:

| row | label above it | images y | columns x |
|---|---|---|---|
| 1 | `-1tbxta:mNeongreen` | 588.50 to 613.68 | 402.43 to 450.64, 452.44 to 500.65 |
| 2 | `synthetic enhancer 1: C02` | 617.11 to 642.29 | same |
| 3 | `synthetic enhancer 2: random_seed_42` | 645.69 to 670.88 | same |

### Cross-check result

I checked the `micrographs/manifest.json` row, column, channel and construct assignment
against what I see in the original. **I agree with all six rows.** Its method is sound: it
derives placement from the content stream and confirms it by correlating each extracted
image against a render of each grid cell, then confirms the channel a third way from the
pixels. My own read of the figure at 800 dpi gives the same answer.

**Four things the manifest does not say, which a figure builder needs.**

1. **The row labels collide with the images above them.** I measured the text boxes with
   `pdftotext -bbox`. The label "synthetic enhancer 1: C02" occupies y 610.48 to 617.59,
   while row 1's images run to y 613.68. It overlaps them by 3.20 pt. The label "synthetic
   enhancer 2: random_seed_42" occupies y 639.06 to 646.18 and overlaps row 2's images by
   3.23 pt. The row gaps are only 3.43 and 3.40 pt, and the labels are about 7 pt tall, so
   they cannot fit. The manifest's line "each row's label sits immediately above that row"
   is right about which row a label belongs to and silent about the collision. Give each
   row label its own gutter when you rebuild.

2. **The "500 um" scale text straddles the column gutter.** It spans x 440.10 to 459.47,
   while column 1 ends at 450.64 and column 2 starts at 452.44.

3. **The numbering in the micrograph labels is the reverse of the shipped list.** Four
   sources, and three of the four agree:

   | source | what it says about seed_42 vs C02 |
   |---|---|
   | `notochord_ranked.csv` | seed_42 log_gap 1.7247 beats C02 1.7164 |
   | shipped list in panel c | `1 . ISM_random_seed_42`, `2 . ISM_NOTO16_C02_noto_v2` |
   | Pareto scatter in panel c | both filled, no ordinals, so no claim either way |
   | micrograph row labels | `synthetic enhancer 1: C02`, `synthetic enhancer 2: random_seed_42` |

   **The CSV is authoritative, and the shipped list already follows it.** The micrograph
   ordinals are the outlier. They are almost certainly a construct or injection label
   rather than a rank, but the original never says so, and a reader meets both numbering
   schemes within one panel.

   The fix that avoids deciding what the author meant: **drop bare ordinals from the
   micrograph row labels.** Name each row by construct id, and mark the control as the
   control. The manifest's filenames (`r2c1_design1_C02_...`,
   `r3c1_design2_randomseed42_...`) follow the micrograph labels, so rename or re-caption
   at placement time rather than trusting `design1` and `design2` to mean rank.

4. **Only 3 of the 4 named constructs are imaged.** The shipped list ships seed_42, C02
   and `ISM_NOTO16_C03_foxa2`. The micrographs show the tbxta control, C02 and seed_42.
   `ISM_NOTO16_C03_foxa2` was shipped and has no micrograph, and the tbxta control was
   imaged and was never shipped. Do not let a rebuilt panel imply that all three shipped
   designs were imaged.

### Do not renormalise the green channel

The manifest records the raw mNeonGreen 99.5th percentile per tile: control 0.871, C02
0.310, random_seed_42 0.137. A per-tile percentile stretch would erase a three- to
six-fold difference in signal. The control is the brightest of the three in the original,
and a reader should see that.

---

## 7. Old panel b, catalogued

Nothing from old panel b was staged before this session. Nine parts now exist.

| File | Size (pt) | What it holds |
|---|---|---|
| `panelB_full.pdf` | 476.0 x 206.8 | Everything: label, prompt box, User, container, MasterReport card, return path |
| `panelB_container.pdf` | 332.5 x 184.5 | The orange container alone |
| `orchestrator_header.pdf` | 325.8 x 55.5 | Orchestrator face icon, title, "Clarifies via AskUserQuestion", the four chips |
| `askuserquestion_chips.pdf` | 323.8 x 22.0 | The four chips alone |
| `subagent_biologist.pdf` | 112.0 x 115.0 | Biologist Agent card |
| `subagent_aiml.pdf` | 114.0 x 115.0 | AI Research Scientist Agent card |
| `subagent_compbio.pdf` | 118.0 x 115.0 | Comp Biologist Agent card |
| `masterreport_card.pdf` | 64.3 x 82.8 | The orange MasterReport card |
| `user_prompt_icon.pdf` | 83.7 x 76.0 | Grey prompt box, "User", the stick figure, the outgoing arrow |

Container stroke `#f59e0b`, fill `#fffbeb`. Prompt box `#e2e2e2`. The three sub-agent
cards sit on the cream fill, so each card crop carries that fill behind it.

**Four face icons, all distinct.** The Orchestrator has a circle head with two antenna
stubs. The Biologist Agent has a plain round head on a body. The AI Research Scientist
Agent has a hair tuft. The Comp Biologist Agent wears goggles. These are the strongest
piece of visual identity in the whole figure and each costs a few kilobytes.

**The four clarifying chips** read: "Organism? / human . mouse . zebrafish"; "cell type (+
timepoint) ? / e.g. cardiomyocyte"; "Downstream experiment? / in situ . live imaging";
"Cell-Type Specificity? / strict . balanced . permissive". The first question is set in
green and the second in red, matching `[organism]` and `[cell type]` in the prompt box.
That colour link is deliberate and worth keeping.

**Arrows in old panel b.** Black arrows run User to container, Biologist card to AI/ML
card, AI/ML card to Comp Biologist card, and container to MasterReport card. A long return
line runs along the bottom labelled "MasterReport returned to user" and ends with an
arrowhead on the User figure. The loop closes. Keep that.

---

## 8. Colour roles, measured

| Role | Hex |
|---|---|
| base A, and cell type 1 | `#90c0b8` teal; track fill `#b0d8d0` |
| base C | `#9090b8` periwinkle |
| base G, and cell type 2 | `#b890c0` orchid; track fill `#b8a8d0` |
| base T, and cell type 3 | `#e89080` salmon; track fill `#f0a098` |
| neural-net node | fill `#d8e0f0`, dark navy stroke |
| exon | fill `#7880b0`, stroke `#303868` |
| upstream window, ranks 1/2/3 | `#b0b0b0` / `#c8c8c8` / `#d0d0d0` |
| gene block, ranks 1/2/3 | `#d06850` / `#e8b098` / `#f0d0c8` |
| motif slab | `#d0d0d0` |
| TF motifs | brown `#885020`, green `#78a870`, blue `#7088c0`, purple `#a880a8`, yellow `#f0d8a8`, added pale blue `#c8d0e8` |
| ISM target trace | `#4048a0` navy |
| ISM off-target trace | `#c8a880` tan |
| agent container | stroke `#f59e0b`, fill `#fffbeb` |
| comp biologist panel | fill `#fafaff`, stroke `#cbc8e9` |
| prompt box | `#e2e2e2` |

The base colours and the cell-type track colours share three hues. If the new figure keeps
both, a reader may read a track colour as a base. Consider recolouring one of the two sets.

---

## 9. Raster and print limits

Only three things in the old figure are raster.

| Asset | Pixels | Where | Max print width at 300 dpi |
|---|---|---|---|
| 4 large cell blobs | 536x560, 527x532, 564x568, 576x518 | `celltype_blob_row`, `wetlab_cell_row` | 44.6 to 48.8 mm |
| 4 small cell blobs | about 162x169 each | over the volcano clouds | 13.3 to 14.7 mm |
| 6 micrographs | 748 x 391 each | old panel c | 63.3 mm |

Everything else in old panels a, b and c is vector and has no resolution ceiling. The
blobs and micrographs sit at 1225 to 1913 ppi as placed, so all three sets have four to
six times of headroom at the sizes currently used.

I found no BioRender source directory under `figures/`. The path named in the manuscript
repo's `CLAUDE.md`, `figures/Fig_agent_overview/biorender-cartoons/`, does not exist.
Licensing provenance for the blobs and the embryos is not traceable from the repository.

---

## 10. What I could not determine

- **Whether `ISM_random_seed_777` is plotted in the Pareto scatter.** It sits 0.65 px from
  `ISM_random_seed_42` at the original scale, so it is either absent or exactly
  coincident. The other six markers are identified in section 5.
- **What the micrograph ordinals "1" and "2" were meant to count.** They are not rank;
  section 6 shows they contradict both the CSV and the shipped list. I could not find a
  scheme in the repository that they do match.
- **Which block is the designed sequence.** The two zoom wedges disagree, as set out at
  the end of section 3. I report both measurements and do not pick one.
- **Whether the author intends the saturation ramp to survive** in a redrawn
  endogenous-loci cartoon. It currently means rank, and three different genes should not
  be ranked by fade.
- **Provenance of the cell blobs and the zebrafish embryos.** Not traceable from this
  repository.

---

## Appendix: new files added on 2026-10-24

Twenty-nine glyphs were cut this session with `cropglyph.sh`, rendered to PNG, and read
before staging. The manifest records a crop box, measured page size, byte count, SHA-256,
raster inventory, font inventory and caveats for each.

Panel a: `seq2func_full`, `seq2func_titled`, `seq2func_arrow_right`, `dna_sequence_ruler`,
`ism_colour_key`, `de_arrow_labeled`, `endog_enhancer_block`, `wetlab_block_full`,
`enhancer_window_pair`, `tss_arrow`, `upstream_window_bar`.

Panel b: `panelB_full`, `panelB_container`, `orchestrator_header`, `askuserquestion_chips`,
`subagent_biologist`, `subagent_aiml`, `subagent_compbio`, `masterreport_card`,
`user_prompt_icon`.

Panel c: `panelC_full`, `run_strip_4cards`, `runcard_1` to `runcard_4`, `pareto_scatter`,
`shipped_list`, `micrograph_grid`.

Three earlier manifest entries were corrected: `dna_input_onehot` (the grid is 4 x 8, not
4 x 10), `ism_heatmap` (4 x 40, not 4 x 24), and `motif_addsubtract_track` (the art adds
two motifs and removes none).

The crop recipe is `pdftocairo` to clip, then `gs -sDEVICE=bbox` to measure, then
`gs -sDEVICE=pdfwrite` to shift the ink to the origin on a tight page. All coordinates are
points from the page top-left and **must be integers**; `pdftocairo` rejects fractional
`-x`, `-y`, `-W` and `-H`, and the wrapper script reports the previous file's size when
that happens.
