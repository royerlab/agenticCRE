#!/usr/bin/env bash
# Make a hang leave evidence, instead of leaving you to infer one.
#
#   scripts/run4-triage/hang_probe.sh <pid> <outdir> [interval_s]
#
# Two of three Phase D pilot cells died blocked on a sub-agent delegation. X3 held
# a GPU for 6h and used 6 MINUTES of CPU. That number alone cannot tell you which
# of two things happened, because both look identical from outside:
#
#   (a) DEADLOCK  — a future/await that will never be satisfied
#   (b) SLOW WORK — waiting on API round-trips, which also burns ~0 CPU
#
# What distinguishes them is the stack. This samples three things on a timer:
#   * py-spy dump  -- the actual Python frames, including which await is parked
#   * CPU time     -- from /proc/<pid>/stat, so "flat" is measured, not guessed
#   * thread count -- a deadlock usually pins threads; slow work does not
#
# Run it beside a suspect cell. It is read-only and cannot perturb the run.
set -uo pipefail
PID="${1:?usage: hang_probe.sh <pid> <outdir> [interval]}"
OUT="${2:?}"; INT="${3:-120}"
mkdir -p "$OUT"
LOG="$OUT/hang_probe.log"

clk=$(getconf CLK_TCK)
prev=""
echo "[probe] pid=$PID out=$OUT interval=${INT}s clk=$clk" | tee -a "$LOG"

while kill -0 "$PID" 2>/dev/null; do
  ts=$(date +%Y%m%dT%H%M%S)
  # --- CPU time, measured not inferred -------------------------------------
  read -r -a f < /proc/$PID/stat 2>/dev/null || break
  ut=${f[13]}; st=${f[14]}; th=${f[19]}
  cpu=$(( (ut + st) / clk ))
  delta="n/a"
  [ -n "$prev" ] && delta=$(( cpu - prev ))
  prev=$cpu
  printf '%s cpu_total=%ss cpu_delta=%ss threads=%s\n' "$ts" "$cpu" "$delta" "$th" | tee -a "$LOG"

  # --- the stack: this is the evidence that actually names the cause --------
  if command -v py-spy >/dev/null 2>&1; then
    py-spy dump --pid "$PID" --locals > "$OUT/stack_$ts.txt" 2>&1 \
      && echo "  stack -> $OUT/stack_$ts.txt" | tee -a "$LOG" \
      || echo "  py-spy dump failed (see $OUT/stack_$ts.txt)" | tee -a "$LOG"
  fi

  # A flat CPU delta across two consecutive samples is the signature worth
  # shouting about: the process is alive, holding a GPU, and doing nothing.
  if [ "$delta" != "n/a" ] && [ "$delta" -eq 0 ]; then
    echo "  *** ZERO CPU over ${INT}s — parked, not working. Read the stack above. ***" | tee -a "$LOG"
  fi
  sleep "$INT"
done
echo "[probe] pid $PID gone" | tee -a "$LOG"
