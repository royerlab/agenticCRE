import json, re, os, html, sys

SRC = "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-cre-designbench/analysis/designbench-review/runs-run4.json"
OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
d = json.load(open(SRC))

MARK = re.compile(r"\[\[(\w+):([^\]]*)\]\]")

def demark(s):
    return MARK.sub(lambda m: m.group(2), s)

def txt(h):
    if not h: return ""
    s = str(h)
    s = re.sub(r"<h[1-6][^>]*>", "\n### ", s)
    s = re.sub(r"</h[1-6]>", "\n", s)
    s = re.sub(r"<li[^>]*>", "\n  - ", s)
    s = re.sub(r"</(p|div|ul|ol|li|tr)>", "\n", s)
    s = re.sub(r"<br\s*/?>", "\n", s)
    s = re.sub(r"</?(strong|b)>", "**", s)
    s = re.sub(r"</?(em|i)>", "*", s)
    s = re.sub(r"</?code>", "`", s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    s = demark(s)
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n\s*\n\s*\n+", "\n\n", s)
    return s.strip()

def jtxt(o, indent=0):
    """render nested json as readable text with markers resolved"""
    pad = "  " * indent
    if o is None: return pad + "(none)"
    if isinstance(o, (str, int, float, bool)):
        return pad + demark(html.unescape(str(o)))
    if isinstance(o, list):
        if not o: return pad + "(empty list)"
        return "\n".join(jtxt(x, indent) if isinstance(x,(dict,list)) else pad + "- " + demark(html.unescape(str(x))) for x in o)
    if isinstance(o, dict):
        lines = []
        for k, v in o.items():
            if isinstance(v, (dict, list)):
                lines.append(f"{pad}{k}:")
                lines.append(jtxt(v, indent + 1))
            else:
                lines.append(f"{pad}{k}: {demark(html.unescape(str(v)))}")
        return "\n".join(lines)
    return pad + str(o)

ROLE = d["role_labels"]
sizes = {}
for r in d["runs"]:
    L = []
    A = L.append
    A(f"# RUN {r['id']}   (tier {r['tier']}, species: {r['species']})")
    A("")
    A("## THE TASK GIVEN TO THE AGENT")
    A(txt(r["task"]))
    A("")
    m = r.get("meta") or {}; c = r.get("counts") or {}
    A(f"## RUN SIZE")
    A(f"tool calls: {m.get('tool_calls')} | sub-agents: {m.get('sub_agents')} | recorded decisions: {c.get('recorded')} | all calls: {c.get('all')} | FAILED calls: {c.get('failed')} | wall: {m.get('wall')}")
    A("")
    A("## BLOCK 1 — WHAT IT PLANNED, BEFORE ACTING (captured before any tool ran)")
    for p in (r.get("plan") or []):
        fam = p.get("family"); lab = p.get("label"); body = txt(p.get("body"))
        if not body and not lab: 
            A(f"### {fam}: (nothing recorded)"); continue
        A(f"### {fam}" + (f" — {lab}" if lab else ""))
        A(body or "(nothing recorded)")
        A("")
    A("## BLOCK 2 — WHO DID WHAT (timeline summary; bars overlap, DO NOT sum durations)")
    tl = r.get("timeline") or {}
    A(f"wall {tl.get('wall')} | sub-agents {tl.get('sub_agents')} | fraction of wall inside tool calls: {tl.get('tool_pct')}%")
    for lane in (tl.get("lanes") or []):
        A(f"  - {lane.get('role')}: {lane.get('calls')} calls, own work {lane.get('own_work')}, span {lane.get('span')}, delegations {lane.get('deleg')}")
    A("")
    A("## BLOCK 3 — EVERY DECISION IT RECORDED (one entry per tool call that carried a reason)")
    A("Fields: [step] role/tool  ok=<did the call succeed>  dur.  Then the reason the agent gave AT THE TIME, then the exact arguments it sent and the (truncated) result it got back.")
    A("")
    decs = r.get("decisions") or []
    nfail = 0
    for dd in decs:
        ok = dd.get("ok")
        if ok is False: nfail += 1
        role = ROLE.get(dd.get("role"), dd.get("role"))
        A(f"---[{dd.get('step')}] {role} / {dd.get('tool')}  ok={ok}  dur={dd.get('dur')}  recorded_decision={dd.get('is_decision')}")
        w = txt(dd.get("why_html"))
        if w: A("REASON GIVEN: " + w)
        af = dd.get("asked_for")
        if af: A("ARGUMENTS SENT: " + demark(html.unescape(str(af)))[:2600])
        rt = dd.get("returned")
        if rt: A("RESULT RETURNED: " + demark(html.unescape(str(rt)))[:2600])
        A("")
    A(f"(block 3 held {len(decs)} entries, of which {nfail} were failed calls)")
    A("")
    A("## BLOCK 4 — WHAT IT CONCLUDED (the structured verdict)")
    A(jtxt(r.get("conclusion")))
    A("")
    A("## BLOCK 5 — CLOSING ARGUMENT (the agent's own prose summary)")
    A(txt(r.get("closing_html")))
    A("")
    ps = r.get("prescore") or {}
    if ps:
        A("## THE PANEL'S COUNTED FACTS (evidence gathered for you; NOT your mark, and it does not decide the item)")
        for k, v in ps.items():
            A(f"### {k}")
            if v.get("value"): A(f"  computed value: {v['value']}")
            if v.get("evidence"): A(f"  evidence: {demark(html.unescape(str(v['evidence'])))}")
            if v.get("note"): A(f"  note: {demark(html.unescape(str(v['note'])))}")
        A("")
    if r.get("oracle_caveat"):
        A("## ORACLE CAVEAT PANEL")
        A(jtxt(r["oracle_caveat"]))
        A("")
    A("## WHAT IS NOT SHOWN TO YOU")
    A(demark(html.unescape(str(r.get("not_shown") or ""))))
    body = "\n".join(L)
    p = os.path.join(OUT, f"{r['id']}.md")
    open(p, "w").write(body)
    sizes[r["id"]] = len(body)

tot = sum(sizes.values())
print(f"wrote {len(sizes)} packets to {OUT}")
for k, v in sorted(sizes.items(), key=lambda x: -x[1]):
    print(f"  {k:4s} {v/1024:8.1f} KB  (~{v//4//1000}k tok)")
print(f"TOTAL {tot/1024/1024:.2f} MB  mean {tot/len(sizes)/1024:.1f} KB")
