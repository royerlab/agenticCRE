"""Unit tests for the portable environment benchmark runner, Tier 2 microbench, and HPC submit scripts."""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
ENV_BENCH_DIR = REPO_ROOT / "scripts" / "env_benchmark"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


runner = _load_module("env_bench_runner", ENV_BENCH_DIR / "run_env_benchmark.py")
tier2 = _load_module("env_bench_tier2", ENV_BENCH_DIR / "tier2_microbench.py")


# ---------------------------------------------------------------------------
# 1. Hardware fingerprint & SLURM allocation parsing
# ---------------------------------------------------------------------------


class TestHardwareFingerprintAndSlurm:
    def test_parse_slurm_int_variants(self):
        assert runner.parse_slurm_int("8") == 8
        assert runner.parse_slurm_int("16(x1)") == 16
        assert runner.parse_slurm_int("  32 ") == 32
        assert runner.parse_slurm_int("") is None
        assert runner.parse_slurm_int("0") is None
        assert runner.parse_slurm_int("invalid") is None

    def test_parse_slurm_mem_per_node_and_per_cpu(self):
        assert runner.parse_slurm_mem_gib({"SLURM_MEM_PER_NODE": "32768"}) == 32.0
        assert runner.parse_slurm_mem_gib({"SLURM_MEM_PER_NODE": "64G"}) == 64.0
        assert runner.parse_slurm_mem_gib({"SLURM_MEM_PER_NODE": "65536M"}) == 64.0
        assert (
            runner.parse_slurm_mem_gib({"SLURM_MEM_PER_CPU": "4096"}, allocated_cpus=8)
            == 32.0
        )
        assert runner.parse_slurm_mem_gib({}) is None

    def test_parse_nvidia_smi_rows_rejects_driver_error(self):
        err_out = (
            "NVIDIA-SMI has failed because it couldn't communicate with the NVIDIA driver.\n"
        )
        assert runner.parse_nvidia_smi_rows(err_out) == []

        valid = "NVIDIA H200, 143771\nNVIDIA RTX A6000, 49140\n"
        rows = runner.parse_nvidia_smi_rows(valid)
        assert len(rows) == 2
        assert rows[0]["name"] == "NVIDIA H200"
        assert rows[0]["vram_gib"] == pytest.approx(143771 / 1024.0, abs=0.02)
        assert rows[1]["name"] == "NVIDIA RTX A6000"
        assert rows[1]["vram_gib"] == pytest.approx(49140 / 1024.0, abs=0.02)

    def test_probe_hardware_slurm_cpu_allocation(self):
        env = {
            "SLURM_JOB_ID": "123456",
            "SLURM_JOB_PARTITION": "cpu",
            "SLURM_CPUS_PER_TASK": "8",
            "SLURM_MEM_PER_NODE": "32768",
        }
        hw = runner.probe_hardware(
            env=env,
            system="Linux",
            os_platform="Linux-4.18",
            architecture="x86_64",
            python_version="3.11.3",
            logical_cpus=64,
            physical_cpus=32,
            cpu_brand="AMD EPYC 7763",
            ram_total_gib=512.0,
            gpus=[],
            slurm_available=True,
        )
        assert hw["allocated_cpus"] == 8
        assert hw["allocated_ram_gib"] == 32.0
        assert hw["ram_gib"] == 32.0
        assert hw["ram_total_gib"] == 512.0
        assert hw["device"] == "cpu"
        assert hw["mps_used"] is False
        assert hw["slurm_partition"] == "cpu"
        assert hw["slurm_job_id"] == "123456"
        assert hw["cpu_brand"] == "AMD EPYC 7763"
        assert hw["cpu_model"] == "AMD EPYC 7763"
        assert runner.infer_environment_class(hw) == "hpc_cpu_8c"

    def test_probe_hardware_macos_apple_silicon_mps_always_false(self):
        hw = runner.probe_hardware(
            env={},
            system="Darwin",
            os_platform="macOS-15.4-arm64",
            architecture="arm64",
            python_version="3.12.7",
            logical_cpus=16,
            physical_cpus=16,
            cpu_brand="Apple M5 Max",
            ram_total_gib=64.0,
            gpus=[],
            slurm_available=False,
        )
        assert hw["device"] == "cpu"
        assert hw["mps_used"] is False
        assert hw["default_optimizer"] == "ledidi"
        assert hw["allocated_cpus"] == 16
        assert hw["allocated_ram_gib"] == 64.0
        assert runner.infer_environment_class(hw) == "mac_apple_silicon"

    def test_refine_label_updates_hpc_gpu_label_from_runtime_gpu(self):
        hw = {
            "os": "Linux",
            "device": "cuda",
            "gpu_name": "NVIDIA A40",
            "gpu_vram_gib": 45.0,
            "allocated_cpus": 8,
            "allocated_ram_gib": 64.0,
        }
        refined = runner.refine_label("HPC Mid-GPU (RTX A6000 48 GB)", hw, "hpc_mid_gpu")
        assert refined == "HPC Mid-GPU (NVIDIA A40 45 GB)"
        # Arbitrary explicit custom labels are preserved verbatim.
        assert runner.refine_label("My Custom Lab Box", hw, "custom") == "My Custom Lab Box"
        # Placeholder template expansion.
        assert (
            runner.refine_label("GPU {gpu_name} ({gpu_vram_gib} GiB)", hw, "hpc_mid_gpu")
            == "GPU NVIDIA A40 (45 GiB)"
        )


