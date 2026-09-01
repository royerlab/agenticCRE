#!/usr/bin/env python3.12
"""Collect Run4 board state from the cells' OWN artifacts.

Deliberately does NOT read SLURM logs for progress: run_bench_task.py buffered its
progress line, so a working cell's log stalls at the bash banner (see
feedback_liveness_needs_two_signals). Artifact mtime and tool_start counts are the
only signals that tracked reality.
"""
import argparse, json, pathlib, re, subprocess, time

def sequences(obj, acc):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, str) and len(v) >= 50 and re.fullmatch(r"[ACGTNacgtn]+", v):
                acc.append(len(v))
            else:
                sequences(v, acc)
    elif isinstance(obj, list):
        for v in obj:
            sequences(v, acc)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tasks", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--json", required=True)
    a = ap.parse_args()
    O = pathlib.Path(a.out)
    ids = [json.loads(l)["id"] for l in pathlib.Path(a.tasks).read_text().splitlines()
           if l.strip() and not l.lstrip().startswith("#")]
    live = subprocess.run(["squeue", "-u", "yang-joon.kim", "-h", "-r", "-o", "%i %T"],
                          capture_output=True, text=True).stdout.split("\n")
    n_live = len([x for x in live if x.strip()])
    now = time.time()
    rows, cost = [], 0.0
    for t in ids:
        d = O / t / "rep0"
        r = {"id": t, "tier": t[0], "state": "queued", "events": 0, "age_min": None,
             "cost": None, "wall": None, "turns": None, "seqs": 0, "verdict": ""}
        if not d.exists():
            rows.append(r); continue
        tc = next((p for p in d.rglob("tool_calls.jsonl") if "_superseded" not in str(p)), None)
        if tc:
            r["events"] = sum(1 for ln in tc.open() if '"tool_start"' in ln)
            r["age_min"] = int((now - tc.stat().st_mtime) // 60)
        mf = d / "run_meta.json"
        if mf.exists():
            try:
                m = json.load(open(mf))
                r["cost"] = m.get("total_cost_usd"); r["wall"] = m.get("wall_seconds")
                r["turns"] = m.get("num_turns")
                if m.get("total_cost_usd"): cost += float(m["total_cost_usd"])
            except Exception:
                pass
        if (d / "DONE").exists():   r["state"] = "done"
        elif (d / "FAILED").exists(): r["state"] = "failed"
        elif r["events"]:           r["state"] = "running"
        acc = []
        for p in d.rglob("*.json"):
            if "_superseded" in str(p) or p.name in ("run_meta.json", "trace.json"):
                continue
            try: sequences(json.load(open(p)), acc)
            except Exception: pass
        r["seqs"] = len(acc)
        ft = d / "final_text.txt"
        if ft.exists():
            r["verdict"] = re.sub(r"\s+", " ", ft.read_text()[:220]).strip()
        rows.append(r)
    json.dump({"generated": time.strftime("%Y-%m-%d %H:%M:%S %Z"), "rows": rows,
               "cost": round(cost, 2), "n_live": n_live,
               "out": str(O)}, open(a.json, "w"), indent=1)
    done = sum(1 for r in rows if r["state"] == "done")
    print(f"  {done} done, {sum(1 for r in rows if r['state']=='running')} running, "
          f"{sum(1 for r in rows if r['state']=='failed')} failed, "
          f"{sum(1 for r in rows if r['state']=='queued')} queued, ${cost:.2f}, {n_live} live jobs")

main()
