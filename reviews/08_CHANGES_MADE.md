# Changes Made

## Scope

All changes are on review/codex-audit-20260711. They are deliberately limited to review documentation, non-scientific bug fixes, behavior-preserving tests, and factual documentation corrections.

No objective math, optimizer selection rule, oracle prediction, checkpoint, seed default, threshold, construct default, data asset, model weight, credential, or benchmark artifact was changed. No dead scientific experiment was deleted.

## Safe-fix ledger

| Commit | Files | Change and rationale | Risk | Verification |
|---|---|---|---|---|
| 0d12e08 | src/agenticcre/mcp/synthesis_server.py; tests/unit/test_synthesis_server.py | Confine report and verification outputs to the resolved session directory; reject record_step role traversal and symlink escapes. Closes arbitrary JSONL/Markdown writes controlled by LLM inputs. | Low. Intentionally rejects output paths outside the declared session; relative paths now resolve inside it. No scientific computation changes. | 27 focused tests passed; new traversal, absolute escape, relative nested path, and symlink cases; syntax and whitespace checks. |
| f92d26e | tests/unit/test_theme.py | Remove ambient NO_COLOR from the autodetection test so the test measures the intended no-variable condition. | Test-only. | 31 theme tests passed with NO_COLOR=1 in the parent environment. |
| 7df6144 | src/agenticcre/sdk_agents.py; tests/unit/test_sdk_agents.py | Remove motif_scan and motif_interpret from the active comp-biologist allowlist because the analysis MCP server registers neither. Preserve working FIMO/JASPAR permissions. | Low. Removes only calls that necessarily failed as tool-not-found; legacy placeholder Python functions remain for compatibility. | 60 role-definition tests passed. |
| 1297feb | src/agenticcre/hooks.py; tests/unit/test_hooks.py | Save and restore the prior AGENTICCRE_SESSION_DIR value when a logging session ends, including nested sequential sessions. Prevents later runs from writing to a stale session. | Low. Sequential lifecycle behavior only; concurrent sessions still need a non-global design. | 39 hook tests passed, including absent, prior-value, and nested restoration. |
| 7746c66 | src/agenticcre/cli/stream.py; tests/unit/test_stream_questions.py | Honor StreamingUI.interactive, auto-answer AskUserQuestion in batch mode, render canonical batched questions/options, gather all answers, disable REPL prompting in batch, require a batch goal, pass the real goal into result assembly. | Low to moderate at the terminal interaction boundary. Legacy singular questions retain their raw-answer behavior; scientific execution is unchanged. | 19 streaming/headless/CLI tests passed; Ruff undefined/unused-name checks and Python compilation passed. |
| e7151a8 | README.md; CONTRIBUTING.md; tests/README.md; Makefile; pyproject.toml; analysis/discovery MCP docstrings | Correct six-server/60-tool inventory, test-mode semantics/timing, status-gated skill loading, mammalian capability wording, Borzoi context behavior, SLURM list, objective path, and broken links. | Documentation-only. | 72 MCP and test-infrastructure tests passed; Markdown/code whitespace checks. |
| d444fbc | src/agenticcre/sdk/result.py; tests/unit/test_agent.py | Include status in DesignResult.to_dict. status is documented as authoritative while success is deprecated, but serialization previously omitted it. | Low, additive public serialization field. | 50 AgenticCREAgent and SDK workflow tests passed. |
| 9e2dfa3 | tests/unit/test_objective_sweep.py | Characterize current simple, natural-log log_gap with epsilon 0.1, and hybrid-ratio formulas without altering them. | Test-only; locks current numerical behavior. | 7 objective-sweep tests passed. |

## Review-document checkpoints

The evidence documents were committed independently so the audit is resumable:

| Commit | Deliverable |
|---|---|
| da142a7 | Phase 0 baseline and worklog |
| 92a9be9 | Architecture and end-to-end flow |
| 43e4732 | Module map |
| c980845 | Deprecation audit |
| 5be8e9e | Code quality, tests, and reproducibility |
| de66ea2 | Documentation, security, dependencies, and paths |
| e42869f | Safe-fix ledger |
| d849557 | Executive summary and prioritized backlog |
| f8398c7 | Post-fix reconciliation and independent-QA corrections |

## Changes deliberately not made

The following findings can alter scientific results, public compatibility, or manuscript reproducibility and remain proposals:

- replace the live old-Polygraph and simulated-ATAC fallbacks;
- correct Decima start/improvement metric units;
- reconcile every log-gap implementation and gReLU naming;
- decide whether greedy ISM may stay at a local optimum;
- reject unknown objective modes in the production loop;
- fix multi-seed random-start and best-score semantics;
- change model/checkpoint selection, precision/determinism flags, seeds, or environments;
- delete CODA/bending or alternative optimizers;
- retire either orchestration engine or public legacy exports;
- restore versus archive broken design/genome-wide workflows;
- merge path resolvers or reorganize packages;
- upgrade or repin dependencies.

## Final verification status

- Full audited command: `env -u NO_COLOR PYTHONDONTWRITEBYTECODE=1 TEST_MODE=fast python -m pytest tests -m 'not e2e and not slow' -q -p no:cacheprovider`.
- Result: **1,427 passed, 3 skipped, 4 deselected, 17 warnings in 45.94 seconds**.
- `import agenticcre`, core class imports, and CLI help passed in the documented gReLU activation environment.
- Ruff F821/F822/F823 checks passed across every changed Python and test file.
- `git diff --check` passed.
- Automated and independent citation QA found all tracked evidence paths present and line ranges valid at baseline `7fa971c`. Five `CLAUDE.md` citations are deliberately workspace-only because that owner context file is ignored.
- The isolated package build remains pre-existing-broken: the documented environment lacks declared build dependency `setuptools_scm[toml]>=3.4`.
- Real E2E/oracle/SLURM runs were not executed because they require external services, large assets, GPU allocation, and scientific-owner configuration.
- The pre-existing modified/untracked owner files recorded in reviews/00_PROGRESS.md remain unstaged and untouched.

## Pull request

A push to `origin` was attempted after GitHub authentication was confirmed, but the execution environment's external-data security reviewer rejected the upload. No remote branch or PR was created, and the action was not retried. The complete handoff is the local branch `review/codex-audit-20260711`.
