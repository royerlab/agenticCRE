"""Contract tests for the standalone hardware receipt tools (issue #877)."""

import csv
import importlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
BUILDER = ROOT / "scripts" / "env_benchmark" / "build_hardware_table.py"


@pytest.fixture
def schema(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT))
    return importlib.import_module("scripts.env_benchmark.schema")


def receipt(
    label="M5 Max",
    environment="mac_max",
    cpus=16,
    ram=64,
    gpu=None,
    vram=None,
    ledidi_seconds=24,
    swap=0.0,
    swapouts=0,
):
    mac = environment.startswith("mac")
    return {
        "schema_version": "1.0",
        "run_id": label.lower().replace(" ", "-"),
        "label": label,
        "environment_class": environment,
        "recorded_at_utc": "2026-12-26T19:00:00Z",
        "git_sha": "abcdef1",
        "data_mode": "public" if mac else "bound_hpc",
        "hardware": {
            "os": "Darwin" if mac else "Linux",
            "architecture": "arm64" if mac else "x86_64",
            "cpu_model": f"{label} CPU",
            "allocated_cpus": cpus,
            "ram_gib": ram,
            "gpu_model": gpu,
            "gpu_vram_gib": vram,
            "device": "cuda" if gpu else "cpu",
            "mps_used": False,
        },
        "tiers_requested": [1, 2, 3],
        "tiers_completed": [1, 2, 3],
        "tier1_install": {
            "status": "ok",
            "wall_seconds": 120,
            "venv_disk_gib": 4.25,
            "pip_check": True,
            "mcp_smoke": {"status": "ok"},
        },
        "tier2_microbench": {
            "status": "ok",
            "checkpoint_load_seconds": 8.5,
            "predict": {"median_seconds": 1.25},
            "ledidi": {
                "seconds_per_iter": ledidi_seconds,
                "projected_50_iter_minutes": ledidi_seconds * 50 / 60,
            },
            "ism": (
                {"seconds_per_round": 3, "projected_20_round_minutes": 1}
                if gpu
                else {"projected_20_round_minutes": 80}
            ),
            "peak_rss_gib": 11.5,
            "peak_swap_gib": swap,
            "swapouts": swapouts,
            "pageouts": 1400 if swapouts else 0,
            "peak_gpu_memory_gib": 18 if gpu else None,
            "peak_gpu_utilization_pct": 93 if gpu else None,
        },
        "tier3_demo": {
            "status": "passed",
            "wall_seconds": 480,
            "cost_usd": 0.37,
            "acceptance": True,
        },
    }


@pytest.fixture
def archetypes():
    return [
        receipt("M1 Mac", "mac_m1", 8, 16, ledidi_seconds=45, swap=1.5, swapouts=3200),
        receipt(),
        receipt("HPC CPU 8c", "hpc_cpu_8c", 8, 32, ledidi_seconds=72),
        receipt("HPC CPU 16c", "hpc_cpu_16c", 16, 64),
        receipt("HPC A6000", "hpc_mid_gpu", 8, 64, "RTX A6000", 48, 0.5),
        receipt("HPC H200", "hpc_high_gpu", 16, 128, "H200", 141, 0.3),
    ]


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj), encoding="utf-8")
    return path


