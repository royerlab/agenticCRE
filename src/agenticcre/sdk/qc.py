"""CRE Quality Control framework (M4, 2026-05-04).

Composite QC scoring for designed regulatory sequences. Combines:

- **Expression strength** (predicted target activity, Decima units)
- **Specificity** (log-gap = log(T+ε) − log(B+ε))
- **Off-target risk profile** (count of off-targets above thresholds)
- **Naturalness** (Polygraph OOD score; flags model extrapolation)
- **Motif preservation** (expected TFs present in the designed sequence)
- **Sequence complexity** (GC content, homopolymers, simple repeats)

The output is a ``CREQualityReport`` with:

- ``overall_status`` — ``PASS`` / ``WARN`` / ``FAIL``
- ``composite_score`` — single 0..1 number for ranking
- ``metrics`` — raw measurements
- ``component_scores`` — per-axis 0..1 scores
- ``blocking_issues`` — what causes ``FAIL``
- ``warnings`` — what causes ``WARN``
- ``recommendations`` — actionable next steps

Threshold defaults are derived from the systematic benchmarks already on
origin/main:

- ``docs/research/MHB-benchmark.md`` (log_gap, off-target structure)
- ``docs/design/polygraph-ood-analysis.md`` (naturalness)
- ``docs/lessons/objective-function-evaluation-protocol.md`` (per-celltype principle)

Components not measured (``None``) are excluded from the composite score
and the remaining weights re-normalize.

This module has **no recipe content**. It computes a verdict from
measurements; it does not prescribe tool sequences.
"""
from __future__ import annotations

import dataclasses
import hashlib
import math
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


# =============================================================================
# Enums and dataclasses
# =============================================================================


#: Epsilon of the log_gap THIS MODULE computes. It is 0.01, not the canonical
#: 0.1 of agenticcre.sdk.tools.decima_tools.LOG_GAP_EPSILON, and it stays 0.01
#: deliberately.
#:
#: The reason is that the gate's thresholds were calibrated against a value
#: measured at this epsilon. ``_score_specificity`` divides by 1.5 and its
#: anchor is the 1.324 in auto_design/program_mhb.md:213, whose own table
#: column records epsilon = 0.01. Rescoring the same (target_mean,
#: background_mean) pair at 0.1 instead lowers the value: over the seven
#: published arms in analysis/mhb-optimizer-benchmark/sequences/si3_rederived.csv
#: the 0.01 value is 1.0872x to 1.4846x the 0.1 value, and the specificity
#: sub-score it produces is 0.0207 to 0.1061 HIGHER than the canonical value
#: would produce. Both ranges are pinned by
#: tests/regression/test_log_gap_canonical.py, which derives them from that
#: CSV rather than restating them.
#:
#: So moving this epsilon would retune every specificity sub-score and every
#: threshold that reads it, silently. Until the anchor and the 1.5 divisor are
#: re-derived at the canonical epsilon, the gate keeps its own epsilon and
#: DECLARES it: the report carries log_gap_epsilon, log_gap_formula and
#: log_gap_is_canonical beside the value, and the rendered table names the
#: formula in the row label. An unlabelled variant of the paper's metric inside
#: a quality gate is how the mislabelling this module now declares began.
QC_LOG_GAP_EPSILON = 0.01

#: Formula family of the value above, in the vocabulary
#: agenticcre.sdk.tools.decima_tools uses. Same family as the canonical
#: definition, different epsilon, so a consumer must read both.
QC_LOG_GAP_DEFINITION_ID = "ln_additive_eps"

#: The formula, written out, for the report to show.
QC_LOG_GAP_FORMULA = "ln(target_mean + 0.01) - ln(background_mean + 0.01)"


class QCStatus(str, Enum):
    PASS = "PASS"
    WARN = "WARN"
    FAIL = "FAIL"


