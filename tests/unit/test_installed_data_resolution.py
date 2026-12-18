"""The data resolver must work in an installed package, not only in a checkout.

Issue #450: eight modules resolved repository data by walking ``__file__``
parents to a source-checkout root. From ``site-packages/agenticcre/...`` that
walk leaves the package and lands in the virtual environment, where the files
never exist and an unrelated directory can answer for the package.

These tests build the two real layouts on disk and import the resolver from
each one, so they exercise the ``Path(__file__)`` logic itself rather than a
patched stand-in.
"""

from __future__ import annotations

import importlib.util
import shutil
from pathlib import Path

import pytest

from agenticcre.data import paths as installed_paths


REPO = Path(__file__).resolve().parents[2]
RESOLVER_SOURCE = REPO / "src" / "agenticcre" / "data" / "paths.py"

# Every module under src/agenticcre that may walk four or more parents up from
# its own file. A walk that long leaves the package, so the expected answer is
# "none of them". The universe is read from the real source tree below; this
# literal is the oracle, so editing the code cannot edit the expectation.
FILES_ALLOWED_TO_WALK_OUT_OF_THE_PACKAGE: frozenset = frozenset()

WALK_PATTERNS = (
    "parents[3]",
    "parents[4]",
    "parents[5]",
    ".parent.parent.parent.parent",
)


