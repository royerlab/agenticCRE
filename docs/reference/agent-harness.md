# Agent harness: architecture, evaluation, and continuation guide

Verified 2026-11-17 against `origin/main` commit
`7cd987cea23638ac3a0d8ed67afb5dba98c93876`. This technical reference also serves
as the requested handoff to a new Claude Code session. Historical experiments
used their own frozen snapshots; current source must not be substituted for them.

## Answer to the figure question

**The four agents do not receive an identical knowledge harness.** AgenticCRE
combines shared scientific infrastructure and context with distinct instructions
and tool sets for an orchestrator and three specialists. Knowledge is distributed
across the orchestrator prompt, specialist prompts, tool descriptions, and
executable scientific defaults.

Suggested reply to the collaborator:

> Each agent receives guidance specific to its role, while all operate within a
> shared workflow and scientific environment. The orchestrator has coordination
> and design-policy instructions; the biologist, ML coordinator, and computational
> biologist have different domain instructions and scoped tools. The outer box
> represents the shared agenticCRE framework, rather than one identical prompt
> wrapped around all four agents.

Use **ML coordinator** or **computational designer** in the figure and manuscript.
`ai-ml-scientist-agent` is the implementation identifier, not the preferred public
role name.

## What is shared and what differs

| Layer | Contents | Distribution |
|---|---|---|
| Scientific environment | Checkpoints, atlases, genomic context, MCP implementations, numerical defaults and validation | Shared implementations; each role receives a scoped subset of tools |
| Common context and conventions | Organism/checkpoint facts, data-availability preflight, completion conventions | Supplied across the orchestrator and specialists |
| Domain/workflow guidance | Target grounding, objective choice, seed provenance, interpretation and reporting instructions | Distributed across distinct role prompts; some blocks reused |
| Execution controls | Tool permissions, execution profile, session routing, hooks and configured gates | Applied by the runtime; behavior depends on configuration |
| Coordination | Delegation, handoff files, revision and final report assembly | Primarily orchestrator instructions and shared report interfaces |

| Agent | Main role-specific guidance | Tool access and important qualification |
|---|---|---|
| Orchestrator | Interpret the request, clarify when configured, choose/communicate design policy, delegate, revise and assemble the final report | Has delegation/report access **and broad scientific MCP access**. Delegation is the intended workflow, not a prohibition on direct scientific calls. |
| Biologist | Ground target labels and stages, discover endogenous candidate sequences, retain biological and genomic provenance | Discovery and score-free label lookup tools; its declared role tool set excludes activity prediction and optimization. |
| ML coordinator | Score candidates and optimize using the task brief's starts, objectives and resource requirements; retain optimization provenance | Prediction and optimization tools. |
| Computational biologist | Inspect motifs, off-target activity, sequence naturalness/OOD evidence and per-candidate interpretation | Analysis and read-only prediction tools; its declared role tool set excludes optimization. |

The source of truth is [sdk_agents.py](../../src/agenticcre/sdk_agents.py):
`get_biologist_agent`, `get_ai_ml_scientist_agent`, `get_comp_biologist_agent`,
`get_orchestrator_prompt_for_sdk`, and their prompt/tool constants.
[agent.py](../../src/agenticcre/agent.py) assembles the prompts, appends shared
data-preflight context, configures tool access and installs runtime hooks.
[sdk/prompts.py](../../src/agenticcre/sdk/prompts.py) contains reusable policy and
domain-guidance blocks.

Do not describe every instruction as an enforced constraint. Objective-selection,
reasoning-recording and per-cell reporting instructions are behavioral guidance;
their presence does not prove compliance. Tool restrictions and explicit deny
hooks are implementation controls. The current runtime includes a headless
background-delegation guard and, when the interactive callback/gates are
configured, guards for clarification and design-plan approval. These controls do
not validate biological conclusions. Generic shell/file access also depends on
the execution profile; describe permission boundaries for the tested profile.

The `biologist`, `ai-ml-scientist`, `comp-biologist`, and `model-selection`
`SKILL.md` entries are currently `scaffold-pending-curation`.
[load_skill](../../src/agenticcre/skills/__init__.py) appends only entries marked
`production`; these four bodies are not injected. The active role guidance is
already embedded in the Python prompt builders. Do not imply that the existence
of a skill file proves it was loaded in an experiment.

