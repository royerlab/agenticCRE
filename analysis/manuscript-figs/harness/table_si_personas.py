#!/usr/bin/env python3
"""Build the SI table of the ten simulated reviewers, as a LaTeX block for the author.

The table has one row per persona of the simulated reviewer panel: its seniority, the
role in its profile, the model tier and reasoning effort it ran at, how many of its marks
are judged (Yes or No), and its pass rate, Yes over Yes-plus-No.

Three files give the rows, and all three are in this repository:

- ``analysis/simulated-reviewer-panel/harness/personas.json``: seniority and title
- ``analysis/simulated-reviewer-panel/harness/v2/panel_v2.wf.js``: the model and the
  effort that the panel ran each persona at
- ``analysis/simulated-reviewer-panel/findings/v2/marks_long.csv``: the 5,100 marks

The script stops if the three disagree: on who the personas are, on a model or an effort,
or on a seniority band. It also stops if a persona does not hold exactly one mark for each
rubric item on each trace, or if a mark has a value the table does not know.

It writes ``si_personas_table_draft.md`` beside itself. That file holds the LaTeX block
for the author to paste into the paper. This script reads and writes no ``.tex`` file.

    python table_si_personas.py            # check, print the rows, rewrite the draft
    python table_si_personas.py --check    # check and print, write nothing

The test is ``tests/unit/test_si_persona_table.py``. It holds the expected rows as
literals. Issue #597.
"""
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
PANEL = REPO / "analysis" / "simulated-reviewer-panel"
PERSONAS = PANEL / "harness" / "personas.json"
ROSTER = PANEL / "harness" / "v2" / "panel_v2.wf.js"
MARKS = PANEL / "findings" / "v2" / "marks_long.csv"
DRAFT = HERE / "si_personas_table_draft.md"

#: Every value a mark can have. A mark with another value stops the build.
VALUES = ("Y", "N", "na_item", "na_agent", "abstain")
EFFORT = {"low": "low", "medium": "medium", "high": "high", "xhigh": "extra-high"}
MODEL = {"haiku": "Haiku", "sonnet": "Sonnet", "opus": "Opus"}
WORDS = {10: "ten"}
LABEL = "tab:si-personas"
COLUMNS = ("Persona", "Seniority", "Role in the profile", "Model", "Effort", "Judged",
           r"Pass (\%)")


class TableError(ValueError):
    """An input does not have the shape that the table states."""


def need(ok, message):
    if not ok:
        raise TableError(message)


# ------------------------------------------------------------------------- inputs

def read_roster(text):
    """{persona id: (model, effort)} from the PERSONAS array of the workflow script."""
    found = re.findall(
        r"\{\s*id:\s*'(R\d+)',\s*model:\s*'(\w+)',\s*effort:\s*'(\w+)'\s*\}", text)
    need(found, "the roster holds no persona entry")
    ids = [f[0] for f in found]
    need(len(set(ids)) == len(ids), "a persona id appears twice in the roster")
    return {pid: (model, effort) for pid, model, effort in found}


def load(personas=PERSONAS, roster=ROSTER, marks=MARKS):
    """(personas, roster, marks) as read from the three files."""
    with open(marks, newline="") as fh:
        rows = list(csv.DictReader(fh))
    return (json.loads(Path(personas).read_text()),
            read_roster(Path(roster).read_text()), rows)


# --------------------------------------------------------------------------- rows

def role(title):
    """The role and the time in it: the first two comma-separated parts of a title."""
    parts = [p.strip() for p in title.split(",")]
    need(len(parts) >= 2 and re.search(r"\d", parts[1]),
         f"the title does not start with a role and a time: {title!r}")
    return f"{parts[0]}, {parts[1]}".replace(" in the lab", "")


def pct(yes, judged):
    return "%.1f" % (100 * yes / judged)


def build(personas, roster, marks):
    """(rows, facts): the table rows and the numbers that the caption states.

    Raises TableError when the inputs disagree or a persona's marks are not complete.
    """
    need(set(roster) == set(personas),
         "the roster and the persona file name different personas: "
         f"{sorted(set(roster) ^ set(personas))}")
    ids = sorted(personas, key=lambda s: int(s[1:]))
    need(len(ids) in WORDS, f"the caption has no word for {len(ids)} personas")
    by = {pid: [] for pid in ids}
    for m in marks:
        need(m["persona"] in by, f"a mark names an unknown persona: {m['persona']!r}")
        need(m["value"] in VALUES, f"a mark has an unknown value: {m['value']!r}")
        need(m["contaminated"] in ("0", "1"),
             f"a mark has an unknown hint flag: {m['contaminated']!r}")
        by[m["persona"]].append(m)
    grid = {(m["run"], m["item"]) for m in marks}
    runs, items = {g[0] for g in grid}, {g[1] for g in grid}
    need(len(grid) == len(runs) * len(items),
         "the marks do not hold every rubric item on every trace")

    rows, hinted = [], set()
    for pid in ids:
        p, ms = personas[pid], by[pid]
        need((p["model"], p["effort"]) == roster[pid],
             f"{pid}: the roster and the persona file disagree on model or effort")
        need(p["model"] in MODEL, f"{pid}: unknown model {p['model']!r}")
        need(p["effort"] in EFFORT, f"{pid}: unknown effort {p['effort']!r}")
        cells = [(m["run"], m["item"]) for m in ms]
        need(len(cells) == len(set(cells)) and set(cells) == grid,
             f"{pid}: not exactly one mark for each rubric item on each trace")
        need({(m["model"], m["band"]) for m in ms} == {(p["model"], str(p["band"]))},
             f"{pid}: the marks and the persona file disagree on model or band")
        n = Counter(m["value"] for m in ms)
        judged = n["Y"] + n["N"]
        need(judged > 0, f"{pid}: no judged mark")
        hinted.add(sum(m["contaminated"] == "1" for m in ms))
        rows.append({
            "id": pid, "seniority": p["tier"], "role": role(p["title"]),
            "model": MODEL[p["model"]], "effort": EFFORT[p["effort"]],
            "yes": n["Y"], "judged": judged, "pass": pct(n["Y"], judged),
        })
    need(len(hinted) == 1, "the number of hint-named marks differs between personas")
    yes, judged = sum(r["yes"] for r in rows), sum(r["judged"] for r in rows)
    facts = {
        "personas": len(ids), "traces": len(runs), "items": len(items),
        "marks_each": len(grid), "hinted_each": hinted.pop(),
        "yes": yes, "judged": judged, "pass": pct(yes, judged),
    }
    return rows, facts


