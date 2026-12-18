# AgenticCRE 0.1.0b1 release checklist

**Unpublished. Both indexes are on hold.** The workflow lives in
[`.github/workflows-draft/`](../../.github/workflows-draft/publish-pypi.yaml).
The [beta notes](../../CHANGELOG.md) describe the candidate. Native macOS
validation, owner approvals and the public rehearsal are separate from a
local Linux build.

## Local checks without publishing

Use Python 3.12 from the release worktree. The tools environment needs only
the packages in `requirements/release.txt`. The build works without installing
the project, PyTorch, or any development extras.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
make setup-build
make release-check
actionlint .github/workflows-draft/publish-pypi.yaml
```

Every `make release-check` builds a new pair under `build/releases/`. It prints
the verified directory and writes `SHA256SUMS` alongside that directory.
For an updated candidate, integrate the reviewed source changes on the release
branch and run the same command again. Keep the commit ID and checksums
together. Two different builds of the same unpublished beta can have identical
filenames. Compare digests before using any prior test results.

If you already have the wheel **and** sdist for this checkout, use
`make release-check DIST=/absolute/path/to/dist` to check them in place.
This checks the exact file list, contents, versions and strict Twine output.
Pip selects `agenticcre==0.1.0b1` by name with indexes disabled and the audit
compares the selected wheel byte for byte. A stale pair, an extra file or
missing notices must fail. For tag comparison only, run
`python scripts/check_release.py --tag v0.1.0b1`. This creates no Git ref.
The local `make publish` target is disabled.

- Expect a single `agenticcre-0.1.0b1-py3-none-any.whl` and
  `agenticcre-0.1.0b1.tar.gz`. Check the beta classifier, Python requirement,
  five project URLs, six extras and `agenticcre.cli.main:cli` entry point.
- Inspect the two YAML files, skill documents, all twelve resources from
  `setup.py` and eight license/notice files. Check for private paths, credentials,
  weights, caches and unrelated project files. The sdist excludes tests that
  depend on a full checkout.
- The base installation includes the pinned Claude Agent SDK, Anthropic below
  1.0, MCP, PyTorch and the data stack. gReLU and Ledidi are optional.
  Use the declared base dependencies for validation. The CPU PyTorch choice
  below keeps CUDA packages out of the Linux check. Retain the installed
  version list from the pip logs for each environment.

### Verify the two exact files

Use Python 3.12 on Linux x86-64 and Python 3.11 on native Apple Silicon
macOS, matching the draft. From the checkout, set `DIST` to the absolute path
printed by the check above or the directory of verified downloaded files.

```bash
python -I scripts/smoke_release.py "$DIST" 0.1.0b1
```

This is the same driver used by the draft workflow. Each file gets a fresh
temporary environment. The driver installs dependencies, checks them with
`pip check`, runs the offline checks and removes the environment. To repeat
one leg use `--archive wheel` or `--archive sdist`. Save the console output.
For a local rerun with cached dependencies, add `--wheelhouse /absolute/path`.
This disables package indexes and needs a complete directory of compatible
dependency wheels for the current platform and Python, including build tools
and PyTorch 2.6.0 (the `+cpu` build on Linux). Repeat the online checks for
the final release to catch changes in dependency resolution.

Expect the installed path in the fresh venv and a matching pip source URL
and SHA-256 receipt for each file. The five tests cover console and module
versions, startup, help, empty input, invalid batch invocation, signed-out
status via a stub and local manifest listing. They exercise no live model,
scientific computation or account. Record OS, architecture, Python version,
commit, hashes and results. Cross-platform resolution alone leaves the native
Mac check open.

### Apple Silicon dependency check

The base install and optional extras have different build requirements.
For the base install, resolve and install without extras first. For
`agenticcre[ledidi]` or `agenticcre[grelu]`, gReLU 1.1.0 pulls in pyBigWig.
The [pyBigWig 0.3.30 files](https://pypi.org/project/pyBigWig/0.3.30/#files)
include a source archive and Linux wheels. A wheel-only resolution for macOS
15 arm64 failed on this dependency with Python 3.11 and 3.12. Allowing source
builds resolved the dependencies on both targets in a Linux simulation.

Before claiming support for those extras, verify the build on a native Mac
with the [upstream build prerequisites](https://github.com/deeptools/pyBigWig#installation)
and the constraints in `requirements/validation/grelu-bootstrap.txt`. Record
the macOS version, architecture, Python version and build outcome separately
from the base CLI checks.

## Owner checklist before activation

- [ ] Record the distribution licensing decision with the owners and Legal
  in [#706](https://github.com/royerlab/agenticCRE/issues/706). The current
  expression is `MIT`. Both archives also include DanioDecima-attributed
  passages, a change-notice question and Genentech non-commercial terms.
  Review the [notices](../../THIRD_PARTY_NOTICES.md), sequences, mappings,
  annotations, skill documents and demo recordings. Resolve redistribution
  rights, attribution and the expression for the complete distribution.
  Update metadata, notices and files as directed, then rebuild and recheck.
  TestPyPI is a public upload too.
- [ ] Review the final diff, dependency changes, [index description](../pypi.md),
  version surfaces, both file lists, clean Linux results and native Mac results.
  Confirm that the linked documentation is accessible to intended users.
  Require separate authorization to enable publishing.
- [ ] Check ownership and availability of `agenticcre` on each index. Use
  separate accounts with two-factor authentication. Register a
  [pending publisher](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/)
  on each index if the project is new. For an existing project use its
  publishing settings. Match the fields below exactly.
- [ ] Create both GitHub environments with required reviewers and prevent
  self-approval. Restrict `testpypi` to branch `main` and `pypi` to release
  tags. Protect `main`, the workflow and `v*` tag creation, updates and
  deletion. Confirm the tag ruleset sets `github.ref_protected`. Review
  [PyPI's security model](https://docs.pypi.org/trusted-publishers/security-model/).
  Only the two upload jobs should receive `id-token: write`. No API token
  is needed.
- [ ] After approval, review the action pins, lint the draft and move it to
  `.github/workflows/publish-pypi.yaml` in a separate reviewed change.
  Adjust the workflow path in tests and documentation with that move.
  Verify both upload jobs download the same artifact ID as the matrix,
  with no checkout, build or package execution in either privileged job.

| Index | Project | Owner / repository | Workflow file | Environment |
|---|---|---|---|---|
| TestPyPI | `agenticcre` | `royerlab/agenticCRE` | `publish-pypi.yaml` | `testpypi` |
| PyPI | `agenticcre` | `royerlab/agenticCRE` | `publish-pypi.yaml` | `pypi` |

## TestPyPI rehearsal after clearance

1. On the approved `main` commit, dispatch **Publish to PyPI** with **verify**.
   Check version validation, strict Twine output and the four clean installs.
   Both upload jobs must be skipped. Dispatch from any tag can only verify.
2. Confirm the same SHA is still on `main`. Dispatch with **testpypi**.
   Review this run's hashes and matrix before approving only `testpypi`.
   Production must be skipped. Record the run URL, commit and artifact ID.
3. Check the rendered description, links, Python requirement, notices and
   files on [TestPyPI](https://test.pypi.org/project/agenticcre/0.1.0b1/).
   Compare both SHA-256 values in the
   [version JSON](https://test.pypi.org/pypi/agenticcre/0.1.0b1/json)
   with the rehearsal build log. Download those two files into a new
   directory and independently hash them with `shasum -a 256`. Stop on
   any mismatch. Use the exact-file checks above with `DIST` pointing
   there. Fetch dependencies from PyPI and the designated CPU index only.
   Keep TestPyPI out of dependency resolution.
4. Record native results and any failures. For changed bytes after upload,
   advance to a new beta version across all surfaces and repeat the review.
   Never suppress duplicate-file errors or rely on deleting an upload.

## Separate production decision

After the rehearsal passes, obtain explicit release approval. Only a **new
protected tag push** matching the package version (here `v0.1.0b1`) is eligible.
The owner must verify the tag points to the reviewed, rehearsed commit.
A tag push creates a new build. Compare its file inventory and metadata with
the rehearsal, investigate differences, and approve its own hashes only after
all four installs pass. Within each run the publish job uses the exact tested
files. Verify PyPI hashes and clean installs again. If a release proves faulty,
halt further publication, notify maintainers and consider yanking the affected
version before preparing a corrected beta.
