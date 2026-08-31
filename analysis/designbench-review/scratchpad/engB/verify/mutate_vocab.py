#!/usr/bin/env python3
"""mutate_vocab.py

check_vocab.py has only ever been seen to pass. This plants seven defects in the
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
CHECK = os.path.join(HERE, "check_vocab.py")

# (label, old, new, the assertion that must go red)
MUTATIONS = [
    # The exact defect the brief warned about: a bare NA on the wire. SCORE_VOCAB
    # accepts it, so no reader would reject it and the agreement split would mix
    # two different judgements into one bucket.
    ("the NA toggle becomes a value",
     "'title=\"Neither yes nor no. Opens the two reasons; picking one is ' +",
     "'data-set=\"NA\" title=\"Neither yes nor no. Opens the two reasons; picking one is ' +",
     "the button vocabulary is exactly the five wire values"),
    ("clicking NA silently stores a default",
     "        li.setAttribute('data-naopen', open ? '0' : '1');",
     "        li.setAttribute('data-naopen', open ? '0' : '1');\n"
     "        setMark(li.getAttribute('data-railitem'), 'NA-item');",
     "the NA handler never calls setMark"),
    ("the expansion loses one of the two reasons",
     "'<button type=\"button\" class=\"rq-s o-naa\" data-set=\"NA-agent\" ' +",
     "'<button type=\"button\" class=\"rq-s o-naa\" data-nope=\"NA-agent\" ' +",
     "the expansion offers exactly the two real NA values"),
    ("the NA control stops announcing itself",
     "'title=\"Neither yes nor no. Opens the two reasons; picking one is ' +\n"
     "                 'what records the answer.\" aria-expanded=\"false\">NA</button>' +",
     "'title=\"Neither yes nor no. Opens the two reasons; picking one is ' +\n"
     "                 'what records the answer.\">NA</button>' +",
     "and announces itself as a disclosure"),
    ("the keyboard loses abstain",
     "  var KEYNUM = ['Y', 'N', 'NA-item', 'NA-agent', 'ABSTAIN'];",
     "  var KEYNUM = ['Y', 'N', 'NA-item', 'NA-agent', 'NA'];",
     "the 1-5 keys still reach all five values"),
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
        sys.stderr.write("usage: mutate_vocab.py   (no arguments)\n"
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
        sys.stderr.write("check_vocab is already red before any mutation:\n" + out)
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
          "check_vocab red" % len(MUTATIONS))
    return 0


if __name__ == "__main__":
    sys.exit(main())
