"""Regression tests for the package version single source of truth (issue #492).

The defect: ``pyproject.toml`` declared ``dynamic = ["version"]`` and build-required
``setuptools_scm[toml]``, but carried no ``[tool.setuptools_scm]`` table. setuptools_scm
activates from that table, so it never ran and every wheel built from the repository
installed as ``0.0.0``, while the CLI printed a hardcoded ``v0.1.0`` and
``agenticcre.sdk.tools.__version__`` held a third copy of the literal.

Two independent views of the same quantity are checked here, because either one alone
can pass for the wrong reason:

1. The *declared* version in ``pyproject.toml``. This is what a build turns into wheel
   METADATA. It is read as text, and the expected answers (not ``"0.0.0"``, no
   ``dynamic`` version, no setuptools_scm) are literals in this file. A stale install in
   the running environment cannot make these pass.
2. The *resolved* version at runtime: ``agenticcre.__version__`` against
   ``importlib.metadata.version("agenticcre")``, and the CLI against both.

Note on view 2: ``importlib.metadata`` reads the metadata of the *installed*
distribution, which in a development environment can predate the source tree on
``PYTHONPATH``. The consistency and PEP 440 assertions hold regardless. The one
assertion that cannot hold against a pre-fix install states that explicitly rather than
asserting something weaker.
"""

import importlib.metadata
import os
import re
import subprocess
import sys

from pathlib import Path

import pytest
from click import unstyle


REPO_ROOT = Path(__file__).resolve().parents[2]
PYPROJECT = REPO_ROOT / "pyproject.toml"

# PEP 440 public version, in normalized form. A local segment ("+abc") is not matched by
# construction, which is the point: PyPI rejects local versions, and setuptools_scm would
# have produced one from this repository's single non-PEP-440 tag.
PEP440_PUBLIC = re.compile(
    r"^([1-9][0-9]*!)?"          # optional epoch
    r"(0|[1-9][0-9]*)"           # release: first component
    r"(\.(0|[1-9][0-9]*))*"      # release: further components
    r"((a|b|rc)(0|[1-9][0-9]*))?"  # optional pre-release
    r"(\.post(0|[1-9][0-9]*))?"  # optional post-release
    r"(\.dev(0|[1-9][0-9]*))?$"  # optional dev-release
)

# The exact string the broken build produced. The regression guard, as a literal.
BROKEN_VERSION = "0.0.0"


def _pyproject_lines():
    return PYPROJECT.read_text(encoding="utf-8").splitlines()


def _section_of(lines, section):
    """Return the lines belonging to a single top-level TOML table."""
    out = []
    inside = False
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            inside = stripped == section
            continue
        if inside:
            out.append(line)
    return out


def declared_version():
    """The static ``version`` declared under ``[project]`` in pyproject.toml."""
    for line in _section_of(_pyproject_lines(), "[project]"):
        match = re.match(r'\s*version\s*=\s*["\']([^"\']+)["\']', line)
        if match:
            return match.group(1)
    return None


def unmet_build_requirements(requirements):
    """Return one sentence for each build requirement this environment does not meet.

    ``requirements`` holds requirement strings as ``[build-system] requires`` writes
    them, for example ``"setuptools >= 77"``. Each sentence names the distribution, the
    version that is installed and the requirement, so a reader can act on it without
    reading a traceback. An empty list means the environment meets every requirement.

    It needs the ``build`` package, and skips where that is absent.
    """
    build = pytest.importorskip(
        "build", reason="`build` is in the dev extra; not a runtime dependency"
    )
    from packaging.requirements import Requirement

    sentences = []
    for text in sorted(requirements):
        for chain in build.check_dependency(text):
            # The last link of the chain is the requirement that is not met. It is
            # the same string as ``text`` unless a dependency of it is the one missing.
            name = Requirement(chain[-1]).name
            needs = text if len(chain) == 1 else " -> ".join(chain)
            try:
                installed = importlib.metadata.version(name)
            except importlib.metadata.PackageNotFoundError:
                sentences.append(f"{name} is not installed and the build needs `{needs}`")
            else:
                sentences.append(
                    f"{name} {installed} is installed and the build needs `{needs}`"
                )
    return sentences


