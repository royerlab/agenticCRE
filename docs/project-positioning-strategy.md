# Project Positioning Strategy

## What the Contribution Actually Is (Restated Cleanly)

AgenticCRE is a conversational framework for computational CRE design with three layers:

- **Interface layer**: LLM reasoning engine (Opus 4.6) that elicits biological intent via clarifying dialogue, generates a reviewable design plan, and launches on approval
- **Coordination layer**: agent-as-coordinator that selects and orchestrates tools — oracle, optimizer, seed strategy, evaluation — from a curated toolkit
- **Knowledge harness**: domain-specific skills and priors (e.g., ATAC peaks carry specificity signal; ISM is the default optimizer; log-gap is the default objective) that constrain the agent's reasoning toward biologically grounded decisions

The key scientific claim is **model-agnostic, data-agnostic orchestration**: the framework remains valid as oracles (DanioDecima → future Enformer-zebrafish → EvoScale model), optimizers (ISM → AdaLead → AdaBeam), and atlases (Zebrahub → future single-cell atlases) improve over time. This is a claim about the interface being the stable contribution, not any specific model.

This is actually a stronger and more defensible framing than "our agent designs better sequences" — because it sidesteps the benchmark treadmill entirely.

## Agent Decision Quality Eval — Concrete Proposal

The interaction pattern (clarify → plan → review → launch) gives you a natural eval surface. Here are three eval types ordered by feasibility:

### Eval 1: Plan Quality Against Expert Gold Standard (Most Important)

For N=10–20 biological targets spanning diverse cell types and timepoints, have the agent generate a design plan. Evaluate plan quality on three axes against what you (the domain expert) would prescribe:

- Oracle selection appropriate for the organism/cell type?
- Objective function choice appropriate for the off-target structure?
- Seed strategy (random vs. ATAC-peak-guided) appropriate for the target accessibility profile?

Score each axis as correct/incorrect. Report accuracy. This is the direct analog of CRISPR-GPT's "Gene-editing Bench" and BioDiscoveryAgent's closed-loop improvement metric. It quantifies the reasoning layer's contribution without requiring wet-lab data.

### Eval 2: Clarifying Dialogue Quality

Given deliberately underspecified prompts (e.g., "design an enhancer for hindbrain"), measure: does the agent ask the biologically critical clarifying questions (which timepoint? how many off-targets are acceptable? what delivery system?)? Score question relevance and completeness. This eval is unique to the conversational framing and has no analog in existing CRE design papers — it would be novel in itself.

### Eval 3: Reproducibility Across Runs (N=10, Same Prompt)

Same prompt, 10 independent runs. Measure: plan consistency (are the same tools selected?), specificity ratio variance of final sequences, sequence-level similarity (edit distance distribution). This directly answers the reviewer concern about LLM non-determinism.

## The "Agnostic" Claim — How to Demonstrate It, Not Just Assert It

This is your strongest differentiator vs. CREsted, but a reviewer will demand evidence. The minimum demonstration is a two-oracle comparison:

Run the same biological target (MHB at 16 hpf) through the agent with (a) DanioDecima as oracle and (b) Enformer/Borzoi as oracle targeting the homologous human neural cell type. Show the agent selects the same objective function and optimizer, adapts the seed strategy appropriately to each atlas, and produces sequences with comparable predicted specificity. The agent's behavior is consistent; only the tool underneath changes. This directly demonstrates model-agnosticism and is a genuinely novel experiment.

## Figure Structure for Brief Communication (3 Figures)

Given the above, a natural three-figure structure emerges:

### Figure 1 — Framework Architecture and Interaction Design

Panel A: three-layer architecture diagram (interface → coordinator → toolkit). Panel B: example dialogue — underspecified prompt → clarifying questions → design plan → user approval → launch. This is the "Omega Fig 1" equivalent — the demonstration that the system exists and works.

### Figure 2 — Objective Function Benchmark (Existing Results)

The 8-objective benchmark at MHB 16 hpf with per-cell-type expression profiles. Log-gap as recommended default, CODA failure as negative result. This is already done and establishes that the knowledge harness is grounded in rigorous benchmarking.

### Figure 3 — Agent Decision Quality Eval + Cross-Oracle Demonstration

Panel A: plan quality scores across N targets (Eval 1 above). Panel B: two-oracle comparison demonstrating model-agnosticism. Panel C: reproducibility across 10 runs (Eval 3).

## One Remaining Structural Weakness to Flag

The "clarify → plan → review → launch" loop is compelling UX, but it creates a non-automatable component — the human review step. Nature Methods reviewers may ask: is this a scientific tool or a productivity tool? The answer is that the review step is a feature, not a bug — it keeps the biologist in the loop for high-stakes construct selection decisions. But you should make this argument explicitly in the paper, framing it as responsible agentic design rather than an incomplete automation.

---

*Open question: Does the eval structure above match what's currently feasible to implement in the next 4–6 weeks?*
