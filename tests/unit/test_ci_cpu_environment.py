"""Regression checks for the CI installation contract (release audit #350)."""

import runpy
from pathlib import Path

import pytest


environment_errors = runpy.run_path(
    str(Path(__file__).resolve().parents[2]
        / ".github/scripts/check_cpu_test_environment.py")
)["environment_errors"]


def test_cpu_environment_is_accepted():
    assert environment_errors(None, ["torch", "lightning", "numpy"]) == []


def test_gpu_wheel_is_rejected_even_without_a_visible_device():
    assert environment_errors("12.4", ["torch"])


@pytest.mark.parametrize("package", [
    "nvidia-cublas-cu13", "NVIDIA_CUDA_RUNTIME_CU12", "cuda-toolkit", "triton",
])
def test_accelerator_packages_are_rejected_even_with_cpu_torch(package):
    errors = environment_errors(None, ["torch", package])
    assert len(errors) == 1
    assert package in errors[0]


def test_reports_both_wrong_wheel_and_accelerator_dependencies():
    assert len(environment_errors("12.4", ["torch", "nvidia-cublas-cu12"])) == 2
