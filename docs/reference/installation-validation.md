# Clean installation validation matrix

For the December 2 Slurm tests of installed wheels, Ledidi, and the cluster container runtime, see the [HPC installation results](../validation/hpc-install-2026-12-02/README.md).

The clean-install checks build a wheel on the target runner, then install it
and its declared base dependencies into a fresh virtual environment. The
smoke checks package resources, the installed CLI, MCP registration, a
resource-free Pareto call, and actionable missing-optional-runtime errors.
The workflow asserts the OS, machine architecture, and Python version at
runtime; runner labels alone are not accepted as platform evidence. Both jobs
have a 30-minute timeout, read-only repository permissions, and no secrets.

[The executed matrix and raw receipts](../validation/installation-2026-10-08/README.md)
record historical evidence from the 2026-10-08 run and independent Linux
runtime environments. The active first-release scope is DanioDecima and CZ
CELLxGENE Census; MPRA-Gosai is out of scope. Current native workflow checks
base installation, public runtime dependency health, and imports of
`cellxgene_census.open_soma` and `grelu.lightning.LightningModel`. The separate
`runtime-import.json` receipt records package versions and import origins;
these imports do not query Census or load weights. Native Danio checkpoint
loading and inference remain pending. A base install does not verify
Danio checkpoint access or Census network access.

| Historical environment (2026-10-08) | Evidence recorded then |
| --- | --- |
| Native Ubuntu 24.04 x86-64, Python 3.12.15 | Base wheel/MCP smoke; MPRA-Gosai CPU inference |
| Native macOS 15 arm64, Python 3.11.9 | Base wheel/MCP smoke; MPRA-Gosai CPU inference |
| Independent Linux x86-64, Python 3.12.12 | Runtime installation; MPRA-Gosai CPU inference |
| Independent Linux x86-64, Python 3.11.13 | Runtime installation; DanioDecima CPU inference, 304 heads |

