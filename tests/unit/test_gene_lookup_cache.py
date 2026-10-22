"""Unit tests for the gene_lookup cache guard and its data-file resolution.

Issue #473: ``_build_indices()`` published ``_GENE_TO_CELLTYPE`` before the
tissue-groups JSON had loaded. When that load raised, the first call failed
loudly and every later call returned early from the half-built index.
"""

import json
from pathlib import Path

import pytest

from agenticcre.utils import gene_lookup

TISSUE_GROUPS_FILE = "celltype_tissue_groups_refined.json"

# A marker that only the tissue-groups JSON contributes. It is absent from the
# index whenever the JSON failed to load.
JSON_ONLY_GENE = "myl7"


@pytest.fixture(autouse=True)
def clear_gene_lookup_caches():
    """Reset the module caches around each test so order does not matter."""

    def clear():
        gene_lookup._GENE_TO_CELLTYPE = None
        gene_lookup._CELLTYPE_TO_MARKERS = None
        gene_lookup._CELLTYPE_TO_GROUP = None
        gene_lookup._GROUP_DATA = None

    clear()
    yield
    clear()


def _fail_on_json(monkeypatch, calls):
    """Make the tissue-groups load raise, and count the attempts."""

    def failing_loader():
        calls.append(1)
        raise FileNotFoundError("tissue groups JSON is missing")

    monkeypatch.setattr(gene_lookup, "_load_tissue_groups", failing_loader)


@pytest.mark.unit
def test_second_lookup_after_json_failure_raises_again(monkeypatch):
    """A failed build must not leave a partial index that later calls answer from."""
    calls = []
    _fail_on_json(monkeypatch, calls)

    with pytest.raises(FileNotFoundError):
        gene_lookup.lookup_target_celltype("tbxta")

    with pytest.raises(FileNotFoundError):
        gene_lookup.lookup_target_celltype("tbxta")

    assert len(calls) == 2, "the second call reused the half-built index"
    assert gene_lookup._GENE_TO_CELLTYPE is None


@pytest.mark.unit
def test_other_entry_points_also_retry_after_a_failure(monkeypatch):
    """get_marker_genes and get_tissue_group share the guard, so they share the fix."""
    calls = []
    _fail_on_json(monkeypatch, calls)

    with pytest.raises(FileNotFoundError):
        gene_lookup.get_marker_genes("notochord")

    with pytest.raises(FileNotFoundError):
        gene_lookup.get_tissue_group("notochord")

    with pytest.raises(FileNotFoundError):
        gene_lookup.list_known_celltypes()

    assert len(calls) == 3


@pytest.mark.unit
def test_build_recovers_once_the_json_loads(monkeypatch):
    """After the JSON becomes readable, the next call serves the complete index."""
    calls = []
    _fail_on_json(monkeypatch, calls)

    with pytest.raises(FileNotFoundError):
        gene_lookup.lookup_target_celltype(JSON_ONLY_GENE)

    monkeypatch.undo()

    assert gene_lookup.lookup_target_celltype(JSON_ONLY_GENE) is not None
    assert gene_lookup.get_tissue_group("notochord") is not None


@pytest.mark.unit
def test_resolve_prefers_the_bundled_copy_over_the_repository_copy(tmp_path):
    """Both copies exist and differ, so the returned file names the winner.

    A resolver that reads the repository first and only falls back to the
    bundled copy satisfies a test that creates the bundled copy alone. This
    one creates both, so the preference order is what the assertion reads.
    """
    package_root = tmp_path / "src" / "agenticcre"
    bundled = package_root / "_resources" / "data" / TISSUE_GROUPS_FILE
    bundled.parent.mkdir(parents=True)
    bundled.write_text(json.dumps({"origin": "bundled"}))
    repository = tmp_path / "data" / TISSUE_GROUPS_FILE
    repository.parent.mkdir(parents=True)
    repository.write_text(json.dumps({"origin": "repository"}))

    resolved = gene_lookup._resolve_tissue_groups_path(package_root)

    assert resolved == bundled
    assert json.loads(resolved.read_text()) == {"origin": "bundled"}


@pytest.mark.unit
def test_resolve_reads_a_wheel_that_has_no_source_layout_above_it(tmp_path):
    """site-packages/agenticcre has no src/ parent, and the wheel still resolves.

    The checkout guard must sit on the fallback branch only. Guarding the
    bundled branch with it would break every wheel install.
    """
    package_root = tmp_path / "lib" / "site-packages" / "agenticcre"
    bundled = package_root / "_resources" / "data" / TISSUE_GROUPS_FILE
    bundled.parent.mkdir(parents=True)
    bundled.write_text(json.dumps({"origin": "bundled"}))

    assert gene_lookup._resolve_tissue_groups_path(package_root) == bundled


@pytest.mark.unit
def test_resolve_falls_back_to_the_source_checkout(tmp_path):
    """An editable install keeps reading the canonical file at the repository root."""
    package_root = tmp_path / "src" / "agenticcre"
    package_root.mkdir(parents=True)
    source_copy = tmp_path / "data" / TISSUE_GROUPS_FILE
    source_copy.parent.mkdir(parents=True)
    source_copy.write_text(json.dumps({"origin": "repository"}))

    resolved = gene_lookup._resolve_tissue_groups_path(package_root)

    assert resolved == source_copy
    assert json.loads(resolved.read_text()) == {"origin": "repository"}


@pytest.mark.unit
def test_resolve_ignores_the_data_directory_of_an_unrelated_parent(tmp_path):
    """A stray data/ two levels above a wheel must not supply the file.

    construct/registry.py checks that source_root/src/agenticcre is this
    package before it trusts the walk. An unguarded walk hands back whatever
    data directory happens to sit two levels up.
    """
    package_root = tmp_path / "lib" / "site-packages" / "agenticcre"
    package_root.mkdir(parents=True)
    stray = tmp_path / "lib" / "data" / TISSUE_GROUPS_FILE
    stray.parent.mkdir(parents=True)
    stray.write_text(json.dumps({"origin": "unrelated application"}))

    with pytest.raises(FileNotFoundError):
        gene_lookup._resolve_tissue_groups_path(package_root)


@pytest.mark.unit
def test_tissue_groups_json_is_a_packaged_resource():
    """The build must copy the JSON into the wheel, or the fallback has nothing to find."""
    repo_root = Path(__file__).resolve().parents[2]
    setup_py = repo_root / "setup.py"
    manifest = repo_root / "MANIFEST.in"
    if not setup_py.is_file() or not manifest.is_file():
        pytest.skip("packaging files are absent outside a source checkout")

    entry = f"data/{TISSUE_GROUPS_FILE}"
    assert entry in setup_py.read_text()
    assert entry in manifest.read_text()
