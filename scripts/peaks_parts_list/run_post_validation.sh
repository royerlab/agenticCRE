#!/bin/bash
# Post-validation analysis: per-tissue 2-panel Pareto + per-timepoint log-gap.
# Skips tissues that lack one of the validation CSVs (still being computed).
#
# Usage:
#   bash scripts/peaks_parts_list/run_post_validation.sh
#   bash scripts/peaks_parts_list/run_post_validation.sh tissue1 tissue2 ...

set -e
REPO_DIR="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$REPO_DIR"

if [ "$#" -ge 1 ]; then
    TISSUES=("$@")
else
    TISSUES=(midbrain_hindbrain_boundary epidermis neural_crest hemangioblasts \
             hindbrain optic_cup hatching_gland)
fi

source /etc/profile
module load anaconda
module load data.science
set +e; conda activate gReLu; set -e
export LD_LIBRARY_PATH="$CONDA_PREFIX/lib:${LD_LIBRARY_PATH:-}"
# Same V3-schema PYTHONPATH override as the SLURM script. The V3 DanioCell task
# schema is supported by this repo's src; override AGENTICCRE_SRC_OVERRIDE to
# point elsewhere (e.g. a worktree holding a different schema).
export PYTHONPATH="${AGENTICCRE_SRC_OVERRIDE:-$REPO_DIR/src}:${PYTHONPATH:-}"

for t in "${TISSUES[@]}"; do
    z=results/peaks-parts-list/$t/decima_validation_zebrahub.csv
    d=results/peaks-parts-list/$t/decima_validation_daniocell.csv
    if [[ ! -f "$z" || ! -f "$d" ]]; then
        echo "SKIP $t  (missing one of $z $d)"
        continue
    fi
    echo "============================================================"
    echo "POST-PROCESS: $t"
    echo "============================================================"

    # 09: 2-panel Pareto
    python scripts/peaks_parts_list/09_pareto_compare_models.py --tissue "$t" || true

    # 08: per-timepoint per-peak log-gap (both models)
    python scripts/peaks_parts_list/08_logap_by_timepoint.py --tissue "$t" --decima-version zebrahub || true
    python scripts/peaks_parts_list/08_logap_by_timepoint.py --tissue "$t" --decima-version daniocell || true
done

echo
echo "============================================================"
echo "Cross-tissue summary"
echo "============================================================"
python scripts/peaks_parts_list/10_cross_tissue_summary.py

echo "Done."