## Recommended figure and manuscript wording

Label the outer enclosure **agenticCRE workflow and runtime**. Show an instruction
block inside each of the four agent boxes, and a shared scientific-tools/data
layer with role-dependent access. An outer label saying only "knowledge harness"
can obscure where the knowledge actually resides.

```mermaid
flowchart TB
    C[Shared organism context and data-availability information]
    O[Orchestrator: design policy and coordination guidance]
    B[Biologist: grounding and candidate-discovery guidance]
    M[ML coordinator: prediction and optimization guidance]
    V[Computational biologist: verification and interpretation guidance]
    S[Shared scientific tools, data and executable defaults]
    C --> O
    C --> B
    C --> M
    C --> V
    O -->|delegate and integrate| B
    O -->|delegate and integrate| M
    O -->|delegate and integrate| V
    O -->|scientific access available| S
    B -->|discovery subset| S
    M -->|prediction and optimization subset| S
    V -->|analysis and prediction subset| S
```

Suggested caption:

> A shared scientific backend and organism context support an orchestrator and
> three specialists. Each agent receives role-specific instructions and tool
> access for coordination, biological grounding, computational design, or
> interpretation. Domain knowledge is encoded in both these instructions and the
> scientific tool interfaces and defaults.

Suggested Methods wording:

> We use "agent harness" for the surrounding execution and coordination system,
> including instructions, tool access, handoff conventions and runtime controls.
> Domain guidance is distributed across agent-specific prompts and scientific
> tool interfaces; the four agents do not share an identical system prompt.

This defines the architecture without asserting that delegation improves decision
quality or that prompt guidance guarantees correct decisions.

## What is already on GitHub

All three evaluation contributions below are merged into `main`. Verify current
status with `gh pr view NUMBER --repo royerlab/agenticCRE` when resuming.

