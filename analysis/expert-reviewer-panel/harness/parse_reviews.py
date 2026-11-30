#!/usr/bin/env python3
"""Parse the human reviewers' exported score sheets into one tidy, pseudonymised table.

Deterministic on purpose. A grade is a fact to be read exactly; no model touches this step.

Inputs   raw/*.csv, raw/*.xlsx   one export per reviewer, from the review page's Export button
         private/reviewer_key.json  name -> code, written by hand. Gitignored: reviewer
         marks are people's data. This script reads it and never writes it.
Outputs  outputs/marks_long.csv  one row per (reviewer, run, item), pseudonymised
         outputs/parse_report.json  every repair this script made, so none is silent

Known defects in the exports, each handled explicitly and counted in parse_report.json:
  1. Every reviewer clicked slot R1, so `slot` does not identify a reviewer. Use `name`.
  2. Excel converts the item codes DEC-1..DEC-7 into dates (2026-12-01 .. 2026-12-07).
  3. One export carries a free-text `NOTE` pseudo-item. It is a comment, not a score.
  4. Some cells carry a blank score. They are treated as missing, never as a value.
  5. `secs_on_item` spans first-to-last touch across revisits days apart. It is not
     time on task and is not used for any effort statistic.

RECOVERED is keyed by reviewer code, so it is only correct while private/reviewer_key.json
keeps pointing each code at the same person. Change that map and the RECOVERED entries must
be re-keyed with it; the script stops rather than apply one to the wrong reviewer.

Recovered cells. A cell listed in RECOVERED has a row with a blank score but a comment that
states the answer outright. Each was approved by the organiser on 2026-10-05, is applied
here rather than in the raw file, and is counted separately in parse_report.json so that
no recovered value can pass for a reviewer's own click.
"""
import csv, glob, json, os, re, sys, collections

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ITEMS = ["BIO-1","BIO-2","BIO-3","BIO-4","BIO-5","BIO-6","BIO-7",
         "DEC-1","DEC-2","DEC-3","DEC-4","DEC-5","DEC-6","DEC-7","VER-1"]
SCORE_MAP = {"Y": "Y", "N": "N", "NA-ITEM": "na_item", "NA-AGENT": "na_agent",
             "ABSTAIN": "abstain", "NA_ITEM": "na_item", "NA_AGENT": "na_agent"}
DATE_ITEM = re.compile(r"^\d{4}-12-0?(\d{1,2})(?:[ T].*)?$")
KEY_PATH = os.path.join(ROOT, "private", "reviewer_key.json")


def load_reviewer_key(names):
    """Read the hand-written name -> code map. Never derive it from the names.

    An earlier version built this map by sorting the names, so E1 was always the
    reviewer whose name sorted first. The manuscript acknowledges the five reviewers
    by name, so that rule made every code recoverable from the paper alone. The map
    is written by hand now and lives only in private/, so a code carries no
    information about a name.

    Nothing here falls back to a derived order. A map that cannot be read is an
    error, because a silent fallback would put the old leak back.
    """
    if not os.path.exists(KEY_PATH):
        sys.exit(
            "private/reviewer_key.json does not exist. Write it by hand, one entry per\n"
            "reviewer. Do not order the codes by name:\n\n"
            + json.dumps({n: "E?" for n in names}, indent=1)
            + "\n\nThe names above are the ones found in raw/."
        )
    key = json.load(open(KEY_PATH))
    missing = [n for n in names if n not in key]
    if missing:
        sys.exit("private/reviewer_key.json has no code for: " + ", ".join(missing))
    codes = [key[n] for n in names]
    dup = sorted({c for c in codes if codes.count(c) > 1})
    if dup:
        sys.exit("private/reviewer_key.json reuses the code(s) " + ", ".join(dup) +
                 ". Two reviewers sharing a code would silently merge their marks.")
    expected = {f"E{i + 1}" for i in range(len(names))}
    if set(codes) != expected:
        sys.exit(f"private/reviewer_key.json gives the codes {sorted(codes)}; "
                 f"expected exactly {sorted(expected)}.")
    return key

# (reviewer code, run, item) -> (value, why). Organiser-approved, 2026-10-05.
# Keyed by pseudonym, never by name: identities live only in private/reviewer_key.json,
# which is gitignored. The codes are assigned in the pre-pass in main().
RECOVERED = {
    # (E1, P2, VER-1) was here. The 2026-10-06 re-export carries that reviewer's own Y for
    # the cell, so the entry became stale and its synthetic row overwrote her real one: same
    # value, but her comment and both touch timestamps were replaced. Removed 2026-11-30.
    # E2, by message to the organiser on 2026-10-06, after the 2026-10-06 re-export still
    # showed this cell blank: "My L2/VER-1 can be set to Y! Looks like I forgot to click the
    # button." Recorded here, not edited into the raw file.
    ("E2", "L2", "VER-1"): ("Y", 'reviewer message, 2026-10-06: "can be set to Y! '
                                 'Looks like I forgot to click the button."'),
}


def read_rows(path):
    if path.lower().endswith((".xlsx", ".xlsm")):
        import openpyxl
        ws = openpyxl.load_workbook(path, read_only=True, data_only=True).worksheets[0]
        rows = [["" if c is None else str(c) for c in r] for r in ws.iter_rows(values_only=True)]
    else:
        rows = list(csv.reader(open(path, encoding="utf-8-sig", errors="replace")))
    head = [h.strip() for h in rows[0]]
    return [dict(zip(head, r)) for r in rows[1:] if any(str(c).strip() for c in r)]


