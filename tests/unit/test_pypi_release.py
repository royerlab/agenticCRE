"""Offline release gates. No Git operations or calls to a package index."""

from pathlib import Path
import re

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
