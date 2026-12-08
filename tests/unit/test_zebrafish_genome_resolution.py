"""The zebrafish design path must read a FASTA file, never an assembly name.

gReLU 1.1.0 ``get_genome`` reads a file when ``os.path.isfile(genome)`` holds,
and otherwise hands the name to genomepy, which DOWNLOADS the assembly when it
has no installed copy. The design path passed the name ``GRCz11``, so a new
user's run started a multi-gigabyte download inside the job and never read the
FASTA ``agenticcre fetch-data`` had staged (issue #617).

These tests pin the three halves of the fix: nothing staged raises with an
actionable message, a staged FASTA is what resolves, and an explicit caller
path still wins.
"""
import os

import pytest

from agenticcre import paths as manifest_paths
from agenticcre.data import paths as dpaths

# The manifest's staged layout for zebrafish_grcz11_fasta, written out here as a
# literal. Reading it from the record under test would make the comparison
# agree with whatever the record says.
STAGED_RELPATH = ("genomes", "GRCz11", "genome.fa")

FASTA_TEXT = ">14\n" + "ACGT" * 32 + "\n"


@pytest.fixture(autouse=True)
def no_genome_anywhere(monkeypatch, tmp_path):
    """A box with no lab filesystem, no configuration and an empty cache.

    Covers every leg of the resolution: the key's own environment variable and
    its ``AGENTICCRE_GRCZ11_FASTA`` alias, this worktree's ``configs/paths.yaml``,
    the user-level shared config, the ``fetch-data`` cache, and the manifest's
    ``legacy_default``, which on a lab machine points at a real FASTA under
    /hpc and would otherwise answer every one of these tests.
    """
    for var in ("AGENTICCRE_ZEBRAFISH_FASTA", "AGENTICCRE_GRCZ11_FASTA",
                "GENOME_FASTA_PATH"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("AGENTICCRE_REPO_ROOT", str(tmp_path / "repo"))
    monkeypatch.setenv("AGENTICCRE_PATHS_FILE", str(tmp_path / "no-such-config.yaml"))
    monkeypatch.setenv(manifest_paths.ENV_DATA_DIR, str(tmp_path / "cache"))

    real_artifact = manifest_paths.artifact

    def without_the_lab_default(name):
        record = real_artifact(name)
        if not record:
            return record
        return {k: v for k, v in record.items() if k != "legacy_default"}

    monkeypatch.setattr(manifest_paths, "artifact", without_the_lab_default)
    dpaths.reset_cache()
    yield
    dpaths.reset_cache()


def stage_fasta(tmp_path):
    """Write the file ``agenticcre fetch-data`` writes, at the staged layout."""
    staged = tmp_path.joinpath("cache", *STAGED_RELPATH)
    staged.parent.mkdir(parents=True, exist_ok=True)
    staged.write_text(FASTA_TEXT)
    return staged


def record_grelu_genome(monkeypatch):
    """Capture the ``genome=`` argument gReLU's ``intervals_to_strings`` gets."""
    from tests.grelu_stub import ensure_grelu

    ensure_grelu()
    import grelu.sequence.format as grelu_format

    seen = {}

    def fake_intervals_to_strings(intervals, genome=None, **kwargs):
        seen["genome"] = genome
        return ["A" * 2048]

    monkeypatch.setattr(grelu_format, "intervals_to_strings", fake_intervals_to_strings)
    return seen


def make_tools(**kwargs):
    from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

    kwargs.setdefault("window_size", 2048)
    kwargs.setdefault("tss_offset", 1024)
    return ZebrafishDecimaTools(checkpoint_dir="unused", device="cpu", **kwargs)


# --- 1. nothing staged, nothing configured -----------------------------------

def test_unstaged_genome_raises_naming_fetch_data_and_the_env_var():
    from agenticcre.tools.zebrafish_decima_tools import resolve_zebrafish_genome_fasta

    with pytest.raises(RuntimeError) as excinfo:
        resolve_zebrafish_genome_fasta("GRCz11")

    message = str(excinfo.value)
    assert "agenticcre fetch-data" in message
    assert "AGENTICCRE_GRCZ11_FASTA" in message


def test_the_design_path_raises_instead_of_downloading_a_genome(monkeypatch):
    """No staged genome: the sequence read raises before gReLU is ever called."""
    seen = record_grelu_genome(monkeypatch)
    tools = make_tools()

    with pytest.raises(RuntimeError) as excinfo:
        tools._get_full_sequence()

    assert "agenticcre fetch-data" in str(excinfo.value)
    assert "AGENTICCRE_GRCZ11_FASTA" in str(excinfo.value)
    assert seen == {}, "gReLU was called with an unresolved genome"


def test_a_configured_path_that_does_not_exist_raises_naming_it(monkeypatch, tmp_path):
    """A typo in the override must not fall through to the download branch."""
    from agenticcre.tools.zebrafish_decima_tools import resolve_zebrafish_genome_fasta

    missing = tmp_path / "typo" / "genome.fa"
    monkeypatch.setenv("AGENTICCRE_GRCZ11_FASTA", str(missing))
    dpaths.reset_cache()

    with pytest.raises(FileNotFoundError) as excinfo:
        resolve_zebrafish_genome_fasta("GRCz11")

    assert str(missing) in str(excinfo.value)


# --- 2. a staged FASTA is what resolves --------------------------------------

def test_the_staged_fasta_is_what_resolves(tmp_path):
    from agenticcre.tools.zebrafish_decima_tools import resolve_zebrafish_genome_fasta

    staged = stage_fasta(tmp_path)

    assert resolve_zebrafish_genome_fasta("GRCz11") == str(staged)
    assert make_tools().genome_fasta == str(staged)


def test_the_staged_fasta_path_is_what_grelu_receives(monkeypatch, tmp_path):
    """The mechanism of the fix: gReLU takes its os.path.isfile branch."""
    staged = stage_fasta(tmp_path)
    seen = record_grelu_genome(monkeypatch)

    make_tools()._get_full_sequence()

    assert seen["genome"] == str(staged)
    assert os.path.isfile(seen["genome"]), "gReLU would download a non-file genome"


# --- 3. an explicit path still wins ------------------------------------------

def test_an_explicit_genome_path_wins_over_the_staged_one(monkeypatch, tmp_path):
    from agenticcre.tools.zebrafish_decima_tools import resolve_zebrafish_genome_fasta

    stage_fasta(tmp_path)
    explicit = tmp_path / "explicit" / "other.fa"
    explicit.parent.mkdir(parents=True)
    explicit.write_text(FASTA_TEXT)
    seen = record_grelu_genome(monkeypatch)

    assert resolve_zebrafish_genome_fasta(str(explicit)) == str(explicit)

    tools = make_tools(genome=str(explicit))
    assert tools.genome_fasta == str(explicit)
    tools._get_full_sequence()
    assert seen["genome"] == str(explicit)


def test_an_explicit_genome_fasta_argument_wins_over_the_staged_one(tmp_path):
    stage_fasta(tmp_path)
    explicit = tmp_path / "explicit" / "other.fa"
    explicit.parent.mkdir(parents=True)
    explicit.write_text(FASTA_TEXT)

    assert make_tools(genome_fasta=str(explicit)).genome_fasta == str(explicit)


def test_an_unknown_assembly_name_raises_instead_of_being_downloaded(tmp_path):
    """gReLU would hand 'hg38' to genomepy. Refuse it here."""
    from agenticcre.tools.zebrafish_decima_tools import resolve_zebrafish_genome_fasta

    stage_fasta(tmp_path)
    with pytest.raises(FileNotFoundError) as excinfo:
        resolve_zebrafish_genome_fasta("hg38")
    assert "hg38" in str(excinfo.value)
