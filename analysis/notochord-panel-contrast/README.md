# Notochord panel contrast

Five synthetic notochord designs and their five start sequences, each scored against both the
14hpf and the 24hpf head panel on one Zebrahub Decima checkpoint.

The campaign that produced the designs ran at 24hpf for loops 4 and 6 and at 14hpf for loop 7.
That difference raised one question: can a score from the 14hpf panel be compared with a score
from the 24hpf panel? The answer is no, and this directory holds the measurement.

## The checkpoint

Zebrahub Decima, `pretrained_decima-human_rep0_lr3e-05_seed42/version_0`, V2 task schema
(`zebrafish_anatomy_ontology_class_fine` + `timepoint`), 304 heads. This is **not** the DanioCell
checkpoint. Do not quote a number here as if it applied to that one.

A validation gate runs before any result is read. `loop6_design3_edits90` at 24hpf must reproduce
a reference target of 8.3095 and a `ratio_max` of 1.1815. The measured values are 8.3086 and
1.1815, so the pipeline reads the intended checkpoint.

## The panels

Derived from the checkpoint's own `obs` table, not assumed:

| panel | heads | index range | notochord head |
|---|---|---|---|
| 14hpf | 25 | 35-59 | 45 |
| 24hpf | 32 | 112-143 | 131 |

The two panels share 7 labels: endoderm, epidermal cell, neural crest, notochord, periderm,
somite, tail bud. 18 labels appear only at 14hpf and 25 only at 24hpf.

## Findings

**1. The panels are different tissue sets, not two samples of one set.** 7 shared labels out of
25 and 32. A background mean at 14hpf and a background mean at 24hpf average over different
tissues.

**2. A count correction does not repair the comparison.** The target head moves between panels
on the same sequence by up to 12.5x: `loop6_design1_edits117` reads 7.9836 at 24hpf and 0.6381
at 14hpf. A correction for panel size leaves that untouched.

**3. Four of five designs keep an off-target lineage across both panels.** The three loop 6
designs go from `segmental plate` at 14hpf to `cardiac muscle cell` or `muscle pioneer` at 24hpf.
`loop4_d1` stays neural at both. `loop7_d1` does not conserve: `paraxial mesoderm` at 14hpf and
`blood vasculature` at 24hpf.

**4. The off-target is created by the optimization, not inherited from the start.** All five
starts share one top off-target per panel: `blood island` at 24hpf in every case, `endoderm` or
`primordial germ cell` at 14hpf. No design kept it. Each design's top off-target sat at rank 3
to 12 of its own start, in all ten design-panel pairs.

**5. One design is weaker than its own untouched start.** `loop6_design3_edits90` reads 0.8120
at 14hpf; `start_matn4` reads 0.8927. The design was optimized at 24hpf, where it reaches 8.3086.
This comparison is within one sequence and one panel, so it carries no cross-panel caveat.

Target lift at 24hpf, start to design: 13.76x, 4.42x, 6.10x, 3.65x, 2.81x.

## What this directory cannot tell you

Every design optimized at 24hpf came from an ECM gene start, and the one design optimized at
14hpf came from a transcription-factor start. "ECM starts go to muscle" and "24hpf designs go to
muscle" are therefore one sentence, not two. The ECM-at-14hpf cell is empty. Filling it needs one
run: optimize an ECM start at 14hpf, and optimize the notochord start at 24hpf.

n = 5 designs from one campaign. Finding 3 rests on three loop 6 designs that share a gene class.

## Files

| file | what it holds |
|---|---|
| `ratio_max_by_panel.csv` | each design on each panel: target, background mean, top off-target and its label, `ratio_max` |
| `start_vs_design.csv` | each design against its own start: edits, target lift, and the rank the design's top off-target held in that start |
| `sequences/panel_designs.fasta` | the five designs, 200 bp each |
| `sequences/panel_starts.fasta` | the five starts, 200 bp each, named with a sha256 prefix |

Each design pairs with exactly one start by Hamming distance: 55, 117, 131, 90 and 72 against a
next-closest distance of 140 to 151. Chance for two random 200 bp sequences is 150.

## Regenerate

```bash
source ./scripts/activate_grelu.sh
./scripts/assert_agenticcre_tree.sh
export DECIMA_H5AD=<path to the checkpoint's data_out_*.h5ad>

sbatch scripts/notochord_panel_contrast/panel_contrast.sh \
    analysis/notochord-panel-contrast/sequences/panel_designs.fasta \
    analysis/notochord-panel-contrast/outputs/panel_contrast.json

python scripts/notochord_panel_contrast/derive.py \
    analysis/notochord-panel-contrast/outputs
```

`panel_contrast.sh` needs a GPU. The two source jobs took 35 s and 61 s on one GPU at about
4.7 GB. The per-head prediction JSON stays under `analysis/*/outputs/`, which git ignores.
