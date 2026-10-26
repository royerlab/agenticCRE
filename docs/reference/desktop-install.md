# Running AgenticCRE on a laptop or desktop

This note covers checkpoint retrieval and path configuration. A working model
also needs a compatible runtime and its input data. Start with the
[reproducible installation checks](installation-validation.md) and the
[runtime and discovery-data requirements](model-runtime-availability.md). Some
discovery artifacts still require local staging; downloading a checkpoint alone
does not establish a complete discovery-to-design installation.

## Get the checkpoint

```bash
agenticcre fetch-data --artifact daniodecima_checkpoint
```

This downloads about 2 GB from Zenodo record
[20348536](https://zenodo.org/records/20348536) (DOI `10.5281/zenodo.20348536`)
into the local cache and verifies its MD5 before the download counts. The cache
root is `$AGENTICCRE_DATA_DIR` when set, else the platform user-cache directory
(`~/.cache/agenticcre` on Linux, `~/Library/Caches/agenticcre` on macOS).

Check what would happen first, and what state you are in afterwards:

```bash
agenticcre fetch-data --dry-run --artifact daniodecima_checkpoint
agenticcre fetch-data --check   --artifact daniodecima_checkpoint
```

On a stock install, the `--check` command exits 1 and prints a red `FAIL`:

```text
skipped daniodecima_checkpoint: no checksum recorded

verified 0 of 1 artifacts: 0 failed, 1 skipped (no checksum recorded)
FAIL: nothing was verified. None of the selected artifacts has a checksum recorded.
```

The command works as designed. The manifest records no digest for this artifact yet
(`checksum: TBD`), so `--check` has nothing to compare the cached file with. A check
that verifies nothing exits 1. The command never reports an unverifiable file as
verified. The output is the same before and after the download, because the command
skips an artifact with no digest before it looks for the file.

At download time, `fetch-data` compares the file with the MD5 that the Zenodo record
publishes. It prints `md5 ok (zenodo-published)` on a match. It prints `UNVERIFIED`
when no digest is available. `--check` does not repeat that comparison. To check the
file again, run `md5sum` on it and compare the result with the digests in
[Which checkpoint is this](#which-checkpoint-is-this). `--check` exits 0 for this
artifact only after the manifest records its digest and the cached file matches it.

The license is the Genentech Non-Commercial Software License v1.0. Commercial
use is prohibited.

## Use it

First install the compatible DanioDecima source and dependencies described in
[the runtime guide](model-runtime-availability.md#custom-zebrafish-daniodecima-implementation),
and configure `DECIMA_SRC_DIR`. Once that runtime is available,
`agenticcre.data.paths.resolve("decima_checkpoint")` consults the cache, so
`ZebrafishDecimaTools` can find a downloaded checkpoint:

```python
from agenticcre.sdk.tools.decima_tools import get_tools_instance

tools = get_tools_instance(device="cpu")   # no checkpoint_dir needed
```

Set `DECIMA_CHECKPOINT_DIR` only to override the cache with a checkpoint
directory of your own. It still takes precedence, as does a `decima_checkpoint`
entry in `configs/paths.yaml`.

## How the pieces fit

Resolution order for `decima_checkpoint`, first hit wins:

1. `$DECIMA_CHECKPOINT_DIR`
2. this worktree's `configs/paths.yaml`
3. the shared `~/.config/agenticcre/paths.yaml`
4. the `fetch-data` cache
5. otherwise `require()` raises and names the fetch command

On HPC, steps 1-3 resolve as they always have, so an existing checkout is
unaffected. The manifest's `legacy_default` HPC path is consulted by
`agenticcre.paths.resolve()` and by `fetch-data` status reporting, which is why
`--dry-run` on a lab machine reports the checkpoint as `legacy-hpc` and
downloads nothing.

### Why the local filename differs from the Zenodo filename

`ZebrafishDecimaTools._find_checkpoint_file()` globs `**/*epoch*.ckpt` inside the
checkpoint directory and takes the first sorted hit. A file saved under its
Zenodo name, `DanioDecima-Human_Decima_rep0.ckpt`, does not match, and the run
fails at model load *after* a successful 2 GB download.

So the manifest declares the local name separately from the source name:

```yaml
source:
  filename: "DanioDecima-Human_Decima_rep0.ckpt"   # what Zenodo calls it
dest:      "models/daniodecima/version_0/checkpoints/epoch-daniodecima.ckpt"
dest_dir:  "models/daniodecima/version_0"          # what the loader is handed
```

The glob was left alone rather than widened to `*.ckpt`. On the HPC directory
that `*epoch*` filter is the only thing separating
`epoch=5-step=5514.ckpt` from `last.ckpt`, and widening it would leave the choice
to alphabetical sort order. `tests/unit/test_daniodecima_checkpoint_dest.py`
holds the invariant: whatever `dest` says must be a path the real
`_find_checkpoint_file()` selects.

### Checksums

Zenodo publishes MD5, so a manifest record pins its digest in Zenodo's own
spelling and you can paste it straight from the REST record:

```yaml
checksum: "md5:c15bb5c184ac8685253dde9b1fc01388"
```

`sha256:<hex>` and the older bare-hex `sha256:` key both still work. While a
record's `checksum` is `TBD`, the Zenodo backend verifies against the MD5 the
REST API reports instead, so verification is never skipped quietly. A download
that cannot be verified at all prints `UNVERIFIED`; one that fails verification
raises and the bad file is deleted.

`fetch-data --check` reads only the digest in the manifest. It does not use the MD5
that the Zenodo REST API reports. While `checksum` is `TBD`, it skips the artifact.
It then exits 1 if you named the artifact, if the file is in the cache, or if the run
verified nothing. [Get the checkpoint](#get-the-checkpoint) shows the output.

## Which checkpoint is this

Name it precisely in figures and reports. This artifact is the **Zebrahub**-trained
zebrafish Decima checkpoint (V2 task schema, `zebrafish_anatomy_ontology_class_fine`
+ `timepoint`, 304 heads). It is **not** the DanioCell checkpoint, which uses the
V3 schema and is a different model. See the checkpoint table in `CLAUDE.md`.

> **Verify the file before trusting a number.** As of 2026-09-10 the published
> `DanioDecima-Human_Decima_rep0.ckpt` has MD5 `46b73ffeba2469aabed01064bcc715c4`,
> which is the HPC `last.ckpt` — the final training epoch, not the best one. The
> record's own `MANIFEST.md` says so: "Each is the last training epoch (PyTorch
> Lightning's `last.ckpt`)". The wanted file is epoch 5, best validation loss,
> HPC `checkpoints/epoch=5-step=5514.ckpt`, MD5
> `c15bb5c184ac8685253dde9b1fc01388`. A re-upload is in progress. Until it lands
> and the manifest `checksum` is pinned to that MD5, a desktop run and an HPC run
> use different weights.
