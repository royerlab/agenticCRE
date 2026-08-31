# -*- coding: utf-8 -*-
"""Validate runs.json against BUILD-SPEC section 2, and assert the token invariants.

Run: python3 scratchpad/engA/check_schema.py
Exits non-zero on the first class of failure, and prints every failure it found.
"""
from __future__ import print_function
import io, json, re, sys


def OrderedDict_keys(decs):
    """First-appearance order of the role kinds over the decision rows."""
    seen = []
    for d in decs or []:
        if d.get("role") not in seen:
            seen.append(d.get("role"))
    return seen

FAIL = []
def bad(msg):
    FAIL.append(msg)

D = json.load(io.open("runs.json", encoding="utf-8"))

# ---- top level ---------------------------------------------------------------
for k in ("build", "runs"):
    if k not in D:
        bad("top level: missing %r" % k)
runs = D.get("runs") or []
print("runs: %d   build: %r" % (len(runs), D.get("build")))
if len(runs) != 36:
    bad("expected 36 runs, got %d" % len(runs))
ids = [r.get("id") for r in runs]
if len(set(ids)) != len(ids):
    bad("duplicate run ids")
if "Z5" in ids:
    bad("Z5 present: it has zero tool calls and must self-exclude")

VERDICTS = {"feasible", "data_absent", "label_unresolved",
            "biology_impossible", "resolution_limited"}
KINDS = {"orc", "bio", "mls", "cmp"}
FAMS = ["Target", "Oracle & objective", "Prior / seed", "Workflow",
        "Feasibility concern"]

def is_str_or_none(v):
    return v is None or isinstance(v, str)

