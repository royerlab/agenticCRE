#!/bin/bash
# Submit the SI-3 replication matrix: 5 optimizers x 5 shared start sequences.
#
# PRINTS the sbatch commands and exits. Pass --submit to actually queue them.
# 25 runs is roughly 78 GPU-hours, so the default is deliberately inert.
#
#   ./submit_jobs.sh                      # show what would be submitted
#   ./submit_jobs.sh --submit             # queue all 25
#   ./submit_jobs.sh --submit --method ism --start 0    # queue one cell
#   ./submit_jobs.sh --submit --budget 1800 --method ism --start 0 \
#        --time 00:30:00 --tag dryrun     # the section-6 dry-run gate
#   ./submit_jobs.sh --submit --method ledidi --start 0 --time 00:30:00 \
#        --tag dryrun --extra "--ledidi-max-iter 30 --ledidi-early-stop 100"
set -euo pipefail

# Repo-relative. Previously this hardcoded the agenticCRE-mhb-optimizer-benchmark
# worktree, so running it from any other worktree silently ran that one's code.
BENCH="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WT="$(cd "$BENCH/../.." && pwd)"
OUTROOT="$BENCH/outputs"
STARTS="$BENCH/sequences/si3_start_sequences.fasta"

SCAFFOLD=real
BUDGET=60000
SUBMIT=0
ONLY_METHOD=""
ONLY_START=""
TAG=""
TIME_OVERRIDE=""
EXTRA=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --submit)   SUBMIT=1; shift ;;
    --scaffold) SCAFFOLD="$2"; shift 2 ;;
    --budget)   BUDGET="$2"; shift 2 ;;
    --method)   ONLY_METHOD="$2"; shift 2 ;;
    --start)    ONLY_START="$2"; shift 2 ;;
    --tag)      TAG="$2"; shift 2 ;;
    --time)     TIME_OVERRIDE="$2"; shift 2 ;;
    # Passed straight to run_optimizer.py. Used by the dry-run gate to shorten a
    # gradient arm (--max-iter / --ledidi-max-iter); the 25-run matrix never sets it.
    --extra)    EXTRA="$2"; shift 2 ;;
    *) echo "unknown flag: $1" >&2; exit 2 ;;
  esac
done

[[ -f "$STARTS" ]] || { echo "missing start FASTA: $STARTS" >&2; exit 1; }

METHODS=(ism sa adalead fastseqprop_ste ledidi)
[[ -n "$ONLY_METHOD" ]] && METHODS=("$ONLY_METHOD")
INDICES=(0 1 2 3 4)
[[ -n "$ONLY_START" ]] && INDICES=("$ONLY_START")

# Right-sized from seff on this exact workload (slurm-resources.md, 2026-08-12):
# a 32,000-call SA peaked at 0.93 GB and a 60,000-call AdaLead at 1.60 GB, both
# on 8 G. CPU efficiency sits near 50% on 2 cores because the work is GPU-bound
# with one busy host thread; the second core serves the dataloader.
CPUS=2
MEM=8G
# Discrete methods spend ~5 h at 60,000 calls, so the old 01:00:00 truncated
# them. Gradient methods finish in minutes and keep the shorter wall.
TIME_DISCRETE=08:00:00
TIME_GRADIENT=01:00:00

n=0
for m in "${METHODS[@]}"; do
  case "$m" in
    fastseqprop_ste|fastseqprop_gumbel|ledidi) TIME="$TIME_GRADIENT" ;;
    *) TIME="$TIME_DISCRETE" ;;
  esac
  [[ -n "$TIME_OVERRIDE" ]] && TIME="$TIME_OVERRIDE"
  for i in "${INDICES[@]}"; do
    name="${m}_${SCAFFOLD}_s${i}${TAG:+_$TAG}"
    out="$OUTROOT/$name"
    n=$((n + 1))

    # genomepy builds a diskcache sqlite store at import; ~/.cache is symlinked
    # to Lustre, which has no POSIX file locking, so concurrent GPU jobs corrupt
    # it. Job 35403325 died in 69 s on "locking protocol". Per-job cache dir.
    cmd="export XDG_CACHE_HOME=\"\${TMPDIR:-/tmp}/agenticcre_cache_\${SLURM_JOB_ID}\" && \
mkdir -p \"\$XDG_CACHE_HOME\" && \
cd $WT && source scripts/activate_grelu.sh && \
export AGENTICCRE_EXECUTION_MODE=direct && \
python $BENCH/run_optimizer.py --method $m --scaffold $SCAFFOLD \
--start-fasta $STARTS --start-index $i --budget $BUDGET --outdir $out${TAG:+ --tag $TAG}${EXTRA:+ $EXTRA}"

    # gpu-i-1 is a pro6000 / Blackwell sm_120 card. gReLu's torch cu124 has no
    # kernel for it and dies with "no kernel image is available".
    sb=(sbatch --job-name="si3_${name}"
        --partition=gpu --gres=gpu:1 --exclude=gpu-i-1
        --cpus-per-task=$CPUS --mem=$MEM --time="$TIME"
        --output="$out/slurm_%j.out"
        --wrap="$cmd")

    if [[ $SUBMIT -eq 1 ]]; then
      mkdir -p "$out"
      "${sb[@]}"
    else
      printf '%s\n\n' "[$n] ${sb[*]}"
    fi
  done
done

if [[ $SUBMIT -eq 1 ]]; then
  squeue -u "$USER" -o '%.18i %.20j %.8T %.10M %.6D %R'
else
  echo "DRY RUN: $n job(s) not submitted. Re-run with --submit."
fi
