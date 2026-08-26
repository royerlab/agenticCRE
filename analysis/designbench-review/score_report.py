#!/usr/bin/env python3
"""Read exported reviewer score CSVs and report on them.

    python3 score_report.py mine.csv                    # one reviewer, today
    python3 score_report.py R*.csv                      # the study, later
    python3 score_report.py --meta runs.json R*.csv     # + caveat / pre-score context

Same invocation shape for one file or seven. stdlib only; runs on python 3.6.

WHAT THIS ASSUMES ABOUT THE CSV, because eng-frontend's export is not finished
--------------------------------------------------------------------------------
Columns are resolved BY NAME from the header, never by position, and two shapes are
accepted because two exist in the repo right now:

  * spec 6c, the client export:  slot,name,build,run,item,score,comment,
                                 flag_false_premise,quote,first_touch,last_touch,secs_on_item
  * scores_template.csv, the Sheet upload form:  task,rubric_item,question,how_to_judge,
                                 score,comment,trace_link

`task` and `run` are the same field; so are `rubric_item` and `item`. Anything else in the
header is carried along and ignored, so the frozen 13 plus the audit trio can grow again
without touching this file. If the real export renames `score`, this fails loudly on a
missing column rather than reporting zeroes.

Reviewer identity comes from `slot`, else `name`, else the filename stem — so a template
file with no slot column still works, counted as one anonymous reviewer.

`NOTE` rows are not rubric items. They are collected as free text and excluded from every
count, because scoring 36 note rows as "blank" would report a finished reviewer as a quarter
incomplete.
"""
from __future__ import print_function

import argparse
import csv
import io
import json
import os
import sys
from collections import Counter, OrderedDict

# The six legal values. An unexpected value is an error naming the row, never a silent skip:
# a typo'd score that gets dropped quietly turns into a missing mark, and the completeness
# section would then report the reviewer as unfinished for a reason nobody can see.
LEGAL = ("Y", "N", "NA", "NA-item", "NA-agent", "ABSTAIN")

# ABSTAIN is missing data, not a seventh category. The reviewer guide tells reviewers it
# means "outside my expertise", so folding it into an agreement statistic would score a
# declared non-answer as if it were a judgement.
NOT_A_JUDGEMENT = ("ABSTAIN",)

RUBRIC_ORDER = ["BIO-1", "BIO-2", "BIO-3", "BIO-4a", "BIO-4b", "BIO-5", "BIO-6",
                "DEC-1", "DEC-2", "DEC-3", "DEC-4", "DEC-5", "VER-1"]

# eng-frontend's export carries provenance on a reserved pseudo-run. It uses the frozen
# columns rather than adding any, so it survives a header that grows. The row that matters
# today is PRESCORE_MODE; any other _META item is carried and reported rather than rejected,
# so a second metadata row later does not break this reader the way the first one did.
META_RUN = "_META"
MODE_PRESCORE = "PRESCORE_MODE"
KNOWN_MODES = ("display", "mark")

ALIASES = {"run": ("run", "task"), "item": ("item", "rubric_item"),
           "score": ("score",), "comment": ("comment",), "slot": ("slot",),
           "name": ("name",), "build": ("build",),
           "flag": ("flag_false_premise",)}


class Bad(Exception):
    pass


def resolve(header, path):
    """Map our field names onto whatever this file calls them."""
    lower = {}
    for i, h in enumerate(header or []):
        lower[(h or "").strip().lower()] = i
    out = {}
    for field, names in ALIASES.items():
        for n in names:
            if n in lower:
                out[field] = lower[n]
                break
    for need in ("run", "item", "score"):
        if need not in out:
            raise Bad("%s: no column for %r. Header was: %s"
                      % (path, need, ", ".join(header or [])))
    return out


