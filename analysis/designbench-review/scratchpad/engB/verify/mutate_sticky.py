#!/usr/bin/env python3
"""mutate_sticky.py

check_sticky.py has only ever been seen to pass. This plants seven defects in the
generator, one at a time, and requires each to turn it red. A mutation that does
not change the source is reported as a broken MUTATION, never as a passing check:
an anchor that has drifted looks exactly like a guard that works.

The generator is restored and rebuilt at the end, and the build's md5 is compared
with the one taken before the first mutation.

exit 2 = usage, 1 = failure, 0 = pass
"""
import hashlib
import io
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
# <designbench-review>/scratchpad/engB/verify/ -> up three to designbench-review.
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
if not os.path.exists(os.path.join(REPO, "make_review_v2.py")):
    sys.stderr.write(
        "cannot find make_review_v2.py three directories above %s.\n"
        "This script derives its paths from its own location, so it must stay in\n"
        "<designbench-review>/scratchpad/engB/verify/. Move it back, or pass the\n"
        "generator's directory as AGENTICCRE_DBR_DIR.\n" % HERE)
    sys.exit(2)
GEN = os.path.join(REPO, "make_review_v2.py")
PAGE = os.path.join(REPO, "designbench-review-v2.html")
CHECK = os.path.join(HERE, "check_sticky.py")

# (label, old, new, the assertion that must go red)
MUTATIONS = [
    ("breakpoint back to 1240",
     "@media (min-width:980px){\n    :root{--rail-w:clamp(17rem,20vw,21rem)}",
     "@media (min-width:1240px){\n    :root{--rail-w:clamp(17rem,20vw,21rem)}",
     "the pin reaches windows narrower than 1240"),
    ("warning moved below the list",
     '    <p class="rail-clip" id="railclip" hidden></p>\n',
     "",
     "the warning sits ABOVE the list, not below it"),
    # Anchored on the paintClip call alone, not on what happens to sit next to it.
    # The previous version pinned `railSelect(...)` + `paintClip()` as adjacent
    # lines and broke the moment paintRows() was inserted between them -- the third
    # time an anchor of mine has drifted under my own edit. Anchor on the line the
    # mutation is actually about.
    ("no startup call",
     "    paintRows();\n    paintClip();",
     "    paintRows();",
     "and once at startup"),
    ("compact mode also hides the answer buttons",
     "    .rail-cmt{display:none}\n    .rl-hint{display:none}",
     "    .rail-cmt{display:none}\n    .rl-opts{display:none}\n    .rl-hint{display:none}",
     "it does NOT drop the five answer buttons"),
    ("the gate starts reading the rail's box",
     "    live.setAttribute('data-need', td && td.getAttribute('data-needcmt') === '1'",
     "    live.setAttribute('data-need', rc && td.getAttribute('data-needcmt') === '1'"
     " /* rail-cmt */",
     "no gate logic reads the rail's box"),
    ("pinned rail can no longer scroll",
     "          overflow:auto;z-index:20;margin:0}",
     "          z-index:20;margin:0}",
     "and it can scroll rather than clip silently"),
    ("warning can appear but never clear",
     "      if (over <= 4) { box.hidden = true; }",
     "      if (over <= 4) { }",
     "it can turn the warning off as well as on"),
    ("readout assumes the pin from the breakpoint",
     "      try { pinned = getComputedStyle(rail).position === 'fixed'; } catch (e) {}",
     "      pinned = window.innerWidth >= 1100;",
     "and whether the panel is actually pinned"),
    ("readout drops the hidden-item count",
     "          ? '<span class=\"bad\">' + n + ' of ' + rows.length + ' items hidden</span>'",
     "          ? '<span class=\"bad\">some items hidden</span>'",
     "and how many of how many items are on screen"),
    ("floor variable drifts from the breakpoint",
     "  .rail{--railfloor:980;",
     "  .rail{--railfloor:1100;",
     "the declared floor equals the pin breakpoint"),
    ("readout back to the faint grey nobody found",
     "          color:var(--ink);cursor:help}",
     "          color:var(--ink-faint);cursor:help}",
     "in ordinary ink, not the faint grey nobody found"),
    ("readout back to an unreadable size",
     "  .vpread{font-family:var(--mono);font-size:.78rem;",
     "  .vpread{font-family:var(--mono);font-size:.64rem;",
     "at a legible size"),
    ("readout stops warning before the cliff",
     "the panel unpins below ' + floorpx +",
     "the panel is fine ' + floorpx +",
     "and warns before the panel unpins, not after"),
    ("readout forgets the narrowest window",
     "        var was = parseInt(localStorage.getItem('dbrv2.minw'), 10);",
     "        var was = parseInt(localStorage.getItem('dbrv2.minwidth'), 10);",
     "and remembers the narrowest window it has seen"),
    ("the note gate blocks again",
     "  var COMMENT_REQUIRED = false;",
     "  var COMMENT_REQUIRED = true;",
     "the note gate is advisory"),
    ("the gate is ripped out instead of flagged",
     "    if (!COMMENT_REQUIRED) return null;\n",
     "",
     "and it is one line that turns it back on"),
    ("copy tells the reviewer a note is required",
     "data-ph=\"why? \u2014 optional, and worth a line on No or n/a\"",
     "data-ph=\"why? \u2014 required for No and either n/a\"",
     "no reviewer-facing copy still says required: the rail box placeholder"),
    ("readout measures the rail a second time",
     "        (over > 4\n          ? '<span class=\"bad\">'",
     "        (rail.scrollHeight - rail.clientHeight > 4\n          ? '<span class=\"bad\">'",
     "readout and warning come from one measurement"),
]