def run_builder(*args):
    return subprocess.run(
        [sys.executable, str(BUILDER), *(str(arg) for arg in args)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


def row(report, label):
    return next(line for line in report.splitlines() if line.startswith(f"| {label} |"))


def test_empty_directory_prints_pending_measurements(tmp_path):
    result = run_builder(tmp_path, "--strict")
    assert result.returncode == 0, result.stderr
    assert "Pending measurements" in result.stdout


def test_valid_receipts_and_partial_tiers(schema, archetypes):
    for item in archetypes:
        assert schema.validate_receipt(item) == []
    partial = receipt()
    partial["tiers_requested"] = [1]
    partial["tiers_completed"] = [1]
    del partial["tier2_microbench"], partial["tier3_demo"]
    assert schema.validate_receipt(partial) == []
    assert schema.verdict_for_receipt(partial) == (
        "Install verified (run Tiers 2–3 to benchmark model speed)"
    )


@pytest.mark.parametrize(
    ("path", "replacement", "error"),
    [
        (("schema_version",), "0.9", "schema_version"),
        (("label",), "", "label"),
        (("tiers_requested",), ["1", "3"], "tiers_requested"),
        (("tiers_completed",), [1, 4], "tiers_completed"),
        (("hardware", "allocated_cpus"), True, "allocated_cpus"),
        (("hardware", "mps_used"), "false", "mps_used"),
        (("tier1_install",), [], "tier1_install"),
        (("tier2_microbench", "ledidi"), [], "ledidi"),
        (("tier2_microbench", "peak_swap_gib"), float("nan"), "peak_swap_gib"),
        (("tier3_demo", "cost_usd"), -0.5, "cost_usd"),
    ],
)
def test_detects_malformed_fields(schema, path, replacement, error):
    item = receipt()
    target = item
    for part in path[:-1]:
        target = target[part]
    target[path[-1]] = replacement
    assert any(error in message for message in schema.validate_receipt(item))


def test_detects_missing_required_fields(schema):
    item = receipt()
    del item["run_id"], item["hardware"]["os"]
    errors = schema.validate_receipt(item)
    assert any("run_id" in error for error in errors)
    assert any("hardware.os" in error for error in errors)
    assert schema.validate_receipt([])  # malformed JSON may not decode to a dict


def test_verdicts_use_measured_timings_and_memory(schema, archetypes):
    m1, m5, cpu8, cpu16, mid, high = map(schema.verdict_for_receipt, archetypes)
    assert "swap risk" in m1 and "~37.5 min / 50 iters" in m1
    assert "Practical local Ledidi" in m5 and "~20 min / 50 iters" in m5
    assert "Light Ledidi exploration" in cpu8 and "~60 min / 50 iters" in cpu8
    assert "Practical local Ledidi" in cpu16
    assert "48 GiB" in mid and "1 min / 20 rounds" in mid
    assert "141 GiB" in high and "1 min / 20 rounds" in high
    assert "Borzoi" not in high  # VRAM capacity is not a Borzoi benchmark


def test_failed_and_missing_measurements_do_not_prove_speed(schema):
    item = receipt()
    item["tier2_microbench"] = {"status": "failed", "peak_swap_gib": 1.0}
    item["tier3_demo"] = {"status": "killed", "wall_seconds": 3600}
    verdict = schema.verdict_for_receipt(item)
    assert "swapping observed" in verdict
    assert "50 iters" not in verdict
    item["tier1_install"] = {"status": "failed"}
    assert schema.verdict_for_receipt(item) == "Install failed — check logs"


def test_demo_fallback_is_not_a_50_iteration_projection(schema):
    item = receipt()
    del item["tier2_microbench"]
    item["tier3_demo"]["swapouts"] = 1001
    verdict = schema.verdict_for_receipt(item)
    assert "8 min" in verdict
    assert "swap" in verdict.lower()
    assert "50 iters" not in verdict


def test_discovery_rendering_and_exports(tmp_path, archetypes):
    inputs = tmp_path / "inputs"
    names = ["env_benchmark_receipt.json", "collected.receipt.json", "record.json"]
    for index, item in enumerate(archetypes):
        write_json(inputs / str(5 - index) / names[index % 3], item)
    explicitly_listed = inputs / "5" / names[0]
    write_json(inputs / "not-a-receipt.json", {"status": "ok"})
    markdown, flat, normalized = (
        tmp_path / name for name in ("report.md", "data.csv", "data.json")
    )
    result = run_builder(
        inputs,
        explicitly_listed,
        "--strict",
        "--markdown-out",
        markdown,
        "--csv-out",
        flat,
        "--json-out",
        normalized,
    )
    assert result.returncode == 0, result.stderr
    report = markdown.read_text(encoding="utf-8")
    assert "Headline Hardware Decision Table" in report
    install = report.split("Detailed Tier 1 Install and Smoke Checks", 1)[1]
    assert "| PASS | 2 min | 4.25 GiB | PASS | PASS |" in row(install, "M1 Mac")
    assert "Detailed Tier 2 Throughput & Extrapolations" in report
    demo = report.split("Detailed Tier 3 Demo Outcomes", 1)[1]
    assert "| PASS | 8 min | $0.37 | PASS |" in row(demo, "M1 Mac")
    assert "Demo Run (200 bp, capped 20 iters): Wall / Cost / Status" in report
    assert "abcdef1" in report and "public" in report and "bound_hpc" in report
    assert "mps_used: false" in report
    assert report.index("| M1 Mac |") < report.index("| HPC H200 |")
    assert "N/A (CPU)" in row(report, "M1 Mac") and "1.5 GiB swap" in row(report, "M1 Mac")
    assert "18 GiB / 93%" in row(report, "HPC A6000")
    assert "80 min (extrap.)" in report and "3200" in report and "1400" in report

    labels = [r["label"] for r in archetypes]
    with flat.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert [r["label"] for r in rows] == labels
    assert rows[0]["allocated_cpus"] == "8"
    assert rows[0]["peak_swap_gib"] == "1.5"
    assert rows[0]["swapouts"] == "3200"
    assert rows[0]["peak_gpu_memory_gib"] == ""
    assert rows[1]["ledidi_projected_50_iter_minutes"] == "20"
    assert rows[4]["ism_s_per_round"] == "3"
    assert rows[4]["ism_projected_100_round_minutes"] == "5"
    assert rows[5]["tier3_cost_usd"] == "0.37"
    index = json.loads(normalized.read_text(encoding="utf-8"))
    assert index["schema_version"] == "1.0"
    assert [r["label"] for r in index["receipts"]] == labels
    assert index["receipts"][0]["hardware"]["ram_gib"] == 16
    assert "swap risk" in index["receipts"][0]["verdict"]


def test_unrun_killed_and_sleep_are_distinguished(tmp_path, archetypes):
    m1, m5, cpu8, *_ = archetypes
    m1["tier3_demo"] = {
        "status": "killed",
        "reason": "time limit",
        "wall_seconds": 900,
        "sleep_detected": True,
        "slept_seconds": 180,
    }
    m1["tiers_completed"] = [1, 2]
    del m5["tier2_microbench"], m5["tier3_demo"]
    m5["tiers_completed"] = [1]
    del cpu8["tier3_demo"]
    cpu8["tiers_completed"] = [1, 2]
    for item in (m1, m5, cpu8):
        write_json(tmp_path / f"{item['run_id']}.receipt.json", item)
    result = run_builder(tmp_path, "--strict")
    assert result.returncode == 0, result.stderr
    assert "⚠ sleep +3m" in row(result.stdout, "M1 Mac")
    assert "15 min / — / FAIL (time limit)" in row(result.stdout, "M1 Mac")
    assert "Install verified" in row(result.stdout, "M5 Max")
    assert "Light Ledidi exploration" in row(result.stdout, "HPC CPU 8c")
    assert "⚠ sleep +3m" in result.stdout.split("Provenance & Caveats", 1)[1]


def test_resource_logger_units_and_tier2_paging_are_kept_separate(tmp_path):
    item = receipt()
    micro, demo = item["tier2_microbench"], item["tier3_demo"]
    del micro["peak_swap_gib"], micro["swapouts"], micro["pageouts"]
    micro["resources"] = {
        "peak_swap_used_bytes": 1073741824,
        "paging_over_the_run": {"swapouts": 1001, "pageouts": 0},
    }
    demo["resources"] = {"peak_swap_used_bytes": 2147483648, "elapsed_wall_seconds": 540}
    del demo["wall_seconds"]
    write_json(tmp_path / "nested.receipt.json", item)
    result = run_builder(tmp_path, "--strict")
    assert result.returncode == 0, result.stderr
    head = row(result.stdout, "M5 Max")
    assert "2 GiB swap" in head
    assert "9 min / $0.37 / PASS" in head
    assert "swap risk" in head
    detail = row(result.stdout.split("Detailed Tier 2 Throughput", 1)[1], "M5 Max")
    assert "| 1 GiB | — | 1001 | — | 0 |" in detail


def test_known_aliases_precede_custom_and_unknown_classes(tmp_path):
    for label, kind, gpu in [
        ("Z Mac", "mac_entry", None),
        ("A Mac", "mac_apple_silicon", None),
        ("A unknown GPU", "future", "GPU"),
        ("Z unknown CPU", "research", None),
        ("Custom", "custom", None),
    ]:
        write_json(tmp_path / f"{label}.receipt.json", receipt(label, kind, gpu=gpu))
    result = run_builder(tmp_path, "--strict")
    assert result.returncode == 0, result.stderr
    labels = ["A Mac", "Z Mac", "Custom", "Z unknown CPU", "A unknown GPU"]
    offsets = [result.stdout.index(f"| {label} |") for label in labels]
    assert offsets == sorted(offsets)


def test_strict_rejects_bad_receipts_without_touching_outputs(tmp_path):
    broken = receipt()
    broken["schema_version"] = "2.0"
    write_json(tmp_path / "wrong-version.json", broken)
    write_json(tmp_path / "broken.receipt.json", {"label": "incomplete"})
    write_json(tmp_path / "valid.receipt.json", receipt())
    report = tmp_path / "report.md"
    report.write_text("unchanged", encoding="utf-8")
    result = run_builder(tmp_path, "--strict", "--markdown-out", report)
    assert result.returncode != 0
    assert "wrong-version.json" in result.stderr and "broken.receipt.json" in result.stderr
    assert report.read_text(encoding="utf-8") == "unchanged"
    lenient = run_builder(tmp_path)
    assert lenient.returncode == 0
    assert "| M5 Max |" in lenient.stdout
    assert "wrong-version.json" in lenient.stderr


def test_update_doc_and_readme_only_replace_their_marked_regions(tmp_path):
    write_json(tmp_path / "env_benchmark_receipt.json", receipt())
    doc, readme = tmp_path / "doc.md", tmp_path / "README.md"
    for path, block in ((doc, "TABLE"), (readme, "SUMMARY")):
        path.write_text(
            f"# Keep\r\n\r\n<!-- BEGIN GENERATED HARDWARE {block} -->\r\n"
            f"old {block}\r\n<!-- END GENERATED HARDWARE {block} -->\r\nKeep too",
            encoding="utf-8",
        )
    args = (tmp_path, "--update-doc", doc, "--update-readme", readme)
    result = run_builder(*args)
    assert result.returncode == 0, result.stderr
    expected = []
    for path, block in ((doc, "TABLE"), (readme, "SUMMARY")):
        content = path.read_bytes()
        assert content.startswith(
            f"# Keep\r\n\r\n<!-- BEGIN GENERATED HARDWARE {block} -->\r\n".encode()
        )
        assert content.endswith(
            f"<!-- END GENERATED HARDWARE {block} -->\r\nKeep too".encode()
        )
        assert b"| M5 Max |" in content
        assert f"old {block}".encode() not in content
        expected.append(content)
    assert b"Detailed Tier 2 Throughput" in expected[0]
    assert b"Detailed Tier 2 Throughput" not in expected[1]
    header = next(
        line for line in expected[1].splitlines() if line.startswith(b"| Environment |")
    )
    assert header.count(b"|") == 7
    assert run_builder(*args).returncode == 0
    assert [doc.read_bytes(), readme.read_bytes()] == expected


def test_missing_markers_leave_existing_files_untouched(tmp_path):
    write_json(tmp_path / "env_benchmark_receipt.json", receipt())
    doc, readme = tmp_path / "doc.md", tmp_path / "README.md"
    block = (
        "<!-- BEGIN GENERATED HARDWARE TABLE -->\nold\n<!-- END GENERATED HARDWARE TABLE -->\n"
    )
    doc.write_text(block, encoding="utf-8")
    readme.write_text("# No markers here\n", encoding="utf-8")
    result = run_builder(tmp_path, "--update-doc", doc, "--update-readme", readme)
    assert result.returncode != 0
    assert "markers" in result.stderr
    assert doc.read_text(encoding="utf-8") == block
    assert readme.read_text(encoding="utf-8") == "# No markers here\n"


def test_oom_killed_ledidi_renders_clearly_in_table_and_verdict(schema, tmp_path):
    rec = receipt(
        label="HPC Linux CPU (8 cores, 32 GiB)",
        environment="hpc_cpu_8c",
        cpus=8,
        ram=32.0,
    )
    rec["tiers_requested"] = [1, 2]
    rec["tiers_completed"] = [1]
    rec["tier2_microbench"] = {
        "status": "killed",
        "checkpoint_load_seconds": 30.0,
        "predict": {"status": "ok", "median_seconds": 15.6},
        "ledidi": {
            "status": "killed",
            "exit_code": -9,
            "peak_rss_gib": 31.89,
            "error": "ledidi did not complete: child killed by signal 9 (SIGKILL; likely OOM)",
        },
        "ism": {"status": "skipped_cpu", "extrapolated": True, "seconds_per_round": 9360.0},
    }
    rec.pop("tier3_demo", None)
    verdict = schema.verdict_for_receipt(rec)
    assert "Insufficient RAM for Ledidi" in verdict
    assert "31.9 GiB" in verdict
    write_json(tmp_path / "env_benchmark_receipt.json", rec)
    result = run_builder(tmp_path, "--strict")
    assert result.returncode == 0, result.stderr
    assert "OOM/killed" in result.stdout
    assert "Insufficient RAM for Ledidi" in result.stdout
