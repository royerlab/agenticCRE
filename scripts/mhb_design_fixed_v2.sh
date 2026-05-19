#!/bin/bash
#SBATCH --job-name=mhb_design
#SBATCH --partition=gpu
#SBATCH --gpus=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=04:00:00

set -e

# Use shared filesystem for output (not node-local /tmp)
LOG_DIR="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/mhb_design_logs"
mkdir -p "$LOG_DIR"

# Redirect all output to shared filesystem
exec > "$LOG_DIR/mhb_design_${SLURM_JOB_ID}.out" 2>&1

echo "=== MHB Enhancer Design ==="
echo "Job ID: ${SLURM_JOB_ID}"
echo "Node: ${SLURM_NODELIST}"
echo "Timestamp: $(date)"
echo "Log directory: $LOG_DIR"
echo ""

# Load CUDA
module load cuda/12.1 2>/dev/null || module load cuda 2>/dev/null || true

# Load anaconda (NO data.science module - this causes libstdc++ conflicts)
module load anaconda 2>/dev/null || true

# Activate conda environment
source $(conda info --base)/etc/profile.d/conda.sh
conda activate gReLu

# FIX: Prepend conda's lib path to avoid R library masking
export LD_LIBRARY_PATH=$CONDA_PREFIX/lib:$LD_LIBRARY_PATH

echo "Environment:"
echo "  Python: $(which python)"
echo "  LD_LIBRARY_PATH: ${LD_LIBRARY_PATH:0:200}..."
echo "  CONDA_PREFIX: $CONDA_PREFIX"
echo ""

# Set checkpoint directory
export DECIMA_CHECKPOINT_DIR="/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"

# Output directory
OUTPUT_DIR="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/mhb_design_session_${SLURM_JOB_ID}"
mkdir -p "$OUTPUT_DIR"
echo "Output directory: $OUTPUT_DIR"
echo ""

# Navigate to repo
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE

# Create Python script inline
python << PYEOF
import json
import sys
from pathlib import Path
from datetime import datetime

# Import AgenticCRE tools
from agenticcre.sdk.tools.registry import handle_tool_call

def main():
    output_dir = Path("$OUTPUT_DIR")

    print("\n=== Step 1: Optimize Sequence ===")
    opt_input = {
        "target_celltype": "midbrain hindbrain boundary",
        "timepoint": "16hpf",
        "objective_mode": "log_gap",
        "element_length": 200,
        "max_iterations": 100,
    }

    print(f"Parameters: {json.dumps(opt_input, indent=2)}")
    opt_result = handle_tool_call("decima_optimize", opt_input)

    if "error" in opt_result:
        print(f"ERROR: {opt_result['error']}")
        if "traceback" in opt_result:
            print(f"Traceback:\n{opt_result['traceback']}")
        sys.exit(1)

    optimized_seq = opt_result["best_sequence"]
    final_score = opt_result["best_score"]

    print(f"\nOptimization complete!")
    print(f"Final score: {final_score:.4f}")
    print(f"Sequence ({len(optimized_seq)}bp): {optimized_seq[:50]}...{optimized_seq[-50:]}")

    # Save sequence
    seq_file = output_dir / "optimized_sequence.fa"
    with open(seq_file, 'w') as f:
        f.write(f">MHB_enhancer_16hpf_log_gap\n{optimized_seq}\n")
    print(f"Saved sequence to: {seq_file}")

    # Save optimization trajectory if available
    if "trajectory" in opt_result:
        traj_file = output_dir / "optimization_trajectory.csv"
        with open(traj_file, 'w') as f:
            f.write("round,score,sequence\n")
            for round_num, (score, seq) in enumerate(opt_result["trajectory"]):
                f.write(f"{round_num},{score},{seq}\n")
        print(f"Saved trajectory to: {traj_file}")

    print("\n=== Step 2: Predict Activity ===")
    pred_input = {"sequence": optimized_seq}
    pred_result = handle_tool_call("decima_predict", pred_input)

    if "error" in pred_result:
        print(f"ERROR: {pred_result['error']}")
        if "traceback" in pred_result:
            print(f"Traceback:\n{pred_result['traceback']}")
        sys.exit(1)

    target_mean = pred_result.get("target_mean", 0)
    background_mean = pred_result.get("background_mean", 0)
    log_gap = pred_result.get("log_gap", 0)

    print(f"Target activity: {target_mean:.4f}")
    print(f"Background activity: {background_mean:.4f}")
    print(f"Log-gap: {log_gap:.4f}")

    # Save metadata
    metadata = {
        "target_celltype": "midbrain hindbrain boundary",
        "timepoint": "16hpf",
        "objective_mode": "log_gap",
        "element_length": 200,
        "max_iterations": 100,
        "final_score": final_score,
        "optimized_sequence": optimized_seq,
        "prediction": {
            "target_mean": target_mean,
            "background_mean": background_mean,
            "log_gap": log_gap,
            "per_celltype": pred_result.get("per_celltype", {}),
        },
        "timestamp": datetime.now().isoformat(),
        "job_id": "$SLURM_JOB_ID",
    }

    metadata_file = output_dir / "metadata.json"
    with open(metadata_file, 'w') as f:
        json.dump(metadata, f, indent=2)
    print(f"\nSaved metadata to: {metadata_file}")

    print(f"\n=== All results in: {output_dir} ===")
    return 0

if __name__ == "__main__":
    sys.exit(main())
PYEOF

EXIT_CODE=$?

echo ""
echo "=== Design Complete ==="
echo "Exit code: $EXIT_CODE"
echo "Output directory: $OUTPUT_DIR"
echo "Timestamp: $(date)"

exit $EXIT_CODE