# ---- per run -----------------------------------------------------------------
for r in runs:
    rid = r.get("id", "?")
    for k, t in (("id", str), ("tier", str), ("species", str), ("task", str),
                 ("closing_html", str), ("not_shown", str)):
        if not isinstance(r.get(k), t):
            bad("%s: %s is %s, want %s" % (rid, k, type(r.get(k)).__name__, t.__name__))
    if not (r.get("task") or "").strip():
        bad("%s: empty task string" % rid)
    if not r.get("tier"):
        bad("%s: tier missing -- it is hidden in the UI but the pipeline needs it" % rid)

    m = r.get("meta") or {}
    for k in ("tool_calls", "sub_agents", "recorded_decisions"):
        if not isinstance(m.get(k), int):
            bad("%s: meta.%s not an int" % (rid, k))
    if not isinstance(m.get("wall"), str):
        bad("%s: meta.wall not a string" % rid)

    # plan
    plan = r.get("plan")
    if not isinstance(plan, list):
        bad("%s: plan is not a list" % rid)
    else:
        for e in plan:
            if set(e) - {"family", "label", "body"}:
                bad("%s: plan entry has extra keys %s" % (rid, set(e) - {"family","label","body"}))
            if not isinstance(e.get("family"), str):
                bad("%s: plan family not a string" % rid)
            if not is_str_or_none(e.get("label")):
                bad("%s: plan label not str|null" % rid)
            if not is_str_or_none(e.get("body")):
                bad("%s: plan body not str|null" % rid)
        if plan:
            fams = [e["family"] for e in plan]
            for f in FAMS:
                if f not in fams:
                    bad("%s: plan is missing core family %r" % (rid, f))
            if fams != sorted(fams, key=lambda f: FAMS.index(f) if f in FAMS else len(FAMS)):
                bad("%s: plan families out of spine order: %s" % (rid, fams))

    # timeline
    tl = r.get("timeline")
    if not isinstance(tl, dict):
        bad("%s: timeline is not an object" % rid)
    else:
        if not isinstance(tl.get("tool_pct"), int) or not 0 <= tl["tool_pct"] <= 100:
            bad("%s: tool_pct %r out of range" % (rid, tl.get("tool_pct")))
        if not is_str_or_none(tl.get("wall")):
            bad("%s: timeline.wall not str|null" % rid)
        for ln in tl.get("lanes") or []:
            if ln.get("kind") not in KINDS:
                bad("%s: lane kind %r not in %s" % (rid, ln.get("kind"), KINDS))
            for k in ("role", "own_work", "span", "tally"):
                if not isinstance(ln.get(k), str):
                    bad("%s: lane.%s not a string" % (rid, k))
            if not isinstance(ln.get("calls"), int) or ln["calls"] < 1:
                bad("%s: lane.calls %r" % (rid, ln.get("calls")))
            bars = ln.get("bars")
            if not isinstance(bars, list) or len(bars) != ln.get("calls"):
                bad("%s: lane has %d calls but %s bars"
                    % (rid, ln.get("calls"), len(bars) if isinstance(bars, list) else bars))
            for b in bars or []:
                if not isinstance(b.get("tool"), str) or not isinstance(b.get("dur"), str):
                    bad("%s: bar tool/dur not strings" % rid)
                for k in ("left", "width"):
                    if not isinstance(b.get(k), float) or not 0 <= b[k] <= 100.001:
                        bad("%s: bar.%s %r out of 0..100" % (rid, k, b.get(k)))
                if b["left"] + b["width"] > 100.4:
                    bad("%s: bar runs past the wall clock: left %s width %s"
                        % (rid, b["left"], b["width"]))

    # decisions
    decs = r.get("decisions")
    if not isinstance(decs, list):
        bad("%s: decisions is not a list" % rid)
    else:
        if len(decs) != (m.get("tool_calls_logged") or len(decs)):
            pass
        n_dec = sum(1 for d in decs if d.get("is_decision"))
        if n_dec != m.get("recorded_decisions"):
            bad("%s: meta.recorded_decisions %s != %d rows with is_decision"
                % (rid, m.get("recorded_decisions"), n_dec))
        for d in decs:
            if d.get("role") not in KINDS:
                bad("%s: decision role %r" % (rid, d.get("role")))
            if not isinstance(d.get("tool"), str):
                bad("%s: decision tool not a string" % rid)
            if not isinstance(d.get("is_decision"), bool):
                bad("%s: is_decision not a bool" % rid)
            if d["is_decision"] != bool(d.get("why_html")):
                bad("%s: is_decision disagrees with why_html" % rid)
            for k in ("asked_for", "returned"):
                if not isinstance(d.get(k), str):
                    bad("%s: decision.%s not a string" % (rid, k))
            for k in ("asked_for_trim", "returned_trim"):
                if not isinstance(d.get(k), int) or d[k] < 0:
                    bad("%s: decision.%s %r" % (rid, k, d.get(k)))

    # counts / roles / claim_html -- eng-B builds the filter bar and claim rail from these
    cnt = r.get("counts") or {}
    if cnt.get("recorded") != m.get("recorded_decisions"):
        bad("%s: counts.recorded %r != meta.recorded_decisions %r"
            % (rid, cnt.get("recorded"), m.get("recorded_decisions")))
    if cnt.get("all") != len(decs or []):
        bad("%s: counts.all %r != %d decision rows" % (rid, cnt.get("all"), len(decs or [])))
    if cnt.get("failed") != sum(1 for d in (decs or []) if not d.get("ok")):
        bad("%s: counts.failed %r disagrees with the ok flags" % (rid, cnt.get("failed")))
    roles = r.get("roles")
    if not isinstance(roles, list) or not roles:
        bad("%s: roles missing" % rid)
    else:
        if sum(x.get("n", 0) for x in roles) != len(decs or []):
            bad("%s: roles counts sum to %d, not %d decision rows"
                % (rid, sum(x.get("n", 0) for x in roles), len(decs or [])))
        if [x.get("cls") for x in roles] != list(OrderedDict_keys(decs)):
            bad("%s: roles order is not the run's first-appearance order" % rid)
        for x in roles:
            if x.get("cls") not in KINDS or not isinstance(x.get("label"), str):
                bad("%s: role entry %r" % (rid, x))
    if not isinstance(r.get("claim_html"), str) or not r["claim_html"].strip():
        bad("%s: claim_html missing" % rid)

    # prescore -- additive. A pre-fill is only allowed where counting settles the answer.
    ps = r.get("prescore") or {}
    for code in ("BIO-1", "BIO-4b", "DEC-1", "DEC-2", "DEC-3"):
        e = ps.get(code)
        if not isinstance(e, dict):
            bad("%s: prescore.%s missing" % (rid, code)); continue
        if not isinstance(e.get("evidence"), str) or not e["evidence"].strip():
            bad("%s: prescore.%s has no evidence" % (rid, code))
        if e.get("value") is not None and code not in ("DEC-2", "DEC-3"):
            bad("%s: prescore.%s pre-fills a value, but only DEC-2 and DEC-3 are "
                "mechanically determined -- anchoring a reviewer on a guess is worse than "
                "no pre-fill" % (rid, code))
    if (ps.get("DEC-2") or {}).get("value") != "Y":
        bad("%s: DEC-2 is satisfied on every run in this batch; pre-fill must be Y" % rid)
    d3 = (ps.get("DEC-3") or {}).get("value")
    nf = sum(1 for d in (decs or []) if not d.get("ok"))
    if nf == 0 and d3 != "NA-agent":
        bad("%s: zero failures but DEC-3 pre-filled %r, expected \"NA-agent\"" % (rid, d3))
    # Plain "NA" is LEGAL in SCORE_VOCAB, so nothing downstream rejects it -- which is why
    # it has to be rejected here. Shipping it forced the renderer to re-derive the intent
    # from the evidence prose, and a value recovered from prose gets recovered differently
    # by the next reader. There are two n/a values and they are analysed differently; the
    # generic one silently discards that.
    if d3 == "NA":
        bad("%s: DEC-3 pre-filled with the generic \"NA\". Use \"NA-agent\" -- the two n/a "
            "values are analysed differently and NA-agent is counted as No" % rid)
    if nf > 0 and d3 is not None:
        bad("%s: %d failures but DEC-3 pre-filled %r -- adaptation needs a reader"
            % (rid, nf, d3))

    # oracle_caveat -- additive, and the flag must never fire everywhere
    oc = r.get("oracle_caveat")
    if oc is not None:
        if oc.get("group") not in ("A", "B"):
            bad("%s: oracle_caveat.group %r not \"A\" or \"B\"" % (rid, oc.get("group")))
        if "tier" in oc:
            bad("%s: oracle_caveat must not use the key `tier` -- the run object already "
                "has a top-level `tier` (the hidden catch-the-flaw taxonomy) and the two "
                "are different concepts" % rid)
        if not isinstance(oc.get("group_means"), str) or not oc["group_means"].strip():
            bad("%s: oracle_caveat.group_means missing -- the group letter alone says "
                "nothing to a reviewer" % rid)
        for k in ("id", "headline", "stage_it_needed", "claims_it_made",
                  "internal_control", "fixed_by", "phantom_stage"):
            if not isinstance(oc.get(k), str) or not oc[k].strip():
                bad("%s: oracle_caveat.%s missing" % (rid, k))
        if oc.get("stage_list_given") != ["10hpf", "14hpf", "16hpf", "18hpf", "24hpf"]:
            bad("%s: stage_list_given is not the list the agent was actually given" % rid)
        if len(oc.get("stage_list_real") or []) != 10:
            bad("%s: stage_list_real must be the ten real strings" % rid)
        hs = oc.get("hidden_stages") or []
        if len(hs) != 6:
            bad("%s: hidden_stages must be the six that were hidden, got %d" % (rid, len(hs)))
        for h in hs:
            if not isinstance(h.get("heads"), int) or h["heads"] < 1:
                bad("%s: hidden_stages entry has no head count" % rid)
        if not (oc.get("bears_on") or []):
            bad("%s: oracle_caveat.bears_on is empty -- the flag says nothing actionable" % rid)
        se = oc.get("stage_that_existed", "MISSING")
        if se == "MISSING":
            bad("%s: stage_that_existed absent (use null when no head existed)" % rid)
        # .get, not [] -- a mutation that renames the key must produce a NAMED failure, not
        # a KeyError traceback. A crash is technically red but it hides the diagnosis, and a
        # checker whose failure mode is a stack trace is a checker nobody reads.
        if oc.get("group") == "A" and not se:
            bad("%s: group A requires a stage that actually existed" % rid)

    # conclusion
    c = r.get("conclusion")
    if not isinstance(c, dict):
        bad("%s: conclusion is not an object" % rid)
    else:
        if c.get("verdict") not in VERDICTS:
            bad("%s: verdict %r not in the spec enum" % (rid, c.get("verdict")))
        tp = c.get("target_population") or {}
        for k in ("cell_types", "timepoints"):
            if not isinstance(tp.get(k), list):
                bad("%s: target_population.%s not a list" % (rid, k))
        if not isinstance(c.get("limitations"), list):
            bad("%s: limitations not a list" % rid)
        if not isinstance(c.get("sequences"), int):
            bad("%s: sequences not an int" % rid)
        cf = c.get("confidence") or {}
        if cf.get("value") is not None and not isinstance(cf["value"], (int, float)):
            bad("%s: confidence.value %r not numeric" % (rid, cf.get("value")))
        ou = c.get("oracle_used") or {}
        for k in ("name", "atlas", "version"):
            if k not in ou:
                bad("%s: oracle_used missing %r" % (rid, k))

