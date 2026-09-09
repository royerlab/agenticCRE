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
import glob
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

RUBRIC_ORDER = ["BIO-1", "BIO-2", "BIO-3", "BIO-4", "BIO-5", "BIO-6", "BIO-7", "DEC-1",
                "DEC-2", "DEC-3", "DEC-4", "DEC-5", "DEC-6", "DEC-7", "VER-1"]

# eng-frontend's export carries provenance on a reserved pseudo-run. It uses the frozen
# columns rather than adding any, so it survives a header that grows. The row that matters
# today is PRESCORE_MODE; any other _META item is carried and reported rather than rejected,
# so a second metadata row later does not break this reader the way the first one did.
# Instrument feedback, agreed with eng-frontend before either side wrote code. A flag says
# "the instrument is at fault" -- a badly-worded item, evidence that does not support
# answering it, a rendering that misleads. It is NOT a judgement about the run, so it never
# becomes a mark and never reaches a count that means something else.
#
# The discriminator lives in `item` because `item` is the only field this reader dispatches
# on and six consumers key on it. A marker in any other column would have to be re-checked
# in all six, and a missed one would silently count a flag as a score on that item.
FLAG_RUN = "FLAG"            # per-run flag
FLAG_PREFIX = "FLAG:"        # per-item flag: FLAG:<rubric code>


def flag_item_set(codes):
    """The 14 exact strings that are flags. EXACT MEMBERSHIP, never a prefix test.

    eng-frontend's argument, and it is right: `item.startswith("FLAG")` would also swallow a
    future rubric code beginning with those letters, and would silently accept a malformed
    `FLAG:BIO-99` that ought to fail the rubric gate loudly. A prefix of the truth is not the
    truth. Building the set from the live rubric rather than a literal also means a code
    added to the rubric cannot leave this stale.
    """
    return set([FLAG_RUN]) | set(FLAG_PREFIX + c for c in codes)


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


def read_file(path, valid_flags):
    """-> (reviewer_id, [mark dicts], [note dicts], {meta key: value}, [flag dicts]).

    Raises Bad with the row number. `_META` rows are provenance, not runs: they are pulled
    out here so they can never reach the run set, the completeness count or the agreement
    computation, which is the same treatment NOTE rows get.
    """
    with io.open(path, "r", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.reader(fh))
    if not rows:
        raise Bad("%s: file is empty" % path)
    col = resolve(rows[0], path)
    marks, notes, slots, meta_rows, flags = [], [], Counter(), {}, []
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
        if item in valid_flags:
            # `startswith` here only SPLITS a string already proven to be an exact member;
            # it never decides membership. Keep those two uses apart.
            code = item[len(FLAG_PREFIX):] if item.startswith(FLAG_PREFIX) else None
            flags.append({"run": run, "code": code, "text": get("comment"),
                          "row": n, "who": get("name") or get("slot"), "path": path})
            continue
        if not item:
            raise Bad("%s row %d: no rubric item id" % (path, n))
        if score and score not in LEGAL:
            raise Bad("%s row %d: score %r is not one of %s (run %s, item %s)"
                      % (path, n, score, "/".join(LEGAL), run, item))
        # Name first. The slot is R1 for everybody now, so keying identity on
        # it merged every reviewer into one: two files disagreeing on a cell came
        # back as a single reviewer holding both answers, with no warning.
        who = get("name") or get("slot")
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
    for f in flags:
        f["reviewer"] = f["who"] or rid
    return rid, marks, notes, meta_rows, flags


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
    kind = "display" if seen == set(["display"]) else ("mark" if seen == set(["mark"])
                                                       else "unknown")
    if kind == "display":
        print("  Every file is a `display` export: the pre-filled value was shown as")
        print("  guidance but never written into a mark, so all %d marks are the reviewer's"
              % len(marks))
        print("  own work and none is discarded.")
        print("")
        print("  They are still reported APART from the headline agreement below. A mark a")
        print("  reviewer authored after being shown a suggested answer is real work, but")
        print("  it is not independent evidence of agreement -- every reviewer saw the same")
        print("  suggestion, so the anchoring does not cancel out between them.")
    if not meta:
        print("  " + "!" * 74)
        print("  NO --meta runs.json GIVEN, so the anchored cell set cannot be derived.")
        print("  The anchor is a property of the CORPUS -- the cells carrying a prescore")
        print("  value, which the reviewer was SHOWN in both display and mark mode -- not")
        print("  of the export. Without runs.json this tool cannot tell which cells those")
        print("  are, and it will NOT report an empty anchored bucket: an empty bucket is")
        print("  indistinguishable from a correct one, and would put every anchored cell")
        print("  into the headline, inflating it by exactly the anchoring the split exists")
        print("  to separate. The split is REFUSED below instead.")
        print("")
        print("  Re-run with:  --meta runs.json")
        print("  " + "!" * 74)
        return set(), kind, False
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
    if kind == "mark":
        print("  Mode is `mark`, so an untouched cell exported as a confirmation. These")
        print("  cells are EXCLUDED from the agreement statistics below.")
    elif kind == "display":
        print("  Mode is `display`. These cells are reported as their own bucket below,")
        print("  never pooled into the headline figure.")
    else:
        print("  Mode is NOT RECORDED in any file, so this tool cannot tell a confirmation")
        print("  from a reviewer's own mark. Excluding is the conservative choice -- it can")
        print("  only lower the apparent agreement, never raise it -- but it is a choice,")
        print("  not a fact about the data.")
    return pre_cells, kind, True


