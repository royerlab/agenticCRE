"""The SI table of the ten simulated reviewers (issue #597).

``analysis/manuscript-figs/harness/table_si_personas.py`` builds the table from the
persona file, the roster of the panel workflow and the simulated mark file.

The expected cells are literals in this file. They were read from the three inputs on
2026-12-03 and typed here. None of them comes from the generator, so a change to the
generator or to an input cannot move the expectation with it.

The controls change one thing at a time and require the build to stop or to give a
different table. Each control also proves that it changed the input.
"""
import importlib.util
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "analysis" / "manuscript-figs" / "harness" / "table_si_personas.py"


def _load():
    spec = importlib.util.spec_from_file_location("table_si_personas", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


T = _load()

# id, seniority, role, model, effort, yes, judged, pass rate in percent
EXPECTED = [
    ("R1", "junior", "Rotation student / junior research assistant, 1 year",
     "Haiku", "low", 343, 353, "97.2"),
    ("R2", "junior", "Research associate, 3 years", "Haiku", "medium", 341, 354, "96.3"),
    ("R3", "mid", "Senior research associate / lab manager, 6 years",
     "Sonnet", "low", 326, 326, "100.0"),
    ("R4", "mid", "PhD student, year 2", "Sonnet", "medium", 326, 344, "94.8"),
    ("R5", "senior-mid", "PhD student, year 5", "Sonnet", "high", 380, 396, "96.0"),
    ("R6", "senior-mid", "Postdoc, year 2", "Sonnet", "high", 383, 401, "95.5"),
    ("R7", "senior", "Postdoc, year 4", "Opus", "medium", 382, 415, "92.0"),
    ("R8", "senior", "Staff scientist, 10 years", "Opus", "medium", 373, 394, "94.7"),
    ("R9", "principal", "Senior staff scientist, 15 years",
     "Opus", "high", 344, 413, "83.3"),
    ("R10", "principal", "Senior staff scientist / group leader, 20 years",
     "Opus", "extra-high", 369, 418, "88.3"),
]
EXPECTED_FACTS = {
    "personas": 10, "traces": 34, "items": 15, "marks_each": 510, "hinted_each": 12,
    "yes": 3567, "judged": 3814, "pass": "93.5",
}
KEYS = ("id", "seniority", "role", "model", "effort", "yes", "judged", "pass")
IDS = [row[0] for row in EXPECTED]


@pytest.fixture(scope="module")
def inputs():
    return T.load()


def copies(inputs):
    """Copies that a control can change without touching the loaded inputs."""
    personas, roster, marks = inputs
    return ({k: dict(v) for k, v in personas.items()}, dict(roster),
            [dict(m) for m in marks])


def outcome(personas, roster, marks):
    """The table as tuples, or the reason the build stopped."""
    try:
        rows, facts = T.build(personas, roster, marks)
    except T.TableError as exc:
        return "stopped: %s" % exc
    return [tuple(r[k] for k in KEYS) for r in rows], facts


def caught(result):
    return isinstance(result, str) or result != (EXPECTED, EXPECTED_FACTS)


# ------------------------------------------------------------------- the table

def test_rows_equal_the_literals(inputs):
    assert outcome(*inputs) == (EXPECTED, EXPECTED_FACTS)


def test_the_inputs_hold_what_the_caption_counts(inputs):
    personas, roster, marks = inputs
    assert sorted(personas, key=lambda s: int(s[1:])) == IDS
    assert sorted(roster, key=lambda s: int(s[1:])) == IDS
    assert len(marks) == 5100
    assert len({m["run"] for m in marks}) == 34
    assert len({m["item"] for m in marks}) == 15
    assert sum(m["contaminated"] == "1" for m in marks) == 120
    # Every value the generator knows is in the data, so no name in VALUES is idle.
    assert {m["value"] for m in marks} == {"Y", "N", "na_item", "na_agent", "abstain"}


def test_the_literals_agree_with_themselves():
    assert sum(r[5] for r in EXPECTED) == EXPECTED_FACTS["yes"]
    assert sum(r[6] for r in EXPECTED) == EXPECTED_FACTS["judged"]
    for row in EXPECTED:
        assert "%.1f" % (100 * row[5] / row[6]) == row[7], row[0]


# ---------------------------------------------------------------- the controls

def first(marks, persona, values):
    return next(m for m in marks if m["persona"] == persona and m["value"] in values)


def flip_one_judged_mark(pid):
    def change(personas, roster, marks):
        m = first(marks, pid, ("Y", "N"))
        m["value"] = "N" if m["value"] == "Y" else "Y"
    return change


def unjudge_one_mark(pid):
    def change(personas, roster, marks):
        first(marks, pid, ("Y",))["value"] = "na_item"
    return change


def delete_one_mark(personas, roster, marks):
    del marks[0]


def repeat_one_mark(personas, roster, marks):
    marks.append(dict(marks[0]))


def give_a_mark_an_unknown_value(personas, roster, marks):
    marks[0]["value"] = "maybe"


def give_one_mark_to_another_persona(personas, roster, marks):
    first(marks, "R1", T.VALUES)["persona"] = "R2"


def flag_one_more_hint_named_mark(personas, roster, marks):
    next(m for m in marks if m["contaminated"] == "0")["contaminated"] = "1"


def change_an_effort_in_the_roster(personas, roster, marks):
    roster["R10"] = ("opus", "high")


def change_an_effort_in_both_files(personas, roster, marks):
    roster["R10"] = ("opus", "high")
    personas["R10"]["effort"] = "high"


def change_a_model_in_the_persona_file(personas, roster, marks):
    personas["R2"]["model"] = "sonnet"


def change_a_model_in_both_files(personas, roster, marks):
    personas["R2"]["model"] = "sonnet"
    roster["R2"] = ("sonnet", "medium")


def change_a_band(personas, roster, marks):
    personas["R5"]["band"] = 4


def change_a_seniority_name(personas, roster, marks):
    personas["R9"]["tier"] = "senior"


def change_a_title(personas, roster, marks):
    personas["R8"]["title"] = personas["R8"]["title"].replace("10 years", "11 years")


def drop_a_persona_from_the_roster(personas, roster, marks):
    del roster["R7"]


def add_a_persona_to_the_roster(personas, roster, marks):
    roster["R11"] = ("opus", "high")


def drop_a_persona_from_the_persona_file(personas, roster, marks):
    del personas["R7"]


def drop_a_persona_from_both_files(personas, roster, marks):
    del personas["R7"]
    del roster["R7"]


CONTROLS = (
    [("flip one judged mark of %s" % pid, flip_one_judged_mark(pid)) for pid in IDS]
    + [("turn one Yes of %s into not applicable" % pid, unjudge_one_mark(pid))
       for pid in IDS]
    + [(f.__name__.replace("_", " "), f) for f in (
        delete_one_mark, repeat_one_mark, give_a_mark_an_unknown_value,
        give_one_mark_to_another_persona, flag_one_more_hint_named_mark,
        change_an_effort_in_the_roster, change_an_effort_in_both_files,
        change_a_model_in_the_persona_file, change_a_model_in_both_files,
        change_a_band, change_a_seniority_name, change_a_title,
        drop_a_persona_from_the_roster, add_a_persona_to_the_roster,
        drop_a_persona_from_the_persona_file, drop_a_persona_from_both_files)]
)


@pytest.mark.parametrize("name,change", CONTROLS, ids=[c[0] for c in CONTROLS])
def test_one_changed_input_is_caught(inputs, name, change):
    personas, roster, marks = copies(inputs)
    assert not caught(outcome(personas, roster, marks)), "the copies already differ"
    change(personas, roster, marks)
    assert (personas, roster, marks) != tuple(inputs), "the control changed nothing"
    assert caught(outcome(personas, roster, marks)), "not caught: %s" % name


REMOVALS = (
    [("VALUES", v) for v in ("Y", "N", "na_item", "na_agent", "abstain")]
    + [("EFFORT", k) for k in ("low", "medium", "high", "xhigh")]
    + [("MODEL", k) for k in ("haiku", "sonnet", "opus")]
)


@pytest.mark.parametrize("constant,name", REMOVALS, ids=["%s-%s" % r for r in REMOVALS])
def test_one_name_removed_from_a_constant_is_caught(inputs, monkeypatch, constant, name):
    old = getattr(T, constant)
    assert name in old
    new = ({k: v for k, v in old.items() if k != name} if isinstance(old, dict)
           else tuple(v for v in old if v != name))
    monkeypatch.setattr(T, constant, new)
    assert caught(outcome(*inputs))


def test_a_changed_effort_label_is_caught(inputs, monkeypatch):
    monkeypatch.setattr(T, "EFFORT", dict(T.EFFORT, xhigh="max"))
    assert caught(outcome(*inputs))


# ------------------------------------------------------------- the LaTeX block

@pytest.fixture(scope="module")
def block(inputs):
    return T.latex(*T.build(*inputs))


def test_the_block_holds_the_literal_cells(block):
    lines = [ln for ln in block.splitlines() if re.match(r"R\d+ & ", ln)]
    cells = [tuple(c.strip() for c in ln[:-2].split(" & ")) for ln in lines]
    assert all(ln.endswith("\\\\") for ln in lines)
    assert cells == [(r[0], r[1], r[2], r[3], r[4], str(r[6]), r[7]) for r in EXPECTED]
    total = next(ln for ln in block.splitlines() if ln.startswith("All & "))
    assert [c.strip() for c in total[:-2].split("&")] == ["All", "", "", "", "",
                                                         "3,814", "93.5"]


def test_the_caption_states_the_literal_counts(block):
    caption = block[block.index("\\caption{"):block.index("\\label{")]
    assert sorted(re.findall(r"\d+", caption), key=int) == ["12", "15", "34", "510"]
    assert "The ten simulated reviewers" in caption


def test_the_block_is_one_table_of_seven_columns(block):
    assert block.count("{") == block.count("}")
    for env in ("table", "tabular"):
        assert block.count("\\begin{%s}" % env) == block.count("\\end{%s}" % env) == 1
    assert block.count("\\label{tab:si-personas}") == 1
    spec = re.search(r"\\begin\{tabular\}\{@\{\}(.*)@\{\}\}", block).group(1)
    assert len(re.sub(r"\{[^}]*\}", "", spec)) == 7
    header = next(ln for ln in block.splitlines() if ln.startswith("Persona & "))
    assert header.count(" & ") == 6


# -------------------------------------------------------------- the draft file

def test_the_committed_draft_is_a_new_build(inputs):
    assert T.DRAFT.read_text() == T.draft(*T.build(*inputs)), (
        "si_personas_table_draft.md is stale: run table_si_personas.py")


def test_the_generator_writes_markdown_and_no_tex_file():
    assert T.DRAFT.suffix == ".md"
    assert T.DRAFT.parent == SCRIPT.parent
