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

    # Off-target structure (MHB-benchmark style)
    n_off_targets: int = 0
    off_targets_above_50pct_target: int = 0
    off_targets_above_target: int = 0  # strictly above; this is a hard fail

    # Naturalness (Polygraph)
    naturalness: Optional[float] = None  # [0, 1]

    # Sequence properties
    sequence_length: int = 0
    gc_content: Optional[float] = None
    longest_homopolymer: int = 0
    repeat_fraction: Optional[float] = None

    # Motifs
    expected_motifs: List[str] = field(default_factory=list)
    motifs_found: List[str] = field(default_factory=list)
    motifs_missing: List[str] = field(default_factory=list)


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

    def to_dict(self) -> Dict[str, Any]:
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
            "sequence_length": self.metrics.sequence_length,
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
            lines.append(f"| {comp} | {score_str} | {w:.2f} |")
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
        if m.naturalness is not None:
            lines.append(f"| naturalness | {m.naturalness:.3f} |")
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


def _score_expression(target_mean: Optional[float]) -> Optional[float]:
    """0..1 score for absolute target expression. Decima units.

    Anchor: target_mean ~ 1.0 is decent, ~2.0+ is strong.
    """
    if target_mean is None:
        return None
    return max(0.0, min(1.0, target_mean / 2.0))


def _score_specificity(log_gap: Optional[float]) -> Optional[float]:
    """0..1 score for log-gap specificity.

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
    if metrics.n_off_targets == 0:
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
    found = sum(1 for m in metrics.expected_motifs if m in metrics.motifs_found)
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
) -> CREQualityReport:
    """Compute a composite QC report from raw measurements.

    Any metric not provided is excluded from the composite score; the
    remaining component weights re-normalize automatically.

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
    )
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
        metrics.motifs_missing = [
            m for m in expected_motifs if m not in metrics.motifs_found
        ]

    # Component scores
    component_scores: Dict[str, Optional[float]] = {
        "expression": _score_expression(target_mean),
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
    if metrics.off_targets_above_target > 0:
        blocking.append(
            f"{metrics.off_targets_above_target} off-target(s) exceed target "
            f"activity. Designed sequence is non-specific."
        )
        recommendations.append(
            "Re-optimize with stricter objective (e.g. log_gap with ε=0.01) "
            "or different seed basin."
        )
    if metrics.log_gap is not None and metrics.log_gap < 0:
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
    if metrics.log_gap is not None and 0 <= metrics.log_gap < 0.3:
        warnings.append(
            f"log_gap = {metrics.log_gap:.3f} is low (<0.3). Specificity may be "
            "insufficient for clear lightsheet imaging."
        )
    if metrics.off_targets_above_50pct_target > 5:
        warnings.append(
            f"{metrics.off_targets_above_50pct_target} off-target(s) "
            f">50% of target activity. The MHB log_gap benchmark winner had "
            "≤4/24."
        )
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
    )
