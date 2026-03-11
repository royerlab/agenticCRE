#!/bin/bash
# Wrapper script to run muscle enhancer design with correct environment

set -e

echo "Setting up environment..."
source /etc/profile.d/modules.sh
module load anaconda
module load data.science
conda activate sc_rapids

echo "Running muscle enhancer design..."
echo ""

python scripts/design/design_muscle_enhancer.py

echo ""
echo "Done!"
