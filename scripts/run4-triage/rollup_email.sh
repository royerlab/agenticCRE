#!/usr/bin/env bash
# Email one compact status table for every task in a run, on a timer.
#
#   RUN4_OUT=<run dir> RUN4_TASKS=<tasks.jsonl> RUN4_TO=you@lab.org \
#     scripts/run4-triage/rollup_email.sh [interval_s]
#
# The per-task notifier mails on transitions; this mails the WHOLE board, so a
# reader who missed a transition can still see where all 37 stand. It reports
# what is observed -- sentinels, sacct state, CPU time -- never what an agent
# claims about itself.
set -uo pipefail
OUT="${RUN4_OUT:?}"; TASKS="${RUN4_TASKS:?}"; TO="${RUN4_TO:?}"
SUBJECT="${RUN4_SUBJECT:-CRE-DesignBench Run4 (Phase D)}"
THREAD="${RUN4_THREAD:-$(dirname "$OUT")/.email-report-thread}"
SEND="/home/yang-joon.kim/.claude/plugins/cache/yangjun9095-plugins/email-report/1.0.0/scripts/send_report_email.py"
INT="${1:-900}"

while true; do
  body=$(mktemp)
  python3.12 - "$OUT" "$TASKS" > "$body" <<'PY'
import json, os, subprocess, sys, glob
out, tasks_f = sys.argv[1], sys.argv[2]
ids = [json.loads(l)["id"] for l in open(tasks_f) if l.strip() and not l.startswith("#")]

def sq():
    r = subprocess.run(["squeue","-u",os.environ.get("USER",""),"-h","-o","%i %T %M"],
                       capture_output=True, text=True)
    return r.stdout.strip().splitlines()

live = sq()
counts = {"DONE":0,"FAILED":0,"running":0,"pending":0,"not started":0}
rows = []
for t in sorted(ids):
    d = os.path.join(out, t, "rep0")
    if os.path.exists(os.path.join(d,"DONE")):
        st, extra = "DONE", ""
        m = os.path.join(d,"run_meta.json")
        if os.path.exists(m):
            try:
                j = json.load(open(m))
                extra = f"${j.get('total_cost_usd',0):.2f}  {j.get('wall_seconds',0)/60:.0f}min  turns={j.get('num_turns')}"
            except Exception: pass
    elif os.path.exists(os.path.join(d,"FAILED")):
        st, extra = "FAILED", ""
        m = os.path.join(d,"run_meta.json")
        if os.path.exists(m):
            try:
                j = json.load(open(m))
                v = (j.get("schema_violations") or [""])[0]
                extra = f"{str(j.get('status'))}  {str(v)[:60]}"
            except Exception: pass
    elif glob.glob(os.path.join(d,"session_*")):
        st = "running"
        f = sorted(glob.glob(os.path.join(d,"session_*","tool_calls.jsonl")))
        n = sum(1 for _ in open(f[-1])) if f else 0
        extra = f"{n} events"
    else:
        st = "not started"; extra = ""
    counts[st] = counts.get(st,0)+1
    rows.append((t, st, extra))

done = counts.get("DONE",0)
print(f"Run4 (Ledidi) board: {done}/{len(ids)} DONE, "
      f"{counts.get('FAILED',0)} failed, {counts.get('running',0)} running, "
      f"{counts.get('not started',0)} not started")
print(f"slurm jobs in queue: {len(live)}")
print()
print(f"{'task':5s} {'state':12s} detail")
for t, st, extra in rows:
    print(f"{t:5s} {st:12s} {extra}")
print()
tot = 0.0
for t in ids:
    m = os.path.join(out, t, "rep0", "run_meta.json")
    if os.path.exists(m):
        try: tot += float(json.load(open(m)).get("total_cost_usd") or 0)
        except Exception: pass
print(f"cost so far across completed cells: ${tot:.2f}")
print(f"run root: {out}")
PY
  python3 "$SEND" --to "$TO" --subject "$SUBJECT" \
    --stage "board: $(grep -o '^Run4 (Ledidi) board: [0-9]*/[0-9]* DONE' "$body" | sed 's/Run4 (Ledidi) board: //')" \
    --body-file "$body" --thread-file "$THREAD" 2>&1 | tail -1
  rm -f "$body"
  sleep "$INT"
done
