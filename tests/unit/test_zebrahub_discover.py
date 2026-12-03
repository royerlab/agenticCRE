"""Offline regression tests for stage-specific Zebrahub expression comparisons."""

import json
from functools import partial
from unittest.mock import MagicMock

import anndata as ad
import numpy as np
import pandas as pd
import pytest
from scipy.sparse import csr_matrix


def _isolate_download_cache(monkeypatch, root):
    """Point ``agenticcre.paths.data_dir()`` at ``root`` for one test.

    ``data_dir()`` reads ``AGENTICCRE_DATA_DIR`` first and only falls back to
    platformdirs, which is the layer that honours ``XDG_CACHE_HOME``. Setting
    ``XDG_CACHE_HOME`` alone therefore redirects nothing whenever
    ``AGENTICCRE_DATA_DIR`` is set, and ``scripts/activate_grelu.sh`` sets it on
    the HPC. These tests then wrote their fake assets into the developer's real
    cache. The 5-byte stub that ``test_truncated_download_is_retried_then_cached``
    leaves there satisfied the size check on the next run, so a later run handed
    that stub to h5py and read "file signature not found" instead of the
    incomplete-download error. Set both variables, so the redirect holds
    whichever branch of ``data_dir()`` runs.
    """
    monkeypatch.setenv("AGENTICCRE_DATA_DIR", str(root))
    monkeypatch.setenv("XDG_CACHE_HOME", str(root))


@pytest.fixture
def discover(tmp_path, monkeypatch):
    from agenticcre.sdk.tools import zebrahub_tools

    labels = np.repeat(["heart", "periderm", "myotome", "heart"], [12, 15, 18, 20])
    stages = ["16hpf"] * 45 + ["24hpf"] * 20
    obs = pd.DataFrame({
        "zebrafish_anatomy_ontology_class": labels,
        "timepoint": stages,
    }, index=[f"cell-{i}" for i in range(len(labels))])
    var = pd.DataFrame({"feature_name": ["marker-a", "marker-b"]},
                       index=["gene-a", "gene-b"])
    counts = np.where((labels == "heart")[:, None], [50, 2], [2, 50])
    atlas = ad.AnnData(csr_matrix(counts), obs=obs, var=var)
    atlas.raw = atlas.copy()
    # Reverse signals in processed X so a regression to the wrong matrix is visible.
    atlas.X = csr_matrix(counts[:, ::-1])
    records = []
    assets = {}
    for selector, subset in (("16hpf", atlas[:45].copy()), ("full", atlas)):
        path = tmp_path / f"{selector}.h5ad"
        subset.write_h5ad(path)
        url = f"https://example.org/{path.name}"
        assets[url] = path.read_bytes()
        records.append({
            "dataset_id": selector + "-id", "title": f"zf_atlas_{selector}_v4_release",
            "cell_count": subset.n_obs,
            "assets": [{"filetype": "H5AD", "url": url, "filesize": path.stat().st_size}],
        })

    def get(url, **kwargs):
        response = MagicMock()
        if url == zebrahub_tools.COLLECTION_URL:
            response.json.return_value = {"datasets": records}
        else:
            response.__enter__.return_value.iter_content.return_value = [assets[url]]
        return response

    _isolate_download_cache(monkeypatch, tmp_path / "cache")
    monkeypatch.setattr(zebrahub_tools.requests, "get", get)
    return zebrahub_tools


@pytest.fixture
def compare(discover):
    return partial(discover.zebrahub_de_genes, timepoint="16hpf")


def test_explicit_reference_uses_only_requested_cells(compare):
    result = compare("heart", off_target_celltypes=["periderm"], top_n=1)

    assert result["data_source"] == "CELLxGENE Discover"
    assert result["dataset_id"] == "16hpf-id"
    assert result["timepoint"] == "16hpf"
    assert result["method"] == "wilcoxon"
    assert result["cell_type_counts"] == {"heart": 12, "periderm": 15}
    assert (result["n_cells_target"], result["n_cells_off"], result["n_cells_used"]) == (12, 15, 27)
    marker, = result["top_genes"]
    assert marker["feature_id"] == "gene-a"
    assert marker["feature_name"] == "marker-a"
    assert marker["log2fc"] > 0
    assert 0 <= marker["adj_pval"] < 0.05
    json.dumps(result, allow_nan=False)


