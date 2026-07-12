# Prioritized Recommendation Register

## How to read this register

Severity:

- P0: stop-ship for scientific trust, security, or publication if the affected path is in use;
- P1: high-impact correctness, reproducibility, workflow, or security issue;
- P2: important reliability, maintainability, or onboarding issue;
- P3: cleanup and long-term leverage.

Effort is an implementation estimate after the owner decision: S is days or less, M is roughly one to several weeks, and L is a multi-workstream change. Rows are ordered by severity and then leverage. Safe fixes already implemented on this review branch are labeled in the owner-decision column; they still require normal human review and merge.

| ID | Title | Area | Severity | Effort | Recommended owner-decision |
|---|---|---|---|---|---|
| REC-001 | Stop live legacy Polygraph synthetic-reference scoring | Scientific integrity / QC | P0 | M | Approve an immediate production cutover to a validated real-reference OOD path; identify and re-audit every manuscript/result run that called polygraph_score. |
| REC-002 | Make missing ATAC data fail closed outside explicit demo mode | Scientific integrity / discovery | P1 | S | Approve fail-closed behavior, then retain seeded simulation only behind an explicit demo/test flag with simulated_data provenance. |
| REC-003 | Establish one typed ObjectiveSpec contract | Scientific correctness / architecture | P1 | L | Name a scientific owner to define formula, log base, epsilon, aggregation, prediction scale, locus, and units; require every backend/result to persist it. |
| REC-004 | Correct Decima initial/final improvement units | Scientific reporting | P1 | S | Approve a migration that scores baseline and final sequence under the same objective while retaining separately named raw target/background/gap values. |
| REC-005 | Resolve the gReLU log_gap naming mismatch | Cross-model validity | P1 | M | Decide whether to implement true shared log-gap or rename the existing raw T-max(B) metric; recheck any cross-model comparisons. |
| REC-006 | Decide whether greedy ISM may stay at a local optimum | Optimizer semantics | P1 | M | First lock current forced-walk behavior with a fake oracle; then the scientific owner chooses forced walk versus non-decreasing hill climb and reruns affected benchmarks. |
| REC-007 | Reject unknown objective modes at the production boundary | Scientific correctness | P1 | S | Approve fail-loud validation before oracle calls; test optimize_sequence itself rather than only the helper. |
| REC-008 | Fix multi-seed start diversity and winner selection | Optimizer correctness | P1 | S | Add explicit per-seed RNG/start provenance, avoid identical seed-42 defaults, and select best_score rather than nonexistent final_score after owner confirmation. |
| REC-009 | Add a complete immutable run manifest | Reproducibility | P1 | M | Require code/env/LLM/oracle/data/construct/objective/optimizer/approval/result identities and hashes for every persisted run. |
| REC-010 | Pin model revisions and checkpoint hashes | Model provenance | P1 | M | Replace first-glob checkpoint selection and mutable HF defaults with explicit immutable configuration; record hashes in results. |
| REC-011 | Publish checksummed data/model artifacts | Data availability | P1 | L | Complete manifest URLs, Zenodo/HF records, SHA-256, licenses, sizes, and genome compatibility; independently verify downloads. |
| REC-012 | Build a one-command manuscript regeneration workflow | Publication reproducibility | P1 | L | Define canonical raw inputs/trajectories/configs per figure/table, equal-budget caveats, archival location, and a clean-host reproduction gate. |
| REC-013 | Enforce plan approval as workflow state | Human-in-the-loop architecture | P1 | M | Introduce WorkflowPlan, approved-plan hash, ApprovalRecord, and a code gate that blocks HIGH-risk optimization until a typed approval event exists. |
| REC-014 | Create a session workspace for every role-based run | Workflow reliability | P1 | M | Allocate a temporary session directory even when persistent logging is off; make retention optional, not role handoff. |
| REC-015 | Normalize oracle and optimizer results | Public API / architecture | P1 | M | Define typed PredictionResult and OptimizationResult contracts; make MCP tools adapters and eliminate concrete tool-name parsing in AgenticCREAgent. |
| REC-016 | Persist structured clarification and approval answers | Auditability | P1 | M | Record question IDs, options, answers, timestamps, and plan approval in MasterReport rather than substituting defaults. |
| REC-017 | Make success depend on a valid requested result | Error handling | P1 | S | Define completion criteria per task type; do not mark any nonempty tool-call run successful when no required result was extracted. |
| REC-018 | Merge the synthesis path-containment fix | Security / filesystem | P1 | S | Review and merge 0d12e08; keep report/verification outputs inside session_dir and reject traversal/symlink escapes. |
| REC-019 | Replace raw role Bash/Write with session-scoped report tools | Security / least privilege | P1 | M | Build read/write/snapshot tools for the three known reports; then remove broad Bash and unrestricted Write from role agents. |
| REC-020 | Verify executable model/reference assets before loading | Supply chain | P1 | M | Define trusted-only boundaries, immutable hashes, safe formats, and approved external source revisions before torch.load, pickle, or trust_remote_code. |
| REC-021 | Restore or formally retire broken design/genome-wide workflows | Reproducibility / onboarding | P1 | M | Choose per workflow: recover predecessor code and add smoke tests, or archive every launcher and remove all active-guide references. |
| REC-022 | Create immutable scientific environment locks and capability extras | Dependencies / reproducibility | P1 | L | Publish resolved CPU/zebrafish/mammalian stacks; model direct optional dependencies explicitly and test each from a clean environment. |
| REC-023 | Add a real manuscript-level E2E regression tier | Testing / scientific validity | P1 | L | Run pinned code/model/data/start/objective through SDK, MCP, oracle, optimizer, reports, and artifacts with reviewed numerical tolerances. |
| REC-024 | Characterize the production ISM loop directly | Testing / optimizer | P1 | M | Add fake-oracle tests for forced-worse moves, ties, current-state comparison, early stop, mutations, CSV/result schema, and unknown modes. |
| REC-025 | Use one data resolver from fetch through runtime | Data portability | P1 | M | Select the canonical resolver and add a fetch/list/resolve/runtime integration test before removing the other implementation. |
| REC-026 | Give every run one server-owned artifact directory | Data-path safety | P1 | M | Stop implicit current-directory CSVs and split SLURM outputs; list and hash all artifacts relative to the run root. |
| REC-027 | Review affected historical runs for synthetic or mismatched metrics | Manuscript audit | P1 | M | Search logs/results for old Polygraph, simulated ATAC, ambiguous log_gap, and mixed-unit improvement; label, rerun, or exclude affected evidence. |
| REC-028 | Merge the canonical-question and true batch-mode fix | Interface reliability | P1 | S | Review and merge 7746c66; separately implement structured answer provenance per REC-016. |
| REC-029 | Choose the long-term orchestration/provider strategy | LLM architecture | P1 | L | Decide whether role-based behavior must be provider-neutral; either adapt it to LLMBackend or explicitly scope OpenAI/Ollama support to legacy mode. |
| REC-030 | Define Oracle and Optimizer plugin protocols | Model/data-agnostic claim | P2 | L | After result/objective contracts exist, make dispatch, SLURM, prompts, and tools adapters around registered capabilities rather than closed string switches. |
| REC-031 | Quarantine CODA bending and alternative optimizers as benchmark-only | Deprecation / reproducibility | P2 | M | Preserve negative-result code/configs/outputs, remove production ambiguity, and extract from the core oracle module only after regression fixtures exist. |
| REC-032 | Publish a compatibility/deprecation roadmap | API ownership | P2 | M | Set support windows for AgenticCREClient, old agent taxonomies, legacy ToolRegistry, duplicate get_all_agents, specialist shims, and placeholder modules. |
| REC-033 | Remove placeholder motif tools from legacy default registration | Deprecation / reliability | P2 | S | Keep an explicit deprecation stub if needed, but stop advertising not_configured functions as normal available tools. |
| REC-034 | Merge removal of nonexistent active motif permissions | Workflow reliability | P2 | S | Review and merge 7df6144; working FIMO/JASPAR/TFMoDISco paths remain available. |
| REC-035 | Allowlist environment variables per MCP server | Security / confidentiality | P2 | M | Keep LLM credentials in the orchestrator and pass each server only required PATH, data, model, construct, and SLURM settings. |
| REC-036 | Secure or formally threat-model the internal LLM proxy | Security / confidentiality | P2 | M | Prefer TLS and authentication; otherwise document trusted network boundaries and prohibited sensitive payloads. |
| REC-037 | Eliminate global prompt/session request state | Concurrency / reliability | P2 | M | Make cell-type resolution and session paths immutable per run; do not rewrite ORGANISM_CONTEXT or rely on a process-global env variable. |
| REC-038 | Key model caches by every behavior-affecting input | Reliability / reproducibility | P2 | M | Include checkpoint, genome, locus, device, precision, construct, and model revision or explicitly disallow reconfiguration. |
| REC-039 | Merge sequential session-environment restoration | Reliability / security | P2 | S | Review and merge 1297feb; still complete REC-037 for true concurrency and exception-safe cleanup. |
| REC-040 | Make TEST_MODE isolation real or narrow its contract | Test infrastructure | P2 | M | Either install explicit global dependency injection for relevant tests or keep the corrected docs and audit every test for accidental external calls. |
| REC-041 | Add coverage reporting before a threshold | Testing | P2 | M | Publish module-level coverage with research/generated exclusions; set a gate only after owners agree on the supported surface. |
| REC-042 | Add a real SDK plus stdio-MCP integration test | Testing / workflow | P2 | L | Exercise bidirectional questions, Task roles, server processes, disk handoff, result assembly, and failures without a GPU via deterministic fakes. |
| REC-043 | Define numerical domain/error behavior | Scientific correctness | P2 | M | Decide clamp versus error behavior for zero/negative predictions and invalid logs; turn unexplained FastSeqProp warnings into tests. |
| REC-044 | Split performance and deterministic reproduction modes | Reproducibility / performance | P2 | M | Log TF32/cuDNN/precision settings and all seeds; provide a documented deterministic mode and quantify residual nondeterminism. |
| REC-045 | Track one public onboarding and architecture guide | Documentation | P2 | M | Replace ignored/missing CODEBASE, ONBOARDING, and CLAUDE dependencies with a maintained public guide verified against smoke commands. |
| REC-046 | Generate MCP inventory and check documentation links in CI | Documentation automation | P2 | S | Generate counts/names from registrations and fail CI on broken local links; merge e7151a8 as the corrected baseline. |
| REC-047 | Unify package version metadata | Packaging | P2 | S | Choose the release version source and derive root, SDK, tools, and CLI output from installed metadata; test source and wheel installs. |
| REC-048 | Complete security automation and contact policy | Security operations | P2 | S | Add a secret scanner, dependency audit, static analysis, real security contact, and correct the data-ignore claim. |
| REC-049 | Publish a supported environment/capability matrix | Onboarding / dependencies | P2 | M | List OS/Python/CUDA/GPU/env/data/model combinations and one verified smoke command for each supported operation. |
| REC-050 | Make figure and methods provenance complete | Manuscript | P2 | M | Replace TBD commits/checkpoints, identify every source script/data/config, and retain old entries when figures change. |
| REC-051 | Merge authoritative DesignResult status serialization | Public API | P2 | S | Review and merge additive commit d444fbc; then make downstream clients consume status instead of deprecated success. |
| REC-052 | Populate the regression test tier | Testing | P2 | M | Add objective, optimizer, report, and benchmark snapshots with scientific-owner tolerances; do not leave an empty advertised directory. |
| REC-053 | Define fail-closed versus best-effort error policy | Code quality | P2 | M | Fail closed for scientific inputs/objectives/provenance; reserve warnings and swallowed errors for optional presentation artifacts. |
| REC-054 | Remove stale advertised unimplemented choices | API hygiene | P3 | S | Remove or label TFBS similarity and atac_peaks seed strategy until implemented; test enumeration against callable capabilities. |
| REC-055 | Move import-side-effect analysis notebooks out of the package | Package hygiene | P3 | S | Preserve environment/output provenance, then move gene_similarity_analysis to notebooks/scripts and keep library imports side-effect-free. |
| REC-056 | Retire truly unused prototype classes after compatibility check | Deprecation | P3 | M | Confirm external imports, then remove WorkflowCoordinator and ZebrafishSpecificityLoss with release notes; keep failed scientific experiments. |
| REC-057 | Document AutoDesign generations as immutable history | Research archive | P3 | S | Add chronology/canonical-result status, preserve configs/results, and archive wrappers that point to removed runners/worktrees. |
| REC-058 | Split the largest integration hotspots after characterization | Maintainability | P3 | L | Separate SDK lifecycle, workflow state, result assembly, oracle, production ISM, objectives, and research optimizers without changing numerics. |
| REC-059 | Modernize lint/formatter metadata conservatively | Tooling | P3 | S | Remove obsolete Python targets and broad warning suppression only in isolated hygiene commits; first baseline current violations. |
| REC-060 | Merge behavior-preserving test fixes | Test reliability | P3 | S | Review and merge f92d26e and 9e2dfa3; keep expanding exact objective and environment-hermetic coverage. |

## Fix only three things

If capacity is constrained, group the work into these three owner initiatives:

1. Scientific trust boundary: REC-001, REC-002, REC-003 through REC-008, and REC-027.
2. Publication reproducibility: REC-009 through REC-012, REC-022 through REC-026, and REC-050.
3. Enforced workflow contracts: REC-013 through REC-017, REC-019, REC-023/024, and REC-029/030.

The safe-fix branch can be reviewed and merged independently; it does not resolve the scientific owner decisions above.
