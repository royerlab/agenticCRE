# HPC installation and Ledidi validation, December 2, 2026

We tested AgenticCRE 0.1.0 from commit `23e2d0397d09b012d0db08ca943bb46d6a200d3f` on Rocky Linux 8.10, x86-64, glibc 2.28. Separate build and runtime environments installed wheels outside the checkout. The [machine-readable receipt](receipt.json) records the checks, tool counts, Slurm jobs, package versions and artifact hashes.

| Check | What ran |
|---|---|
| Fresh base, Python 3.10.20 | Installed the local wheel and its declared dependencies with the documented CPU PyTorch pin. `pip check`, CLI version and help, and `fetch-data --list` passed. All six servers answered MCP initialization and tool listing over stdio, returning 68 registrations. The analysis server answered a numeric Pareto-ranking request. Optional runtimes reported their absence. [Installed versions](base-cpu-py310.txt) |
| Optimizer, Python 3.11.3 on CPU | Installed the wheel with gReLU 1.1.0, Ledidi 2.2.0 and PyTorch 2.6.0+cpu. Called `ledidi_edit` and the two-start `ledidi_optimize` on the installed optimization MCP server. The test supplied a small differentiable scorer in place of the scientific model. Each start called the public Ledidi fitting routine and changed the toy score from 0 to 1. The monitored ISM entry points had zero calls. [Installed versions](ledidi-cpu-py311.txt) |
| Installed CLI and authentication | An offline CLI check started with the optimizer environment set to ISM and observed Ledidi at the agent entry point when explicitly requested. A separate authenticated CLI invocation, with `--optimizer ledidi` and one turn, returned the requested `READY` response and exited 0. It requested no tools or sequences. |
| Authenticated CLI through Ledidi on CPU | With a fixed diagnostic prompt, one tool available and a numerical scorer, the installed CLI called the installed optimizer over MCP stdio. Claude Sonnet 4.6 used two turns and one tool call. The CLI exited 0 with status `designed`. The verifier matched both `design_result.json` and `sequence.txt` against the handler output and counted 40 rows in the loss history. The batch job exited 0. The scalar-only control reached Ledidi and the same CLI validator rejected its incomplete response. |
| CUDA library, Python 3.11.13 | A third fresh environment installed the base wheel, Ledidi 2.2.0 and PyTorch 2.6.0+cu124. The single-GPU job saw one RTX A6000. A CUDA tensor check passed and direct Ledidi improved a numerical score from 0 to 1 in 17 iterations. [Library-test environment](ledidi-cuda-library-py311.txt) |
| Installed GPU optimizer MCP | A fourth fresh environment installed the wheel, gReLU, CUDA PyTorch and Ledidi. On one RTX A6000 the installed `ledidi_optimize` made two real Ledidi fits on `cuda:0`, each for 40 iterations. The toy score improved from 0 to 1 on both starts. Neither monitored ISM entry point ran. Initializing the cold MCP server exceeded the diagnostic client’s 90-second deadline on the first attempt. The same installation passed on retry with a 240-second deadline. [Installed GPU versions](ledidi-cuda-mcp-py311.txt) |
| Apptainer | A local test SIF ran on a CPU node with separate read-only input and writable output mounts. A corrected GPU test SIF saw exactly one assigned RTX A6000 and passed a CUDA driver memory write/read under `--nv`. The minimal first GPU image lacked `libm.so.6`. A retry then stopped before Apptainer launched because the batch script assumed Slurm preserved its source directory. The passing run supplied the missing libraries and an explicit shared fixture path. |

## Rebuilding the environment

The README’s `make env-hpc` target expects the lab’s existing `gReLu` environment and performs an editable install. After loading the site modules, Conda found the test account’s previously provisioned environment. We left that environment untouched. To exercise a new installation, we used fresh virtual environments with system site-packages disabled. The base run used the repository’s [clean installation harness](../../../scripts/check_clean_install.py).

From a checkout of the tested revision, build the wheel with `python -m build --wheel` or `uv build --wheel`. Both independent builds have 188 members and every member has identical bytes, including installed metadata. Their ZIP timestamps and file permissions differ, so their archive hashes differ. Setting `SOURCE_DATE_EPOCH` alone aligned the timestamps. In Slurm job 39024181 we extracted the same tracked packaging inputs from two clones with consistent file modes, set a `0022` build umask and used `uv build --wheel` (uv 0.11.16). Those two builds produced byte-identical wheels. Those wheels have the same member payloads as the wheels used in the install tests. Distribute one reviewed wheel and record its hash.

