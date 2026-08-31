#!/usr/bin/env python3.11
"""Prove the EVIDENCE_STATE build guard fires. Runnable by anyone, on any checkout.

WHY THIS EXISTS. The three mutations were confirmed by me alone, by hand-written
patch strings. team-lead could not reproduce one because its string did not match
my source whitespace -- so it was a mutation only its author could run, which is a
mutation only its author can trust. Worse, when team-lead's patch silently failed
to apply, its wrapper reported "GUARD IS REAL, wrote nothing" from a build that had
succeeded on an unmutated file: premise false, conclusion false, message
reassuring. That is the void-control shape, and it is the reason for the two rules
below.

RULE 1 -- DERIVE THE TARGET, NEVER WRITE IT AS A LITERAL.
Every span comes from the AST, so reformatting `make_review_v2.py` cannot unhook a
mutation. There is not one source-text literal from the generator in this file.

RULE 2 -- PROVE THE PATCH APPLIED BEFORE OBSERVING ANYTHING.
Each mutation is verified by RE-PARSING the mutated source and asserting the
structural change is the one intended -- field absent, code absent, value changed.
Only then is the build run. A harness whose first assertion is about the outcome
will one day report PASS about a build it never modified.

RULE 3 -- A GREEN CONTROL FIRST.
The unmutated copy is built first and must SUCCEED and write HTML. Without it,
"the build failed" is indistinguishable from "the harness never produced a working
build at all".

Nothing here touches the repository: the generator is copied to a temp directory
and every build writes there.

  usage: python3.11 mutate_evidence.py [path/to/make_review_v2.py]

Needs 3.8+ for ast end offsets; the BUILD is still invoked with `python3` (3.6),
the same interpreter the real build uses.
"""
from __future__ import annotations

import ast
import os
import shutil
import subprocess
import sys
import tempfile

_HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_GEN = os.path.join(os.path.dirname(os.path.dirname(
    os.path.dirname(_HERE))), "make_review_v2.py")
TABLE = "EVIDENCE_STATE"
BUILD_PY = "python3"          # the interpreter the real build uses


# ---------------------------------------------------------------- AST helpers
def _span(src: str, node: ast.AST) -> tuple[int, int]:
    """Absolute (start, end) character offsets of a node."""
    lines = src.splitlines(keepends=True)
    starts = [0]
    for ln in lines:
        starts.append(starts[-1] + len(ln))
    a = starts[node.lineno - 1] + node.col_offset
    b = starts[node.end_lineno - 1] + node.end_col_offset
    return a, b


def _table(src: str) -> ast.Dict:
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id == TABLE:
                    if not isinstance(node.value, ast.Dict):
                        sys.exit("%s is not a dict literal; this harness reads it "
                                 "structurally and cannot proceed." % TABLE)
                    return node.value
    sys.exit("no assignment to %s found in the generator. If it was renamed, this "
             "harness is testing nothing -- fix it rather than deleting it." % TABLE)


def _entry(src: str, code: str):
    """The (key_node, value_node) pair for one rubric code."""
    d = _table(src)
    for k, v in zip(d.keys, d.values):
        if isinstance(k, ast.Constant) and k.value == code:
            return k, v
    return None, None


def _read_state(src: str) -> dict:
    """The table as plain data, by evaluating only its literal."""
    d = _table(src)
    a, b = _span(src, d)
    return ast.literal_eval(src[a:b])


# ---------------------------------------------------------------- mutations
def drop_field(src: str, code: str, field: str) -> str:
    k, v = _entry(src, code)
    if v is None:
        sys.exit("cannot mutate: %s has no entry" % code)
    if not isinstance(v, ast.Dict):
        sys.exit("cannot mutate: %s has no field dict (it is None)" % code)
    a, b = _span(src, v)
    d = ast.literal_eval(src[a:b])
    if field not in d:
        sys.exit("cannot mutate: %s has no field %r to drop" % (code, field))
    d.pop(field)
    return src[:a] + repr(d) + src[b:]


