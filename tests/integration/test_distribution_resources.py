"""Build and install real distributions without relying on a source checkout."""

import ast
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import textwrap
import zipfile

import pytest


REPO = Path(__file__).resolve().parents[2]


def _runtime_resources_from_setup_py():
    """Read the resource list out of setup.py instead of restating it here.

    setup.py owns the list: build_py copies exactly those paths into
    agenticcre/_resources, and the isolated source tree below must hold every
    one of them or the build fails. A second copy of the list in this module
    drifted from setup.py once and broke the build it was meant to check.
    Read it with ast, so collection needs no setuptools import.
    """
    tree = ast.parse((REPO / "setup.py").read_text())
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        if any(isinstance(target, ast.Name) and target.id == "RUNTIME_RESOURCES"
               for target in node.targets):
            return tuple(ast.literal_eval(node.value))
    raise AssertionError("setup.py no longer assigns a literal RUNTIME_RESOURCES tuple")


RUNTIME_FILES = _runtime_resources_from_setup_py()
LICENSE_FILES = (
    "LICENSE", "LICENSE.md", "AUTHORS", "THIRD_PARTY_NOTICES.md",
    "LICENSES/AgenticCRE-BSD-3-Clause.txt", "LICENSES/DanioDecima-LICENSE.md",
    "LICENSES/DanioDecima-NOTICE.txt", "LICENSES/Genentech-Non-Commercial-1.0.txt",
)


def _run_argv(argv, cwd, env):
    result = subprocess.run(
        argv, cwd=cwd, env=env,
        text=True, capture_output=True, timeout=180,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout


def _run(args, cwd, env):
    return _run_argv([sys.executable, *args], cwd, env)


def _install_argv(artifact, target):
    """Pick an installer that can put *artifact* into *target* with no index.

    `python -m pip` is used whenever this interpreter has pip, so the Linux CI
    venv runs exactly the command this test has always run. A `uv` venv ships
    no pip module at all (README, "macOS (Apple Silicon) with `uv`"), and there
    the install fell over with "No module named pip" (issue #625). Fall back to
    `uv pip` against this same interpreter: `--offline` is uv's PIP_NO_INDEX,
    and uv writes no .pyc unless asked, so `--no-compile` needs no counterpart.
    """
    if importlib.util.find_spec("pip") is not None:
        return [sys.executable, "-m", "pip", "install", "--no-deps",
                "--no-build-isolation", "--no-compile",
                "--target", str(target), str(artifact)]
    uv = shutil.which("uv")
    if uv is not None:
        return [uv, "pip", "install", "--python", sys.executable, "--no-deps",
                "--no-build-isolation", "--offline",
                "--target", str(target), str(artifact)]
    pytest.skip("installing the built distribution needs either pip or uv on PATH")


@pytest.fixture(scope="module")
def distributions(tmp_path_factory):
    root = tmp_path_factory.mktemp("distribution-resources")
    source = root / "source"
    source.mkdir()
    # No .git metadata, root checkout configs, editable install, or build cache
    # can rescue omitted resources in this independent source distribution.
    for name in ("pyproject.toml", "setup.py", "MANIFEST.in", "README.md", "docs/pypi.md",
                 *LICENSE_FILES, *RUNTIME_FILES):
        destination = source / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO / name, destination)
    shutil.copytree(
        REPO / "src", source / "src",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.egg-info"),
    )
    # Builds need no model/service credentials. An allowlist also prevents a
    # failed subprocess assertion from echoing secrets in pytest's locals.
    env = {key: os.environ[key] for key in (
        "PATH", "HOME", "LD_LIBRARY_PATH", "TMPDIR", "XDG_CACHE_HOME", "SYSTEMROOT",
    ) if key in os.environ}
    env["PIP_NO_INDEX"] = "1"
    env["PIP_DISABLE_PIP_VERSION_CHECK"] = "1"
    _run(["-m", "build", "--no-isolation", "--sdist", "--wheel", "--outdir", str(root / "dist"),
          str(source)], root, env)
    wheel = next((root / "dist").glob("*.whl"))
    sdist = next((root / "dist").glob("*.tar.gz"))
    return root, env, wheel, sdist