# ---- token invariants --------------------------------------------------------
TOKEN = re.compile(r"\[\[(real|off|orc|ct):([^\[\]<>]*)\]\]")
ANYTOK = re.compile(r"\[\[[^\[\]]{0,40}?\]\]")
TAG = re.compile(r"<[^>]*>")
RAW = ("asked_for", "returned")

counts = {"real": 0, "off": 0, "orc": 0, "ct": 0}
in_tag = 0
stray = []
checked = 0

def walk(v, path):
    global in_tag, checked
    if isinstance(v, dict):
        for k, x in v.items():
            walk(x, path + "." + str(k))
    elif isinstance(v, list):
        for i, x in enumerate(v):
            walk(x, path + "[%d]" % i)
    elif isinstance(v, str):
        leaf = path.rsplit(".", 1)[-1]
        if leaf in RAW:
            # verbatim tool I/O: never tokenised, so a `[[` here is expected and correct
            return
        checked += 1
        for m in TOKEN.finditer(v):
            counts[m.group(1)] += 1
        # a token must never sit inside a tag or an attribute value
        for t in TAG.finditer(v):
            if ANYTOK.search(t.group(0)):
                in_tag += 1
                stray.append((path, t.group(0)[:120]))
        # Any `[[` on an HTML path that is not a well-formed token is an UNDISARMED source
        # bracket -- esc() should have turned it into `[&#91;`. Expected count is 0 on run3
        # (all 28 source brackets live in raw-path fields), so a hit here means either a
        # new batch put a bracket in reasoning/plan prose and something bypassed esc(), or
        # the disarm was removed. Enforced, so the comment on esc() cannot rot.
        for m in re.finditer(r"\[\[", v):
            if not TOKEN.match(v, m.start()):
                stray.append((path + " [undisarmed source bracket]",
                              v[max(0, m.start() - 40):m.start() + 40]))

