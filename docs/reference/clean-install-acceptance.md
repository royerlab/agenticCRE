# Clean Linux wheel acceptance check

Run this opt-in check on Linux with Python 3.10, sufficient disk space for the CPU PyTorch wheel and full base dependency set, and access to the public Python package indexes. It creates a fresh virtual environment without system site packages under the chosen scratch directory. No existing environment or developer cache supplies installed packages.

```bash
python -m pip install build
python -m build --wheel --outdir /large/scratch/dist
python scripts/check_clean_install.py /large/scratch/dist/agenticcre-*.whl \
    --work-dir /large/scratch
```

The script pins `torch==2.6.0+cpu` from the official PyTorch CPU index, upgrades pip in the new environment, and installs the wheel with its declared base dependencies from PyPI. It then runs `pip check`, the installed `agenticcre --help` and `fetch-data --list` commands, starts the six installed `agenticcre.mcp.server_runner` entrypoints over stdio, initializes each protocol session, and checks that their `tools/list` registrations total 68 (the per-server counts that the script expects). It then calls one resource-free analysis Pareto tool over the protocol and inspects its ranked result, and verifies actionable errors for absent optional gReLU and custom DanioDecima runtimes. The inventory is a registration check; the Pareto call is the only scientific tool behavior exercised by this smoke check. The smoke process runs from an empty `/tmp` directory with Python isolated mode; its package and bundled resource paths must resolve inside the new environment. A JSON summary records the wheel hash, invoking driver, actual installed-venv interpreter, installed package versions, and MCP results. The installed smoke records the runtime Python version, executable, `sys.prefix`, `sys.base_prefix`, and `include-system-site-packages` value from the venv configuration; these can differ from the driver when the host loader environment selects another Python shared library. Logs and the summary remain under a unique artifacts directory in `--work-dir`, or under `--artifact-dir` when supplied. The scratch tree and venv are removed on success unless `--keep` is used. Failed scratch trees and artifacts remain for diagnosis.

This check uses no model weights, reference genomes, private HPC model/data paths, GPU, SLURM, or paid LLM credentials. The base Python interpreter can come from a site-managed installation; its path is recorded in the summary, so this is evidence for isolated package dependencies rather than an independent operating-system image. It does not validate model inference, the custom DanioDecima implementation, or publication claims. It covers a base wheel on one Linux/Python combination; the older distribution-resource tests independently check wheel and sdist assets.