@pytest.mark.parametrize("artifact_kind", ["wheel", "sdist"])
def test_installed_distribution_retains_runtime_resources(distributions, artifact_kind):
    root, env, wheel, sdist = distributions
    artifact = wheel if artifact_kind == "wheel" else sdist
    target = root / (artifact_kind + "-installed")
    outside = root / (artifact_kind + "-working-directory")
    outside.mkdir()
    # An unrelated ancestor config must not override packaged resources.
    unrelated = root / "configs" / "constructs.yaml"
    unrelated.parent.mkdir(exist_ok=True)
    unrelated.write_text("not_the_reporter_config: true\n")
    _run_argv(_install_argv(artifact, target), outside, env)
    for filename in LICENSE_FILES:
        # Older setuptools flattens license paths. Each notice has a unique basename.
        installed, = target.glob(f"agenticcre-*.dist-info/**/{Path(filename).name}")
        assert installed.read_bytes() == (REPO / filename).read_bytes()
    assert (REPO / "LICENSE.md").read_bytes() == (REPO / "LICENSE").read_bytes()
    # -I ignores editable/source PYTHONPATH leakage; the explicitly installed
    # target takes precedence over any pre-existing developer installation.
    smoke = textwrap.dedent('''
        import importlib
        import json
        from pathlib import Path
        import sys
        target = Path(sys.argv[1]).resolve()
        sys.path.insert(0, str(target))
        import agenticcre
        assert Path(agenticcre.__file__).resolve().is_relative_to(target)
        # Issue #450: repo-internal data must resolve inside the installed
        # package, never by walking out of it into the environment.
        from agenticcre.data import paths as data_paths
        assert data_paths.checkout_root() is None, data_paths.checkout_root()
        for parts in (
            ("data", "task_to_celltype_mapping.json"),
            ("data", "celltype_to_task_mapping.json"),
            ("data", "celltype_tissue_groups_refined.json"),
            ("data", "atlases", "atlas_registry.json"),
            ("data", "demo", "adaxial", "trajectory.csv"),
            ("data", "demo", "adaxial", "metadata.json"),
            ("data", "demo", "mhb", "trajectory.csv"),
            ("data", "demo", "mhb", "metadata.json"),
            ("configs", "constructs.yaml"),
        ):
            resolved = data_paths.repo_path(*parts)
            assert resolved.is_file(), resolved
            assert resolved.is_relative_to(target / "agenticcre"), resolved
        # The citation an installed user reads must be the shipped one. Before
        # the fix a wheel served _get_builtin_registry(), whose citation differs.
        from agenticcre.sdk.tools.atlas_tools import _load_registry, _get_builtin_registry
        shipped = _load_registry()["zebrafish"]["zebrahub"]["reference"]
        builtin = _get_builtin_registry()["zebrafish"]["zebrahub"]["reference"]
        assert shipped == "Lange et al., bioRxiv 2023", (shipped, builtin)
        from agenticcre.skills import list_skills, load_skill
        skills = list_skills()
        assert len(skills) == 13, skills
        for role in ("decima", "daniodecima", "grelu-borzoi", "grelu-catlas", "grelu-mpra-gosai"):
            assert load_skill(role), role
        from agenticcre.construct import build_construct, build_scaffold, get_fp_sequence
        assert len(get_fp_sequence("EBFP")) == 717
        construct = build_construct(fp_name="eGFP", insertion_site="pIGLET14a", include_utr=True)
        assert construct.tss_location == ("14", 32826253)
        assert len(construct.cargo_sequence) == len(construct.fp.sequence) + 135
        scaffold = build_scaffold()
        assert scaffold.minimal_promoter_seq
        assert scaffold.transcript_body
        from agenticcre.design.temporal_objective import TemporalSpecificityObjective
        objective = TemporalSpecificityObjective("blood cell", ["2dpf", "3dpf"])
        assert objective.target_tasks_by_timepoint == {"2dpf": [146], "3dpf": [185]}
        # The legacy agents carry their own Agent base class, so they import
        # without the separately distributed virtual-lab package.
        from agenticcre.agents import BiologicalAgent, DesignAgent, MetaAgent
        assert BiologicalAgent("t", "e", "g", "r").prompt.startswith("You are t.")
        assert DesignAgent is not None and MetaAgent is not None
        assert "virtual_lab" not in sys.modules
        servers = []
        for name in ("prediction", "optimization", "analysis", "discovery", "synthesis", "mammalian"):
            module = importlib.import_module(f"agenticcre.mcp.{name}_server")
            server = getattr(module, f"create_{name}_server")()
            assert server["name"] == name
            servers.append(name)
        print(json.dumps({"skills": len(skills), "servers": servers, "package": agenticcre.__file__}))
    ''')
    output = _run(["-I", "-c", smoke, str(target)], outside, env)
    assert '"skills": 13' in output


