# P0 Improvement Plan for agenticCRE

**Based on**: Architecture analysis comparing protein-design-skills and agenticCRE
**Date**: January 2025
**Reference**: `docs/claude-designs-proteins-agent-architecture.md`

---

## Executive Summary

agenticCRE has strong reasoning infrastructure (ReasoningTrace, hooks, deterministic routing) but lacks the **domain-specific intelligence** that enables truly autonomous decision-making. The key gaps are in QC metrics, result interpretation, and workflow awareness.

---

## Critical Gaps for Well-Orchestrated Agents

### 1. Comprehensive QC Framework (Biggest Gap)

**What's missing**: agenticCRE has basic validation, but lacks:
- Composite scoring to rank designs objectively
- Research-backed threshold defaults
- Multi-stage filtering with pass rate tracking

**Why it matters**: Without good QC, the agent can't autonomously decide "is this design good enough?" or "should I iterate?"

**Target implementation**:
```python
@dataclass
class CREQualityMetrics:
    # Expression metrics
    predicted_expression: float
    expression_confidence: float

    # Specificity metrics
    on_target_score: float
    off_target_risk: float

    # Sequence metrics
    gc_content: float
    repeat_score: float
    synthesis_complexity: float

    # Motif metrics
    motif_preservation: float
    binding_site_strength: float

def compute_composite_score(metrics: CREQualityMetrics) -> float:
    """Weighted combination of normalized metrics."""
    return (
        0.30 * metrics.predicted_expression +
        0.25 * metrics.on_target_score +
        0.20 * (1 - metrics.off_target_risk) +
        0.15 * metrics.motif_preservation +
        0.10 * (1 - metrics.synthesis_complexity)
    )

# Autonomous decision-making
if composite_score < threshold:
    agent.iterate()  # Agent decides to improve design
```

**Deliverable**: `src/agenticcre/sdk/qc.py`

---

### 2. Campaign Health Assessment

**What's missing**: No visibility into pipeline health
- Pass rates per stage (design → predict → validate → QC)
- Bottleneck detection ("Decima validation is dropping 40%")
- Yield estimation for planning

**Why it matters**: The agent can't self-diagnose problems or adjust strategy mid-campaign.

**Target implementation**:
```markdown
## Campaign Health Report

| Stage | Input | Passed | Pass Rate | Target | Status |
|-------|-------|--------|-----------|--------|--------|
| Design Generation | 100 | 100 | 100% | >95% | OK |
| Decima Prediction | 100 | 85 | 85% | >70% | OK |
| Motif Validation | 85 | 62 | 73% | >60% | OK |
| Synthesis Check | 62 | 58 | 94% | >90% | OK |

**Overall**: HEALTHY
**Yield**: 58/100 (58%) passed all stages
**Bottleneck**: None detected
**Recommendation**: On track for experimental validation
```

**Deliverable**: `/campaign-health` skill or `CampaignHealthTracker` class

---

### 3. Sample Outputs in Skills

**What's missing**: Skills don't show Claude what successful output looks like

**Why it matters**: Without examples, Claude may misinterpret results or not know when something went wrong.

**Target implementation** (add to each SKILL.md):
```markdown
## Sample Output

| Design | Expression | Confidence | Status |
|--------|------------|------------|--------|
| des_001 | 2.3 | 0.85 | PASS |
| des_002 | 1.1 | 0.72 | FAIL |
| des_003 | 3.1 | 0.91 | PASS |

**Interpretation**:
- Expression > 2.0: Good predicted activity
- Confidence > 0.8: High reliability
- Both conditions met → proceed to next stage
```

**Deliverable**: Update all existing SKILL.md files with sample outputs

---

### 4. Cross-Skill Workflow Awareness

**What's missing**: Skills don't reference each other with `related_skills`

**Why it matters**: Claude doesn't naturally chain skills in the right order without explicit hints.

**Target implementation** (add to SKILL.md frontmatter):
```yaml
---
name: decima-predict
description: Predict expression using DanioDecima model
related_skills:
  - jaspar-scan (run before to identify TFBSs in sequence)
  - decima-optimize (run after if expression is too low)
  - motif-validate (run after to check motif preservation)
next_steps:
  - If expression < 1.5 → use decima-optimize to improve
  - If expression > 2.0 → proceed to synthesis-check
  - If uncertain about motifs → use jaspar-scan first
---
```

