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
"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
GUARD = REPO / "scripts" / "assert_agenticcre_tree.sh"


def _run(env_overrides=None, cwd=None):
    env = dict(os.environ)
    env.update(env_overrides or {})
    return subprocess.run(
        ["bash", str(GUARD)],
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


@pytest.mark.skipif(shutil.which("python") is None, reason="needs an activated env")
def test_it_passes_when_the_tree_resolves_here():
    r = _run()
    assert r.returncode == 0, (
        f"guard failed in a correctly activated tree:\n{r.stdout}\n{r.stderr}")
    assert "OK: agenticcre ->" in r.stdout
    assert str(REPO) in r.stdout


@pytest.mark.skipif(shutil.which("python") is None, reason="needs an activated env")
def test_it_fails_when_agenticcre_resolves_to_another_tree(tmp_path):
    """The exact mistake: another worktree's src shadowing this one."""
    decoy = tmp_path / "decoy" / "src" / "agenticcre"
    decoy.mkdir(parents=True)
    (decoy / "__init__.py").write_text("# a different tree's agenticcre\n")

    r = _run({"PYTHONPATH": str(tmp_path / "decoy" / "src")})
    assert r.returncode == 1, (
        "guard PASSED while agenticcre resolved to a decoy tree, so it cannot "
        f"detect the mistake it exists for:\n{r.stdout}\n{r.stderr}"
    )
    assert "resolves OUTSIDE this worktree" in r.stderr
    assert str(tmp_path) in r.stderr, "the failure must name where it actually resolved"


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


def test_it_fails_when_the_env_was_never_activated():
    """Covers exports lost to a pipe or to $( ): no python in the calling shell."""
    stripped = [p for p in os.environ.get("PATH", "").split(os.pathsep)
                if "conda" not in p and "envs" not in p]
    r = _run({"PATH": os.pathsep.join(stripped) or "/usr/bin:/bin", "PYTHONPATH": ""})
    assert r.returncode == 1, f"guard passed with no activated env:\n{r.stdout}\n{r.stderr}"
    assert "not sourced in THIS shell" in r.stderr or "cannot import agenticcre" in r.stderr
