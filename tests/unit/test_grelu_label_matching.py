"""Literal model-head resolution; no model weights or inference needed."""
import pandas as pd
import pytest

from agenticcre.tools.grelu_tools import GReLUTools


def make_tools(names):
    tools = GReLUTools(device="cpu")
    tools._model = object()  # Matching only needs the task table.
    tools._tasks_df = pd.DataFrame({"name": names})
    return tools


@pytest.mark.parametrize("label,decoy", [
    ("T cell (CD4)", "T cell CD4"),
    ("CD4+ T cell", "CD444 T cell"),
    ("cell [A]", "cell A"),
    ("cell.1", "cellX1"),
    ("cell|A", "cell"),
    ("cell (", "cell"),
])
def test_punctuation_is_literal_for_listing_and_resolution(label, decoy):
    tools = make_tools([label, decoy])
    assert tools._resolve_celltypes([label]) == [0]
    assert [row["track_idx"] for row in tools.list_celltypes(contains=label)["tracks"]] == [0]


def test_exact_label_wins_over_broader_substrings_but_listing_remains_substring():
    tools = make_tools(["T cell", "CD4 T cell", "B cell", "t CELL"])
    assert tools._resolve_celltypes(["t cell"]) == [0, 3]
    assert tools._resolve_celltypes(["cell"]) == [0, 1, 2, 3]
    assert tools.list_celltypes(contains="T cell")["filtered_count"] == 3
    assert tools._resolve_celltypes([3, "T cell", 0]) == [0, 3]


@pytest.mark.parametrize("dtype", ["string", "category"])
def test_non_object_text_columns_are_searchable(dtype):
    tools = make_tools(["CD4+", "CD4"])
    tools._tasks_df["name"] = tools._tasks_df["name"].astype(dtype)
    assert tools._resolve_celltypes(["CD4+"]) == [0]


def test_assay_filter_is_literal():
    tools = make_tools(["a", "b"])
    tools._tasks_df["assay"] = ["RNA (total)", "RNA total"]
    assert tools.list_celltypes(assay="RNA (total)")["filtered_count"] == 1


@pytest.mark.parametrize("query", ["", "  ", "\t"])
def test_empty_target_does_not_select_every_head(query):
    with pytest.raises(ValueError, match="empty or whitespace"):
        make_tools(["a", "b"])._resolve_celltypes([query])
