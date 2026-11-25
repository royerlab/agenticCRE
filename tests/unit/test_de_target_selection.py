"""DE target selection must be explicit and independent of atlas row order."""

from itertools import permutations
from unittest.mock import Mock

import anndata as ad
import numpy as np
import pandas as pd
import pytest
import scanpy as sc

from agenticcre.sdk.tools import de_tools


# A path that cannot exist on any machine. The fixture hands this back instead of a
# resolved atlas, so a test that reads it is reading the seam and not the filesystem.
FAKE_ATLAS = "/nonexistent/de_target_selection_fixture.h5ad"


def _atlas(labels, timepoints=None):
    """Twelve cells per label keep selection tests past the minimum-size guard."""
    if timepoints is None:
        timepoints = ["16hpf"] * len(labels)
    obs = pd.DataFrame({
        "celltype": np.repeat(labels, 12),
        "timepoint": np.repeat(timepoints, 12),
    }, index=[f"cell_{i}" for i in range(len(labels) * 12)])
    return ad.AnnData(np.ones((len(obs), 1)), obs=obs)


@pytest.fixture
def de_backend(monkeypatch):
    """Exercise real AnnData selection while recording the statistical boundary."""
    rank = Mock()
    monkeypatch.setattr(sc.tl, "rank_genes_groups", rank)
    monkeypatch.setattr(sc.get, "rank_genes_groups_df", Mock(return_value=pd.DataFrame({
        "names": ["marker"],
        "logfoldchanges": [2.0],
        "pvals": [0.001],
        "pvals_adj": [0.01],
    })))

    def load(adata):
        # de_analysis touches the filesystem twice: it resolves a path, then reads
        # it. Patch both. Patching only the read left these tests passing on a
        # machine that has the atlas and failing on one that does not, which is
        # how all fifteen went red on CI while staying green on HPC (#559).
        monkeypatch.setattr(de_tools, "_resolve_atlas_path", lambda atlas_path=None: FAKE_ATLAS)
        monkeypatch.setattr(de_tools, "_load_atlas", lambda atlas_path: adata)
        return rank

    return load


@pytest.mark.parametrize("labels", list(permutations([
    "neural crest", "neural tube", "neural plate",
])))
def test_partial_query_refuses_all_ambiguous_row_orders(de_backend, labels):
    rank = de_backend(_atlas(labels))

    result = de_tools.de_analysis("neural")

    assert "ambiguous" in result["error"].lower()
    assert "exact label" in result["error"]
    assert result["matching_celltypes"] == ["neural crest", "neural plate", "neural tube"]
    assert result["celltype"] == "neural"
    assert result["timepoint"] == "16hpf"
    assert "genes" not in result
    rank.assert_not_called()


@pytest.mark.parametrize("labels,query,target", [
    (["neural crest", "neural", "neural tube"], "neural", "neural"),
    (["neural crest", "Neural", "neural tube"], "NEURAL", "Neural"),
    (["myotome", "Neural Crest"], "crest", "Neural Crest"),
    (["Neural", "neural", "neural crest"], "neural", "neural"),
    (["neural", "Neural", "neural crest"], "Neural", "Neural"),
])
def test_unambiguous_matches_select_the_requested_group(de_backend, labels, query, target):
    rank = de_backend(_atlas(labels))

    result = de_tools.de_analysis(query)

    assert "error" not in result
    assert result["celltype"] == target
    assert result["genes"] == ["marker"]
    assert result["n_cells_target"] == 12
    assert result["n_cells_background"] == 12 * (len(labels) - 1)
    rank.assert_called_once()
    assert rank.call_args.kwargs["groups"] == [target]


@pytest.mark.parametrize("labels", [
    ["Neural", "neural", "neural crest"],
    ["neural crest", "neural", "Neural"],
])
def test_case_insensitive_exact_match_must_be_unique(de_backend, labels):
    rank = de_backend(_atlas(labels))

    result = de_tools.de_analysis("NEURAL")

    assert "ambiguous" in result["error"].lower()
    assert result["matching_celltypes"] == ["Neural", "neural"]
    assert result["celltype"] == "NEURAL"
    rank.assert_not_called()


def test_matching_only_considers_the_selected_timepoint(de_backend):
    rank = de_backend(_atlas(
        ["neural tube", "neural crest", "myotome"],
        ["24hpf", "16hpf", "16hpf"],
    ))

    result = de_tools.de_analysis("neural", timepoint="16hpf")

    assert "error" not in result
    assert result["celltype"] == "neural crest"
    assert result["n_cells_target"] == 12
    assert result["n_cells_background"] == 12
    rank.assert_called_once()
    assert rank.call_args.args[0].n_obs == 24


def test_no_match_retains_available_labels(de_backend):
    rank = de_backend(_atlas(["neural tube", "neural crest"]))

    result = de_tools.de_analysis("myotome")

    assert "not found" in result["error"]
    assert result["available_celltypes"] == ["neural crest", "neural tube"]
    assert result["celltype"] == "myotome"
    rank.assert_not_called()


def test_selection_runs_where_no_atlas_file_exists(de_backend, monkeypatch, tmp_path):
    """The fixture must insulate every test here from the filesystem.

    Selection is about row order and label matching. It needs no file. These
    tests nonetheless failed on CI and passed on HPC, because the fixture patched
    the read and not the path resolution that runs before it (#559). This test
    points every atlas override at a path that does not exist. It fails if a
    future filesystem call is added ahead of the fixture's seam.
    """
    missing = tmp_path / "there_is_no_atlas.h5ad"
    assert not missing.exists()
    for name, (_manifest, _key, env_keys) in de_tools._ATLAS_SOURCES.items():
        for env_key in env_keys:
            monkeypatch.setenv(env_key, str(missing))

    rank = de_backend(_atlas(["neural crest", "myotome"]))

    result = de_tools.de_analysis("neural crest", timepoint="16hpf")

    assert "error" not in result
    assert result["celltype"] == "neural crest"
    assert result["n_cells_target"] == 12
    rank.assert_called_once()


def test_the_fixture_seam_is_the_only_thing_standing_between_these_tests_and_disk(monkeypatch):
    """Without the fixture, this call reaches the filesystem and refuses.

    Pairs with the test above. That one shows the seam holds; this one shows the
    seam is load-bearing, so neither can pass for the wrong reason.
    """
    monkeypatch.setenv("ZEBRAHUB_ATLAS_PATH", "/nonexistent/atlas.h5ad")
    monkeypatch.setattr(de_tools, "_load_atlas", lambda atlas_path: pytest.fail(
        "_load_atlas was reached; _resolve_atlas_path no longer guards the read"))

    with pytest.raises(FileNotFoundError):
        de_tools.de_analysis("neural crest", timepoint="16hpf")