For the CPU base test, run the installation harness from the pinned checkout using a fresh Python 3.10 interpreter and existing writable directories for its work and artifacts.

```sh
python scripts/check_clean_install.py dist/agenticcre-0.1.0-py3-none-any.whl \
  --torch-source pytorch-cpu --work-dir "$WORK_DIR" --artifact-dir "$ARTIFACT_DIR"
```

For the CPU optimizer environment, the wheel, PyTorch, gReLU and Ledidi were installed together. The current wheel’s `grelu` extra pins gReLU 1.1.0, whose package metadata declares Ledidi as a transitive dependency. We explicitly selected Ledidi 2.2.0 to make its version repeatable.

```sh
uv venv --python 3.11.3 .venv-ledidi
uv pip install --python .venv-ledidi/bin/python --torch-backend=cpu \
  'torch==2.6.0' dist/agenticcre-0.1.0-py3-none-any.whl \
  'grelu==1.1.0' 'ledidi==2.2.0'
uv pip check --python .venv-ledidi/bin/python
```

For the GPU optimizer, install the CUDA 12.4 build in a separate environment. We ran the optimizer in a single-GPU Slurm allocation.

```sh
uv venv --python 3.11.3 .venv-ledidi-cu124
uv pip install --python .venv-ledidi-cu124/bin/python --torch-backend=cu124 \
  'torch==2.6.0' dist/agenticcre-0.1.0-py3-none-any.whl \
  'grelu==1.1.0' 'ledidi==2.2.0'
uv pip check --python .venv-ledidi-cu124/bin/python
```

To constrain a rebuild to the recorded transitive versions, pass `--constraint docs/validation/hpc-install-2026-12-02/ledidi-cpu-py311.txt` for CPU or `--constraint docs/validation/hpc-install-2026-12-02/ledidi-cuda-mcp-py311.txt` for the full GPU environment.

The version lists record what the resolver installed. The receipt records the hash of a private archive with 38 site-specific diagnostic files, including test drivers, scheduler scripts and results. Maintainers retained it on the testing cluster. Re-running the environment installation is possible from the repository alone.

A frozen software release also needs the actual wheel hashes for the selected Python ABI, OS and CUDA build. Scientific replay adds the licensed runtime, exact checkpoint and reference files, their hashes, and independent checks of the resulting report and FASTA. The installation fixtures use synthetic inputs.

## Container recommendation

Maintain one Linux x86-64 OCI image recipe, pin the base image by digest and build it in CI. Install the reviewed AgenticCRE wheel and locked native/Python dependencies. Convert the published OCI digest to an Apptainer SIF and record both the source digest and the SIF’s SHA-256. On this HPC the `singularity` command resolves to Apptainer, and Apptainer 1.4.5 was exercised on allocated nodes. Check redistribution rights for the runtimes and data incorporated into the image. Mount separately acquired weights and references read-only, give the job separate writable cache and output directories, and provide credentials at runtime. [Third-party notices](../../../THIRD_PARTY_NOTICES.md) [Apptainer OCI support](https://apptainer.org/docs/user/1.4/docker_and_oci.html) · [Bind mounts](https://apptainer.org/docs/user/1.4/bind_paths_and_mounts.html)

We built the test SIF locally from host libraries to exercise the container runtime and CUDA driver. OCI-to-SIF conversion still needs testing. A production AgenticCRE image still needs a fresh CPU install check and an installed GPU MCP optimizer test inside that exact SIF. Start with a single Slurm allocation running Apptainer with GPU access and AgenticCRE with `--execution direct`, and pass the Slurm step’s device assignment through the clean container environment with `APPTAINERENV_CUDA_VISIBLE_DEVICES="$CUDA_VISIBLE_DEVICES"`. Automatic submission from a login node needs a container-aware runner and a separate test. The current [Slurm executor](../../../src/agenticcre/sdk/slurm_executor.py) locates its runner in a checkout, and the [batch script](../../../scripts/slurm/slurm_tool_runner.sh) attempts to activate host Conda and invokes Python on the host. [Apptainer GPU support](https://apptainer.org/docs/user/1.4/gpu.html) · [Slurm GPU assignment](https://slurm.schedmd.com/gres.html#GPU_Management)