def read_file(path):
    """-> (reviewer_id, [mark dicts], [note dicts], {meta key: value}).

    Raises Bad with the row number. `_META` rows are provenance, not runs: they are pulled
    out here so they can never reach the run set, the completeness count or the agreement
    computation, which is the same treatment NOTE rows get.
    """
    with io.open(path, "r", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.reader(fh))
    if not rows:
        raise Bad("%s: file is empty" % path)
    col = resolve(rows[0], path)
    marks, notes, slots, meta_rows = [], [], Counter(), {}
    for n, row in enumerate(rows[1:], start=2):
        if not any((c or "").strip() for c in row):
            continue

        def get(field):
            i = col.get(field)
            if i is None or i >= len(row):
                return ""
            return (row[i] or "").strip()

        run, item, score = get("run"), get("item"), get("score")
        if not run:
            raise Bad("%s row %d: no run/task id" % (path, n))
        if run == META_RUN:
            if not item:
                raise Bad("%s row %d: a %s row with no key" % (path, n, META_RUN))
            val = get("comment")
            # Last-wins on a repeated key would silently pick one provenance over another,
            # and provenance is the whole point of the row. Two rows agreeing is harmless;
            # two disagreeing is a broken export and has to say so.
            if item in meta_rows and meta_rows[item] != val:
                raise Bad("%s row %d: %s/%s given twice with different values (%r then %r)"
                          % (path, n, META_RUN, item, meta_rows[item], val))
            meta_rows[item] = val
            continue
        if item.upper() == "NOTE":
            notes.append({"run": run, "text": get("comment"), "row": n})
            continue
        if not item:
            raise Bad("%s row %d: no rubric item id" % (path, n))
        if score and score not in LEGAL:
            raise Bad("%s row %d: score %r is not one of %s (run %s, item %s)"
                      % (path, n, score, "/".join(LEGAL), run, item))
        who = get("slot") or get("name")
        if who:
            slots[who] += 1
        marks.append({"run": run, "item": item, "score": score,
                      "comment": get("comment"), "flag": get("flag"), "row": n,
                      "who": who, "path": path})
    rid = slots.most_common(1)[0][0] if slots else os.path.splitext(
        os.path.basename(path))[0]
    if len(slots) > 1:
        rid = "%s(+%d more in file)" % (slots.most_common(1)[0][0], len(slots) - 1)
    for m in marks:
        m["reviewer"] = m["who"] or rid
    return rid, marks, notes, meta_rows


def load_meta(path):
    """Optional context from runs.json: which runs carry a caveat, and what was pre-filled."""
    if not path or not os.path.exists(path):
        return None
    with io.open(path, "r", encoding="utf-8") as fh:
        try:
            d = json.load(fh)
        except ValueError as e:
            raise Bad("%s is not valid JSON (%s). Pass a runs.json, or omit --meta."
                      % (path, e))
    if not isinstance(d, dict) or "runs" not in d:
        raise Bad("%s has no 'runs' key -- this does not look like runs.json" % path)
    caveat, pre = {}, {}
    for r in d.get("runs") or []:
        oc = r.get("oracle_caveat")
        if oc:
            caveat[r["id"]] = oc.get("group") or "?"
        for code, e in (r.get("prescore") or {}).items():
            if e.get("value"):
                pre[(r["id"], code)] = e["value"]
    return {"runs": [r["id"] for r in d.get("runs") or []],
            "rubric": [x["code"] for x in (d.get("rubric") or [])],
            "caveat": caveat, "prefilled": pre}


# ---------------------------------------------------------------- report sections

def hr(title):
    print("")
    print("=" * 78)
    print(title)
    print("=" * 78)


