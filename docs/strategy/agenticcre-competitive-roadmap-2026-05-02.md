# AgenticCRE Competitive Roadmap

Generated: 2026-05-02

## North-star goal

Make AgenticCRE the strongest scientific agent for regulatory sequence design by combining:

1. **Claude Agent SDK + MCP** interactive orchestration
2. **HPC-backed sequence optimization** with Decima/gReLU/Borzoi/MPRA models
3. **Benchmark-grounded design decisions**
4. **Artifact-first reporting and verification**
5. **Human-in-the-loop scientific review**

The target is not only “the agent can run tools,” but:

> Given a biological intent, AgenticCRE asks critical clarifying questions, proposes a justified design plan, launches reproducible GPU-backed optimization, evaluates candidates with expression/specificity/naturalness/motif/synthesis metrics, and returns a paper-ready design report plus an adversarial verification report.

---

## Strategic diagnosis

### What already makes AgenticCRE competitive

- Real CRE sequence-design loop rather than generic analysis.
- Decima/DanioDecima support for zebrafish.
- gReLU/Borzoi/Census support on recent branches/`origin/main` expands human/mouse path.
- Claude Agent SDK + MCP architecture is modern and maintainable.
- SLURM routing is a major advantage over in-process scientific agents.
- Objective-function and seed/Pareto benchmarks provide credible design defaults.
- Polygraph/OOD validation adds trustworthiness.
- Multi-seed ISM viewer is domain-specific UX that examples do not have.

### What prevents it from looking best-in-class

- Natural-language runs do not yet consistently inherit validated `SKILL.md` recipes.
- End-of-run outputs are not consistently paper-ready.
- QC is not centralized enough for autonomous iteration decisions.
- Campaign memory is file/folder-based rather than queryable.
- Literature/web grounding is weaker than PaperQA/SpatialAgent.
- Repo/worktree sprawl obscures the canonical current state.

---

## Architecture stance

### Keep

- Claude Agent SDK for the primary interactive agent.
- MCP servers as the tool protocol boundary.
- SLURM/direct execution router.
- Typed `DesignResult` and `ReasoningTrace`.
- Domain-specific terminal UI / ISM viewer.

### Add

- Skill matcher.
- Structured observation log.
- Report and verification synthesis MCP server.
- Campaign run database.
- QC framework.
- Literature/citation retrieval.
- Cost reporting.
- Optional deterministic campaign engine for AutoDesign-style long loops.

### Avoid

- Full LangGraph rewrite.
- Tag-based `<act>` parsing for the main loop.
- In-process-only execution for GPU tools.
- Framework churn before E2E reliability.

---

## P0 — Stabilize and productize current AgenticCRE

Timeline: 1–3 weeks.

### P0.1 Clean repo state before new work

Actions:

1. Create or switch to a clean up-to-date `origin/main` worktree.
2. Preserve current analysis docs from this branch.
3. Re-run worktree status and close/remove merged branches only after user confirmation.
4. Decide fate of `spatialagent-inspired` and `peaks-parts-list`.

Success criteria:

- canonical development branch is within 0–2 commits of `origin/main`
- no architectural work starts from stale checkout
- open PR #101 resolved or explicitly parked

### P0.2 Merge/adapt SpatialAgent-inspired substrate

Use `agenticCRE-spatialagent-inspired` as implementation source.

Deliverables:

- `src/agenticcre/skills_loader.py`
- skill matching in `AgenticCREAgent._build_options(goal)`
- `observation_log.jsonl` in `FileLoggingHooks`
- `src/agenticcre/mcp/synthesis_server.py`
  - `report_subagent`
  - `verification_subagent`
- tests for all above

Success criteria:

- free-text prompt “Design an MHB enhancer at 16hpf” injects `cre-design` or `decima-optimize` workflow
- final run creates `design_report.md`
- verification tool returns `ACCEPT`, `REVISE`, or `MAJOR REVISION`
- no regression in existing agent/hooks/MCP tests