GitHub documents standard macOS arm64 runners for private repositories. These
jobs use `macos-15` and `ubuntu-24.04`, not larger runners. For a private repo,
standard macOS usage draws on included Actions minutes and is charged at the
macOS standard rate after those minutes; GitHub currently lists $0.062/minute.
Ubuntu standard usage is currently $0.006/minute. Thus a full 30-minute run
of both lanes costs at most $2.04 at current rates before included minutes
($1.86 macOS and $0.18 Ubuntu). Rates can change; see GitHub's
[hosted runner reference](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)
and [runner pricing](https://docs.github.com/en/billing/reference/actions-runner-pricing).

This estimate applies to a private repository. The repository was public when this note was
added on 2026-12-10, so the estimate does not describe the current billing of these jobs.

The optional post-beta container uses a private Linux x86-64 CPU build. Its [OCI build and Apptainer acceptance procedure](../../containers/base/README.md) covers installation and offline CLI checks.

## Historical runtime evidence

The historical checks apply only to the combinations and dependency snapshots listed here.
gReLU is pinned to 1.1.0 and PyTorch to 2.6.0 (the `+cpu` build on Linux).
DanioDecima uses public source commit
`4fdf4eee7a86eab14abe040b6e6263fe906af76e` and the separately staged epoch-5
304-head checkpoint. Exact transitive versions are preserved in
[dated constraints](../../requirements/validation/2026-10-08/). These are
version snapshots, not cryptographic wheel locks. Use the matching platform
and Python version; do not mix the Mac and Linux snapshots.

These historical software smokes do not qualify Borzoi, CATlas, human Decima,
other model versions, CUDA, or MPS inference. MPRA-Gosai remains outside the
active release scope. A successful Linux DanioDecima report applies only to its
recorded staged weights and dependency versions; it does not satisfy the pending
native Danio checkpoint/inference check.

## Reproduce on an Apple Silicon Mac

Use native arm64 Python 3.11. The `uname` and Python checks below fail if the
terminal is running under Rosetta or a non-macOS host.

```bash
test "$(uname -s)" = Darwin
test "$(uname -m)" = arm64
python3.11 -c 'import platform, sys; assert platform.machine() == "arm64"; assert sys.version_info[:2] == (3, 11); print(platform.platform(), sys.version)'
python3.11 -m venv .venv-install-validation
source .venv-install-validation/bin/activate
python -m pip install --upgrade pip build
mkdir -p /large/scratch/agenticcre-macos/dist /large/scratch/agenticcre-macos/artifacts
python -m build --wheel --outdir /large/scratch/agenticcre-macos/dist
python scripts/check_clean_install.py /large/scratch/agenticcre-macos/dist/agenticcre-*.whl \
  --work-dir /large/scratch/agenticcre-macos \
  --torch-source pypi \
  --artifact-dir /large/scratch/agenticcre-macos/artifacts
```

## Evidence levels and limits

The validation report schema defines independent evidence scopes and their requirements: [installation validation schema](installation-validation.schema.json). The clean-install segment reports `base_installation`; each optional model lane reports `pretrained_inference` only after its full check passes. Neither result on its own establishes a separate `runtime_import` or `synthetic_inference` scope.

A successful fresh-venv install verifies the base distribution and the smoke
behavior listed above on the two runner images. Importing the optional gReLU
runtime is a separate runtime-availability check. A synthetic-model inference and a pretrained-checkpoint inference are separate
checks; the base installation lane does not acquire checkpoints or make either
claim. The
PyTorch smoke records whether MPS is available on a host, but that field alone
does not establish MPS inference support. Inference checks should explicitly
select CPU unless a separate check selects and exercises MPS.

## Optional pretrained DanioDecima CPU inference

The corrected checkpoint is published at [Zenodo version 23699899](https://zenodo.org/records/23699899).
The manifest pins its MD5. Download and verify it with `agenticcre fetch-data -a
daniodecima_checkpoint` and `agenticcre fetch-data --check -a daniodecima_checkpoint`.
Verify the source and actual task metadata before inference. The historical
staged receipt does not establish current public acquisition or completion of the
[installed optimization pilot](danio-optimization-pilot.md).

The opt-in `pretrained_inference` check is a separate evidence scope from the
base install and runtime import checks. It requires an isolated environment
with the AgenticCRE package installed, the custom DanioDecima dependencies,
the pinned public source checkout at commit
`4fdf4eee7a86eab14abe040b6e6263fe906af76e`, and the staged epoch-5 checkpoint
plus its independently verified SHA256. The public file is
[`DanioDecima-Human_Decima_rep0.ckpt`](https://zenodo.org/records/23699899/files/DanioDecima-Human_Decima_rep0.ckpt?download=1).
The test consumes the staged file and a caller-supplied SHA256; acquisition remains
a separate evidence step. It uses CPU, 4 threads by default, and a 524,288-base deterministic
synthetic A/C/G/T context. It does not fetch a genome or assert biological
accuracy. The large model can use substantial RAM and CPU time; run it only in
a provisioned environment.

From the installed runtime environment, pass the source root that contains
`lightning.py`, the local checkpoint path, and its independently verified
lowercase SHA256:

```bash
python -I scripts/check_daniodecima_inference.py \
  --checkpoint "$DECIMA_EPOCH5_CHECKPOINT" \
  --checkpoint-sha256 "$DECIMA_EPOCH5_SHA256" \
  --source-dir "$DECIMA_SOURCE_ROOT/daniodecima-main/src/decima" \
  --source-commit 4fdf4eee7a86eab14abe040b6e6263fe906af76e \
  --expected-heads 304 \
  --threads 4 \
  --output /large/scratch/agenticcre-inference/daniodecima-report.json
```

A pass means the script verified the supplied checkpoint digest and selected
that exact file through the production checkpoint selector, loaded it through
the production wrapper, and obtained finite 304-task vectors that repeat
within tolerance and change when the synthetic input changes. The report
records the source and weight hashes, package/environment provenance, input
hash, predictions, call count, and `scientific_validation: not_assessed`.
That evidence supports only the `pretrained_inference` software smoke for the
reported CPU environment. It does not establish runtime portability across
platforms or genome retrieval, biological correctness, or an MPS inference
route. The executed Linux report is linked in the recorded validation evidence.

## Retired model validation

MPRA-Gosai inference and its weight acquisition are removed from the active
release workflow and this reproduction guide. The [October 8 procedure](https://github.com/royerlab/agenticCRE/blob/1a7d387f523e5790d2503e525230744be856472f/docs/reference/installation-validation.md#native-cpu-mpra-gosai-inference)
and dated raw receipts remain available as historical evidence only.