def cli_output(args):
    """Invoke the real typer app and return what it printed, without colour escapes.

    With ``FORCE_COLOR`` set, Rich colours the version number. The escapes can fall
    inside the number, so a raw substring search for the version fails.
    """
    from typer.testing import CliRunner

    from agenticcre.cli.main import app

    outcome = CliRunner().invoke(app, args)
    assert outcome.exit_code == 0, outcome.output
    return unstyle(outcome.output)


def banner_oneliner_output():
    """Render the quiet startup banner the way the CLI reaches it.

    ``print_startup_banner(quiet=True)`` is the real call path, and it passes no
    version, so this exercises the resolution rather than an explicit argument.
    """
    from rich.console import Console

    from agenticcre.cli import banner

    console = Console(record=True, width=120)
    banner.print_startup_banner(console, quiet=True)
    return console.export_text()


# ── view 1: what the build will stamp into wheel METADATA ─────────────────

class TestDeclaredVersion:
    """Read pyproject.toml as text. Expected answers are literals in this file."""

    def test_pyproject_declares_a_static_version(self):
        assert declared_version() is not None, (
            "pyproject.toml [project] declares no static `version`. Without it the "
            "build falls back to 0.0.0 — this is issue #492."
        )

    def test_declared_version_is_not_the_broken_fallback(self):
        """The regression guard for issue #492, as a literal.

        Assert the version exists first. A missing declaration is the defect itself, and
        ``None != "0.0.0"`` would otherwise let this pass on exactly the broken tree it
        is meant to catch.
        """
        version = declared_version()
        assert version is not None, "no static version declared — this is the defect"
        assert version != BROKEN_VERSION

    def test_declared_version_is_pep440_with_no_local_segment(self):
        version = declared_version()
        assert "+" not in version, f"local version segment is rejected by PyPI: {version}"
        assert PEP440_PUBLIC.match(version), f"not a PEP 440 public version: {version}"

    def test_version_is_not_declared_dynamic(self):
        """`dynamic = ["version"]` is what handed the build to setuptools_scm.

        Do not delete this as redundant with
        ``test_pyproject_declares_a_static_version``. The two halves catch different
        things, and neither alone catches the defect:

        * The declaration half proves the file names a version.
        * This half proves the build will actually use it.

        The bug was never that pyproject said the wrong number. It was that the built
        artifact disagreed with the file — ``dynamic`` handed version resolution to a
        plugin that never ran. A tree can satisfy either half alone and still ship
        0.0.0, so both are required. ``TestBuiltArtifact`` closes the loop by building.
        """
        for line in _section_of(_pyproject_lines(), "[project]"):
            if line.strip().startswith("dynamic"):
                assert "version" not in line, (
                    "`version` is back in [project].dynamic; with no "
                    "[tool.setuptools_scm] table the build stamps 0.0.0 again."
                )

    def test_setuptools_scm_is_not_build_required(self):
        """It never ran, and with a static version it has nothing to do."""
        build_system = "\n".join(_section_of(_pyproject_lines(), "[build-system]"))
        assert "setuptools_scm" not in build_system
        assert "setuptools-scm" not in build_system

    def test_no_setuptools_scm_configuration_table(self):
        """Guard the other repair: a [tool.setuptools_scm] table would re-enable it."""
        text = PYPROJECT.read_text(encoding="utf-8")
        assert "[tool.setuptools_scm]" not in text

    def test_uninstalled_fallback_agrees_with_pyproject(self):
        """Reconcile the two literals that must stay in step.

        ``agenticcre.__init__`` carries one version literal, reached only when no
        installed distribution exists to read metadata from. It is a second copy of the
        number, so check it against pyproject.toml by reading both files as text. These
        are two independent sources, so neither can quietly drift.
        """
        source = (REPO_ROOT / "src/agenticcre/__init__.py").read_text(encoding="utf-8")
        literals = re.findall(r'__version__\s*=\s*["\']([^"\']+)["\']', source)
        assert literals, "no fallback version literal found in agenticcre/__init__.py"
        assert set(literals) == {declared_version()}, (
            f"fallback {literals} disagrees with pyproject version "
            f"{declared_version()!r}"
        )