def _load_resolver(package_dir: Path, name: str):
    """Import ``agenticcre/data/paths.py`` as it sits at ``package_dir``."""
    module_path = package_dir / "data" / "paths.py"
    spec = importlib.util.spec_from_file_location(name, module_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def wheel_layout(tmp_path, monkeypatch):
    """``site-packages/agenticcre`` with bundled resources and no checkout.

    The site-packages parent also gets a ``data`` directory holding a decoy
    file. The pre-fix walk resolved into exactly this directory.
    """
    monkeypatch.delenv("AGENTICCRE_REPO_ROOT", raising=False)
    venv = tmp_path / "venv" / "lib" / "python3.11"
    package = venv / "site-packages" / "agenticcre"
    (package / "data").mkdir(parents=True)
    shutil.copy2(RESOLVER_SOURCE, package / "data" / "paths.py")

    bundled = package / "_resources" / "data"
    bundled.mkdir(parents=True)
    (bundled / "task_to_celltype_mapping.json").write_text("{}")

    decoy = venv / "data"
    decoy.mkdir(parents=True)
    (decoy / "task_to_celltype_mapping.json").write_text('{"decoy": true}')
    return package, bundled, decoy


@pytest.fixture
def checkout_layout(tmp_path, monkeypatch):
    """``<root>/src/agenticcre`` with the canonical files under ``<root>/data``."""
    monkeypatch.delenv("AGENTICCRE_REPO_ROOT", raising=False)
    root = tmp_path / "checkout"
    package = root / "src" / "agenticcre"
    (package / "data").mkdir(parents=True)
    shutil.copy2(RESOLVER_SOURCE, package / "data" / "paths.py")

    (root / "data").mkdir()
    (root / "data" / "task_to_celltype_mapping.json").write_text('{"checkout": true}')
    return root, package


def test_wheel_resolves_data_inside_the_package(wheel_layout):
    package, bundled, decoy = wheel_layout
    resolver = _load_resolver(package, "wheel_paths")

    resolved = resolver.repo_path("data", "task_to_celltype_mapping.json")

    assert resolved == bundled / "task_to_celltype_mapping.json"
    assert resolved.read_text() == "{}"
    assert resolved.is_relative_to(package)


def test_wheel_resolves_default_demo_inside_the_package(wheel_layout, monkeypatch):
    from agenticcre.cli import demo_data, recordings

    package, bundled, _decoy = wheel_layout
    directory = bundled / "demo" / "adaxial"
    directory.mkdir(parents=True)
    resolver = _load_resolver(package, "wheel_demo_paths")
    # shipped_demo_dir reads the resolver from cli.recordings, not cli.demo_data.
    monkeypatch.setattr(recordings, "paths", resolver)

    resolved = resolver.repo_path("data", "demo", "adaxial")
    assert resolved == directory
    assert resolved.is_relative_to(package)
    assert demo_data.get_default_demo_data_dir() == resolved


def test_wheel_never_resolves_into_the_virtual_environment(wheel_layout):
    package, _bundled, decoy = wheel_layout
    resolver = _load_resolver(package, "wheel_paths_decoy")

    assert resolver.checkout_root() is None
    assert resolver.repo_root() == package / "_resources"
    for parts in (
        ("data", "task_to_celltype_mapping.json"),
        ("data", "similarities", "celltype_similarity_cosine.csv"),
        ("scripts", "slurm", "slurm_tool_runner.sh"),
        ("configs", "llm.yaml"),
    ):
        resolved = resolver.repo_path(*parts)
        assert not resolved.is_relative_to(decoy)
        assert resolved.is_relative_to(package)


def test_wheel_without_bundled_resources_stays_inside_the_package(tmp_path, monkeypatch):
    monkeypatch.delenv("AGENTICCRE_REPO_ROOT", raising=False)
    package = tmp_path / "site-packages" / "agenticcre"
    (package / "data").mkdir(parents=True)
    shutil.copy2(RESOLVER_SOURCE, package / "data" / "paths.py")
    resolver = _load_resolver(package, "bare_wheel_paths")

    assert resolver.bundled_root() is None
    assert resolver.repo_root() == package


def test_checkout_resolves_the_source_tree(checkout_layout):
    root, package = checkout_layout
    resolver = _load_resolver(package, "checkout_paths")

    assert resolver.checkout_root() == root
    assert resolver.repo_root() == root
    resolved = resolver.repo_path("data", "task_to_celltype_mapping.json")
    assert resolved == root / "data" / "task_to_celltype_mapping.json"


def test_checkout_wins_over_bundled_resources(checkout_layout):
    """An editable install reads the files the developer edits."""
    root, package = checkout_layout
    bundled = package / "_resources" / "data"
    bundled.mkdir(parents=True)
    (bundled / "task_to_celltype_mapping.json").write_text('{"bundled": true}')
    resolver = _load_resolver(package, "editable_paths")

    resolved = resolver.repo_path("data", "task_to_celltype_mapping.json")

    assert resolved.read_text() == '{"checkout": true}'


def test_repo_root_env_override_wins_even_when_the_file_is_absent(
    wheel_layout, tmp_path, monkeypatch
):
    package, bundled, _decoy = wheel_layout
    override = tmp_path / "elsewhere"
    monkeypatch.setenv("AGENTICCRE_REPO_ROOT", str(override))
    resolver = _load_resolver(package, "override_paths")

    assert resolver.repo_root() == override
    # The override is an instruction, not a hint: it is honoured even though
    # the bundled copy exists and the override's copy does not.
    assert resolver.repo_path("data", "task_to_celltype_mapping.json") == (
        override / "data" / "task_to_celltype_mapping.json"
    )


def test_repo_path_with_no_parts_is_repo_root(checkout_layout):
    root, package = checkout_layout
    resolver = _load_resolver(package, "empty_parts_paths")
    assert resolver.repo_path() == root


def test_no_module_resolves_data_by_walking_out_of_the_package():
    """Read the universe from the source tree; compare against the literal above."""
    source_root = REPO / "src" / "agenticcre"
    modules = sorted(source_root.rglob("*.py"))
    assert len(modules) > 50, f"read only {len(modules)} modules; the glob is wrong"

    offenders = set()
    for module in modules:
        text = module.read_text(encoding="utf-8")
        if any(pattern in text for pattern in WALK_PATTERNS):
            offenders.add(module.relative_to(REPO).as_posix())

    assert offenders == set(FILES_ALLOWED_TO_WALK_OUT_OF_THE_PACKAGE), (
        "these modules walk four or more parents up from their own file, which "
        "leaves the installed package. Resolve through agenticcre.data.paths "
        f"instead: {sorted(offenders)}"
    )


def test_the_walk_guard_can_fire(tmp_path):
    """A guard that matches nothing is indistinguishable from a guard that broke."""
    probe = tmp_path / "probe.py"
    probe.write_text("root = Path(__file__).resolve().parents[3]\n")
    text = probe.read_text(encoding="utf-8")
    assert any(pattern in text for pattern in WALK_PATTERNS)


def test_installed_resolver_agrees_with_the_tree_it_was_imported_from(monkeypatch):
    """The resolver reads the tree it lives in, whichever tree that is.

    Pin the answer to the imported module rather than to this worktree: a
    non-editable install has no checkout at all, and asserting REPO would then
    fail for a reason that has nothing to do with issue #450.
    """
    monkeypatch.delenv("AGENTICCRE_REPO_ROOT", raising=False)
    package = Path(installed_paths.__file__).resolve().parents[1]
    checkout = installed_paths.checkout_root()

    if checkout is None:
        assert installed_paths.repo_root().is_relative_to(package)
    else:
        assert (checkout / "src" / "agenticcre").resolve() == package
        assert installed_paths.repo_root() == checkout
