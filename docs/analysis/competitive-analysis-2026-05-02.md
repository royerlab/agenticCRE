# AgenticCRE Competitive Analysis Plan

Generated: 2026-05-02

## Goal

Produce a comprehensive assessment of **agenticCRE / Agent for regulatory sequence design** against leading scientific-agent examples such as:

- VirtualLab / Virtual Lab-style agents from James Zou’s group
- CellVoyager
- SpatialAgent by Genentech
- Any other relevant examples under  
  `/hpc/projects/data.science/yangjoon.kim/github_repos/Agents-examples/`

Final output should answer:

1. What is the current state of this repo, worktrees, branches, PRs, and roadmap?
2. What architecture does our agent actually implement today?
3. How does it compare to existing scientific agents?
4. What are our strengths and weaknesses?
5. What concrete strategic plan would make AgenticCRE competitive or better?

> Note: This pi session currently exposes local repository tools (`read`, `bash`, `edit`, `write`) but no dedicated web-search namespace. If a web research tool becomes available, I will use it directly; otherwise I will analyze the local `Agents-examples/` repositories and clearly mark external-web verification as pending rather than inventing details.

---

## Phase 1 — Repository / worktree / PR status audit

Use the existing `worktree-status` skill and repo instructions.

### Commands / data sources

Read-only commands first:

```bash
git fetch origin --prune
git worktree list
git branch -vv --no-color
gh pr list --state open --limit 100
gh pr list --state merged --limit 100
git log --oneline --decorate --graph --all --max-count=200
```

For each worktree:

```bash
git -C <worktree> status --short
git -C <worktree> rev-list --left-right --count origin/main...HEAD
git -C <worktree> log --oneline -5
```

### Output

Create a table of:

| Worktree | Branch | Dirty? | Ahead/Behind main | PR | Recent commits | Status |
|---|---|---|---|---|---|---|

Then identify:

- active vs stale worktrees
- branches already merged
- PRs requiring merge/rebase/cleanup
- experimental branches with important unmerged findings
- duplicated or divergent implementations

This establishes whether the repo has architectural fragmentation before comparing it to external agents.

---

## Phase 2 — Markdown corpus review

Inventory and read the repo documentation, especially:

- `CLAUDE.md`
- `README.md`
- `docs/architecture/*.md`
- `docs/design/*.md`
- `docs/research/*.md`
- `docs/auto-design/*.md`
- `docs/archive/**/*.md`
- `skills/**/SKILL.md`
- any PR/status/roadmap markdown
- markdown files in active worktrees when relevant

### Commands

```bash
find . -type f -name "*.md" \
  -not -path "./.git/*" \
  -not -path "./logs/*" \
  -not -path "./.pytest_cache/*" \
  | sort
```

Then extract high-signal themes:

```bash
rg -n "Claude Agent SDK|LangChain|LangGraph|MCP|SLURM|Decima|CODA|AutoDesign|QC|benchmark|evaluation|roadmap|P0|TODO|architecture|agent|sub-agent|reasoning|memory|tool" .
```

### What I will extract

For each important doc:

- purpose
- current architecture implication
- current limitations / TODOs
- scientific capability
- engineering maturity
- relation to active PRs/worktrees

### Output

A documentation map:

```markdown
| File | Topic | Current relevance | Architectural implication | Action item |
```

This avoids losing important findings buried in docs/archive or branch-specific docs.

---

## Phase 3 — PR and commit history timeline

The goal is to reconstruct how the agent evolved.

### Data sources

If GitHub CLI works:

```bash
gh pr list --state all --limit 200 \
  --json number,title,headRefName,state,isDraft,createdAt,updatedAt,mergedAt,labels
```

For key PRs:

```bash
gh pr view <N> --json title,body,commits,files,reviews,comments
```

If GitHub access is unavailable, fall back to:

```bash
git log --merges --oneline --decorate
git log --all --grep="PR #"
git branch -r
```

### What I will extract

- migration milestones, e.g. legacy client → Claude Agent SDK
- major tool additions: Decima, CODA, optimization, discovery, motif analysis
- AutoDesign / multi-seed / ISM viewer evolution
- bug-fix history around SDK tool result parsing, hooks, AskUserQuestion
- test debt and remaining E2E blockers
- branch-specific research outcomes

### Output

A timeline like:

```markdown
| Date / PR | Change | Why it mattered | Current status | Remaining risk |
```

This will help distinguish “implemented and stable” from “documented but not productionized.”

---

## Phase 4 — Internal architecture extraction

Build a concrete architecture model of AgenticCRE from code + docs.

### Files to inspect

Core:

- `src/agenticcre/agent.py`
- `src/agenticcre/sdk_agents.py`
- `src/agenticcre/hooks.py`
- `src/agenticcre/mcp/*.py`
- `src/agenticcre/sdk/result.py`
- `src/agenticcre/sdk/prompts.py`
- `src/agenticcre/sdk/execution.py`
- `src/agenticcre/sdk/tools/**`
- `src/agenticcre/cli/stream.py`
- `src/agenticcre/cli/ism_viewer.py`