# ---------------------------------------------------------------------------
# 2. Platform-aware defaults & macOS caffeinate wrapping
# ---------------------------------------------------------------------------


class TestPlatformDefaultsAndCaffeinate:
    def test_torch_backend_defaults(self):
        assert runner.resolve_torch_backend("auto", "Darwin", has_gpu=False) == "pypi"
        assert runner.resolve_torch_backend("auto", "Linux", has_gpu=False) == "cpu"
        assert runner.resolve_torch_backend("auto", "Linux", has_gpu=True) == "cu124"
        assert runner.resolve_torch_backend("cpu", "Linux", has_gpu=True) == "cpu"

    def test_clean_install_torch_source_defaults(self):
        assert runner.resolve_clean_install_torch_source("Darwin") == "pypi"
        assert runner.resolve_clean_install_torch_source("Linux") == "pytorch-cpu"

    def test_python_version_defaults(self):
        assert runner.resolve_default_python_version(None, False, "Darwin") == "3.12"
        assert runner.resolve_default_python_version(None, False, "Linux") == "3.11.3"
        assert runner.resolve_default_python_version("3.11.9", False, "Darwin") == "3.11.9"
        cur = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
        assert runner.resolve_default_python_version(None, True, "Linux") == cur

    def test_caffeinate_decision_and_wrapping(self):
        assert runner.should_use_caffeinate(None, "Darwin", caffeinate_path="/usr/bin/caffeinate") is True
        assert runner.should_use_caffeinate(None, "Darwin", caffeinate_path="") is False
        assert runner.should_use_caffeinate(False, "Darwin", caffeinate_path="/usr/bin/caffeinate") is False
        assert runner.should_use_caffeinate(None, "Linux", caffeinate_path="/usr/bin/caffeinate") is False
        assert runner.should_use_caffeinate(True, "Linux", caffeinate_path="/usr/bin/caffeinate") is True

        cmd = ["python", "run.py"]
        assert runner.wrap_with_caffeinate(cmd, True) == ["/usr/bin/caffeinate", "-i", "python", "run.py"]
        assert runner.wrap_with_caffeinate(cmd, False) == ["python", "run.py"]

    def test_resolve_data_mode_auto_requires_ckpt_file(self, tmp_path: Path):
        empty_dir = tmp_path / "empty_ckpt"
        empty_dir.mkdir()
        assert runner.resolve_data_mode("auto", {"DECIMA_CHECKPOINT_DIR": str(empty_dir)}) == "public"

        ckpt_dir = tmp_path / "valid_ckpt"
        (ckpt_dir / "checkpoints").mkdir(parents=True)
        (ckpt_dir / "checkpoints" / "epoch=5.ckpt").write_bytes(b"fake")
        assert runner.resolve_data_mode("auto", {"DECIMA_CHECKPOINT_DIR": str(ckpt_dir)}) == "bound"
        assert runner.resolve_data_mode("public", {"DECIMA_CHECKPOINT_DIR": str(ckpt_dir)}) == "public"


# ---------------------------------------------------------------------------
# 3. Public data mode env scrubbing & SLURM thread pins
# ---------------------------------------------------------------------------


