# DanioDecima — Zenodo deposit manifest

This deposit accompanies the DanioDecima preprint. It contains the frozen code archive and
the fine-tuned model checkpoints.

**Cite the concept DOI, [10.5281/zenodo.20348535](https://doi.org/10.5281/zenodo.20348535),
not a version DOI.** The concept DOI always resolves to the newest version. A version DOI
pins one version forever, including its file list.

## What changed in v0.2.0

Version 0.1.0 published one checkpoint per training run: the **last training epoch**, which
is PyTorch Lightning's `last.ckpt`. That is what its manifest said and that is what it
contains.

Every result in the preprint and in the group's downstream work was computed from a
different file: the **best-validation checkpoint**, which the training run's monitor kept
under a name of the form `epoch=N-step=M.ckpt`. The two files are the same size and hold
different weights, so no download or checksum check could reveal the difference.

This version adds the four best-validation checkpoints for the `Human_Decima`
initialization. It removes nothing. Files published in v0.1.0 keep their names and their
bytes, so anything already computed against them stays reproducible.

| | v0.1.0 | v0.2.0 |
|---|---|---|
| Last-epoch checkpoints | 16 | 16 (unchanged) |
| Best-validation checkpoints | 0 | 4 (`Human_Decima` only) |
| Code archive | 1 | 1 (unchanged) |

Only the `Human_Decima` replicates are added, because those are the ones in use downstream.
Ask through Zenodo support if you need the best-validation file for a `Human_Borzoi`,
`Mouse_Borzoi` or `Random` run.

## Which checkpoint do I want?

Read this before you download.

**For new work, use a best-validation checkpoint** (`-epoch5-bestval` and its siblings). It
has the lowest validation loss of its training run. It is the file every number the group
reports was computed on.

**To reproduce a published figure, check which file that figure used.** Analyses that
downloaded from v0.1.0 used a last-epoch checkpoint. Those files are still here under their
original names.

The difference is measurable, and it is not the same for every replicate. On 3,835 held-out
genes at 16 hours post fertilization, scored for notochord across 25 cell types:

| Replicate | Pearson r between the two files | Median activity ratio, last to best-validation |
|---|---|---|
| rep0 | 0.9570 | 0.779 |
| rep1 | 0.9598 | 0.937 |
| rep2 | 0.9501 | 0.865 |
| rep3 | 0.9528 | 0.990 |

For rep0 the last-epoch file predicts 22% lower activity than the best-validation file. For
rep3 the two agree. **State which file produced a number whenever you report one.**

## Model checkpoints

All checkpoints are fine-tuned on the ZebraHub zebrafish single-cell developmental atlas
([Lange et al., 2024](https://doi.org/10.1016/j.cell.2024.09.025)). Each is a PyTorch
Lightning checkpoint of about 2 GB predicting 304 cell-type by developmental-stage tasks.

### Best-validation checkpoints — added in v0.2.0

The epoch in each filename is the epoch the validation monitor selected. Training continued
past it and stopped under an early-stopping patience of 10 epochs.

| File | Replicate | Epoch kept | md5 |
|---|---|---|---|
| `DanioDecima-Human_Decima_rep0-epoch5-bestval.ckpt` | rep0 (seed42) | 5 | `c15bb5c184ac8685253dde9b1fc01388` |
| `DanioDecima-Human_Decima_rep1-epoch3-bestval.ckpt` | rep1 (seed42) | 3 | `d13cf92d668c7cd0a81ca5701cc2d8a9` |
| `DanioDecima-Human_Decima_rep2-epoch2-bestval.ckpt` | rep2 (seed42) | 2 | `60dcc7125d4e35f1156a0b867e8bd36f` |
| `DanioDecima-Human_Decima_rep3-epoch2-bestval.ckpt` | rep3 (seed42) | 2 | `018dc31bcbcef8d1bbf95917936d2a72` |

### Last-epoch checkpoints — unchanged from v0.1.0

Each of these is the final training epoch, PyTorch Lightning's `last.ckpt`. The filenames
carry no epoch, which is how v0.1.0's ambiguity arose; they are kept exactly as published so
that existing citations and checksums still resolve.

| File | Initialization | Replicate / Seed | Last epoch | md5 |
|---|---|---|---|---|
| `DanioDecima-Human_Decima_rep0.ckpt` | Human-pretrained Decima | rep0 (seed42) | 14 | `46b73ffeba2469aabed01064bcc715c4` |
| `DanioDecima-Human_Decima_rep1.ckpt` | Human-pretrained Decima | rep1 (seed42) | 13 | `2971a3f65c13914a048b475f7670c7ba` |
| `DanioDecima-Human_Decima_rep2.ckpt` | Human-pretrained Decima | rep2 (seed42) | 12 | `41890694ab40082e8a0af921815ad916` |
| `DanioDecima-Human_Decima_rep3.ckpt` | Human-pretrained Decima | rep3 (seed42) | 12 | `0feba8f7fe931b15f1f03ca4b2314d07` |
| `DanioDecima-Human_Borzoi_rep0.ckpt` | Human-pretrained Borzoi | rep0 (seed42) | — | `11ce9c509ae75d1996c083051e28d6af` |
| `DanioDecima-Human_Borzoi_rep1.ckpt` | Human-pretrained Borzoi | rep1 (seed42) | — | `138c9299e7be0365f1f01ad9e8ea37c8` |
| `DanioDecima-Human_Borzoi_rep2.ckpt` | Human-pretrained Borzoi | rep2 (seed42) | — | `cd5a1af4407396d0b6a799e5bcfd9a1a` |
| `DanioDecima-Human_Borzoi_rep3.ckpt` | Human-pretrained Borzoi | rep3 (seed42) | — | `5258dc042fb5d78145abfe41958b0023` |
| `DanioDecima-Mouse_Borzoi_rep0.ckpt` | Mouse-pretrained Borzoi | rep0 (seed42) | — | `57b1b9c43045564fd997c47cc6ce0cc0` |
| `DanioDecima-Mouse_Borzoi_rep1.ckpt` | Mouse-pretrained Borzoi | rep1 (seed42) | — | `472287f30acd3574116021602c242a32` |
| `DanioDecima-Mouse_Borzoi_rep2.ckpt` | Mouse-pretrained Borzoi | rep2 (seed42) | — | `265364ea639cff65141af2243b9447f1` |
| `DanioDecima-Mouse_Borzoi_rep3.ckpt` | Mouse-pretrained Borzoi | rep3 (seed42) | — | `f11aaaa6cbcd90b0746652001272b3e1` |
| `DanioDecima-Random_seed42.ckpt` | Random init (Xavier) | seed42 | — | `ad5fe1d6438c8ad0d12b3e85089ae5f0` |
| `DanioDecima-Random_seed43.ckpt` | Random init (Xavier) | seed43 | — | `011c892b736c543014968c764049509b` |
| `DanioDecima-Random_seed44.ckpt` | Random init (Xavier) | seed44 | — | `2322c9fe76b52a42cd48e846eded8f4c` |
| `DanioDecima-Random_seed45.ckpt` | Random init (Xavier) | seed45 | — | `a5f36a023f29cc17e035fd308be33368` |

The last epoch is recorded above only for the four `Human_Decima` runs, which are the ones
checked against their training directory. The other twelve are the last epoch of their own
run; the epoch number was not read back.

## Loading a checkpoint

```python
from decima.lightning import LightningModel
model = LightningModel.load_from_checkpoint(
    "DanioDecima-Human_Decima_rep0-epoch5-bestval.ckpt"
)
```

See `daniodecima-applications-main/notebooks/4_evaluation/00_predict.py` in the code archive
for full usage.

**If your loader searches a directory rather than naming a file, check its pattern.** Some
downstream code globs `**/*epoch*.ckpt`, which matches the training directory's own
`epoch=N-step=M.ckpt` and excludes `last.ckpt`. Against v0.1.0's filenames that pattern
matches nothing and the load fails. The best-validation filenames added here contain
`epoch`, so the same pattern now resolves them.

## Code archive

| File | Description | Size |
|---|---|---|
| `DanioDecima-v0.1.0-preprint.tar.gz` | Frozen snapshot of the public GitHub repo at tag `v0.1.0-preprint` (commit `edf3fdc`). Same content as https://github.com/czbiohub-sf/DanioDecima at the tagged commit. | ~900 KB |

The code is unchanged in v0.2.0. The archive keeps its v0.1.0 filename so that its checksum
still resolves.

```bash
tar xzf DanioDecima-v0.1.0-preprint.tar.gz
cd DanioDecima-v0.1.0-preprint
# Install per README.md
```

## A note on naming

A second zebrafish Decima checkpoint trained on the DanioCell atlas also exists and is
sometimes called "DanioDecima". It is not interchangeable with anything in this deposit: it
uses a different task-metadata schema and a different task count. Everything here is trained
on ZebraHub and predicts 304 tasks. Name the atlas as well as the model whenever you report
a number.

## License

This deposit is a derivative work of [Genentech/decima](https://github.com/Genentech/decima)
and inherits the Genentech Non-Commercial Software License v1.0. Commercial use is
prohibited. See `daniodecima-main/LICENSE.txt` inside the code archive for the full text.
