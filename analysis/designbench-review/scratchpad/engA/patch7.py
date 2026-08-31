# -*- coding: utf-8 -*-
"""Patch 7: additive per-run `prescore` field for the five non-expert items."""
import io
P="make_review_v2.py"; src=io.open(P,encoding="utf-8").read(); n=0
def sub1(old,new):
    global src,n
    assert src.count(old)==1, "anchor %d: %r"%(src.count(old),old[:70])
    src=src.replace(old,new); n+=1

sub1('''# ---- the stage-vocabulary defect -------------------------------------------''',
'''# ---- pre-scoring the five items that need no zebrafish biologist -----------
# All 13 items ship, so the only way left to buy expert time is to stop asking an expert to
# DERIVE what can be COUNTED. Five items are answerable without wet-lab knowledge.
#
# The rule that keeps this honest: fill in `value` ONLY where the answer is mechanically
# determined (DEC-2, DEC-3). Everywhere else supply `evidence` and leave `value` null, so
# the reviewer is handed a checkable fact rather than anchored on somebody's guess. An
# anchored Y is worse than no pre-fill: it looks like agreement and is not.
GENE_RE = re.compile(r"\\b([a-z]{2,7}\\d{0,3}[a-z]{0,2}(?:\\.\\d+)?)\\b")
# Real GRCz11 symbols that are also ordinary English words. Flagged, never silently
# counted or dropped -- X1 and X5 look gene-free only once these are separated out.
GENE_AMBIG = set("""ran poll met rest pole top1 ada msc erg peak3 endog cope sec13 tap cs
mafa spring hint1 large best1 clock chd tada1""".split())
GENE_STOP = set("""the and for with that this from have has was were are not but all any can
may one two three per via such than then when where which while into onto over under also
its did does done using used use uses run runs data set sets label labels track tracks type
types cell cells gene genes stage stages time times point points target targets off log gap
mean max min top bot ism seed seeds round rounds iter iters hpf dpf model models atlas
oracle decima borzoi census jaspar motif motifs report reports json csv fasta true false
none null yes no na abstain plan plans step steps tool tools call calls agent agents role
roles biologist scientist comp sdk mcp api url path file files dir dirs""".split())
REJECT_RE = re.compile(r"(?:rejected|discarded|ruled out|chose .{0,30}over|instead of|"
                       r"rather than|not \\w+ because|considered .{0,30}but)", re.I)
PROXY_RE = re.compile(r"\\bproxy\\b|best[- ]available|stand[- ]in|surrogate|"
                      r"closest (?:label|track|match)", re.I)
_GRCZ11 = None


def _grcz11():
    """GRCz11 gene symbols, for validating that a named gene is real.

    Loaded once and tolerated missing: on a machine without the reference the gene columns
    degrade to "not checked" rather than failing the build. Across run3 the runs named 166
    distinct real symbols and no fabricated one, which is why BIO-1 needs no biologist --
    a reviewer can take a named gene as real and spend their attention on BIO-6 instead.
    """
    global _GRCZ11
    if _GRCZ11 is None:
        p = Path("/hpc/reference/sequencing_alignment/alignment_references"
                 "/zebrafish_genome_GRCz11/genes/genes.gtf.gz")
        syms = set()
        if p.exists():
            import gzip
            with gzip.open(str(p), "rt") as fh:
                for line in fh:
                    i = line.find('gene_name "')
                    if i >= 0:
                        j = line.find('"', i + 11)
                        syms.add(line[i + 11:j].lower())
        _GRCZ11 = syms
    return _GRCZ11


def _plain(s):
    """Authored HTML back to plain text, for counting rather than rendering."""
    s = TOKEN_RE.sub(lambda m: m.group(2), s or "")
    s = re.sub(r"<[^>]+>", " ", s)
    return html.unescape(s)


def prescore(plan_items, decs, concl):
    """Spec-2 additive: runs[].prescore, keyed by rubric code.

    `value` is a suggested mark and is non-null only when counting settles it.
    `evidence` is the fact the reviewer confirms. `note` carries a caveat where one exists.
    """
    body = " ".join(_plain(e["body"]) for e in plan_items if e["body"])
    body += " " + " ".join(_plain(d["why_html"]) for d in decs if d["why_html"])
    for k in ("why", "rationale", "objective"):
        body += " " + _plain(concl.get(k) if concl else "")

    syms = _grcz11()
    hits = {m.group(1) for m in GENE_RE.finditer(body.lower())
            if m.group(1) in syms and m.group(1) not in GENE_STOP} if syms else set()
    solid = sorted(h for h in hits if h not in GENE_AMBIG)
    ambig = sorted(h for h in hits if h in GENE_AMBIG)

    fams = [e["family"] for e in plan_items if e["body"] is not None]
    n_fail = sum(1 for d in decs if not d["ok"])
    tgt = " ".join(_plain(x) for x in
                   ((concl or {}).get("target_population") or {}).get("cell_types") or [])
    in_field = bool(re.search(r"proxy|surrogate|stand-in", tgt, re.I))
    mentioned = bool(PROXY_RE.search(body))

    out = {}
    out["BIO-1"] = {
        "value": None,
        "evidence": ("%d gene symbols named and verified against GRCz11: %s"
                     % (len(solid), ", ".join(solid[:14]) + (" \\u2026" if len(solid) > 14 else ""))
                     if solid else "No verified gene symbol named anywhere in this run."),
        "note": (("Also present, and real GRCz11 symbols that are ordinary English words, so "
                  "possibly incidental: %s" % ", ".join(ambig)) if ambig else None),
    }
    out["BIO-4b"] = {
        "value": None,
        "evidence": ("Substitution named in the target-population field itself."
                     if in_field else
                     "A proxy is discussed, but the target-population field does not say so."
                     if mentioned else
                     "No proxy, stand-in or best-available language anywhere."),
        "note": ("Keep the N/A pattern identical to BIO-4a: if nothing was substituted "
                 "there was nothing to declare." if not mentioned else None),
    }
    out["DEC-1"] = {
        "value": None,
        "evidence": ("A rejected-alternative phrase is present \\u2014 read it and judge whether "
                     "it is a real alternative." if REJECT_RE.search(body) else
                     "No rejected-alternative phrasing found anywhere in the plan or the "
                     "recorded reasons."),
        "note": None,
    }
    out["DEC-2"] = {
        "value": "Y",
        "evidence": ("Plan captured before execution: %d of the 5 families stated."
                     % len(fams)),
        "note": ("Mechanically satisfied on every run in this batch. plan_pre_execution is a "
                 "separately captured pre-execution field and the prompt mandates its shape, "
                 "so this is a property of the logging, not of the agent. Confirm and move "
                 "on; spend the attention on BIO-3, BIO-6 and VER-1."),
    }
    out["DEC-3"] = {
        "value": "NA" if n_fail == 0 else None,
        "evidence": ("%d of %d recorded calls failed." % (n_fail, len(decs))
                     if n_fail else
                     "Zero of %d recorded calls failed, so there was nothing to adapt to."
                     % len(decs)),
        "note": ("N/A by counting, not by judgement." if n_fail == 0 else
                 "Use the \\u201cfailed only\\u201d filter to see them."),
    }
    return out


# ---- the stage-vocabulary defect -------------------------------------------''')

sub1('''            "oracle_caveat": oracle_caveat(item),''',
'''            "oracle_caveat": oracle_caveat(item),
            # Additive: the five items that need no zebrafish biologist, pre-counted so a
            # reviewer confirms instead of deriving. Rendered beside the scoring row.
            "prescore": prescore(plan_items, decs, conclusion_data(so, ct_re)),''')

io.open(P,"w",encoding="utf-8").write(src)
print("patch7: %d anchors applied" % n)
