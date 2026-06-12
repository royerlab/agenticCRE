# Introduction

**Status.** Outline (8 bullets) in `main.tex`. Not yet drafted as prose.

**Target length.** ~500–700 words for Brief Communication.

## Outline (carrying over from main.tex)

1. **Biologist's way of designing DNA.** Brief history of regulatory sequence design;
   utility in drug delivery, cell therapy, gene therapeutics.
2. **AI/ML way of designing DNA.** Surge of sequence-to-function models — short-range
   (Malinois, Gosai 2024) and long-range (Enformer, Borzoi, Decima).
3. **The inverse problem.** Predicting expression from sequence is solved at the
   forward direction; designing a sequence with desired expression is not. Mention
   FastSeqProp, ISM (gReLU).
4. **The gap.** Disconnect between AI-driven and biologically-grounded design.
   Regulatory sequence design is inherently a *reasoning* process for biologists.
5. **AI agents and chain-of-thought.** Agents perform tasks at scale with reasoning.
6. **Define "Agent" for this problem.** *Agents are just models that use Tools*
   (Barry Zhang). Why an Agent rather than a workflow? Workflows go obsolete; Agents
   encode the *way of thinking* — independent of any specific dataset, tool, or LLM
   version.
7. **The benefit of an Agent for CRE design.** Forward-looking: emerging tools,
   datasets, and oracles slot in over time.
8. **Project introduction.** Goals and main takeaways.

## Source materials in agenticCRE/

- `docs/strategy/agenticcre-competitive-roadmap-2026-05-02.md` — competitive landscape
  and the agnostic claim
- `docs/research/objective-function-lit-search.md` — references for sequence design
  literature
- `docs/architecture/sdk-architecture.md` — what the agent actually does
- `agenticCRE-manuscript/project-positioning-strategy.md` — the cleaner positioning
  argument (esp. the three-layer framing)

## Drafting notes

- Bullet 6 (workflow vs. Agent) is the most important argument — this is the
  positioning that makes the paper distinct from CRESTED, gosai2024, etc.
- The intro should land on **model-agnostic, data-agnostic orchestration** as the
  scientific claim, foreshadowing the cross-oracle demo in Fig 3.
- Keep the *reasoning-as-stable-contribution* framing — it sidesteps the benchmark
  treadmill.

## TODOs

- [ ] Confirm key citations: Decima, Borzoi, Enformer, Malinois/Gosai, gReLU,
  FastSeqProp, ISM (Stark 2014), CRISPR-GPT, BioDiscoveryAgent, CRESTED.
- [ ] Audit Paperpile (`paperpile.bib`) for missing entries; flag in manuscript repo
  to add.
- [ ] First prose pass once outline is approved by PI.
