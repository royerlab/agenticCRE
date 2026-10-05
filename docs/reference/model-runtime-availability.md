# Model runtime and discovery data availability

The base installation supports AgenticCRE's non-model tools and declares some model
runtimes, but it does not include the optional gReLU model-zoo package. Installing a
runtime is separate from acquiring model weights, genome context, and discovery
data. An import check does not establish successful checkpoint loading or inference.

## Public gReLU model-zoo implementation

Use a separate Python environment, then install the optional runtime:

```bash
python3.10 -m venv .venv-grelu
source .venv-grelu/bin/activate
python -m pip install --upgrade pip
python -m pip install '.[grelu]'   # from an AgenticCRE checkout
python -c 'import grelu.resources; assert callable(grelu.resources.load_model)'
```

For an already published AgenticCRE release carrying this extra, replace
`'.[grelu]'` with `'agenticcre[grelu]'`. The extra pins public
[gReLU 1.1.0](https://pypi.org/project/grelu/1.1.0/) and leaves transitive dependency
selection to pip. This is a versioned entry point, **not a complete environment
lock**. Install the appropriate PyTorch CPU/CUDA build for your hardware before
resolving the extra if you need to constrain that selection.

The optional runtime serves Borzoi, human ATAC-CATlas, and human MPRA-Gosai wrappers.
The human Decima loader uses a separate implementation; see
`scripts/envs/create_grelu_decima_hf.sh`. These packages do not supply the custom
zebrafish DanioDecima implementation.

The base Linux/Python 3.10 wheel acceptance check verifies isolated installation of
the declared base dependencies, MCP registration, one resource-free analysis call,
and actionable errors when optional runtimes are absent. Runtime availability unit
tests exercise these guards with mocks. Neither check installs the optional gReLU
extra or validates its full native environment, public checkpoint loading, or model
inference. Those remain unverified.
On 2026-10-01, pip 26.2.1 resolved `grelu==1.1.0` to 151 packages and
`.[grelu]` to 207 packages on Linux x86-64/Python 3.10. The proposed environment
selected NumPy 2.2.6, PyTorch 2.14.1, and PyTorch Lightning 2.6.6. Those are
resolver results, not a tested compatibility lock. Installing the actual gReLU
wheel alone with `--no-deps` in a clean venv predictably failed its import at
missing `huggingface_hub`; no clean native-runtime import or inference success
is claimed.

CPU is an inference device option; large Borzoi windows can be impractically slow
or memory intensive. CUDA use depends on a compatible PyTorch build, driver, and
GPU memory. macOS, Windows, and MPS have not been qualified by these probes.

## Custom zebrafish DanioDecima implementation

The loader requires the compatible source-root `lightning.py` that exports
`LightningModel`, configured through `DECIMA_SRC_DIR` (or `decima_src` in the path
configuration). Neither `pytorch-lightning`, the similarly named `lightning`
package, nor the public human `decima` package is a substitute. The loader now
checks this implementation **before reading the checkpoint** and reports missing
sources, dependency import failures, and cached module collisions explicitly.

There is no verified public versioned source distribution configured for this
implementation. Maintainers must release one with its dependency environment and
an actual clean-install checkpoint smoke before the public zebrafish runtime can
be called reproducible. No private source is bundled by this repair. Checkpoint
identity/mismatch work is separate (issue #347).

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
empty cache and no laboratory storage. Issues #345 and #349 remain open until
those release steps and the corresponding clean runtime/workflow checks pass.
