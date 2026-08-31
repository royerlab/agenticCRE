# -*- coding: utf-8 -*-
"""Patch 1: authored highlight tokens replace inline <mark> injection."""
import io, re, sys

P = "make_review_v2.py"
src = io.open(P, encoding="utf-8").read()
n = 0

def sub1(old, new):
    global src, n
    assert src.count(old) == 1, "anchor count %d for %r" % (src.count(old), old[:70])
    src = src.replace(old, new)
    n += 1

# ---- 1. esc(): neutralise a source `[[` so it cannot forge a token --------------
sub1(
'''def esc(s):
    return html.escape(s or "")
''',
'''def esc(s):
    """Escape, and disarm `[[`.

    Highlighting is now authored as [[real:...]] / [[ct:...]] tokens (spec 2), so a `[[`
    that is already in the source is a forgeable token. It is not hypothetical: `[[`
    occurs 29 times across the run3 traces and observation logs, all of it list-of-lists
    inside recorded Python. Disarm it at the one gate every source string passes through.
    `&#91;` renders as `[` and cannot open a token.
    """
    return html.escape(s or "").replace("[[", "[&#91;")
''')

# ---- 2. tag/token skip ---------------------------------------------------------
sub1(
'''def _sub_outside_tags(rx, repl, t):
    """Apply rx only to text that is not already inside a tag this function injected.

    The three lexicons run in sequence over the same string, so pass 2 sees pass 1's
    markup. That was harmless until the stage tooltip started naming the checkpoint:
    TP_RE wrote title="... Zebrahub Decima stage heads", ORACLE_RE then matched inside
    that attribute and wrote a <mark> into it, whose class quote closed the title early.
    2,218 nested marks, caught by the tag-balance count.
    """
    out, i = [], 0
    for m in re.finditer(r"<[^>]*>", t):
''',
'''# Everything a lexicon pass must step over: a tag, and a token an earlier pass authored.
_SKIP_RE = re.compile(r"<[^>]*>|\\[\\[(?:real|off|orc|ct):[^\\[\\]<>]*\\]\\]")


def _sub_outside_tags(rx, repl, t):
    """Apply rx only to text that is in neither a tag nor an already-authored token.

    The three lexicons run in sequence over the same string, so pass 2 sees pass 1's
    output. That was harmless until the stage tooltip started naming the checkpoint:
    TP_RE wrote title="... Zebrahub Decima stage heads", ORACLE_RE then matched inside
    that attribute and wrote a <mark> into it, whose class quote closed the title early.
    2,218 nested marks, caught by the tag-balance count.

    Authoring tokens removes that mechanism at the root -- a token carries no attribute,
    so there is no attribute text for a later pass to match inside. The skip stays as the
    second line of defence, and now also covers token payloads: without it ORACLE_RE
    would happily rewrite the inside of [[ct:...]].
    """
    out, i = [], 0
    for m in _SKIP_RE.finditer(t):
''')

# ---- 3. _mark_plain: author tokens, not markup ---------------------------------
sub1(
'''    def tp(m):
        tok = (m.group(1) + m.group(2))
        real = tok in REAL_TP
        cls = "tp-real" if real else "tp-off"
        title = ("one of " if real else "not one of ") + TP_VOCAB
        return f'<mark class="{cls}" title="{title}">{m.group(0)}</mark>'

    if ct_re is None or ct_re.stages:
        t = _sub_outside_tags(TP_RE, tp, t)
    t = _sub_outside_tags(ORACLE_RE, lambda m: f'<mark class="orc-n">{m.group(0)}</mark>', t)
    if ct_re is not None and ct_re.ct_re is not None:
        t = _sub_outside_tags(ct_re.ct_re,
                              lambda m: f'<mark class="ct">{m.group(0)}</mark>', t)
    return t
''',
'''    def tp(m):
        tok = (m.group(1) + m.group(2))
        return "[[%s:%s]]" % ("real" if tok in REAL_TP else "off", m.group(0))

    if ct_re is None or ct_re.stages:
        t = _sub_outside_tags(TP_RE, tp, t)
    t = _sub_outside_tags(ORACLE_RE, lambda m: "[[orc:%s]]" % m.group(0), t)
    if ct_re is not None and ct_re.ct_re is not None:
        t = _sub_outside_tags(ct_re.ct_re, lambda m: "[[ct:%s]]" % m.group(0), t)
    return t
''')

# ---- 4. celltype lexicon must not author a bracket into a token payload --------
sub1('''            and not re.search(r"[<>&\\"]", l)]''',
     '''            and not re.search(r"[<>&\\"\\[\\]]", l)]''')

# ---- 5. token -> markup, for the built page ------------------------------------
sub1(
'''# ---- minimal markdown, with highlighting ------------------------------------''',
'''# ---- authored tokens -> markup ----------------------------------------------
# Spec 2: the pipeline authors [[real:16 hpf]] / [[off:48 hpf]] / [[orc:DanioDecima]] /
# [[ct:notochord]] into the content strings; the renderer converts them. The JSON keeps
# the tokens; the built HTML page converts them here so its panes are unchanged.
TOKEN_RE = re.compile(r"\\[\\[(real|off|orc|ct):([^\\[\\]<>]*)\\]\\]")


def tokens_to_html(t):
    def one(m):
        kind, txt = m.group(1), m.group(2)
        if kind in ("real", "off"):
            title = ("one of " if kind == "real" else "not one of ") + TP_VOCAB
            return '<mark class="%s" title="%s">%s</mark>' % (
                "tp-real" if kind == "real" else "tp-off", title, txt)
        return '<mark class="%s">%s</mark>' % ("orc-n" if kind == "orc" else "ct", txt)
    return TOKEN_RE.sub(one, t or "")


# ---- minimal markdown, with highlighting ------------------------------------''')

# ---- 6. family display names are data, not HTML --------------------------------
sub1('''    ("ORACLE", "Oracle &amp; objective", r"oracle|objective"),''',
     '''    ("ORACLE", "Oracle & objective", r"oracle|objective"),''')

io.open(P, "w", encoding="utf-8").write(src)
print("patch1: %d anchors applied" % n)
