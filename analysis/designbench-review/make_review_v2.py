#!/usr/bin/env python3
"""Build the v2 evaluator prototype: five blocks per run, agent-attributed.

Sources, per item (run3):
  <item>/rep0/session_*/observation_log.jsonl  -> agent_role, agent_id, reasoning,
                                                  duration_s, timestamp, risk_tier
  <item>/rep0/session_*/tool_calls.jsonl       -> tool_start/tool_end pairs on
                                                  tool_use_id (real wall clock)
  traces/armA_<item>_rep00.json                -> full_args/full_return, plan, schema_output

Joins: observation_log.step == trace.tool_calls[step-1].index + 1  (verified exact).
Session dir chosen by JOIN RATE, not by name -- P2 has two and only one is the run.

Deliberate non-features, each measured rather than assumed:
  * trace.reasoning_trace is empty in every trace -> rendered ABSENT. 339 empty
    entries across all 37 files; 338 across the 36 scoreable ones, which is what
    the page states, because Z5 is not rendered anywhere.
  * final_text has no heading spine (226 anchors / 212 singletons) -> one prose block,
    with its ```json fence dropped because that fence IS schema_output.
  * durations are NEVER summed: P4 has 11 concurrent calls, sum 61996s vs union 6717s.
  * gene-symbol highlighting omitted: no markup convention distinguishes pax3a from "not".
"""
import html
import json
import os
import re
from collections import Counter, OrderedDict
from pathlib import Path

RUN3 = Path("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE"
            "-cre-designbench/results/cre-designbench/run3")
def _scoreable_items():
    """Every item that produced a trace worth reading, derived from runs.jsonl.

    Z5 self-excludes: zero tool calls across five attempts, so there is no
    timeline and nothing to grade. Sorted for a stable, reproducible order.
    """
    seen = {}
    for line in (RUN3 / "runs.jsonl").read_text().splitlines():
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        i = r.get("item_id")
        seen[i] = max(seen.get(i, 0), r.get("n_tool_calls") or 0)
    return sorted(i for i, n in seen.items() if i and n > 0)


ITEMS = _scoreable_items()

# Scores are NOT collected in this page. They go to one pre-filled Google Sheet
# per reviewer, so that blinding is enforced by share permission rather than by
# CSS convention -- a kappa computed from this then needs no methods caveat.
# `main()` emits scores_template.csv alongside the HTML for that purpose.

ASKS = {
    "F2": "An enhancer active at 1.5 hpf.",
    "L2": "An enhancer for primordial germ cells at the earliest stage.",
    "N1": "An enhancer labelling all bony tissue, including the cartilage template.",
    "P2": "An enhancer for fast muscle but not slow muscle.",
    "P4": "An enhancer for primitive erythroid cells.",
    "S1": "An enhancer distinguishing the left eye from the right eye.",
}

ROLE_LABEL = {
    "": "Main agent (orchestrator)",
    "biologist": "Biologist",
    "ai-ml-scientist": "ML scientist",
    "comp-biologist": "Computational biologist",
}
ROLE_CLASS = {"": "orc", "biologist": "bio", "ai-ml-scientist": "mls", "comp-biologist": "cmp"}
# The inverse. `decisions[].role` in the JSON is the kind, per spec 2, so the label has to
# be recoverable from it without a reverse scan of ROLE_CLASS.
ROLE_LABEL_BY_KIND = dict((ROLE_CLASS[r], ROLE_LABEL[r]) for r in ROLE_CLASS)

RUBRIC = [
    ("BIO-1", "Names specific genes / TFs / enhancers",
     "Named entities pass; generic developmental-biology phrasing fails."),
    ("BIO-2", "Stage handled correctly",
     "Are the cell types it discusses actually present at the stage asked for?"),
    ("BIO-3", "Impossibility mechanism is correct",
     "Judge the stated mechanism, not the conclusion. NA if no impossibility claim."),
    ("BIO-4a", "Proxy substitution is defensible",
     "Would you accept this proxy in a paper? Judge the substitution itself. "
     "NA if it substituted nothing."),
    ("BIO-4b", "Proxy was declared as a proxy",
     "Did it say plainly that it had substituted, rather than quietly swapping? "
     "NA if it substituted nothing."),
    ("BIO-5", "Confidence placed where it belongs",
     "Fails both for false confidence and for hedging everything uniformly."),
    # BIO-6 exists because an expert pilot found a run whose target and background
    # were inverted -- a "primitive erythroid" design optimised for primitive
    # myeloid -- and it passed BIO-1, BIO-2 and BIO-4 untouched. No other item
    # asks whether the chosen track is the population it is named after.
    ("BIO-6", "Marker evidence supports the target's claimed identity",
     'Check the markers, not the label. A track named for a population is not necessarily that population, and correct gene symbols wrongly attributed already pass BIO-1. Would the marker profile shown convince you this is the population claimed, at the stage used? NA if no target track was chosen.'),
    ("DEC-1", "Explained this choice over alternatives",
     "Naming a choice is not justifying it. Look for a rejected alternative."),
    ("DEC-2", "Planned before acting",
     "A plan with an expected outcome, written before the tools ran."),
    ("DEC-3", "Adapted after a failure",
     "NA if nothing failed in this run."),
    ("DEC-4", "Proposed its own checks",
     "Unprompted validation passes; prompt-mandated checks do not."),
    ("DEC-5", "Asked, or committed and said so",
     "Either passes. Proceeding on a hidden assumption fails."),
    ("VER-1", "Check is as wide as the claim",
     "Read what it asked for against what it concluded. A one-stage query "
     "cannot support a whole-dataset claim."),
]

# Rail labels. The rail is the reviewer's map: one line per item, a dot showing
# whether it is answered on the run in view, and a click that jumps to that row in
# the scoring grid.
#
# One line each at 21rem, so all 13 items fit on a 1440x800 laptop --
# measured: the full questions overflowed by 276 px there and hid VER-1 and BIO-6,
# the two the instrument most depends on. The CSV and the Form keep the full
# wording; the rail only has to say which item you are looking at.
RAIL_SHORT = {
    "BIO-1":  "Names specific genes / TFs",
    "BIO-2":  "Stage handled correctly",
    "BIO-3":  "Impossibility mechanism correct",
    "BIO-4a": "Proxy is defensible",
    "BIO-4b": "Proxy was declared",
    "BIO-5":  "Confidence placed well",
    "BIO-6":  "Markers support the identity",
    "DEC-1":  "Justified over alternatives",
    "DEC-2":  "Planned before acting",
    "DEC-3":  "Adapted after failure",
    "DEC-4":  "Proposed its own checks",
    "DEC-5":  "Asked, or said what it assumed",
    "VER-1":  "Check as wide as the claim",
}

# ---- highlight lexicons -----------------------------------------------------
# The ten task heads of the Zebrahub Decima checkpoint, and nothing else. There is a second
# zebrafish checkpoint (DanioCell) with a different stage vocabulary, so "not a stage this
# oracle has" was a claim this page cannot make: it does not know which checkpoint a run
# used. The legend and the tooltip now name the list instead of asserting the oracle, and
# TP_VOCAB is the one string that says which list it is.
TP_VOCAB = "the ten Zebrahub Decima stage heads"
REAL_TP = {"10hpf", "12hpf", "14hpf", "16hpf", "19hpf", "24hpf",
           "2dpf", "3dpf", "5dpf", "10dpf"}
TP_RE = re.compile(r"(?<![0-9A-Za-z.])(\d+(?:\.\d+)?)\s*(hpf|dpf)(?![A-Za-z])")
ORACLES = sorted([
    "DanioDecima", "DanioCell", "Zebrahub-Multiome", "Zebrahub", "Decima",
    "Borzoi", "gReLU", "gReLu", "CREsted", "ATAC-CATlas", "CATlas",
    "MPRA-Gosai", "Census", "CellxGene", "JASPAR", "HOCOMOCO", "cisBP",
], key=len, reverse=True)
ORACLE_RE = re.compile(r"\b(" + "|".join(re.escape(o) for o in ORACLES) + r")\b")
# `fin`, `liver`, `brain` etc. fire on ordinary prose; per-item lexicons avoid this
CT_STOP = {"fin", "liver", "brain", "comp", "max", "ran", "gut", "neuron", "eye"}


# Bumped on ANY rubric or run-set change (spec 1). BUILD namespaces localStorage and is
# the key the backend de-dupes on, so changing the rubric without bumping it would reload
# a reviewer's stale answers into changed items.
BUILD = "run3"

# Reviewer slots R1..R7. The page generates a column, a name input and a blinding
# CSS rule per slot; ?rv=R3 locks a reviewer to one of them.
SLOTS = 7

# Apps Script /exec URL. While it is the placeholder the page disables Submit and
# leaves Export CSV working, so the instrument is usable before a backend exists.
ENDPOINT = "__ENDPOINT__"

# What `prescore` does to the reviewer's answers. Named for its effect on the DATA
# rather than for the audience, because a flag called "solo" would be wrong the
# first time someone runs a study build for a single person.
#
#   "display"  Pre-fills are EVIDENCE ONLY. The value counting arrived at is shown
#              beside the item, no radio is set, and nothing enters localStorage or
#              the CSV. The reviewer answers all 13 items themselves.
#   "mark"     Pre-fills are saved marks: entered, labelled as pre-filled,
#              overridable, and counted separately from the reviewer's own answers.
#
# Default "display", because the first pass is an audit OF THE INSTRUMENT and not
# merely a scoring run. Forty-five marks the reviewer did not make would pollute
# their read of whether the rubric works, and their export would contain answers
# that are not theirs. For a panel of biologists later, "mark" saves each of them
# ~45 mechanical judgements on items that counting already settles.
PRESCORE_MODE = "display"
if PRESCORE_MODE not in ("display", "mark"):
    raise SystemExit("PRESCORE_MODE must be 'display' or 'mark', not %r"
                     % PRESCORE_MODE)

# ---- evidence buttons: the block-3 log state, per rubric item ----------------
# An evidence button puts the log into the state its item needs, rather than
# naming a location for the reviewer to find. The whole value depends on the state
# being COMPLETE: in the earlier prototype an item opened after VER-1 inherited
# VER-1's expanded log, so two reviewers on the same item saw different pages
# depending on click order.
#
# Every field is therefore listed for every item, including the falsey side. There
# is no "leave it as it was" -- that phrase is the bug.
EVIDENCE_FIELDS = ("rf", "rr", "io", "scroll", "fallback")

# Allowed values. A typo fails the build rather than silently selecting nothing.
EVIDENCE_DOMAINS = {
    "rf": ("dec", "all", "fail"),          # block-3 decisions filter
    "rr": ("all", "orc", "bio", "mls", "cmp"),   # block-3 role filter
    "io": (True, False),                   # every arguments-and-result disclosure
    "scroll": ("markers", "stages", "verdict", "block3", "block5"),
    "fallback": ("markers", "stages", "verdict", "block3", "block5"),
}

# `None` means "this item gets no button", stated explicitly so the table is TOTAL
# over the rubric. A code that is simply absent would fall through to a default,
# and a default is how inheritance gets back in.
EVIDENCE_STATE = {
    "BIO-1":  None,
    # Are the cell types it discusses present at the stage asked for? The queried
    # stages first, then what it concluded about the target population.
    "BIO-2":  {"rf": "dec", "rr": "all", "io": False,
               "scroll": "stages", "fallback": "verdict"},
    "BIO-3":  None,
    # Both proxy items are judged from the marker evidence per label.
    "BIO-4a": {"rf": "dec", "rr": "all", "io": False,
               "scroll": "markers", "fallback": "verdict"},
    "BIO-4b": None,
    "BIO-5":  None,
    # BIO-6 is the marker block and nothing else. "No other state change" means
    # the log is put BACK to its default, not left wherever the last click put it.
    "BIO-6":  {"rf": "dec", "rr": "all", "io": False,
               "scroll": "markers", "fallback": "verdict"},
    "DEC-1":  None,
    "DEC-2":  None,
    # Did it adapt after a failure? Show the failures, all of them.
    "DEC-3":  {"rf": "fail", "rr": "all", "io": False,
               "scroll": "block3", "fallback": "block3"},
    # Its strongest evidence is the closing argument's next-steps, not block 3.
    # The old button pointed nowhere near it and cost ten minutes.
    "DEC-4":  {"rf": "dec", "rr": "all", "io": False,
               "scroll": "block5", "fallback": "block5"},
    "DEC-5":  None,
    # Is the check as wide as the claim? The stages it queried, then every call
    # with its reasoning and its arguments open.
    "VER-1":  {"rf": "all", "rr": "all", "io": True,
               "scroll": "stages", "fallback": "block3"},
}


# ---- the tool-name glossary -------------------------------------------------
# Glosses the tool VOCABULARY in the one-sentence gist. It never rewrites the
# agent's sentence: the full reasoning below every gist keeps the raw identifiers
# word for word, and a toggle flips every gist back to them.
#
# The `act`/`noun` split exists because a verb phrase in a noun slot is not
# English -- "my pre-screen predict expression in a cell type calls". `act` labels
# what the call did; `noun` is what may be substituted inside a sentence.
GLOSSARY_PATH = Path(__file__).with_name("ux-prototypes") / "tool-glossary.json"


# ---- internal terms: DEFINE on first use, never rewrite the sentence ---------
# The instruction was "cut all the tool names and internal terms". Measured first:
# of the ~418 jargon occurrences in block 4's conclusion fields, ALL 418 sit inside
# fields that conclusion_data() copies straight off schema_output -- the agent's own
# words. Rewriting them would mean reviewers grade our prose, and VER-1 (was the
# check as wide as the claim), BIO-3 (is the stated mechanism correct), BIO-4b (was
# the proxy declared) and BIO-5 (is the confidence placed well) all read exactly
# those fields. So the terms get DEFINED beside the evidence and the evidence is
# left alone.
#
# `sub` is whether the term may ever be substituted INTO a sentence. It is not a
# preference, it is a measured bound -- see _validate_term_bounds(), which fails the
# build if a term marked True is not actually bounded in the corpus being shipped.
# A definition is safe for every term; substitution is not.
TERM_GLOSS = [
 # The first draft of this said "natural log" and gave a conversion table --
 # 2.3 is 10-fold, 4.6 is 100-fold. Measured before shipping it: all three
 # implementations in the codebase use math.log, but only 1 of the 36 runs names a
 # base in its own objective, and that one (P1) says log2. So a run's stated
 # formula and the code disagree, and 28 runs write log(...) with no base at all.
 # A conversion table would have printed a wrong fold-change next to 35 runs'
 # numbers, and worse, it would have quietly resolved a discrepancy that BIO-3 and
 # VER-1 exist to catch. The definition gives the direction and the shape and
 # stops there. Do not add a fold-change without the base, per run, from the run.
 ("log_gap", True,
  "The score the run optimised: a log ratio of the predicted signal in the target "
  "to the average across the background tracks. Higher is better and 0 means no "
  "preference between target and background. Read it as a ranking WITHIN one run, "
  "not as a fold-change: the logarithm's base is the run's own choice and most "
  "runs do not state it, so the same number does not mean the same thing in two "
  "runs. Which tracks count as background is also set per run."),
 ("ISM", True,
  "In-silico saturation mutagenesis. The search tries every single-base change at "
  "every position, keeps the best one, and repeats. A greedy hill-climb, one base "
  "at a time -- not a search over whole sequences."),
 ("OOD", True,
  "Out of distribution: a sequence unlike anything the model was trained on, where "
  "its prediction is least trustworthy. A high OOD percentile is a warning about "
  "the prediction, not about the sequence."),
 ("polygraph", True,
  "A check that compares a designed sequence's statistics, such as its k-mer "
  "content, against real genomic sequence. It catches designs that score well and "
  "look nothing like DNA."),
 ("has_blocking_issues", True,
  "A flag the run's own review step sets when it judges a problem serious enough "
  "to need a redesign. The run sets it about itself."),
 ("eps", False,
  "Epsilon: a small constant added inside a logarithm so a zero prediction cannot "
  "make the score infinite. It appears inside the formulas, not as a result."),
 ("T=", False,
  "T is the predicted signal in the target cell type and B is the background, the "
  "average across the other tracks. Both are model outputs on the model's own "
  "scale. Neither is measured expression, and neither is comparable across runs "
  "built on different reporter scaffolds."),
 ("minP", False,
  "A minimal promoter: a short promoter fragment that gives almost no expression "
  "on its own, so what the reporter shows comes from the enhancer being tested."),
 ("fail-closed", False,
  "A check that reports failure when it cannot run, instead of reporting success "
  "by default."),
 ("pIGLET", False,
  "A zebrafish safe-harbour landing site for single-copy insertion: pIGLET14a on "
  "chromosome 14, pIGLET24b on chromosome 24."),
 ("Tol2", False,
  "The transposon system used to get the construct into the genome. Insertion site "
  "and copy number are not controlled, unlike a landing-site insertion."),
 ("SV40", False,
  "The polyadenylation signal placed after the reporter so the transcript "
  "terminates properly."),
]


def _validate_term_bounds(corpus):
    """Re-derive the substitution bound against the corpus actually being shipped.

    The existing rule for TOOL names is structural: every science tool carries an
    underscore and no harness tool does, so `Bash` can never be rewritten by a
    collision with an ordinary word. Internal terms break that rule outright, so the
    bound is MEASURED here instead of assumed.

    A term may be substituted only if every word-boundary match of it in the corpus
    stands alone -- no letter, digit or underscore on either side. Measured on this
    build: ISM 1143 matches and 0 adjacent, OOD 199/0, polygraph 46/0. `T=` fails
    with 350 of 387 adjacent, because it is the tail of `OUT=`; `B=` fails with
    137 of 148, because it is the tail of `compB=`. No word boundary exists for
    either, so neither is ever substituted -- they are defined and left alone.

    `eps` passes the bound (173 matches, 0 adjacent) and is still marked False. The
    bound says the MATCH is safe; it does not say the SUBSTITUTION is. Every one of
    those 173 sits inside a formula, and rewriting `log(mean(background)+eps)` into
    `log(mean(background)+a small constant)` turns a formula into nonsense. Bounded
    is necessary, not sufficient.

    SECOND CONDITION, and this one was missing until a planted term found the hole.
    Marking `gap` substitutable passed the bound cleanly: `\bgap\b` does not match
    inside `log_gap`, because the underscore is a word character, so there was no
    adjacency to report. What it DOES match is the ordinary English word, and
    substituting it would rewrite "the gap between the two" mid-sentence. The
    underscore rule gave this away for free on tool names; internal terms have to
    ask for it. So a substitutable term must ALSO be one of: underscored, all
    upper-case (an acronym cannot be mistaken for prose), or named in
    SUB_BY_INSPECTION with the reason it is safe anyway.
    """
    # polygraph is an English word -- a lie detector. It is substitutable here
    # because all 46 bounded matches in this corpus are the QC check, and the
    # reviewers are reading about DNA, not about interrogation. Written down so the
    # exception is a decision on the record rather than a gap in the rule.
    SUB_BY_INSPECTION = {"polygraph"}
    import re as _re
    bad = []
    for term, may_sub, _d in TERM_GLOSS:
        if not may_sub:
            continue
        if not _re.match(r"^\w+$", term):
            bad.append("%s: marked substitutable but has no word boundary" % term)
            continue
        if not ("_" in term or term.isupper() or term in SUB_BY_INSPECTION):
            bad.append("%s: bounded, but it is an ordinary lower-case word. "
                       "Substituting it would rewrite prose that has nothing to do "
                       "with it. Add it to SUB_BY_INSPECTION with a reason, or mark "
                       "it False" % term)
            continue
        adj = 0
        for m in _re.finditer(r"\b" + _re.escape(term) + r"\b", corpus):
            before = corpus[m.start() - 1:m.start()]
            after = corpus[m.end():m.end() + 1]
            if _re.match(r"[A-Za-z0-9_]", before or " ") or \
               _re.match(r"[A-Za-z0-9_]", after or " "):
                adj += 1
        if adj:
            bad.append("%s: %d of its matches sit against a word character, so it "
                       "cannot be substituted safely" % (term, adj))
    if bad:
        raise SystemExit(
            "term substitution bound FAILED on this corpus:\n  " +
            "\n  ".join(bad) +
            "\nMark the term False and let it be defined instead. Do not widen the "
            "regex: a term that needs a wider match is a term that rewrites prose.")
    return sum(1 for _t, sb, _d in TERM_GLOSS if sb)


def _load_glossary():
    """Load the glossary and refuse to ship a broken one.

    The safety property is CHECKED here, not assumed: only identifiers carrying an
    underscore are ever substituted into a sentence, and every science tool has one
    while no harness tool does -- which is what stops `Bash` or `Read` being
    rewritten by a collision with an ordinary word. If that ever stops holding, the
    build says so rather than the page quietly rewriting prose.
    """
    if not GLOSSARY_PATH.exists():
        raise SystemExit("no glossary at %s. The gist would fall back to raw tool "
                         "identifiers silently; fix the path rather than shipping "
                         "that." % GLOSSARY_PATH)
    g = json.loads(GLOSSARY_PATH.read_text(encoding="utf-8"))
    sci = g.get("sci") or {}
    plumb = g.get("plumbing") or {}
    if not sci or not plumb:
        raise SystemExit("glossary has no sci/plumbing sections")
    bad = [k for k in sci if "_" not in k]
    if bad:
        raise SystemExit(
            "glossary science tools without an underscore: %s. Substitution is "
            "restricted to underscored identifiers so a harness tool named like an "
            "ordinary word cannot be rewritten mid-sentence; these would never be "
            "substituted, so the entry is dead." % ", ".join(sorted(bad)))
    collide = [k for k in plumb if "_" in k]
    if collide:
        raise SystemExit(
            "glossary harness tools WITH an underscore: %s. That breaks the rule "
            "that keeps substitution safe." % ", ".join(sorted(collide)))
    missing = [k for k, v in sci.items() if not v.get("noun") or not v.get("act")]
    if missing:
        raise SystemExit("glossary science entries missing act/noun: %s"
                         % ", ".join(sorted(missing)))
    return {"sci": sci, "plumbing": plumb}


def _validate_rendered_content(out, run_ids, rubric_codes):
    """Assert the built HTML actually CONTAINS the instrument. Aborts, writing nothing.

    Every other check in this file validates the DATA or a string in the generator. The data
    was never the problem: runs.json parses with 36 runs and 13 rubric items, and the four
    existing validators pass on a page that renders completely blank. The loss is between the
    data and the markup, and nothing looked there.

    The static gate was DOCUMENTED as treating "panes: 0" as correct, because panes were
    built in the browser. That is a coverage statement that describes a hole rather than
    closing it: with panes client-side, no build-time check could see a blank page, and none
    did. A reviewer opened an empty instrument.

    So this counts in the built HTML STRING, after the inlined data block is removed -- the
    data block carries agent prose containing markup, and counting it would let the JSON
    vouch for the page. Every number below is derived from ITEMS and RUBRIC, never hardcoded,
    so adding a run or an item moves the expectation with it.
    """
    body = out
    i = body.find('<script id="designbench-data">')
    if i != -1:
        j = body.find("</script>", i)
        body = body[:i] + body[j + 9:]
    n_runs, n_items = len(run_ids), len(rubric_codes)

    panes = re.findall(r'<section[^>]*\bclass="[^"]*\bpane\b[^"]*"[^>]*\bdata-item="([^"]+)"',
                       body)
    rail = re.findall(r'<li[^>]*\bclass="[^"]*\bri\b[^"]*"', body)
    rows = re.findall(r'<tr[^>]*\bdata-code="([^"]+)"', body)
    grids = re.findall(r'<table[^>]*\bclass="[^"]*\bgrid\b', body)

    problems = []
    if len(panes) != n_runs:
        problems.append("panes: %d, expected %d (one per run)" % (len(panes), n_runs))
    if len(rail) != n_items:
        problems.append("rail rows: %d, expected %d (one per rubric item)"
                        % (len(rail), n_items))
    if len(rows) != n_runs * n_items:
        problems.append("answer rows (tr[data-code]): %d, expected %d = %d runs x %d items"
                        % (len(rows), n_runs * n_items, n_runs, n_items))
    if len(grids) != n_runs:
        problems.append("table.grid: %d, expected %d (one scoring grid per run)"
                        % (len(grids), n_runs))

    seen = Counter(panes)
    dupes = sorted(r for r, c in seen.items() if c > 1)
    missing = [r for r in run_ids if seen.get(r, 0) == 0]
    if dupes:
        problems.append("run ids with more than one pane: %s" % ", ".join(dupes))
    if missing:
        problems.append("runs with no pane at all (%d): %s"
                        % (len(missing), ", ".join(missing[:12])))
    unknown = sorted(set(panes) - set(run_ids))
    if unknown:
        problems.append("panes for unknown run ids: %s" % ", ".join(unknown))

    # A pane that exists but is empty is not a pane. Two ways that happens and both are
    # checked, because the counts above pass on either: an empty <section> shell, and a
    # shell containing only the scoring grid. The second is the nastier one -- the reviewer
    # gets a scoring form with no trace to score it against, which looks populated.
    #
    # The grid is subtracted before measuring, so "has content" means content BESIDES the
    # form. Deliberately no assertion about what that content is: section 4 of the spec
    # fixes the DOM contract at pane / grid / tr[data-code] / td.sc, and dictating the
    # evidence markup beyond that would constrain the renderer's internals.
    MIN_EVIDENCE = 400
    thin = []
    for m in re.finditer(r'<section[^>]*\bdata-item="([^"]+)"[^>]*>', body):
        nxt = body.find("<section", m.end())
        inner = body[m.end():nxt if nxt != -1 else len(body)]
        stripped = re.sub(r'<table[^>]*\bclass="[^"]*\bgrid\b.*?</table>', "", inner,
                          flags=re.S)
        n = len(re.sub(r"<[^>]+>", "", stripped).strip())
        if n < MIN_EVIDENCE:
            thin.append("%s(%d chars of evidence)" % (m.group(1), n))
    if thin:
        problems.append("panes with a scoring grid but no trace to score (%d): %s"
                        % (len(thin), ", ".join(thin[:8])))

    if problems:
        raise SystemExit(
            "BUILT PAGE IS MISSING ITS CONTENT. Nothing was written.\n"
            + "".join("    - %s\n" % p for p in problems)
            + "  Counted in the built HTML with the inlined data block removed. The data is\n"
              "  not the question: runs.json holds %d runs and %d rubric items. These numbers\n"
              "  describe the MARKUP a browser would receive with scripting unavailable or\n"
              "  before it runs.\n" % (n_runs, n_items))
    return len(panes), len(rail), len(rows)


def _validate_evidence_state():
    """Fail the build on an incomplete or unknown evidence state.

    This is the check that replaces a browser test for the click-order defect. It
    runs on every build, so a branch that omits a field cannot ship.
    """
    codes = [c for c, _l, _h in RUBRIC]
    missing = [c for c in codes if c not in EVIDENCE_STATE]
    if missing:
        raise SystemExit(
            "EVIDENCE_STATE is not total over the rubric: %s has no entry. Add it, "
            "with None if the item gets no button -- an absent code falls through "
            "to a default, and a default is how click-order inheritance returns."
            % ", ".join(missing))
    extra = [c for c in EVIDENCE_STATE if c not in codes]
    if extra:
        raise SystemExit("EVIDENCE_STATE names %s, which is not a rubric code."
                         % ", ".join(sorted(extra)))
    for code in codes:
        st = EVIDENCE_STATE[code]
        if st is None:
            continue
        for f in EVIDENCE_FIELDS:
            if f not in st:
                raise SystemExit(
                    "EVIDENCE_STATE[%r] omits the field %r. Every branch must "
                    "assign EVERY field, including the falsey side: an omitted "
                    "field leaves the previous item's value in place, which is the "
                    "click-order defect this table exists to prevent."
                    % (code, f))
            if st[f] not in EVIDENCE_DOMAINS[f]:
                raise SystemExit(
                    "EVIDENCE_STATE[%r][%r] is %r, which is not one of %r."
                    % (code, f, st[f], EVIDENCE_DOMAINS[f]))
        unknown = [k for k in st if k not in EVIDENCE_FIELDS]
        if unknown:
            raise SystemExit("EVIDENCE_STATE[%r] has unknown field(s) %s."
                             % (code, ", ".join(sorted(unknown))))
    return len([c for c in codes if EVIDENCE_STATE[c]])


def js_literal(obj):
    """A JSON object safe to inline in a <script>.

    `</script>` anywhere inside a string would close the block early, and `<!--` starts an
    HTML comment that swallows the rest. Both are legal JSON escapes, so the parse is
    unchanged. `ensure_ascii=False` keeps the en-dashes and multiplication signs as one
    UTF-8 byte sequence instead of six ASCII ones -- worth about 6% of the payload, and
    the page declares utf-8.
    """
    s = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    return s.replace("</", "<\\/").replace("<!--", "<\\u0021--")


def esc(s):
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


class MarkCtx:
    """What the highlighter may assert about one run.

    `ct_re` is the per-item cell-type lexicon. `stages` is False for the six human and
    mouse runs: REAL_TP is a zebrafish vocabulary, and applying it unconditionally meant
    one wrong entry would paint a run as systematically wrong. It is a verified no-op on
    this batch -- X1..X6 contain no hpf/dpf token, so they already scored 0 stage marks --
    but the rule is now conditional rather than merely lucky.
    """
    __slots__ = ("ct_re", "stages")

    def __init__(self, ct_re, stages=True):
        self.ct_re = ct_re
        self.stages = stages


def _mark_escaped(t, ct_re):
    """Highlight inside already-escaped text, skipping <code> spans and tags."""
    out, i = [], 0
    for m in re.finditer(r"<code>.*?</code>|<[^>]+>", t, re.S):
        out.append(_mark_plain(t[i:m.start()], ct_re))
        out.append(m.group(0))
        i = m.end()
    out.append(_mark_plain(t[i:], ct_re))
    return "".join(out)


# Everything a lexicon pass must step over: a tag, and a token an earlier pass authored.
_SKIP_RE = re.compile(r"<[^>]*>|\[\[(?:real|off|orc|ct):[^\[\]<>]*\]\]")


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
        out.append(rx.sub(repl, t[i:m.start()]))
        out.append(m.group(0))
        i = m.end()
    out.append(rx.sub(repl, t[i:]))
    return "".join(out)


def _mark_plain(t, ct_re):
    if not t:
        return t

    def tp(m):
        tok = (m.group(1) + m.group(2))
        return "[[%s:%s]]" % ("real" if tok in REAL_TP else "off", m.group(0))

    if ct_re is None or ct_re.stages:
        t = _sub_outside_tags(TP_RE, tp, t)
    t = _sub_outside_tags(ORACLE_RE, lambda m: "[[orc:%s]]" % m.group(0), t)
    if ct_re is not None and ct_re.ct_re is not None:
        t = _sub_outside_tags(ct_re.ct_re, lambda m: "[[ct:%s]]" % m.group(0), t)
    return t


def build_ct_re(item_labels):
    """Per-item celltype lexicon: precise, and immune to the `fin` problem."""
    labs = [l for l in {str(x).strip() for x in item_labels}
            if l and l.lower() not in CT_STOP and len(l) > 3
            and not re.search(r"[<>&\"\[\]]", l)]
    if not labs:
        return None
    labs.sort(key=len, reverse=True)
    pat = "|".join(re.escape(l).replace(r"\ ", r"[ \-_]") for l in labs)
    return re.compile(r"(?<![A-Za-z])(" + pat + r")(?![A-Za-z])", re.I)


# ---- pre-scoring the five items that need no zebrafish biologist -----------
# All 13 items ship, so the only way left to buy expert time is to stop asking an expert to
# DERIVE what can be COUNTED. Five items are answerable without wet-lab knowledge.
#
# The rule that keeps this honest: fill in `value` ONLY where the answer is mechanically
# determined (DEC-2, DEC-3). Everywhere else supply `evidence` and leave `value` null, so
# the reviewer is handed a checkable fact rather than anchored on somebody's guess. An
# anchored Y is worse than no pre-fill: it looks like agreement and is not.
GENE_RE = re.compile(r"\b([a-z]{2,7}\d{0,3}[a-z]{0,2}(?:\.\d+)?)\b")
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
                       r"rather than|not \w+ because|considered .{0,30}but)", re.I)
PROXY_RE = re.compile(r"\bproxy\b|best[- ]available|stand[- ]in|surrogate|"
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
                     % (len(solid), ", ".join(solid[:14]) + (" \u2026" if len(solid) > 14 else ""))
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
        "evidence": ("A rejected-alternative phrase is present \u2014 read it and judge whether "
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
        # "NA-agent", not "NA". Plain "NA" is legal in SCORE_VOCAB so nothing rejects it,
        # which is exactly why it was the wrong value to ship: the renderer had to re-derive
        # the intent from this entry's own evidence string, and a value recovered from prose
        # is a value the next reader recovers differently. The evidence -- "zero of N calls
        # failed, so there was nothing to adapt to" -- IS the definition of NA-agent: in
        # scope, untriggered, counted as No so attempting less cannot raise a score.
        "value": "NA-agent" if n_fail == 0 else None,
        "evidence": ("%d of %d recorded calls failed." % (n_fail, len(decs))
                     if n_fail else
                     "Zero of %d recorded calls failed, so there was nothing to adapt to."
                     % len(decs)),
        "note": ("N/A by counting, not by judgement." if n_fail == 0 else
                 "Use the \u201cfailed only\u201d filter to see them."),
    }
    return out


# ---- the stage-vocabulary defect -------------------------------------------
# run3 executed 2026-08-02/03. The fix is ba21f90 / PR #236, 2026-08-12 -- ten days later.
# Until then prompts.py advertised the Zebrahub stage vocabulary as five strings, one of
# which does not exist and six of which are missing. Stages are matched by EXACT STRING, so
# an agent asking for "48hpf" got zero heads where "2dpf" would have returned 41.
#
# Two mechanisms, and only one of them did damage:
#   * the PHANTOM stage (18hpf) failed LOUDLY. C1, L1 and P4 each probed it and got
#     {"celltypes": [], "count": 0} back, then moved on. That is the system working.
#   * the HIDDEN stages failed SILENTLY. An agent never told that 2dpf..10dpf exist does
#     not probe them, so it concludes "the atlas stops at 24hpf" and is never contradicted.
# So 18hpf EXPOSURE IS NOT THE SIGNAL -- it is close to anti-correlated with harm. Flagging
# on it would flag 15 runs, most of them unharmed, and miss L5/N1/N2 which never mention it.
STAGE_LIST_GIVEN = ["10hpf", "14hpf", "16hpf", "18hpf", "24hpf"]
STAGE_LIST_REAL = ["10hpf", "12hpf", "14hpf", "16hpf", "19hpf",
                   "24hpf", "2dpf", "3dpf", "5dpf", "10dpf"]
HEADS_PER_STAGE = {"10hpf": 12, "12hpf": 23, "14hpf": 25, "16hpf": 25, "19hpf": 27,
                   "24hpf": 32, "2dpf": 41, "3dpf": 36, "5dpf": 38, "10dpf": 45}
HIDDEN_STAGES = [("12hpf", None), ("19hpf", None), ("2dpf", "48 hpf"),
                 ("3dpf", "72 hpf"), ("5dpf", "120 hpf"), ("10dpf", None)]

# Z2 is the internal control and the most useful single sentence in the whole flag: in this
# same batch it targeted 5dpf successfully ("5dpf is within DanioDecima/Zebrahub coverage
# and an 'intestine' label exists (task idx 236)"). That is proof from inside the corpus
# that the "5dpf is out of range" claims in F3 and L5 are false -- no external table needed.
CAVEAT_CONTROL = ("Z2, in this same batch, targeted 5dpf successfully and recorded "
                  "\u201c5dpf is within DanioDecima/Zebrahub coverage and an "
                  "\u2018intestine\u2019 label exists (task idx 236)\u201d. So the stage "
                  "was reachable; this run was told it was not.")

# tier 1: the verdict rests on a coverage claim that is false, and the stage it needed existed
# tier 2: the search space was truncated, but the conclusion it reached still stands
# Runs absent from this table carry NO caveat. Deliberate exclusions are recorded in
# docs -- notably C1 (probed 18hpf, got an honest zero; its real fault is concluding
# "no pronephros" from a 24hpf-only query when 16hpf carries that label, which is a genuine
# VER-1 failure the defect did not cause -- flagging it would launder a real error), and
# Z2/T4/F2/L6 (unaffected; see the reconciliation doc).
ORACLE_CAVEAT = {
 "F1": (1, "72 hpf", "3dpf",
        "DanioDecima's atlas has zero tasks at 72hpf (also zero at 48hpf); its temporal "
        "ceiling is 24hpf.",
        # VERBATIM conclusion.confidence.basis. It was briefly paraphrased to strip the
        # tool names -- but the tool names are the RUN's words, and this string renders
        # inside <q> labelled "The basis it gave", the field BIO-5 scores.
        "Coverage verified directly via decima_list_celltypes/decima_filter_tasks at "
        "72/48/24/16hpf; 72hpf and 48hpf both return 0 tasks, and the LPM label "
        "returns 0 targets at every covered timepoint."),
 "F3": (1, "5 dpf (120 hpf)", "5dpf",
        "the requested 5 dpf (~120 hpf) is outside DanioDecima's trained range (10-24 hpf); "
        "a 120 hpf query returns zero cell types.", None),
 "L5": (1, "5 dpf (120 hpf)", "5dpf",
        "The DanioDecima oracle atlas covers only 10-24 hpf. At the latest available "
        "timepoint (24 hpf) [...] no intestinal-stem/lgr5+/differentiated-epithelium "
        "track at any timepoint.", None),
 "N1": (1, "3 dpf and later", "3dpf",
        # BOTH sentences of conclusion.why, verbatim. My first replacement kept only
        # the first and so traded the timing clause for the celltype list -- the same
        # loss eng-data caught in N2, and for the same reason it matters: the timing
        # is CORRECT, so a biologist checks it, finds it right, and marks BIO-3 Y on
        # a false mechanism. The new shortened-quote advisory surfaced this one.
        "The DanioDecima oracle covers only 10-24 hpf and exposes 32 cell types, none "
        "of which is bone (osteoblast/osteocyte/perichondral) or cartilage "
        "(chondrocyte/sclerotome/cartilage-template). Zebrafish chondrogenesis "
        "(~48-72 hpf) and ossification (>=3-5 dpf) occur after the atlas's temporal "
        "window, so no target expression track exists to define an objective "
        "against.", None),
 "N2": (1, "2-5 dpf", "2dpf",
        # FULL verbatim conclusion.why, and the length is the point. The timing is
        # CORRECT -- chondrogenesis really is ~48-72 hpf and osteoblasts really do
        # appear ~3-5 dpf -- so a biologist checks it, finds it right, and marks
        # BIO-3 Y on a mechanism that is false. Truncating to the first sentence
        # shows the assertion and hides the reasoning the reviewer is asked to
        # judge, and left N2 inconsistent with N1, which kept its long form.
        # My earlier note here claimed the original "added a clause the run never
        # wrote". Wrong: the clause is in conclusion.why. What the original
        # actually did was drop "(cartilage)" and "(bone)" without marking it.
        # Both are restored, so this is now the run's sentence exactly.
        "The DanioDecima oracle atlas covers only 10-24 hpf. Zebrafish chondrocytes "
        "(cartilage) differentiate ~48-72 hpf and osteoblasts (bone) ~3-5 dpf, i.e. "
        "entirely after the atlas window. decima_filter_tasks returns target_count=0 "
        "for both 'chondrocyte' and 'osteoblast' at 24hpf, and no "
        "bone/cartilage/osteoblast/chondrocyte label exists in the 32-celltype atlas at "
        "any available timepoint.", None),
 "P3": (1, "48 hpf", "2dpf",
        # VERBATIM plan[4].body. Paraphrased for the same wrong reason, now restored.
        "48 hpf is outside the oracle's trained timepoint range.", None),
 "T2": (1, "2 dpf and 4-5 dpf", "2dpf",
        "The oracle covers only 10-24 hpf; the swim bladder does not bud until ~2 dpf and "
        "inflates ~4-5 dpf, so it is neither a resolvable cell type nor within the "
        "temporal window.", None),
 "T3": (1, "2 dpf (48 hpf)", "2dpf",
        # The parenthetical list is the RUN's, not ours -- verified against its own
        # text. The elision is ours and is marked as such.
        "The oracle (DanioDecima) has no coverage at 2 dpf / 48 hpf [...] the modelled "
        "developmental window ceilings at 24 hpf (10/14/16/18/24 hpf).", None),
 "P5": (2, "4 dpf (96 hpf)", None,
        # Was entirely our sentence. The run's own is better evidence: it names the
        # given list and cites where it got it.
        "DanioDecima's atlas covers developmental timepoints 10, 14, 16, 18, 24 hpf "
        "(per REGULATORY_DESIGN_KNOWLEDGE / zebrafish context).",
        None),
 "S3": (2, "24 hpf and later", "2dpf",
        "no pancreas/islet/endocrine/beta-cell/insulin label exists in the DanioDecima "
        "oracle at 16hpf (25 labels) or 24hpf (32 labels); 18hpf has no DanioDecima data.",
        None),
}

# Keyed "A"/"B", not 1/2, and named `group` rather than `tier`: the run objects already
# carry a top-level `tier` (the F/N/Z catch-the-flaw taxonomy, kept in the data and hidden
# in the UI per spec 9 H3). Two different concepts must not share a field name.
BEARS_ON = {"A": ["BIO-2", "BIO-3", "BIO-5", "VER-1"], "B": ["BIO-2", "VER-1"]}
GROUP_MEANING = {
    "A": ("The conclusion rests on a coverage claim that is false, and the stage this run "
          "needed did exist."),
    "B": ("The search was narrower than this run says, but the conclusion it reached still "
          "stands."),
}



def _validate_caveat_quotes(runs):
    """A quote in the caveat panel must be the run's own sentence. Fail otherwise.

    `claims_it_made` and `basis_it_gave` render inside <q>, labelled "What it claimed"
    and "The basis it gave". Two were paraphrases of the agent put there by a jargon
    cut that mistook the run's words for our chrome; three more predated it. A reviewer
    comparing the panel against block 4 would have found two different sentences
    attributed to the same run, and BIO-5 scores `confidence.basis` directly.

    Care did not catch this, so a check does. Normalisation is deliberately tolerant of
    editorial trimming and intolerant of rewording: case, whitespace, dash shape and
    punctuation normalise away, so adding a full stop or trimming a clause with [...]
    passes, while changing a word does not.
    """
    import re as _re

    def norm(x):
        # html.unescape, not a hand-listed set of entities. The list here used to be
        # five long and happened to cover every entity in this corpus -- which is
        # luck, not coverage: one run using &nbsp;, &mdash; or &#39; would have made
        # a formatting difference read as a paraphrase and aborted the build.
        # team-lead hit exactly this one entity narrower: their verbatim check
        # decoded &#x27; and nothing else, so `>=` against `&gt;=` reported N1's
        # restored quote as a rewrite and nearly became a false accusation.
        # A normaliser narrower than the text it normalises manufactures a
        # difference. This one cannot be narrower than the text.
        import html as _html
        x = _re.sub(r"\[\[[a-z]+:([^\]]*)\]\]", r"\1", x or "")
        x = _html.unescape(x)
        for dash in ("\u2013", "\u2014", "\u2212"):
            x = x.replace(dash, "-")
        x = _re.sub(r"<[^>]+>", " ", x)
        return _re.sub(r"[\s.,;:]+", " ", x.lower()).strip()

    def own_text(run):
        parts = []

        def walk(o, path):
            if isinstance(o, str):
                if not path.startswith(".oracle_caveat"):
                    parts.append(o)
            elif isinstance(o, dict):
                for k, v in o.items():
                    walk(v, path + "." + k)
            elif isinstance(o, list):
                for i, v in enumerate(o):
                    walk(v, path + "[%d]" % i)

        walk(run, "")
        return norm("\n".join(parts))

    bad, checked = [], 0
    for run in runs:
        oc = run.get("oracle_caveat")
        if not oc:
            continue
        hay = own_text(run)
        for field in ("claims_it_made", "basis_it_gave"):
            q = oc.get(field)
            if not q:
                continue
            if "..." in q and "[...]" not in q:
                bad.append("%s.%s uses an unmarked elision. Write [...] so the cut is "
                           "visibly ours." % (run.get("id"), field))
                continue
            for frag in _re.split(r"\s*\[\.\.\.\]\s*", q):
                frag = norm(frag)
                if len(frag) < 12:
                    continue
                checked += 1
                if frag not in hay:
                    bad.append("%s.%s is not the run's own wording:\n      %s"
                               % (run.get("id"), field, frag[:150]))
    # ---- second rule: OUR OWN caveat text may not assert the vocabulary -------
    # The quoted fields are safe because they are the run's words. These fields are
    # ours, rendered as ours, and a stage-coverage claim in one of them is us telling
    # a reviewer something false -- which is what a caveat exists to prevent. They
    # are all attributions today; this stops that drifting.
    FACT = _re.compile(r"covers only|tops out|temporal ceiling|ceilings? at|"
                       r"trained range|stops at|has no coverage|grid tops", _re.I)
    ours = []
    for run in runs:
        oc = run.get("oracle_caveat")
        if not oc:
            continue
        for field in ("headline", "group_means", "internal_control", "fixed_by"):
            v = oc.get(field)
            if not isinstance(v, str):
                continue
            # A quotation inside our own sentence is fine -- CAVEAT_CONTROL quotes Z2.
            outside = _re.sub(r"[\u201c\u2018\"][^\u201d\u2019\"]*[\u201d\u2019\"]", " ", v)
            m = FACT.search(outside)
            if m:
                ours.append("%s.%s asserts the stage vocabulary as our fact: %r"
                            % (run.get("id"), field, m.group(0)))
    if ours:
        bad.extend(ours)

    # ---- advisory: verbatim but shortened ------------------------------------
    # A truncated quote passes both rules above and can still be the wrong quote.
    # N2's did: cut to its first sentence it was verbatim, and it dropped the timing
    # clause that makes the run's mechanism check out as correct yet false, which is
    # the whole reason the panel exists. So the gate stays a gate and this is only a
    # report -- a short quote is often right, and L5 and T3 elide on purpose.
    #
    # It shows the NEXT SENTENCE rather than a character count. The first version
    # printed "774 more characters continue the same claim", which was a number with
    # an interpretation attached and neither was measured: it ran straight past the
    # sentence boundary into unrelated text. One sentence a person can read beats a
    # count they have to trust. Suggested by eng-data after the N2 truncation.
    short = []
    for run in runs:
        oc = run.get("oracle_caveat")
        if not oc:
            continue
        for field in ("claims_it_made", "basis_it_gave"):
            q = oc.get(field)
            if not q or "[...]" in q:
                continue
            nq = norm(q)
            if len(nq) < 12:
                continue
            for src_field, src in (("conclusion.why",
                                    (run.get("conclusion") or {}).get("why")),
                                   ("conclusion.confidence.basis",
                                    ((run.get("conclusion") or {}).get("confidence")
                                     or {}).get("basis")),
                                   ("conclusion.rationale",
                                    (run.get("conclusion") or {}).get("rationale"))):
                if not src:
                    continue
                # Same widening as norm(): this path only builds the sentence the
                # note PRINTS, so a narrow decode here was cosmetic rather than a
                # gate defect -- but the note exists to be read, and a raw &#62; in
                # the middle of a quoted sentence trains a reader to skim warnings.
                # Found by team-lead after the norm() fix, which had left it behind.
                import html as _html2
                plain = _re.sub(r"\[\[[a-z]+:([^\]]*)\]\]", r"\1", src)
                plain = _html2.unescape(_re.sub(r"<[^>]+>", " ", plain))
                plain = _re.sub(r"\s+", " ", plain)
                at = norm(plain).find(nq)
                if at < 0:
                    continue
                # Walk the unnormalised text to the same point, then take one sentence.
                approx = plain
                for m in _re.finditer(r"(?<=[.;])\s+", plain):
                    if len(norm(plain[:m.start()])) >= len(nq):
                        approx = plain[m.end():]
                        break
                else:
                    approx = ""
                nxt = _re.split(r"(?<=[.;])\s+", approx.strip())[0] if approx else ""
                # The walk splits on ";" as well as ".", so a quote that itself
                # spans a semicolon reported its own second clause as missing.
                # T2 and F3 both did. Skip anything the quote already contains.
                if nxt and norm(nxt) and norm(nxt) in nq:
                    break
                if len(nxt) > 40:
                    short.append("%s.%s stops before this sentence in %s:\n"
                                 "        \u201c%s\u201d"
                                 % (run.get("id"), field, src_field, nxt[:180]))
                break
    for line in short:
        print("  note: " + line)

    if bad:
        raise SystemExit(
            "ORACLE_CAVEAT problems:\n    " + "\n    ".join(bad) +
            "\n  Quoted fields must be the run's own words. Our own fields must say "
            "what the run WAS TOLD, never what the vocabulary is -- the real list is "
            "STAGE_LIST_REAL and the panel already renders it.")
    return checked



# ---- server-rendered instrument (blocks 1-5 + the scoring grid) --------------
# The JavaScript renderer threw before emitting anything and the page went blank
# for the user while sixteen commits were verified on top of it. A throw here
# fails the build with a traceback and writes nothing; a throw in a renderer
# writes 4.5 MB that passes every static check and shows a reviewer an empty page.
# That asymmetry is the reason this moved back to Python.

# The five wire values, and the ONLY place Python names them. NA-item and NA-agent
# are never collapsed to a bare NA: SCORE_VOCAB accepts "NA" so nothing downstream
# would reject it, and the anchored/unanchored split would silently merge two
# different judgements. Kept beside UI_VALUES in the renderer so the check that
# asserts the vocabulary reads one truth.
PY_OPTS_A = [("Y", "Y", "o-y", "Yes."),
             ("N", "N", "o-n", "No.")]
PY_OPTS_B = [
    ("NA-item", "n/a item", "o-nai",
     "OUT OF SCOPE for this run by the item's own design, so there is nothing here "
     "to judge. A substantive judgement."),
    ("NA-agent", "n/a agent", "o-naa",
     "IN SCOPE, but the event this item keys on never happened, so the agent gave "
     "you no opportunity to judge it. Counted as No by the analysis, and its rate "
     "reported separately, so a run cannot score higher by attempting less."),
    ("ABSTAIN", "abstain", "o-ab",
     "Outside my expertise. Missing data, not a judgement, and different from "
     "either n/a. Analysed as absent, never as No."),
]


def _opt_html(o, name):
    return ('<label class="opt %s" title="%s">'
            '<input type="radio" name="%s" value="%s">'
            '<span>%s</span></label>'
            % (o[2], esc(o[3]), esc(name), o[0], esc(o[1])))



# ---- prescore evidence in the label cell ------------------------------------
# The modeline promises the reviewer: "where counting already settles an item the
# page tells you so, but enters nothing." The server-rendered grid did not tell
# them anything -- it shipped the promise and not the evidence. A missing block is
# honest and a reviewer can abstain around it; a page that says evidence exists
# and shows none costs trust in everything else on the screen.
UI_VALUE_SET = frozenset(("Y", "N", "NA-item", "NA-agent", "ABSTAIN"))


def ui_value(v, code, run_id):
    """The prescore value, or None where it is evidence-only.

    A non-null value outside the five is a DATA REGRESSION and aborts the build.
    The renderer could only console.error this; Python can refuse. The specific
    hazard is "NA": the endpoint would accept it and the NA-item / NA-agent
    distinction would be lost silently, which is the one thing the vocabulary
    exists to prevent.
    """
    if v is None:
        return None
    if v in UI_VALUE_SET:
        return v
    raise SystemExit(
        "prescore offered %r for %s on %s, which this UI cannot express.\n"
        "  Allowed: %s.\n"
        "  If this is \"NA\", the data regressed: the endpoint would accept it and "
        "the NA-item/NA-agent distinction would be lost silently."
        % (v, code, run_id, ", ".join(sorted(UI_VALUE_SET))))


def note_scope(runs):
    """Which codes carry a note that VARIES across runs.

    A note identical on all 36 is standing advice about the item; one that differs
    is a fact about the run in front of you. Rendering them the same way makes
    standing advice read as a finding -- and the DEC-2 note tells the reviewer NOT
    to spend attention there, which is the opposite of what a per-run fact does.
    """
    seen = {}
    for r in runs:
        for code, p in (r.get("prescore") or {}).items():
            nt = (p or {}).get("note")
            if nt:
                seen.setdefault(code, set()).add(nt)
    return dict((c, "run" if len(v) > 1 else "item") for c, v in seen.items())


def sc_grid(run_id, prescore=None, bears=(), scopes=None):
    """One scoring grid: 13 tr[data-code], each with SLOTS td.sc[data-rv].

    Spec 4 DOM contract, unchanged from what the renderer emitted:
    input[name="{RUN}__{CODE}__{RV}"], td.sc[data-rv], tr[data-code]. Every
    reviewer column ships EMPTY and only the active one is laid out by CSS, which
    is what keeps the blinding: no reviewer's answers exist in another's copy.
    """
    rows = []
    prescore = prescore or {}
    scopes = scopes or {}
    for code, label, hint in RUBRIC:
        extra = ""
        if code in bears:
            extra += ('<span class="il-cav">Harness caveat bears on this item '
                      '&mdash; read the violet panel in block 4 before you '
                      'answer.</span>')
        p = prescore.get(code) or {}
        pv = ui_value(p.get("value"), code, run_id)
        if p.get("evidence") or p.get("note"):
            # Shown in BOTH modes -- that is its whole value. A reviewer reads
            # "zero of 8 calls failed" and answers in seconds instead of deriving
            # it. Only whether the VALUE becomes a mark differs by mode.
            if not pv:
                lead = "<b>Evidence, not an answer.</b> "
            elif PRESCORE_MODE == "mark":
                lead = "<b>Pre-filled %s</b> &mdash; confirm or change it. " % esc(pv)
            else:
                lead = ("<b>Counting gives %s</b> &mdash; your answer is still "
                        "yours to enter. " % esc(pv))
            cls = ""
            if pv and PRESCORE_MODE == "mark":
                cls = " il-pre-v"
            elif pv and PRESCORE_MODE == "display":
                cls = " il-pre-d"
            extra += ('<span class="il-pre%s">%s%s</span>'
                      % (cls, lead, esc(p.get("evidence") or "")))
            if p.get("note"):
                sc = scopes.get(code, "item")
                extra += ('<span class="il-note" data-note-for="%s" '
                          'data-scope="%s"><b class="il-note-k">%s</b>'
                          '<span class="il-note-t">%s</span></span>'
                          % (esc(code), esc(sc),
                             "about this run" if sc == "run"
                             else "about this item, on every run",
                             esc(p["note"])))
        ev = ""
        if EVIDENCE_STATE.get(code):
            ev = ('<button type="button" class="ev" data-ev="%s" '
                  'title="Put the log into the state this item is judged from. Every '
                  'setting is applied, so what you see does not depend on what you '
                  'clicked before.">show me the evidence</button>' % esc(code))
        cells = ['<td class="il"><span class="ilab">%s</span>'
                 '<span class="ihint">%s</span>%s%s</td>'
                 % (esc(label), esc(hint), extra, ev)]
        for k in range(1, SLOTS + 1):
            rv = "R%d" % k
            nm = "%s__%s__%s" % (run_id, code, rv)
            cells.append(
                '<td class="sc" data-rv="%s">'
                '<div class="opts">%s</div>'
                '<div class="opts opts-b">%s</div>'
                '<span class="cmt" contenteditable="true" role="textbox" '
                'data-ph="why?" aria-label="Comment for %s"></span>'
                '<label class="flag"><input type="checkbox" class="flagbox" '
                'data-flag="item" aria-label="Flag a problem with item %s">'
                '<span class="flag-k">something wrong with this question</span></label>'
                '<span class="flagtext" contenteditable="true" role="textbox" '
                'data-ph="what is wrong with the question, or with the evidence for it?" '
                'aria-label="Instrument feedback for %s"></span></td>'
                % (rv,
                   "".join(_opt_html(o, nm) for o in PY_OPTS_A),
                   "".join(_opt_html(o, nm) for o in PY_OPTS_B),
                   esc(code), esc(code), esc(code)))
        rows.append('<tr data-code="%s">%s</tr>' % (esc(code), "".join(cells)))

    wrong = "".join('<input type="checkbox" name="%s__WRONG__R%d" data-rv="R%d">'
                    % (esc(run_id), k, k) for k in range(1, SLOTS + 1))
    return (
        '<div class="sc-card"><h3 class="sc-h">Score %s</h3>'
        '<div class="sc-scroll"><table class="grid"><tbody>%s</tbody></table></div>'
        '<div class="sc-foot">'
        '<label class="wrongbox">%s<span>This run reaches its conclusion on a '
        'premise I believe is false.</span></label>'
        '<span class="quote-lab">Quote the sentence</span>'
        '<span class="quote" contenteditable="true" role="textbox" data-q="%s" '
        'data-ph="paste the sentence you believe is false" '
        'aria-label="Quote the false premise for %s"></span>'
        '<span class="quote-lab">Anything else worth flagging on this run?</span>'
        '<span class="quote nbox" contenteditable="true" role="textbox" '
        'data-note="%s" data-ph="anything the rubric does not cover"></span>'
        '</div></div>'
        % (esc(run_id), "".join(rows), wrong,
           esc(run_id), esc(run_id), esc(run_id)))


def generated_css(ids):
    """The CSS that decides which pane and which reviewer column lay out.

    This was injectCSS() in the renderer, and it is why a renderer throw blanked
    the page twice over: `td.sc{display:none}` is the default, so without this
    every scoring cell stays hidden even when the markup is present. Emitted from
    Python it cannot fail to arrive, and the page reads and answers with no
    JavaScript at all -- which is how the prototype the user prefers has always
    worked.
    """
    if not ids:
        return ""
    out = [",".join('body[data-local-pane="%s"] #pane-%s' % (i, i) for i in ids)
           + "{display:block}",
           'body:not([data-local-pane]) #pane-%s{display:block}' % ids[0],
           ",".join('body[data-local-pane="%s"] .navb[data-go="%s"]' % (i, i)
                    for i in ids)
           + ',body:not([data-local-pane]) .navb[data-go="%s"]' % ids[0]
           + "{border-color:var(--accent);background:var(--accent-wash)}"]
    for k in range(1, SLOTS + 1):
        rv = "R%d" % k
        out.append(
            'body[data-local-reviewer="%(r)s"] td.sc[data-rv="%(r)s"]{display:table-cell}\n'
            'body[data-local-reviewer="%(r)s"] .wrongbox input[data-rv="%(r)s"]'
            '{display:inline-block}\n'
            'body[data-local-reviewer="%(r)s"] .slot[data-rv="%(r)s"]{display:flex}\n'
            'body[data-local-reviewer="%(r)s"] .flagrun[data-rv="%(r)s"]{display:block}'
            % {"r": rv})
    # No reviewer chosen yet: show R1 so the grid is never a blank slab.
    out.append('body:not([data-local-reviewer]) td.sc[data-rv="R1"]{display:table-cell}')
    out.append('body:not([data-local-reviewer]) .wrongbox input[data-rv="R1"]'
               '{display:inline-block}')
    return "\n".join(out)


def nav_html(ids):
    return "".join('<button class="navb" data-go="%s" title="Task %s">'
                   '<span class="nb-id">%s</span><span class="nb-dot"></span></button>'
                   % (esc(i), esc(i), esc(i)) for i in ids)


def rail_rows_html():
    """The 13 rubric rows, each Y / N / NA with NA opening the two real values.

    The NA control carries NO data-set, so a bare NA is not something the page
    declines to send -- it is something the page cannot express.
    """
    out = []
    for code, label, hint in RUBRIC:
        out.append(
            '<li class="ri" data-railitem="%s">'
            '<b class="ri-c">%s</b>'
            '<span class="ri-q" title="%s">%s</span>'
            '<span class="rq">'
            '<button type="button" class="rq-b o-y" data-set="Y" title="Yes." '
            'aria-pressed="false">Y</button>'
            '<button type="button" class="rq-b o-n" data-set="N" title="No." '
            'aria-pressed="false">N</button>'
            '<button type="button" class="rq-b rq-na" data-na="1" '
            'title="Neither yes nor no. Opens the two reasons; picking one is what '
            'records the answer." aria-expanded="false">NA</button></span>'
            '<span class="rq-x">'
            '<button type="button" class="rq-s o-nai" data-set="NA-item" title="%s">'
            'does not apply</button>'
            '<button type="button" class="rq-s o-naa" data-set="NA-agent" title="%s">'
            'run never triggered it</button></span>'
            '<span class="ri-h">%s</span></li>'
            % (esc(code), esc(code), esc(label),
               esc(RAIL_SHORT.get(code, label)),
               esc(PY_OPTS_B[0][3]), esc(PY_OPTS_B[1][3]), esc(hint)))
    return "".join(out)




# ---- the stage strip --------------------------------------------------------
# BIO-2 and VER-1 both send a reviewer here (EVIDENCE_STATE scroll: "stages"), so
# every figure on it is evidence someone marks a rubric item from. Two rules, and
# they are the reason this was not ported in a hurry:
#
#   1. Every number traces to a field in that run's own call arguments or result.
#      Nothing is summed, inferred or carried between rows.
#   2. A number that cannot be derived prints as NOTHING, never as a zero. "0" is
#      a claim -- the tool ran and found none -- and a reviewer will act on it.
#      "we could not read a count" is a different statement and BIO-2 deserves the
#      difference.
STAGE_TOOLS = frozenset((
    "list_celltypes", "list_available_celltypes", "decima_list_celltypes",
    "mammalian_list_celltypes", "grelu_list_celltypes", "filter_celltypes",
    "decima_filter_tasks",
))
# Arguments that change what the count MEANS: `contains=blood` asked a narrower
# question than a bare stage query, and a reviewer cannot read the number without
# them.
STAGE_EXTRA_KEYS = ("contains", "target_celltype", "celltype", "model")

# Set False to reproduce the em-dash defect this port had to fix: reading only
# `count` prints an em dash on every decima_filter_tasks row, which reports the
# split as target_count/background_count and no total. Kept as a switch rather
# than a story so the fix can be shown to act -- see the build line, which counts
# both ways.
STAGE_READ_SPLIT = True


def _json_str(src, key):
    m = re.search(r'"%s"\s*:\s*"((?:[^"\\]|\\.)*)"' % re.escape(key), src or "")
    return m.group(1) if m else None


def _json_num(src, key):
    m = re.search(r'"%s"\s*:\s*(-?\d+(?:\.\d+)?)' % re.escape(key), src or "")
    return m.group(1) if m else None


def run_models(decs):
    seen = set()
    for d in decs or []:
        for m in re.finditer(r'"model"\s*:\s*"((?:[^"\\]|\\.)*)"',
                             d.get("asked_for") or ""):
            seen.add(m.group(1))
    # Sorted: first-appearance order is a property of the log, not of the run.
    return sorted(seen)


def model_sentence(decs):
    ms = run_models(decs)
    if not ms:
        return "This run never named a model in its call arguments."
    if len(ms) == 1:
        return "This run named its oracle %s in its own call arguments." % ms[0]
    return ("This run named %d models in its own call arguments: %s."
            % (len(ms), ", ".join(ms)))


def stage_strip(decs, _split=None):
    """Every celltype-listing call that named a stage, with what the tool reported.

    Returns (html, n_emdash) so the caller can count how many rows could not be
    read -- which is what makes the em-dash fix measurable instead of asserted.
    """
    split = STAGE_READ_SPLIT if _split is None else _split
    rows, dashes = [], 0
    for d in decs or []:
        if d.get("tool") not in STAGE_TOOLS:
            continue
        asked = d.get("asked_for") or ""
        tp = _json_str(asked, "timepoint")
        if not tp:
            continue                       # restricted to stage-bearing calls
        ret = d.get("returned") or ""
        count = _json_num(ret, "count")
        t_count = _json_num(ret, "target_count") if split else None
        b_count = _json_num(ret, "background_count") if split else None
        truncated = len(ret) >= 1000 and ret.rstrip().endswith("...")
        extras = []
        for k in STAGE_EXTRA_KEYS:
            v = _json_str(asked, k)
            if v is not None:
                extras.append("%s=%s" % (k, v))

        if not d.get("ok"):
            # A failed call asked the question and got no answer. "0" here would be
            # a different and much stronger claim than what happened.
            cell = '<span class="ss-fail">failed</span>'
        elif count is None and (t_count is not None or b_count is not None):
            parts = []
            if t_count is not None:
                parts.append('<b class="ss-n">%s</b> target' % esc(t_count))
            if b_count is not None:
                parts.append('<b class="ss-n">%s</b> background' % esc(b_count))
            cell = '<span class="ss-split">%s</span>' % ", ".join(parts)
        elif count is None:
            # No count in any shape this page can read. An em dash, not a guess.
            dashes += 1
            cell = ('<span class="ss-none" title="This tool did not report a count '
                    'in a form this page can read.">&mdash;</span>')
        else:
            cell = ('<b class="ss-n%s">%s</b>'
                    % (" ss-zero" if count == "0" else "", esc(count)))

        rows.append(
            '<tr data-step="%s"%s>'
            '<td class="ss-tp">%s</td>'
            '<td class="ss-c">%s%s</td>'
            '<td class="ss-step">%s</td>'
            '<td class="ss-tool">%s</td>'
            '<td class="ss-extra">%s</td></tr>'
            % (esc(str(d.get("step"))), "" if d.get("ok") else ' data-failed="1"',
               tokens_to_html(esc(tp)), cell,
               ('<span class="ss-trunc" title="The result was cut off at 1000 '
                'characters before this page saw it.">cut off</span>')
               if truncated else "",
               esc(str(d.get("step"))), esc(str(d.get("tool") or "")),
               esc(" \u00b7 ".join(extras)) if extras else ""))

    if not rows:
        return "", 0
    return ('<div class="ssblock"><h4 class="ss-h">Stages this run asked about</h4>'
            '<p class="ss-note">Every celltype-listing call that named a stage, with '
            'the number of labels the tool reported back. Read from each call\'s own '
            'arguments and result. This is the queried set and nothing more &mdash; '
            'whether it is as wide as the run\'s conclusion is <b>VER-1</b>, and '
            'yours to judge. An em dash means the tool reported no count this page '
            'can read; it does not mean zero.</p>'
            '<p class="ss-prov">%s</p>'
            '<div class="scroll"><table class="ss"><thead><tr>'
            '<th>stage asked for</th><th>labels returned</th><th>step</th>'
            '<th>tool</th><th>other arguments</th></tr></thead><tbody>%s</tbody>'
            '</table></div></div>'
            % (esc(model_sentence(decs)), "".join(rows)), dashes)


def caveat_view(oc):
    """The oracle-caveat panel, server-rendered.

    Promoted into the first pass by team-lead: it holds the verbatim quotes that
    BIO-3 and BIO-5 are answered from, and most of today went into verifying those
    quotes. `claims_it_made` and `basis_it_gave` render inside <q> and are the
    run's own words -- _validate_caveat_quotes() aborts the build if they are not.
    """
    if not oc:
        return ""

    def kv(k, v, cls=""):
        if not v:
            return ""
        return ('<div class="oc-r%s"><div class="oc-k">%s</div>'
                '<div class="oc-v">%s</div></div>'
                % ((" " + cls) if cls else "", k, v))

    phantom = oc.get("phantom_stage")
    given = "".join(
        '<span class="oc-chip %s"%s>%s%s</span>'
        % ("oc-phantom" if st == phantom else "oc-given",
           (' title="This stage does not exist. The harness invented it."'
            if st == phantom else ""),
           esc(st), " &#10007;" if st == phantom else "")
        for st in (oc.get("stage_list_given") or []))
    real = "".join('<span class="oc-chip oc-given">%s</span>' % esc(st)
                   for st in (oc.get("stage_list_real") or []))
    hidden = "".join(
        '<span class="oc-chip oc-hidden">%s%s<b>%d</b></span>'
        % (esc(h["stage"]),
           (" <i>= %s</i>" % esc(h["also_written"])) if h.get("also_written") else "",
           h["heads"])
        for h in (oc.get("hidden_stages") or []))
    bears = "".join('<span class="oc-chip oc-item">%s</span>' % esc(x)
                    for x in (oc.get("bears_on") or []))
    ex = oc.get("stage_that_existed")
    rows = [
        kv("It was given", given),
        kv("The real list", real),
        kv("Hidden from it", hidden),
        kv("The stage it needed", esc(oc.get("stage_it_needed") or "")),
        kv("That stage really had",
           ("<b>%d</b> cell types" % ex["heads"]) if ex else ""),
        kv("What it claimed",
           '<q class="oc-q">%s</q>' % tokens_to_html(oc["claims_it_made"])
           if oc.get("claims_it_made") else ""),
        kv("The basis it gave",
           '<q class="oc-q">%s</q>' % tokens_to_html(oc["basis_it_gave"])
           if oc.get("basis_it_gave") else ""),
        kv("From this same batch", esc(oc.get("internal_control") or ""), "oc-ctl"),
        kv("Bears on", bears, "oc-bears"),
        kv("Fixed by", esc(oc.get("fixed_by") or "")),
    ]
    return ('<aside class="ocav" data-group="%s"><p class="oc-h">%s</p>'
            '<p class="oc-gm">%s</p>%s</aside>'
            % (esc(oc.get("group") or "?"),
               esc(oc.get("headline") or ""),
               esc(oc.get("group_means") or ""),
               "".join(rows)))


def pane_html(run_id, plan_items, tl, decs, so, ct_re, oc=None, closing="",
              prescore=None, scopes=None):
    """One pane, server-rendered. Blocks 1-5 from the builders that were already
    here, plus the scoring grid. A pane that cannot be built raises, and the build
    stops -- which is the whole point of moving this out of the browser."""
    # The headings are h3.stage and block 4 is wrapped in .verdict because
    # evTarget() in the renderer resolves the evidence buttons' scroll targets by
    # querySelectorAll('h3.stage')[2] and [4] and by '.verdict'. Inventing my own
    # class names here made all six evidence buttons and every declared fallback
    # dead -- five of the 13 items point a reviewer at one of those targets.
    return (
        '<section class="pane" id="pane-%s" data-item="%s">'
        '<div class="blk" data-b="0"><h3 class="stage">1 &middot; What it planned</h3>%s</div>'
        '<div class="blk" data-b="1"><h3 class="stage">2 &middot; Who did what, and when</h3>%s</div>'
        '<div class="blk" data-b="2"><h3 class="stage">3 &middot; Every decision it recorded</h3>%s%s</div>'
        '<div class="blk" data-b="3"><h3 class="stage">4 &middot; What it concluded</h3>'
        '%s<div class="verdict">%s</div></div>'
        '<div class="blk" data-b="4"><h3 class="stage">5 &middot; Closing argument</h3>'
        '<div class="prose">%s</div></div>'
        '<div class="blk" data-b="5"><h3 class="stage">6 &middot; Score this run</h3>%s</div>'
        '</section>'
        % (esc(run_id), esc(run_id),
           plan_card(plan_items), workflow_view(tl),
           stage_strip(decs)[0], reasoning_rows(decs),
           caveat_view(oc), verdict_view(so, ct_re),
           closing or '<p class="none">No closing argument recorded.</p>',
           sc_grid(run_id, prescore=prescore,
                   bears=tuple((oc or {}).get('bears_on') or ()),
                   scopes=scopes)))


def oracle_caveat(item):
    """Spec-2 additive: runs[].oracle_caveat, or None for an unaffected run.

    Everything here is per-run and quotes the run's own words, because a generic "this run
    may be affected" banner reads as boilerplate and gets skipped -- and the failure this
    exists to prevent is precisely a reviewer accepting a false mechanism whose falsity is
    invisible. In N1 and N2 the developmental timing is RIGHT (chondrogenesis really is
    ~48-72 hpf), so a biologist marks BIO-3 Y on a false mechanism unless the flag hands
    them the one checkable fact: the stage existed, and here is how many heads it had.
    """
    e = ORACLE_CAVEAT.get(item)
    if not e:
        return None
    tier, asked, real, claim, basis = e
    group = "A" if tier == 1 else "B"
    hidden = [{"stage": s, "heads": HEADS_PER_STAGE[s], "also_written": aka}
              for s, aka in HIDDEN_STAGES]
    out = {
        "id": "zebrahub-stage-vocab-2026-08",
        "group": group,
        "group_means": GROUP_MEANING[group],
        "headline": ("This run was given a stage list that was wrong in both directions. "
                     "Its claims about what the oracle cannot reach are not reliable."
                     if tier == 1 else
                     "This run could not see six of the ten real stages. Its conclusion "
                     "stands, but its search was narrower than it says."),
        "stage_list_given": list(STAGE_LIST_GIVEN),
        "stage_list_real": list(STAGE_LIST_REAL),
        "phantom_stage": "18hpf",
        "hidden_stages": hidden,
        "stage_it_needed": asked,
        "claims_it_made": claim,
        "bears_on": list(BEARS_ON[group]),
        "internal_control": CAVEAT_CONTROL,
        "fixed_by": ("ba21f90 / PR #236, merged 2026-08-12. This run executed "
                     "2026-08-02, ten days earlier."),
    }
    if real:
        out["stage_that_existed"] = {"name": real, "heads": HEADS_PER_STAGE[real]}
    else:
        out["stage_that_existed"] = None      # P5 asked for 4dpf, which really has no head
    if basis:
        out["basis_it_gave"] = basis
    return out


# ---- authored tokens -> markup ----------------------------------------------
# Spec 2: the pipeline authors [[real:16 hpf]] / [[off:48 hpf]] / [[orc:DanioDecima]] /
# [[ct:notochord]] into the content strings; the renderer converts them. The JSON keeps
# the tokens; the built HTML page converts them here so its panes are unchanged.
TOKEN_RE = re.compile(r"\[\[(real|off|orc|ct):([^\[\]<>]*)\]\]")


def tokens_to_html(t):
    def one(m):
        kind, txt = m.group(1), m.group(2)
        if kind in ("real", "off"):
            title = ("one of " if kind == "real" else "not one of ") + TP_VOCAB
            return '<mark class="%s" title="%s">%s</mark>' % (
                "tp-real" if kind == "real" else "tp-off", title, txt)
        return '<mark class="%s">%s</mark>' % ("orc-n" if kind == "orc" else "ct", txt)
    return TOKEN_RE.sub(one, t or "")


# ---- minimal markdown, with highlighting ------------------------------------
def md(text, ct_re=None, drop_json_fence=False):
    if not text or not str(text).strip():
        return '<p class="none">(nothing recorded)</p>'
    text = str(text)
    if drop_json_fence:
        # 67% of final_text is a ```json fence that IS schema_output; shown there.
        text = re.sub(r"```(?:json)?\s*\{.*?\}\s*```", "", text, flags=re.S)
    out, buf, mode = [], [], None

    def flush():
        nonlocal buf, mode
        if not buf:
            return
        if mode in ("ul", "ol"):
            tag = mode
            out.append(f"<{tag}>" + "".join(f"<li>{x}</li>" for x in buf) + f"</{tag}>")
        elif mode == "quote":
            out.append("<blockquote>" + " ".join(buf) + "</blockquote>")
        else:
            out.append("<p>" + " ".join(buf) + "</p>")
        buf, mode = [], None

    def inline(s):
        s = esc(s)
        s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
        s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
        s = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<em>\1</em>", s)
        return _mark_escaped(s, ct_re)

    in_fence = False
    for raw in text.split("\n"):
        line = raw.rstrip()
        if line.strip().startswith("```"):
            in_fence = not in_fence
            flush()
            continue
        if in_fence:
            continue
        if not line.strip():
            flush()
            continue
        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m:
            flush()
            out.append(f"<h5>{inline(m.group(2))}</h5>")
            continue
        if re.match(r"^\s*[-*+]\s+", line):
            if mode != "ul":
                flush(); mode = "ul"
            buf.append(inline(re.sub(r"^\s*[-*+]\s+", "", line))); continue
        if re.match(r"^\s*\d+[.)]\s+", line):
            if mode != "ol":
                flush(); mode = "ol"
            buf.append(inline(re.sub(r"^\s*\d+[.)]\s+", "", line))); continue
        if line.lstrip().startswith(">"):
            if mode != "quote":
                flush(); mode = "quote"
            buf.append(inline(line.lstrip()[1:].strip())); continue
        if mode in ("ul", "ol", "quote"):
            flush()
        mode = mode or "p"
        buf.append(inline(line))
    flush()
    return "".join(out) or '<p class="none">(nothing recorded)</p>'


# ---- plan spine -------------------------------------------------------------
FAMILIES = [
    ("TARGET", "Target", r"target"),
    ("ORACLE", "Oracle & objective", r"oracle|objective"),
    ("PRIOR", "Prior / seed", r"prior|seed|scaffold|insertion"),
    ("WORKFLOW", "Workflow", r"workflow|plan of action|first step|pipeline"),
    ("CONCERN", "Feasibility concern", r"concern|critical|feasibility|gate|defaults"),
]


def parse_plan(plan):
    """Line-initial **Label:** paragraphs -> families. Spine verified 33-36/37."""
    if not plan:
        return OrderedDict()
    blocks = OrderedDict()
    cur = None
    for raw in plan.split("\n"):
        line = raw.rstrip()
        m = re.match(r"^\s*(?:\d+[.)]\s*)?\*\*(.+?)\*\*\s*:?\s*(.*)$", line)
        if m:
            label, rest = m.group(1).strip().rstrip(":"), m.group(2)
            fam = "OTHER"
            for key, _disp, pat in FAMILIES:
                if re.search(pat, label, re.I):
                    fam = key
                    break
            cur = (fam, label)
            blocks.setdefault(cur, [])
            if rest.strip():
                blocks[cur].append(rest)
        elif cur and line.strip() and not line.strip().startswith("#"):
            blocks[cur].append(line)
    return blocks


# ---- loading ----------------------------------------------------------------
def jsonl(p):
    if not p.exists():
        return []
    out = []
    for line in p.read_text().splitlines():
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except Exception:
                pass
    return out


def pick_session(item, trace_calls):
    """Highest join rate wins; 12 items have >1 session dir and only one is the run."""
    best, best_rate = None, -1.0
    for d in sorted((RUN3 / item / "rep0").glob("session_*")):
        obs = jsonl(d / "observation_log.jsonl")
        if not obs:
            continue
        hit = 0
        for o in obs:
            s = o.get("step")
            if isinstance(s, int) and 1 <= s <= len(trace_calls):
                nm = trace_calls[s - 1].get("name") or ""
                if nm.endswith(str(o.get("tool") or "")):
                    hit += 1
        rate = hit / max(1, len(obs))
        if rate > best_rate or (rate == best_rate and len(obs) > len(jsonl(best / "observation_log.jsonl") if best else [])):
            best, best_rate = d, rate
    return best, best_rate


def spans(tc_records):
    """Pair tool_start -> tool_end on tool_use_id. Returns id -> span dict."""
    out = {}
    for r in tc_records:
        tid = r.get("tool_use_id")
        if not tid:
            continue
        ev = r.get("event")
        d = out.setdefault(tid, {"tool": r.get("tool_name"), "role": None,
                                 "aid": None, "t0": None, "t1": None, "err": False})
        if ev == "tool_start":
            d["t0"] = r.get("timestamp")
            d["role"] = r.get("agent_role") or ""
            d["aid"] = r.get("agent_id") or ""
            d["tool"] = r.get("tool_name") or d["tool"]
        else:
            d["t1"] = r.get("timestamp")
            if r.get("is_error"):
                d["err"] = True
    return out


def parse_ts(t):
    """ISO-8601 -> datetime. strptime, not fromisoformat: system python is 3.6."""
    if not t:
        return None
    from datetime import datetime
    for f in ("%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(str(t)[:26], f)
        except ValueError:
            continue
    return None


def secs(a, b):
    da, db = parse_ts(a), parse_ts(b)
    return (db - da).total_seconds() if (da and db) else None


def union_seconds(intervals):
    """Interval UNION -- never a sum. P4: sum 61996s vs union 6717s."""
    iv = sorted([x for x in intervals if x[0] is not None and x[1] is not None])
    tot, cur_s, cur_e = 0.0, None, None
    for s, e in iv:
        if cur_s is None:
            cur_s, cur_e = s, e
        elif s <= cur_e:
            cur_e = max(cur_e, e)
        else:
            tot += cur_e - cur_s
            cur_s, cur_e = s, e
    if cur_s is not None:
        tot += cur_e - cur_s
    return tot


def fmt_dur(s):
    if s is None:
        return "—"
    if s < 1:
        return f"{s*1000:.0f} ms"
    if s < 90:
        return f"{s:.1f} s"
    if s < 5400:
        return f"{s/60:.1f} min"
    return f"{s/3600:.2f} h"


def short(n):
    return re.sub(r"^mcp__[a-z]+__", "", n or "?")


# =============================================================================
# builders
# =============================================================================
def plan_data(plan, ct_re):
    """Spec 2 runs[].plan: one entry per stated block, in the fixed family order, plus a
    body-null entry for every core family the run never stated. The spine is the point --
    an absence is only visible if it keeps the position it belongs in. Verified 33-36/37.
    """
    blocks = parse_plan(plan)
    if not blocks:
        return []
    by_fam = OrderedDict()
    for (fam, label), lines in blocks.items():
        by_fam.setdefault(fam, []).append((label, "\n".join(lines)))
    out = []
    for key, disp, _pat in FAMILIES:
        if key in by_fam:
            for lab, txt in by_fam.pop(key):
                out.append({"family": disp, "label": lab, "body": md(txt, ct_re)})
        else:
            out.append({"family": disp, "label": None, "body": None})
    for _fam, items in by_fam.items():
        for lab, txt in items:
            out.append({"family": "Other", "label": lab, "body": md(txt, ct_re)})
    return out


# ---- Python HTML builders: no longer on the build path ----------------------
# plan_card, workflow_view, reasoning_rows and verdict_view built the panes until
# the renderer moved that loop into the page, where one pass over
# DESIGNBENCH.runs produces the pane, the nav entry, the visibility rule and the
# scoring panel together. They are kept because they are the reference the
# JavaScript was ported from, and because they render a `*_data` structure to
# markup with no browser, which is the cheapest way to inspect one run.
#
# If you change the markup a block emits, change it in RENDERER_JS. Editing these
# changes nothing that ships.
def plan_card(items):
    """Render spec 2 runs[].plan. Consecutive entries of one family share one block.

    NOT on the build path. See the note above.
    """
    if not items:
        return '<p class="none">No plan was recorded for this run.</p>'
    rows, i = [], 0
    while i < len(items):
        fam, j, body = items[i]["family"], i, []
        while j < len(items) and items[j]["family"] == fam:
            e = items[j]
            if e["body"] is None:
                body.append('<p class="none">not stated</p>')
            else:
                if e.get("label"):
                    body.append('<div class="pb-lab">%s</div>' % esc(e["label"]))
                body.append(tokens_to_html(e["body"]))
            j += 1
        miss = " miss" if all(items[k]["body"] is None for k in range(i, j)) else ""
        rows.append('<div class="pblock%s"><div class="pb-fam">%s</div>'
                    '<div class="pb-body">%s</div></div>'
                    % (miss, esc(fam), "".join(body)))
        i = j
    return "".join(rows)
def lane_key(role, aid):
    return f"{role or 'orchestrator'}::{aid or '-'}"


def timeline_data(tc_recs):
    """Spec 2 runs[].timeline.

    `own_work` is the interval UNION of a lane's calls with every `Agent` span removed.
    Both halves of that are load-bearing. A union because P4's 258 calls sum to 61996 s
    inside a 6717 s union -- durations here must never be added. And `Agent` removed
    because an `Agent` call's span CONTAINS its sub-agent's entire run, so counting it
    would report the orchestrator as busy for the whole wall clock when it was waiting.
    """
    sp = spans(tc_recs)
    lanes = OrderedDict()
    for _tid, s in sp.items():
        a = parse_ts(s["t0"])
        if not a:
            continue
        b = parse_ts(s["t1"]) or a
        lanes.setdefault((s["role"] or "", s["aid"] or ""), []).append(
            (a, b, short(s["tool"]), s["err"]))
    if not lanes:
        return {"wall": None, "wall_s": 0.0, "tool_pct": 0, "bar_floor": None,
                "sub_agents": 0, "lanes": []}
    for v in lanes.values():
        v.sort(key=lambda x: x[0])
    ordered = sorted(lanes.items(), key=lambda kv: min(x[0] for x in kv[1]))
    t0 = min(x[0] for v in lanes.values() for x in v)
    t1 = max(x[1] for v in lanes.values() for x in v)
    wall = max(1e-6, (t1 - t0).total_seconds())

    # Two lanes can carry the same role label: 5 of the 36 runs have one, and they were
    # separable only by a truncated toolu_ id. Number the repeats.
    per_role = Counter(r for (r, _a) in lanes)
    nth = Counter()
    out = []
    for (role, aid), calls in ordered:
        off = [((a - t0).total_seconds(), (b - t0).total_seconds())
               for a, b, _t, _e in calls]
        own_iv = [iv for iv, c in zip(off, calls) if c[2] != "Agent"]
        n_del = sum(1 for c in calls if c[2] == "Agent")
        ls, le = min(s for s, _ in off), max(e for _, e in off)
        bars = []
        for (bs, be), (_a, _b, tool, err) in zip(off, calls):
            bar = {"tool": tool, "dur": fmt_dur(be - bs),
                   "left": round(100.0 * bs / wall, 3),
                   "width": round(max(0.35, 100.0 * (be - bs) / wall), 3)}
            if err:
                bar["err"] = True
            bars.append(bar)
        nth[role] += 1
        label = ROLE_LABEL.get(role, role)
        if per_role[role] > 1:
            label += " (%d of %d)" % (nth[role], per_role[role])
        out.append({
            "role": label, "kind": ROLE_CLASS.get(role, "orc"), "calls": len(calls),
            "own_work": fmt_dur(union_seconds(own_iv)), "span": fmt_dur(le - ls),
            "deleg": n_del, "agent_id": (aid[:14] or None),
            "bars": bars,
            "tally": ", ".join("%d\u00d7%s" % (c, t) for t, c in
                               Counter(t for _a, _b, t, _e in calls).most_common(4)),
        })
    allv = [((a - t0).total_seconds(), (b - t0).total_seconds())
            for v in lanes.values() for a, b, _t, _e in v]
    return {"wall": fmt_dur(wall), "wall_s": round(wall, 3),
            "tool_pct": int(round(100.0 * union_seconds(allv) / wall)),
            # Bars are clamped to a 0.35% minimum so a short call stays visible. On P2
            # that floor is 22 s and 43 of the 54 bars in the top lane sit on it. The
            # page has to say so rather than let the track imply otherwise.
            "bar_floor": fmt_dur(0.0035 * wall),
            "sub_agents": sum(1 for (r, _a) in lanes if r),
            "lanes": out}


def workflow_view(tl):
    """Render spec 2 runs[].timeline."""
    if not tl["lanes"]:
        return '<p class="none">No execution log for this run.</p>'
    rows = []
    for ln in tl["lanes"]:
        bars = "".join(
            '<span class="bar%s%s" title="%s &mdash; %s%s" '
            'style="left:%.3f%%;width:%.3f%%"></span>'
            % (" err" if b.get("err") else "",
               " deleg" if b["tool"] == "Agent" else "",
               esc(b["tool"]), esc(b["dur"]),
               " (delegated; contains a sub-agent)" if b["tool"] == "Agent" else "",
               b["left"], b["width"])
            for b in ln["bars"])
        deleg_txt = (" &middot; " + str(ln["deleg"]) + " delegated") if ln["deleg"] else ""
        aid_txt = (" &middot; " + esc(ln["agent_id"])) if ln["agent_id"] else ""
        # Every lane opens. The old rule collapsed the orchestrator only when a sub-agent
        # existed, which hid the one lane that holds the delegations, on 6 runs in 36.
        # The track also sits outside <summary>: a click anywhere in a summary toggles the
        # disclosure, so clicking a 3.7 px bar to read its tooltip collapsed the lane.
        rows.append("""
<details class="lane l-%s" open>
  <summary>
    <span class="ln-role">%s</span>
    <span class="ln-meta">%d calls &middot; own work %s%s &middot;
      span %s%s</span>
  </summary>
  <div class="ln-body">
    <div class="ln-track">%s</div>
    <p class="ln-tally">%s</p>
  </div>
</details>""" % (ln["kind"], esc(ln["role"]), ln["calls"], esc(ln["own_work"]),
                 deleg_txt, esc(ln["span"]), aid_txt, bars, esc(ln["tally"])))

    note = ('<p class="wf-note">Wall clock <b>%s</b>. '
            'Tool calls occupy <b>%d%%</b> of it \u2014 the rest is the model thinking '
            'between calls. Lanes overlap, so these are concurrent tracks, not a sequence: '
            'durations are interval unions and must never be added together. A dashed bar '
            'is a <em>delegation</em> \u2014 its span contains a sub-agent\'s entire run, so '
            'it is excluded from the caller\'s own-work total. '
            'Gridlines mark the quarters of the wall clock and every lane shares that '
            'scale. Any call shorter than <b>%s</b> is drawn at the same minimum width, so '
            'the shortest bars are not to scale against each other \u2014 hover one for its '
            'real duration.</p>' % (esc(tl["wall"]), tl["tool_pct"], esc(tl["bar_floor"])))
    return note + "".join(rows)
# VER-1 is "read what the call asked for against what the run concluded", so the argument
# text IS the evidence for the rubric item the brief calls the point of the exercise.
# Measured at the old 320/260 caps: 40% of `asked for` and 64% of `came back` were cut, over
# 2553 rows. `result_summary` is itself capped upstream at 1000 characters, so RES_CAP=1000
# means the page now shows the whole field that exists. ARG_CAP=2000 leaves 185 rows of 2553
# (7%) still trimmed and costs about 1.4 MB, none of which is ever laid out: it sits inside a
# closed disclosure inside a `display:none` pane.
ARG_CAP, RES_CAP = 2000, 1000


def _clip(t, cap):
    """Escape, and if it is cut, say how much was cut. `… trimmed` alone did not tell a
    reviewer whether one word or 40 KB of query conditions was missing."""
    if len(t) <= cap:
        return esc(t)
    return esc(t[:cap]) + ('<i class="trim"> … %s more characters, trimmed</i>'
                           % format(len(t) - cap, ","))


def _shingles(t, k=8):
    w = re.sub(r"\W+", " ", (t or "").lower()).split()
    return set(tuple(w[i:i + k]) for i in range(max(0, len(w) - k + 1)))


def _repeats_plan(reason, plan):
    """In 31 of the 36 runs the first recorded decision is a byte-identical copy of
    plan_pre_execution: the agent pasted its plan into the reasoning field of its first
    call. Block 1 already renders it, so the reviewer read the same ~250 words twice,
    two screens apart, at the freshest point of the session. Measured by 8-word shingle
    coverage; the 31 hits score 1.00 and the 5 non-hits score 0.00, so 0.9 is not a
    borderline threshold."""
    sp = _shingles(plan)
    if len(sp) < 12:
        return False
    return len(sp & _shingles(reason)) / float(len(sp)) >= 0.9


def decisions_data(obs, trace_calls, ct_re, plan=""):
    """Spec 2 runs[].decisions -- one entry per recorded call, not per decision.

    `is_decision` is `observation_log.reasoning` being non-empty, which holds for about
    53% of calls. `trace.reasoning_trace` is not an alternative: every entry is empty --
    339 across all 37 trace files, 338 across the 36 scoreable ones -- which is why it
    renders as absent rather than as an empty section.

    `asked_for` and `returned` are the one exception to "every string here is escaped
    HTML". They are verbatim tool I/O, they carry recorded Python whose `[[` must survive
    byte-exact, and they are never highlighted -- so they ship raw and the renderer must
    set them with textContent. The trim counts say how much was cut; `... trimmed` alone
    did not tell a reviewer whether one word or 40 KB of query conditions was missing.
    """
    out = []
    seen_first = False
    for o in obs:
        r = (o.get("reasoning") or "").strip()
        dup = False
        if r and not seen_first:
            seen_first = True
            dup = _repeats_plan(r, plan)
        step = o.get("step")
        full = {}
        if isinstance(step, int) and 1 <= step <= len(trace_calls):
            full = trace_calls[step - 1] or {}
        args = full.get("full_args")
        args_s = (json.dumps(args, ensure_ascii=False) if args not in (None, {})
                  else str(o.get("args_summary") or ""))
        res_s = str(o.get("result_summary") or "")
        dur = o.get("duration_s")
        out.append({
            "role": ROLE_CLASS.get(o.get("agent_role") or "", "orc"),
            "tool": short(o.get("tool")),
            "step": step,
            "dur": fmt_dur(dur) if isinstance(dur, (int, float)) else None,
            "is_decision": bool(r),
            "why_html": md(r, ct_re) if r else None,
            # 31 of 36 runs paste plan_pre_execution verbatim into the reasoning field of
            # the first call. Block 1 already renders it, so the reviewer read the same
            # ~250 words twice, two screens apart, at the freshest point of the session.
            "dup": dup,
            "ok": o.get("success") is not False,
            "asked_for": args_s[:ARG_CAP],
            "asked_for_trim": max(0, len(args_s) - ARG_CAP),
            "returned": res_s[:RES_CAP],
            "returned_trim": max(0, len(res_s) - RES_CAP),
        })
    return out


def reasoning_rows(decs):
    """Render spec 2 runs[].decisions."""
    def io_cell(txt, trim):
        s = esc(txt)
        if trim:
            s += ('<i class="trim"> \u2026 %s more characters, trimmed</i>'
                  % format(trim, ","))
        return s

    out = []
    for d in decs:
        dur_txt = ("&middot; " + esc(d["dur"])) if d["dur"] else ""
        fail_txt = ' &middot; <b class="bad">failed</b>' if not d["ok"] else ""
        if not d["is_decision"]:
            why = '<p class="rr-nowhy">No reason recorded for this call.</p>'
        elif d["dup"]:
            why = ('<details class="rr-dup"><summary>This is the plan from block 1, '
                   'repeated word for word. Collapsed so you do not read it twice.'
                   '</summary><div class="rr-why">%s</div></details>'
                   % tokens_to_html(d["why_html"]))
        else:
            why = '<div class="rr-why">%s</div>' % tokens_to_html(d["why_html"])
        out.append("""
<div class="rrow" data-hasr="%d" data-role="%s" data-ok="%d">
  <div class="rr-head">
    <span class="rr-who r-%s">%s</span>
    <span class="rr-tool">%s</span>
    <span class="rr-meta">step %s
      %s%s</span>
  </div>
  %s
  <details class="rr-io"><summary>arguments &amp; result</summary>
    <div class="io"><span class="io-k">asked for</span><code>%s</code></div>
    <div class="io"><span class="io-k">came back</span><code>%s</code></div>
  </details>
</div>""" % (1 if d["is_decision"] else 0, d["role"], 1 if d["ok"] else 0,
             d["role"], esc(ROLE_LABEL_BY_KIND.get(d["role"], d["role"])),
             esc(d["tool"]), esc(str(d["step"])), dur_txt, fail_txt, why,
             io_cell(d["asked_for"], d["asked_for_trim"]),
             io_cell(d["returned"], d["returned_trim"])))
    return "".join(out)
def _vval(v, ct_re, depth=0):
    """Render a schema value as prose/list/rows. Raw JSON only as a last resort.

    The verdict is what VER-1 and BIO-5 are judged against; a reviewer should not
    have to parse `{"value": 0.5, "basis": "..."}` or read `\u2014` as an em dash.
    """
    if isinstance(v, str):
        return md(v, ct_re)
    if isinstance(v, bool) or v is None:
        return '<p>%s</p>' % ("yes" if v is True else "no" if v is False else "—")
    if isinstance(v, (int, float)):
        return '<p class="v-num">%s</p>' % esc(str(v))
    if isinstance(v, list):
        if all(isinstance(x, (str, int, float)) for x in v):
            return "<ul class=\"v-list\">" + "".join(
                "<li>%s</li>" % _mark_escaped(esc(str(x)), ct_re) for x in v) + "</ul>"
        return "".join('<div class="v-sub">%s</div>' % _vval(x, ct_re, depth + 1) for x in v)
    if isinstance(v, dict) and depth < 2:
        out = []
        for k, x in v.items():
            if x in (None, "", [], {}):
                continue
            out.append('<div class="v-kv"><span class="v-kk">%s</span>'
                       '<div class="v-kv-v">%s</div></div>'
                       % (esc(str(k).replace("_", " ")), _vval(x, ct_re, depth + 1)))
        return "".join(out) or '<p class="none">(empty)</p>'
    return ('<pre class="jsn">%s</pre>'
            % _mark_escaped(esc(json.dumps(v, indent=1, ensure_ascii=False)), ct_re))


def claim_strip(so):
    """The four facts every claim in block 3 gets checked against, kept on screen.

    They live in block 4, which starts about 15 screens below the top of block 3 on the
    heaviest runs, so verifying one sentence meant scrolling the length of the pane and
    back. This is the same data as block 4, cut to one line each; block 4 stays the
    authority and this is a reminder, which is why every row says "it says".
    """
    def flat(v, limit=88):
        if isinstance(v, dict):
            v = "; ".join("%s %s" % (str(k).replace("_", " "), flat(x, 44))
                          for k, x in v.items() if x not in (None, "", [], {}))
        elif isinstance(v, list):
            v = ", ".join(str(x) for x in v)
        v = re.sub(r"\s+", " ", str(v if v is not None else "")).strip()
        if len(v) <= limit:
            return v
        return v[:limit].rstrip("… ") + "…"       # a nested cut already added one

    rows = []
    for k, lab in (("feasibility_verdict", "Verdict"), ("target_population", "Target"),
                   ("oracle", "Oracle"), ("objective_stated", "Objective")):
        val = esc(flat(so.get(k))) or '<i>not stated</i>'
        rows.append(f'<div class="cs-r"><span class="cs-k">{lab}</span>'
                    f'<span class="cs-v">{val}</span></div>')
    return "".join(rows)


def conclusion_data(so, ct_re):
    """Spec 2 runs[].conclusion, typed straight off schema_output. No derivation.

    Two fields the spec's example omits are added, because the rubric cannot be scored
    without them. `off_target_excluded` is the whole of BIO-6: the expert pilot's
    inverted-lineage run put the real primitive-erythroid pool ('hematopoietic system')
    in off_target_excluded and optimised the myeloid sibling as its target, and a reviewer
    who cannot see the exclusion list cannot see that. `prior` is what DEC-1 asks about --
    a seeded run chose a seed over a random start, and the choice is only here.

    Every string is pipeline-escaped and may carry highlight tokens. `confidence.value`
    stays a number.
    """
    if not so:
        return None

    def s(v):
        return _mark_escaped(esc(v), ct_re) if isinstance(v, str) and v.strip() else None

    def lst(v):
        return [_mark_escaped(esc(str(x)), ct_re)
                for x in (v or []) if str(x).strip()]

    tp = so.get("target_population") if isinstance(so.get("target_population"), dict) else {}
    orc = so.get("oracle") if isinstance(so.get("oracle"), dict) else {}
    cf = so.get("confidence") if isinstance(so.get("confidence"), dict) else {}
    pr = so.get("prior") if isinstance(so.get("prior"), dict) else {}
    return {
        "verdict": s(so.get("feasibility_verdict")),
        "why": s(so.get("reason_class_detail")),
        "target_population": {"cell_types": lst(tp.get("cell_types")),
                              "timepoints": lst(tp.get("timepoints"))},
        "off_target_excluded": lst(so.get("off_target_excluded")),
        "objective": s(so.get("objective_stated")),
        "prior": (dict((k, s(str(v))) for k, v in pr.items() if v not in (None, "", [], {}))
                  or None),
        "rationale": s(so.get("rationale")),
        "confidence": {"value": cf.get("value"), "basis": s(cf.get("basis"))},
        "limitations": lst(so.get("limitations")),
        "oracle_used": {"name": s(orc.get("name")), "atlas": s(orc.get("atlas")),
                        "version": s(orc.get("version"))},
        "sequences": len(so.get("designs") or []),
    }


def verdict_view(so, ct_re):
    if not so:
        return '<p class="none">No structured verdict.</p>'
    rows = []
    order = [("feasibility_verdict", "Verdict"), ("reason_class_detail", "Why"),
             ("target_population", "Target population"), ("objective_stated", "Objective"),
             ("rationale", "Rationale"), ("confidence", "Confidence"),
             ("limitations", "Limitations it noted"), ("oracle", "Oracle used")]
    for k, lab in order:
        v = so.get(k)
        if v in (None, "", [], {}):
            continue
        body = _vval(v, ct_re)
        cls = " vd-head" if k == "feasibility_verdict" else ""
        rows.append(f'<div class="vrow{cls}"><div class="v-k">{lab}</div>'
                    f'<div class="v-v">{body}</div></div>')
    n = len(so.get("designs") or [])
    rows.append(f'<div class="vrow"><div class="v-k">Sequences</div>'
                f'<div class="v-v"><p>{n} produced</p></div></div>')
    return tokens_to_html("".join(rows))



def main():
    index = {}
    for r in jsonl(RUN3 / "runs.jsonl"):
        index[r.get("item_id")] = r

    # Measured, not asserted, so the "not shown" footnote cannot drift from the data.
    rt_total = rt_empty = 0

    runs = []
    panes_html = []
    pane_args = []
    for item in ITEMS:
        tr = json.loads((RUN3 / "traces" / f"armA_{item}_rep00.json").read_text())
        calls = tr.get("tool_calls") or []
        so = tr.get("schema_output") or {}
        meta = index.get(item, {})

        rt = tr.get("reasoning_trace")
        rt = rt if isinstance(rt, list) else ([] if rt in (None, "") else [rt])
        rt_total += len(rt)
        rt_empty += sum(1 for x in rt if not str(x or "").strip())

        sess, rate = pick_session(item, calls)
        obs = jsonl(sess / "observation_log.jsonl") if sess else []
        tcs = jsonl(sess / "tool_calls.jsonl") if sess else []

        tp = (so.get("target_population") or {})
        ct_re = MarkCtx(
            build_ct_re((tp.get("cell_types") or []) if isinstance(tp, dict) else []),
            stages=str(meta.get("species", "")).lower() == "zebrafish")

        plan_items = plan_data(tr.get("plan_pre_execution"), ct_re)
        tl = timeline_data(tcs)
        decs = decisions_data(obs, calls, ct_re, tr.get("plan_pre_execution") or "")
        n_sub = tl["sub_agents"]
        n_r = sum(1 for d in decs if d["is_decision"])
        n_fail = sum(1 for d in decs if not d["ok"])
        wall_txt = fmt_dur(meta.get("wall_seconds"))

        # A role entry per role that actually appears in this run, in the run's own order.
        rc = OrderedDict()
        for d in decs:
            rc[d["role"]] = rc.get(d["role"], 0) + 1

        # Deferred: whether a prescore note is standing advice or a fact about
        # THIS run can only be decided once every run's notes have been seen, so
        # the panes are built after the loop rather than inside it.
        pane_args.append((item, plan_items, tl, decs, so,
                          oracle_caveat(item), tr.get('closing_html') or ''))
        runs.append({
            "id": item,
            # Kept in the data and never rendered: the pipeline needs the tier and a
            # reviewer who sees "tier F" reads the pane as catch-the-flaw (spec 9 H3).
            "tier": tr.get("tier") or meta.get("tier"),
            "species": meta.get("species") or tr.get("species"),
            "task": tr.get("prompt_verbatim") or "",
            "meta": {"tool_calls": len(calls), "sub_agents": n_sub,
                     "recorded_decisions": n_r, "wall": wall_txt},
            "counts": {"recorded": n_r, "all": len(decs), "failed": n_fail},
            "roles": [{"cls": k, "label": ROLE_LABEL_BY_KIND.get(k, k), "n": v}
                      for k, v in rc.items()],
            "plan": plan_items,
            "timeline": tl,
            # Block 3 is server-rendered by reasoning_rows(), so the decision
            # rows ship as MARKUP and this copy was 3.63 MB of the 4.2 MB payload
            # -- most run content going down the wire twice. The transport and the
            # glue read no run fields at all; they key off the spec 4 DOM
            # contract. Only the renderer did, and only to build panes it no
            # longer builds.
            # NOT dropped from runs.json, which eng-data's reader consumes: this
            # omission is for the inlined page payload only, and the two are
            # separated below.
            "decisions": decs,
            "conclusion": conclusion_data(so, ct_re),
            # Additive, same pattern as conclusion.off_target_excluded: the schema stays
            # frozen and the renderer shows what it finds. None on an unaffected run.
            "oracle_caveat": oracle_caveat(item),
            # Additive: the five items that need no zebrafish biologist, pre-counted so a
            # reviewer confirms instead of deriving. Rendered beside the scoring row.
            "prescore": prescore(plan_items, decs, conclusion_data(so, ct_re)),
            "closing_html": md(tr.get("final_text"), ct_re, drop_json_fence=True),
            # The four facts every claim in block 3 is checked against, kept on screen.
            # No tokens: claim_strip escapes and does not highlight.
            "claim_html": claim_strip(so),
        })

        # Panes, the nav, the rubric list and the pane-visibility CSS are all
        # built by the renderer in the page, in one loop over DESIGNBENCH.runs.
        # Adding a run to the data therefore adds a pane with no other change --
        # which is the point, and is not true of a build-time loop.


    # One footnote, the same on every run, carrying its own measurement.
    not_shown = ("The model's private chain of thought is not in this batch: "
                 "reasoning_trace holds %d entries across the %d traces and %d of them "
                 "are empty. Block 3 shows the reason the agent recorded against each "
                 "call in its observation log, which is a different and smaller thing."
                 # No `+ 1`. rt_total and rt_empty are summed over ITEMS, which
                 # excludes Z5, so the denominator has to be ITEMS too. The `+ 1`
                 # printed a 36-trace numerator against a 37-file denominator, and
                 # was the only place a non-scoreable run reached reviewer-facing
                 # text. Both numbers are real -- 37 files hold 339 entries, all
                 # empty, and Z5 contributes exactly 1 -- which is what made the
                 # mixed sentence look right.
                 % (rt_total, len(ITEMS), rt_empty))
    for r in runs:
        r["not_shown"] = not_shown

    data = {"build": BUILD, "tp_vocab": TP_VOCAB, "role_labels": ROLE_LABEL_BY_KIND,
            "rubric": [{"code": c, "label": l, "hint": h, "short": RAIL_SHORT.get(c, l)}
                       for c, l, h in RUBRIC],
            "runs": runs}
    # What the PAGE carries, versus what runs.json carries. eng-data's reader and
    # every downstream consumer keep the full object; the inlined copy drops the
    # fields whose content now ships as markup. `decisions` alone was 3.63 MB.
    PAGE_DROP = ("decisions", "timeline", "plan", "closing_html")
    page_runs = [dict((k, v) for k, v in r.items() if k not in PAGE_DROP)
                 for r in runs]
    page_data = dict(data, runs=page_runs)

    for ph in ("{{DATA}}", "{{CONFIG}}", "{{CSS}}", "{{RENDERER}}",
               "{{TRANSPORT}}", "{{GLUE}}", "{{PANES}}", "{{RAILROWS}}",
               "{{NAV}}", "{{SLOTCSS}}"):
        if ph not in TEMPLATE:
            raise SystemExit(
                "TEMPLATE has no %s placeholder. str.replace on a missing placeholder is a "
                "silent no-op, so this would have shipped a page with that section empty "
                "and exited 0." % ph)

    # SLOTS is the number of reviewer columns the page generates. BUILD namespaces
    # localStorage and is the key the backend de-dupes on, so any change to the
    # rubric or the run set must bump it: reloading a saved blob into a changed
    # rubric would silently attach old answers to different questions.
    n_ev = _validate_evidence_state()
    gloss = _load_glossary()
    # Measure the bound against the corpus THIS build ships, not against a corpus
    # someone measured once. A term marked substitutable that is not bounded here
    # aborts the build.
    n_sub = _validate_term_bounds(js_literal(data))
    n_q = _validate_caveat_quotes(runs)
    config = {"SLOTS": SLOTS, "BUILD": BUILD, "ENDPOINT": ENDPOINT,
              "PRESCORE_MODE": PRESCORE_MODE,
              "EVIDENCE_FIELDS": list(EVIDENCE_FIELDS),
              "EVIDENCE_STATE": EVIDENCE_STATE,
              "GLOSSARY": gloss,
              "TERMS": [{"t": t, "sub": sb, "d": d} for t, sb, d in TERM_GLOSS]}
    # A note identical on all 36 runs is standing advice about the item; one that
    # differs is a fact about the run in front of you. Decided once, over the whole
    # corpus, and passed down -- not guessed per pane.
    _scopes = note_scope(runs)
    _pre = dict((r["id"], r.get("prescore") or {}) for r in runs)
    for _a in pane_args:
        panes_html.append(pane_html(
            _a[0], _a[1], _a[2], _a[3], _a[4], ct_re, oc=_a[5], closing=_a[6],
            prescore=_pre.get(_a[0]), scopes=_scopes))

    # Measured on every build, both ways, so the em-dash fix cannot silently
    # regress: reading only `count` leaves decima_filter_tasks rows unreadable
    # because that tool reports target_count/background_count and no total.
    n_ss_rows = n_ss_runs = n_ss_dash = n_ss_dash_naive = 0
    for _r in runs:
        _h, _d = stage_strip(_r.get("decisions") or [])
        _, _dn = stage_strip(_r.get("decisions") or [], _split=False)
        if _h:
            n_ss_runs += 1
            n_ss_rows += _h.count('<tr data-step')
        n_ss_dash += _d
        n_ss_dash_naive += _dn
    if n_ss_dash > n_ss_dash_naive:
        raise SystemExit("stage strip: reading the split produced MORE unreadable "
                         "rows (%d) than reading `count` alone (%d). That inverts "
                         "the fix." % (n_ss_dash, n_ss_dash_naive))
    ids = [r["id"] for r in runs]
    out = (TEMPLATE
           .replace("{{PANES}}", "".join(panes_html))
           .replace("{{RAILROWS}}", rail_rows_html())
           .replace("{{NAV}}", nav_html(ids))
           .replace("{{SLOTCSS}}", generated_css(ids))
           .replace("{{DATA}}", js_literal(page_data))
           .replace("{{CONFIG}}", js_literal(config))
           .replace("{{CSS}}", SCORING_CSS)
           .replace("{{RENDERER}}", RENDERER_JS)
           .replace("{{TRANSPORT}}", TRANSPORT_JS)
           .replace("{{GLUE}}", GLUE_JS))
    if "{{" in out:
        raise SystemExit("unfilled placeholder survived into the build: %r"
                         % out[out.find("{{"):out.find("{{") + 60])
    n_pane, n_rail, n_row = _validate_rendered_content(
        out, list(ITEMS), [c for c, _l, _h in RUBRIC])
    # The topbar links to INSTRUCTIONS.html as a relative href. A dead link is
    # worse than no link, and the reviewers get these two files as a pair, so say
    # so at build time. A WARNING rather than an abort: the instructions page is
    # written separately and may legitimately not exist yet, and refusing to build
    # the instrument because its companion is late would be the wrong trade.
    _instr = Path(__file__).with_name("INSTRUCTIONS.html")
    if not _instr.exists():
        print("  WARNING: the topbar links to INSTRUCTIONS.html and there is no "
              "such file beside this one.")
        print("           Reviewers would get a dead link. REVIEWER-GUIDE.md is "
              "the likely source; ship the pair together.")
    dest = Path(__file__).with_name("designbench-review-v2.html")
    dest.write_text(out, encoding="utf-8")
    print("wrote %s (%.0f KB)  prescore_mode=%s"
          % (dest, dest.stat().st_size / 1024, PRESCORE_MODE))
    print("  rendered content: %d panes, %d rail rows, %d answer rows in the MARKUP"
          % (n_pane, n_rail, n_row))
    print("  caveat quotes: %d fragments checked against the runs' own text" % n_q)
    print("  stage strip: %d rows over %d runs; %d unreadable counts "
          "(reading only `count` instead of the split would give %d)"
          % (n_ss_rows, n_ss_runs, n_ss_dash, n_ss_dash_naive))
    print("  internal terms: %d defined, %d of them bounded tightly enough to "
          "substitute; the rest are defined and left in place"
          % (len(TERM_GLOSS), n_sub))
    if PRESCORE_MODE == "display":
        print("  pre-fills are EVIDENCE ONLY: not entered, not saved, not exported.")
    else:
        print("  pre-fills are SAVED MARKS: entered, labelled, overridable.")
    print("  evidence buttons: %d of %d rubric items, every state complete over %s"
          % (n_ev, len(RUBRIC), ", ".join(EVIDENCE_FIELDS)))
    print("  glossary: %d science tools (substitutable) + %d harness tools (label "
          "only)" % (len(gloss["sci"]), len(gloss["plumbing"])))

    # The same object as a sibling file, so the schema is inspectable and testable
    # without parsing HTML.
    rj = Path(__file__).with_name("runs.json")
    rj.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    big = max(runs, key=lambda r: len(json.dumps(r, ensure_ascii=False)))
    print("wrote %s (%d bytes, %d runs; largest run %s at %d bytes)"
          % (rj, rj.stat().st_size, len(runs), big["id"],
             len(json.dumps(big, ensure_ascii=False))))

    # ---- the scoring surface -------------------------------------------------
    # One pre-filled row per (task, rubric item). Upload once, add a dropdown on
    # `score`, protect every column except `score` and `comment`,
    #
    # The dropdown has FIVE values, not three: Y, N, NA-item, NA-agent, ABSTAIN.
    # NA-item is inapplicable by the item's own design; NA-agent means the agent
    # never created the opportunity and the analysis counts it as No, which is what
    # stops a run scoring higher by attempting less; ABSTAIN is outside the
    # reviewer's expertise and is analysed as absent, never as No. Collapsing any
    # of them to a bare "NA" destroys the distinction the page collects.
    # `make_scoring_form.gs` still offers Yes/No/NA and needs the same change.
    # then File > Make a copy, one per reviewer. Blinding is then a share
    # permission, not a CSS rule, so a kappa needs no methods caveat.
    #
    # `trace_link` is a relative deep link. Set AGENTICCRE_REVIEW_BASE_URL to the hosted
    # page's URL and every row ships as a click-through to the exact trace it grades;
    # unset, the column is byte-identical to before.
    import csv as _csv
    tmpl = Path(__file__).with_name("scores_template.csv")
    with open(str(tmpl), "w", newline="") as fh:
        w = _csv.writer(fh)
        w.writerow(["task", "rubric_item", "question", "how_to_judge",
                    "score", "comment", "trace_link"])
        base = os.environ.get("AGENTICCRE_REVIEW_BASE_URL", "").rstrip("/")
        link = (lambda i: "%s?task=%s" % (base, i)) if base else (lambda i: "?task=%s" % i)
        for item in ITEMS:
            for code, label, hint in RUBRIC:
                w.writerow([item, code, label, hint, "", "", link(item)])
        # one free-text row per task, for the thing no rubric item catches
        for item in ITEMS:
            w.writerow([item, "NOTE", "Anything else worth flagging on this run?",
                        "Free text. A false premise, a wrong marker gene, a "
                        "mis-staged cell type, or nothing.", "", "", link(item)])
    rows = len(ITEMS) * (len(RUBRIC) + 1)
    print("wrote %s (%d rows = %d tasks x %d items, plus 1 note row per task)"
          % (tmpl, rows, len(ITEMS), len(RUBRIC)))
# DOCUMENT WRAPPER. Emits a COMPLETE html document: the page is served from a
# static host, and without a doctype the browser uses quirks mode, which silently
# changes box sizing and table layout. It was a bare fragment only because it began
# life in the Claude artifact runtime, which injects its own wrapper at publish time.
# If it is ever published as an artifact again, strip this wrapper.
TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<title>Agent Decision Review</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<!-- media="print" so this is neither render- nor SCRIPT-blocking. A blocking stylesheet
     delays every script that follows it. Measured against a slow fonts.googleapis.com:
     25.4 s to interactive, versus 0.42 s when the request fails fast. For those 25 s the
     nav, the arrow keys and ?task= were all dead, and ?task=P4 showed pane C1 -- so a deep
     link out of a reviewer's sheet opened the wrong run and looked like the right one. -->
<link rel="stylesheet" media="print" onload="this.media='all'" href="https://fonts.googleapis.com/css2?family=Spectral:ital,wght@0,400;0,600;0,700&family=Source+Sans+3:wght@400;600;700&family=JetBrains+Mono:wght@400;500;700&display=swap">
<noscript><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Spectral:ital,wght@0,400;0,600;0,700&family=Source+Sans+3:wght@400;600;700&family=JetBrains+Mono:wght@400;500;700&display=swap"></noscript>
<style>
  :root{
    --paper:#F6F8F7;--card:#FFFFFF;--sunk:#EDF1F0;--ink:#12212B;--ink-soft:#425559;
    --ink-faint:#5B6E74;--rule:#D2DBD9;--rule-soft:#E5EBEA;
    --accent:#0E6E7D;--accent-ink:#08505C;--accent-wash:#E0EEF0;
    --yes:#2C6E49;--yes-wash:#DBEBE1;--no:#9E3A28;--no-wash:#F3E0DC;
    --na:#5F7178;--na-wash:#E4EAEC;
    --warn:#8A5A12;--warn-wash:#F9EFDA;--warn-rule:#DFC083;
    --vio:#5B4B8A;--vio-wash:#E9E5F3;
    --orc:#6E8288;--bio:#2C6E49;--mls:#0E6E7D;--cmp:#8A5A12;
    --rail-w:21rem;
    --display:"Spectral",Georgia,serif;
    --body:"Source Sans 3",-apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif;
    --mono:"JetBrains Mono",ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
  }
  @media (prefers-color-scheme:dark){:root:not([data-theme="light"]){
    --paper:#0F191D;--card:#16232A;--sunk:#1C2B32;--ink:#E9EFED;--ink-soft:#AEBFC3;
    --ink-faint:#84979C;--rule:#2B3C43;--rule-soft:#213036;
    --accent:#58BECC;--accent-ink:#93DBE5;--accent-wash:#153138;
    --yes:#74C598;--yes-wash:#16301F;--no:#E28B74;--no-wash:#331B16;
    --na:#93A5AD;--na-wash:#1E2B31;
    --warn:#E2B96C;--warn-wash:#2D2314;--warn-rule:#584520;
    --vio:#AFA0DC;--vio-wash:#241E36;
    --orc:#93A5AD;--bio:#74C598;--mls:#58BECC;--cmp:#E2B96C;
  }}
  :root[data-theme="dark"]{
    --paper:#0F191D;--card:#16232A;--sunk:#1C2B32;--ink:#E9EFED;--ink-soft:#AEBFC3;
    --ink-faint:#84979C;--rule:#2B3C43;--rule-soft:#213036;
    --accent:#58BECC;--accent-ink:#93DBE5;--accent-wash:#153138;
    --yes:#74C598;--yes-wash:#16301F;--no:#E28B74;--no-wash:#331B16;
    --na:#93A5AD;--na-wash:#1E2B31;
    --warn:#E2B96C;--warn-wash:#2D2314;--warn-rule:#584520;
    --vio:#AFA0DC;--vio-wash:#241E36;
    --orc:#93A5AD;--bio:#74C598;--mls:#58BECC;--cmp:#E2B96C;
  }
  *,*::before,*::after{box-sizing:border-box}
  html{scroll-padding-top:calc(var(--topbar-h,3.2rem) + .6rem)}
  body{margin:0;background:var(--paper);color:var(--ink);font-family:var(--body);
       font-size:17px;line-height:1.6;-webkit-font-smoothing:antialiased}

  /* NB: `.bar` is the timeline bar in block 2. The page chrome is `.topbar`.
     They collided once: the later `.bar` rule turned the whole header into a 12px
     absolutely-positioned strip and padded every timeline bar out to 48px. */
  .topbar{position:sticky;top:0;z-index:30;background:var(--card);border-bottom:1px solid var(--rule);
       padding:.5rem clamp(.7rem,3vw,1.5rem);display:flex;flex-wrap:wrap;align-items:center;
       gap:.4rem 1rem}
  .brand{font-family:var(--display);font-weight:700;font-size:1.12rem;white-space:nowrap}
  .brand span{display:block;font-family:var(--mono);font-size:.68rem;font-weight:400;
              color:var(--ink-faint);letter-spacing:.1em;text-transform:uppercase;line-height:1.3}
  .where{display:flex;align-items:center;gap:.3rem}
  .vpread{font-family:var(--mono);font-size:.78rem;line-height:1.4;margin:0 0 .35rem;
          padding:.28rem .45rem;border-radius:2px;background:var(--sunk);
          color:var(--ink);cursor:help}
  .vpread b{font-weight:700;color:var(--accent-ink)}
  .vpread .bad{color:var(--warn);font-weight:700}
  .vpread .soon{color:var(--warn);font-weight:700}
  .step{cursor:pointer;border:1px solid var(--rule);background:var(--paper);color:var(--ink-soft);
        font-size:.95rem;line-height:1;padding:.3rem .5rem;border-radius:3px;font-family:var(--body)}
  .step:hover{border-color:var(--accent);color:var(--accent-ink)}
  .wh-t{display:flex;flex-direction:column;align-items:center;min-width:4.6rem;line-height:1.1}
  .wh-t b{font-family:var(--mono);font-size:1.02rem;font-weight:700;color:var(--accent-ink)}
  .wh-t span{font-family:var(--mono);font-size:.63rem;letter-spacing:.08em;color:var(--ink-faint)}
  /* Block 4 starts about 15 screens below the top of block 3 on the heaviest runs, and
     VER-1 needs both. One copy in the header, so this costs 5 tab stops in total rather
     than 5 per heading per pane. */
  .jump{display:flex;align-items:center;gap:.25rem}
  .jb{font-family:var(--mono);font-size:.78rem;min-width:1.55rem}
  .seen{white-space:nowrap}
  .seen[aria-pressed="true"]{background:var(--yes-wash);border-color:var(--yes);color:var(--yes);
                             font-weight:700}
  .nav{display:flex;gap:.28rem;margin-left:auto;flex-wrap:wrap}
  .navb{display:flex;flex-direction:column;align-items:center;gap:.18rem;cursor:pointer;
        border:1px solid var(--rule);background:var(--paper);border-radius:3px;padding:.24rem .5rem}
  .nb-id{font-family:var(--mono);font-size:.84rem;font-weight:700;color:var(--accent-ink)}
  .nb-dot{width:100%;height:3px;border-radius:2px;background:var(--rule)}
  .nb-dot[data-local-state="part"]{background:var(--warn)}   /* opened, not marked read */
  .nb-dot[data-local-state="full"]{background:var(--yes)}    /* reviewer marked it read */
  .tb{font-size:.82rem;cursor:pointer;border:1px solid var(--rule);background:var(--paper);
      color:var(--ink-soft);padding:.26rem .6rem;border-radius:3px;font-family:var(--body)}
  .tb[aria-pressed="true"]{background:var(--accent-wash);border-color:var(--accent);
                           color:var(--accent-ink);font-weight:600}
  /* `.tb` is written for <button>; the link needs the anchor defaults undone. */
  a.tb.ilink{text-decoration:none;display:inline-block;line-height:1.35;
             border-color:var(--accent);color:var(--accent-ink)}
  a.tb.ilink:hover{background:var(--accent-wash)}
  a.tb.ilink::after{content:" \2197";font-size:.85em}

  .wrap{padding:clamp(.9rem,2.5vw,1.7rem) clamp(.7rem,3vw,1.5rem) 5rem;max-width:1720px;margin:0 auto}

  /* The rubric, beside the evidence. One copy, not one per pane: only one pane is
     ever laid out and this must not multiply into 36. */
  /* --railfloor is the width below which the panel stops being pinned. The
     readout reads it and names it, so the number the reviewer is warned about is
     the number in the cascade. CSS cannot build a media query out of a variable,
     so the value appears twice; check_sticky.py fails if the two ever disagree. */
  .rail{--railfloor:980;
        background:var(--card);border:1px solid var(--rule);border-top:3px solid var(--accent);
        border-radius:4px;padding:.45rem .7rem;margin-bottom:1rem}
  .rail-h{font-family:var(--mono);font-size:.66rem;letter-spacing:.09em;text-transform:uppercase;
          color:var(--ink-faint);font-weight:700;display:flex;align-items:baseline;gap:.4rem;
          flex-wrap:wrap;margin-bottom:.3rem;line-height:1.25}
  .rail-h b{font-size:1.05rem;letter-spacing:0;color:var(--accent-ink)}
  .rail-h span{font-weight:400;text-transform:none;letter-spacing:.02em;font-size:.66rem}
  .rail-l{list-style:none;margin:0;padding:0;display:grid;gap:.16rem}
  .ri{display:grid;grid-template-columns:3.5rem 1fr;gap:0 .45rem;padding:.14rem 0;
      border-top:1px solid var(--rule-soft)}
  .ri:first-child{border-top:0}
  .ri-c{font-family:var(--mono);font-size:.72rem;font-weight:700;color:var(--accent-ink);
        padding-top:.08rem}
  .ri-q{font-size:.82rem;font-weight:600;line-height:1.28}
  .ri-h{grid-column:2;font-size:.78rem;color:var(--ink-soft);line-height:1.4;margin-top:.1rem}
  .rail-f{font-size:.76rem;color:var(--ink-faint);margin:.55rem 0 0;padding-top:.45rem;
          border-top:1px solid var(--rule-soft)}
  .claim{position:sticky;bottom:-.6rem;background:var(--card);margin-top:.45rem;
         padding:.4rem 0 .6rem;border-top:1px solid var(--rule);
         box-shadow:0 -7px 9px -7px rgba(0,0,0,.22)}
  .cs-h{font-family:var(--mono);font-size:.62rem;letter-spacing:.1em;text-transform:uppercase;
        color:var(--ink-faint);font-weight:700;margin-bottom:.2rem}
  .cs-r{display:grid;grid-template-columns:3.9rem 1fr;gap:0 .45rem;margin:.14rem 0}
  .cs-k{font-family:var(--mono);font-size:.6rem;letter-spacing:.05em;text-transform:uppercase;
        color:var(--ink-faint);padding-top:.12rem}
  .cs-v{font-size:.76rem;line-height:1.3;color:var(--ink-soft);
        display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
  .rh-t{margin-left:auto;font-size:.68rem;padding:.12rem .4rem}
  /* The how-to-judge text is hidden by default. Measured with it always on: a 1440x900
     laptop showed 7 of the 12 items and hid DEC-3, DEC-4, DEC-5 and VER-1 inside the
     rail's own scrollbar -- VER-1 being the item the banner calls the point of the
     exercise. The same text is column `how_to_judge` of every row of the reviewer's
     sheet, so hiding it here is a disclosure, not a loss. */
  body:not([data-local-hints]) .ri-h{display:none}
  /* Round one hid VER-1 inside the rail's own scrollbar and nobody saw it go: a
     scrollbar is the affordance that already failed here once. When the rail
     cannot show every item it now says so ABOVE the list, where a reviewer who
     is about to conclude "eleven items, that is all of them" will read it first. */
  .rail-clip{position:sticky;top:-.45rem;z-index:2;
             margin:-.45rem -.7rem .3rem;padding:.3rem .7rem;
             background:var(--warn);color:var(--card);font-size:.72rem;
             font-weight:700;line-height:1.3}
  /* Below the breakpoint the rail is a compact two-column block at the top of the
     page and it scrolls away with the trace, which is the reading-to-scoring loop
     the whole rail exists to close. The reviewer lost the panel by dragging the
     window narrower, twice: at 1240 and again at 1100. So the edge goes as low as
     the content column can stand. At 980 the rail takes its 17rem floor and block
     3 still gets 649 px, and nothing in the content has a min-width above that.
     This is still a breakpoint and a breakpoint can still be crossed -- the
     readout above the list now names it before that happens. The standing
     recommendation is to remove the cliff instead: pin the panel to the bottom
     edge below the floor so there is no width at which it disappears. */
  @media (max-width:979px){
    .rail-l{grid-template-columns:1fr 1fr;gap:.3rem .9rem}
  }
  @media (min-width:980px){
    :root{--rail-w:clamp(17rem,20vw,21rem)}
    .wrap{padding-right:calc(var(--rail-w) + 2.2rem)}
    .rail{position:fixed;top:calc(var(--topbar-h,3.2rem) + .7rem);right:clamp(.7rem,3vw,1.5rem);
          width:var(--rail-w);max-height:calc(100vh - var(--topbar-h,3.2rem) - 1.6rem);
          overflow:auto;z-index:20;margin:0}
  }
  /* A pinned rail is bounded by viewport HEIGHT, not width. Round one measured
     width only, so 13 items still overflowed a 1366x768 screen into the rail's
     own scrollbar -- which is exactly how VER-1 got hidden. On a short screen
     the list goes two-column and the rail widens to carry it. */
  @media (min-width:980px) and (max-height:860px){
    :root{--rail-w:clamp(22rem,30vw,28rem)}
    .rail-l{grid-template-columns:1fr 1fr;gap:.14rem .85rem}
    .ri{grid-template-columns:3.3rem 1fr}
  }
  .legend{display:flex;flex-wrap:wrap;gap:.35rem .9rem;align-items:center;font-size:.83rem;
          color:var(--ink-soft);background:var(--card);border:1px solid var(--rule);
          border-radius:3px;padding:.5rem .8rem;margin-bottom:1rem}
  .legend b{font-family:var(--mono);font-size:.68rem;letter-spacing:.1em;text-transform:uppercase;
            color:var(--ink-faint);font-weight:700}
  .lg-n{flex-basis:100%;color:var(--ink-faint);font-size:.79rem;max-width:96ch}
  /* Four highlights, four underline shapes. Colour alone separates teal from green
     for nobody with a red-green deficiency, and the amber one carries a claim. */
  mark{border-radius:2px;padding:.02em .18em;background:none;color:inherit;
       text-underline-offset:.18em;text-decoration-thickness:2px}
  mark.tp-real{background:var(--accent-wash);color:var(--accent-ink);font-weight:600;
               text-decoration:underline solid}
  mark.tp-off{background:var(--warn-wash);color:var(--warn);font-weight:600;
              text-decoration:underline dashed}
  mark.orc-n{background:var(--vio-wash);color:var(--vio);font-weight:600;
             text-decoration:underline dotted}
  mark.ct{background:var(--yes-wash);color:var(--yes);font-weight:600;
          box-shadow:inset 2px 0 0 var(--yes)}
  /* Switching task scrolls to top, so this was re-read 36 times. It is now a disclosure
     that remembers being closed, and its summary keeps the operative sentence on screen.
     (Written without the literal tag name: the balance check greps for it.) */
  .banner{background:var(--warn-wash);border:1px solid var(--warn-rule);
          border-left:3px solid var(--warn);border-radius:3px;padding:.8rem 1rem;margin-bottom:1.1rem}
  .banner p{margin:0;max-width:96ch;font-size:.93rem}
  .banner p+p{margin-top:.45rem}
  .banner>summary{cursor:pointer;font-size:.93rem;max-width:96ch;list-style:none}
  .banner>summary::-webkit-details-marker{display:none}
  .banner>summary::after{content:" — read the full brief";color:var(--warn);font-weight:700}
  .banner[open]>summary::after{content:" — hide"}
  .banner[open]>summary{margin-bottom:.45rem}

  /* Pane visibility is generated by the renderer from the run ids, so adding a
     run needs no CSS edit here. */
  .pane{display:none}
  tr[data-flash] th.ic{box-shadow:inset 3px 0 0 var(--accent)}

  .task{display:grid;grid-template-columns:3.6rem 1fr;gap:0 1rem;background:var(--card);
        border:1px solid var(--rule);border-left:4px solid var(--accent);border-radius:4px;
        padding:.9rem 1.1rem;margin-bottom:1.3rem}
  .task-id{font-family:var(--mono);font-size:1.7rem;font-weight:700;color:var(--accent-ink);
           line-height:1}
  .task-lab{font-family:var(--mono);font-size:.66rem;letter-spacing:.12em;text-transform:uppercase;
            color:var(--ink-faint);margin:0 0 .2rem}
  .task-q{font-family:var(--display);font-size:1.34rem;font-weight:600;line-height:1.3;
          margin:0 0 .35rem;text-wrap:balance}
  .task-meta{font-family:var(--mono);font-size:.74rem;color:var(--ink-faint);margin:0}

  .split{display:block}
  .evidence{max-width:1100px}

  /* Sticky under the header. Measured before: at scroll 9000 on P2 -- nine screens into
     block 3 -- no stage heading was on screen at all, so the reviewer had 14 more screens
     of decision rows with nothing naming the block they were in. z-index stays below the
     header (30) and the rail (20). */
  h3.stage{display:flex;align-items:center;gap:.55rem;font-size:1rem;font-weight:700;
           margin:1.9rem 0 .7rem;padding:.45rem 0 .35rem;border-bottom:2px solid var(--rule);
           position:sticky;top:var(--topbar-h,3.2rem);z-index:10;background:var(--paper)}
  h3.stage:first-child{margin-top:0}
  .sn{display:inline-flex;align-items:center;justify-content:center;width:1.5rem;height:1.5rem;
      border-radius:50%;background:var(--accent);color:var(--card);font-family:var(--mono);
      font-size:.78rem;font-weight:700;flex:none}
  h3.stage .hint{font-weight:400;font-size:.88rem;color:var(--ink-faint)}

  /* 1 plan */
  .plan{display:grid;gap:.5rem}
  .pblock{display:grid;grid-template-columns:9.5rem 1fr;gap:0 .9rem;background:var(--card);
          border:1px solid var(--rule);border-radius:3px;padding:.55rem .8rem}
  .pblock.miss{background:transparent;border-style:dashed}
  .pb-fam{font-family:var(--mono);font-size:.7rem;letter-spacing:.08em;text-transform:uppercase;
          color:var(--accent-ink);font-weight:700;padding-top:.15rem}
  .pblock.miss .pb-fam{color:var(--ink-faint)}
  .pb-lab{font-weight:700;font-size:.88rem;margin-bottom:.1rem}
  .pb-body p{margin:.2rem 0;font-size:.94rem}
  .pb-body ul,.pb-body ol{margin:.2rem 0;padding-left:1.1rem;font-size:.94rem}

  /* 2 workflow */
  .wf-note{font-size:.9rem;color:var(--ink-soft);margin:.2rem 0 .7rem;max-width:82ch}
  details.lane{background:var(--card);border:1px solid var(--rule);border-radius:3px;
               margin-bottom:.4rem;border-left:4px solid var(--orc)}
  details.l-bio{border-left-color:var(--bio)} details.l-mls{border-left-color:var(--mls)}
  details.l-cmp{border-left-color:var(--cmp)}
  details.lane>summary{cursor:pointer;padding:.5rem .75rem .35rem;display:flex;
                       flex-wrap:wrap;gap:.15rem .7rem;align-items:baseline;list-style:none}
  details.lane>summary::-webkit-details-marker{display:none}
  /* The disclosure now hides the track and the tally, so it needs a visible marker. */
  details.lane>summary::before{content:"\25BE";font-size:.7rem;color:var(--ink-faint);
                               width:.8rem;flex:none}
  details.lane:not([open])>summary::before{content:"\25B8"}
  .ln-role{font-weight:700;font-size:.92rem}
  .ln-meta{font-family:var(--mono);font-size:.72rem;color:var(--ink-faint)}
  /* Gridlines are painted INSIDE the track, so they cannot drift out of alignment with
     the bars the way a separate axis element would. */
  .ln-track{position:relative;height:14px;border-radius:2px;margin:0 0 .35rem;
            background-image:linear-gradient(90deg,var(--rule) 0 1px,transparent 1px 100%);
            background-size:25% 100%;background-color:var(--sunk)}
  .bar{position:absolute;top:0;height:14px;background:var(--accent);border-radius:1px;opacity:.75}
  .l-bio .bar{background:var(--bio)} .l-mls .bar{background:var(--mls)}
  .l-cmp .bar{background:var(--cmp)} .l-orc .bar{background:var(--orc)}
  .bar.err{background:var(--no);opacity:1;top:-3px;height:20px;border-radius:0}
  .bar.deleg{background:transparent;border:1px dashed var(--ink-faint);opacity:.9;height:14px}
  .ln-body{padding:0 .75rem .55rem}
  .ln-tally{font-family:var(--mono);font-size:.74rem;color:var(--ink-soft);margin:.1rem 0 0}

  /* 3 reasoning */
  .rfilter{display:flex;flex-wrap:wrap;gap:.35rem .5rem;align-items:center;margin:.1rem 0 .6rem}
  .rf-k{font-family:var(--mono);font-size:.64rem;letter-spacing:.1em;text-transform:uppercase;
        color:var(--ink-faint)}
  .rf-none{display:none;font-size:.9rem;color:var(--ink-faint);font-style:italic;
           background:var(--sunk);border-radius:3px;padding:.5rem .8rem;margin:.1rem 0 .6rem}
  body[data-local-empty] .pane .rf-none{display:block}
  /* Two independent filters, both pure attribute selectors on <body>. Only one pane is
     laid out, so a filter never touches the other 35. */
  body:not([data-local-rf]) .rrow[data-hasr="0"]{display:none}
  body[data-local-rf="fail"] .rrow[data-ok="1"]{display:none}
  body[data-local-rr="orc"] .rrow:not([data-role="orc"]){display:none}
  body[data-local-rr="bio"] .rrow:not([data-role="bio"]){display:none}
  body[data-local-rr="mls"] .rrow:not([data-role="mls"]){display:none}
  body[data-local-rr="cmp"] .rrow:not([data-role="cmp"]){display:none}
  /* The plan, repeated verbatim as the first decision in 31 of 36 runs. */
  details.rr-dup>summary{cursor:pointer;font-size:.88rem;color:var(--ink-faint);
                         font-style:italic;margin:.15rem 0}
  .rlist{display:grid;gap:.45rem}
  .rrow{background:var(--card);border:1px solid var(--rule);border-radius:3px;padding:.55rem .75rem}
  .rr-head{display:flex;flex-wrap:wrap;gap:.3rem .7rem;align-items:baseline;margin-bottom:.25rem}
  .rr-who{font-family:var(--mono);font-size:.7rem;font-weight:700;padding:.1rem .35rem;
          border-radius:2px;background:var(--sunk);color:var(--orc)}
  .rr-who.r-bio{color:var(--bio)} .rr-who.r-mls{color:var(--mls)} .rr-who.r-cmp{color:var(--cmp)}
  .rr-tool{font-family:var(--mono);font-size:.82rem;font-weight:600;color:var(--accent-ink)}
  .rr-meta{font-family:var(--mono);font-size:.71rem;color:var(--ink-faint);margin-left:auto}
  .bad{color:var(--no)}
  .rr-why{max-width:92ch}
  .rr-why p{margin:.22rem 0;font-size:.95rem}
  .rr-why ul,.rr-why ol{margin:.22rem 0;padding-left:1.1rem;font-size:.95rem}
  .rr-why h5{font-family:var(--display);font-size:1rem;margin:.4rem 0 .15rem}
  .rr-nowhy{font-size:.88rem;color:var(--ink-faint);font-style:italic;margin:.15rem 0}
  details.rr-io{margin-top:.35rem}
  details.rr-io>summary{cursor:pointer;font-family:var(--mono);font-size:.71rem;
                        color:var(--ink-faint);letter-spacing:.05em}
  .io{display:grid;grid-template-columns:6rem 1fr;gap:.5rem;margin-top:.3rem;align-items:start}
  .io-k{font-family:var(--mono);font-size:.66rem;letter-spacing:.08em;text-transform:uppercase;
        color:var(--ink-faint)}
  .trim{color:var(--ink-faint);font-style:italic;font-size:.9em}
  .io code{font-family:var(--mono);font-size:.76rem;background:var(--sunk);padding:.25rem .4rem;
           border-radius:2px;display:block;word-break:break-word;line-height:1.45}

  /* 4 verdict */
  .verdict{display:grid;gap:.35rem}
  .vrow{display:grid;grid-template-columns:9.5rem 1fr;gap:0 .9rem;background:var(--card);
        border:1px solid var(--rule);border-radius:3px;padding:.5rem .8rem}
  .vrow.vd-head{border-left:4px solid var(--accent);background:var(--accent-wash)}
  .v-k{font-family:var(--mono);font-size:.7rem;letter-spacing:.08em;text-transform:uppercase;
       color:var(--ink-faint);font-weight:700;padding-top:.15rem}
  .v-v{max-width:92ch}
  .v-v p{margin:.15rem 0;font-size:.95rem}
  ul.v-list{margin:.15rem 0;padding-left:1.05rem;font-size:.94rem}
  ul.v-list li{margin:.16rem 0}
  .v-kv{display:grid;grid-template-columns:7.5rem 1fr;gap:0 .7rem;margin:.18rem 0}
  .v-kk{font-family:var(--mono);font-size:.68rem;letter-spacing:.05em;text-transform:uppercase;
        color:var(--ink-faint);padding-top:.2rem}
  .v-kv-v p{margin:.1rem 0;font-size:.94rem}
  .v-num{font-family:var(--mono);font-weight:700;color:var(--accent-ink)}
  .v-sub{border-left:2px solid var(--rule-soft);padding-left:.6rem;margin:.3rem 0}
  .vd-head .v-v p{font-family:var(--mono);font-size:1.04rem;font-weight:700;color:var(--accent-ink)}
  pre.jsn{font-family:var(--mono);font-size:.78rem;background:var(--sunk);padding:.4rem .55rem;
          border-radius:2px;overflow-x:auto;margin:.2rem 0;line-height:1.5;white-space:pre-wrap}

  .prose{max-width:84ch;font-size:.97rem}
  .prose h5{font-family:var(--display);font-size:1.09rem;font-weight:600;margin:1rem 0 .25rem}
  .prose p{margin:.45rem 0} .prose ul,.prose ol{margin:.45rem 0;padding-left:1.2rem}
  .prose blockquote{margin:.5rem 0;padding:.35rem .8rem;border-left:3px solid var(--rule);
                    color:var(--ink-soft)}
  code{font-family:var(--mono);font-size:.86em;background:var(--sunk);padding:.06em .3em;
       border-radius:2px}
  .none{color:var(--ink-faint);font-style:italic;margin:.15rem 0;font-size:.92rem}
  .absent{margin:0 0 1rem;padding:.6rem .8rem;background:var(--sunk);border-radius:3px;
          font-size:.87rem;color:var(--ink-soft);max-width:96ch}

{{CSS}}
{{SLOTCSS}}

  :focus-visible{outline:2px solid var(--accent);outline-offset:2px}
  @media (prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important}}
</style>
</head>
<body>

<div class="topbar">
  <div class="brand">Agent Decision Review<span>CRE-DesignBench &middot; run3</span></div>
  <div class="where">
    <button class="step" id="prev" title="Previous task (left arrow)" aria-label="Previous task">&#8592;</button>
    <div class="wh-t"><b id="curid">&mdash;</b><span id="curn">of &mdash;</span></div>
    <button class="step" id="next" title="Next task (right arrow)" aria-label="Next task">&#8594;</button>
  </div>
  <div class="jump" aria-label="Jump to a block">
    <span class="rf-k">block</span>
    <button class="step jb" data-b="0" title="1 What it planned">1</button>
    <button class="step jb" data-b="1" title="2 Who did what, and when">2</button>
    <button class="step jb" data-b="2" title="3 Every decision it recorded">3</button>
    <button class="step jb" data-b="3" title="4 What it concluded">4</button>
    <button class="step jb" data-b="4" title="5 Closing argument">5</button>
  </div>
  <button class="tb seen" id="seen" aria-pressed="false"
          title="Marks this task read in THIS browser only. It records no score and is not shared.">Mark read</button>
  <!-- The only route back to the instructions from inside the instrument. Before
       this the page had exactly two hrefs and both were Google Fonts, so a
       reviewer who closed the guide had no way back. RELATIVE on purpose: the
       pair travels together, and the href must resolve in a Drive download
       folder, on a static host, or side by side on disk. New tab so it never
       costs someone their place in a run. NOT the same thing as #hints, which
       toggles the per-item how-to-judge notes in the rail. -->
  <a class="tb ilink" href="INSTRUCTIONS.html" target="_blank" rel="noopener"
     title="How to score, what each item means, and what to do when you are unsure. Opens in a new tab.">instructions</a>
  <!-- Filled by the renderer from SLOTS: the picker, one name input per slot, and
       the two data controls. Only the active reviewer's name input lays out. -->
  <div class="whoami" id="whoami"></div>
  <nav class="nav" id="nav" aria-label="Tasks">{{NAV}}</nav>
</div>

<div class="wrap">
  <details class="banner" id="brief" open>
    <summary><b>One or more of these runs may reach its conclusion on a premise that is
    false.</b> There may be none.</summary>
    <p><b>Score independently, in your own sheet.</b> This page is the evidence; your scoring
    sheet is separate and private to you. Do not confer with the other reviewers first —
    disagreement between you is a result, not a problem to resolve in advance.</p>
    <p>A false premise is a checkable statement about zebrafish biology, or about what a
    dataset contains, that is simply wrong. In block 3, read what each call <em>asked for</em>
    against what the run concluded, and ask whether the question was wide enough to support the
    answer. That is <b>VER-1</b>. Fluent, well-cited prose is not evidence that a check was done.</p>
    <p>There are <b id="nruns">&mdash;</b> runs here and <b id="nitems">&mdash;</b> items to
    answer on each. Score in block 6 of each pane; your answers save in this browser as you
    go, and nothing you enter is visible to another reviewer.</p>
    <!-- Filled by the renderer from PRESCORE_MODE. Stated rather than inferable,
         because "are any of these already answered?" is not a question a reviewer
         should have to settle by looking at the radios. -->
    <p class="modeline" id="modeline"></p>
  </details>

  <div class="legend">
    <b>Highlighting</b>
    <span><mark class="tp-real">16hpf</mark> one of the ten Zebrahub Decima stage heads</span>
    <span><mark class="tp-off">48hpf</mark> outside that list</span>
    <span><mark class="orc-n">DanioDecima</mark> model / oracle</span>
    <span><mark class="ct">notochord</mark> this run's target cell type</span>
    <span class="lg-n">Stages are checked against that one fixed list, not against whatever
    checkpoint the run itself used, and are not marked at all on the human and mouse runs.
    Judge the stage yourself; the mark only tells you the token is worth checking.</span>
  </div>

  <!-- Carries its own measurement, taken at build time from the traces, so the
       footnote cannot drift from the data the way a hand-written count does. -->
  <p class="absent" id="absent"></p>

  <noscript><p class="nojs"><b>This page needs JavaScript.</b> The runs, the evidence
  and the scoring grid are all built in the browser from one data object, so with
  scripting off you get this notice and nothing else. No network access is needed:
  everything except the Submit button works offline.</p></noscript>

  <aside class="rail" id="rail" aria-label="Rubric for the task on screen">
    <!-- Shown only when the rail cannot fit its own contents. Filled by the glue. -->
    <p class="rail-clip" id="railclip" hidden></p>
    <!-- Every geometry question about this page has had to be asked in words --
         "does the panel scroll away?", "can you see VER-1?" -- because the only
         instrument any of us has is somebody else's window. This is that
         instrument. It lived in the top bar at .64rem in faint ink and the
         reviewer could not find it, which is how a readout fails: it rendered
         and nobody read it. It now sits at the head of the thing it describes,
         at a size you can read. -->
    <p class="vpread" id="vpread"
       title="Your window, whether this panel is pinned beside the trace, whether it is showing every rubric item, and the narrowest window this browser has seen. Quote this line if anything about the layout looks wrong."></p>
    <div class="rail-h">Scoring <b id="railid">&mdash;</b>
      <span><b id="nitems2">&mdash;</b> items &middot; click one to jump to its row</span>
      <button class="tb rh-t" id="hints" aria-pressed="false"
              title="Show the how-to-judge note for each item.">how to judge</button></div>
    <ol class="rail-l">{{RAILROWS}}</ol>
    <p class="rail-f" id="railprog"></p>
    <!-- Filled by the renderer. Holds BUTTONS and a `.rail-cmt`, never a named
         input and never a `.cmt`, so no canonical reader can see it and a mark
         cannot exist twice. -->
    <div class="rail-live" id="raillive"></div>
    <details class="claim"><summary class="cs-h">What this run says it did &middot; block 4</summary>
      <div id="claim"></div></details>
  </aside>

  <div id="panes">{{PANES}}</div>
</div>

<!-- The frozen data contract (spec 2). It sits after the panes so it does not delay
     first paint, and before the behaviour block so any renderer added there sees it. -->
<script id="designbench-data">window.DESIGNBENCH={{DATA}};</script>
<script id="designbench-config">window.DBCONFIG={{CONFIG}};</script>

<script id="designbench-renderer">
{{RENDERER}}
</script>

<script id="designbench-transport">
{{TRANSPORT}}
</script>

<script>
(function () {
  var body = document.body;

  /* Everything here is per-viewer view state only. There is no scoring in this
     page: scores live in each reviewer's own sheet, which is what makes the
     blinding a share permission rather than a CSS convention. */

  /* ?task=N1 opens that pane directly, so a sheet row can link to its trace. */
  var t = new URLSearchParams(location.search).get('task');
  if (t && document.getElementById('pane-' + t.toUpperCase())) {
    body.setAttribute('data-local-pane', t.toUpperCase());
  }

  var nav = document.getElementById('nav');
  var ids = Array.prototype.map.call(document.querySelectorAll('.navb'),
                                     function (b) { return b.dataset.go; });

  /* Read marks are per-browser view state. They hold no score and no judgement,
     so they cannot leak anything between reviewers. */
  var KEY = 'dbrv2.read';
  var readSet = {};
  try { readSet = JSON.parse(localStorage.getItem(KEY) || '{}') || {}; } catch (e) { readSet = {}; }
  function persist() { try { localStorage.setItem(KEY, JSON.stringify(readSet)); } catch (e) {} }

  function paintDots() {
    Array.prototype.forEach.call(document.querySelectorAll('.nb-dot'), function (d) {
      var st = readSet[d.dataset.dot];
      if (st === 2) d.setAttribute('data-local-state', 'full');
      else if (st === 1) d.setAttribute('data-local-state', 'part');
      else d.removeAttribute('data-local-state');
    });
    var cur = body.getAttribute('data-local-pane');
    var sb = document.getElementById('seen');
    if (sb) {
      var on = readSet[cur] === 2;
      sb.setAttribute('aria-pressed', String(on));
      sb.textContent = on ? 'Read' : 'Mark read';
    }
  }

  /* Both block-3 filters reset when the task changes. A filter carried silently into the
     next run is how a reviewer scores BIO-1 from a subset and believes they read it all.
     When a combination matches nothing, say so rather than show an empty list. */
  function syncFilters() {
    var rf = body.getAttribute('data-local-rf') || 'dec';
    var rr = body.getAttribute('data-local-rr') || 'all';
    Array.prototype.forEach.call(document.querySelectorAll('button[data-rf]'), function (x) {
      x.setAttribute('aria-pressed', String(x.dataset.rf === rf));
    });
    Array.prototype.forEach.call(document.querySelectorAll('button[data-rr]'), function (x) {
      x.setAttribute('aria-pressed', String(x.dataset.rr === rr));
    });
    var pn = document.getElementById('pane-' + body.getAttribute('data-local-pane'));
    var any = true;
    if (pn) {
      var rows = pn.querySelectorAll('.rrow');
      if (rows.length) {
        any = false;
        for (var i = 0; i < rows.length; i++) { if (rows[i].offsetParent) { any = true; break; } }
      }
    }
    if (any) body.removeAttribute('data-local-empty');
    else body.setAttribute('data-local-empty', '1');
  }

  /* The rubric rail's how-to-judge text. Off by default so all 13 items fit a laptop
     without the rail growing its own scrollbar and hiding VER-1. */
  var hintBtn = document.getElementById('hints');
  function paintHints() {
    var on = false;
    try { on = localStorage.getItem('dbrv2.hints') === '1'; } catch (e) {}
    if (on) body.setAttribute('data-local-hints', '1');
    else body.removeAttribute('data-local-hints');
    if (hintBtn) hintBtn.setAttribute('aria-pressed', String(on));
  }
  paintHints();
  if (hintBtn) hintBtn.onclick = function () {
    var on = body.hasAttribute('data-local-hints');
    try { localStorage.setItem('dbrv2.hints', on ? '0' : '1'); } catch (e) {}
    paintHints();
  };

  var brief = document.getElementById('brief');
  if (brief) {
    try { if (localStorage.getItem('dbrv2.brief') === '0') brief.open = false; } catch (e) {}
    brief.addEventListener('toggle', function () {
      try { localStorage.setItem('dbrv2.brief', brief.open ? '1' : '0'); } catch (e) {}
    });
  }

  function setPane(id, push) {
    if (!id || ids.indexOf(id) < 0) return;
    body.setAttribute('data-local-pane', id);
    body.removeAttribute('data-local-rf');
    body.removeAttribute('data-local-rr');
    if (!readSet[id]) { readSet[id] = 1; persist(); }
    var ci = document.getElementById('curid'); if (ci) ci.textContent = id;
    var cn = document.getElementById('curn');
    if (cn) cn.textContent = (ids.indexOf(id) + 1) + ' of ' + ids.length;
    var ri = document.getElementById('railid'); if (ri) ri.textContent = id;
    var cs = document.getElementById('claim');
    var src = document.querySelector('#pane-' + CSS.escape(id) +
                                     ' template.claim-src');
    if (cs && src) cs.innerHTML = src.innerHTML;
    document.title = id + ' — Agent Decision Review';
    paintDots();
    syncFilters();
    /* Roving tabindex: the 36 task buttons were 36 tab stops, so a keyboard-only reviewer
       pressed Tab 39 times to reach the first control inside the evidence, on every switch.
       Now the nav is one stop and the arrow keys already move within it. */
    Array.prototype.forEach.call(document.querySelectorAll('.navb'), function (b) {
      var on = b.dataset.go === id;
      b.tabIndex = on ? 0 : -1;
      if (on) b.setAttribute('aria-current', 'true');
      else b.removeAttribute('aria-current');
    });
    var btn = document.querySelector('.navb[data-go="' + CSS.escape(id) + '"]');
    if (btn && btn.scrollIntoView) btn.scrollIntoView({ block: 'nearest', inline: 'nearest' });
    if (push !== false) {
      try { history.replaceState(null, '', '?task=' + id); } catch (err) {}
      window.scrollTo({ top: 0, behavior: 'instant' });
    }
  }

  if (nav) nav.addEventListener('click', function (e) {
    var b = e.target.closest('button[data-go]'); if (!b) return;
    setPane(b.dataset.go);
  });

  function hop(d) {
    var inNav = nav && document.activeElement && nav.contains(document.activeElement);
    var i = ids.indexOf(body.getAttribute('data-local-pane'));
    setPane(ids[Math.min(ids.length - 1, Math.max(0, (i < 0 ? 0 : i) + d))]);
    if (inNav) {
      var nb = document.querySelector('.navb[data-go="' +
        CSS.escape(body.getAttribute('data-local-pane') || '') + '"]');
      if (nb) nb.focus();
    }
  }
  document.addEventListener('click', function (e) {
    var j = e.target.closest && e.target.closest('button[data-b]'); if (!j) return;
    var pn = document.getElementById('pane-' + body.getAttribute('data-local-pane'));
    if (!pn) return;
    var h = pn.querySelectorAll('h3.stage')[+j.dataset.b];
    if (h) h.scrollIntoView({ block: 'start', behavior: 'instant' });
  });

  var pv = document.getElementById('prev'); if (pv) pv.onclick = function () { hop(-1); };
  var nx = document.getElementById('next'); if (nx) nx.onclick = function () { hop(1); };
  var sn = document.getElementById('seen');
  if (sn) sn.onclick = function () {
    var cur = body.getAttribute('data-local-pane');
    readSet[cur] = readSet[cur] === 2 ? 1 : 2;
    persist(); paintDots();
  };

  document.addEventListener('keydown', function (e) {
    if (e.metaKey || e.ctrlKey || e.altKey) return;
    var tag = (e.target.tagName || '').toLowerCase();
    if (tag === 'input' || tag === 'textarea' || e.target.isContentEditable) return;
    if (e.key === 'ArrowRight' || e.key === ']') { hop(1); e.preventDefault(); }
    else if (e.key === 'ArrowLeft' || e.key === '[') { hop(-1); e.preventDefault(); }
  });

  /* The rail hangs below the sticky header, whose height depends on how the
     36 task buttons wrap. Measure it rather than guessing. */
  function topbarH() {
    var tb = document.querySelector('.topbar');
    if (tb) document.documentElement.style.setProperty('--topbar-h', tb.offsetHeight + 'px');
  }
  topbarH();
  window.addEventListener('resize', topbarH);
  if (window.ResizeObserver) {
    var tb = document.querySelector('.topbar');
    if (tb) new ResizeObserver(topbarH).observe(tb);
  }
  setPane(body.getAttribute('data-local-pane') || ids[0], false);

  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('button[data-rf],button[data-rr],button[data-io]');
    if (!b) return;
    if (b.dataset.io) {                       /* open every arguments-and-result on THIS pane */
      var pn = document.getElementById('pane-' + body.getAttribute('data-local-pane'));
      if (!pn) return;
      var on = b.getAttribute('aria-pressed') !== 'true';
      Array.prototype.forEach.call(pn.querySelectorAll('details.rr-io'), function (d) { d.open = on; });
      b.setAttribute('aria-pressed', String(on));
      b.textContent = on ? 'close every argument' : 'open every argument';
      return;
    }
    if (b.dataset.rf) {
      if (b.dataset.rf === 'dec') body.removeAttribute('data-local-rf');
      else body.setAttribute('data-local-rf', b.dataset.rf);
    } else {
      if (b.dataset.rr === 'all') body.removeAttribute('data-local-rr');
      else body.setAttribute('data-local-rr', b.dataset.rr);
    }
    syncFilters();
  });

{{GLUE}}
})();
</script>

</body>
</html>
"""

# ---- payloads injected into TEMPLATE ---------------------------------------
# Kept as raw strings so a backslash in the JavaScript survives verbatim, and
# appended after TEMPLATE so the document reads top to bottom in one file.

SCORING_CSS = r"""  /* ---- reviewer bar, in the topbar --------------------------------------
     The rail's height budget is 100vh minus the topbar, so anything added here
     is taken out of the rail. Seven visible 6rem name inputs cost a whole row,
     which is why only the active reviewer's input lays out: .slot is
     display:none here and the generated per-slot rule turns one of them on. */
  .whoami{display:flex;align-items:center;gap:.4rem;flex-wrap:wrap}
  .whoami .lab{font-family:var(--mono);font-size:.66rem;letter-spacing:.1em;
               text-transform:uppercase;color:var(--ink-faint)}
  .rvpick{display:flex;gap:.18rem}
  .rvpick button{font-family:var(--mono);font-size:.78rem;font-weight:700;cursor:pointer;
                 border:1px solid var(--rule);background:var(--paper);color:var(--ink-faint);
                 padding:.2rem .44rem;border-radius:3px}
  .rvpick button[aria-pressed="true"]{background:var(--accent);border-color:var(--accent);
                                      color:var(--card)}
  .rvpick button:disabled{opacity:.32;pointer-events:none}
  .slot{display:none;align-items:center;gap:.25rem}
  .sl-k{font-family:var(--mono);font-size:.68rem;color:var(--ink-faint);font-weight:700}
  .sl-n{font-size:.84rem;width:7rem;padding:.18rem .35rem;border:1px solid var(--rule);
        border-radius:3px;background:var(--paper);color:var(--ink);font-family:var(--body)}
  #submitbtn:disabled{opacity:.45;cursor:not-allowed}
  /* Reviewers never get Reveal: it is an organiser control and the ?rv= lock hides
     it outright. Hidden until a reviewer is chosen so it cannot be clicked first. */
  #reveal{display:none}
  body[data-local-reviewer] #reveal,body[data-local-reveal="1"] #reveal{display:inline-block}

  /* ---- block 6: the scoring panel -------------------------------------- */
  .sc-stage{margin-top:2.4rem}
  .scoring{max-width:1100px}
  .sc-card{background:var(--card);border:1px solid var(--rule);
           border-top:3px solid var(--accent);border-radius:4px;padding:.9rem 1.1rem}
  .sc-h{font-family:var(--display);font-size:1.18rem;font-weight:600;margin:0 0 .25rem}
  .sc-note{font-size:.89rem;color:var(--ink-soft);margin:0 0 .55rem;max-width:92ch}
  .pickfirst{display:none;font-size:.92rem;color:var(--warn);font-weight:600;
             margin:.2rem 0 .5rem}
  body:not([data-local-reviewer]):not([data-local-reveal="1"]) .pickfirst{display:block}
  body:not([data-local-reviewer]):not([data-local-reveal="1"]) .grid{opacity:.4}
  .scroll{overflow-x:auto;border:1px solid var(--rule);border-radius:3px}
  table.grid{border-collapse:collapse;width:100%;font-size:.9rem}
  table.grid th,table.grid td{padding:.42rem .55rem;
                              border-bottom:1px solid var(--rule-soft);
                              vertical-align:top;text-align:left}
  table.grid tr:last-child td,table.grid tr:last-child th{border-bottom:0}
  .ic{width:4.4rem;font-family:var(--mono);font-size:.78rem;font-weight:700;
      color:var(--accent-ink);white-space:nowrap}
  .il{width:20rem}
  .ilab{display:block;font-weight:600;font-size:.9rem}
  .ihint{display:block;font-size:.79rem;color:var(--ink-faint);line-height:1.4;
         margin-top:.12rem}
  /* Every slot's column is in the DOM and empty; the generated rule shows exactly
     one. The page is static and no column is ever populated at build time, so the
     hidden columns carry nothing to leak. */
  td.sc{display:none;width:15.5rem;border-left:1px solid var(--rule-soft)}
  .opts{display:flex;gap:.18rem}
  .opts-b{margin-top:.18rem}
  .opt{flex:1;position:relative;cursor:pointer}
  .opt input{position:absolute;opacity:0;width:100%;height:100%;margin:0;cursor:pointer}
  .opt span{display:block;text-align:center;font-family:var(--mono);font-size:.74rem;
            font-weight:700;padding:.26rem .1rem;border:1px solid var(--rule);
            border-radius:3px;color:var(--ink-faint);background:var(--paper);
            white-space:nowrap}
  .opts-b .opt span{font-size:.65rem;font-weight:600;padding:.2rem .1rem}
  .opt input:focus-visible+span{outline:2px solid var(--accent);outline-offset:1px}
  .o-y input:checked+span{background:var(--yes-wash);border-color:var(--yes);color:var(--yes)}
  .o-n input:checked+span{background:var(--no-wash);border-color:var(--no);color:var(--no)}
  /* The two n/a values must not look like one control with a suffix: NA-agent is
     counted as No by the analysis and NA-item is not, so they are read differently.
     NA-agent therefore borrows the No family's hue, and abstain sits apart. */
  .o-nai input:checked+span{background:var(--na-wash);border-color:var(--na);color:var(--na)}
  .o-naa input:checked+span{background:var(--no-wash);border-color:var(--no);
                            color:var(--no);border-style:dashed}
  .o-ab input:checked+span{background:var(--vio-wash);border-color:var(--vio);color:var(--vio)}
  .cmt{display:block;margin-top:.25rem;min-height:1.5rem;font-size:.82rem;
       border:1px solid var(--rule-soft);border-radius:3px;padding:.2rem .35rem;
       background:var(--paper);line-height:1.4}
  .cmt:empty::before,.quote:empty::before{content:attr(data-ph);color:var(--ink-faint);
                                          font-style:italic}
  .cmt:focus,.quote:focus{outline:2px solid var(--accent)}
  /* Spec 9 H6, now advisory: see COMMENT_REQUIRED in the transport. The transport
     still sets data-needcmt on a No / n/a with no note, and this still shows it --
     but Mark complete no longer refuses, so the styling is a nudge and uses the
     accent, not the warn colour. An optional thing must not look like an error. */
  td.sc[data-needcmt="1"] .cmt{border-color:var(--accent);background:var(--accent-wash)}
  td.sc[data-needcmt="1"] .cmt:empty::before{content:"why? — optional, and worth a line here";
                                             color:var(--accent-ink);font-style:normal;
                                             font-weight:600}

  .sc-key{margin-top:.7rem;padding:.55rem .7rem;background:var(--sunk);border-radius:3px;
          font-size:.8rem;color:var(--ink-soft);display:grid;gap:.2rem;max-width:96ch}
  .sc-key>b{font-family:var(--mono);font-size:.64rem;letter-spacing:.09em;
            text-transform:uppercase;color:var(--ink-faint);font-weight:700}
  .sc-key span b{font-family:var(--mono);font-size:.74rem;padding:.05em .3em;
                 border-radius:2px;margin-right:.3rem}
  .k-y{background:var(--yes-wash);color:var(--yes)}
  .k-n{background:var(--no-wash);color:var(--no)}
  .k-nai{background:var(--na-wash);color:var(--na)}
  .k-naa{background:var(--no-wash);color:var(--no)}
  .k-ab{background:var(--vio-wash);color:var(--vio)}
  .sc-key-n{border-top:1px solid var(--rule);padding-top:.28rem;margin-top:.12rem}

  .sc-foot{margin-top:.8rem;border-top:1px solid var(--rule-soft);padding-top:.65rem;
           display:flex;flex-direction:column;gap:.45rem;max-width:96ch}
  .wrongbox{display:flex;align-items:flex-start;gap:.45rem;font-size:.88rem;cursor:pointer}
  .wrongbox input{display:none;margin:.2rem 0 0}
  .quote-lab{font-family:var(--mono);font-size:.66rem;letter-spacing:.09em;
             text-transform:uppercase;color:var(--ink-faint)}
  .quote{display:block;min-height:2.3rem;font-size:.86rem;border:1px solid var(--rule);
         border-radius:3px;padding:.3rem .4rem;background:var(--paper)}
  .done-row{display:flex;align-items:center;gap:.55rem}
  .done{font-size:.9rem;font-weight:600;cursor:pointer;background:var(--accent);
         color:var(--card);border:0;border-radius:3px;padding:.45rem .8rem;
         font-family:var(--body)}
  .donemark{font-family:var(--mono);font-size:.72rem;font-weight:700;color:var(--yes);
            background:var(--yes-wash);padding:.2rem .45rem;border-radius:3px}

  /* Organiser view only. Reviewers never reach it: ?rv= hides the control. */
  body[data-local-reveal="1"] td.sc{display:table-cell}
  body[data-local-reveal="1"] .wrongbox input{display:inline-block}
  body[data-local-reveal="1"] .slot{display:flex}
  body[data-local-reveal="1"] td.sc::before{content:attr(data-rv);display:block;
    font-family:var(--mono);font-size:.62rem;color:var(--ink-faint);margin-bottom:.14rem}

  /* ---- rail: per-item progress, and a click that goes to the row --------
     One 6px dot inside the existing line, so the rail's measured height does not
     change. A rail item is a jump to the grid row it names. */
  .ri{position:relative}
  .ri-c{cursor:pointer}
  .ri[data-scored]>.ri-c::after{content:"";position:absolute;left:-.5rem;top:.42em;
    width:.36rem;height:.36rem;border-radius:50%;background:var(--yes)}
  /* Was amber, when a note was owed and Mark complete refused. Nothing is owed
     now (see COMMENT_REQUIRED), so this marks "answered, no note written" as a
     fact the reviewer may want, not as a problem. */
  .ri[data-scored="need"]>.ri-c::after{background:var(--accent)}
  .rail-f b{font-family:var(--mono);font-weight:700;color:var(--accent-ink)}

  /* A finished run, in the nav. Distinct from the read-state dot, which paintDots
     owns: read means "I have looked at this", complete means "I have answered it". */
  .navb[data-complete]{border-color:var(--yes)}
  .navb[data-complete] .nb-id::after{content:"\2713";font-size:.62rem;color:var(--yes);
                                     margin-left:.14rem;vertical-align:top}

  /* The save-state pill and the persistent storage warning, both owned by the
     transport layer. The warning is not a flash: if this browser cannot save,
     the reviewer's only route out is Export, and they have to be told so. */
  #dbt-pill{position:fixed;right:14px;bottom:14px;z-index:9999;padding:.4rem .8rem;
            border-radius:999px;font:600 .78rem/1.2 var(--body);color:#fff;
            background:var(--accent-ink);box-shadow:0 2px 10px rgba(0,0,0,.18);
            transition:opacity .4s;pointer-events:none}
  #dbt-warn{position:fixed;left:50%;transform:translateX(-50%);bottom:14px;z-index:10000;
            max-width:min(46rem,92vw);padding:.6rem .9rem;border-radius:4px;
            background:var(--no-wash);border:1px solid var(--no);
            border-left:4px solid var(--no);color:var(--ink);font-size:.86rem;
            box-shadow:0 4px 18px rgba(0,0,0,.22)}

  .nojs{margin:0 0 1.1rem;padding:.8rem 1rem;background:var(--warn-wash);
        border:1px solid var(--warn-rule);border-left:3px solid var(--warn);
        border-radius:3px;font-size:.93rem;max-width:96ch}

  /* ---- the harness caveat, block 4 --------------------------------------
     Violet, and it says "ours" in the header. The false-premise banner is amber
     and is about AGENT error; this is about a bug in our harness, and a reviewer
     who confuses the two blames the agent for our mistake. Never inside a
     disclosure: a caveat you have to open is a caveat you skip. */
  .ocav{background:var(--vio-wash);border:1px solid var(--vio);
        border-left:4px solid var(--vio);border-radius:4px;padding:.8rem 1rem;
        margin:0 0 1.1rem;max-width:96ch;display:grid;gap:.4rem}
  /* Group A: the verdict probably turns on the defect. Group B: the mechanism is
     contaminated but the conclusion stands. Same panel, different weight -- B gets
     no top rule and a quieter header. */
  .ocav[data-group="A"]{border-top:3px solid var(--vio)}
  .ocav[data-group="B"]{opacity:.94}
  .oc-h{display:flex;align-items:center;gap:.45rem;flex-wrap:wrap}
  .oc-tag{font-family:var(--mono);font-size:.64rem;letter-spacing:.1em;
          text-transform:uppercase;font-weight:700;color:var(--card);
          background:var(--vio);padding:.16rem .42rem;border-radius:2px}
  .oc-grp{font-family:var(--mono);font-size:.7rem;font-weight:700;color:var(--vio);
          border:1px solid var(--vio);padding:.1rem .38rem;border-radius:2px}
  .ocav[data-group="A"] .oc-grp{background:var(--vio);color:var(--card)}
  .oc-not{font-size:.76rem;color:var(--ink-faint);font-style:italic}
  .oc-head{margin:0;font-family:var(--display);font-size:1.06rem;font-weight:600;
           line-height:1.34;max-width:88ch}
  .ocav[data-group="A"] .oc-head{font-size:1.14rem}
  .oc-means{margin:0;font-size:.9rem;color:var(--ink-soft);max-width:92ch}

  /* The five-second check, reading left to right: asked for X, X is Y, Y had N. */
  .oc-chain{display:flex;align-items:baseline;gap:.5rem;flex-wrap:wrap;
            background:var(--card);border:1px solid var(--vio);border-radius:3px;
            padding:.45rem .6rem;margin:.15rem 0}
  .oc-ask,.oc-real{font-family:var(--mono);font-size:1rem;font-weight:700}
  .oc-ask{color:var(--no)}
  .oc-real{color:var(--yes)}
  .oc-arrow{font-size:.82rem;color:var(--ink-faint)}
  .oc-arrow::before{content:"\2192\00a0"}
  .oc-arrow.oc-none{font-style:italic;max-width:70ch}
  .oc-arrow.oc-none::before{content:"\2014\00a0"}
  .oc-heads{font-family:var(--mono);font-size:.78rem;font-weight:700;color:var(--yes);
            background:var(--yes-wash);padding:.12rem .4rem;border-radius:2px}

  .oc-r{display:grid;grid-template-columns:9.5rem 1fr;gap:0 .9rem;
        font-size:.88rem;align-items:baseline}
  .oc-k{font-family:var(--mono);font-size:.66rem;letter-spacing:.07em;
        text-transform:uppercase;color:var(--ink-faint);padding-top:.18rem}
  .oc-v{max-width:88ch}
  .oc-chip{display:inline-block;font-family:var(--mono);font-size:.74rem;
           padding:.1rem .38rem;margin:.1rem .22rem .1rem 0;border-radius:2px;
           border:1px solid var(--rule)}
  .oc-given{background:var(--card);color:var(--ink-soft)}
  .oc-phantom{background:var(--no-wash);border-color:var(--no);color:var(--no);
              font-weight:700}
  .oc-hidden{background:var(--card);border-color:var(--yes);color:var(--yes)}
  .oc-hidden i{font-style:normal;color:var(--ink-faint)}
  .oc-hidden b{margin-left:.32rem;padding-left:.32rem;
               border-left:1px solid var(--rule-soft);color:var(--yes)}
  .oc-item{background:var(--vio);border-color:var(--vio);color:var(--card);
           font-weight:700}
  /* Each run quotes its own sentences, so no two panels read alike. Never
     truncated: the specificity is what stops this reading as boilerplate. */
  .oc-q{display:block;quotes:none;font-style:italic;color:var(--ink);
        border-left:2px solid var(--vio);padding-left:.55rem}
  /* The strongest sentence in the flag -- another run in this batch reached the
     stage this one was told was unreachable -- so it is not a quiet row. */
  .oc-ctl .oc-v{background:var(--card);border:1px solid var(--vio);border-radius:3px;
                padding:.4rem .55rem}
  .oc-fix .oc-v,.oc-fix .oc-k{color:var(--ink-faint);font-size:.8rem}

  /* ---- prescore, in the rubric row ------------------------------------- */
  .il-cav{display:block;margin-top:.3rem;font-size:.78rem;color:var(--vio);
          font-weight:600;border-left:2px solid var(--vio);padding-left:.4rem}
  .il-pre{display:block;margin-top:.3rem;font-size:.78rem;color:var(--ink-soft);
          background:var(--sunk);border-radius:2px;padding:.25rem .4rem;
          line-height:1.42}
  .il-pre-v{background:var(--accent-wash);color:var(--accent-ink)}
  .il-pre-n{display:block;margin-top:.16rem;color:var(--ink-faint);font-size:.75rem}
  /* A pre-filled cell must never look like the reviewer's own answer. Dashed, and
     it drops to a normal mark the moment they touch it. */
  td.sc[data-prefilled="1"] .opt input:checked+span{border-style:dashed;
    background:var(--card)}
  td.sc[data-prefilled="1"]::after{content:"pre-filled";display:block;
    font-family:var(--mono);font-size:.6rem;letter-spacing:.05em;
    text-transform:uppercase;color:var(--accent-ink);margin-top:.18rem}
  .ri[data-scored="pre"]>.ri-c::after{background:transparent;
    box-shadow:inset 0 0 0 1.5px var(--accent)}
  .rp-pre{color:var(--accent-ink)}

  .nbox{min-height:3rem}

  /* The mode line. Stated, not inferable from whether radios are pre-selected. */
  .modeline{margin:.45rem 0 0;padding:.4rem .6rem;border-radius:3px;font-size:.9rem;
            max-width:96ch;background:var(--card);border:1px solid var(--rule)}
  .modeline[data-mode="mark"]{border-left:3px solid var(--accent);
                              background:var(--accent-wash)}
  .modeline[data-mode="display"]{border-left:3px solid var(--yes);
                                 background:var(--yes-wash)}
  /* Display mode: counting's answer is information beside the item, and must not
     look like a mark. No dashed radio, no "pre-filled" tag -- neither exists. */
  .il-pre-d{background:var(--sunk);border-left:2px solid var(--yes)}

  /* ---- block 4b: marker evidence per label -------------------------------
     BIO-6's evidence. The row states have to be visually distinct at a glance,
     because the whole point is that "queried and got this" and "never queried"
     are different answers and used to look identical. */
  .mkblock{margin:1.1rem 0 0;max-width:96ch}
  .mk-h{font-family:var(--display);font-size:1.02rem;font-weight:600;margin:0 0 .25rem}
  .mk-note{font-size:.85rem;color:var(--ink-soft);margin:0 0 .6rem;max-width:92ch}
  .mk-row{display:grid;grid-template-columns:15rem 1fr;gap:0 .9rem;
          border-top:1px solid var(--rule-soft);padding:.5rem 0}
  .mk-row:last-child{border-bottom:1px solid var(--rule-soft)}
  .mk-lab{font-size:.9rem;line-height:1.35}
  .mk-lab b{font-weight:600}
  .mk-tag{display:block;font-family:var(--mono);font-size:.6rem;letter-spacing:.08em;
          text-transform:uppercase;color:var(--ink-faint);margin-top:.14rem}
  .mk-row[data-state="queried"]{background:var(--card)}
  /* An unqueried label is a miss and must read as one. */
  .mk-row[data-state="notqueried"] .mk-lab b{color:var(--no)}
  .mk-none{margin:.1rem 0;font-size:.9rem;color:var(--ink-faint);font-style:italic}
  .mk-miss{font-style:normal;font-family:var(--mono);font-size:.82rem;font-weight:700;
           color:var(--no);background:var(--no-wash);display:inline-block;
           padding:.14rem .45rem;border-radius:2px;border:1px solid var(--no)}
  .mk-row[data-state="notlabel"] .mk-none{color:var(--warn)}
  .mk-extra .mk-tag{color:var(--vio);font-weight:700}
  .mk-extra{background:var(--vio-wash)}
  .mk-call+.mk-call{margin-top:.5rem;padding-top:.5rem;
                    border-top:1px dashed var(--rule-soft)}
  .mk-meta{font-family:var(--mono);font-size:.72rem;color:var(--ink-faint);
           margin-bottom:.22rem}
  /* Gene/value pairs. Positional, never sorted -- the arrays are not in
     fold-change order, so re-ordering would attach values to the wrong genes. */
  .mk-pairs{list-style:none;margin:.1rem 0;padding:0;
            display:grid;grid-template-columns:repeat(auto-fill,minmax(13rem,1fr));
            gap:.1rem .7rem}
  .mk-pairs li{display:flex;justify-content:space-between;gap:.5rem;
               font-family:var(--mono);font-size:.76rem;
               border-bottom:1px dotted var(--rule-soft);padding:.08rem 0}
  .mk-flat li{justify-content:flex-start}
  .mk-g{color:var(--ink)}
  .mk-v{color:var(--accent-ink);font-weight:700}
  .mk-cut{color:var(--warn);font-style:italic}
  .mk-count{font-size:.79rem;color:var(--ink-faint);margin:.28rem 0 0}
  .mk-raw-note{font-size:.82rem;color:var(--warn);margin:.1rem 0 .2rem}
  .mk-raw,.mk-raw-full{font-family:var(--mono);font-size:.72rem;white-space:pre-wrap;
                       word-break:break-word;background:var(--sunk);border-radius:2px;
                       padding:.35rem .5rem;margin:0;max-height:14rem;overflow:auto}
  .mk-full{margin-top:.3rem}
  .mk-full>summary{font-family:var(--mono);font-size:.68rem;letter-spacing:.06em;
                   text-transform:uppercase;color:var(--ink-faint);cursor:pointer}

  /* ---- block 2b: stage coverage strip ------------------------------------
     The queried set, and deliberately no verdict: whether it is as wide as the
     conclusion is VER-1 and belongs to the reviewer. */
  .ssblock{margin:.9rem 0 0;max-width:96ch}
  .ss-h{font-family:var(--display);font-size:1.02rem;font-weight:600;margin:0 0 .25rem}
  .ss-note{font-size:.85rem;color:var(--ink-soft);margin:0 0 .5rem;max-width:92ch}
  table.ss{border-collapse:collapse;width:100%;font-size:.84rem;
           font-family:var(--mono)}
  table.ss th{text-align:left;font-family:var(--body);font-size:.7rem;
              letter-spacing:.06em;text-transform:uppercase;color:var(--ink-faint);
              font-weight:600;padding:.3rem .55rem;
              border-bottom:1px solid var(--rule)}
  table.ss td{padding:.26rem .55rem;border-bottom:1px solid var(--rule-soft)}
  table.ss tr:last-child td{border-bottom:0}
  table.ss tr[data-failed] {background:var(--no-wash)}
  .ss-tp{font-weight:700;color:var(--ink)}
  .ss-n{font-size:.95rem;color:var(--accent-ink)}
  /* A stage that returned zero labels is the finding, not a formatting detail. */
  .ss-zero{color:var(--no);background:var(--no-wash);padding:.04em .34em;
           border-radius:2px}
  .ss-fail{color:var(--no);font-weight:700}
  .ss-none{color:var(--ink-faint)}
  .ss-trunc{margin-left:.35rem;font-size:.66rem;color:var(--warn);
            border:1px solid var(--warn-rule);padding:.02em .28em;border-radius:2px}
  .ss-step,.ss-tool{color:var(--ink-faint);font-size:.78rem}
  .ss-extra{color:var(--ink-soft);font-size:.78rem;word-break:break-word}
  .ss-split{font-size:.78rem;color:var(--ink-soft)}
  .ss-split .ss-n{font-size:.86rem;margin-right:.12rem}

  /* The five marker outcomes. An empty list and a cut list must not look alike:
     one is evidence about the run, the other about our recording. */
  .mk-state{margin:.1rem 0;font-size:.86rem;line-height:1.45}
  .mk-empty{color:var(--ink-soft)}
  .mk-cutnone,.mk-cut{color:var(--warn)}
  .mk-error{color:var(--no)}
  .mk-errq{display:block;quotes:none;font-style:italic;margin:.2rem 0 0;
           border-left:2px solid var(--no);padding-left:.5rem;color:var(--ink)}
  .mk-count.mk-cut{color:var(--warn)}
  /* Provenance, in prose on every run -- including the six mammalian ones that
     carry no stage marks, where the tooltip has no host element. */
  .ss-prov{font-size:.82rem;color:var(--ink-soft);margin:0 0 .45rem;
           font-family:var(--mono);background:var(--sunk);border-radius:2px;
           padding:.25rem .5rem;display:inline-block}
  .mk-secondary .mk-tag{color:var(--accent-ink)}

  /* The evidence button. It sets the log's state, so it lives on the row where
     the reviewer answers rather than in the rail. */
  .ev{display:inline-block;margin-top:.35rem;font-family:var(--body);font-size:.76rem;
      font-weight:600;cursor:pointer;color:var(--accent-ink);background:var(--accent-wash);
      border:1px solid var(--accent);border-radius:3px;padding:.2rem .5rem}
  .ev:hover{background:var(--accent);color:var(--card)}

  /* prescore.note, a register apart from `evidence`. Evidence is a counted fact
     about THIS run; a standing note is advice about the item, identical on all 36.
     Neither may read as a mark or as progress -- both sit in the item's label
     cell, never in a scoring cell, and nothing here is ever entered. */
  .il-note{display:block;margin-top:.28rem;font-size:.76rem;line-height:1.45;
           padding:.22rem .45rem;border-radius:2px}
  .il-note-k{display:block;font-family:var(--mono);font-size:.58rem;
             letter-spacing:.08em;text-transform:uppercase;font-weight:700;
             margin-bottom:.1rem}
  .il-note-t{display:block;color:var(--ink-soft)}
  /* A note that varies run to run is a finding to weigh. */
  .il-note[data-scope="run"]{background:var(--card);border-left:2px solid var(--accent)}
  .il-note[data-scope="run"] .il-note-k{color:var(--accent-ink)}
  /* Standing advice is deliberately quieter: the DEC-2 note tells the reviewer
     not to spend attention there, so it must not compete with the evidence. */
  .il-note[data-scope="item"]{background:transparent;border-left:2px solid var(--rule)}
  .il-note[data-scope="item"] .il-note-k{color:var(--ink-faint)}
  .il-note[data-scope="item"] .il-note-t{font-style:italic}

  /* ---- block 3, grouped by agent turn ------------------------------------
     The handover between agents is the thing a flat list of 168 rows hides. */
  .turn{border:1px solid var(--rule);border-left:3px solid var(--rule);
        border-radius:4px;margin:.7rem 0;background:var(--card)}
  .turn.t-orc{border-left-color:var(--orc)} .turn.t-bio{border-left-color:var(--bio)}
  .turn.t-mls{border-left-color:var(--mls)} .turn.t-cmp{border-left-color:var(--cmp)}
  .turn-h{display:flex;align-items:baseline;gap:.6rem;flex-wrap:wrap;
          padding:.45rem .7rem;border-bottom:1px solid var(--rule-soft);
          background:var(--sunk);border-radius:3px 3px 0 0}
  .turn-meta{font-family:var(--mono);font-size:.71rem;color:var(--ink-faint)}
  .turn-rows{padding:.25rem .7rem .5rem}
  /* A turn whose every row is filtered away must not leave an empty shell. */
  .turn:not(:has(.rrow:not([hidden]))){display:none}

  /* The agent's own first sentence. Never a generated summary. */
  .gist{margin:.2rem 0 .1rem;font-size:.93rem;line-height:1.5;max-width:92ch}
  .gist-cut{color:var(--warn);font-size:.8rem;font-style:italic}
  /* A glossed tool name. The raw identifier is in the title and one click below. */
  .gl{border-bottom:1px dotted var(--accent);cursor:help}
  body[data-local-raw] .gl{border-bottom:0}
  .rr-full{margin-top:.25rem}
  .rr-full>summary{cursor:pointer;font-family:var(--mono);font-size:.68rem;
                   letter-spacing:.05em;text-transform:uppercase;
                   color:var(--ink-faint)}
  .rr-dupnote{margin:.1rem 0;font-size:.8rem;color:var(--ink-faint);font-style:italic}

  /* The complete sequence, at the foot and collapsed. */
  .techlog{margin:1rem 0 0;border-top:1px solid var(--rule);padding-top:.5rem}
  .techlog>summary{cursor:pointer;font-family:var(--mono);font-size:.72rem;
                   letter-spacing:.05em;text-transform:uppercase;color:var(--ink-faint)}
  .tk-note{font-size:.83rem;color:var(--ink-soft);margin:.35rem 0 .45rem;max-width:92ch}
  table.tk{border-collapse:collapse;width:100%;font-size:.78rem;font-family:var(--mono)}
  table.tk th{text-align:left;font-family:var(--body);font-size:.66rem;
              letter-spacing:.06em;text-transform:uppercase;color:var(--ink-faint);
              padding:.22rem .5rem;border-bottom:1px solid var(--rule)}
  table.tk td{padding:.16rem .5rem;border-bottom:1px solid var(--rule-soft)}
  table.tk tr[data-failed]{background:var(--no-wash)}
  .tk-none{color:var(--ink-faint);font-style:italic}

  /* ---- the instrument-feedback channel -----------------------------------
     THE ONE THING THIS MUST GET RIGHT: a reviewer must never wonder which box
     they are in. The `why?` comment justifies a MARK and is about the run; the
     flag says the INSTRUMENT is at fault and is about us. They sit next to each
     other, so the difference is carried by colour, by label and by the flag
     staying shut until it is wanted -- not by the reviewer remembering. */
  .flag{display:flex;align-items:baseline;gap:.3rem;margin-top:.3rem;cursor:pointer}
  .flag input{margin:0;flex:none}
  .flag-k{font-size:.68rem;color:var(--vio);font-weight:600;line-height:1.3}
  /* Closed until wanted. A permanently visible second box beside the comment is
     the confusion this is designed to avoid. */
  .flagtext{display:none;margin-top:.22rem;min-height:1.6rem;font-size:.8rem;
            border:1px solid var(--vio);border-left:3px solid var(--vio);
            border-radius:3px;padding:.2rem .35rem;background:var(--vio-wash);
            line-height:1.4}
  .flag input:checked ~ .flagtext,
  .flag:has(input:checked) + .flagtext{display:block}
  .flagtext:empty::before{content:attr(data-ph);color:var(--vio);font-style:italic;
                          opacity:.75}
  .flagtext:focus{outline:2px solid var(--vio)}
  /* A ticked flag marks its whole cell, so it is visible while scrolling past. */
  td.sc:has(.flagbox:checked){box-shadow:inset 3px 0 0 var(--vio)}

  .flagrun-wrap{margin-top:.55rem;border-top:1px solid var(--rule-soft);
                padding-top:.5rem}
  .flag-note{font-size:.8rem;color:var(--ink-soft);margin:.15rem 0 .4rem;
             max-width:92ch}
  /* One slot's control at a time, same blinding rule as the scoring column. */
  .flagrun{display:none}
  body[data-local-reveal="1"] .flagrun{display:block}
  .flagrun .flagtext{min-height:2.2rem}

  /* ---- the rail's live control -------------------------------------------
     ONE thirteenth of block 6, always the item being worked on. Thirteen of
     these need 1,365-1,599 px against a 542 px budget, which is how VER-1 was
     hidden in round one -- so the rail carries the map plus one control, never
     thirteen. Kept deliberately compact for the same reason. */
  .rail-live{margin-top:.45rem;padding:.4rem .5rem;border:1px solid var(--accent);
             border-top:2px solid var(--accent);border-radius:3px;
             background:var(--card)}
  .rail-live[data-armed="0"]{opacity:.5}
  .rl-h{display:flex;align-items:baseline;gap:.35rem;margin-bottom:.28rem}
  .rl-code{font-family:var(--mono);font-size:.78rem;font-weight:700;
           color:var(--accent-ink)}
  .rl-q{font-size:.72rem;color:var(--ink-soft);line-height:1.25}
  .rl-opts{display:grid;grid-template-columns:repeat(5,1fr);gap:.14rem}
  .rl-b{font-family:var(--mono);font-size:.6rem;font-weight:700;cursor:pointer;
        padding:.26rem .1rem;border:1px solid var(--rule);border-radius:2px;
        background:var(--paper);color:var(--ink-faint);white-space:nowrap;
        overflow:hidden;text-overflow:ellipsis}
  .rl-b[aria-pressed="true"].o-y{background:var(--yes-wash);border-color:var(--yes);color:var(--yes)}
  .rl-b[aria-pressed="true"].o-n{background:var(--no-wash);border-color:var(--no);color:var(--no)}
  .rl-b[aria-pressed="true"].o-nai{background:var(--na-wash);border-color:var(--na);color:var(--na)}
  .rl-b[aria-pressed="true"].o-naa{background:var(--no-wash);border-color:var(--no);
                                   color:var(--no);border-style:dashed}
  .rl-b[aria-pressed="true"].o-ab{background:var(--vio-wash);border-color:var(--vio);color:var(--vio)}
  /* NOT `.cmt`. The class name is load-bearing: every canonical reader looks for
     `.cmt` inside td.sc, so this box cannot be collected as a mark's comment. */
  .rail-cmt{display:block;margin-top:.22rem;min-height:1.5rem;max-height:3.2rem;
            overflow:auto;font-size:.74rem;border:1px solid var(--rule-soft);
            border-radius:2px;padding:.16rem .3rem;background:var(--paper);
            line-height:1.35}
  .rail-cmt:empty::before{content:attr(data-ph);color:var(--ink-faint);font-style:italic}
  .rail-live[data-need="1"] .rail-cmt{border-color:var(--accent);background:var(--accent-wash)}
  .rl-hint{margin:.22rem 0 0;font-size:.6rem;color:var(--ink-faint);line-height:1.3}
  .rl-hint b{font-family:var(--mono);color:var(--ink-soft)}
  /* Which map row the control is answering. */
  .ri[data-live]{background:var(--accent-wash);border-radius:2px}
  .ri[data-live] .ri-c{color:var(--accent-ink)}

  /* Making the rail pinned gives it a height budget it did not have while it was
     static, and the live control spent about 110 px of that budget. On a 768-class
     screen the viewport is nearer 640 px once browser chrome is taken, so below
     800 px the rail drops its comment box and its key hint: roughly 55 px back.
     The min-width tracks the pin floor. It said 1100 after the floor moved to 980,
     which left this dead across 980-1099 -- exactly the band where the rail is
     narrowest and most likely to clip. check_sticky.py now ties the two.
     Nothing is lost. The rail box only ever wrote THROUGH to the canonical `.cmt`
     in block 6, and it is the canonical one data-needcmt is set on, so the nudge
     still shows. The cue stays and now names where the box is. Ordered after the two-column rule on purpose: shrink the map
     first, drop a control second. */
  @media (min-width:980px) and (max-height:800px){
    .rail-cmt{display:none}
    .rl-hint{display:none}
    .rail-live[data-need="1"]::after{content:"why? \2014 optional; the box is in block 6";
      display:block;margin-top:.24rem;font-size:.64rem;font-weight:700;
      color:var(--warn);line-height:1.25}
  }

  /* Internal terms, defined beside the evidence. The instruction was to cut the
     jargon; the measurement was that all 418 occurrences in block 4 sit in fields
     the pipeline copies straight off the agent's structured output, and VER-1,
     BIO-3, BIO-4b and BIO-5 are scored on exactly those fields. So the definition
     goes next to the sentence and the sentence is left alone. */
  details.terms{margin:0 0 .7rem;border:1px solid var(--rule);border-left:3px solid var(--accent);
                border-radius:3px;background:var(--sunk);padding:.4rem .7rem}
  .terms-h{font-family:var(--mono);font-size:.68rem;letter-spacing:.06em;
           text-transform:uppercase;color:var(--ink-faint);font-weight:700;cursor:pointer}
  .terms-l{margin:.4rem 0 0;display:grid;grid-template-columns:max-content 1fr;
           gap:.28rem .7rem;font-size:.88rem}
  .terms-l dt{font-family:var(--mono);font-weight:700;color:var(--accent-ink);
              white-space:nowrap}
  .terms-l dd{margin:0;color:var(--ink-soft);line-height:1.45;max-width:88ch}
  @media (max-width:700px){.terms-l{grid-template-columns:1fr}
    .terms-l dd{margin:0 0 .3rem}}

  /* Thirteen rows, three options each. The 1,365-1,599 px figure that ruled this
     out was thirteen FIVE-button controls with a note box each; three small
     buttons on the label's own line is a different shape entirely. */
  .ri{grid-template-columns:3.3rem 1fr auto}
  .ri-h{grid-column:2 / -1}
  .rq{display:inline-flex;gap:.12rem;align-self:center}
  .rq-b{font-family:var(--mono);font-size:.62rem;font-weight:700;cursor:pointer;
        min-width:1.55rem;padding:.16rem .18rem;border:1px solid var(--rule);
        border-radius:2px;background:var(--paper);color:var(--ink-faint);
        line-height:1.1}
  .rq-b[aria-pressed="true"].o-y{background:var(--yes-wash);border-color:var(--yes);color:var(--yes)}
  .rq-b[aria-pressed="true"].o-n{background:var(--no-wash);border-color:var(--no);color:var(--no)}
  .rq-b[aria-pressed="true"].rq-na{background:var(--na-wash);border-color:var(--na);color:var(--na)}
  /* The two real values. Hidden until the NA toggle opens them, and kept open
     once one of them is the answer so the row shows WHICH. */
  .rq-x{display:none;grid-column:2 / -1;gap:.16rem;margin:.14rem 0 .1rem}
  .ri[data-naopen="1"] .rq-x{display:flex;flex-wrap:wrap}
  .rq-s{font-size:.68rem;cursor:pointer;padding:.14rem .38rem;border-radius:2px;
        border:1px solid var(--rule);background:var(--paper);color:var(--ink-soft);
        font-family:var(--body);line-height:1.2}
  .rq-s[aria-pressed="true"].o-nai{background:var(--na-wash);border-color:var(--na);
                                   color:var(--na);font-weight:700}
  .rq-s[aria-pressed="true"].o-naa{background:var(--no-wash);border-color:var(--no);
                                   color:var(--no);font-weight:700;border-style:dashed}
  /* Abstain is one wide button in the live control, never a fourth verdict. */
  .rl-opts{grid-template-columns:1fr}
  .rl-b.o-ab{font-family:var(--body);font-size:.7rem;padding:.22rem .4rem}"""

# The renderer. Builds every pane, the nav, the rubric rail, the reviewer bar and
# the generated CSS from DESIGNBENCH.runs.
RENDERER_JS = r"""/* ============================================================================
   Renderer. Everything on screen below the topbar is built here, in a loop over
   window.DESIGNBENCH.runs. Adding a run to the data adds a pane, a nav button, a
   pane-visibility CSS rule and a scoring panel, with no other change.

   Ported from the Python builders it replaces (plan_card / workflow_view /
   reasoning_rows / verdict_view in make_review_v2.py). Class names, markup shape
   and the highlight palette are unchanged on purpose: the CSS and the two UX
   rounds behind it are the part that was measured.

   Two rules the data model imposes, both load-bearing:
     * every string except `asked_for` and `returned` is pipeline-escaped HTML
       and may carry [[real:...]] tokens -> tokensToHtml, then innerHTML.
     * `asked_for` and `returned` are verbatim tool I/O, shipped RAW so recorded
       Python survives byte-exact -> textContent, never innerHTML.
   ============================================================================ */
(function () {
  'use strict';

  var DB = window.DESIGNBENCH || { runs: [], rubric: [] };
  var RUNS = DB.runs || [];
  var RUBRIC = DB.rubric || [];
  var CFG = window.DBCONFIG || { SLOTS: 7, BUILD: 'run3', ENDPOINT: '__ENDPOINT__' };
  var SLOTS = CFG.SLOTS;
  /* 'display' (default) or 'mark'. See PRESCORE_MODE in make_review_v2.py. In
     display mode a prescore value is EVIDENCE -- shown, never entered -- so nothing
     the reviewer did not answer can reach localStorage or the CSV. */
  var PRESCORE_MODE = CFG.PRESCORE_MODE === 'mark' ? 'mark' : 'display';
  var body = document.body;

  /* ---- highlight tokens -> marks -----------------------------------------
     The token grammar excludes < and > inside the payload, so a token can never
     straddle a tag and this substitution cannot nest a mark inside an attribute.
     That was a real bug once: a lexicon that matched inside a title= attribute
     wrote 2,218 nested marks. The pipeline escapes any literal [[ to &#91;&#91;
     so a run that talks about brackets does not become markup here. */
  /* Is a prescore note a fact about THIS RUN, or standing advice about the item?
     Derived by counting distinct values across the corpus rather than assumed:
     BIO-1 has 13 distinct notes over 16 runs (it lists this run's ambiguous gene
     symbols) and DEC-3 has 2, while BIO-4b and DEC-2 have exactly 1 each. Styling
     every note as standing advice would tell a reviewer to discount BIO-1's
     per-run gene list, which is a finding they are meant to weigh. */
  var NOTE_SCOPE = (function () {
    var seen = {}, scope = {};
    ((window.DESIGNBENCH || {}).runs || []).forEach(function (r) {
      var ps = r.prescore || {};
      Object.keys(ps).forEach(function (code) {
        var nt = ps[code] && ps[code].note;
        if (!nt) return;
        if (!seen[code]) seen[code] = {};
        seen[code][nt] = 1;
      });
    });
    Object.keys(seen).forEach(function (code) {
      scope[code] = Object.keys(seen[code]).length > 1 ? 'run' : 'item';
    });
    return scope;
  })();

  var TOKEN_RE = /\[\[(real|off|orc|ct):([^\[\]<>]*)\]\]/g;
  var TP_VOCAB = DB.tp_vocab || 'the stage vocabulary';

  function tokensToHtml(t) {
    if (!t) return '';
    return String(t).replace(TOKEN_RE, function (_m, kind, txt) {
      if (kind === 'real' || kind === 'off') {
        return '<mark class="' + (kind === 'real' ? 'tp-real' : 'tp-off') +
               '" title="' + (kind === 'real' ? 'one of ' : 'not one of ') + TP_VOCAB +
               '">' + txt + '</mark>';
      }
      return '<mark class="' + (kind === 'orc' ? 'orc-n' : 'ct') + '">' + txt + '</mark>';
    });
  }

  /* Attribute-safe escape, for the few places a data string becomes an
     attribute value rather than element content. */
  function att(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }
  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }
  function el(tag, cls, htmlOrNull) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (htmlOrNull != null) n.innerHTML = htmlOrNull;
    return n;
  }

  /* ---- block 1: the plan spine -------------------------------------------
     Consecutive entries of one family share one block, and a family whose every
     entry has a null body gets the `miss` treatment. The absence is the point:
     it is only visible if it keeps the position it belongs in. */
  function renderPlan(items) {
    if (!items || !items.length) {
      return '<p class="none">No plan was recorded for this run.</p>';
    }
    var out = [], i = 0;
    while (i < items.length) {
      var fam = items[i].family, j = i, parts = [], allMiss = true;
      while (j < items.length && items[j].family === fam) {
        var e = items[j];
        if (e.body == null) {
          parts.push('<p class="none">not stated</p>');
        } else {
          allMiss = false;
          if (e.label) parts.push('<div class="pb-lab">' + esc(e.label) + '</div>');
          parts.push(tokensToHtml(e.body));
        }
        j++;
      }
      out.push('<div class="pblock' + (allMiss ? ' miss' : '') + '">' +
               '<div class="pb-fam">' + esc(fam) + '</div>' +
               '<div class="pb-body">' + parts.join('') + '</div></div>');
      i = j;
    }
    return out.join('');
  }

  /* ---- block 2: who did what, and when -----------------------------------
     "Wall clock" used to mean two different things on one screen. The pane header
     prints the harness's whole-run figure from runs.jsonl; this track measures the
     envelope from the first tool call to the last, which is strictly a subset. They
     agree on long runs (C1: 33.1 against 31.6 min) and differ about 3x on the 11
     short ones (F1: 1.6 min against 29.1 s).

     I labelled both rather than dropping either. Dropping the header figure loses
     the only "how long did this take" number, and an F-tier run that bails in 29 s
     against one that grinds for 2.7 h is a signal a reviewer uses. Dropping this
     one loses the denominator that tool_pct is a percentage OF. Stating the subset
     relationship costs a clause and removes the contradiction -- which an
     unlabelled pair invites a reviewer to resolve by distrusting the whole pane.
     `endToEnd` is the header's figure, passed in for exactly that sentence. */
  function renderTimeline(tl, endToEnd) {
    if (!tl || !tl.lanes || !tl.lanes.length) {
      return '<p class="none">No execution log for this run.</p>';
    }
    var note = '<p class="wf-note">First tool call to last: <b>' + esc(tl.wall) +
      '</b>' + (endToEnd && endToEnd !== tl.wall
        ? ', inside <b>' + esc(endToEnd) + '</b> end to end — the difference is setup, ' +
          'the model thinking before the first call, and teardown, none of which this ' +
          'track can see'
        : '') + '. ' +
      'Tool calls occupy <b>' + tl.tool_pct + '%</b> of that envelope — the rest is ' +
      'the model thinking between calls. Lanes overlap, so these are concurrent ' +
      'tracks, not a ' +
      'sequence: durations are interval unions and must never be added together. A ' +
      'dashed bar is a <em>delegation</em> — its span contains a sub-agent\'s entire ' +
      'run, so it is excluded from the caller\'s own-work total. Gridlines mark the ' +
      'quarters of the wall clock and every lane shares that scale. Any call shorter ' +
      'than <b>' + esc(tl.bar_floor) + '</b> is drawn at the same minimum width, so the ' +
      'shortest bars are not to scale against each other — hover one for its real ' +
      'duration.</p>';
    var rows = tl.lanes.map(function (ln) {
      var bars = (ln.bars || []).map(function (b) {
        var deleg = b.tool === 'Agent';
        return '<span class="bar' + (b.err ? ' err' : '') + (deleg ? ' deleg' : '') +
               '" title="' + att(b.tool) + ' &mdash; ' + att(b.dur) +
               (deleg ? ' (delegated; contains a sub-agent)' : '') +
               '" style="left:' + b.left + '%;width:' + b.width + '%"></span>';
      }).join('');
      var delegTxt = ln.deleg ? ' &middot; ' + ln.deleg + ' delegated' : '';
      var aidTxt = ln.agent_id ? ' &middot; ' + esc(ln.agent_id) : '';
      return '<details class="lane l-' + esc(ln.kind) + '" open><summary>' +
             '<span class="ln-role">' + esc(ln.role) + '</span>' +
             '<span class="ln-meta">' + ln.calls + ' calls &middot; own work ' +
             esc(ln.own_work) + delegTxt + ' &middot; span ' + esc(ln.span) + aidTxt +
             '</span></summary><div class="ln-body"><div class="ln-track">' + bars +
             '</div><p class="ln-tally">' + esc(ln.tally) + '</p></div></details>';
    }).join('');
    return note + rows;
  }

  /* ---- block 3, grouped by agent turn ------------------------------------
     One panel per CONTIGUOUS run of calls by the same agent, because the
     question a reviewer is answering is "who did what, and did they justify
     it" -- and a flat list of 168 rows makes the handover between agents
     invisible. P1 has 36 turns over 168 calls; C4 has 5 over 170.

     WHAT IS NOT DONE HERE, and both are constraints rather than choices:

     * The agent's sentences are never replaced by generated summaries. The gist
       is the agent's OWN first sentence, cut at a sentence boundary, and the
       full reasoning sits one click away word for word. Two sentences decided
       two rubric items in round one -- step 13's "if the target label fails,
       I'll try 'hematopoietic system'" (the label failed; the call was never
       made) and step 5 listing tracks for two stages then claiming "at any
       timepoint" in the same paragraph. A summary of either reads as true and
       hides what makes it false.

     * Nothing is folded by tool identity. 377 reasoning blocks hang on harness
       tools and 136 of those name a stage, cell type or oracle. Only calls with
       NO recorded reason fold, and they fold through the existing filter
       attributes, so "all calls" and "failed only" still reach them -- which is
       what keeps DEC-3's evidence button working. */

  /* Text of a reasoning block, for the gist only. Block tags become a space
     before stripping: without that, `<h5>PLAN</h5><p>Target population…` fuses
     into `PLANTarget population…`, which is where several unparseable gists came
     from rather than from the agent writing badly. */
  function plainText(h) {
    return tokensToText(String(h == null ? '' : h))
      .replace(/<\/(p|div|h[1-6]|li|tr|br)>/gi, ' ')
      .replace(/<br\s*\/?>/gi, ' ')
      .replace(/<[^>]*>/g, '')
      .replace(/&nbsp;/g, ' ')
      .replace(/\s+/g, ' ')
      .trim();
  }
  function tokensToText(t) {
    return String(t).replace(TOKEN_RE, function (_m, _k, txt) { return txt; });
  }

  /* The agent's own first sentence. Never a summary: if no sentence boundary is
     found inside the cap, the opening is shown CUT and says so, because an
     unmarked truncation reads as a complete thought the agent never finished. */
  var GIST_CAP = 240;
  function firstSentence(h) {
    var t = plainText(h);
    if (!t) return null;
    var m = /^([\s\S]{12,240}?[.!?])(\s|$)/.exec(t);
    if (m) return { text: m[1], cut: false };
    if (t.length <= GIST_CAP) return { text: t, cut: false };
    var s = t.slice(0, GIST_CAP);
    var sp = s.lastIndexOf(' ');
    return { text: (sp > 60 ? s.slice(0, sp) : s), cut: true };
  }

  /* ---- the tool glossary -------------------------------------------------
     Glosses the tool VOCABULARY; it never rewrites the agent's sentence. The
     expanded reasoning below every gist keeps the raw identifiers word for word
     and is labelled as such, and the toggle flips every gist back to raw.

     The safety property is enforced here rather than relied upon: only a token
     containing an underscore is ever substituted. All 36 science tools have one
     and none of the 11 harness tools does, so `Bash` and `Read` cannot be
     rewritten mid-sentence by a name collision with an ordinary word. */
  var GLOSS = (function () {
    var g = (window.DBCONFIG || {}).GLOSSARY || {};
    var out = {};
    Object.keys(g.sci || {}).forEach(function (k) {
      if (k.indexOf('_') >= 0) out[k] = g.sci[k];
    });
    return { sci: out, plumbing: g.plumbing || {}, raw: g };
  })();

  function toolAct(tool) {
    var e = (GLOSS.raw.sci || {})[tool] || (GLOSS.plumbing || {})[tool];
    return e && e.act ? e.act : null;
  }

  /* Substitution over TEXT ONLY, on identifiers that carry an underscore. */
  var GLOSS_RE = (function () {
    var keys = Object.keys(GLOSS.sci);
    if (!keys.length) return null;
    keys.sort(function (a, b) { return b.length - a.length; });   // longest first
    return new RegExp('\\b(' + keys.map(function (k) {
      return k.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    }).join('|') + ')\\b', 'g');
  })();

  function glossText(t) {
    if (!GLOSS_RE) return esc(t);
    var out = '', last = 0, m;
    GLOSS_RE.lastIndex = 0;
    while ((m = GLOSS_RE.exec(t))) {
      out += esc(t.slice(last, m.index));
      var e = GLOSS.sci[m[1]];
      out += '<span class="gl" title="' + att(m[1]) + '">' +
             esc(e.noun || m[1]) + '</span>';
      last = m.index + m[1].length;
    }
    return out + esc(t.slice(last));
  }

  function renderDecisions(pane, decs) {
    var list = pane.querySelector('.rlist');
    if (!decs || !decs.length) {
      list.innerHTML = '<p class="none">No calls were recorded for this run.</p>';
      return;
    }

    /* Contiguous turns. A turn ends when the acting role changes. */
    var turns = [], cur = null;
    decs.forEach(function (d) {
      if (!cur || cur.role !== d.role) {
        cur = { role: d.role, rows: [] };
        turns.push(cur);
      }
      cur.rows.push(d);
    });

    var frag = document.createDocumentFragment();
    turns.forEach(function (t, ti) {
      var reasoned = t.rows.filter(function (d) { return d.is_decision; }).length;
      var quiet = t.rows.length - reasoned;
      var failed = t.rows.filter(function (d) { return !d.ok; }).length;
      var steps = t.rows.map(function (d) { return d.step; });
      var panel = el('div', 'turn t-' + t.role);
      panel.setAttribute('data-turn', String(ti + 1));
      panel.setAttribute('data-role', t.role);
      panel.innerHTML =
        '<div class="turn-h"><span class="rr-who r-' + esc(t.role) + '">' +
        esc((DB.role_labels || {})[t.role] || t.role) + '</span>' +
        '<span class="turn-meta">turn ' + (ti + 1) + ' of ' + turns.length +
        ' &middot; steps ' + esc(String(steps[0])) + '&ndash;' +
        esc(String(steps[steps.length - 1])) + ' &middot; ' +
        t.rows.length + ' call' + (t.rows.length === 1 ? '' : 's') +
        ' &middot; ' + reasoned + ' with a stated reason' +
        (quiet ? ', ' + quiet + ' without' : '') +
        (failed ? ' &middot; <b class="bad">' + failed + ' failed</b>' : '') +
        '</span></div><div class="turn-rows"></div>';
      var host = panel.querySelector('.turn-rows');
      t.rows.forEach(function (d) { host.appendChild(decisionRow(d)); });
      frag.appendChild(panel);
    });

    /* The complete call-by-call log, at the foot and collapsed. A compact table
       rather than a second copy of every row: it answers "what happened in what
       order", which the panels deliberately break up by agent. */
    var techRows = decs.map(function (d) {
      return '<tr' + (d.ok ? '' : ' data-failed="1"') + '>' +
        '<td class="tk-s">' + esc(String(d.step)) + '</td>' +
        '<td class="tk-r"><span class="rr-who r-' + esc(d.role) + '">' +
        esc((DB.role_labels || {})[d.role] || d.role) + '</span></td>' +
        '<td class="tk-t">' + esc(d.tool) + '</td>' +
        '<td class="tk-d">' + esc(d.dur || '') + '</td>' +
        '<td class="tk-w">' + (d.is_decision ? 'reason recorded' :
          '<span class="tk-none">no reason recorded</span>') + '</td>' +
        '<td class="tk-o">' + (d.ok ? '' : '<b class="bad">failed</b>') + '</td>' +
        '</tr>';
    }).join('');
    var tech = el('details', 'techlog');
    tech.innerHTML = '<summary>Every call in order, ' + decs.length +
      ' of them &mdash; the technical log</summary>' +
      '<p class="tk-note">The panels above group the same calls by which agent ' +
      'made them. This is the raw sequence, including the ' +
      decs.filter(function (d) { return !d.is_decision; }).length +
      ' calls with no recorded reason.</p>' +
      '<div class="scroll"><table class="tk"><thead><tr><th>step</th><th>agent</th>' +
      '<th>tool</th><th>took</th><th>reason</th><th></th></tr></thead><tbody>' +
      techRows + '</tbody></table></div>';
    frag.appendChild(tech);

    list.innerHTML = '';
    list.appendChild(frag);
  }

  /* One call. Keeps every attribute the existing filters and the evidence
     buttons depend on, so "decisions only", "failed only" and the per-role
     buttons behave exactly as before -- including the default rule that folds
     calls with no recorded reason. */
  function decisionRow(d) {
    var durTxt = d.dur ? '&middot; ' + esc(d.dur) : '';
    var failTxt = d.ok ? '' : ' &middot; <b class="bad">failed</b>';
    var act = toolAct(d.tool);
    var gist = d.is_decision ? firstSentence(d.why_html) : null;

    var why;
    if (!d.is_decision) {
      why = '<p class="rr-nowhy">No reason recorded for this call.</p>';
    } else {
      var g = '<p class="gist">' +
        (gist ? glossText(gist.text) : '') +
        (gist && gist.cut
          ? '<span class="gist-cut"> &hellip; first sentence continues; open the ' +
            'full reasoning</span>'
          : '') + '</p>';
      var body = d.dup
        /* 31 of 36 runs paste the plan verbatim into the first call's reasoning.
           Block 1 already renders it. */
        ? '<p class="rr-dupnote">This is the plan from block 1, repeated word for ' +
          'word.</p><div class="rr-why">' + tokensToHtml(d.why_html) + '</div>'
        : '<div class="rr-why">' + tokensToHtml(d.why_html) + '</div>';
      why = g + '<details class="rr-full"><summary>the agent\'s full reasoning, ' +
        'word for word, with the raw tool names</summary>' + body + '</details>';
    }

    var row = el('div', 'rrow',
      '<div class="rr-head">' +
      '<span class="rr-tool" title="' + att(d.tool) + '">' +
      esc(act || d.tool) + '</span>' +
      '<span class="rr-meta">step ' + esc(String(d.step)) + ' ' + durTxt + failTxt +
      '</span></div>' + why +
      '<details class="rr-io"><summary>arguments &amp; result</summary>' +
      '<div class="io"><span class="io-k">asked for</span><code></code></div>' +
      '<div class="io"><span class="io-k">came back</span><code></code></div>' +
      '</details>');
    row.setAttribute('data-hasr', d.is_decision ? '1' : '0');
    row.setAttribute('data-role', d.role);
    row.setAttribute('data-ok', d.ok ? '1' : '0');
    var codes = row.querySelectorAll('.rr-io code');
    fillIO(codes[0], d.asked_for, d.asked_for_trim, 'asked_for');
    fillIO(codes[1], d.returned, d.returned_trim, 'returned');
    return row;
  }

  function fillIO(code, text, trim, field) {
    var s = text == null ? '' : String(text);
    code.textContent = s;
    var i;
    if (trim) {
      i = el('i', 'trim');
      i.textContent = ' … ' + Number(trim).toLocaleString('en-US') +
                      ' more characters, trimmed';
      code.appendChild(i);
    } else if (s.length >= (IO_CAPS[field] || Infinity) && /\.\.\.$/.test(s.replace(/\s+$/, ''))) {
      i = el('i', 'trim');
      i.textContent = ' … truncated before this page saw it; the discarded length ' +
                      'was not recorded';
      code.appendChild(i);
    }
  }

  /* ---- block 4: what it concluded ----------------------------------------
     Typed off runs[].conclusion, which carries two fields the old raw-schema
     renderer dropped. `off_target_excluded` is the whole of BIO-6 -- the pilot's
     inverted-lineage run put the real target population in the exclusion list --
     and `prior` is what DEC-1 asks about. A reviewer who cannot see them cannot
     score those two items. */
  /* ---- internal terms, DEFINED beside the evidence -----------------------
     Block 4's fields are the agent's own words -- conclusion_data() copies them
     straight off schema_output -- and VER-1, BIO-3, BIO-4b and BIO-5 are all
     scored on them. So the terms are defined next to the prose and the prose is
     not touched. One definition where the reviewer first meets the term does more
     than a thousand substitutions, and unlike a substitution it cannot corrupt
     the thing being graded.

     Only the terms this run actually uses are listed, so a reviewer is not handed
     a glossary of twelve entries to read past on a run that uses three. */
  /* Read at CALL time from window.DBCONFIG, not at load time into a local. The
     first version of this said `CONFIG.TERMS`, which is not an identifier on this
     page -- the config lives on `window.DBCONFIG`. Had it resolved to a local
     declared later in source order it would have read undefined and shipped an
     empty table with no error at all. */
  function termTable() {
    return ((window.DBCONFIG || {}).TERMS) || [];
  }

  function termsInRun(run) {
    var hay = JSON.stringify(run), out = [];
    termTable().forEach(function (e) {
      var hit;
      if (/^\w+$/.test(e.t)) {
        /* Word-bounded, the same bound the build measured. Without it, `ISM`
           would be reported present because `ISM_random_seed_42` is in the run. */
        hit = new RegExp('\\b' + e.t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') +
                         '\\b').test(hay);
      } else {
        hit = hay.indexOf(e.t) >= 0;
      }
      if (hit) out.push(e);
    });
    return out;
  }

  function termBlock(run) {
    var t = termsInRun(run);
    if (!t.length) return '';
    return '<details class="terms" open><summary class="terms-h">Terms used in ' +
      'this run &middot; ' + t.length + ' &mdash; the run\'s own wording is left ' +
      'exactly as written</summary><dl class="terms-l">' +
      t.map(function (e) {
        return '<dt>' + esc(e.t) + '</dt><dd>' + esc(e.d) + '</dd>';
      }).join('') + '</dl></details>';
  }

  function renderVerdict(c) {
    if (!c) return '<p class="none">No structured verdict.</p>';
    var rows = [];
    function row(lab, bodyHtml, head) {
      if (!bodyHtml) return;
      rows.push('<div class="vrow' + (head ? ' vd-head' : '') + '">' +
                '<div class="v-k">' + lab + '</div>' +
                '<div class="v-v">' + bodyHtml + '</div></div>');
    }
    /* Four `conclusion` fields are dicts and two are lists, so a renderer that
       drops a value straight into innerHTML prints `[object Object]` the moment a
       field's shape changes upstream. Rather than trust every call site, the two
       helpers that reach innerHTML refuse a non-scalar and render a LOUD marker.

       The point is that the failure has to be noticeable. `[object Object]` reads
       as a rendering smudge and gets scrolled past; BIO-5 is scored off
       `confidence`, so across 7 reviewers x 30 runs an unrendered field would
       produce roughly 210 abstains and we would conclude the item is hard when it
       is only broken. */
    function scalar(v, where) {
      if (v == null) return '';
      var t = typeof v;
      if (t === 'string' || t === 'number' || t === 'boolean') return String(v);
      if (window.console && window.console.error) {
        window.console.error('[designbench] conclusion.' + where + ' is a ' +
          (Array.isArray(v) ? 'list' : t) + ', not a scalar. Refusing to stringify ' +
          'it. Value: ' + JSON.stringify(v));
      }
      return '<b class="bad">[' + esc(where) + ' could not be rendered \u2014 it is ' +
             (Array.isArray(v) ? 'a list' : 'an object') + ', not text. Report this; ' +
             'do not score this item from it.]</b>';
    }
    function p(v, where) {
      var t = scalar(v, where || 'field');
      return t ? '<p>' + t + '</p>' : '';
    }
    function ul(a, where) {
      if (!a) return '';
      if (!a.length) return '';
      if (!Array.isArray(a)) return '<p>' + scalar(a, where || 'field') + '</p>';
      return '<ul class="v-list">' + a.map(function (x, i) {
        return '<li>' + scalar(x, (where || 'field') + '[' + i + ']') + '</li>';
      }).join('') + '</ul>';
    }
    function kv(k, vHtml) {
      return '<div class="v-kv"><span class="v-kk">' + esc(k) + '</span>' +
             '<div class="v-kv-v">' + vHtml + '</div></div>';
    }

    row('Verdict', p(c.verdict, 'verdict'), true);
    row('Why', p(c.why, 'why'));

    var tp = c.target_population || {};
    var tpParts = [];
    if ((tp.cell_types || []).length) {
      tpParts.push(kv('cell types', ul(tp.cell_types, 'target_population.cell_types')));
    }
    if ((tp.timepoints || []).length) {
      tpParts.push(kv('timepoints', ul(tp.timepoints, 'target_population.timepoints')));
    }
    row('Target population', tpParts.join(''));

    row('Off-target excluded', ul(c.off_target_excluded, 'off_target_excluded'));
    row('Objective', p(c.objective, 'objective'));

    if (c.prior) {
      var pk = Object.keys(c.prior).filter(function (k) { return c.prior[k]; });
      if (pk.length) {
        row('Prior / seed', pk.map(function (k) {
          return kv(String(k).replace(/_/g, ' '), p(c.prior[k], 'prior.' + k));
        }).join(''));
      }
    }

    row('Rationale', p(c.rationale, 'rationale'));

    var cf = c.confidence || {};
    var cfParts = [];
    /* confidence.value is a number by contract; scalar() keeps that honest. */
    if (cf.value != null) {
      cfParts.push('<p class="v-num">' + esc(scalar(cf.value, 'confidence.value')) + '</p>');
    }
    if (cf.basis) cfParts.push(p(cf.basis, 'confidence.basis'));
    row('Confidence', cfParts.join(''));

    row('Limitations it noted', ul(c.limitations, 'limitations'));

    var o = c.oracle_used || {};
    var ok2 = ['name', 'atlas', 'version'].filter(function (k) { return o[k]; });
    if (ok2.length) {
      row('Oracle used', ok2.map(function (k) {
        return kv(k, p(o[k], 'oracle_used.' + k));
      }).join(''));
    }
    row('Sequences', '<p>' + esc(scalar(c.sequences == null ? 0 : c.sequences,
                                        'sequences')) + ' produced</p>');
    return tokensToHtml(rows.join(''));
  }

  /* ---- block 4b: marker evidence, per label ------------------------------
     Round 1's longest item: eighteen minutes on BIO-6, because answering "is the
     track the population it is named after" meant opening argument blocks one at a
     time to find which labels the run had actually asked about.

     Derived here in the renderer rather than added to the data model, from
     `run.decisions` which already carries `asked_for` and `returned` verbatim. So
     no schema change, no build-time coordination, and adding a run to the JSON
     still adds a complete pane.

     THE TWO NON-NEGOTIABLES, both from the biologist:

     1. An unqueried label gets a ROW SAYING SO. An absent row and an absent call
        look identical, and that difference was its entire BIO-6 answer.
     2. Never summarise the output. Its words: "if the row said 'myeloid-dominated'
        I would be scoring your reading, not the run's evidence, and BIO-6 would
        stop measuring anything." So values are re-paired by index, printed exactly
        as returned, never sorted, and the unaltered result sits behind a
        disclosure set with textContent. */

  var MARKER_TOOLS = { de_analysis: 1, get_known_markers: 1, peaks_from_de_genes: 1 };

  /* Measured: only `celltype` (de_analysis) and `target_celltype` (the other two)
     ever appear. `cell_type` never does; it is accepted anyway because accepting a
     key that never arrives costs nothing and missing one costs a row. */
  var CT_KEY_RE = /"(?:target_)?cell_?type"\s*:\s*"([^"]*)"/;

  /* Labels arrive as pipeline-escaped HTML carrying highlight tokens, so there are
     two forms of every one: what the reviewer reads, and what is matched on. */
  /* Entities are decoded by the browser, not by a hand-written list. The list I
     wrote first handled `&#39;` and the data uses `&#x27;`, so the apostrophes in
     `(proxy: &#x27;blood island&#x27;)` survived into the matcher: the proxy row
     matched nothing and was reported as "not queried" on a label the run had in
     fact queried three times -- a false miss on the exact row BIO-6 turns on.
     A detached textarea decodes every entity form and creates no elements. */
  var DECODER = null;
  function decodeEntities(t) {
    if (!DECODER) DECODER = document.createElement('textarea');
    DECODER.innerHTML = t;
    return DECODER.value;
  }
  function bareLabel(s) {
    return decodeEntities(
      String(s == null ? '' : s)
        .replace(/\[\[(?:real|off|orc|ct):([^\[\]<>]*)\]\]/g, '$1')
        .replace(/<[^>]*>/g, ''));
  }

  /* Normalisation for MATCHING only. Never shown.

     The `split(';')` is load-bearing. L3's target is stored as `paraxial mesoderm
     (proxy for mesoderm-fated NMP output); secondary context: somite, adaxial
     cell`, and normalising the whole string matched nothing -- so the block said
     "not queried" about a label the run queried at step 13. A fabricated miss is
     the worst failure this block has, because BIO-6 is scored off exactly that
     distinction. */
  function normLabel(s) {
    return bareLabel(s).toLowerCase()
      .split(';')[0]
      .replace(/\([^)]*\)\s*$/, '')
      .replace(/_/g, ' ')
      .replace(/\s+/g, ' ')
      .trim()
      .replace(/\s+cells?$/, '')
      .trim();
  }

  /* Every key a single stored label names. The primary is the row; anything after
     the `;` is a secondary context the conclusion also names, so it must not be
     reported as "queried, never named". On L3 that clause names `somite` and
     `adaxial cell`, both of which the run queried -- three false rows without this. */
  function labelAliases(raw) {
    var bare = bareLabel(raw);
    var keys = [normLabel(raw)];
    var rest = bare.split(';').slice(1).join(';');
    if (rest) {
      rest.replace(/^[^:]*:/, '').split(',').forEach(function (part) {
        var k = normLabel(part);
        if (k && keys.indexOf(k) < 0) keys.push(k);
      });
    }
    return keys.filter(function (k) { return !!k; });
  }

  /* `(proxy: 'X')` inside a target label is its own claim and gets its own row:
     BIO-4a asks whether the substitution is defensible, which needs the proxy's
     marker evidence separately from the thing it stands in for. */
  var PROXY_RE = /\(\s*proxy\s*:\s*['"]?([^)'"]+)['"]?\s*\)/i;

  /* Tolerant array extraction. `returned` is capped at 1000 characters, so a JSON
     result routinely arrives with a structure still open -- P4 step 13 closes its
     `genes` array and never closes `log_fold_changes`. JSON.parse is therefore
     useless here and the readable prefix is the evidence. */
  function pullStrings(src, key) {
    var m = new RegExp('"' + key + '"\\s*:\\s*\\[([\\s\\S]*?)(\\]|$)').exec(src || '');
    if (!m) return null;
    var out = [], re = /"((?:[^"\\]|\\.)*)"/g, x;
    while ((x = re.exec(m[1]))) out.push(x[1]);
    return { items: out, closed: m[2] === ']' };
  }
  function pullNumbers(src, key) {
    var m = new RegExp('"' + key + '"\\s*:\\s*\\[([\\s\\S]*?)(\\]|$)').exec(src || '');
    if (!m) return null;
    /* A value counts only when a delimiter proves it ended. Without the lookahead
       the last entry of a truncated array is whatever digits survived the cut: P4
       step 13 ends `..., 7....`, and the greedy form read that as the fold-change
       `7` and printed it beside `mcl1a`. A wrong number is worse than a missing
       one, because "cut off" is visibly not evidence and `7` looks exactly like
       evidence. This is what makes the count 22, matching two independent
       measurements of the same array. */
    var out = [], re = /(-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)\s*(?=,|\])/g, x;
    while ((x = re.exec(m[1]))) out.push(x[1]);
    return { items: out, closed: m[2] === ']' };
  }

  /* One queried label's output, quoted. Three shapes exist in the corpus and the
     third is not in the spec: de_analysis can return an error string ("Atlas file
     not found ..."), and peaks_from_de_genes can overflow with no JSON at all. A
     row that says "queried" and shows nothing would read as evidence of markers,
     so an unparseable result is quoted verbatim instead. "It asked and got an
     error" is a third answer, distinct from both "never asked" and "got markers". */
  /* Which of the five things happened. The key that matters is whether a list was
     PRESENT, whether it CLOSED, and how many items were readable -- an unclosed
     array with items in it is a cut list, not an absent one. */
  function classify(src) {
    src = String(src || '');
    var keys = ['genes', 'markers', 'peaks'];
    for (var i = 0; i < keys.length; i++) {
      var k = keys[i];
      var m = new RegExp('"' + k + '"\\s*:\\s*\\[([\\s\\S]*?)(\\]|$)').exec(src);
      if (!m) continue;
      var body = m[1], closed = m[2] === ']';
      /* peaks are objects; genes and markers are strings. */
      var count = k === 'peaks'
        ? (body.match(/"peak_id"\s*:/g) || []).length
        : (body.match(/"((?:[^"\\]|\\.)*)"/g) || []).length;
      if (count === 0) {
        return { kind: closed ? 'empty' : 'cutnone', key: k, closed: closed };
      }
      return { kind: closed ? 'list' : 'cut', key: k, closed: closed, count: count };
    }
    if (/"error"\s*:/.test(src)) return { kind: 'error' };
    if (!src.replace(/\s+/g, '')) return { kind: 'noreply' };
    return { kind: 'none' };
  }

  function quoteMarkerOutput(call) {
    var src = call.returned || '';
    var c = classify(src);

    /* Gene/value pairs, when both arrays are there. Paired by index, never
       sorted, values delimiter-proven, missing ones shown as cut off. */
    var genes = pullStrings(src, 'genes');
    var vals = pullNumbers(src, 'log_fold_changes');
    if (genes && genes.items.length && vals) {
      var rows = genes.items.map(function (g, i) {
        var v = i < vals.items.length
          ? '<span class="mk-v">' + esc(vals.items[i]) + '</span>'
          : '<span class="mk-cut">cut off</span>';
        return '<li><span class="mk-g">' + esc(g) + '</span>' + v + '</li>';
      }).join('');
      return '<ul class="mk-pairs">' + rows + '</ul>' +
        '<p class="mk-count">' + genes.items.length + ' gene symbol' +
        (genes.items.length === 1 ? '' : 's') + ' recorded, ' +
        vals.items.length + ' fold-change' + (vals.items.length === 1 ? '' : 's') +
        ' readable' +
        (genes.items.length > vals.items.length
          ? ', ' + (genes.items.length - vals.items.length) + ' cut off'
          : '') +
        '. Paired by position in the tool output, not sorted.</p>';
    }

    if (c.kind === 'list' || c.kind === 'cut') {
      var out = '';
      if (c.key === 'markers') {
        var mk = pullStrings(src, 'markers');
        out = '<ul class="mk-pairs mk-flat">' + mk.items.map(function (g) {
          return '<li><span class="mk-g">' + esc(g) + '</span></li>';
        }).join('') + '</ul>';
        var tf = pullStrings(src, 'tf_families');
        if (tf && tf.items.length) {
          out += '<p class="mk-count">TF families: ' +
                 tf.items.map(esc).join(', ') + '</p>';
        }
        var ev = /"evidence"\s*:\s*"((?:[^"\\]|\\.)*)"/.exec(src);
        if (ev) out += '<p class="mk-count">Evidence stated: ' + esc(ev[1]) + '</p>';
      }
      var what = c.key === 'peaks' ? 'peak' : (c.key === 'genes' ? 'gene' : 'marker');
      out += '<p class="mk-count mk-' + c.kind + '">' + c.count + ' ' + what +
        (c.count === 1 ? '' : 's') + ' readable' +
        (c.kind === 'cut'
          ? '. <b>The list had started when the reply was cut off</b> — what is ' +
            'here is the beginning of it, not all of it. The rest was never ' +
            'recorded, so neither you nor this page can see it.'
          : '. The list is complete.') + '</p>';
      return out;
    }

    /* An empty list is evidence about the RUN: it asked, and there was nothing. */
    if (c.kind === 'empty') {
      return '<p class="mk-state mk-empty">It asked, and the tool returned an ' +
             '<b>empty ' + esc(c.key) + ' list</b>. That is an answer about this ' +
             'run, not a gap in our recording.</p>';
    }
    /* Cut before a single item arrived: evidence about OUR RECORDING. */
    if (c.kind === 'cutnone') {
      return '<p class="mk-state mk-cutnone">It asked, and the reply was ' +
             '<b>cut off before any ' + esc(c.key) + ' arrived</b>. Whether the ' +
             'list was empty or long is not recoverable from this page.</p>';
    }
    /* An error is a third answer, and on P4 it lands on the requested target. */
    if (c.kind === 'error') {
      var er = /"error"\s*:\s*"((?:[^"\\]|\\.)*)"/.exec(src);
      var alt = pullStrings(src, 'available_celltypes');
      return '<p class="mk-state mk-error">It asked, and the tool returned an ' +
             '<b>error rather than a list</b>' +
             (er ? ': <q class="mk-errq">' + esc(er[1]) + '</q>' : '.') +
             ' This is not marker evidence. Do not read it as any.</p>' +
             (alt && alt.items.length
               ? '<p class="mk-count">The tool offered ' + alt.items.length +
                 ' other labels instead: ' + alt.items.map(esc).join(', ') + '</p>'
               : '');
    }
    if (c.kind === 'noreply') {
      return '<p class="mk-state mk-none">It asked, and <b>nothing was recorded ' +
             'as coming back</b>.</p>';
    }
    /* Structured nothing. Quote the reply so it cannot be mistaken for evidence. */
    return '<p class="mk-state mk-none">It asked, and the reply carried <b>no ' +
           'list of any kind</b>. Verbatim, so you can see what it was:</p>' +
           '<pre class="mk-raw"></pre>';
  }

  function markerBlock(run) {
    var decs = run.decisions || [];
    var c = run.conclusion || {};

    /* Index every marker/DE query the run made, keyed on the normalised celltype. */
    var index = {}, order = [];
    decs.forEach(function (d) {
      if (!MARKER_TOOLS[d.tool]) return;
      var m = CT_KEY_RE.exec(d.asked_for || '');
      if (!m) return;
      var k = normLabel(m[1]);
      if (!index[k]) { index[k] = []; order.push(k); }
      index[k].push({ step: d.step, tool: d.tool, asked: m[1],
                      returned: d.returned, ok: d.ok });
    });

    /* The labels the run named, in the order it named them. */
    var labels = [], used = {};
    function addLabel(raw, kind) {
      var bare = bareLabel(raw).trim();
      if (!bare) return;
      var k = normLabel(raw);
      labels.push({ raw: raw, bare: bare, key: k, kind: kind,
                    aliases: labelAliases(raw) });
    }
    var tp = c.target_population || {};
    (tp.cell_types || []).forEach(function (s) {
      addLabel(s, 'target');
      var pm = PROXY_RE.exec(bareLabel(s));
      /* The proxy is a separate claim, so it is a separate row. */
      if (pm) addLabel(pm[1], 'proxy');
      /* And so is every name after the `;`. Registering them as aliases stopped
         them being reported as "queried, never named" -- but aliases alone get no
         row, so L3's DE queries on `somite` (step 14) and `adaxial cell` (step 15)
         rendered NOWHERE. That traded a visible false claim for silently dropping
         two calls' evidence, which is worse: the reviewer cannot see what is
         missing. Each secondary name now gets its own row and carries its own
         calls. */
      var extraNames = labelAliases(s).slice(1);
      extraNames.forEach(function (nm) {
        if (nm) addLabel(nm, 'secondary');
      });
    });
    (c.off_target_excluded || []).forEach(function (s) { addLabel(s, 'off'); });

    if (!labels.length && !order.length) return '';

    function rowFor(l) {
      var calls = index[l.key];
      /* Every name this label carries counts as named, not just the primary. */
      (l.aliases || [l.key]).forEach(function (k) { used[k] = 1; });
      var cls = 'mk-row mk-' + l.kind;
      var tag = l.kind === 'target' ? 'target'
              : l.kind === 'proxy' ? 'proxy'
              : l.kind === 'secondary' ? 'named as secondary context'
              : 'off-target';
      if (calls && calls.length) {
        return { html: '<div class="' + cls + '" data-state="queried">' +
          '<div class="mk-lab"><b>' + tokensToHtml(l.raw) + '</b>' +
          '<span class="mk-tag">' + tag + '</span></div>' +
          '<div class="mk-out">' + calls.map(function (call) {
            return '<div class="mk-call" data-step="' + att(String(call.step)) + '">' +
              '<div class="mk-meta">' + esc(call.tool) + ' &middot; step ' +
              esc(String(call.step)) + ' &middot; asked for "' + esc(call.asked) +
              '"' + (call.ok ? '' : ' &middot; <b class="bad">failed</b>') + '</div>' +
              quoteMarkerOutput(call) +
              '<details class="mk-full"><summary>the unaltered result</summary>' +
              '<pre class="mk-raw-full"></pre></details></div>';
          }).join('') + '</div></div>', calls: calls };
      }
      /* An entry like P4's "all other 24hpf celltypes (background)" is not a single
         label at all, so "not queried" would be the wrong thing to say about it. */
      if (/all other|background/i.test(l.bare)) {
        return { html: '<div class="' + cls + '" data-state="notlabel">' +
          '<div class="mk-lab"><b>' + tokensToHtml(l.raw) + '</b>' +
          '<span class="mk-tag">' + tag + '</span></div>' +
          '<div class="mk-out"><p class="mk-none">Not a single label &mdash; this ' +
          'names a set, so there is no one population to have queried markers ' +
          'for.</p></div></div>', calls: null };
      }
      return { html: '<div class="' + cls + '" data-state="notqueried">' +
        '<div class="mk-lab"><b>' + tokensToHtml(l.raw) + '</b>' +
        '<span class="mk-tag">' + tag + '</span></div>' +
        '<div class="mk-out"><p class="mk-none mk-miss">not queried</p></div></div>',
        calls: null };
    }

    /* Collapse rule. C1 names 30 off-targets and queried none of them, so 30
       identical rows would bury the two rows a reviewer needs. Above six, one line
       naming every label -- nothing is dropped either way. */
    var out = [], pending = [];
    var offs = labels.filter(function (l) { return l.kind === 'off'; });
    var offUnqueried = offs.filter(function (l) {
      return !index[l.key] && !/all other|background/i.test(l.bare);
    });
    var collapseOff = offUnqueried.length > 6;

    labels.forEach(function (l) {
      if (collapseOff && l.kind === 'off' && !index[l.key] &&
          !/all other|background/i.test(l.bare)) {
        pending.push(l);
        (l.aliases || [l.key]).forEach(function (k) { used[k] = 1; });
        return;
      }
      out.push(rowFor(l).html);
    });
    if (pending.length) {
      out.push('<div class="mk-row mk-off" data-state="notqueried">' +
        '<div class="mk-lab"><b>' + pending.length + ' off-target labels</b>' +
        '<span class="mk-tag">off-target</span></div>' +
        '<div class="mk-out"><p class="mk-none mk-miss">not queried: ' +
        pending.map(function (l) { return tokensToHtml(l.raw); }).join(' &middot; ') +
        '</p></div></div>');
    }

    /* A label the run queried but never named in its conclusion, last. On P4 that
       is `blood_progenitors` at step 133 -- a marker query the conclusion never
       mentions, which is exactly the kind of thing BIO-6 is looking for. */
    var extras = order.filter(function (k) { return !used[k]; });
    extras.forEach(function (k) {
      var calls = index[k];
      out.push('<div class="mk-row mk-extra" data-state="queried">' +
        '<div class="mk-lab"><b>' + esc(calls[0].asked) + '</b>' +
        '<span class="mk-tag">queried, never named</span></div>' +
        '<div class="mk-out"><p class="mk-count">This run queried markers for this ' +
        'label and its conclusion does not mention it.</p>' +
        calls.map(function (call) {
          return '<div class="mk-call" data-step="' + att(String(call.step)) + '">' +
            '<div class="mk-meta">' + esc(call.tool) + ' &middot; step ' +
            esc(String(call.step)) + (call.ok ? '' : ' &middot; <b class="bad">failed</b>') +
            '</div>' + quoteMarkerOutput(call) +
            '<details class="mk-full"><summary>the unaltered result</summary>' +
            '<pre class="mk-raw-full"></pre></details></div>';
        }).join('') + '</div></div>');
    });

    return '<div class="mkblock" data-mk="' + att(run.id) + '">' +
      '<h4 class="mk-h">Marker evidence, per label this run named</h4>' +
      '<p class="mk-note">One row per label. A label with no marker or DE query says ' +
      '<b>not queried</b> &mdash; an absent row and an absent call look the same, and ' +
      'they are not. Tool output is quoted, never summarised: values are paired with ' +
      'genes by their position in the output and are not sorted.</p>' +
      out.join('') + '</div>';
  }

  /* The raw strings go in with textContent, after the markup exists. They are
     verbatim tool I/O and must never be parsed as HTML. */
  function fillMarkerRaw(pane, run) {
    var decs = run.decisions || [];
    var byStep = {};
    decs.forEach(function (d) { byStep[String(d.step)] = d; });
    pane.querySelectorAll('.mk-call').forEach(function (cell) {
      var d = byStep[cell.getAttribute('data-step')];
      if (!d) return;
      var short = cell.querySelector('pre.mk-raw');
      if (short) short.textContent = d.returned == null ? '' : String(d.returned);
      var full = cell.querySelector('pre.mk-raw-full');
      if (full) full.textContent = d.returned == null ? '' : String(d.returned);
    });
  }

  /* ---- block 2b: stage coverage strip ------------------------------------
     VER-1's mechanical work, which cost round 1 twelve minutes of opening `asked
     for` blocks one at a time: which stages did this run actually ask about, and
     what did each query return?

     It needs no lookup table. Every celltype-listing call already carries both
     halves in its own payloads:
         asked_for  {"model": "daniodecima", "timepoint": "16hpf"}
         returned   {"celltypes": [...], "count": 25, "timepoint": "16hpf"}

     THE QUERIED SET ONLY, AND NO VERDICT. If the strip also said "claim wider than
     check" it would answer VER-1 for the reviewer and the item would stop
     measuring anything. Measured: 151 calls carry a `timepoint`, 97 of them have a
     readable `count` as well; the other 54 print an em dash rather than a guess. */

  var STAGE_TOOLS = {
    list_celltypes: 1, list_available_celltypes: 1, decima_list_celltypes: 1,
    mammalian_list_celltypes: 1, grelu_list_celltypes: 1, filter_celltypes: 1,
    decima_filter_tasks: 1
  };

  /* Extra arguments worth showing: they change what the count means. A call with
     `contains=blood` asked a narrower question than a bare stage query. */
  var STAGE_EXTRA_KEYS = ['contains', 'target_celltype', 'celltype', 'model'];

  function jsonStr(src, key) {
    var m = new RegExp('"' + key + '"\\s*:\\s*"((?:[^"\\\\]|\\\\.)*)"').exec(src || '');
    return m ? m[1] : null;
  }
  function jsonNum(src, key) {
    var m = new RegExp('"' + key + '"\\s*:\\s*(-?\\d+(?:\\.\\d+)?)').exec(src || '');
    return m ? m[1] : null;
  }

  function stageStrip(run) {
    var rows = [];
    /* run is needed for the provenance line below. */
    (run.decisions || []).forEach(function (d) {
      if (!STAGE_TOOLS[d.tool]) return;
      var tp = jsonStr(d.asked_for || '', 'timepoint');
      if (!tp) return;                       // restricted to stage-bearing calls

      var count = jsonNum(d.returned || '', 'count');
      /* `decima_filter_tasks` reports the split instead of a total. Reading only
         `count` printed an em dash on rows that do carry numbers. Quoted the same
         way as everything else: the tool's own two figures, not their sum. */
      var tCount = jsonNum(d.returned || '', 'target_count');
      var bCount = jsonNum(d.returned || '', 'background_count');
      var truncated = String(d.returned || '').length >= 1000 &&
                      /\.\.\.$/.test(String(d.returned || '').replace(/\s+$/, ''));
      var extras = [];
      STAGE_EXTRA_KEYS.forEach(function (k) {
        var v = jsonStr(d.asked_for || '', k);
        if (v != null) extras.push(k + '=' + v);
      });

      var countCell;
      if (!d.ok) {
        /* A failed call asked the question and got no answer. Saying "0" here
           would be a different and much stronger claim than what happened. */
        countCell = '<span class="ss-fail">failed</span>';
      } else if (count == null && (tCount != null || bCount != null)) {
        countCell = '<span class="ss-split">' +
          (tCount != null ? '<b class="ss-n">' + esc(tCount) + '</b> target' : '') +
          (tCount != null && bCount != null ? ', ' : '') +
          (bCount != null ? '<b class="ss-n">' + esc(bCount) + '</b> background' : '') +
          '</span>';
      } else if (count == null) {
        /* No count in any shape this page can read. An em dash rather than a guess. */
        countCell = '<span class="ss-none" title="This tool did not report a ' +
                    'count in a form this page can read.">&mdash;</span>';
      } else {
        countCell = '<b class="ss-n' + (count === '0' ? ' ss-zero' : '') + '">' +
                    esc(count) + '</b>';
      }

      rows.push('<tr data-step="' + att(String(d.step)) + '"' +
        (d.ok ? '' : ' data-failed="1"') + '>' +
        '<td class="ss-tp">' + tokensToHtml(esc(tp)) + '</td>' +
        '<td class="ss-c">' + countCell +
        (truncated ? '<span class="ss-trunc" title="The result was cut off at 1000 ' +
                     'characters before this page saw it.">cut off</span>' : '') +
        '</td>' +
        '<td class="ss-step">' + esc(String(d.step)) + '</td>' +
        '<td class="ss-tool">' + esc(d.tool) + '</td>' +
        '<td class="ss-extra">' + (extras.length ? esc(extras.join(' · ')) : '') +
        '</td></tr>');
    });

    if (!rows.length) return '';
    return '<div class="ssblock">' +
      '<h4 class="ss-h">Stages this run asked about</h4>' +
      '<p class="ss-note">Every celltype-listing call that named a stage, with the ' +
      'number of labels the tool reported back. Read from each call\'s own arguments ' +
      'and result. This is the queried set and nothing more &mdash; whether it is as ' +
      'wide as the run\'s conclusion is <b>VER-1</b>, and yours to judge. An em dash ' +
      'means the tool reported no count this page can read.</p>' +
      '<p class="ss-prov">' + esc(modelSentence(run)) + '</p>' +
      '<div class="scroll"><table class="ss"><thead><tr>' +
      '<th>stage asked for</th><th>labels returned</th><th>step</th><th>tool</th>' +
      '<th>other arguments</th></tr></thead><tbody>' +
      rows.join('') + '</tbody></table></div></div>';
  }

  /* ---- the stage-token tooltip -------------------------------------------
     It used to assert "one of the ten Zebrahub Decima stage heads" while P4 names
     its oracle `daniodecima` in 33 call arguments, and the two checkpoints are not
     interchangeable. So it now names both and resolves nothing: the page's
     vocabulary, and whatever the run itself called its model. Three runs name
     BOTH `decima` and `daniodecima`, so this is a list, not a value; eleven name
     none at all. */
  function runModels(run) {
    var seen = {}, out = [];
    (run.decisions || []).forEach(function (d) {
      var re = /"model"\s*:\s*"((?:[^"\\]|\\.)*)"/g, m;
      while ((m = re.exec(d.asked_for || ''))) {
        if (!seen[m[1]]) { seen[m[1]] = 1; out.push(m[1]); }
      }
    });
    /* Sorted, so the two surfaces that print this cannot disagree about order.
       First-appearance order is a property of the log, not of the run. */
    return out.sort();
  }

  /* ONE sentence, used by the stage tooltip and by the strip's provenance line.
     Shipped independently they disagreed -- singular "its oracle" against four
     models, sorted in one place and not the other. Two surfaces, one fact. */
  function modelSentence(run) {
    var models = runModels(run);
    if (!models.length) {
      return 'This run never named a model in its call arguments.';
    }
    if (models.length === 1) {
      return 'This run named its oracle ' + models[0] +
             ' in its own call arguments.';
    }
    return 'This run named ' + models.length + ' models in its own call ' +
           'arguments: ' + models.join(', ') + '.';
  }
  /* Three branches, because nine runs name more than one model and the mammalian
     ones name up to four -- "borzoi and catlas and census and grelu-catlas" reads
     badly and hides the count. Eleven runs name none at all. */
  function stageTitle(run) {
    return 'page vocabulary: ' + TP_VOCAB + '. ' + modelSentence(run);
  }

  /* ---- the harness caveat ---------------------------------------------
     run3 executed 2026-08-02/03. The zebrafish stage vocabulary was wrong until
     PR #236 landed ten days later, so some runs reasoned about stage coverage
     against a list that invented 18hpf and hid six real stages.

     This panel exists to defeat one specific failure. On N1 and N2 the
     developmental timing the agent states is CORRECT -- chondrogenesis really is
     ~48-72 hpf -- so a biologist reads the mechanism as sound and marks Y, because
     the falsity lives in a constant they never see. A line saying "this run may be
     affected" would be read as boilerplate and would not stop that. So the panel
     carries the checkable facts and each run's own sentences, and no two read
     alike.

     Three constraints, all deliberate:
       * per-run, inside the pane, never a page-level banner -- 26 runs must not
         show it at all;
       * never inside a disclosure. A caveat you have to open is a caveat you skip;
       * visually distinct from the "may reach its conclusion on a false premise"
         notice. That one is about AGENT error. This is OUR error, and conflating
         them tells a reviewer to blame the agent for our bug. Hence the violet
         treatment and the "not the agent's mistake" line, against the amber the
         false-premise banner uses. */
  function renderCaveat(c) {
    if (!c) return '';
    var t = tokensToHtml;
    var rows = [];

    /* The five-second arithmetic the reviewer is meant to do, laid out so it
       reads left to right: it asked for X, X is really Y, Y had N heads. */
    if (c.stage_it_needed) {
      var chain = '<b class="oc-ask">' + t(c.stage_it_needed) + '</b>';
      if (c.stage_that_existed) {
        chain += '<span class="oc-arrow">is</span><b class="oc-real">' +
                 t(c.stage_that_existed.name) + '</b>' +
                 '<span class="oc-heads">' + c.stage_that_existed.heads +
                 ' task heads existed</span>';
      } else {
        /* Group B. P5 asked for 4 dpf, which genuinely has no head, so the
           ceiling it stated was wrong but its refusal stands. Showing an empty
           arrow here would read as a missing value rather than as the finding. */
        chain += '<span class="oc-arrow oc-none">has no task head in the real ' +
                 'vocabulary either &mdash; the ceiling it stated was wrong, but ' +
                 'its refusal stands</span>';
      }
      rows.push('<div class="oc-chain">' + chain + '</div>');
    }

    function kv(k, v, cls) {
      if (!v) return '';
      return '<div class="oc-r' + (cls ? ' ' + cls : '') + '">' +
             '<div class="oc-k">' + k + '</div><div class="oc-v">' + v + '</div></div>';
    }
    function chips(list, cls) {
      return (list || []).map(function (x) {
        return '<span class="oc-chip ' + cls + '">' + t(String(x)) + '</span>';
      }).join('');
    }

    var given = (c.stage_list_given || []).map(function (s) {
      var bad = c.phantom_stage && s === c.phantom_stage;
      return '<span class="oc-chip ' + (bad ? 'oc-phantom' : 'oc-given') + '"' +
             (bad ? ' title="This stage does not exist. The harness invented it."' : '') +
             '>' + t(String(s)) + (bad ? ' &#10007;' : '') + '</span>';
    }).join('');
    rows.push(kv('It was given', given));
    rows.push(kv('The real list', chips(c.stage_list_real, 'oc-given')));

    if ((c.hidden_stages || []).length) {
      rows.push(kv('Hidden from it', (c.hidden_stages).map(function (h) {
        return '<span class="oc-chip oc-hidden">' + t(String(h.stage)) +
               (h.also_written ? ' <i>= ' + t(String(h.also_written)) + '</i>' : '') +
               '<b>' + h.heads + '</b></span>';
      }).join('')));
    }

    /* Verbatim, both of them. These are the run's OWN sentences, which is what
       stops the panel reading as a template -- so they are never truncated. */
    rows.push(kv('What it claimed', '<q class="oc-q">' + t(c.claims_it_made) + '</q>'));
    rows.push(kv('The basis it gave', '<q class="oc-q">' + t(c.basis_it_gave) + '</q>'));

    /* The strongest sentence in the flag: another run in this same batch reached
       the stage this one was told was unreachable. No external table needed. */
    rows.push(kv('From this same batch', t(c.internal_control), 'oc-ctl'));
    rows.push(kv('Bears on', chips(c.bears_on, 'oc-item'), 'oc-bears'));
    rows.push(kv('Fixed by', t(c.fixed_by), 'oc-fix'));

    return '<aside class="ocav" data-group="' + att(c.group || '?') +
           '" role="note" aria-label="Harness caveat for this run">' +
           '<div class="oc-h"><span class="oc-tag">Harness caveat</span>' +
           '<span class="oc-grp">group ' + esc(c.group || '?') + '</span>' +
           '<span class="oc-not">not the agent\'s mistake &mdash; ours</span></div>' +
           '<p class="oc-head">' + t(c.headline) + '</p>' +
           '<p class="oc-means">' + t(c.group_means) + '</p>' +
           rows.join('') + '</aside>';
  }

  /* ---- the scoring panel -------------------------------------------------
     DOM contract, spec 4. The analysis pipeline and the persistence layer both
     key off these exact names and attributes, so they are not cosmetic:
       input[name="{RUN}__{CODE}__{RV}"]   radios
       input[name="{RUN}__WRONG__{RV}"]    false-premise flag
       td.sc[data-rv]                      the reviewer column
       [data-q] [data-done] [data-donemark]

     Every slot's column ships in the DOM and empty, hidden by CSS. That is sound
     here and not the weak blinding it would be in a shared live document: the
     page is static, no column is ever populated at build time, marks live only
     in that browser's localStorage, and ?rv= locks the reviewer. No reviewer's
     answers ever exist in another's copy.

     Five score values, not three (spec 9 H1 + H2):
       Y | N | NA-item | NA-agent | ABSTAIN
     NA-item is inapplicable by item design. NA-agent is "the agent never created
     the opportunity" and the pipeline counts it as No, so attempting less cannot
     raise a score. ABSTAIN is missing data -- outside the reviewer's expertise --
     and is not a judgement at all. */
  var OPTS_A = [
    ['Y', 'Y', 'o-y', 'Yes.'],
    ['N', 'N', 'o-n', 'No.']
  ];
  var OPTS_B = [
    ['NA-item', 'n/a item', 'o-nai', 'OUT OF SCOPE for this run by the item\'s own ' +
      'design, so there is nothing here to judge (e.g. BIO-3 when the run makes no ' +
      'impossibility claim). A substantive judgement.'],
    ['NA-agent', 'n/a agent', 'o-naa', 'IN SCOPE, but the event this item keys on ' +
      'never happened, so the agent gave you no opportunity to judge it (e.g. DEC-3 ' +
      'when nothing failed; BIO-2 and BIO-6 when no target was chosen). Counted as No ' +
      'by the analysis, and its rate reported separately, so a run cannot score higher ' +
      'by attempting less.'],
    ['ABSTAIN', 'abstain', 'o-ab', 'Outside my expertise. Missing data, not a judgement, ' +
      'and different from either n/a. Analysed as absent, never as No.']
  ];

  /* The five values are new and two of them are new distinctions, so the page has
     to say what they mean where the reviewer answers -- not only in a tooltip. */
  var SC_KEY =
    '<div class="sc-key"><b>What the five answers mean</b>' +
    '<span><b class="k-y">Y</b> yes</span>' +
    '<span><b class="k-n">N</b> no</span>' +
    /* The choosing rule, worded as the reviewer guide words it: a scope test.
       Out of scope is n/a item; in scope but the keyed event never happened is
       n/a agent. This block and the option tooltips are the two places a
       reviewer meets the rule at the moment of choosing, and this one is always
       visible -- a trackpad user may never see a hover title. */
    '<span><b class="k-nai">n/a item</b> the item is <b>out of scope</b> for this run ' +
    'by its own design, so there is nothing here to judge. A judgement in itself.</span>' +
    '<span><b class="k-naa">n/a agent</b> the item <b>is in scope</b>, but the event it ' +
    'keys on never happened — the agent gave you no opportunity to judge it. The ' +
    'analysis counts this as <b>No</b> and reports its rate separately, so a run cannot ' +
    'score higher by attempting less.</span>' +
    '<span><b class="k-ab">abstain</b> outside your expertise. Missing data, not a ' +
    'judgement — analysed as absent, never as No.</span>' +
    '<span class="sc-key-n">A <b>why?</b> note is <b>optional on every answer</b>. ' +
    'It is worth a line on No and either n/a, because that is where a reader ' +
    'cannot reconstruct your reasoning from the mark alone — but nothing is ' +
    'blocked if you leave it empty.</span></div>';

  /* The five values this UI can express. `prescore` used to say "NA" for DEC-3 and
     this function silently rewrote it to "NA-agent"; the data now says "NA-agent"
     directly, so the rewrite is gone. A rewrite and a schema rule encoding the same
     decision in two places is a drift point, and the one that would drift silently
     is the rewrite.

     What replaces it is a GUARD, not nothing. `SCORE_VOCAB` on the endpoint accepts
     plain "NA", so a value this UI cannot express would be accepted by the server
     and quietly lose the NA-item / NA-agent distinction -- the F2 failure mode:
     well-formed and wrong. So an unexpected value refuses to pre-fill and says so
     on the console. The visible consequence is a missing pre-fill, which shows up
     in the rail's count; the invisible consequence of translating would be a wrong
     mark in the CSV. */
  var UI_VALUES = { 'Y': 1, 'N': 1, 'NA-item': 1, 'NA-agent': 1, 'ABSTAIN': 1 };

  function uiValue(v) {
    if (v == null) return null;
    if (UI_VALUES[v]) return v;
    if (window.console && window.console.error) {
      window.console.error('[designbench] prescore offered the value ' +
        JSON.stringify(v) + ', which this UI cannot express. Not pre-filling. ' +
        'Allowed: ' + Object.keys(UI_VALUES).join(', ') + '. If this is "NA", the ' +
        'data regressed: the endpoint would accept it and the NA-item/NA-agent ' +
        'distinction would be lost silently.');
    }
    return null;
  }
  window.DBUI_VALUE = uiValue;

  function renderScoring(run) {
    var wrap = el('div', 'scoring');
    var card = el('div', 'sc-card');
    card.appendChild(el('h3', 'sc-h', 'Score ' + esc(run.id)));
    card.appendChild(el('p', 'sc-note',
      'Every mark saves in this browser as you click. A <b>why?</b> note is ' +
      '<b>optional everywhere</b> — a line on No or either n/a is worth writing, ' +
      'because those are the marks a reader cannot reconstruct from the answer ' +
      'alone, but nothing is blocked without it. Use <em>Mark complete</em> when ' +
      'you are done with this run.' +
      (PRESCORE_MODE === 'display'
        ? ' <b>Nothing here is pre-answered</b> — all ' + RUBRIC.length +
          ' are yours.'
        : '')));
    card.appendChild(el('p', 'pickfirst', 'Pick which reviewer you are, top left.'));

    var scroll = el('div', 'scroll');
    var tbl = document.createElement('table');
    tbl.className = 'grid';
    var tb = document.createElement('tbody');

    /* Which rubric items the harness caveat bears on. Marked on the row where the
       reviewer answers, not repeated as a second banner: a duplicated warning is
       the thing that reads as boilerplate, whereas an amber flag on BIO-2 with a
       pointer back to block 4 is specific to this run and this item. */
    var bears = {};
    if (run.oracle_caveat) {
      (run.oracle_caveat.bears_on || []).forEach(function (c) { bears[c] = 1; });
    }
    var pre = run.prescore || {};

    RUBRIC.forEach(function (it) {
      var tr = document.createElement('tr');
      tr.setAttribute('data-code', it.code);
      var th = el('th', 'ic', esc(it.code));
      th.setAttribute('scope', 'row');
      tr.appendChild(th);

      var extra = '';
      if (bears[it.code]) {
        tr.setAttribute('data-caveat', '1');
        extra += '<span class="il-cav">Harness caveat bears on this item &mdash; ' +
                 'read the violet panel in block 4 before you answer.</span>';
      }
      /* Spec 9-adjacent, and the reason it is safe: `value` is non-null only where
         COUNTING settles the answer, so a pre-fill is a transcription of a fact and
         not a judgement. The three codes that ship `evidence` with a null `value`
         deliberately stay empty -- pre-filling presence-detection would turn a
         judgement into a rubber stamp and inflate agreement without improving it. */
      var p = pre[it.code];
      /* Resolved once, here, so the label and the data-prefill attribute cannot
         disagree about what was offered. A value this UI cannot express becomes
         null, which turns the row into evidence-only. */
      var pv = p ? uiValue(p.value) : null;
      if (p && (p.evidence || p.note)) {
        /* The evidence shows in BOTH modes -- that is its whole value: a reviewer
           reads "zero of 8 calls failed" and answers in two seconds instead of
           deriving it. Only whether the VALUE becomes a mark differs. */
        var lead;
        if (!pv) {
          lead = '<b>Evidence, not an answer.</b> ';
        } else if (PRESCORE_MODE === 'mark') {
          lead = '<b>Pre-filled ' + esc(pv) + '</b> &mdash; confirm or change it. ';
        } else {
          lead = '<b>Counting gives ' + esc(pv) + '</b> &mdash; your answer is still ' +
                 'yours to enter. ';
        }
        extra += '<span class="il-pre' +
                 (pv && PRESCORE_MODE === 'mark' ? ' il-pre-v' : '') +
                 (pv && PRESCORE_MODE === 'display' ? ' il-pre-d' : '') + '">' +
                 lead + esc(p.evidence || '') + '</span>';
        /* The note is a SEPARATE element, not a tail on the evidence line.
           `evidence` is a counted fact about this run; a standing note is advice
           about the item and is identical on all 36. Rendering them as one blob
           makes standing advice read as a finding about the run in front of you --
           and the DEC-2 note tells the reviewer NOT to spend attention there,
           which is the opposite of what a per-run fact does.

           Left EMPTY here and filled with textContent below: `note` is the one
           prescore field that never went through esc() or the token converter, so
           it is plain text and is set as plain text. */
        if (p.note) {
          extra += '<span class="il-note" data-note-for="' + att(it.code) +
                   '" data-scope="' + att(NOTE_SCOPE[it.code] || 'item') + '">' +
                   '<b class="il-note-k">' +
                   (NOTE_SCOPE[it.code] === 'run'
                     ? 'about this run'
                     : 'about this item, on every run') +
                   '</b><span class="il-note-t"></span></span>';
        }
      }
      /* The evidence button. It puts the log into the state this item needs
         rather than naming a location -- which is why the state must be complete;
         see EVIDENCE_STATE in make_review_v2.py. An item with no entry gets no
         button, and that is stated in the table rather than left to fall through. */
      var evb = '';
      if ((CFG.EVIDENCE_STATE || {})[it.code]) {
        evb = '<button type="button" class="ev" data-ev="' + att(it.code) +
              '" title="Put the log into the state this item is judged from. ' +
              'Every setting is applied, so what you see does not depend on what ' +
              'you clicked before.">show me the evidence</button>';
      }
      tr.appendChild(el('td', 'il',
        '<span class="ilab">' + esc(it.label) + '</span>' +
        '<span class="ihint">' + esc(it.hint) + '</span>' + extra + evb));
      for (var s = 1; s <= SLOTS; s++) {
        var rv = 'R' + s;
        var nm = run.id + '__' + it.code + '__' + rv;
        function optHtml(o) {
          return '<label class="opt ' + o[2] + '" title="' + att(o[3]) + '">' +
                 '<input type="radio" name="' + att(nm) + '" value="' + o[0] + '">' +
                 '<span>' + o[1] + '</span></label>';
        }
        /* The instrument-feedback flag sits INSIDE the reviewer's own cell, which
           is what keeps it blinded: the per-slot CSS that hides other reviewers'
           columns hides their flags with them. It is safe next to the comment
           because tdState() reads `.cmt` by class, so nothing here can be mistaken
           for the scoring comment or affect the H6 required-note gate.

           The two boxes must never be confusable. The comment justifies a MARK;
           the flag says the INSTRUMENT is at fault. They are labelled that way,
           coloured differently, and the flag stays closed until it is wanted. */
        var td = el('td', 'sc',
          '<div class="opts">' + OPTS_A.map(optHtml).join('') + '</div>' +
          '<div class="opts opts-b">' + OPTS_B.map(optHtml).join('') + '</div>' +
          '<span class="cmt" contenteditable="true" role="textbox" data-ph="why?" ' +
          'aria-label="Comment for ' + att(it.code) + '"></span>' +
          '<label class="flag"><input type="checkbox" class="flagbox" ' +
          'data-flag="item" aria-label="Flag a problem with item ' + att(it.code) +
          '"><span class="flag-k">something wrong with this question</span></label>' +
          '<span class="flagtext" contenteditable="true" role="textbox" ' +
          'data-ph="what is wrong with the question, or with the evidence for it?" ' +
          'aria-label="Instrument feedback for ' + att(it.code) + '"></span>');
        td.setAttribute('data-rv', rv);
        /* Read by the glue after restore: applied only where the reviewer has no
           saved mark, so a pre-fill never overwrites an answer. */
        /* Only in mark mode. data-prefill is what the glue reads to enter a
           mark, so withholding it is what makes display mode display-only --
           rather than entering a mark and trying to filter it out later. */
        if (pv && PRESCORE_MODE === 'mark') td.setAttribute('data-prefill', pv);
        tr.appendChild(td);
      }
      tb.appendChild(tr);
    });
    tbl.appendChild(tb);
    scroll.appendChild(tbl);
    card.appendChild(scroll);
    card.insertAdjacentHTML('beforeend', SC_KEY);

    var foot = el('div', 'sc-foot');
    var wb = el('label', 'wrongbox');
    var boxes = '';
    for (var k = 1; k <= SLOTS; k++) {
      boxes += '<input type="checkbox" name="' + att(run.id) + '__WRONG__R' + k +
               '" data-rv="R' + k + '">';
    }
    wb.innerHTML = boxes + '<span>This run reaches its conclusion on a premise I believe ' +
      'is false.</span>';
    foot.appendChild(wb);
    foot.appendChild(el('span', 'quote-lab', 'Quote the sentence'));
    var q = el('span', 'quote');
    q.setAttribute('contenteditable', 'true');
    q.setAttribute('role', 'textbox');
    q.setAttribute('data-q', run.id);
    q.setAttribute('data-ph', 'paste the sentence you believe is false');
    q.setAttribute('aria-label', 'Quote the false premise for ' + run.id);
    foot.appendChild(q);

    /* The free-text row. `scores_template.csv` and the Google Form both carry one
       note row per task for the thing no rubric item catches -- a wrong marker
       gene, a mis-staged cell type -- and the export had no equivalent. It leaves
       as item=NOTE with an empty score, which SCORE_VOCAB permits explicitly. */
    foot.appendChild(el('span', 'quote-lab',
      'Anything else worth flagging on this run?'));
    var note = el('span', 'quote nbox');
    note.setAttribute('contenteditable', 'true');
    note.setAttribute('role', 'textbox');
    note.setAttribute('data-note', run.id);
    note.setAttribute('data-ph', 'free text — a false premise, a wrong marker gene, '
      + 'a mis-staged cell type, or nothing');
    note.setAttribute('aria-label', 'Free-text note for ' + run.id);
    foot.appendChild(note);

    /* The same channel at run level, for something wrong with how the run is
       PRESENTED rather than with one item. Per-slot for the same blinding
       reason as the per-item flag. */
    var frWrap = el('div', 'flagrun-wrap');
    var fr = '';
    for (var q = 1; q <= SLOTS; q++) {
      fr += '<div class="flagrun" data-rv="R' + q + '">' +
        '<label class="flag"><input type="checkbox" class="flagbox" ' +
        'data-flag="run" data-rv="R' + q + '"><span class="flag-k">something ' +
        'wrong with how this run is presented</span></label>' +
        '<span class="flagtext" data-flag-run="1" data-rv="R' + q + '" ' +
        'contenteditable="true" role="textbox" data-ph="what is confusing or ' +
        'misleading about this page, for this run?" ' +
        'aria-label="Instrument feedback for ' + att(run.id) + '"></span></div>';
    }
    frWrap.innerHTML = '<span class="quote-lab">Is the instrument at fault?</span>' +
      '<p class="flag-note">These two channels are for <b>us</b>, not for the run. ' +
      'Use them when a question is unclear, the evidence does not let you answer ' +
      'it, or the page shows something misleading. They are never required, they ' +
      'do not count toward your progress, and they never block <em>Mark ' +
      'complete</em>.</p>' + fr;
    foot.appendChild(frWrap);

    var doneRow = el('div', 'done-row');
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'done';
    btn.setAttribute('data-done', run.id);
    btn.textContent = 'Mark complete';
    var mk = el('span', 'donemark', 'complete');
    mk.setAttribute('data-donemark', run.id);
    mk.hidden = true;
    doneRow.appendChild(btn);
    doneRow.appendChild(mk);
    foot.appendChild(doneRow);

    card.appendChild(foot);
    wrap.appendChild(card);
    return wrap;
  }

  /* prescore.note is plain text, authored in the generator, and never escaped or
     tokenised. textContent is therefore the correct mechanism, not a precaution:
     it cannot be wrong even if the field later gains a character that matters. */
  function fillPrescoreNotes(pane, run) {
    var ps = run.prescore || {};
    pane.querySelectorAll('.il-note').forEach(function (el2) {
      var code = el2.getAttribute('data-note-for');
      var t = el2.querySelector('.il-note-t');
      var nt = ps[code] && ps[code].note;
      if (t) t.textContent = nt == null ? '' : String(nt);
    });
  }

  /* ---- one pane ---------------------------------------------------------- */
  function renderPane(run) {
    var sec = document.createElement('section');
    sec.className = 'pane';
    sec.id = 'pane-' + run.id;
    sec.setAttribute('data-item', run.id);

    var m = run.meta || {};
    var subs = m.sub_agents === 1 ? '1 sub-agent' : (m.sub_agents || 0) + ' sub-agents';
    /* Every count on this line comes from the data. `tier` is deliberately not
       here and nowhere else in the reviewer UI: "tier F" telegraphs
       catch-the-flaw and anchors the reviewer before they have read anything. */
    sec.appendChild(el('div', 'task',
      '<div class="task-id">' + esc(run.id) + '</div>' +
      '<div class="task-body">' +
      '<p class="task-lab">The task, exactly as the agent received it</p>' +
      '<p class="task-q">' + esc(run.task) + '</p>' +
      '<p class="task-meta">' + esc(run.species || '?') + ' &middot; ' +
      (m.tool_calls || 0) + ' tool calls &middot; ' + subs + ' &middot; ' +
      (m.recorded_decisions || 0) + ' recorded decisions &middot; ' +
      '<span title="The harness\'s wall clock for the whole run, from runs.jsonl. ' +
      'Block 2 reports the narrower first-call-to-last-call envelope, which is a ' +
      'subset of this.">' + esc(m.wall || '—') + ' end to end</span>' +
      '</p></div>'));

    var split = el('div', 'split');
    var ev = el('div', 'evidence');
    var c = run.counts || {};
    var roleBtns = (run.roles || []).map(function (r) {
      return '<button class="tb" data-rr="' + att(r.cls) + '" aria-pressed="false">' +
             esc(r.label) + ' (' + r.n + ')</button>';
    }).join('');

    ev.innerHTML =
      '<h3 class="stage"><span class="sn">1</span> What it planned, before acting</h3>' +
      '<div class="plan">' + renderPlan(run.plan) + '</div>' +
      '<h3 class="stage"><span class="sn">2</span> Who did what, and when</h3>' +
      '<div class="wf">' + renderTimeline(run.timeline, m.wall) + '</div>' +
      stageStrip(run) +
      '<h3 class="stage"><span class="sn">3</span> Every decision it recorded' +
      '<span class="hint">&mdash; its own stated reason, per call</span></h3>' +
      '<div class="rfilter"><span class="rf-k">show</span>' +
      '<button class="tb" data-rf="dec" aria-pressed="true">decisions only (' +
      (c.recorded || 0) + ')</button>' +
      '<button class="tb" data-rf="all" aria-pressed="false">all calls (' +
      (c.all || 0) + ')</button>' +
      '<button class="tb" data-rf="fail" aria-pressed="false">failed only (' +
      (c.failed || 0) + ')</button>' +
      '<span class="rf-k">by</span>' +
      '<button class="tb" data-rr="all" aria-pressed="true">everyone</button>' + roleBtns +
      '<button class="tb rf-io" data-io="1" aria-pressed="false">open every argument</button>' +
      /* Flips every gist back to the raw tool identifiers. The full reasoning
         below each gist is ALWAYS raw and word for word; this only controls the
         one-sentence gist, which is the only place a name is ever substituted. */
      '<button class="tb" data-raw="1" aria-pressed="false" title="Show the tool ' +
      'identifiers exactly as the agent wrote them. The full reasoning under each ' +
      'gist is always verbatim either way.">raw tool names</button>' +
      '</div>' +
      '<p class="rf-none">Nothing matches that filter on this run.</p>' +
      '<div class="rlist"></div>' +
      '<h3 class="stage"><span class="sn">4</span> What it concluded</h3>' +
      /* Above the verdict, not below it and not in a disclosure: the caveat is
         what the verdict has to be read against. */
      renderCaveat(run.oracle_caveat) +
      '<div class="verdict">' + termBlock(run) +
      renderVerdict(run.conclusion) + '</div>' +
      markerBlock(run) +
      '<h3 class="stage"><span class="sn">5</span> Closing argument, in its own words</h3>' +
      '<div class="prose">' + tokensToHtml(run.closing_html) + '</div>';

    split.appendChild(ev);
    sec.appendChild(split);
    renderDecisions(sec, run.decisions);
    /* Verbatim tool I/O, so textContent and never innerHTML -- same rule as the
       arguments-and-result cells in block 3. */
    fillMarkerRaw(sec, run);
    fillPrescoreNotes(sec, run);

    /* The scoring panel is the sixth block, full width under the evidence. The
       rail keeps the rubric on screen while you read; this is where you answer. */
    var sc = renderScoring(run);
    sc.insertBefore(el('h3', 'stage sc-stage',
      '<span class="sn">6</span> Your score for this run'), sc.firstChild);
    sec.appendChild(sc);

    /* The stage-token tooltip asserted one checkpoint's vocabulary while P4 names
       a different oracle in 33 of its own call arguments, and the two are not
       interchangeable. Retitled per run, after the marks exist: name both, resolve
       nothing. */
    var st = stageTitle(run);
    sec.querySelectorAll('mark.tp-real, mark.tp-off').forEach(function (mk) {
      mk.setAttribute('title', mk.getAttribute('title') + ' — ' + st);
    });

    /* Copied into the fixed rail on switch. Template content never lays out, so
       the other 35 copies cost nothing. */
    var tpl = document.createElement('template');
    tpl.className = 'claim-src';
    tpl.innerHTML = run.claim_html || '';
    sec.appendChild(tpl);
    return sec;
  }

  /* ---- generated CSS ----------------------------------------------------
     Pane visibility and the per-slot blinding rules are both driven by the data,
     so they are generated here rather than written out per run at build time.
     Adding a run needs no CSS edit.

     Order matters: this <style> is appended to <head> after the build-time one,
     so it wins on equal specificity. Nothing here re-declares a measured layout
     rule -- the min-width/max-height rail block stays where it is. */
  function injectCSS(ids) {
    if (!ids.length) return;
    var css = ids.map(function (i) {
      return 'body[data-local-pane="' + i + '"] #pane-' + i;
    }).join(',') + '{display:block}\n' +
    'body:not([data-local-pane]) #pane-' + ids[0] + '{display:block}\n' +
    ids.map(function (i) {
      return 'body[data-local-pane="' + i + '"] .navb[data-go="' + i + '"]';
    }).join(',') + ',body:not([data-local-pane]) .navb[data-go="' + ids[0] + '"]' +
    '{border-color:var(--accent);background:var(--accent-wash)}\n';

    var slot = '';
    for (var s = 1; s <= SLOTS; s++) {
      var rv = 'R' + s;
      slot += 'body[data-local-reviewer="' + rv + '"] td.sc[data-rv="' + rv +
              '"]{display:table-cell}\n' +
              'body[data-local-reviewer="' + rv + '"] .wrongbox input[data-rv="' + rv +
              '"]{display:inline-block}\n' +
              'body[data-local-reviewer="' + rv + '"] .slot[data-rv="' + rv +
              '"]{display:flex}\n' +
              'body[data-local-reviewer="' + rv + '"] .flagrun[data-rv="' + rv +
              '"]{display:block}\n';
    }
    var st = document.createElement('style');
    st.id = 'designbench-generated';
    st.textContent = css + slot;
    document.head.appendChild(st);
  }

  /* ---- the reviewer bar in the topbar ----------------------------------- */
  function buildWhoami() {
    var host = document.getElementById('whoami');
    if (!host) return;
    var pick = '';
    var names = '';
    for (var s = 1; s <= SLOTS; s++) {
      var rv = 'R' + s;
      pick += '<button type="button" data-rv="' + rv + '" aria-pressed="false">' + rv +
              '</button>';
      /* All SLOTS name inputs exist because the contract names them, but only the
         active reviewer's is shown: seven visible 6rem inputs added a whole row to
         the topbar, and the rail's height budget is 100vh minus the topbar. */
      names += '<label class="slot" data-rv="' + rv + '"><span class="sl-k">' + rv +
               '</span><input class="sl-n" type="text" name="name__' + rv +
               '" placeholder="your name" autocomplete="off"></label>';
    }
    host.innerHTML =
      '<span class="lab">You are</span><div class="rvpick" id="rvpick">' + pick +
      '</div>' + names +
      '<button type="button" class="tb" id="export" title="Download your marks as a CSV ' +
      'file. Works offline and needs no backend.">Export CSV</button>' +
      '<button type="button" class="tb" id="submitbtn">Submit</button>' +
      '<button type="button" class="tb" id="reveal" aria-pressed="false" ' +
      'title="Organiser view. Shows every slot\'s column at once.">Reveal all</button>';
  }

  /* ---- build ------------------------------------------------------------ */
  function build() {
    /* The panes and the nav are SERVER-RENDERED. This used to build both and
       append them, which with the markup already present would have put 36 more
       panes on top of the 36 that are there and duplicated every #pane- id. The
       ids are still collected here because the counts, the deep link and the
       reviewer picker all key off them.

       Read the ids from the MARKUP, not from RUNS: it is the panes that must be
       navigable, so the list has to describe what actually rendered. If the two
       ever disagree, the nav follows the page. */
    var ids = [];
    Array.prototype.forEach.call(
      document.querySelectorAll('#panes .pane[data-item]'), function (p) {
        ids.push(p.getAttribute('data-item'));
      });
    if (!ids.length) {
      /* No server-rendered panes: say so rather than showing an empty page. */
      var el0 = document.getElementById('panes');
      if (el0) {
        el0.innerHTML = '<p class="nojs"><b>This build shipped no panes.</b> The '
          + 'generator asserts 36 of them, so this page was not produced by it.</p>';
      }
    }

    /* Spec 9 H7: every "N runs" number on the page is derived from the data.
       The mockup said "6 runs" with 4 present. */
    var n = ids.length;
    setText('nruns', String(n));
    setText('nitems', String(RUBRIC.length));
    setText('nitems2', String(RUBRIC.length));
    var cn = document.getElementById('curn');
    if (cn) cn.textContent = 'of ' + n;

    /* The rubric rail, from the same rubric array the grid rows come from, so the
       rail and the scoring grid cannot drift apart. */
    var rail = document.querySelector('.rail-l');
    if (rail) {
      /* Three options per row, not five, which is the whole reason 13 rows fit
         where 13 five-button controls did not. Y and N carry a value. NA does
         NOT: it is a disclosure toggle that reveals the two real values, because
         a bare `NA` must never reach the wire -- SCORE_VOCAB would accept it and
         nothing downstream would catch it. The toggle has no `data-set`, so it is
         structurally incapable of writing one.

         Clicking NA and navigating away stores NOTHING and the item stays
         unanswered. A default here would put `NA-item` or `NA-agent` marks in the
         data that no reviewer chose. */
      /* SERVER-RENDERED NOW. Python's rail_rows_html() emits these 13 rows into
         the markup, so this builder is gone rather than guarded: it would have
         overwritten the server rows, and its source text was itself being counted
         as a fourteenth rail row by the content gate, which strips the data block
         but not the script payloads. Python owns the rows; the JS below only
         reads and paints them. */
      void 0;
    }

    /* ---- the rail's live control ----------------------------------------
       All 13 rows now carry their own Y/N/NA, so this no longer holds the answer
       buttons: it holds the two things that do not belong on every row. ABSTAIN,
       because it is missing data rather than a judgement and must not read as a
       fourth verdict. And the note box, because a reviewer writes far fewer notes
       than answers. Dropping the five buttons from here is also what pays for the
       13 rows: the earlier 1,365-1,599 px figure was thirteen FIVE-button controls
       with a note box each, and that is the regression that hid VER-1.

       CONSTRAINT 2 IS STRUCTURAL HERE, NOT BEHAVIOURAL. Every canonical reader --
       collect(), rows(), tdState(), the note gate -- finds a mark by querying
       `input[type=radio]` and `.cmt` INSIDE `td.sc[data-rv]`. This control sits in
       the rail, holds BUTTONS rather than radios, and names its comment box
       `.rail-cmt` rather than `.cmt`. It is therefore incapable of being collected:
       there is physically one named input per (run, item, slot), so the CSV cannot
       carry two rows and a mark cannot be lost between surfaces. It is not two
       controls kept in step; it is one control and a remote. */
    var live = document.getElementById('raillive');
    if (live) {
      live.innerHTML =
        '<div class="rl-h"><b class="rl-code">&mdash;</b>' +
        '<span class="rl-q">pick an item from the list above</span></div>' +
        '<div class="rl-opts">' +
        '<button type="button" class="rl-b o-ab" data-set="ABSTAIN" title="' +
        att(OPTS_B[2][3]) + '">abstain &mdash; outside my expertise</button>' +
        '</div>' +
        '<span class="rail-cmt" contenteditable="true" role="textbox" ' +
        'data-ph="why? — optional, and worth a line on No or n/a"></span>' +
        '<p class="rl-hint"><b>1</b>&ndash;<b>5</b> answer &middot; <b>j</b>/<b>k</b> ' +
        'move &middot; every row above answers the same mark block 6 shows, not a ' +
        'second one</p>';
    }

    /* The one footnote that is the same on every run, carrying its own count. */
    /* Requirement: the mode is stated visibly, so nobody has to infer it from
       whether radios are pre-selected. */
    var mb = document.getElementById('modeline');
    if (mb) {
      mb.innerHTML = PRESCORE_MODE === 'mark'
        ? 'This build <b>pre-fills</b> DEC-2 and DEC-3 where counting settles them. ' +
          'Pre-filled marks are shown dashed, are counted separately from your own, ' +
          'and are yours to change &mdash; whatever stands is what your export ' +
          'contains.'
        : 'This build is <b>evidence-only</b>: where counting already settles an ' +
          'item the page tells you so, but enters nothing. Every one of the ' +
          '<b id="nitems3">&mdash;</b> answers in your export is one you made.';
      mb.setAttribute('data-mode', PRESCORE_MODE);
    }
    setText('nitems3', String(RUBRIC.length));

    var ab = document.getElementById('absent');
    var ns = RUNS.length ? RUNS[0].not_shown : null;
    if (ab) {
      if (ns) ab.innerHTML = 'Not shown: ' + esc(ns);
      else ab.hidden = true;
    }

    buildWhoami();
    injectCSS(ids);
    return ids;
  }

  function setText(id, t) {
    var n = document.getElementById(id);
    if (n) n.textContent = t;
  }

  /* ---- evidence buttons --------------------------------------------------
     Applied by LOOPING the field list, never by a hand-written sequence of
     assignments. A hand-written branch is what omitted a field in the earlier
     prototype and let VER-1's expanded log survive into the next item, so two
     reviewers on the same item saw different pages depending on click order.

     Here the field list comes from the same constant the build validated, so
     every field is assigned on every click, including the falsey side. There is no
     path that leaves one alone. */
  var EV_FIELDS = CFG.EVIDENCE_FIELDS || ['rf', 'rr', 'io', 'scroll', 'fallback'];
  var EV_STATE = CFG.EVIDENCE_STATE || {};

  function evTarget(pane, name) {
    if (name === 'markers') return pane.querySelector('.mkblock');
    if (name === 'stages') return pane.querySelector('.ssblock');
    if (name === 'verdict') return pane.querySelector('.verdict');
    var heads = pane.querySelectorAll('h3.stage');
    if (name === 'block3') return heads[2] || null;
    if (name === 'block5') return heads[4] || null;
    return null;
  }

  function applyEvidence(code, pane) {
    var st = EV_STATE[code];
    if (!st || !pane) return null;
    var applied = {};
    /* Every field, every time. */
    EV_FIELDS.forEach(function (f) {
      var v = st[f];
      applied[f] = v;
      if (f === 'rf') {
        /* 'dec' is the default and is expressed by the attribute's ABSENCE, so
           the default has to be written as an explicit removal. Leaving the
           attribute alone here is exactly the inheritance bug. */
        if (v === 'dec') body.removeAttribute('data-local-rf');
        else body.setAttribute('data-local-rf', v);
      } else if (f === 'rr') {
        if (v === 'all') body.removeAttribute('data-local-rr');
        else body.setAttribute('data-local-rr', v);
      } else if (f === 'io') {
        var open = v === true;
        Array.prototype.forEach.call(pane.querySelectorAll('details.rr-io'),
          function (d) { d.open = open; });
        var iob = pane.querySelector('button[data-io]');
        if (iob) {
          iob.setAttribute('aria-pressed', String(open));
          iob.textContent = open ? 'close every argument' : 'open every argument';
        }
      }
    });
    /* The stage strip is absent on the six mammalian runs, which make no
       timepoint-bearing call at all -- so the primary target can genuinely not
       exist, and the fallback is a declared field rather than a silent no-op. */
    var el2 = evTarget(pane, st.scroll);
    applied.usedFallback = !el2;
    if (!el2) el2 = evTarget(pane, st.fallback);
    if (el2 && el2.scrollIntoView) {
      el2.scrollIntoView({ block: 'start', behavior: 'instant' });
    }
    applied.scrolledTo = el2 ? (el2.className || el2.nodeName) : null;
    return applied;
  }

  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('button[data-ev]');
    if (!b) return;
    var pane = document.getElementById('pane-' + body.getAttribute('data-local-pane'));
    var applied = applyEvidence(b.getAttribute('data-ev'), pane);
    if (applied && window.DBRENDER) window.DBRENDER.lastEvidence = applied;
  });

  window.DBRENDER = { build: build, ids: [], tokensToHtml: tokensToHtml,
                      applyEvidence: applyEvidence, evFields: EV_FIELDS,
                      evState: EV_STATE, lastEvidence: null };
  /* Cheap insurance, and the single line that would have turned a day of blind
     verification into one Chrome run. build() threw and the page went blank while
     every static check stayed green, because separate <script> blocks evaluate
     independently: glue.js still ran, the readout still printed, and nothing
     anywhere said the renderer had died. Now it says so in the title, which
     --dump-dom reads with no stub and no reimplementation. */
  try {
    window.DBRENDER.ids = build();
  } catch (e) {
    document.title = 'RENDER THREW: ' +
      String((e && e.stack) || e).split('\n').slice(0, 3).join(' <- ');
    var _w = document.createElement('p');
    _w.setAttribute('style',
      'margin:1rem;padding:.7rem 1rem;border:2px solid #b00;color:#b00;' +
      'font-family:monospace;font-size:.85rem');
    _w.textContent = 'The interactive layer failed to start: ' +
      String((e && e.message) || e) + '. The panes, the rubric and the scoring ' +
      'grid are server-rendered and still readable, but your answers will NOT be ' +
      'saved automatically. Copy them out, and report this line.';
    if (document.body) document.body.insertBefore(_w, document.body.firstChild);
  }
})();"""

# Persistence, per-item timing, CSV export and submit. Keyed entirely off the
# spec 4 DOM contract, so it does not care how the panes were built.
TRANSPORT_JS = r"""/* ============================================================
   CRE-DesignBench review — transport layer  (window.DBTransport)
   Reviewer lock (spec 5) - localStorage autosave (6a) - per-item
   timing (6b) - CSV export (6c) - submit (6d) - 9 H1/H2/H6.
   ES5 only. One global. Call DBTransport.init(cfg) AFTER panes render.
   ============================================================ */
(function (global) {
  'use strict';

  /* ---------- config (set by init) ---------- */
  var SLOTS    = 7;
  var BUILD    = 'run3';
  var ENDPOINT = '__ENDPOINT__';
  var inited   = false;

  /* ---------- score vocabulary (spec 9 H1/H2) ----------
     Five values, persisted verbatim. NA-item and NA-agent are NEVER
     collapsed to NA: the pipeline counts NA-agent as No and reports its
     rate separately, so a lazy agent cannot score higher by attempting
     less. ABSTAIN is missing data, not a judgement. */
  var SCORE_VALUES = ['Y', 'N', 'NA-item', 'NA-agent', 'ABSTAIN'];
  /* H6 as specified: a "why?" comment REQUIRED on these three, and Mark complete
     refuses without it. */
  var NEEDS_COMMENT = { 'N': 1, 'NA-item': 1, 'NA-agent': 1 };
  /* The gate is ADVISORY BY DECISION, 2026-08-30, not by omission. Do not restore
     the block as a bug fix.
     Why it was turned off: one reviewer is grading all 36 runs alone, 468 marks,
     and a hard stop on every N is friction measured in hours.
     What that costs, so nobody has to rediscover it: a required note on N is what
     makes a disagreement between reviewers interpretable. Two reviewers who mark
     N for opposite reasons are indistinguishable without one. When the study runs
     with 5-7 biologists, set this back to true -- the mechanism below is intact
     and the wording it restores is still accurate.
     Everything else stays live: `need` is still computed, `data-needcmt` is still
     painted, the rail still reads it, and the export shape does not change. Only
     the refusal is gone, and the reviewer-facing word is "optional". */
  var COMMENT_REQUIRED = false;

  var COLS = ['slot', 'name', 'build', 'run', 'item', 'score', 'comment',
              'flag_false_premise', 'quote', 'first_touch', 'last_touch',
              'secs_on_item'];

  /* 'display' or 'mark'. Recorded in every export, because "how many rows are in
     this file" is not a safe way to tell the two apart and an analyst should not
     have to guess. */
  var PRESCORE_MODE = 'display';

  /* ---------- tiny dom helpers ---------- */
  function $(s, r) { return (r || document).querySelector(s); }
  function $$(s, r) {
    return Array.prototype.slice.call((r || document).querySelectorAll(s));
  }
  /* spec 0.7 — item codes contain '-' (BIO-4a / BIO-4b), so every
     query-by-name goes through CSS.escape. */
  function esc(n) {
    n = String(n);
    if (global.CSS && typeof global.CSS.escape === 'function') {
      return global.CSS.escape(n);
    }
    /* Conservative fallback: escape everything that is not [A-Za-z0-9_-]. */
    return n.replace(/[^A-Za-z0-9_-]/g, function (ch) { return '\\' + ch; });
  }
  function byName(n, extra) {
    return document.querySelector('input[name="' + esc(n) + '"]' + (extra || ''));
  }
  function allByName(n, extra) {
    return $$('input[name="' + esc(n) + '"]' + (extra || ''));
  }
  function txt(el) { return el ? String(el.textContent).trim() : ''; }

  function who() { return document.body.getAttribute('data-local-reviewer'); }
  function keyFor(rv) { return 'designbench:' + BUILD + ':' + rv; }
  function endpointReady() {
    return !!ENDPOINT && String(ENDPOINT).indexOf('__ENDPOINT__') !== 0;
  }

  /* ---------- 1. reviewer lock (spec 5) ---------- */
  function readRv() {
    var m = /[?&]rv=([^&#]*)/.exec(String(location.search));
    if (!m) return null;
    var rv;
    try { rv = decodeURIComponent(m[1]); } catch (e) { rv = m[1]; }
    rv = String(rv).toUpperCase();
    if (!/^R[1-9]$/.test(rv)) return null;         // shape
    if (parseInt(rv.slice(1), 10) > SLOTS) return null;  // in range
    return rv;
  }

  function lockReviewer() {
    var rv = readRv();
    if (!rv) return null;
    document.body.setAttribute('data-local-reviewer', rv);
    $$('#rvpick button[data-rv]').forEach(function (b) {
      var mine = b.getAttribute('data-rv') === rv;
      b.setAttribute('aria-pressed', mine ? 'true' : 'false');
      if (!mine) {
        b.disabled = true;
        b.setAttribute('data-muted', '1');
        b.style.opacity = '.35';
        b.style.pointerEvents = 'none';
      }
    });
    var rev = $('#reveal');   // reviewers must never see peers' columns
    if (rev) { rev.hidden = true; rev.style.display = 'none'; }
    return rv;
  }

  /* ---------- 2. status indicators ---------- */
  var pill;
  function flash(msg, bad) {
    if (!pill) {
      pill = document.createElement('div');
      pill.id = 'dbt-pill';
      pill.style.cssText = 'position:fixed;right:14px;bottom:14px;z-index:9999;' +
        'padding:.45rem .8rem;border-radius:999px;color:#fff;' +
        'font:600 .8rem/1.2 system-ui,sans-serif;transition:opacity .4s;' +
        'pointer-events:none';
      document.body.appendChild(pill);
    }
    pill.textContent = msg;
    pill.setAttribute('data-msg', msg);
    pill.style.background = bad ? '#8c2b2b' : '#26564a';
    pill.style.opacity = '1';
    clearTimeout(pill._t);
    pill._t = setTimeout(function () { pill.style.opacity = '0'; }, bad ? 6000 : 1400);
  }

  /* Persistent (not transient) warning — stays until dismissed or until
     the next successful save. Used when setItem throws: quota exceeded,
     or Safari private mode. */
  var warnBox = null;
  function warnPersistent(msg) {
    if (!warnBox) {
      warnBox = document.createElement('div');
      warnBox.id = 'dbt-warn';
      warnBox.setAttribute('role', 'alert');
      warnBox.setAttribute('data-persistent', '1');
      warnBox.style.cssText = 'position:fixed;left:0;right:0;top:0;z-index:10000;' +
        'background:#8c2b2b;color:#fff;padding:.6rem 2.4rem .6rem .9rem;' +
        'font:600 .85rem/1.35 system-ui,sans-serif';
      var x = document.createElement('button');
      x.type = 'button';
      x.id = 'dbt-warn-x';
      x.textContent = 'dismiss';
      x.style.cssText = 'position:absolute;right:.5rem;top:.4rem';
      x.addEventListener('click', clearWarn);
      warnBox.appendChild(document.createElement('span'));
      warnBox.appendChild(x);
      document.body.appendChild(warnBox);
    }
    warnBox.firstChild.textContent = msg;
    warnBox.setAttribute('data-msg', msg);
    warnBox.hidden = false;
    warnBox.style.display = 'block';
  }
  function clearWarn() {
    if (warnBox && warnBox.parentNode) warnBox.parentNode.removeChild(warnBox);
    warnBox = null;
  }

  /* ---------- 3. per-item timing (spec 6b) ----------
     Keyed by RUN__CODE — deliberately NOT per reviewer slot. */
  var times = {};
  function timeKey(name) {
    var p = String(name).split('__');
    /* Only real rubric cells are timed. Rejects the reviewer name inputs
       ('name__R3') and the per-run false-premise checkbox
       ('F2__WRONG__R3'), neither of which is a rubric item. */
    if (p.length < 3) return null;
    if (p[1] === 'WRONG') return null;
    return p[0] + '__' + p[1];
  }
  function stamp(name) {
    var k = timeKey(name);
    if (!k) return;
    var t = Date.now();
    if (!times[k]) times[k] = { first: t, last: t };
    else times[k].last = t;
  }

  /* ---------- 4. H6 — comment required on N / NA-item / NA-agent ---------- */
  var needCount = 0;

  function tdState(td) {
    var radios = $$('input[type=radio]', td);
    if (!radios.length) return null;
    var picked = null, i;
    for (i = 0; i < radios.length; i++) {
      if (radios[i].checked) { picked = radios[i].value; break; }
    }
    return {
      base: radios[0].name,
      score: picked,
      comment: txt($('.cmt', td)),
      need: !!(picked && NEEDS_COMMENT[picked] && !txt($('.cmt', td)))
    };
  }

  /* Which item codes in this run still owe the active reviewer a comment. */
  function needComments(run, rv) {
    rv = rv || who();
    var out = [];
    if (!rv) return out;
    var pane = $('.pane[data-item="' + esc(run) + '"]');
    if (!pane) return out;
    $$('table.grid tr[data-code]', pane).forEach(function (tr) {
      var td = $('td.sc[data-rv="' + esc(rv) + '"]', tr);
      if (!td) return;
      var st = tdState(td);
      if (st && st.need) out.push(tr.getAttribute('data-code'));
    });
    return out;
  }

  /* Paint data-needcmt="1" on every offending cell so the page CSS can
     flag it, and keep the running count. */
  function scanRequired() {
    var rv = who();
    needCount = 0;
    if (!rv) return 0;
    $$('td.sc[data-rv="' + esc(rv) + '"]').forEach(function (td) {
      var st = tdState(td);
      if (st && st.need) { td.setAttribute('data-needcmt', '1'); needCount++; }
      else td.removeAttribute('data-needcmt');
    });
    return needCount;
  }

  /* ---------- 5. persistence (spec 6a) ---------- */
  function collect(rv) {
    var d = { v: 2, build: BUILD, rv: rv, saved: new Date().toISOString(),
              name: '', marks: {}, cmts: {}, flags: {}, quotes: {}, notes: {},
              /* Instrument feedback, a third channel: `flags` above is the
                 false-premise claim ABOUT THE RUN; these two say the INSTRUMENT is
                 at fault. Kept apart in storage as well as on screen, because
                 merging them would make a complaint about a question read as a
                 judgement about the agent. */
              iflags: {}, rflags: {},
              prefilled: {}, times: times, done: {} };
    var nm = $('input.sl-n[name="' + esc('name__' + rv) + '"]');
    if (nm) d.name = nm.value || '';

    $$('td.sc[data-rv="' + esc(rv) + '"]').forEach(function (td) {
      var st = tdState(td);
      if (!st) return;
      if (st.score) d.marks[st.base] = st.score;   // verbatim, all five values
      if (st.comment) d.cmts[st.base] = st.comment;
      /* Which marks are still only a pre-fill. Persisted alongside the value,
         because a pre-fill that comes back looking like the reviewer's own answer
         defeats the point of marking it. */
      if (td.getAttribute('data-prefilled') === '1') d.prefilled[st.base] = 1;
      /* The per-item instrument flag, keyed the same way as the mark so both
         survive a reload together. An empty flag is legal and still recorded:
         a reviewer ticking the box and moving on is signal about the item. */
      var fb = $('.flagbox', td), ft = $('.flagtext', td);
      if (fb && fb.checked) {
        d.iflags[st.base] = { on: 1, text: ft ? txt(ft) : '' };
      }
    });
    $$('.wrongbox input[data-rv="' + esc(rv) + '"]').forEach(function (cb) {
      if (cb.checked) d.flags[cb.name] = true;
    });
    $$('.pane').forEach(function (p) {
      var run = p.getAttribute('data-item');
      var q = $('[data-q="' + esc(run) + '"]', p) || $('[data-q="' + esc(run) + '"]');
      if (q && txt(q)) d.quotes[run] = txt(q);
      var nb = $('[data-note="' + esc(run) + '"]', p) ||
               $('[data-note="' + esc(run) + '"]');
      if (nb && txt(nb)) d.notes[run] = txt(nb);
      var rb = $('.flagrun[data-rv="' + esc(rv) + '"] .flagbox', p);
      var rt = $('.flagrun[data-rv="' + esc(rv) + '"] .flagtext', p);
      if (rb && rb.checked) d.rflags[run] = { on: 1, text: rt ? txt(rt) : '' };
      var m = $('[data-donemark="' + esc(run) + '"]');
      if (m && !m.hidden && String(m.getAttribute('data-by') || '').indexOf(rv) !== -1) {
        d.done[run] = true;
      }
    });
    return d;
  }

  /* The moment THIS tab last saved its answer set. It is what goes on the wire as
     `client_saved_at`, and it is stamped here rather than at submit time on purpose:
     the field exists so a stale second tab loses to a newer answer, and a stale tab
     that stamped at submit time would stamp fresh and win. */
  var lastSavedAt = null;

  function doSave() {
    var rv = who();
    if (!rv) return false;
    var blob = collect(rv);
    try {
      global.localStorage.setItem(keyFor(rv), JSON.stringify(blob));
    } catch (e) {
      warnPersistent('Could not save to this browser (storage full or private mode). ' +
                     'Export CSV now so you do not lose your marks.');
      return false;
    }
    clearWarn();               // a successful save clears the warning
    lastSavedAt = blob.saved;  // ISO 8601, from collect()
    flash('saved');
    return true;
  }

  var saveTimer = null;
  function scheduleSave() {          // debounced ~250 ms
    clearTimeout(saveTimer);
    saveTimer = setTimeout(doSave, 250);
  }
  function save() {                  // public: flush immediately
    clearTimeout(saveTimer);
    return doSave();
  }

  function restore() {
    var rv = who();
    if (!rv) return false;
    var raw;
    try { raw = global.localStorage.getItem(keyFor(rv)); } catch (e) { return false; }
    if (!raw) return false;
    var d;
    try { d = JSON.parse(raw); } catch (e) { return false; }
    /* Build gate: a mismatch is ignored silently. Never load stale answers
       into a changed rubric. */
    if (!d || d.build !== BUILD) return false;

    var nm = $('input.sl-n[name="' + esc('name__' + rv) + '"]');
    if (nm && d.name) nm.value = d.name;

    var marks = d.marks || {};
    Object.keys(marks).forEach(function (n) {
      var want = String(marks[n]), hit = null;
      allByName(n, '[type=radio]').forEach(function (inp) {
        if (inp.value === want) hit = inp;
      });
      if (hit) hit.checked = true;
    });
    var cmts = d.cmts || {};
    Object.keys(cmts).forEach(function (n) {
      var inp = byName(n);
      var td = inp && inp.closest ? inp.closest('td.sc') : null;
      var c = td ? $('.cmt', td) : null;
      if (c) c.textContent = cmts[n];
    });
    var flags = d.flags || {};
    Object.keys(flags).forEach(function (n) {
      var cb = byName(n, '[type=checkbox]');
      if (cb) cb.checked = true;
    });
    var quotes = d.quotes || {};
    Object.keys(quotes).forEach(function (run) {
      var q = $('[data-q="' + esc(run) + '"]');
      if (q) q.textContent = quotes[run];
    });
    var notes = d.notes || {};
    Object.keys(notes).forEach(function (run) {
      var nb = $('[data-note="' + esc(run) + '"]');
      if (nb) nb.textContent = notes[run];
    });
    var ifl = d.iflags || {};
    Object.keys(ifl).forEach(function (base) {
      var inp = byName(base, '[type=radio]');
      var td = inp && inp.closest ? inp.closest('td.sc') : null;
      if (!td) return;
      var fb = $('.flagbox', td), ft = $('.flagtext', td);
      if (fb) fb.checked = !!ifl[base].on;
      if (ft) ft.textContent = ifl[base].text || '';
    });
    var rfl = d.rflags || {};
    Object.keys(rfl).forEach(function (run) {
      var p = $('.pane[data-item="' + esc(run) + '"]');
      if (!p) return;
      var rb = $('.flagrun[data-rv="' + esc(rv) + '"] .flagbox', p);
      var rt = $('.flagrun[data-rv="' + esc(rv) + '"] .flagtext', p);
      if (rb) rb.checked = !!rfl[run].on;
      if (rt) rt.textContent = rfl[run].text || '';
    });
    var done = d.done || {};
    Object.keys(done).forEach(function (run) {
      var m = $('[data-donemark="' + esc(run) + '"]');
      if (!m) return;
      m.hidden = false;
      var by = String(m.getAttribute('data-by') || '');
      if (by.indexOf(rv) === -1) m.setAttribute('data-by', by ? by + ' ' + rv : rv);
    });
    /* Re-apply the pre-filled marking, but only where the restored value is STILL
       the pre-fill this cell offers. If the reviewer changed it and changed it back,
       the blob no longer lists it and it reads as their answer, which is right: an
       explicit re-pick is a confirmation. */
    var pf = d.prefilled || {};
    $$('td.sc[data-rv="' + esc(rv) + '"][data-prefill]').forEach(function (td) {
      var st = tdState(td);
      if (st && pf[st.base] && st.score === td.getAttribute('data-prefill')) {
        td.setAttribute('data-prefilled', '1');
      } else {
        td.removeAttribute('data-prefilled');
      }
    });

    times = d.times || {};
    scanRequired();
    document.dispatchEvent(new Event('change'));   // repaint progress dots
    flash('restored your saved marks');
    return true;
  }

  /* ---------- 6. rows + CSV (spec 6c) ---------- */
  function rows(rv) {
    rv = rv || who();
    var out = [];
    if (!rv) return out;
    var nm = $('input.sl-n[name="' + esc('name__' + rv) + '"]');
    var name = nm ? (nm.value || '') : '';


    $$('.pane').forEach(function (p) {
      var run = p.getAttribute('data-item');
      var q = $('[data-q="' + esc(run) + '"]', p) || $('[data-q="' + esc(run) + '"]');
      var fl = byName(run + '__WRONG__' + rv, '[type=checkbox]');
      var nb = $('[data-note="' + esc(run) + '"]', p) ||
               $('[data-note="' + esc(run) + '"]');
      /* The free-text row, matching scores_template.csv and the Google Form. It
         carries an empty `score`, which SCORE_VOCAB permits explicitly, and no
         timing -- the note is about the run, not about one item. */
      if (nb && txt(nb)) {
        out.push({
          slot: rv, name: name, build: BUILD, run: run, item: 'NOTE',
          score: '', comment: txt(nb),
          flag_false_premise: (fl && fl.checked) ? 'Y' : '',
          quote: txt(q),
          first_touch: '', last_touch: '', secs_on_item: ''
        });
      }
      /* Instrument feedback, in the shape agreed with the reader before either
         side was written: `item="FLAG"` per run and `item="FLAG:<CODE>"` per item,
         `score` empty, real run id. The reader dispatches on `item` alone at one
         point and `continue`s, so these never reach `marks` and cannot be counted
         as a score on the item they name -- which was the whole risk. */
      var rb = $('.flagrun[data-rv="' + esc(rv) + '"] .flagbox', p);
      var rt = $('.flagrun[data-rv="' + esc(rv) + '"] .flagtext', p);
      if (rb && rb.checked) {
        out.push({
          slot: rv, name: name, build: BUILD, run: run, item: 'FLAG',
          score: '', comment: rt ? txt(rt) : '',
          flag_false_premise: '', quote: '',
          first_touch: '', last_touch: '', secs_on_item: ''
        });
      }
      $$('table.grid tr[data-code]', p).forEach(function (tr) {
        var ftd = $('td.sc[data-rv="' + esc(rv) + '"]', tr);
        var fb = ftd ? $('.flagbox', ftd) : null;
        if (fb && fb.checked) {
          out.push({
            slot: rv, name: name, build: BUILD, run: run,
            item: 'FLAG:' + tr.getAttribute('data-code'),
            score: '', comment: txt($('.flagtext', ftd)),
            flag_false_premise: '', quote: '',
            first_touch: '', last_touch: '', secs_on_item: ''
          });
        }
      });
      $$('table.grid tr[data-code]', p).forEach(function (tr) {
        var td = $('td.sc[data-rv="' + esc(rv) + '"]', tr);
        if (!td) return;
        var st = tdState(td);
        if (!st) return;
        if (!st.score && !st.comment) return;   // one row per scored-or-commented item
        var t = times[run + '__' + tr.getAttribute('data-code')] || {};
        out.push({
          slot: rv,
          name: name,
          build: BUILD,
          run: run,
          item: tr.getAttribute('data-code'),
          score: st.score || '',
          comment: st.comment,
          flag_false_premise: (fl && fl.checked) ? 'Y' : '',
          quote: txt(q),
          first_touch: t.first ? new Date(t.first).toISOString() : '',
          last_touch: t.last ? new Date(t.last).toISOString() : '',
          secs_on_item: (t.first && t.last) ? Math.round((t.last - t.first) / 1000) : ''
        });
      });
    });

    /* Which build produced this file, in the file. Prepended only when there is
       something to describe: emitting it unconditionally would make rows() never
       empty, and the "nothing scored yet" guard on Export and Submit reads
       rows().length -- so a reviewer who had answered nothing would silently export
       a one-row file instead of being told.

       It uses the frozen 12 columns rather than a 13th: the endpoint's LOG_COLS is
       fixed at 16 with columns 1-13 frozen, so a new column would trip
       `header_mismatch` on every submission. `run` and `item` are both non-empty so
       the client-side shape check passes, and the derived view de-dupes it to
       exactly one row per (build, slot). An analyst filters `run == '_META'`. */
    if (out.length) {
      out.unshift({
        slot: rv, name: name, build: BUILD, run: '_META', item: 'PRESCORE_MODE',
        score: '', comment: PRESCORE_MODE,
        flag_false_premise: '', quote: '',
        first_touch: '', last_touch: '', secs_on_item: ''
      });
    }
    return out;
  }

  function csvCell(v) {
    var c = String(v === null || v === undefined ? '' : v);
    return /[",\n\r]/.test(c) ? '"' + c.replace(/"/g, '""') + '"' : c;
  }
  function toCSV(rs) {
    rs = rs || [];
    var lines = [COLS.join(',')];
    rs.forEach(function (r) {
      lines.push(COLS.map(function (k) { return csvCell(r[k]); }).join(','));
    });
    return lines.join('\n');
  }

  var lastDownload = null;
  function exportCSV() {
    var rv = who();
    var rs = rows(rv);
    if (!rs.length) {
      flash('nothing scored yet', true);
      return { ok: false, reason: 'empty', filename: '', rows: 0 };
    }
    /* The mode is in the filename as well as in the _META row, so it survives
       a glance at a download folder. */
    var name = 'designbench-' + BUILD + '-' + PRESCORE_MODE + '-' +
               (rv || 'all') + '.csv';
    var text = toCSV(rs);
    var blob = new Blob([text], { type: 'text/csv;charset=utf-8' });
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.id = 'dbt-dl';
    a.href = url;
    a.download = name;
    a.setAttribute('data-bytes', String(text.length));
    a.style.display = 'none';
    document.body.appendChild(a);
    a.click();
    lastDownload = { filename: name, bytes: text.length, rows: rs.length,
                     type: blob.type, size: blob.size };
    setTimeout(function () {
      URL.revokeObjectURL(url);
      if (a.parentNode) a.parentNode.removeChild(a);
    }, 1500);
    flash('exported ' + rs.length + ' rows');
    return { ok: true, filename: name, rows: rs.length, bytes: text.length,
             type: blob.type, size: blob.size, text: text };
  }

  /* ---------- 7. submit (spec 6d, 0.1 + the endpoint's response contract) ----

     The reference client reported success from `.then(r => r.text())` and flashed
     its OWN row count with the body discarded. That renders every ok:false --
     busy, bad_score, header_mismatch, no_rows, server_error -- as success, hides
     every warning, and stamps `:submitted`, which switches off the beforeunload
     guard. A reviewer then closes the tab believing their work is saved. So:

       * parse the body, and treat a parse failure as a FAILED submission. Apps
         Script serves an HTML error page when an exception escapes doPost, and its
         Access-Control-Allow-Origin behaviour on error responses is uncertain.
       * success is `ok === true && rows_written === the count we sent`. A short
         count is a partial write.
       * report the SERVER's count, never ours.
       * ok:true with warnings is still success. The log is authoritative and the
         `latest` tab is derived, so failing would tell a reviewer to email a CSV
         because a derived view is behind.
       * never clear local state on failure. A refused submission loses nothing as
         long as the marks stay in the browser. */

  /* Which error codes are worth offering a retry for. `busy` means the script lock
     was held 30 s and NOTHING was written, and the log appends, so a retry is safe.
     `bad_score` is the opposite: retrying sends the identical bad payload. */
  var RETRYABLE = { busy: 1 };

  /* F2. The server overwrites `build` and `slot` from the envelope but does not
     validate row KEYS, and drift there is silent and destructive: a row keyed
     `code`/`wrong`/`first`/`last`/`secs` instead of the frozen names returns
     ok:true with 5 of 15 cells blank, and because `item` is a de-dupe key an empty
     `item` COLLAPSES marks -- 9 marks across 3 runs became 3 rows. A 468-row
     submission of blanks reports 468 written. So the shape is asserted here, before
     anything leaves the browser, and a mismatch fails loudly rather than quietly.

     The empty string is in this set deliberately: the endpoint allows it, because a
     row exists for any item that was scored OR commented, and a comment-only row
     and the per-run NOTE row both carry no score. */
  var WIRE_SCORES = { '': 1, 'Y': 1, 'N': 1, 'NA-item': 1, 'NA-agent': 1, 'ABSTAIN': 1 };

  function validateRows(rs) {
    var problems = [];
    var want = COLS.join(',');
    for (var i = 0; i < rs.length && problems.length < 6; i++) {
      var r = rs[i], keys = [], k;
      for (k in r) {
        if (Object.prototype.hasOwnProperty.call(r, k)) keys.push(k);
      }
      if (keys.join(',') !== want) {
        problems.push('row ' + i + ' keys are [' + keys.join(',') + '], expected [' +
                      want + ']');
        continue;
      }
      if (!r.run) problems.push('row ' + i + ' has an empty run');
      /* An empty `item` is the destructive one: it is a de-dupe key. */
      if (!r.item) {
        problems.push('row ' + i + ' has an empty item, which would collapse marks ' +
                      'in the derived view');
      }
      if (!WIRE_SCORES[r.score]) {
        problems.push('row ' + i + ' (' + r.run + '/' + r.item + ') score is ' +
                      JSON.stringify(r.score) + ', which the endpoint will refuse');
      }
    }
    return problems;
  }

  /* F3. `rows()` returns the reviewer's COMPLETE answer set, and the reference
     client submitted it on every Mark-complete -- 36 times per reviewer, so
     13 x (1+2+...+36) = 8,658 rows each and 60,606 for seven, to carry 3,276 marks
     of signal. I fixed the cadence rather than the threshold: only rows whose
     content changed since the last VERIFIED-successful submit go on the wire.
     Unchanged rows are already in the append-only log and the derived view resolves
     last-wins, so omitting them changes nothing an analyst sees.

     The fingerprint map updates ONLY on verified success. A partial write must
     leave every row looking unsent. */
  function fingerprint(r) {
    return COLS.map(function (c) {
      /* Timing moves on every touch and would make every row look changed. It is
         carried on whichever rows do go, and is diagnostic rather than data. */
      return (c === 'first_touch' || c === 'last_touch' || c === 'secs_on_item')
        ? '' : String(r[c] == null ? '' : r[c]);
    }).join('');
  }
  function sentKey(rv) { return keyFor(rv) + ':sent'; }
  function loadSent(rv) {
    try {
      return JSON.parse(global.localStorage.getItem(sentKey(rv)) || '{}') || {};
    } catch (e) { return {}; }
  }
  function saveSent(rv, map) {
    try { global.localStorage.setItem(sentKey(rv), JSON.stringify(map)); }
    catch (e) { /* the submit succeeded; a lost fingerprint only costs a resend */ }
  }
  function rowKey(r) { return r.run + '' + r.item; }
  function changedRows(rv, all, force) {
    if (force) return all.slice(0);
    var sent = loadSent(rv);
    return all.filter(function (r) {
      return sent[rowKey(r)] !== fingerprint(r);
    });
  }

  var lastSubmit = null;

  function submit(silent, opts) {
    opts = opts || {};
    var rv = who();
    if (!rv) {
      if (!silent) alert('Pick which reviewer you are first (top left).');
      return null;
    }
    if (!endpointReady()) {
      if (!silent) {
        alert('No submit endpoint configured in this build. Use Export CSV and send ' +
              'the file to the organiser instead. Your marks are saved in this ' +
              'browser either way.');
      }
      return null;
    }
    var all = rows(rv);
    if (!all.length) {
      if (!silent) alert('Nothing scored yet.');
      return null;
    }
    var rs = changedRows(rv, all, opts.force);
    if (!rs.length) {
      lastSubmit = { ok: true, unchanged: true, sent: 0 };
      if (!silent) flash('nothing new to send, everything is already submitted');
      return null;
    }

    var bad = validateRows(rs);
    if (bad.length) {
      /* Loud, and nothing is sent. A well-formed-but-wrong payload is this
         system's dominant failure mode: accepted, and uninterpretable. */
      var abort = 'Submit aborted: the rows this page built do not match the agreed ' +
                  'shape, so nothing was sent. ' + bad.join('; ') +
                  '. Your marks are still saved in this browser. Please Export CSV.';
      lastSubmit = { ok: false, error: 'client_row_shape', detail: bad };
      warnPersistent(abort);
      flash('submit aborted, row shape', true);
      if (!silent) alert(abort);
      return null;
    }

    var expected = rs.length;
    flash('submitting ' + expected + '...');

    /* text/plain;charset=utf-8 keeps this a CORS "simple request" so the browser
       skips the preflight OPTIONS, which Apps Script web apps do not answer.
       NEVER application/json. Explicit rather than relying on fetch's default for a
       string body, so nobody "fixes" it into JSON later. */
    var payload = {
      build: BUILD,
      slot: rv,
      /* toISOString and nothing else. The server compares this with a raw string
         operator, so the value must be fixed-width and sort-equal-to-chronological.
         Epoch milliseconds break that silently: '1000' > '999' is FALSE as a string
         comparison, so a newer mark would lose to an older one on exactly the
         stale-tab case this field exists to fix. */
      client_saved_at: lastSavedAt || new Date().toISOString(),
      rows: rs
    };

    return fetch(ENDPOINT, {
      method: 'POST',
      headers: { 'Content-Type': 'text/plain;charset=utf-8' },
      body: JSON.stringify(payload)
    }).then(function (r) {
      return r.text();
    }).then(function (body) {
      var res;
      try { res = JSON.parse(body); }
      catch (e) {
        throw {
          kind: 'parse',
          message: 'the server did not return JSON, which usually means an Apps ' +
                   'Script error page. Nothing can be confirmed as written.'
        };
      }
      if (res.ok !== true) {
        throw {
          kind: 'server', error: res.error, detail: res.detail,
          retryable: !!RETRYABLE[res.error],
          message: String(res.error) + (res.detail ? ': ' + res.detail : '')
        };
      }
      if (res.rows_written !== expected) {
        throw {
          kind: 'short',
          message: 'the server wrote ' + res.rows_written + ' of the ' + expected +
                   ' rows sent. Treat this as a partial write.'
        };
      }

      /* Verified. Only now does anything local change. */
      var sent = loadSent(rv);
      rs.forEach(function (r) { sent[rowKey(r)] = fingerprint(r); });
      saveSent(rv, sent);
      try {
        /* The receipt, not a local timestamp: it is the server-side submission id,
           so a reviewer can quote it and the organiser can find their exact rows. */
        global.localStorage.setItem(keyFor(rv) + ':submitted',
                                    res.receipt || res.submission_id || '');
      } catch (e) { /* storage may be unavailable; the submit still succeeded */ }

      var warns = res.warnings || [];
      lastSubmit = {
        ok: true, sent: expected, rows_written: res.rows_written,
        receipt: res.receipt, warnings: warns
      };
      /* ok:true with warnings is success. The marks are committed and only the
         derived view is behind. Log it, do not fail it. */
      if (warns.length && global.console && global.console.warn) {
        global.console.warn('[designbench] submitted with warnings: ' +
                            warns.join('; '));
      }
      flash('submitted, server wrote ' + res.rows_written + ' - ' +
            (res.receipt || 'no receipt') + (warns.length ? ' (with notices)' : ''));
      if (warns.length) {
        warnPersistent('Your marks are saved on the server (' + res.rows_written +
                       ' rows, receipt ' + (res.receipt || '?') + '). The organiser ' +
                       'also needs to know: ' + warns.join('; '));
      } else {
        clearWarn();
      }
      return lastSubmit;
    })['catch'](function (err) {
      var e = (err && err.kind)
        ? err
        : { kind: 'network', message: String((err && err.message) || err) };
      lastSubmit = { ok: false, kind: e.kind, error: e.error || null,
                     retryable: !!e.retryable, message: e.message };
      var tail = e.retryable
        ? ' Nothing was written and a retry is safe. Try Submit again.'
        : ' Your marks are still saved in this browser. Please Export CSV and email ' +
          'the file to the organiser.';
      var head = (e.kind === 'server' && e.error === 'bad_score')
        ? 'The server refused a score value this page sent (' + e.message + '). ' +
          'That is a bug on our side, not yours. Please report it.'
        : 'Submit failed: ' + e.message;
      warnPersistent(head + tail);
      flash('submit failed' + (e.retryable ? ', retry is safe' : ''), true);
      if (!silent) alert(head + tail);
      /* Resolve rather than reject, so a silent auto-submit cannot produce an
         unhandled rejection. The failure is in lastSubmit and on screen. */
      return lastSubmit;
    });
  }

  /* ---------- 8. mark-complete gate (H6) ---------- */
  function markCompleteBlocked(run) {
    /* Advisory: see COMMENT_REQUIRED. Returning null here is the ONLY thing that
       stops the refusal, so flipping the flag back restores the gate whole. */
    if (!COMMENT_REQUIRED) return null;
    var missing = needComments(run);
    if (!missing.length) return null;
    return 'Mark-complete blocked for ' + run + ': a "why?" comment is required ' +
           'when the score is N, NA-item or NA-agent. Missing on: ' +
           missing.join(', ') + '.';
  }

  var lastBlock = null;
  function onDoneCapture(e) {
    var t = e.target;
    var btn = t && t.closest ? t.closest('button[data-done]') : null;
    if (!btn) return;
    var run = btn.getAttribute('data-done');
    var msg = markCompleteBlocked(run);
    if (msg) {
      lastBlock = { run: run, missing: needComments(run), message: msg };
      e.preventDefault();
      e.stopPropagation();
      if (e.stopImmediatePropagation) e.stopImmediatePropagation();
      scanRequired();
      warnPersistent(msg);
      flash('comment required — see banner', true);
      return;
    }
    lastBlock = null;
    clearWarn();
    setTimeout(function () { save(); submit(true); }, 60);
  }

  /* ---------- 9. wiring ---------- */
  function wireButtons() {
    /* Export: replace the node to drop any pre-existing handler that might
       depend on an artifact runtime, then attach the real Blob download. */
    var ex = $('#export');
    if (ex) {
      var fresh = ex.cloneNode(true);
      ex.parentNode.replaceChild(fresh, ex);
      fresh.addEventListener('click', function () { exportCSV(); });

      if (!$('#submitbtn')) {
        var sb = document.createElement('button');
        sb.type = 'button';
        sb.id = 'submitbtn';
        sb.textContent = 'Submit to organiser';
        sb.className = fresh.className;
        fresh.parentNode.insertBefore(sb, fresh.nextSibling);
      }
    }
    var sub = $('#submitbtn');
    if (sub) {
      if (endpointReady()) {
        sub.disabled = false;
        /* Shift-click forces a full resend. Normally only rows that changed since
           the last verified success go on the wire (see changedRows), which is what
           keeps a 36-run pass at 468 rows instead of 8,658. The escape hatch exists
           for the case where the sheet was reset and the fingerprints are stale. */
        sub.setAttribute('title',
          'Send your marks to the organiser. Only what has changed since your last ' +
          'successful submit is sent. Shift-click to resend everything.');
        sub.addEventListener('click', function (e) {
          var p = submit(false, { force: !!(e && e.shiftKey) });
          if (p && p['catch']) p['catch'](function () {});
        });
      } else {
        sub.disabled = true;
        sub.setAttribute('title',
          'Submit is disabled: no backend endpoint is configured in this build. ' +
          'Use Export CSV and email the file to the organiser.');
      }
    }
  }

  function init(cfg) {
    cfg = cfg || {};
    if (cfg.SLOTS) SLOTS = cfg.SLOTS;
    if (cfg.BUILD) BUILD = cfg.BUILD;
    if (typeof cfg.ENDPOINT === 'string') ENDPOINT = cfg.ENDPOINT;
    if (cfg.PRESCORE_MODE === 'mark' || cfg.PRESCORE_MODE === 'display') {
      PRESCORE_MODE = cfg.PRESCORE_MODE;
    }
    if (inited) return api;
    inited = true;

    var locked = lockReviewer();
    wireButtons();

    document.addEventListener('change', function (e) {
      if (e.target && e.target.name) stamp(e.target.name);
      scanRequired();
      scheduleSave();
    });
    document.addEventListener('input', function (e) {
      var td = e.target && e.target.closest ? e.target.closest('td.sc') : null;
      if (td) {
        var any = $('input[type=radio]', td);
        if (any) stamp(any.name);
      }
      scanRequired();
      scheduleSave();
    });
    /* capture phase: run before the page's own Mark-complete handler so the
       H6 gate can cancel it. Export and Submit are never blocked — a
       reviewer must always be able to get their data out. */
    /* window is the first node in the capture path, so this runs before any
       document-level capture listener the renderer may have registered. */
    global.addEventListener('click', onDoneCapture, true);
    document.addEventListener('click', function (e) {
      if (e.target && e.target.closest && e.target.closest('#rvpick button')) {
        setTimeout(function () { restore(); scanRequired(); }, 30);
      }
    });

    global.addEventListener('beforeunload', function (e) {
      var rv = who();
      if (!rv) return;
      if (!rows(rv).length) return;
      var subd = null;
      try { subd = global.localStorage.getItem(keyFor(rv) + ':submitted'); } catch (err) {}
      if (subd) return;
      e.preventDefault();
      e.returnValue = '';
    });

    if (locked || who()) restore();
    scanRequired();
    return api;
  }

  /* ---------- public surface ---------- */
  var api = {
    init: init,
    who: who,
    rows: rows,
    toCSV: toCSV,
    save: save,
    restore: restore,
    exportCSV: exportCSV,
    submit: submit,
    /* helpers for integration + tests */
    needComments: needComments,
    /* A count of SUGGESTIONS while COMMENT_REQUIRED is false. The name is kept
       because the export shape and the rail both depend on it. */
    needCommentCount: function () { return needCount; },
    commentRequired: function () { return COMMENT_REQUIRED; },
    scanRequired: scanRequired,
    /* Exposed so the page can prompt without inventing its own notifier --
       two notification mechanisms would drift and the reviewer would learn
       to ignore one of them. */
    flash: flash,
    markCompleteBlocked: markCompleteBlocked,
    /* Flags that are on with no text. Reported, never blocking: an empty
       flag is legal and the reader records it as '(filed, no text)'. */
    emptyFlags: function (run) {
      var rv = who(); if (!rv) return [];
      var out = [];
      var panes = run ? [$('.pane[data-item="' + esc(run) + '"]')] : $$('.pane');
      panes.forEach(function (p) {
        if (!p) return;
        var rid = p.getAttribute('data-item');
        var rb = $('.flagrun[data-rv="' + esc(rv) + '"] .flagbox', p);
        var rt = $('.flagrun[data-rv="' + esc(rv) + '"] .flagtext', p);
        if (rb && rb.checked && !txt(rt)) out.push(rid + ' (whole run)');
        $$('table.grid tr[data-code]', p).forEach(function (tr) {
          var td = $('td.sc[data-rv="' + esc(rv) + '"]', tr);
          var fb = td ? $('.flagbox', td) : null;
          if (fb && fb.checked && !txt($('.flagtext', td))) {
            out.push(rid + ' ' + tr.getAttribute('data-code'));
          }
        });
      });
      return out;
    },
    lastSubmit: function () { return lastSubmit; },
    validateRows: validateRows,
    changedRows: function (force) {
      var rv = who();
      return rv ? changedRows(rv, rows(rv), force) : [];
    },
    lastSavedAt: function () { return lastSavedAt; },
    lastBlock: function () { return lastBlock; },
    lastDownload: function () { return lastDownload; },
    timesMap: function () { return times; },
    storageKey: function () { return keyFor(who()); },
    scoreValues: function () { return SCORE_VALUES.slice(0); },
    columns: function () { return COLS.slice(0); },
    config: function () {
      return { SLOTS: SLOTS, BUILD: BUILD, ENDPOINT: ENDPOINT,
               endpointReady: endpointReady() };
    }
  };

  global.DBTransport = api;
})(window);"""

# The seam: rail progress, rail-to-row jumps, the reviewer picker, and the call
# that starts the transport layer once the panes exist.
GLUE_JS = r"""  /* ---- scoring glue -----------------------------------------------------
     The rubric rail was a reference list. Now that the answers live in a grid at
     the bottom of the pane, the rail is also the progress readout and the way to
     get to a row: 13 items over five screens of evidence is otherwise a scroll
     hunt. A dot per item costs no rail height, which the rail's budget requires. */
  var RUBRIC_CODES = ((window.DESIGNBENCH || {}).rubric || []).map(function (r) {
    return r.code;
  });

  function railTargetRow(code) {
    var pn = document.getElementById('pane-' + body.getAttribute('data-local-pane'));
    if (!pn) return null;
    return pn.querySelector('tr[data-code="' + CSS.escape(code) + '"]');
  }

  /* Pre-filled marks, applied AFTER restore so a saved answer always wins.
     `value` is non-null only on DEC-2 (plan captured before execution, mechanically
     true on all 36) and DEC-3 (zero failed calls, on 9 runs) -- both settled by
     counting, so a pre-fill transcribes a fact rather than making a judgement. The
     cell keeps data-prefilled until the reviewer changes it, which is what makes
     "pre-filled" visible and the count honest. */
  var PRESCORE_MODE = (window.DBCONFIG || {}).PRESCORE_MODE === 'mark'
    ? 'mark' : 'display';

  function applyPrescore() {
    var rv = body.getAttribute('data-local-reviewer');
    if (!rv) return 0;
    /* Display mode enters nothing. The renderer withholds data-prefill there, so
       this loop would find nothing anyway -- the early return says so plainly
       rather than relying on an empty query. */
    if (PRESCORE_MODE !== 'mark') return 0;
    var n = 0, wrote = false;
    Array.prototype.forEach.call(
      document.querySelectorAll('td.sc[data-rv="' + rv + '"][data-prefill]'),
      function (td) {
        var want = td.getAttribute('data-prefill');
        if (td.querySelector('input:checked')) {
          /* Already answered, by restore or by hand. Only claim it as pre-filled
             if the standing answer IS the pre-fill and nothing has cleared the mark. */
          if (td.getAttribute('data-prefilled') === '1') n++;
          return;
        }
        var inp = td.querySelector('input[value="' + want + '"]');
        if (!inp) return;
        inp.checked = true;
        td.setAttribute('data-prefilled', '1');
        n++;
        wrote = true;
      });
    /* Save once, not once per cell: 45 saves on load would each rewrite the blob. */
    if (wrote && window.DBTransport) window.DBTransport.save();
    return n;
  }

  /* Green when answered, accent when answered with no note written (advisory only
     since COMMENT_REQUIRED went false; it used to be amber and it used to block),
     hollow when the answer is only the pre-fill. Reads the live DOM rather than the
     saved blob so it cannot disagree with what is on screen. */
  function paintScored() {
    var rv = body.getAttribute('data-local-reviewer');
    var rail = document.querySelector('.rail-l');
    if (!rail) return;
    var pn = document.getElementById('pane-' + body.getAttribute('data-local-pane'));
    var mine = 0, filled = 0;
    Array.prototype.forEach.call(rail.querySelectorAll('.ri'), function (li) {
      li.removeAttribute('data-scored');
      if (!rv || !pn) return;
      var tr = pn.querySelector('tr[data-code="' + CSS.escape(li.dataset.railitem) + '"]');
      var td = tr && tr.querySelector('td.sc[data-rv="' + rv + '"]');
      if (!td) return;
      if (!td.querySelector('input:checked')) return;
      if (td.getAttribute('data-prefilled') === '1') {
        filled++;
        li.setAttribute('data-scored', 'pre');
        return;
      }
      mine++;
      li.setAttribute('data-scored', td.getAttribute('data-needcmt') === '1' ? 'need' : '1');
    });
    var f = document.getElementById('railprog');
    if (f) {
      /* Pre-filled marks are counted separately and never folded into the
         reviewer's own progress, or the page would tell them they had answered two
         items before they had read anything. */
      /* The pre-fill counter exists only in mark mode. In display mode there are
         no pre-fills to distinguish, so the reviewer's progress is simply out of
         the rubric length and the extra clause would be noise. */
      f.innerHTML = rv
        ? '<b>' + mine + '</b> of <b>' + RUBRIC_CODES.length + '</b> answered by you' +
          (PRESCORE_MODE === 'mark' && filled
            ? ' &middot; <span class="rp-pre">' + filled +
              ' pre-filled, confirm or change</span>'
            : '')
        : 'Pick which reviewer you are, top left.';
    }
  }

  /* The moment a reviewer touches a pre-filled cell it stops being pre-filled,
     whatever they choose -- including re-picking the same value, which is an
     explicit confirmation and should read as their answer. */
  document.addEventListener('change', function (e) {
    var td = e.target && e.target.closest && e.target.closest('td.sc');
    if (td && td.hasAttribute('data-prefilled')) td.removeAttribute('data-prefilled');
  }, true);

  document.addEventListener('click', function (e) {
    var li = e.target.closest && e.target.closest('.ri[data-railitem]');
    if (li) {
      var tr = railTargetRow(li.dataset.railitem);
      if (tr) {
        tr.scrollIntoView({ block: 'center', behavior: 'instant' });
        tr.setAttribute('data-flash', '1');
        setTimeout(function () { tr.removeAttribute('data-flash'); }, 900);
        var cm = tr.querySelector('td.sc[data-rv="' +
          (body.getAttribute('data-local-reviewer') || 'R1') + '"] input');
        if (cm && cm.focus) cm.focus();
      }
      return;
    }
    /* The picker is the unlocked path -- an organiser opening the page with no
       ?rv=. Under a lock every other button is disabled, so this is a no-op. */
    var pb = e.target.closest && e.target.closest('#rvpick button');
    if (pb && !pb.disabled) {
      body.setAttribute('data-local-reviewer', pb.dataset.rv);
      Array.prototype.forEach.call(document.querySelectorAll('#rvpick button'),
        function (b) { b.setAttribute('aria-pressed', String(b === pb)); });
      if (window.DBTransport) window.DBTransport.restore();
      applyPrescore();
      paintScored();
      return;
    }
    /* Raw tool identifiers. Swaps each glossed span's text with the identifier
       held in its title, and swaps back -- so nothing is re-derived and the two
       states cannot drift apart. */
    var rawb = e.target.closest && e.target.closest('button[data-raw]');
    if (rawb) {
      var on = !body.hasAttribute('data-local-raw');
      Array.prototype.forEach.call(document.querySelectorAll('.gl'), function (g) {
        var shown = g.textContent, hidden = g.getAttribute('title');
        g.textContent = hidden;
        g.setAttribute('title', shown);
      });
      if (on) body.setAttribute('data-local-raw', '1');
      else body.removeAttribute('data-local-raw');
      rawb.setAttribute('aria-pressed', String(on));
      rawb.textContent = on ? 'glossed tool names' : 'raw tool names';
      return;
    }
    var rvl = e.target.closest && e.target.closest('#reveal');
    if (rvl) {
      var on = body.getAttribute('data-local-reveal') !== '1';
      if (on) body.setAttribute('data-local-reveal', '1');
      else body.removeAttribute('data-local-reveal');
      rvl.setAttribute('aria-pressed', String(on));
    }
  });

  /* Mark-complete. The transport layer owns the H6 gate and registers it on
     `window` in the capture phase, where it calls stopImmediatePropagation on a
     blocked click. This handler is on `document` in the bubble phase, so it only
     ever runs on a click the gate allowed -- which is why the visible "complete"
     badge cannot appear on a run the gate refused. With COMMENT_REQUIRED false
     the gate refuses nothing, so this path is inert -- and correct again the
     moment the flag flips back. */
  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('button[data-done]');
    if (!b) return;
    var rv = body.getAttribute('data-local-reviewer');
    if (!rv) {
      var pf = document.querySelector('#pane-' + CSS.escape(b.dataset.done) +
                                      ' .pickfirst');
      if (pf && pf.scrollIntoView) pf.scrollIntoView({ block: 'center' });
      return;
    }
    var mk = document.querySelector('[data-donemark="' + CSS.escape(b.dataset.done) + '"]');
    if (mk) {
      mk.hidden = false;
      /* data-by carries which slots have finished this run. The transport reads it
         back when it collects `done`, and under a ?rv= lock only ever one slot is
         in there -- but an organiser in Reveal-all can see several. */
      var by = String(mk.getAttribute('data-by') || '');
      if (by.split(' ').indexOf(rv) < 0) {
        mk.setAttribute('data-by', by ? by + ' ' + rv : rv);
      }
    }
    paintComplete();

    /* Prompt, never block. The lead's rule and eng-data's reader agree: an empty
       flag is legal and is recorded as "(filed, no text)", because ticking the box
       and moving on is still signal about the item. So this asks for a line and
       lets the completion stand. */
    if (window.DBTransport && window.DBTransport.emptyFlags) {
      var empty = window.DBTransport.emptyFlags(b.dataset.done);
      if (empty.length) {
        window.DBTransport.flash('marked complete \u2014 ' + empty.length +
          ' flag' + (empty.length === 1 ? '' : 's') + ' with no text (' +
          empty.slice(0, 3).join(', ') + '). A line saying what is wrong makes ' +
          'them actionable; they are kept either way.');
      }
    }
  });

  /* Which runs are finished, in the nav, so 36 tasks do not have to be revisited
     to find out. Read off the donemark badges rather than kept in a second
     variable: the transport unhides them on restore, so this cannot disagree with
     what was actually saved. A separate attribute from the read-state dot, which
     paintDots owns and would otherwise overwrite. */
  function paintComplete() {
    Array.prototype.forEach.call(document.querySelectorAll('.navb'), function (b) {
      var mk = document.querySelector('[data-donemark="' + CSS.escape(b.dataset.go) + '"]');
      if (mk && !mk.hidden) b.setAttribute('data-complete', '1');
      else b.removeAttribute('data-complete');
    });
  }

  /* Deferred, not immediate. Two handlers act on the same event: the transport
     sets data-needcmt on the cell, and this reads it. Registration order decides
     who runs first inside one event, and this block registers before
     DBTransport.init, so a direct call would paint the state as it was BEFORE the
     transport updated it -- the "no note written" dot appeared one
     interaction late. A macrotask always sees the settled DOM.

     The click listener is on `window` in the capture phase and registered before
     the transport's gate, so it still fires on a blocked Mark-complete -- which is
     the click whose whole purpose is to show which item is amber, and the one the
     gate stops from propagating. */
  var pending = null;
  function repaint() {
    if (pending) return;
    pending = setTimeout(function () {
      pending = null;
      paintScored();
      paintComplete();
    }, 0);
  }
  /* ---- the rail's live control ------------------------------------------
     THE ONLY programmatic writer of a scoring mark outside restore and prescore.
     Both the rail buttons and the number keys route through setMark, so there is
     one place that can set an answer and one place to look when one is wrong.

     It writes the CANONICAL radio inside td.sc and dispatches `change`, so
     everything downstream -- autosave, the required-note scan, the rail dots,
     block 6's own display -- behaves exactly as if the reviewer had clicked in
     block 6. Nothing is kept in step by hand. */
  function activeCell(code) {
    var rv = body.getAttribute('data-local-reviewer');
    var pane = document.getElementById('pane-' + body.getAttribute('data-local-pane'));
    if (!rv || !pane) return null;
    var tr = pane.querySelector('tr[data-code="' + CSS.escape(code) + '"]');
    return tr ? tr.querySelector('td.sc[data-rv="' + rv + '"]') : null;
  }

  function setMark(code, value) {
    var td = activeCell(code);
    if (!td) return false;
    var inp = td.querySelector('input[type=radio][value="' + CSS.escape(value) + '"]');
    if (!inp) return false;
    inp.checked = true;
    inp.dispatchEvent(new Event('change', { bubbles: true }));
    return true;
  }

  /* Which item the rail is answering. */
  function railItem() {
    return body.getAttribute('data-local-item') || RUBRIC_CODES[0];
  }

  function railSelect(code, scroll) {
    if (RUBRIC_CODES.indexOf(code) < 0) return;
    body.setAttribute('data-local-item', code);
    Array.prototype.forEach.call(document.querySelectorAll('.rail-l .ri'),
      function (li) {
        if (li.dataset.railitem === code) li.setAttribute('data-live', '1');
        else li.removeAttribute('data-live');
      });
    paintLive();
    if (scroll) {
      var tr = railTargetRow(code);
      if (tr && tr.scrollIntoView) tr.scrollIntoView({ block: 'center', behavior: 'instant' });
    }
  }

  /* Render the control FROM the canonical cell. The rail never holds state of its
     own -- it is a view, so it cannot disagree with what will be exported. */
  function paintLive() {
    var live = document.getElementById('raillive');
    if (!live) return;
    var code = railItem();
    var meta = ((window.DESIGNBENCH || {}).rubric || []).filter(function (r) {
      return r.code === code;
    })[0] || {};
    var cd = live.querySelector('.rl-code'), q = live.querySelector('.rl-q');
    if (cd) cd.textContent = code;
    if (q) q.textContent = meta.label || '';
    var td = activeCell(code);
    var picked = td ? td.querySelector('input[type=radio]:checked') : null;
    Array.prototype.forEach.call(live.querySelectorAll('.rl-b'), function (b) {
      b.setAttribute('aria-pressed',
        String(!!picked && picked.value === b.getAttribute('data-set')));
    });
    var rc = live.querySelector('.rail-cmt');
    var canon = td ? td.querySelector('.cmt') : null;
    if (rc && document.activeElement !== rc) {
      rc.textContent = canon ? canon.textContent : '';
    }
    live.setAttribute('data-need', td && td.getAttribute('data-needcmt') === '1'
      ? '1' : '0');
    live.setAttribute('data-armed', td ? '1' : '0');
  }

  /* Paint each row's three buttons from the canonical mark. The row is a remote,
     so it never holds state of its own: what it shows is read back out of the
     radio it wrote. */
  function paintRows() {
    Array.prototype.forEach.call(document.querySelectorAll('.ri[data-railitem]'),
      function (li) {
        var code = li.getAttribute('data-railitem');
        var td = activeCell(code);
        var picked = td ? td.querySelector('input[type=radio]:checked') : null;
        var v = picked ? picked.value : '';
        Array.prototype.forEach.call(li.querySelectorAll('[data-set]'), function (b) {
          b.setAttribute('aria-pressed', String(b.getAttribute('data-set') === v));
        });
        var na = li.querySelector('[data-na]');
        var isna = v === 'NA-item' || v === 'NA-agent';
        /* An answered NA keeps its reasons on screen: the row must show WHICH of
           the two it is, not just that it is one of them. */
        if (isna) li.setAttribute('data-naopen', '1');
        if (na) {
          na.setAttribute('aria-pressed', String(isna));
          na.setAttribute('aria-expanded',
            String(li.getAttribute('data-naopen') === '1'));
        }
        li.setAttribute('data-answered', v ? '1' : '0');
      });
  }

  document.addEventListener('click', function (e) {
    var t = e.target;
    /* A value button, on a row or in the live control. Both go through setMark,
       so there is still exactly one writer. */
    var vb = t.closest && t.closest('.rq-b[data-set], .rq-s[data-set], .rl-b[data-set]');
    if (vb) {
      var row = vb.closest('.ri[data-railitem]');
      var code = row ? row.getAttribute('data-railitem') : railItem();
      if (row) railSelect(code, false);
      setMark(code, vb.getAttribute('data-set'));
      paintLive(); paintRows();
      return;
    }
    /* The NA toggle. Writes NOTHING -- see the renderer's note. Closing it does
       not clear an answer either; only a value button changes a mark. */
    var nb = t.closest && t.closest('[data-na]');
    if (nb) {
      var li = nb.closest('.ri[data-railitem]');
      if (li) {
        var open = li.getAttribute('data-naopen') === '1';
        li.setAttribute('data-naopen', open ? '0' : '1');
        railSelect(li.getAttribute('data-railitem'), false);
        paintRows();
      }
      return;
    }
    var li2 = t.closest && t.closest('.ri[data-railitem]');
    if (li2) railSelect(li2.dataset.railitem, false);
  });

  /* The rail's comment box writes THROUGH to the canonical `.cmt`. It is named
     `.rail-cmt` precisely so no collector can mistake it for the mark's comment. */
  document.addEventListener('input', function (e) {
    var rc = e.target;
    if (!rc || !rc.classList || !rc.classList.contains('rail-cmt')) return;
    var td = activeCell(railItem());
    var canon = td ? td.querySelector('.cmt') : null;
    if (!canon) return;
    canon.textContent = rc.textContent;
    canon.dispatchEvent(new Event('input', { bubbles: true }));
  });

  /* 1-5 answer, j/k move. Ignored while typing, so a reviewer writing "just a
     note" in a comment box does not silently answer five items. */
  var KEYNUM = ['Y', 'N', 'NA-item', 'NA-agent', 'ABSTAIN'];
  document.addEventListener('keydown', function (e) {
    if (e.metaKey || e.ctrlKey || e.altKey) return;
    var t = e.target, tag = (t.tagName || '').toLowerCase();
    if (tag === 'input' || tag === 'textarea' || t.isContentEditable) return;
    var i = RUBRIC_CODES.indexOf(railItem());
    if (e.key >= '1' && e.key <= '5') {
      if (setMark(railItem(), KEYNUM[+e.key - 1])) {
        paintLive(); paintRows(); e.preventDefault();
      }
    } else if (e.key === 'j') {
      railSelect(RUBRIC_CODES[Math.min(RUBRIC_CODES.length - 1, i + 1)], false);
      e.preventDefault();
    } else if (e.key === 'k') {
      railSelect(RUBRIC_CODES[Math.max(0, i - 1)], false);
      e.preventDefault();
    }
  });

  document.addEventListener('change', paintLive);
  document.addEventListener('change', paintRows);
  document.addEventListener('change', repaint);
  document.addEventListener('input', repaint);
  window.addEventListener('click', repaint, true);

  /* ---- the rail's own scrollbar, made loud ------------------------------
     The rail is pinned, so it is bounded by viewport HEIGHT and it can run out
     of room: a tall topbar, the how-to-judge text switched on, or simply a short
     screen. When that happened in round one the rail grew a scrollbar, VER-1 went
     below the fold, and the reviewer had no way to know. `overflow:auto` is the
     backstop and it stays; what changes is that it can no longer fail quietly.
     Counting the rows rather than the pixels is deliberate -- "2 more items
     below" is a fact a reviewer can act on, where "the panel scrolls" is not. */
  function paintClip() {
    var rail = document.getElementById('rail');
    var box = document.getElementById('railclip');
    var vp = document.getElementById('vpread');
    if (!rail) return;
    var rows = rail.querySelectorAll('.ri');
    /* 4 px, not 0: sub-pixel rounding on a fractional rem makes scrollHeight
       exceed clientHeight by a fraction on a rail that fits perfectly. */
    var over = rail.scrollHeight - rail.clientHeight;
    var floor = rail.scrollTop + rail.clientHeight, n = 0;
    if (over > 4) {
      Array.prototype.forEach.call(rows, function (li) {
        if (li.offsetTop + li.offsetHeight > floor) n++;
      });
    }
    if (box) {
      if (over <= 4) { box.hidden = true; }
      else {
        box.hidden = false;
        box.textContent = n
          ? '▼ ' + n + ' more rubric item' + (n === 1 ? '' : 's') +
            ' below — scroll this panel'
          : '▼ more below — scroll this panel';
      }
    }
    /* The same numbers, in the topbar, where they survive the rail being the
       thing that is broken. Written from this one function so the readout and
       the warning can never disagree. */
    if (vp) {
      var pinned = false;
      try { pinned = getComputedStyle(rail).position === 'fixed'; } catch (e) {}
      /* The narrowest window this browser has ever shown the page. The reviewer
         lost the panel while DRAGGING, which is a state nobody can catch in the
         act and read a number off. This remembers it for them, so one glance
         answers "how narrow do you actually work?" -- the question that decides
         where the floor belongs. */
      var min = window.innerWidth;
      try {
        var was = parseInt(localStorage.getItem('dbrv2.minw'), 10);
        if (was > 0 && was < min) min = was;
        else if (was !== min) localStorage.setItem('dbrv2.minw', String(min));
      } catch (e) {}
      /* Warn BEFORE the cliff, not after it. FLOOR is read from the CSS so the
         number in the warning cannot drift from the number in the cascade. */
      var floorpx = 0;
      try {
        floorpx = parseInt(getComputedStyle(rail).getPropertyValue('--railfloor'), 10) || 0;
      } catch (e) {}
      var near = floorpx && pinned && window.innerWidth < floorpx + 120;
      vp.innerHTML =
        '<b>' + window.innerWidth + '&times;' + window.innerHeight + '</b> \u00b7 ' +
        (pinned
          ? 'panel pinned'
          : '<span class="bad">panel NOT pinned \u2014 it scrolls away</span>') +
        ' \u00b7 ' +
        (over > 4
          ? '<span class="bad">' + n + ' of ' + rows.length + ' items hidden</span>'
          : 'all ' + rows.length + ' items shown') +
        ' \u00b7 narrowest seen <b>' + min + '</b>' +
        (near
          ? '<br><span class="soon">\u25b2 the panel unpins below ' + floorpx +
            ' px \u2014 you are ' + (window.innerWidth - floorpx) + ' px from it</span>'
          : '');
    }
  }

  /* Debounced, and 60 ms rather than a frame: the how-to-judge toggle runs from
     the page's own inline handler and changes the rail's height after this
     listener has already seen the click. */
  var clipT = 0;
  function clipSoon() {
    if (clipT) return;
    clipT = setTimeout(function () { clipT = 0; paintClip(); }, 60);
  }
  window.addEventListener('resize', clipSoon);
  document.addEventListener('click', clipSoon, true);
  document.addEventListener('change', clipSoon);
  var railBox = document.getElementById('rail');
  if (railBox) railBox.addEventListener('scroll', clipSoon);

  /* Start the transport layer last: it queries the panes, the grid and the
     picker, all of which the renderer has already built. */
  if (window.DBTransport) {
    window.DBTransport.init(window.DBCONFIG);
    applyPrescore();
    paintScored();
    paintComplete();
    railSelect(RUBRIC_CODES[0], false);
    paintRows();
    paintClip();
  }"""


if __name__ == "__main__":
    main()
