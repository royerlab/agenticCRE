#!/bin/bash
#SBATCH --job-name=agenticcre
#SBATCH --partition=gpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --gpus=1
#SBATCH --mem=32G
#SBATCH --time=2:00:00
#SBATCH --output=logs/agenticcre_%j.out
#SBATCH --error=logs/agenticcre_%j.err

# ============================================================================
# AgenticCRE SLURM Execution Script
# ============================================================================
#
# Usage:
#   sbatch scripts/slurm/slurm_decima.sh --action predict --sequence "ATCG..."
#   sbatch scripts/slurm/slurm_decima.sh --action optimize --target myotome --timepoint 16hpf
#   sbatch scripts/slurm/slurm_decima.sh --action list-celltypes --timepoint 16hpf
#   sbatch scripts/slurm/slurm_decima.sh --action pipeline --goal "design myotome enhancer"
#
# Actions:
#   predict         - Predict activity for a sequence
#   optimize        - Optimize sequence for cell type specificity
#   filter-tasks    - Filter tasks by cell type
#   list-celltypes  - List available cell types
#   pipeline        - Run full design pipeline
#
# ============================================================================

# Load required modules
module load cuda/12.1 2>/dev/null || true
module load python/3.11 2>/dev/null || true

# Activate conda environment if available
if command -v conda &> /dev/null; then
    source "$(conda info --base)/etc/profile.d/conda.sh"
    conda activate agenticcre 2>/dev/null || conda activate gReLu 2>/dev/null || true
fi

# Checkpoint directory. There is deliberately no built-in path: a default
# that cannot resolve turns an unconfigured run into a run configured wrong,
# which fails later and reads as a model problem. Set DECIMA_CHECKPOINT_DIR.
if [ -z "${DECIMA_CHECKPOINT_DIR:-}" ]; then
    echo "DECIMA_CHECKPOINT_DIR is not set; point it at the Decima checkpoint directory (see docs/reference/DATA.md)"
    exit 1
fi
export DECIMA_CHECKPOINT_DIR

# Parse command line arguments
ACTION=""
SEQUENCE=""
TARGET_CELLTYPE=""
TIMEPOINT="16hpf"
MAX_ITERATIONS=50
GOAL=""
OUTPUT_DIR="results"
VERBOSE="true"

while [[ $# -gt 0 ]]; do
    case $1 in
        --action)
            ACTION="$2"
            shift 2
            ;;
        --sequence)
            SEQUENCE="$2"
            shift 2
            ;;
        --target|--target-celltype)
            TARGET_CELLTYPE="$2"
            shift 2
            ;;
        --timepoint)
            TIMEPOINT="$2"
            shift 2
            ;;
        --max-iterations)
            MAX_ITERATIONS="$2"
            shift 2
            ;;
        --goal)
            GOAL="$2"
            shift 2
            ;;
        --output-dir)
            OUTPUT_DIR="$2"
            shift 2
            ;;
        --quiet)
            VERBOSE="false"
            shift
            ;;
        *)
            echo "Unknown option: $1"
            exit 1
            ;;
    esac
done

# Validate action
if [[ -z "$ACTION" ]]; then
    echo "Error: --action is required"
    echo "Valid actions: predict, optimize, filter-tasks, list-celltypes, pipeline"
    exit 1
fi

# Create output directory
mkdir -p "$OUTPUT_DIR"
mkdir -p logs

# Log job info
echo "=============================================="
echo "AgenticCRE Job Started"
echo "=============================================="
echo "Job ID: $SLURM_JOB_ID"
echo "Node: $SLURM_NODELIST"
echo "Action: $ACTION"
echo "Timestamp: $(date)"
echo "Checkpoint: $DECIMA_CHECKPOINT_DIR"
echo "=============================================="

# Run action
case $ACTION in
    predict)
        if [[ -z "$SEQUENCE" ]]; then
            echo "Error: --sequence is required for predict action"
            exit 1
        fi
        python3 -c "
from agenticcre.sdk.tools.decima_tools import decima_predict
import json

result = decima_predict(
    sequence='$SEQUENCE'
)

print('=== Prediction Results ===')
print(f'Mean activity: {result[\"mean\"]:.4f}')
print(f'Max activity: {result[\"max\"]:.4f}')
print(f'Min activity: {result[\"min\"]:.4f}')
print(f'Std: {result[\"std\"]:.4f}')
print(f'Num tasks: {result[\"num_tasks\"]}')

# Save to file
with open('$OUTPUT_DIR/predict_result.json', 'w') as f:
    json.dump(result, f, indent=2)
print(f'Results saved to $OUTPUT_DIR/predict_result.json')
"
        ;;

    optimize)
        if [[ -z "$TARGET_CELLTYPE" ]]; then
            echo "Error: --target-celltype is required for optimize action"
            exit 1
        fi
        python3 -c "