**How it helps Claude chain skills automatically**:

Without cross-references (user must guide each step):
```
User: "Predict expression for this sequence"
Claude: [runs decima-predict] "Expression is 0.8"
User: "That's too low, can you optimize it?"
Claude: [runs decima-optimize]
User: "Now check if the motifs are preserved"
Claude: [runs motif-validate]
```

With cross-references (Claude chains automatically):
```
User: "Predict expression for this sequence"
Claude: [runs decima-predict] "Expression is 0.8 - this is below threshold.
        Based on related_skills, I'll run decima-optimize to improve it..."
        [runs decima-optimize] "New expression is 2.1.
        Now checking motif preservation..."
        [runs motif-validate] "All key motifs preserved. Ready for synthesis."
```

**Common workflow chains to document**:

| Workflow | Skill Chain |
|----------|-------------|
| **Design** | `random-sequence` → `decima-predict` → `decima-optimize` → `jaspar-scan` → `motif-validate` |
| **Analysis** | `de-analysis` → `atlas-search` → `promoter-extract` → `decima-predict` |
| **Validation** | `jaspar-scan` → `motif-validate` → `synthesis-check` |

Each skill should reference its neighbors in the chain via `related_skills` and `next_steps`.

**Deliverable**: Update SKILL.md frontmatter with `related_skills` and `next_steps`

---

## Priority Matrix

| Rank | Gap | Effort | Impact | Phase | Enables |
|------|-----|--------|--------|-------|---------|
| **1** | QC Framework | Medium | High | Prototype | Autonomous iteration decisions |
| **2** | Sample Outputs | Low | High | Prototype | Correct result interpretation |
| **3** | Cross-Skill Refs | Low | Medium | Prototype | Smoother multi-step workflows |
| **4** | Campaign Health | Medium | Medium | **Production** | Self-diagnosis, strategy adjustment |

---

## Implementation Roadmap

### Phase 1: QC Foundation (Week 1-2)

1. Create `src/agenticcre/sdk/qc.py`
   - Define `CREQualityMetrics` dataclass
   - Implement `compute_composite_score()`
   - Add threshold configuration

2. Integrate with existing validation agent
   - Wire QC metrics into design loop
   - Add pass/fail decisions based on composite score

### Phase 2: Skill Enhancement (Week 2-3)

1. Audit all existing SKILL.md files
2. Add sample outputs section to each
3. Add `related_skills` to frontmatter
4. Document decision points and thresholds

---

## Deferred to Production

### Campaign Health Assessment

**Status**: Deferred from prototype phase
**Rationale**: While campaign health tracking is valuable for production workflows, the prototype phase should focus on core functionality (QC framework, skill enhancement). Campaign health adds complexity that's better addressed once the basic pipeline is validated.

**When to implement**: After prototype demonstrates end-to-end CRE design capability

**Scope for production**:
1. Create `CampaignHealthTracker` class
2. Track pass rates at each pipeline stage
3. Generate health reports automatically
4. Add alerts for low pass rates
5. Yield estimation based on historical data

**Value**: Enables autonomous strategy adjustment mid-campaign, bottleneck detection, and resource planning for large-scale design runs.

---

## Success Metrics

### Prototype Phase

| Metric | Current | Target |
|--------|---------|--------|
| Autonomous iteration decisions | Manual | QC-driven |
| Result interpretation accuracy | Unknown | >90% correct |
| Multi-step workflow completion | Requires prompting | Self-directed |

### Production Phase (Future)

| Metric | Current | Target |
|--------|---------|--------|
| Campaign bottleneck detection | Manual | Automatic |
| Yield prediction accuracy | N/A | Within 20% of actual |
| Strategy auto-adjustment | N/A | Based on pass rates |

---

## Key Insight

> agenticCRE has great **reasoning infrastructure** (ReasoningTrace, hooks) but lacks the **domain-specific intelligence** (QC metrics, thresholds, examples) that enables truly autonomous decision-making.
>
> The protein-design-skills approach embeds this intelligence in documentation; agenticCRE should do the same for CRE design.

---

## Related Documents

- `docs/claude-designs-proteins-agent-architecture.md` - Full architecture comparison
- `docs/design/ORCHESTRATION_IMPLEMENTATION.md` - Existing orchestration docs
- `src/agenticcre/sdk/result.py` - ReasoningStep/Trace implementation
