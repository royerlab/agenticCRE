# AgenticCRE Codebase Audit — Progress Log

**Audit date:** 2026-07-11  
**Review branch:** `review/codex-audit-20260711`  
**Starting commit:** `7fa971c` (`analysis(notochord): temporal specificity check on DanioCell DanioDecima`)  
**Starting branch:** `analysis/notochord-temporal-daniocell` (not the owner-reported `obj-functions` branch)

## Guardrails and baseline

- This audit preserves scientific and numerical behavior. Any uncertain change will remain a written recommendation.
- The repository had owner work in progress before the review branch was created. The audit will not modify or stage it:
  - modified: `scripts/slurm/slurm_tool_runner.sh`
  - untracked: three `_archive/scripts-2026-06/e2e-tests/*.py` files
  - untracked: `docs/architecture/agent-architecture-as-implemented-2026-06-24.md`
  - untracked: `docs/reference/biologist_report_schema.html`
- Data, weights, credentials, logs, results, and large artifacts are read-only for this review.

## Phase 0 — Orientation and setup

### 2026-07-11 — Started

**Work completed**

- Created the dedicated review branch from the current HEAD.
- Captured the dirty-worktree baseline so owner files can be excluded from review commits.
- Inventoried the top-level repository, source tree, tests, build metadata, CI, and recent git history.
- Confirmed the codebase is primarily Python: 1,447 tracked files, 503 tracked Python files, about 56,021 source lines under `src/`, and about 23,647 test lines.
- Confirmed the installable package uses the `src/agenticcre` layout and exposes the `agenticcre` console script.
- Read the intended architecture in `README.md`, `CLAUDE.md`, `CONTRIBUTING.md`, and `docs/README.md` before beginning the implementation review.
- Exercised the documented HPC setup. A bare shell has no `python` or `conda`; `make doctor` therefore reports the environment missing until `module load anaconda` / `scripts/activate_grelu.sh` is used.
- Confirmed `scripts/activate_grelu.sh` activates Python 3.10.16 from the `gReLu` environment and shadows the package with this checkout's `src/`; `import agenticcre` and `python -m agenticcre.cli --help` then succeed.
- Collected 1,417 tests. The fast unit suite result is **1 failed, 1,106 passed, 1 skipped** in 34.49 s. The only failure, `tests/unit/test_theme.py::TestMakeConsole::test_falsy_no_color_leaves_autodetect`, is environment-sensitive: this review shell sets `NO_COLOR`; the test passes when that variable is unset.
- Observed numerical warnings in mocked FastSeqProp tests: `np.log` receives invalid values at `src/agenticcre/tools/zebrafish_decima_tools.py:2248-2249`. The behavior and fixture realism need scientific review; no numerical change was made.
- Tried an isolated package build. It fails before build because the active documented environment lacks the declared build-system requirement `setuptools_scm[toml]>=3.4`.
- Ran `pip check`; the shared environment is inconsistent because unrelated installed package `concord-sc` is missing two dependencies. This does not prove an AgenticCRE dependency defect, but it demonstrates that the shared environment is not a clean reproducibility artifact.

**Early evidence / discrepancies to verify**

- `CODEBASE.md`, named in the owner context, is absent from this checkout.
- `README.md` links to a root `ONBOARDING.md`, but that file is absent.
- `README.md` describes six MCP servers and 58 tools, while `CONTRIBUTING.md` still describes four servers and 41 tools; documentation is internally inconsistent.
- The package contains multiple apparent generations of orchestration (`agent.py`/`sdk_agents.py`, `agents/`, `sdk/client.py`, `sdk/agent_definitions.py`, `_retired/`) and tool implementations (`tools/` and `sdk/tools/`). Their live/deprecated status requires reference and runtime tracing.
- The claimed `LLMBackend` layer exists under `src/agenticcre/llm/`, including Claude, OpenAI, and Ollama backends; integration depth and leakage are not yet established.
- Packaging dependencies are lower-bounded rather than locked; scientific runtime dependencies and optional GPU/model libraries need a reproducibility audit.
- CI tests Python 3.10–3.12, but formatter metadata still lists Python 3.8/3.9 targets and suppresses a large unused-code backlog.
- The documented claim that fast unit tests finish in less than one second is not true in the reviewed HPC environment (34.49 s), although the suite is still suitable for a quick feedback loop.
- `agenticcre.__version__` is absent even though the CLI advertises `--version`; version behavior needs a focused check.

**Open questions**

- Is `7fa971c` the intended manuscript-review baseline, given that the requested `obj-functions` branch is not checked out?
- Which generated scientific outputs are canonical manuscript artifacts, and what single command (if any) regenerates them?
- Are the duplicated orchestration/tool surfaces compatibility layers, or partially abandoned migrations?

**Next**

- Reconstruct the runtime architecture and full request-to-result path.

### 2026-07-11 — Phase 0 checkpoint

Phase 0 is complete. The repository can be imported and its CLI enumerated using the project-specific activation helper. A clean package build and a fully green unit run are not currently reproducible from the bare documented shell without additional environment handling; the exact failures above are treated as baseline conditions rather than audit regressions.

