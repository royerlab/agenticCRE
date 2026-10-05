"""Missing discovery data must constrain planning before a model/tool call."""
from unittest.mock import Mock

import pytest

from agenticcre import paths as manifest_paths
from agenticcre.data import paths
from agenticcre.data_capabilities import ARTIFACT_KEYS, data_preflight, format_data_preflight


@pytest.fixture
def isolated_data(monkeypatch, tmp_path):
    # Empty cache and configs; never borrow this test machine's lab filesystem.
    manifest = manifest_paths.load_manifest()
    clean = {name: {k: v for k, v in rec.items() if k != "legacy_default"}
             for name, rec in manifest["artifacts"].items()}
    monkeypatch.setattr(manifest_paths, "load_manifest", lambda: {"artifacts": clean})
    for env in paths.KEYS.values():
        monkeypatch.delenv(env, raising=False)
    for rec in clean.values():
        for env in [rec.get("env_var"), *rec.get("env_aliases", [])]:
            if env:
                monkeypatch.delenv(env, raising=False)
    monkeypatch.setenv("AGENTICCRE_DATA_DIR", str(tmp_path / "cache"))
    monkeypatch.setenv("AGENTICCRE_REPO_ROOT", str(tmp_path / "repo"))
    monkeypatch.setenv("AGENTICCRE_PATHS_FILE", str(tmp_path / "absent.yaml"))
    monkeypatch.setattr("agenticcre.data_capabilities.importlib.util.find_spec", lambda name: None)
    paths.reset_cache()
    yield tmp_path
    paths.reset_cache()


def stage(name, content="fixture\n"):
    dest = manifest_paths.cache_path(name)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(content)
    return dest


def test_empty_cache_declares_all_unpublished_inputs_before_planning(isolated_data):
    snapshot = data_preflight()
    assert set(snapshot["artifacts"]) == set(ARTIFACT_KEYS)
    assert all(item["status"] == "unavailable" for item in snapshot["artifacts"].values())
    assert all(item["source_error"] for item in snapshot["artifacts"].values())
    assert all(item["status"] == "unavailable" for item in snapshot["capabilities"].values())
    context = format_data_preflight(snapshot)
    assert "Do not plan or delegate an unavailable analysis as runnable" in context
    assert "Missing precomputed embeddings do not disable" in context


@pytest.mark.parametrize("harness", [False, True])
def test_real_sdk_options_include_preflight_in_every_planning_role(isolated_data, harness):
    from agenticcre.agent import AgenticCREAgent
    agent = AgenticCREAgent(use_harness=harness, verbose=False)
    options = agent._build_options("design an enhancer")
    snapshot = agent._result.metadata["data_preflight"]
    assert snapshot["capabilities"]["peaks_from_de_genes"]["status"] == "unavailable"
    for prompt in [options.system_prompt, *(role.prompt for role in options.agents.values())]:
        assert "Discovery data preflight (before planning)" in prompt
        assert "atac_peaks_near_tss: unavailable" in prompt
        assert "zebrahub_rna_master: unavailable" in prompt
    assert "mcp__discovery__*" in options.allowed_tools  # Stable tool inventory.


def test_staged_valid_rna_atlas_is_consumed_despite_unpublished_source(isolated_data):
    import anndata as ad
    import numpy as np
    from agenticcre.sdk.tools.de_tools import _load_atlas
    dest = manifest_paths.cache_path("zebrahub_rna_master")
    dest.parent.mkdir(parents=True, exist_ok=True)
    ad.AnnData(np.array([[1., 2.], [3., 4.]])).write_h5ad(dest)
    snapshot = data_preflight()
    item = snapshot["artifacts"]["zebrahub_rna_master"]
    assert item["status"] == "local-file-present"
    assert item["source_error"]  # Pending publication does not disable local data.
    assert snapshot["capabilities"]["de_analysis (default Zebrahub atlas)"]["status"] == "data-present"
    assert _load_atlas().shape == (2, 2)


def test_configured_missing_path_overrides_cache_and_stays_unavailable(isolated_data, monkeypatch):
    stage("zebrahub_rna_master")
    monkeypatch.setenv("AGENTICCRE_ZEBRAHUB_MASTER", str(isolated_data / "absent.h5ad"))
    assert data_preflight()["artifacts"]["zebrahub_rna_master"]["status"] == "unavailable"


def test_peak_cache_alone_does_not_advertise_external_utility(isolated_data):
    dest = stage("peak_metadata_cache_v3")
    snapshot = data_preflight()
    assert paths.resolve("peak_cache") == str(dest)
    assert snapshot["artifacts"]["peak_metadata_cache_v3"]["status"] == "local-file-present"
    assert snapshot["capabilities"]["peaks_from_de_genes"]["missing"] == ["marker_gene_peaks utility"]