def test_wheel_claims_only_the_agenticcre_top_level_package(distributions):
    # virtual-lab is a separate PyPI distribution (zou-group/virtual-lab) whose
    # wheel writes virtual_lab/__init__.py and virtual_lab/agent.py. Claiming the
    # same paths makes pip overwrite one distribution's files with the other's,
    # silently, and makes `pip uninstall agenticcre` delete files it does not own.
    _, _, wheel, _ = distributions
    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
        top_level_name = next(name for name in names if name.endswith('.dist-info/top_level.txt'))
        top_level = archive.read(top_level_name).decode().split()
    assert top_level == ['agenticcre'], top_level
    assert [name for name in names if name.startswith('virtual_lab/')] == []


def test_wheel_copies_canonical_runtime_files_without_changes(distributions):
    _, _, wheel, _ = distributions
    with zipfile.ZipFile(wheel) as archive:
        for filename in RUNTIME_FILES:
            assert archive.read("agenticcre/_resources/" + filename) == (REPO / filename).read_bytes()


def test_runtime_resources_come_from_setup_py_and_ship_in_the_sdist():
    """Every path setup.py copies exists here and MANIFEST.in puts it in the sdist.

    This test needs no build, so drift surfaces here instead of as a fixture
    error in every other test of this module.
    """
    assert RUNTIME_FILES, "read no runtime resources from setup.py"
    manifest = (REPO / "MANIFEST.in").read_text()
    for filename in RUNTIME_FILES:
        assert (REPO / filename).is_file(), f"{filename} is listed but absent"
        assert f"include {filename}" in manifest, f"{filename} is missing from MANIFEST.in"


def test_wheel_declares_opt_in_grelu_runtime(distributions):
    _, _, wheel, _ = distributions
    with zipfile.ZipFile(wheel) as archive:
        metadata_name = next(name for name in archive.namelist() if name.endswith('.dist-info/METADATA'))
        metadata = archive.read(metadata_name).decode()
    assert 'Provides-Extra: grelu' in metadata
    assert 'Requires-Dist: grelu==1.1.0; extra == "grelu"' in metadata


def test_wheel_declares_genbank_verifier_dev_dependency(distributions):
    from email import message_from_string
    from packaging.requirements import Requirement

    _, _, wheel, _ = distributions
    with zipfile.ZipFile(wheel) as archive:
        metadata_name = next(name for name in archive.namelist() if name.endswith('.dist-info/METADATA'))
        metadata = message_from_string(archive.read(metadata_name).decode())
    requirements = [Requirement(value) for value in metadata.get_all('Requires-Dist', [])]
    biopython = [req for req in requirements if req.name.lower() == 'biopython']
    assert len(biopython) == 1
    requirement = biopython[0]
    assert '1.80' in requirement.specifier
    assert requirement.marker.evaluate({'extra': 'dev'})
    assert not requirement.marker.evaluate({'extra': ''})


def test_release_archive_inventory_and_metadata(distributions):
    from scripts import check_release

    root, _, _, _ = distributions
    project = check_release.tomllib.loads((REPO / "pyproject.toml").read_text())["project"]
    wheel, _ = check_release.check_archives(root / "dist", project)
    if importlib.util.find_spec("pip") is not None:
        check_release.check_pip_selection(wheel, project["version"])
