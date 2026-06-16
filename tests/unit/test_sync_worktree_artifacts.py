"""Unit tests for scripts/sync_worktree_artifacts.py.

Pure-stdlib. Run with:
    TEST_MODE=fast python -m pytest tests/unit/test_sync_worktree_artifacts.py -x -q

All tests use tmp dirs and --no-git-add so nothing touches a real git tree.
"""

import hashlib
import importlib.util
import os
import subprocess
from pathlib import Path

import pytest

# ---------------------------------------------------------------------------
# Import the module under test by file path (it lives in scripts/, not a
# package) so tests do not depend on PYTHONPATH wiring.
# ---------------------------------------------------------------------------
_MODULE_PATH = (
    Path(__file__).resolve().parents[2]
    / "scripts"
    / "sync_worktree_artifacts.py"
)
_spec = importlib.util.spec_from_file_location(
    "sync_worktree_artifacts", _MODULE_PATH
)
sync = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sync)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _write(path: Path, content: bytes = b"x") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def _snapshot_tree(root: Path) -> dict:
    """Map of relpath -> sha256 for every file under root."""
    out = {}
    for p in sorted(root.rglob("*")):
        if p.is_file():
            out[str(p.relative_to(root))] = _sha256(p)
    return out


def test_build_plan_skips_git_tracked_files(tmp_path):
    """Files already committed to git are not stranded -> excluded from the plan."""
    src = tmp_path / "src"
    _write(src / "results" / "run" / "tracked.png", b"a")
    _write(src / "results" / "run" / "stranded.png", b"b")
    subprocess.run(["git", "init", "-q", str(src)], check=True)
    subprocess.run(
        ["git", "-C", str(src), "add", "results/run/tracked.png"], check=True
    )
    subprocess.run(
        ["git", "-C", str(src), "-c", "user.email=t@e", "-c", "user.name=t",
         "commit", "-qm", "init"],
        check=True,
    )
    names = {Path(e["src"]).name for e in sync.build_plan(str(src), "t", str(src), None)}
    assert "stranded.png" in names
    assert "tracked.png" not in names


def test_under_restricts_scan_to_path_prefixes(tmp_path):
    """--under carves one worktree's many areas into focused themes."""
    src = tmp_path / "wt"
    _write(src / "results" / "areaA" / "x.png", b"A")
    _write(src / "results" / "areaB" / "y.png", b"B")
    plan = sync.build_plan(str(src), "t", str(src), None, unders=["results/areaA"])
    names = {Path(e["src"]).name for e in plan}
    assert "x.png" in names
    assert "y.png" not in names


# ---------------------------------------------------------------------------
# classify_file — categories + precedence
# ---------------------------------------------------------------------------
def test_classify_figure_png(tmp_path):
    f = _write(tmp_path / "results" / "plot.png")
    assert sync.classify_file(str(f)) == "FIGURE"


def test_classify_figure_pdf_svg(tmp_path):
    assert sync.classify_file(str(_write(tmp_path / "results" / "a.pdf"))) == "FIGURE"
    assert sync.classify_file(str(_write(tmp_path / "results" / "a.svg"))) == "FIGURE"


def test_classify_doc_md(tmp_path):
    f = _write(tmp_path / "docs" / "notes.md")
    assert sync.classify_file(str(f)) == "DOC"


def test_classify_bundle_named_csvs(tmp_path):
    for name in (
        "master_report.json",
        "master_report.md",
        "ranked_candidates.csv",
        "manifest.csv",
        "metrics.csv",
    ):
        f = _write(tmp_path / "results" / name)
        assert sync.classify_file(str(f)) == "BUNDLE", name


def test_classify_bundle_fasta(tmp_path):
    f = _write(tmp_path / "results" / "x.fasta")
    assert sync.classify_file(str(f)) == "BUNDLE"


def test_classify_heavy_extensions(tmp_path):
    for ext in (".npz", ".h5ad", ".mp4", ".cast"):
        f = _write(tmp_path / "results" / ("h" + ext))
        assert sync.classify_file(str(f)) == "HEAVY", ext


def test_classify_slurm_logs_are_scratch(tmp_path):
    # SLURM/run logs carry no regenerate-value as a manifest pointer -> SCRATCH
    for ext in (".out", ".err", ".log"):
        f = _write(tmp_path / "results" / ("slurm-1" + ext))
        assert sync.classify_file(str(f)) == "SCRATCH", ext


