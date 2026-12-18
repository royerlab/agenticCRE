# Changelog

This file follows the [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) layout.

## [Unreleased]

## [0.1.0b1] — first beta candidate, unpublished

The package and command-line interface target Linux and Apple Silicon macOS.
Publication to either index is on hold pending the license review in
[#706](https://github.com/royerlab/agenticCRE/issues/706).
See the [release checklist](docs/reference/pypi-release.md) for validation scope
and the TestPyPI rehearsal.

- Run `agenticcre --version` or `python -m agenticcre --version` to check the install.
  Help, startup guidance, an empty interactive prompt and manifest listing work
  offline. Live sessions can incur charges.
- The CLI starts without loading the model runtime for routine startup checks.
  Streaming shows complete replies and batch failures propagate through the exit
  status. `make doctor` distinguishes optional credentials from setup failures (#711).
- The package declares its direct plotting and MCP dependencies. Model weights
  and optional runtimes remain separate. The wheel and sdist include recorded
  demo data, skill documents and third-party notices.
- For maintainers, `make setup-build` installs only the release tools.
  `make setup-build`, `make build` and `make release-check` use the active Python.
  `make release-check` builds into a fresh directory and checks that pip selects
  the beta by name. Use `DIST=/path/to/dist` to verify an existing pair. Local
  uploads via `make publish` are disabled.
- The package no longer probes personal HPC paths for atlas data, peaks, motifs
  or retired CODA inputs. Users relying on those paths should set the
  [corresponding overrides](docs/reference/external-data-setup.md#how-resolution-works).

### Added

- `agenticcre auth login` signs in through the browser. `agenticcre auth status` and the SDK agent name the credential a run will bill. The default `auto` mode checks for a gateway, a bearer token, a stored claude.ai or Claude Console login, then `ANTHROPIC_API_KEY`, in that order. Bearer tokens are reported separately by source (`ANTHROPIC_AUTH_TOKEN` or `CLAUDE_CODE_OAUTH_TOKEN`). On `design` and `stream`, use `--auth login` to request the login or `--auth api-key` to opt in to metered Anthropic API billing (#689).
- Issue forms for bug reports and feature requests, and the issue template configuration, in `.github/ISSUE_TEMPLATE/`.
- The pull request template in `.github/PULL_REQUEST_TEMPLATE.md`.
- This changelog, `CHANGELOG.md`.
- `ACKNOWLEDGMENTS.md`.
- The "How to contribute" workflow section in `CONTRIBUTING.md`.
- The citation section and the badges in `README.md`.
- `docs/validation/README.md`, an index of the dated validation evidence.
- Index rows in `docs/README.md` for ten documents that the index did not reach.
- `analysis/README.md`, which states that `analysis/` holds dated records, and a README in `scripts/reproducibility/` and in `scripts/wetlab_validation/`.

### Changed

- Package metadata for PyPI: a PEP 639 license expression (`MIT`) replaces the embedded license text, and the build now requires setuptools 77 or later. The metadata gains an author, keywords, operating-system classifiers and `Issues` and `Changelog` URLs. A draft trusted-publishing workflow sits in `.github/workflows-draft/` and does not run (#706).
- SDK runs prefer a stored login over an exported key everywhere, including batch and HPC. The repository's SLURM scripts run `python -m agenticcre.cli auth status` instead of testing `ANTHROPIC_API_KEY`: they accept either a stored login or a key, log the billing source and fail only when no credential resolves. When a login wins, the exported key is withdrawn from the Claude CLI process. Until #661 lands, the MCP configuration can still put the key on the `claude` command line, where it can be visible to `ps`. Verified on macOS only; the cluster paths are unverified (#689).
- `README.md`, `docs/guides/QUICK_START.md` and `docs/setup-with-your-agent.md` no longer say that an exported `ANTHROPIC_API_KEY` silently overrides the browser login with nothing warning you. It no longer does, for an `agenticcre` run, and `agenticcre auth status` is the command that answers for the run (#689).
- 25 user-facing documents under `docs/`, `examples/` and `scripts/` now give a placeholder, a repository-relative path or an environment variable where they quoted a path on a maintainer's cluster account.
- `docs/guides/GENOME_WIDE_ANALYSIS.md` no longer points to a private plan file, and `docs/reference/agent-harness.md` no longer has the sentence that called it a handoff to a new session.
- In 258 tracked files, comments and prose give a role where they named a person, and they no longer cite sibling working copies, scheduler job numbers or internal run labels. Where a manifest under `analysis/` pins the hash of an edited record, the pin changed with it.
- Documents under `docs/` no longer list next steps for work outside this repository. Paths and commands that named a location from before a move give the current location.
- `scripts/cre-designbench/watchdog.slurm` sends mail only when `MAILTO` and `AGENTICCRE_REPORT_SENDER` are set.
- The atlas list tool cites Sur et al. 2023 for DanioCell and Lange et al. 2024 for Zebrahub, in place of two placeholder references.
- The `timepoint` entry in the ATAC tool schema gives `15somites` as its default, which is the default of the function.
- Evaluation targets 08, 09 and 15 name the MPRA-Gosai oracle where they named the deprecated CODA oracle.
- `AUTHORS` and `CITATION.cff` no longer carry the notes that asked a maintainer to complete the list before release. No name or credit changed.
- `CLAUDE.md` no longer names a submission venue or a collaborator. Three table rows that pointed at files outside the repository now say so, and the MCP server count reads six.
- 24 scripts that could not run or that served one finished task moved from `scripts/` to `_archive/scripts-2026-12/`. The README there gives the reason for each.
- `docs/guides/WORKFLOW.md`, `docs/reference/ORGANISM_NAMING_CLARIFICATION.md` and `docs/reference/ZEBRAFISH_DECIMA_OPTION.md` moved to `_archive/docs-2026-12/`. Each opens with a note that says what is stale.
- Four symlinks whose targets are not in the tree are removed: two under `scripts/design/` and two under `_archive/scripts-2026-06/analysis/`.

### Removed

- 145 internal working files left the public tree. Each one remains in the git history, and `git checkout <commit>^ -- <path>` restores it.
  - `docs/reviews/`: the session handoff of 2026-11-25 (first at the repository root as `HANDOFF-2026-11-25.md`), the codebase audit of 2026-07-11 (first the root `reviews/` directory), the publication-readiness gate, the launch-check directory and the expert-panel statistics review. The optimizer implementation audit of 2026-08-11 stays.
  - `analysis/designbench-review/`: the `scratchpad/` directory, eleven prototype files under `ux-prototypes/` (seven pages, their builder and three data files), four handoff and pre-flight notes, one build spec and the superseded portal page.
  - Handoff notes, agent briefs and working notes under `analysis/manuscript-figs/`, `analysis/manuscript-history-bundles/`, `analysis/mhb-optimizer-benchmark/`, `analysis/si-brainstorm-2026-09-17/` and `analysis/tool-access-evaluation/`.
  - `docs/manuscript/figure-principles.md`, three pages under `examples/`, and four slide generators and a vendored duplicate under `_archive/scripts-2026-06/`.

### Fixed

- Twelve broken links in `docs/` and `scripts/README.md`.
- The CI cost note in `docs/reference/installation-validation.md` now says that it applies to a private repository.
- `agenticcre replay` printed a fixed `ISM rounds: 100` in its header for every run. The header now names the cell type when the metadata has one.
- `CellTypeSimilarityComputer.validate_similarity` raised `KeyError` when a `medium` expectation failed. It now reports the medium range.
- `from agenticcre.cli import *` failed on two names that the package does not import.
- Scripts under `scripts/` that computed the repository root or a usage path for their old location now use their current location. Scripts that held a placeholder checkpoint path now read `DECIMA_CHECKPOINT_DIR` and stop with a message when it is unset.
- The retry loops of four SLURM scripts under `scripts/run-ISM/` ended at the first failed attempt. They now retry.
