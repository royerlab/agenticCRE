#!/usr/bin/env python3
"""Show that the checks behind the simulated-panel SI figure can fail.

Three parts.

1. The expected values are literals in this file. They do not come from a constant of the
   build, so an edit to the build cannot move the expectation with it.
2. Each control damages one input, runs the whole check chain of the build, and requires an
   AssertionError. A control that passes means a check cannot fail.
3. Every numeral in the caption draft must equal a value this file computes from the marks.
   The audit itself has a control: a caption with one numeral changed must fail it.

    python test_si_sim.py        # or: pytest test_si_sim.py
"""
from __future__ import annotations

import csv
import re
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True

import fig2data as d
import panel_si_sim as p

HERE = Path(__file__).resolve().parent
CAPTION = HERE / "si_sim_legend_draft.md"


def chain():
    """The build's check chain, without drawing. Returns (D, E, layout, n)."""
    D = d.panel_comparison()
    E, blocks = p.experts()
    layout = p.rows(blocks)[0]
    p.check(D, E, layout)
    return D, E, layout, p.counts()


# ------------------------------------------------------------------ 1. literals

def test_literals():
    D, E, layout, n = chain()
    pct = lambda x: round(100 * x, 1)
    assert (n["prompts"], n["items"], n["experts"], n["marks"]) == (34, 15, 5, 2550)
    assert (n["personas"], n["sim_marks"]) == (10, 5100)
    assert n["tiers"] == {"haiku": 2, "sonnet": 4, "opus": 4}
    assert (D["all"]["hum_n"], D["all"]["sim_n"]) == (1988, 3814)
    assert [pct(E[g][0]) for g in ("all", "BIO", "DEC", "VER")] == [85.4, 84.7, 87.0, 80.0]
    assert [pct(D[g]["sim"]) for g in ("all", "BIO", "DEC", "VER")] == [93.5, 97.4, 93.7, 75.4]
    assert [pct(D[g]["diff"]) for g in ("all", "BIO", "DEC", "VER")] == [8.1, 12.7, 6.7, -4.6]
    assert sorted(c for c in d.ITEMS if D[c]["diff"] < 0) == ["BIO-7", "DEC-4", "DEC-5", "VER-1"]
    assert sorted(d.ITEMS, key=lambda c: -D[c]["diff"])[:3] == ["BIO-5", "DEC-1", "BIO-6"]
    assert [pct(D[c]["diff"]) for c in ("BIO-5", "DEC-1", "BIO-6")] == [37.4, 35.6, 33.8]
    assert [pct(D[c]["brief_diff"]) for c in ("BIO-5", "DEC-1", "BIO-6")] == [9.0, 18.2, 26.7]
    assert (pct(D["BIO-4"]["diff"]), pct(D["BIO-4"]["brief_diff"])) == (11.0, 43.4)
    assert sorted(d.gating_split()[1]) == ["BIO-4", "BIO-5", "BIO-6", "BIO-7", "DEC-1", "DEC-4"]
    # The row order is Figure 2c's: inside a family, the experts' rate falls.
    for fam in ("BIO", "DEC", "VER"):
        rates = [E[k][0] for k, kind, _, _ in layout if kind == "item" and k.startswith(fam)]
        assert rates == sorted(rates, reverse=True), fam


# ------------------------------------------------------------- 2. damaged inputs

def _damaged(src, edit):
    """Write a copy of a mark file with `edit(rows)` applied; return its path."""
    with open(src, newline="") as fh:
        rd = csv.DictReader(fh)
        fields, rows = rd.fieldnames, list(rd)
    rows = edit(rows)
    tmp = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, newline="")
    w = csv.DictWriter(tmp, fieldnames=fields)
    w.writeheader()
    w.writerows(rows)
    tmp.close()
    return Path(tmp.name)


def _flip(item):
    def edit(rows):
        hit = next(r for r in rows if r["item"] == item and r["value"] == "Y")
        hit["value"] = "N"
        return rows
    return edit


def _drop_one(rows):
    return rows[:-1]


def _retier(rows):
    for r in rows:
        if r["persona"] == "R2":
            r["model"] = "sonnet"
    return rows


CONTROLS = [
    ("flip one simulated mark", "SIM_MARKS", _flip("DEC-1")),
    ("flip one expert mark", "HUM_MARKS", _flip("BIO-5")),
    ("delete one simulated mark", "SIM_MARKS", _drop_one),
    ("delete one expert mark", "HUM_MARKS", _drop_one),
    ("move one persona to another model tier", "SIM_MARKS", _retier),
]


