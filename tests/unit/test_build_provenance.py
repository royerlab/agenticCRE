"""Build-provenance guards for D24.

D24: CRE-DesignBench run3 emitted

    Could not resolve Borzoi FASTA for AAVS1_human (human/hg38).
    Checked: <none>. Set one of: AGENTICCRE_HUMAN_FASTA, AGENTICCRE_HG38_FASTA.

That string cannot be produced by this tree: the resolver here appends a
``manifest:<artifact>=`` entry to ``checked`` and a ``fetch-data`` clause to the
message. It is byte-identical to the resolver at commit ``d0d7c46``, which the
benchmark worktree still carried on 2026-08-02 -- eight days before the manifest
fix landed.

The adjudication ruling on this defect corrects the original framing: the trace
did NOT record "no build identity". Every run3 trace's ``run_metadata.harness_commit``
names the intended tree's commit -- verified directly:

    jq -r '.run_metadata.harness_commit' \
      /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-cre-designbench/results/cre-designbench/run3/X4/rep0/trace.json
    -> 8f7c8040e017cd2197666ff750f6998c64757595

What was actually missing is the package path that ``import agenticcre`` resolved
to. A shadow can point at the right worktree and still be stale (a working
shadow onto an eight-day-old tree), or it can silently fail to take effect at all
under a relative invocation (``source scripts/activate_grelu.sh .``) once a
subprocess runs from a different cwd. Three guards, one per D24-relevant defect:

  1. RELATIVE-FORM CERTIFICATE. ``activate_grelu.sh`` must certify a build path
     that a subprocess running from a DIFFERENT cwd actually resolves to. The
     first submitted patch normalized nothing at the export site, so under the
     relative invocation form -- prescribed by three call sites in this repo --
     it printed the correct tree's path while a /tmp subprocess silently
     imported an unrelated worktree via the env's editable install.
  2. GUARD-TRIP HYGIENE. ``unset CLAUDECODE`` must sit above every guard that
     can ``return 1``. Under ``set -uo pipefail`` (no ``-e``), a caller that
     sources this script does not stop when the return is swallowed; if
     CLAUDECODE was already cleared, that caller's later logic that treats
     CLAUDECODE=1 as "inside Claude Code" is not silently wrong on a rejected
     shadow.
  3. ERROR MARKER. The unresolvable-FASTA error must name both the module file
     AND the build commit that raised it. The path alone identifies a worktree,
     not a commit -- exactly insufficient for D24's actual condition, a
     correctly-pinned but stale tree.

ARTIFACT PROVENANCE (amendment C): ``AGENTICCRE_BUILD_PATH`` needs a consumer or
the certificate never reaches a trace. ``scripts/cre-designbench/bench_schema.py``
already writes ``run_metadata.harness_commit`` from a `git rev-parse`; this test
also asserts ``run_metadata.build_path`` reads the new env var.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
ACTIVATE = REPO_ROOT / "scripts" / "activate_grelu.sh"


def _source(worktree: str, *, extra_opts: str = "") -> subprocess.CompletedProcess:
    """Source activate_grelu.sh for ``worktree`` and report status + exports."""
    env = dict(os.environ)
    # Drop an inherited shadow so the editable install is the only fallback --
    # this is the D24 configuration: the gReLu env's editable `agenticcre`
    # points at an unrelated worktree.
    env.pop("PYTHONPATH", None)
    script = (
        f'{extra_opts}'
        f'cd "{worktree if worktree.startswith("/") else REPO_ROOT}"; '
        f'source "{ACTIVATE}" "{worktree}"; '
        'echo "RC=$?"; '
        'echo "CLAUDECODE_AFTER=[${CLAUDECODE-}]"; '
        'echo "PYTHONPATH_AFTER=[${PYTHONPATH-}]"; '
        'echo "BUILD_PATH=[${AGENTICCRE_BUILD_PATH-}]"; '
        'echo "BUILD_SHA=[${AGENTICCRE_BUILD_SHA-}]"'
    )
    return subprocess.run(
        ["bash", "-c", script],
        capture_output=True,
        text=True,
        env=env,
        timeout=300,
    )


@pytest.fixture(scope="module")
def _needs_grelu() -> None:
    probe = subprocess.run(
        ["bash", "-c", f'source "{ACTIVATE}" "{REPO_ROOT}" >/dev/null 2>&1; echo "RC=$?"'],
        capture_output=True,
        text=True,
        timeout=300,
    )
    if "RC=0" not in probe.stdout:
        pytest.skip("gReLu env not activatable on this host")


def _resolved_agenticcre_from(env_extra: dict, cwd: str) -> str:
    """What `import agenticcre` resolves to for a subprocess with given cwd/env."""
    env = dict(os.environ)
    env.pop("PYTHONPATH", None)
    env.update(env_extra)
    result = subprocess.run(
        [sys.executable, "-c",
         "import agenticcre, os, sys; sys.stdout.write(os.path.realpath(agenticcre.__file__))"],
        capture_output=True,
        text=True,
        env=env,
        cwd=cwd,
        timeout=120,
    )
    return result.stdout.strip()


@pytest.mark.parametrize("invocation", ["relative", "absolute"])
def test_activate_grelu_certifies_a_build_a_different_cwd_actually_gets(
    invocation: str, tmp_path: Path, _needs_grelu
) -> None:
    """The certificate must match what a subprocess in another cwd resolves to.

    D24's actual failure mode was not an inert shadow -- it was a shadow that
    took effect in the activating shell and then was lost by a later
    subprocess running from a different working directory. The relative
    invocation form (``source ... .``) is what three call sites in this repo
    prescribe, and it is exactly the form that loses a non-normalized
    PYTHONPATH once the cwd changes.
    """
    worktree_arg = "." if invocation == "relative" else str(REPO_ROOT)
    result = _source(worktree_arg)
    combined = result.stdout + result.stderr
    assert "RC=0" in result.stdout, combined

    build_path_line = [l for l in result.stdout.splitlines() if l.startswith("BUILD_PATH=")][0]
    certified = build_path_line[len("BUILD_PATH=["):-1]
    assert certified, "activate_grelu.sh must export AGENTICCRE_BUILD_PATH\n" + combined

    # What the activating shell exports is PYTHONPATH, not a resolved path --
    # so hand that exact exported value to a subprocess with a DIFFERENT cwd,
    # the way a real caller (an MCP server, a later tool call) would inherit
    # it, and see what THAT subprocess actually imports. A non-normalized,
    # relative PYTHONPATH is lost the moment the cwd changes; this is the
    # literal D24 mechanism, not a stand-in for it.
    pythonpath_line = [l for l in result.stdout.splitlines()
                        if l.startswith("PYTHONPATH_AFTER=")][0]
    exported_pythonpath = pythonpath_line[len("PYTHONPATH_AFTER=["):-1]
    other_cwd_resolution = _resolved_agenticcre_from(
        {"PYTHONPATH": exported_pythonpath}, cwd=str(tmp_path)
    )

    assert certified == other_cwd_resolution, (
        f"the {invocation} invocation certified {certified!r} but a subprocess "
        f"with a different cwd resolves agenticcre to {other_cwd_resolution!r} -- "
        "the certificate names the wrong build.\n" + combined
    )
    assert certified == str((REPO_ROOT / "src" / "agenticcre" / "__init__.py").resolve())


def test_activate_grelu_clears_claudecode_before_any_guard_can_trip(
    tmp_path: Path, monkeypatch, _needs_grelu
) -> None:
    """A guard trip under `set -uo pipefail` must not leave CLAUDECODE set.

    activate_grelu.sh's own comment says clearing CLAUDECODE matters so a
    launched agent does not think it is inside Claude Code. Four real callers
    source this script under `set -uo pipefail` (no `-e`): a failing `return 1`
    does not stop them, so whatever CLAUDECODE state existed at the point of
    the trip is what they run with.
    """
    monkeypatch.setenv("CLAUDECODE", "1")
    decoy = tmp_path / "decoy"
    (decoy / "src" / "agenticcre").mkdir(parents=True)  # passes the -d guard,
    # but has no __init__.py, so the shadow is inert and the later guard trips.

    result = _source(str(decoy), extra_opts="set -uo pipefail; ")
    combined = result.stdout + result.stderr

    assert "RC=0" not in result.stdout, "expected the trip to be non-zero\n" + combined
    claudecode_line = [l for l in result.stdout.splitlines()
                        if l.startswith("CLAUDECODE_AFTER=")][0]
    assert claudecode_line == "CLAUDECODE_AFTER=[]", (
        "a guard trip left CLAUDECODE set; a caller under `set -uo pipefail` "
        "continues past this and launches an agent believing it is not inside "
        "Claude Code, when in fact it is.\n" + combined
    )
    pythonpath_line = [l for l in result.stdout.splitlines()
                        if l.startswith("PYTHONPATH_AFTER=")][0]
    assert str(decoy / "src") not in pythonpath_line, (
        "a guard trip left the rejected worktree exported in PYTHONPATH\n" + combined
    )


def test_bench_schema_run_metadata_reads_the_build_path(monkeypatch) -> None:
    """`run_metadata.build_path` must read AGENTICCRE_BUILD_PATH, or the
    certificate never reaches a trace -- it only ever reached activation stdout,
    which scripts/cre-designbench/watchdog.slurm:34 discards with
    `>/dev/null 2>&1`.
    """
    sys.path.insert(0, str(REPO_ROOT / "scripts" / "cre-designbench"))
    import bench_schema  # noqa: E402

    monkeypatch.setenv("AGENTICCRE_BUILD_PATH", "/fake/agenticcre/__init__.py")

    trace = bench_schema.build_trace(
        run_id="fake_run",
        item={"id": "fake_item", "prompt": "fake prompt"},
        rep=0,
        arm="armA",
        meta={"status": "ok"},
        result=None,
        final_text="",
        repo_root=REPO_ROOT,
    )

    assert trace["run_metadata"]["build_path"] == "/fake/agenticcre/__init__.py", (
        "run_metadata must carry build_path read from AGENTICCRE_BUILD_PATH "
        f"-- got run_metadata={trace['run_metadata']!r}"
    )


def test_unresolvable_fasta_error_names_the_module_and_the_build_commit(
    monkeypatch,
) -> None:
    """The run3 message identified no build at all; this one must name both
    the module that raised AND the commit of the tree it came from. The path
    alone names a worktree, not a commit -- insufficient for D24's actual
    condition, a correctly-pinned but stale tree.
    """
    import agenticcre.construct.borzoi_context as bc
    from agenticcre.construct.registry import InsertionSite

    for var in (
        "AGENTICCRE_HG38_FASTA",
        "AGENTICCRE_HUMAN_FASTA",
        "AGENTICCRE_MM10_FASTA",
        "AGENTICCRE_GRCM39_FASTA",
        "AGENTICCRE_MOUSE_FASTA",
    ):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr(bc.paths, "resolve", lambda name: None)
    monkeypatch.setenv("AGENTICCRE_BUILD_SHA", "abc1234-dirty")

    site = InsertionSite(
        name="AAVS1_human",
        chromosome="chr19",
        position=55_627_143,
        species="human",
        assembly="hg38",
    )
    with pytest.raises(FileNotFoundError) as exc:
        bc.resolve_borzoi_fasta_path(site)

    message = str(exc.value)
    assert bc.__file__ in message, (
        "error must name the module file that raised, so a trace identifies "
        f"the build: {message}"
    )
    assert "abc1234-dirty" in message, (
        "error must also name the build commit -- the path alone identifies a "
        f"worktree, not a commit: {message}"
    )
    # Existing assertion (tests/unit/test_borzoi_context.py:113) must survive
    # the appended marker: it is a re.search on "mm10", unanchored.
    assert "mm10" not in message  # sanity: this fixture is the human/hg38 site