# ── the loop closed: what the build actually stamps ───────────────────────

class TestBuiltArtifact:
    """Declared versus built — the divergence that was the defect.

    Reading ``pyproject.toml`` proves what the file says. The defect was that the built
    artifact disagreed with the file: ``dynamic = ["version"]`` handed resolution to
    setuptools_scm, which never activated without a ``[tool.setuptools_scm]`` table, and
    the build stamped ``0.0.0``. Only a build can catch that class of bug.

    This runs the PEP 517 ``prepare_metadata_for_build_wheel`` hook rather than a full
    wheel build: about 1.5 s, no network, and it leaves no artifacts in the tree. It is
    deliberately NOT marked ``slow``, because the project's own commands
    (``TEST_MODE=fast pytest tests/unit`` and ``-m "not e2e and not slow"``) both exclude
    ``slow``, and a guard excluded from every documented command never fires.

    It needs the ``build`` package, which is in the ``dev`` extra but is not a runtime
    dependency, so it skips where that is absent.

    The hook runs with ``isolated=False``, so it uses the build backend of the running
    environment and not the one ``[build-system] requires`` would install. When that
    backend is older than the declared floor it cannot read ``pyproject.toml`` at all,
    and the hook dies with ``BuildBackendException`` and a traceback that never names
    the cause (issue #755: setuptools 75.8.0 against a floor of 77). So the requirement
    is checked first. An environment that does not meet it skips with a sentence that
    names the installed version, the floor and the command that repairs it.

    Under CI the same condition is a failure, not a skip. CI installs the ``dev`` extra,
    which carries the floor, so an unmet requirement there means the install is wrong.
    A skip would turn this guard off on the one machine that runs it for every change.
    """

    def _built_version(self):
        build_util = pytest.importorskip(
            "build.util", reason="`build` is in the dev extra; not a runtime dependency"
        )
        import build

        declared = build.ProjectBuilder(str(REPO_ROOT)).build_system_requires
        unmet = unmet_build_requirements(declared)
        if unmet:
            reason = (
                "this check runs the build hook with the build backend of the running "
                "environment, and that environment does not meet [build-system] requires "
                f"in pyproject.toml: {'; '.join(unmet)}. Install the dev extra to run "
                "this check: pip install -e '.[dev]'"
            )
            if os.environ.get("CI"):
                pytest.fail(reason)
            pytest.skip(reason)
        metadata = build_util.project_wheel_metadata(str(REPO_ROOT), isolated=False)
        return metadata["Version"]

    def test_built_metadata_version_is_not_the_broken_fallback(self):
        """The exact measurement that found issue #492, as an assertion."""
        assert self._built_version() != BROKEN_VERSION

    def test_built_metadata_version_matches_the_declaration(self):
        """What the file says and what the build stamps must be the same thing."""
        assert self._built_version() == declared_version()


