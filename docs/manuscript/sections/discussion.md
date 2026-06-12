# Discussion

**Status.** Empty stub. The corresponding `discussion.tex` in the manuscript repo is empty.

**Target length.** ~300–500 words for Brief Communication.

## Outline (positioning-strategy-driven)

### What we showed

- A conversational framework for CRE design that elicits intent, plans, coordinates
  tools, and produces a reviewable, audit-trailed design (Fig 1).
- Plan quality is high against expert gold standard (Fig 2A — TBD).
- Reproducibility across runs is bounded and characterizable (Fig 2B — TBD).
- The framework is model-agnostic in a demonstrated sense: same target, two oracles,
  the agent adapts (Fig 2C — TBD).

### What this means

- **The interface is the stable contribution.** Oracles and optimizers will improve
  (DanioDecima → next-generation models; ISM → AdaLead, AdaBeam). The reasoning
  layer that decides *which* tool for *which* target is what persists.
- **Reasoning is the missing piece in CRE design.** Existing approaches (CRESTED,
  Gosai 2024) optimize sequences within a single oracle/objective/method choice.
  The biologist's contribution has historically been to make those choices — that is
  what AgenticCRE encodes and externalizes.
- **Human-in-the-loop is responsible agentic design.** The clarify-plan-review-launch
  loop keeps the biologist in the loop for high-stakes construct decisions. This is a
  feature, not an automation gap.

### Comparison to related work

- **CRESTED.** Sequence design within a fixed framework; no reasoning layer.
- **CRISPR-GPT, BioDiscoveryAgent.** Reasoning agents in adjacent biology problems;
  AgenticCRE applies the pattern to CRE design with a domain-specific knowledge harness.
- **Sequence optimization papers (gReLU, FastSeqProp, ISM benchmarks).** Provide tools;
  AgenticCRE provides orchestration over them.

### Limitations

- Plan-quality eval depends on expert agreement; gold standard is itself contested in
  novel cell types or non-canonical timepoints.
- LLM non-determinism is bounded but real; reproducibility eval (Fig 3C) characterizes
  this.
- Wet-lab validation is *out-of-scope* for this paper [if true] — claims are *in
  silico* and rest on oracle calibration.
- The framework requires substantial GPU compute for optimization; the agent itself is
  cheap.

### Forward-looking statements

- New oracles slot in (Borzoi-zebrafish, EvoScale, Enformer-2).
- New atlases slot in (next-generation Zebrahub, single-cell mammalian atlases).
- The skill / knowledge-harness layer is community-extensible — biologists encode
  priors as skills.
- Direct extension to other design problems with similar inverse-problem structure
  (synthetic promoters, UTRs, terminators).

## Sources

- `agenticCRE-manuscript/project-positioning-strategy.md`
- `agenticCRE/docs/strategy/agenticcre-competitive-roadmap-2026-05-02.md`

## TODOs

- [ ] First prose pass after Results §3 experiments are run.
- [ ] Decide whether to discuss wet-lab validation or explicitly defer it.