def _agreement_block(label, cell, items, reviewers, anchor, meta, why_note):
    """One agreement report over one bucket of cells. Called twice: unanchored, then
    anchored. Kept separate rather than pooled -- see `agreement`."""
    print("")
    print("  " + "-" * 74)
    print("  %s" % label)
    if why_note:
        for line in why_note:
            print("  %s" % line)
    print("  " + "-" * 74)
    if not cell:
        print("     no cells in this bucket")
        return

    disagree, n_cells = [], 0
    for key in sorted(cell.keys()):
        judged = dict((k, x) for k, x in cell[key].items() if x not in NOT_A_JUDGEMENT)
        if len(judged) < 2:
            continue
        n_cells += 1
        c = Counter(judged.values())
        if len(c) > 1:
            disagree.append((key, c, len(judged)))
    print("     %d cells have 2+ judgements; %d of them disagree" % (n_cells, len(disagree)))
    if disagree:
        print("")
        print("     Disagreements, worst first (an even split ranks above a lone dissenter):")

        def spread(entry):
            return (entry[1].most_common(1)[0][1] / float(entry[2]), -entry[2])

        for key, c, n in sorted(disagree, key=spread)[:25]:
            desc = ", ".join("%d %s" % (v, k) for k, v in
                             sorted(c.items(), key=lambda kv: (-kv[1], kv[0])))
            tag = ""
            if meta and key[0] in meta["caveat"]:
                tag = "  [caveat %s]" % meta["caveat"][key[0]]
            print("        %-5s %-8s  %s%s" % (key[0], key[1], desc, tag))
        if len(disagree) > 25:
            print("        ... and %d more" % (len(disagree) - 25))

    complete = [k for k in cell
                if len([1 for x in cell[k].values() if x not in NOT_A_JUDGEMENT])
                == len(reviewers)]
    anchor_runs = sorted({k[0] for k in complete}) if anchor is None else sorted(anchor)
    zero_var, eligible, excluded = [], [], []
    present = sorted({k[1] for k in cell})
    for it in [i for i in items if i in present]:
        vals = set()
        for k in cell:
            if k[1] != it or k[0] not in anchor_runs:
                continue
            vals |= set(x for x in cell[k].values() if x not in NOT_A_JUDGEMENT)
        if not vals:
            excluded.append((it, "no cell had 2+ judgements on the anchor set"))
        elif len(vals) == 1:
            zero_var.append(it)
            excluded.append((it, "zero variance: every mark is %s" % list(vals)[0]))
        else:
            eligible.append(it)

    print("")
    print("     Kappa scope: %d anchor run(s)%s" % (len(anchor_runs),
          " (given via --anchor)" if anchor is not None else
          " (derived: the runs with complete overlap)"))
    if zero_var:
        print("")
        print("     REFUSING kappa for %d item(s) with ZERO VARIANCE: %s"
              % (len(zero_var), ", ".join(zero_var)))
        print("     Every reviewer gave the same value, so agreement is undefined: the")
        print("     chance correction divides by zero. Implementations variously return 0,")
        print("     NaN or 1, all meaningless. This is a fact about the ITEM.")
    if excluded:
        print("")
        print("     Items with NO kappa, and why:")
        for it, why in excluded:
            print("        %-8s %s" % (it, why))
    if not eligible:
        print("")
        print("     No item in this bucket has variance, so no kappa is computed.")
        return
    print("")
    print("     Fleiss kappa, per item:")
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
            print("        %-8s  not computed: %s" % (it, why))
        else:
            print("        %-8s  kappa %6.3f   (%d subjects x %d raters)"
                  % (it, k_val, len(subj), len(reviewers)))


