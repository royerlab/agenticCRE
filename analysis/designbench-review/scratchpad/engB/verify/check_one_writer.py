#!/usr/bin/env python3
"""Assert the two scoring surfaces cannot produce two marks.

team-lead named this the highest-risk part: "two controls writing one value is
how a duplicate or a lost mark appears." It is not managed here, it is designed
out -- and these are the assertions that hold the design in place.

The canonical readers (collect, rows, tdState, the note gate) all find a mark by
querying `input[type=radio]` and `.cmt` INSIDE `td.sc[data-rv]`. So the rail
control is safe if and only if it is none of those things. Each assertion below
is one clause of that, checked against the SHIPPED page.

  exit 2 = usage, 1 = a real failure, 0 = pass
"""
from __future__ import print_function

import io
import os
import re
import sys

FAILS = []


def usage(msg):
    sys.stderr.write("USAGE ERROR - the checks did NOT run, and this is not a "
                     "failure.\n  %s\n  exit 2 = usage, 1 = failure, 0 = pass\n"
                     % msg)
    sys.exit(2)


def emit(ok, name, detail):
    print("[%-4s] %-46s %s" % ("PASS" if ok else "FAIL", name, detail))
    if not ok:
        FAILS.append(name)


def block(src, marker):
    m = re.search(r'<script id="%s">([\s\S]*?)</script>' % marker, src)
    return m.group(1) if m else ""