def run_controls():
    """[(name, caught, message)] for each damaged input."""
    out = []
    for name, attr, edit in CONTROLS:
        real = getattr(d, attr)
        tmp = _damaged(real, edit)
        setattr(d, attr, tmp)
        try:
            chain()
        except AssertionError as e:
            out.append((name, True, str(e)[:100]))
        else:
            out.append((name, False, ""))
        finally:
            setattr(d, attr, real)
            tmp.unlink()
    return out


def test_controls_are_caught():
    chain()                                  # the undamaged inputs pass
    missed = [name for name, caught, _ in run_controls() if not caught]
    assert not missed, f"not caught: {missed}"


# ------------------------------------------------------------ 3. caption numerals

def caption_body(text=None):
    """The \\caption{...} of the LaTeX block, with the cross-reference removed."""
    text = CAPTION.read_text() if text is None else text
    block = re.search(r"```latex\n(.*?)```", text, re.S).group(1)
    body = block[block.index(r"\caption{"):block.index(r"\label{")]
    return re.sub(r"\\ref\{[^}]*\}", "", body)


def caption_facts():
    """Each numeral the caption may print, as the caption prints it."""
    D, E, _, n = chain()
    with open(d.SIM_MARKS, newline="") as fh:
        sim = list(csv.DictReader(fh))
    dirty = [m for m in sim if m["contaminated"] == "1"]
    pct = lambda x: f"{abs(100 * x):.1f}"
    top = sorted(d.ITEMS, key=lambda c: -D[c]["diff"])[:3]
    facts = {
        "traces": str(n["prompts"]), "items": str(n["items"]),
        "expert marks": f"{n['marks']:,}", "simulated marks": f"{n['sim_marks']:,}",
        "haiku": str(n["tiers"]["haiku"]), "sonnet": str(n["tiers"]["sonnet"]),
        "opus": str(n["tiers"]["opus"]),
        "expert rate": pct(E["all"][0]), "expert judged n": f"{D['all']['hum_n']:,}",
        "simulated rate": pct(D["all"]["sim"]), "simulated judged n": f"{D['all']['sim_n']:,}",
        "more lenient": str(sum(D[c]["diff"] > 0 for c in d.ITEMS)),
        "stricter": str(sum(D[c]["diff"] < 0 for c in d.ITEMS)),
        "BIO-4 judged": pct(D["BIO-4"]["diff"]), "BIO-4 brief": pct(D["BIO-4"]["brief_diff"]),
        "interval level": "95",
        "contaminated marks": str(len(dirty)),
        "contaminated pairs": str(len({(m["run"], m["item"]) for m in dirty})),
        "clean simulated rate": pct(D["_clean_sim_overall"]),
    }
    for i, c in enumerate(top):
        facts[f"gap {i + 1} judged"] = pct(D[c]["diff"])
        facts[f"gap {i + 1} brief"] = pct(D[c]["brief_diff"])
    return facts


def audit(body, facts):
    """(numerals in the caption with no fact behind them, facts the caption never prints)."""
    found = re.findall(r"\d[\d,]*(?:\.\d+)?", body)
    found = [f.rstrip(",") for f in found]
    allowed = set(facts.values())
    return [f for f in found if f not in allowed], [k for k, v in facts.items() if v not in found]


def test_caption_numerals():
    facts = caption_facts()
    body = caption_body()
    unbacked, unused = audit(body, facts)
    assert not unbacked, f"caption numerals with no computed value: {unbacked}"
    assert not unused, f"computed facts the caption does not print: {unused}"
    # The audit's own control: one changed numeral must be reported.
    assert "93.5" in body
    assert audit(body.replace("93.5", "93.9"), facts)[0] == ["93.9"]


if __name__ == "__main__":
    test_literals()
    print("literals   ok")
    chain()
    failed = 0
    for name, caught, msg in run_controls():
        print(f"{'caught    ' if caught else 'NOT CAUGHT'} {name}: {msg}")
        failed += not caught
    test_caption_numerals()
    print("caption    ok:", len(caption_facts()), "facts,",
          len(re.findall(r"\d[\d,]*(?:\.\d+)?", caption_body())), "numerals")
    print("controls:", len(CONTROLS), "not caught:", failed)
    sys.exit(1 if failed else 0)
