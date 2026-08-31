# -*- coding: utf-8 -*-
"""Mutation test: each mutation must make check_schema.py go red for the right reason."""
from __future__ import print_function
import io, json, os, shutil, subprocess, sys

shutil.copy("runs.json", "scratchpad/engA/runs.json.good")
BASE = json.load(io.open("runs.json", encoding="utf-8"))


def run():
    p = subprocess.Popen([sys.executable, "scratchpad/engA/check_schema.py"],
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = p.communicate()[0].decode("utf-8", "replace")
    return p.returncode, out


def mutate(name, fn, expect):
    d = json.loads(json.dumps(BASE))
    fn(d)
    io.open("runs.json", "w", encoding="utf-8").write(
        json.dumps(d, ensure_ascii=False, indent=1))
    rc, out = run()
    hit = expect in out
    print("%-34s rc=%d  expected-message-present=%s" % (name, rc, hit))
    if rc == 0 or not hit:
        print("   !! MUTATION SURVIVED. checker output tail:")
        print("   " + "\n   ".join(out.strip().splitlines()[-6:]))
    return rc != 0 and hit


ok = []
# the fact-6 trap, reproduced exactly: a token written inside a title= attribute
ok.append(mutate("token inside a title= attribute",
                 lambda d: d["runs"][0].__setitem__(
                     "closing_html",
                     '<p title="[[orc:DanioDecima]] said so">x</p>'),
                 "tokens landed inside markup"))
ok.append(mutate("tier dropped",
                 lambda d: d["runs"][3].__setitem__("tier", None),
                 "tier missing"))
ok.append(mutate("verdict off the enum",
                 lambda d: d["runs"][5]["conclusion"].__setitem__("verdict", "probably_fine"),
                 "not in the spec enum"))
ok.append(mutate("Z5 re-added",
                 lambda d: d["runs"].append(dict(d["runs"][0], id="Z5")),
                 "Z5 present"))
ok.append(mutate("empty task string",
                 lambda d: d["runs"][7].__setitem__("task", "   "),
                 "empty task string"))
ok.append(mutate("bar count != lane calls",
                 lambda d: d["runs"][0]["timeline"]["lanes"][0]["bars"].pop(),
                 "bars"))
ok.append(mutate("is_decision lies about why_html",
                 lambda d: next(x for x in d["runs"][0]["decisions"]
                                if x["is_decision"]).__setitem__("why_html", None),
                 "is_decision disagrees"))
ok.append(mutate("all highlighting removed",
                 lambda d: d.__setitem__("runs", [json.loads(
                     json.dumps(r).replace("[[", "XX").replace("]]", "YY"))
                     for r in d["runs"]]),
                 "zero tokens authored"))
ok.append(mutate("plan family dropped from the spine",
                 lambda d: d["runs"][0].__setitem__(
                     "plan", [e for e in d["runs"][0]["plan"]
                              if e["family"] != "Workflow"]),
                 "missing core family"))
ok.append(mutate("verbatim `[[` wrongly escaped",
                 lambda d: [dd.__setitem__("asked_for", dd["asked_for"].replace("[[", "[&#91;"))
                            for r in d["runs"] for dd in r["decisions"]],
                 "in a verbatim field: it was escaped and must not be"))

shutil.copy("scratchpad/engA/runs.json.good", "runs.json")
rc, out = run()
print("\nrestored runs.json -> rc=%d (%s)" % (rc, out.strip().splitlines()[-1]))
print("mutations killed: %d / %d" % (sum(ok), len(ok)))
sys.exit(0 if all(ok) and rc == 0 else 1)
