"""Offline release gates. No Git operations or calls to a package index."""

from pathlib import Path
import re

from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
import pytest
import yaml

from scripts import check_release


ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows-draft/publish-pypi.yaml"


@pytest.fixture
def project():
    return check_release.tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]


def test_version_and_beta_status(project):
    version = check_release.check_version(project, ROOT)
    assert check_release.check_version(project, ROOT, "v" + version) == version
    if check_release.Version(version).pre and check_release.Version(version).pre[0] == "b":
        assert "Development Status :: 4 - Beta" in project["classifiers"]
    for tag in (version, f"v{version}+local", "v0.0.0", ""):
        with pytest.raises(ValueError, match="release tag"):
            check_release.check_version(project, ROOT, tag)


@pytest.mark.parametrize("stale", ["CITATION.cff", "src/agenticcre/__init__.py"])
def test_manual_build_rejects_stale_version(project, tmp_path, stale):
    for filename in ("CITATION.cff", "src/agenticcre/__init__.py"):
        path = tmp_path / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        content = (ROOT / filename).read_text()
        if stale == filename:
            content = content.replace(project["version"], "0.0.0")
        path.write_text(content)
    with pytest.raises(ValueError, match="0.0.0"):
        check_release.check_version(project, tmp_path)


def test_publish_permissions_and_artifact_identity():
    workflow = yaml.load(WORKFLOW.read_text(), Loader=yaml.BaseLoader)
    assert workflow["permissions"] == {}
    jobs = workflow["jobs"]
    for name, job in jobs.items():
        actions = [step["uses"] for step in job["steps"] if "uses" in step]
        assert all(re.search(r"@[a-f0-9]{40}$", action) for action in actions)
        if name in ("publish-pypi", "publish-testpypi"):
            assert job["permissions"] == {"id-token": "write"}
            assert set(job["needs"]) == {"build", "smoke"}
            assert job["environment"]["name"] == name.removeprefix("publish-")
            assert [step["uses"].split("@")[0] for step in job["steps"]] == [
                "actions/download-artifact", "pypa/gh-action-pypi-publish",
            ]
        else:
            assert job["permissions"] == {"contents": "read"}
        if name != "build":
            download, = [step for step in job["steps"]
                         if step.get("uses", "").startswith("actions/download-artifact@")]
            assert download["with"]["artifact-ids"] == "${{ needs.build.outputs.artifact-id }}"
            assert download["with"]["digest-mismatch"] == "error"


def test_manual_tag_dispatch_cannot_publish():
    workflow = yaml.load(WORKFLOW.read_text(), Loader=yaml.BaseLoader)
    assert workflow["on"]["workflow_dispatch"]["inputs"]["target"]["default"] == "verify"
    jobs = workflow["jobs"]
    # Require each guard to be a top-level conjunction. A tag ref alone can
    # also occur on workflow_dispatch and on tag deletion.
    production = jobs["publish-pypi"]
    rehearsal = jobs["publish-testpypi"]
    assert set(production["if"].split(" && ")) == {
        "github.event_name == 'push'", "github.ref_type == 'tag'",
        "startsWith(github.ref, 'refs/tags/v')", "github.ref_protected",
        "github.event.created", "!github.event.deleted", "!github.event.forced",
    }
    assert set(rehearsal["if"].split(" && ")) == {
        "github.event_name == 'workflow_dispatch'", "github.ref == 'refs/heads/main'",
        "inputs.target == 'testpypi'",
    }
    assert rehearsal["steps"][-1]["with"]["repository-url"] == "https://test.pypi.org/legacy/"
    assert "with" not in production["steps"][-1]


def test_install_instructions_pin_the_declared_beta(project):
    for filename in ("README.md", "docs/pypi.md"):
        text = (ROOT / filename).read_text(encoding="utf-8")
        assert f"python -m pip install 'agenticcre=={project['version']}'" in text
        assert f"AgenticCRE v{project['version']}" in text