def completeness(marks, runs, items):
    """First, because the reviewer's first question is 'am I done', and a distribution
    printed over a quarter-empty sheet is misleading rather than merely incomplete."""
    hr("1. COMPLETENESS")
    by_reviewer = OrderedDict()
    for m in marks:
        by_reviewer.setdefault(m["reviewer"], []).append(m)
    total = len(runs) * len(items)
    for who, ms in by_reviewer.items():
        seen = {}
        for m in ms:
            if m["score"]:
                seen[(m["run"], m["item"])] = m["score"]
        filled = len(seen)
        abst = sum(1 for v in seen.values() if v in NOT_A_JUDGEMENT)
        print("")
        print("  reviewer %s: %d of %d marks present (%.0f%%)%s"
              % (who, filled, total, 100.0 * filled / total if total else 0.0,
                 ", %d of them ABSTAIN" % abst if abst else ""))
        unfinished = []
        for r in runs:
            n = sum(1 for it in items if (r, it) in seen)
            if n < len(items):
                unfinished.append((r, n))
        if unfinished:
            print("     unfinished runs (%d of %d):" % (len(unfinished), len(runs)))
            for r, n in unfinished:
                print("        %-5s %2d/%d" % (r, n, len(items)))
        else:
            print("     all %d runs complete" % len(runs))
        blanks = Counter()
        for r in runs:
            for it in items:
                if (r, it) not in seen:
                    blanks[it] += 1
        if blanks:
            print("     items left blank most often:")
            for it, c in sorted(blanks.items(), key=lambda kv: (-kv[1], kv[0]))[:6]:
                print("        %-8s blank on %d run(s)" % (it, c))
        missing_runs = sorted({m["run"] for m in ms} ^ set(runs))
        if missing_runs:
            print("     runs in the rubric but absent from this file: %s"
                  % ", ".join(missing_runs))


def distribution(marks, items, meta):
    """Per item, across runs. An item that cannot discriminate should be visible here
    without anyone having to notice it."""
    hr("2. PER-ITEM DISTRIBUTION")
    print("  %-8s %4s %4s %5s %8s %8s %6s   %s"
          % ("item", "Y", "N", "NA*", "ABSTAIN", "blank", "marks", "note"))
    for it in items:
        ms = [m for m in marks if m["item"] == it]
        c = Counter(m["score"] or "(blank)" for m in ms)
        na = sum(v for k, v in c.items() if k.startswith("NA"))
        scored = sum(v for k, v in c.items() if k != "(blank)")
        vals = {k for k, v in c.items() if v and k != "(blank)"}
        note = ""
        if scored and len(vals) == 1:
            note = "ZERO VARIANCE - every mark is %s" % list(vals)[0]
        pre = ""
        if meta:
            n_pre = sum(1 for m in ms if (m["run"], it) in meta["prefilled"])
            if n_pre:
                pre = " [%d pre-filled]" % n_pre
        print("  %-8s %4d %4d %5d %8d %8d %6d   %s%s"
              % (it, c.get("Y", 0), c.get("N", 0), na, c.get("ABSTAIN", 0),
                 c.get("(blank)", 0), scored, note, pre))
    print("")
    print("  NA* pools NA, NA-item and NA-agent. They are kept apart everywhere it matters;")
    print("  spec 9 H1 counts NA-agent as No for reporting, which this tool does not do")
    print("  silently -- pass --na-agent-as-no if you want that collapse applied.")


def per_run(marks, runs, items, meta):
    hr("3. PER-RUN SUMMARY")
    print("  %-5s %4s %4s %5s %8s %6s %s"
          % ("run", "Y", "N", "NA*", "ABSTAIN", "blank", "N on which items"))
    for r in runs:
        ms = [m for m in marks if m["run"] == r]
        c = Counter(m["score"] or "(blank)" for m in ms)
        na = sum(v for k, v in c.items() if k.startswith("NA"))
        ns = sorted({m["item"] for m in ms if m["score"] == "N"},
                    key=lambda x: RUBRIC_ORDER.index(x) if x in RUBRIC_ORDER else 99)
        tag = ""
        if meta and r in meta["caveat"]:
            tag = "  <- oracle_caveat group %s" % meta["caveat"][r]
        print("  %-5s %4d %4d %5d %8d %6d %s%s"
              % (r, c.get("Y", 0), c.get("N", 0), na, c.get("ABSTAIN", 0),
                 c.get("(blank)", 0), ",".join(ns), tag))
    if meta and meta["caveat"]:
        print("")
        print("  Runs marked oracle_caveat were given a wrong stage list. A cluster of N on")
        print("  BIO-2/BIO-3/BIO-5/VER-1 there may be the tooling, not the agent.")


