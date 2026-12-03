"""The resolution guard must fail when agenticcre resolves to the wrong tree.

On 2026-08-31 roughly 450 test failures were reported as real regressions across
six branches. Every one was an artifact: the suite had been run after sourcing a
DIFFERENT worktree's activate_grelu.sh, so each branch's tests ran against
another tree's source. The counts were stable and reproduced exactly on a second
run, which is why they looked credible -- the same wrong PYTHONPATH was wrong the
same way every time.

scripts/assert_agenticcre_tree.sh exists so that condition is detectable before
any test output is believed. These tests pin its behaviour, because a guard that
cannot fail is worse than no guard: it converts an unchecked assumption into a
false assurance.

WHY `_run` BUILDS ITS ENVIRONMENT INSTEAD OF FILTERING THE HOST'S.
An earlier version of `test_it_fails_when_the_env_was_never_activated` reached
the no-python branch by removing PATH entries containing "conda" or "envs". That
worked on the HPC and was inert on a GitHub runner, where `python` comes from
actions/setup-python at a path holding neither string: the branch under test was
never reached, the guard answered `exit 0` correctly, and the test failed for a
reason that had nothing to do with the guard (issue #605). Build the condition;
do not subtract it from the host. `_run` gives the guard a PATH containing only
what the case needs, so what it exercises does not depend on where the host
keeps its interpreter.

The guard has three failure paths and one success path, and each has a test:
  * no `python` on PATH               test_it_fails_when_the_env_was_never_activated
  * `python` present, import fails    test_it_fails_when_python_cannot_import_agenticcre
  * resolves outside the worktree     test_it_fails_when_agenticcre_resolves_to_another_tree
                                      test_it_fails_when_a_synthetic_tree_is_shadowed
  * resolves inside the worktree      test_it_passes_when_the_tree_resolves_here
                                      test_it_passes_for_a_synthetic_tree

The two pairs differ in where `want` comes from. The guard reads
`git rev-parse --show-toplevel 2>/dev/null || pwd`. The first of each pair
supplies `git` and measures the real worktree; the second withholds it and
measures a tree built for the test, which is the only way the `|| pwd` fallback
runs at all.

A test can fail in three ways that look alike in a green run, and only one of
them is safe. It can be hermetic, so it means the same thing on every host. It
can degrade to a skip, which is visible in the summary. Or it can go silently
inert, where the premise stops holding, the branch is never reached, and the
assertion is answered by something else. The third is what #605 was, and it is
why `_run` asserts its own premise below.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
GUARD = REPO / "scripts" / "assert_agenticcre_tree.sh"


def _run(tmp_path, src=None, python_args=(), cwd=None, with_git=True):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    if with_git and (git := shutil.which("git")):
        (bin_dir / "git").symlink_to(git)
    env = {"PATH": str(bin_dir)}
    if src is not None:
        python = bin_dir / "python"
        if python_args:
            # A wrapper rather than a symlink, so the interpreter can be started
            # with extra flags. `-S` drops site-packages, which is how the
            # "cannot import agenticcre" branch is reached on a host where the
            # package is installed, without uninstalling anything.
            flags = " ".join(f'"{arg}"' for arg in python_args)
            python.write_text(f'#!/bin/sh\nexec "{sys.executable}" {flags} "$@"\n')
            python.chmod(0o755)
        else:
            python.symlink_to(sys.executable)
        env["PYTHONPATH"] = str(src)

    # Assert the premise instead of assuming it. The pre-#605 test took on
    # trust that its environment had no `python`; on a runner it did, the branch
    # under test was never reached, and the test failed for an unrelated reason.
    # A case whose premise is never checked can stop testing anything without
    # anyone noticing.
    has_python = shutil.which("python", path=str(bin_dir)) is not None
    assert has_python == (src is not None), (
        f"{bin_dir} should hold a `python` only when src is given "
        f"(src={src}, found python={has_python}); the case under test is not set up")

    return subprocess.run(
        [shutil.which("bash"), str(GUARD)],
        cwd=str(cwd or REPO),
        env=env,
        capture_output=True,
        text=True,
        timeout=300,
    )


def test_the_guard_exists_and_is_executable():
    assert GUARD.exists(), (
        f"{GUARD} is missing; the resolution mistake becomes undetectable again")
    assert os.access(GUARD, os.X_OK), f"{GUARD} is not executable"


def test_it_passes_when_the_tree_resolves_here(tmp_path):
    r = _run(tmp_path, src=REPO / "src")
    assert r.returncode == 0, (
        f"guard failed in a correctly activated tree:\n{r.stdout}\n{r.stderr}")
    assert "OK: agenticcre ->" in r.stdout
    assert str(REPO) in r.stdout


def test_it_fails_when_agenticcre_resolves_to_another_tree(tmp_path):
    """The exact mistake: another worktree's src shadowing this one."""
    decoy = tmp_path / "decoy" / "src" / "agenticcre"
    decoy.mkdir(parents=True)
    (decoy / "__init__.py").write_text("# a different tree's agenticcre\n")

    r = _run(tmp_path, src=decoy.parent)
    assert r.returncode == 1, (
        "guard PASSED while agenticcre resolved to a decoy tree, so it cannot "
        f"detect the mistake it exists for:\n{r.stdout}\n{r.stderr}"
    )
    assert "resolves OUTSIDE this worktree" in r.stderr
    assert str(tmp_path) in r.stderr, "the failure must name where it actually resolved"


