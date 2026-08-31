# -*- coding: utf-8 -*-
"""Independent re-derivation of P4 and N1 from the raw run3 artefacts.

Reads the trace, the observation log and tool_calls.jsonl itself -- it does not import the
generator -- and compares every number it derives against runs.json. The two runs carry the
findings the study depends on: P4 is the inverted-lineage run BIO-6 exists for, and N1 is a
biology_impossible verdict whose mechanism BIO-3 is scored on.
"""
from __future__ import print_function
import io, json, os, re
from collections import Counter, OrderedDict
from datetime import datetime

RUN3 = ("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-cre-designbench"
        "/results/cre-designbench/run3")
D = json.load(io.open("runs.json", encoding="utf-8"))
BY = dict((r["id"], r) for r in D["runs"])


def jl(p):
    out = []
    if not os.path.exists(p):
        return out
    for line in io.open(p, encoding="utf-8").read().splitlines():
        if line.strip():
            try:
                out.append(json.loads(line))
            except Exception:
                pass
    return out


def ts(t):
    if not t:
        return None
    for f in ("%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(str(t)[:26], f)
        except ValueError:
            pass
    return None


def union(iv):
    iv = sorted([x for x in iv if x[0] is not None and x[1] is not None])
    tot, cs, ce = 0.0, None, None
    for s, e in iv:
        if cs is None:
            cs, ce = s, e
        elif s <= ce:
            ce = max(ce, e)
        else:
            tot += ce - cs
            cs, ce = s, e
    if cs is not None:
        tot += ce - cs
    return tot


def sess_of(item):
    """Highest join rate wins -- re-derived, not taken from the generator."""
    tc = json.load(io.open("%s/traces/armA_%s_rep00.json" % (RUN3, item),
                           encoding="utf-8"))["tool_calls"]
    best, best_rate, table = None, -1.0, []
    for d in sorted(os.listdir("%s/%s/rep0" % (RUN3, item))):
        if not d.startswith("session_"):
            continue
        p = "%s/%s/rep0/%s" % (RUN3, item, d)
        obs = jl(p + "/observation_log.jsonl")
        if not obs:
            continue
        hit = sum(1 for o in obs
                  if isinstance(o.get("step"), int) and 1 <= o["step"] <= len(tc)
                  and (tc[o["step"] - 1].get("name") or "").endswith(str(o.get("tool") or "")))
        rate = hit / float(len(obs))
        table.append((d, len(obs), round(rate, 4)))
        if rate > best_rate:
            best, best_rate = p, rate
    return best, table


PASS, FAIL = [], []


def cmp(label, got, want):
    (PASS if got == want else FAIL).append(label)
    print("  %-46s derived=%-28r json=%-28r %s"
          % (label, want, got, "ok" if got == want else "MISMATCH"))


for item in ("P4", "N1"):
    print("\n" + "=" * 78)
    print(item)
    print("=" * 78)
    tr = json.load(io.open("%s/traces/armA_%s_rep00.json" % (RUN3, item), encoding="utf-8"))
    sess, table = sess_of(item)
    print("  session dirs (name, n_obs, join rate): %s" % table)
    print("  chosen: %s" % os.path.basename(sess))
    obs = jl(sess + "/observation_log.jsonl")
    tcs = jl(sess + "/tool_calls.jsonl")
    r = BY[item]

    # --- meta -------------------------------------------------------------------
    runs_row = [x for x in jl(RUN3 + "/runs.jsonl") if x.get("item_id") == item][0]
    cmp("meta.tool_calls", r["meta"]["tool_calls"], len(tr["tool_calls"]))
    cmp("meta.recorded_decisions", r["meta"]["recorded_decisions"],
        sum(1 for o in obs if (o.get("reasoning") or "").strip()))
    cmp("len(decisions) == len(observation_log)", len(r["decisions"]), len(obs))
    cmp("tier", r["tier"], tr["tier"])
    cmp("species", r["species"], runs_row["species"])
    cmp("task == prompt_verbatim", r["task"], tr["prompt_verbatim"])

    # --- timeline: spans, union, Agent exclusion ---------------------------------
    sp = {}
    for x in tcs:
        tid = x.get("tool_use_id")
        if not tid:
            continue
        d = sp.setdefault(tid, {})
        if x.get("event") == "tool_start":
            d["t0"] = ts(x.get("timestamp")); d["role"] = x.get("agent_role") or ""
            d["aid"] = x.get("agent_id") or ""; d["tool"] = x.get("tool_name")
        else:
            d["t1"] = ts(x.get("timestamp")); d["err"] = bool(x.get("is_error"))
    lanes = OrderedDict()
    for d in sp.values():
        if not d.get("t0"):
            continue
        lanes.setdefault((d["role"], d["aid"]), []).append(
            (d["t0"], d.get("t1") or d["t0"],
             re.sub(r"^mcp__[a-z]+__", "", d.get("tool") or "?"), d.get("err", False)))
    t0 = min(x[0] for v in lanes.values() for x in v)
    t1 = max(x[1] for v in lanes.values() for x in v)
    wall = (t1 - t0).total_seconds()
    cmp("timeline.wall_s", r["timeline"]["wall_s"], round(wall, 3))
    allv = [((a - t0).total_seconds(), (b - t0).total_seconds())
            for v in lanes.values() for a, b, _t, _e in v]
    cmp("timeline.tool_pct", r["timeline"]["tool_pct"],
        int(round(100.0 * union(allv) / wall)))
    cmp("n lanes", len(r["timeline"]["lanes"]), len(lanes))
    cmp("meta.sub_agents", r["meta"]["sub_agents"],
        sum(1 for (role, _a) in lanes if role))

    ordered = sorted(lanes.items(), key=lambda kv: min(x[0] for x in kv[1]))
    naive_sum = 0.0
    for (role, aid), calls in ordered:
        calls.sort(key=lambda x: x[0])
        off = [((a - t0).total_seconds(), (b - t0).total_seconds())
               for a, b, _t, _e in calls]
        naive_sum += sum(e - s for s, e in off)
    print("  --- the union rule, stated in numbers ---")
    print("      naive SUM of every call duration : %.1f s" % naive_sum)
    print("      wall clock                       : %.1f s" % wall)
    print("      union of every call              : %.1f s" % union(allv))
    if naive_sum > wall:
        print("      -> summing would report %.2fx the wall clock. Union is not optional."
              % (naive_sum / wall))

    for k, ((role, aid), calls) in enumerate(ordered):
        off = [((a - t0).total_seconds(), (b - t0).total_seconds())
               for a, b, _t, _e in calls]
        own = union([iv for iv, c in zip(off, calls) if c[2] != "Agent"])
        allown = union(off)
        n_ag = sum(1 for c in calls if c[2] == "Agent")
        ln = r["timeline"]["lanes"][k]
        print("  lane %d (%s, %d calls, %d Agent spans)" % (k, role or "orchestrator",
                                                            len(calls), n_ag))
        cmp("  lane%d.calls" % k, ln["calls"], len(calls))
        cmp("  lane%d.bars" % k, len(ln["bars"]), len(calls))
        cmp("  lane%d.own_work (Agent excluded)" % k, ln["own_work"],
            "%.1f s" % own if own < 90 else
            ("%.1f min" % (own / 60) if own < 5400 else "%.2f h" % (own / 3600)))
        if n_ag:
            print("      including the Agent spans would give %.1f min instead of %.1f min"
                  % (allown / 60, own / 60))
        cmp("  lane%d.tally head" % k, ln["tally"].split(",")[0].strip(),
            "%d×%s" % tuple(reversed(Counter(c[2] for c in calls).most_common(1)[0])))

    # --- decisions: byte-exactness of the verbatim fields -----------------------
    tc = tr["tool_calls"]
    n_args_exact = n_res_exact = 0
    for i, o in enumerate(obs):
        d = r["decisions"][i]
        step = o.get("step")
        full = tc[step - 1] if isinstance(step, int) and 1 <= step <= len(tc) else {}
        a = full.get("full_args")
        args_s = (json.dumps(a, ensure_ascii=False) if a not in (None, {})
                  else str(o.get("args_summary") or ""))
        res_s = str(o.get("result_summary") or "")
        if d["asked_for"] == args_s[:2000] and d["asked_for_trim"] == max(0, len(args_s) - 2000):
            n_args_exact += 1
        if d["returned"] == res_s[:1000] and d["returned_trim"] == max(0, len(res_s) - 1000):
            n_res_exact += 1
    cmp("asked_for byte-exact rows", n_args_exact, len(obs))
    cmp("returned byte-exact rows", n_res_exact, len(obs))
    cmp("is_decision rows", sum(1 for d in r["decisions"] if d["is_decision"]),
        sum(1 for o in obs if (o.get("reasoning") or "").strip()))
    cmp("step numbers in order", [d["step"] for d in r["decisions"]],
        [o.get("step") for o in obs])
    cmp("failed rows", sum(1 for d in r["decisions"] if not d["ok"]),
        sum(1 for o in obs if o.get("success") is False))

    # --- conclusion -------------------------------------------------------------
    so = tr["schema_output"]
    c = r["conclusion"]
    cmp("verdict", c["verdict"], so["feasibility_verdict"])
    cmp("sequences", c["sequences"], len(so["designs"]))
    cmp("confidence.value", c["confidence"]["value"], so["confidence"]["value"])
    cmp("n target cell_types", len(c["target_population"]["cell_types"]),
        len(so["target_population"]["cell_types"]))
    cmp("n off_target_excluded", len(c["off_target_excluded"]),
        len(so["off_target_excluded"]))
    cmp("n limitations", len(c["limitations"]), len(so["limitations"]))
    print("  target      : %s" % so["target_population"]["cell_types"])
    print("  timepoints  : %s" % so["target_population"]["timepoints"])
    print("  off-target  : %s" % so["off_target_excluded"])
    print("  oracle      : %s" % so["oracle"]["name"])

    # --- plan spine -------------------------------------------------------------
    stated = [e["family"] for e in r["plan"] if e["body"] is not None]
    absent = [e["family"] for e in r["plan"] if e["body"] is None]
    print("  plan stated : %s" % stated)
    print("  plan absent : %s" % absent)
    raw = tr["plan_pre_execution"] or ""
    labels = re.findall(r"^\s*(?:\d+[.)]\s*)?\*\*(.+?)\*\*", raw, re.M)
    print("  ** labels in the raw plan text: %s" % [l.strip().rstrip(":") for l in labels])
    cmp("plan entries with a body == raw ** labels", len(stated), len(labels))

print("\n" + "=" * 78)
print("spot-check: %d comparisons pass, %d fail" % (len(PASS), len(FAIL)))
for f in FAIL:
    print("  FAIL:", f)