### P0.3 Implement central QC framework

Create `src/agenticcre/sdk/qc.py`.

Minimum metrics:

- target expression
- log-gap / ratio specificity
- off-target profile thresholds: count above 25%, 50%, 100% of target
- Polygraph naturalness
- GC content
- homopolymers/repeats
- motif plausibility / expected TF hits
- synthesis complexity

Minimum output:

```python
CREQualityReport(
    overall_status="PASS|WARN|FAIL",
    composite_score=0.0-1.0,
    metrics={...},
    blocking_issues=[...],
    recommendations=[...],
)
```

Success criteria:

- validation specialist uses QC report, not ad hoc prose
- report_subagent includes QC table
- agent can decide whether to re-run optimization based on QC thresholds

### P0.4 Canonical E2E demo

Build one reproducible demonstration:

```bash
agenticcre stream "Design a midbrain-hindbrain-boundary enhancer at 16hpf with 3 seeds"
```

Expected artifacts:

- trajectory CSV per seed
- final selected sequence FASTA
- score JSON
- motif report
- Polygraph/OOD report
- `design_report.md`
- `verification_report.md`
- replay command for viewer

Success criteria:

- runs on H200/H100 from clean main
- no manual path edits
- produces final report without manual writing
- user can replay with one command

### P0.5 Update skills with examples and cross-skill references

Actions:

- add `triggers:` to frontmatter
- add `related_skills:` and `next_steps:`
- add sample outputs and interpretation guide
- ensure no `!\`command\`` prefetch patterns remain

Success criteria:

- skill matcher has better recall
- user can read any skill and know expected output
- report_subagent can cite which workflow template was used

---

## P1 — Match or exceed example-agent polish

Timeline: 1–2 months.

### P1.1 Campaign database / memory

Use SQLite or DuckDB.

Tables:

- `runs`
- `tool_calls`
- `candidates`
- `trajectories`
- `qc_reports`
- `motifs`
- `artifacts`
- `benchmarks`

Why: folders/CSVs are not enough once AutoDesign, seed sweeps, and multi-organism support scale.

Success criteria:

- query “show all MHB 16hpf runs with log_gap > 1.0 and naturalness > 0.5”
- report generation reads from database + artifacts
- campaign dashboard can be built later

### P1.2 Deterministic campaign layer

Do not replace the SDK agent. Add a workflow engine for long campaigns:

```text
screen seeds → select diverse candidates → full optimize → QC → motif/OOD → report → decide next batch
```

This can be a small Python state machine, Prefect-like script, or optional LangGraph-style deterministic graph. The key is reproducibility, not agent freedom.

Success criteria:

- AutoDesign V4 Phase 1/2 can run without fragile shell glue
- each state writes structured records to campaign DB
- LLM only makes bounded decisions with structured inputs

### P1.3 Literature and web grounding

Integrate PaperQA-style local literature RAG or a lightweight wrapper around PaperQA2.

Use cases:

- motif interpretation: “Are Sox/TCF/ETS plausible for MHB?”
- celltype marker validation
- organism transfer claims
- objective-function justification

Success criteria:

- final design report includes citations for biological claims
- literature retrieval is cached per target/celltype/TF
- hallucinated TF claims are flagged by verification_subagent

### P1.4 Figure interpretation

Add optional vision-LMM interpretation for:

- trajectory plots
- target/background scatter
- Pareto fronts
- motif plots
- celltype expression profiles

Success criteria:

- figure descriptions are appended to observation log
- report_subagent incorporates figure interpretations
- agent can react to plateau/off-target patterns visible in plots

### P1.5 Cost and resource reporting

Add:

- LLM cost summary from SDK `ResultMessage`
- SLURM resource audit suggestions via `seff`
- per-campaign estimated GPU-hours and API cost

Success criteria:

- every report includes compute/API cost
- resource recommendations update after jobs