def prescore_split(marks, meta, modes):
    """A reviewer confirming a pre-filled value is not independent evidence. Lumping those
    in with marks a reviewer actually made would inflate any agreement figure.

    Whether that applies at all depends on the export's PRESCORE_MODE, which is why the
    row eng-frontend added is load-bearing rather than decorative:

      * `mark`    -- the pre-filled value is written into the mark, so an untouched cell
                     exports as a confirmation. Exclude it.
      * `display` -- the value is only shown as guidance and the exported score is whatever
                     the reviewer chose. Every mark is theirs. Excluding would discard real
                     evidence and shrink the agreement base for no reason.
      * unknown   -- exclude, which is the conservative direction (it can only lower the
                     apparent agreement), and say so rather than let it pass as fact.
    """
    hr("4. PRE-FILLED VERSUS REVIEWER-MADE")
    seen = set(v for v in modes.values() if v)
    if seen == set(["display"]):
        print("  Every file is a `display` export: the pre-filled value was shown as")
        print("  guidance but never written into a mark, so all %d marks are the reviewer's"
              % len(marks))
        print("  own. Nothing is excluded from the agreement statistics below.")
        return set()
    if not meta:
        print("  No --meta runs.json given, so pre-filled marks cannot be separated.")
        print("  Agreement figures below therefore include DEC-2 and DEC-3 confirmations.")
        return set()
    pre_cells = set(meta["prefilled"].keys())
    touched = Counter()
    changed = []
    for m in marks:
        key = (m["run"], m["item"])
        if key in pre_cells and m["score"]:
            touched[m["item"]] += 1
            if m["score"] != meta["prefilled"][key]:
                changed.append((m["reviewer"], m["run"], m["item"],
                                meta["prefilled"][key], m["score"]))
    print("  Cells shipped with a pre-filled value: %d" % len(pre_cells))
    for it, c in sorted(touched.items()):
        print("     %-8s %d mark(s) sit on a pre-filled cell" % (it, c))
    if changed:
        print("")
        print("  Reviewers who OVERRODE a pre-filled value (%d) -- these are real findings:"
              % len(changed))
        for who, r, it, was, now in changed:
            print("     %s  %s/%s  pre-filled %s -> marked %s" % (who, r, it, was, now))
    else:
        print("")
        print("  No pre-filled value was overridden.")
    print("")
    if seen == set(["mark"]):
        print("  Mode is `mark`, so an untouched cell exported as a confirmation.")
    elif not seen:
        print("  Mode is NOT RECORDED in any file, so this tool cannot tell a confirmation")
        print("  from a reviewer's own mark. Excluding is the conservative choice -- it can")
        print("  only lower the apparent agreement, never raise it -- but it is a choice,")
        print("  not a fact about the data.")
    print("  These cells are EXCLUDED from the agreement statistics below.")
    return pre_cells