class TestBuildRequirementCheck:
    """The check that decides whether ``TestBuiltArtifact`` can run (issue #755).

    The expected answers are literals. ``setuptools >= 99999`` cannot be met and
    ``setuptools >= 1`` cannot be missed by any environment that runs this suite, so
    neither test depends on which setuptools is installed.
    """

    def test_a_floor_above_the_installed_version_is_reported(self):
        sentences = unmet_build_requirements(["setuptools >= 99999"])

        assert len(sentences) == 1
        assert sentences[0].startswith("setuptools ")
        assert sentences[0].endswith(
            " is installed and the build needs `setuptools >= 99999`"
        )

    def test_the_sentence_names_the_installed_version(self):
        """Read the version a second way, from the module, not from metadata.

        A fresh interpreter does the import. On Python older than 3.12, importing
        setuptools in a process that already loaded the standard-library
        ``distutils`` raises an ``AssertionError`` from ``_distutils_hack``, and by
        this point in a full run another test has loaded it (issue #673).
        """
        from_module = subprocess.run(
            [sys.executable, "-c", "import setuptools; print(setuptools.__version__)"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()

        sentences = unmet_build_requirements(["setuptools >= 99999"])

        assert from_module, "the fresh interpreter printed no setuptools version"
        assert f"setuptools {from_module} is installed" in sentences[0]

    def test_a_floor_the_environment_meets_is_not_reported(self):
        assert unmet_build_requirements(["setuptools >= 1"]) == []

    def test_a_distribution_that_is_absent_is_reported_as_not_installed(self):
        name = "agenticcre-no-such-distribution"

        assert unmet_build_requirements([f"{name} >= 1"]) == [
            f"{name} is not installed and the build needs `{name} >= 1`"
        ]

    def test_only_the_unmet_requirement_is_reported(self):
        sentences = unmet_build_requirements(["setuptools >= 1", "setuptools >= 99999"])

        assert len(sentences) == 1
        assert "99999" in sentences[0]

    def test_the_floor_checked_is_the_one_pyproject_declares(self):
        """Two readers of one table must agree.

        ``build`` parses ``pyproject.toml`` as TOML. This reads the same table as text.
        If the check ever read its requirements from somewhere else, the two would part.
        """
        build = pytest.importorskip(
            "build", reason="`build` is in the dev extra; not a runtime dependency"
        )
        parsed = build.ProjectBuilder(str(REPO_ROOT)).build_system_requires
        table = "\n".join(
            line for line in _section_of(_pyproject_lines(), "[build-system]")
            if not line.strip().startswith("#")
        )
        as_text = set(re.findall(r'"([^"]+)"', table.split("requires", 1)[1]))

        assert as_text, "no requirement strings found in [build-system] requires"
        assert set(parsed) == as_text
        assert any(text.startswith("setuptools") for text in parsed)

    SENTENCE = "setuptools 75.8.0 is installed and the build needs `setuptools >= 77`"

    def _outcome_with_an_unmet_floor(self, monkeypatch):
        """Run the build check against a floor that is not met. Return what it did.

        The outcome comes back as a word, not as an exception. A skip raised inside
        ``pytest.raises(pytest.fail.Exception)`` is not caught there. It would skip
        the calling test, and a test that skips cannot report that the wrong thing
        happened.
        """
        pytest.importorskip("build.util")
        monkeypatch.setattr(
            sys.modules[__name__], "unmet_build_requirements", lambda _: [self.SENTENCE]
        )
        try:
            TestBuiltArtifact()._built_version()
        except pytest.skip.Exception as skipped:
            return "skipped", str(skipped)
        except pytest.fail.Exception as failed:
            return "failed", str(failed)
        return "ran", ""

    def test_an_unmet_floor_skips_and_says_what_to_install(self, monkeypatch):
        """Outside CI a stale environment is told what is wrong, in one sentence."""
        monkeypatch.delenv("CI", raising=False)

        outcome, message = self._outcome_with_an_unmet_floor(monkeypatch)

        assert outcome == "skipped"
        assert self.SENTENCE in message
        assert "pip install -e '.[dev]'" in message

    def test_an_unmet_floor_fails_under_ci(self, monkeypatch):
        """CI installs the dev extra, so there the same condition is an error."""
        monkeypatch.setenv("CI", "true")

        outcome, message = self._outcome_with_an_unmet_floor(monkeypatch)

        assert outcome == "failed"
        assert self.SENTENCE in message
        assert "pip install -e '.[dev]'" in message


# ── view 2: what the running interpreter resolves ─────────────────────────

class TestResolvedVersion:

    def test_package_exposes_version(self):
        import agenticcre

        assert hasattr(agenticcre, "__version__")
        assert isinstance(agenticcre.__version__, str)
        assert agenticcre.__version__

    def test_version_is_eager_not_lazy(self):
        """It must resolve from the module dict, not only through __getattr__."""
        import agenticcre

        assert "__version__" in vars(agenticcre)

    def test_lazy_getattr_still_works(self):
        """Adding __version__ must not break the lazy import hook."""
        import agenticcre

        assert agenticcre.__getattr__("DesignResult").__name__ == "DesignResult"
        with pytest.raises(AttributeError):
            agenticcre.__getattr__("NoSuchAttribute")

    def test_version_matches_installed_distribution_metadata(self):
        """The single source of truth: one value, read one way."""
        import importlib.metadata

        import agenticcre

        assert agenticcre.__version__ == importlib.metadata.version("agenticcre")

    def test_sdk_tools_version_matches(self):
        """Surface 4: was a hardcoded "0.1.0"."""
        import agenticcre
        import agenticcre.sdk.tools

        assert agenticcre.sdk.tools.__version__ == agenticcre.__version__

    def test_sdk_version_matches(self):
        """Surface 5: was a hardcoded "0.2.0" — a value no other surface carried."""
        import agenticcre
        import agenticcre.sdk

        assert agenticcre.sdk.__version__ == agenticcre.__version__

    def test_every_version_surface_agrees(self):
        """All six surfaces at once, so none is left free to drift.

        Checking four of six would leave two uncovered while reading as though the
        whole set were guarded.
        """
        import importlib.metadata

        import agenticcre
        import agenticcre.sdk
        import agenticcre.sdk.tools

        resolved = importlib.metadata.version("agenticcre")

        # Surfaces that must equal the resolved version exactly.
        exact = {
            "agenticcre.__version__": agenticcre.__version__,
            "agenticcre.sdk.__version__": agenticcre.sdk.__version__,
            "agenticcre.sdk.tools.__version__": agenticcre.sdk.tools.__version__,
        }
        # Surfaces that render it into a longer line, so they must contain it.
        rendered = {
            "cli --version": cli_output(["--version"]),
            "cli version": cli_output(["version"]),
            "banner render_oneliner": banner_oneliner_output(),
        }

        disagree = {name: value for name, value in exact.items() if value != resolved}
        disagree.update(
            {name: value for name, value in rendered.items() if resolved not in value}
        )
        assert not disagree, f"surfaces disagree with {resolved!r}: {disagree}"

    def test_resolved_version_is_pep440_with_no_local_segment(self):
        import agenticcre

        version = agenticcre.__version__
        assert "+" not in version, f"local version segment is rejected by PyPI: {version}"
        assert PEP440_PUBLIC.match(version), f"not a PEP 440 public version: {version}"

    def test_resolved_version_is_not_the_broken_fallback(self):
        """The regression guard against 0.0.0, on the runtime value.

        This one depends on the *installed* distribution, not on the source tree. A
        development environment whose install predates this fix still reports 0.0.0 even
        though the source is correct, so say that plainly instead of asserting something
        weaker that would pass either way.
        """
        import agenticcre

        if agenticcre.__version__ == BROKEN_VERSION:
            pytest.skip(
                "the installed agenticcre distribution predates this fix "
                f"(metadata reports {BROKEN_VERSION}); reinstall to exercise this "
                "assertion. The declared-version guard in TestDeclaredVersion covers "
                "the same defect and does not depend on the install."
            )
        assert agenticcre.__version__ != BROKEN_VERSION


# ── view 2b: the CLI, driven through the real code path ───────────────────

class TestCliVersion:

    @pytest.mark.parametrize("args", [["--version"], ["stream"]])
    def test_module_launch_without_loading_model_runtime(self, args):
        import agenticcre

        # Start a fresh interpreter. Other tests already imported these modules.
        check = subprocess.run(
            [sys.executable, "-c", (
                "import runpy, sys\n"
                "try:\n"
                "    runpy.run_module('agenticcre', run_name='__main__')\n"
                "finally:\n"
                "    assert 'torch' not in sys.modules\n"
                "    assert 'agenticcre.sdk.client' not in sys.modules\n"
            ), *args],
            input="\n", capture_output=True, text=True, timeout=30,
        )
        assert check.returncode == 0, check.stderr
        if args == ["--version"]:
            assert agenticcre.__version__ in check.stdout
        else:
            assert "No goal entered" in check.stdout

    def test_version_flag_reports_resolved_version(self):
        import agenticcre

        assert agenticcre.__version__ in cli_output(["--version"])

    def test_version_subcommand_reports_resolved_version(self):
        import agenticcre

        assert agenticcre.__version__ in cli_output(["version"])

    def test_quiet_banner_reports_resolved_version(self):
        """Surface 6: the quiet banner printed "v0.1" on every scripted startup.

        It is the version string most users see, and it was the furthest from the
        truth — a different value from every other surface, and not even the same
        shape.
        """
        import agenticcre

        assert f"v{agenticcre.__version__}" in banner_oneliner_output()

    def test_banner_resolves_version_per_call_not_at_import(self):
        """A signature default is evaluated once at import and then goes stale.

        Resolution must happen in the function body, so the parameter default must
        not be a version string.
        """
        import inspect

        from agenticcre.cli import banner

        default = inspect.signature(banner.render_oneliner).parameters["version"].default
        assert default is None, (
            f"render_oneliner resolves its version at import time (default {default!r}); "
            "an in-place reinstall would leave that string stale for the process."
        )

    def test_banner_still_accepts_an_explicit_version(self):
        """Callers passing a version keep working."""
        from rich.console import Console

        from agenticcre.cli.banner import render_oneliner

        console = Console(record=True, width=120)
        render_oneliner(console, version="9.9")
        assert "v9.9" in console.export_text()

    def test_cli_prints_no_hardcoded_version_literal(self):
        """Close the hole the two tests above cannot see.

        If someone re-hardcodes ``v0.1.0`` at a moment when the installed version also
        happens to be ``0.1.0``, the invocation tests still pass. So assert on the
        mechanism as well: no dotted version literal in a banner print, and the resolved
        version is actually referenced. The positive half matters — an absence check that
        stops matching anything stops guarding without ever failing.
        """
        source = (REPO_ROOT / "src/agenticcre/cli/main.py").read_text(encoding="utf-8")

        hardcoded = re.findall(r"AgenticCRE\[/bold\]\s+v\d+\.\d+", source)
        assert not hardcoded, f"hardcoded version literal(s) back in the CLI: {hardcoded}"

        assert "__version__" in source, (
            "cli/main.py no longer references __version__; the version it prints is "
            "coming from somewhere else again."
        )


class TestNoOtherVersionSurface:
    """Catch a seventh surface before it ships.

    The original four were found by grepping for ``0\\.1\\.0``, a pattern that cannot
    match a surface carrying any other number — which is exactly how the ``0.2.0`` in
    ``agenticcre.sdk`` survived. Sweep on the key instead, so a new literal is caught
    whatever value it holds.
    """

    # Matches an assignment of a *quoted literal* to __version__, at any indentation,
    # so the fallback inside the try/except is caught too. Resolving from metadata is
    # a call, not a quoted literal, so it is not matched.
    LITERAL_ASSIGNMENT = re.compile(r'__version__\s*=\s*["\']([^"\']+)["\']')

    def test_only_the_documented_fallback_assigns_a_version_literal(self):
        package = REPO_ROOT / "src/agenticcre"
        allowed = package / "__init__.py"  # the PackageNotFoundError fallback

        offenders = {}
        for path in sorted(package.rglob("*.py")):
            if path == allowed:
                continue
            literals = self.LITERAL_ASSIGNMENT.findall(path.read_text(encoding="utf-8"))
            if literals:
                offenders[str(path.relative_to(REPO_ROOT))] = literals

        assert not offenders, (
            "__version__ literals outside the single source of truth: "
            f"{offenders}. Re-export `from agenticcre import __version__` instead."
        )

    def test_the_sweep_can_actually_fire(self):
        """A filter that matches nothing stops guarding without ever failing."""
        assert self.LITERAL_ASSIGNMENT.findall('    __version__ = "9.9.9"\n') == ["9.9.9"]
        assert not self.LITERAL_ASSIGNMENT.findall(
            '__version__ = _installed_version("agenticcre")\n'
        )
        source = (REPO_ROOT / "src/agenticcre/__init__.py").read_text(encoding="utf-8")
        assert self.LITERAL_ASSIGNMENT.findall(source), (
            "the documented fallback literal is gone; this sweep now guards nothing"
        )