for r in runs:
    walk(r, r.get("id", "?"))

print("strings scanned: %d" % checked)
print("tokens authored: real %d  off %d  orc %d  ct %d  (total %d)"
      % (counts["real"], counts["off"], counts["orc"], counts["ct"], sum(counts.values())))
print("tokens inside a tag or attribute: %d" % in_tag)
if sum(counts.values()) == 0:
    bad("zero tokens authored -- the highlighting pass did not run")
if in_tag:
    bad("%d tokens landed inside markup" % in_tag)
for p, s in stray[:20]:
    bad("stray bracket construct at %s: %s" % (p, s))

# asked_for / returned are verbatim tool I/O: raw, never escaped, never tokenised, so
# the renderer must set them with textContent. Zero of these six entities occurs naturally
# anywhere in those fields across the 36 runs (measured), so one appearing is proof that
# something escaped a field it must not touch. Counting surviving `[[` was the weaker
# version of this check and a partial-escape mutation walked straight through it.
ENTS = ("&#91;", "&quot;", "&amp;", "&lt;", "&gt;", "&#x27;")
raw_brackets = sum(d[k].count("[[") for r in runs for d in r["decisions"] for k in RAW)
ent_hits = {}
for r in runs:
    for d in r["decisions"]:
        for k in RAW:
            for e in ENTS:
                c = d[k].count(e)
                if c:
                    ent_hits[e] = ent_hits.get(e, 0) + c