Tests:

- `tests/unit/test_agent.py`
- `tests/unit/test_mcp_servers.py`
- `tests/unit/test_hooks.py`
- `tests/unit/test_ism_multi_viewer.py`
- integration / E2E tests

### Architecture dimensions to document

1. **Agent orchestration**
   - Claude Agent SDK
   - sub-agent definitions
   - tool selection
   - reasoning trace
   - AskUserQuestion / human-in-the-loop

2. **Tool layer**
   - MCP servers
   - prediction tools
   - optimization tools
   - discovery tools
   - analysis tools
   - SLURM routing

3. **Scientific loop**
   - propose sequence
   - predict activity
   - optimize with ISM / objectives
   - evaluate specificity
   - log trajectories
   - compare objectives / seeds

4. **Execution model**
   - login node vs SLURM GPU node
   - direct vs slurm execution
   - artifact locations
   - result polling

5. **Observability**
   - reasoning traces
   - tool-call logs
   - optimization CSVs
   - viewer UI
   - reports

6. **Evaluation**
   - current tests
   - E2E status
   - objective-function benchmark
   - AutoDesign benchmark
   - missing QC framework

### Output

A diagram and written summary:

```text
User / CLI / SDK
    ↓
AgenticCREAgent / Claude Agent SDK
    ↓
Specialist sub-agents
    ↓
MCP servers
    ↓
Prediction / optimization / analysis / discovery tools
    ↓
SLURM / GPU execution
    ↓
CSV logs / reasoning traces / reports / viewer
```

---

## Phase 5 — Analyze example agent repositories

Inspect:

```bash
/hpc/projects/data.science/yangjoon.kim/github_repos/Agents-examples/
```

### Commands

```bash
find /hpc/projects/data.science/yangjoon.kim/github_repos/Agents-examples \
  -maxdepth 3 \
  \( -name "README.md" -o -name "*.md" -o -name "pyproject.toml" -o -name "requirements*.txt" -o -name "environment*.yml" \) \
  | sort
```

Search for framework choices:

```bash
rg -n "langchain|langgraph|crewai|autogen|openai|anthropic|claude|mcp|agent|tool|planner|memory|retrieval|workflow|benchmark|evaluation" \
  /hpc/projects/data.science/yangjoon.kim/github_repos/Agents-examples
```

### For each example agent, extract

- domain and target users
- core architecture
- LLM provider
- orchestration framework
- tool interface
- memory / retrieval
- planning strategy
- multi-agent strategy
- UI / user interaction
- benchmark / evaluation method
- reproducibility story
- installation complexity
- code maturity
- what makes it compelling

### Output

A per-agent summary:

```markdown
## VirtualLab

Architecture:
Strengths:
Weaknesses:
Reusable ideas for AgenticCRE:
Risks / not relevant:
Evidence:
```

Same for CellVoyager, SpatialAgent, and any other local examples.

---

## Phase 6 — Web research / literature comparison

If a web tool is available, I will verify against official sources:

- project websites
- GitHub repos
- arXiv / Nature / bioRxiv papers
- documentation
- release notes
- benchmark descriptions

Search queries would include:

```text
VirtualLab James Zou AI scientist agent architecture
CellVoyager James Zou agent GitHub architecture
SpatialAgent Genentech agent spatial transcriptomics
Virtual Lab AI scientist biomedical agent James Zou GitHub
```

For each web source, capture:

- citation / URL
- date
- claimed capabilities
- architecture details
- benchmark claims
- limitations

If no web tool is available, I will explicitly separate:

- evidence from local files
- general background knowledge
- unknowns requiring web verification

---

## Phase 7 — Comparison framework

Build a scored comparison matrix across agents.

### Main comparison dimensions

#### 1. Base architecture

- single-agent vs multi-agent
- planner/executor/evaluator split
- deterministic workflow vs free-form agent loop
- tool abstraction
- state management
- memory
- retrieval
- human-in-the-loop
- provenance

#### 2. Claude Agent SDK vs LangChain / LangGraph

Evaluate:

| Criterion | Claude Agent SDK | LangChain / LangGraph |
|---|---|---|
| Native Claude compatibility | likely strong | indirect |
| Tool calling | strong via Claude/MCP | broad ecosystem |
| Sub-agents | SDK-native | graph-native with LangGraph |
| Provider portability | weaker | stronger |
| Deterministic workflows | moderate | strong with LangGraph |
| Scientific auditability | depends on hooks | configurable |
| HPC integration | custom either way | custom either way |
| MCP compatibility | strong | possible but less native |
| Complexity | lower | often higher |
| Ecosystem integrations | narrower | broader |

Key question:

> Should AgenticCRE remain Claude Agent SDK-native, move to LangGraph, or adopt a hybrid architecture where tools are MCP/framework-agnostic and orchestration can be swapped?

Initial hypothesis to test:

