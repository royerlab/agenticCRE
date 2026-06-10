"""Guard SLURM_TOOL_CONFIGS for decima_optimize.

decima_optimize ISM runs ~165s/iter; 100 iters ~= 4.6h, so a 3h walltime
times out at iter ~64/100. The walltime must be 6h. These assertions also
guard against accidental edits to the GPU partition / GPU count.
"""

from agenticcre.sdk.execution import SLURM_TOOL_CONFIGS


def test_decima_optimize_time_is_six_hours():
    assert SLURM_TOOL_CONFIGS["decima_optimize"]["time"] == "6:00:00"


def test_decima_optimize_partition_and_gpus_unchanged():
    assert SLURM_TOOL_CONFIGS["decima_optimize"]["partition"] == "gpu"
    assert SLURM_TOOL_CONFIGS["decima_optimize"]["gpus"] == 1
