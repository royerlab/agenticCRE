#!/bin/bash
# Convert asciinema .cast file to MP4 video
#
# Usage:
#   ./scripts/cast_to_mp4.sh videos/muscle_enhancer_demo_fast.cast
#   ./scripts/cast_to_mp4.sh videos/muscle_enhancer_demo_detailed.cast
#
# Requirements:
#   - agg (https://github.com/asciinema/agg)
#   - ffmpeg

set -e

if [ $# -eq 0 ]; then
    echo "Usage: $0 <input.cast> [output.mp4]"
    echo ""
    echo "Converts asciinema .cast file to MP4 video"
    exit 1
fi

INPUT_CAST="$1"
if [ ! -f "$INPUT_CAST" ]; then
    echo "Error: File not found: $INPUT_CAST"
    exit 1
fi

# Derive output filename from input if not specified
if [ $# -ge 2 ]; then
    OUTPUT_MP4="$2"
else
    OUTPUT_MP4="${INPUT_CAST%.cast}.mp4"
fi

GIF_TEMP="${INPUT_CAST%.cast}.gif"

# Check dependencies
AGG_PATH="${HOME}/.local/bin/agg"
if [ ! -x "$AGG_PATH" ]; then
    echo "Error: agg not found at $AGG_PATH"
    echo "Download from: https://github.com/asciinema/agg/releases"
    exit 1
fi

if ! command -v ffmpeg &> /dev/null; then
    echo "Error: ffmpeg not found"
    exit 1
fi

echo "========================================"
echo "Converting .cast to MP4"
echo "========================================"
echo "Input:  $INPUT_CAST"
echo "Output: $OUTPUT_MP4"
echo ""

# Step 1: Convert .cast to GIF using agg
echo "Step 1: Converting to GIF..."
"$AGG_PATH" "$INPUT_CAST" "$GIF_TEMP" \
    --font-size 14 \
    --theme monokai \
    --cols 120 \
    --rows 40

# Check if GIF was created
if [ ! -f "$GIF_TEMP" ]; then
    echo "Error: Failed to create GIF"
    exit 1
fi

echo "  Created: $GIF_TEMP ($(du -h "$GIF_TEMP" | cut -f1))"

# Step 2: Convert GIF to MP4 using ffmpeg
echo "Step 2: Converting GIF to MP4..."
ffmpeg -y -i "$GIF_TEMP" \
    -movflags faststart \
    -pix_fmt yuv420p \
    -vf "scale=trunc(iw/2)*2:trunc(ih/2)*2" \
    "$OUTPUT_MP4" 2>/dev/null

# Check if MP4 was created
if [ ! -f "$OUTPUT_MP4" ]; then
    echo "Error: Failed to create MP4"
    exit 1
fi

echo "  Created: $OUTPUT_MP4 ($(du -h "$OUTPUT_MP4" | cut -f1))"

# Clean up GIF (optional - comment out to keep)
echo "Step 3: Cleaning up..."
rm -f "$GIF_TEMP"
echo "  Removed temporary GIF"

echo ""
echo "========================================"
echo "Conversion complete!"
echo "========================================"
echo ""
echo "Output: $OUTPUT_MP4"
echo ""
echo "To play: ffplay $OUTPUT_MP4"