@dataclass
class CREQualityMetrics:
    """Raw measurements that feed the composite score."""

    # Expression / specificity
    target_mean: Optional[float] = None
    background_mean: Optional[float] = None
    #: ln(T + QC_LOG_GAP_EPSILON) - ln(B + QC_LOG_GAP_EPSILON). NOT the
    #: canonical log_gap the optimizer maximises and the paper reports, which
    #: uses epsilon 0.1. The four fields below say so in the payload; read them
    #: before comparing this against a log_gap from anywhere else.
    log_gap: Optional[float] = None
    log_gap_epsilon: Optional[float] = None
    log_gap_formula: Optional[str] = None
    log_gap_definition_id: Optional[str] = None
    log_gap_is_canonical: Optional[bool] = None

    # Off-target structure (MHB-benchmark style).
    #
    # ``None`` means the per-celltype profile was never measured. ``0`` means
    # it was measured and nothing was found. Both used to be ``0``, so the
    # off-target hard fail could not fire on an unmeasured profile and nothing
    # in the verdict said the check had been skipped.
    n_off_targets: Optional[int] = None
    off_targets_above_50pct_target: Optional[int] = None
    off_targets_above_target: Optional[int] = None  # strictly above; hard fail

    # Naturalness (Polygraph)
    naturalness: Optional[float] = None  # [0, 1]
    #: Machine-readable reason naturalness is absent, forwarded from
    #: ``polygraph_score`` (e.g. ``species_mismatch`` /
    #: ``reference_asset_missing``). Without it a run REFUSED on species reads
    #: the same as a run where naturalness was never checked, because both
    #: drop the 0.15 weight.
    naturalness_unavailable_reason: Optional[str] = None

    # Sequence properties
    sequence_length: int = 0
    gc_content: Optional[float] = None
    longest_homopolymer: int = 0
    repeat_fraction: Optional[float] = None

    # Context the verdict was computed under. The caller declares these; a
    # verdict computed without them judges the design against the default
    # Decima expression anchor and a gap objective it may never have had.
    objective_mode: Optional[str] = None
    expression_reference: Optional[float] = None
    organism: Optional[str] = None

    # Motifs
    expected_motifs: List[str] = field(default_factory=list)
    motifs_found: List[str] = field(default_factory=list)
    motifs_missing: List[str] = field(default_factory=list)


def canonical_sequence(sequence: Any) -> Optional[str]:
    """The form a stored QC record keys on: stripped and upper-case.

    ``cli/main.py:_qc_verdict`` matches a report against the shipped
    sequence in this form. Emitting the record in the same form means the
    stored sequence IS the key, so a caller that passes lower-case DNA
    cannot produce a record that fails to match its own sequence.

    Returns None for anything that is not a non-empty string, so a record
    either carries a usable sequence and its hash or carries neither.
    """
    if not isinstance(sequence, str):
        return None
    return sequence.strip().upper() or None


