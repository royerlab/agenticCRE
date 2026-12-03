# Private CPU container for the AgenticCRE CLI

This optional, post-beta build targets Linux x86-64. It installs the AgenticCRE wheel built from a selected Git commit and its declared base dependencies, including CPU-only PyTorch. It uses the Debian Bookworm slim Python 3.11 image pinned by its amd64 manifest digest. Building requires network access to the base image and Python wheel publishers. The acceptance run uses local files and an isolated network namespace.

## Build a local OCI archive

Use Linux x86-64 with Git, Python 3.11, uv, and a rootless Podman installation. Run from the checkout. Set `ARTIFACT_ROOT` to an existing writable directory on storage visible to your compute nodes. Allow room for the build cache, archive, and converted SIF.

```bash
set -euo pipefail
umask 077
out=$(mktemp -d "${ARTIFACT_ROOT:?Set ARTIFACT_ROOT to a shared directory}/agenticcre-base.XXXXXXXX")
source_revision=$(git rev-parse HEAD)
context=$out/context
containers/base/prepare-context.sh "$context" "$source_revision"

python3.11 -m zipfile --list "$context"/agenticcre-*.whl
wheel_sha256=$(sha256sum "$context"/agenticcre-*.whl | cut -d' ' -f1)
tag=localhost/agenticcre-base:${source_revision:0:12}
podman build --platform linux/amd64 --format oci \
    --build-arg SOURCE_REVISION="$source_revision" \
    --build-arg AGENTICCRE_WHEEL_SHA256="$wheel_sha256" \
    --tag "$tag" "$context"
archive=$out/agenticcre-base-linux-amd64.oci.tar
podman save --format oci-archive --output "$archive" "$tag"
(cd "$out" && sha256sum agenticcre-base-linux-amd64.oci.tar > agenticcre-base-linux-amd64.oci.tar.sha256)
sha256sum "$context/requirements-linux-amd64-py311.txt"
tar -xOf "$archive" index.json
```

Use the generated directory as the build context. Its inputs are the project wheel, the platform-specific dependency lock, the Dockerfile and its ignore file. The wheel is built from tracked packaging inputs at the selected commit. Record the commit, wheel SHA-256, dependency-lock SHA-256, base digest, and output manifest digest from the OCI index with the archive checksum. Hashes of OCI and SIF files identify particular artifacts. Separate builds and conversions can have different file hashes.

### Rootless Buildah on the Biohub Slurm cluster

Use a CPU allocation for the build. On this cluster the Docker command is a shim, and the compute nodes need a node-local graph store and the OCI runtime's no-pivot mode. The following replaces the Podman build and save steps above. The private staging directory and final archive stay on shared storage. Here `--network=host` lets the installer fetch the hash-locked dependencies during the build.

```bash
local_tmp=$(mktemp -d "${SLURM_TMPDIR:-/var/tmp}/acb.XXXXXXXX")
export XDG_RUNTIME_DIR="$local_tmp/xdg" BUILDAH_NOPIVOT=true
mkdir -m 700 "$XDG_RUNTIME_DIR"
export REGISTRY_AUTH_FILE="$local_tmp/registry-auth.json"
printf '{}\n' > "$REGISTRY_AUTH_FILE"
builder=(buildah --root "$local_tmp/store" --runroot "$local_tmp/run"
    --storage-driver vfs --storage-opt vfs.ignore_chown_errors=true)
"${builder[@]}" bud --runtime=/usr/bin/crun --isolation=rootless --network=host \
    --platform linux/amd64 --format oci --build-arg SOURCE_REVISION="$source_revision" \
    --build-arg AGENTICCRE_WHEEL_SHA256="$wheel_sha256" --tag "$tag" "$context"
archive=$out/agenticcre-base-linux-amd64.oci.tar
"${builder[@]}" push "$tag" "oci-archive:$archive"
(cd "$out" && sha256sum agenticcre-base-linux-amd64.oci.tar > agenticcre-base-linux-amd64.oci.tar.sha256)
```

`oci-archive:` writes a local tar file. After the build, release the temporary graph store according to your node's scratch policy. For conversion, checksum verification and the offline Slurm acceptance command, see the [Apptainer instructions](APPTAINER.md).

The [December 2 build receipt](../../docs/validation/container-base-2026-12-02.json) records both artifact hashes and the offline OCI and SIF results. The tests used AgenticCRE source `4ef30213` and packaging revision `dced2823`.

## Contents and redistribution

Keep each built image and archive private. The ordinary wheel inspected at `4ef30213` contains the manifest and TF annotations, construct configuration, three FASTA files, three task or tissue mappings, the atlas registry, and packaged skills. Its `.dist-info/licenses/` directory includes AUTHORS, the project license, prior BSD notice, the DanioDecima license and notice, the Genentech non-commercial terms and the project's third-party notices. The pinned Claude Agent SDK also supplies its own Claude Code binary. The base image downloads no model weights, expression atlases, genomes, external reference panels or optional model runtimes.

Before sharing an OCI archive or SIF, review the permissions for the exact image. The open items include digital reuse rights for the packaged sequences and mappings, the attributed DanioDecima passages and required change notices, and redistribution of the SDK's Claude Code binary. Inventory the Debian, Python and native dependencies from the resolved image and retain their applicable licenses and notices. See the [project's redistribution inventory](../../THIRD_PARTY_NOTICES.md) and [P2 tracking issue](https://github.com/royerlab/agenticCRE/issues/593).