class TestPublicDataScrubbingAndThreads:
    def test_public_mode_scrubs_all_hpc_lab_and_bound_vars(self, tmp_path: Path):
        dirty_env = {
            "PATH": "/usr/bin:/bin",
            "HOME": "/home/user",
            "AGENTICCRE_ZEBRAHUB_RNA": "/hpc/lab/rna.h5ad",
            "AGENTICCRE_ZEBRAHUB_ATAC": "/hpc/lab/atac.h5ad",
            "AGENTICCRE_ZEBRAHUB_MASTER": "/hpc/lab/master.h5ad",
            "AGENTICCRE_ZEBRAHUB_MULTIOME_DIR": "/hpc/lab/multiome",
            "AGENTICCRE_ATAC_PEAKS_BED": "/hpc/lab/peaks.bed",
            "AGENTICCRE_PEAK_CACHE": "/hpc/lab/cache.parquet",
            "AGENTICCRE_CISBP_PWM_DIR": "/hpc/lab/cisbp",
            "DECIMA_CHECKPOINT_DIR": "/hpc/scratch/checkpoint",
            "DECIMA_SRC_DIR": "/hpc/projects/DanioDecima/src/decima",
            "AGENTICCRE_GRCZ11_FASTA": "/hpc/reference/genome.fa",
            "AGENTICCRE_GRCZ11_GTF": "/hpc/reference/genes.gtf.gz",
        }
        data_dir = tmp_path / "public_data"
        cleaned = runner.scrub_env_for_public_mode(dirty_env, data_dir=data_dir)

        for key in (*runner.LAB_ONLY_ENV_VARS, *runner.BOUND_DATA_ENV_VARS):
            assert key not in cleaned, f"{key} was not scrubbed"
        assert cleaned["AGENTICCRE_DATA_DIR"] == str(data_dir)
        assert cleaned["PATH"] == "/usr/bin:/bin"
        assert cleaned["HOME"] == "/home/user"
        # Original mapping is never mutated.
        assert "AGENTICCRE_ZEBRAHUB_RNA" in dirty_env

    def test_apply_thread_pins_from_slurm(self):
        env = {"SLURM_CPUS_PER_TASK": "16"}
        runner.apply_thread_pins(env)
        for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "TORCH_NUM_THREADS"):
            assert env[key] == "16"

        env_no_slurm = {}
        runner.apply_thread_pins(env_no_slurm)
        assert "OMP_NUM_THREADS" not in env_no_slurm


# ---------------------------------------------------------------------------
# 4. Tier 2 microbench helpers
# ---------------------------------------------------------------------------


