#!/bin/bash
# Submit the 3 matched optimizer runs (FastSeqProp-STE, FastSeqProp-Gumbel, Ledidi)
# as GPU jobs. ISM/SA/AdaLead are reused (not re-run).
set -euo pipefail

WT=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-mhb-optimizer-benchmark
BENCH="$WT/analysis/mhb-optimizer-benchmark"
mkdir -p "$BENCH/outputs"

for m in fastseqprop_ste fastseqprop_gumbel ledidi; do
  out="$BENCH/outputs/$m"
  mkdir -p "$out"
  # Exclude gpu-i-1 (pro6000 / Blackwell sm_120): gReLu's torch cu124 supports
  # only <=sm_90, so it has no CUDA kernel for that card ("no kernel image").
  sbatch --job-name="mhbopt_${m}" \
         --partition=gpu --gres=gpu:1 --exclude=gpu-i-1 --cpus-per-task=4 --mem=32G --time=01:00:00 \
         --output="$out/slurm_%j.out" \
         --wrap="cd $WT && source scripts/activate_grelu.sh && export AGENTICCRE_EXECUTION_MODE=direct && python $BENCH/run_optimizer.py --method ${m} --outdir ${out}"
done

squeue -u "$USER" -o '%.18i %.16j %.8T %.10M %.6D %R'