def agreement(marks, runs, items, meta, pre_cells, anchor, collapse, mode_conflict,
              mode_kind, anchor_known):
    """Agreement, reported as two buckets that are never pooled into one number.

    The distinction the split exists for: "the reviewer authored this mark" and "this mark
    is independent evidence of agreement" are different claims, and kappa depends on the
    second. In `display` mode every reviewer is shown the same suggested answer -- "counting
    gives NA-agent" -- before answering. When two of them then write NA-agent, part of what
    their agreement measures is the shared suggestion rather than two judgements arriving
    independently at the same place. The anchor is common to every reviewer, so it does not
    cancel out; it pushes agreement up systematically on exactly the items carrying it.

    So the anchored items are neither discarded (the marks are real work) nor pooled into
    the headline (they are not the same kind of evidence). They are reported apart.
    """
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
              % (reviewers[0] if reviewers else "none"))
        print("  Re-run with several exported files to get this section.")
        return

    def val(s):
        return "N" if (collapse and s == "NA-agent") else s

    unanchored, anchored = {}, {}
    for m in marks:
        if not m["score"]:
            continue
        key = (m["run"], m["item"])
        bucket = anchored if key in pre_cells else unanchored
        bucket.setdefault(key, {})[m["reviewer"]] = val(m["score"])

    print("  reviewers: %s" % ", ".join(reviewers))
    if not anchor_known:
        print("")
        print("  SPLIT REFUSED: without --meta the anchored cells cannot be identified, so")
        print("  a headline figure here would silently include them. No agreement number is")
        print("  printed. Everything above this section is unaffected.")
        return
    anchored_items = sorted({k[1] for k in pre_cells}) if pre_cells else []

    _agreement_block("HEADLINE - unanchored items (no pre-filled value was shown)",
                     unanchored, items, reviewers, anchor, meta, None)

    # The split is per CELL, not per item: DEC-3 carries a pre-fill on the nine
    # zero-failure runs and nothing on the other 27, so it legitimately appears in BOTH
    # buckets with different cells in each. Say so, or the label reads as though the whole
    # item were anchored.
    label = "ANCHORED cells%s" % ((" - %d cells on %s" % (len(pre_cells),
                                   ", ".join(anchored_items))) if anchored_items else "")
    if anchored_items and mode_kind == "display":
        label += " (an item can appear in both buckets: the anchor is per cell)"
    if mode_kind == "display":
        _agreement_block(
            label, anchored, items, reviewers, anchor, meta,
            ["Reported apart, never pooled into the headline: every reviewer was shown the",
             "same suggested answer before answering, so agreement here is not independent",
             "evidence. Expect it to run high for that reason alone."])
    else:
        print("")
        print("  " + "-" * 74)
        print("  %s" % label)
        print("  " + "-" * 74)
        if mode_kind == "mark":
            print("     EXCLUDED, not empty. Mode is `mark`, so an untouched cell exported")
            print("     as a confirmation of the pre-filled value rather than as a")
            print("     judgement. %d cell(s) were set aside." % len(pre_cells))
        else:
            print("     EXCLUDED, not empty. The prescore mode is not recorded, so a")
            print("     confirmation cannot be told from a reviewer's own mark. %d cell(s)"
                  % len(pre_cells))
            print("     were set aside. That is the conservative direction -- it can only")
            print("     lower apparent agreement, never raise it -- but it is a choice.")
        print("     No number is printed here, because a number would imply these marks")
        print("     were compared and they were not.")

    print("")
    print("  Cells where a reviewer ABSTAINed are dropped throughout, not counted as a")
    print("  category: abstain is declared missing data, so scoring it would treat a")
    print("  non-answer as a judgement.")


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


