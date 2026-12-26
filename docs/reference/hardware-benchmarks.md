# Hardware benchmarks

Use the table to choose a machine for installation, local design, or a capped
live demo. A machine that installs successfully has not necessarily run a
model. Each receipt separates three tiers:

1. **Install and smoke test.** A clean wheel and virtual environment with
   `agenticcre[ledidi]`, `pip check`, and MCP smoke checks. This measures
   installation time and virtual-environment size, not model speed.
2. **DanioDecima micro-benchmark.** A fixed-input, deterministic workload with
   no LLM calls ($0 in API costs). It times checkpoint load, prediction, Ledidi,
   and ISM on CUDA. Iteration and round estimates are extrapolations from
   these measurements, not timings of full design runs.
3. **Live demo.** A 200 bp zebrafish notochord design at 24 hpf, with
   `AGENTICCRE_MAX_OPT_ITERS=20` and `AGENTICCRE_MAX_OPT_INITS=1`. This uses a
   live LLM and may incur API charges. The table shows wall time, recorded LLM
   cost, and status; a killed run can lack a final cost record.

Compare runs with the same data mode and checkpoint. A dash means not run or
not recorded; it does not mean zero. The CPU rows do not give measured CPU
ISM timings. A sleep badge means the reported wall time may include time
spent asleep.

## What matters when choosing hardware

- **Apple Silicon runs on CPU.** The current AgenticCRE benchmark does not
  use PyTorch MPS (`mps_used: false`). Compare the CPU allocation and RAM
  available to the job, and check observed swap and paging alongside speed.
  Unified memory does not count as CUDA VRAM.
- **Optimizer defaults differ.** `--optimizer auto` selects Ledidi on
  CPU-only machines and ISM on CUDA/SLURM GPU hosts. Compare the same
  optimizer when comparing speed.
- **Plan disk space for the venv and data separately.** Allow roughly
  2–6 GB for the `agenticcre[ledidi]` venv and another 3.5 GB or more for
  the public DanioDecima checkpoint and staged GRCz11 genome. These are
  planning estimates, not measured install footprints. The pinned checkpoint
  download is about 2 GB on its own; caches and temporary build files use
  additional space. See [desktop installation](desktop-install.md) for the
  checkpoint and [external data setup](external-data-setup.md) for genome
  and cache configuration.

## Measured hardware comparison

<!-- BEGIN GENERATED HARDWARE TABLE -->

Pending measurements. HPC rows are being collected. To contribute a Mac row,
run the Apple Silicon command below and share its `env_benchmark_receipt.json`.

<!-- END GENERATED HARDWARE TABLE -->

## Reproduce the benchmark

Run these commands from the repository root with Python 3.10 or later.
Tiers 1–2 do not require an LLM credential. For Tier 3, configure a live LLM
credential before running it. Use a separate output directory for each run.

### Apple Silicon Mac (M1, M2, M3, M4, or M5)

Start with Tiers 1–2. Use your actual machine in the label; use `mac_pro` or
`mac_max` for Pro or Max chips. The runner automatically uses `caffeinate -i`
on macOS to prevent idle sleep while it runs.

```bash
python3 scripts/env_benchmark/run_env_benchmark.py \
  --label "MacBook (Apple Silicon)" --environment-class mac_apple_silicon \
  --data-mode public --optimizer auto --tiers 1,2 \
  --out results/env_benchmark/mac
```

To include the optional live demo:

```bash
python3 scripts/env_benchmark/run_env_benchmark.py \
  --label "MacBook (Apple Silicon), live demo" --environment-class mac_apple_silicon \
  --data-mode public --optimizer auto --tiers 1,2,3 \
  --out results/env_benchmark/mac-live
```

### Linux CPU or GPU workstation

For a CPU workstation:

```bash
python3 scripts/env_benchmark/run_env_benchmark.py \
  --label "Linux CPU workstation" --environment-class linux_cpu \
  --data-mode public --optimizer auto --tiers 1,2 \
  --out results/env_benchmark/linux-cpu
```

For a CUDA workstation with an accessible GPU:

```bash
python3 scripts/env_benchmark/run_env_benchmark.py \
  --label "Linux CUDA workstation" --environment-class gpu_workstation \
  --data-mode public --optimizer auto --tiers 1,2 \
  --out results/env_benchmark/linux-cuda
```

Use `--tiers 1,2,3` and a new output directory to include the live demo.

### CZ Biohub HPC (SLURM matrix)

On the cluster, submit the CPU and GPU matrix:

```bash
bash scripts/env_benchmark/submit_hpc_matrix.sh
```

Once the jobs finish, use the matrix output directory as another input to
the table builder. Keep the hardware class and the `bound_hpc` data mode in
the receipt so these runs can be distinguished from portable `public` runs.

### Regenerate the table

Pass one or more receipt files or directories. Directories are searched
recursively. Include `--strict` to reject invalid receipts before writing
any report. Edit the report by regenerating the marked block, not by typing
results into it.

```bash
python3 scripts/env_benchmark/build_hardware_table.py \
  results/env_benchmark --strict \
  --update-doc docs/reference/hardware-benchmarks.md \
  --csv-out results/env_benchmark/hardware-summary.csv \
  --json-out results/env_benchmark/hardware-index.json
```

Add `--markdown-out` followed by a path for a standalone Markdown report.