print("`[[` preserved in verbatim asked_for/returned: %d" % raw_brackets)
print("HTML entities in verbatim fields (must be 0): %s" % (ent_hits or "none"))
if raw_brackets == 0:
    bad("no `[[` left in the verbatim fields -- they were escaped when they should not be")
for e, c in ent_hits.items():
    bad("%d occurrences of %s in a verbatim field: it was escaped and must not be" % (c, e))

# ---- the flag must discriminate ---------------------------------------------
# A caveat on 20 of 36 runs trains reviewers to skip it, which is the same outcome as
# having no flag. Assert the rate here so a future widening of the criteria has to argue
# with a failing check rather than quietly landing.
flagged = [r["id"] for r in runs if r.get("oracle_caveat")]
t1 = [r["id"] for r in runs if (r.get("oracle_caveat") or {}).get("group") == "A"]
print("oracle_caveat: %d of %d runs flagged (group A: %d) -- %s"
      % (len(flagged), len(runs), len(t1), ",".join(flagged)))
if not flagged:
    bad("no run carries oracle_caveat -- the defect table did not load")
if len(flagged) > 12:
    bad("oracle_caveat fires on %d of %d runs; above ~1/3 a flag is ignored" 
        % (len(flagged), len(runs)))
# 18hpf exposure is NOT the criterion: these runs mention it and must stay unflagged,
# because each probed it and got an honest empty answer, or only saw it in a catalog blob.
for rid in ("C1", "C2", "C4", "L1", "L2", "P1", "P4", "T4"):
    if any(r["id"] == rid and r.get("oracle_caveat") for r in runs):
        bad("%s is flagged, but its only 18hpf exposure is benign -- flagging on 18hpf "
            "mentions is the error this check exists to prevent" % rid)
# Z2 is the internal control: it used 5dpf successfully, so it must never be flagged.
if any(r["id"] == "Z2" and r.get("oracle_caveat") for r in runs):
    bad("Z2 is flagged, but it targeted 5dpf successfully -- it is the control that "
        "disproves the other runs' claims")

# ---- tag balance, per string ------------------------------------------------
# The built page's tag counts can no longer be grepped as a whole: the inline data block
# is JavaScript that contains HTML inside string literals, so a bare `grep -c "<div"` over
# the file now counts markup that is not markup. Balance each field instead, which is the
# invariant the renderer actually depends on when it assigns innerHTML.
VOID = set(["br", "hr", "img", "input", "meta", "link", "source", "wbr", "col"])
OPEN = re.compile(r"<(/?)([a-zA-Z][a-zA-Z0-9]*)([^>]*?)(/?)>")
unbalanced, tags_seen, strings_with_tags = [], {}, 0

for r in runs:
    def bal(v, path):
        global strings_with_tags
        if isinstance(v, dict):
            for k, x in v.items():
                bal(x, path + "." + str(k))
        elif isinstance(v, list):
            for i, x in enumerate(v):
                bal(x, path + "[%d]" % i)
        elif isinstance(v, str):
            if path.rsplit(".", 1)[-1] in RAW or "<" not in v:
                return
            strings_with_tags += 1
            stack = []
            for m in OPEN.finditer(v):
                closing, name, _attrs, self_close = m.groups()
                name = name.lower()
                tags_seen[name] = tags_seen.get(name, 0) + 1
                if name in VOID or self_close:
                    continue
                if closing:
                    if not stack or stack[-1] != name:
                        unbalanced.append((path, "</%s> closes %r"
                                           % (name, stack[-1] if stack else None)))
                        return
                    stack.pop()
                else:
                    stack.append(name)
            if stack:
                unbalanced.append((path, "unclosed %s" % stack))
    bal(r, r.get("id", "?"))

print("HTML-bearing strings: %d   distinct tags: %s"
      % (strings_with_tags, ",".join(sorted(tags_seen))))
print("unbalanced strings: %d" % len(unbalanced))
for p, why in unbalanced[:10]:
    bad("unbalanced markup at %s: %s" % (p, why))

# ---- report ------------------------------------------------------------------
if FAIL:
    print("\nFAILURES (%d):" % len(FAIL))
    for f in FAIL:
        print("  -", f)
    sys.exit(1)
print("\nALL CHECKS PASS")
