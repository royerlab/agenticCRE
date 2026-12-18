"""Verify the publication candidate against its checkout without importing it."""

import argparse
import ast
from configparser import ConfigParser
from email.parser import BytesParser
import hashlib
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile
import zipfile

from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.version import Version
import yaml

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib


ROOT = Path(__file__).resolve().parents[1]
NOTICES = {
    "LICENSE", "LICENSE.md", "AUTHORS", "THIRD_PARTY_NOTICES.md",
    "LICENSES/AgenticCRE-BSD-3-Clause.txt", "LICENSES/DanioDecima-LICENSE.md",
    "LICENSES/DanioDecima-NOTICE.txt", "LICENSES/Genentech-Non-Commercial-1.0.txt",
}


# Shared references and the historical redacted placeholder are intentional.
# A URL such as www.ncbi.nlm.nih.gov/home/about/ is not a filesystem path.
PERSONAL_PATH = re.compile(
    rb"(?<![\w.])/(?:home|Users|hpc/(?:projects|scratch)/[^/\s]+)/(?!REDACTED-USER/)[\w.-]+/"
)


def check_equal(label, actual, expected):
    if actual != expected:
        raise ValueError(f"{label}: expected {expected!r}, got {actual!r}")


def check_version(project, root, tag=None):
    version = project["version"]
    normalized = Version(version)
    if str(normalized) != version or normalized.local or len(normalized.release) != 3:
        raise ValueError(f"Expected a canonical public release version, got {version!r}")
    if tag is not None:
        check_equal("release tag", tag, f"v{version}")
    citation = yaml.safe_load((root / "CITATION.cff").read_text(encoding="utf-8"))
    check_equal("CITATION.cff", citation["version"], version)
    init = (root / "src/agenticcre/__init__.py").read_text(encoding="utf-8")
    literals = re.findall(r"""^\s*__version__\s*=\s*['"]([^'"]+)['"]""", init, re.M)
    check_equal("source fallback", literals, [version])
    return version


def check_metadata(raw, project):
    meta = BytesParser().parsebytes(raw)
    for key, value in {
        "Name": "agenticcre", "Version": project["version"],
        "License-Expression": project["license"], "Description-Content-Type": "text/markdown",
    }.items():
        check_equal(key, meta.get_all(key), [value])
    check_equal("author", meta["Author"], project["authors"][0]["name"])
    if meta.get_payload(decode=True).strip() != (ROOT / project["readme"]).read_bytes().strip():
        raise ValueError("Package description differs from the index README")
    check_equal("Requires-Python", SpecifierSet(meta["Requires-Python"]),
                SpecifierSet(project["requires-python"]))
    check_equal("License-File", set(meta.get_all("License-File")), NOTICES)
    check_equal("classifiers", set(meta.get_all("Classifier")), set(project["classifiers"]))
    check_equal("project URLs", set(meta.get_all("Project-URL")),
                {f"{name}, {url}" for name, url in project["urls"].items()})
    extras = project["optional-dependencies"]
    check_equal("extras", set(meta.get_all("Provides-Extra")), set(extras))
    expected = {Requirement(spec) for spec in project["dependencies"]}
    for extra, specs in extras.items():
        for spec in specs:
            req = Requirement(spec)
            marker = f"({req.marker}) and " if req.marker else ""
            expected.add(Requirement(f"{spec.split(';')[0]}; {marker}extra == '{extra}'"))
    actual = {Requirement(spec) for spec in meta.get_all("Requires-Dist")}
    check_equal("dependency differences", actual ^ expected, set())
    if any(req.url for req in actual):
        raise ValueError("Direct URL in distribution requirements")