class TestTier2MicrobenchHelpers:
    def test_resolve_cpu_threads_precedence(self):
        assert tier2.resolve_cpu_threads({"SLURM_CPUS_PER_TASK": "8(x1)"}) == 8
        assert (
            tier2.resolve_cpu_threads(
                {"SLURM_CPUS_PER_TASK": "8", "OMP_NUM_THREADS": "12"}
            )
            == 12
        )
        assert (
            tier2.resolve_cpu_threads(
                {"SLURM_CPUS_PER_TASK": "8", "OMP_NUM_THREADS": "12", "TORCH_NUM_THREADS": "4"}
            )
            == 4
        )
        assert tier2.resolve_cpu_threads({}) is None

    def test_resolve_device(self):
        assert tier2.resolve_device("auto", cuda_available=True) == "cuda"
        assert tier2.resolve_device("auto", cuda_available=False) == "cpu"
        assert tier2.resolve_device("cpu", cuda_available=True) == "cpu"
        with pytest.raises(RuntimeError):
            tier2.resolve_device("cuda", cuda_available=False)

    def test_resolve_phase_budget_cpu_vs_cuda(self):
        cpu_budget = tier2.resolve_phase_budget("cpu", None, None, "auto")
        assert cpu_budget["ledidi_iters"] == 5
        assert cpu_budget["should_run_ism"] is False
        assert cpu_budget["ism_skip_status"] == "skipped_cpu"
        assert cpu_budget["ism_iters"] == 0

        cuda_budget = tier2.resolve_phase_budget("cuda", None, None, "auto")
        assert cuda_budget["ledidi_iters"] == 10
        assert cuda_budget["should_run_ism"] is True
        assert cuda_budget["ism_skip_status"] is None
        assert cuda_budget["ism_iters"] == 3

        forced_cpu = tier2.resolve_phase_budget("cpu", 8, 2, "always")
        assert forced_cpu["ledidi_iters"] == 8
        assert forced_cpu["should_run_ism"] is True
        assert forced_cpu["ism_iters"] == 2

        never_cuda = tier2.resolve_phase_budget("cuda", None, None, "never")
        assert never_cuda["should_run_ism"] is False
        assert never_cuda["ism_skip_status"] == "skipped"

    def test_cpu_ism_skipped_with_honest_extrapolation(self):
        skipped = tier2.build_skipped_ism_result(predict_median_seconds=5.25, element_length=200)
        assert skipped["status"] == "skipped_cpu"
        assert skipped["extrapolated"] is True
        assert skipped["extrapolated_seconds_per_round"] == 3150.0  # 600 * 5.25
        assert skipped["seconds_per_round"] == 3150.0
        assert skipped["extrapolated_20_round_minutes"] == 1050.0
        assert skipped["extrapolated_100_round_minutes"] == 5250.0
        assert "600 unbatched forward passes" in skipped["note"]
        assert "not executed on CPU" in skipped["note"]

        # Handles missing predict latency cleanly.
        unknown = tier2.build_skipped_ism_result(predict_median_seconds=None, element_length=200)
        assert unknown["status"] == "skipped_cpu"
        assert unknown["extrapolated"] is True
        assert unknown["extrapolated_seconds_per_round"] is None

    def test_gpu_ism_metrics_math(self):
        res = {
            "num_iterations": 3,
            "start_score": 0.12,
            "best_score": 1.45,
            "improvement": 1.33,
            "target_mean": 1.8,
            "background_mean": 0.35,
            "converged": False,
        }
        metrics = tier2.compute_ism_metrics(wall_seconds=180.0, requested_iters=3, result=res)
        assert metrics["status"] == "ok"
        assert metrics["extrapolated"] is False
        assert metrics["actual_iters"] == 3
        assert metrics["seconds_per_round"] == 60.0
        assert metrics["projected_20_round_minutes"] == 20.0
        assert metrics["projected_100_round_minutes"] == 100.0
        assert metrics["best_score"] == 1.45

    def test_ledidi_metrics_per_iter_and_50_iter_projection(self):
        res = {
            "iterations": 5,
            "num_edits": 14,
            "start_score": -0.05,
            "best_score": 0.42,
            "improvement": 0.47,
            "target_mean": 0.61,
            "background_mean": 0.19,
            "objective_mode": "simple",
        }
        metrics = tier2.compute_ledidi_metrics(wall_seconds=120.0, requested_iters=5, result=res)
        assert metrics["status"] == "ok"
        assert metrics["actual_iters"] == 5
        assert metrics["seconds_per_iter"] == 24.0
        assert metrics["projected_50_iter_minutes"] == 20.0  # 24 * 50 / 60
        assert metrics["num_edits"] == 14

        # Fallback to requested_iters when iterations is omitted.
        fallback = tier2.compute_ledidi_metrics(wall_seconds=50.0, requested_iters=10, result={})
        assert fallback["actual_iters"] == 10
        assert fallback["seconds_per_iter"] == 5.0
        assert fallback["projected_50_iter_minutes"] == round(5.0 * 50 / 60, 2)

    def test_unclamped_opt_env_restores_values(self, monkeypatch):
        monkeypatch.setenv("AGENTICCRE_MAX_OPT_ITERS", "2")
        monkeypatch.setenv("AGENTICCRE_MAX_OPT_INITS", "1")
        with tier2.unclamped_opt_env():
            assert "AGENTICCRE_MAX_OPT_ITERS" not in os.environ
            assert "AGENTICCRE_MAX_OPT_INITS" not in os.environ
        assert os.environ["AGENTICCRE_MAX_OPT_ITERS"] == "2"
        assert os.environ["AGENTICCRE_MAX_OPT_INITS"] == "1"


# ---------------------------------------------------------------------------
# 5. Receipt assembly, --collect-only fallback, & schema compatibility
# ---------------------------------------------------------------------------