def agreement(marks, runs, items, meta, pre_cells, anchor, collapse, mode_conflict):
    hr("5. AGREEMENT")
    if mode_conflict:
        print("  REFUSED. The files given were exported in different prescore modes (see")
        print("  section 0). A `display` mark is a reviewer's judgement; a `mark` mark may")
        print("  be an untouched pre-fill. Comparing them measures the build, not the")
        print("  reviewers, and the resulting number would be well-formed and wrong.")
        print("")
        print("  Re-run with one mode at a time. Everything above this line is unaffected:")
        print("  completeness, distributions and per-run summaries do not compare files.")
        return
    reviewers = sorted({m["reviewer"] for m in marks})
    if len(reviewers) < 2:
        print("  One reviewer (%s). Agreement needs at least two, so nothing to compute."
              % reviewers[0] if reviewers else "  No reviewers found.")
        print("  Re-run with several exported files to get this section.")
        return

    def val(s):
        if collapse and s == "NA-agent":
            return "N"
        return s

    cell = {}
    for m in marks:
        if not m["score"]:
            continue
        if (m["run"], m["item"]) in pre_cells:
            continue
        cell.setdefault((m["run"], m["item"]), {})[m["reviewer"]] = val(m["score"])

    print("  reviewers: %s" % ", ".join(reviewers))
    print("")
    print("  Per (run, item), only cells scored by 2 or more reviewers:")
    disagree = []
    n_cells = 0
    for key in sorted(cell.keys()):
        v = cell[key]
        judged = dict((k, x) for k, x in v.items() if x not in NOT_A_JUDGEMENT)
        if len(judged) < 2:
            continue
        n_cells += 1
        c = Counter(judged.values())
        if len(c) > 1:
            disagree.append((key, c, len(judged)))
    print("     %d cells have 2+ judgements; %d of them disagree" % (n_cells, len(disagree)))
    if disagree:
        print("")
        print("  Disagreements, worst first (a split down the middle ranks above a lone"
              " dissenter):")
        def spread(entry):
            c = entry[1]
            top = c.most_common(1)[0][1]
            return (top / float(entry[2]), -entry[2])
        for key, c, n in sorted(disagree, key=spread)[:25]:
            desc = ", ".join("%d %s" % (v, k) for k, v in
                             sorted(c.items(), key=lambda kv: (-kv[1], kv[0])))
            tag = ""
            if meta and key[0] in meta["caveat"]:
                tag = "  [caveat %s]" % meta["caveat"][key[0]]
            print("     %-5s %-8s  %s%s" % (key[0], key[1], desc, tag))
        if len(disagree) > 25:
            print("     ... and %d more" % (len(disagree) - 25))

    # ---- kappa, on the anchor set and only where an item has variance -------------
    print("")
    complete = [k for k in cell
                if len([1 for x in cell[k].values() if x not in NOT_A_JUDGEMENT])
                == len(reviewers)]
    anchor_runs = sorted({k[0] for k in complete}) if anchor is None else sorted(anchor)
    # Reasons are tracked per item and all of them printed. An item silently missing from
    # the kappa list is indistinguishable from one that scored badly.
    zero_var, eligible, excluded = [], [], []
    all_scored = {}
    for m in marks:
        if m["score"] and m["score"] not in NOT_A_JUDGEMENT:
            all_scored.setdefault(m["item"], set()).add(m["score"])
    for it in items:
        vals = set()
        for k in cell:
            if k[1] != it or k[0] not in anchor_runs:
                continue
            vals |= set(x for x in cell[k].values() if x not in NOT_A_JUDGEMENT)
        if not vals:
            raw = all_scored.get(it, set())
            if raw and len(raw) == 1:
                # dropped before the variance test could see it, but the reviewer still
                # needs to know the item cannot discriminate
                zero_var.append(it)
                excluded.append((it, "every mark is %s, and all its cells are pre-filled"
                                 % list(raw)[0]))
            elif not raw:
                excluded.append((it, "no judgements at all (all blank or ABSTAIN)"))
            else:
                excluded.append((it, "no cell had 2+ judgements on the anchor set"))
            continue
        if len(vals) == 1:
            zero_var.append(it)
            excluded.append((it, "zero variance: every mark is %s" % list(vals)[0]))
        else:
            eligible.append(it)

    print("  Kappa scope: %d anchor run(s) where every reviewer scored the same cells%s"
          % (len(anchor_runs), " (given via --anchor)" if anchor is not None else
             " (derived: the runs with complete overlap)"))
    if zero_var:
        print("")
        print("  REFUSING to compute kappa for %d item(s) with ZERO VARIANCE: %s"
              % (len(zero_var), ", ".join(zero_var)))
        print("  Every reviewer gave the same value, so agreement is undefined: the")
        print("  correction for chance divides by zero. Implementations variously return 0,")
        print("  NaN, or 1 for this, all of them meaningless. A number here would say")
        print("  'the reviewers disagree completely' or 'perfectly' at random.")
        print("  This is a fact about the ITEM, not about the reviewers.")
    if excluded:
        print("")
        print("  Items with NO kappa, and why (%d of %d):" % (len(excluded), len(items)))
        for it, why in excluded:
            print("     %-8s %s" % (it, why))
    if not eligible:
        print("")
        print("  No item has variance on the anchor set, so no kappa is computed at all.")
        return
    print("")
    print("  Fleiss kappa, per item, on anchor runs with variance:")
    for it in eligible:
        subj = []
        for k in sorted(cell):
            if k[1] != it or k[0] not in anchor_runs:
                continue
            vs = [x for x in cell[k].values() if x not in NOT_A_JUDGEMENT]
            if len(vs) == len(reviewers):
                subj.append(Counter(vs))
        k_val, why = fleiss(subj, len(reviewers))
        if k_val is None:
            print("     %-8s  not computed: %s" % (it, why))
        else:
            print("     %-8s  kappa %6.3f   (%d subjects x %d raters)"
                  % (it, k_val, len(subj), len(reviewers)))
    print("")
    print("  Cells where a reviewer ABSTAINed are dropped, not counted as a category:")
    print("  abstain is declared missing data, so scoring it would treat a non-answer as a")
    print("  judgement.")