def main():
    if len(sys.argv) < 2:
        usage("check_one_writer.py <built.html>")
    page = sys.argv[1]
    if not os.path.exists(page):
        usage("no built.html at %s" % page)
    if not page.endswith((".html", ".htm")):
        usage("expected the built HTML, got %s" % page)
    src = io.open(page, encoding="utf-8").read()
    rend = block(src, "designbench-renderer")
    glue = src[src.rfind("<script>"):]          # the behaviour block at the foot

    # ---- 1. the rail control holds no radio, so it cannot be collected -----
    # Take the WHOLE assignment. The first version stopped at the first ";\n",
    # which lands inside the string concatenation -- so `markup` was a fragment and
    # four assertions below passed against text that did not contain the thing they
    # were looking for. A truncated sample makes an absence check vacuous: "no
    # <input> here" is trivially true of any prefix that has not reached one yet.
    at = rend.find("live.innerHTML")
    emit(at >= 0, "the rail control's markup is findable",
         "found live.innerHTML" if at >= 0 else "NOT FOUND - testing nothing")
    if at < 0:
        return 1
    # to the end of the enclosing `if (live) { ... }`
    depth, j = 0, rend.rfind("{", 0, at)
    k = j
    for k in range(j, len(rend)):
        if rend[k] == "{":
            depth += 1
        elif rend[k] == "}":
            depth -= 1
            if depth == 0:
                break
    markup = rend[at:k]
    # A fragment cannot be trusted for an absence check, so prove it is whole.
    emit(markup.count("rl-opts") == 1 and markup.count("rl-hint") == 1
         and len(markup) > 600,
         "the extracted markup is COMPLETE, not a fragment",
         "%d chars, contains rl-opts and rl-hint" % len(markup))
    emit("type=\"radio\"" not in markup and "type=radio" not in markup,
         "rail control contains NO radio input",
         "a radio here would be collected as a second mark")
    emit("<input" not in markup,
         "rail control contains no <input> at all",
         "buttons only, so nothing can carry a name")
    emit("name=" not in markup,
         "rail control sets no name attribute",
         "collect() and rows() key off the radio's name")

    # ---- 2. its comment box is NOT `.cmt` ---------------------------------
    emit("rail-cmt" in markup, "rail comment box is class `rail-cmt`", "present")
    # Token equality, not a word-boundary regex. `\bcmt\b` matches INSIDE
    # `rail-cmt`, because a hyphen is a word boundary -- so the first version
    # reported a violation that cannot occur. A CSS `.cmt` selector matches whole
    # class TOKENS, and `rail-cmt` is one token, so it never matches `.cmt`. The
    # check has to model the selector, not approximate it. Same family as a prefix
    # test accepting a truncated value: a boundary that is not the real boundary.
    classes = []
    for attr in re.findall(r'class="([^"]*)"', markup):
        classes.extend(attr.split())
    emit("cmt" not in classes,
         "no element in the rail control has the exact class token `cmt`",
         "tokens seen: %s" % ", ".join(sorted(set(classes))))

    # ---- 3. it lives in the rail, not inside a scoring cell ---------------
    emit('id="raillive"' in src and "rail-live" in src,
         "the control is hosted in the rail", "#raillive present")
    emit("td.sc" not in markup,
         "the control is not built inside a td.sc",
         "placement is what keeps it outside every collector's scope")

    # ---- 4. ONE programmatic writer of a mark ------------------------------
    # Restore and prescore are the two pre-existing audited writers; setMark is
    # the third and only new one. Any fourth is a second path to a mark.
    # Every inline script, not just two of them: the transport is its own block and
    # holds restore's writer, so searching `rend + glue` missed it and reported 2.
    # The invariant team-lead asked for is "no code path writes a mark without
    # going through setMark" -- which is about WHICH FUNCTIONS write, not how many
    # writes exist. Counting `.checked = true` alone also swept up the
    # false-premise CHECKBOX restore, which is not a mark at all.
    all_js = "\n".join(re.findall(r"<script[^>]*>([\s\S]*?)</script>", src))
    ALLOWED = {"restore", "applyPrescore", "setMark"}
    writers = {}
    for m2 in re.finditer(r"(\w+)\.checked = true", all_js):
        head = all_js[:m2.start()]
        fn = None
        for fm in re.finditer(r"function\s+(\w+)\s*\(", head):
            fn = fm.group(1)
        writers.setdefault(fn or "<top level>", []).append(m2.group(1))
    # UNKNOWN MEANS FAIL. The first version filtered to writers whose variable was
    # named `inp` or `hit` and then asked whether any were unexpected -- so a new
    # writer with any other variable name was excluded before the question was
    # asked, and a deliberately planted fourth writer passed. That is a check that
    # cannot fail for the case it exists to catch, on the highest-risk constraint
    # in this change. The rule is now: ANY function containing `.checked = true`
    # must be one of the three, whatever it writes and whatever it calls it.
    stray = sorted(set(writers) - ALLOWED)
    emit(not stray,
         "no mark write outside restore / applyPrescore / setMark",
         "stray writers: %s" % (", ".join(stray) if stray else "none")
         + " | all: " + ", ".join("%s(%s)" % (k, "/".join(v))
                                  for k, v in sorted(writers.items())))
    emit(set(writers) == ALLOWED,
         "the three expected writers are present and there is no fourth",
         "%s" % ", ".join(sorted(writers)))
    emit("function setMark(" in glue, "setMark exists", "the single new writer")
    # setMark must write the CANONICAL cell, not a rail element.
    sm = re.search(r"function setMark\([\s\S]*?\n  \}", glue)
    emit(bool(sm), "setMark's body is findable", "extracted" if sm else "NOT FOUND")
    if sm:
        b = sm.group(0)
        emit("activeCell(" in b, "setMark resolves the canonical td.sc",
             "via activeCell()")
        emit("input[type=radio]" in b, "setMark writes a real radio",
             "not a rail button")
        emit("dispatchEvent" in b, "setMark dispatches change",
             "so autosave and the note gate see it as a normal answer")

    # ---- 5. per-slot, like the flag ---------------------------------------
    ac = re.search(r"function activeCell\([\s\S]*?\n  \}", glue)
    emit(bool(ac) and 'data-local-reviewer' in ac.group(0),
         "the control resolves the ACTIVE reviewer only",
         "reads body[data-local-reviewer]")
    emit(bool(ac) and 'td.sc[data-rv="' in ac.group(0),
         "and targets that reviewer's column",
         "td.sc[data-rv=...] - no other slot is reachable")

    # ---- 6. the note gate still reads the same state ----------------------
    emit("data-needcmt" in glue,
         "the rail reflects the required-note state",
         "reads data-needcmt, which only the transport sets")

    print("-" * 78)
    if FAILS:
        print("RESULT: FAIL (%d) -> %s" % (len(FAILS), ", ".join(FAILS)))
        return 1
    print("RESULT: PASS - one mark per (run, item, slot) by construction")
    return 0


if __name__ == "__main__":
    sys.exit(main())