def test_classify_heavy_large_csv(tmp_path):
    # generic >5MB csv -> HEAVY
    big = _write(tmp_path / "results" / "huge.csv", b"a" * (5 * 1024 * 1024 + 10))
    assert sync.classify_file(str(big)) == "HEAVY"


def test_classify_small_generic_csv_is_other(tmp_path):
    small = _write(tmp_path / "results" / "small.csv", b"a,b\n1,2\n")
    assert sync.classify_file(str(small)) == "OTHER"


def test_classify_scratch_lock_pyc_tmp(tmp_path):
    assert sync.classify_file(str(_write(tmp_path / "results" / "x.lock"))) == "SCRATCH"
    assert sync.classify_file(str(_write(tmp_path / "results" / "x.pyc"))) == "SCRATCH"
    assert sync.classify_file(str(_write(tmp_path / "results" / "x.tmp"))) == "SCRATCH"


def test_classify_scratch_pycache_in_path(tmp_path):
    f = _write(tmp_path / "results" / "__pycache__" / "mod.cpython-310.pyc")
    assert sync.classify_file(str(f)) == "SCRATCH"
    # even a non-pyc file under __pycache__ is scratch
    g = _write(tmp_path / "results" / "__pycache__" / "data.png")
    assert sync.classify_file(str(g)) == "SCRATCH"


def test_classify_other(tmp_path):
    f = _write(tmp_path / "results" / "thing.bin")
    assert sync.classify_file(str(f)) == "OTHER"


# --- precedence cases (the load-bearing ones from the spec) ---------------
def test_precedence_large_manifest_csv_is_bundle(tmp_path):
    # manifest.csv is BUNDLE even when >5MB (BUNDLE > HEAVY)
    f = _write(tmp_path / "results" / "manifest.csv", b"a" * (6 * 1024 * 1024))
    assert sync.classify_file(str(f)) == "BUNDLE"


def test_precedence_scratch_beats_bundle(tmp_path):
    # a .fasta inside __pycache__ -> SCRATCH wins (SCRATCH > BUNDLE)
    f = _write(tmp_path / "results" / "__pycache__" / "seqs.fasta")
    assert sync.classify_file(str(f)) == "SCRATCH"


def test_precedence_lock_named_like_bundle(tmp_path):
    # metrics.csv.lock -> endswith .lock -> SCRATCH
    f = _write(tmp_path / "results" / "metrics.csv.lock")
    assert sync.classify_file(str(f)) == "SCRATCH"


# ---------------------------------------------------------------------------
# build_plan / scan scope
# ---------------------------------------------------------------------------
def test_build_plan_only_scans_allowed_top_segments(tmp_path):
    src = tmp_path / "wt"
    _write(src / "results" / "fig.png")          # in scope
    _write(src / "random" / "fig.png")           # NOT in scope (random top seg)
    plan = sync.build_plan(str(src), "my-theme", str(src), None)
    srcs = {Path(p["src"]).name for p in plan}
    cats = {Path(p["src"]).parent.name for p in plan}
    assert "fig.png" in srcs
    # the random/ one should not appear
    assert not any("random" in p["src"] for p in plan)


def test_build_plan_skips_git_dir(tmp_path):
    src = tmp_path / "wt"
    _write(src / "results" / "fig.png")
    _write(src / ".git" / "results" / "fig.png")  # .git always skipped
    plan = sync.build_plan(str(src), "t", str(src), None)
    assert all(".git" not in p["src"].split(os.sep) for p in plan)
    assert any(Path(p["src"]).name == "fig.png" for p in plan)


def test_build_plan_skips_own_output(tmp_path):
    src = tmp_path / "wt"
    # something already under analysis/<theme>/ should not be re-promoted
    _write(src / "analysis" / "t" / "figures" / "already.png")
    _write(src / "results" / "new.png")
    plan = sync.build_plan(str(src), "t", str(src), None)
    names = {Path(p["src"]).name for p in plan}
    assert "new.png" in names
    assert "already.png" not in names


