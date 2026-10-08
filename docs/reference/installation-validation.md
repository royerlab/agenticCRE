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
| Linux x86-64 (`ubuntu-24.04`) | 3.12 | Not run by this workflow until its PR job completes | Not run | Not run | Not run |
| macOS arm64 (`macos-15`, Apple M1) | 3.11 | Not run by this workflow until its PR job completes | Not run | Not run | Not run |

GitHub documents standard macOS arm64 runners for private repositories. These
jobs use `macos-15` and `ubuntu-24.04`, not larger runners. For a private repo,
standard macOS usage draws on included Actions minutes and is charged at the
macOS standard rate after those minutes; GitHub currently lists $0.062/minute.
Ubuntu standard usage is currently $0.006/minute. Thus a full 30-minute run
of both lanes costs at most $2.04 at current rates before included minutes
($1.86 macOS and $0.18 Ubuntu). Rates can change; see GitHub's
[hosted runner reference](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)
and [runner pricing](https://docs.github.com/en/billing/reference/actions-runner-pricing).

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

The validation report schema defines independent evidence scopes and their requirements: [installation validation schema](installation-validation.schema.json). This workflow only reports `base_installation`; a passing install cannot upgrade `runtime_import`, `synthetic_inference`, or `pretrained_inference` status.

A successful fresh-venv install verifies the base distribution and the smoke
behavior listed above on the two runner images. Importing the optional gReLU
runtime is a separate runtime-availability check. A synthetic-model inference and a pretrained-checkpoint inference are separate
checks; the base installation lane does not acquire checkpoints or make either
claim. The
PyTorch smoke records whether MPS is available on a host, but that field alone
does not establish MPS inference support. Inference checks should explicitly
select CPU unless a separate check selects and exercises MPS.