def fleiss(subjects, n_raters):
    """Fleiss' kappa. Returns (value, reason_if_none).

    Refuses rather than returning a number when the chance-correction denominator is zero,
    which is exactly the zero-variance case.
    """
    N = len(subjects)
    if N < 2:
        return None, "fewer than 2 subjects"
    if n_raters < 2:
        return None, "fewer than 2 raters"
    # Check raggedness BEFORE the category count. Ordered the other way, a ragged input
    # gets reported as "zero variance", which is a different and much more interesting
    # finding -- a wrong reason for refusing is as misleading as a wrong number.
    for s in subjects:
        tot = sum(s.values())
        if tot != n_raters:
            return None, "ragged rater counts (%d vs %d)" % (tot, n_raters)
    cats = sorted({c for s in subjects for c in s})
    if len(cats) < 2:
        return None, "only one category present (zero variance)"
    p_bar = 0.0
    for s in subjects:
        tot = sum(s.values())
        p_bar += (sum(v * v for v in s.values()) - tot) / float(tot * (tot - 1))
    p_bar /= N
    p_e = 0.0
    for c in cats:
        pj = sum(s.get(c, 0) for s in subjects) / float(N * n_raters)
        p_e += pj * pj
    if abs(1.0 - p_e) < 1e-12:
        return None, "chance agreement is 1.0, kappa undefined"
    return (p_bar - p_e) / (1.0 - p_e), None


def notes_section(notes, marks):
    hr("6. FREE TEXT AND FALSE-PREMISE FLAGS")
    flagged = sorted({m["run"] for m in marks if (m["flag"] or "").strip()})
    print("  Runs flagged as resting on a false premise: %s"
          % (", ".join(flagged) if flagged else "none"))
    filled = [n for n in notes if (n["text"] or "").strip()]
    print("  Note rows with text: %d of %d" % (len(filled), len(notes)))
    for n in filled[:15]:
        print("     %-5s %s" % (n["run"], n["text"][:96]))
    if len(filled) > 15:
        print("     ... and %d more" % (len(filled) - 15))