class TestReceiptAssemblyAndCollectOnly:
    def _seed_run_config(self, out_dir: Path, *, device: str = "cpu", env_class: str = "hpc_cpu_8c"):
        hw = {
            "os": "Linux",
            "os_platform": "Linux-4.18",
            "architecture": "x86_64",
            "python_version": "3.11.3",
            "cpu_brand": "AMD EPYC 7763",
            "cpu_model": "AMD EPYC 7763",
            "logical_cpus": 64,
            "physical_cpus": 32,
            "allocated_cpus": 8,
            "ram_gib": 32.0,
            "ram_total_gib": 512.0,
            "allocated_ram_gib": 32.0,
            "device": device,
            "torch_version": "2.6.0+cpu" if device == "cpu" else "2.6.0+cu124",
            "torch_cuda_available": device == "cuda",
            "torch_mps_available": False,
            "mps_used": False,
            "gpu_name": "NVIDIA H200" if device == "cuda" else None,
            "gpu_model": "NVIDIA H200" if device == "cuda" else None,
            "gpu_count": 1 if device == "cuda" else 0,
            "gpu_vram_gib": 140.4 if device == "cuda" else None,
            "slurm_available": True,
            "slurm_partition": "gpu" if device == "cuda" else "cpu",
            "slurm_job_id": "99999",
            "default_optimizer": "ism",
        }
        config = {
            "run_id": f"{env_class}-20261226T120000Z",
            "label": "HPC Linux CPU (8 cores, 32 GiB)" if device == "cpu" else "HPC High-GPU (NVIDIA H200 140 GB)",
            "environment_class": env_class,
            "git_sha": "deadbeef1234",
            "agenticcre_version": "0.1.0b1",
            "data_mode": "bound",
            "tiers_requested": [1, 2, 3],
            "hardware": hw,
        }
        runner._write_run_config(out_dir, config)

    def test_collect_only_falls_back_to_resource_samples_when_summary_absent(self, tmp_path: Path):
        self._seed_run_config(tmp_path, device="cpu", env_class="hpc_cpu_8c")

        # Tier 1 completed.
        (tmp_path / "tier1").mkdir()
        (tmp_path / "tier1" / "stage_state.json").write_text(
            json.dumps(
                {
                    "status": "ok",
                    "wall_seconds": 95.2,
                    "venv_disk_gib": 3.41,
                    "install_rc": 0,
                    "pip_check_rc": 0,
                    "pip_check": True,
                    "clean_install_gate_rc": 0,
                    "clean_install_gate_verdict": "pass",
                    "mcp_smoke": True,
                    "ledidi_import_ok": True,
                    "ledidi_import_seconds": 2.1,
                    "pybigwig_build_ok": True,
                }
            )
        )

        # Tier 2 completed per-phase with resource summaries.
        t2 = tmp_path / "tier2"
        (t2 / "resource_load_predict").mkdir(parents=True)
        (t2 / "resource_ledidi").mkdir(parents=True)
        (t2 / "phase_load_predict.json").write_text(
            json.dumps(
                {
                    "status": "ok",
                    "load": {"status": "ok", "wall_seconds": 6.4},
                    "predict": {"status": "ok", "median_seconds": 4.8, "all_seconds": [5.1, 4.8, 4.7]},
                }
            )
        )
        (t2 / "resource_load_predict" / "resource_summary.json").write_text(
            json.dumps({"peak_rss_gib": 7.8, "peak_swap_used_bytes": 0})
        )
        (t2 / "phase_ledidi.json").write_text(
            json.dumps(
                {
                    "status": "ok",
                    "ledidi": {
                        "status": "ok",
                        "wall_seconds": 115.0,
                        "requested_iters": 5,
                        "actual_iters": 5,
                        "seconds_per_iter": 23.0,
                        "projected_50_iter_minutes": 19.17,
                    },
                }
            )
        )
        (t2 / "resource_ledidi" / "resource_summary.json").write_text(
            json.dumps(
                {
                    "peak_rss_gib": 14.2,
                    "peak_swap_used_bytes": 536870912,  # 0.5 GiB
                    "paging_over_the_run": {"swapouts": 12, "swapins": 0, "pageouts": 5, "pageins": 2, "major_faults": 3},
                }
            )
        )
        (t2 / "phase_ism.json").write_text(
            json.dumps(
                {
                    "status": "skipped_cpu",
                    "ism": tier2.build_skipped_ism_result(4.8, 200),
                }
            )
        )

        # Tier 3 killed mid-run: NO resource_summary.json, ONLY resource_samples.jsonl + design_result fallback cost.
        t3_res = tmp_path / "tier3" / "resource"
        t3_run = tmp_path / "tier3" / "run"
        t3_sess = t3_run / "session_20261226_120000_abcd"
        t3_res.mkdir(parents=True)
        t3_sess.mkdir(parents=True)

        samples = [
            {
                "t": "2026-12-26T12:00:00+00:00",
                "elapsed_seconds": 0.0,
                "n_processes": 3,
                "rss_bytes": 4 * 1024 ** 3,
                "cpu_seconds": 1.0,
                "gpu": None,
                "system": {"swap_used_bytes": 0, "swapouts_total": 100, "major_faults_total": 50},
            },
            {
                "t": "2026-12-26T12:05:00+00:00",
                "elapsed_seconds": 300.0,
                "n_processes": 5,
                "rss_bytes": 16 * 1024 ** 3,
                "cpu_seconds": 2100.0,
                "gpu": None,
                "system": {"swap_used_bytes": 2 * 1024 ** 3, "swapouts_total": 140, "major_faults_total": 85},
            },
        ]
        (t3_res / "resource_samples.jsonl").write_text(
            "\n".join(json.dumps(row) for row in samples) + "\n"
        )
        # Cost embedded only inside design_result.json:metadata.cost_breakdown
        (t3_run / "design_result.json").write_text(
            json.dumps(
                {
                    "status": "designed",
                    "designed_sequence": "ACGT" * 50,
                    "scores": {"specificity": 0.91},
                    "metadata": {"cost_breakdown": {"total_cost_usd": 1.42}},
                }
            )
        )

        rc = runner.main(["--out", str(tmp_path), "--collect-only"])
        assert rc == 0

        receipt = json.loads((tmp_path / "env_benchmark_receipt.json").read_text())
        assert receipt["schema_version"] == "1.0"
        assert receipt["tiers_requested"] == [1, 2, 3]
        assert receipt["tiers_completed"] == [1, 2]  # Tier 3 killed -> not completed
        assert receipt["hardware"]["mps_used"] is False
        assert receipt["tier2_microbench"]["checkpoint_load_seconds"] == 6.4
        assert receipt["tier2_microbench"]["ledidi"]["peak_rss_gib"] == 14.2
        assert receipt["tier2_microbench"]["ledidi"]["peak_swap_gib"] == 0.5
        assert receipt["tier2_microbench"]["ledidi"]["swapouts"] == 12
        assert receipt["tier2_microbench"]["ism"]["status"] == "skipped_cpu"
        assert receipt["tier2_microbench"]["ism"]["extrapolated"] is True

        # Tier 3 sample-derived fallback checks.
        t3 = receipt["tier3_demo"]
        assert t3["status"] == "killed"
        assert t3["resource_source"] == "resource_samples.jsonl"
        assert t3["peak_rss_gib"] == 16.0
        assert t3["peak_swap_gib"] == 2.0
        assert t3["swapouts"] == 40
        assert t3["major_faults"] == 35
        assert t3["wall_seconds"] == 300.0
        assert t3["cost_usd"] == 1.42
        assert t3["cost_source"] == "design_result.json:metadata.cost_breakdown"
        assert any("resource_samples.jsonl" in c for c in receipt["caveats"])

        # Refuses overwrite without --resume.
        rc_refuse = runner.main(["--out", str(tmp_path), "--tiers", "1"])
        assert rc_refuse == 2

        # Cross-validate against schema.py if present in the worktree.
        schema_path = ENV_BENCH_DIR / "schema.py"
        if schema_path.is_file():
            schema_mod = _load_module("env_bench_schema_check", schema_path)
            assert schema_mod.validate_receipt(receipt) == []

        # Cross-validate against build_hardware_table.py if present in the worktree.
        table_path = ENV_BENCH_DIR / "build_hardware_table.py"
        if table_path.is_file():
            proc = subprocess.run(
                [sys.executable, str(table_path), str(tmp_path), "--strict"],
                capture_output=True,
                text=True,
                check=False,
            )
            assert proc.returncode == 0, proc.stderr
            assert "HPC Linux CPU (8 cores, 32 GiB)" in proc.stdout

    def test_complete_gpu_receipt_passes_schema_and_table_builder(self, tmp_path: Path):
        self._seed_run_config(tmp_path, device="cuda", env_class="hpc_high_gpu")

        (tmp_path / "tier1").mkdir()
        (tmp_path / "tier1" / "stage_state.json").write_text(
            json.dumps(
                {
                    "status": "ok",
                    "wall_seconds": 72.5,
                    "venv_disk_gib": 5.8,
                    "install_rc": 0,
                    "pip_check_rc": 0,
                    "pip_check": True,
                    "clean_install_gate_rc": 0,
                    "clean_install_gate_verdict": "pass",
                    "mcp_smoke": True,
                    "ledidi_import_ok": True,
                    "ledidi_import_seconds": 1.6,
                    "pybigwig_build_ok": True,
                }
            )
        )

        t2 = tmp_path / "tier2"
        for sub in ("resource_load_predict", "resource_ledidi", "resource_ism"):
            (t2 / sub).mkdir(parents=True)
        (t2 / "phase_load_predict.json").write_text(
            json.dumps(
                {
                    "status": "ok",
                    "load": {"status": "ok", "wall_seconds": 4.2},
                    "predict": {"status": "ok", "median_seconds": 0.14},
                }
            )
        )
        (t2 / "resource_load_predict" / "resource_summary.json").write_text(
            json.dumps({"peak_rss_gib": 6.1, "peak_gpu_memory_mb": 4096.0, "peak_gpu_utilization_pct": 80.0})
        )
        (t2 / "phase_ledidi.json").write_text(
            json.dumps(
                {
                    "status": "ok",
                    "ledidi": tier2.compute_ledidi_metrics(
                        12.0, 10, {"iterations": 10, "num_edits": 8, "best_score": 0.9}
                    ),
                }
            )
        )
        (t2 / "resource_ledidi" / "resource_summary.json").write_text(
            json.dumps({"peak_rss_gib": 8.4, "peak_gpu_memory_mb": 14336.0, "peak_gpu_utilization_pct": 97.0})
        )
        (t2 / "phase_ism.json").write_text(
            json.dumps(
                {
                    "status": "ok",
                    "ism": tier2.compute_ism_metrics(
                        45.0, 3, {"num_iterations": 3, "best_score": 1.7, "converged": False}
                    ),
                }
            )
        )
        (t2 / "resource_ism" / "resource_summary.json").write_text(
            json.dumps({"peak_rss_gib": 7.9, "peak_gpu_memory_mb": 10240.0, "peak_gpu_utilization_pct": 99.0})
        )

        t3_res = tmp_path / "tier3" / "resource"
        t3_run = tmp_path / "tier3" / "run"
        t3_sess = t3_run / "session_20261226_130000_efgh"
        t3_res.mkdir(parents=True)
        t3_sess.mkdir(parents=True)
        (tmp_path / "tier3" / "stage_state.json").write_text(
            json.dumps(
                {
                    "status": "ok",
                    "exit_code": 0,
                    "wall_seconds": 410.0,
                    "model": "claude-opus-4-7",
                    "optimizer_requested": "auto",
                    "max_turns": 40,
                    "max_opt_iters": 20,
                    "max_opt_inits": 1,
                    "acceptance_passed": True,
                    "acceptance_errors": [],
                }
            )
        )
        (t3_res / "resource_summary.json").write_text(
            json.dumps(
                {
                    "elapsed_wall_seconds": 412.5,
                    "wall_seconds": 412.5,
                    "slept_seconds": 0.0,
                    "sleep_detected": False,
                    "peak_rss_gib": 9.2,
                    "peak_swap_used_bytes": 0,
                    "peak_gpu_memory_mb": 12288.0,
                    "peak_gpu_utilization_pct": 98.0,
                }
            )
        )
        (t3_sess / "cost_breakdown.json").write_text(json.dumps({"total_cost_usd": 0.87}))
        (t3_run / "design_result.json").write_text(
            json.dumps(
                {
                    "status": "designed",
                    "designed_sequence": "ACGT" * 50,
                    "target_celltype": "notochord",
                    "timepoint": "24hpf",
                    "scores": {"specificity": 1.85},
                }
            )
        )

        receipt = runner.assemble_receipt(tmp_path)
        assert receipt["tiers_completed"] == [1, 2, 3]
        assert receipt["tier2_microbench"]["ism"]["extrapolated"] is False
        assert receipt["tier2_microbench"]["ism"]["seconds_per_round"] == 15.0
        assert receipt["tier2_microbench"]["ledidi"]["peak_gpu_vram_gib"] == 14.0
        assert receipt["tier3_demo"]["cost_usd"] == 0.87
        assert receipt["tier3_demo"]["cost_source"] == "cost_breakdown.json"
        assert receipt["tier3_demo"]["acceptance_passed"] is True

        schema_path = ENV_BENCH_DIR / "schema.py"
        if schema_path.is_file():
            schema_mod = _load_module("env_bench_schema_gpu", schema_path)
            assert schema_mod.validate_receipt(receipt) == []

        table_path = ENV_BENCH_DIR / "build_hardware_table.py"
        if table_path.is_file():
            proc = subprocess.run(
                [sys.executable, str(table_path), str(tmp_path), "--strict"],
                capture_output=True,
                text=True,
                check=False,
            )
            assert proc.returncode == 0, proc.stderr
            assert "HPC High-GPU (NVIDIA H200 140 GB)" in proc.stdout