@dataclass
class CREQualityReport:
    """Composite QC verdict for a designed sequence."""

    overall_status: QCStatus
    composite_score: float  # [0, 1]
    metrics: CREQualityMetrics
    blocking_issues: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)
    target_celltype: Optional[str] = None
    timepoint: Optional[str] = None
    component_scores: Dict[str, Optional[float]] = field(default_factory=dict)
    sequence: Optional[str] = None  # the designed sequence (optional, for reports)
    #: Component axes with no measurement. Their weight was dropped from the
    #: composite. A convenience only: ``component_scores`` already carries
    #: ``None`` per skipped axis, so this list adds no new information.
    unmeasured_components: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        canonical = canonical_sequence(self.sequence)
        return {
            "overall_status": self.overall_status.value,
            "composite_score": self.composite_score,
            "metrics": dataclasses.asdict(self.metrics),
            "blocking_issues": list(self.blocking_issues),
            "warnings": list(self.warnings),
            "recommendations": list(self.recommendations),
            "target_celltype": self.target_celltype,
            "timepoint": self.timepoint,
            "component_scores": dict(self.component_scores),
            "unmeasured_components": list(self.unmeasured_components),
            "sequence_length": self.metrics.sequence_length,
            # The sequence this verdict scored, and its hash. Without them
            # no stored record can be bound to a sequence, which is how a
            # run that scored QC twice came to report the wrong verdict
            # (#808). Both are the canonical form the exit gate keys on,
            # so two records for one sequence cannot disagree because the
            # caller passed a different case.
            "sequence": canonical,
            "sequence_sha256": (
                hashlib.sha256(canonical.encode()).hexdigest()
                if canonical else None
            ),
        }

    def to_markdown(self) -> str:
        """Render as a markdown section for inclusion in design_report.md."""
        lines = []
        status_emoji = {
            QCStatus.PASS: "\u2705",
            QCStatus.WARN: "\u26a0\ufe0f",
            QCStatus.FAIL: "\u274c",
        }[self.overall_status]
        lines.append(f"## Quality Control")
        lines.append("")
        lines.append(f"**Status:** {status_emoji} **{self.overall_status.value}**")
        lines.append(f"**Composite score:** {self.composite_score:.3f} / 1.000")
        if self.target_celltype:
            tp = f" @ {self.timepoint}" if self.timepoint else ""
            lines.append(f"**Target:** {self.target_celltype}{tp}")
        lines.append("")

        # Component scores
        lines.append("### Component scores")
        lines.append("")
        lines.append("| Component | Score | Weight |")
        lines.append("|---|---:|---:|")
        for comp, score in self.component_scores.items():
            w = COMPONENT_WEIGHTS.get(comp, 0.0)
            score_str = f"{score:.3f}" if score is not None else "n/a"
            lines.append(f"| {COMPONENT_LABELS.get(comp, comp)} | "
                         f"{score_str} | {w:.2f} |")
        lines.append("")
        if self.unmeasured_components:
            lines.append(
                "Not measured (weight dropped from the composite, **not** "
                "scored as a pass): " + ", ".join(self.unmeasured_components)
            )
            lines.append("")

        # Metrics table
        m = self.metrics
        lines.append("### Metrics")
        lines.append("")
        lines.append("| Metric | Value |")
        lines.append("|---|---:|")
        if m.target_mean is not None:
            lines.append(f"| target_mean | {m.target_mean:.3f} |")
        if m.background_mean is not None:
            lines.append(f"| background_mean | {m.background_mean:.3f} |")
        if m.log_gap is not None:
            # The row label carries the formula. A bare "log_gap" here read as
            # the paper's metric, which uses a different epsilon.
            lines.append(
                f"| log_gap [{m.log_gap_formula or QC_LOG_GAP_FORMULA}] "
                f"| {m.log_gap:.3f} |"
            )
        if m.n_off_targets:
            lines.append(f"| off-targets above 50% target | "
                         f"{m.off_targets_above_50pct_target} / {m.n_off_targets} |")
            lines.append(f"| off-targets above target | "
                         f"{m.off_targets_above_target} / {m.n_off_targets} |")
        elif m.n_off_targets is None:
            # The whole block used to hide behind ``if m.n_off_targets``, so a
            # skipped off-target check left no trace in the rendered report.
            lines.append("| off-target profile | not measured |")
        if m.naturalness is not None:
            lines.append(f"| naturalness | {m.naturalness:.3f} |")
        elif m.naturalness_unavailable_reason:
            lines.append(f"| naturalness | not measured "
                         f"({m.naturalness_unavailable_reason}) |")
        if m.gc_content is not None:
            lines.append(f"| GC content | {m.gc_content:.2f} |")
        if m.longest_homopolymer:
            lines.append(f"| longest homopolymer | {m.longest_homopolymer} bp |")
        if m.repeat_fraction is not None:
            lines.append(f"| repeat fraction | {m.repeat_fraction:.2f} |")
        if m.expected_motifs:
            lines.append(f"| motifs found | {len(m.motifs_found)} / "
                         f"{len(m.expected_motifs)} expected |")
        lines.append("")

        # Issues
        if self.blocking_issues:
            lines.append("### Blocking issues (cause FAIL)")
            for issue in self.blocking_issues:
                lines.append(f"- {issue}")
            lines.append("")
        if self.warnings:
            lines.append("### Warnings")
            for w in self.warnings:
                lines.append(f"- {w}")
            lines.append("")
        if self.recommendations:
            lines.append("### Recommendations")
            for r in self.recommendations:
                lines.append(f"- {r}")
            lines.append("")
        return "\n".join(lines)