## Phase 1 — Architecture and data-flow reconstruction

### 2026-07-11 — Phase 1 checkpoint

Completed reviews/02_ARCHITECTURE.md with the reconstructed primary and legacy runtimes, the full clarify-to-result trace, MCP/SLURM/oracle boundaries, a Mermaid diagram, and a claim-by-claim model/data-agnostic assessment.

**Key conclusions**

- Human approval is a prompt convention rather than a code-enforced invariant; headless and plain modes can proceed without a human.
- The interactive question bridge ignores the SDK's batched questions structure, and clarification/approval answers are not persisted as structured provenance.
- The role-based workflow needs a session directory, but default CLI/API runs may not create one, preventing the promised MasterReport handoff.
- The primary role-based runtime bypasses LLMBackend; provider neutrality exists only in the legacy AgenticCREClient path.
- Oracle/optimizer portability is a closed dispatcher facade, with metric, seed, result, routing, and data-path abstractions leaking across layers.

**Next**

- Complete the module inventory and deprecation/dead-code audit, including CODA bending code and duplicated orchestration/tool generations.

## Phase 2 — Module-by-module deep review

### 2026-07-11 — Phase 2 checkpoint

Completed reviews/03_MODULE_MAP.md with a package-wide inventory of runtime, transport, scientific, data, compatibility, prototype, and research surfaces.

**Key conclusions**

- Six integration hotspots contain roughly one quarter of package code and combine concerns that need separate ownership: oracle/optimizer implementation, Agent SDK lifecycle, prompt policy, role definitions, result schemas, and the legacy client.
- The repository contains three agent taxonomies, two real orchestration engines, two tool registries, two path resolvers, and multiple objective implementations.
- The strongest current seams are MCP transport, structured role reports, construct handling, SLURM routing, and dated Census access.
- The riskiest module behavior is silent synthetic fallback in live Polygraph and ATAC paths, inconsistent objective semantics, unconstrained synthesis output paths, and incomplete half-migrations.
- Failed scientific experiments such as CODA bending and alternative optimizers are not ordinary dead code: they are manuscript-reproduction assets and should be quarantined, not erased.

**Next**

- Complete the evidence-based deprecation register and disposition recommendations.

## Phase 3 — Deprecation and dead-code audit

### 2026-07-11 — Phase 3 checkpoint

Completed reviews/04_DEPRECATION_AUDIT.md with reference, registration, symlink, test, and git-history evidence for live stale surfaces, compatibility code, failed experiments, prototypes, and broken workflows.

**Key conclusions**

- The legacy Polygraph tool is still required by the active role prompt and silently creates unseeded synthetic references when its absent assets cannot be loaded; the newer real-reference implementation is not used by the role.
- Active ATAC discovery can similarly return randomized simulated peaks when the real BED is absent.
- CODA/Malinois integration and bending functions are deprecated or failed-transfer, but must remain as labeled benchmark-reproduction assets rather than being deleted as ordinary dead code.
- Current role configuration names motif tools that do not exist, while placeholder implementations remain default-registered in the legacy registry.
- Tracked design symlinks and the genome-wide launch path are broken but still documented and invoked; restoration versus retirement requires an owner decision.

**Next**

- Audit test confidence, code-quality risks, and end-to-end scientific reproducibility.

## Phase 4 — Code quality, tests, and reproducibility

### 2026-07-11 — Phase 4 checkpoint

Completed reviews/05_CODE_QUALITY_TESTS_REPRO.md and executed the documented import, collection, non-E2E test, build, and environment checks.

**Key conclusions**

- The non-E2E suite is broad and fast enough for routine use: 1,410 passed, 3 skipped, and 4 deselected in 41.95 seconds after unsetting ambient NO_COLOR.
- Default Decima improvement subtracts a raw target-background gap from a log-gap score; gReLU's value named log_gap is raw target-minus-maximum-background.
- At least six log-gap definitions differ by formula, log base, epsilon, or aggregation, undermining cross-layer and cross-model comparability.
- Production greedy ISM always moves to the best neighbor even when every mutation is worse; this needs characterization and an explicit scientific-owner decision.
- Run metadata, model/data identity, seeds, dependency locks, and manuscript figure provenance are insufficient for clean-host reproduction.

**Next**

- Audit documentation accuracy, security boundaries, credentials, dependencies, and data-path safety.

## Phase 5 — Documentation, security, and dependencies

### 2026-07-11 — Phase 5 checkpoint

Completed reviews/06_DOCS_SECURITY_DEPS.md and a sanitized current-tree/history credential scan that emitted no candidate values.

**Key conclusions**

- No high-confidence committed credential signature was found, and YAML/subprocess handling has several sound defaults.
- LLM-controlled synthesis paths permit traversal or arbitrary writes outside the session directory; this is an unambiguous safe-fix candidate with regression tests.
- Role agents have raw Read/Write/Bash under SDK bypassPermissions, and every MCP subprocess inherits the entire parent environment, including credentials it does not need.
- Public docs link missing or ignored onboarding files and materially misstate server/tool counts, skill loading, test isolation, supported capabilities, and Borzoi context behavior.
- Broad dependency bounds, undeclared capability libraries, two data resolvers, and a draft unhashed manifest prevent a clean clone from being a scientific reproduction environment.