def test_it_passes_for_a_synthetic_tree(tmp_path):
    """The success path with no `git` on PATH, so `want` comes from `pwd`.

    The guard reads `git rev-parse --show-toplevel 2>/dev/null || pwd`. The two
    tests above always supply git, so the fallback never runs. Here it does, and
    nothing depends on the real worktree being importable.
    """
    wt = tmp_path / "wt"
    (wt / "src" / "agenticcre").mkdir(parents=True)
    (wt / "src" / "agenticcre" / "__init__.py").write_text("# the tree you stand in\n")

    r = _run(tmp_path, src=wt / "src", cwd=wt, with_git=False)
    assert r.returncode == 0, (
        f"guard failed on a correctly shadowed tree:\n{r.stdout}\n{r.stderr}")
    assert f"OK: agenticcre -> {wt}/src/agenticcre/__init__.py" in r.stdout


def test_it_fails_when_a_synthetic_tree_is_shadowed(tmp_path):
    """The same mistake on the `pwd` fallback, and both trees must be named.

    test_it_fails_when_agenticcre_resolves_to_another_tree checks that the
    failure names where agenticcre resolved. This also checks that it names the
    tree you are standing in, which is the half that tells you what to fix.
    """
    wt = tmp_path / "wt"
    (wt / "src" / "agenticcre").mkdir(parents=True)
    (wt / "src" / "agenticcre" / "__init__.py").write_text("# the tree you stand in\n")
    decoy = tmp_path / "decoy" / "src" / "agenticcre"
    decoy.mkdir(parents=True)
    (decoy / "__init__.py").write_text("# a different tree's agenticcre\n")

    r = _run(tmp_path, src=decoy.parent, cwd=wt, with_git=False)
    assert r.returncode == 1, (
        "guard PASSED while agenticcre resolved to a decoy tree, so it cannot "
        f"detect the mistake it exists for:\n{r.stdout}\n{r.stderr}"
    )
    assert "resolves OUTSIDE this worktree" in r.stderr
    assert str(decoy.parent) in r.stderr, "the failure must name where it resolved"
    assert str(wt) in r.stderr, "the failure must name the tree you are standing in"


def test_activate_warns_when_the_shadow_is_another_tree(tmp_path):
    """The condition that produced the 450 failures: the shadow took effect,
    and it is not the tree you are standing in.

    The import check in activate_grelu.sh cannot see this -- the shadow worked.
    A warning is the right level, because shadowing another tree on purpose is
    valid; the hard refusal lives in assert_agenticcre_tree.sh.
    """
    other = tmp_path / "other_wt" / "src" / "agenticcre"
    other.mkdir(parents=True)
    (other / "__init__.py").write_text("# another tree's agenticcre\n")

    env = dict(os.environ)
    env.pop("PYTHONPATH", None)
    activate = REPO / "scripts" / "activate_grelu.sh"
    r = subprocess.run(
        ["bash", "-c",
         f'cd "{REPO}"; source "{activate}" "{tmp_path / "other_wt"}"; echo "RC=$?"'],
        capture_output=True, text=True, env=env, timeout=600)
    if "RC=0" not in r.stdout:
        pytest.skip("gReLu env not activatable on this host")
    assert "WARNING: shadow is" in r.stderr, (
        "activating against another tree printed no warning, so the mistake "
        f"that caused ~450 phantom failures is silent again:\n{r.stdout}\n{r.stderr}")
    assert str(REPO) in r.stderr


def test_it_fails_when_the_env_was_never_activated(tmp_path):
    """Covers exports lost to a pipe or to $( ): no python in the calling shell."""
    r = _run(tmp_path)
    assert r.returncode == 1, f"guard passed with no activated env:\n{r.stdout}\n{r.stderr}"
    assert "no 'python' on PATH" in r.stderr
    assert "not sourced in THIS shell" in r.stderr


def test_it_fails_when_python_cannot_import_agenticcre(tmp_path):
    """The third failure path: python runs, but the package is not importable.

    PYTHONPATH points at a directory holding no agenticcre, and the interpreter
    starts with -S so site-packages cannot supply one either. Without -S an
    installed agenticcre answers the import and the guard reports the OUTSIDE
    branch instead, which test_it_fails_when_agenticcre_resolves_to_another_tree
    already covers.
    """
    no_package = tmp_path / "no_package"
    no_package.mkdir()

    r = _run(tmp_path, src=no_package, python_args=("-S",))
    assert r.returncode == 1, (
        f"guard passed while agenticcre was unimportable:\n{r.stdout}\n{r.stderr}")
    assert "cannot import agenticcre" in r.stderr