def main():
    files = sorted(glob.glob(os.path.join(ROOT, "raw", "*.csv")) +
                   glob.glob(os.path.join(ROOT, "raw", "*.xlsx")))
    if not files:
        sys.exit("no exports in raw/")
    rep = collections.Counter()
    notes, per_file = [], {}
    parsed = []
    recovered_applied = set()

    # Pre-pass. Read each export's reviewer name once, look the pseudonyms up in the
    # hand-written key, then parse in codes only.
    file_rows, names = {}, []
    for f in files:
        rows = read_rows(f)
        name = next((r.get("name", "").strip() for r in rows if r.get("name", "").strip()), "")
        if not name:
            sys.exit(f"{os.path.basename(f)}: no reviewer name in the export")
        file_rows[f] = rows
        names.append(name)
    key = load_reviewer_key(sorted(set(names), key=str.casefold))
    codes = [key[n] for n in names]

    for f, code in zip(files, codes):
        rows = file_rows[f]
        builds = {r.get("build", "").strip() for r in rows if r.get("build")}
        seen = set()
        for r in rows:
            if r.get("run") == "_META":
                rep["meta_rows_skipped"] += 1
                continue
            item = r.get("item", "").strip()
            m = DATE_ITEM.match(item)
            if m:
                item = f"DEC-{int(m.group(1))}"
                rep["excel_date_items_repaired"] += 1
            if item == "NOTE":
                notes.append((code, r.get("run"), r.get("comment", "").strip()))
                rep["note_rows_moved_to_comments"] += 1
                continue
            if item not in ITEMS:
                rep[f"unknown_item:{item}"] += 1
                continue
            raw = r.get("score", "").strip().upper()
            if not raw and (code, r.get("run"), item) in RECOVERED:
                raw = RECOVERED[(code, r["run"], item)][0]
                rep["blank_scores_recovered_from_comment"] += 1
                recovered_applied.add((code, r["run"], item))
            if not raw:
                rep["blank_scores_treated_missing"] += 1
                continue
            val = SCORE_MAP.get(raw)
            if val is None:
                sys.exit(f"{os.path.basename(f)}: unknown score {raw!r} on {r.get('run')}/{item}")
            cell = (r["run"], item)               # not `key`: that name holds the pseudonym map
            if cell in seen:
                rep["duplicate_cells"] += 1           # last write wins, and it is counted
            seen.add(cell)
            parsed.append(dict(_code=code, run=r["run"], item=item, value=val,
                               comment=(r.get("comment") or "").strip(),
                               first_touch=r.get("first_touch", ""), last_touch=r.get("last_touch", "")))
        per_file[os.path.basename(f)] = dict(builds=sorted(builds), cells=len(seen))

    # RECOVERED entries for a cell that never had a row at all (the review page emits no row
    # for an item that was never clicked, so a blank-score repair never fires for it). Inject
    # one explicit synthetic row per such entry, counted separately from the blank-score path.
    answered = {(q["_code"], q["run"], q["item"]) for q in parsed}
    for (code, run, item), (value, why) in RECOVERED.items():
        if code not in codes or (code, run, item) in recovered_applied:
            continue
        if (code, run, item) in answered:
            sys.exit(
                f"RECOVERED has an entry for ({code}, {run}, {item}), but that reviewer "
                f"answered that cell in their export.\n"
                "RECOVERED is keyed by code, so it only stays correct while the codes in "
                "private/reviewer_key.json\nkeep pointing at the same people. Re-key the "
                "RECOVERED entries to match the current map.")
        parsed.append(dict(_code=code, run=run, item=item, value=SCORE_MAP[value],
                           comment=f"[recovered, no row in export] {why}",
                           first_touch="", last_touch=""))
        rep["missing_rows_recovered_from_message"] += 1

    os.makedirs(os.path.join(ROOT, "outputs"), exist_ok=True)

    # last write wins per (reviewer, run, item)
    final = {}
    for p in parsed:
        final[(p["_code"], p["run"], p["item"])] = p
    runs = sorted({k[1] for k in final})
    with open(os.path.join(ROOT, "outputs", "marks_long.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["reviewer", "run", "item", "value", "comment", "first_touch", "last_touch"])
        for (rv, run, it), p in sorted(final.items()):
            w.writerow([rv, run, it, p["value"], p["comment"], p["first_touch"], p["last_touch"]])

    expected = len(key) * len(runs) * len(ITEMS)
    missing = sorted((rv, ru, it) for rv in key.values() for ru in runs for it in ITEMS
                     if (rv, ru, it) not in final)
    report = dict(reviewers=len(key), runs=len(runs), items=len(ITEMS),
                  cells_expected=expected, cells_present=len(final),
                  completeness=round(len(final) / expected, 4),
                  missing_cells=[list(x) for x in missing],
                  repairs=dict(rep),
                  notes=[dict(reviewer=n, run=r, text=t) for n, r, t in notes],
                  recovered=[dict(reviewer=n, run=ru, item=it, value=v, why=w)
                             for (n, ru, it), (v, w) in RECOVERED.items() if n in codes],
                  files={os.path.basename(f): dict(per_file[os.path.basename(f)],
                                                   reviewer=cd)
                         for f, cd in zip(files, codes)},
                  builds=sorted({b for v in per_file.values() for b in v["builds"]}))
    json.dump(report, open(os.path.join(ROOT, "outputs", "parse_report.json"), "w"), indent=1)

    short = expected - len(final)
    print(f"reviewers {len(key)} | runs {len(runs)} | items {len(ITEMS)} | "
          f"cells {len(final)}/{expected} ({100*len(final)/expected:.2f}%"
          + (f", {short} MISSING)" if short else ")"))
    print("repairs:", dict(rep))
    print("build(s):", report["builds"])
    vc = collections.Counter(p["value"] for p in final.values())
    print("values:", dict(vc))


if __name__ == "__main__":
    main()
