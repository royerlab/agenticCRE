# Run the base CLI on HPC with Apptainer

Use the private `linux/amd64` OCI archive and its recorded SHA-256 from the
same build. Keep the archive, SIF, and checksum in private storage visible to
the compute nodes. Run the conversion on an x86-64 host with Apptainer and
enough local temporary space to unpack the image.

## Convert and verify

On the host, set `archive` and `sif` to absolute paths. The archive checksum
file identifies the tar file. The OCI manifest digest in the build receipt
identifies the image inside it.

```bash
archive=/path/to/private/agenticcre-base-linux-amd64.oci.tar
sif=/path/to/private/agenticcre-base-linux-amd64.sif

(
    set -euo pipefail
    umask 077
    cd -- "$(dirname -- "$archive")"
    sha256sum --check "$(basename -- "$archive").sha256"
    build_tmp=$(mktemp -d "${SLURM_TMPDIR:-/tmp}/agenticcre-sif.XXXXXXXX")
    trap 'rm -rf -- "$build_tmp"' EXIT
    APPTAINER_TMPDIR="$build_tmp" apptainer build --disable-cache "$sif" "oci-archive:$archive"
    cd -- "$(dirname -- "$sif")"
    sha256sum -- "$(basename -- "$sif")" > "$(basename -- "$sif").sha256"
)
```

Keep the locally generated SIF checksum with that SIF. On a later host or
after copying the pair, run `sha256sum --check agenticcre-base-linux-amd64.sif.sha256`
from their directory.

Use the SIF runscript to print the installed CLI version offline.

```bash
env -i "PATH=$PATH" apptainer run --no-eval --cleanenv --containall \
    --no-mount cwd,hostfs,bind-paths --pwd / --net --network none "$sif" --version
```

## Acceptance on a compute node

From the checkout on Slurm, use the local SIF on a CPU node. Substitute the
CPU partition name for your cluster if needed.

```bash
srun --partition=cpu --ntasks=1 --cpus-per-task=1 --mem=2G --time=00:05:00 \
    bash "$PWD/containers/base/smoke.sh" "$sif"
```

The host launches Apptainer, creates a temporary synthetic session and checks
the resulting CSV. Inside the container, the installed CLI renders help,
prints its version and reviews a fabricated record of adding two numbers.
The installed Python also verifies that PyTorch is a CPU build and sums a
two-element tensor on the CPU.
The smoke requires a site configuration that permits `--net --network none`.
Apptainer starts each invocation with a clean environment and contained home.
The script explicitly binds the temporary session for the review.