- Keep **Claude Agent SDK + MCP** as the primary interface because current code already uses it well.
- Avoid a full LangChain rewrite unless examples show a decisive advantage.
- Consider adding a **deterministic campaign/workflow layer** inspired by LangGraph for AutoDesign-style loops.
- Keep all scientific tools behind MCP / stable Python APIs so future orchestrators can reuse them.

#### 3. Scientific capability

- sequence design specificity
- prediction model integration
- optimization strategy
- wet-lab relevance
- cross-species support
- data modality coverage
- negative controls
- benchmark design
- paper-readiness

#### 4. Engineering maturity

- tests
- CI
- packaging
- docs
- reproducibility
- observability
- logs
- typed APIs
- error handling
- failure recovery

#### 5. User experience

- CLI
- streaming UI
- viewer
- examples
- tutorials
- sample outputs
- ask-user workflow
- notebooks / reports

#### 6. Competitive differentiation

- what AgenticCRE can do that others cannot
- what others do better
- what would make AgenticCRE clearly better

---

## Phase 8 — Gap analysis

Create three categories.

### Strengths likely to validate

- Domain-specific regulatory-sequence design focus
- Strong integration with Decima / CODA / ISM
- HPC / SLURM-aware execution
- MCP tool abstraction
- reasoning trace infrastructure
- trajectory logging
- objective-function benchmarking
- AutoDesign research loop
- multi-seed optimization viewer
- construct registry and biological context

### Weaknesses to verify

- QC framework still listed as P0
- E2E real-GPU / real-Claude maturity not fully closed
- fragmented branches/worktrees
- possibly limited sample outputs in skills/docs
- probably less polished public UX than high-profile agents
- weaker general biological knowledge retrieval compared to literature-agent systems
- limited benchmark suite against external baselines
- no clear “agent leaderboard” or reproducible demo path
- possible vendor lock-in to Claude Agent SDK
- unclear long-term memory / campaign database story

### Unknowns to investigate

- Does AgenticCRE have CI configured?
- Are docs synchronized with current SDK architecture?
- How much of the legacy client still matters?
- Are MCP tools stable enough for external users?
- Are example agents actually more mature, or mostly demo/paper prototypes?
- Which architecture pattern is most appropriate for regulatory sequence design specifically?

---

## Phase 9 — Strategic roadmap

The final plan should be concrete and prioritized.

### P0 — Make current AgenticCRE reliable and reviewable

Likely items:

1. Finish clean real E2E GPU + Claude run.
2. Merge or close stale PRs.
3. Create a canonical “current architecture” doc.
4. Implement QC framework.
5. Add sample outputs and interpretation guides to skills.
6. Add a reproducible demo workflow:
   - design MHB enhancer
   - show prediction
   - run optimization
   - show viewer/logs
   - produce final QC report

### P1 — Become competitive with leading agents

Likely items:

1. Add benchmark suite comparing:
   - random seeds
   - ATAC seeds
   - endogenous seeds
   - hand-tuned ISM
   - AutoDesign
   - LLM strategy agents
2. Add campaign-level memory / run database.
3. Add structured planner/evaluator loop for design campaigns.
4. Improve report generation and human-readable audit trails.
5. Add web/literature retrieval if missing.
6. Add richer UI or notebook dashboards.

### P2 — Surpass examples

Likely items:

1. Hybrid architecture:
   - Claude Agent SDK for interactive reasoning
   - MCP for portable tools
   - deterministic workflow engine for campaigns
2. Active-learning loop:
   - propose
   - simulate
   - optimize
   - rank
   - uncertainty / novelty / synthesis QC
3. Multi-objective regulatory design:
   - specificity
   - expression strength
   - synthesis complexity
   - motif constraints
   - temporal specificity
   - cross-species transfer
4. Paper-ready benchmark and public demo.
5. Support open-source/HPC-hosted LLMs for reproducibility and cost control.

---

## Phase 10 — Final deliverables

I would produce these reports:

1. `docs/analysis/repo-status-2026-05-02.md`  
   Worktrees, branches, PRs, active/stale state.

2. `docs/analysis/markdown-corpus-map-2026-05-02.md`  
   All markdown docs summarized and indexed.

3. `docs/analysis/pr-history-timeline-2026-05-02.md`  
   PR/commit evolution of the project.

4. `docs/analysis/internal-architecture-review-2026-05-02.md`  
   Current AgenticCRE architecture, diagrams, strengths, risks.

5. `docs/analysis/example-agent-comparison-2026-05-02.md`  
   VirtualLab / CellVoyager / SpatialAgent / local examples comparison.

6. `docs/strategy/agenticcre-competitive-roadmap-2026-05-02.md`  
   Concrete P0/P1/P2 strategic roadmap.

Alternatively, if files should not be written, I can keep everything in chat responses first.

---

## Proposed immediate next step

Start with a read-only audit:

1. fetch git state
2. generate worktree / branch / PR table
3. inventory all markdown files
4. inspect `Agents-examples/` structure
5. return the first status report before deeper comparison.