**Next**

- Apply only conservative safe fixes with focused tests and atomic commits.

## Phase 6 — Conservative safe fixes

### 2026-07-11 — Phase 6 checkpoint

Completed reviews/08_CHANGES_MADE.md with commit-by-commit rationale, risk, and verification.

**Applied changes**

- confined synthesis/report filesystem writes to their declared session directory;
- made the ambient NO_COLOR test hermetic;
- removed two nonexistent motif permissions from the active role;
- restored the process session-directory environment after logging;
- fixed canonical batched AskUserQuestion rendering and real batch behavior;
- corrected factual public setup/tool documentation;
- added the authoritative status field to DesignResult serialization;
- added exact characterization tests for current objective formulas.

No scientific numerics, optimizer semantics, model/data assets, seeds, thresholds, or deprecated benchmark implementations changed.

**Next**

- Synthesize the executive summary and prioritized recommendation register, then run full self-verification.

## Phase 7 — Synthesis and self-verification

### 2026-07-11 — Final checkpoint

**Work completed**

- Wrote the executive health assessment and ranked top findings in reviews/01_EXECUTIVE_SUMMARY.md.
- Consolidated all 60 actions into the sequential REC-001–REC-060 register in reviews/07_RECOMMENDATIONS.md.
- Re-read and reconciled the evidence documents so baseline findings are distinguished from review-branch safe fixes.
- Performed an independent read-only QA pass over all nine deliverables. It confirmed all non-CLAUDE citations resolve to baseline files and in-range lines, the recommendation register uses valid severities/efforts, and no secret-like values appear in the reviews.
- Corrected four stale citation paths/ranges and normalized the stale motif-permission finding to P2.
- Preserved every pre-existing modified/untracked owner file listed in the guardrails; none was staged or altered by the audit.

**Final verification**

The exact non-E2E command was:

    source scripts/activate_grelu.sh
    env -u NO_COLOR PYTHONDONTWRITEBYTECODE=1 TEST_MODE=fast python -m pytest tests -m 'not e2e and not slow' -q -p no:cacheprovider

| Check | Result |
|---|---|
| Complete non-E2E suite | **1,427 passed, 3 skipped, 4 deselected, 17 warnings in 45.94 s** |
| Package import and CLI | `import agenticcre`, core class imports, and `python -m agenticcre.cli --help` passed |
| Focused static check | Ruff F821/F822/F823 checks passed on every changed Python/test file |
| Diff hygiene | `git diff --check` passed |
| Evidence QA | All tracked path/line citations resolve to review-baseline files and in-range lines; five `CLAUDE.md` citations intentionally resolve only in this workspace because that owner context file is ignored/untracked |
| Package build | Still fails before build because the documented shared environment lacks declared build requirement `setuptools_scm[toml]>=3.4`; this is the recorded pre-existing baseline condition |
| E2E/model execution | Not run: the three E2E tests and real oracle/SLURM workflows require external services, large data/models, GPU time, and scientific-owner configuration |
| Scope integrity | No data, weights, credentials, benchmark outputs, objective math, optimizer semantics, seeds, or thresholds changed |

A push of `review/codex-audit-20260711` to `origin` was attempted after authentication was confirmed, but the execution environment's external-data security reviewer rejected the upload. No remote branch or pull request was created. The complete handoff remains on the clearly labeled local review branch.

## Open questions requiring owner decisions

1. Is baseline `7fa971c` on `analysis/notochord-temporal-daniocell` the intended manuscript audit target, rather than `obj-functions`?
2. Did any manuscript or candidate-selection run consume old `polygraph_score` or simulated ATAC output?
3. What is the canonical versioned objective definition, and are forced-worse greedy ISM plus current multi-seed semantics intentional?
4. Which checkpoint, atlas/genome snapshots, raw trajectories, and figure outputs are manuscript-canonical?
5. Is provider-neutral role orchestration part of the present paper claim or future scope?
6. Should the broken design/genome-wide workflows be restored and tested or formally archived?

## Final table of contents

- [00 — Progress and final verification](00_PROGRESS.md)
- [01 — Executive summary](01_EXECUTIVE_SUMMARY.md)
- [02 — Architecture and end-to-end data flow](02_ARCHITECTURE.md)
- [03 — Module map](03_MODULE_MAP.md)
- [04 — Deprecation and dead-code audit](04_DEPRECATION_AUDIT.md)
- [05 — Code quality, tests, and reproducibility](05_CODE_QUALITY_TESTS_REPRO.md)
- [06 — Documentation, security, dependencies, and paths](06_DOCS_SECURITY_DEPS.md)
- [07 — Prioritized recommendation register](07_RECOMMENDATIONS.md)
- [08 — Changes made](08_CHANGES_MADE.md)