# =============================================================================
# Sequence helpers
# =============================================================================


def gc_content(seq: str) -> float:
    """Fraction of G+C in the sequence."""
    if not seq:
        return 0.0
    s = seq.upper()
    return (s.count("G") + s.count("C")) / len(s)


def longest_homopolymer(seq: str) -> int:
    """Length of the longest run of the same nucleotide."""
    if not seq:
        return 0
    best = 1
    current = 1
    for i in range(1, len(seq)):
        if seq[i].upper() == seq[i - 1].upper():
            current += 1
            best = max(best, current)
        else:
            current = 1
    return best


def repeat_fraction(seq: str, min_length: int = 6) -> float:
    """Fraction of sequence covered by simple direct repeats (>=min_length).

    Implementation is naive O(n^2). At 200bp this runs in < 1ms.
    """
    if not seq or len(seq) < 2 * min_length:
        return 0.0
    upper = seq.upper()
    covered = set()
    for length in range(min_length, len(upper) // 2 + 1):
        for i in range(len(upper) - length):
            kmer = upper[i:i + length]
            j = upper.find(kmer, i + length)
            if j != -1:
                covered.update(range(i, i + length))
                covered.update(range(j, j + length))
    return len(covered) / len(upper)


# =============================================================================
# Component scoring
# =============================================================================


#: ``target_mean`` that earns full expression credit on a Decima expression
#: head. Anchor: ~1.0 is decent, ~2.0+ is strong. This is the default, so a
#: caller that declares nothing keeps the documented behaviour.
DECIMA_EXPRESSION_REFERENCE = 2.0


def _score_expression(
    target_mean: Optional[float],
    reference: Optional[float] = None,
) -> Optional[float]:
    """0..1 score for absolute target expression.

    ``reference`` is the ``target_mean`` that earns full credit on the oracle
    that produced it. It defaults to the Decima expression anchor. A caller on
    any other oracle has to supply it: a bounded [0, 1] accessibility oracle
    (CATlas, MPRA) scored against the Decima anchor is pinned at half credit
    and cannot tell a moderate element from a maximal one.
    """
    if target_mean is None:
        return None
    ref = DECIMA_EXPRESSION_REFERENCE if reference is None else reference
    if ref <= 0:
        return None
    return max(0.0, min(1.0, target_mean / ref))


def _score_specificity(log_gap: Optional[float]) -> Optional[float]:
    """0..1 score for log-gap specificity, from the MEAN background.

    This is an aggregate. It can read 1.0 next to a per-celltype profile in
    which several off-targets exceed the target, because the mean absorbs
    them. The score is deliberately left alone: off-targets above target are
    already charged twice, once by the blocking hard fail and once at 2x
    weight inside ``ot_safety``. ``compute_qc`` instead labels the component
    and states the disagreement, so the reader is not left to reconcile a
    perfect number with a blocking issue.

    Anchor: MHB log_gap baseline = 1.324, from auto_design/program_mhb.md:213,
    whose table column records epsilon = 0.01. The divisor below and this
    anchor are therefore both on the QC_LOG_GAP_EPSILON scale, and the score
    is only meaningful for a log_gap computed at that epsilon. 1.5+ is
    excellent on that scale.
    """
    if log_gap is None:
        return None
    return max(0.0, min(1.0, log_gap / 1.5))


def _score_ot_safety(metrics: CREQualityMetrics) -> Optional[float]:
    """0..1 score for off-target safety profile.

    Anchor: MHB log_gap winner = 4/24 above 50% target = 0.83 score.
    Off-targets above target are weighted 2x (any is a hard fail).
    """
    if not metrics.n_off_targets:
        # None (never measured) and 0 (measured, nothing found) both leave
        # this axis unscored, but they are different facts. compute_qc
        # distinguishes them in the warnings and in to_markdown.
        return None
    fraction_problem = (
        metrics.off_targets_above_target * 2 + metrics.off_targets_above_50pct_target
    ) / metrics.n_off_targets
    return max(0.0, 1.0 - fraction_problem)


def _score_naturalness(n: Optional[float]) -> Optional[float]:
    if n is None:
        return None
    return max(0.0, min(1.0, n))


def _score_motif_preservation(metrics: CREQualityMetrics) -> Optional[float]:
    """Fraction of expected motifs found."""
    if not metrics.expected_motifs:
        return None
    found_lower = {m.lower() for m in metrics.motifs_found}
    found = sum(1 for m in metrics.expected_motifs if m.lower() in found_lower)
    return found / len(metrics.expected_motifs)


def _score_sequence_complexity(metrics: CREQualityMetrics) -> Optional[float]:
    """Aggregate sequence-quality score from GC, homopolymers, repeats."""
    components = []
    if metrics.gc_content is not None:
        gc = metrics.gc_content
        if 0.40 <= gc <= 0.60:
            components.append(1.0)
        elif 0.30 <= gc <= 0.70:
            components.append(0.7)
        else:
            components.append(0.4)
    if metrics.longest_homopolymer > 0:
        h = metrics.longest_homopolymer
        if h <= 6:
            components.append(1.0)
        elif h <= 10:
            components.append(0.7)
        else:
            components.append(0.3)
    if metrics.repeat_fraction is not None:
        r = metrics.repeat_fraction
        if r <= 0.2:
            components.append(1.0)
        elif r <= 0.4:
            components.append(0.7)
        else:
            components.append(0.4)
    if not components:
        return None
    return sum(components) / len(components)


# =============================================================================
# Composite scoring
# =============================================================================


#: ``objective_mode`` values that maximise target activity alone and never
#: enter the background into the score (``score = target_mean``, see
#: ``tools/zebrafish_decima_tools.py``). A negative log_gap on such a run is
#: not evidence that the optimizer failed.
TARGET_ONLY_OBJECTIVE_MODES = frozenset({"target_only"})

#: Organism names this module recognises, lowercased, with their aliases.
#: Only a name in here can switch the zebrafish calibration anchors off. The
#: vocabulary is local on purpose: qc.py computes a verdict from numbers and
#: must stay importable without numpy or pandas.
_KNOWN_ORGANISMS: Dict[str, str] = {
    "zebrafish": "zebrafish",
    "danio rerio": "zebrafish",
    "danio_rerio": "zebrafish",
    "drerio": "zebrafish",
    "human": "human",
    "homo sapiens": "human",
    "homo_sapiens": "human",
    "hsapiens": "human",
    "mouse": "mouse",
    "mus musculus": "mouse",
    "mus_musculus": "mouse",
    "mmusculus": "mouse",
}


def _zebrafish_anchors_apply(organism: Optional[str]) -> bool:
    """Whether the zebrafish calibration anchors describe this design.

    The default is to KEEP them. They are suppressed only when the caller
    names a known organism that is not zebrafish. Gating on
    ``organism == "zebrafish"`` instead would strip them from every call that
    declares no organism, which in one earlier evaluation run was every call: the
    anchors were emitted 9 times, 8 of them on zebrafish designs.

    An unrecognised name is not evidence the design is non-zebrafish, so it
    keeps the anchors too. The cost is that an organism typo reads as
    zebrafish; the alternative regressed 8 verdicts to fix 1.
    """
    if organism is None or not str(organism).strip():
        return True
    key = str(organism).strip().lower().replace("-", "_")
    canonical = _KNOWN_ORGANISMS.get(key) or _KNOWN_ORGANISMS.get(key.replace("_", " "))
    if canonical is None:
        return True
    return canonical == "zebrafish"


# Sum to 1.0. When components are missing, weights re-normalize over what
# is available (so a sequence-only QC still produces a meaningful score).
COMPONENT_WEIGHTS: Dict[str, float] = {
    "expression": 0.20,
    "specificity": 0.30,
    "ot_safety": 0.20,
    "naturalness": 0.15,
    "motif": 0.10,
    "complexity": 0.05,
}

#: Rendered names for the component axes. ``specificity`` says which
#: background it used, because the aggregate can disagree with the
#: per-celltype profile. The dict keys stay unchanged: COMPONENT_WEIGHTS,
#: cli/review.py and synthesis_server.py all index by them.
COMPONENT_LABELS: Dict[str, str] = {
    "specificity": "specificity (aggregate log_gap)",
}


def _require_finite_metric(name: str, value: float) -> None:
    """Reject invalid measurements instead of turning them into QC evidence."""
    try:
        finite = math.isfinite(value)
    except (TypeError, ValueError, OverflowError):
        finite = False
    if not finite:
        raise ValueError(f"{name} must be a finite number; got {value!r}")


def compute_qc(
    sequence: str,
    target_mean: Optional[float] = None,
    background_mean: Optional[float] = None,
    background_per_celltype: Optional[Dict[str, float]] = None,
    naturalness: Optional[float] = None,
    expected_motifs: Optional[List[str]] = None,
    motifs_found: Optional[List[str]] = None,
    target_celltype: Optional[str] = None,
    timepoint: Optional[str] = None,
    objective_mode: Optional[str] = None,
    expression_reference: Optional[float] = None,
    organism: Optional[str] = None,
    naturalness_unavailable_reason: Optional[str] = None,
) -> CREQualityReport:
    """Compute a composite QC report from raw measurements.

    Any metric not provided is excluded from the composite score; the
    remaining component weights re-normalize automatically, and the excluded
    axes are also listed in ``report.unmeasured_components``.

    Args:
        objective_mode: The objective the design was optimized under. Without
            it the verdict judges the design against an objective it may never
            have had: a ``target_only`` run scores ``target_mean`` alone, so a
            negative log_gap is the expected outcome of the requested
            objective rather than an optimizer failure.
        expression_reference: ``target_mean`` that earns full expression
            credit on the oracle that produced it. Defaults to the Decima
            anchor (2.0). A bounded [0, 1] accessibility oracle must pass 1.0
            or it is pinned at half credit.
        organism: Organism the design targets. Suppresses the zebrafish
            calibration anchors when it names a known non-zebrafish organism.
        naturalness_unavailable_reason: Why naturalness is absent, forwarded
            from ``polygraph_score``. A run refused on species otherwise reads
            the same as one where naturalness was never checked.

    Returns:
        ``CREQualityReport`` with overall status, composite score, blocking
        issues, warnings, and recommendations.

    Raises:
        ValueError: The sequence is empty or contains bases other than A/C/G/T,
            or a supplied measurement is not finite. ``None`` for an optional
            scalar means unmeasured; an invalid supplied value is never omitted
            from scoring or treated as a successful measurement.
    """
    if not isinstance(sequence, str) or not sequence or set(sequence.upper()) - set("ACGT"):
        raise ValueError("sequence must be a non-empty DNA string containing only A/C/G/T")
    for name, value in (
        ("target_mean", target_mean),
        ("background_mean", background_mean),
        ("naturalness", naturalness),
    ):
        if value is not None:
            _require_finite_metric(name, value)
    if background_per_celltype is not None:
        for celltype, value in background_per_celltype.items():
            _require_finite_metric(f"background_per_celltype[{celltype!r}]", value)

    # Build metrics
    metrics = CREQualityMetrics(
        target_mean=target_mean,
        background_mean=background_mean,
        sequence_length=len(sequence) if sequence else 0,
        gc_content=gc_content(sequence) if sequence else None,
        longest_homopolymer=longest_homopolymer(sequence),
        repeat_fraction=repeat_fraction(sequence) if sequence else None,
        naturalness=naturalness,
        naturalness_unavailable_reason=naturalness_unavailable_reason,
        objective_mode=objective_mode,
        expression_reference=expression_reference,
        organism=organism,
    )
    target_only = (objective_mode or "").strip().lower() in \
        TARGET_ONLY_OBJECTIVE_MODES
    zebrafish_anchors = _zebrafish_anchors_apply(organism)
    if target_mean is not None and background_mean is not None:
        eps = QC_LOG_GAP_EPSILON
        metrics.log_gap = math.log(max(target_mean, 0) + eps) - \
                          math.log(max(background_mean, 0) + eps)
        metrics.log_gap_epsilon = eps
        metrics.log_gap_formula = QC_LOG_GAP_FORMULA
        metrics.log_gap_definition_id = QC_LOG_GAP_DEFINITION_ID
        metrics.log_gap_is_canonical = False

    if background_per_celltype and target_mean is not None:
        metrics.n_off_targets = len(background_per_celltype)
        metrics.off_targets_above_50pct_target = sum(
            1 for v in background_per_celltype.values() if v > 0.5 * target_mean
        )
        metrics.off_targets_above_target = sum(
            1 for v in background_per_celltype.values() if v > target_mean
        )

    if expected_motifs:
        metrics.expected_motifs = list(expected_motifs)
        metrics.motifs_found = list(motifs_found) if motifs_found else []
        _found_lower = {m.lower() for m in metrics.motifs_found}
        # Case folding only. It does NOT bridge a PWM label to a gene symbol:
        # JASPAR "MyoD" still will not match "myod1". In one earlier evaluation run it
        # changed 3 of 41 calls (MEF2 against Mef2), by one motif each.
        metrics.motifs_missing = [
            m for m in expected_motifs if m.lower() not in _found_lower
        ]

    # Component scores
    off_targets_measured = metrics.n_off_targets is not None
    component_scores: Dict[str, Optional[float]] = {
        "expression": _score_expression(target_mean, expression_reference),
        "specificity": _score_specificity(metrics.log_gap),
        "ot_safety": _score_ot_safety(metrics),
        "naturalness": _score_naturalness(naturalness),
        "motif": _score_motif_preservation(metrics),
        "complexity": _score_sequence_complexity(metrics),
    }

    # Composite (re-weight over available components)
    available_total = sum(
        COMPONENT_WEIGHTS[k] for k, v in component_scores.items() if v is not None
    )
    unmeasured = [k for k, v in component_scores.items() if v is None]
    if available_total > 0:
        composite = sum(
            COMPONENT_WEIGHTS[k] * v
            for k, v in component_scores.items()
            if v is not None
        ) / available_total
    else:
        composite = 0.0
    composite = max(0.0, min(1.0, composite))

    # Issues
    blocking: List[str] = []
    warnings: List[str] = []
    recommendations: List[str] = []

    # --- hard fails ---
    if metrics.off_targets_above_target:
        blocking.append(
            f"{metrics.off_targets_above_target} off-target(s) exceed target "
            f"activity. Designed sequence is non-specific."
        )
        recommendations.append(
            "Re-optimize with stricter objective (e.g. log_gap with ε=0.01) "
            "or different seed basin."
        )
        # The specificity component is an aggregate over the MEAN background
        # and can read 1.0 in the same report as this blocking issue. Say so
        # rather than re-scoring: see _score_specificity.
        warnings.append(
            f"The specificity component is the aggregate log_gap against the "
            f"mean background and disagrees with the per-celltype profile: "
            f"{metrics.off_targets_above_target} of {metrics.n_off_targets} "
            f"measured off-target(s) exceed the target. Rank on the "
            f"per-celltype profile, not on the aggregate."
        )
    if metrics.log_gap is not None and metrics.log_gap < 0:
        if target_only:
            # The background never entered the score under this objective, so
            # "Optimization failed." is false. The gate still fires: a
            # reporter dimmer in the target than in the mean background is
            # unusable whatever it was optimized for.
            blocking.append(
                f"log_gap = {metrics.log_gap:.3f} < 0; target is dimmer than "
                f"background. objective_mode={objective_mode!r} scores target "
                "activity alone, so the background never entered the "
                "optimization and this is not an optimizer failure. The "
                "design is still unusable as a reporter."
            )
            recommendations.append(
                "Re-optimize with an objective that charges the background "
                "(log_gap or simple gap), or accept that this element is not "
                "target-specific."
            )
        else:
            blocking.append(
                f"log_gap = {metrics.log_gap:.3f} < 0; target is dimmer than "
                "background. Optimization failed."
            )
            recommendations.append(
                "Verify the seed celltype is mapped correctly and the optimizer "
                "is targeting the right tasks."
            )
    if metrics.gc_content is not None and not (0.30 <= metrics.gc_content <= 0.70):
        blocking.append(
            f"GC content {metrics.gc_content:.2f} is outside the synthesizable "
            "range [0.30, 0.70]."
        )
        recommendations.append("Re-balance GC towards [0.40, 0.60].")
    if metrics.longest_homopolymer > 10:
        blocking.append(
            f"Homopolymer of length {metrics.longest_homopolymer} (>10) is "
            "unsynthesizable."
        )
        recommendations.append(
            "Break up the homopolymer (one base substitution typically suffices)."
        )

    # --- warnings ---
    if not off_targets_measured and target_mean is not None:
        warnings.append(
            "Off-target profile was not measured: no per-celltype background "
            "was supplied, so the off-target counts are absent, not zero, and "
            "the off-target hard-fail check did not run."
        )
        recommendations.append(
            "Re-run QC with background_per_celltype to score off-target safety."
        )
    if metrics.log_gap is not None and 0 <= metrics.log_gap < 0.3:
        msg = (
            f"log_gap = {metrics.log_gap:.3f} is low (<0.3). Target and "
            "background are close, so specificity may be insufficient to "
            "separate them."
        )
        if zebrafish_anchors:
            msg += (
                " For zebrafish lightsheet imaging this is below the range "
                "that gives a clear signal."
            )
        warnings.append(msg)
    if (metrics.off_targets_above_50pct_target or 0) > 5:
        msg = (
            f"{metrics.off_targets_above_50pct_target} of "
            f"{metrics.n_off_targets} off-target(s) are >50% of target "
            f"activity."
        )
        if zebrafish_anchors:
            msg += (
                " The zebrafish MHB log_gap benchmark winner had 4 of 24 "
                "(docs/research/MHB-benchmark.md)."
            )
        warnings.append(msg)
    if naturalness is not None and naturalness < 0.5:
        warnings.append(
            f"Polygraph naturalness {naturalness:.2f} is low (<0.5). The "
            "designed sequence may exploit model extrapolation."
        )
        recommendations.append(
            "Re-validate with polygraph_score against the natural reference set."
        )
    if metrics.gc_content is not None and not (0.40 <= metrics.gc_content <= 0.60):
        # Within synthesizable but outside ideal
        if 0.30 <= metrics.gc_content <= 0.70:
            warnings.append(
                f"GC content {metrics.gc_content:.2f} is outside the ideal "
                "[0.40, 0.60] (still synthesizable)."
            )
    if 6 < metrics.longest_homopolymer <= 10:
        warnings.append(
            f"Homopolymer of length {metrics.longest_homopolymer} (>6) may "
            "complicate synthesis."
        )
    if metrics.repeat_fraction is not None and metrics.repeat_fraction > 0.4:
        warnings.append(
            f"Repeat fraction {metrics.repeat_fraction:.2f} is high (>0.4). "
            "Sequence has substantial internal repetition."
        )
    if metrics.expected_motifs and not metrics.motifs_found:
        warnings.append(
            f"None of the {len(metrics.expected_motifs)} expected motifs were "
            "found in the designed sequence."
        )
        recommendations.append(
            "Re-scan motifs with relaxed thresholds, or revisit the expected "
            "motif list."
        )
    elif metrics.expected_motifs and metrics.motifs_missing:
        if len(metrics.motifs_missing) >= len(metrics.expected_motifs) / 2:
            warnings.append(
                f"{len(metrics.motifs_missing)} of "
                f"{len(metrics.expected_motifs)} expected motifs missing."
            )

    # --- decide overall status ---
    if blocking:
        status = QCStatus.FAIL
    elif warnings:
        status = QCStatus.WARN
    else:
        status = QCStatus.PASS

    # Round component scores for cleanliness
    component_scores_rounded = {
        k: (round(v, 4) if v is not None else None)
        for k, v in component_scores.items()
    }

    return CREQualityReport(
        overall_status=status,
        composite_score=round(composite, 4),
        metrics=metrics,
        blocking_issues=blocking,
        warnings=warnings,
        recommendations=recommendations,
        target_celltype=target_celltype,
        timepoint=timepoint,
        component_scores=component_scores_rounded,
        sequence=sequence,
        unmeasured_components=unmeasured,
    )