def check_archives(directory, project):
    prefix = f"agenticcre-{project['version']}"
    wheel = directory / f"{prefix}-py3-none-any.whl"
    sdist = directory / f"{prefix}.tar.gz"
    check_equal("dist directory", set(directory.iterdir()), {wheel, sdist})

    # Compare package files, canonical runtime resources and notices byte for
    # byte. Require a review when a new class of file enters either archive.
    package = ROOT / "src/agenticcre"
    files = {p.relative_to(ROOT / "src").as_posix(): p.read_bytes()
             for pattern in ("**/*.py", "data/*.yaml", "skills/*/*.md")
             for p in package.glob(pattern)}
    setup = ast.parse((ROOT / "setup.py").read_text(encoding="utf-8"))
    resources, = [ast.literal_eval(node.value) for node in setup.body
                  if isinstance(node, ast.Assign)
                  and any(getattr(target, "id", None) == "RUNTIME_RESOURCES"
                          for target in node.targets)]
    info = f"{prefix}.dist-info"
    wheel_files = dict(files)
    source_files = {f"src/{key}": data for key, data in files.items()}
    for path in resources:
        wheel_files[f"agenticcre/_resources/{path}"] = source_files[path] = (ROOT / path).read_bytes()
    for path in NOTICES:
        wheel_files[f"{info}/licenses/{path}"] = source_files[path] = (ROOT / path).read_bytes()
    for path in ("MANIFEST.in", "pyproject.toml", "setup.py", "README.md", project["readme"]):
        source_files[path] = (ROOT / path).read_bytes()

    with zipfile.ZipFile(wheel) as archive:
        whl = {name: archive.read(name) for name in archive.namelist()}
        check_equal("unique wheel paths", len(whl), len(archive.namelist()))
    src = {}
    with tarfile.open(sdist) as archive:
        for member in archive:
            if member.isdir():
                continue
            name = member.name.removeprefix(prefix + "/")
            if not member.isfile() or name == member.name or name in src:
                raise ValueError(f"Unexpected sdist member {member.name}")
            src[name] = archive.extractfile(member).read()

    wheel_meta = {f"{info}/{name}" for name in (
        "METADATA", "WHEEL", "entry_points.txt", "top_level.txt", "RECORD",
    )}
    source_meta = {"setup.cfg", "PKG-INFO"} | {f"src/agenticcre.egg-info/{name}" for name in (
        "PKG-INFO", "SOURCES.txt", "dependency_links.txt", "entry_points.txt",
        "not-zip-safe", "requires.txt", "top_level.txt",
    )}
    for path, contents, expected, generated in (
        (wheel, whl, wheel_files, wheel_meta), (sdist, src, source_files, source_meta),
    ):
        check_equal(f"{path.name} path differences", contents.keys() ^ (expected.keys() | generated), set())
        for name, data in contents.items():
            if name in expected and data != expected[name]:
                raise ValueError(f"{path.name} differs from source at {name}")
            if PERSONAL_PATH.search(data):
                raise ValueError(f"Possible personal path in {name}")

    check_metadata(whl[f"{info}/METADATA"], project)
    check_metadata(src["PKG-INFO"], project)
    for raw in (whl[f"{info}/entry_points.txt"], src["src/agenticcre.egg-info/entry_points.txt"]):
        config = ConfigParser()
        config.read_string(raw.decode())
        check_equal("console scripts", dict(config["console_scripts"]), project["scripts"])
    print(f"Checked {len(whl)} wheel files and {len(src)} sdist files.")
    return wheel, sdist


def check_pip_selection(wheel, version):
    """Ask pip to pick the beta by name from this pair, with no index access."""
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([
            sys.executable, "-m", "pip", "--isolated", "download", "--no-index",
            "--no-deps", "--only-binary=:all:", "--find-links", str(wheel.parent.resolve()),
            "--dest", tmp, f"agenticcre=={version}",
        ], cwd=tmp, check=True)
        selected, = Path(tmp).glob("*.whl")
        check_equal("pip wheel selection", selected.name, wheel.name)
        if selected.read_bytes() != wheel.read_bytes():
            raise ValueError("pip selected different wheel bytes")


def build_pair(directory, version):
    """Keep candidates separate even for repeated builds of the same beta."""
    if directory is None:
        parent = ROOT / "build/releases"
        parent.mkdir(parents=True, exist_ok=True)
        directory = Path(tempfile.mkdtemp(prefix=f"{version}-", dir=parent)) / "dist"
    directory.mkdir(parents=True, exist_ok=True)
    if any(directory.iterdir()):
        raise ValueError(f"Refusing to mix a new build with existing files in {directory}")
    subprocess.run([sys.executable, "-m", "build", "--outdir", str(directory.resolve())],
                   cwd=ROOT, check=True)
    return directory


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", help="Required to match v<version> on tag pushes")
    parser.add_argument("--build", action="store_true",
                        help="Build a fresh sdist and wheel, then verify both")
    parser.add_argument("--dist", type=Path,
                        help="Check an existing pair, or set an empty output directory for --build")
    args = parser.parse_args()
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    version = check_version(project, ROOT, args.tag)
    directory = build_pair(args.dist, version) if args.build else args.dist
    if directory is not None:
        wheel, sdist = check_archives(directory, project)
        subprocess.run([sys.executable, "-m", "twine", "check", "--strict",
                        str(wheel), str(sdist)], check=True)
        check_pip_selection(wheel, version)
        sums = "".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n"
                       for p in (wheel, sdist))
        if args.build and args.dist is None:
            (directory.parent / "SHA256SUMS").write_text(sums, encoding="ascii")
        print(sums, end="")
        print(f"Verified distributions in {directory.resolve()}")
    print(version)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"Release check failed: {exc}") from exc