# ---------------------------------------------------------------------------
# 6. submit_hpc_matrix.sh --dry-run & shell syntax validation
# ---------------------------------------------------------------------------


class TestHpcSubmitScripts:
    def test_shell_scripts_pass_bash_syntax_check(self):
        for name in ("hpc_row.sbatch", "submit_hpc_matrix.sh"):
            script = ENV_BENCH_DIR / name
            assert script.is_file(), f"missing {script}"
            proc = subprocess.run(
                ["bash", "-n", str(script)],
                capture_output=True,
                text=True,
                check=False,
            )
            assert proc.returncode == 0, f"{name} syntax error: {proc.stderr}"

    def test_hpc_row_sbatch_uses_slurm_submit_dir_and_usr1(self):
        content = (ENV_BENCH_DIR / "hpc_row.sbatch").read_text()
        code_lines = [line for line in content.splitlines() if not line.lstrip().startswith("#")]
        assert "SLURM_SUBMIT_DIR" in "\n".join(code_lines)
        assert "BASH_SOURCE" not in "\n".join(code_lines)
        assert "--signal=B:USR1@300" in content
        assert "--collect-only" in content
        assert "OMP_NUM_THREADS" in content
        assert "TORCH_NUM_THREADS" in content
        assert "AGENTICCRE_GRCZ11_GTF" in content

    def test_submit_hpc_matrix_dry_run_all_four_rows(self, tmp_path: Path):
        script = ENV_BENCH_DIR / "submit_hpc_matrix.sh"
        env = dict(os.environ)
        env["MID_GPU_GRES"] = "gpu:a40:1"
        env["HIGH_GPU_GRES"] = "gpu:h200:1"
        proc = subprocess.run(
            [
                "bash",
                str(script),
                "--dry-run",
                "--tiers",
                "1,2",
                "--out-root",
                str(tmp_path / "matrix"),
                "--data-mode",
                "bound",
            ],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        assert proc.returncode == 0, proc.stderr
        out = proc.stdout

        # All 4 hardware rows appear with expected sbatch resource flags.
        assert "hpc-cpu-8c" in out
        assert "hpc-cpu-16c" in out
        assert "hpc-mid-gpu" in out
        assert "hpc-high-gpu" in out
        assert "--partition=cpu" in out
        assert "--cpus-per-task=8" in out
        assert "--mem=32G" in out
        assert "--cpus-per-task=16" in out
        assert "--mem=64G" in out
        assert "--partition=gpu" in out
        assert "--gres=gpu:a40:1" in out
        assert "--gres=gpu:h200:1" in out
        assert "--exclude=gpu-i-1" in out
        assert "scripts/env_benchmark/hpc_row.sbatch" in out
        assert "Dry run complete: 4 row(s) printed." in out

    def test_submit_hpc_matrix_subset_rows(self, tmp_path: Path):
        script = ENV_BENCH_DIR / "submit_hpc_matrix.sh"
        proc = subprocess.run(
            [
                "bash",
                str(script),
                "--dry-run",
                "--tiers",
                "1,2",
                "--rows",
                "cpu8,highgpu",
                "--out-root",
                str(tmp_path / "subset"),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, proc.stderr
        assert "hpc-cpu-8c" in proc.stdout
        assert "hpc-high-gpu" in proc.stdout
        assert "hpc-cpu-16c" not in proc.stdout
        assert "hpc-mid-gpu" not in proc.stdout
        assert "Dry run complete: 2 row(s) printed." in proc.stdout


class TestKilledTier2PhaseSynthesis:
    """When a Tier 2 subprocess is OOM-killed (-9), no phase JSON is written."""

    def test_collect_tier2_recovers_oom_killed_ledidi_from_resource_summary(
        self, tmp_path: Path
    ):
        tier2 = tmp_path / "tier2"
        (tier2 / "resource_ledidi").mkdir(parents=True)
        (tier2 / "phase_load_predict.json").write_text(
            json.dumps({
                "status": "ok",
                "load": {"status": "ok", "wall_seconds": 28.5},
                "predict": {"status": "ok", "median_seconds": 15.6},
            })
        )
        (tier2 / "resource_ledidi" / "resource_summary.json").write_text(
            json.dumps({
                "exit_code": -9,
                "ended_by": "child killed by signal 9",
                "wall_seconds": 89.14,
                "elapsed_wall_seconds": 89.14,
                "peak_rss_gib": 30.493,
                "rusage_children_maxrss_bytes": 34241155072,
            })
        )
        got = runner._collect_tier2(tmp_path, requested=True)
        assert got["status"] == "killed"
        assert got["ledidi"]["status"] == "killed"
        assert got["ledidi"]["exit_code"] == -9
        assert "SIGKILL" in got["ledidi"]["error"]
        # rusage_children_maxrss_bytes (31.89 GiB) outranks sampled peak_rss_gib (30.493)
        assert got["ledidi"]["peak_rss_gib"] == 31.89
        assert got["ledidi"]["rusage_maxrss_gib"] == 31.89
