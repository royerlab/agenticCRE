#!/usr/bin/env python3
"""Shared configuration for the SI-3 replication: scaffold, starts, oracle metering.

Imported by ``run_optimizer.py`` and by the unit tests. Kept separate so the
guards can be exercised on a login node without loading DanioDecima.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import numpy as np

HERE = Path(__file__).resolve().parent

# --- matched configuration ---------------------------------------------------
CHECKPOINT_DIR = (
    "/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/"
    "decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"
)
SEED42_CONFIG = Path(
    "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design/"
    "auto_design/benchmark/seed42_mhb/config_ism.json"
)
TARGET_CELLTYPE = "midbrain hindbrain boundary"
TIMEPOINT = "16hpf"
TSS_OFFSET = 163840
WINDOW_SIZE = 524288
RATIO_EPSILON = 0.1
ELEMENT_LENGTH = 200

DEFAULT_START_FASTA = HERE / "sequences" / "si3_start_sequences.fasta"

# The ladder. All multiples of 600 so ISM (600/round), SA (8/step) and AdaLead
# (8/generation) land on them exactly. Read off ONE 60,000-call trajectory.
LADDER_RUNGS = (1_800, 7_800, 19_800, 60_000)
MATCHED_BUDGET = 60_000

# ISM spends exactly this many oracle calls per round: 200 positions x 3
# alternate bases. The MEASURED count is what the run reports; this constant
# exists only so the measurement has something to be checked against.
ISM_CALLS_PER_ROUND = ELEMENT_LENGTH * 3

# What the pre-change file hardcoded. The legacy scaffold is resolved through the
# construct registry and then checked against these, so "legacy reproduces
# today's behaviour" is an assertion rather than a claim.
LEGACY_CHROMOSOME = "4"
LEGACY_TSS_START = 29480218
LEGACY_CARGO_LENGTH = 717          # EBFP_CARGO_SEQ

# What the design spec locks the real scaffold to (section 4).
REAL_INSERTION_SITE = "pIGLET14a"
REAL_MINIMAL_PROMOTER = "beta_globin_min"
REAL_FLUORESCENT_PROTEIN = "mNeonGreen"


@dataclass(frozen=True)
class ScaffoldSpec:
    """A fully resolved reporter scaffold, read out of the construct registry."""
    kind: str                       # "legacy" | "real"
    insertion_site_name: str
    chromosome: str
    tss_start: int
    assembly: str
    minimal_promoter_name: Optional[str]
    minimal_promoter_seq: str
    fp_name: str
    cargo_seq: str                  # transcript body placed downstream of the +1
    leader_len: int
    has_polya: bool

    def describe(self) -> dict:
        return {
            "kind": self.kind,
            "insertion_site": self.insertion_site_name,
            "locus": f"chr{self.chromosome}:{self.tss_start}",
            "assembly": self.assembly,
            "minimal_promoter": self.minimal_promoter_name,
            "minimal_promoter_bp": len(self.minimal_promoter_seq),
            "fluorescent_protein": self.fp_name,
            "cargo_bp": len(self.cargo_seq),
            "transcript_leader_bp": self.leader_len,
            "sv40_polya": self.has_polya,
        }


def resolve_scaffold(kind: str) -> ScaffoldSpec:
    """Resolve a scaffold THROUGH THE CONSTRUCT REGISTRY. No hardcoded sequences.

    ``legacy`` reproduces the pre-change file: EBFP cargo at chr4:29480218 with no
    minimal promoter (element sits at the +1). ``real`` is the wet-lab reporter:
    the enhancer sits upstream of the mouse beta-globin minimal promoter, which
    drives mNeonGreen + SV40 polyA at the pIGLET14a safe-harbour attP site.

    Both branches END with an assertion against the values this experiment
    depends on, so a registry edit fails the run instead of silently changing the
    scaffold underneath it.
    """
    from agenticcre.construct import build_scaffold, get_insertion_site

    if kind == "legacy":
        scaffold = build_scaffold(legacy=True)
        site_name = "MHB_default"
    elif kind == "real":
        scaffold = build_scaffold()          # registry defaults
        site_name = REAL_INSERTION_SITE
    else:
        raise ValueError(f"unknown scaffold kind {kind!r} (use 'legacy' or 'real')")

    site = get_insertion_site(site_name)
    chrom, tss = site.tss_location
    spec = ScaffoldSpec(
        kind=kind,
        insertion_site_name=site_name,
        chromosome=chrom,
        tss_start=int(tss),
        assembly=getattr(site, "assembly", "GRCz11"),
        minimal_promoter_name=(
            None if scaffold.is_legacy else scaffold.minimal_promoter.name
        ),
        minimal_promoter_seq=scaffold.minimal_promoter_seq,
        fp_name=scaffold.fp.name,
        cargo_seq=scaffold.transcript_body,
        leader_len=0 if scaffold.is_legacy else len(scaffold.leader),
        has_polya=(not scaffold.is_legacy) and scaffold.utr is not None,
    )
    _assert_scaffold(spec)
    return spec


def _assert_scaffold(spec: ScaffoldSpec) -> None:
    """Fail loudly if the registry no longer resolves to what this run assumes."""
    if spec.kind == "legacy":
        if (spec.chromosome, spec.tss_start) != (LEGACY_CHROMOSOME, LEGACY_TSS_START):
            raise AssertionError(
                f"legacy locus resolved to chr{spec.chromosome}:{spec.tss_start}, "
                f"expected chr{LEGACY_CHROMOSOME}:{LEGACY_TSS_START}"
            )
        if spec.minimal_promoter_seq != "":
            raise AssertionError(
                "legacy scaffold must have no minimal promoter, got "
                f"{len(spec.minimal_promoter_seq)} bp"
            )
        if spec.fp_name != "EBFP":
            raise AssertionError(f"legacy cargo must be EBFP, got {spec.fp_name}")
        # Compare the SEQUENCE, not its length. A same-length substitution is the
        # failure mode a length check cannot see.
        from agenticcre.sdk.tools.decima_tools import EBFP_CARGO_SEQ
        if len(spec.cargo_seq) != LEGACY_CARGO_LENGTH:
            raise AssertionError(
                f"legacy cargo is {len(spec.cargo_seq)} bp, expected "
                f"{LEGACY_CARGO_LENGTH} (EBFP_CARGO_SEQ)"
            )
        if spec.cargo_seq != EBFP_CARGO_SEQ:
            raise AssertionError("legacy cargo is not EBFP_CARGO_SEQ")
    else:
        if spec.insertion_site_name != REAL_INSERTION_SITE:
            raise AssertionError(
                f"real scaffold site is {spec.insertion_site_name}, expected "
                f"{REAL_INSERTION_SITE}"
            )
        if spec.minimal_promoter_name != REAL_MINIMAL_PROMOTER:
            raise AssertionError(
                f"real scaffold minimal promoter is {spec.minimal_promoter_name}, "
                f"expected {REAL_MINIMAL_PROMOTER}"
            )
        if spec.fp_name != REAL_FLUORESCENT_PROTEIN:
            raise AssertionError(
                f"real scaffold FP is {spec.fp_name}, expected "
                f"{REAL_FLUORESCENT_PROTEIN}"
            )
        if not spec.minimal_promoter_seq:
            raise AssertionError("real scaffold resolved an empty minimal promoter")
        if not spec.has_polya:
            raise AssertionError("real scaffold resolved without an SV40 polyA")


def assert_legacy_matches_pre_change_constants() -> ScaffoldSpec:
    """Prove registry-resolved legacy == the constants the file used to hardcode.

    Compares against ``EBFP_CARGO_SEQ`` itself, not only its length, so a
    same-length substitution is caught.
    """
    from agenticcre.sdk.tools.decima_tools import EBFP_CARGO_SEQ

    spec = resolve_scaffold("legacy")
    if spec.cargo_seq != EBFP_CARGO_SEQ:
        raise AssertionError("registry legacy cargo != EBFP_CARGO_SEQ")
    return spec


# --- start sequences ---------------------------------------------------------

def read_fasta(path: Path) -> list[tuple[str, str]]:
    """Read a FASTA into ``[(header, sequence), ...]`` in file order."""
    entries: list[tuple[str, str]] = []
    header: Optional[str] = None
    cur: list[str] = []
    for line in Path(path).read_text().splitlines():
        line = line.strip()
        if not line or line.startswith(("#", ";")):
            continue
        if line.startswith(">"):
            if header is not None:
                entries.append((header, "".join(cur)))
            header = line[1:]
            cur = []
        else:
            cur.append(line)
    if header is not None:
        entries.append((header, "".join(cur)))
    return entries


def load_start_sequence(
    start_fasta: Optional[Path], start_index: int
) -> tuple[str, str]:
    """Return ``(sequence, provenance)``.

    ``start_fasta=None`` reproduces the pre-change behaviour exactly: the single
    hardcoded seed42 start from the AutoDesign benchmark config, with
    ``start_index`` required to be 0.
    """
    import json

    if start_fasta is None:
        if start_index != 0:
            raise ValueError(
                "--start-index requires --start-fasta; the legacy seed42 config "
                "holds exactly one start sequence"
            )
        seq = json.loads(SEED42_CONFIG.read_text())["start_sequence"]
        provenance = f"seed42 config {SEED42_CONFIG}"
    else:
        entries = read_fasta(Path(start_fasta))
        if not 0 <= start_index < len(entries):
            raise ValueError(
                f"--start-index {start_index} out of range for {start_fasta} "
                f"({len(entries)} sequences)"
            )
        header, seq = entries[start_index]
        provenance = f"{start_fasta}#{start_index} ({header})"

    if len(seq) != ELEMENT_LENGTH:
        raise ValueError(
            f"start sequence is {len(seq)} bp, expected {ELEMENT_LENGTH} "
            f"({provenance})"
        )
    if set(seq) - set("ACGT"):
        raise ValueError(f"start sequence has non-ACGT characters ({provenance})")
    return seq, provenance


# --- oracle metering ---------------------------------------------------------

@dataclass
class OracleMeter:
    """Measure every oracle call an optimizer makes, and score it as it happens.

    Wraps ``predict_activity`` / ``predict_activity_batch`` on ONE tools instance.
    Every sequence that reaches the model is one row, so the cumulative call count
    is observed rather than derived from ``n_steps x 200 x 3``. That derivation is
    the reason the published AdaLead 60k point "excludes offspring ... and is
    slightly flattered".

    The meter also keeps the best sequence it ever SAW, which is independent of
    whatever the optimizer reports as its best.
    """
    tools: object
    target_indices: np.ndarray
    background_indices: np.ndarray
    objective_mode: str = "log_gap"
    ratio_epsilon: float = RATIO_EPSILON

    scores: list = field(default_factory=list)
    target_means: list = field(default_factory=list)
    background_means: list = field(default_factory=list)
    best_score: float = float("-inf")
    best_sequence: Optional[str] = None
    best_call_index: int = -1
    _installed: bool = False
    _orig_single: object = None
    _orig_batch: object = None

    # --- lifecycle ---
    def install(self) -> "OracleMeter":
        if self._installed:
            raise RuntimeError("OracleMeter already installed")
        self._orig_single = self.tools.predict_activity
        self._orig_batch = self.tools.predict_activity_batch

        def single(element_sequence, *a, **kw):
            preds = self._orig_single(element_sequence, *a, **kw)
            self._record(element_sequence, np.asarray(preds))
            return preds

        def batch(element_sequences, *a, **kw):
            preds = self._orig_batch(element_sequences, *a, **kw)
            arr = np.asarray(preds)
            if arr.ndim == 1:                     # squeeze() collapsed a batch of 1
                arr = arr.reshape(1, -1)
            for seq, row in zip(element_sequences, arr):
                self._record(seq, row)
            return preds

        self.tools.predict_activity = single
        self.tools.predict_activity_batch = batch
        self._installed = True
        return self

    def uninstall(self) -> None:
        """Remove the wrappers from the instance dict, restoring class dispatch.

        Assigning the saved bound methods back would leave the instance shadowing
        its own class, which looks restored but is not.
        """
        if not self._installed:
            return
        self.tools.__dict__.pop("predict_activity", None)
        self.tools.__dict__.pop("predict_activity_batch", None)
        self._installed = False

    def __enter__(self):
        return self.install()

    def __exit__(self, *exc):
        self.uninstall()
        return False

    # --- recording ---
    def _record(self, sequence, preds: np.ndarray) -> None:
        score, tmean, bmean = self.tools._compute_objective(
            preds, self.target_indices, self.background_indices,
            objective_mode=self.objective_mode, ratio_epsilon=self.ratio_epsilon,
        )
        score = float(score)
        self.scores.append(score)
        self.target_means.append(float(tmean))
        self.background_means.append(float(bmean))
        if score > self.best_score:
            self.best_score = score
            self.best_sequence = sequence if isinstance(sequence, str) else None
            self.best_call_index = len(self.scores)

    # --- readout ---
    @property
    def n_calls(self) -> int:
        return len(self.scores)

    def best_so_far(self) -> np.ndarray:
        return np.maximum.accumulate(np.asarray(self.scores, dtype=float))

    def score_at_rung(self, rung: int) -> Optional[float]:
        """Best score after exactly ``rung`` measured calls. None if never reached."""
        if self.n_calls < rung or rung <= 0:
            return None
        return float(self.best_so_far()[rung - 1])

    def trajectory_frame(self):
        """Per-call trajectory keyed on CUMULATIVE MEASURED oracle calls."""
        import pandas as pd
        n = self.n_calls
        return pd.DataFrame({
            "oracle_calls": np.arange(1, n + 1, dtype=np.int64),
            "score": np.asarray(self.scores, dtype=np.float32),
            "target_mean": np.asarray(self.target_means, dtype=np.float32),
            "background_mean": np.asarray(self.background_means, dtype=np.float32),
            "best_so_far": self.best_so_far().astype(np.float32),
        })


class ForwardPassCounter:
    """Independent counter at the true model boundary: ``model.forward``.

    Counts ROWS, so a batch of 8 counts 8. This is deliberately a different
    measurement from ``OracleMeter``: it also sees the gradient path, which never
    goes through ``predict_activity``. For ISM the two must agree exactly; where
    they diverge, the divergence is the finding.
    """

    def __init__(self, model):
        self.model = model
        self.rows = 0
        self.calls = 0
        self._orig = model.forward

        def counted(x, *a, **kw):
            try:
                self.rows += int(x.shape[0]) if x.dim() == 3 else 1
            except Exception:
                self.rows += 1
            self.calls += 1
            return self._orig(x, *a, **kw)

        model.forward = counted

    def uninstall(self) -> None:
        self.model.forward = self._orig
