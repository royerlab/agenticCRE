"""Make "patch target no longer exists" a named STALE failure, not a traceback.

A mutation harness whose target has been edited away is correctly red, but an
AssertionError stack trace makes the diagnosis the reader's problem. Same shape
as the KeyError case: the failure was right and the message was useless.

Applies to all three harnesses, not just the one that broke. mutate.sh and
mutate_docs.sh carry the identical `assert src.count(old) == 1` pattern and will
go stale the same way the moment their targets are edited.

STALE counts as a failure: an un-appliable mutation means an untested guard.
"""
import io
import os
import re
import sys

HARNESSES = sys.argv[1:] or ['mutate.sh', 'mutate_docs.sh', 'mutate_reviewer.sh']

NEED_HELPER = '''
def need(pat, n=1):
    """Assert a patch target exists, and say so usefully when it does not."""
    c = src.count(pat)
    if c != n:
        sys.stderr.write('STALE_TARGET found %d occurrence(s), expected %d, of: %r\\n'
                         % (c, n, pat[:110]))
        sys.exit(3)
'''

for path in HARNESSES:
    if not os.path.exists(path):
        print('  skip  %s (not found)' % path)
        continue
    s = io.open(path, encoding='utf-8').read()
    changed = []

    # 1. Inject need() into the generated python preamble, right after `src = ...`.
    if 'def need(pat' not in s and True:
        m = re.search(r"^(src = io\.open\([^\n]*\)\.read\(\)\n)", s, re.M)
        if m:
            s = s[:m.end(1)] + NEED_HELPER + s[m.end(1):]
            changed.append('need() helper')

    # 2. Convert asserts to need().
    n_assert = len(re.findall(r'assert src\.count\(old\) == 1[^\n]*', s))
    s = re.sub(r'assert src\.count\(old\) == 1[^\n]*', 'need(old)', s)
    n_assert2 = len(re.findall(r"assert src\.count\(([^)]+)\) == 1[^\n]*", s))
    s = re.sub(r"assert src\.count\(([^)]+)\) == 1[^\n]*", r'need(\1)', s)
    if n_assert or n_assert2:
        changed.append('%d assert(s) -> need()' % (n_assert + n_assert2))

    # 3. Teach the shell helper to recognise exit 3 as STALE.
    if 'STALE=$((STALE+1))' not in s:
        # Each harness names its log file differently; find it.
        lm = re.search(r'> "\$D/(\.[a-z.]*log)"', s)
        log = lm.group(1) if lm else '.mut.log'
        old_err = re.search(
            r'( *)if \[ \$\? -ne 0 \]; then\n'
            r'( *)echo "  ERR  \$name: patch failed"[^\n]*\n'
            r'([^\n]*\n)*?[^\n]*return\n[^\n]*fi\n', s)
        if old_err:
            block = old_err.group(0)
            indent = old_err.group(1)
            new_block = (
                '%src=$?\n'
                '%sif [ $rc -eq 3 ]; then\n'
                '%s  echo "  STALE $name: the patch target no longer exists in the file"\n'
                '%s  grep -h "STALE_TARGET" "$D/%s" 2>/dev/null | sed \'s/^/         /\'\n'
                '%s  echo "         This mutation cannot be applied, so the guard it '
                'covers is UNTESTED."\n'
                '%s  echo "         Re-point it at the current text."\n'
                '%s  STALE=$((STALE+1)); rm -f %s; return\n'
                '%sfi\n'
                '%sif [ $rc -ne 0 ]; then\n'
                '%s  echo "  ERR  $name: patch failed"\n'
                '%s  sed \'s/^/       /\' "$D/%s"\n'
                '%s  MISS=$((MISS+1)); rm -f %s; return\n'
                '%sfi\n'
                % (indent, indent, indent, indent, log, indent, indent, indent,
                   '"$f" 2>/dev/null || true' if 'mut.log' in log else
                   '"$g" "$gd" "$dt" 2>/dev/null || true' if 'r.log' in log else
                   '"$mgs" "$mmd" 2>/dev/null || true',
                   indent, indent, indent, indent, log, indent,
                   '"$f" 2>/dev/null || true' if 'mut.log' in log else
                   '"$g" "$gd" "$dt" 2>/dev/null || true' if 'r.log' in log else
                   '"$mgs" "$mmd" 2>/dev/null || true',
                   indent))
            s = s.replace(block, new_block)
            changed.append('STALE branch')

        # counter init + summary
        s = re.sub(r'^(PASS=0; MISS=0; INERT=0)$', r'PASS=0; MISS=0; INERT=0; STALE=0',
                   s, flags=re.M)
        s = s.replace('echo "caught $PASS · missed $MISS · inert $INERT"',
                      'echo "caught $PASS · missed $MISS · inert $INERT · '
                      'stale $STALE"')
        s = s.replace('[ $MISS -eq 0 ] && [ $INERT -eq 0 ]',
                      '[ $MISS -eq 0 ] && [ $INERT -eq 0 ] && [ $STALE -eq 0 ]')
        changed.append('STALE counter')

    io.open(path, 'w', encoding='utf-8').write(s)
    print('  ok    %s: %s' % (path, ', '.join(changed) if changed else 'no change'))