def main(argv=None):
    ap = argparse.ArgumentParser(description="Report on exported reviewer score CSVs.")
    ap.add_argument("csv", nargs="+", help="one or more exported CSV files")
    ap.add_argument("--meta", default=None,
                    help="runs.json, for oracle_caveat and pre-score context")
    ap.add_argument("--anchor", default=None,
                    help="comma-separated run ids to compute kappa on "
                         "(default: runs every reviewer scored)")
    # One name only. Two names for one flag is how "NA" versus "NA-agent" started, and this
    # name says what it does rather than that something is combined.
    ap.add_argument("--na-agent-as-no", action="store_true",
                    help="apply spec 9 H1: treat NA-agent as No in agreement. "
                         "OFF by default -- turning it on makes the nine zero-failure runs "
                         "score No on DEC-3, which is a decision for the user, not a default")
    a = ap.parse_args(argv)

    meta_path = a.meta
    if meta_path is None:
        guess = os.path.join(os.path.dirname(os.path.abspath(a.csv[0])), "runs.json")
        if os.path.exists(guess):
            meta_path = guess
    try:
        meta = load_meta(meta_path)
        all_marks, all_notes, per_file = [], [], []
        for p in a.csv:
            rid, marks, notes, mrows = read_file(p)
            per_file.append((p, rid, len(marks), len(notes), mrows))
            all_marks.extend(marks)
            all_notes.extend(notes)
    except Bad as e:
        print("ERROR: %s" % e, file=sys.stderr)
        return 2

    runs = meta["runs"] if meta else sorted({m["run"] for m in all_marks})
    items = [i for i in (meta["rubric"] if meta else RUBRIC_ORDER)] or RUBRIC_ORDER
    # _META never reaches here -- it is filtered during parsing -- so the strict check
    # below still fires on any genuinely unknown item. That strictness is what caught the
    # PRESCORE_MODE row in the first place, so it stays.
    extra = sorted({m["item"] for m in all_marks} - set(items))
    if extra:
        print("ERROR: items present in the CSV but not in the rubric: %s"
              % ", ".join(extra), file=sys.stderr)
        return 2

    hr("0. INPUT")
    modes = {}
    other_meta = {}
    for p, rid, nm, nn, mrows in per_file:
        mode = (mrows.get(MODE_PRESCORE) or "").strip()
        modes[p] = mode or None
        shown = mode if mode else "mode not recorded"
        if mode and mode not in KNOWN_MODES:
            shown = "%s (UNRECOGNISED -- expected %s)" % (mode, " or ".join(KNOWN_MODES))
        print("  %-34s reviewer %-6s %4d marks, %d notes | prescore: %s"
              % (os.path.basename(p), rid, nm, nn, shown))
        for k, v in mrows.items():
            if k != MODE_PRESCORE:
                other_meta[k] = v
    if other_meta:
        print("  other %s keys carried but not interpreted: %s"
              % (META_RUN, ", ".join("%s=%s" % kv for kv in sorted(other_meta.items()))))
    distinct = set(v for v in modes.values() if v)
    unrecorded = [p for p, v in modes.items() if not v]
    mode_conflict = len(distinct) > 1
    if unrecorded:
        print("")
        print("  %d file(s) carry no %s row, so their provenance is unknown. Nothing is"
              % (len(unrecorded), META_RUN))
        print("  assumed from the filename: they are treated as \"mode not recorded\".")
    print("  rubric: %d items | run set: %d runs | metadata: %s"
          % (len(items), len(runs), meta_path if meta else "none"))
    if mode_conflict:
        print("")
        print("  " + "!" * 74)
        print("  PRESCORE MODE CONFLICT across the files given: %s"
              % ", ".join(sorted(distinct)))
        for p, v in sorted(modes.items()):
            print("     %-40s %s" % (os.path.basename(p), v or "not recorded"))
        print("  A `display` export contains only the reviewer's own marks. A `mark` export")
        print("  contains up to 45 confirmations of a pre-filled value. Those are not the")
        print("  same kind of evidence, so agreement across them would compare a judgement")
        print("  against a default. Agreement is REFUSED below, for the same reason a kappa")
        print("  is refused on zero variance: the number would be well-formed and wrong.")
        print("  Re-run with one mode at a time.")
        print("  " + "!" * 74)

    completeness(all_marks, runs, items)
    distribution(all_marks, items, meta)
    per_run(all_marks, runs, items, meta)
    pre_cells = prescore_split(all_marks, meta, modes)
    anchor = None
    if a.anchor:
        anchor = [x.strip() for x in a.anchor.split(",") if x.strip()]
    agreement(all_marks, runs, items, meta, pre_cells, anchor, a.na_agent_as_no,
              mode_conflict)
    notes_section(all_notes, all_marks)
    print("")
    return 0


if __name__ == "__main__":
    sys.exit(main())
