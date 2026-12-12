# Model runtime and discovery data availability

The base installation supports AgenticCRE's non-model tools and declares some model
runtimes, but it does not include the optional gReLU model-zoo package. Installing a
runtime is separate from acquiring model weights, genome context, and discovery
data. An import check does not establish successful checkpoint loading or inference.

## Public gReLU model-zoo implementation

Use a separate Python environment, then install the optional runtime:

```bash
python3.11 -m venv .venv-grelu
source .venv-grelu/bin/activate
python -m pip install --upgrade pip
# Install the CPU/CUDA PyTorch build appropriate for your platform first.
python -m pip install -c requirements/validation/grelu-bootstrap.txt '.[grelu]'
python -m agenticcre.model_runtime --runtime grelu
```

For an already published AgenticCRE release carrying this extra, replace
`'.[grelu]'` with `'agenticcre[grelu]'`. The extra pins public
[gReLU 1.1.0](https://pypi.org/project/grelu/1.1.0/) and leaves transitive dependency
selection to pip. This is a versioned entry point, **not a complete environment
lock**. Install the appropriate PyTorch CPU/CUDA build for your hardware before
resolving the extra if you need to constrain that selection.

The optional runtime serves Borzoi, human ATAC-CATlas, and human MPRA-Gosai wrappers. Model support here does not define first-release validation scope.
The human Decima loader uses a separate implementation; see
`scripts/envs/create_grelu_decima_hf.sh`. These packages do not supply the custom
zebrafish DanioDecima implementation.

## Executed installation and inference checks

The [installation validation procedure](installation-validation.md) builds a wheel,
installs it in a fresh environment, checks dependencies and installed package
origins, enumerates all six MCP servers, and makes a real analysis call through
MCP stdio. Native Apple Silicon/macOS Python 3.11 and Ubuntu Python 3.12 base
installations passed on 2026-10-08, alongside an independent Linux Python 3.11
installation. These are native environments; a Linux host was not presented as
an emulated Mac. The [executed evidence matrix](../validation/installation-2026-10-08/README.md)
records the historical checks separately. MPRA-Gosai CPU inference was tested
on those dates, but MPRA-Gosai is out of scope for the active first-release
validation and is not run by the current native workflow.

For the optional runtime, use the validation constraints and per-environment
resolved dependencies linked from that procedure. The exercised bootstrap pins
gReLU 1.1.0, PyTorch 2.6.0, and enformer-pytorch 0.8.12. Install the desired PyTorch
build first, then resolve the extra against PyPI with those constraints. A
PyTorch-only index can contain stale copies of other packages; mixing it into the
optional-extra resolution changed dependency selection in our tests.

The first-release validation scope is DanioDecima plus CZ CELLxGENE Census
human/mouse access. Census does not supply the zebrafish discovery inputs below.
Census access checks do not acquire model weights. A
historical clean Linux CPU DanioDecima run loaded a separately staged checkpoint
and produced 304 finite predictions, stable repeats, and changed outputs for a
synthetic input change. The native Danio checkpoint/inference test is pending;
base installation checks do not establish Danio checkpoint loading, inference,
or Census network access. The historical staged-checkpoint run does not verify
the current public checkpoint route.

CPU is an inference device option; large Borzoi windows can be slow or memory
intensive. CUDA needs a compatible PyTorch build, driver, and GPU memory. Windows,
CUDA, MPS inference, and untested model/platform combinations are not qualified by
these checks. A successful native Mac CPU test does not establish MPS support.

## Custom zebrafish DanioDecima implementation

The loader requires the compatible source-root `lightning.py` that exports
`LightningModel`, configured through `DECIMA_SRC_DIR` (or `decima_src` in the path
configuration). Neither `pytorch-lightning`, the similarly named `lightning`
package, nor the public human `decima` package is a substitute. The loader now
checks this implementation **before reading the checkpoint** and reports missing
sources, dependency import failures, and cached module collisions explicitly.

### Pinned public source and import-only check

The public [DanioDecima repository](https://github.com/czbiohub-sf/DanioDecima)
contains the custom implementation. On 2026-10-05, an anonymous sparse checkout of
commit `4fdf4eee7a86eab14abe040b6e6263fe906af76e` was fetched and imported successfully
with AgenticCRE in the existing Linux/Python 3.10 laboratory environment. The
source directory is **`daniodecima-main/src/decima`**, not the repository root or
`src/`. This establishes a public immutable source route and an import result;
it does not establish a clean dependency installation or checkpoint compatibility.

Fetch that exact source into a new directory:

```bash
git init DanioDecima
git -C DanioDecima remote add origin https://github.com/czbiohub-sf/DanioDecima.git
git -C DanioDecima sparse-checkout init --cone
git -C DanioDecima sparse-checkout set daniodecima-main
git -C DanioDecima fetch --depth=1 --filter=blob:none origin 4fdf4eee7a86eab14abe040b6e6263fe906af76e
git -C DanioDecima checkout --detach FETCH_HEAD
export DECIMA_SRC_DIR="$(pwd)/DanioDecima/daniodecima-main/src/decima"
HF_HUB_OFFLINE=1 WANDB_MODE=offline python -m agenticcre.model_runtime --runtime daniodecima
```

Run the last command in the intended runtime environment with AgenticCRE installed.
It also accepts `--source-dir /path/to/daniodecima-main/src/decima`; this diagnostic
uses that argument or `DECIMA_SRC_DIR`, not the repository path configuration.
It prints JSON with import status, actual module paths, installed dependency
versions, and the explicit limits `checkpoint_loaded: false` and
`inference_tested: false`. A failed import returns exit code 1 with its cause.
No model is constructed and no checkpoint is opened by this diagnostic. Dependency
imports still execute Python code, so use a source checkout you trust.

Instead of the `git` block above, `agenticcre fetch-data -a daniodecima_source`
stages the same pinned source in the local cache, where `decima_src` resolves it
without `DECIMA_SRC_DIR`. That command takes no `--source-dir`; pass the staged
directory to `python -m agenticcre.model_runtime --source-dir` if you want the
diagnostic to probe it.

The successful existing-environment probe used gReLU 1.1.0, PyTorch 2.6.0,
NumPy 1.26.4, PyTorch Lightning 2.5.0.post0, and torchmetrics 1.6.2. Both gReLU's
model-zoo API and the public DanioDecima class imported. These five versions are
observed provenance, **not a complete tested environment lock**. The upstream
[environment export](https://github.com/czbiohub-sf/DanioDecima/blob/4fdf4eee7a86eab14abe040b6e6263fe906af76e/environment.yml)
includes a laboratory-specific `prefix` and platform-specific packages; it has
not been qualified here as a portable clean installation. The upstream
[package metadata](https://github.com/czbiohub-sf/DanioDecima/blob/4fdf4eee7a86eab14abe040b6e6263fe906af76e/daniodecima-main/setup.cfg)
uses the distribution name `decima` and broad dependency floors. Installing the
human `decima` distribution by name is still not a substitute for this source.
Consult the upstream
[license](https://github.com/czbiohub-sf/DanioDecima/blob/4fdf4eee7a86eab14abe040b6e6263fe906af76e/LICENSE.md)
and [fork notes](https://github.com/czbiohub-sf/DanioDecima/blob/4fdf4eee7a86eab14abe040b6e6263fe906af76e/daniodecima-main/FORK_NOTES.md)
for its stated Genentech Non-Commercial Software License v1.0 terms. AgenticCRE
does not bundle this source or change its license.

The implementation imports `lightning`, `decima_model`, and `loss` by bare module
name. The loader rejects a cached module from a different source before importing
the configured implementation, rather than silently reusing it or evicting another
runtime's modules. Run different implementations in separate processes. Import
initialization failures, including native ABI `ValueError` and dependency
`RuntimeError` failures, retain their original cause in the actionable error
before checkpoint access.

The October 5 import-only probe did not load a checkpoint. The October 8 clean
Linux acceptance test additionally loaded the separately staged, SHA256-verified
best-validation checkpoint with this pinned source and exercised three production
predictions. Public checkpoint acquisition remains outside that staged test;
the corrected checkpoint is now published at [Zenodo version 23699899](https://zenodo.org/records/23699899)
and pinned in the manifest. Current acquisition and installed design acceptance
remain separate from that historical test.

The small, already committed temporal task mapping is bundled in both wheels and
source distributions, so stage validation no longer requires a source checkout.
This fixes metadata availability only; it does not certify that this mapping
matches an arbitrary staged checkpoint.

## Discovery data publication blockers

Before planning a discovery analysis, run:

```bash
agenticcre fetch-data --list --tier 1
agenticcre fetch-data --dry-run -a zebrahub_rna_master
```

Missing artifacts whose source is a placeholder now report `unavailable-source`,
rather than `needs-download`. Actual downloads stop before network access with the
artifact's local override and publication blocker. Local staged files still report
`satisfied-env`, `cached`, or `legacy-hpc`; those labels establish path presence,
not scientific schema or checksum compatibility. A configured public source also
does not prove remote reachability.

Eight zebrafish artifacts still have no published manifest source:

- `zebrahub_rna_master`, `zebrahub_rna_for_decima`
- `zebrahub_multiome`, `zebrahub_atac_h5ad`, `zebrahub_atac_peaks_bed`
- `peak_metadata_cache_v3`
- `promoter_embeddings`, `enhancer_embeddings`

A public minimum discovery-to-design workflow cannot yet be promised. Its required
subset depends on the selected RNA, ATAC, and embedding analyses. Maintainers must
choose that supported workflow and publish its required artifacts with immutable
source identifiers, checksums, licenses, and schema versions; then run it with an
empty cache and no laboratory storage. The runtime installation criteria in #345 are covered by the executed matrix.
Issue #349 still tracks data publication and the corresponding clean discovery
workflow; runtime installation alone does not satisfy that release gate.
