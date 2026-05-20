#!/usr/bin/env bash
# Record a conference-quality demo video using asciinema.
#
# Usage:
#   ./scripts/demo/record_conference_demo.sh mhb
#   ./scripts/demo/record_conference_demo.sh adaxial
#   ./scripts/demo/record_conference_demo.sh mhb --speed 5
#
# Output:
#   videos/{celltype}_demo.cast
#
# Then convert to MP4:
#   python scripts/cast_to_mp4.py videos/mhb_demo.cast videos/mhb_demo.mp4 --resolution 1080p --fps 15

set -euo pipefail

CELLTYPE="${1:?Usage: $0 <mhb|adaxial> [--speed N]}"
SPEED="${2:---speed}"
SPEED_VAL="${3:-3}"

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

# Conference-quality terminal size: 150x38 (fills 1920x1080 at font 20)
export COLUMNS=150
export LINES=38

# Output directory
mkdir -p "$PROJECT_ROOT/videos"
CAST_FILE="$PROJECT_ROOT/videos/${CELLTYPE}_demo.cast"

echo "Recording demo for: ${CELLTYPE}"
echo "Output: ${CAST_FILE}"
echo "Terminal: ${COLUMNS}x${LINES}"
echo ""

# Check asciinema is available
if ! command -v asciinema &>/dev/null; then
    echo "ERROR: asciinema not found. Install with: pip install asciinema"
    exit 1
fi

# Record with asciinema
# --idle-time-limit: cap idle gaps to 2s (keeps video tight)
# --cols/--rows: force terminal size
asciinema rec \
    --cols "$COLUMNS" \
    --rows "$LINES" \
    --idle-time-limit 2 \
    --title "AgenticCRE Demo: ${CELLTYPE^^} Promoter Design" \
    --command "source /etc/profile.d/modules.sh 2>/dev/null || true; module load anaconda 2>/dev/null; module load data.science 2>/dev/null; conda activate gReLu 2>/dev/null; cd $PROJECT_ROOT && python scripts/demo/demo_full_flow.py --celltype ${CELLTYPE} ${SPEED} ${SPEED_VAL}" \
    "$CAST_FILE"

echo ""
echo "Recording saved: ${CAST_FILE}"
echo ""
echo "To convert to MP4:"
echo "  python scripts/cast_to_mp4.py ${CAST_FILE} videos/${CELLTYPE}_demo.mp4 --resolution 1080p --fps 15"