### P1.6 Benchmark suite

Benchmark across:

- random seeds
- endogenous seeds
- ATAC peak seeds
- parts-list marker peaks
- hand-tuned ISM
- AutoDesign strategies
- gReLU/Borzoi human/mouse tasks

Metrics:

- target expression
- log-gap
- off-target threshold profile
- naturalness
- motif plausibility
- synthesis complexity
- runtime/GPU-hours
- reproducibility across LLM seeds/models

Success criteria:

- one command regenerates benchmark table
- benchmark drives default strategy choices

---

## P2 — Surpass current scientific-agent examples

Timeline: 2–6 months.

### P2.1 Active-learning / wet-lab feedback loop

Design for future MPRA or in vivo validation:

```text
predict → optimize → synthesize/test → ingest wet-lab results → retrain/calibrate → redesign
```

This is the strongest path to surpass paper/demo agents because it closes the empirical loop.

### P2.2 Multi-oracle regulatory design

Support side-by-side or ensemble objectives:

- DanioDecima
- Borzoi-human/mouse
- MPRA-Gosai
- ATAC-CATlas
- future Enformer/AlphaGenome-like models

Use the agent to choose oracle based on organism, celltype, assay, and insertion site.

### P2.3 Adaptive optimization

Implement LLM-bounded interventions:

- switch objective at round 25/50/75
- adjust epsilon
- change seed basin
- preserve motifs while improving expression
- stop early if plateaued

LLM should operate on structured trajectory summaries, not raw blind prompts.

### P2.4 Public/demo-grade interface

Options:

- Streamlit dashboard inspired by CellVoyager
- notebook export mode
- static HTML report per design campaign
- terminal-first mode remains for HPC

Success criteria:

- a reviewer/user can run a demo without reading source code
- outputs are attractive enough for talks/papers

### P2.5 Multi-model orchestration backend

Keep SDK as primary, but enable experiments with:

- Claude
- GPT
- Gemini
- local HPC models

Purpose: demonstrate robustness of the orchestration strategy and reduce vendor lock-in.

---

## Suggested paper/evaluation framing

Use three figures:

### Figure 1 — AgenticCRE architecture and interaction

Show:

- user intent → clarification → plan → approval → execution
- Claude Agent SDK + MCP + SLURM
- specialists
- report/verification outputs

### Figure 2 — Benchmark-grounded design defaults

Use existing MHB objective-function benchmark, Pareto/seed analysis, ATAC negative result, Polygraph naturalness.

Claim: agent decisions are grounded in systematic computational evidence.

### Figure 3 — Agent decision quality and reproducibility

Evaluate:

- plan quality against expert gold standard
- clarifying question quality on underspecified prompts
- reproducibility across 10 runs
- final design benchmark vs baselines

---

## Concrete next 10 tasks

1. Create clean `origin/main` worktree or rebase current worktree.
2. Preserve current analysis docs.
3. Merge/adapt `spatialagent-inspired` P0 pieces.
4. Add synthesis server to MCP configs and allowed tools.
5. Implement `qc.py` minimal composite report.
6. Update `cre-design`, `decima-optimize`, `sequence-validation`, `polygraph-score` skills with examples/triggers.
7. Run clean MHB 3-seed E2E on GPU.
8. Generate design + verification reports from that run.
9. Add campaign DB minimal schema and write MHB run into it.
10. Re-run worktree status; close/park stale branches.

---

## Success definition

AgenticCRE is competitive with Virtual Lab / CellVoyager / SpatialAgent when a fresh user can run one command and receive:

- a biologically justified design plan
- live progress visualization
- optimized sequences
- quantitative expression/specificity/OOD/QC metrics
- motif/literature interpretation with citations
- a final design report
- an adversarial verification report
- reproducible logs and commands

It becomes better than those examples when it also demonstrates that the designed sequences outperform baselines under a rigorous CRE-design benchmark.