# ---------------------------------------------------------------------------
# --plan writes nothing
# ---------------------------------------------------------------------------
def test_plan_mode_creates_no_dest_dir(tmp_path):
    src = tmp_path / "wt"
    dest = tmp_path / "destwt"
    dest.mkdir()
    _write(src / "results" / "fig.png")
    _write(src / "results" / "x.fasta")
    rc = sync.main(
        [
            "--source", str(src),
            "--dest", str(dest),
            "--theme", "t",
            "--plan",
            "--no-git-add",
        ]
    )
    assert rc == 0
    assert not (dest / "analysis").exists()


# ---------------------------------------------------------------------------
# --apply behavior
# ---------------------------------------------------------------------------
def test_apply_copies_figures_and_bundles_and_writes_readme(tmp_path):
    src = tmp_path / "wt"
    dest = tmp_path / "destwt"
    dest.mkdir()
    _write(src / "results" / "fig.png", b"PNGDATA")
    _write(src / "results" / "seqs.fasta", b">a\nACGT\n")
    _write(src / "results" / "ranked_candidates.csv", b"id,score\n1,2\n")
    heavy = _write(src / "results" / "run.npz", b"npzbytes")

    rc = sync.main(
        [
            "--source", str(src),
            "--dest", str(dest),
            "--theme", "t",
            "--apply",
            "--no-git-add",
        ]
    )
    assert rc == 0

    # figures -> figures/
    assert (dest / "analysis" / "t" / "figures" / "fig.png").exists()
    assert (dest / "analysis" / "t" / "figures" / "fig.png").read_bytes() == b"PNGDATA"
    # bundles -> sequences/
    assert (dest / "analysis" / "t" / "sequences" / "seqs.fasta").exists()
    assert (dest / "analysis" / "t" / "sequences" / "ranked_candidates.csv").exists()
    # heavy NOT copied anywhere under analysis
    assert not (dest / "analysis" / "t" / "figures" / "run.npz").exists()
    assert not (dest / "analysis" / "t" / "sequences" / "run.npz").exists()

    # README mentions the heavy file's ABSOLUTE source path + regen placeholder
    readme = (dest / "analysis" / "t" / "README.md").read_text()
    assert str(heavy.resolve()) in readme
    assert "regenerate" in readme.lower()
    # README references the promoted figure + bundle
    assert "fig.png" in readme
    assert "seqs.fasta" in readme


def test_apply_preserves_subpath_no_basename_collision(tmp_path):
    """Same basename in two source areas must not collide -> sub-path preserved."""
    src = tmp_path / "wt"
    dest = tmp_path / "destwt"
    dest.mkdir()
    _write(src / "results" / "areaA" / "figures" / "01_x.png", b"A")
    _write(src / "results" / "areaB" / "figures" / "01_x.png", b"B")
    assert sync.main(
        ["--source", str(src), "--dest", str(dest), "--theme", "t",
         "--apply", "--no-git-add"]
    ) == 0
    a = dest / "analysis" / "t" / "figures" / "areaA" / "01_x.png"
    b = dest / "analysis" / "t" / "figures" / "areaB" / "01_x.png"
    assert a.exists() and a.read_bytes() == b"A"
    assert b.exists() and b.read_bytes() == b"B"
    # trailing 'figures' provenance segment is stripped (no figures/areaA/figures/)
    assert not (dest / "analysis" / "t" / "figures" / "areaA" / "figures").exists()


def test_apply_keeps_one_subfolder_flattens_deeper(tmp_path):
    """Deeper-than-one-level provenance collapses into the filename with '__'."""
    src = tmp_path / "wt"
    dest = tmp_path / "destwt"
    dest.mkdir()
    # results/area/sub/deep.png -> provenance (area, sub): keep 'area', flatten 'sub'
    _write(src / "results" / "area" / "sub" / "deep.png", b"D")
    assert sync.main(
        ["--source", str(src), "--dest", str(dest), "--theme", "t",
         "--apply", "--no-git-add"]
    ) == 0
    assert (dest / "analysis" / "t" / "figures" / "area" / "sub__deep.png").exists()
    # nothing deeper than one subfolder under figures/
    assert not (dest / "analysis" / "t" / "figures" / "area" / "sub").exists()