# -------------------------------------------------------------------------- latex

def tex(text):
    """Escape the characters that LaTeX reads as commands in a table cell."""
    return re.sub(r"([&%$#_])", r"\\\1", str(text))


def latex(rows, facts):
    """The table as a LaTeX block, in the form of the paper's other SI tables."""
    caption = [
        r"\caption{\textbf{The %s simulated reviewers.}" % WORDS[facts["personas"]],
        "Each simulated reviewer is a language-model persona with a written profile of",
        "a role in a zebrafish laboratory. Seniority, model tier and reasoning effort",
        "change together across the personas, so this table cannot separate their",
        "effects. Each persona made %d marks, one for each of the %d rubric items on"
        % (facts["marks_each"], facts["items"]),
        "each of the %d traces. ``Judged'' is the number of Yes and No marks, and"
        % facts["traces"],
        "``Pass'' is Yes over Yes-plus-No (the ``judged'' rule; Methods). The number of",
        "judged marks differs between personas because a persona can mark an item not",
        "applicable or abstain.",
    ]
    if facts["hinted_each"]:
        caption[-1] += " For each persona the marks include %d on" % facts["hinted_each"]
        caption.append("trace--item pairs whose rubric hint names the trace.")
    caption[-1] += "}"
    body = [" & ".join([r["id"], tex(r["seniority"]), tex(r["role"]), r["model"],
                        r["effort"], f"{r['judged']:,}", r["pass"]]) + r"\\"
            for r in rows]
    total = " & ".join(["All", "", "", "", "", f"{facts['judged']:,}", facts["pass"]])
    return "\n".join(
        [r"\begin{table}[h]", r"\centering", r"\small"] + caption
        + [r"\label{%s}" % LABEL, r"\begin{tabular}{@{}llp{5.3cm}llrr@{}}", r"\hline",
           " & ".join(COLUMNS) + r"\\", r"\hline"]
        + body
        + [r"\hline", total + r"\\", r"\hline", r"\end{tabular}", r"\end{table}"]) + "\n"


def draft(rows, facts):
    """The whole text of si_personas_table_draft.md."""
    low, high = min(r["judged"] for r in rows), max(r["judged"] for r in rows)
    return f"""# Table draft: the {WORDS[facts["personas"]]} simulated reviewers

Draft for the author. It is not in the manuscript. The author applies it to
`sections/supplementary.tex` in the paper repository; nothing here edits a `.tex` file.

- `table_si_personas.py` writes this file. Do not edit it by hand: run the script.
- `tests/unit/test_si_persona_table.py` holds every cell of the table as a literal and
  fails when this file differs from a new build.
- Issue #597.

## Table

```latex
{latex(rows, facts)}```

Where it goes: after the `\\end{{table}}` of the rubric table, the one that holds
`\\label{{tab:si-rubric}}`.

To cite it: in the "Simulated panel" paragraph of `sections/methods.tex`, add
`(Supp.~Table~\\ref{{{LABEL}}})` after "the senior level used Opus".

## What the table cannot show

- Which of seniority, model tier and reasoning effort moves the pass rate. They change
  together, and each seniority band holds two personas.
- A pass rate on one set of marks. Each persona decided which items applied, so the
  judged marks of two personas are different sets, from {low} to {high} marks.
- The titles as the panel read them. The panel read a scratch copy of `personas.json`
  that no longer exists. The mark file confirms the model and the seniority band of every
  persona, and the repository copy agrees with the roster on model and effort.
"""


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    rows, facts = build(*load())
    for r in rows:
        print("  %-3s %-10s %-7s %-10s %4d / %-4d %5s%%  %s" % (
            r["id"], r["seniority"], r["model"], r["effort"], r["yes"], r["judged"],
            r["pass"], r["role"]))
    print("  all: %(yes)d / %(judged)d = %(pass)s%%; %(personas)d personas, %(traces)d "
          "traces, %(items)d items, %(marks_each)d marks each, %(hinted_each)d hint-named "
          "marks each" % facts)
    if "--check" in argv:
        return
    DRAFT.write_text(draft(rows, facts))
    print(f"  wrote {DRAFT.name}")


if __name__ == "__main__":
    main()