def drop_code(src: str, code: str) -> str:
    k, v = _entry(src, code)
    if k is None:
        sys.exit("cannot mutate: %s has no entry to drop" % code)
    a, _ = _span(src, k)
    _, b = _span(src, v)
    # swallow a trailing comma so the literal stays valid
    while b < len(src) and src[b] in " \t":
        b += 1
    if b < len(src) and src[b] == ",":
        b += 1
    return src[:a] + src[b:]


def bad_value(src: str, code: str, field: str, value: str) -> str:
    k, v = _entry(src, code)
    if v is None or not isinstance(v, ast.Dict):
        sys.exit("cannot mutate: %s has no field dict" % code)
    a, b = _span(src, v)
    d = ast.literal_eval(src[a:b])
    if field not in d:
        sys.exit("cannot mutate: %s has no field %r" % (code, field))
    d[field] = value
    return src[:a] + repr(d) + src[b:]


# ------------------------------------------------- structural proof of effect
def proof_field_gone(state, code, field):
    e = state.get(code)
    if e is None:
        return False, "%s is None; expected a dict missing %r" % (code, field)
    if field in e:
        return False, "%s still has %r -- THE PATCH DID NOT APPLY" % (code, field)
    return True, "%s no longer has %r" % (code, field)


def proof_code_gone(state, code, _field=None):
    if code in state:
        return False, "%s is still present -- THE PATCH DID NOT APPLY" % code
    return True, "%s is absent from the table" % code


def proof_value_changed(state, code, field, want):
    e = state.get(code) or {}
    if e.get(field) != want:
        return False, ("%s.%s is %r, not %r -- THE PATCH DID NOT APPLY"
                       % (code, field, e.get(field), want))
    return True, "%s.%s is now %r" % (code, field, want)


# ---------------------------------------------------------------- the runner
# Files the generator reads from beside itself. A copy without these does not
# build, and the green control turns that into a loud refusal rather than a run of
# meaningless "the build failed" lines -- which is exactly what happened the first
# time the generator gained the glossary dependency.
SIBLINGS = [os.path.join("ux-prototypes", "tool-glossary.json")]


def stage(gen_path: str, dest_dir: str) -> str:
    """Copy the generator AND everything it reads beside itself."""
    src_dir = os.path.dirname(gen_path)
    out = os.path.join(dest_dir, os.path.basename(gen_path))
    shutil.copy2(gen_path, out)
    for rel in SIBLINGS:
        src = os.path.join(src_dir, rel)
        if not os.path.exists(src):
            sys.exit("the generator needs %s and it is missing from %s" % (rel, src_dir))
        dst = os.path.join(dest_dir, rel)
        if not os.path.isdir(os.path.dirname(dst)):
            os.makedirs(os.path.dirname(dst))
        shutil.copy2(src, dst)
    return out