def test_rebuild_preserves_previous_candidate(project, tmp_path, monkeypatch):
    monkeypatch.setattr(check_release, "ROOT", tmp_path)
    calls = []
    monkeypatch.setattr(check_release.subprocess, "run", lambda command, **kw: calls.append(command))
    first = check_release.build_pair(None, project["version"])
    marker = first / "old.whl"
    marker.write_bytes(b"prior build")
    with pytest.raises(ValueError, match="Refusing to mix"):
        check_release.build_pair(first, project["version"])
    second = check_release.build_pair(None, project["version"])
    assert first != second
    assert marker.read_bytes() == b"prior build"
    assert [cmd[-1] for cmd in calls] == [str(first.resolve()), str(second.resolve())]


def test_makefile_has_no_local_upload():
    makefile = (ROOT / "Makefile").read_text()
    assert "twine upload" not in makefile
    assert "Local uploads disabled" in makefile


def test_smoke_uses_only_local_files_when_wheelhouse_supplied(tmp_path, monkeypatch):
    from scripts import smoke_release

    calls = []
    monkeypatch.setattr(smoke_release.venv, "create", lambda *args, **kwargs: None)
    monkeypatch.setattr(smoke_release.subprocess, "run", lambda command, **kw: calls.append(command))
    wheel = tmp_path / "example.whl"
    smoke_release.install_and_test(wheel, "1.2.3", tmp_path)
    install, check, smoke = calls
    assert "--no-index" in install and str(tmp_path) in install
    assert str(wheel) in install
    assert check[-1] == "check"
    assert smoke[-2:] == ["1.2.3", str(wheel)]
    assert install[0] == check[0] == smoke[0]


# #870: a wheel cannot apply a constraints file, so the bound that holds an
# install to the validated torch has to be in the package metadata. The two
# version sets below are literals. Reading either from the declaration under
# test would make these tests pass for any bound at all, including none.
VALIDATED_TORCH = "2.6.0"
TORCH_VERSIONS_AN_UNBOUNDED_RESOLVE_PICKED = ("2.7.0", "2.11.0", "2.14.1", "2.15.0", "2.16.0")


def _torch_bound(project, extra=None):
    """Every torch specifier that `pip install agenticcre[extra]` applies.

    The base dependencies always apply, and an extra can name the package
    itself, as `ledidi` names `agenticcre[grelu]`, so follow those too.
    """
    bound = SpecifierSet()
    pending = [None] if extra is None else [None, extra]
    seen = set()
    while pending:
        name = pending.pop()
        if name in seen:
            continue
        seen.add(name)
        group = project["dependencies"] if name is None else project["optional-dependencies"][name]
        for raw in group:
            requirement = Requirement(raw)
            if requirement.name == "agenticcre":
                pending.extend(requirement.extras)
            elif requirement.name == "torch":
                bound &= requirement.specifier
    return bound


@pytest.mark.parametrize("extra", ["grelu", "ledidi"])
def test_the_scientific_extras_hold_an_install_to_the_validated_torch(project, extra):
    bound = _torch_bound(project, extra)
    assert VALIDATED_TORCH in bound, f"{extra} bound {bound} excludes the validated torch"
    for version in TORCH_VERSIONS_AN_UNBOUNDED_RESOLVE_PICKED:
        assert version not in bound, f"{extra} bound {bound} admits torch {version}"


def test_the_declared_bound_and_the_constraints_file_name_one_version(project):
    pins = {}
    for line in (ROOT / "requirements/validation/grelu-bootstrap.txt").read_text().splitlines():
        line = line.split("#")[0].strip()
        if line:
            requirement = Requirement(line)
            pins[requirement.name] = [specifier.version for specifier in requirement.specifier]
    assert pins["torch"] == [VALIDATED_TORCH]
    assert VALIDATED_TORCH in _torch_bound(project, "ledidi")


def test_the_base_install_carries_no_scientific_torch_bound(project):
    # The bound is scoped to the extras on purpose. A base install runs no
    # optimizer, and the acceptance runs measured gReLU, not the base package.
    bound = _torch_bound(project)
    assert VALIDATED_TORCH in bound
    for version in TORCH_VERSIONS_AN_UNBOUNDED_RESOLVE_PICKED:
        assert version in bound, f"base bound {bound} excludes torch {version}"
