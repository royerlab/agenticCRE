# -*- coding: utf-8 -*-
"""Patch 5: record the `[[` decomposition next to esc(), per team-lead."""
import io
P = "make_review_v2.py"
src = io.open(P, encoding="utf-8").read()

old = '''def esc(s):
    """Escape, and disarm `[[`.

    Highlighting is now authored as [[real:...]] / [[ct:...]] tokens (spec 2), so a `[[`
    that is already in the source is a forgeable token. It is not hypothetical: `[[`
    occurs 29 times across the run3 traces and observation logs, all of it list-of-lists
    inside recorded Python. Disarm it at the one gate every source string passes through.
    `&#91;` renders as `[` and cannot open a token.
    """
    return html.escape(s or "").replace("[[", "[&#91;")
'''

new = '''def esc(s):
    """Escape, and disarm `[[`.

    Highlighting is authored as [[real:...]] / [[ct:...]] tokens (spec 2), so a `[[` that
    is already in the source could forge one. `&#91;` renders as `[` and cannot open a
    token. This is the one gate every source string on an HTML path passes through.

    EXPECT THIS GUARD TO FIRE ZERO TIMES, AND DO NOT DELETE IT FOR THAT REASON. On run3
    every `[[` in runs.json decomposes, with nothing left over:

        2,971  well-formed pipeline tokens   (orc 1128, real 919, ct 708, off 216)
           14  inside decisions[].asked_for / .returned, byte-exact and correct
        -----
        2,985  total `[[` in runs.json, and 0 `[&#91;`

    The zero is routing, not luck. All 28 source `[[` sit in the four fields that ship RAW
    -- tool_calls.full_args (14), full_return (9), observation_log.result_summary (4),
    args_summary (1) -- all of it list-of-lists inside recorded Python. The five fields
    that reach an HTML path carry zero: plan_pre_execution, final_text, schema_output,
    prompt_verbatim, observation_log.reasoning.

    So the guard is live with nothing to catch in this batch. Four of those five fields are
    free prose, and one run already writes `[[TARGET]]` in a code block, so a later batch
    whose agent writes a bracket in its reasoning or its plan WILL reach here. What it
    prevents is silent: a forged token renders as a highlight the pipeline never authored,
    which looks like working highlighting and misleads a reviewer about what was
    emphasised. check_schema.py enforces the invariant rather than trusting this comment.
    """
    return html.escape(s or "").replace("[[", "[&#91;")
'''

assert src.count(old) == 1
io.open(P, "w", encoding="utf-8").write(src.replace(old, new))
print("patch5 applied")