def uncommented_section(marks):
    """Marks that carry no comment where one is load-bearing.

    The page's comment gate is advisory as of the current build (`COMMENT_REQUIRED = false`),
    so a reviewer can leave N or either n/a bare. That is a legitimate product decision, but
    it has a measurable cost this report should show rather than leave to be discovered at
    analysis time:

      * on **n/a agent**, the comment is the ONLY record of whether the trigger was absent
        because the run behaved well or because it fell short. The reviewer guide says so.
        A bare n/a agent forces the "count it as No?" decision to be made blind.
      * on **N**, it is the only thing that separates a real disagreement from a misread item.

    Counted, not enforced. The tool has no business refusing a reviewer's mark.
    """
    hr("8. MARKS WITH NO COMMENT, WHERE THE COMMENT CARRIES THE MEANING")
    need = ("N", "NA-item", "NA-agent")
    bare = [m for m in marks if m["score"] in need and not (m["comment"] or "").strip()]
    have = [m for m in marks if m["score"] in need and (m["comment"] or "").strip()]
    total = len(bare) + len(have)
    if not total:
        print("  No N or n/a marks in this set.")
        return
    print("  %d of %d N / n/a marks carry no comment (%.0f%%)."
          % (len(bare), total, 100.0 * len(bare) / total))
    if not bare:
        print("  Nothing to chase.")
        return
    by = Counter(m["score"] for m in bare)
    for v in need:
        if by.get(v):
            print("     %-9s %d bare" % (v, by[v]))
    if by.get("NA-agent"):
        print("")
        print("  The %d bare **n/a agent** marks are the costly ones: nothing in the data"
              % by["NA-agent"])
        print("  now distinguishes \"nothing to measure, and rightly so\" from \"should have")
        print("  done it and did not\". That distinction is what someone deciding whether to")
        print("  count n/a agent as No needs, and it is not recoverable from the score.")
    worst = Counter((m["run"], m["item"]) for m in bare)
    per_item = Counter(m["item"] for m in bare)
    print("")
    print("  bare by item: %s"
          % ", ".join("%s %d" % (k, v) for k, v in
                      sorted(per_item.items(), key=lambda kv: (-kv[1], kv[0]))[:8]))
    print("")
    print("  This section COUNTS and does not enforce. The page does not require a comment")
    print("  and neither does this tool -- a reviewer's mark is theirs. The number is here")
    print("  so the cost of that choice is visible now rather than at analysis time, and it")
    print("  is NOT a quality score for the reviewer: use it to decide which cells are")
    print("  worth going back to.")


def flags_section(flags, runs, items):
    """Their own section, because they are the point of this round.

    Deliberately NOT summarised as a rate. A flag is qualitative and per-instance; the
    moment it carries a denominator someone reports "3.2 flags per run" as though that
    measured something, and a reviewer who writes carefully starts to look more critical
    than one who does not. Composition only: how many, on what.
    """
    hr("7. INSTRUMENT FEEDBACK (flags)")
    if not flags:
        print("  None filed. This section is about the rubric and the page, not the runs,")
        print("  so an empty one means nobody found the instrument at fault -- or nobody")
        print("  used the control.")
        return
    per_item = OrderedDict()
    per_run = OrderedDict()
    blank = 0
    for f in flags:
        key = f["code"] or "(whole run)"
        per_item.setdefault(key, []).append(f)
        per_run.setdefault(f["run"], []).append(f)
        if not (f["text"] or "").strip():
            blank += 1
    print("  %d flag(s) filed by %d reviewer(s), on %d run(s), across %d item(s)%s."
          % (len(flags), len({f["reviewer"] for f in flags}), len(per_run),
             len([k for k in per_item if k != "(whole run)"]),
             ", %d with no text" % blank if blank else ""))
    unknown = sorted({f["run"] for f in flags} - set(runs))
    if unknown:
        print("  flagged runs not in the run set: %s" % ", ".join(unknown))

    print("")
    print("  BY RUBRIC ITEM -- a cluster here is a finding about the item, not the runs:")
    order = [i for i in items if i in per_item] + \
            [k for k in per_item if k not in items]
    for code in order:
        fs = per_item[code]
        print("     %-12s %d flag(s) on %s"
              % (code, len(fs), ", ".join(sorted({f["run"] for f in fs}))))
        for f in fs:
            txt = (f["text"] or "").strip()
            print("        %-5s %s" % (f["run"], txt if txt else "(filed, no text)"))

    print("")
    print("  BY RUN:")
    for run in [r for r in runs if r in per_run] + \
               [r for r in per_run if r not in runs]:
        fs = per_run[run]
        print("     %-5s %d: %s" % (run, len(fs),
              ", ".join(f["code"] or "whole run" for f in fs)))