def test_atac_h5ad_alone_never_generates_synthetic_peaks(isolated_data, monkeypatch):
    from agenticcre.sdk.tools import atac_tools
    stage("zebrahub_atac_h5ad")
    simulate = Mock(side_effect=AssertionError("synthetic data must not be returned"))
    monkeypatch.setattr(atac_tools, "_simulate_atac_peaks", simulate)
    assert data_preflight()["capabilities"]["atac_peaks_near_tss"]["status"] == "unavailable"
    availability = atac_tools.atac_check_availability("zebrahub", "15somites")
    assert availability["available"] is True
    assert availability["peak_query_available"] is False
    result = atac_tools.atac_peaks_near_tss(["myod1"], timepoint="15somites")
    assert "require a BED file" in result["error"]
    assert result["peaks"] == []
    with pytest.raises(FileNotFoundError, match="require a BED file"):
        atac_tools._load_and_query_atac_peaks([], "zebrahub", "15somites", 2000, 0.1)
    simulate.assert_not_called()


def test_staged_bed_is_both_reported_and_queried(isolated_data):
    from agenticcre.sdk.tools import atac_tools
    stage("zebrahub_atac_peaks_bed", "chr1\t100\t200\tpeak1\t0.8\n")
    assert data_preflight()["capabilities"]["atac_peaks_near_tss"]["status"] == "data-present"
    peaks = atac_tools._load_and_query_atac_peaks(
        [{"gene": "test", "chrom": "chr1", "tss": 150}], "zebrahub", "15somites", 2000, 0.1
    )
    assert len(peaks) == 1
    assert peaks[0]["peak_start"] == 100
    assert peaks[0]["peak_end"] == 200


@pytest.mark.parametrize("kind,present", [("missing", False), ("directory", False), ("file", True)])
def test_atlas_discovery_reports_actual_files(isolated_data, monkeypatch, kind, present):
    from agenticcre.sdk.tools import atlas_tools
    local = isolated_data / "atlas.h5ad"
    if kind == "directory":
        local.mkdir()
    elif kind == "file":
        local.write_text("fixture")
    registry = {"zebrafish": {"fixture": {"name": "Fixture", "local_paths": {"RNA": str(local)}}}}
    monkeypatch.setattr(atlas_tools, "_load_registry", lambda: registry)
    assert atlas_tools.atlas_search("zebrafish")["atlases"][0]["has_local_data"] is present
    assert atlas_tools.atlas_info("fixture")["has_local_data"] is present


def test_mammalian_prompts_do_not_get_zebrafish_data_restrictions(isolated_data):
    assert format_data_preflight(data_preflight("human")) == ""


@pytest.mark.parametrize("kind", ["missing", "directory", "empty"])
def test_invalid_explicit_atlas_never_uses_valid_default(isolated_data, monkeypatch, kind):
    import anndata as ad
    import numpy as np
    from agenticcre.sdk.tools.de_tools import _load_atlas
    default = manifest_paths.cache_path("zebrahub_rna_master")
    default.parent.mkdir(parents=True, exist_ok=True)
    ad.AnnData(np.ones((1, 1))).write_h5ad(default)
    assert _load_atlas().shape == (1, 1)
    explicit = isolated_data / "requested.h5ad"
    if kind == "directory":
        explicit.mkdir()
    reader = Mock(side_effect=AssertionError("default must not be read"))
    monkeypatch.setattr(ad, "read_h5ad", reader)
    with pytest.raises(FileNotFoundError, match="Explicit atlas_path.*not an existing file"):
        _load_atlas("" if kind == "empty" else str(explicit))
    reader.assert_not_called()


def test_imported_peak_wrapper_uses_newly_configured_tree(isolated_data, monkeypatch):
    import sys
    from agenticcre.sdk.tools import peaks_parts_list_tools as peaks
    # Import the wrapper before staging/configuring its default tree.
    assert data_preflight()["capabilities"]["peaks_from_de_genes"]["status"] == "unavailable"
    multiome = isolated_data / "new-multiome"
    base = multiome / "zebrahub-multiome-analysis"
    cache = base / "notebooks/EDA_peak_parts_list/outputs/V3/peak_metadata_cache.parquet"
    cache.parent.mkdir(parents=True)
    cache.write_text("staged fixture")
    utility = base / "scripts/utils/marker_gene_peaks.py"
    utility.parent.mkdir(parents=True)
    utility.write_text(
        "from pathlib import Path\nimport pandas as pd\n"
        "def peaks_for_genes(*, cache_path, **kwargs):\n"
        "    assert Path(cache_path).read_text() == 'staged fixture'\n"
        "    return pd.DataFrame()\n"
    )
    monkeypatch.setenv("AGENTICCRE_ZEBRAHUB_MULTIOME_DIR", str(multiome))
    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.delitem(sys.modules, "marker_gene_peaks", raising=False)
    try:
        snapshot = data_preflight()
        assert snapshot["capabilities"]["peaks_from_de_genes"]["status"] == "data-present"
        result = peaks.peaks_from_de_genes(["fixture"], side="both")
        assert "error" not in result
        assert result["cache_path"] == str(cache)
        assert sys.modules["marker_gene_peaks"].__file__ == str(utility)
    finally:
        sys.modules.pop("marker_gene_peaks", None)
