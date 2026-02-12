#!/bin/bash
# Record AgenticCRE demo video with matplotlib support
#
# Usage:
#   ./scripts/record_demo.sh --speed 5 --output muscle_demo_fast
#   ./scripts/record_demo.sh --speed 2 --output muscle_demo_detailed
#
# Requirements:
#   - asciinema (pip install asciinema)
#   - xvfb-run (for matplotlib support without display)
#
# Output Format:
#   - 16:9 aspect ratio (120 cols x 34 rows) for Keynote/PowerPoint compatibility
#   - Renders to ~1280x720 or higher resolution MP4

set -e

# Defaults
SPEED=5
OUTPUT_NAME="muscle_enhancer_demo"
REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VIDEOS_DIR="$REPO_ROOT/videos"

# 16:9 terminal dimensions (optimized for presentations)
TERM_COLS=120
TERM_ROWS=34

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --speed) SPEED="$2"; shift 2 ;;
        --output) OUTPUT_NAME="$2"; shift 2 ;;
        --cols) TERM_COLS="$2"; shift 2 ;;
        --rows) TERM_ROWS="$2"; shift 2 ;;
        -h|--help)
            echo "Usage: $0 [--speed N] [--output NAME] [--cols N] [--rows N]"
            echo ""
            echo "Options:"
            echo "  --speed N     Demo playback speed multiplier (default: 5)"
            echo "  --output NAME Output filename without extension (default: muscle_enhancer_demo)"
            echo "  --cols N      Terminal columns (default: 120 for 16:9)"
            echo "  --rows N      Terminal rows (default: 34 for 16:9)"
            exit 0
            ;;
        *) echo "Unknown option: $1"; exit 1 ;;
    esac
done

# Create videos directory
mkdir -p "$VIDEOS_DIR"

echo "========================================"
echo "AgenticCRE Demo Recording (16:9)"
echo "========================================"
echo "Speed: ${SPEED}x"
echo "Terminal: ${TERM_COLS}x${TERM_ROWS} (16:9 aspect ratio)"
echo "Output: $VIDEOS_DIR/${OUTPUT_NAME}.cast"
echo ""

# Activate conda environment
echo "Activating conda environment..."
module load anaconda 2>/dev/null || true
module load data.science 2>/dev/null || true
source "$(conda info --base)/etc/profile.d/conda.sh" 2>/dev/null || true
conda activate gReLu 2>/dev/null || true

# Check dependencies
if ! command -v asciinema &> /dev/null; then
    echo "Error: asciinema not found. Install with: pip install asciinema"
    exit 1
fi

# Go to repo root
cd "$REPO_ROOT"

# Set matplotlib backend for headless operation
export MPLBACKEND=Agg

# Set terminal size for 16:9 aspect ratio
export COLUMNS=$TERM_COLS
export LINES=$TERM_ROWS

# Record with asciinema + xvfb for matplotlib
# Note: We set cols/rows explicitly for 16:9 aspect ratio
echo "Starting recording..."
echo ""

asciinema rec "$VIDEOS_DIR/${OUTPUT_NAME}.cast" \
    --cols $TERM_COLS \
    --rows $TERM_ROWS \
    --command "stty cols $TERM_COLS rows $TERM_ROWS; xvfb-run -a python -m agenticcre.cli.main design --demo --demo-speed $SPEED 'Design a muscle-specific enhancer for zebrafish at 16hpf'" \
    --title "AgenticCRE: Muscle Enhancer Design (${SPEED}x speed)" \
    --idle-time-limit 3 \
    --overwrite

echo ""
echo "========================================"
echo "Recording complete!"
echo "========================================"
echo ""
echo "Output: $VIDEOS_DIR/${OUTPUT_NAME}.cast"
echo "Format: ${TERM_COLS}x${TERM_ROWS} (16:9 aspect ratio)"
echo ""
echo "To play back locally:"
echo "  asciinema play $VIDEOS_DIR/${OUTPUT_NAME}.cast"
echo ""
echo "To convert to MP4:"
echo "  python scripts/cast_to_mp4.py $VIDEOS_DIR/${OUTPUT_NAME}.cast $VIDEOS_DIR/${OUTPUT_NAME}.mp4"