def build(gen_path: str):
    """Run the generator. Returns (exit_code, combined_output, html_bytes|None)."""
    d = os.path.dirname(gen_path)
    html = os.path.join(d, "designbench-review-v2.html")
    before = None
    if os.path.exists(html):
        with open(html, "rb") as fh:
            before = fh.read()
    p = subprocess.Popen([BUILD_PY, os.path.basename(gen_path)], cwd=d,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out, _ = p.communicate(timeout=600)
    after = None
    if os.path.exists(html):
        with open(html, "rb") as fh:
            after = fh.read()
    return p.returncode, out.decode("utf-8", "replace"), before, after


MUTATIONS = [
    ("drop a field",
     lambda s: drop_field(s, "VER-1", "io"),
     lambda st: proof_field_gone(st, "VER-1", "io"),
     "omits the field"),
    ("drop a code",
     lambda s: drop_code(s, "BIO-5"),
     lambda st: proof_code_gone(st, "BIO-5"),
     "not total over the rubric"),
    ("out-of-domain value",
     lambda s: bad_value(s, "DEC-3", "rf", "fial"),
     lambda st: proof_value_changed(st, "DEC-3", "rf", "fial"),
     "is not one of"),
]


def main() -> int:
    gen = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_GEN
    if not os.path.exists(gen):
        # exit 2, not 1: a missing generator means the mutations never ran, and
        # that must not be reported as the guard failing.
        sys.stderr.write("USAGE ERROR - the mutations did NOT run, and this is "
                         "not a failure.\n  no generator at %s\n"
                         "  exit 2 = usage, 1 = failure, 0 = pass\n" % gen)
        return 2
    if not gen.endswith(".py"):
        sys.stderr.write("USAGE ERROR - expected make_review_v2.py, got %s\n" % gen)
        return 2
    src0 = open(gen, encoding="utf-8").read()

    print("=== mutate_evidence.py ===")
    print("generator : %s" % gen)
    print("parsed by : python %s   (ast end offsets need 3.8+)"
          % ".".join(map(str, sys.version_info[:3])))
    print("built by  : %s   (the interpreter the real build uses)" % BUILD_PY)
    state0 = _read_state(src0)
    print("table     : %d codes, %d with a state, read structurally from the AST"
          % (len(state0), len([c for c in state0 if state0[c]])))
    print("-" * 76)

    work = tempfile.mkdtemp(prefix="evmut.")
    fails = []
    try:
        # ---- RULE 3: a green control, before any mutation ------------------
        ctl = stage(gen, work)
        rc, out, _b, after = build(ctl)
        if rc != 0 or after is None:
            print("[FAIL] control          unmutated build rc=%s, html written=%s"
                  % (rc, after is not None))
            print("       Without a green control, every 'build failed' below is "
                  "indistinguishable from 'this harness never worked'.")
            for ln in out.strip().splitlines()[-4:]:
                print("       | %s" % ln)
            return 1
        print("[ ok ] control          unmutated build rc=0, wrote %d bytes"
              % len(after))

        # ---- each mutation --------------------------------------------------
        for name, mutate, proof, expect in MUTATIONS:
            d = tempfile.mkdtemp(prefix="evmut.case.", dir=work)
            path = stage(gen, d)

            try:
                mutated = mutate(src0)
            except SystemExit as e:
                print("[FAIL] %-16s could not build the mutation: %s" % (name, e))
                fails.append(name)
                continue
            if mutated == src0:
                print("[FAIL] %-16s produced identical source -- mutation is a no-op"
                      % name)
                fails.append(name)
                continue
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(mutated)

            # RULE 2: prove the patch applied, structurally, BEFORE building.
            try:
                st = _read_state(mutated)
            except SyntaxError as e:
                print("[FAIL] %-16s mutated source does not parse: %s" % (name, e))
                fails.append(name)
                continue
            ok, why = proof(st)
            if not ok:
                print("[FAIL] %-16s %s" % (name, why))
                fails.append(name)
                continue

            rc, out, before, after = build(path)
            wrote = after is not None
            said = expect in out
            if rc != 0 and not wrote and said:
                print("[ ok ] %-16s %s; build rc=%d, wrote nothing, said %r"
                      % (name, why, rc, expect))
            else:
                print("[FAIL] %-16s %s; but rc=%d, wrote=%s, matched=%s"
                      % (name, why, rc, wrote, said))
                for ln in out.strip().splitlines()[-3:]:
                    print("       | %s" % ln)
                fails.append(name)
    finally:
        shutil.rmtree(work, ignore_errors=True)

    print("-" * 76)
    # The repository must be exactly as we found it.
    if open(gen, encoding="utf-8").read() != src0:
        print("RESULT: FAIL - the generator on disk changed; this harness must not "
              "touch the repository")
        return 1
    if fails:
        print("RESULT: FAIL (%d) -> %s" % (len(fails), ", ".join(fails)))
        return 1
    print("RESULT: PASS - %d mutations, each proved applied and each aborted the "
          "build; generator untouched" % len(MUTATIONS))
    return 0


if __name__ == "__main__":
    sys.exit(main())