| Contribution | Pull request | Merge commit | Merge date (UTC) |
|---|---|---|---|
| Historical 18-run harness comparison | [#447](https://github.com/royerlab/agenticCRE/pull/447) | `de318709f8133a57233466be542cd6f648e193ac` | 2026-10-21 |
| Matched 24-session access study, validators, evidence and Results draft | [#496](https://github.com/royerlab/agenticCRE/pull/496) | `e317e6a81282201cc64fa5e5e7f309f31e2a3b31` | 2026-11-10 |
| Bounded replay reproducibility study and evidence | [#497](https://github.com/royerlab/agenticCRE/pull/497) | `9f82bd6dcebdb9c090f5eb22aadb9261a5c5c241` | 2026-11-10 |

The November 10 discussion correcting the interpretation of OFF's objective
selection was not a new experimental cohort. This guide records that correction
and the unresolved design choices. No new benchmark jobs are submitted by this
handoff. The main working checkout may lag GitHub and contain manuscript edits;
inspect it before updating, and use an isolated checkout for further work.

Start with these committed artifacts:

- [Historical pilot results](../../analysis/harness-comparison/20261008T210217Z-output-fixed-staged/results.csv)
  and [reproducibility summary](../../analysis/harness-comparison/20261008T210217Z-output-fixed-staged/reproducibility_summary.json).
- [Completed access-study executive summary](../../analysis/tool-access-evaluation/20261109/EXECUTIVE_SUMMARY.md),
  [claim scope](../../analysis/tool-access-evaluation/20261109/claim_scope.md),
  [reproduction instructions](../../analysis/tool-access-evaluation/20261109/reproduction.md),
  and [proposed Results text](../../analysis/tool-access-evaluation/20261109/manuscript_results.tex).
- [Reproducibility study](../../analysis/reproducibility-study/README.md).
- [Main decision-quality scoring specification](../manuscript/cre-designbench-scoring-spec.md).

The two newer studies include portable evidence archives and offline reanalysis.
That does not close every historical archive gap: the 18-run pilot's publication
manifest still marks its complete raw archive as external, and complete run4b
artifacts must not be assumed present simply because the newer archives are.

## Preserve the distinctions between results

| Evidence | Verified result and scope | Unsupported inference |
|---|---|---|
| 18-run pilot: P1/L3/Z3, two arms, three repeats | SDK-reported ON cost $193.73 versus OFF $17.38; strict supplemental adequacy 0/9 versus 1/9 | Equivalence, a general harness disadvantage, or attribution of the entire cost difference to coordination alone |
| 24-session access study: six tasks, two arms, two repeats | Strict passes 9/12 low-level API versus 8/12 API plus curated MCP tools; all 16 prediction/ranking sessions passed; 7/8 workflows produced and independently rescored optimized DNA | Benefit over raw packages, reduced human effort, broad reliability, or a three-role harness effect |
| Corrected bounded replay: three questions on one candidate panel, ten repeats each | All 120 tool requests hit replay; frozen parser accepted 15/30 answers, all with correct decisions; post-hoc extraction recovered 30/30 correct decisions; full numerical-contract passes remained 0/30 | Production workflow reproducibility or numerical reliability with normal calculation tools available |
| Existing 34-task human assessment | Separate BIO/DEC/VER decision-quality evaluation; use its own reviewed tables and denominator definitions | Treating its rubric pass rate as interchangeable with whole-answer computational or supplemental adequacy passes |

Both access-study arms already used agenticCRE's integrated backend. The curated
arm added an interface; it could still use the low-level API. The workflow prompts
supplied the target, starting DNA, objective and a one-round search limit, so they
did not test open-ended biological problem formulation. Preserve original
checker results and label schema sensitivities as post hoc; some strict failures
reflect requirements not fully specified in the public prompt. See claim scope
for the genuine payload-persistence failure and the separate reporting defects.

The replay agent had two replay tools and no Python, calculator, shell or files.
Its numerical failures must be interpreted under that restriction. The original
30-run draft for full production P1/L3/Z3 reproducibility remains unexecuted.

Recorded new-study API usage is $17.79089510 across access-study attempts/smokes
and both replay cohorts/smokes, plus one cancelled access-pilot attempt with
unknown actual cost. This excludes the historical $211.10275825 pilot total,
development/orchestrator charges and GPU monetary costs. These are recorded SDK
usage totals, not reconciled provider invoices. See the
[cost ledger](../../analysis/tool-access-evaluation/20261109/execution_cost_ledger.json).

## Correct the interpretation of "harness OFF"

`AgenticCREAgent(use_harness=False)` uses a baseline prompt and no role agents,
while retaining scientific MCP access, organism facts and scientific tool
implementations. The historical runner also matched an output contract and
configured a tool-only profile. OFF removes bundled prompt/delegation/reporting
structure; it does **not** remove every biological prior or the scientific
integration layer. Inspect [run_task.py](../../scripts/harness-comparison/run_task.py)
as well as the agent class when reproducing that experiment.

**Retract the claim that OFF independently rediscovered `log_gap`, epsilon 0.1.**
The frozen pilot MCP description recommended `log_gap` for specificity; the
optimizer defaulted to it; the underlying implementation supplied epsilon 0.1.
The exposed optimizer schema had no epsilon argument, and none of the nine OFF
traces supplied one. Some calls explicitly named the objective and some omitted
it. This establishes shared default exposure, not independent rediscovery or a
mechanism based on knowledge latent in the backbone.

Historical source evidence is in the frozen archive rooted at
`/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE-harness-comparison/20261008T210217Z-output-fixed-staged/snapshot/`:

- `src/agenticcre/mcp/optimization_server.py`, lines 186–191: objective description/default.
- `src/agenticcre/sdk/tools/decima_tools.py`, line 758: `objective_mode="log_gap"`.
- `src/agenticcre/tools/zebrafish_decima_tools.py`, line 782: `ratio_epsilon=0.1`.

The [published provenance](../../analysis/harness-comparison/20261008T210217Z-output-fixed-staged/provenance.json)
records the base commit **plus an uncommitted source patch and snapshot hash**.
The base commit alone is insufficient to recreate those runs. Current prompts
also differ from the frozen pilot, including seed/sweep instructions.

## Decisions for the next session

The user's stated contribution is making regulatory-genomics capabilities and
evidence usable by agents. A tooling-led framing is the working recommendation,
not a newly approved large experiment. Separate three questions:

1. **Integration:** the same generalist with underlying packages/documentation/data
   versus agenticCRE's integrated tools. Match resources and evaluate correct,
   verifiable computational deliverables within budget. The existing low-level
   API comparison is not this raw-package baseline.
2. **Additional guidance:** the same tools and execution structure with versus
   without a defined biological-guidance packet. Keep output requirements fixed;
   record defaults and tool-description exposure. Reused evidence can test
   objective choice, seed selection, per-target checks and evidence limitations
   cheaply before a smaller live-workflow experiment.
3. **Delegation:** a single agent versus delegated specialists with matched tools,
   guidance and resource limits. The historical bundle does not isolate this.

Do not remove data access only from one guidance arm or score one arm against
extra reporting requirements. For an objective-choice test, use neutral shared
tool descriptions and require explicit objective/epsilon choices in both arms;
otherwise the shared defaults may already answer the question. A new prompt,
schema, seed policy or implementation creates a new experimental version.

Unanswered alignment questions remain: which contribution leads the manuscript;
whether a cheaper single agent using the tools counts as a successful outcome;
submission target/date; further API/GPU budget; and availability of any small
additional expert review. Do not interpret the prior handoff's proposed full
factorial as an instruction to launch it.

Before another paid cohort, make output contracts explicit, preserve durable
scientific payloads, enforce the intended aggregate optimization-attempt limit,
validate the scorer with correct and deliberately incorrect examples, and freeze
the protocol. Keep human biological-judgment assessment separate from executable
checks of arithmetic, provenance and computational completion.

## Interpretation and literature cautions to carry forward

- A within-model matched ablation can identify an effect for that model. A second
  backbone tests generalization and interactions; it is not inherently required
  to remove a model confound when the model is held fixed.
- Nonsignificance is not equivalence. Define a meaningful difference and report
  uncertainty. Repeated ratings of one trace are not independent tasks; analysis
  must respect task/run/item/reviewer structure as appropriate.
- Different DNA sequences do not establish unstable decisions. Measure target,
  objective, supported outcome, errors and cost separately from sequence identity.
- Auditability, constraint enforcement and calibration require their own
  measurements; a null quality result does not establish them automatically.
- Existing human marks can validate overlapping judge dimensions, but cannot be
  transferred to different traces or instruments. An automated computational
  checker and an LLM biological judge need different validation procedures.
- The earlier full-study cost estimate was too low: 34 tasks × 3 repeats ×
  $18–27 is **$1,836–2,754 for the ON arm alone**, before another backbone or arm.
- [Paper2Agent](https://www.nature.com/articles/s41586-026-11044-y) supplies a relevant
  repository-access baseline. [ScienceAgentBench](https://arxiv.org/html/2410.05080v3)
  separates executable outcomes and supplementary rubric evaluation; its main
  results use best-of-three, with means/SDs also reported. The
  [Agentic Benchmark Checklist](https://arxiv.org/html/2507.02825v5) recommends
  evaluating judge accuracy and benchmark validity; do not attribute the prior
  handoff's specific preregistration mandate to these sources without support.
- SpatialAgent's precise ablation claims were not fully verified from accessible
  full text. FlowBench's quoted 44–57% concerns toolchain inference, not overall
  scientific completion. The [Corpas revision deposit](https://zenodo.org/records/21710394)
  revises earlier mechanistic claims; do not cite the first abstract as settled
  evidence that execution or retrieval generally causes better/worse science.

## Resume safely

Read this guide, the three study READMEs, and [limitations.md](../limitations.md).
Inspect `git status` and current GitHub PR state before editing. Preserve unrelated
manuscript and figure changes. Use a fresh worktree based on current main for
implementation; locate and verify the frozen snapshot for any historical replay.
First resolve the manuscript claim and experimental contrast, then implement the
smallest matched test that can support or refute it. Preserve earlier verdicts
and raw evidence when introducing a corrected scorer or protocol.