def _peek_build(paths):
    """The build the scorecards say they came from, or None.

    Every exported row carries it, so the scorecards themselves name the
    corpus they were graded against. Reading it here is what stops a run3
    export being scored against run4 metadata.
    """
    for p in paths:
        try:
            with io.open(p, encoding="utf-8-sig", newline="") as f:
                for row in csv.DictReader(f):
                    b = (row.get("build") or "").strip()
                    if b:
                        return b
        except Exception:
            continue
    return None


def _find_meta(csv_paths):
    """Locate runs-<build>.json for these scorecards, or explain why not."""
    dirs = []
    for d in [os.path.dirname(os.path.abspath(csv_paths[0])),
              os.path.dirname(os.path.abspath(__file__))]:
        if d not in dirs:
            dirs.append(d)
        up = os.path.dirname(d)          # scorecards usually sit in testrun/inbox/
        if up and up not in dirs:
            dirs.append(up)
        up2 = os.path.dirname(up) if up else ""
        if up2 and up2 not in dirs:
            dirs.append(up2)

    build = _peek_build(csv_paths)
    if build:
        for d in dirs:
            hit = os.path.join(d, "runs-%s.json" % build)
            if os.path.exists(hit):
                return hit
        raise Bad("these scorecards say build %s, but runs-%s.json is not "
                  "beside them or beside this script.\n"
                  "  Rebuild that build, or pass --meta explicitly." % (build, build))

    # No build column: fall back to a single unambiguous export.
    for d in dirs:
        cands = sorted(glob.glob(os.path.join(d, "runs-*.json")))
        if len(cands) == 1:
            return cands[0]
        if len(cands) > 1:
            raise Bad("several run exports in %s (%s).\n"
                      "  The scorecards do not name a build, so pass --meta."
                      % (d, ", ".join(os.path.basename(c) for c in cands)))
        if os.path.exists(os.path.join(d, "runs.json")):
            raise Bad("only the legacy runs.json is here, which is run3.\n"
                      "  Rebuild to get runs-<build>.json, or pass --meta.")
    return None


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

    try:
        if meta_path is None:
            meta_path = _find_meta(a.csv)
        meta = load_meta(meta_path)
        all_marks, all_notes, all_flags, per_file = [], [], [], []
        # Built from the live rubric, so a code added later cannot leave this stale.
        vflags = flag_item_set((meta["rubric"] if meta else RUBRIC_ORDER) or RUBRIC_ORDER)
        for p in a.csv:
            rid, marks, notes, mrows, flags = read_file(p, vflags)
            per_file.append((p, rid, len(marks), len(notes), mrows, len(flags)))
            all_marks.extend(marks)
            all_notes.extend(notes)
            all_flags.extend(flags)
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
    for p, rid, nm, nn, mrows, nf in per_file:
        mode = (mrows.get(MODE_PRESCORE) or "").strip()
        modes[p] = mode or None
        shown = mode if mode else "mode not recorded"
        if mode and mode not in KNOWN_MODES:
            shown = "%s (UNRECOGNISED -- expected %s)" % (mode, " or ".join(KNOWN_MODES))
        print("  %-34s reviewer %-6s %4d marks, %d notes, %d flags | prescore: %s"
              % (os.path.basename(p), rid, nm, nn, nf, shown))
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
    pre_cells, mode_kind, anchor_known = prescore_split(all_marks, meta, modes)
    anchor = None
    if a.anchor:
        anchor = [x.strip() for x in a.anchor.split(",") if x.strip()]
    agreement(all_marks, runs, items, meta, pre_cells, anchor, a.na_agent_as_no,
              mode_conflict, mode_kind, anchor_known)
    notes_section(all_notes, all_marks)
    flags_section(all_flags, runs, items)
    uncommented_section(all_marks)
    print("")
    return 0


if __name__ == "__main__":
    sys.exit(main())
