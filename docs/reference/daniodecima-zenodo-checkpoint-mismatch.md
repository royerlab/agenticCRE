# The published DanioDecima checkpoint is the wrong one

**Status:** open. The fix is a Zenodo re-upload, which only the record owner can do.
**Found:** 2026-09-10, while making the AgenticCRE CLI installable on a laptop.
**Affects:** Zenodo record 20348536, and anyone who downloads a DanioDecima checkpoint from it.
**Repo handing this off:** `royerlab/agenticCRE`, branch `feat/desktop-install`.

## Summary

Zenodo publishes `DanioDecima-Human_Decima_rep0.ckpt`. That file is the training
run's **last** checkpoint. Every result the group has produced used the **epoch 5**
checkpoint, which has the lowest validation loss. The two files are the same size
and different content, so nothing about the download looks wrong.

A second, independent problem sits behind it: even if the bytes were right, the
published **filename** does not match the pattern the loader searches for, so a
correct download still fails at model load.

## The two files

Both live in one directory on the HPC and both are 2,062,750,524 bytes.

| File | md5 | Role |
|---|---|---|
| `epoch=5-step=5514.ckpt` | `c15bb5c184ac8685253dde9b1fc01388` | **The one to publish.** Lowest validation loss. What every result used. |
| `last.ckpt` | `46b73ffeba2469aabed01064bcc715c4` | Final epoch. **Currently on Zenodo** as `DanioDecima-Human_Decima_rep0.ckpt`. |

The Zenodo record lists md5 `46b73ffeba2469aabed01064bcc715c4` for
`DanioDecima-Human_Decima_rep0.ckpt`, which is `last.ckpt`. That is how the
mismatch was identified: the published md5 was compared against both local files.

The difference between the two is small but real. Epoch 5 is the best validation
loss; `last.ckpt` is simply wherever training stopped.

## Where the local files are

```
/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/
  decima_experiments_20250618_111138/
    pretrained_decima-human_rep0_lr3e-05_seed42/
      version_0/
        checkpoints/
          epoch=5-step=5514.ckpt        <- publish this one
          last.ckpt                     <- currently published, wrong
        hparams.yaml
        data_out_decima_pretrained_decima-human_rep0_lr3e-05_seed42_20250619_Human_Decima_0.h5ad
        events.out.tfevents.1750271214.gpu-h-4.462605.0
        Human_Decima_0-attr-th05-16hpf.h5
        Human_Decima_0-attr-th05-all.h5
        Human_Decima_0_fulltestset_cres_16hpf.pkl
        Human_Decima_0_fulltestset_cres_all.pkl
```

Two things to know about this location. It is on **lustre scratch, which is not
backed up** — that is the reason for publishing to Zenodo in the first place. And
the `version_0` directory, not the `.ckpt` file, is what consuming code is pointed
at; the loader searches inside it.

This checkpoint is the **Zebrahub**-trained model. The Zenodo record describes it
as fine-tuned on the ZebraHub single-cell developmental atlas, which matches. Note
that the name "DanioDecima" is used for it, while a second, different zebrafish
Decima checkpoint trained on DanioCell also exists and is not interchangeable with
it. The two use different task-metadata schemas. Anyone consuming this record
should state which checkpoint a number came from.

## The filename problem

`ZebrafishDecimaTools._find_checkpoint_file()` resolves a checkpoint like this:

```python
checkpoint_files = glob.glob(
    os.path.join(self.checkpoint_dir, "**", "*epoch*.ckpt"), recursive=True
)
return sorted(checkpoint_files)[0]
```

Two consequences.

The `*epoch*` pattern is what makes the HPC directory unambiguous: it matches
`epoch=5-step=5514.ckpt` and excludes `last.ckpt`. Verified on the directory above,
the glob returns exactly one file. **Do not widen this pattern to `*.ckpt`** as a
convenience — that would put both files in scope and leave the choice to
alphabetical sort order, which selects `epoch=...` today only by accident.

A file named `DanioDecima-Human_Decima_rep0.ckpt` does not contain `epoch`, so it
is never matched. A user who downloads it successfully then hits
`No epoch checkpoint files found` at model load, after transferring 2 GB. The
download reports success; the failure arrives later and names something unrelated.

## What to correct

**1. Publish the epoch 5 checkpoint.** Upload
`checkpoints/epoch=5-step=5514.ckpt` and confirm the record reports md5
`c15bb5c184ac8685253dde9b1fc01388`.

**2. Expect a new record id.** Zenodo cannot replace a file inside a published
record. A re-upload creates a **new version** with a **new record id**. Consumers
that pin the old id keep receiving the old, wrong file with no error. Either
publish the new id, or direct consumers at the **concept record**, `20348535`,
which redirects to the latest version. The concept record is more convenient and
less reproducible, because the file it resolves to can change.

**3. Say which checkpoint each published file is.** The present record offers 16
checkpoints across four initialization strategies and four replicates, with no
statement of which one produced the group's results. Naming the selected epoch, or
publishing only the selected checkpoint, removes the ambiguity that caused this.

**4. Consider keeping the `epoch=` token in the published filename**, for example
`DanioDecima-Human_Decima_rep0-epoch5.ckpt`. Consumers can rename on download, and
AgenticCRE now does, but a filename carrying the epoch is self-describing and
sidesteps the glob problem for every consumer at once.

## What AgenticCRE already did on its side

These are done and need nothing from the record owner. They are listed so the
receiving repo does not redo them.

- `fetch-data` gained a real Zenodo backend that selects a file by name from the
  record and reports the available names on a typo.
- Every download is now checksum-verified and the file is deleted on mismatch.
  Verification previously did not run at all on the download path. Where the
  manifest pins no digest, the publisher md5 from the Zenodo API is used, and an
  unverifiable download is labelled `UNVERIFIED` rather than passing quietly.
- The local destination filename is decoupled from the Zenodo filename and is
  written as `epoch-daniodecima.ckpt`, so the loader's glob matches it. A test
  drives the real `_find_checkpoint_file` against the real manifest, so renaming
  the destination back to the Zenodo filename fails the suite.
- The manifest records the mismatch, both md5s, and the re-upload caveat, so
  the next person does not rediscover it.

The manifest entry is `daniodecima_checkpoint` in
`src/agenticcre/data/data_manifest.yaml`. Once the re-upload exists, adopting it
is a three-line edit: `record_id`, `filename`, `checksum`.

## How the mismatch was identified

Recorded so the check is repeatable.

```bash
Z=/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/\
decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0
md5sum "$Z/checkpoints/epoch=5-step=5514.ckpt" "$Z/checkpoints/last.ckpt"
# compare against the `checksum` field in https://zenodo.org/api/records/20348536
```

The published md5 matched `last.ckpt`. Sizes are identical, so a size comparison
would have shown nothing.