def test_apply_idempotent_no_dup_readme_rows_no_exception(tmp_path):
    src = tmp_path / "wt"
    dest = tmp_path / "destwt"
    dest.mkdir()
    _write(src / "results" / "fig.png", b"PNGDATA")
    _write(src / "results" / "run.npz", b"npzbytes")  # heavy

    args = [
        "--source", str(src),
        "--dest", str(dest),
        "--theme", "t",
        "--apply",
        "--no-git-add",
    ]
    assert sync.main(args) == 0
    readme1 = (dest / "analysis" / "t" / "README.md").read_text()
    # second apply must not raise and must not duplicate rows
    assert sync.main(args) == 0
    readme2 = (dest / "analysis" / "t" / "README.md").read_text()
    assert readme1 == readme2
    # the figure row appears exactly once
    assert readme2.count("fig.png") == 1


def test_apply_never_deletes_or_modifies_source(tmp_path):
    src = tmp_path / "wt"
    dest = tmp_path / "destwt"
    dest.mkdir()
    _write(src / "results" / "fig.png", b"PNGDATA")
    _write(src / "results" / "seqs.fasta", b">a\nACGT\n")
    _write(src / "results" / "run.npz", b"npzbytes")
    _write(src / "results" / "scratch.lock", b"lock")

    before = _snapshot_tree(src)
    assert sync.main(
        [
            "--source", str(src),
            "--dest", str(dest),
            "--theme", "t",
            "--apply",
            "--no-git-add",
        ]
    ) == 0
    after = _snapshot_tree(src)
    assert before == after


def test_apply_collision_raises_systemexit(tmp_path):
    src = tmp_path / "wt"
    dest = tmp_path / "destwt"
    dest.mkdir()
    _write(src / "results" / "fig.png", b"NEWDATA")
    # pre-place a DIFFERENT file at the dest location
    _write(dest / "analysis" / "t" / "figures" / "fig.png", b"OLDDIFFERENT")

    with pytest.raises(SystemExit) as ei:
        sync.main(
            [
                "--source", str(src),
                "--dest", str(dest),
                "--theme", "t",
                "--apply",
                "--no-git-add",
            ]
        )
    # non-zero exit
    code = ei.value.code
    assert code != 0 and code is not None
    # message names the colliding file
    assert "fig.png" in str(ei.value)


def test_apply_idempotent_same_content_no_collision(tmp_path):
    src = tmp_path / "wt"
    dest = tmp_path / "destwt"
    dest.mkdir()
    _write(src / "results" / "fig.png", b"SAME")
    # pre-place IDENTICAL content -> should skip silently, not raise
    _write(dest / "analysis" / "t" / "figures" / "fig.png", b"SAME")
    assert sync.main(
        [
            "--source", str(src),
            "--dest", str(dest),
            "--theme", "t",
            "--apply",
            "--no-git-add",
        ]
    ) == 0


# ---------------------------------------------------------------------------
# --include restricts figures (by basename), bundles always promoted
# ---------------------------------------------------------------------------
def test_include_restricts_figures_only(tmp_path):
    src = tmp_path / "wt"
    dest = tmp_path / "destwt"
    dest.mkdir()
    _write(src / "results" / "keep_me.png", b"K")
    _write(src / "results" / "drop_me.png", b"D")
    _write(src / "results" / "seqs.fasta", b">a\nACGT\n")  # bundle always

    rc = sync.main(
        [
            "--source", str(src),
            "--dest", str(dest),
            "--theme", "t",
            "--apply",
            "--include", "keep_*.png",
            "--no-git-add",
        ]
    )
    assert rc == 0
    figs = dest / "analysis" / "t" / "figures"
    assert (figs / "keep_me.png").exists()
    assert not (figs / "drop_me.png").exists()
    # bundle promoted regardless of --include
    assert (dest / "analysis" / "t" / "sequences" / "seqs.fasta").exists()


def test_include_in_build_plan_filters_figures(tmp_path):
    src = tmp_path / "wt"
    _write(src / "results" / "a.png")
    _write(src / "results" / "b.png")
    _write(src / "results" / "x.fasta")
    plan = sync.build_plan(str(src), "t", str(src), ["a.png"])
    fig_names = {Path(p["src"]).name for p in plan if p["category"] == "FIGURE"}
    assert fig_names == {"a.png"}
    # bundle still present
    assert any(p["category"] == "BUNDLE" for p in plan)