from agenticcre.sdk.tools.decima_tools import decima_optimize
import json

print('Starting optimization for $TARGET_CELLTYPE at $TIMEPOINT...')
print('Max iterations: $MAX_ITERATIONS')

result = decima_optimize(
    target_celltype='$TARGET_CELLTYPE',
    timepoint='$TIMEPOINT',
    max_iterations=$MAX_ITERATIONS,
    verbose=$VERBOSE
)

print('\\n=== Optimization Results ===')
print(f'Best sequence: {result[\"best_sequence\"]}')
print(f'Best score: {result[\"best_score\"]:.4f}')
print(f'Start score: {result[\"start_score\"]:.4f}')
print(f'Improvement: {result[\"improvement\"]:.4f}')
print(f'Iterations: {result[\"num_iterations\"]}')
print(f'Converged: {result[\"converged\"]}')
print(f'Target mean: {result[\"target_mean\"]:.4f}')
print(f'Background mean: {result[\"background_mean\"]:.4f}')

# Save to file
output_file = '$OUTPUT_DIR/optimize_${TARGET_CELLTYPE}_${TIMEPOINT}.json'
with open(output_file, 'w') as f:
    json.dump(result, f, indent=2)
print(f'\\nResults saved to {output_file}')

# Save sequence to text file
seq_file = '$OUTPUT_DIR/optimize_${TARGET_CELLTYPE}_${TIMEPOINT}_sequence.txt'
with open(seq_file, 'w') as f:
    f.write(result['best_sequence'])
print(f'Sequence saved to {seq_file}')
"
        ;;

    filter-tasks)
        if [[ -z "$TARGET_CELLTYPE" ]]; then
            echo "Error: --target-celltype is required for filter-tasks action"
            exit 1
        fi
        python3 -c "
from agenticcre.sdk.tools.decima_tools import decima_filter_tasks
import json

result = decima_filter_tasks(
    target_celltype='$TARGET_CELLTYPE',
    timepoint='$TIMEPOINT'
)

print('=== Filter Tasks Results ===')
print(f'Target count: {result[\"target_count\"]}')
print(f'Background count: {result[\"background_count\"]}')
print(f'Target cell types: {result[\"target_celltypes\"]}')
print(f'Timepoint: {result[\"timepoint\"]}')

# Save to file
with open('$OUTPUT_DIR/filter_tasks_result.json', 'w') as f:
    json.dump(result, f, indent=2)
print(f'Results saved to $OUTPUT_DIR/filter_tasks_result.json')
"
        ;;

    list-celltypes)
        python3 -c "
from agenticcre.sdk.tools.decima_tools import decima_list_celltypes
import json

result = decima_list_celltypes(timepoint='$TIMEPOINT')

print(f'=== Cell Types at $TIMEPOINT ({result[\"count\"]} total) ===')
for ct in result['celltypes']:
    print(f'  - {ct}')

# Save to file
with open('$OUTPUT_DIR/celltypes_$TIMEPOINT.json', 'w') as f:
    json.dump(result, f, indent=2)
print(f'\\nResults saved to $OUTPUT_DIR/celltypes_$TIMEPOINT.json')
"
        ;;

    pipeline)
        if [[ -z "$GOAL" ]]; then
            echo "Error: --goal is required for pipeline action"
            exit 1
        fi
        if [[ -z "$ANTHROPIC_API_KEY" ]]; then
            echo "Error: ANTHROPIC_API_KEY environment variable is required for pipeline action"
            exit 1
        fi
        python3 -c "
from agenticcre.sdk.client import AgenticCREClient
import json

print('Starting CRE design pipeline...')
print('Goal: $GOAL')

client = AgenticCREClient(
    organism='zebrafish',
    verbose=$VERBOSE
)

result = client.design('$GOAL')

print('\\n=== Pipeline Results ===')
print(f'Sequence: {result.sequence}')
print(f'Specificity: {result.specificity_score:.4f}')
print(f'Status: {result.status}')

# Save full results
output_file = '$OUTPUT_DIR/pipeline_result.json'
with open(output_file, 'w') as f:
    json.dump({
        'sequence': result.sequence,
        'specificity_score': result.specificity_score,
        'target_mean': result.target_mean,
        'background_mean': result.background_mean,
        'improvement': result.improvement,
        'status': result.status,
        'reasoning_trace': result.reasoning_trace
    }, f, indent=2)
print(f'\\nResults saved to {output_file}')
"
        ;;

    *)
        echo "Error: Unknown action '$ACTION'"
        echo "Valid actions: predict, optimize, filter-tasks, list-celltypes, pipeline"
        exit 1
        ;;
esac

echo ""
echo "=============================================="
echo "Job Completed: $(date)"
echo "=============================================="