def test_rest_includes_all_other_labels(compare):
    result = compare("heart")

    assert result["cell_type_counts"] == {"heart": 12, "periderm": 15, "myotome": 18}
    assert result["n_cells_off"] == 33
    assert result["n_cells_used"] == 45


@pytest.mark.parametrize("target,references", [
    ("missing", ["periderm"]),
    ("heart", ["periderm", "missing"]),
    ("heart", ["heart"]),
])
def test_invalid_comparison_returns_error_without_rankings(compare, target, references):
    result = compare(target, off_target_celltypes=references)

    assert result["error"]
    assert not result.get("top_genes")


def test_cell_budget_preserves_each_requested_group(compare):
    result = compare("heart", off_target_celltypes=["myotome", "periderm"], max_cells=10)

    counts = result["cell_type_counts"]
    assert set(counts) == {"heart", "periderm", "myotome"}
    assert min(counts.values()) >= 1
    assert result["n_cells_target"] == counts["heart"]
    assert result["n_cells_off"] == counts["myotome"] + counts["periderm"]
    assert sum(counts.values()) == result["n_cells_used"] == 10


def test_unknown_dataset_never_opens_an_asset(discover, monkeypatch):
    def unexpected_download(asset):
        pytest.fail(f"unknown dataset resolved to {asset}")

    monkeypatch.setattr(discover, "_asset_path", unexpected_download)
    result = discover.zebrahub_list_celltypes(dataset="missing-id")
    assert result["error"]


def test_dataset_inventory_and_stage_filtered_celltype_counts(discover):
    inventory = discover.zebrahub_list_datasets()
    assert {row["dataset_id"] for row in inventory["datasets"]} == {"full-id", "16hpf-id"}

    result = discover.zebrahub_list_celltypes(dataset="full-id", timepoint="16hpf")
    assert result["celltypes"] == ["heart", "myotome", "periderm"]
    assert result["cell_type_counts"] == {"heart": 12, "periderm": 15, "myotome": 18}
    all_stages = discover.zebrahub_list_celltypes()
    assert all_stages["dataset_id"] == "full-id"
    assert all_stages["cell_type_counts"]["heart"] == 32


def test_truncated_download_is_retried_then_cached(tmp_path, monkeypatch):
    from agenticcre.sdk.tools import zebrahub_tools

    asset = {"url": "https://example.org/unique-stage.h5ad", "filetype": "H5AD", "filesize": 5}
    _isolate_download_cache(monkeypatch, tmp_path)
    monkeypatch.setattr(zebrahub_tools, "_datasets", lambda: [{
        "dataset_id": "stage-id", "title": "zf_atlas_16hpf_v4_release", "assets": [asset],
    }])
    responses = []
    for chunks in ([b"ab"], [b"ab", b"cde"]):
        response = MagicMock()
        response.__enter__.return_value.iter_content.return_value = iter(chunks)
        responses.append(response)
    get = MagicMock(side_effect=responses)
    monkeypatch.setattr(zebrahub_tools.requests, "get", get)

    result = zebrahub_tools.zebrahub_list_celltypes(timepoint="16hpf")
    assert "incomplete" in result["error"].lower()
    assert not list(tmp_path.rglob("*.h5ad"))
    path = zebrahub_tools._asset_path(asset)
    # The rglob above proves nothing unless the download lands inside tmp_path.
    # Assert the redirect held, so a future regression in it fails here rather
    # than quietly turning that check into one that cannot fail.
    assert tmp_path in path.parents
    assert path.read_bytes() == b"abcde"
    assert zebrahub_tools._asset_path(asset) == path
    assert get.call_count == 2


@pytest.mark.asyncio
async def test_mcp_surfaces_missing_group_as_tool_error(discover):
    from agenticcre.mcp.discovery_server import zebrahub_de_genes_mcp

    response = await zebrahub_de_genes_mcp.handler({
        "target_celltype": "missing", "timepoint": "16hpf",
    })
    assert response["isError"] is True
    assert "missing" in json.loads(response["content"][0]["text"])["error"]
