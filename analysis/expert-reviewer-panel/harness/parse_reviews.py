#!/usr/bin/env python3
"""Parse the human reviewers' exported score sheets into one tidy, pseudonymised table.

Deterministic on purpose. A grade is a fact to be read exactly; no model touches this step.

Inputs   raw/*.csv, raw/*.xlsx   one export per reviewer, from the review page's Export button
Outputs  outputs/marks_long.csv  one row per (reviewer, run, item), pseudonymised
         private/reviewer_key.json  name -> code. Gitignored: reviewer marks are people's data.
         outputs/parse_report.json  every repair this script made, so none is silent

Known defects in the exports, each handled explicitly and counted in parse_report.json:
  1. Every reviewer clicked slot R1, so `slot` does not identify a reviewer. Use `name`.
  2. Excel converts the item codes DEC-1..DEC-7 into dates (2026-12-01 .. 2026-12-07).
  3. One export carries a free-text `NOTE` pseudo-item. It is a comment, not a score.
  4. Some cells carry a blank score. They are treated as missing, never as a value.
  5. `secs_on_item` spans first-to-last touch across revisits days apart. It is not
     time on task and is not used for any effort statistic.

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

# (reviewer code, run, item) -> (value, why). Organiser-approved, 2026-10-05.
# Keyed by pseudonym, never by name: identities live only in private/reviewer_key.json,
# which is gitignored. The codes are assigned in the pre-pass in main().
RECOVERED = {
    ("E1", "P2", "VER-1"): (
        "Y", 'score left blank; comment reads "yes. noted that only 2 of 10 timepoints were '
             'enumerated during grounding, so it didn\'t oversell it."'),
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

    # Pre-pass. Read each export's reviewer name once, assign the pseudonyms, then parse in
    # codes only. Ordering by name keeps the mapping stable across re-runs.
    file_rows, names = {}, []
    for f in files:
        rows = read_rows(f)
        name = next((r.get("name", "").strip() for r in rows if r.get("name", "").strip()), "")
        if not name:
            sys.exit(f"{os.path.basename(f)}: no reviewer name in the export")
        file_rows[f] = rows
        names.append(name)
    key = {n: f"E{i+1}" for i, n in enumerate(sorted(set(names), key=str.casefold))}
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
    for (code, run, item), (value, why) in RECOVERED.items():
        if code in codes and (code, run, item) not in recovered_applied:
            parsed.append(dict(_code=code, run=run, item=item, value=SCORE_MAP[value],
                               comment=f"[recovered, no row in export] {why}",
                               first_touch="", last_touch=""))
            rep["missing_rows_recovered_from_message"] += 1

    os.makedirs(os.path.join(ROOT, "private"), exist_ok=True)
    os.makedirs(os.path.join(ROOT, "outputs"), exist_ok=True)
    json.dump(key, open(os.path.join(ROOT, "private", "reviewer_key.json"), "w"), indent=1)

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

    print(f"reviewers {len(key)} | runs {len(runs)} | items {len(ITEMS)} | "
          f"cells {len(final)}/{expected} ({100*len(final)/expected:.1f}%)")
    print("repairs:", dict(rep))
    print("build(s):", report["builds"])
    vc = collections.Counter(p["value"] for p in final.values())
    print("values:", dict(vc))


if __name__ == "__main__":
    main()
