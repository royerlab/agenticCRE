"""Terminal answers should never contain accidental empty selections."""

from io import StringIO

import pytest

from agenticcre.cli.questions import read_answer
from agenticcre.cli.theme import make_console


@pytest.mark.parametrize("raw", ["1, 2,", " , name, 2", "1, , day,", "Name, Day"])
def test_multi_select_discards_blank_items(monkeypatch, raw):
    monkeypatch.setattr("builtins.input", lambda: raw)
    assert read_answer(make_console(file=StringIO()), ["Name", "Day"], multi=True) == "Name, Day"


@pytest.mark.parametrize("raw", ["", "  ", ",", ", ,", " ,\t,, "])
def test_multi_select_with_no_choices_cancels(monkeypatch, raw):
    monkeypatch.setattr("builtins.input", lambda: raw)
    with pytest.raises(EOFError, match="cancelled"):
        read_answer(make_console(file=StringIO()), ["Name", "Day"], multi=True)


def test_free_text_retains_commas(monkeypatch):
    monkeypatch.setattr("builtins.input", lambda: "Hello, Alex")
    assert read_answer(make_console(file=StringIO()), []) == "Hello, Alex"
