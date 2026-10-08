# Clean installation validation matrix

The clean-install checks build a wheel on the target runner, then install it
and its declared base dependencies into a fresh virtual environment. The
smoke checks package resources, the installed CLI, MCP registration, a
resource-free Pareto call, and actionable missing-optional-runtime errors.
The workflow asserts the OS, machine architecture, and Python version at
runtime; runner labels alone are not accepted as platform evidence. Both jobs
have a 30-minute timeout, read-only repository permissions, and no secrets.

| Platform | Python | Base installation | Runtime import | Synthetic inference | Pretrained inference |
| --- | --- | --- | --- | --- | --- |
| Linux x86-64 (`ubuntu-24.04`) | 3.12 | Passed in run 37828208922 | Passed in run 37828208922 | Not run | Initial pretrained attempt failed because the auxiliary Enformer file was not staged; rerun pending |
| macOS arm64 (`macos-15`, Apple Silicon) | 3.11 | Passed in run 37828208922 | Passed in run 37828208922 | Not run | Initial pretrained attempt failed because the auxiliary Enformer file was not staged; rerun pending |

GitHub documents standard macOS arm64 runners for private repositories. These
jobs use `macos-15` and `ubuntu-24.04`, not larger runners. For a private repo,
standard macOS usage draws on included Actions minutes and is charged at the
macOS standard rate after those minutes; GitHub currently lists $0.062/minute.
Ubuntu standard usage is currently $0.006/minute. Thus a full 30-minute run
of both lanes costs at most $2.04 at current rates before included minutes
($1.86 macOS and $0.18 Ubuntu). Rates can change; see GitHub's
[hosted runner reference](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)
and [runner pricing](https://docs.github.com/en/billing/reference/actions-runner-pricing).

## Qualified runtime matrix

The supported claims are scoped to the exact runtime and hardware that completed
a report. These are the planned CPU qualification lanes; a row becomes validated
only after its artifact is reviewed and recorded:

| Platform and Python | Runtime and model | Device | Evidence status |
| --- | --- | --- | --- |
| macOS 15 arm64 (Apple Silicon), Python 3.11 | gReLU 1.1.0, MPRA-Gosai, PyTorch 2.6.0 | CPU | Initial run failed at auxiliary Enformer lookup; pinned auxiliary staging added, rerun pending |
| Ubuntu 24.04 x86-64, Python 3.12 | gReLU 1.1.0, MPRA-Gosai, PyTorch 2.6.0+cpu | CPU | Initial run failed at auxiliary Enformer lookup; pinned auxiliary staging added, rerun pending |
| Linux x86-64, Python 3.11 | DanioDecima public source commit `4fdf4eee7a86eab14abe040b6e6263fe906af76e`, staged epoch-5 304-head checkpoint | CPU | Separate staged-checkpoint report pending |

These software smokes do not qualify Borzoi, CATlas, human Decima, other model
versions, CUDA, or MPS inference. The Mac runner reports MPS availability, but
MPRA-Gosai inference explicitly selects CPU. A successful Linux DanioDecima
report applies only to its recorded staged weights and dependency versions.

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

The opt-in `pretrained_inference` check is a separate evidence scope from the
base install and runtime import checks. It requires an isolated environment
with the AgenticCRE package installed, the custom DanioDecima dependencies,
the pinned public source checkout at commit
`4fdf4eee7a86eab14abe040b6e6263fe906af76e`, and the staged epoch-5 checkpoint
plus its independently verified SHA256. No public checkpoint URL is recorded
here, so the test consumes an already staged file whose digest is supplied by
the caller. It uses CPU, 4 threads by default, and a 524,288-base deterministic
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

## Native CPU MPRA-Gosai inference

Both native jobs run an opt-in pretrained software smoke after the base wheel
acceptance step. Each retains that step's fresh virtual environment,
installs the locally built `agenticcre[grelu]` wheel with dependencies resolved
only from PyPI, and records both `pip check` and the full resolved package
freeze. The small
[bootstrap constraints](../../requirements/validation/grelu-bootstrap.txt)
pin PyTorch 2.6.0, gReLU 1.1.0, and enformer-pytorch 0.8.12 for this run;
the freeze records the rest of the resolver output and is the actual runtime
provenance.

The workflow downloads the MPRA-Gosai `model.ckpt` from the immutable
[Hugging Face revision](https://huggingface.co/Genentech/human-mpra-gosai-2024-model/resolve/8c44633863ab457833767dfca08d5db330bf22cc/model.ckpt)
into a private runner cache outside the uploaded evidence directory. Its
[provenance record](../../configs/validation/grelu-mpra-gosai.json) pins that
revision and SHA256. gReLU's public `EnformerPretrainedModel` constructor also
loads `human_state_dict.h5` before restoring the MPRA-Gosai checkpoint. This
separate 985 MB file must therefore be staged for offline loading with gReLU
1.1.0, even though the final predictions use the fine-tuned MPRA checkpoint. The provenance
record pins its repository revision and LFS SHA256 as well. The workflow checks
that the runner has sufficient free space, downloads and verifies both files
into private runner caches outside the uploaded evidence directory, and passes
the auxiliary file explicitly to the checker. The checker binds both exact
files in a new private Hugging Face cache before enabling offline model access,
then runs in an isolated child interpreter with the installed production
gReLU wrapper. It uses CPU and two threads, checks both digests, repeatability,
finite values, input sensitivity, and the AgenticCRE prediction summary, and
saves a JSON report containing the weight hashes. The workflow uploads logs,
the report, and the full dependency freeze; it does not upload model weights,
model caches, or the retained environment.

This is a software smoke for one model on two native platforms. It does not
assess scientific correctness or biological performance, and the Mac's
available MPS backend is not used by this CPU inference. The model download
and forward pass are bounded by step and job timeouts. Until the workflow
produces successful reports, each platform's `pretrained_inference` scope
remains unrun.
