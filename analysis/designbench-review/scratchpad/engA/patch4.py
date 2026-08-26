# -*- coding: utf-8 -*-
"""Patch 4: the three fields eng-B asked for, and a loud failure if {{DATA}} goes missing."""
import io
P = "make_review_v2.py"
src = io.open(P, encoding="utf-8").read()
n = 0


def sub1(old, new):
    global src, n
    assert src.count(old) == 1, "anchor count %d for %r" % (src.count(old), old[:70])
    src = src.replace(old, new)
    n += 1


# eng-B builds the .rfilter bar and the claim rail, so the run's own role order and the
# claim strip belong in the data rather than being re-derived in JS. `roles` is
# first-appearance order over the observation log, which is NOT the lane order and is not
# recoverable from `decisions[]` without replaying it.
sub1('''        wall_txt = fmt_dur(meta.get("wall_seconds"))

        runs.append({''',
'''        wall_txt = fmt_dur(meta.get("wall_seconds"))

        # A role entry per role that actually appears in this run, in the run's own order.
        rc = OrderedDict()
        for d in decs:
            rc[d["role"]] = rc.get(d["role"], 0) + 1

        runs.append({''')

sub1('''            "meta": {"tool_calls": len(calls), "sub_agents": n_sub,
                     "recorded_decisions": n_r, "wall": wall_txt},''',
'''            "meta": {"tool_calls": len(calls), "sub_agents": n_sub,
                     "recorded_decisions": n_r, "wall": wall_txt},
            "counts": {"recorded": n_r, "all": len(decs), "failed": n_fail},
            "roles": [{"cls": k, "label": ROLE_LABEL_BY_KIND.get(k, k), "n": v}
                      for k, v in rc.items()],''')

sub1('''            "closing_html": md(tr.get("final_text"), ct_re, drop_json_fence=True),
        })

        wf = workflow_view(tl)
        # A role button per role that actually appears in this run, in the run's own order.
        rc = OrderedDict()
        for d in decs:
            rc[d["role"]] = rc.get(d["role"], 0) + 1
        role_btns = "".join(''',
'''            "closing_html": md(tr.get("final_text"), ct_re, drop_json_fence=True),
            # The four facts every claim in block 3 is checked against, kept on screen.
            # No tokens: claim_strip escapes and does not highlight.
            "claim_html": claim_strip(so),
        })

        wf = workflow_view(tl)
        role_btns = "".join(''')

# A missing placeholder is a silent no-op in str.replace, so a TEMPLATE rewrite that drops
# {{DATA}} would ship a page with no data and print nothing. eng-B owns TEMPLATE; this
# turns that into an immediate, named failure.
sub1('''    out = (TEMPLATE
           .replace("{{RUBRIC}}", rubric_html)''',
'''    for ph in ("{{RUBRIC}}", "{{NAV}}", "{{PANES}}", "{{PANECSS}}", "{{DATA}}",
               "{{NRUNS}}"):
        if ph not in TEMPLATE:
            raise SystemExit(
                "TEMPLATE has no %s placeholder. str.replace on a missing placeholder is a "
                "silent no-op, so this would have shipped a page with that section empty "
                "and exited 0." % ph)

    out = (TEMPLATE
           .replace("{{RUBRIC}}", rubric_html)''')

io.open(P, "w", encoding="utf-8").write(src)
print("patch4: %d anchors applied" % n)
