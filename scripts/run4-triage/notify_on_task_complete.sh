#!/usr/bin/env bash
# Email one message per completed CRE-DesignBench cell, all in one thread.
#
#   RUN4_OUT=<results dir> RUN4_TO=you@lab.org scripts/run4-triage/notify_on_task_complete.sh &
#
# Watches for the DONE / FAILED sentinels the runner writes, and for each cell it
# has not yet reported, sends a mail carrying the numbers a reader needs to act:
# verdict, cost, wall clock, and the seff resource efficiency that says whether the
# next submission should ask for less.
#
# DONE is written last and only on a clean finish, so a sentinel is safe to trust.
# A .notified marker beside it makes this idempotent: restarting the watcher does
# not re-mail cells already reported.
set -uo pipefail

OUT="${RUN4_OUT:?set RUN4_OUT to the run directory}"
TO="${RUN4_TO:?set RUN4_TO to the recipient}"
SUBJECT="${RUN4_SUBJECT:-CRE-DesignBench Run4 (Phase D)}"
THREAD="${RUN4_THREAD:-$OUT/.email-report-thread}"
SEND="/home/yang-joon.kim/.claude/plugins/cache/yangjun9095-plugins/email-report/1.0.0/scripts/send_report_email.py"
INT="${RUN4_POLL:-60}"

mkdir -p "$OUT"

jf() {  # jf <file> <jq filter> <default>
  [ -f "$1" ] && jq -r "$2 // \"$3\"" "$1" 2>/dev/null || echo "$3"
}

report_one() {
  local sent="$1" cell task rep meta body status verdict cost wall jobid node turns
  cell="$(dirname "$sent")"
  rep="$(basename "$cell")"
  task="$(basename "$(dirname "$cell")")"
  meta="$cell/run_meta.json"
  status="$(basename "$sent")"

  # run_meta.json carries status/cost/wall/node/job; the verdict and the commit
  # live in trace.json. Verified against a real Run3 cell: reading them from
  # run_meta gives "unknown" and "?" for every task.
  local trace="$cell/trace.json"
  # Verified against a real cell: the verdict is nested under schema_output, not
  # at the top level of trace.json, and not in run_meta.json at all.
  verdict="$(jf "$trace" '.schema_output.feasibility_verdict // .feasibility_verdict' unknown)"
  runstat="$(jf "$meta" '.status' '?')"
  cost="$(jf "$meta" '.total_cost_usd' '?')"
  wall="$(jf "$meta" '.wall_seconds' '?')"
  jobid="$(jf "$meta" '.slurm_job_id' '')"
  node="$(jf "$meta" '.node' '?')"
  turns="$(jf "$meta" '.num_turns' '?')"
  ncalls="$(jf "$meta" '.n_tool_calls' '?')"
  commit="$(jf "$trace" '.run_metadata.harness_commit' "$(jf "$meta" '.harness_commit' '?')")"
  model="$(jf "$meta" '.model' '?')"
  schemaok="$(jf "$meta" '.schema_valid' '?')"

  body="$(mktemp)"
  {
    if [ "$status" = "DONE" ]; then
      printf '%s %s finished cleanly.\n\n' "$task" "$rep"
    else
      printf '%s %s FAILED. This is the headline, not a footnote.\n\n' "$task" "$rep"
    fi
    printf 'status       %s\n' "$runstat"
    printf 'verdict      %s\n' "$verdict"
    printf 'schema_valid %s\n' "$schemaok"
    printf 'cost         $%s\n' "$cost"
    printf 'wall         %s s\n' "$wall"
    printf 'turns        %s   tool calls %s\n' "$turns" "$ncalls"
    printf 'model        %s\n' "$model"
    printf 'node         %s\n' "$node"
    printf 'commit       %s\n' "$commit"
    printf '\n'
    # seff is the whole reason to mail per task: it says whether the next
    # submission should ask for less memory or less time.
    if [ -n "$jobid" ] && command -v seff >/dev/null 2>&1; then
      printf 'RESOURCE EFFICIENCY (seff %s)\n' "$jobid"
      seff "$jobid" 2>/dev/null | sed 's/^/  /' || printf '  seff returned nothing\n'
      printf '\n'
    fi
    if [ -s "$cell/final_text.txt" ]; then
      printf 'ANSWER, first 900 chars\n'
      # Character-safe truncation. `head -c` splits a multi-byte codepoint and the
      # sender then dies with UnicodeDecodeError -- observed on a real cell whose
      # answer contained an en dash at the cut point.
      python3 -c "
import sys, io
t = io.open(sys.argv[1], encoding='utf-8', errors='replace').read()[:900]
sys.stdout.write('\\n'.join('  ' + l for l in t.splitlines()))
" "$cell/final_text.txt"
      printf '\n\n'
    fi
    for f in run_meta.json final_text.txt design_result.json; do
      [ -e "$cell/$f" ] && printf 'artifact     %s\n' "$cell/$f"
    done
    printf '\nAll artifacts, logs and reasoning traces: %s\n' "$cell"
    printf 'Run root:                                  %s\n' "$OUT"
  } > "$body"

  # RUN4_DRYRUN=1 builds and sizes the message without sending, so the notifier
  # can be checked against a finished run before a live one depends on it.
  python3 "$SEND" --to "$TO" --subject "$SUBJECT" \
    --stage "$task $rep $status" --body-file "$body" --thread-file "$THREAD" \
    ${RUN4_DRYRUN:+--dry-run} 2>&1 | tail -1
  if [ -n "${RUN4_DRYRUN:-}" ]; then
    echo "----- body that would be sent -----"; cat "$body"; echo "-----------------------------------"
  fi
  rm -f "$body"
  : > "$sent.notified"
}

echo "[notify] watching $OUT -> $TO (poll ${INT}s, thread $THREAD)"
while true; do
  while IFS= read -r s; do
    [ -e "$s.notified" ] && continue
    report_one "$s"
  done < <(find "$OUT" -mindepth 3 -maxdepth 3 \( -name DONE -o -name FAILED \) 2>/dev/null | sort)
  sleep "$INT"
done
