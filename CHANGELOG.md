# Changelog

This file follows the [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) layout.

The package version in `pyproject.toml` is 0.1.0. The repository has no version tag and no release yet. The only tag, `designbench-approved-run4b`, marks a review instrument and is not a release. The first tagged release will start the versioned history in this file.

## [Unreleased]

### Added

- Issue forms for bug reports and feature requests, and the issue template configuration, in `.github/ISSUE_TEMPLATE/`.
- The pull request template in `.github/PULL_REQUEST_TEMPLATE.md`.
- This changelog, `CHANGELOG.md`.
- `ACKNOWLEDGMENTS.md`.
- The "How to contribute" workflow section in `CONTRIBUTING.md`.
- The citation section and the badges in `README.md`.
- `docs/validation/README.md`, an index of the dated validation evidence.
- Index rows in `docs/README.md` for ten documents that the index did not reach.

### Changed

- `HANDOFF-2026-11-25.md` moved from the repository root to `docs/reviews/handoff-2026-11-25.md`.
- The root `reviews/` directory moved to `docs/reviews/codebase-audit-2026-07-11/`.
- 25 user-facing documents under `docs/`, `examples/` and `scripts/` now give a placeholder, a repository-relative path or an environment variable where they quoted a path on a maintainer's cluster account.
- `docs/guides/GENOME_WIDE_ANALYSIS.md` no longer points to a private plan file, and `docs/reference/agent-harness.md` no longer has the sentence that called it a handoff to a new session.

### Fixed

- Twelve broken links in `docs/` and `scripts/README.md`.
- The CI cost note in `docs/reference/installation-validation.md` now says that it applies to a private repository.
