#!/usr/bin/env python3
"""Extract, per run, the text a reviewer actually reads off the built portal page.

This is the page's own server-rendered markup, flattened to text in DOM order. It is a
faithful record of WHAT is on the page and in WHAT ORDER. It is NOT a record of what the
page LOOKS like -- no layout, no fold, no sticky behaviour, no disclosure state.
"""
import re, html, os, sys

SRC = "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-cre-designbench/analysis/designbench-review/designbench-review-v2.html"
OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
h = open(SRC, encoding="utf-8", errors="replace").read()

# drop script/style before anything else
h = re.sub(r"<script\b.*?</script>", "", h, flags=re.S | re.I)
h = re.sub(r"<style\b.*?</style>", "", h, flags=re.S | re.I)

BLOCK = r"(?:p|div|section|article|ul|ol|li|tr|table|thead|tbody|h[1-6]|details|summary|blockquote|figure|figcaption|form|fieldset|legend|nav|header|footer|aside|dl|dt|dd|pre)"

def flatten(seg, keep_marks=True):
    s = seg
    # make structure legible rather than silently dropping it
    s = re.sub(r"<details\b[^>]*>", "\n[DISCLOSURE, closed by default]\n", s, flags=re.I)
    s = re.sub(r"</details>", "\n[/DISCLOSURE]\n", s, flags=re.I)
    s = re.sub(r"<summary\b[^>]*>", "\n  toggle: ", s, flags=re.I)
    s = re.sub(r"<h3\b[^>]*>", "\n\n### ", s, flags=re.I)
    s = re.sub(r"<h4\b[^>]*>", "\n\n#### ", s, flags=re.I)
    s = re.sub(r"<h5\b[^>]*>", "\n\n##### ", s, flags=re.I)
    s = re.sub(r"<(?:th)\b[^>]*>", " | ", s, flags=re.I)
    s = re.sub(r"<(?:td)\b[^>]*>", " | ", s, flags=re.I)
    s = re.sub(r"<li\b[^>]*>", "\n  - ", s, flags=re.I)
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    if keep_marks:
        # the elision markers are the thing under test -- never let them vanish
        s = re.sub(r'<i class="trim">', " [[TRIM]]", s, flags=re.I)
    s = re.sub(r"</" + BLOCK + r">", "\n", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    s = html.unescape(s)
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r" *\n *", "\n", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()

panes = re.findall(r'<section[^>]*id="pane-([A-Z]\d+)"[^>]*>(.*?)</section>', h, flags=re.S)
if not panes:
    panes = re.findall(r'id="pane-([A-Z]\d+)"[^>]*>(.*?)(?=id="pane-[A-Z]\d+"|\Z)', h, flags=re.S)
print("panes found:", len(panes), [p[0] for p in panes][:8])
for rid, seg in panes:
    t = flatten(seg)
    open(os.path.join(OUT, rid + ".txt"), "w").write(t)
    print(f"  {rid:4s} {len(t)/1024:8.1f} KB  ({t.count('[[TRIM]]')} labelled elisions, "
          f"{t.count('...')} bare ellipses)")
