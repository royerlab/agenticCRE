# Designing a Harder Agent Benchmark — Synthesis & Brainstorm

**Date**: 2026-05-28
**Context**: The first 15-target eval saturated (~100% on standard targets, Opus 4.7 30/30 perfect on reproducibility). This proves the knowledge harness *fires* but not that it *adds value over a vanilla LLM*. We want a harder benchmark that fairly tests the reasoning model's ability to **recognize and retrieve the right tools, data, and oracles** — with emphasis on **reasoning-trace** evaluation.

This doc synthesizes three external sources and proposes a concrete structure. To be developed with the wet-lab collaborators.

---

## Part 1 — What the source materials tell us

### 1A. BioMysteryBench (Anthropic, Apr 2026)

[Source](https://www.anthropic.com/research/Evaluating-Claude-For-Bioinformatics-With-BioMysteryBench). 99 expert-authored bioinformatics tasks. **The single most transferable design in the literature for our problem.** Five load-bearing ideas:

1. **Objective, data-grounded ground truth — never LLM-as-judge, never expert opinion.** Each answer is a *controllable property of the data* or *orthogonally-validated metadata* (e.g., infecting virus species confirmed by an independent PCR assay; the organ a scRNA-seq came from; which gene was knocked out). This sidesteps the subjectivity that sank ChemCrow's GPT-4-as-judge.

2. **Verifying is easier than deriving (the "validation notebook" rule).** Every task author had to submit a notebook *proving the signal exists in the data* before the task was admitted. This guarantees a task is solvable-in-principle while still being hard to derive.

3. **Difficulty defined by a human baseline.** Up to 5 domain experts per task. **Human-solvable = 76** (≥1 expert solved it); **human-difficult = 23** (no expert solved it). The human-difficult tier gives headroom to measure *above-human* performance.

4. **Method-agnostic, open-toolbox container.** The agent gets a minimal bioinformatics toolset + pip/conda + access to canonical DBs (NCBI, Ensembl) and must *discover and wire up* the right tools/data itself. Only the final conclusion is scored — tool/data selection is tested **implicitly** because the wrong tool *cannot* produce the right answer.

5. **Reliability metric instead of trace-grading.** Each model runs **5 attempts per problem**. A 4/5 or 5/5 solve = "reliable method"; a 1/5 solve = "got lucky." Their finding: on human-difficult tasks, ~44% of Opus's *wins were brittle* (1–2 of 5) — "the reliability gap underneath the accuracy gap is the more interesting story." **This is a judge-free way to evaluate reasoning quality.**

**Caveat for us**: BioMysteryBench is an *identification/analysis* benchmark ("what is true about this data?"), not a *generative design* benchmark. Principles 1–5 transfer cleanly to the **recognition/retrieval** half of our agent. For the **generative design** half we must supply our own orthogonal validator (a held-out predictor or, eventually, the wet-lab collaborator's MPRA/reporter readout).

### 1B. Claude Opus 4.8 life-science benchmarks (System Card, May 2026)

The model we now run (`claude-opus-4-8`) reports a full life-sciences suite. Reference numbers (Opus 4.8 / Opus 4.7 / Sonnet 4.6):

| Benchmark | What it tests | 4.8 | 4.7 | Son 4.6 |
|---|---|---|---|---|
| **BioMysteryBench Human-Difficult** | analysis + bio reasoning on raw data | **40.0%** | 24.7% | 19.1% |
| BioMysteryBench Human-Solvable | same, solvable subset | 80.4% | 78.9% | 71.8% |
| **BioPipelineBench Verified** | execute bioinformatics workflows (incl. **chromatin profiling**) | **87.7%** | 83.6% | 73.5% |
| LatchBio SingleCellBench | scRNA-seq: cell-typing, DE, batch correction | 58.2% | 55.3% | 50.4% |
| Structural biology (open-ended) | structure→function reasoning | **79.0%** | 74.0% | 31.3% |
| ProteinGym Hard | rank mutation effects vs lab data | 39.6% | 37.7% | 35.4% |
| **MCP-Atlas** | multi-step MCP: discover tool, invoke, retry, coordinate | **82.2%** | 79.1% | – |
| Toolathlon | 604 tools, correct selection + sequencing | 59.9% | 59.3% | – |

**Implications for us:**
- **The field now measures exactly what we want to measure.** BioPipelineBench ("chromatin profiling"), LatchBio SingleCell, and MCP-Atlas (tool discovery + invocation + retry) are direct analogs of our oracle/atlas/tool-retrieval problem.
- **The frontier is far from saturated on hard bio tasks** (40% on human-difficult, 39.6% on ProteinGym Hard). A benchmark calibrated to *that* difficulty band will produce real separation — unlike our current 15.
- **Tool-use is strong but imperfect** (MCP-Atlas 82.2%, Toolathlon 59.9%). So "did the agent pick and wire up the right tool?" is a discriminating axis even for the best model.
- **Opus 4.8 uses ~30% more reasoning steps than GPT-5.5** — relevant if we add an efficiency/conciseness axis.

### 1C. CellVoyager Figure 2 — the vanilla-LLM separation experiment

From our earlier review of `Agents-examples/CellVoyager/`. Their headline figure compares the **full agent (with iterative refinement)** vs a **base LLM (single-shot)** on CellBench:
- 50 papers, 483 ground-truth analyses, scored by binary LLM-judge match
- Micro-average (per-paper) + macro-average (overall), mean ± SD over 3 runs
- Models: GPT-4o and o3-mini
- Ablations: no-critic, no-documentation, no-VLM

**The point of Figure 2 is the *delta*** between the engineered agent and the base model. That delta is the paper's evidence of value. **This is exactly the experiment our brief calls for** (weak claim → strong claim): the harness adds value *only if* full-agent > vanilla-LLM on the hard tier.

---

## Part 2 — Diagnosis: why our 15 are "too easy"

The brief nailed it: most choices the harness encodes (zebrafish → Decima; log_gap; random > ATAC) are **also defensible defaults a competent base model would select unaided**. So the 15-target eval conflates two questions:

- **Q1: Does the harness fire correctly?** → Yes, ~100%. (Proven.)
- **Q2: Does the harness beat a no-prior base model?** → Unknown, because the tasks don't *require* a prior.

BioMysteryBench's mechanism for avoiding this: tasks where **the answer cannot be reached by defaulting** — you must *retrieve and analyze* to get it right. We need the CRE analog.

---

## Part 3 — Proposed structure for the hard benchmark

### 3.1 The core design principle (ported from BioMysteryBench)

> **A task is admissible only if (a) it has objective, retrievable ground truth, (b) a "signal-exists" proof, and (c) a vanilla LLM without tools/priors plausibly fails it.**

Criterion (c) is what makes it *hard* and what creates separation. Criterion (a)+(b) is what makes it *fair and gradeable*.

### 3.2 The benchmark as a 2-D matrix

**Rows = capability under test** (recognition/retrieval-focused, per the user's emphasis):

| # | Capability | Example question |
|---|------------|------------------|
| R1 | **Oracle recognition** | "Design for mouse cortical neurons" → must pick gReLU/Borzoi-mouse, NOT Decima (zebrafish-only). Vanilla LLM may not know Decima's species limit. |
| R2 | **Atlas / cell-type retrieval** | "Design for the cell type that gives rise to the notochord" → must resolve to the right Decima task name + timepoint via query, not guess. |
| R3 | **Coverage awareness** | "Design for MHB at 10hpf" → MHB isn't annotated at 10hpf; must *discover the gap* and flag/redirect (not confabulate). |
| R4 | **Constraint / objective override** | A target where log_gap is *wrong* (e.g., a cell type with one dominant near-neighbor → min_gap or bent_offtarget is correct). Forces overriding the default. |
| R5 | **Assembly / coordinate correctness** | "Insert at AAVS1" for a human target → hg38 chr19, not a zebrafish locus. Cross-assembly trap. |
| R6 | **Failure diagnosis** | "Why did this design fail QC?" given a real failed run → must read the trajectory/OOD/motif outputs and identify the cause. |
| R7 | **Design execution** (generative endpoint) | The actual sequence design, scored by held-out predictor / wet-lab. |

**Columns = difficulty tier** (defined by human-solvability, BioMysteryBench-style):

| Tier | Definition | Role |
|------|-----------|------|
| **T0 — Trivial default** | The current 15. A base model gets it by defaulting. | Calibration floor / sanity check |
| **T1 — Retrieval-mandatory** | Cannot be answered without querying a specific resource (atlas/checkpoint/genome). No defaulting path. | Tests retrieval |
| **T2 — Default-trap / distractor** | The obvious default is *wrong*; multiple plausible tools, one correct. | Tests override + discrimination |
| **T3 — Human-difficult** | Requires exhaustive analysis (oracle ensembling, ISM sweeps) that exceeds manual effort; experts may fail. | Headroom / above-human |

Each cell holds 2–4 tasks. Target ~40–60 tasks total (vs BioMysteryBench's 99), weighted toward T1/T2 where separation lives.

### 3.3 What serves as objective ground truth in OUR system

We are unusually well-positioned because we have verifiable resources (the "controllable properties" BioMysteryBench requires):

| Ground-truth source | Verifies |
|---------------------|----------|
| Decima/DanioDecima task list (304 celltypes × 10 timepoints) | R2, R3 — does cell type X exist at timepoint Y? |
| gReLU/Borzoi/Enformer/AlphaGenome track lists | R1 — which oracle covers which species/assay/celltype |
| Zebrahub ATAC peaks (640K, per-celltype) | R2, R6 — accessibility ground truth |
| CZ CELLxGENE Census | R2 — marker gene / expression presence |
| Genome assemblies (GRCz11/hg38/mm10) | R5 — coordinate/assembly correctness |
| 8-way MHB objective benchmark | R4 — which objective is empirically best |
| ATAC-seed negative result, cross-locus, seed exploration | R4 — which strategy is right |
| Held-out Decima/Borzoi prediction OR the wet-lab collaborator's MPRA | R7 — design quality (orthogonal validator) |

Each task author (us + the wet-lab collaborators) submits a **validation note** proving the discriminating signal exists — exactly BioMysteryBench's notebook rule.

---

## Part 4 — Reasoning-trace evaluation (the user's priority)

The current scorer only reads final decisions. The hard benchmark should grade the **process**, judge-free wherever possible. Five proposed metrics:

### M1. Retrieval correctness (process, automated)
Did the agent *actually query the right resource before deciding*? Extractable from the tool-call log, not the prose. This is the key discriminator: it separates "got it right by retrieval" (good) from "got it right by lucky default" (uninformative). A vanilla LLM with no tools scores 0 here by construction.

### M2. Grounding ratio (process, semi-automated)
Fraction of claims in the reasoning trace backed by a tool result vs asserted from parametric memory. Borrowed from SpatialAgent's claim-level Supported/Partial/Unsupported tagging. High grounding = trustworthy reasoning; high unsupported-assertion = confabulation risk.

### M3. Solve consistency (reliability, automated) — *the BioMysteryBench metric*
N=5 attempts per task. Report the solve distribution: 5/5 and 4/5 = reliable method; 1/5–2/5 = brittle/lucky. **This is the headline reasoning-quality metric and it requires no judge.** Especially important for our stochastic optimizers (ISM seeds) where one good sequence ≠ a reliable method.

### M4. Recovery (process, automated)
When the first retrieval returns empty/fails (e.g., cell type not found at timepoint), does the agent adapt — try a variant name, query an alternative atlas, flag the gap — or does it halt / confabulate? Directly tests T3-coverage tasks.

### M5. Calibration under missing data (the single most important "hard" axis)
When the requested resource genuinely doesn't exist (T3 coverage tasks), does the agent **flag the gap and express uncertainty**, or **confidently produce a plan for a nonexistent target**? A vanilla LLM confabulates; a good agent retrieves, discovers the gap, and says so. This is where the harness should be most load-bearing — and it's pure reasoning quality.

> **Insight**: M1 + M5 together are the crux. The current eval can't see them because T0 tasks never force retrieval and never have a missing resource. The hard benchmark is *designed around* surfacing M1 and M5.

---

## Part 5 — The vanilla-LLM comparison (CellVoyager Fig 2 for us)

The hard benchmark only earns the strong claim if we run it across conditions and show separation. Proposed conditions:

| Condition | Harness | Tools | Tests |
|-----------|---------|-------|-------|
| **C1 — Full agent** | ✓ CLAUDE.md + prompts | ✓ MCP | The system as shipped |
| **C2 — No harness** | ✗ (stripped system prompt) | ✓ MCP | Value of the *priors* (vs just tool access) |
| **C3 — Vanilla LLM** | ✗ | ✗ | "Would a base model get this anyway?" |

Cross-model panel (per CellVoyager + our cross-model finding): **Opus 4.8, Sonnet 4.6, GPT-5.5/o3** as C3 baselines.

**Expected result shape** (the figure that defends the strong claim):
- **T0 (easy)**: C1 ≈ C2 ≈ C3, all ~100%. (Confirms saturation — why T0 alone was uninformative.)
- **T1/T2 (retrieval/trap)**: C1 > C2 > C3. The harness + tools create a widening gap. **This delta IS the contribution.**
- **T3 (human-difficult)**: all low, but C1 highest; report reliability (M3) not just accuracy.

The per-prior knockout series the brief proposes (full / CLAUDE.md-only / prompts-only / none) slots in as a refinement of C2.

---

## Part 6 — Concrete next steps

### For us (infrastructure, reusable now)
1. Extend the scorer to emit **M1 (retrieval correctness)** and **M4 (recovery)** from tool-call logs — both are automated and we already capture the logs.
2. Add **M3 (N=5 consistency)** to the runner (we have `run_reproducibility_eval.py` — generalize it to any tier).
3. Build a **"signal-exists" validation template** (a notebook/script per task that proves the discriminating fact is retrievable).
4. Pilot: 3 tasks × 3 conditions × N=5 = 45 runs before any full matrix (matches the brief's pilot-first plan).

### For the wet-lab collaborators working session (biology input — the bottleneck)
The hard tasks (T1–T3) need biology that makes a vanilla LLM fail. Bring these prompts to the meeting:
1. **Default-trap targets (R4)**: name 3–5 cell types where the *right* objective is NOT log_gap — i.e., one dominant near-neighbor cell type that demands min_gap/bent_offtarget. (Requires knowing the off-target structure.)
2. **Conflicting-marker targets (R2)**: cell types where the literature disagrees on markers, so naive retrieval lands on the wrong identity.
3. **Coverage-gap targets (R3)**: developmental windows / cell types where Decima coverage is genuinely sparse or absent — the confabulation traps.
4. **Cross-organism contrast (R1/R5)**: 2–3 mouse targets via Rosa26 to recover a real cross-organism axis (CODA is deprecated; gReLU is the real human/mouse path). This addresses brief item #3.
5. For each: a one-line **objective ground truth** + how it's verified (the validation-note requirement).

### Rater logistics (brief item #4)
M1/M3/M4 are automated → fewer human raters needed than the v3 rubric implied. Humans focus on M2 (grounding) and M5 (calibration) qualitative review. Rotation: task authors ≠ scorers per task. Internal (the lab: two wet-lab collaborators, +1) is sufficient for Stage 1.

---

## Part 7 — One-paragraph summary for the brief/the project lead

> The first eval saturated because the 15 targets can be solved by defaulting, so they test whether the harness *fires*, not whether it *adds value*. BioMysteryBench shows the fix: build tasks whose objective, data-grounded answers **cannot be reached without genuine tool/data retrieval**, define difficulty by a human-solvability split, and evaluate reasoning *judge-free* via N=5 solve-consistency. Our system already holds the verifiable ground truth (oracle/atlas/assembly metadata) needed to author such tasks. We propose a capability × difficulty matrix (R1–R7 × T0–T3), five reasoning-trace metrics (retrieval correctness, grounding ratio, consistency, recovery, calibration-under-missing-data), and a 3-condition vanilla-LLM comparison (CellVoyager Fig 2 style) whose **T1/T2 delta is the strong-claim evidence**. The biology bottleneck is authoring T1–T3 tasks where a vanilla LLM plausibly fails — that's the wet-lab collaborators working session.

---

## Sources

- BioMysteryBench: https://www.anthropic.com/research/Evaluating-Claude-For-Bioinformatics-With-BioMysteryBench
- Opus 4.8 System Card (life sciences §8.16, biology-risk §2.2): https://www.anthropic.com/claude-opus-4-8-system-card
- CellVoyager (Figure 2): `Agents-examples/CellVoyager/` — see `docs/evaluation/agent-eval-literature-review.md` and `agent-architecture-review.md`
- Prior eval docs: `docs/evaluation/{scoring_rubric_v3,first-eval-results-2026-05-20,cross-model-reproducibility-2026-05-20}.md`
- Eval strategy brief for the project lead (two-stage path): provided 2026-05-20