def md5(p):
    return hashlib.md5(io.open(p, "rb").read()).hexdigest()


def build():
    p = subprocess.Popen([sys.executable, "make_review_v2.py"], cwd=REPO,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        out, _ = p.communicate(timeout=240)
    except subprocess.TimeoutExpired:
        p.kill()
        return -1, "build timed out after 240 s"
    return p.returncode, out.decode("utf-8", "replace")


def run_check():
    p = subprocess.Popen([sys.executable, CHECK, PAGE],
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        out, _ = p.communicate(timeout=240)
    except subprocess.TimeoutExpired:
        p.kill()
        return -1, "check timed out after 240 s"
    return p.returncode, out.decode("utf-8", "replace")


def main():
    if len(sys.argv) != 1:
        sys.stderr.write("usage: mutate_sticky.py   (no arguments)\n"
                         "  exit 2 = usage, 1 = failure, 0 = pass\n")
        return 2

    keep = tempfile.mkdtemp(prefix="sticky-mut-")
    backup = os.path.join(keep, "make_review_v2.py")
    shutil.copy2(GEN, backup)
    rc, out = build()
    if rc != 0:
        sys.stderr.write("the UNMUTATED build already fails:\n" + out + "\n")
        return 1
    base = md5(PAGE)
    rc, out = run_check()
    if rc != 0:
        sys.stderr.write("check_sticky is already red before any mutation:\n" + out)
        return 1
    print("[ ok ] control          build %s, check green" % base[:12])
    print("-" * 76)

    bad = 0
    for label, old, new, must_fail in MUTATIONS:
        src = io.open(backup, encoding="utf-8").read()
        n = src.count(old)
        if n != 1:
            print("[MUT ] %-38s BROKEN MUTATION: anchor occurs %d times, not 1"
                  % (label, n))
            bad += 1
            continue
        io.open(GEN, "w", encoding="utf-8").write(src.replace(old, new))
        # Prove it landed, rather than trusting the write. NOT `old not in after`:
        # an INSERTION mutation keeps `old` as a substring of `new`, so that test
        # reported a correctly applied insertion as a broken mutation. Compare the
        # text against what it was.
        after = io.open(GEN, encoding="utf-8").read()
        if after == src or new not in after:
            print("[MUT ] %-38s BROKEN MUTATION: source did not change" % label)
            bad += 1
            shutil.copy2(backup, GEN)
            continue
        brc, bout = build()
        if brc != 0:
            # a mutation that breaks the BUILD proves nothing about the check
            print("[MUT ] %-38s BROKEN MUTATION: build failed, check never ran"
                  % label)
            bad += 1
        else:
            crc, cout = run_check()
            hit = ("[FAIL] " + must_fail) in cout
            if crc != 0 and hit:
                print("[ ok ] %-38s check went red on: %s" % (label, must_fail))
            elif crc != 0:
                print("[WEAK] %-38s check went red, but NOT on '%s'"
                      % (label, must_fail))
                bad += 1
            else:
                print("[MISS] %-38s check STAYED GREEN" % label)
                bad += 1
        shutil.copy2(backup, GEN)

    rc, out = build()
    print("-" * 76)
    if rc != 0:
        print("RESTORE FAILED: the generator does not build after restore")
        return 1
    now = md5(PAGE)
    if now != base:
        print("RESTORE FAILED: build md5 %s != %s" % (now[:12], base[:12]))
        return 1
    print("restored: generator rebuilt to %s, identical to the control" % now[:12])
    shutil.rmtree(keep, ignore_errors=True)
    if bad:
        print("RESULT: FAIL - %d of %d mutations did not prove the check"
              % (bad, len(MUTATIONS)))
        return 1
    print("RESULT: PASS - %d mutations, each proved applied and each turned "
          "check_sticky red" % len(MUTATIONS))
    return 0


if __name__ == "__main__":
    sys.exit(main())
