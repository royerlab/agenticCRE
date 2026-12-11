#!/bin/bash
# End-to-end pipeline for one tissue: forward-pass through every requested
# Decima checkpoint, then run all post-validation analyses.
#
# Step sequence:
#   for v in $VERSIONS: sbatch --wait submit_validation.sh --tissue $T --decima-version $v
#   bash run_post_validation.sh $T   # → 09 + 08 (× both versions) + 10 cross-tissue
#
# Usage:
#   bash scripts/peaks_parts_list/run_tissue_full.sh <tissue> [zebrahub] [daniocell]
#
# Defaults: both versions if none specified. The pre-pipeline steps (01 + 02)
# must already have been run for the tissue (so candidates.csv and seeds.json
# exist); run the numbered scripts 01 and 02 in scripts/peaks_parts_list/ first.

set -e

TISSUE="${1:?Usage: $0 <tissue_name> [version ...]}"
shift || true
if [ "$#" -ge 1 ]; then
    VERSIONS=("$@")
else
    VERSIONS=(zebrahub daniocell)
fi

REPO_DIR="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$REPO_DIR"

echo "=== run_tissue_full.sh: $TISSUE  versions=[${VERSIONS[*]}] ==="

for v in "${VERSIONS[@]}"; do
    echo
    echo "--- Forward-pass: $TISSUE / $v ---"
    sbatch --wait scripts/peaks_parts_list/submit_validation.sh \
        --tissue "$TISSUE" --decima-version "$v"
done

echo
echo "--- Post-validation analyses for $TISSUE ---"
bash scripts/peaks_parts_list/run_post_validation.sh "$TISSUE"

echo
echo "=== Done: $TISSUE ==="
